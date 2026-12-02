import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from traction.model import Corridor, Train, solve                       # noqa: E402
from traction.scenarios import (                                        # noqa: E402
    TrainKind, build_kinds, departures, load_config, train_power_mw,
)


def scalar_radial_voltage(corr: Corridor, x_km: float, s_mva: complex) -> complex:
    """Independent check: one train on a radial line fed from TSS A only."""
    z = corr.z_source_a + corr.z_per_km * x_km
    v = complex(corr.e_source_kv)
    for _ in range(500):
        i = np.conj(s_mva / v)
        v = corr.e_source_kv - z * i
    return v


def test_no_load_gives_source_voltage_everywhere():
    corr = Corridor()
    res = solve(corr, [])
    assert res.converged
    assert np.allclose(res.v_abs_kv, corr.e_source_kv)


def test_single_train_matches_independent_radial_solution():
    corr = Corridor(sp_closed=False)           # SP open -> radial from TSS A
    train = Train("T", "emu", 10.0, 3.0, 0.9)
    res = solve(corr, [train])
    expected = scalar_radial_voltage(corr, 10.0, train.s_mva)
    got = res.voltage_kv[res.train_nodes[0]]
    assert res.converged
    assert abs(got - expected) < 1e-6


def test_power_balance():
    corr = Corridor()
    trains = [Train("a", "emu", 8.0, 3.0), Train("b", "freight", 31.0, 6.0, 0.95),
              Train("c", "express", 44.0, 4.5, 0.95)]
    res = solve(corr, trains)
    assert res.converged
    assert res.p_loss_mw > 0
    assert res.p_in_mw == pytest.approx(res.p_load_mw + res.p_loss_mw)


def test_symmetry_at_midpoint():
    corr = Corridor(sp_closed=True)
    res = solve(corr, [Train("mid", "freight", corr.length_km / 2, 6.0, 0.95)])
    # not exactly equal: the train and the SP are kept 1 m apart to avoid a zero-length branch
    assert res.s_tss_a_mva == pytest.approx(res.s_tss_b_mva, rel=1e-3)


def test_bridging_reduces_voltage_drop():
    train = [Train("mid", "freight", 25.0, 6.0, 0.95)]
    v_bridged = solve(Corridor(sp_closed=True), train).train_voltages_kv()[0]
    v_isolated = solve(Corridor(sp_closed=False), train).train_voltages_kv()[0]
    assert v_bridged > v_isolated


def test_capacitor_raises_voltage_under_load():
    train = [Train("t", "freight", 25.0, 6.0, 0.9)]
    v0 = solve(Corridor(sp_cap_mvar=0.0), train).train_voltages_kv()[0]
    v1 = solve(Corridor(sp_cap_mvar=4.0), train).train_voltages_kv()[0]
    assert v1 > v0


def test_voltage_collapse_is_reported_not_hidden():
    corr = Corridor(sp_closed=False)
    res = solve(corr, [Train("huge", "freight", 40.0, 30.0, 0.9)])
    assert not res.converged


def test_power_profile_follows_station_stops():
    emu = TrainKind("emu", p_max_mw=3.0, cruise_frac=0.45, speed_kmph=55,
                    pf=0.9, stops_at_stations=True, accel_len_km=1.5, coast_len_km=1.0)
    stations = [10.0]
    assert train_power_mw(emu, 10.5, +1, stations) == 3.0     # just after the stop
    assert train_power_mw(emu, 9.5, +1, stations) == 0.0      # coasting in
    assert train_power_mw(emu, 20.0, +1, stations) == pytest.approx(1.35)
    assert train_power_mw(emu, 9.5, -1, stations) == 3.0      # other direction: accelerating
    through = TrainKind("exp", 4.5, 0.7, 90, 0.95, stops_at_stations=False)
    assert train_power_mw(through, 10.2, +1, stations) == pytest.approx(3.15)


def test_departures_are_regular():
    d = departures(headway_min=20, offset_min=5, t_start=0, t_end=100)
    gaps = np.diff([x for x in d if x >= 0])
    assert np.allclose(gaps, 20)


def test_config_loads_and_has_expected_kinds():
    cfg = load_config(ROOT / "config" / "parameters.json")
    assert set(build_kinds(cfg)) == {"emu", "express", "freight"}
