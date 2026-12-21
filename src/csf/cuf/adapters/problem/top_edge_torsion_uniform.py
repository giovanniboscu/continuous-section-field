"""Load-only composite adaptation of the upstream bridge torsion adapter.

Source: giovanniboscu/continuous-section-field, commit
7e99ab1f66656b0377bb41b67ae673caa3d605d6,
cuf/bridge-like/adapters/loads/bridge_top_edge_torsion_uniform.py.
License: GPL-3.0-only, as the upstream project; see the package LICENSE.

At each x, +amplitude acts along global z at the LEFTMOST TOP vertex;
-amplitude acts at the RIGHTMOST TOP vertex. Intensities are force per unit
longitudinal length, not pressure and not torque. No boundary conditions
are imported or imposed by this module.
"""
from __future__ import annotations
import math
from collections.abc import Mapping
import numpy as np
from csf.cuf.numerics import all_vertices, transverse_bounds
from csf.cuf.adapters.problem._load_vector import assemble_distributed_load_vector


def moving_load_points(section_provider, x):
    x = float(x)
    _, _, z_min, z_max = transverse_bounds(section_provider, x)
    tolerance = 1e-10*max(1., abs(float(z_min)), abs(float(z_max)))
    vertices = tuple((float(y), float(z)) for y, z in all_vertices(section_provider, x))
    top = tuple(p for p in vertices
                if math.isclose(p[1], float(z_max), rel_tol=0., abs_tol=tolerance))
    if not top:
        raise ValueError(f"No CSF vertex on the maximum-z boundary at x={x}")
    plus, minus = min(top, key=lambda p: p[0]), max(top, key=lambda p: p[0])
    if plus[0] == minus[0]:
        raise ValueError("The selected top corners have zero transverse lever arm")
    return plus, minus


class UniformTorsionalLinePairProjector:
    def __init__(self, *, section_provider, basis, x0, x1, amplitude):
        self.section_provider, self.basis = section_provider, basis
        self.x0, self.x1 = float(x0), float(x1)
        self.amplitude = float(amplitude)
        if not (math.isfinite(self.x0) and math.isfinite(self.x1) and self.x1>self.x0):
            raise ValueError("Longitudinal domain must have finite x1 > x0")
        if not math.isfinite(self.amplitude):
            raise ValueError("amplitude must be finite")
        self._cache = {}

    def generalized_vector(self, x):
        x = float(x)
        if x in self._cache:
            return self._cache[x]
        plus, minus = moving_load_points(self.section_provider, x)
        values = self.amplitude*np.array([
            self.basis.value(tau, *plus, x=x)-self.basis.value(tau, *minus, x=x)
            for tau in range(1, int(self.basis.size)+1)
        ], dtype=float)
        if not np.all(np.isfinite(values)):
            raise ValueError(f"Non-finite torsional generalized loads at x={x}")
        values.setflags(write=False)
        self._cache[x] = values
        return values


class _ModeField:
    def __init__(self, projector, tau):
        self.projector, self.tau = projector, int(tau)
    def value(self, x):
        return float(self.projector.generalized_vector(float(x))[self.tau-1])


class UniformTopEdgeTorsion:
    def __init__(self, *, amplitude):
        self.amplitude = float(amplitude)

    def build_load_vector(self, *, section_provider, basis, mesh, dof_layout,
                          longitudinal_integrator, x0, x1):
        if int(basis.size) != int(dof_layout.basis_size):
            raise ValueError("CUF basis size and DOF layout disagree")
        projector = UniformTorsionalLinePairProjector(
            section_provider=section_provider, basis=basis,
            x0=x0, x1=x1, amplitude=self.amplitude,
        )
        fields = tuple(_ModeField(projector, tau)
                       for tau in range(1, int(basis.size)+1))
        vector = assemble_distributed_load_vector(
            mesh=mesh, dof_layout=dof_layout,
            longitudinal_integrator=longitudinal_integrator,
            component="z", fields=fields,
        )
        return vector, projector

    def tracked_points(self, section_provider, x):
        plus, minus = moving_load_points(section_provider, x)
        return (("positive_corner", *plus), ("negative_corner", *minus))


def build_problem(problem_type, options):
    if problem_type != "composite":
        raise ValueError("bridge_top_edge_torsion_uniform expects problem.type: composite")
    if not isinstance(options, Mapping):
        raise TypeError("problem.load must be a mapping")
    if set(options)-{"amplitude"}:
        raise ValueError(f"Unknown torsion options: {sorted(map(str, set(options)-{'amplitude'}))}")
    value = options.get("amplitude", 1.0)
    if isinstance(value, bool):
        raise TypeError("amplitude must be a finite number")
    try:
        value = float(value)
    except (TypeError, ValueError) as exc:
        raise TypeError("amplitude must be a finite number") from exc
    if not math.isfinite(value):
        raise ValueError("amplitude must be finite")
    return UniformTopEdgeTorsion(amplitude=value)
