"""Dimensional CUF displacement report, independent of material normalization.

Install in csf/cuf/adapters/output/ next to carrera_post.py. The original
Carrera adapter remains unchanged. This adapter works on the solved field
and CSF section geometry, without reading E, G, loads or reference lengths
for normalization. All reported displacements use the solver's length unit
(mm for the present N-mm-MPa beam models).

The existing Carrera extrema engine is reused solely as a numerical search
engine. Its mandatory scaling fields are set to unity, and this report
prints the original 'value' and 'signed_value' fields, not 'scaled_value'.

The paper axis convention is retained for compatibility with the earlier
tables: (ux, uy, uz) = (-uz_solver, uy_solver, ux_solver). Locations remain
in solver/CSF coordinates (x, y, z).
"""
from __future__ import annotations

import argparse
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from .carrera_post import (
    _field_for_carrera_report,
    _global_extrema,
    _section_extrema,
)


COMPONENTS = ("ux", "uy", "uz")
BENDING_TYPES = {
    "carrera_bending_halfwave",
    "carrera_bending_bottom_surface_halfwave",
    "surface_halfwave_transverse_supported",
}
TORSION_TYPES = {
    "torsion_halfwave_transverse_supported",
    "carrera_torsion_halfwave",
}


def _physical_spec(problem_definition):
    """Preserve historical extrema criteria for recognized beam problems.

    Other problems use the maximum absolute value of all three components.
    This choice concerns the search criterion only, never normalization.
    """
    problem_type = str(problem_definition.problem_type)
    operations = dict.fromkeys(COMPONENTS, "max_abs")
    if problem_type in BENDING_TYPES:
        operations.update(ux="max", uz="max")
    elif problem_type in TORSION_TYPES:
        operations.update(uz="max")

    return {
        "operations": operations,
        # Identity only: the reused search helpers expect these keys.
        # The report below does not use their 'scaled_value' output.
        "factor": 1.0,
        "scales": dict.fromkeys(COMPONENTS, 1.0),
    }


def _format_physical_report(u, model_bridge, case, problem_definition):
    """Search the physical section field and print dimensional extrema.

    Longitudinal extrema retain the existing sampled-station procedure;
    this is not a continuous longitudinal optimization. The transverse
    search retains the original polynomial or numerical extrema methods.
    """
    if not callable(u):
        raise TypeError("u must be the callable solved displacement field")
    x0, x1 = float(u.x_start), float(u.x_end)
    if not (np.isfinite(x0) and np.isfinite(x1) and x1 > x0):
        raise ValueError("Invalid solution longitudinal range")

    stations = tuple(float(s) for s in case.sampling.stations)
    if not stations or any(not 0.0 <= s <= 1.0 for s in stations):
        raise ValueError("sampling.stations must contain fractions in [0,1]")

    spec = _physical_spec(problem_definition)
    cache = {}
    maxima = _global_extrema(u, model_bridge, case, spec, section_cache=cache)

    def label(component):
        if spec["operations"][component] == "max_abs":
            return f"|{component}|_max"
        return f"{component}_max"

    def row(component, data):
        return (
            f"{component:<10}{spec['operations'][component]:<10}"
            f"{data['value']:>17.9e}{data['signed_value']:>17.9e}"
            f"{data['x']:>12.3f}{data['y']:>12.3f}{data['z']:>12.3f}"
        )

    heading = (
        f"{'component':<10}{'criterion':<10}"
        f"{'extreme [mm]':>17}{'signed [mm]':>17}"
        f"{'x [mm]':>12}{'y [mm]':>12}{'z [mm]':>12}"
    )

    lines = [
        "CSF-CUF - DIMENSIONAL DISPLACEMENTS",
        "===================================",
        "No displacement normalization or material reference.",
        "Units: mm (for N-mm-MPa inputs).",
        "Components: ux=-uz_solver, uy=uy_solver, uz=ux_solver.",
        "Locations: solver/CSF coordinates.",
        f"Longitudinal search stations: {max(3, int(case.sampling.displacement_samples))}",
        "",
        "GLOBAL MAXIMUM DISPLACEMENTS [mm]",
        f"{'model':<12}" + "".join(f"{label(c):>19}" for c in COMPONENTS),
        f"{'CSF-CUF':<12}" + "".join(f"{maxima[c]['value']:>19.9e}" for c in COMPONENTS),
        "",
        "LOCATIONS OF GLOBAL MAXIMA",
        heading,
        *(row(c, maxima[c]) for c in COMPONENTS),
    ]

    for s in stations:
        x = x0 + s * (x1 - x0)
        section = cache.get(x)
        if section is None:
            section = _section_extrema(u, model_bridge, x, spec)
        lines.extend([
            "",
            f"SECTION (x-x0)/L = {s:.3f}   x = {x:.3f} mm",
            heading,
            *(row(c, section[c]) for c in COMPONENTS),
        ])
    return "\n".join(lines) + "\n"


def write_outputs(u, model_bridge, case, problem_definition, *, equilibration_iterations=None):
    """Standard CSF-CUF output-adapter entry point."""
    field = _field_for_carrera_report(
        u, case, equilibration_iterations=equilibration_iterations
    )
    text = _format_physical_report(field, model_bridge, case, problem_definition)
    output_dir = Path(case.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    suffix = "" if equilibration_iterations is None else f"_eq{int(equilibration_iterations)}"
    path = output_dir / f"displacement{suffix}.txt"
    path.write_text(text, encoding="utf-8")
    return (path,)


def main():
    """Regenerate the report from an existing CUF checkpoint without solving."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--problem", required=True, type=Path)
    parser.add_argument("--samples", type=int, default=201,
                        help="Number of longitudinal search stations")
    parser.add_argument("--stations", type=float, nargs="+", default=[0.0, 0.5],
                        help="Sections to report, as fractions of member length")
    parser.add_argument("--output", type=Path, help="Optional text report path")
    args = parser.parse_args()
    if args.samples < 3:
        parser.error("--samples must be at least 3")

    from csf.cuf.csf_bridge import CSFCUFModelBridge
    from csf.cuf.problem.problem_api import load_problem
    from csf.cuf.solver.compiled_field import CompiledDisplacementField

    field = CompiledDisplacementField.load(args.checkpoint)
    bridge = CSFCUFModelBridge.from_yaml(args.model)
    problem = load_problem(args.problem)
    case = SimpleNamespace(sampling=SimpleNamespace(
        displacement_samples=args.samples, stations=args.stations))
    report = _format_physical_report(field, bridge, case, problem)
    output = args.output or args.checkpoint.with_name(
        args.checkpoint.name.removesuffix(".cuf.npz") + "_displacement.txt")
    if output.resolve() in (p.resolve() for p in (args.checkpoint, args.model, args.problem)):
        parser.error("--output must not overwrite an input file")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report, encoding="utf-8")
    print(report, end="")
    print(f"Saved: {output}")


if __name__ == "__main__":
    main()
