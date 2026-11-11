import pandas as pd
import numpy as np

MIN_GROUP = 5   # privacy rule: departments with fewer devices are hidden


def window(sightings, detections, days):
    """Keep only the last `days` days, counted back from the newest data."""
    end = sightings["hour"].max() + pd.Timedelta(hours=1)
    start = end - pd.Timedelta(days=days)
    s = sightings[(sightings["hour"] >= start) & (sightings["hour"] < end)]
    d = detections[(detections["ts"] >= start) & (detections["ts"] < end)]
    return s, d, start, end


def kpis(s, d):
    queries = int(s["query_count"].sum())
    return {
        "queries": queries,
        "services": int(s["service"].nunique()),
        "devices": int(s["device"].nunique()),
        "pastes": int(len(d)),
        "per_1000": round(1000 * len(d) / queries, 1) if queries else 0.0,
    }


def usage_over_time(s, days):
    freq = "D" if days <= 30 else "W"
    return s.set_index("hour")["query_count"].resample(freq).sum().rename("queries")


def top_services(s, n=10):
    t = s.groupby("service").agg(queries=("query_count", "sum"), devices=("device", "nunique"))
    return t.sort_values("queries", ascending=False).head(n).reset_index()


def usage_by_department(s, devices, min_group=MIN_GROUP):
    """Queries per device by department. Small departments are hidden, not shown."""
    sizes = devices.groupby("department").size().rename("devices")
    totals = s.merge(devices, on="device").groupby("department")["query_count"].sum().rename("queries")
    t = pd.concat([sizes, totals], axis=1).fillna(0)
    shown = t[t["devices"] >= min_group].copy()
    shown["queries_per_device"] = (shown["queries"] / shown["devices"]).round(1)
    hidden = int((t["devices"] < min_group).sum())
    return shown.sort_values("queries_per_device", ascending=False).reset_index(), hidden


def detections_by_type(d):
    t = d.groupby(["type", "severity"]).size().rename("pastes").reset_index()
    return t.sort_values("pastes", ascending=False)


def detections_over_time(d, days):
    freq = "D" if days <= 30 else "W"
    return d.set_index("ts").resample(freq).size().rename("pastes")


def detections_by_department(d, devices, min_group=MIN_GROUP):
    sizes = devices.groupby("department").size().rename("devices")
    t = pd.concat([sizes, d.groupby("department").size().rename("pastes")], axis=1).fillna(0)
    t = t[t["devices"] >= min_group].copy()
    t["pastes_per_device"] = (t["pastes"] / t["devices"]).round(1)
    return t.sort_values("pastes_per_device", ascending=False).reset_index()


def new_services(sightings, within_days=14):
    first = sightings.groupby("service")["hour"].min()
    cutoff = sightings["hour"].max() - pd.Timedelta(days=within_days)
    return first[first > cutoff].sort_values().rename("first_seen").reset_index()

def risk_table(s, d, risk):
    """One row per AI service seen in the window: its rating, its usage and its pastes."""
    usage = s.groupby("service").agg(queries=("query_count", "sum"),
                                     devices=("device", "nunique")).reset_index()
    pastes = d.groupby("service").size().rename("pastes").reset_index()
    t = usage.merge(pastes, on="service", how="left")
    t = t.merge(risk[["service", "risk_score", "recommendation", "vetted"]], on="service", how="left")
    t["pastes"] = t["pastes"].fillna(0).astype(int)
    t["risk_score"] = t["risk_score"].fillna(100)             # a tool missing from the ratings file
    t["recommendation"] = t["recommendation"].fillna("Vet first")
    t["vetted"] = t["vetted"].fillna(False).astype(bool)
    t["usage_share"] = t["queries"] / t["queries"].sum()
    t["exposure"] = t["risk_score"] * t["usage_share"]         # risk score x share of all AI queries
    return t.sort_values("exposure", ascending=False).reset_index(drop=True)


def risk_summary(t):
    """Headline risk numbers. Shares are percentages of all AI queries in the window."""
    share = lambda mask: round(100 * t.loc[mask, "usage_share"].sum())
    return {
        "weighted_risk": round(t["exposure"].sum()),
        "vetted_share": share(t["vetted"]),
        "block_share": share(t["recommendation"] == "Block"),
        "to_vet": int((~t["vetted"]).sum()),
    }


