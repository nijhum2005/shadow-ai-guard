import os

import duckdb
import streamlit as st

import analytics as a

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


# ---------- sidebar ----------
st.sidebar.title("Shadow AI Guard")
path = st.sidebar.text_input("Database file", "demo.duckdb")
days = st.sidebar.radio("Time window", [7, 30, 90], index=1, format_func=lambda d: f"Last {d} days")
st.sidebar.caption(f"Departments with fewer than {a.MIN_GROUP} devices are hidden to protect privacy.")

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
if path == "demo.duckdb":
    st.info("This page is showing synthetic demo data, not a real organization.")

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