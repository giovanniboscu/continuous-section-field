"""Bridge-specific response sampling on physical boundary material points.

Adapted to the public write_outputs contract of the upstream post adapter.
The section origin lies in the cavity: it must not be reported as a zero
material displacement. Both torsional TOP load corners are reported here.
This is a displacement report; checkpoints/field plotting remain solver tasks.
"""
from pathlib import Path
import math
import numpy as np


def physical_points(section_provider, x):
    vertices = tuple((float(y), float(z))
                     for domain in section_provider.domains(float(x))
                     for y, z in domain.vertices)
    if not vertices:
        raise ValueError("Empty bridge section")
    zmin, zmax = min(p[1] for p in vertices), max(p[1] for p in vertices)
    tolerance = 1e-10*max(1., abs(zmin), abs(zmax))
    top = tuple(p for p in vertices if math.isclose(p[1], zmax, rel_tol=0., abs_tol=tolerance))
    bottom = tuple(p for p in vertices if math.isclose(p[1], zmin, rel_tol=0., abs_tol=tolerance))
    tl, tr = min(top), max(top)
    bl, br = min(bottom), max(bottom)
    # These midpoint choices are specific to this connected bridge deck/slab.
    return (("top_left", *tl), ("top_mid", (tl[0]+tr[0])/2, zmax),
            ("top_right", *tr), ("bottom_left", *bl),
            ("bottom_mid", (bl[0]+br[0])/2, zmin), ("bottom_right", *br))


def write_outputs(u, model_bridge, case, problem_definition, *, equilibration_iterations=None):
    out = Path(case.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    suffix = "" if equilibration_iterations is None else f"_eq{int(equilibration_iterations)}"
    path = out/f"response{suffix}.txt"
    x0, x1 = float(u.x_start), float(u.x_end)
    lines = ["BRIDGE-LIKE L9 RESPONSE", "=======================",
             f"case = {case.name}", f"problem.type = {problem_definition.problem_type}",
             "units: x,y,z,ux,uy,uz in m", "",
             "x/L  x  y  z  point  ux  uy  uz"]
    for ratio in map(float, case.sampling.stations):
        x = x0+ratio*(x1-x0)
        for name, y, z in physical_points(model_bridge.section_provider, x):
            value = np.asarray(u(x, y, z), dtype=float)
            if value.shape != (3,) or not np.all(np.isfinite(value)):
                raise ValueError(f"Invalid displacement at {name}, x={x}")
            lines.append(f"{ratio:.6g} {x:.12e} {y:.12e} {z:.12e} {name} "
                         f"{value[0]:.12e} {value[1]:.12e} {value[2]:.12e}")
    path.write_text("\n".join(lines)+"\n", encoding="utf-8")
    print(f"written: {path}")
    return (path,)