def usage_by_recommendation(t):
    order = ["Block", "Restrict", "Allow", "Vet first"]
    out = t.groupby("recommendation")["usage_share"].sum().mul(100).round(1)
    return out.reindex(order).fillna(0).rename("share of AI usage (%)")


def vet_next(t, n=5):
    """The unrated tools people use most: research these first."""
    u = t[~t["vetted"]].sort_values("queries", ascending=False).head(n)
    return u[["service", "queries", "devices", "pastes"]].reset_index(drop=True)



W_TOOLS, W_LEAKS = 0.6, 0.4   # how much each part counts in the department risk index


def department_risk(s, d, devices, rt, min_group=MIN_GROUP):
    """Risk index per department. Small departments are hidden, not shown.

    tool_risk       = risk score of the tools the department uses, weighted by its queries (0 to 100)
    pastes_per_1000 = sensitive pastes caught per 1,000 queries
    leak_score      = pastes_per_1000 against the organisation average (average = 50, capped at 100)
    risk_index      = W_TOOLS x tool_risk + W_LEAKS x leak_score
    """
    scores = rt.set_index("service")["risk_score"]
    u = s.merge(devices[["device", "department"]], on="device")
    u["weighted"] = u["query_count"] * u["service"].map(scores).fillna(100)
    g = u.groupby("department").agg(queries=("query_count", "sum"), weighted=("weighted", "sum"))
    g["tool_risk"] = (g["weighted"] / g["queries"]).round(1)
    g["pastes"] = d.groupby("department").size()
    g["pastes"] = g["pastes"].fillna(0)
    g["pastes_per_1000"] = (1000 * g["pastes"] / g["queries"]).round(1)
    org_rate = 1000 * g["pastes"].sum() / g["queries"].sum() if g["queries"].sum() else 0
    g["leak_score"] = (50 * g["pastes_per_1000"] / org_rate).clip(0, 100) if org_rate else 0.0
    g["risk_index"] = (W_TOOLS * g["tool_risk"] + W_LEAKS * g["leak_score"]).round(1)
    g["devices"] = devices.groupby("department").size()
    hidden = int((g["devices"] < min_group).sum())
    shown = g[g["devices"] >= min_group]
    cols = ["devices", "queries", "tool_risk", "pastes_per_1000", "risk_index"]
    return shown[cols].sort_values("risk_index", ascending=False).reset_index(), hidden



def find_anomalies(sightings, z_min=15.0, min_queries=20, trim=0.999):
    """Device-hours with far more AI queries than is normal for that hour of the day.

    For each hour of the day (0 to 23) it learns what a normal device-hour looks like, ignoring the
    most extreme 0.1% so the spikes don't hide themselves. A device-hour is flagged when it is at
    least `z_min` spreads above normal AND has at least `min_queries` queries.
    """
    cols = ["hour", "device", "queries", "typical", "z"]
    if sightings.empty:
        return pd.DataFrame(columns=cols)
    dh = sightings.groupby(["hour", "device"], as_index=False)["query_count"].sum()
    dh = dh.rename(columns={"query_count": "queries"})
    dh["hod"] = dh["hour"].dt.hour
    n_slots = sightings["device"].nunique() * sightings["hour"].dt.normalize().nunique()  # zeros included
    stats = {}
    for h, g in dh.groupby("hod"):
        v = g["queries"].to_numpy(float)
        keep = v[v <= np.quantile(v, trim)]
        mu = keep.sum() / n_slots
        stats[h] = (mu, np.sqrt(max((keep ** 2).sum() / n_slots - mu ** 2, 0)))
    dh["typical"] = dh["hod"].map(lambda h: stats[h][0])
    spread = dh["hod"].map(lambda h: stats[h][1]).clip(lower=0.5)
    dh["z"] = (dh["queries"] - dh["typical"]) / spread
    out = dh[(dh["z"] >= z_min) & (dh["queries"] >= min_queries)].sort_values("z", ascending=False)
    out["typical"] = out["typical"].round(2)
    out["z"] = out["z"].round(1)
    return out[cols].reset_index(drop=True)


