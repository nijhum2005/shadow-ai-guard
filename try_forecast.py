import pandas as pd
import analytics as a


def fake(vals):
    """One device, one tool, `vals[i]` queries spread evenly over week i."""
    start = pd.Timestamp("2026-01-05")          # a Monday
    rows = [(start + pd.Timedelta(weeks=i, days=d, hours=10), "d1", "X", v / 7)
            for i, v in enumerate(vals) for d in range(7)]
    return pd.DataFrame(rows, columns=["hour", "device", "service", "query_count"])


def week(f, n):                                  # forecast value n weeks ahead, per scenario
    return {m: float(f["forecast"][m].iloc[n - 1]) for m in ("flat", "damped", "trend")}


flat = a.forecast_usage(fake([1000] * 10))
grow = a.forecast_usage(fake([1000 + 100 * i for i in range(10)]))
fall = a.forecast_usage(fake([2000 - 100 * i for i in range(10)]))
dip = a.forecast_usage(fake([1000, 1000, 1000, 1000, 300, 300, 1000, 1000, 1000, 1000]))
zero_end = a.forecast_usage(fake([1000] * 9 + [0]))
partial = fake([1000] * 10)
partial = partial[partial["hour"] < partial["hour"].max() - pd.Timedelta(days=3)]   # last week incomplete
part = a.forecast_usage(partial)

checks = [
    ("flat usage gives a flat forecast in every scenario",
     all(abs(v - 1000) < 1 for v in week(flat, 8).values())),
    ("steady growth: trend > damped > flat",
     week(grow, 8)["trend"] > week(grow, 8)["damped"] > week(grow, 8)["flat"]),
    ("steady decline: trend < damped < flat",
     week(fall, 8)["trend"] < week(fall, 8)["damped"] < week(fall, 8)["flat"]),
    ("trend never goes below zero",
     min(a.forecast_usage(fake([2000 - 190 * i for i in range(10)]))["forecast"]["trend"]) >= 0),
    ("a holiday dip is flagged as quiet (2 weeks)", dip["weeks_quiet"] == 2),
    ("a holiday dip does not drag the forecast down", abs(week(dip, 8)["flat"] - 1000) < 1),
    ("a week of zero queries is flagged, not forecast", zero_end["weeks_quiet"] == 1),
    ("fewer than 6 usable weeks gives no forecast", a.forecast_usage(fake([1000] * 5)) is None),
    ("an incomplete last week is dropped", len(part["weekly"]) == 9),
    ("forecast starts the Monday after the last full week",
     flat["forecast"]["week"].iloc[0] == flat["weekly"]["week"].max() + pd.Timedelta(days=7)),
    ("forecast covers 8 weeks", len(flat["forecast"]) == 8),
    ("recent growth is reported for the 3 gaps between the 4 recent weeks",
     len(grow["growth_recent"]) == 3 and all(0 < g < 0.2 for g in grow["growth_recent"])),
    ("backtest errors are zero on a perfectly flat series", all(e < 1e-9 for e in flat["errors"].values())),
]
for label, ok in checks:
    print("PASS" if ok else "FAIL", "-", label)
print(f"\n{sum(ok for _, ok in checks)} of {len(checks)} passed")