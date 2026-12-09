"""Monthly report a manager can read: one HTML page, no per-person details.

Run:  python monthly_report.py 2026-10 demo.duckdb "Your Organisation"
Writes report_2026-10.html. Open it in any browser, or print it to PDF.
"""
import html
import sys

import pandas as pd

import analytics as a
from policy import decide, load_decisions
from risk import load_risk, score

CSS = """body{font-family:Segoe UI,Arial,sans-serif;max-width:820px;margin:2rem auto;padding:0 1rem;color:#222}
h1{margin-bottom:0}h2{margin-top:2rem;border-bottom:1px solid #ddd;padding-bottom:.2rem}
.sub{color:#666;margin-top:.2rem}.kpis{display:flex;gap:1rem;flex-wrap:wrap}
.kpi{flex:1;min-width:150px;background:#f4f6f8;border-radius:8px;padding:.8rem}
.kpi b{display:block;font-size:1.6rem}table{border-collapse:collapse;width:100%}
th,td{text-align:left;padding:.35rem .5rem;border-bottom:1px solid #e3e3e3}th{background:#fafafa}
.small{color:#666;font-size:.85rem}li{margin:.4rem 0}"""


def _month_bounds(month):
    start = pd.Timestamp(month + "-01")
    return start, start + pd.offsets.MonthBegin(1)


def _slice(df, col, start, end):
    return df[(df[col] >= start) & (df[col] < end)]


def _delta(now, before):
    if not before:
        return "no earlier month to compare"
    pct = 100 * (now - before) / before
    return f"{pct:+.0f}% vs last month"


def actions(rt, kpi_now, kpi_prev, unapproved_share, new_tools, vet_list):
    out = []
    if unapproved_share >= 20:
        out.append(f"{unapproved_share:.0f}% of AI use is on tools that are not approved. Tell staff which approved tools "
                   "to use, and consider blocking the high-risk ones.")
    if kpi_prev and kpi_prev["per_1000"] and kpi_now["per_1000"] > 1.2 * kpi_prev["per_1000"]:
        out.append(f"Sensitive pastes rose from {kpi_prev['per_1000']} to {kpi_now['per_1000']} per 1,000 queries. "
                   "Remind staff of the never-paste list.")
    if len(vet_list):
        out.append("Research these popular tools that have no rating yet: " + ", ".join(vet_list) + ".")
    if len(new_tools):
        out.append("New tools appeared this month: " + ", ".join(new_tools) + ". Decide whether to approve or block them.")
    if not out:
        out.append("Nothing urgent this month. Keep the policy and tool ratings up to date.")
    return out[:3]