def check_anomalies(found, labels):
    """Compare what was flagged with the planted answers (demo data only)."""
    truth = set(zip(labels["hour"], labels["device"]))
    hits = set(zip(found["hour"], found["device"]))
    return {"planted": len(truth), "found": len(truth & hits), "false_alarms": len(hits - truth)}



def training_effect(sightings, detections, training_date, skip=None):
    """Sensitive pastes per 1,000 queries before and after a training date.

    skip = (first_day, last_day) leaves a period out of the comparison, such as school holidays.
    Returns None when either side has no data. The 95% range comes from the Poisson spread of the
    paste counts, so a small number of pastes gives a wide range.
    """
    day = lambda s: pd.to_datetime(s).dt.normalize()
    q = sightings.groupby(day(sightings["hour"]))["query_count"].sum().rename("queries")
    p = detections.groupby(day(detections["ts"])).size().rename("pastes")
    days = pd.date_range(q.index.min(), q.index.max())
    daily = pd.concat([q, p], axis=1).reindex(days).fillna(0)
    daily.index.name = "day"
    daily = daily.reset_index()
    roll = daily[["pastes", "queries"]].rolling(7, min_periods=7).sum()
    daily["rate_7d"] = (1000 * roll["pastes"] / roll["queries"]).where(roll["queries"] > 0)

    t = pd.Timestamp(training_date).normalize()
    kept = daily
    if skip is not None:
        s0, s1 = pd.Timestamp(skip[0]).normalize(), pd.Timestamp(skip[1]).normalize()
        kept = daily[(daily["day"] < s0) | (daily["day"] > s1)]
    before, after = kept[kept["day"] < t], kept[kept["day"] >= t]

    def totals(df):
        return float(df["pastes"].sum()), float(df["queries"].sum())

    def compare(first, second):
        (p1, q1), (p2, q2) = totals(first), totals(second)
        if min(p1, p2, q1, q2) <= 0:
            return None
        ratio = (p2 / q2) / (p1 / q1)
        se = np.sqrt(1 / p1 + 1 / p2)
        return {"rate_first": 1000 * p1 / q1, "rate_second": 1000 * p2 / q2, "ratio": ratio,
                "low": ratio * np.exp(-1.96 * se), "high": ratio * np.exp(1.96 * se),
                "pastes_first": int(p1), "pastes_second": int(p2)}

    main = compare(before, after)
    if main is None:
        return None
    half = len(before) // 2
    trend = compare(before.iloc[:half], before.iloc[half:]) if half >= 7 else None
    return {"main": main, "pre_trend": trend, "daily": daily,
            "days_before": len(before), "days_after": len(after)}



def what_if_block(s, d, devices, rt, blocked, min_group=MIN_GROUP):
    """Best-case effect of blocking the tools in `blocked`: their usage simply stops.

    Returns headline numbers plus a per-department table. Departments with fewer than
    `min_group` devices are hidden, like everywhere else in the dashboard.
    """
    blocked = list(blocked)
    is_b = rt["service"].isin(blocked)
    share = rt.loc[is_b, "usage_share"].sum()
    expo_total = rt["exposure"].sum()
    expo_removed = rt.loc[is_b, "exposure"].sum()
    all_pastes = rt["pastes"].sum()

    hit = s[s["service"].isin(blocked)]
    dev_dept = devices[["device", "department"]]
    u = s.merge(dev_dept, on="device")
    u["blocked_q"] = u["query_count"].where(u["service"].isin(blocked), 0)
    dept = u.groupby("department").agg(queries=("query_count", "sum"), blocked_q=("blocked_q", "sum"))
    dept["devices"] = devices.groupby("department").size()
    affected = hit.merge(dev_dept, on="device").groupby("department")["device"].nunique()
    dept["devices_affected"] = affected.reindex(dept.index).fillna(0).astype(int)
    dept["share_affected"] = (100 * dept["devices_affected"] / dept["devices"]).round(0)
    dept["usage_blocked"] = (100 * dept["blocked_q"] / dept["queries"]).round(1)
    hidden = int((dept["devices"] < min_group).sum())
    shown = dept[dept["devices"] >= min_group]
    cols = ["devices", "devices_affected", "share_affected", "usage_blocked"]
    return {
        "usage_blocked": 100 * share,
        "devices_total": int(s["device"].nunique()),
        "devices_affected": int(hit["device"].nunique()),
        "exposure_removed": 100 * expo_removed / expo_total if expo_total else 0.0,
        "pastes_avoided": 100 * rt.loc[is_b, "pastes"].sum() / all_pastes if all_pastes else 0.0,
        "risk_before": expo_total,
        "risk_after": (expo_total - expo_removed) / (1 - share) if share < 1 else 0.0,
        "by_department": shown[cols].sort_values("usage_blocked", ascending=False).reset_index(),
        "hidden": hidden,
    }

