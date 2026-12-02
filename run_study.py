"""
Run the full traction load flow study and write tables, figures and an Excel summary.

Usage:
    python run_study.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from traction.model import Train, solve                       # noqa: E402
from traction.scenarios import (                              # noqa: E402
    build_corridor, build_kinds, load_config, simulate, summarise,
)

CFG = load_config(ROOT / "config" / "parameters.json")
LIM = CFG["limits"]
TABLES = ROOT / "results" / "tables"
FIGS = ROOT / "results" / "figures"
PROCESSED = ROOT / "data" / "processed"
for d in (TABLES, FIGS, PROCESSED):
    d.mkdir(parents=True, exist_ok=True)

FEEDING = {"Bridged (SP closed)": True, "Isolated (SP open)": False}
COL = {"Bridged (SP closed)": "#1f5fa8", "Isolated (SP open)": "#c4551d"}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.25,
    "figure.dpi": 130, "savefig.bbox": "tight",
})


def limit_lines(ax, show_labels=True):
    ax.axhline(LIM["umin1_kv"], color="#444", ls="--", lw=1)
    ax.axhline(LIM["umin2_kv"], color="#b00020", ls=":", lw=1.2)
    if show_labels:
        x0 = ax.get_xlim()[0]
        ax.text(x0, LIM["umin1_kv"] + 0.15, "  Umin1 = 19.0 kV", fontsize=8, color="#444", va="bottom")
        ax.text(x0, LIM["umin2_kv"] + 0.15, "  Umin2 = 17.5 kV", fontsize=8, color="#b00020", va="bottom")


# ------------------------------------------------------------------ 1. single train
def single_train_study() -> pd.DataFrame:
    kinds = build_kinds(CFG)
    L = CFG["corridor"]["length_km"]
    xs = np.arange(0.5, L, 0.5)
    rows = []
    for feeding, closed in FEEDING.items():
        corr = build_corridor(CFG, sp_closed=closed)
        for name, k in kinds.items():
            for x in xs:
                res = solve(corr, [Train("T1", name, float(x), k.p_max_mw, k.pf)])
                rows.append({
                    "train_kind": name, "feeding": feeding, "chainage_km": float(x),
                    "p_mw": k.p_max_mw, "v_pantograph_kv": float(res.train_voltages_kv()[0]),
                    "v_drop_kv": CFG["corridor"]["e_source_kv"] - float(res.train_voltages_kv()[0]),
                    "converged": res.converged,
                })
    df = pd.DataFrame(rows)
    df.to_csv(TABLES / "single_train_profile.csv", index=False)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    for ax, feeding in zip(axes, FEEDING):
        sub = df[df.feeding == feeding]
        for name, c in zip(kinds, ["#2a7f62", "#1f5fa8", "#8a5a00"]):
            s = sub[sub.train_kind == name]
            ax.plot(s.chainage_km, s.v_pantograph_kv, color=c,
                    label=f"{name} ({kinds[name].p_max_mw:g} MW)")
        ax.set_title(feeding)
        ax.set_xlabel("Chainage from TSS A (km)")
        ax.set_ylim(15, 28)
        limit_lines(ax)
        ax.legend(loc="lower center", fontsize=8, frameon=False)
    axes[0].set_ylabel("Pantograph voltage (kV)")
    fig.suptitle("Single train at full power: voltage along a 50 km feeding section", y=1.02)
    fig.savefig(FIGS / "fig01_single_train_voltage_profile.png")
    plt.close(fig)
    return df


# ------------------------------------------------------------------ 2. traffic scenarios
def traffic_study():
    all_ts, rows, worst_store = [], [], {}
    for scen, hw in CFG["traffic_scenarios"].items():
        for feeding, closed in FEEDING.items():
            corr = build_corridor(CFG, sp_closed=closed)
            ts, worst = simulate(CFG, corr, hw)
            ts.insert(0, "feeding", feeding)
            ts.insert(0, "scenario", scen)
            all_ts.append(ts)
            row = {"scenario": scen, "feeding": feeding,
                   "headway_emu_min": hw["emu"], "headway_express_min": hw["express"],
                   "headway_freight_min": hw["freight"]}
            row.update(summarise(ts, CFG))
            rows.append(row)
            worst_store[(scen, feeding)] = (ts, worst)
    ts_all = pd.concat(all_ts, ignore_index=True)
    ts_all.to_csv(PROCESSED / "timeseries_all_scenarios.csv", index=False)
    summary = pd.DataFrame(rows)
    summary.to_csv(TABLES / "scenario_summary.csv", index=False)

    scen_dim = pd.DataFrame([{"scenario": k, "scenario_order": i + 1, **{f"headway_{n}_min": v for n, v in hw.items()}}
                             for i, (k, hw) in enumerate(CFG["traffic_scenarios"].items())])
    scen_dim.to_csv(PROCESSED / "dim_scenario.csv", index=False)

    # worst snapshot node voltages (for plotting + Power BI)
    snap_rows = []
    for (scen, feeding), (ts, worst) in worst_store.items():
        res = worst["result"]
        for lab, x, v in zip(res.labels, res.chainage_km, res.v_abs_kv):
            snap_rows.append({"scenario": scen, "feeding": feeding, "time_min": worst["time_min"],
                              "node": lab, "chainage_km": float(x), "voltage_kv": float(v)})
    pd.DataFrame(snap_rows).to_csv(TABLES / "worst_snapshot_nodes.csv", index=False)

    # fig02: worst snapshot, Peak traffic, both feeding modes
    scen_for_plot = "Peak"
    fig, ax = plt.subplots(figsize=(9, 4.2))
    for feeding in FEEDING:
        ts, worst = worst_store[(scen_for_plot, feeding)]
        res = worst["result"]
        order = np.argsort(res.chainage_km)
        ax.plot(res.chainage_km[order], res.v_abs_kv[order], marker="o", ms=4,
                color=COL[feeding], label=f"{feeding}  (t = {worst['time_min']:.1f} min)")
    ax.set_xlabel("Chainage from TSS A (km)")
    ax.set_ylabel("Voltage (kV)")
    ax.set_title(f"Lowest-voltage snapshot, '{scen_for_plot}' traffic (markers = trains / SP / TSS buses)")
    ax.set_ylim(8, 28)
    limit_lines(ax)
    ax.axvline(CFG["corridor"]["length_km"] / 2, color="#999", lw=0.8)
    ax.text(CFG["corridor"]["length_km"] / 2 + 0.3, 9, "SP", fontsize=8, color="#666")
    ax.legend(frameon=False, fontsize=8)
    fig.savefig(FIGS / "fig02_worst_snapshot_peak.png")
    plt.close(fig)

    # fig03: time series of the lowest pantograph voltage for the Base and Peak scenarios
    fig, axes = plt.subplots(2, 1, figsize=(10, 6.2), sharex=True)
    for ax, scen in zip(axes, ["Base", "Peak"]):
        for feeding in FEEDING:
            ts, _ = worst_store[(scen, feeding)]
            ok = ts[ts.converged]
            ax.plot(ok.time_min, ok.v_min_kv, color=COL[feeding], lw=1.3, label=feeding)
            bad = ts[~ts.converged]
            if len(bad):
                ax.scatter(bad.time_min, np.full(len(bad), 9.0), marker="x", color="#b00020", s=22,
                           label=f"{feeding}: no solution")
        ax.set_ylim(8, 28)
        ax.set_ylabel("Lowest pantograph\nvoltage (kV)")
        ax.set_title(f"{scen} traffic", loc="left", fontsize=10)
        limit_lines(ax, show_labels=(scen == "Base"))
        ax.legend(frameon=False, fontsize=8, ncol=2, loc="lower right")
    axes[-1].set_xlabel("Time (min)")
    fig.savefig(FIGS / "fig03_voltage_timeseries.png")
    plt.close(fig)

    # fig04: compliance by scenario
    fig, ax = plt.subplots(figsize=(9, 4.2))
    w = 0.38
    scen_list = list(CFG["traffic_scenarios"])
    for i, feeding in enumerate(FEEDING):
        s = summary[summary.feeding == feeding].set_index("scenario").loc[scen_list]
        bars = ax.bar(np.arange(len(scen_list)) + (i - 0.5) * w, s.pct_time_below_19kv, w,
                      color=COL[feeding], label=feeding)
        for b, v in zip(bars, s.pct_time_below_19kv):
            ax.text(b.get_x() + b.get_width() / 2, v + 1, f"{v:.0f}%", ha="center", fontsize=8)
    ax.set_xticks(np.arange(len(scen_list)))
    ax.set_xticklabels([f"{s}\n({summary[summary.scenario == s].mean_load_mw.iloc[0]:.0f} MW avg)"
                        for s in scen_list])
    ax.set_ylabel("Time with lowest voltage below 19 kV (%)")
    ax.set_ylim(0, 112)
    ax.set_title("Voltage compliance by traffic level and feeding arrangement")
    ax.legend(frameon=False)
    fig.savefig(FIGS / "fig04_compliance_by_scenario.png")
    plt.close(fig)

    # fig05: TSS loading
    fig, ax = plt.subplots(figsize=(9, 4.2))
    for i, feeding in enumerate(FEEDING):
        s = summary[summary.feeding == feeding].set_index("scenario").loc[scen_list]
        ax.bar(np.arange(len(scen_list)) + (i - 0.5) * w, s.max_tss_loading_pct, w,
               color=COL[feeding], label=feeding)
    ax.axhline(100, color="#444", ls="--", lw=1)
    ax.text(-0.45, 102, "21.6 MVA rating", fontsize=8)
    ax.set_xticks(np.arange(len(scen_list)))
    ax.set_xticklabels(scen_list)
    ax.set_ylabel("Peak TSS transformer loading (% of 21.6 MVA)")
    ax.set_title("Peak substation loading (converged time steps only)")
    ax.legend(frameon=False)
    fig.savefig(FIGS / "fig05_tss_loading.png")
    plt.close(fig)
    return summary, ts_all


# ------------------------------------------------------------------ 3. spacing study
def spacing_study() -> pd.DataFrame:
    scen = CFG["studies"]["spacing_study_scenario"]
    hw = CFG["traffic_scenarios"][scen]
    rows = []
    for L in CFG["studies"]["spacing_km"]:
        for feeding, closed in FEEDING.items():
            corr = build_corridor(CFG, length_km=float(L), sp_closed=closed)
            ts, _ = simulate(CFG, corr, hw)
            r = {"spacing_km": L, "feeding": feeding, "scenario": scen}
            r.update(summarise(ts, CFG))
            rows.append(r)
    df = pd.DataFrame(rows)
    df.to_csv(TABLES / "spacing_sensitivity.csv", index=False)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for feeding in FEEDING:
        s = df[df.feeding == feeding]
        axes[0].plot(s.spacing_km, s.pct_time_below_19kv, marker="o", color=COL[feeding], label=feeding)
        axes[1].plot(s.spacing_km, s.energy_loss_pct, marker="o", color=COL[feeding], label=feeding)
    axes[0].set_ylabel("Time below 19 kV (%)")
    axes[1].set_ylabel("Energy lost in feeder + TSS (%)")
    for ax in axes:
        ax.set_xlabel("TSS spacing (km)")
    axes[0].legend(frameon=False, fontsize=8)
    fig.suptitle(f"Effect of TSS spacing, '{scen}' traffic (same trains per km of route)", y=1.02)
    fig.savefig(FIGS / "fig06_spacing_sensitivity.png")
    plt.close(fig)
    return df


# ------------------------------------------------------------------ 4. capacitor study
def capacitor_study() -> pd.DataFrame:
    """Shunt capacitor at the SP. Heavy traffic shows the benefit, Light traffic
    checks that it does not push the line voltage too high."""
    rows = []
    for scen in CFG["studies"]["capacitor_study_scenarios"]:
        hw = CFG["traffic_scenarios"][scen]
        for q in CFG["studies"]["capacitor_mvar"]:
            corr = build_corridor(CFG, sp_closed=True, sp_cap_mvar=float(q))
            ts, _ = simulate(CFG, corr, hw)
            r = {"scenario": scen, "sp_capacitor_mvar": q}
            r.update(summarise(ts, CFG))
            rows.append(r)
    df = pd.DataFrame(rows)
    df.to_csv(TABLES / "capacitor_study.csv", index=False)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    h = df[df.scenario == "Heavy"]
    axes[0].plot(h.sp_capacitor_mvar, h.min_voltage_kv, marker="s", color="#c4551d", label="Minimum")
    axes[0].plot(h.sp_capacitor_mvar, h.p5_voltage_kv, marker="o", color="#1f5fa8", label="5th percentile")
    axes[0].axhline(LIM["umin1_kv"], color="#444", ls="--", lw=1)
    axes[0].set_title("Heavy traffic: lowest pantograph voltage", fontsize=10)
    axes[0].set_ylabel("Voltage (kV)")
    axes[0].legend(frameon=False, fontsize=8)
    lt = df[df.scenario == "Light"]
    axes[1].plot(lt.sp_capacitor_mvar, lt.max_voltage_kv, marker="o", color="#2a7f62")
    axes[1].axhline(LIM["umax1_kv"], color="#444", ls="--", lw=1)
    axes[1].text(0.1, LIM["umax1_kv"] + 0.05, "Umax1 = 27.5 kV", fontsize=8, color="#444")
    axes[1].set_title("Light traffic: highest line voltage", fontsize=10)
    axes[1].set_ylabel("Voltage (kV)")
    for ax in axes:
        ax.set_xlabel("Shunt capacitor at SP (MVAr, rated at 25 kV)")
    fig.suptitle("Reactive support at the sectioning post (bridged feed)", y=1.02)
    fig.savefig(FIGS / "fig07_capacitor_study.png")
    plt.close(fig)
    return df


# ------------------------------------------------------------------ 5. source voltage
def source_voltage_study() -> pd.DataFrame:
    rows = []
    for scen in CFG["studies"]["source_voltage_scenarios"]:
        hw = CFG["traffic_scenarios"][scen]
        for e in CFG["studies"]["source_voltage_kv"]:
            for feeding, closed in FEEDING.items():
                corr = build_corridor(CFG, sp_closed=closed, e_source_kv=float(e))
                ts, _ = simulate(CFG, corr, hw)
                r = {"scenario": scen, "e_source_kv": e, "feeding": feeding}
                r.update(summarise(ts, CFG))
                rows.append(r)
    df = pd.DataFrame(rows)
    df.to_csv(TABLES / "source_voltage_study.csv", index=False)
    return df


# ------------------------------------------------------------------ Excel workbook
def write_workbook(single, summary, spacing, cap, srcv):
    wb = Workbook()
    head_font = Font(name="Arial", bold=True, color="FFFFFF", size=10)
    head_fill = PatternFill("solid", fgColor="1F3A5F")
    body_font = Font(name="Arial", size=10)

    def put_df(ws, df, start_row=1):
        for j, col in enumerate(df.columns, start=1):
            c = ws.cell(row=start_row, column=j, value=col)
            c.font, c.fill = head_font, head_fill
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for i, row in enumerate(df.itertuples(index=False), start=start_row + 1):
            for j, v in enumerate(row, start=1):
                if isinstance(v, (np.floating, float)) and np.isnan(v):
                    v = None
                elif isinstance(v, np.generic):
                    v = v.item()
                c = ws.cell(row=i, column=j, value=v)
                c.font = body_font
        for j, col in enumerate(df.columns, start=1):
            width = max(len(str(col)), *(len(str(x)) for x in df[col].head(60))) + 2
            ws.column_dimensions[get_column_letter(j)].width = min(max(width, 10), 34)
        ws.row_dimensions[start_row].height = 32
        ws.freeze_panes = ws.cell(row=start_row + 1, column=1)

    ws = wb.active
    ws.title = "Assumptions"
    c = CFG["corridor"]
    items = [
        ("Parameter", "Value", "Note"),
        ("Section length (TSS to TSS)", f"{c['length_km']} km", "Study input; varied in the spacing study"),
        ("Catenary impedance", f"{c['r_ohm_per_km']} + j{c['x_ohm_per_km']} ohm/km", "Assumed, single equivalent line"),
        ("TSS no-load voltage", f"{c['e_source_kv']} kV", "Assumed; varied in the source voltage study"),
        ("TSS source impedance", f"{c['tss_r_ohm']} + j{c['tss_x_ohm']} ohm", "21.6 MVA, 10 % transformer plus a 2500 MVA grid"),
        ("TSS transformer rating", f"{c['tss_rating_mva']} MVA", "Reference rating for loading %"),
        ("Voltage limits", "Umin1 19.0 / Umin2 17.5 kV", "IEC 60850 / EN 50163 values for 25 kV AC"),
        ("Train loads", "Constant power", "Representative values, see config/parameters.json"),
        ("Data", "Simulated", "No measured railway data is used in this study"),
    ]
    for i, row in enumerate(items, start=1):
        for j, v in enumerate(row, start=1):
            cell = ws.cell(row=i, column=j, value=v)
            cell.font = head_font if i == 1 else body_font
            if i == 1:
                cell.fill = head_fill
    for col, w in zip("ABC", (32, 34, 60)):
        ws.column_dimensions[col].width = w

    for title, df in [("Scenario_Summary", summary), ("Spacing_Study", spacing),
                      ("Capacitor_Study", cap), ("Source_Voltage_Study", srcv),
                      ("Single_Train", single)]:
        put_df(wb.create_sheet(title), df)
    out = ROOT / "results" / "traction_study_summary.xlsx"
    wb.save(out)
    return out


def main():
    print("1/5 single train sweep")
    single = single_train_study()
    print("2/5 traffic scenarios")
    summary, _ = traffic_study()
    print("3/5 TSS spacing")
    spacing = spacing_study()
    print("4/5 SP capacitor")
    cap = capacitor_study()
    print("5/5 source voltage")
    srcv = source_voltage_study()
    out = write_workbook(single, summary, spacing, cap, srcv)
    print(f"Done. Workbook: {out.relative_to(ROOT)}")
    pd.set_option("display.width", 220, "display.max_columns", 30)
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
