"""
Load flow model for a single-phase 25 kV AC railway traction feeding section.

The section is fed from two traction substations (TSS), one at each end, with a
sectioning post (SP) in the middle. Trains are modelled as constant-power loads
and the network is solved with a fixed-point (current injection) iteration.

Units used throughout: kV, MVA, MW, MVAr, ohm, km, kA.
(kV / ohm gives kA, and kV x kA gives MVA, so no extra scaling factors are needed.)
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional

import numpy as np

V_RATED_KV = 25.0  # nominal catenary voltage, used to rate the shunt capacitor


@dataclass
class Train:
    """A train drawing constant real and reactive power at one chainage."""

    train_id: str
    kind: str
    position_km: float
    p_mw: float
    pf: float = 0.9

    @property
    def s_mva(self) -> complex:
        q = self.p_mw * math.tan(math.acos(self.pf))  # lagging
        return complex(self.p_mw, q)


@dataclass
class Corridor:
    """Electrical description of one feeding section (TSS A -> TSS B)."""

    length_km: float = 50.0
    z_per_km: complex = complex(0.20, 0.45)  # ohm/km, catenary + return circuit
    e_source_kv: float = 27.0                # no-load voltage at TSS secondary
    z_source_a: complex = complex(0.34, 3.40)  # ohm, grid + transformer (TSS A)
    z_source_b: complex = complex(0.34, 3.40)  # ohm, grid + transformer (TSS B)
    sp_closed: bool = True                   # True = bridged (double-end feed)
    sp_cap_mvar: float = 0.0                 # shunt capacitor at SP, rated at 25 kV

    @property
    def sp_position_km(self) -> float:
        return self.length_km / 2.0


@dataclass
class LoadFlowResult:
    converged: bool
    iterations: int
    labels: List[str]
    chainage_km: np.ndarray
    voltage_kv: np.ndarray          # complex node voltages
    s_tss_a_mva: float              # apparent power leaving TSS A bus
    s_tss_b_mva: float
    p_in_mw: float                  # real power taken from the two sources
    p_load_mw: float
    p_loss_mw: float                # feeder + source impedance losses
    train_nodes: List[int] = field(default_factory=list)

    @property
    def v_abs_kv(self) -> np.ndarray:
        return np.abs(self.voltage_kv)

    def train_voltages_kv(self) -> np.ndarray:
        if not self.train_nodes:
            return np.array([])
        return self.v_abs_kv[self.train_nodes]


_MIN_SEGMENT_KM = 1e-3  # 1 m, avoids singular branches when two nodes coincide


def solve(corridor: Corridor, trains: List[Train], tol: float = 1e-8,
          max_iter: int = 200) -> LoadFlowResult:
    """Solve the section for a given set of train positions."""
    L = corridor.length_km

    # --- build the node list, ordered by chainage -------------------------------
    nodes = [(0.0, "TSS_A", None), (corridor.sp_position_km, "SP", None), (L, "TSS_B", None)]
    for t in trains:
        x = min(max(t.position_km, _MIN_SEGMENT_KM), L - _MIN_SEGMENT_KM)
        nodes.append((x, t.train_id, t))
    # stable order: by chainage, with the TSS buses kept at the extremes
    nodes.sort(key=lambda n: (n[0], 0 if n[1] == "TSS_A" else (2 if n[1] == "TSS_B" else 1)))

    n = len(nodes)
    x = np.array([nd[0] for nd in nodes])
    labels = [nd[1] for nd in nodes]
    idx_a = labels.index("TSS_A")
    idx_b = labels.index("TSS_B")
    idx_sp = labels.index("SP")
    train_nodes = [i for i, nd in enumerate(nodes) if nd[2] is not None]

    # --- admittance matrix -------------------------------------------------------
    Y = np.zeros((n, n), dtype=complex)
    branches = []
    for i in range(n - 1):
        j = i + 1
        # With the SP open, the section is split in two: cut the branch that
        # leaves the SP towards TSS B so each substation feeds its own half.
        if (not corridor.sp_closed) and i == idx_sp:
            continue
        dx = max(x[j] - x[i], _MIN_SEGMENT_KM)
        z = corridor.z_per_km * dx
        y = 1.0 / z
        Y[i, i] += y
        Y[j, j] += y
        Y[i, j] -= y
        Y[j, i] -= y
        branches.append((i, j, z))

    y_a = 1.0 / corridor.z_source_a
    y_b = 1.0 / corridor.z_source_b
    Y[idx_a, idx_a] += y_a
    Y[idx_b, idx_b] += y_b

    if corridor.sp_closed and corridor.sp_cap_mvar > 0:
        # constant-admittance capacitor, so its output falls with V^2
        Y[idx_sp, idx_sp] += 1j * corridor.sp_cap_mvar / (V_RATED_KV ** 2)

    e = corridor.e_source_kv
    inj = np.zeros(n, dtype=complex)
    inj[idx_a] = y_a * e
    inj[idx_b] = y_b * e

    s_load = np.zeros(n, dtype=complex)
    for i in train_nodes:
        s_load[i] = nodes[i][2].s_mva

    # --- fixed-point iteration ---------------------------------------------------
    Yinv = np.linalg.inv(Y)
    V = np.full(n, e, dtype=complex)
    converged = False
    it = 0
    for it in range(1, max_iter + 1):
        i_load = np.conj(s_load / V)
        V_new = Yinv @ (inj - i_load)
        err = np.max(np.abs(V_new - V))
        V = V_new
        if err < tol:
            converged = True
            break
        if np.min(np.abs(V)) < 1.0:  # voltage collapse, stop early
            break

    # --- results -----------------------------------------------------------------
    i_a = (e - V[idx_a]) / corridor.z_source_a
    i_b = (e - V[idx_b]) / corridor.z_source_b
    s_a = V[idx_a] * np.conj(i_a)
    s_b = V[idx_b] * np.conj(i_b)
    p_in = (e * np.conj(i_a)).real + (e * np.conj(i_b)).real
    p_load = float(sum(nodes[i][2].p_mw for i in train_nodes))
    p_loss = float(p_in - p_load)

    return LoadFlowResult(
        converged=converged,
        iterations=it,
        labels=labels,
        chainage_km=x,
        voltage_kv=V,
        s_tss_a_mva=float(abs(s_a)),
        s_tss_b_mva=float(abs(s_b)),
        p_in_mw=float(p_in),
        p_load_mw=p_load,
        p_loss_mw=p_loss,
        train_nodes=train_nodes,
    )
