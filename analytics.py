import pandas as pd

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