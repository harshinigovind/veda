"""History page: saved runs, drill-down, delete."""
import streamlit as st
from backend.database import list_runs, get_run_details, delete_run, clear_runs


def render(ctx):
    st.title("History")
    runs = list_runs()
    if runs.empty:
        st.info("Nothing saved yet. Run the Scheduler and click **Save this run to History**.")
        return
    st.dataframe(runs.rename(columns={"created_at": "When (UTC)", "n_jobs": "Jobs", "baseline_kg": "Baseline kg",
                                      "optimised_kg": "CarbonShift kg", "saved_kg": "Saved kg", "saved_pct": "Saved %",
                                      "capacity_kw": "Cap kW"}).round(2), width="stretch", hide_index=True)
    st.download_button("Download history (CSV)", runs.to_csv(index=False), "carbonshift_history.csv", "text/csv")

    st.subheader("Run details")
    pick = st.selectbox("Run", runs["id"].tolist(), format_func=lambda i: f"#{i}")
    st.dataframe(get_run_details(int(pick)), width="stretch", hide_index=True)
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Delete this run", width="stretch"):
            delete_run(int(pick))
            st.rerun()
    with c2:
        if st.button("Clear all history", width="stretch"):
            clear_runs()
            st.rerun()
    st.caption("On Streamlit Cloud, saved history resets when the app restarts. Download the CSV to keep a copy.")
