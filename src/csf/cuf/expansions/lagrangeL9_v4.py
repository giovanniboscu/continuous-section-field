# Version: CSF-CUF Lagrange L9 transverse expansion v7.2 - 2026-12-07
# Local change v7.2:
# - Rewrite Q4 geometry as A + B*alpha + C*beta + D*alpha*beta.
# - Cache immutable coefficient sets for CSF snapshots.
# - Retain the general Newton algorithm, tolerances and geometric checks.
# - Use the same polynomial for affine corner velocities.
# - Preserve the L9 basis, topology, YAML, and checkpoint formats.
# Base Revision-ID: f80c0937-274a-4835-b468-f3a4da1d1bf3
# Local change v7.1:
# - Precompute independent affine velocities for every quadrilateral corner.
# - Interpolate geometric velocity at each natural point without finite differences.
# - Preserve the isoparametric chain rule under the CSF affine-vertex contract.
# - Keep solver interfaces, transverse derivatives, and connectivity unchanged.
# Changelog v7:
# - Export exact natural-coordinate polynomials and affine CSF vertex trajectories.
# - Keep the standard prismatic physical-polynomial export unchanged.
# - Variable-section checkpoint compilation remains generic and outside L9.
# - No changes to solver, geometry, longitudinal FE, or CUF formulation.
# Based on v6 (dynamic CSF query and isoparametric derivatives).

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import math
from typing import Any, Iterable

import numpy as np

from csf.cuf.core.basis import CUFBasis
from csf.cuf.core.basis_plugins import (
    CUFBasisPlugin,
    register_cuf_basis_plugin,
)


_PLUGIN_NAME = "lagrangeL9"
_L9_ORDER = 2
_LOCAL_L9_SIZE = 9

# Carrera L9 natural-coordinate numbering:
#
#       7 ----- 6 ----- 5
#       |               |
#       8       9       4
#       |               |
#       1 ----- 2 ----- 3
#
# alpha: left -> right, beta: bottom -> top
_L9_NATURAL_POINTS = (
    (-1.0, -1.0),  # 1
    ( 0.0, -1.0),  # 2
    ( 1.0, -1.0),  # 3
    ( 1.0,  0.0),  # 4
    ( 1.0,  1.0),  # 5
    ( 0.0,  1.0),  # 6
    (-1.0,  1.0),  # 7
    (-1.0,  0.0),  # 8
    ( 0.0,  0.0),  # 9
)


@dataclass(frozen=True)
class L9Domain:
    """Immutable geometry record for one CSF polygon used as one L9 element."""

    domain_id: int
    name: str | None
    vertices: tuple[tuple[float, float], ...]

    @property
    def bounds(self) -> tuple[float, float, float, float]:
        ys = tuple(v[0] for v in self.vertices)
        zs = tuple(v[1] for v in self.vertices)
        return min(ys), max(ys), min(zs), max(zs)


@dataclass(frozen=True)
class L9GlobalPoint:
    """One assembled transverse L9 point and all local occurrences."""

    tau: int
    y: float
    z: float
    occurrences: tuple[tuple[int, int], ...]
    # occurrences contain (domain_id, local_l9_node), both one-based.


