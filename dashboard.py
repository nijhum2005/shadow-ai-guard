import os

import duckdb
import pandas as pd
import streamlit as st
import altair as alt

import analytics as a
from db import ensure_tables, ensure_demo_database
from risk import load_risk, score

st.set_page_config(page_title="Shadow AI Guard", layout="wide")


@st.cache_data
def load(path, mtime):
    """Read the three tables. `mtime` makes the cache refresh when the file changes."""
    con = duckdb.connect(path, read_only=True)
    try:
        return {t: con.execute(f"SELECT * FROM {t}").fetchdf()
                for t in ("devices", "sightings", "detections")}
    finally:
        con.close()


@st.cache_data
def load_ratings(mtime):
    """Read and score risk_factors.csv. `mtime` refreshes it when the file changes."""
    return score(load_risk("risk_factors.csv"))

@st.cache_data
def load_labels(path, mtime):
    """The planted answers exist only in the demo database."""
    con = duckdb.connect(path, read_only=True)
    try:
        return con.execute("SELECT * FROM anomaly_labels").fetchdf()
    except Exception:
        return None
    finally:
        con.close()
# ---------- sidebar ----------
st.sidebar.title("Shadow AI Guard")

# Use the same database path as the detector API.
# The launcher can override this with SHADOW_AI_GUARD_DB.
path = os.environ.get("SHADOW_AI_GUARD_DB", "demo.duckdb")
mode = os.environ.get("SHADOW_AI_GUARD_MODE", "demo").strip().lower()

if mode not in ("demo", "live"):
    st.error("Invalid monitoring mode.")
    st.stop()

st.sidebar.caption(
    "Demo mode" if mode == "demo" else "Live monitoring mode"
)

days = st.sidebar.radio(
    "Time window",
    [7, 30, 90],
    index=1,
    format_func=lambda d: f"Last {d} days"
)

st.sidebar.caption(
    f"Departments with fewer than {a.MIN_GROUP} devices "
    "are hidden to protect privacy."
)

if path == "demo.duckdb" and not os.path.exists(path):
    ensure_demo_database(path)

elif path == "live.duckdb" and not os.path.exists(path):
    ensure_tables(path)
if not os.path.exists(path):
    st.error(f"I can't find '{path}'. Run `python make_demo_data.py` first.")
    st.stop()
try:
    data = load(path, os.path.getmtime(path))
except Exception as e:
    st.error(f"Could not read the tables devices, sightings and detections from '{path}'. ({e})")
    st.stop()

devices, sightings, detections = data["devices"], data["sightings"], data["detections"]
s, d, start, end = a.window(sightings, detections, days)
if s.empty:
    st.warning("No usage data in this time window.")
    st.stop()

# ---------- header ----------
st.title("AI usage and data-leak risk")
st.caption(f"{start:%d %b %Y} to {end:%d %b %Y}  |  source: {path}")
if mode == "demo":
    st.info(
        "This page is showing synthetic demonstration data, "
        "not real network usage."
    )
else:
    st.info(
        "Live monitoring mode is selected. Real network usage "
        "will appear after DNS ingestion is configured."
    )

k = a.kpis(s, d)
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("AI queries", f"{k['queries']:,}")
c2.metric("AI services seen", k["services"])
c3.metric("Active devices", k["devices"])
c4.metric("Sensitive pastes caught", f"{k['pastes']:,}")
c5.metric("Pastes per 1,000 queries", k["per_1000"])

# ---------- usage ----------
left, right = st.columns(2)
with left:
    st.subheader("AI usage over time")
    st.line_chart(a.usage_over_time(s, days))
with right:
    st.subheader("Top AI services")
    top = a.top_services(s)
    st.dataframe(
        top, hide_index=True,
        column_config={"queries": st.column_config.ProgressColumn(
            "Queries", min_value=0, max_value=int(top["queries"].max()), format="%d")})

left, right = st.columns(2)
with left:
    st.subheader("Usage by department")
    by_dept, hidden = a.usage_by_department(s, devices)
    st.caption("Queries per device, so big and small departments compare fairly.")
    st.bar_chart(by_dept.set_index("department")["queries_per_device"])
    if hidden:
        st.caption(f"{hidden} department(s) hidden because they have fewer than {a.MIN_GROUP} devices.")
