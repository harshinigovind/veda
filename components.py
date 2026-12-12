"""Reusable Streamlit components and Altair charts."""
from pathlib import Path
import altair as alt
import pandas as pd
import streamlit as st
from backend.emissions import SLOT_HOURS

GREEN, RED, AMBER = "#1db954", "#e0634f", "#f5c542"


def load_css():
    css = Path(__file__).with_name("styles.css").read_text()
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def hero(title: str, subtitle: str):
    st.markdown(f'<div class="cs-hero"><h1>{title}</h1><p>{subtitle}</p></div>', unsafe_allow_html=True)


def metric_card(label: str, value: str, sub: str = "", warn: bool = False):
    cls = "cs-value warn" if warn else "cs-value"
    st.markdown(f'<div class="cs-card"><div class="cs-label">{label}</div>'
                f'<div class="{cls}">{value}</div><div class="cs-sub">{sub}</div></div>',
                unsafe_allow_html=True)


def intensity_chart(df: pd.DataFrame, highlight=None, height=280):
    area = alt.Chart(df).mark_area(opacity=0.3, color=GREEN, line={"color": GREEN}).encode(
        x=alt.X("timestamp:T", title=None),
        y=alt.Y("intensity:Q", title="gCO2/kWh", scale=alt.Scale(zero=False)),
        tooltip=[alt.Tooltip("timestamp:T", title="Time"), alt.Tooltip("intensity:Q", title="gCO2/kWh")])
    if highlight:
        band = alt.Chart(pd.DataFrame({"s": [highlight[0]], "e": [highlight[1]]})).mark_rect(
            opacity=0.25, color=AMBER).encode(x="s:T", x2="e:T")
        return (band + area).properties(height=height)
    return area.properties(height=height)


def gantt_chart(rows, ts):
    recs = []
    for r in rows:
        for plan, key in (("Baseline", "baseline_start"), ("CarbonShift", "optimised_start")):
            s = r[key]
            recs.append({"job": r["job"], "plan": plan, "start": ts[s],
                         "end": ts[s] + pd.Timedelta(hours=r["duration_slots"] * SLOT_HOURS)})
    data = pd.DataFrame(recs)
    return alt.Chart(data).mark_bar(cornerRadius=3).encode(
        x=alt.X("start:T", title=None), x2="end:T",
        y=alt.Y("job:N", title=None, sort=None), yOffset="plan:N",
        color=alt.Color("plan:N", title=None,
                        scale=alt.Scale(domain=["Baseline", "CarbonShift"], range=[RED, GREEN])),
        tooltip=["job:N", "plan:N", alt.Tooltip("start:T", title="Start"), alt.Tooltip("end:T", title="End")],
    ).properties(height=max(180, 38 * len(rows)))


def comparison_chart(rows):
    recs = []
    for r in rows:
        recs.append({"job": r["job"], "plan": "Baseline", "kg": r["baseline_kg"]})
        recs.append({"job": r["job"], "plan": "CarbonShift", "kg": r["optimised_kg"]})
    return alt.Chart(pd.DataFrame(recs)).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        x=alt.X("job:N", title=None, sort=None), xOffset="plan:N",
        y=alt.Y("kg:Q", title="kg CO2"),
        color=alt.Color("plan:N", title=None,
                        scale=alt.Scale(domain=["Baseline", "CarbonShift"], range=[RED, GREEN])),
        tooltip=["job:N", "plan:N", alt.Tooltip("kg:Q", format=".2f")]).properties(height=260)


def savings_history_chart(runs: pd.DataFrame):
    d = runs.sort_values("id").copy()
    d["run"] = "#" + d["id"].astype(str)
    return alt.Chart(d).mark_bar(color=GREEN, cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        x=alt.X("run:N", title=None, sort=None), y=alt.Y("saved_kg:Q", title="kg CO2 saved"),
        tooltip=["created_at", alt.Tooltip("saved_kg:Q", format=".2f"), alt.Tooltip("saved_pct:Q", format=".1f")]
    ).properties(height=260)
