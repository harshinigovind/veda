"""Reports page: cumulative savings across saved runs + downloadable summary."""
import streamlit as st
from backend.database import list_runs
from backend.emissions import equivalents
from frontend.components import metric_card, savings_history_chart


def render(ctx):
    st.title("Reports")
    runs = list_runs()
    if runs.empty:
        st.info("No saved runs yet. Run the Scheduler and click **Save this run to History**.")
        return
    total_saved, total_base = runs["saved_kg"].sum(), runs["baseline_kg"].sum()
    eq = equivalents(total_saved)
    c = st.columns(4)
    with c[0]: metric_card("Saved runs", f"{len(runs)}", "in history")
    with c[1]: metric_card("Total saved", f"{total_saved:.1f} kg", "CO2")
    with c[2]: metric_card("Average saving", f"{(total_saved / total_base * 100) if total_base else 0:.1f}%", "vs baseline")
    with c[3]: metric_card("Equivalent", f"{eq['car_km']:.0f} km", f"or {eq['tree_years']:.1f} tree-years")
    st.subheader("Savings per run")
    st.altair_chart(savings_history_chart(runs), width="stretch")
    st.caption("Equivalents are rough averages (about 0.17 kg CO2 per car km, 21 kg CO2 absorbed per tree per year).")

    summary = (f"# CarbonShift report\n\n- Runs: {len(runs)}\n- Baseline emissions: {total_base:.1f} kg CO2\n"
               f"- CarbonShift emissions: {runs['optimised_kg'].sum():.1f} kg CO2\n- Saved: {total_saved:.1f} kg CO2\n"
               f"- Approx. equivalent: {eq['car_km']:.0f} km of driving, or {eq['tree_years']:.1f} tree-years\n")
    st.download_button("Download summary (Markdown)", summary, "carbonshift_report.md", "text/markdown")
