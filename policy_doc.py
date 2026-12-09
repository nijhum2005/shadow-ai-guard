"""Writes policy_out/acceptable_use_policy.md: a DRAFT acceptable-use policy built from your decisions.

Run:  python policy_doc.py "Your Organisation Name"
"""
import os
import sys
from datetime import date

import pandas as pd

from detector import TYPE_LABELS
from policy import OUT_DIR, decide, load_decisions
from risk import load_risk, score


def build_policy(dec, decisions, org="Your Organisation", today=None):
    today = today or date.today().isoformat()
    approved = dec[dec["decision"] == "Approved"].merge(
        decisions[["service", "evidence_url", "notes"]], on="service", how="left").fillna("")
    blocked = sorted(dec.loc[dec["decision"] == "Block", "service"])
    restricted = sorted(dec.loc[dec["decision"] == "Restrict", "service"])
    review = sorted(dec.loc[dec["decision"] == "Review", "service"])

    L = []
    L += [f"# Acceptable use of AI tools: {org}", "",
          f"> **DRAFT made by Shadow AI Guard on {today}.** It is a starting point, not legal advice. "
          "Have your manager, board or legal adviser review and adapt it before anyone is asked to follow it.", ""]
    L += ["## 1. Purpose", "",
          "AI tools can save time, but anything typed or pasted into them leaves our control. "
          "This policy says which tools we have checked, which accounts to use, and what must never be pasted.", ""]
    L += ["## 2. Approved tools and plans", "",
          "Use these tools **only on the plan listed, signed in with your work account**. "
          "The same tool on a free or personal account is not approved, because personal plans can use your content to train models.", ""]
    if len(approved):
        L += ["| Tool | Approved plan | Risk score (0 low to 100 high) | Conditions | Evidence |", "|---|---|---|---|---|"]
        for _, r in approved.sort_values("service").iterrows():
            ev = f"[source]({r['evidence_url']})" if r["evidence_url"] else ""
            L.append(f"| {r['service']} | {r['approved_plan']} | {r['risk_score']} | {r['notes']} | {ev} |")
        L.append("")
    else:
        L += ["_No tools are approved yet._", ""]
    L += ["## 3. Tools that are not allowed", ""]
    L += (["These tools were rated high risk and are blocked on the office network where possible: "
           + ", ".join(blocked) + "."] if blocked else ["No tools are blocked yet."])
    L += [""]
    if restricted:
        L += ["**Use only for non-sensitive tasks (no organisational data):** " + ", ".join(restricted) + ".", ""]
    if review:
        L += [f"**Not yet reviewed ({len(review)} tools):** treat as not allowed until reviewed. Ask before using any AI tool not listed above.", ""]
    L += ["## 4. Never paste", "",
          "Never paste, type or upload any of the following into any AI tool, approved or not:", ""]
    L += [f"- {label}" for label in sorted(TYPE_LABELS.values())]
    L += ["- client, student, patient or staff records that name a person",
          "- anything marked confidential, or anything you would not email to a stranger", "",
          "The Shadow AI Guard browser extension warns you when it spots some of these. "
          "It can miss things, so it does not replace your own care.", ""]
    L += ["## 5. If you pasted something by mistake", "",
          "1. Do not try to hide it. Tell your manager or IT contact straight away.",
          "2. If it was a password, key or token, change it now.",
          "3. Delete the chat in the tool if you can, and note what was shared and when.", ""]
    L += ["## 6. Asking for a new tool or an exception", "",
          "Ask your manager or IT contact. They will check the tool's business plan: whether it trains on your data, "
          "how long it keeps it, and what admin controls and agreements it offers.", ""]
    L += ["## 7. Review", "", "Review this policy every 6 months, or when a tool changes its terms.", ""]
    return "\n".join(L)


def main():
    org = sys.argv[1] if len(sys.argv) > 1 else "Your Organisation"
    decisions = load_decisions()
    dec = decide(score(load_risk()), decisions)
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, "acceptable_use_policy.md")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(build_policy(dec, decisions, org))
    print("Wrote", path)


if __name__ == "__main__":
    main()