def build_report(sightings, detections, devices, ratings, decisions, month, org="Your Organisation"):
    start, end = _month_bounds(month)
    pstart = start - pd.offsets.MonthBegin(1)
    s, d = _slice(sightings, "hour", start, end), _slice(detections, "ts", start, end)
    sp, dp = _slice(sightings, "hour", pstart, start), _slice(detections, "ts", pstart, start)
    if s.empty:
        return None

    now = a.kpis(s, d)
    prev = a.kpis(sp, dp) if not sp.empty else None
    rt = a.risk_table(s, d, ratings)
    dtable = decide(ratings, decisions).set_index("service")
    rt["decision"] = rt["service"].map(dtable["decision"]).fillna("Review")
    plan_score = rt["service"].map(dtable["risk_score"])

    def risk_text(row, plan):
        if row["decision"] == "Approved" and pd.notna(plan) and int(plan) != int(row["risk_score"]):
            return f"{int(plan)} on approved plan ({int(row['risk_score'])} on free plan)"
        return str(int(row["risk_score"]))

    rt["risk_text"] = [risk_text(r, p) for (_, r), p in zip(rt.iterrows(), plan_score)]
    unapproved_share = 100 * rt.loc[rt["decision"] != "Approved", "usage_share"].sum()

    first = sightings.groupby("service")["hour"].min()
    new_tools = sorted(first[(first >= start) & (first < end)].index)
    vet_list = list(a.vet_next(rt, 3)["service"])
    dept, hidden = a.department_risk(s, d, devices, rt)
    spikes = len(a.find_anomalies(s))
    q = lambda x: html.escape(str(x))

    def table(df, cols, heads):
        rows = "".join("<tr>" + "".join(f"<td>{q(r[c])}</td>" for c in cols) + "</tr>" for _, r in df.iterrows())
        return "<table><tr>" + "".join(f"<th>{h}</th>" for h in heads) + f"</tr>{rows}</table>"

    top = rt.head(8).assign(share=lambda t: (100 * t["usage_share"]).round(1).astype(str) + "%")
    parts = [f"<h1>AI use report: {q(org)}</h1>",
             f"<p class='sub'>{start:%B %Y}. Counts are from network DNS data and the browser extension, "
             "and show how often tools were used, not what was typed.</p>",
             "<div class='kpis'>"
             f"<div class='kpi'><b>{now['queries']:,}</b>AI requests<br><span class='small'>{_delta(now['queries'], prev['queries'] if prev else 0)}</span></div>"
             f"<div class='kpi'><b>{now['services']}</b>AI tools seen</div>"
             f"<div class='kpi'><b>{now['pastes']}</b>sensitive pastes caught<br><span class='small'>{now['per_1000']} per 1,000 requests</span></div>"
             f"<div class='kpi'><b>{unapproved_share:.0f}%</b>of use on unapproved tools</div></div>",
             "<h2>What to do next</h2><ol>" + "".join(f"<li>{q(x)}</li>" for x in actions(rt, now, prev, unapproved_share, new_tools, vet_list)) + "</ol>",
             "<h2>Most used tools</h2>",
             table(top, ["service", "share", "decision", "risk_text"], ["Tool", "Share of use", "Decision", "Risk (0 low to 100 high)"])]
    if len(dept):
        parts += ["<h2>Department risk</h2>",
                  table(dept, ["department", "devices", "tool_risk", "pastes_per_1000", "risk_index"],
                        ["Department", "Devices", "Tool risk", "Pastes per 1,000", "Risk index"]),
                  f"<p class='small'>Departments with fewer than {a.MIN_GROUP} devices are hidden so no one can be singled out"
                  + (f" ({hidden} hidden)." if hidden else ".") + "</p>"]
    parts += [f"<h2>Unusual activity</h2><p>{spikes} unusually busy device-hours this month. "
              "Individual devices are not listed here.</p>",
              "<h2>How to read this</h2><p class='small'>Risk scores rate each tool's business plan from public vendor pages. "
              "DNS cannot tell personal from work accounts, and a browser with Secure DNS turned on is invisible to it. "
              "The paste detector uses pattern rules and can miss unusual secrets.</p>"]
    return f"<!doctype html><html><head><meta charset='utf-8'><title>AI use report {month}</title><style>{CSS}</style></head><body>" + "".join(parts) + "</body></html>"


def main():
    month = sys.argv[1] if len(sys.argv) > 1 else pd.Timestamp.today().strftime("%Y-%m")
    db = sys.argv[2] if len(sys.argv) > 2 else "demo.duckdb"
    org = sys.argv[3] if len(sys.argv) > 3 else "Your Organisation"
    import duckdb
    con = duckdb.connect(db, read_only=True)
    t = {n: con.execute(f"SELECT * FROM {n}").fetchdf() for n in ("devices", "sightings", "detections")}
    con.close()
    page = build_report(t["sightings"], t["detections"], t["devices"], score(load_risk()), load_decisions(), month, org)
    if page is None:
        raise SystemExit(f"No usage data for {month} in {db}.")
    out = f"report_{month}.html"
    with open(out, "w", encoding="utf-8") as f:
        f.write(page)
    print("Wrote", out)


if __name__ == "__main__":
    main()