"""Build the drawing set: three A3 DXF files and one combined PDF.

Usage (from the project root):
    python drawings/build_drawings.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.config import BackgroundPolicy, Configuration
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import dwg01_feeding_section as d1          # noqa: E402
import dwg02_tss_single_line as d2          # noqa: E402
import dwg03_feeding_arrangements as d3     # noqa: E402

DATE = "02.12.2026"
SHEETS = [
    ("TLF-001_feeding_section_sld", d1),
    ("TLF-002_tss_single_line_diagram", d2),
    ("TLF-003_feeding_arrangements", d3),
]


def render(doc, dpi=200):
    fig = plt.figure(figsize=(420 / 25.4, 297 / 25.4), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 420)
    ax.set_ylim(0, 297)
    ax.axis("off")
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE)
    Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(
        doc.modelspace(), finalize=False)
    ax.set_xlim(0, 420)
    ax.set_ylim(0, 297)
    fig.patch.set_facecolor("white")
    return fig


def main(preview_dir: Path | None = None):
    out_dxf = HERE / "dxf"
    out_dxf.mkdir(exist_ok=True)
    meta = {"Title": "Traction Load Flow & Voltage Drop Study - drawings",
            "Author": "Suvadeep Mallik", "Creator": None, "Producer": None}
    with PdfPages(HERE / "traction_drawings.pdf", metadata=meta) as pdf:
        for name, mod in SHEETS:
            doc = mod.build(DATE)
            doc.saveas(out_dxf / f"{name}.dxf")
            fig = render(doc)
            pdf.savefig(fig)
            if preview_dir:
                fig.savefig(preview_dir / f"{name}.png", dpi=110)
            plt.close(fig)
            print("built", name)


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
