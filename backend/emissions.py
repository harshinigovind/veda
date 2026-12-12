"""Carbon-intensity data loading (sample CSV or live UK API) and emissions maths."""
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
import requests

SLOT_HOURS = 0.5  # all data is half-hourly
DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "uk_carbon_intensity.csv"
CARBON_API = "https://api.carbonintensity.org.uk/intensity"


def load_intensity(path=DATA_PATH, hours=None) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
    if hours:
        df = df.iloc[: int(hours / SLOT_HOURS)].reset_index(drop=True)
    return df


def fetch_live_uk_intensity(timeout=10) -> pd.DataFrame:
    """Next 48h half-hourly forecast from the free UK Carbon Intensity API (no key needed)."""
    now = datetime.now(timezone.utc)
    start = now.replace(minute=0 if now.minute < 30 else 30, second=0, microsecond=0)
    url = f"{CARBON_API}/{start:%Y-%m-%dT%H:%MZ}/fw48h"
    r = requests.get(url, timeout=timeout, headers={"Accept": "application/json"})
    r.raise_for_status()
    rows = []
    for d in r.json()["data"]:
        val = d["intensity"].get("forecast") or d["intensity"].get("actual")
        if val is None:
            continue
        ts = pd.to_datetime(d["from"], utc=True).tz_convert(None)
        rows.append({"timestamp": ts, "intensity": float(val)})
    if len(rows) < 4:
        raise ValueError("API returned too little data")
    return pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True)


def get_intensity(source="sample", hours=48):
    """Return (dataframe, note). Falls back to the sample CSV if the live API fails."""
    if source == "live":
        try:
            df = fetch_live_uk_intensity().iloc[: int(hours / SLOT_HOURS)].reset_index(drop=True)
            return df, "Live UK grid forecast (UK Carbon Intensity API, times in UTC)"
        except Exception as e:  # network down, API change, etc.
            return load_intensity(hours=hours), f"Live data unavailable ({type(e).__name__}); showing sample data instead."
    return load_intensity(hours=hours), "Sample data (synthetic, for demo)"


def job_emissions_kg(power_kw: float, start_slot: int, duration_slots: int, intensity) -> float:
    """kg CO2 for a job (intensity in gCO2/kWh)."""
    intensity = list(intensity)
    window = intensity[start_slot:start_slot + duration_slots]
    if len(window) < duration_slots:
        raise ValueError("Job runs past the end of the intensity data")
    return sum(g * power_kw * SLOT_HOURS for g in window) / 1000.0


def cleanest_window(intensity, duration_slots: int):
    """(start_slot, average gCO2/kWh) of the lowest-carbon contiguous window."""
    intensity = list(intensity)
    if duration_slots > len(intensity):
        raise ValueError("Window longer than data")
    best, best_sum = 0, float("inf")
    for s in range(len(intensity) - duration_slots + 1):
        tot = sum(intensity[s:s + duration_slots])
        if tot < best_sum:
            best, best_sum = s, tot
    return best, best_sum / duration_slots


def grid_summary(df: pd.DataFrame, window_hours=2) -> dict:
    vals = df["intensity"].tolist()
    n = int(window_hours / SLOT_HOURS)
    cs, cavg = cleanest_window(vals, n)
    worst, wsum = 0, -1.0
    for s in range(len(vals) - n + 1):
        tot = sum(vals[s:s + n])
        if tot > wsum:
            worst, wsum = s, tot
    ts = df["timestamp"]
    return {"now": vals[0], "mean": sum(vals) / len(vals), "min": min(vals), "max": max(vals),
            "cleanest_start": ts[cs], "cleanest_end": ts[cs] + pd.Timedelta(hours=window_hours), "cleanest_avg": cavg,
            "dirtiest_start": ts[worst], "dirtiest_avg": wsum / n, "window_hours": window_hours}


def equivalents(kg: float) -> dict:
    """Rough real-world equivalents (approximate averages)."""
    return {"tree_years": kg / 21.0, "car_km": kg / 0.17}
