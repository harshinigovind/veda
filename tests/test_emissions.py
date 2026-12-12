import pytest
from backend.emissions import job_emissions_kg, cleanest_window, equivalents, load_intensity


def test_basic_emissions():
    # 2 kW * 0.5h = 1 kWh per slot; 2 slots at 100 g/kWh = 200 g = 0.2 kg
    assert job_emissions_kg(2, 0, 2, [100, 100, 500]) == pytest.approx(0.2)


def test_overrun_raises():
    with pytest.raises(ValueError):
        job_emissions_kg(1, 3, 2, [1, 2, 3, 4])


def test_cleanest_window():
    assert cleanest_window([5, 5, 1, 1, 5], 2) == (2, 1.0)


def test_equivalents_positive():
    assert equivalents(21)["tree_years"] == pytest.approx(1.0)


def test_sample_data_loads():
    df = load_intensity()
    assert {"timestamp", "intensity"} <= set(df.columns) and len(df) >= 96
