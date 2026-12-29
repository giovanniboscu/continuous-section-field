"""Render both Table 1 views from the Fig10 comparison CSV.

Place this file next to generate_fig10.py. Run python generate_table1_webp.py
after generating Table1_comparison.csv. Only Matplotlib and Pillow are needed.
The separate OpenSees reference is fixed to NX118 T5 S50. No FEM run is needed.
"""
import argparse
import csv
from decimal import Decimal
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from PIL import features

DEFAULT = Path(__file__).resolve().parent / "output" / "Fig10"
# OpenSees benchmark, C-Shape_local_volumetric_enrichment/output/
# C_contour_graded118_t5_s50_profile.csv at x = 0.5 m, left stress limit.
# C_contour_graded118_t5_s50_solution.npz: displacement.shape = (182263, 3).
# Count prescribed displacements too, as for the CUF displacement unknowns.
FEM_W_MM = Decimal("-3.430925122221406554")
FEM_STRESS_MPA = Decimal("248.0127331436860061")
FEM_DOFS = 182_263 * 3

# Use the order of the published table even when the CSV has been sorted.
TAGS = ["LE"] + [f"TE{i}" for i in range(2, 9)]
for group, first in [(13, 2), (9, 3), (5, 4)]:
    TAGS.extend(f"LE{group}_TE{i}" for i in range(first, 9))


def model_label(tag):
    if "_" not in tag:
        return tag
    le, te = tag.split("_")
    m = int(le[2:])
    # Superscripts reproduce the paper's labels for the three model families.
    return rf"$\mathrm{{LE}}^{{\times {m}}}$-$\mathrm{{TE}}{te[2:]}^{{\times {20-m}}}$"


def read_rows(path):
    records = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for record in csv.DictReader(stream):
            tag = (record.get("tag") or record.get("model") or "").strip()
            if tag.upper().startswith("ABAQUS"):
                continue
            if tag not in TAGS or tag in records:
                raise ValueError(f"Unknown or duplicate model: {tag!r}")
            records[tag] = record
    missing = set(TAGS) - records.keys()
    if missing:
        raise ValueError("Missing models: " + ", ".join(sorted(missing)))

    rows = []
    for tag in TAGS:
        r = records[tag]
        # Fixed decimal places in Table 1. This also handles CSV exports
        # that dropped trailing zeros. Stress is converted from MPa to 100 MPa.
        dw = {"TE2": 5, "TE3": 5, "TE4": 4, "TE5": 4}.get(tag, 3)
        ds = {"TE2": 5, "TE3": 5, "TE4": 4}.get(tag, 3)

        def values(source, dofs):
            w = Decimal(r[f"w_{source}_mm"])
            s = Decimal(r[f"sigma_{source}_MPa"]) / 100
            if not (w.is_finite() and s.is_finite()):
                raise ValueError(f"Non-finite result for {tag}")
            return (f"{w:.{dw}f}", f"{s:.{ds}f}", str(int(dofs)))

        paper = values("paper", r["dofs_paper"])
        solver = values("CUF", r.get("dofs_solver") or r["dofs_CUF"])
        rows.append((model_label(tag), paper, solver))
    return rows


def render(rows, out, both):
    """Use the same row positions and printed precision in both views."""
    mpl.rcParams.update({"font.family": "DejaVu Serif", "mathtext.fontset": "dejavuserif"})
    _, p5, q5 = rows[TAGS.index("LE13_TE5")]
    note = f"The LE13_TE5 model has {int(q5[2]):,} displacement DOFs. The paper lists {int(p5[2]):,}."
    W = 12 if both else 8.6
    fig, ax = plt.subplots(figsize=(W, 13.5))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, W), ylim=(34.1, 0))
    ax.axis('off')

    def t(x, y, z, size=12, c='#182836', **kw):
        ax.text(x, y, z, ha='center', va='center', fontsize=size, color=c, **kw)

    def h(y, l=0.32, r=W - 0.32, lw=0.75):
        ax.plot([l, r], [y, y], color='#425366', lw=lw)
    t(W / 2, 0.72, 'Table 1.  Thin-walled isotropic C-section beam', 16, weight='bold')
    t(W / 2, 1.46, 'Vertical displacement and axial stress at point B   |   ' + ('Published and computed values' if both else 'CSF-CUF and OpenSees'), 11)
    h(2, lw=1.3)
    t(1.62, 2.95, 'Model', weight='bold')
    xs = [4.4, 7.5, 10.48] if both else [3.83, 5.86, 7.55]
    for x, z in zip(xs, ['$w$ [mm]', '$\\sigma_{yy}$ [$10^2$ MPa]', 'DOFs']):
        t(x, 2.55 if both else 2.95, z, 12, weight='bold')
        if both:
            h(2.98, x - 1.39, x + 1.39, 0.45)
            t(x - 0.73, 3.37, 'Paper', 10)
            t(x + 0.73, 3.37, 'Computed', 10, '#006766')
    h(3.83)
    # The reference belongs only in the computed column. It is excluded
    # from the comparison with the 26 published CUF models.
    y = 4.34
    t(1.62, y, "OpenSees H20 (S50)", 10.6, "#006766", weight="bold")
    reference = (f"{FEM_W_MM:.3f}", f"{FEM_STRESS_MPA / 100:.3f}", str(FEM_DOFS))
    for x, value in zip(xs, reference):
        t(x + (0.73 if both else 0), y, value.replace("-", "−"), 11.5,
          "#006766", weight="bold")
    h(y + 0.55)
    y += 1.13
    for j, (label, p, q) in enumerate(rows, 1):
        if j in [2, 9, 16, 22]:
            h(y - 0.38)
            y += 0.19
        t(1.62, y, label, 11.8)
        for x, a, b in zip(xs, p, q):
            if both:
                t(x - 0.73, y, a.replace('-', '−'), 11.5)
            value = b
            t(x + (0.73 if both else 0), y, value.replace('-', '−'), 11.5, '#aa360f' if both and a != b else '#182836')
        y += 0.94
    h(y - 0.39, lw=1.3)
    t(W / 2, y + 0.23, "OpenSees H20 (NX118 T5 S50) is the independent 3D reference for this benchmark.", 10, "#006766")
    y += 0.65
    t(W / 2, y + 0.24, 'CSF-CUF results are rounded to the precision of the published values.', 10)
    t(W / 2, y + 0.85, 'Orange marks differences at the printed precision.' if both else note, 10, '#aa360f' if both else '#182836')
    t(W / 2, y + 1.49, 'Carrera, Zappino & Li (2018), Table 1   |   DOI 10.1016/j.compositesb.2017.08.008', 9)
    name = 'Table1_comparison.webp' if both else 'Table1_CSF_CUF.webp'
    fig.savefig(out / name, dpi=180, pil_kwargs={'lossless': True})
    plt.close(fig)
    print(out / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DEFAULT / "Table1_comparison.csv")
    parser.add_argument("--out", type=Path, default=DEFAULT)
    args = parser.parse_args()
    if not features.check("webp"):
        parser.error("Pillow needs WebP support.")
    if not args.csv.is_file():
        parser.error(f"Missing {args.csv}. Run generate_fig10.py first.")
    rows = read_rows(args.csv)
    args.out.mkdir(parents=True, exist_ok=True)
    for comparison in (False, True):
        render(rows, args.out, comparison)


if __name__ == "__main__":
    main()
