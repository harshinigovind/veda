import pytest
from backend.scheduler import Job, best_start, schedule_greedy, schedule, load_profile, InfeasibleError, HAS_ORTOOLS
from backend.simulation import generate_jobs_df, jobs_from_df, run_simulation


def test_picks_lowest_window():
    assert best_start(Job("a", 1, 2, 0, 5), [300, 300, 50, 50, 300, 300]) == 2


def test_respects_deadline():
    assert best_start(Job("a", 1, 2, 0, 2), [300, 300, 300, 50, 50, 50]) == 0


def test_infeasible_raises():
    with pytest.raises(InfeasibleError):
        best_start(Job("a", 1, 5, 0, 2), [1] * 10)


def test_capacity_respected_greedy():
    intensity = [300, 300, 50, 50, 50, 50, 300, 300]
    jobs = [Job("a", 6, 2, 0, 7), Job("b", 6, 2, 0, 7)]
    plan = schedule_greedy(jobs, intensity, capacity_kw=10)
    assert max(load_profile(jobs, plan, 8)) <= 10


def test_capacity_infeasible():
    jobs = [Job("a", 6, 4, 0, 3), Job("b", 6, 4, 0, 3)]
    with pytest.raises(InfeasibleError):
        schedule_greedy(jobs, [100] * 4, capacity_kw=10)


def test_never_worse_than_baseline():
    intensity = [200 + (i * 37) % 150 for i in range(96)]
    jobs = jobs_from_df(generate_jobs_df(20, 48, seed=1), 96)
    for method in ("greedy", "auto"):
        res = run_simulation(jobs, intensity, method=method)
        assert res["optimised_kg"] <= res["baseline_kg"] + 1e-9


@pytest.mark.skipif(not HAS_ORTOOLS, reason="ortools not installed")
def test_cpsat_matches_or_beats_greedy():
    intensity = [200 + (i * 37) % 150 for i in range(96)]
    jobs = jobs_from_df(generate_jobs_df(12, 48, seed=3), 96)
    g = run_simulation(jobs, intensity, capacity_kw=40, method="greedy")
    c = run_simulation(jobs, intensity, capacity_kw=40, method="cpsat")
    assert c["optimised_kg"] <= g["optimised_kg"] + 1e-6
    assert c["peak_kw_optimised"] <= 40 + 1e-9


def test_job_table_validation():
    df = generate_jobs_df(2, 48)
    df.loc[0, "deadline_h"] = df.loc[0, "earliest_h"] + 0.5
    df.loc[0, "duration_h"] = 3
    with pytest.raises(ValueError):
        jobs_from_df(df, 96)


def test_capped_savings_not_negative():
    intensity = [200 + (i * 37) % 150 for i in range(96)]
    jobs = jobs_from_df(generate_jobs_df(10, 48, seed=5), 96)
    for method in ("greedy", "auto"):
        res = run_simulation(jobs, intensity, capacity_kw=50, method=method)
        assert res["saved_kg"] >= -1e-9
        assert res["peak_kw_baseline"] <= 50 + 1e-9