class LagrangeL9Basis(CUFBasis):
    """Assemble a quadratic transverse L9 basis over CSF quadrilaterals.

    The global transverse connectivity is defined at the initial section and
    remains fixed as the physical polygons evolve along the beam axis.
    Every quadrilateral corner has its own constant longitudinal velocity,
    obtained from the two endpoint positions under an affine CSF geometry
    contract. Bilinear geometric shape functions interpolate these velocities
    at each point inside a polygon.

    Longitudinal derivatives are evaluated at fixed physical (y, z) by the
    isoparametric chain rule; the L9 interpolation and CUF interface do not
    change. Affine corner motion is guaranteed by the CSF provider contract.
    """

    def __init__(
        self,
        *,
        section_provider: Any,
        domain_source: str,
        mapping: str,
        connectivity: str,
        boundary_tolerance: float,
        require_prismatic: bool,
    ) -> None:
        if section_provider is None:
            raise ValueError("lagrangeL9 requires a section_provider")

        self._section_provider = section_provider
        self._domain_source = str(domain_source)
        self._mapping = str(mapping)
        self._connectivity_mode = str(connectivity)
        self._boundary_tolerance = float(boundary_tolerance)
        # Legacy YAML option: accepted only for compatibility, never enforced.
        self._legacy_require_prismatic = bool(require_prismatic)

        if self._domain_source != "csf_polygons":
            raise ValueError(
                "lagrangeL9 supports domain_source='csf_polygons' only"
            )
        if self._mapping != "isoparametric":
            raise ValueError(
                "lagrangeL9 supports mapping='isoparametric' only"
            )
        if self._connectivity_mode != "shared_points":
            raise ValueError(
                "lagrangeL9 supports connectivity='shared_points' only"
            )
        if (
            not math.isfinite(self._boundary_tolerance)
            or self._boundary_tolerance <= 0.0
        ):
            raise ValueError(
                "lagrangeL9 boundary_tolerance must be a finite positive number"
            )

        x0, x1 = section_provider.longitudinal_domain()
        self._x0 = float(x0)
        self._x1 = float(x1)

        if not (
            math.isfinite(self._x0)
            and math.isfinite(self._x1)
            and self._x1 > self._x0
        ):
            raise ValueError(
                "lagrangeL9 requires a finite CSF longitudinal domain "
                "with x_end > x_start"
            )

        # Build only the permanent DOF/connectivity graph at the CSF domain
        # origin. Geometry is NOT frozen: every physical evaluation queries S(x).
        self._domains = self._read_domains(self._x0)
        if not self._domains:
            raise ValueError("lagrangeL9 found no CSF polygon domains")

        self._coordinate_scale = max(
            1.0,
            max(
                abs(value)
                for domain in self._domains
                for vertex in domain.vertices
                for value in vertex
            ),
        )
        self._merge_tolerance = (
            self._boundary_tolerance * self._coordinate_scale
        )

        (
            self._local_points,
            self._connectivity,
            self._global_points,
        ) = self._build_l9_topology()

        # Mathematical power export is optional and built only when requested.
        # General isoparametric quadrilaterals remain valid for the scalar
        # evaluation/assembly even when a physical-polynomial export is not.
        self._piecewise_power_coefficients = None

        # Fast global-tau -> local occurrence lookup.
        self._occurrences_by_tau = tuple(
            point.occurrences for point in self._global_points
        )

        # Cache the independent affine velocities of all four CSF vertices
        # in each quadrilateral. These velocities are constant along x.
        self._corner_velocities = self._precompute_corner_velocities()
        self._velocity_coefficients = tuple(
            self._bilinear_coefficients(tuple(tuple(v) for v in velocities))
            for velocities in self._corner_velocities
        )

        # The legacy polynomial checkpoint uses coefficients independent of x.
        # It must not be exported for a moving section.
        self._constant_geometry = not bool(np.any(self._corner_velocities))

    @property
    def provides_longitudinal_derivative(self) -> bool:
        """Indicate whether moving CSF geometry adds an x-derivative term.

        Constant sections retain the original prismatic CUF behavior.
        """
        # The unchanged prismatic model keeps the original CUF nucleus terms.
        return not self._constant_geometry

    @property
    def order(self) -> int:
        return _L9_ORDER

    @property
    def size(self) -> int:
        return len(self._global_points)

    @property
    def domain_count(self) -> int:
        return len(self._domains)

    @property
    def domains(self) -> tuple[L9Domain, ...]:
        return self._domains

    @property
    def local_point_count(self) -> int:
        return len(self._domains) * _LOCAL_L9_SIZE

    @property
    def global_points(self) -> tuple[L9GlobalPoint, ...]:
        return self._global_points

    @property
    def connectivity(self) -> tuple[tuple[int, ...], ...]:
        return self._connectivity

    @property
    def local_points(self) -> tuple[tuple[tuple[float, float], ...], ...]:
        return self._local_points

    @property
    def options(self) -> dict[str, object]:
        return {
            "domain_source": self._domain_source,
            "mapping": self._mapping,
            "connectivity": self._connectivity_mode,
            "boundary_tolerance": self._boundary_tolerance,
            "require_prismatic": self._legacy_require_prismatic,
        }

    def definition(self, tau: int):
        point = self._global_point(tau)
        return (
            "L9_GLOBAL_POINT",
            point.y,
            point.z,
            point.occurrences,
        )

    def _effective_x(self, x: float | None) -> float:
        if x is None:
            if not self._constant_geometry:
                raise ValueError(
                    "lagrangeL9 requires x to evaluate a variable CSF section"
                )
            return self._x0
        value = float(x)
        if not math.isfinite(value) or not self._x0 <= value <= self._x1:
            raise ValueError("lagrangeL9 x is outside the CSF longitudinal domain")
        return value

    @lru_cache(maxsize=64)
    def _domains_at_x(self, x: float) -> tuple[L9Domain, ...]:
        # Cache one CSF snapshot per integration station; topology, not
        # geometry, is the invariant of a global L9 basis.
        domains = self._read_domains(x)
        if len(domains) != len(self._domains):
            raise ValueError("lagrangeL9 CSF domain count changes along x")
        for initial, current in zip(self._domains, domains):
            if initial.domain_id != current.domain_id:
                raise ValueError("lagrangeL9 CSF domain IDs change along x")
        # All globally tied local L9 nodes must remain physically coincident.
        for point in self._global_points:
            if len(point.occurrences) < 2:
                continue
            positions = []
            for domain_id, local_node in point.occurrences:
                positions.append(
                    self._map_reference_to_physical(
                        domains[domain_id - 1].vertices,
                        *_L9_NATURAL_POINTS[local_node - 1],
                    )
                )
            scale = max(1.0, *(abs(v) for p in positions for v in p))
            if any(
                abs(a - b) > self._boundary_tolerance * scale
                for position in positions[1:]
                for a, b in zip(positions[0], position)
            ):
                raise ValueError(
                    "lagrangeL9 CSF geometry breaks shared-node connectivity "
                    f"at x={x} for tau={point.tau}"
                )
        return domains

    def _precompute_corner_velocities(self) -> np.ndarray:
        """Cache affine (dy/dx, dz/dx) separately for every polygon corner.

        The output has shape (domain_count, 4, 2), with each velocity given by
        [vertex(x1) - vertex(x0)] / (x1 - x0). These per-corner slopes are
        constant in x when the CSF vertex trajectories are affine, but the
        velocity at a natural point varies across each polygon through the
        bilinear geometric interpolation.

        The CSF provider guarantees affine corner trajectories along x;
        therefore no intermediate geometry checks or finite differences are
        required to obtain the exact corner velocities.
        """
        start = np.asarray([d.vertices for d in self._domains], dtype=float)
        end = np.asarray(
            [d.vertices for d in self._domains_at_x(self._x1)], dtype=float
        )
        velocities = (end - start) / (self._x1 - self._x0)
        if not np.all(np.isfinite(velocities)):
            raise ValueError("lagrangeL9 CSF corner velocities are not finite")

        velocities.setflags(write=False)
        return velocities

    def locate_domains(
        self,
        y: float,
        z: float,
        *,
        x: float | None = None,
    ) -> tuple[int, ...]:
        x = self._effective_x(x)
        y = float(y)
        z = float(z)

        if not math.isfinite(y) or not math.isfinite(z):
            raise ValueError("lagrangeL9 point coordinates must be finite")

        return tuple(
            domain.domain_id
            for domain in self._domains_at_x(x)
            if self._point_in_polygon_inclusive(y, z, domain.vertices)
        )

    def locate_unique_domain(
        self,
        y: float,
        z: float,
        *,
        x: float | None = None,
    ) -> int | None:
        matches = self.locate_domains(y, z, x=x)

        if not matches:
            return None
        if len(matches) != 1:
            raise ValueError(
                "point lies on a shared CSF interface/vertex and therefore "
                f"belongs to multiple lagrangeL9 domains: {matches}"
            )
        return matches[0]

    def natural_coordinates(
        self,
        domain_id: int,
        y: float,
        z: float,
        *,
        x: float | None = None,
    ) -> tuple[float, float]:
        """Return (alpha,beta) in the current CSF quadrilateral."""
        domain = self._domain(domain_id, x=x)
        return self._inverse_isoparametric_map(
            domain.vertices,
            float(y),
            float(z),
        )

    def local_shape_values(
        self,
        alpha: float,
        beta: float,
    ) -> tuple[float, ...]:
        return tuple(
            self._l9_shape(local_node, alpha, beta)
            for local_node in range(1, _LOCAL_L9_SIZE + 1)
        )

    # A sectional quadrature point is queried for all global tau values and
    # several derivative selectors.  Cache its *local* isoparametric geometry
    # and full assembled L9 vectors once, rather than repeating domain search,
    # Newton inversion, and tiny linear solves for each individual tau.
    # The cache is bounded and keyed by the exact physical (x, y, z) point.
    @lru_cache(maxsize=1024)
    def _point_values(self, x: float, y: float, z: float):
        containing = self.locate_domains(y, z, x=x)
        if not containing:
            return (), None, None, None, np.zeros(self.size, dtype=float)

        assembled = None
        unique_domain = None
        unique_natural = None
        unique_vertices = None

        for domain_id in containing:
            domain = self._domain(domain_id, x=x)
            alpha, beta = self._inverse_isoparametric_map(
                domain.vertices, y, z
            )
            local = np.zeros(self.size, dtype=float)
            for node, tau in enumerate(self._connectivity[domain_id - 1], 1):
                local[tau - 1] = self._l9_shape(node, alpha, beta)

            if assembled is None:
                assembled = local
            else:
                # Keep the existing C0 interface-consistency contract: do not
                # sum element-side values or silently choose an inconsistent one.
                for tau_index, (reference, other) in enumerate(
                    zip(assembled, local), 1
                ):
                    scale = max(1.0, abs(float(reference)), abs(float(other)))
                    if not math.isclose(
                        float(reference), float(other), rel_tol=0.0,
                        abs_tol=100.0 * np.finfo(float).eps * scale,
                    ):
                        raise ValueError(
                            "lagrangeL9 assembled value is inconsistent across "
                            "a shared interface at (y,z)="
                            f"({y},{z}) for tau={tau_index}: "
                            f"{[float(reference), float(other)]}"
                        )

            if len(containing) == 1:
                unique_domain = domain_id
                unique_natural = (alpha, beta)
                unique_vertices = domain.vertices

        return containing, unique_domain, unique_natural, unique_vertices, assembled

    @lru_cache(maxsize=1024)
    def _point_derivatives(self, x: float, y: float, z: float):
        containing, domain_id, natural, vertices, _ = self._point_values(x, y, z)
        if not containing:
            zero = np.zeros(self.size, dtype=float)
            return zero, zero, zero
        if len(containing) != 1:
            # The public derivatives check the interface before calling here.
            raise ValueError("lagrangeL9 derivatives are element-side dependent")

        alpha, beta = natural
        jacobian = self._mapping_jacobian(vertices, alpha, beta)
        det = float(np.linalg.det(jacobian))
        scale = max(1.0, float(np.max(np.abs(jacobian))))
        if abs(det) <= np.finfo(float).eps * scale * scale:
            raise ValueError(
                f"lagrangeL9 domain {domain_id} has singular isoparametric "
                f"Jacobian at alpha={alpha}, beta={beta}"
            )

        natural_gradients = np.asarray(
            [self._l9_shape_natural_derivatives(node, alpha, beta)
             for node in range(1, _LOCAL_L9_SIZE + 1)],
            dtype=float,
        )
        physical = np.linalg.solve(jacobian.T, natural_gradients.T)
        gx = np.zeros(self.size, dtype=float)
        gy = np.zeros(self.size, dtype=float)
        gz = np.zeros(self.size, dtype=float)
        local_to_global = np.asarray(self._connectivity[domain_id - 1]) - 1
        gy[local_to_global] = physical[0, :]
        gz[local_to_global] = physical[1, :]

        if not self._constant_geometry:
            velocity = np.asarray(self._evaluate_bilinear(
                self._velocity_coefficients[domain_id - 1], alpha, beta
            ), dtype=float)
            natural_dx = -np.linalg.solve(jacobian, velocity)
            gx[local_to_global] = natural_gradients @ natural_dx
        return gx, gy, gz

    def value(
        self, tau: int, y: float, z: float, *, x: float | None = None
    ) -> float:
        """Evaluate the assembled L9 value, sharing point geometry across tau."""
        self._global_point(tau)
        x = self._effective_x(x)
        _, _, _, _, values = self._point_values(x, float(y), float(z))
        return float(values[tau - 1])

    def derivative(
        self, tau: int, direction: str, y: float, z: float,
        *, x: float | None = None,
    ) -> float:
        """Physical transverse derivative; interface values remain undefined."""
        self._global_point(tau)
        x = self._effective_x(x)
        if direction not in {"y", "z"}:
            raise ValueError("direction must be 'y' or 'z'")
        y, z = float(y), float(z)
        containing, _, _, _, _ = self._point_values(x, y, z)
        if not containing:
            return 0.0
        if len(containing) != 1:
            raise ValueError(
                "lagrangeL9 derivative is element-side dependent on a shared "
                f"CSF interface/vertex at (y,z)=({y},{z}); "
                f"matching domains={containing}"
            )
        _, gy, gz = self._point_derivatives(x, y, z)
        return float((gy if direction == "y" else gz)[tau - 1])

    def longitudinal_derivative(
        self, tau: int, y: float, z: float, *, x: float | None = None
    ) -> float:
        """Fixed-physical-point dF/dx using the cached L9 geometric state."""
        self._global_point(tau)
        x = self._effective_x(x)
        if self._constant_geometry:
            return 0.0
        y, z = float(y), float(z)
        containing, _, _, _, _ = self._point_values(x, y, z)
        if not containing:
            return 0.0
        if len(containing) != 1:
            raise ValueError(
                "lagrangeL9 longitudinal derivative is element-side dependent "
                f"at shared interface (x,y,z)=({x},{y},{z})"
            )
        gx, _, _ = self._point_derivatives(x, y, z)
        return float(gx[tau - 1])

    # Optional compiled-factor protocol. Other plugins may support only
    # transverse derivatives; advertise longitudinal support explicitly.
    supports_compiled_longitudinal_factors = True

    def compile_factors(self, factors):
        """Compile ordered (tau, derivative) requests into a point evaluator.

        Reuse the existing assembled point vectors, including the moving-section
        chain rule. Only index plans are captured: geometry is evaluated at x.
        Repeated and mixed requests retain their original order.
        """
        groups = {}
        entries = tuple(factors)
        for position, (tau, derivative) in enumerate(entries):
            self._global_point(tau)
            if derivative not in (None, "x", "y", "z"):
                raise ValueError("derivative must be None, 'x', 'y', or 'z'")
            positions, indices = groups.setdefault(derivative, ([], []))
            positions.append(position)
            indices.append(tau - 1)
        plans = tuple((d, np.asarray(p, dtype=np.intp),
                       np.asarray(i, dtype=np.intp))
                      for d, (p, i) in groups.items())

        def evaluate(y, z, *, x=None):
            result = np.empty(len(entries), dtype=float)
            if not plans:
                return result
            x = self._effective_x(x)
            y, z = float(y), float(z)
            point = None
            gradients = None
            for derivative, positions, indices in plans:
                if derivative == "x" and self._constant_geometry:
                    result[positions] = 0.0
                    continue
                if point is None:
                    point = self._point_values(x, y, z)
                containing = point[0]
                if derivative is None:
                    vector = point[4]
                elif not containing:
                    result[positions] = 0.0
                    continue
                else:
                    if len(containing) != 1:
                        if derivative == "x":
                            raise ValueError(
                                "lagrangeL9 longitudinal derivative is element-side dependent "
                                f"at shared interface (x,y,z)=({x},{y},{z})"
                            )
                        raise ValueError(
                            "lagrangeL9 derivative is element-side dependent on a shared "
                            f"CSF interface/vertex at (y,z)=({y},{z}); "
                            f"matching domains={containing}"
                        )
                    if gradients is None:
                        gradients = self._point_derivatives(x, y, z)
                    vector = gradients[{"x": 0, "y": 1, "z": 2}[derivative]]
                result[positions] = vector[indices]
            return result

        return evaluate

    @property
    def piecewise_power_domains(self) -> np.ndarray:
        """Return the transverse polynomial-domain vertices.

        Shape:
            (domain_count, 4, 2)

        The returned array is a copy.  Domain ordering is the same stable
        one-based CSF domain ordering used by ``connectivity``.
        """
        if not self._constant_geometry:
            raise ValueError(
                "lagrangeL9 static power domains cannot describe moving CSF geometry"
            )
        return np.asarray(
            [domain.vertices for domain in self._domains],
            dtype=float,
        ).copy()

    def piecewise_power_coefficients(self) -> np.ndarray:
        """Return global basis coefficients per transverse CSF domain.

        The representation is

            F_tau^(k)(y,z) = sum_{p=0}^2 sum_{q=0}^2
                              C[k,tau-1,p,q] y**p z**q

        with shape

            (domain_count, basis_size, 3, 3).

        Coefficients are exactly zero for a global tau that is not active on
        the selected domain.  This is an expansion-owned export analogous in
        purpose to ``power_coefficients()`` of globally polynomial bases, but
        it preserves the actual piecewise support of assembled L9 functions.
        """
        if not self._constant_geometry:
            raise ValueError(
                "lagrangeL9 x-independent polynomial export is unavailable "
                "for a variable CSF section"
            )
        if self._piecewise_power_coefficients is None:
            coefficients = self._build_piecewise_power_coefficients()
            coefficients.setflags(write=False)
            self._piecewise_power_coefficients = coefficients
        return self._piecewise_power_coefficients.copy()

    def piecewise_power_representation(self) -> dict[str, np.ndarray | str]:
        """Return the complete generic piecewise-polynomial export.

        This method deliberately carries no checkpoint or solver knowledge.
        It only describes the mathematical transverse basis.
        """
        return {
            "kind": "transverse_domain_y_z_power",
            "domain_vertices": self.piecewise_power_domains,
            "coefficients": self.piecewise_power_coefficients(),
        }

    def compiled_transverse_representation(self) -> dict[str, np.ndarray | str] | None:
        """Export an exact mathematical field law for checkpoint compilation.

        For the standard CSF geometry, polygon vertices interpolate affinely
        between the longitudinal endpoints. Export that domain motion, together
        with local natural-coordinate power laws. The mathematical functions
        remain exactly those used by the runtime isoparametric L9 expansion.
        The affine corner trajectories are guaranteed by the CSF provider,
        so the exporter uses the two endpoint sections directly.

        The compiler owns the independent solved-field representation; no L9
        connectivity or generalized tau survives checkpoint compilation.
        """
        if self._constant_geometry:
            for domain in self._domains:
                y_min, y_max, z_min, z_max = domain.bounds
                if domain.vertices != (
                    (y_min, z_min), (y_max, z_min),
                    (y_max, z_max), (y_min, z_max),
                ):
                    break
            else:
                representation = self.piecewise_power_representation()
                return {
                    "kind": "domain_y_z_power",
                    "domain_vertices": representation["domain_vertices"],
                    "coefficients": representation["coefficients"],
                }

        # Mathematical export in element natural coordinates. Affine CSF
        # vertex trajectories are a property of the CSF standard section law,
        # not a new interpolation of geometry by this expansion.
        end_domains = self._domains_at_x(self._x1)
        endpoints = np.asarray(
            [[d.vertices for d in self._domains],
             [d.vertices for d in end_domains]], dtype=float,
        )
        if endpoints.shape != (2, self.domain_count, 4, 2):
            return None
        coefficients = np.zeros((self.domain_count, self.size, 3, 3), dtype=float)
        for domain_index, local_to_global in enumerate(self._connectivity):
            for local_node, tau in enumerate(local_to_global, start=1):
                alpha_node, beta_node = _L9_NATURAL_POINTS[local_node - 1]
                alpha_poly = self._quadratic_lagrange_1d_power(
                    node_coordinate=alpha_node, affine_offset=0.0, affine_slope=1.0
                )
                beta_poly = self._quadratic_lagrange_1d_power(
                    node_coordinate=beta_node, affine_offset=0.0, affine_slope=1.0
                )
                coefficients[domain_index, tau - 1] = np.outer(alpha_poly, beta_poly)
        return {
            "kind": "domain_natural_power_affine_x",
            "x_bounds": np.asarray((self._x0, self._x1), dtype=float),
            "domain_vertex_endpoints": endpoints,
            "coefficients": coefficients,
        }

    def diagnostic_rows(self) -> tuple[dict[str, object], ...]:
        rows = []
        for index, domain in enumerate(self._domains):
            y_min, y_max, z_min, z_max = domain.bounds
            rows.append(
                {
                    "domain_id": domain.domain_id,
                    "name": domain.name,
                    "vertices": domain.vertices,
                    "bounds": (y_min, y_max, z_min, z_max),
                    "local_l9_points": self._local_points[index],
                    "global_tau": self._connectivity[index],
                }
            )
        return tuple(rows)

    def topology_summary(self) -> dict[str, object]:
        shared = tuple(
            point
            for point in self._global_points
            if len(point.occurrences) > 1
        )
        return {
            "domains": self.domain_count,
            "local_points": self.local_point_count,
            "global_points": self.size,
            "shared_global_points": len(shared),
            "connectivity": self._connectivity,
        }

    def interpolation_checks(self) -> dict[str, float]:
        """Return basic L9 reference interpolation residuals for diagnostics."""
        max_kronecker = 0.0
        max_partition = 0.0
        max_derivative_sum = 0.0

        for node, (alpha, beta) in enumerate(
            _L9_NATURAL_POINTS,
            start=1,
        ):
            values = np.asarray(
                self.local_shape_values(alpha, beta),
                dtype=float,
            )
            target = np.zeros(_LOCAL_L9_SIZE, dtype=float)
            target[node - 1] = 1.0
            max_kronecker = max(
                max_kronecker,
                float(np.max(np.abs(values - target))),
            )

        samples = (
            (-0.75, -0.25),
            (-0.20,  0.60),
            ( 0.00,  0.00),
            ( 0.35, -0.40),
            ( 0.80,  0.55),
        )

        for alpha, beta in samples:
            values = np.asarray(
                self.local_shape_values(alpha, beta),
                dtype=float,
            )
            derivatives = np.asarray(
                [
                    self._l9_shape_natural_derivatives(
                        local_node,
                        alpha,
                        beta,
                    )
                    for local_node in range(1, _LOCAL_L9_SIZE + 1)
                ],
                dtype=float,
            )
            max_partition = max(
                max_partition,
                abs(float(np.sum(values)) - 1.0),
            )
            max_derivative_sum = max(
                max_derivative_sum,
                abs(float(np.sum(derivatives[:, 0]))),
                abs(float(np.sum(derivatives[:, 1]))),
            )

        return {
            "kronecker_max_abs": max_kronecker,
            "partition_unity_max_abs": max_partition,
            "derivative_sum_max_abs": max_derivative_sum,
        }

    # ------------------------------------------------------------------
    # L9 reference interpolation
    # ------------------------------------------------------------------

    @staticmethod
    def _quadratic_lagrange_1d(
        coordinate: float,
        node_coordinate: float,
    ) -> tuple[float, float]:
        """Return quadratic 1-D Lagrange value and derivative.

        The reference nodes are -1, 0, +1.
        """
        q = float(coordinate)
        qn = float(node_coordinate)

        if qn == -1.0:
            return 0.5 * q * (q - 1.0), q - 0.5
        if qn == 0.0:
            return 1.0 - q * q, -2.0 * q
        if qn == 1.0:
            return 0.5 * q * (q + 1.0), q + 0.5

        raise ValueError(
            "L9 reference node coordinate must be -1, 0, or +1"
        )

    @classmethod
    def _l9_shape(
        cls,
        local_node: int,
        alpha: float,
        beta: float,
    ) -> float:
        if not 1 <= int(local_node) <= _LOCAL_L9_SIZE:
            raise IndexError(
                f"local L9 node must be in 1..9, got {local_node}"
            )

        alpha_node, beta_node = _L9_NATURAL_POINTS[int(local_node) - 1]
        la, _ = cls._quadratic_lagrange_1d(alpha, alpha_node)
        lb, _ = cls._quadratic_lagrange_1d(beta, beta_node)
        return float(la * lb)

    @classmethod
    def _l9_shape_natural_derivatives(
        cls,
        local_node: int,
        alpha: float,
        beta: float,
    ) -> tuple[float, float]:
        if not 1 <= int(local_node) <= _LOCAL_L9_SIZE:
            raise IndexError(
                f"local L9 node must be in 1..9, got {local_node}"
            )

        alpha_node, beta_node = _L9_NATURAL_POINTS[int(local_node) - 1]
        la, dla = cls._quadratic_lagrange_1d(alpha, alpha_node)
        lb, dlb = cls._quadratic_lagrange_1d(beta, beta_node)

        return float(dla * lb), float(la * dlb)

    # ------------------------------------------------------------------
    # Isoparametric mapping
    # ------------------------------------------------------------------

    @staticmethod
    def _corner_shape_data(
        alpha: float,
        beta: float,
    ):
        """Return four bilinear geometry functions and natural derivatives.

        Retained as the explicit Q4 reference formula. Runtime mapping uses
        its algebraically equivalent bilinear power representation.
        """
        a = float(alpha)
        b = float(beta)

        N = np.asarray(
            (
                0.25 * (1.0 - a) * (1.0 - b),
                0.25 * (1.0 + a) * (1.0 - b),
                0.25 * (1.0 + a) * (1.0 + b),
                0.25 * (1.0 - a) * (1.0 + b),
            ),
            dtype=float,
        )

        dN_da = np.asarray(
            (
                -0.25 * (1.0 - b),
                 0.25 * (1.0 - b),
                 0.25 * (1.0 + b),
                -0.25 * (1.0 + b),
            ),
            dtype=float,
        )

        dN_db = np.asarray(
            (
                -0.25 * (1.0 - a),
                -0.25 * (1.0 + a),
                 0.25 * (1.0 + a),
                 0.25 * (1.0 - a),
            ),
            dtype=float,
        )

        return N, dN_da, dN_db

    @staticmethod
    @lru_cache(maxsize=512)
    def _bilinear_coefficients(points):
        """Immutable coefficients of the Q4 map (or of corner velocities).

        Use edge differences for B, C and D to reduce cancellation under
        translation. No geometry classification or additional constraint.
        """
        p1, p2, p3, p4 = points
        coefficients = []
        for v1, v2, v3, v4 in zip(p1, p2, p3, p4):
            # Opposite oriented edge increments, scaled before subtraction.
            e12 = 0.25 * v2 - 0.25 * v1
            e43 = 0.25 * v3 - 0.25 * v4
            e14 = 0.25 * v4 - 0.25 * v1
            e23 = 0.25 * v3 - 0.25 * v2
            coefficients.append((
                0.25 * v1 + 0.25 * v2 + 0.25 * v3 + 0.25 * v4,
                e12 + e43,
                e14 + e23,
                e43 - e12,
            ))
        return tuple(coefficients)

    @classmethod
    def _geometry_coefficients(cls, vertices):
        if len(vertices) != 4:
            raise ValueError(
                "L9 isoparametric mapping requires four vertices"
            )
        # CSF snapshots already contain immutable tuples; retain support for
        # array-like inputs to the existing private mapping helpers.
        if not isinstance(vertices, tuple) or not all(
            isinstance(v, tuple) for v in vertices
        ):
            vertices = tuple(tuple(float(v) for v in p) for p in vertices)
        return cls._bilinear_coefficients(vertices)

    @staticmethod
    def _evaluate_bilinear(coefficients, alpha, beta):
        a, b = float(alpha), float(beta)
        y, z = coefficients
        return (
            float(y[0] + y[1] * a + (y[2] + y[3] * a) * b),
            float(z[0] + z[1] * a + (z[2] + z[3] * a) * b),
        )

    @staticmethod
    def _bilinear_jacobian(coefficients, alpha, beta):
        a, b = float(alpha), float(beta)
        y, z = coefficients
        return np.asarray((
            (y[1] + y[3] * b, y[2] + y[3] * a),
            (z[1] + z[3] * b, z[2] + z[3] * a),
        ), dtype=float)

    @classmethod
    def _map_reference_to_physical(
        cls,
        vertices: tuple[tuple[float, float], ...],
        alpha: float,
        beta: float,
    ) -> tuple[float, float]:
        return cls._evaluate_bilinear(
            cls._geometry_coefficients(vertices), alpha, beta
        )

    @classmethod
    def _mapping_jacobian(
        cls,
        vertices: tuple[tuple[float, float], ...],
        alpha: float,
        beta: float,
    ) -> np.ndarray:
        return cls._bilinear_jacobian(
            cls._geometry_coefficients(vertices), alpha, beta
        )

    def _inverse_isoparametric_map(
        self,
        vertices: tuple[tuple[float, float], ...],
        y: float,
        z: float,
    ) -> tuple[float, float]:
        """Invert the bilinear quadrilateral map by Newton iteration."""
        target = np.asarray((float(y), float(z)), dtype=float)
        coefficients = self._geometry_coefficients(vertices)

        # For the current rectangles/parallelograms the center is an excellent
        # initial guess. It also provides a stable start for a general convex
        # bilinear quadrilateral.
        natural = np.asarray((0.0, 0.0), dtype=float)

        current_scale = max(
            1.0,
            abs(float(y)),
            abs(float(z)),
            *(abs(v) for point in vertices for v in point),
        )
        tolerance = max(
            1.0e-13 * current_scale,
            10.0 * np.finfo(float).eps * current_scale,
        )

        for _ in range(20):
            mapped = np.asarray(
                self._evaluate_bilinear(
                    coefficients, natural[0], natural[1]
                ),
                dtype=float,
            )
            residual = mapped - target

            if float(np.linalg.norm(residual, ord=np.inf)) <= tolerance:
                return float(natural[0]), float(natural[1])

            jacobian = self._bilinear_jacobian(
                coefficients, natural[0], natural[1]
            )

            det = float(np.linalg.det(jacobian))
            scale = max(1.0, float(np.max(np.abs(jacobian))))
            if abs(det) <= np.finfo(float).eps * scale * scale:
                raise ValueError(
                    "lagrangeL9 encountered a singular isoparametric mapping"
                )

            delta = np.linalg.solve(jacobian, residual)
            natural -= delta

            if not np.all(np.isfinite(natural)):
                raise ValueError(
                    "lagrangeL9 inverse isoparametric mapping became non-finite"
                )

        mapped = np.asarray(
            self._evaluate_bilinear(
                coefficients, natural[0], natural[1]
            ),
            dtype=float,
        )
        residual = mapped - target

        if float(np.linalg.norm(residual, ord=np.inf)) > tolerance:
            raise ValueError(
                "lagrangeL9 inverse isoparametric mapping did not converge "
                f"for physical point (y,z)=({y},{z}); residual={residual.tolist()}"
            )

        return float(natural[0]), float(natural[1])

    # ------------------------------------------------------------------
    # Expansion-owned piecewise physical power export
    # ------------------------------------------------------------------

    def _build_piecewise_power_coefficients(self) -> np.ndarray:
        """Build exact physical (y,z) power coefficients for this benchmark.

        The current exporter intentionally accepts only axis-aligned
        rectangles.  That restriction is narrower than the runtime
        isoparametric evaluator and avoids inventing a polynomial export for a
        general bilinear quadrilateral, whose inverse map is not in general a
        polynomial in physical coordinates.
        """
        result = np.zeros(
            (self.domain_count, self.size, 3, 3),
            dtype=float,
        )

        for domain_index, domain in enumerate(self._domains):
            y_min, y_max, z_min, z_max = domain.bounds
            vertices = np.asarray(domain.vertices, dtype=float)

            expected_corners = {
                (float(y_min), float(z_min)),
                (float(y_max), float(z_min)),
                (float(y_max), float(z_max)),
                (float(y_min), float(z_max)),
            }
            actual_corners = {
                (float(y), float(z)) for y, z in vertices
            }
            if actual_corners != expected_corners:
                raise ValueError(
                    "lagrangeL9 piecewise power export currently requires "
                    "axis-aligned rectangular CSF domains; "
                    f"domain {domain.domain_id} is not axis-aligned"
                )

            # The polynomial formula below assumes alpha increases with y
            # and beta with z.  A rotated/reversed rectangular vertex list
            # is still valid for isoparametric evaluation, but is not this
            # particular polynomial transformation.  Never export a wrong field.
            ordered_corners = np.asarray(
                ((y_min, z_min), (y_max, z_min),
                 (y_max, z_max), (y_min, z_max)), dtype=float,
            )
            if not np.array_equal(vertices, ordered_corners):
                raise ValueError(
                    "lagrangeL9 physical-polynomial export requires ordered "
                    "rectangle vertices (lower-left, lower-right, upper-right, "
                    f"upper-left); domain {domain.domain_id} differs"
                )

            if not (y_max > y_min and z_max > z_min):
                raise ValueError(
                    f"lagrangeL9 domain {domain.domain_id} has invalid bounds"
                )

            # Natural coordinates are affine in physical coordinates:
            #   alpha = ay0 + ay1*y
            #   beta  = bz0 + bz1*z
            ay1 = 2.0 / (y_max - y_min)
            ay0 = -(y_max + y_min) / (y_max - y_min)
            bz1 = 2.0 / (z_max - z_min)
            bz0 = -(z_max + z_min) / (z_max - z_min)

            local_to_global = self._connectivity[domain_index]

            for local_node, tau in enumerate(local_to_global, start=1):
                alpha_node, beta_node = _L9_NATURAL_POINTS[local_node - 1]
                alpha_poly = self._quadratic_lagrange_1d_power(
                    node_coordinate=alpha_node,
                    affine_offset=ay0,
                    affine_slope=ay1,
                )
                beta_poly = self._quadratic_lagrange_1d_power(
                    node_coordinate=beta_node,
                    affine_offset=bz0,
                    affine_slope=bz1,
                )
                result[domain_index, tau - 1, :, :] = np.outer(
                    alpha_poly,
                    beta_poly,
                )

        if not np.all(np.isfinite(result)):
            raise ValueError(
                "lagrangeL9 piecewise power export contains non-finite values"
            )
        return result

    @staticmethod
    def _quadratic_lagrange_1d_power(
        *,
        node_coordinate: float,
        affine_offset: float,
        affine_slope: float,
    ) -> np.ndarray:
        """Return physical power coefficients of one quadratic Lagrange factor.

        If q = affine_offset + affine_slope*s, the result ``c`` satisfies

            L(q(s)) = c[0] + c[1]*s + c[2]*s**2.
        """
        qn = float(node_coordinate)
        a = float(affine_offset)
        b = float(affine_slope)

        if qn == -1.0:
            # 0.5*q*(q-1)
            c2 = 0.5 * b * b
            c1 = b * (a - 0.5)
            c0 = 0.5 * a * (a - 1.0)
        elif qn == 0.0:
            # 1-q^2
            c2 = -b * b
            c1 = -2.0 * a * b
            c0 = 1.0 - a * a
        elif qn == 1.0:
            # 0.5*q*(q+1)
            c2 = 0.5 * b * b
            c1 = b * (a + 0.5)
            c0 = 0.5 * a * (a + 1.0)
        else:
            raise ValueError(
                "L9 reference node coordinate must be -1, 0, or +1"
            )

        return np.asarray((c0, c1, c2), dtype=float)

    # ------------------------------------------------------------------
    # Assembled topology
    # ------------------------------------------------------------------

    def _build_l9_topology(self):
        local_points = []
        connectivity = []

        global_coords: list[tuple[float, float]] = []
        global_occurrences: list[list[tuple[int, int]]] = []

        for domain in self._domains:
            points = tuple(
                self._map_reference_to_physical(
                    domain.vertices,
                    alpha,
                    beta,
                )
                for alpha, beta in _L9_NATURAL_POINTS
            )
            local_points.append(points)

            local_to_global = []
            for local_node, (y, z) in enumerate(points, start=1):
                existing = self._find_existing_global_point(
                    y,
                    z,
                    global_coords,
                )

                if existing is None:
                    global_coords.append((float(y), float(z)))
                    global_occurrences.append(
                        [(domain.domain_id, local_node)]
                    )
                    tau = len(global_coords)
                else:
                    global_occurrences[existing].append(
                        (domain.domain_id, local_node)
                    )
                    tau = existing + 1

                local_to_global.append(tau)

            connectivity.append(tuple(local_to_global))

        global_points = tuple(
            L9GlobalPoint(
                tau=index + 1,
                y=coords[0],
                z=coords[1],
                occurrences=tuple(global_occurrences[index]),
            )
            for index, coords in enumerate(global_coords)
        )

        return (
            tuple(local_points),
            tuple(connectivity),
            global_points,
        )

    def _local_node_for_tau(
        self,
        domain_id: int,
        tau: int,
    ) -> int | None:
        connectivity = self._connectivity[int(domain_id) - 1]
        try:
            return connectivity.index(int(tau)) + 1
        except ValueError:
            return None

    def _find_existing_global_point(
        self,
        y: float,
        z: float,
        global_coords: list[tuple[float, float]],
    ) -> int | None:
        for index, (gy, gz) in enumerate(global_coords):
            if (
                abs(float(y) - gy) <= self._merge_tolerance
                and abs(float(z) - gz) <= self._merge_tolerance
            ):
                return index
        return None

    def _global_point(self, tau: int) -> L9GlobalPoint:
        if not isinstance(tau, int):
            raise TypeError("tau must be an integer")
        if not 1 <= tau <= self.size:
            raise IndexError(
                f"tau must be in 1..{self.size}, got {tau}"
            )
        return self._global_points[tau - 1]

    def _domain(
        self, domain_id: int, *, x: float | None = None
    ) -> L9Domain:
        if not isinstance(domain_id, int):
            raise TypeError("domain_id must be an integer")
        if not 1 <= domain_id <= len(self._domains):
            raise IndexError(
                f"domain_id must be in 1..{len(self._domains)}, got {domain_id}"
            )
        return self._domains_at_x(self._effective_x(x))[domain_id - 1]

    # ------------------------------------------------------------------
    # CSF geometry
    # ------------------------------------------------------------------

    def _read_domains(self, x: float) -> tuple[L9Domain, ...]:
        raw_domains = tuple(self._section_provider.domains(float(x)))
        result = []

        for raw in raw_domains:
            domain_id = int(raw.domain_id)

            if getattr(raw, "excluded_vertices", ()):
                raise ValueError(
                    "lagrangeL9 v3 does not support nested/excluded CSF domains; "
                    f"domain {domain_id} has excluded_vertices"
                )

            vertices = np.asarray(raw.vertices, dtype=float)

            if vertices.shape != (4, 2):
                raise ValueError(
                    "lagrangeL9 requires each CSF polygon to be a four-vertex "
                    f"quadrilateral; domain {domain_id} has shape {vertices.shape}"
                )

            if not np.all(np.isfinite(vertices)):
                raise ValueError(
                    f"lagrangeL9 domain {domain_id} has non-finite vertices"
                )

            signed_area = self._polygon_signed_area(vertices)
            scale = max(1.0, float(np.max(np.abs(vertices))))
            if abs(signed_area) <= np.finfo(float).eps * scale * scale:
                raise ValueError(
                    f"lagrangeL9 domain {domain_id} has zero polygon area"
                )

            result.append(
                L9Domain(
                    domain_id=domain_id,
                    name=getattr(raw, "name", None),
                    vertices=tuple(
                        (float(y), float(z))
                        for y, z in vertices
                    ),
                )
            )

        ids = tuple(d.domain_id for d in result)
        expected = tuple(range(1, len(result) + 1))
        if ids != expected:
            raise ValueError(
                "lagrangeL9 requires stable contiguous CSF domain ids "
                f"{expected}; received {ids}"
            )

        return tuple(result)

    def _point_in_polygon_inclusive(
        self,
        y: float,
        z: float,
        vertices: Iterable[tuple[float, float]],
    ) -> bool:
        vertices = tuple(vertices)

        scale = max(
            1.0,
            abs(y),
            abs(z),
            max(abs(v) for point in vertices for v in point),
        )
        tol = self._boundary_tolerance * scale

        for index, a in enumerate(vertices):
            b = vertices[(index + 1) % len(vertices)]
            if self._point_on_segment(y, z, a, b, tol):
                return True

        inside = False
        j = len(vertices) - 1

        for i in range(len(vertices)):
            yi, zi = vertices[i]
            yj, zj = vertices[j]

            crosses = (zi > z) != (zj > z)
            if crosses:
                y_cross = (
                    (yj - yi) * (z - zi) / (zj - zi)
                    + yi
                )
                if y < y_cross:
                    inside = not inside

            j = i

        return inside

    @staticmethod
    def _point_on_segment(
        y: float,
        z: float,
        a: tuple[float, float],
        b: tuple[float, float],
        tol: float,
    ) -> bool:
        ay, az = a
        by, bz = b

        dy = by - ay
        dz = bz - az
        py = y - ay
        pz = z - az

        cross = dy * pz - dz * py
        length = math.hypot(dy, dz)

        if length == 0.0:
            return math.hypot(py, pz) <= tol

        if abs(cross) > tol * length:
            return False

        dot = py * dy + pz * dz
        if dot < -tol * length:
            return False

        squared_length = dy * dy + dz * dz
        if dot > squared_length + tol * length:
            return False

        return True

    @staticmethod
    def _polygon_signed_area(vertices: np.ndarray) -> float:
        y = vertices[:, 0]
        z = vertices[:, 1]
        return 0.5 * float(
            np.dot(y, np.roll(z, -1))
            - np.dot(z, np.roll(y, -1))
        )


