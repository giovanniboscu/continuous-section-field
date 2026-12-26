"""Report dimensional nodal displacement extrema from OpenSees H8 NPZ files.

No model or problem YAML is needed: the saved nodal displacements are used
directly, without E, section reference dimensions, load amplitudes or any
normalization. In the N-mm-MPa model convention the length unit is mm.

Axis convention and criteria match the CSF-CUF displacement_post adapter:
    (ux, uy, uz) = (-uz_solver, uy_solver, ux_solver).
Bending: max ux, max absolute uy, max uz.
Torsion: max absolute ux and uy, max uz.
Generic: max absolute value for all components.
Locations remain in the solver/CSF coordinates.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np


COMPONENTS = ("ux", "uy", "uz")
BENDING_LOADS = {"actual_surface_halfwave_global_z"}
TORSION_LOADS = {"torsion_halfwave_line_pair_global_z_dx"}


def report(checkpoint: Path, kind: str = "auto") -> str:
    with np.load(checkpoint, allow_pickle=False) as data:
        if str(data["status"].item()) != "solved_opensees":
            raise ValueError(f"{checkpoint}: checkpoint is not a solved OpenSees result")
        nodes = np.asarray(data["nodes"], dtype=float)
        u = np.asarray(data["displacement"], dtype=float)
        mesh = np.asarray(data["mesh_divisions"], dtype=int)
        load = str(data["load_definition"].item()) if "load_definition" in data else ""
        elements = len(data["elements"])

    if (nodes.ndim != 2 or nodes.shape[1] != 3 or nodes.shape != u.shape
            or not len(nodes) or mesh.shape != (3,)
            or not np.isfinite(nodes).all() or not np.isfinite(u).all()):
        raise ValueError(f"{checkpoint}: invalid nodal coordinates or displacements")

    if kind == "auto":
        if load in BENDING_LOADS:
            kind = "bending"
        elif load in TORSION_LOADS:
            kind = "torsion"
        else:
            kind = "generic"
    criteria = dict.fromkeys(COMPONENTS, "max_abs")
    if kind == "bending":
        criteria.update(ux="max", uz="max")
    elif kind == "torsion":
        criteria.update(uz="max")

    # The trilinear H8 shape functions are nonnegative on the reference cube.
    # Therefore each displacement component attains its extrema at nodes.
    paper_u = np.column_stack((-u[:, 2], u[:, 1], u[:, 0]))
    rows = []
    for c, values in zip(COMPONENTS, paper_u.T):
        operation = criteria[c]
        index = int(np.argmax(np.abs(values) if operation == "max_abs" else values))
        signed = float(values[index])
        value = abs(signed) if operation == "max_abs" else signed
        rows.append((c, operation, index, value, signed))

    lines = [
        "FEM3D - DIMENSIONAL DISPLACEMENTS",
        "=================================",
        f"Checkpoint: {checkpoint}",
        f"Criterion profile: {kind}; load: {load or 'unknown'}",
        f"Mesh: nx={mesh[0]}, nu={mesh[1]}, nv={mesh[2]}; nodes={len(nodes)}; H8={elements}",
        "No displacement normalization or material reference.",
        "Units: mm (for N-mm-MPa inputs).",
        "Components: ux=-uz_solver, uy=uy_solver, uz=ux_solver.",
        "Locations: solver/CSF coordinates.",
        "",
        "GLOBAL MAXIMUM DISPLACEMENTS [mm]",
        f"{'model':<12}" + "".join(
            f"{(f'|{c}|_max' if op == 'max_abs' else f'{c}_max'):>19}"
            for c, op, *_ in rows),
        f"{'FEM3D':<12}" + "".join(f"{v:>19.9e}" for _, _, _, v, _ in rows),
        "",
        "LOCATIONS OF GLOBAL MAXIMA",
        f"{'component':<10}{'criterion':<10}{'extreme [mm]':>17}"
        f"{'signed [mm]':>17}{'x [mm]':>12}{'y [mm]':>12}{'z [mm]':>12}",
    ]
    for c, op, index, value, signed in rows:
        x, y, z = nodes[index]
        lines.append(
            f"{c:<10}{op:<10}{value:>17.9e}{signed:>17.9e}"
            f"{x:>12.3f}{y:>12.3f}{z:>12.3f}"
        )
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoints", type=Path, nargs="+")
    parser.add_argument("--kind", choices=["auto", "bending", "torsion", "generic"],
                        default="auto", help="Extrema criterion profile")
    parser.add_argument("--save", action="store_true",
                        help="Also write a dimensional TXT next to each NPZ")
    args = parser.parse_args()
    for path in args.checkpoints:
        result = report(path, args.kind)
        print(result)
        if args.save:
            output = path.with_name(path.stem + "_displacement.txt")
            output.write_text(result, encoding="utf-8")
            print(f"Saved: {output}")


if __name__ == "__main__":
    main()
