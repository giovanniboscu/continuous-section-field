#!/usr/bin/env python3
"""Report FEM3D/OpenSees H8 displacement maxima in Carrera Table 9/10 format.

Usage:
    python3 fem_carrera_tables.py path/to/torsion/solution.npz
    python3 fem_carrera_tables.py path/to/bending/solution.npz path/to/torsion/solution.npz

The physical case, model, section and published normalization are resolved
from checkpoint metadata and the existing CSF-CUF Carrera output adapter.
No CUF numerical results are used to compute FEM displacement extrema.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from csf.cuf.csf_bridge import CSFCUFModelBridge
from csf.cuf.problem.problem_api import load_problem
from csf.cuf.adapters.output.carrera_post import _report_spec


COMPONENTS = ("ux", "uy", "uz")


def _scalar_string(data, name: str) -> str:
    value = np.asarray(data[name])
    if value.ndim != 0:
        raise ValueError(f"Expected a scalar '{name}' in FEM checkpoint")
    return str(value.item())


def _extreme(values: np.ndarray, operation: str) -> tuple[int, float]:
    if operation == "max_abs":
        idx = int(np.argmax(np.abs(values)))
        return idx, float(abs(values[idx]))
    if operation == "max":
        idx = int(np.argmax(values))
        return idx, float(values[idx])
    if operation == "min":
        idx = int(np.argmin(values))
        return idx, float(values[idx])
    raise ValueError(f"Unsupported Carrera criterion: {operation}")


def report(checkpoint: Path, *, model_override: Path | None = None,
           problem_override: Path | None = None) -> None:
    checkpoint = checkpoint.resolve()
    with np.load(checkpoint, allow_pickle=False) as data:
        status = _scalar_string(data, "status")
        if status != "solved_opensees":
            raise ValueError(f"{checkpoint}: expected solved_opensees, got {status!r}")

        nodes = np.asarray(data["nodes"], dtype=float)
        displacement = np.asarray(data["displacement"], dtype=float)
        x0 = float(np.asarray(data["x0"]).item())
        x1 = float(np.asarray(data["x1"]).item())
        mesh_divisions = np.asarray(data["mesh_divisions"], dtype=int)
        model_path = Path(model_override) if model_override else Path(_scalar_string(data, "model_path"))
        problem_path = Path(problem_override) if problem_override else Path(_scalar_string(data, "problem_path"))

    if (nodes.ndim != 2 or nodes.shape[1] != 3
            or displacement.shape != nodes.shape or len(nodes) == 0
            or not np.isfinite(nodes).all() or not np.isfinite(displacement).all()):
        raise ValueError(f"{checkpoint}: invalid FEM nodes/displacement array")
    if x1 <= x0 or mesh_divisions.shape != (3,):
        raise ValueError(f"{checkpoint}: invalid longitudinal range or mesh divisions")
    if not model_path.is_file() or not problem_path.is_file():
        raise FileNotFoundError(
            f"Original model/problem YAML unavailable:\n  model={model_path}\n"
            f"  problem={problem_path}\n"
            "Use --model and --problem if the checkpoint was moved."
        )

    # Reuse the SAME geometry/material-dependent nondimensionalization and
    # criteria as the CSF-CUF Table 9/Table 10 postprocessor.
    bridge = CSFCUFModelBridge.from_yaml(model_path)
    problem = load_problem(problem_path)
    section_span = SimpleNamespace(x_start=x0, x_end=x1)
    spec = _report_spec(None, problem, bridge, section_span)

    # Carrera paper axes: (ux, uy, uz)_paper = (-uz, uy, ux)_solver.
    # Each stdBrick H8 displacement component is a convex combination of
    # its nodal values on the natural [-1,1]^3 cube; its global extrema are
    # therefore attained at FEM nodes, without any sampling grid.
    paper_u = np.column_stack((-displacement[:, 2],
                                displacement[:, 1],
                                displacement[:, 0]))
    results = []
    for component, values in zip(COMPONENTS, paper_u.T):
        index, physical_value = _extreme(values, spec["operations"][component])
        scaled_value = (float(spec["scales"][component])
                        * float(spec["factor"]) * physical_value)
        results.append((component, index, physical_value, scaled_value))

    table_number = int(spec["table"])
    title = "BENDING" if table_number == 9 else "TORSION"
    print(f"\nTABLE {table_number} - FEM3D OPENSees H8 - {title}")
    print("=" * 77)
    print(f"Checkpoint: {checkpoint}")
    print(f"Model:      {model_path}")
    print(f"Problem:    {problem_path}")
    print(f"Mesh:       nx={mesh_divisions[0]}, nu={mesh_divisions[1]}, nv={mesh_divisions[2]}; nodes={len(nodes)}")
    print("Paper axes: ux=-u_z(FEM), uy=u_y(FEM), uz=u_x(FEM)")
    print("\n" + f"{'model':<12}" + "".join(f"{h:>20}" for h in spec["headers"]))
    print(f"{'FEM3D':<12}" + "".join(f"{value:>20.6f}" for _, _, _, value in results))
    print("\nGLOBAL MAXIMA: NODAL LOCATIONS (mm)")
    print(f"{'component':<12}{'criterion':<14}{'node_id':>10}{'x':>13}{'y':>13}{'z':>13}")
    for component, index, _, _ in results:
        x, y, z = nodes[index]
        print(f"{component:<12}{spec['operations'][component]:<14}{index + 1:>10}"
              f"{x:>13.3f}{y:>13.3f}{z:>13.3f}")
    print("\nThree decimals:")
    print(f"{'FEM3D':<12}" + "".join(f"{value:>20.3f}" for _, _, _, value in results))
    print("=" * 77)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoints", type=Path, nargs="+", help="One or more FEM3D solution.npz files")
    parser.add_argument("--model", type=Path, help="Override stored CSF model path (single checkpoint only)")
    parser.add_argument("--problem", type=Path, help="Override stored problem path (single checkpoint only)")
    args = parser.parse_args()
    if (args.model is not None or args.problem is not None) and len(args.checkpoints) != 1:
        parser.error("--model and --problem are supported with one checkpoint at a time")
    for checkpoint in args.checkpoints:
        report(checkpoint, model_override=args.model, problem_override=args.problem)


if __name__ == "__main__":
    main()
