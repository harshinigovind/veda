"""App shell: sidebar navigation, global settings, and the Overview page."""
from pathlib import Path
import pandas as pd
import streamlit as st
from backend.emissions import get_intensity, grid_summary, cleanest_window, SLOT_HOURS
from backend.scheduler import HAS_ORTOOLS
from frontend.components import load_css, hero, metric_card, intensity_chart

LOGO = Path(__file__).resolve().parent.parent / "assets" / "logo.png"
PAGES = ["Overview", "Scheduler", "Reports", "History", "Assistant"]


@st.cache_data(ttl=900, show_spinner="Loading carbon data...")
def _load(source: str, hours: int):
    return get_intensity(source, hours)


def sidebar_settings():
    sb = st.sidebar
    if LOGO.exists():
        sb.image(str(LOGO), width=56)
    sb.markdown("### CarbonShift")
    page = sb.radio("Navigate", PAGES, label_visibility="collapsed")
    sb.divider()
    sb.markdown("**Settings**")
    live = sb.toggle("Live UK grid data", value=False,
                     help="Uses the free UK Carbon Intensity API (next 48h forecast). Falls back to sample data if unreachable.")
    max_h = 48 if live else 168
    hours = sb.slider("Planning window (hours)", 12, max_h, 48, step=6)
    limit = sb.toggle("Limit site power", value=False, help="Cap total kW running at the same time.")
    capacity = sb.number_input("Max concurrent power (kW)", 1.0, 10000.0, 40.0, step=5.0) if limit else None
    methods = {"Auto (best available)": "auto", "OR-Tools CP-SAT (optimal)": "cpsat", "Greedy (fast)": "greedy"}
    choice = sb.selectbox("Scheduler", list(methods))
    if not HAS_ORTOOLS:
        sb.caption("OR-Tools not installed, using the greedy scheduler.")
    return page, {"source": "live" if live else "sample", "hours": hours,
                  "capacity_kw": capacity, "method": methods[choice]}


def render_overview(ctx):
    df, s = ctx["df"], ctx["settings"]
    hero("CarbonShift", "Shift flexible compute into the greenest hours.")
    g = grid_summary(df, 2)
    c = st.columns(4)
    with c[0]: metric_card("Now", f"{g['now']:.0f}", "gCO2/kWh")
    with c[1]: metric_card("Average", f"{g['mean']:.0f}", f"over next {s['hours']}h")
    with c[2]: metric_card("Cleanest 2h", f"{g['cleanest_avg']:.0f}", f"from {g['cleanest_start']:%a %H:%M}")
    with c[3]: metric_card("Dirtiest 2h", f"{g['dirtiest_avg']:.0f}", f"from {g['dirtiest_start']:%a %H:%M}", warn=True)

    st.subheader("Grid carbon intensity")
    st.altair_chart(intensity_chart(df, (g["cleanest_start"], g["cleanest_end"])), width="stretch")
    st.caption("The amber band marks the cleanest 2-hour window.")

    st.subheader("Best start time by job length")
    vals, rows = df["intensity"].tolist(), []
    for h in (1, 2, 4, 6):
        n = int(h / SLOT_HOURS)
        if n <= len(vals):
            s0, avg = cleanest_window(vals, n)
            rows.append({"Job length": f"{h}h", "Best start": df['timestamp'][s0].strftime("%a %d %b %H:%M"),
                         "Avg gCO2/kWh": round(avg), "vs overall average": f"{(avg / g['mean'] - 1) * 100:+.0f}%"})
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    res = st.session_state.get("result")
    if res:
        st.subheader("Latest schedule")
        a, b, d = st.columns(3)
        with a: metric_card("Baseline", f"{res['baseline_kg']:.1f} kg", "run as early as possible")
        with b: metric_card("CarbonShift", f"{res['optimised_kg']:.1f} kg", res["method"])
        with d: metric_card("Saved", f"{res['saved_pct']:.1f}%", f"{res['saved_kg']:.1f} kg CO2")
    else:
        st.info("Open the **Scheduler** page to plan your jobs and see the savings.")


def render():
    load_css()
    page, settings = sidebar_settings()
    df, note = _load(settings["source"], settings["hours"])
    st.sidebar.caption(note)
    ctx = {"df": df, "settings": settings, "note": note}
    if page == "Overview":
        render_overview(ctx)
    elif page == "Scheduler":
        from frontend import scheduler_page
        scheduler_page.render(ctx)
    elif page == "Reports":
        from frontend import reports_page
        reports_page.render(ctx)
    elif page == "History":
        from frontend import history_page
        history_page.render(ctx)
    else:
        from frontend import assistant_page
        assistant_page.render(ctx)
