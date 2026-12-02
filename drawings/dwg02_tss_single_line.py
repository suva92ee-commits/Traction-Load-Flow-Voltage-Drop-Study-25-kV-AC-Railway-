"""Sheet 2: single line diagram of one traction substation (TSS), 132/27 kV, single phase."""
from dxf_lib import *  # noqa: F401,F403


def label(msp, s, x, y):
    text(msp, s, x, y - 0.8, 2.4)


def build(date_str):
    doc, msp = new_doc()
    frame(msp, "SINGLE LINE DIAGRAM - TRACTION SUBSTATION (TSS)", "TLF-002", 2, 3, date_str)
    xb = 150.0                                   # transformer bay centre line

    # --- 132 kV side
    line(msp, (70, 268), (230, 268), "BUS")
    text(msp, "132 kV BUS (ASSUMED INCOMING SUPPLY)", 70, 273, 2.8)
    arrow(msp, (40, 268), (68, 268), layer="POWER")
    text(msp, "FROM GRID", 40, 272, 2.4, layer="NOTE")
    dot(msp, xb, 268)
    line(msp, (xb, 268), (xb, 264))
    isolator(msp, xb, 258)
    label(msp, "ISOLATOR 132 kV", xb + 6, 258)
    line(msp, (xb, 252), (xb, 250))
    breaker(msp, xb, 244)
    label(msp, "CIRCUIT BREAKER 132 kV", xb + 6, 244)
    line(msp, (xb, 238), (xb, 215.1))
    current_transformer(msp, xb, 232)
    label(msp, "CT", xb + 5, 232)
    # surge arrester on the incoming bus
    dot(msp, 205, 268)
    line(msp, (205, 268), (205, 261))
    arrester(msp, 205, 254)
    earth(msp, 205, 247)
    label(msp, "SURGE ARRESTER", 211, 254)

    # --- traction transformer
    half = transformer(msp, xb, 205)
    text_block(msp, ["TRACTION TRANSFORMER", "132 / 27 kV, 21.6 MVA", "Z = 10 %, X/R = 10"],
               xb + 14, 208, 2.4, 1.0)
    # secondary return terminal goes to the rail (earthed)
    line(msp, (xb - 6.5, 201.4), (120, 201.4))
    line(msp, (120, 201.4), (120, 190))
    earth(msp, 120, 190)
    text_block(msp, ["SECONDARY RETURN", "TERMINAL TO RAIL", "(EARTHED)"], 114, 197, 2.4, 1.0,
               align="RIGHT", layer="NOTE")

    # --- 27 kV side of the transformer
    line(msp, (xb, 205 - half), (xb, 178))
    current_transformer(msp, xb, 186)
    label(msp, "CT", xb + 5, 186)
    breaker(msp, xb, 172)
    label(msp, "CIRCUIT BREAKER 27 kV", xb + 6, 172)
    line(msp, (xb, 166), (xb, 164))
    isolator(msp, xb, 158)
    label(msp, "ISOLATOR 27 kV", xb + 6, 158)
    line(msp, (xb, 152), (xb, 148))

    # --- 27 kV bus, arrester, voltage transformer
    line(msp, (90, 148), (330, 148), "BUS")
    text(msp, "27 kV BUS", 335, 147.2, 2.8)
    dot(msp, xb, 148)
    dot(msp, 105, 148)
    line(msp, (105, 148), (105, 141))
    arrester(msp, 105, 134)
    earth(msp, 105, 127)
    label(msp, "SURGE ARRESTER", 111, 134)
    dot(msp, 300, 148)
    ph = transformer(msp, 300, 128, r=3.5)
    line(msp, (300, 148), (300, 128 + ph))
    earth(msp, 300, 128 - ph)
    label(msp, "VOLTAGE TRANSFORMER (PT)", 307, 128)

    # --- feeders to the up and down catenary
    for x, name in ((190, "FEEDER 1 - UP CATENARY"), (250, "FEEDER 2 - DOWN CATENARY")):
        dot(msp, x, 148)
        line(msp, (x, 148), (x, 140))
        isolator(msp, x, 134)
        line(msp, (x, 128), (x, 126))
        breaker(msp, x, 120)
        line(msp, (x, 114), (x, 84))
        current_transformer(msp, x, 106)
        label(msp, "ISOLATOR", x + 5, 134)
        label(msp, "FEEDER CB", x + 6, 120)
        label(msp, "CT", x + 5, 106)
        arrow(msp, (x, 92), (x, 82), layer="POWER")
        text(msp, name, x, 76, 2.4, "CENTER")

    # --- legend
    rect(msp, 10, 38, 120, 98, "TITLE")
    text(msp, "LEGEND", 14, 92, 3.0, layer="TITLE")
    items = [
        (22, 80, breaker, "CIRCUIT BREAKER"), (22, 64, isolator, "ISOLATOR"),
        (22, 48, current_transformer, "CURRENT TRANSFORMER"),
    ]
    for x, y, fn, name in items:
        fn(msp, x, y)
        text(msp, name, x + 9, y - 0.8, 2.3)
    transformer(msp, 82, 80, r=3.5)
    text(msp, "TRANSFORMER", 92, 79.2, 2.3)
    arrester(msp, 82, 64)
    text(msp, "SURGE ARRESTER", 92, 63.2, 2.3)
    earth(msp, 82, 50)
    text(msp, "EARTH", 92, 47.5, 2.3)

    # --- ratings and study data
    rect(msp, 262, 205, 405, 285, "TITLE")
    text(msp, "RATINGS AND STUDY DATA", 266, 279, 3.0, layer="TITLE")
    text_block(msp, [
        "Traction transformer: 21.6 MVA, 10 % impedance, X/R = 10",
        "(21.6 MVA is the loading reference in the study)",
        "",
        "Source impedance seen from the 27 kV bus:",
        "   0.34 + j3.65 ohm (transformer + 2500 MVA grid)",
        "Incoming voltage 132 kV and grid fault level are assumed",
        "",
        "No-load voltage at the feeder bus: 27.0 kV",
        "   (26.0, 27.0 and 27.5 kV tried in the study)",
        "",
        "Feeders: up and down catenary, lumped into one",
        "   equivalent line in the load flow model",
        "",
        "Standby transformer, protection and metering are",
        "   not shown (outside the scope of this study)",
    ], 266, 272, 2.4, 1.5)
    return doc
