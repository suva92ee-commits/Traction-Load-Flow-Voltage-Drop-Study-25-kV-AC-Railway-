"""
Train movement and time-stepped simulation on top of the load flow solver.

Trains run at a constant average speed through the section. Their power draw
depends on where they are: full power just after a station stop, nothing while
coasting into a stop, and a fraction of full power otherwise. Regenerative
braking is ignored (conservative for voltage, pessimistic for energy).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd

from .model import Corridor, Train, solve


@dataclass
class TrainKind:
    name: str
    p_max_mw: float
    cruise_frac: float
    speed_kmph: float
    pf: float
    stops_at_stations: bool
    accel_len_km: float = 1.5
    coast_len_km: float = 1.0


def load_config(path: str | Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def build_kinds(cfg: dict) -> Dict[str, TrainKind]:
    return {name: TrainKind(name=name, **vals) for name, vals in cfg["train_kinds"].items()}


def build_corridor(cfg: dict, length_km: float | None = None, sp_closed: bool = True,
                   sp_cap_mvar: float = 0.0, e_source_kv: float | None = None) -> Corridor:
    c = cfg["corridor"]
    return Corridor(
        length_km=length_km if length_km is not None else c["length_km"],
        z_per_km=complex(c["r_ohm_per_km"], c["x_ohm_per_km"]),
        e_source_kv=e_source_kv if e_source_kv is not None else c["e_source_kv"],
        z_source_a=complex(c["tss_r_ohm"], c["tss_x_ohm"]),
        z_source_b=complex(c["tss_r_ohm"], c["tss_x_ohm"]),
        sp_closed=sp_closed,
        sp_cap_mvar=sp_cap_mvar,
    )


def train_power_mw(kind: TrainKind, x_km: float, direction: int, station_km: List[float]) -> float:
    """Power drawn by a train at chainage x. direction: +1 = A->B, -1 = B->A."""
    p = kind.cruise_frac * kind.p_max_mw
    if not kind.stops_at_stations:
        return p
    for s in station_km:
        travelled_past = (x_km - s) * direction       # distance beyond the station
        if 0.0 <= travelled_past < kind.accel_len_km:
            return kind.p_max_mw                      # accelerating away
        approach = -travelled_past                    # distance still to go to the station
        if 0.0 < approach < kind.coast_len_km:
            return 0.0                                # coasting / braking into the stop
    return p


def departures(headway_min: float, offset_min: float, t_start: float, t_end: float) -> List[float]:
    """Departure times (minutes) of a regular service, offset within the headway."""
    if headway_min <= 0:
        return []
    first = offset_min - np.ceil((offset_min - t_start) / headway_min) * headway_min
    times = []
    t = first
    while t <= t_end:
        times.append(float(t))
        t += headway_min
    return times


def trains_at(t_min: float, corridor: Corridor, kinds: Dict[str, TrainKind],
              headways: Dict[str, float], station_frac: List[float],
              kind_order: List[str]) -> List[Train]:
    """List of trains inside the section at time t (minutes)."""
    L = corridor.length_km
    stations = [f * L for f in station_frac]
    out: List[Train] = []
    for k_idx, name in enumerate(kind_order):
        kind = kinds[name]
        hw = headways.get(name, 0)
        if not hw:
            continue
        run_time = L / kind.speed_kmph * 60.0
        for d_idx, direction in enumerate((+1, -1)):
            # deterministic stagger so services do not all bunch together
            offset = (k_idx * 3.0 + d_idx * hw / 2.0) % hw
            for dep in departures(hw, offset, t_min - run_time, t_min):
                elapsed = t_min - dep
                if elapsed < 0 or elapsed > run_time:
                    continue
                run_km = elapsed * kind.speed_kmph / 60.0
                x = run_km if direction == 1 else L - run_km
                p = train_power_mw(kind, x, direction, stations)
                tag = "dn" if direction == 1 else "up"
                out.append(Train(train_id=f"{name}_{tag}_{dep:.1f}", kind=name,
                                 position_km=x, p_mw=p, pf=kind.pf))
    return out


def simulate(cfg: dict, corridor: Corridor, headways: Dict[str, float],
             duration_min: float | None = None, dt_s: float | None = None):
    """Run the time-stepped study. Returns (timeseries, worst_snapshot)."""
    kinds = build_kinds(cfg)
    sim = cfg["simulation"]
    duration = duration_min if duration_min is not None else sim["duration_min"]
    dt = (dt_s if dt_s is not None else sim["time_step_s"]) / 60.0
    station_frac = cfg["corridor"]["station_fractions"]
    kind_order = list(kinds.keys())
    rating = cfg["corridor"]["tss_rating_mva"]

    rows = []
    worst = None
    for t in np.arange(0.0, duration + 1e-9, dt):
        trains = trains_at(t, corridor, kinds, headways, station_frac, kind_order)
        res = solve(corridor, trains)
        tv = res.train_voltages_kv()
        if len(tv):
            k = int(np.argmin(tv))
            v_min = float(tv[k])
            v_min_x = float(res.chainage_km[res.train_nodes[k]])
        else:
            v_min = float(res.v_abs_kv.min())
            v_min_x = float(res.chainage_km[int(np.argmin(res.v_abs_kv))])
        rows.append({
            "time_min": round(float(t), 3),
            "n_trains": len(trains),
            "load_mw": res.p_load_mw,
            "v_min_kv": v_min,
            "v_min_chainage_km": v_min_x,
            "v_max_kv": float(res.v_abs_kv.max()),
            "s_tss_a_mva": res.s_tss_a_mva,
            "s_tss_b_mva": res.s_tss_b_mva,
            "tss_max_loading_pct": 100.0 * max(res.s_tss_a_mva, res.s_tss_b_mva) / rating,
            "loss_mw": res.p_loss_mw,
            "converged": res.converged,
        })
        if worst is None or v_min < worst["v_min"]:
            worst = {"v_min": v_min, "time_min": float(t), "result": res, "trains": trains}
    return pd.DataFrame(rows), worst


def summarise(ts: pd.DataFrame, cfg: dict, dt_s: float | None = None) -> dict:
    """Headline numbers for one simulated scenario.

    Time steps where the load flow has no solution (voltage collapse with
    constant-power trains) are counted as limit violations and reported
    separately; they are left out of the voltage / loss statistics because the
    numbers returned by a diverged iteration mean nothing.
    """
    lim = cfg["limits"]
    dt_h = ((dt_s if dt_s is not None else cfg["simulation"]["time_step_s"]) / 3600.0)
    ok = ts[ts["converged"]]
    n_all = len(ts)
    n_bad = n_all - len(ok)

    def pct_below(limit: float) -> float:
        below = int((ok["v_min_kv"] < limit).sum()) + n_bad
        return round(100.0 * below / n_all, 1)

    if len(ok):
        energy_loss = float(ok["loss_mw"].sum() * dt_h)
        energy_in = float((ok["load_mw"] + ok["loss_mw"]).sum() * dt_h)
        loss_pct = round(100.0 * energy_loss / energy_in, 2) if energy_in > 0 else 0.0
        stats = {
            "min_voltage_kv": round(float(ok["v_min_kv"].min()), 2),
            "max_voltage_kv": round(float(ok["v_max_kv"].max()), 2),
            "p5_voltage_kv": round(float(ok["v_min_kv"].quantile(0.05)), 2),
            "max_tss_loading_pct": round(float(ok["tss_max_loading_pct"].max()), 1),
            "energy_loss_pct": loss_pct,
        }
    else:
        stats = {"min_voltage_kv": float("nan"), "max_voltage_kv": float("nan"),
                 "p5_voltage_kv": float("nan"),
                 "max_tss_loading_pct": float("nan"), "energy_loss_pct": float("nan")}
    return {
        **stats,
        "mean_load_mw": round(float(ts["load_mw"].mean()), 2),
        "peak_load_mw": round(float(ts["load_mw"].max()), 2),
        "pct_time_below_19kv": pct_below(lim["umin1_kv"]),
        "pct_time_below_17_5kv": pct_below(lim["umin2_kv"]),
        "no_solution_steps": n_bad,
        "solved_all_steps": n_bad == 0,
    }
