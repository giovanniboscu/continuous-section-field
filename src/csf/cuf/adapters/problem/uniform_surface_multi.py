"""Uniform global-z traction on one or more separately integrated CSF edges.

Load-only component for ``problem.type: composite``. There are deliberately
no boundary-condition imports or methods here. Surface geometry and each
single-edge projection reuse the existing CSF-CUF uniform_surface module.

``components.z`` is signed force per unit ACTUAL surface area. Every selector
receives that same traction. Repeating a selector intentionally adds its load
again, as in surface_halfwave_transverse_supported.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
import numpy as np

from csf.cuf.adapters.problem.uniform_surface import (
    HorizontalRuledSurface,
    SurfaceSelector,
    UniformPhysicalSurfaceProjector,
)
from csf.cuf.adapters.problem._load_vector import assemble_distributed_load_vector


def _edge(value, *, path):
    if not isinstance(value, Mapping):
        raise TypeError(f"{path} must be a mapping")
    required = {"polygon_name", "edge_start_point_id"}
    missing, unknown = required - set(value), set(value) - required
    if missing or unknown:
        raise ValueError(
            f"{path}: missing {sorted(missing)}; unsupported {sorted(map(str, unknown))}"
        )
    name = value["polygon_name"]
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"{path}.polygon_name must be a nonempty string")
    return SurfaceSelector(
        polygon_name=name,
        edge_start_point_id=value["edge_start_point_id"],
    )


class SumOfUniformSurfaceProjectors:
    """Sum separately quadrature-integrated edge loads before FE assembly."""

    def __init__(self, projectors):
        self.projectors = tuple(projectors)
        if not self.projectors:
            raise ValueError("At least one surface projector is required")
        self.basis = self.projectors[0].basis
        if any(p.basis is not self.basis for p in self.projectors):
            raise ValueError("All projectors must use the same CUF basis")
        self.surfaces = tuple(p.surface for p in self.projectors)
        self.transverse_gauss_order = max(
            p.transverse_gauss_order for p in self.projectors
        )
        self._cache = {}

    def generalized_vector(self, x):
        x = float(x)
        if x in self._cache:
            return self._cache[x]
        contributions = tuple(p.generalized_vector(x) for p in self.projectors)
        size = int(self.basis.size)
        if any(v.shape != (size,) for v in contributions):
            raise ValueError("Inconsistent surface projection dimensions")
        values = np.fromiter(
            (math.fsum(float(v[j]) for v in contributions) for j in range(size)),
            dtype=float,
            count=size,
        )
        if not np.all(np.isfinite(values)):
            raise ValueError(f"Non-finite combined uniform surface load at x={x}")
        values.setflags(write=False)
        self._cache[x] = values
        return values


class _ModeField:
    def __init__(self, projector, tau):
        self.projector, self.tau = projector, int(tau)

    def value(self, x):
        return float(self.projector.generalized_vector(float(x))[self.tau - 1])


class UniformSurfaceMultipleEdges:
    """Independent load component; constraints belong to another component."""

    def __init__(self, *, selectors, z_component):
        self.selectors = tuple(selectors)
        if not self.selectors:
            raise ValueError("At least one selected surface is required")
        self.z_component = float(z_component)
        if not math.isfinite(self.z_component):
            raise ValueError("components.z must be finite")
        self._resolved_key = None
        self._surfaces = None

    def _resolve_surfaces(self, section_provider, x0, x1):
        key = (id(section_provider), float(x0), float(x1))
        if self._surfaces is None or self._resolved_key != key:
            self._surfaces = tuple(
                HorizontalRuledSurface(
                    section_provider=section_provider,
                    selector=selector,
                    x0=float(x0),
                    x1=float(x1),
                )
                for selector in self.selectors
            )
            self._resolved_key = key
        return self._surfaces

    def build_load_vector(
        self, *, section_provider, basis, mesh, dof_layout,
        longitudinal_integrator, x0, x1,
    ):
        if int(basis.size) != int(dof_layout.basis_size):
            raise ValueError("CUF basis size and DOF layout disagree")
        surfaces = self._resolve_surfaces(section_provider, x0, x1)
        projector = SumOfUniformSurfaceProjectors(
            UniformPhysicalSurfaceProjector(
                surface=surface, basis=basis, z_component=self.z_component,
            )
            for surface in surfaces
        )
        fields = tuple(_ModeField(projector, tau)
                       for tau in range(1, int(basis.size) + 1))
        vector = assemble_distributed_load_vector(
            mesh=mesh,
            dof_layout=dof_layout,
            longitudinal_integrator=longitudinal_integrator,
            component="z",
            fields=fields,
        )
        return vector, projector

    def tracked_points(self, section_provider, x):
        x0, x1 = map(float, section_provider.longitudinal_domain())
        surfaces = self._resolve_surfaces(section_provider, x0, x1)
        points = []
        for i, surface in enumerate(surfaces, start=1):
            edge = surface.edge(float(x))
            prefix = "loaded_edge" if len(surfaces) == 1 else f"loaded_surface_{i}"
            points.extend((
                (f"{prefix}_start", edge.y_start, edge.z_start),
                (f"{prefix}_end", edge.y_end, edge.z_end),
            ))
        return tuple(points)


def build_problem(problem_type, options):
    """Factory for the existing local composite loader; no solver change."""
    if problem_type != "composite":
        raise ValueError("uniform_surface_multi expects problem.type: composite")
    if not isinstance(options, Mapping):
        raise TypeError("problem.load must be a mapping")
    unknown = set(options) - {"surface", "surfaces", "components"}
    if unknown:
        raise ValueError(f"Unknown uniform surface options: {sorted(map(str, unknown))}")
    if ("surface" in options) == ("surfaces" in options):
        raise ValueError("Specify exactly one of surface or surfaces")
    if "surface" in options:
        selectors = (_edge(options["surface"], path="problem.load.surface"),)
    else:
        entries = options["surfaces"]
        if not isinstance(entries, list) or not entries:
            raise TypeError("problem.load.surfaces must be a nonempty list")
        selectors = tuple(_edge(v, path=f"problem.load.surfaces[{i}]")
                          for i, v in enumerate(entries))
    components = options.get("components")
    if not isinstance(components, Mapping) or set(components) != {"z"}:
        raise ValueError("problem.load.components must contain exactly z")
    value = components["z"]
    if isinstance(value, bool):
        raise TypeError("problem.load.components.z must be a finite number")
    try:
        value = float(value)
    except (TypeError, ValueError) as exc:
        raise TypeError("problem.load.components.z must be a finite number") from exc
    if not math.isfinite(value):
        raise ValueError("problem.load.components.z must be finite")
    return UniformSurfaceMultipleEdges(selectors=selectors, z_component=value)
