"""Scheduler page: edit/upload/generate jobs, run the optimiser, inspect results."""
import pandas as pd
import streamlit as st
from backend.simulation import generate_jobs_df, jobs_from_df, run_simulation, JOB_COLUMNS
from backend.scheduler import InfeasibleError
from backend.emissions import equivalents
from backend.database import save_run
from frontend.components import metric_card, gantt_chart, comparison_chart, intensity_chart


def _init_jobs(hours):
    if "jobs_df" not in st.session_state:
        st.session_state.jobs_df = generate_jobs_df(6, hours, seed=7)
        st.session_state.jobs_ver = 0


def render(ctx):
    df, s = ctx["df"], ctx["settings"]
    hours = len(df) * 0.5
    _init_jobs(hours)
    st.title("Scheduler")
    st.caption(f"Times are hours from the start of the window ({df['timestamp'][0]:%a %d %b %H:%M}). "
               f"Window length: {hours:g}h.")

    with st.expander("1. Your jobs", expanded=True):
        t1, t2, t3 = st.tabs(["Edit table", "Upload CSV", "Random demo"])
        with t2:
            st.download_button("Download CSV template", generate_jobs_df(3, hours).to_csv(index=False),
                               "jobs_template.csv", "text/csv")
            up = st.file_uploader("Upload jobs CSV", type="csv")
            if up is not None:
                sig = f"{up.name}-{up.size}"
                if st.session_state.get("last_upload") != sig:
                    try:
                        new = pd.read_csv(up)
                        miss = [c for c in JOB_COLUMNS if c not in new.columns]
                        if miss:
                            st.error(f"CSV is missing columns: {', '.join(miss)}")
                        else:
                            st.session_state.jobs_df = new[JOB_COLUMNS]
                            st.session_state.jobs_ver += 1
                            st.session_state.last_upload = sig
                            st.rerun()
                    except Exception as e:
                        st.error(f"Could not read that CSV: {e}")
        with t3:
            n = st.slider("Number of jobs", 1, 50, 10)
            seed = st.number_input("Random seed", value=42, step=1)
            if st.button("Generate demo jobs"):
                st.session_state.jobs_df = generate_jobs_df(n, hours, int(seed))
                st.session_state.jobs_ver += 1
                st.rerun()
        with t1:
            edited = st.data_editor(
                st.session_state.jobs_df, num_rows="dynamic", width="stretch", hide_index=True,
                key=f"editor_{st.session_state.jobs_ver}",
                column_config={
                    "name": st.column_config.TextColumn("Job name", required=True),
                    "power_kw": st.column_config.NumberColumn("Power (kW)", min_value=0.1, required=True),
                    "duration_h": st.column_config.NumberColumn("Duration (h)", min_value=0.5, step=0.5, required=True),
                    "earliest_h": st.column_config.NumberColumn("Earliest start (h)", min_value=0.0, step=0.5, required=True),
                    "deadline_h": st.column_config.NumberColumn("Must finish by (h)", min_value=0.5, step=0.5, required=True)})
            st.session_state.jobs_df = edited

    cap_txt = f"{s['capacity_kw']:g} kW cap" if s["capacity_kw"] else "no power cap"
    st.write(f"**2. Optimise** ({cap_txt}, {s['method']})")
    if st.button("Run CarbonShift", type="primary"):
        try:
            jobs = jobs_from_df(st.session_state.jobs_df, len(df))
            res = run_simulation(jobs, df["intensity"].tolist(), s["capacity_kw"], s["method"])
            res["ts"] = df["timestamp"].tolist()
            res["source"] = ctx["note"]
            st.session_state.result = res
            st.session_state.saved_id = None
        except (ValueError, InfeasibleError) as e:
            st.session_state.pop("result", None)
            st.error(str(e))
        except RuntimeError as e:
            st.error(str(e))

    res = st.session_state.get("result")
    if not res:
        return
    ts = res["ts"]
    st.divider()
    st.subheader("Results")
    a, b, c, d = st.columns(4)
    with a: metric_card("Baseline", f"{res['baseline_kg']:.1f} kg", "run as early as possible")
    with b: metric_card("CarbonShift", f"{res['optimised_kg']:.1f} kg", res["method"])
    with c: metric_card("Saved", f"{res['saved_pct']:.1f}%", f"{res['saved_kg']:.1f} kg CO2")
    eq = equivalents(res["saved_kg"])
    with d: metric_card("That's like", f"{eq['car_km']:.0f} km", f"not driven, or {eq['tree_years']:.1f} tree-years")
    if res["capacity_kw"]:
        st.caption(f"Peak load: {res['peak_kw_baseline']:.1f} kW baseline vs "
                   f"{res['peak_kw_optimised']:.1f} kW scheduled (cap {res['capacity_kw']:g} kW).")

    st.markdown("**Schedule: baseline vs CarbonShift**")
    st.altair_chart(gantt_chart(res["rows"], ts), width="stretch")
    st.markdown("**Grid intensity**")
    st.altair_chart(intensity_chart(pd.DataFrame({"timestamp": ts, "intensity": df["intensity"].tolist()}), height=180),
                    width="stretch")
    st.markdown("**Emissions per job**")
    st.altair_chart(comparison_chart(res["rows"]), width="stretch")

    table = pd.DataFrame([{
        "Job": r["job"], "Power kW": r["power_kw"], "Hours": r["duration_slots"] * 0.5,
        "Baseline start": ts[r["baseline_start"]].strftime("%a %H:%M"),
        "New start": ts[r["optimised_start"]].strftime("%a %H:%M"),
        "Baseline kg": r["baseline_kg"], "CarbonShift kg": r["optimised_kg"], "Saved kg": r["saved_kg"]}
        for r in res["rows"]])
    st.dataframe(table, width="stretch", hide_index=True)

    c1, c2 = st.columns(2)
    with c1:
        st.download_button("Download schedule (CSV)", table.to_csv(index=False), "carbonshift_schedule.csv",
                           "text/csv", width="stretch")
    with c2:
        if st.button("Save this run to History", width="stretch", disabled=bool(st.session_state.get("saved_id"))):
            st.session_state.saved_id = save_run(res, res.get("source", ""))
            st.rerun()
    if st.session_state.get("saved_id"):
        st.success(f"Saved as run #{st.session_state.saved_id}. See the History and Reports pages.")
