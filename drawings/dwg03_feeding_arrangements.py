"""Sheet 3: bridged (SP closed) versus isolated (SP open) feeding arrangement."""
from dxf_lib import *  # noqa: F401,F403

X_A, X_B, X_SP = 40.0, 380.0, 210.0


def panel(msp, y_wire, closed, heading, explain):
    y_rail = y_wire - 30.0
    sp_layer = "TEXT" if closed else "ALERT"

    text(msp, heading, 28, y_wire + 32, 4.2)
    segments(msp, y_wire, X_A, X_B,
             gaps=[(50, 62), (X_SP - 12, X_SP + 12), (358, 370)])
    line(msp, (28, y_rail), (392, y_rail), "RAIL")
    earth(msp, 28, y_rail)
    earth(msp, 392, y_rail)

    for x_src, x_cb, name in ((X_A, 56, "TSS A"), (X_B, 364, "TSS B")):
        source(msp, x_src, y_wire - 15)
        line(msp, (x_src, y_wire - 10), (x_src, y_wire))
        line(msp, (x_src, y_wire - 20), (x_src, y_rail))
        breaker(msp, x_cb, y_wire, rot=90)
        text(msp, name, x_src, y_wire + 22, 3.6, "CENTER")

    sp_switch(msp, X_SP, y_wire, closed=closed)
    dot(msp, X_SP - 12, y_wire)
    dot(msp, X_SP + 12, y_wire)
    text(msp, "SP " + ("CLOSED" if closed else "OPEN"), X_SP, y_wire - 8, 3.0, "CENTER", sp_layer)

    for x, n in ((130, 1), (290, 2)):
        train(msp, x, y_rail, y_wire, label=[f"TRAIN {n}"])
        dot(msp, x, y_rail)

    ya = y_wire + 14
    arrow(msp, (66, ya), (118, ya))
    arrow(msp, (354, ya), (302, ya))
    text(msp, "supply from TSS A", 92, ya + 2.4, 2.3, "CENTER", "NOTE")
    text(msp, "supply from TSS B", 328, ya + 2.4, 2.3, "CENTER", "NOTE")
    if closed:
        arrow(msp, (184, ya), (236, ya), both=True)
        text(msp, "power shared across the SP", X_SP, ya + 2.4, 2.3, "CENTER", "NOTE")
    else:
        line(msp, (204, ya - 3), (216, ya + 3), "ALERT")
        line(msp, (204, ya + 3), (216, ya - 3), "ALERT")
        text(msp, "no power flow across the SP", X_SP, ya + 5.0, 2.3, "CENTER", "ALERT")

    text_block(msp, explain, 28, y_rail - 9, 2.6, 1.4)


def build(date_str):
    doc, msp = new_doc()
    frame(msp, "FEEDING ARRANGEMENTS - BRIDGED AND ISOLATED", "TLF-003", 3, 3, date_str)

    panel(msp, 245, True, "(a) BRIDGED FEEDING - SP CLOSED (DOUBLE-END FEED)", [
        "Both substations feed the whole section. A train between them draws current from",
        "both sides, so the voltage drop stays small.",
    ])
    panel(msp, 150, False, "(b) ISOLATED FEEDING - SP OPEN (EACH TSS FEEDS ITS OWN HALF)", [
        "Each substation feeds only its own half of the section (radial feed). A train near",
        "the SP is far from its only source, so the voltage there is lower.",
    ])

    rect(msp, 10, 14, 218, 78, "TITLE")
    text(msp, "RESULTS FROM THIS STUDY (ASSUMED INPUTS, TSS AT 27.0 kV)", 14, 72, 2.8, layer="TITLE")
    text_block(msp, [
        "6 MW freight train at 25 km, voltage at the pantograph:",
        "    25.8 kV bridged, 24.3 kV isolated",
        "",
        "Base traffic, lowest voltage over 3 hours:",
        "    23.4 kV bridged, 18.6 kV isolated (Umin1 = 19.0 kV)",
        "",
        "Peak traffic, share of time below 19 kV or without a solution:",
        "    0 % bridged, 1.4 % isolated",
        "",
        "Source: results/tables/single_train_profile.csv, scenario_summary.csv",
    ], 14, 65, 2.4, 1.2)
    return doc
