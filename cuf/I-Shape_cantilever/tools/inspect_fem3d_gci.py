"""Inspect the latest FEM3D GCI report without rerunning the solver."""

import argparse
import json
import math
import os
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", type=Path, default=Path("fem3d/convergence_gci"),
        help="GCI results directory (default: fem3d/convergence_gci)",
    )
    parser.add_argument(
        "--expected-mesh", type=int, nargs=3, metavar=("NX", "NU", "NV"),
        help="Optionally check the selected mesh against a reference mesh",
    )
    args = parser.parse_args()

    runs = sorted(
        (p for p in args.input.glob("run_*")
         if p.is_dir() and p.name[4:].isdigit()),
        key=lambda p: int(p.name[4:]),
    )
    if not runs:
        print(f"ERROR: No numbered GCI run found in {args.input}", file=sys.stderr)
        return 1

    run = runs[-1]
    report = run / "convergence_result.json"
    try:
        gci = json.loads(report.read_text(encoding="utf-8-sig"))
        if not isinstance(gci, dict):
            raise ValueError("The report must contain a JSON object.")
    except (OSError, ValueError) as exc:
        print(f"ERROR: Cannot read {report}: {exc}", file=sys.stderr)
        return 1

    eligible = (
        gci.get("method") == "gci"
        and gci.get("gci_selection_criterion_met") is True
    )
    mesh = gci.get("selected_mesh_divisions")
    estimate = gci.get("selected_gci_pct")
    estimate_text = (
        f"{estimate:.8f} %"
        if isinstance(estimate, (int, float))
        and not isinstance(estimate, bool) and math.isfinite(estimate)
        else "Not available"
    )
    regime = gci.get("asymptotic_regime_status")
    regime_text = "Not assessed" if regime == "not_assessed" else (regime or "Not reported")
    checkpoint = gci.get("selected_npz")
    matches = mesh == args.expected_mesh if args.expected_mesh is not None else None

    print("\n" + "=" * 60)
    print("FEM3D - GCI MESH SELECTION")
    print("=" * 60)
    print(f"Run directory       : {run}")
    print(f"Selected mesh       : {gci.get('selected_mesh') or 'Not available'}")
    print(f"Selected step       : {gci.get('selected_step') if gci.get('selected_step') is not None else 'Not available'}")
    print(f"Estimated GCI       : {estimate_text}")
    print(f"Asymptotic regime   : {regime_text}")
    print(f"Selection criterion : {'PASSED' if eligible else 'NOT MET'}")
    if matches is not None:
        expected = ' x '.join(map(str, args.expected_mesh))
        print(f"Expected mesh       : {expected}")
        print(f"Reference mesh      : {'MATCHED' if eligible and matches else 'NOT MATCHED'}")
    print("-" * 60)
    print("Selected checkpoint:")
    print(os.path.relpath(checkpoint) if isinstance(checkpoint, str) and checkpoint else "Not available")
    print("=" * 60)
    print("Report inspection only; the GCI is not recomputed.")
    print("Mesh selection alone does not establish asymptotic convergence.")

    if not eligible:
        print("ERROR: No eligible GCI selection.", file=sys.stderr)
        return 1
    if matches is False:
        print("ERROR: Selection differs from the expected mesh.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
