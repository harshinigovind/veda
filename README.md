# CarbonShift

Carbon-aware workload scheduling. CarbonShift moves flexible compute jobs into the
lowest-carbon grid hours before their deadlines and shows the CO2 saved.

## Features
- **Overview**: grid intensity chart, cleanest/dirtiest windows, best start time by job length
- **Scheduler**: edit jobs in a table, upload a CSV, or generate demo jobs; optional site power cap;
  OR-Tools CP-SAT optimiser (greedy fallback); Gantt chart, per-job comparison, CSV export
- **Reports**: cumulative savings, car-km / tree-year equivalents, downloadable summary
- **History**: saved runs in SQLite, drill-down, delete, CSV export
- **Assistant**: answers about your grid and results (built-in, or Gemini/OpenAI with an API key)
- **Live data**: toggle in the sidebar for the free UK Carbon Intensity API (falls back to sample data)

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```
If `ortools` fails to install on your machine, delete that line from requirements.txt;
the app then uses the greedy scheduler.

## Test
```bash
pytest
```

## Deploy (Streamlit Community Cloud)
Push to GitHub, create an app at share.streamlit.io with main file `app.py`.
Optional AI assistant: App settings > Secrets, paste the contents of `.streamlit/secrets.toml.example`
and fill in a key.

## Notes
- `data/uk_carbon_intensity.csv` is synthetic sample data. Same columns (`timestamp,intensity`) for your own.
- Jobs CSV columns: `name,power_kw,duration_h,earliest_h,deadline_h` (hours from the start of the window).
- Saved history lives in a local SQLite file, which resets when Streamlit Cloud restarts the app.
