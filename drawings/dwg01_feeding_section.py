"""Sheet 1: single line diagram of the 50 km, 25 kV feeding section (TSS A - SP - TSS B)."""
from dxf_lib import *  # noqa: F401,F403

X0, KM = 60.0, 6.0           # chainage 0 km sits at x = 60 mm, 6 mm per km
Y_WIRE, Y_RAIL = 175.0, 145.0


def kx(km):
    return X0 + KM * km


def build(date_str):
    doc, msp = new_doc()

    x_a, x_sp, x_b = kx(0), kx(25), kx(50)

    # --- overhead catenary and rail return
    segments(msp, Y_WIRE, 32, 388, gaps=[(42, 54), (x_sp - 12, x_sp + 12), (366, 378)])
    line(msp, (20, Y_RAIL), (400, Y_RAIL), "RAIL")
    text(msp, "RAIL / RETURN CIRCUIT (EARTHED)", 392, Y_RAIL - 5.5, 2.4, "RIGHT", "NOTE")
    for xe in (20, 400):
        earth(msp, xe, Y_RAIL)

    # --- traction substations
    for x_src, x_cb, x_node, side in ((32, 48, x_a, "A"), (388, 372, x_b, "B")):
        source(msp, x_src, 160)
        line(msp, (x_src, 165), (x_src, Y_WIRE))
        line(msp, (x_src, 155), (x_src, Y_RAIL))
        breaker(msp, x_cb, Y_WIRE, rot=90)
        dot(msp, x_node, Y_WIRE)
        text(msp, f"TSS {side}", x_node, 212, 4.5, "CENTER")
        text(msp, f"CHAINAGE {0 if side == 'A' else 50} km", x_node, 206, 2.6, "CENTER", "NOTE")
        text(msp, "FEEDER CB", x_cb, 185, 2.3, "CENTER", "NOTE")
    text_block(msp, ["E = 27.0 kV", "Zs = 0.34 + j3.65 ohm"], 38, 163, 2.5, 1.0, layer="NOTE")
    text_block(msp, ["E = 27.0 kV", "Zs = 0.34 + j3.65 ohm"], 382, 163, 2.5, 1.0,
               align="RIGHT", layer="NOTE")

    # --- sectioning post
    sp_switch(msp, x_sp, Y_WIRE, closed=True)
    dot(msp, x_sp - 12, Y_WIRE)
    dot(msp, x_sp + 12, Y_WIRE)
    text(msp, "SECTIONING POST (SP)", x_sp, 212, 4.5, "CENTER")
    text(msp, "CHAINAGE 25 km", x_sp, 206, 2.6, "CENTER", "NOTE")
    text(msp, "SP INTERRUPTER", x_sp, 188, 2.3, "CENTER", "NOTE")
    text(msp, "closed = bridged feed, open = isolated feed", x_sp, 184.5, 2.3, "CENTER", "NOTE")
    # optional shunt capacitor (used only in the capacitor study)
    xc = x_sp - 12
    dot(msp, xc, Y_WIRE)
    line(msp, (xc, Y_WIRE), (xc, 166))
    capacitor(msp, xc, 160)
    earth(msp, xc, 154)
    text_block(msp, ["OPTIONAL SHUNT CAPACITOR", "0 - 8 MVAr at 25 kV", "(capacitor study only)"],
               xc - 6, 164, 2.3, 1.0, align="RIGHT", layer="NOTE")

    # --- catenary label
    for xm in (kx(12.5), kx(37.5)):
        text(msp, "OVERHEAD CATENARY (UP + DOWN LUMPED)  z = 0.20 + j0.45 ohm/km",
             xm, 194, 2.4, "CENTER", "NOTE")

    # --- stations
    for i, km in enumerate((11, 24, 37), start=1):
        x = kx(km)
        line(msp, (x, Y_RAIL), (x, Y_RAIL - 4), "SYMBOL")
        rect(msp, x - 8, Y_RAIL - 7, x + 8, Y_RAIL - 4, "SYMBOL")
        text(msp, f"STN {i} ({km} km)", x, Y_RAIL - 11.5, 2.3, "CENTER", "NOTE")

    # --- example trains (class, peak power, power factor from config/parameters.json)
    train(msp, kx(14), Y_RAIL, Y_WIRE, label=["EMU", "3.0 MW, pf 0.90"])
    train(msp, kx(33), Y_RAIL, Y_WIRE, label=["EXPRESS", "4.5 MW, pf 0.95"])
    train(msp, kx(42), Y_RAIL, Y_WIRE, label=["FREIGHT", "6.0 MW, pf 0.95"])
    for km in (14, 33, 42):
        dot(msp, kx(km), Y_RAIL)

    # --- chainage ruler and dimensions
    y_r = 108.0
    line(msp, (X0, y_r), (kx(50), y_r), "DIM")
    for km in range(0, 51, 5):
        tall = km % 10 == 0
        line(msp, (kx(km), y_r), (kx(km), y_r - (4 if tall else 2.5)), "DIM")
        if tall:
            text(msp, str(km), kx(km), y_r - 8, 2.6, "CENTER", "DIM")
    text(msp, "CHAINAGE (km)", kx(50) + 8, y_r - 8, 2.6, "LEFT", "DIM")
    for x in (x_a, x_sp, x_b):
        line(msp, (x, Y_RAIL - 17), (x, y_r), "GUIDE")
    dim_h(msp, x_a, x_sp, 90, "25 km")
    dim_h(msp, x_sp, x_b, 90, "25 km")
    dim_h(msp, x_a, x_b, 80, "50 km  (TSS A to TSS B)")
    text(msp, "Train positions are examples only; the study moves trains along the whole section.",
         X0, 70.5, 2.3, layer="NOTE")

    # move the drawing up to use the sheet, then add the key box and the frame
    for e in list(msp):
        e.translate(0, 28, 0)

    # --- key parameters box
    rect(msp, 10, 12, 218, 56, "TITLE")
    text(msp, "KEY STUDY PARAMETERS", 14, 51, 3.0, layer="TITLE")
    text_block(msp, [
        "System: 25 kV, 50 Hz, single phase AC traction; TSS no-load voltage 27.0 kV",
        "TSS source impedance 0.34 + j3.65 ohm (21.6 MVA, 10 % transformer + 2500 MVA grid)",
        "Catenary impedance 0.20 + j0.45 ohm/km, up and down tracks lumped into one line",
        "Trains: constant-power loads (peak power and power factor as shown)",
        "Voltage limits (IEC 60850 / EN 50163): Umin2 17.5, Umin1 19.0, Umax1 27.5, Umax2 29.0 kV",
        "All input values are assumed, see docs/assumptions.md",
    ], 14, 45, 2.5, 1.6)
    frame(msp, "SINGLE LINE DIAGRAM - 25 kV FEEDING SECTION", "TLF-001", 1, 3, date_str)
    return doc
