"""Job tables <-> Job objects, random demo jobs, and baseline-vs-optimised comparison."""
import math
import random
import pandas as pd
from .scheduler import Job, schedule, schedule_asap, schedule_greedy, load_profile, feasible_starts, InfeasibleError
from .emissions import job_emissions_kg, SLOT_HOURS

JOB_COLUMNS = ["name", "power_kw", "duration_h", "earliest_h", "deadline_h"]


def generate_jobs_df(n: int, horizon_h: float, seed: int = 42) -> pd.DataFrame:
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        dur = rng.choice([1, 1.5, 2, 3, 4])
        earliest = rng.choice([0, 0, 1, 2, 3])
        deadline = min(horizon_h, earliest + dur + rng.choice([6, 8, 12, 16, 24]))
        rows.append({"name": f"job-{i+1}", "power_kw": round(rng.uniform(1, 20), 1),
                     "duration_h": dur, "earliest_h": earliest, "deadline_h": deadline})
    return pd.DataFrame(rows, columns=JOB_COLUMNS)


def jobs_from_df(df: pd.DataFrame, n_slots: int) -> list:
    """Validate a job table (hours from the start of the window) and convert to Job objects."""
    missing = [c for c in JOB_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {', '.join(missing)}")
    df = df.dropna(how="all")
    if df.empty:
        raise ValueError("Add at least one job.")
    if df[JOB_COLUMNS].isna().any().any():
        raise ValueError("Every job needs all five values filled in.")
    names = df["name"].astype(str).str.strip()
    if (names == "").any() or names.duplicated().any():
        raise ValueError("Job names must be unique and not empty.")
    horizon_h = n_slots * SLOT_HOURS
    jobs = []
    for nm, (_, r) in zip(names, df.iterrows()):
        if r.power_kw <= 0 or r.duration_h <= 0:
            raise ValueError(f"'{nm}': power and duration must be above 0.")
        if r.earliest_h < 0 or r.deadline_h > horizon_h:
            raise ValueError(f"'{nm}': times must be between 0 and {horizon_h:g} hours.")
        j = Job(nm, float(r.power_kw), max(1, math.ceil(r.duration_h / SLOT_HOURS - 1e-9)),
                int(round(r.earliest_h / SLOT_HOURS)), int(round(r.deadline_h / SLOT_HOURS)) - 1)
        if not feasible_starts(j, n_slots):
            raise ValueError(f"'{nm}': deadline is too soon for its duration.")
        jobs.append(j)
    return jobs


def run_simulation(jobs: list, intensity, capacity_kw=None, method="auto") -> dict:
    intensity = list(intensity)
    n = len(intensity)
    plan, used = schedule(jobs, intensity, capacity_kw, method)
    try:  # fair baseline: run as early as possible, still respecting the power cap
        base_starts = schedule_asap(jobs, n, capacity_kw)
    except InfeasibleError:
        try:  # carbon-blind but capacity-feasible packing
            base_starts = schedule_greedy(jobs, [1.0] * n, capacity_kw)
        except InfeasibleError:
            base_starts = {j.name: j.earliest_slot for j in jobs}
    cost = lambda st: sum(job_emissions_kg(j.power_kw, st[j.name], j.duration_slots, intensity) for j in jobs)
    if cost(plan) > cost(base_starts) and max(load_profile(jobs, base_starts, n)) <= (capacity_kw or 1e18) + 1e-9:
        plan, used = dict(base_starts), used + " (baseline already optimal)"
    rows, base_total, opt_total = [], 0.0, 0.0
    for j in jobs:
        base = job_emissions_kg(j.power_kw, base_starts[j.name], j.duration_slots, intensity)
        opt = job_emissions_kg(j.power_kw, plan[j.name], j.duration_slots, intensity)
        base_total += base
        opt_total += opt
        rows.append({"job": j.name, "power_kw": j.power_kw, "duration_slots": j.duration_slots,
                     "baseline_start": base_starts[j.name], "optimised_start": plan[j.name],
                     "baseline_kg": round(base, 3), "optimised_kg": round(opt, 3),
                     "saved_kg": round(base - opt, 3)})
    saved = base_total - opt_total
    return {"rows": rows, "baseline_kg": base_total, "optimised_kg": opt_total, "saved_kg": saved,
            "saved_pct": (saved / base_total * 100) if base_total else 0.0,
            "method": used, "capacity_kw": capacity_kw,
            "peak_kw_baseline": max(load_profile(jobs, base_starts, n)),
            "peak_kw_optimised": max(load_profile(jobs, plan, n))}
