# Version: CSF-CUF pure displacement-field evaluator - 2026-12-25
#!/usr/bin/env python3
"""Evaluate displacement, gradient and strain from a pure CUF NPZ."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from csf.cuf.solver.compiled_field import CompiledDisplacementField


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Load a self-contained CUF .cuf.npz checkpoint and evaluate the "
            "continuous displacement, displacement gradient and strain "
            "at one physical point. Constitutive matrix and stress require "
            "the separate physical model and are not evaluated by this tool."
        )
    )
    parser.add_argument("checkpoint", type=Path, help="Path to the .cuf.npz file")
    parser.add_argument("--x", type=float, required=True, help="Longitudinal coordinate")
    parser.add_argument("--y", type=float, required=True, help="Section y coordinate")
    parser.add_argument("--z", type=float, required=True, help="Section z coordinate")
    return parser


def _print_vector(title: str, labels, values) -> None:
    print(title)
    for label, value in zip(labels, values):
        print(f"  {label:<10s} = {float(value):.16e}")
    print()


def _print_matrix(title: str, matrix: np.ndarray) -> None:
    print(title)
    for row in np.asarray(matrix, dtype=float):
        print("  " + " ".join(f"{float(value): .16e}" for value in row))
    print()


def main() -> None:
    args = build_parser().parse_args()

    field = CompiledDisplacementField.load(args.checkpoint)
    x = float(args.x)
    y = float(args.y)
    z = float(args.z)

    displacement = field(x, y, z)
    gradient = field.displacement_gradient(x, y, z)
    strain = field.strain(x, y, z)
    print(f"Checkpoint : {args.checkpoint}")
    print(f"Point      : x={x:g}, y={y:g}, z={z:g}")
    print()

    _print_vector(
        "DISPLACEMENT",
        ("ux", "uy", "uz"),
        displacement,
    )

    _print_matrix(
        "DISPLACEMENT GRADIENT  [rows=u components, columns=x,y,z]",
        gradient,
    )

    _print_vector(
        "STRAIN",
        (
            "epsilon_xx",
            "epsilon_yy",
            "epsilon_zz",
            "gamma_yz",
            "gamma_xz",
            "gamma_xy",
        ),
        strain,
    )

    print(
        "CONSTITUTIVE MATRIX AND STRESS: not evaluated. "
        "The NPZ contains only the displacement representation; "
        "the separate physical model is required."
    )


if __name__ == "__main__":
    main()
