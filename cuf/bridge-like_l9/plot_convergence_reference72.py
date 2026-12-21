#!/usr/bin/env python3
"""Reproduce the two-panel displacement comparison with English annotations.

Usage:
    python plot_convergence_reference72.py
    python plot_convergence_reference72.py --output comparison.png --dpi 300

Dependency: matplotlib (no CSF solver or input archive is required).
By default, the PNG is saved beside this script.

IMPORTANT
This is a plotting script, not a numerical integration script. The embedded
full-precision values are the previously computed volumetric relative L2
norms for the saved eq3 displacement fields. Editing these arrays changes
only the plotted data; it does not recompute the fields or their norms.

Metric for EACH loading case:
    100 * sqrt(integral_V |u_N - u_72|^2 dV)
        / sqrt(integral_V |u_72|^2 dV)
Here |u|^2 = ux^2 + uy^2 + uz^2. Bending uses the bending72 denominator;
torsion uses the torsion72 denominator. The reference field itself is
integrated in the denominator, not a difference field.

Source of the embedded values:
- Bending14/21/28/56/72 and torsion14/21/28/56:
  torsion_lagrangeL9_56domains_FEM10.zip
- Torsion72: response_eq3.zip
- All selected fields: eq3, ten uniform longitudinal finite elements,
  polynomial degree 6, beam length 100 m.
- Volume integration: 72 common sectional Q4 cells, ten longitudinal
  intervals, seven longitudinal Gauss points and 16x16 sectional points;
  checked against 20x20 sectional points. Original fields were evaluated
  at common physical coordinates; nodal coefficient vectors were not
  subtracted across different meshes.

Interpretation:
The 72-domain field is a numerical reference, not an exact solution. Its
zero difference from itself does not establish asymptotic convergence.
Successive inter-mesh differences do not contract regularly. These data
are not a certified error estimate or a Richardson/GCI extrapolation.

Mathematical background (not sources of the embedded numerical results):
- Brenner & Scott (2008), The Mathematical Theory of Finite Element
  Methods, 3rd ed. DOI: 10.1007/978-0-387-75934-0 (norms).
- Ern & Guermond (2004), Theory and Practice of Finite Elements.
  DOI: 10.1007/978-1-4757-4355-5 (FEM maps and quadrature).
- NIST DLMF, section 3.5(v): https://dlmf.nist.gov/3.5.E20_1
The fixed reference and normalization are explicit analysis choices,
not a certified estimator attributed to these references.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

DOMAINS = (14, 21, 28, 56, 72)
BENDING_PERCENT = (
    0.2895561445259496,
    0.2743723320447066,
    0.23506903515534214,
    0.21254184367451132,
    0.0,
)
TORSION_PERCENT = (
    3.294189473049446,
    3.169235093180376,
    2.887279345342663,
    2.823414403697572,
    0.0,
)


def plot_comparison(output: Path, dpi: int = 200) -> None:
    """Save the English two-panel figure, using separate vertical scales."""
    if dpi <= 0:
        raise ValueError("dpi must be positive")
    fig, axes = plt.subplots(2, 1, figsize=(9, 8.6))
    fig.subplots_adjust(left=0.13, right=0.96, top=0.79,
                        bottom=0.18, hspace=0.58)
    cases = (
        ("Bending", BENDING_PERCENT, "#216d86"),
        ("Torsion", TORSION_PERCENT, "#b85a21"),
    )
    for ax, (name, values, color) in zip(axes, cases):
        ax.plot(DOMAINS, values, "o--", color=color, markersize=6, linewidth=1.6)
        ax.set_xlim(10, 76)
        ax.set_ylim(-max(values) * 0.12, max(values) * 1.25)
        ax.set_xticks(DOMAINS)
        ax.axhline(0, color="#666666", linewidth=0.7)
        ax.grid(axis="y", alpha=0.23)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_title(f"{name} — reference: the 72-domain {name.lower()} field",
                     fontsize=11, fontweight="bold", loc="left", pad=12)
        ax.set_ylabel("Relative L² displacement difference (%)", fontsize=10)
        ax.set_xlabel("Number of sectional domains", fontsize=10)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:g}"))
        for domains, value in zip(DOMAINS, values):
            label = "0 (reference)" if domains == 72 else f"{value:.6f}%"
            offset = ((0, -18) if domains == 21 else
                      ((-12, 8) if domains == 72 else (0, 8)))
            ax.annotate(label, (domains, value), xytext=offset,
                        textcoords="offset points", ha="center", fontsize=9,
                        fontweight="bold", color=color)
    fig.suptitle("Volumetric displacement differences\n"
                 "relative to the respective 72-domain fields",
                 fontsize=15, fontweight="bold", y=0.97)
    fig.text(0.5, 0.87,
             "All results: eq3 · 10 longitudinal finite elements of degree 6\n"
             "100 × L² norm of (uN − u72) / L² norm of u72",
             ha="center", fontsize=10)
    fig.text(0.5, 0.065,
             "Each case uses its own reference field. The panels use different vertical scales.\n"
             "The reference is not the exact solution; zero at 72 does not prove convergence.\n"
             "Dashed lines are visual guides, not a fitted convergence law.",
             ha="center", fontsize=9)
    fig.text(0.5, 0.018,
             "Previously computed data; this script plots the results without recomputing the volume integrals.",
             ha="center", fontsize=8, color="#555555")
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        fig.savefig(output, dpi=dpi, facecolor="white")
    finally:
        plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path,
                        default=Path(__file__).parent / "bending_torsion_reference72_EN.png",
                        help="Output figure path (default: beside this script).")
    parser.add_argument("--dpi", type=int, default=200, help="PNG resolution; default: 200.")
    args = parser.parse_args()
    if args.dpi <= 0:
        parser.error("--dpi must be positive")
    plot_comparison(args.output, args.dpi)
    print(f"Saved: {args.output}")


if __name__ == "__main__":
    main()
