import hashlib
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from matcher import load_services

SEED = 42
DAYS = 90
DEPARTMENTS = {"Admin": 8, "Teaching": 25, "Science": 12, "IT": 5, "Finance": 10, "Library": 3}

# How popular each tool is overall (anything not listed gets a small default)
BASE = {"ChatGPT": 1.0, "Gemini": 0.5, "Claude": 0.45, "Grammarly": 0.5, "Microsoft Copilot": 0.35,
        "Perplexity": 0.3, "DeepSeek": 0.25, "GitHub Copilot": 0.2, "Cursor": 0.15}
DEFAULT_BASE = 0.04

# Which departments use which tools more
BOOST = {
    "IT": {"GitHub Copilot": 4, "Cursor": 5, "Claude": 2, "DeepSeek": 2.5, "Hugging Face": 6,
           "Replit": 3, "Tabnine": 4, "Windsurf": 4},
    "Science": {"Perplexity": 3, "Claude": 1.5, "Hugging Face": 3, "DeepSeek": 1.5},
    "Teaching": {"ChatGPT": 1.5, "Gamma": 5, "Grammarly": 1.5, "Gemini": 1.3,
                 "Midjourney": 2, "Leonardo.ai": 2, "Ideogram": 2},
    "Finance": {"Microsoft Copilot": 3, "Otter.ai": 4, "Fireflies": 4, "Grammarly": 1.5, "Jasper": 1.5},
    "Admin": {"Otter.ai": 3, "Fireflies": 3, "Grammarly": 2, "Microsoft Copilot": 2, "Gamma": 2},
    "Library": {"Perplexity": 3, "Grammarly": 2, "QuillBot": 4},
}

# Day each tool starts taking off (day 0 = 90 days ago). Others are picked at random.
MIDPOINT = {"ChatGPT": 5, "Grammarly": 8, "Gemini": 20, "Claude": 25, "GitHub Copilot": 30,
            "Microsoft Copilot": 40, "DeepSeek": 55, "Cursor": 60}

# What kind of sensitive data each department tends to paste
TYPE_MIX = {
    "Admin": {"email": 6, "credit_card": 1, "password_or_secret": 2},
    "Teaching": {"email": 7, "password_or_secret": 2, "credit_card": 0.3},
    "Science": {"email": 3, "password_or_secret": 2, "api_key_sk": 1, "high_entropy_string": 1.5, "jwt": 0.3},
    "IT": {"api_key_sk": 3, "aws_access_key": 2, "github_token": 3, "password_or_secret": 4,
           "high_entropy_string": 3, "private_key": 1, "jwt": 1, "email": 1},
    "Finance": {"credit_card": 5, "email": 4, "password_or_secret": 2},
    "Library": {"email": 4, "password_or_secret": 1},
}
DEPT_RISK = {"IT": 1.5, "Finance": 1.2}   # how careless each department is with pastes
SEVERITY = {"email": "medium", "high_entropy_string": "medium"}   # everything else is high
DETECTOR = {"credit_card": "regex+luhn", "high_entropy_string": "entropy"}   # everything else is regex

HOUR_W = np.array([1, 1, 1, 1, 1, 1, 2, 5, 12, 18, 20, 18, 14, 18, 20, 18, 14, 8, 4, 3, 2, 2, 1, 1], float)
HOUR_P = HOUR_W / HOUR_W.sum()


def build():
    rng = np.random.default_rng(SEED)
    services = [s["name"] for s in load_services()]
    S = len(services)
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    start = today - timedelta(days=DAYS)

    mid = np.array([MIDPOINT.get(n, rng.integers(10, 80)) for n in services], float)
    base = np.array([BASE.get(n, DEFAULT_BASE) for n in services])

    # Devices
    dev_rows, dev_dept, dev_mult, dev_aff = [], [], [], []
    for dept, n in DEPARTMENTS.items():
        boost = np.array([BOOST.get(dept, {}).get(n_, 1.0) for n_ in services])
        for i in range(n):
            dev_id = hashlib.sha256(f"demo-{dept}-{i}".encode()).hexdigest()[:8]
            dev_rows.append((dev_id, dept))
            dev_dept.append(dept)
            dev_mult.append(rng.lognormal(0, 0.4))
            dev_aff.append(boost * rng.gamma(0.6, 1 / 0.6, S))   # each person likes different tools
    devices = pd.DataFrame(dev_rows, columns=["device", "department"])

    # Planned weird nights (hidden answers for the anomaly work later)
    odd = {}
    for idx in rng.choice(np.where(devices["department"].isin(["Teaching", "Admin", "Finance"]))[0], 4, replace=False):
        odd[(int(rng.integers(50, 85)), int(idx))] = rng.choice(S, 6, replace=False)

    sight, dets, labels = [], [], []
    for d in range(DAYS):
        day = start + timedelta(days=d)
        dayf = 0.08 if day.weekday() >= 5 else 1.0
        if 40 <= d <= 54:
            dayf *= 0.25                                   # school holidays
        adopt = 1 / (1 + np.exp(-0.12 * (d - mid)))
        policy = 0.6 if d >= 60 else 1.0                   # staff training on day 60 lowers risky pastes
        for k in range(len(dev_rows)):
            rate = 12 * dev_mult[k] * dayf * base * dev_aff[k] * adopt
            counts = rng.poisson(np.outer(HOUR_P, rate))   # 24 hours x S services
            if (d, k) in odd:
                counts[2, odd[(d, k)]] += rng.integers(15, 40, len(odd[(d, k)]))
                labels.append((day + timedelta(hours=2), dev_rows[k][0], "night spike"))
            h_idx, s_idx = np.nonzero(counts)
            if len(h_idx):
                sight.append(pd.DataFrame({
                    "hour": [day + timedelta(hours=int(h)) for h in h_idx],
                    "device": dev_rows[k][0],
                    "service": [services[s] for s in s_idx],
                    "query_count": counts[h_idx, s_idx].astype(int)}))
            # sensitive pastes happen in proportion to use
            dept = dev_dept[k]
            types = list(TYPE_MIX[dept]); probs = np.array(list(TYPE_MIX[dept].values()), float)
            probs /= probs.sum()
            n_events = rng.poisson(counts.sum(axis=0) * 0.02 * DEPT_RISK.get(dept, 1.0) * policy)
            for s in np.nonzero(n_events)[0]:
                for _ in range(n_events[s]):
                    t = types[rng.choice(len(types), p=probs)]
                    ts = day + timedelta(hours=int(rng.choice(24, p=HOUR_P)), minutes=int(rng.integers(0, 60)))
                    dets.append((ts, services[s], dept, t, SEVERITY.get(t, "high"), DETECTOR.get(t, "regex")))

    return {
        "devices": devices,
        "sightings": pd.concat(sight, ignore_index=True),
        "detections": pd.DataFrame(dets, columns=["ts", "service", "department", "type", "severity", "detector"]),
        "anomaly_labels": pd.DataFrame(labels, columns=["hour", "device", "note"]),
    }


def main():
    import duckdb
    tables = build()
    con = duckdb.connect("demo.duckdb")
    for name, df in tables.items():
        con.register("tmp_df", df)
        con.execute(f"DROP TABLE IF EXISTS {name}")
        con.execute(f"CREATE TABLE {name} AS SELECT * FROM tmp_df")
        con.unregister("tmp_df")
    con.close()
    for name, df in tables.items():
        print(f"{name:15} {len(df):>8,} rows")
    print("\nSaved to demo.duckdb")


if __name__ == "__main__":
    main()