# ---------- usage forecast ----------
QUIET_FRACTION = 0.5   # a week under half of anything seen before counts as quiet (holidays, outage)
RECENT = 4             # how many recent weeks the forecasts look at
DAMPING = 0.8          # each extra week, the recent growth keeps 80% of its strength
MIN_WEEKS = 6          # fewer usable weeks than this and no forecast is shown


def weekly_usage(sightings):
    """Weekly AI queries, Monday to Sunday. Incomplete weeks are dropped. A week far below
    anything seen before is flagged as quiet, so holidays do not look like a collapse."""
    day = sightings.groupby(sightings["hour"].dt.normalize())["query_count"].sum()
    day = day.reindex(pd.date_range(day.index.min(), day.index.max())).fillna(0)
    monday = day.index - pd.to_timedelta(day.index.weekday, unit="D")
    w = day.groupby(monday).agg(queries="sum", days="count")
    w = w[w["days"] == 7].drop(columns="days")
    w.index.name = "week"
    w["quiet"] = w["queries"] < QUIET_FRACTION * w["queries"].cummax().shift(1)
    return w.reset_index()


def _flat(y, h):
    return np.full(h, y[-RECENT:].mean())


def _trend(y, h):
    z = y[-RECENT:]
    slope, start = np.polyfit(np.arange(len(z)), z, 1)
    return np.maximum(start + slope * (len(z) - 1 + np.arange(1, h + 1)), 0)


def _damped(y, h):
    z = y[-RECENT:]
    slope = np.polyfit(np.arange(len(z)), z, 1)[0]
    return np.maximum(y[-1] + slope * np.cumsum(DAMPING ** np.arange(1, h + 1)), 0)


METHODS = {"flat": _flat, "damped": _damped, "trend": _trend}


def forecast_backtest(y, origins=5, max_h=4):
    """Pretend to forecast from each of the most recent weeks, then compare with what happened."""
    errors = {m: [] for m in METHODS}
    for i in range(max(RECENT, len(y) - origins), len(y)):
        h = min(max_h, len(y) - i)
        for m, fn in METHODS.items():
            errors[m] += list(np.abs(fn(y[:i], h) - y[i:i + h]) / y[i:i + h])
    return {m: float(np.mean(e)) for m, e in errors.items()}, len(errors["flat"])


def forecast_usage(sightings, horizon=8, drop_quiet=True):
    """Three scenarios for weekly AI queries. Returns None when there is too little data.

    flat   = usage stays at the average of the last 4 normal weeks
    damped = recent growth continues but fades out
    trend  = recent growth continues at the same pace
    These are a planning range, not a prediction: a backtest can only judge the past.
    """
    w = weekly_usage(sightings)
    used = w[~w["quiet"]] if drop_quiet else w
    y = used["queries"].to_numpy(float)
    if len(y) < MIN_WEEKS or (y[-RECENT:] <= 0).any():
        return None
    weeks = pd.date_range(w["week"].max() + pd.Timedelta(days=7), periods=horizon, freq="7D")
    fc = pd.DataFrame({"week": weeks, **{m: fn(y, horizon) for m, fn in METHODS.items()}})
    errs, n = forecast_backtest(y)
    return {"weekly": w, "forecast": fc, "errors": errs, "n_checks": n,
            "recent_level": float(y[-RECENT:].mean()),
            "growth_recent": [float(g) for g in np.diff(y[-RECENT:]) / y[-RECENT:-1]],
            "weeks_used": len(y), "weeks_quiet": int(w["quiet"].sum())}