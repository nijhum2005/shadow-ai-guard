import pandas as pd
from risk import score, load_risk

rows = pd.DataFrame([
    # service, hq_country, retention, training, breach, controls
    ("Safe tool",     "AU", 0, 0, 0, 0),
    ("Middle tool",   "US", 1, 2, 1, 1),
    ("Worst tool",    "CN", 3, 3, 3, 3),
    ("Unchecked tool", "US", None, None, None, None),
    ("Half checked",  "US", 0, 0, None, None),
    ("Mystery land",  "ZZ", 0, 0, 0, 0),
], columns=["service", "hq_country", "retention", "training", "breach", "controls"])
r = score(rows).set_index("service")

checks = [
    ("lowest possible score is 0 and Allow", r.loc["Safe tool", "risk_score"] == 0 and r.loc["Safe tool", "recommendation"] == "Allow"),
    ("highest possible score is 100 and Block", r.loc["Worst tool", "risk_score"] == 100 and r.loc["Worst tool", "recommendation"] == "Block"),
    ("middle tool is Restrict", r.loc["Middle tool", "recommendation"] == "Restrict"),
    ("unchecked tool says Vet first", r.loc["Unchecked tool", "recommendation"] == "Vet first"),
    ("partly checked tool still says Vet first", r.loc["Half checked", "recommendation"] == "Vet first"),
    ("unchecked scores higher than a checked safe tool", r.loc["Unchecked tool", "risk_score"] > r.loc["Safe tool", "risk_score"]),
    ("unknown country is not treated as safe", r.loc["Mystery land", "risk_score"] > 0),
]
for label, ok in checks:
    print("PASS" if ok else "FAIL", "-", label)
print("\nScores:", r["risk_score"].to_dict())

# a bad value should be refused with a clear message
rows.loc[0, "training"] = 7
rows.to_csv("_bad.csv", index=False)
try:
    load_risk("_bad.csv")
    print("FAIL - value 7 was accepted")
except ValueError as e:
    print("PASS - bad value refused:", e)