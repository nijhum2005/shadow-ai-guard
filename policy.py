import os
import re
import sys

import pandas as pd

from matcher import load_services
from risk import load_risk, score

OUT_DIR = "policy_out"

# Whole domains that must never be blocked, because blocking them would break ordinary work.
# A specific host such as gemini.google.com is fine; the bare apex domain is not.
PROTECTED = {"google.com", "googleapis.com", "gstatic.com", "microsoft.com", "microsoftonline.com",
             "office.com", "live.com", "windows.com", "azure.com", "github.com", "githubusercontent.com",
             "amazonaws.com", "cloudfront.net", "cloudflare.com", "akamaihd.net", "fastly.net"}

DOMAIN_OK = re.compile(r"^[a-z0-9-]+(\.[a-z0-9-]+)+$")

HEADER = [
    "DRAFT made by Shadow AI Guard. Read this before using it.",
    "- It blocks every device that uses your Pi-hole for DNS, personal and work accounts alike.",
    "- It does nothing for browsers with Secure DNS turned on, which skip Pi-hole.",
    "- Check the Query Log after adding rules, and remove any rule that breaks real work.",
    "- Review each tool first. Ratings are advice; blocking is your organization's decision.",
]


def load_decisions(path="decisions.csv"):
    """The organization's own choices. A tool with an approved_plan is allowed on that plan only."""
    cols = ["service", "approved_plan", "evidence_url", "notes"]
    if not os.path.exists(path):
        return pd.DataFrame(columns=cols)
    df = pd.read_csv(path, dtype=str).fillna("")
    return df.reindex(columns=cols).fillna("")


def decide(ratings, decisions):
    """One decision per tool: Approved, Block, Restrict, Allow or Review.

    A tool with an approved_plan is Approved. Its risk score then comes from the row named after
    that plan in risk_factors.csv (for example "ChatGPT Business"), because the free plan's score
    describes a different product. Rows that only describe an approved plan are not listed as tools.
    """
    plan_names = set(decisions["approved_plan"].astype(str).str.strip()) - {""}
    plan_scores = ratings.set_index("service")["risk_score"]
    d = ratings[["service", "recommendation", "risk_score", "vetted"]].merge(
        decisions[["service", "approved_plan"]], on="service", how="left")
    d["approved_plan"] = d["approved_plan"].fillna("").astype(str).str.strip()
    d = d[~d["service"].isin(plan_names)].copy()        # plan rows are not tools of their own

    def pick(row):
        if row["approved_plan"]:
            return "Approved"
        return {"Block": "Block", "Restrict": "Restrict", "Allow": "Allow"}.get(row["recommendation"], "Review")

    d["decision"] = d.apply(pick, axis=1)
    on_plan = d["approved_plan"].map(plan_scores)       # score of the approved plan, if it has a row
    d["risk_score"] = on_plan.where((d["decision"] == "Approved") & on_plan.notna(), d["risk_score"])
    d["risk_score"] = d["risk_score"].astype(int)
    return d.reset_index(drop=True)


def regex_for(domain):
    """Matches the domain and every subdomain of it, but not look-alikes such as notchatgpt.com."""
    return r"(\.|^)" + domain.replace(".", r"\.") + "$"


def domains_to_block(decision_df, services):
    """Returns ({domain: service}, [(service, domain, reason)]) for tools whose decision is Block."""
    wanted = set(decision_df.loc[decision_df["decision"] == "Block", "service"])
    blocks, skipped = {}, []
    for s in services:
        if s["name"] not in wanted:
            continue
        for raw in s["domains"]:
            dom = str(raw).strip().lower().rstrip(".")
            if dom in PROTECTED:
                skipped.append((s["name"], dom, "protected: blocking it would break ordinary services"))
            elif not DOMAIN_OK.match(dom):
                skipped.append((s["name"], dom, "not a plain domain name"))
            else:
                blocks.setdefault(dom, s["name"])
    return blocks, skipped


def block_impact(sightings, detections, devices, ratings, blocked_services, days=30):
    """Best-case effect of the block list on the usage data (the blocked usage simply stops)."""
    import analytics as a
    s, d, _, _ = a.window(sightings, detections, days)
    rt = a.risk_table(s, d, ratings)
    return a.what_if_block(s, d, devices, rt, blocked_services)


def write_outputs(blocks, skipped, decision_df, out_dir=OUT_DIR):
    os.makedirs(out_dir, exist_ok=True)
    domains = sorted(blocks)
    comment = ["# " + line for line in HEADER]
    with open(os.path.join(out_dir, "block_domains.txt"), "w", newline="\n") as f:
        f.write("\n".join(comment + [""] + domains) + "\n")
    with open(os.path.join(out_dir, "pihole_regex.txt"), "w", newline="\n") as f:
        f.write("\n".join(comment + [""] + [regex_for(d) for d in domains]) + "\n")
    cmds = [f"docker exec pihole pihole --regex '{regex_for(d)}'" for d in domains]
    with open(os.path.join(out_dir, "pihole_commands.txt"), "w", newline="\n") as f:
        f.write("\n".join(comment + [""] + cmds) + "\n")
    decision_df[["service", "decision", "risk_score", "approved_plan"]].to_csv(
        os.path.join(out_dir, "policy_decisions.csv"), index=False)
    return out_dir


def main():
    db = sys.argv[1] if len(sys.argv) > 1 else None
    ratings = score(load_risk())
    dec = decide(ratings, load_decisions())
    blocks, skipped = domains_to_block(dec, load_services())
    out = write_outputs(blocks, skipped, dec)

    print("Decisions:", dec["decision"].value_counts().to_dict())
    print(f"Block list: {len(blocks)} domains from {dec['decision'].eq('Block').sum()} tools")
    for name, dom, why in skipped:
        print(f"  skipped {dom} ({name}): {why}")
    print(f"Files written to {out}/")
    if db:
        import duckdb
        con = duckdb.connect(db, read_only=True)
        t = {n: con.execute(f"SELECT * FROM {n}").fetchdf() for n in ("devices", "sightings", "detections")}
        con.close()
        blocked = dec.loc[dec["decision"] == "Block", "service"].tolist()
        sim = block_impact(t["sightings"], t["detections"], t["devices"], ratings, blocked)
        print(f"\nIf this list were applied to {db} (best case, last 30 days):")
        print(f"  AI usage blocked : {sim['usage_blocked']:.0f}%")
        print(f"  Devices affected : {sim['devices_affected']} of {sim['devices_total']}")
        print(f"  Pastes avoided   : {sim['pastes_avoided']:.0f}%")


if __name__ == "__main__":
    main()