def _parse_options(options) -> dict[str, object]:
    if options is None:
        options = {}

    if not isinstance(options, dict):
        options = dict(options)

    supported = {
        "domain_source",
        "mapping",
        "connectivity",
        "boundary_tolerance",
        "require_prismatic",
    }
    unknown = set(options).difference(supported)

    if unknown:
        raise ValueError(
            "lagrangeL9 received unsupported cuf.basis_options: "
            f"{sorted(unknown)}"
        )

    return {
        "domain_source": str(
            options.get("domain_source", "csf_polygons")
        ),
        "mapping": str(
            options.get("mapping", "isoparametric")
        ),
        "connectivity": str(
            options.get("connectivity", "shared_points")
        ),
        "boundary_tolerance": float(
            options.get("boundary_tolerance", 1.0e-10)
        ),
        "require_prismatic": bool(
            options.get("require_prismatic", True)
        ),
    }


def _build(
    *,
    order,
    section_provider,
    continuous_section_field,
    options,
):
    """Construct the Lagrange-L9 expansion from the CSF section provider."""
    del continuous_section_field

    if int(order) != _L9_ORDER:
        raise ValueError(
            "lagrangeL9 is the quadratic 9-point Lagrange expansion; "
            "set cuf.order: 2"
        )

    config = _parse_options(options)

    return LagrangeL9Basis(
        section_provider=section_provider,
        **config,
    )


def _section_gauss_minimum(basis) -> int:
    """Three Gauss points integrate quartic products on straight L9 domains."""
    if not isinstance(basis, LagrangeL9Basis):
        raise TypeError(
            "lagrangeL9 received an incompatible basis"
        )
    return 3


def _longitudinal_transverse_degree(basis) -> int:
    """Do not assume an x-polynomial law for general CSF geometry."""
    if not isinstance(basis, LagrangeL9Basis):
        raise TypeError(
            "lagrangeL9 received an incompatible basis"
        )
    # A moving isoparametric basis is generally not polynomial in x.
    # The CUF core's existing Gauss-order estimate is therefore only a baseline
    # for a moving section; actual longitudinal convergence must be verified.
    return 0


register_cuf_basis_plugin(
    CUFBasisPlugin(
        name=_PLUGIN_NAME,
        builder=_build,
        section_gauss_minimum=_section_gauss_minimum,
        longitudinal_transverse_degree=(
            _longitudinal_transverse_degree
        ),
    )
)