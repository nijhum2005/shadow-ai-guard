import pandas as pd

# How risky is the company's home country for YOUR organization? 0 = low, 3 = high.
# These are example defaults. Change them to match your own legal advice.
JURISDICTION_RISK = {"AU": 0, "NZ": 1, "GB": 1, "CA": 1, "FR": 1, "DE": 1,
                     "SE": 1, "US": 1, "IL": 1, "CN": 3}
UNKNOWN_COUNTRY = 2

FACTORS = ["retention", "training", "breach", "controls"]   # each rated 0 (low risk) to 3 (high risk)
WEIGHTS = {"training": 0.30, "retention": 0.25, "controls": 0.15, "breach": 0.15, "jurisdiction": 0.15}
UNVETTED_DEFAULT = 3          # not checked yet = assume the worst
ALLOW_BELOW = 35              # score under this: Allow
BLOCK_FROM = 65               # score from this: Block (in between: Restrict)


def load_risk(path="risk_factors.csv"):
    df = pd.read_csv(path)
    for f in FACTORS:
        df[f] = pd.to_numeric(df[f], errors="coerce")
        bad = df[df[f].notna() & ~df[f].between(0, 3)]
        if len(bad):
            raise ValueError(f"'{f}' must be 0, 1, 2 or 3. Check: {', '.join(bad['service'])}")
    return df


def score(df):
    out = df.copy()
    out["jurisdiction"] = out["hq_country"].map(JURISDICTION_RISK).fillna(UNKNOWN_COUNTRY)
    out["vetted"] = out[FACTORS].notna().all(axis=1)
    filled = out[FACTORS].fillna(UNVETTED_DEFAULT)
    total = sum(filled[f] * w for f, w in WEIGHTS.items() if f in FACTORS)
    total = total + out["jurisdiction"] * WEIGHTS["jurisdiction"]
    out["risk_score"] = (total / 3 * 100).round().astype(int)

    def decide(row):
        if not row["vetted"]:
            return "Vet first"
        if row["risk_score"] < ALLOW_BELOW:
            return "Allow"
        if row["risk_score"] < BLOCK_FROM:
            return "Restrict"
        return "Block"

    out["recommendation"] = out.apply(decide, axis=1)
    return out


if __name__ == "__main__":
    r = score(load_risk()).sort_values("risk_score", ascending=False)
    print(r[["service", "hq_country", "risk_score", "recommendation", "vetted"]].to_string(index=False))
    print(f"\n{int(r['vetted'].sum())} of {len(r)} services vetted. "
          "Unvetted services are scored as high risk until someone checks them.")