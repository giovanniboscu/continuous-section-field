# Version: 2.1.0 | CSF-CUF torsional half-wave adapter | 2026-12-07
# CSF-CUF torsional half-wave adapter with transverse end supports.
"""Sinusoidal torsional line-pair problem with Carrera-type end supports.

This adapter reuses the physical load implementation of torsion_halfwave.py:
    + amplitude * sin(pi * (x - x0) / L) at the upper-left vertex,
    - amplitude * sin(pi * (x - x0) / L) at the lower-right vertex,
acting in global z, per unit longitudinal coordinate x (N/mm).
The load trajectories are straight lines joining the selected CSF end vertices.
For the prismatic Carrera Table 10 model these are the original load lines.

Unlike torsion_halfwave.py, this adapter does not clamp the axial displacement.
The supports are the same as in surface_halfwave_transverse_supported.py:
    u_y = u_z = 0 on both end sections;
    (1/L) * integral_x0^x1 u_x(x, 0, 0) dx = 0.
The axial displacement and end warping are otherwise unconstrained.

Case YAML:
    problem:
      yaml: ../../problems/torsion.yaml
      adapter: csf.cuf.adapters.problem.torsion_halfwave_transverse_supported

Problem YAML for Carrera Table 10:
    model:
      csf_yaml: ../models/carrera_double_t_prismatic_csf.yaml
    problem:
      type: carrera_torsion_halfwave
      amplitude: 1.0

The historical problem type is retained as a compatibility alias so that
carrera_post.py can generate Table 10 without modification. The canonical
problem type is torsion_halfwave_transverse_supported.
"""

from __future__ import annotations

from typing import Any
import math

from csf.cuf.numerics import all_vertices

from csf.cuf.adapters.problem.constraints.transverse_supported_integrated_axial import (
    TransverseSupportedIntegratedAxialConstraints,
)
from csf.cuf.adapters.problem.torsion_halfwave import (
    PROBLEM_TYPE as _BASE_PROBLEM_TYPE,
    TorsionHalfWaveProblem,
    build_problem as _build_base_problem,
)


PROBLEM_TYPE = "torsion_halfwave_transverse_supported"
CARRERA_PROBLEM_TYPE = "carrera_torsion_halfwave"


def _physical_load_corners(section_provider: Any, x: float):
    """Select physical torsion corners from CSF, without CUF basis/projection.

    This is the same geometric rule already used in the unchanged CUF
    torsion_halfwave.py: leftmost maximum-z vertex and rightmost minimum-z
    vertex. Equivalence is verified by test_torsion_line_loads.py.
    """
    vertices = tuple((float(y), float(z))
                     for y, z in all_vertices(section_provider, float(x)))
    if not vertices:
        raise ValueError(f"No CSF vertices at x={x}")
    if not all(math.isfinite(y) and math.isfinite(z) for y, z in vertices):
        raise ValueError(f"Non-finite CSF vertices at x={x}")
    z_min = min(z for _, z in vertices)
    z_max = max(z for _, z in vertices)
    tolerance = 1.0e-10 * max(1.0, abs(z_min), abs(z_max))
    top = [p for p in vertices if abs(p[1] - z_max) <= tolerance]
    bottom = [p for p in vertices if abs(p[1] - z_min) <= tolerance]
    return min(top, key=lambda p: p[0]), max(bottom, key=lambda p: p[0])


class TorsionHalfWaveTransverseSupportedProblem(TorsionHalfWaveProblem):
    """One physical law, independent CUF and H8 numerical realizations."""

    # Public physical contract for H8.  CUF still uses the inherited
    # build_load_vector() and build_constraints() unchanged.
    physical_load_definition = "torsion_halfwave_line_pair_global_z_dx"

    def physical_line_loads(self, *, section_provider: Any, x0: float, x1: float):
        """Return the two signed straight line trajectories from CSF vertices.

        Each descriptor gives the endpoints in physical transverse (y,z), the
        global force direction and the line intensity amplitude (N/mm per dx).
        No CUF basis, H8 mesh or material properties enter this definition.
        """
        x0, x1 = float(x0), float(x1)
        if x1 <= x0:
            raise ValueError("Longitudinal interval must satisfy x1 > x0")
        plus0, minus0 = _physical_load_corners(section_provider, x0)
        plus1, minus1 = _physical_load_corners(section_provider, x1)
        return (
            {"name": "positive_corner", "start_yz": tuple(plus0),
             "end_yz": tuple(plus1), "amplitude": self.amplitude,
             "direction": "z", "measure": "dx"},
            {"name": "negative_corner", "start_yz": tuple(minus0),
             "end_yz": tuple(minus1), "amplitude": -self.amplitude,
             "direction": "z", "measure": "dx"},
        )

    @staticmethod
    def physical_line_intensity(amplitude: float, x: float, x0: float, x1: float) -> float:
        """Physical N/mm intensity for H8, independently of CUF projection.

        Equivalent to the unchanged torsion_halfwave.py law, tested at
        longitudinal sample points; physical measure remains global dx.
        """
        length = float(x1) - float(x0)
        if not math.isfinite(length) or length <= 0.0:
            raise ValueError("Invalid half-wave longitudinal domain")
        return float(amplitude) * math.sin(math.pi * (float(x) - float(x0)) / length)

    @staticmethod
    def physical_boundary_condition():
        """The same physical end supports and axial gauge as build_constraints."""
        return {"kind": "transverse_end_supports",
                "locations": ("start", "end"),
                "fixed_components": (1, 2),
                "axial_gauge_point": (0.0, 0.0)}

    def build_constraints(
        self,
        *,
        assembled: Any,
        mesh: Any,
        basis: Any,
        longitudinal_integrator: Any,
    ):
        return TransverseSupportedIntegratedAxialConstraints().build_constraints(
            assembled=assembled,
            mesh=mesh,
            basis=basis,
            longitudinal_integrator=longitudinal_integrator,
        )


def build_problem(problem_type: str, options: dict):
    """Build the complete load-and-constraint adapter."""
    if problem_type not in (PROBLEM_TYPE, CARRERA_PROBLEM_TYPE):
        raise ValueError(
            f"unsupported problem.type: {problem_type!r}; expected "
            f"{PROBLEM_TYPE!r} or {CARRERA_PROBLEM_TYPE!r}"
        )
    # Reuse the original adapter's YAML validation. Its fixed-fixed
    # constraints are never assembled by this variant.
    load_problem = _build_base_problem(_BASE_PROBLEM_TYPE, options)
    return TorsionHalfWaveTransverseSupportedProblem(
        amplitude=load_problem.amplitude,
    )


__all__ = (
    "PROBLEM_TYPE",
    "CARRERA_PROBLEM_TYPE",
    "TorsionHalfWaveTransverseSupportedProblem",
    "build_problem",
)