with right:
    st.subheader("New AI services (last 14 days)")
    new = a.new_services(sightings)
    if new.empty:
        st.write("No new AI services appeared in the last 14 days.")
    else:
        st.dataframe(new, hide_index=True)

# ---------- risk ----------
st.divider()
st.header("Risk by AI tool")
ratings = None
if not os.path.exists("risk_factors.csv"):
    st.info("Add risk_factors.csv to see risk scores here.")
else:
    try:
        ratings = load_ratings(os.path.getmtime("risk_factors.csv"))
    except Exception as e:
        st.warning(f"Could not read the risk ratings. ({e})")

if ratings is not None:
    rt = a.risk_table(s, d, ratings)
    rs = a.risk_summary(rt)
    r1, r2, r3, r4 = st.columns(4)
    r1.metric("Usage-weighted risk (0 to 100)", rs["weighted_risk"],
              help="Each tool's risk score, weighted by its share of all AI queries.")
    r2.metric("Usage on rated tools", f"{rs['vetted_share']}%",
              help="Share of AI queries that go to tools someone has fully rated.")
    r3.metric("Usage on tools rated Block", f"{rs['block_share']}%")
    r4.metric("Tools still to rate", rs["to_vet"])
    st.caption("Tools nobody has rated yet count as high risk. Rating the most-used tools "
               "is the fastest way to find out how worried to be.")

    left, right = st.columns(2)
    with left:
        st.subheader("Share of AI usage by recommendation")
        st.bar_chart(a.usage_by_recommendation(rt))
    with right:
        st.subheader("Rate these tools next")
        st.caption("The most-used tools without a full rating. Research these first.")
        nxt = a.vet_next(rt)
        if nxt.empty:
            st.write("Every tool in use has been rated.")
        else:
            st.dataframe(nxt, hide_index=True)

    st.subheader("Highest exposure")
    st.caption("Exposure = risk score x share of all AI queries. A risky tool nobody uses scores low; "
               "a risky tool everyone uses scores high.")
    st.dataframe(
        rt.head(10)[["service", "recommendation", "risk_score", "queries", "pastes", "exposure"]],
        hide_index=True,
        column_config={
            "risk_score": st.column_config.ProgressColumn("Risk score", min_value=0, max_value=100, format="%d"),
            "exposure": st.column_config.NumberColumn("Exposure", format="%.1f"),
        })

    st.subheader("Where the risk sits")
    st.caption("Each bubble is one AI tool. Further right means more people use it, "
               "higher means a higher risk score, and a bigger bubble means more sensitive pastes.")
    colors = alt.Scale(domain=["Block", "Restrict", "Allow", "Vet first"],
                       range=["#d62728", "#ff7f0e", "#2ca02c", "#7f7f7f"])
    x = alt.X("usage_share:Q", title="Share of all AI queries", axis=alt.Axis(format="%"))
    y = alt.Y("risk_score:Q", title="Risk score (0 to 100)", scale=alt.Scale(domain=[0, 105]))
    points = alt.Chart(rt).mark_circle(opacity=0.75).encode(
        x=x, y=y,
        size=alt.Size("pastes:Q", title="Sensitive pastes", scale=alt.Scale(range=[60, 900]),
              legend=alt.Legend(values=[0, 100, 200])),
        color=alt.Color("recommendation:N", title="Recommendation", scale=colors),
        tooltip=["service", "recommendation", "risk_score",
                 alt.Tooltip("usage_share:Q", title="usage share", format=".1%"),
                 "queries", "pastes", alt.Tooltip("exposure:Q", format=".1f")])
    top = rt.head(6).copy()
    # one label per spot: Microsoft Copilot and Grammarly sit almost on top of each other
    top["spot"] = ((top["usage_share"] * 100) // 2).astype(int).astype(str) + "-" + (top["risk_score"] // 10).astype(int).astype(str)
    top = top.drop_duplicates("spot")
    restrict = top["recommendation"] == "Restrict"
    names_above = alt.Chart(top[~restrict]).mark_text(align="center", dy=-20, fontSize=12).encode(
        x=x, y=y, text="service:N")
    names_below = alt.Chart(top[restrict]).mark_text(align="center", dy=20, fontSize=12).encode(
        x=x, y=y, text="service:N")
    st.altair_chart(points + names_above + names_below)

    with st.expander("All tools, ranked by exposure"):
        st.dataframe(rt[["service", "recommendation", "risk_score", "queries", "pastes", "exposure"]],
                     hide_index=True)
    st.subheader("Risk by department")
    st.caption("Index from 0 to 100 that combines how risky a department's tools are (60%) "
               "with how often it pastes sensitive data compared with the organisation average (40%). "
               "Both parts are per query, so large and small departments compare fairly.")
    dept_risk, hidden_depts = a.department_risk(s, d, devices, rt)
    st.altair_chart(alt.Chart(dept_risk).mark_bar().encode(
        x=alt.X("department:N", sort="-y", title=None),
        y=alt.Y("risk_index:Q", scale=alt.Scale(domain=[0, 100]), title="Risk index (0 to 100)"),
        tooltip=["department", "devices", "tool_risk", "pastes_per_1000", "risk_index"]))
    st.dataframe(
        dept_risk, hide_index=True,
        column_config={
            "risk_index": st.column_config.ProgressColumn("Risk index", min_value=0, max_value=100, format="%.1f"),
            "tool_risk": st.column_config.NumberColumn("Tool risk", format="%.1f"),
            "pastes_per_1000": st.column_config.NumberColumn("Pastes per 1,000 queries", format="%.1f"),
        })
    if hidden_depts:
        st.caption(f"{hidden_depts} department(s) hidden because they have fewer than {a.MIN_GROUP} devices.")

# ---------- what-if simulator ----------
if ratings is not None:
    st.divider()
    st.header("What if we block some tools?")
    st.caption("Pick tools to switch off and see who would be affected and how much risk goes away. "
               "It assumes the blocked usage simply stops. In practice some people would move to other "
               "tools or personal devices, so treat the result as a best case.")
    default_block = rt.loc[rt["recommendation"] == "Block", "service"].tolist()
    blocked = st.multiselect("Tools to block", options=rt["service"].tolist(), default=default_block)
    sim = a.what_if_block(s, d, devices, rt, blocked)
    w1, w2, w3, w4 = st.columns(4)
    w1.metric("AI usage blocked", f"{sim['usage_blocked']:.0f}%")
    w2.metric("Devices affected", f"{sim['devices_affected']} of {sim['devices_total']}")
    w3.metric("Risk exposure removed", f"{sim['exposure_removed']:.0f}%",
              help="Share of the total risk exposure (risk score x share of usage) that goes away.")
    w4.metric("Sensitive pastes avoided", f"{sim['pastes_avoided']:.0f}%",
              help="Share of the pastes caught in this time window that were headed to the blocked tools.")
    st.caption(f"Average risk score of the AI usage that is left: {sim['risk_before']:.0f} before, "
               f"{sim['risk_after']:.0f} after.")
    st.subheader("Who is affected, by department")
    st.dataframe(
        sim["by_department"], hide_index=True,
        column_config={
            "devices_affected": st.column_config.NumberColumn("Devices affected"),
            "share_affected": st.column_config.ProgressColumn(
                "Share of devices affected (%)", min_value=0, max_value=100, format="%.0f"),
            "usage_blocked": st.column_config.ProgressColumn(
                "Share of its AI usage blocked (%)", min_value=0, max_value=100, format="%.1f"),
        })
    if sim["hidden"]:
        st.caption(f"{sim['hidden']} department(s) hidden because they have fewer than {a.MIN_GROUP} devices.")

# ---------- unusual activity ----------
st.divider()
st.header("Unusual activity")
st.caption("Looks for a device that used far more AI than is normal for that hour of the day, "
           "such as a burst at 2 am. It checks the whole database, not only the time window above. "
           "Devices appear as scrambled IDs.")
anomalies = a.find_anomalies(sightings)
labels = load_labels(path, os.path.getmtime(path))
if labels is not None:
    chk = a.check_anomalies(anomalies, labels)
    m1, m2, m3 = st.columns(3)
    m1.metric("Planted spikes found", f"{chk['found']} of {chk['planted']}")
    m2.metric("False alarms", chk["false_alarms"])
    m3.metric("Hours flagged", len(anomalies))
    st.caption("The demo data has hidden answers, so the dashboard can mark its own work.")
if anomalies.empty:
    st.write("No unusual activity found.")
else:
    st.dataframe(
        anomalies, hide_index=True,
        column_config={
            "queries": st.column_config.NumberColumn("Queries that hour"),
            "typical": st.column_config.NumberColumn("Typical for that hour", format="%.2f"),
            "z": st.column_config.NumberColumn("Spreads above normal", format="%.1f"),
        })
# ---------- training effect ----------
st.divider()
st.header("Did the staff training work?")
st.caption("Compares sensitive pastes per 1,000 queries before and after a training date. "
           "The defaults match the demo data: training on day 60, school holidays on days 40 to 54.")
first_day = sightings["hour"].min().normalize()
last_day = sightings["hour"].max().normalize()
clamp = lambda day: min(max(day, first_day), last_day).date()   # keep defaults inside the data
c1, c2, c3 = st.columns(3)
train_date = c1.date_input("Training date", value=clamp(first_day + pd.Timedelta(days=60)),
                           min_value=first_day.date(), max_value=last_day.date())
hol_start = c2.date_input("School holidays start", value=clamp(first_day + pd.Timedelta(days=40)),
                          min_value=first_day.date(), max_value=last_day.date())
hol_end = c3.date_input("School holidays end", value=clamp(first_day + pd.Timedelta(days=54)),
                        min_value=first_day.date(), max_value=last_day.date())
leave_out = st.checkbox("Leave the school holidays out of the comparison", value=True)
holidays_ok = hol_start <= hol_end
res = a.training_effect(sightings, detections, train_date,
                        (hol_start, hol_end) if (leave_out and holidays_ok) else None)
if res is None:
    st.warning("There isn't enough data on both sides of that date to compare.")
else:
    m = res["main"]
    k1, k2, k3 = st.columns(3)
    k1.metric("Before training", f"{m['rate_first']:.1f}", help="Sensitive pastes per 1,000 queries")
    k2.metric("After training", f"{m['rate_second']:.1f}", help="Sensitive pastes per 1,000 queries")
    k3.metric("Change", f"{100 * (m['ratio'] - 1):+.0f}%")
    st.caption(f"95% range for the change: {100 * (m['low'] - 1):+.0f}% to {100 * (m['high'] - 1):+.0f}%. "
               f"Based on {m['pastes_first']:,} pastes before and {m['pastes_second']:,} after "
               f"({res['days_before']} and {res['days_after']} days compared).")
    tr = res["pre_trend"]
    if tr:
        st.caption(f"Check: before the training date, the first half of the period had {tr['rate_first']:.1f} "
                   f"and the second half {tr['rate_second']:.1f}. If the rate was already falling before "
                   "training, the drop can't be credited to training.")
    line = alt.Chart(res["daily"]).mark_line().encode(
        x=alt.X("day:T", title=None),
        y=alt.Y("rate_7d:Q", title="Pastes per 1,000 queries (7-day average)"),
        tooltip=[alt.Tooltip("day:T", title="day"), alt.Tooltip("rate_7d:Q", title="7-day rate", format=".1f")])
    rule = alt.Chart(pd.DataFrame({"day": [pd.Timestamp(train_date)]})).mark_rule(
        strokeDash=[5, 4], color="#d62728").encode(x="day:T")
    layers = line + rule
    if leave_out and holidays_ok:
        band = alt.Chart(pd.DataFrame({"a": [pd.Timestamp(hol_start)], "b": [pd.Timestamp(hol_end)]})).mark_rect(
            opacity=0.15, color="#7f7f7f").encode(x="a:T", x2="b:T")
        layers = band + line + rule
    st.altair_chart(layers)


# ---------- detections ----------
st.divider()
st.header("Sensitive data caught before pasting")
if d.empty:
    st.write("No sensitive pastes were caught in this time window.")
else:
    left, right = st.columns(2)
    with left:
        st.subheader("Pastes caught over time")
        st.bar_chart(a.detections_over_time(d, days))
    with right:
        st.subheader("What kind of data")
        by_type = a.detections_by_type(d)
        st.dataframe(
            by_type, hide_index=True,
            column_config={"pastes": st.column_config.ProgressColumn(
                "Pastes", min_value=0, max_value=int(by_type["pastes"].max()), format="%d")})

    st.subheader("Pastes caught by department")
    st.caption("Per device, so a large department doesn't look worse just because it is large.")
    st.bar_chart(a.detections_by_department(d, devices).set_index("department")["pastes_per_device"])


# ---------- usage forecast ----------
st.divider()
st.header("Where is AI usage heading?")
st.caption("Three scenarios for weekly AI queries over the next 8 weeks. They are a planning range, "
           "not a prediction: with this little history nobody can know which one will happen.")
skip_quiet = st.checkbox("Ignore unusually quiet weeks (holidays, outages)", value=True)
fc = a.forecast_usage(sightings, horizon=8, drop_quiet=skip_quiet)
if fc is None:
    st.warning("Not enough history yet. The forecast needs at least 6 full weeks of normal usage.")
else:
    scen = {"flat": "Stays level", "damped": "Growth fades out", "trend": "Growth continues"}
    fcast, level = fc["forecast"], fc["recent_level"]
    st.caption(f"Based on {fc['weeks_used']} normal weeks. Recent level: about {level:,.0f} queries a week. "
               "The numbers below are the weekly total 8 weeks from now.")
    m1, m2, m3 = st.columns(3)
    for col, key in zip((m1, m2, m3), scen):
        value = fcast[key].iloc[-1]
        col.metric(scen[key], f"{value:,.0f}", delta=f"{100 * (value / level - 1):+.0f}% vs recent",
                   delta_color="off")
    st.caption("Week-over-week growth between the recent weeks: "
               + ", ".join(f"{g:+.1%}" for g in fc["growth_recent"])
               + ". Shrinking numbers mean growth is levelling off, which favours the first two scenarios.")

    hist = fc["weekly"][["week", "queries", "quiet"]]
    lines = fcast.melt("week", var_name="scenario", value_name="queries")
    lines["scenario"] = lines["scenario"].map(scen)
    last = hist.iloc[[-1]][["week", "queries"]]
    lines = pd.concat([last.assign(scenario=n) for n in scen.values()] + [lines], ignore_index=True)

    actual = alt.Chart(hist).mark_line(point=True, color="#1f77b4").encode(
        x=alt.X("week:T", title=None), y=alt.Y("queries:Q", title="AI queries per week"),
        tooltip=[alt.Tooltip("week:T", title="week starting"), alt.Tooltip("queries:Q", format=",.0f")])
    quiet = alt.Chart(hist[hist["quiet"]]).mark_point(shape="cross", size=140, color="#7f7f7f").encode(
        x="week:T", y="queries:Q")
    future = alt.Chart(lines).mark_line(strokeDash=[6, 4]).encode(
        x="week:T", y="queries:Q",
        color=alt.Color("scenario:N", title="Scenario",
                        scale=alt.Scale(domain=list(scen.values()), range=["#2ca02c", "#ff7f0e", "#d62728"])),
        tooltip=["scenario", alt.Tooltip("week:T", title="week starting"),
                 alt.Tooltip("queries:Q", format=",.0f")])
    st.altair_chart(actual + quiet + future)
    if skip_quiet and fc["weeks_quiet"]:
        st.caption(f"Grey crosses mark {fc['weeks_quiet']} unusually quiet week(s) left out of the forecast.")

    plan = pd.DataFrame({"weeks ahead": [4, 8],
                         **{scen[k]: [int(round(fcast[k].iloc[3])), int(round(fcast[k].iloc[7]))] for k in scen}})
    st.dataframe(plan, hide_index=True)

    with st.expander("How well would each scenario have done recently?"):
        st.dataframe(pd.DataFrame({"scenario": [scen[k] for k in fc["errors"]],
                                   "average error": [f"{v:.0%}" for v in fc["errors"].values()]}),
                     hide_index=True)
        st.caption(f"Based on {fc['n_checks']} past forecasts, 1 to 4 weeks ahead. A backtest only judges the "
                   "past. It cannot tell whether growth is about to level off, so don't treat the lowest "
                   "error as the winner.")
        