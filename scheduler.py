"""Carbon-aware scheduling: OR-Tools CP-SAT (optimal) with a greedy fallback.

Each job picks ONE start slot inside [earliest, deadline]; total site power may be capped.
Objective: minimise total gCO2.
"""
from dataclasses import dataclass
from typing import Optional

try:
    from ortools.sat.python import cp_model
    HAS_ORTOOLS = True
except Exception:  # not installed / unsupported platform
    HAS_ORTOOLS = False


class InfeasibleError(ValueError):
    pass


@dataclass
class Job:
    name: str
    power_kw: float
    duration_slots: int          # half-hour slots
    earliest_slot: int = 0
    deadline_slot: int = 47      # last slot index the job may occupy (inclusive)


def feasible_starts(job: Job, n_slots: int) -> list:
    last_end = min(job.deadline_slot, n_slots - 1)
    last_start = last_end - job.duration_slots + 1
    return list(range(max(0, job.earliest_slot), last_start + 1))


def window_cost_g(job: Job, start: int, intensity) -> int:
    """gCO2 for the job starting at `start` (power_kw * 0.5h * gCO2/kWh, summed)."""
    return round(sum(intensity[start:start + job.duration_slots]) * job.power_kw * 0.5)


def best_start(job: Job, intensity) -> int:
    starts = feasible_starts(job, len(intensity))
    if not starts:
        raise InfeasibleError(f"Job '{job.name}' cannot fit between its earliest time and deadline")
    return min(starts, key=lambda s: (sum(intensity[s:s + job.duration_slots]), s))


def load_profile(jobs, starts: dict, n_slots: int) -> list:
    load = [0.0] * n_slots
    for j in jobs:
        s = starts[j.name]
        for t in range(s, min(n_slots, s + j.duration_slots)):
            load[t] += j.power_kw
    return load


def schedule_greedy(jobs, intensity, capacity_kw: Optional[float] = None) -> dict:
    n = len(intensity)
    load = [0.0] * n
    plan = {}
    order = sorted(jobs, key=lambda j: (len(feasible_starts(j, n)), -j.power_kw * j.duration_slots))
    for j in order:
        starts = feasible_starts(j, n)
        if not starts:
            raise InfeasibleError(f"Job '{j.name}' cannot fit between its earliest time and deadline")
        ok = [s for s in starts if capacity_kw is None or
              all(load[t] + j.power_kw <= capacity_kw + 1e-9 for t in range(s, s + j.duration_slots))]
        if not ok:
            raise InfeasibleError(f"No capacity-feasible slot for '{j.name}'. Raise the capacity or relax deadlines.")
        s = min(ok, key=lambda x: (sum(intensity[x:x + j.duration_slots]), x))
        plan[j.name] = s
        for t in range(s, s + j.duration_slots):
            load[t] += j.power_kw
    return plan


def schedule_asap(jobs, n_slots: int, capacity_kw: Optional[float] = None) -> dict:
    """Baseline: each job starts as early as it can (respecting the power cap), ignoring carbon."""
    load = [0.0] * n_slots
    plan = {}
    for j in jobs:
        starts = feasible_starts(j, n_slots)
        if not starts:
            raise InfeasibleError(f"Job '{j.name}' cannot fit between its earliest time and deadline")
        for s in starts:
            if capacity_kw is None or all(load[t] + j.power_kw <= capacity_kw + 1e-9
                                          for t in range(s, s + j.duration_slots)):
                plan[j.name] = s
                for t in range(s, s + j.duration_slots):
                    load[t] += j.power_kw
                break
        else:
            raise InfeasibleError(f"No capacity-feasible slot for '{j.name}'")
    return plan


def schedule_cpsat(jobs, intensity, capacity_kw: Optional[float] = None, time_limit_s: float = 10.0) -> dict:
    if not HAS_ORTOOLS:
        raise RuntimeError("ortools is not installed")
    n = len(intensity)
    m = cp_model.CpModel()
    x, cost = {}, {}
    for j in jobs:
        starts = feasible_starts(j, n)
        if not starts:
            raise InfeasibleError(f"Job '{j.name}' cannot fit between its earliest time and deadline")
        for s in starts:
            x[j.name, s] = m.NewBoolVar(f"x_{j.name}_{s}")
            cost[j.name, s] = window_cost_g(j, s, intensity)
        m.AddExactlyOne(x[j.name, s] for s in starts)
    if capacity_kw is not None:
        cap = int(round(capacity_kw * 10))
        by_name = {j.name: j for j in jobs}
        for t in range(n):
            terms = [int(round(by_name[nm].power_kw * 10)) * var
                     for (nm, s), var in x.items() if s <= t < s + by_name[nm].duration_slots]
            if terms:
                m.Add(sum(terms) <= cap)
    m.Minimize(sum(cost[k] * v for k, v in x.items()))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_s
    status = solver.Solve(m)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise InfeasibleError("No schedule satisfies the deadlines and capacity limit. Raise capacity or relax deadlines.")
    plan = {}
    for (nm, s), var in x.items():
        if solver.Value(var):
            plan[nm] = s
    return plan


def schedule(jobs, intensity, capacity_kw: Optional[float] = None, method: str = "auto"):
    """Return (plan {job name: start slot}, solver name used)."""
    intensity = list(intensity)
    if method in ("auto", "cpsat") and HAS_ORTOOLS:
        return schedule_cpsat(jobs, intensity, capacity_kw), "OR-Tools CP-SAT"
    if method == "cpsat" and not HAS_ORTOOLS:
        raise RuntimeError("OR-Tools is not installed on this machine")
    return schedule_greedy(jobs, intensity, capacity_kw), "Greedy"
