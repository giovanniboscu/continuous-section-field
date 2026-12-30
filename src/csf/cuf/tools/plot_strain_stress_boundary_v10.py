# Version: CSF-CUF plot_strain_stress_boundary v14.9.0 - opt-in physical longitudinal line.
# Revision-ID: 4a9d64b9-35da-44fb-b0ad-3feaa3150f8a
# v14.9.0: Add CUF-only fixed-y,z longitudinal line; native field/material evaluation.
# Existing workflows, output schemas and numerical algorithms remain unchanged.
# Based on v14.8.3 (Revision-ID: 3bd9380b-6c81-434b-8839-7f4f98b41d1f).
# v14.8.3 (2026-12-19): Display the user-facing polygon ID in longitudinal
# boundary and transverse perimeter titles. Internal indices and exports unchanged.
# v14.8.2 (2026-12-19): Draw unselected polygon outlines and show the full
# section extent on scalar/vector maps. Colors/arrows remain selected-only.
# Field sampling, color scales, arrow sizing, CSV and NPZ exports are unchanged.
# v14.8.1 (2026-12-19): --polygon-ids 0 3 7 selects CSF polygon positions.
# Omit the flag for all polygons. Existing output polygon_index/domain_id remain
# one-based; checkpoint domain mapping and complete model geometry are unchanged.
# Based on v14.7.0 (Revision-ID: 8b8362c3-badc-4c7b-abe6-e2034e68ae20).
# v14.8.0: Replace averaged shear plots with pointwise tau_xz(x0,y0,z).
#           Retain actual material/FEM traces and gaps; remove obsolete shear plots.
#           Existing longitudinal, Gauss, map and perimeter algorithms unchanged.
# v14.6.2: Read native gauss_stress from the CSF-driven stdBrick exporter.
#          Map integration points using the discrete H8 geometry and the
#          declared OpenSees ordering; permute components without stress recovery.
#          Audit materials at the exported material sampling centroids.
#          Existing standard NPZ, legacy displacement-only and H20 paths retained.
# v14.6.1: Accept the CSF-driven OpenSees H8 exporter NPZ without an unused
#          legacy amplitude field; reject mesh-only NPZ before field recovery.
#          All existing output schemas, plots, sampling, and FEM laws unchanged.
# v14.6.0: Per-figure CSV companions are written by default under figure_csv/.
#          Every CSV uses the PNG basename, preserves the exact figure/panel grouping,
#          contains the numerical samples represented by that figure, and records extrema.
#          --no-plots keeps the same per-figure CSV grouping; --no-figure-csv disables it.
#          Minimal CSV preamble identifies the corresponding PNG unambiguously.
# v14.5.0: --transverse-perimeter-only skips all map sampling, export and rendering.
#          The new switch implies perimeter mode and retains optional FEM3D overlays.
#          Expanded CLI help documents modes, dependencies, examples and output files.
#          Existing flags, recovery algorithms, plotted values and styles are unchanged.
# v14.4.0: Optional FEM3D H8 overlays on fixed-x boundary and inward perimeters.
#          Same coordinates, material-side recovery and scatter style as longitudinal plots.
#          Separate FEM NPZ/CSV exports retain every element-side value without averaging.
#          CUF-only perimeters, maps, longitudinal and Gauss recovery remain unchanged.
# v14.3.0: Optional fixed-x perimeter strain/stress plots for each material polygon.
#          Direct CSF/CUF API evaluation, including parallel-edge inward polygons.
#          Independent NPZ/CSV exports; legacy modes and export schemas preserved.
#          No raw YAML parsing, geometry repair, field interpolation or side averaging.
# v14.2.7: Classify voids using polygon.weightabs from field.section(x).
#          Absolute carrier != abs(polygon.weight). No endpoint fallback.
#          Reuse bridge.field; load the CSF model once in transverse mode.
#          Separate model loading from API-only sampling for regression tests.
#          Export the actual section weightabs and void mask in the NPZ.
# v14.2.4: Zero-absolute-weight cavities without third-party geometry dependencies.
#          Polygon clipping, area subtraction and physical-point selection.
# v14.2.2: Globally proportional vector density and length. Per-polygon direct
#          arrow sampling with one physical step based on the full section.
# v14.2.1: Initialize the material provider before polygon sampling; return local samples
#          to the plotters and persist their exact coordinates/values in the NPZ.
# v14.2: Direct Y-Z transverse maps and shear stress vector plot with one color scale.
#         Vector arrows use (tau_xy, tau_xz) and direct per-polygon samples.
#         New CLI --transverse-x, --transverse-grid, --transverse-vector-grid.
#         All prior Gauss / boundary modes remain available.
# v14.1: Gauss plot-mode compares only FEM integration points selected for plot trajectories.
# v14: native OpenSees Gauss comparison + element-material boundary stresses.
# v13 moving-domain and polygon-side handling remain unchanged.
# Previous Revision-ID: 3d473863-6913-41ef-86fc-17b62bec99a8
#
# Changelog v13:
# - Recognize moving solved-field v5 through domain_vertices_at(x).
# - Match CSF polygons to mathematical checkpoint domains at EVERY sampled x.
# - Reject geometry mismatches and changing domain identities before recovery.
# - Retain exact polygon-side strain evaluation and native CSF constitutive law.
# - Preserve legacy recovery, FEM3D logic, plots and existing CLI arguments.
# - Add --no-plots for numerical-only recovery; print script path/version.
# - No changes to the solver, checkpoint, material law or sampling positions.
#
# Changelog v12:
# - FEM3D element-side selection now uses positive transverse area overlap
#   with the requested CSF polygon for axis-aligned extruded H8 elements.
# - One FEM element can belong to multiple CSF subdivisions; its existing
#   unaveraged H8 field is evaluated at the ORIGINAL sample position.
# - Preserve existing centroid-based assignment for other H8 geometries,
#   and reject ambiguous assignments instead of inventing a side.
# - No changes to CUF sampling, checkpoint data, or constitutive recovery.
#
# Changelog v11.1:
# - Added unique Revision-ID for auditability.
# - Header-only revision; no numerical or functional changes.
#
# Changelog v11:
# - For solved-field v4, select a polygon-side derivative explicitly using
#   the mathematical checkpoint domain index (validated against CSF geometry).
# - Original polygon-vertex sampling is unchanged; no inward displacement,
#   derivative averaging, interpolation, or fitted stress recovery.
# - Split plots into small page files to avoid very large 36-panel figures.
# - Persist numeric samples before plotting, even if PNG rendering is interrupted.
# Changelog v10: FEM3D loader now accepts both the standardized
# fem3d_h8_displacement v1 schema and the legacy I-Shape raw H8 NPZ schema
# (nodes/elements/displacement/amplitude/x0/x1). No conversion or resampling.
# Changelog v9: optional inward-bisector sampling at polygon vertices; when
# --inward-offset is supplied, every plot is replicated at points shifted
# inside each polygon by the requested physical distance. Legacy output is unchanged.
# Changelog v8: optional native H8 FEM3D displacement/strain overlays; explicit
# CSF-law stress recovery; polygon-side selection; per-element exports, no averaging.
# Native model values only: no assumed unit system and no automatic scaling.
"""Recover and plot displacement, strain and stress along CSF polygon vertices.

Optional FEM3D comparison:
    --fem3d checkpoint.fem.npz overlays native H8 displacement and strain.
    --fem-stress-from-csf additionally recovers stress using the CSF material law.
    FEM and CUF must share physical axes, units, geometry and material partition.
    The FEM and CSF must share the same physical domain and material law.
    For extruded rectangular H8 elements, FEM cells may cross purely internal
    CSF subdivisions. No unit conversion, nodal strain averaging or nearest-
    point extrapolation is performed. Polygon-side FEM traces are selected by
    positive cross-sectional area overlap and evaluated at the original point.

Inputs:
    CUF output tree containing compiled displacement checkpoints (*.cuf.npz), or one explicit checkpoint
    original CSF YAML

For each sampled longitudinal station, the physical coordinates of every selected
CSF polygon vertex are obtained from the CSF geometry. At each moving boundary
point (x, y(x), z(x)):

    u       = compiled_field(x, y, z)
    epsilon = compiled_field.strain(x, y, z)
    C       = bridge.constitutive_provider.matrix(...)
    sigma   = C @ epsilon

The constitutive matrix therefore comes directly from the CUF-core provider.
No constitutive law is duplicated in this tool.

By default every polygon vertex identity is retained (``--vertices all``),
including coincident vertices belonging to different polygons. This is required
to recover material-side stresses unambiguously at polygon interfaces.
``--vertices unique`` remains available when a single representative value is desired.

Optional inward sampling:
    --inward-offset D keeps all original boundary plots and additionally repeats
    every plot at points shifted by distance D along the internal angle bisector
    of the corresponding polygon vertex. Collinear boundary vertices use the same
    rule through the coincident inward edge normals, which gives the inward normal.
    The distance is expressed in the native transverse model units.

Optional transverse perimeter sampling (v14.3.0):
    --transverse-x X --transverse-perimeter preserves the existing maps and adds
    six strain and six stress plots per material polygon, at fixed X, against
    physical perimeter arc length. --transverse-perimeter-points controls density.
    --transverse-inward-offset D adds a separate parallel-edge inward contour;
    this is intentionally distinct from the legacy longitudinal --inward-offset.
    Geometry, absolute weights and child exclusions are obtained only from CSF
    APIs. See README.md for geometry safeguards, exports, and all CLI options.

Optional FEM3D perimeter overlays (v14.4.0):
    Adding --fem3d with --transverse-perimeter evaluates H8 displacement/strain
    at the exact CUF boundary and inward coordinates. The longitudinal material
    options also apply here: element material by default when available, or
    --fem-stress-from-csf explicitly. Missing material never means zero stress.
    CUF lines and orange FEM markers share the same axes and longitudinal style.
    Multiple element-side values remain separate; maps and Gauss modes are unchanged.

Optional perimeter-only mode (v14.5.0):
    --transverse-x X --transverse-perimeter-only computes and saves only the
    boundary and optional inward perimeters, including FEM3D when supplied.
    It implies --transverse-perimeter; both flags may be given, with only mode
    taking precedence. No map grids, map fields, map NPZ or map PNGs are produced.
    Map grid settings are unused in this mode. --no-plots still saves perimeter
    NPZ/CSV data. Files left by earlier runs are never deleted automatically.

Pointwise height shear profile (v14.8.0; replaces the averaged v14.7.0 plots):
    --transverse-x X --transverse-shear-profile samples signed tau_xz(X,Y,z)
    at fixed Y (--transverse-shear-profile-y, default 0). The longitudinal
    plane y=Y cuts the web when Y lies within it; x=X selects one height line.
    Material intervals come from the CSF section at X, including child/void
    exclusions. No width/thickness/longitudinal averaging or quadrature.
    --transverse-shear-profile-only skips maps and perimeters. Optional H8/H20
    overlays evaluate exactly the same physical points, retaining every
    material and element trace. Straight/tapered rectangular FEM slices only.
    No Gauss stress extrapolation, smoothing or forced stress continuity.
    Optional --shear-length-unit / --shear-stress-unit label axes without
    changing numbers. The previous tau_xy band and averaged tau_xz PNG/CSV
    files are removed from the current shear_profile output directory after
    successful extraction/export. Other plot workflows remain available.
"""

from __future__ import annotations

import argparse
import csv
import json
import warnings
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np



CURVES = [
    ("ux", 0, "displacement", r"$u_x$", r"Displacement, $u_x$"),
    ("uy", 1, "displacement", r"$u_y$", r"Displacement, $u_y$"),
    ("uz", 2, "displacement", r"$u_z$", r"Displacement, $u_z$"),
    ("epsilon_xx", 0, "strain", r"$\varepsilon_{xx}$", r"Strain, $\varepsilon_{xx}$"),
    ("epsilon_yy", 1, "strain", r"$\varepsilon_{yy}$", r"Strain, $\varepsilon_{yy}$"),
    ("epsilon_zz", 2, "strain", r"$\varepsilon_{zz}$", r"Strain, $\varepsilon_{zz}$"),
    ("gamma_yz", 3, "strain", r"$\gamma_{yz}$", r"Shear strain, $\gamma_{yz}$"),
    ("gamma_xz", 4, "strain", r"$\gamma_{xz}$", r"Shear strain, $\gamma_{xz}$"),
    ("gamma_xy", 5, "strain", r"$\gamma_{xy}$", r"Shear strain, $\gamma_{xy}$"),
    ("sigma_xx", 0, "stress", r"$\sigma_{xx}$", r"Stress, $\sigma_{xx}$"),
    ("sigma_yy", 1, "stress", r"$\sigma_{yy}$", r"Stress, $\sigma_{yy}$"),
    ("sigma_zz", 2, "stress", r"$\sigma_{zz}$", r"Stress, $\sigma_{zz}$"),
    ("tau_yz", 3, "stress", r"$\tau_{yz}$", r"Stress, $\tau_{yz}$"),
    ("tau_xz", 4, "stress", r"$\tau_{xz}$", r"Stress, $\tau_{xz}$"),
    ("tau_xy", 5, "stress", r"$\tau_{xy}$", r"Stress, $\tau_{xy}$"),
]


def unique_vertices(section, polygon_ids=None):
    """Return one CSF identity for each distinct physical vertex."""
    selectors = []
    aliases = {}
    for pi, polygon in enumerate(section.polygons):
        if polygon_ids is not None and pi not in polygon_ids:
            continue
        for vi, vertex in enumerate(polygon.vertices):
            identity = (pi, vi)
            for previous in selectors:
                pp, pv = previous
                other = section.polygons[pp].vertices[pv]
                if np.allclose(
                    [vertex.x, vertex.y],
                    [other.x, other.y],
                    rtol=0.0,
                    atol=1.0e-8,
                ):
                    aliases[previous].append(identity)
                    break
            else:
                selectors.append(identity)
                aliases[identity] = [identity]
    return selectors, aliases




def inward_bisector_point(polygon, vertex_index: int, distance: float) -> tuple[float, float]:
    """Move one polygon vertex inward by ``distance`` along its internal bisector.

    The direction is built from the inward unit normals of the two incident
    polygon edges. This also handles a collinear 180-degree boundary vertex:
    the two inward normals coincide and their sum is simply the inward normal.
    """
    distance = float(distance)
    if not math.isfinite(distance) or distance <= 0.0:
        raise ValueError("inward offset must be a positive finite distance")

    coords = np.asarray([(float(v.x), float(v.y)) for v in polygon.vertices], dtype=float)
    count = len(coords)
    if count < 3:
        raise ValueError("polygon must contain at least three vertices")
    vi = int(vertex_index)
    if not 0 <= vi < count:
        raise IndexError(f"vertex index {vi} outside polygon with {count} vertices")

    previous = coords[(vi - 1) % count]
    current = coords[vi]
    following = coords[(vi + 1) % count]
    incoming = current - previous
    outgoing = following - current
    incoming_norm = float(np.linalg.norm(incoming))
    outgoing_norm = float(np.linalg.norm(outgoing))
    if incoming_norm <= 0.0 or outgoing_norm <= 0.0:
        raise ValueError(f"degenerate polygon edge at vertex {vi}")

    x = coords[:, 0]
    y = coords[:, 1]
    signed_area2 = float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))
    if abs(signed_area2) <= 64.0 * np.finfo(float).eps * max(1.0, float(np.max(np.abs(coords))) ** 2):
        raise ValueError("polygon orientation is undefined because its signed area is zero")

    def left_normal(edge):
        return np.asarray((-edge[1], edge[0]), dtype=float)

    if signed_area2 > 0.0:  # counter-clockwise polygon: interior is to the left
        normal_in = left_normal(incoming) / incoming_norm
        normal_out = left_normal(outgoing) / outgoing_norm
    else:  # clockwise polygon: interior is to the right
        normal_in = -left_normal(incoming) / incoming_norm
        normal_out = -left_normal(outgoing) / outgoing_norm

    direction = normal_in + normal_out
    direction_norm = float(np.linalg.norm(direction))
    if direction_norm <= 128.0 * np.finfo(float).eps:
        raise ValueError(
            f"internal bisector is undefined at polygon vertex {vi}; "
            "incident inward normals cancel"
        )
    direction /= direction_norm
    candidate = current + distance * direction

    from matplotlib.path import Path as PolygonPath
    path = PolygonPath(np.vstack((coords, coords[0])), closed=True)
    if not path.contains_point(candidate):
        raise ValueError(
            f"inward offset {distance:g} leaves polygon at vertex {vi}: "
            f"candidate=({candidate[0]:g}, {candidate[1]:g})"
        )
    return float(candidate[0]), float(candidate[1])


def offset_tag(value: float) -> str:
    """Filesystem-safe compact representation of one positive offset."""
    return f"{float(value):g}".replace("-", "m").replace("+", "").replace(".", "p")


def sample_geometry(csf_field, points: int, mode: str, inward_offset: float | None = None,
                    *, polygon_ids=None):
    """Follow homologous CSF polygon vertices, optionally shifted inside each polygon."""
    if points < 2:
        raise ValueError("--points must be >= 2")

    start = float(csf_field.s0.z)
    end = float(csf_field.s1.z)
    if end <= start:
        raise ValueError("CSF longitudinal end must exceed its start")

    x_values = np.linspace(start, end, int(points))
    sections = [csf_field.section(float(x)) for x in x_values]
    first = sections[0]

    if mode == "unique":
        selectors, aliases = unique_vertices(first, polygon_ids)
        if not selectors:
            raise ValueError("No section vertices found")
    else:
        selectors = [
            (pi, vi)
            for pi, polygon in enumerate(first.polygons)
            if polygon_ids is None or pi in polygon_ids
            for vi in range(len(polygon.vertices))
        ]
        aliases = {identity: [identity] for identity in selectors}

    point_ids = tuple(
        f"polygon_{pi + 1}_vertex_{vi}"
        for pi, vi in selectors
    )

    rows = []
    for x, section in zip(x_values, sections):
        if len(section.polygons) != len(first.polygons) or any(
            len(p.vertices) != len(q.vertices)
            for p, q in zip(section.polygons, first.polygons)
        ):
            raise ValueError(
                "Section topology changed: polygon/vertex identities cannot be followed"
            )

        if mode == "unique":
            current, current_aliases = unique_vertices(section, polygon_ids)
            if current != selectors or current_aliases != aliases:
                raise ValueError(
                    "Coincident vertex identities change along the beam; "
                    "use --vertices all"
                )

        for point_id, (pi, vi) in zip(point_ids, selectors):
            polygon = section.polygons[pi]
            vertex = polygon.vertices[vi]
            if inward_offset is None:
                sample_y = float(vertex.x)
                sample_z = float(vertex.y)
            else:
                sample_y, sample_z = inward_bisector_point(polygon, vi, inward_offset)
            rows.append(
                {
                    "point": point_id,
                    "polygon_index": pi + 1,
                    "vertex_index": vi,
                    "polygon_name": first.polygons[pi].name,
                    "vertex_aliases": ";".join(
                        f"polygon_{pp + 1}_vertex_{pv}"
                        for pp, pv in aliases[(pi, vi)]
                    ),
                    "x": float(x),
                    "x_over_L": float((x - start) / (end - start)),
                    "y": sample_y,
                    "z": sample_z,
                }
            )

    if inward_offset is None:
        print("Boundary points: " + ", ".join(point_ids))
    else:
        print(f"Inward points (offset={float(inward_offset):g}): " + ", ".join(point_ids))
    return point_ids, rows, start, end


def map_checkpoint_domains_to_csf(field, section, *, x: float | None = None):
    """Map 1-based CSF polygons to 0-based solved-field domains at the SAME x.

    v4 stores fixed domains in ``solved_domain_vertices``. v5 stores moving
    domains and that v4-only property is None: use ``domain_vertices_at(x)``.
    None is returned only when the compiled field has no explicit solved
    domains (legacy recovery). Match physical vertices, never assume ordering.
    """
    if x is None:
        x = getattr(section, "z", None)
        if x is None:
            x = field.x_start
    x = float(x)
    if not math.isfinite(x):
        raise ValueError("domain-matching station must be finite")

    vertices_at = getattr(field, "domain_vertices_at", None)
    if callable(vertices_at):
        vertices = vertices_at(x)
    else:
        # Compatibility with pre-v5 compiled-field implementations.
        vertices = getattr(field, "solved_domain_vertices", None)
    if vertices is None:
        return None

    polygons = tuple(section.polygons)
    if len(polygons) != len(vertices):
        raise ValueError(
            "Solved-field checkpoint and supplied CSF YAML contain "
            f"different transverse domain counts at x={x:g} "
            f"({len(vertices)} vs {len(polygons)}). Use the matching CSF model."
        )
    if not polygons:
        raise ValueError(f"No transverse domains at x={x:g}")

    def match_vertices(a, b):
        if a.shape != b.shape:
            return False
        if not np.isfinite(a).all() or not np.isfinite(b).all():
            return False
        scale = max(1., float(np.max(np.abs(a))), float(np.max(np.abs(b))))
        atol = 1.e-10 * scale
        available = list(range(len(b)))
        for point in a:
            possible = [j for j in available if np.allclose(point, b[j], rtol=0., atol=atol)]
            if not possible:
                return False
            available.remove(possible[0])
        return True

    lookup = {}
    remaining = set(range(len(vertices)))
    for pi, polygon in enumerate(polygons, start=1):
        csf_vertices = np.asarray([(v.x, v.y) for v in polygon.vertices], dtype=float)
        matches = [idx for idx in sorted(remaining)
                   if match_vertices(csf_vertices, np.asarray(vertices[idx], dtype=float))]
        if len(matches) != 1:
            raise ValueError(
                "Solved-field checkpoint domain geometry does not match "
                f"CSF polygon {pi} at x={x:g}; matching domains={matches}. "
                "Check the CSF YAML, checkpoint and moving geometry."
            )
        lookup[pi] = matches[0]
        remaining.remove(matches[0])
    return lookup


def validate_checkpoint_domain_lookups(field, csf_field, stations):
    """Validate full polygon geometry at every requested longitudinal station.

    The mapping must retain the same polygon/domain identities along the beam.
    A fixed mapping established at x_start alone would not detect a different
    taper, an interior trajectory mismatch, or a changed domain ordering.
    """
    xs = sorted(set(float(x) for x in stations))
    if not xs:
        raise ValueError("No stations supplied for checkpoint/CSF validation")
    lookups = {}
    for x in xs:
        current = map_checkpoint_domains_to_csf(field, csf_field.section(x), x=x)
        if lookups:
            reference = lookups[xs[0]]
            if current != reference:
                raise ValueError(
                    f"Checkpoint-to-CSF domain identities change at x={x:g}: "
                    f"initial mapping={reference}, current mapping={current}. "
                    "Do not select a stress side from a mismatching partition."
                )
        lookups[x] = current
    reference = lookups[xs[0]]
    if reference is None:
        print("[domains] legacy field: existing derivative recovery retained", flush=True)
    else:
        mapping = ", ".join(f"{pi}->{di}" for pi, di in sorted(reference.items()))
        print(
            f"[domains] validated {len(reference)} domains at {len(xs)} stations; "
            f"CSF polygon (1-based) -> checkpoint domain (0-based): {mapping}",
            flush=True,
        )
    return lookups


def _recover_boundary_field_sets(
    npz_path: Path,
    csf_yaml: Path,
    points: int,
    vertices: str,
    inward_offset: float | None = None,
    *, polygon_ids=None,
):
    from csf.io.csf_reader import CSFReader
    from csf.io.csf_issues import CSFIssues
    from csf.cuf.csf_bridge import CSFCUFModelBridge
    from csf.cuf.solver.compiled_field import CompiledDisplacementField

    field = CompiledDisplacementField.load(npz_path)
    bridge = CSFCUFModelBridge.from_yaml(csf_yaml)

    result = CSFReader().read_file(str(csf_yaml))
    if not result.ok or result.field is None:
        raise ValueError(CSFIssues.format_report(result.issues))

    point_ids, geometry, start, end = sample_geometry(
        result.field, points, vertices, polygon_ids=polygon_ids
    )
    inward_geometry = None
    if inward_offset is not None:
        inward_ids, inward_geometry, inward_start, inward_end = sample_geometry(
            result.field, points, vertices, inward_offset=inward_offset,
            polygon_ids=polygon_ids
        )
        if inward_ids != point_ids or inward_start != start or inward_end != end:
            raise RuntimeError("inward sampling changed point identities or longitudinal domain")

    field_domain = np.asarray((field.x_start, field.x_end), dtype=float)
    csf_domain = np.asarray((start, end), dtype=float)
    scale = max(1.0, float(np.max(np.abs(np.r_[field_domain, csf_domain]))))
    atol = 64.0 * np.finfo(float).eps * scale
    if not np.allclose(field_domain, csf_domain, rtol=0.0, atol=atol):
        raise ValueError(
            "NPZ and CSF YAML longitudinal domains differ: "
            f"NPZ={tuple(field_domain)}, CSF={tuple(csf_domain)}"
        )

    constitutive_provider = bridge.constitutive_provider
    domain_lookups = validate_checkpoint_domain_lookups(
        field, result.field, (station["x"] for station in geometry)
    )

    def recover(geometry_rows):
        recovered_rows = []
        for station in geometry_rows:
            x = float(station["x"])
            y = float(station["y"])
            z = float(station["z"])

            # The sampled point carries its CSF polygon identity. CUF material
            # domain ids are 1-based and follow polygon order, so use that
            # identity directly. This remains unambiguous after moving inward.
            domain_id = int(station["polygon_index"])

            domain_lookup = domain_lookups[x]
            displacement = np.asarray(field(x, y, z), dtype=float)
            if domain_lookup is None:
                # Legacy representations: preserve the existing evaluation.
                strain = np.asarray(field.strain(x, y, z), dtype=float)
            else:
                # v4/v5: select the mathematical one-sided derivative at the exact
                # CSF vertex, using the already-known physical polygon side.
                side_index = domain_lookup[domain_id]
                strain = np.asarray(
                    field.strain(x, y, z, domain_index=side_index), dtype=float
                )

            if displacement.shape != (3,):
                raise RuntimeError(
                    f"compiled displacement returned shape {displacement.shape}, expected (3,)"
                )
            if strain.shape != (6,):
                raise RuntimeError(
                    f"compiled strain returned shape {strain.shape}, expected (6,)"
                )

            C = np.asarray(
                constitutive_provider.matrix(
                    x=x,
                    domain_id=domain_id,
                    y=y,
                    z=z,
                ),
                dtype=float,
            )
            if C.shape != (6, 6):
                raise RuntimeError(
                    f"CUF constitutive provider returned shape {C.shape}, expected (6, 6)"
                )

            stress = C @ strain
            row = dict(station)
            row["displacement"] = displacement
            row["strain"] = strain
            row["stress"] = stress
            recovered_rows.append(row)
        return recovered_rows

    rows = recover(geometry)
    inward_rows = recover(inward_geometry) if inward_geometry is not None else None
    return point_ids, rows, inward_rows


def recover_boundary_fields(npz_path: Path, csf_yaml: Path, points: int, vertices: str,
                            *, polygon_ids=None):
    """Backward-compatible boundary-only recovery used by earlier callers."""
    point_ids, rows, _ = _recover_boundary_field_sets(
        npz_path, csf_yaml, points, vertices, inward_offset=None,
        polygon_ids=polygon_ids
    )
    return point_ids, rows


def recover_boundary_and_inward_fields(
    npz_path: Path,
    csf_yaml: Path,
    points: int,
    vertices: str,
    inward_offset: float,
    *, polygon_ids=None,
):
    """Recover both the original vertices and their inward-offset counterparts."""
    point_ids, rows, inward_rows = _recover_boundary_field_sets(
        npz_path, csf_yaml, points, vertices, inward_offset=inward_offset,
        polygon_ids=polygon_ids
    )
    if inward_rows is None:
        raise RuntimeError("inward recovery unexpectedly produced no rows")
    return point_ids, rows, inward_rows


class FEM3DH8:
    """Recover native H8 fields. No extrapolation or averaging across elements."""

    SIGNS = np.array([
        [-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
        [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1],
    ], dtype=float)

    def __init__(self, path):
        from scipy.spatial import cKDTree

        path = Path(path).expanduser().resolve()
        with np.load(path, allow_pickle=False) as data:
            keys = set(data.files)
            self.material_sampling_points = None
            if "element_geometric_centroid" in keys:
                self.material_sampling_points = np.asarray(data["element_geometric_centroid"], dtype=float)

            standard_required = {
                "format", "coordinate_system", "element_type", "version",
                "connectivity_index_base", "coordinates", "displacements",
                "connectivity", "element_ids", "units",
            }
            legacy_i_shape_required = {
                # The former exporter wrote 'amplitude', but this visualizer
                # never used it. The CSF-driven OpenSees H8 exporter does not
                # write it; both producers share the fields below.
                "nodes", "elements", "displacement", "x0", "x1",
            }

            if standard_required.issubset(keys):
                for key, value in (
                    ("format", "fem3d_h8_displacement"),
                    ("coordinate_system", "CUF"),
                    ("element_type", "stdBrick"),
                ):
                    if str(np.asarray(data[key]).item()) != value:
                        raise ValueError(f"FEM3D requires {key}={value!r}")
                if int(np.asarray(data["version"]).item()) != 1:
                    raise ValueError("Unsupported FEM3D checkpoint version")
                base = int(np.asarray(data["connectivity_index_base"]).item())
                if base not in (0, 1):
                    raise ValueError("FEM3D connectivity_index_base must be 0 or 1")

                coords = np.asarray(data["coordinates"], dtype=float)
                disp = np.asarray(data["displacements"], dtype=float)
                raw_conn = np.asarray(data["connectivity"])
                if not np.issubdtype(raw_conn.dtype, np.integer):
                    raise ValueError("FEM3D connectivity must contain integer indices")
                conn = raw_conn.astype(np.int64) - base
                self.ids = np.asarray(data["element_ids"])
                self.units = str(np.asarray(data["units"]).item())
                self.source_schema = "fem3d_h8_displacement v1"
                has_element_material = {"element_E", "element_G", "element_nu"}.issubset(keys)
                self.element_E = np.asarray(data["element_E"], dtype=float) if has_element_material else None
                self.element_G = np.asarray(data["element_G"], dtype=float) if has_element_material else None
                self.element_nu = np.asarray(data["element_nu"], dtype=float) if has_element_material else None
                gauss_keys = {"gauss_natural_coordinates", "gauss_coordinates",
                              "gauss_stresses_opensees", "gauss_stresses_cuf_order",
                              "gauss_stress_components_opensees", "gauss_stress_components_cuf"}
                if gauss_keys & keys and not gauss_keys.issubset(keys):
                    raise ValueError("Incomplete native Gauss stress metadata; rerun FEM3D with the updated exporter")
                self.native_stresses = (np.asarray(data["gauss_stresses_cuf_order"], dtype=float)
                                        if gauss_keys.issubset(keys) else None)
                self.gauss_coordinates = (np.asarray(data["gauss_coordinates"], dtype=float)
                                          if gauss_keys.issubset(keys) else None)
                self.gauss_natural = (np.asarray(data["gauss_natural_coordinates"], dtype=float)
                                      if gauss_keys.issubset(keys) else None)
                if self.native_stresses is not None:
                    expected_os = ["sigma_xx", "sigma_yy", "sigma_zz", "tau_xy", "tau_yz", "tau_xz"]
                    expected_cuf = ["sigma_xx", "sigma_yy", "sigma_zz", "tau_yz", "tau_xz", "tau_xy"]
                    if list(data["gauss_stress_components_opensees"]) != expected_os or list(data["gauss_stress_components_cuf"]) != expected_cuf:
                        raise ValueError("Unexpected native stress component order in FEM3D checkpoint")
                    original = np.asarray(data["gauss_stresses_opensees"], dtype=float)
                    if not np.array_equal(self.native_stresses, original[:, :, [0,1,2,4,5,3]]):
                        raise ValueError("OpenSees-to-CUF stress component permutation is inconsistent")

            elif legacy_i_shape_required.issubset(keys):
                # Reject an unsolved OpenSees mesh-only export. The old I-Shape
                # files have no status key and continue to be accepted.
                if "status" in keys and str(np.asarray(data["status"]).item()) == "mesh_only":
                    raise ValueError(
                        "FEM3D NPZ has status='mesh_only' (no OpenSees displacement "
                        "solution); rerun FEM3D without --mesh-only"
                    )
                # Legacy I-Shape FEM3D files are raw stdBrick H8 results.
                # Their generator writes coordinates directly as (x,y,z) in the
                # same physical axes used by the CUF comparison and stores
                # zero-based connectivity in ``elements``.
                coords = np.asarray(data["nodes"], dtype=float)
                disp = np.asarray(data["displacement"], dtype=float)
                raw_conn = np.asarray(data["elements"])
                if not np.issubdtype(raw_conn.dtype, np.integer):
                    raise ValueError("Legacy FEM3D elements must contain integer indices")
                conn = raw_conn.astype(np.int64)
                self.ids = np.arange(len(conn), dtype=np.int64)
                self.units = str(np.asarray(data["units"]).item()) if "units" in keys else "native"
                self.source_schema = (
                    "CSF-driven OpenSees H8 NPZ"
                    if "status" in keys and str(np.asarray(data["status"]).item()) == "solved_opensees"
                    else "legacy I-Shape H8 NPZ"
                )
                material_keys = {"element_E", "element_G", "element_nu"}
                if material_keys & keys and not material_keys.issubset(keys):
                    raise ValueError("Incomplete FEM element material metadata")
                for name in material_keys:
                    setattr(self, name, np.asarray(data[name], dtype=float) if name in keys else None)
                self.native_stresses = self.gauss_coordinates = self.gauss_natural = None
                # Current CSF-driven stdBrick export: native stresses are stored
                # in OpenSees order; physical Gauss coordinates are not stored.
                # Use the declared native order and the existing H8 shape map.
                native_keys = {"gauss_stress", "gauss_stress_component_order",
                               "gauss_stress_point_order"}
                if native_keys & keys:
                    if not native_keys.issubset(keys):
                        raise ValueError("Incomplete CSF-driven native Gauss stress metadata")
                    if list(data["gauss_stress_component_order"]) != ["xx", "yy", "zz", "xy", "yz", "xz"]:
                        raise ValueError("Unexpected CSF-driven OpenSees stress component order")
                    if str(np.asarray(data["gauss_stress_point_order"]).item()) != (
                            "OpenSees stdBrick native: r(-,+) outer, s(-,+) middle, t(-,+) inner"):
                        raise ValueError("Unexpected CSF-driven OpenSees Gauss point order")
                    raw = np.asarray(data["gauss_stress"], dtype=float)
                    if raw.shape != (len(conn), 8, 6) or not np.isfinite(raw).all():
                        raise ValueError("Native OpenSees stress data must be finite (elements,8,6)")
                    self.native_stresses = raw[:, :, [0, 1, 2, 4, 5, 3]]
                    a = 1 / np.sqrt(3.)
                    self.gauss_natural = np.asarray([(r,s,t) for r in (-a,a) for s in (-a,a) for t in (-a,a)])
                    if "element_tag" in keys:
                        self.ids = np.asarray(data["element_tag"])

                x0 = float(np.asarray(data["x0"]).reshape(-1)[0])
                x1 = float(np.asarray(data["x1"]).reshape(-1)[0])
                if not np.isfinite(x0) or not np.isfinite(x1) or x1 <= x0:
                    raise ValueError(f"Invalid legacy FEM3D longitudinal domain: x0={x0}, x1={x1}")

            else:
                raise ValueError(
                    "Unsupported FEM3D NPZ schema. Expected either "
                    "fem3d_h8_displacement v1 or legacy I-Shape keys "
                    "{nodes,elements,displacement,x0,x1} "
                    "(the old amplitude field is optional). "
                    "Available keys: " + ", ".join(sorted(keys))
                )

        if coords.ndim != 2 or coords.shape[1] != 3 or disp.shape != coords.shape:
            raise ValueError("FEM3D coordinates/displacements must have shape (nodes, 3)")
        if conn.ndim != 2 or conn.shape[1] != 8 or not len(conn):
            raise ValueError("FEM3D connectivity must have shape (elements, 8)")
        if self.ids.shape != (len(conn),) or len(np.unique(self.ids)) != len(conn):
            raise ValueError("FEM3D element_ids must be unique, one per element")
        if conn.min() < 0 or conn.max() >= len(coords):
            raise ValueError("FEM3D connectivity index outside node array")
        if not np.isfinite(coords).all() or not np.isfinite(disp).all():
            raise ValueError("Non-finite FEM3D coordinates/displacements")

        if self.element_E is not None:
            for param in (self.element_E, self.element_G, self.element_nu):
                if param.shape != (len(conn),) or not np.isfinite(param).all():
                    raise ValueError("Element material arrays must contain one finite value per H8 element")
            if np.any(self.element_E <= 0) or np.any(self.element_G <= 0) or np.any(self.element_nu <= -1) or np.any(self.element_nu >= 0.5):
                raise ValueError("Invalid FEM element isotropic material parameters")
            if not np.allclose(self.element_E / (2 * (1 + self.element_nu)), self.element_G, rtol=1e-9):
                raise ValueError("FEM material E/G/nu metadata are inconsistent")
        self.coords, self.disp = coords[conn], disp[conn]
        if self.material_sampling_points is not None:
            p = self.material_sampling_points
            scale = max(1., float(np.abs(coords).max()))
            if (p.shape != (len(conn), 3) or not np.isfinite(p).all()
                    or np.any(p < self.coords.min(axis=1) - 1e-9*scale)
                    or np.any(p > self.coords.max(axis=1) + 1e-9*scale)):
                raise ValueError("Invalid saved H8 material sampling centroids")
        if self.native_stresses is not None and self.gauss_coordinates is None:
            gauss_shape = np.asarray([self.shape(q)[0] for q in self.gauss_natural])
            self.gauss_coordinates = np.einsum("gi,eij->egj", gauss_shape, self.coords, optimize=True)
        if self.native_stresses is not None:
            if self.native_stresses.shape != (len(conn), 8, 6) or not np.isfinite(self.native_stresses).all():
                raise ValueError("Native OpenSees stress data must be finite (elements,8,6)")
            if self.gauss_coordinates.shape != (len(conn), 8, 3) or not np.isfinite(self.gauss_coordinates).all():
                raise ValueError("Gauss point coordinates must be finite (elements,8,3)")
            a = 1 / np.sqrt(3.)
            expected_gauss = np.asarray([(r,s,t) for r in (-a,a) for s in (-a,a) for t in (-a,a)])
            if self.gauss_natural.shape != (8,3) or not np.allclose(self.gauss_natural, expected_gauss, atol=1e-12):
                raise ValueError("Gauss natural coordinate ordering differs from OpenSees Brick.cpp")
            # Validate all saved Gauss coordinates by vectorized H8 interpolation.
            # Avoid 8 Python shape-function calls per element (432k for 54k H8).
            gauss_shape = np.asarray([self.shape(q)[0] for q in expected_gauss])
            from_source = np.einsum("gi,eij->egj", gauss_shape, self.coords, optimize=True)
            scale = max(1., float(np.abs(coords).max()))
            if not np.allclose(self.gauss_coordinates, from_source, rtol=0., atol=1e-9*scale):
                raise ValueError("Saved Gauss physical coordinates do not match the native H8 geometry")
        self.low, self.high = self.coords.min(axis=1), self.coords.max(axis=1)
        self.centers = self.coords.mean(axis=1)
        self.tol = 1e-9 * max(1., float(np.ptp(coords, axis=0).max()))
        # Classify by the geometry of the H8 element, not the CUF basis family.
        # For an extruded, axis-aligned rectangular element, its exact physical
        # transverse footprint is the box (y_min, y_max, z_min, z_max).
        # Other H8 elements retain the previous conservative centroid path.
        self.rectangular_prisms = self._rectangular_prism_mask()
        self.transverse_boxes = np.column_stack((
            self.low[:, 1], self.high[:, 1],
            self.low[:, 2], self.high[:, 2],
        ))
        box_centers = (self.low + self.high) / 2
        self.tree = cKDTree(box_centers)
        self.radius = float(np.linalg.norm((self.high - self.low) / 2, axis=1).max())
        self.domain_cache = {}
        print(
            f"FEM3D: {len(conn)} H8 elements; schema={self.source_schema}; "
            f"native units={self.units}; no unit conversion"
        )
        print(
            "FEM3D transverse prism geometry: "
            f"{int(np.count_nonzero(self.rectangular_prisms))}/{len(conn)} "
            "H8 elements support exact polygon-overlap side selection"
        )

    def _rectangular_prism_mask(self):
        """Identify exact extruded, axis-aligned H8 cells by their 8 corners."""
        vertices = self.coords
        lower = self.low
        upper = self.high
        nondegenerate = np.all(upper > lower, axis=1)
        # Each corner must have one of the two global bounds in every axis.
        at_lower = np.isclose(vertices, lower[:, None, :], rtol=0., atol=self.tol)
        at_upper = np.isclose(vertices, upper[:, None, :], rtol=0., atol=self.tol)
        on_corners = np.all(at_lower | at_upper, axis=(1, 2))
        # Exactly one vertex at each of the 8 box corners, in any numbering.
        corner_id = (at_upper[:, :, 0].astype(int) * 4
                     + at_upper[:, :, 1].astype(int) * 2
                     + at_upper[:, :, 2].astype(int))
        unique_corners = np.sort(corner_id, axis=1)
        correct = np.all(unique_corners == np.arange(8)[None, :], axis=1)
        return nondegenerate & on_corners & correct

    @staticmethod
    def _positive_polygon_rectangle_overlap(vertices, bounds):
        """Strict positive-area intersection; touching at a point/edge is excluded.

        Clips the CSF polygon to a physical y-z rectangle. The clipping
        procedure handles concave CSF polygons; no FEM mesh partition is
        presumed to coincide with internal CUF transverse domains.
        """
        polygon = [(float(y), float(z)) for y, z in vertices]
        ymin, ymax, zmin, zmax = map(float, bounds)
        if len(polygon) < 3:
            return False
        # Fast rejection of separated transverse bounding boxes.
        a = np.asarray(polygon, dtype=float)
        if (float(a[:, 0].max()) <= ymin or float(a[:, 0].min()) >= ymax
                or float(a[:, 1].max()) <= zmin or float(a[:, 1].min()) >= zmax):
            return False
        # Four Sutherland-Hodgman clipping halfplanes.
        for axis, bound, sign in ((0, ymin, 1), (0, ymax, -1),
                                  (1, zmin, 1), (1, zmax, -1)):
            if not polygon:
                return False
            clipped = []
            previous = polygon[-1]
            prev_signed = sign * (previous[axis] - bound)
            for current in polygon:
                curr_signed = sign * (current[axis] - bound)
                curr_inside = curr_signed >= 0.0
                prev_inside = prev_signed >= 0.0
                if curr_inside != prev_inside:
                    fraction = prev_signed / (prev_signed - curr_signed)
                    clipped.append((
                        previous[0] + fraction * (current[0] - previous[0]),
                        previous[1] + fraction * (current[1] - previous[1]),
                    ))
                if curr_inside:
                    clipped.append(current)
                previous, prev_signed, prev_inside = current, curr_signed, curr_inside
            polygon = clipped
        if len(polygon) < 3:
            return False
        # Center before computing area to avoid catastrophic cancellation for
        # large coordinate offsets (the area itself is translation-invariant).
        p = np.asarray(polygon, dtype=float)
        p -= p[0].copy()
        signed_double_area = (np.dot(p[:, 0], np.roll(p[:, 1], -1))
                              - np.dot(p[:, 1], np.roll(p[:, 0], -1)))
        scale = max(1., abs(ymax-ymin), abs(zmax-zmin),
                    float(np.ptp(a[:,0])), float(np.ptp(a[:,1])))
        area_tol = 64. * np.finfo(float).eps * scale**2
        return 0.5 * abs(float(signed_double_area)) > area_tol

    @classmethod
    def shape(cls, q):
        t = 1.0 + cls.SIGNS * q
        n = t.prod(axis=1) / 8.0
        d = np.stack([
            cls.SIGNS[:, i] * t[:, (i + 1) % 3] * t[:, (i + 2) % 3] / 8.0
            for i in range(3)
        ], axis=1)
        return n, d

    def domain(self, element, csf_field):
        """Legacy side assignment for nonrectangular H8 geometries."""
        from matplotlib.path import Path as PolygonPath
        if element not in self.domain_cache:
            center = self.centers[element]
            section = csf_field.section(float(center[0]))
            matches = []
            for pi, polygon in enumerate(section.polygons, 1):
                vertices = [(v.x, v.y) for v in polygon.vertices]
                if PolygonPath(vertices).contains_point(center[1:]):
                    matches.append(pi)
            if len(matches) != 1:
                raise ValueError(
                    f"FEM element {self.ids[element]} has ambiguous CSF polygon "
                    f"membership with nonrectangular H8 geometry: {matches}"
                )
            self.domain_cache[element] = matches[0]
        return self.domain_cache[element]

    def intersects_polygon_side(self, element, polygon_index, section, csf_field, *, x=None):
        """Check genuine positive-area FEM/polygon overlap at the current x.

        For the user's straight-sided tapered T mesh, each cross section of an
        H8 cell is an axis-aligned rectangle. The footprint must be evaluated
        at the CURRENT longitudinal station, not at a reference centroid.
        """
        polygon = section.polygons[int(polygon_index) - 1]
        points = [(v.x, v.y) for v in polygon.vertices]
        if self.rectangular_prisms[element]:
            return self._positive_polygon_rectangle_overlap(points, self.transverse_boxes[element])
        if x is not None:
            vertices = self.coords[element]
            xa = float(self.low[element, 0])
            xb = float(self.high[element, 0])
            if xb <= xa:
                raise ValueError("Degenerate H8 longitudinal extent")
            f = (float(x)-xa)/(xb-xa)
            if f < -1e-8 or f > 1+1e-8:
                raise ValueError("FEM sampling point outside selected element")
            start=vertices[np.isclose(vertices[:, 0],xa,rtol=0.,atol=self.tol)]
            end=vertices[np.isclose(vertices[:, 0],xb,rtol=0.,atol=self.tol)]
            if len(start)==4 and len(end)==4:
                ys=(1-f)*np.sort(start[:,1]) + f*np.sort(end[:,1])
                zs=(1-f)*np.sort(start[:,2]) + f*np.sort(end[:,2])
                # Check both end faces are genuine y/z rectangles (not a warped
                # mesh), and that the taper is affine as generated by TSectionMesh.
                def rectangular(face):
                    y0,y1=np.min(face[:,1]),np.max(face[:,1])
                    z0,z1=np.min(face[:,2]),np.max(face[:,2])
                    return len({(round(float(y),10),round(float(z),10)) for _,y,z in face})==4 and all(
                        (abs(y-y0)<self.tol or abs(y-y1)<self.tol) and
                        (abs(z-z0)<self.tol or abs(z-z1)<self.tol) for _,y,z in face)
                if rectangular(start) and rectangular(end):
                    bounds=(float(ys.min()),float(ys.max()),float(zs.min()),float(zs.max()))
                    return self._positive_polygon_rectangle_overlap(points,bounds)
        # Retain conservative original behavior for unsupported warped cells.
        return self.domain(element,csf_field)==int(polygon_index)

    def evaluate(self, point):
        candidates = self.tree.query_ball_point(point, self.radius + self.tol)
        found = []
        for ei in sorted(candidates):
            if np.any(point < self.low[ei] - self.tol) or np.any(point > self.high[ei] + self.tol):
                continue
            q = np.zeros(3)
            for _ in range(25):
                n, d = self.shape(q)
                residual = n @ self.coords[ei] - point
                jac = self.coords[ei].T @ d
                if np.linalg.det(jac) <= 0:
                    raise ValueError(f"Invalid H8 Jacobian in element {self.ids[ei]}")
                if np.max(np.abs(residual)) <= self.tol:
                    break
                q -= np.linalg.solve(jac, residual)
            n, d = self.shape(q)
            if np.max(np.abs(q)) > 1 + 1e-7 or np.max(np.abs(n @ self.coords[ei] - point)) > self.tol:
                continue
            jac = self.coords[ei].T @ d
            grad = np.linalg.solve(jac.T, d.T).T
            du = self.disp[ei].T @ grad
            strain = np.array([du[0, 0], du[1, 1], du[2, 2],
                               du[1, 2] + du[2, 1], du[0, 2] + du[2, 0],
                               du[0, 1] + du[1, 0]])
            found.append((ei, n @ self.disp[ei], strain))
        if not found:
            raise ValueError(f"No FEM3D element contains point {tuple(point)}; check geometry and units")
        return found



class FEM3DH20(FEM3DH8):
    """Native 20-node serendipity bricks, with one-sided, unsmoothed recovery.

    Nodes 0..7 are ordered as in H8, followed by edge midpoints
    (0,1),(1,2),(2,3),(3,0),(4,5),(5,6),(6,7),(7,4),
    (0,4),(1,5),(2,6),(3,7).  Both shape and derivative use this convention.
    """
    EDGES = ((0,1),(1,2),(2,3),(3,0),(4,5),(5,6),
             (6,7),(7,4),(0,4),(1,5),(2,6),(3,7))

    def __init__(self, path):
        from scipy.spatial import cKDTree
        path = Path(path).expanduser().resolve()
        with np.load(path, allow_pickle=False) as data:
            keys = set(data.files)
            if {"nodes", "elements", "displacement"}.issubset(keys):
                coords = np.asarray(data["nodes"], dtype=float)
                conn = np.asarray(data["elements"])
                disp = np.asarray(data["displacement"], dtype=float)
                source = "H20 nodes/elements/displacement"
            elif {"coordinates", "connectivity", "displacements"}.issubset(keys):
                coords = np.asarray(data["coordinates"], dtype=float)
                conn = np.asarray(data["connectivity"])
                disp = np.asarray(data["displacements"], dtype=float)
                base = int(np.asarray(data["connectivity_index_base"]).item()) if "connectivity_index_base" in keys else 0
                if base not in (0,1):
                    raise ValueError("H20 connectivity_index_base must be 0 or 1")
                conn = conn - base
                source = "H20 coordinates/connectivity/displacements"
            else:
                raise ValueError("Unsupported H20 NPZ keys: " + ", ".join(sorted(keys)))
            if not np.issubdtype(conn.dtype, np.integer):
                raise ValueError("H20 connectivity must contain integers")
            if coords.ndim != 2 or coords.shape[1] != 3 or disp.shape != coords.shape:
                raise ValueError("H20 coordinates and displacements must be (nodes,3)")
            if conn.ndim != 2 or conn.shape[1] != 20 or len(conn) == 0:
                raise ValueError("H20 connectivity must have shape (elements,20)")
            if conn.min() < 0 or conn.max() >= len(coords):
                raise ValueError("H20 connectivity indices outside node array")
            if not np.isfinite(coords).all() or not np.isfinite(disp).all():
                raise ValueError("Nonfinite H20 mesh or displacement")
            self.ids = np.asarray(data["element_ids"]) if "element_ids" in keys else np.arange(len(conn))
            self.units = str(np.asarray(data["units"]).item()) if "units" in keys else "native"
            materials = ("element_E", "element_G", "element_nu")
            if any(k in keys for k in materials) and not all(k in keys for k in materials):
                raise ValueError("Incomplete H20 element material metadata")
            for k in materials:
                setattr(self,k,np.asarray(data[k],dtype=float) if k in keys else None)
            self.native_stresses = self.gauss_coordinates = self.gauss_natural = None
        self.source_schema = source
        if self.ids.shape != (len(conn),) or len(np.unique(self.ids)) != len(conn):
            raise ValueError("H20 element ids must be unique")
        if self.element_E is not None:
            for a in (self.element_E,self.element_G,self.element_nu):
                if a.shape != (len(conn),) or not np.isfinite(a).all():
                    raise ValueError("Invalid H20 element material metadata")
            if np.any(self.element_E <= 0) or np.any(self.element_G <= 0) or np.any(self.element_nu <= -1) or np.any(self.element_nu >= .5):
                raise ValueError("Invalid H20 E/G/nu values")
            if not np.allclose(self.element_G,self.element_E/(2*(1+self.element_nu)),rtol=1e-8):
                raise ValueError("H20 E/G/nu are inconsistent")
        self.coords,self.disp = coords[conn],disp[conn]
        self.low,self.high = self.coords.min(axis=1),self.coords.max(axis=1)
        self.centers = self.coords[:,:8].mean(axis=1)
        self.tol = 1e-9*max(1.,float(np.ptp(coords,axis=0).max()))
        self.rectangular_prisms = np.zeros(len(conn),dtype=bool)
        self.transverse_boxes = np.column_stack((self.low[:,1],self.high[:,1],self.low[:,2],self.high[:,2]))
        self.tree = cKDTree(self.centers)
        self.radius = float(np.linalg.norm(self.high-self.low,axis=1).max())
        self.domain_cache = {}
        # Validate the specified interpolation convention against actual midside positions.
        edges = np.asarray(self.EDGES)
        midpoints = .5*(self.coords[:,edges[:,0]]+self.coords[:,edges[:,1]])
        mismatch = np.linalg.norm(self.coords[:,8:]-midpoints,axis=2)
        scale = np.maximum(1.,np.linalg.norm(self.high-self.low,axis=1))
        bad = np.where(np.max(mismatch,axis=1) > 1e-6*scale)[0]
        if len(bad):
            raise ValueError(f"H20 midside ordering/geometry mismatch in element {int(bad[0])}; expected standard 8-corner/12-edge convention")
        for idx in range(min(len(conn), 50)):
            _,d=self.shape(np.zeros(3))
            jac=self.coords[idx].T@d
            if np.linalg.det(jac)<=0:
                raise ValueError(f"Invalid H20 Jacobian in element {int(self.ids[idx])}; check node ordering")
        print(f"FEM3D: {len(conn)} H20 elements; schema={source}; native units={self.units}; no unit conversion")

    @classmethod
    def shape(cls, q):
        r,s,t = map(float,q)
        qv=np.asarray((r,s,t))
        n=np.zeros(20)
        d=np.zeros((20,3))
        for i,(a,b,c) in enumerate(cls.SIGNS):
            factors=1+np.asarray((a,b,c))*qv
            linear=a*r+b*s+c*t-2
            n[i]=factors.prod()*linear/8
            for j,sign in enumerate((a,b,c)):
                others=np.prod(np.delete(factors,j))
                d[i,j]=sign*others*(linear+factors[j])/8
        for k,(i,j) in enumerate(cls.EDGES,8):
            va,vb=cls.SIGNS[i],cls.SIGNS[j]
            axis=int(np.flatnonzero(va!=vb)[0]); other=[ax for ax in range(3) if ax!=axis]
            a,b=other
            fa=1+va[a]*qv[a]; fb=1+va[b]*qv[b]
            n[k]=(1-qv[axis]**2)*fa*fb/4
            d[k,axis]=-qv[axis]*fa*fb/2
            d[k,a]=(1-qv[axis]**2)*va[a]*fb/4
            d[k,b]=(1-qv[axis]**2)*va[b]*fa/4
        return n,d

    def intersects_polygon_side(self, element, polygon_index, section, csf_field, *, x=None):
        # Same geometric CSF-side test as H8, but use eight H20 corner nodes,
        # not the twelve additional midside nodes, when extracting end faces.
        from matplotlib.path import Path as PolygonPath
        polygon=section.polygons[int(polygon_index)-1]
        verts=[(v.x,v.y) for v in polygon.vertices]
        if x is not None:
            corner=self.coords[element,:8]
            xa=float(np.min(corner[:,0])); xb=float(np.max(corner[:,0]))
            if xb>xa:
                f=(float(x)-xa)/(xb-xa)
                start=corner[np.isclose(corner[:,0],xa,rtol=0,atol=self.tol)]
                end=corner[np.isclose(corner[:,0],xb,rtol=0,atol=self.tol)]
                if len(start)==4 and len(end)==4:
                    # The tapered I-section has rectangular transverse H20 faces.
                    ya=(1-f)*float(start[:,1].min())+f*float(end[:,1].min())
                    yb=(1-f)*float(start[:,1].max())+f*float(end[:,1].max())
                    za=(1-f)*float(start[:,2].min())+f*float(end[:,2].min())
                    zb=(1-f)*float(start[:,2].max())+f*float(end[:,2].max())
                    if yb>ya and zb>za:
                        return self._positive_polygon_rectangle_overlap(verts,(ya,yb,za,zb))
        # Fallback: use material-side point at element center only if unambiguous.
        return self.domain(element,csf_field)==int(polygon_index)


def load_fem3d(path):
    """Dispatch on connectivity width while retaining the original H8 path."""
    with np.load(path,allow_pickle=False) as data:
        keys=set(data.files)
        key="elements" if "elements" in keys else "connectivity" if "connectivity" in keys else None
        if key is None:
            raise ValueError("FEM checkpoint has no elements/connectivity array")
        conn=np.asarray(data[key])
        if conn.ndim!=2:
            raise ValueError("FEM connectivity must be a 2D array")
        width=conn.shape[1]
    if width==8:
        return FEM3DH8(path)
    if width==20:
        return FEM3DH20(path)
    raise ValueError(f"Unsupported FEM element with {width} nodes; expected H8 or H20")


def check_material_consistency(fem, csf_yaml, output_dir, source):
    """Compare constitutive laws at the exported material sampling points.

    This checks the supplied CSF model, not the unknown CUF assembly material.
    Spatial variation inside an element is deliberately excluded from this test.
    """
    from csf.cuf.csf_bridge import CSFCUFModelBridge
    from matplotlib.path import Path as PolygonPath
    sampling_points = getattr(fem, "material_sampling_points", None)
    location = "exported H8 volume centroids" if sampling_points is not None else "arithmetic mean of element nodes (legacy convention)"
    if sampling_points is None:
        sampling_points = fem.coords.mean(axis=1)
    report = dict(stress_source=source, location=location, rtol=1e-8,
                  limitation="CSF input is not evidence of CUF assembly material")
    if fem.element_E is None:
        report.update(status="unavailable", reason="FEM element material metadata absent")
    else:
        bridge = CSFCUFModelBridge.from_yaml(csf_yaml)
        mismatch, unchecked = [], []
        sections = {}
        for i, (x, y, z) in enumerate(sampling_points):
            if x not in sections:
                section = bridge.field.section(float(x))
                sections[x] = [PolygonPath([(v.x, v.y) for v in p.vertices]) for p in section.polygons]
            domains = [j for j, polygon in enumerate(sections[x]) if polygon.contains_point((y, z))]
            if not domains:
                unchecked.append(int(fem.ids[i]))
                continue
            actual = isotropic_element_C(fem.element_E[i], fem.element_G[i], fem.element_nu[i])
            if any(not np.allclose(actual, bridge.constitutive_provider.matrix(
                    x=x, y=y, z=z, domain_id=j + 1), rtol=1e-8, atol=1e-8) for j in domains):
                mismatch.append(int(fem.ids[i]))
        report.update(status="mismatch" if mismatch else ("incomplete" if unchecked else "consistent"),
                      elements=len(fem.ids), mismatching_elements=len(mismatch),
                      mismatching_element_ids=mismatch, unchecked_element_ids=unchecked)
    target = Path(output_dir)
    target.mkdir(parents=True, exist_ok=True)
    (target / "fem_csf_material_consistency.json").write_text(json.dumps(report, indent=2))
    message = f"FEM/CSF material check: {report['status']}; FEM stress source={source}."
    if "mismatching_elements" in report:
        message += f" Mismatching elements: {report['mismatching_elements']}/{report['elements']}; unchecked: {len(report['unchecked_element_ids'])}."
    if source == "csf":
        message += " Explicit CSF reconstruction: these are not stresses from the FEM element material."
    if report['status'] != "consistent" or source == "csf":
        warnings.warn(message + " See fem_csf_material_consistency.json. CUF assembly material is unverified.", RuntimeWarning)
    else:
        print(message, flush=True)
    return report


def isotropic_element_C(E: float, G: float, nu: float) -> np.ndarray:
    """Isotropic 3D stiffness for CUF [xx, yy, zz, yz, xz, xy] tensor order."""
    lam = E * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
    C = np.zeros((6, 6), dtype=float)
    C[:3, :3] = lam
    C[0,0] += 2*G
    C[1,1] += 2*G
    C[2,2] += 2*G
    C[3,3] = C[4,4] = C[5,5] = G
    return C


def recover_fem_boundary(fem, geometry, csf_field, provider=None, *, stress_source="none"):
    rows = []
    previous_x = None
    section = None
    for station in geometry:
        point = np.array([station[k] for k in ("x", "y", "z")], dtype=float)
        if previous_x != float(point[0]):
            section = csf_field.section(float(point[0]))
            previous_x = float(point[0])
        recovered = fem.evaluate(point)
        accepted = 0
        for ei, displacement, strain in recovered:
            # Intersect the actual FEM footprint with the requested CSF side.
            # A FEM cell may cross an internal CUF-domain interface; evaluate
            # its original H8 field exactly at this point, without averaging.
            if not fem.intersects_polygon_side(
                ei, station["polygon_index"], section, csf_field, x=float(point[0])
            ):
                continue
            row = {k: v for k, v in station.items() if k not in ("displacement", "strain", "stress")}
            row.update(element_id=int(fem.ids[ei]), displacement=displacement, strain=strain)
            row["stress"] = np.full(6, np.nan)
            if stress_source == "csf":
                C = np.asarray(provider.matrix(x=point[0], y=point[1], z=point[2],
                                               domain_id=int(station["polygon_index"])), dtype=float)
                if C.shape != (6, 6) or not np.isfinite(C).all():
                    raise ValueError("Invalid CSF constitutive matrix for FEM3D stress recovery")
                row["stress"] = C @ strain
            elif stress_source == "element":
                C = isotropic_element_C(fem.element_E[ei], fem.element_G[ei], fem.element_nu[ei])
                row["stress"] = C @ strain
            row["stress_source"] = stress_source
            rows.append(row)
            accepted += 1
        if not accepted:
            raise ValueError(f"No FEM3D element on CSF polygon side {station['polygon_index']} at {tuple(point)}")
    return rows


def select_rows(rows, point_id):
    return sorted(
        (row for row in rows if row["point"] == point_id),
        key=lambda row: float(row["x_over_L"]),
    )


def point_coordinate_label(selected):
    first = selected[0]
    last = selected[-1]
    y0, z0 = float(first["y"]), float(first["z"])
    y1, z1 = float(last["y"]), float(last["z"])
    if np.allclose((y0, z0), (y1, z1), rtol=0.0, atol=1.0e-12):
        return f"y,z = ({y0:g}, {z0:g})"
    return f"y,z: ({y0:g}, {z0:g}) -> ({y1:g}, {z1:g})"


def curve_values(selected, kind: str, index: int):
    return np.asarray([row[kind][index] for row in selected], dtype=float)


FIGURE_CSV_DIRNAME = "figure_csv"
FIGURE_CSV_DESCRIPTION = "Numerical data corresponding to this figure."


def figure_csv_path(figure_path: Path) -> Path:
    """Return the dedicated CSV companion path for one PNG figure."""
    figure_path = Path(figure_path)
    return figure_path.parent / FIGURE_CSV_DIRNAME / f"{figure_path.stem}.csv"


def _is_finite_scalar(value) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def _append_panel_extrema(rows, *, value_key: str = "value"):
    """Append one minimum and maximum record for every panel represented in rows.

    Extrema are taken across all visible series in that panel, matching the user's
    interpretation of one plotted panel as one graph. The copied source row retains
    the series, coordinates, polygon/point identity and other location metadata.
    """
    result = []
    panel_order = []
    grouped = {}
    for row in rows:
        item = dict(row)
        item.setdefault("record_type", "sample")
        panel = item.get("panel_id", 1)
        if panel not in grouped:
            grouped[panel] = []
            panel_order.append(panel)
        grouped[panel].append(item)
    for panel in panel_order:
        panel_rows = grouped[panel]
        result.extend(panel_rows)
        finite = [row for row in panel_rows if _is_finite_scalar(row.get(value_key))]
        if not finite:
            continue
        minimum = min(finite, key=lambda row: float(row[value_key]))
        maximum = max(finite, key=lambda row: float(row[value_key]))
        for record_type, source in (("minimum", minimum), ("maximum", maximum)):
            summary = dict(source)
            summary["record_type"] = record_type
            result.append(summary)
    return result


def _write_figure_csv(figure_path: Path, columns, rows) -> Path:
    """Write a minimal, self-identifying numerical companion for one figure."""
    figure_path = Path(figure_path)
    target = figure_csv_path(figure_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    columns = list(columns)
    with target.open("w", newline="", encoding="utf-8") as handle:
        handle.write(f"# figure: {figure_path.name}\n")
        handle.write(f"# description: {FIGURE_CSV_DESCRIPTION}\n")
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in columns})
    print(f"[ok] {target}", flush=True)
    return target


def save_curve_figure_csv(point_ids, rows, curve, figure_path: Path,
                          fem_rows=None, fem_stress=False):
    """Write the numerical counterpart of one longitudinal boundary figure/page."""
    name, index, kind, _, _ = curve
    displayed_fem = fem_rows is not None and (kind != "stress" or fem_stress)
    records = []
    for panel_id, point_id in enumerate(point_ids, 1):
        panel_title = point_id.replace("_", " ")
        panel_rows = []
        for row in select_rows(rows, point_id):
            panel_rows.append({
                "record_type": "sample", "panel_id": panel_id, "panel_title": panel_title,
                "series": "CSF-CUF", "component": name, "kind": kind,
                "point": row["point"], "polygon_index": row["polygon_index"],
                "polygon_name": row["polygon_name"], "vertex_index": row["vertex_index"],
                "vertex_aliases": row["vertex_aliases"], "element_id": "", "stress_source": "",
                "x": row["x"], "x_over_L": row["x_over_L"], "y": row["y"], "z": row["z"],
                "value": row[kind][index],
            })
        if displayed_fem:
            reference = select_rows(fem_rows, point_id)
            if reference:
                label = ("FEM3D (" + str(reference[0].get("stress_source", "recovered")) + " material)"
                         if kind == "stress" else "FEM3D (native displacement/strain)")
                for row in reference:
                    panel_rows.append({
                        "record_type": "sample", "panel_id": panel_id, "panel_title": panel_title,
                        "series": label, "component": name, "kind": kind,
                        "point": row["point"], "polygon_index": row["polygon_index"],
                        "polygon_name": row["polygon_name"], "vertex_index": row["vertex_index"],
                        "vertex_aliases": row["vertex_aliases"], "element_id": row.get("element_id", ""),
                        "stress_source": row.get("stress_source", ""),
                        "x": row["x"], "x_over_L": row["x_over_L"], "y": row["y"], "z": row["z"],
                        "value": row[kind][index],
                    })
        records.extend(_append_panel_extrema(panel_rows))
    columns = (
        "record_type", "panel_id", "panel_title", "series", "component", "kind", "point",
        "polygon_index", "polygon_name", "vertex_index", "vertex_aliases", "element_id",
        "stress_source", "x", "x_over_L", "y", "z", "value",
    )
    return _write_figure_csv(figure_path, columns, records)


def save_curve_plot(
    point_ids, rows, curve, output_dir: Path, dpi: int, fem_rows=None, fem_stress=False,
    *, filename_suffix: str = "", location_title: str = "CSF polygon vertices",
    render: bool = True, figure_csv: bool = True,
):
    name, index, kind, ylabel, title = curve
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{name}_along_boundary{filename_suffix}.png"
    if figure_csv:
        save_curve_figure_csv(point_ids, rows, curve, path, fem_rows, fem_stress)
    if not render:
        return path

    nrows = math.ceil(len(point_ids) / 2)
    fig, axes = plt.subplots(
        nrows,
        2,
        figsize=(13.4, 3.4 * nrows),
        sharex=True,
        constrained_layout=True,
    )
    axes = np.atleast_1d(axes).ravel()

    for unused in axes[len(point_ids):]:
        unused.set_visible(False)

    for ax, point_id in zip(axes, point_ids):
        selected = select_rows(rows, point_id)
        x = np.asarray([row["x_over_L"] for row in selected], dtype=float)
        values = curve_values(selected, kind, index)
        ax.plot(x, values, linewidth=1.1, label="CSF-CUF")
        if fem_rows is not None and (kind != "stress" or fem_stress):
            reference = select_rows(fem_rows, point_id)
            label = ("FEM3D (" + str(reference[0].get("stress_source", "recovered")) + " material)"
                     if kind == "stress" else "FEM3D (native displacement/strain)")
            ax.scatter([r["x_over_L"] for r in reference],
                       curve_values(reference, kind, index), s=7, color="tab:orange",
                       alpha=0.65, label=label, zorder=3)
        ax.axhline(0.0, linewidth=0.7)
        ax.grid(True, linestyle="--", linewidth=0.5, alpha=0.6)
        ax.set_xlim(-0.025, 1.025)
        ax.set_xticks([0.0, 0.25, 0.50, 0.75, 1.0])
        ax.set_title(
            f"Polygon ID {int(selected[0]['polygon_index']) - 1}"
            f" - vertex {selected[0]['vertex_index']}"
        )
        ax.text(
            0.03,
            0.04,
            point_coordinate_label(selected),
            transform=ax.transAxes,
            fontsize=8.5,
        )
        ax.legend(loc="best", fontsize=8)

    fig.suptitle(f"{title} along {location_title}", fontsize=15)
    fig.supxlabel("s = (x - x0) / L")
    fig.supylabel(ylabel)
    fig.savefig(path, dpi=dpi, bbox_inches="tight", pad_inches=0.10)
    plt.close(fig)
    return path


def save_npz(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        path,
        **({"element_id": np.asarray([r["element_id"] for r in rows]),
            "stress_source": np.array(rows[0].get("stress_source", "not recovered"))}
           if rows and "element_id" in rows[0] else {}),
        coordinate_system=np.array("CUF"),
        point=np.asarray([row["point"] for row in rows]),
        polygon_index=np.asarray([row["polygon_index"] for row in rows]),
        vertex_index=np.asarray([row["vertex_index"] for row in rows]),
        polygon_name=np.asarray([row["polygon_name"] for row in rows]),
        vertex_aliases=np.asarray([row["vertex_aliases"] for row in rows]),
        x=np.asarray([row["x"] for row in rows], dtype=float),
        x_over_L=np.asarray([row["x_over_L"] for row in rows], dtype=float),
        y=np.asarray([row["y"] for row in rows], dtype=float),
        z=np.asarray([row["z"] for row in rows], dtype=float),
        displacement=np.asarray([row["displacement"] for row in rows], dtype=float),
        strain=np.asarray([row["strain"] for row in rows], dtype=float),
        stress=np.asarray([row["stress"] for row in rows], dtype=float),
    )
    return path


def save_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    header = [
        "point", "polygon_index", "vertex_index", "polygon_name", "vertex_aliases",
        "x", "x_over_L", "y", "z",
        "ux", "uy", "uz",
        "epsilon_xx", "epsilon_yy", "epsilon_zz", "gamma_yz", "gamma_xz", "gamma_xy",
        "sigma_xx", "sigma_yy", "sigma_zz", "tau_yz", "tau_xz", "tau_xy",
    ]
    with path.open("w", newline="") as handle:
        writer = csv.writer(handle)
        fem = bool(rows and "element_id" in rows[0])
        writer.writerow(header + (["element_id", "stress_source"] if fem else []))
        for row in rows:
            writer.writerow(
                [
                    row["point"], row["polygon_index"], row["vertex_index"],
                    row["polygon_name"], row["vertex_aliases"],
                    row["x"], row["x_over_L"], row["y"], row["z"],
                    *row["displacement"], *row["strain"], *row["stress"],
                ] + ([row["element_id"], row.get("stress_source", "not recovered")] if fem else [])
            )
    return path


def select_gauss_plot_samples(fem, csf_field, points: int, vertices: str,
                              *, polygon_ids=None):
    """Choose only the native FEM Gauss points required for plotted vertex traces.

    For each requested longitudinal station, select its nearest available FEM
    Gauss x-plane, then one nearest *interior* Gauss point per CSF polygon vertex.
    Selection stays within the SAME CSF polygon side; there is no stress averaging,
    projection, extrapolation, or FEM stress reconstruction. Selected Gauss
    coordinates (not the nominal vertex coordinates) remain the evaluation
    coordinates and are saved with their transverse distance from each vertex.

    The actual number of stations can be lower than --points when the FEM mesh
    contains fewer distinct Gauss x-planes. Every selected point is native.
    """
    from matplotlib.path import Path as PolygonPath

    if fem.gauss_coordinates is None or fem.native_stresses is None:
        raise ValueError("Plot-mode Gauss sampling requires native FEM Gauss stresses and coordinates")
    first = csf_field.section(float(csf_field.s0.z))
    if vertices == "unique":
        selectors, _ = unique_vertices(first, polygon_ids)
    else:
        selectors = [(pi, vi) for pi, poly in enumerate(first.polygons)
                     if polygon_ids is None or pi in polygon_ids
                     for vi in range(len(poly.vertices))]
    if not selectors:
        raise ValueError("No plotted CSF polygon vertices selected")
    point_ids = tuple(f"polygon_{pi+1}_vertex_{vi}" for pi, vi in selectors)
    # Moving H8 physical coordinates may differ at the last few floating-point
    # bits for mathematically identical Gauss x-planes. Bin using a dimensional
    # tolerance; keep the *original* Gauss coordinates when evaluating stresses.
    xyz = fem.gauss_coordinates.reshape(-1, 3)
    start, end = float(csf_field.s0.z), float(csf_field.s1.z)
    length = end - start
    if length <= 0.0:
        raise ValueError("Invalid longitudinal CSF domain")
    resolution = 1e-10 * max(1.0, abs(start), abs(end), length)
    plane_keys = np.rint((xyz[:, 0] - start) / resolution).astype(np.int64)
    ordered = np.argsort(plane_keys, kind="stable")
    unique_keys, first_indices, counts = np.unique(
        plane_keys[ordered], return_index=True, return_counts=True
    )
    x_planes = np.asarray([xyz[ordered[offset], 0] for offset in first_indices])
    targets = np.linspace(start, end, points)
    insert = np.searchsorted(x_planes, targets)
    hi = np.clip(insert, 0, len(x_planes)-1)
    lo = np.clip(insert-1, 0, len(x_planes)-1)
    nearest = np.where(np.abs(x_planes[hi]-targets) < np.abs(x_planes[lo]-targets), hi, lo)
    chosen_plane_indices = np.unique(nearest)
    selections = []
    max_offset = 0.0
    for plane_idx in chosen_plane_indices:
        x = float(x_planes[plane_idx])
        section = csf_field.section(x)
        if len(section.polygons) != len(first.polygons):
            raise ValueError("CSF polygon count changed along the beam")
        begin = first_indices[plane_idx]
        indices = ordered[begin:begin + counts[plane_idx]]
        transverse = xyz[indices, 1:]
        # Vectorized membership over all available H8 Gauss points in this plane.
        for pi, poly in enumerate(section.polygons):
            relevant = [(pid, vi) for pid, (pidx, vi) in zip(point_ids, selectors)
                        if pidx == pi]
            if not relevant:
                continue
            corners = np.asarray([(v.x, v.y) for v in poly.vertices], dtype=float)
            scale = max(1.0, float(np.max(np.abs(corners))))
            inside = PolygonPath(corners).contains_points(transverse, radius=-1e-10*scale)
            local = np.flatnonzero(inside)
            if not len(local):
                raise ValueError(
                    f"No native FEM Gauss point inside CSF polygon {pi+1} at x={x:g}; "
                    "align/refine the FEM mesh or use boundary reconstruction"
                )
            candidates = transverse[local]
            for point_id, vi in relevant:
                target = corners[vi]
                distances2 = np.sum((candidates - target)**2, axis=1)
                winner = int(indices[local[int(np.argmin(distances2))]])
                ei, gi = divmod(winner, 8)
                dist = float(np.sqrt(np.min(distances2)))
                max_offset = max(max_offset, dist)
                selections.append({
                    "element_array_index": int(ei), "gauss_array_index": int(gi),
                    "point": point_id, "vertex_index": int(vi),
                    "polygon_index": pi+1,
                    "polygon_name": str(first.polygons[pi].name),
                    "target_y": float(target[0]), "target_z": float(target[1]),
                    "transverse_offset": dist,
                })
    expected = len(chosen_plane_indices) * len(point_ids)
    if len(selections) != expected:
        raise RuntimeError(f"Gauss plot selection produced {len(selections)} points; expected {expected}")
    print(f"[gauss] plot-only sampling: {len(chosen_plane_indices)} Gauss x-planes "
          f"x {len(point_ids)} polygon-side vertex traces = {len(selections)} CUF evaluations "
          f"(out of {len(xyz)} available native Gauss points); "
          f"max transverse vertex offset={max_offset:g}", flush=True)
    return point_ids, selections


def recover_gauss_native_comparison(fem, cuf_checkpoint: Path, csf_yaml: Path, *,
                                    points: int = 201, vertices: str = "all",
                                    sampling: str = "plot", polygon_ids=None):
    """Compare OpenSees native and CUF stresses at identical Gauss coordinates.

    Plot mode selects one near-vertex, same-domain Gauss point for each trace
    and FEM Gauss x-station. Neither native FEM stresses nor CUF stresses are
    extrapolated to the actual CSF vertex. The physical offset is recorded.
    """
    from matplotlib.path import Path as PolygonPath
    from csf.io.csf_reader import CSFReader
    from csf.io.csf_issues import CSFIssues
    from csf.cuf.csf_bridge import CSFCUFModelBridge
    from csf.cuf.solver.compiled_field import CompiledDisplacementField

    if fem.native_stresses is None:
        raise ValueError("FEM NPZ does not contain native Gauss stresses. Rerun the updated stdBrick FEM exporter.")
    compiled = CompiledDisplacementField.load(cuf_checkpoint)
    read = CSFReader().read_file(str(csf_yaml))
    if not read.ok or read.field is None:
        raise ValueError(CSFIssues.format_report(read.issues))
    csf_field = read.field
    provider = CSFCUFModelBridge.from_yaml(csf_yaml).constitutive_provider
    x0, x1 = float(csf_field.s0.z), float(csf_field.s1.z)
    tol = 1e-9 * max(1.0, abs(x0), abs(x1))
    if not np.allclose([compiled.x_start, compiled.x_end], [x0,x1], rtol=0., atol=tol):
        raise ValueError("CUF checkpoint and CSF longitudinal extents differ")
    # Plot mode does not visit unplotted integration points. Full mode retains
    # the previous exhaustive validation/recovery for explicit research audits.
    if sampling == "plot":
        point_ids, selections = select_gauss_plot_samples(
            fem, csf_field, points, vertices, polygon_ids=polygon_ids
        )
        lookup_x = sorted(set(float(fem.gauss_coordinates[item["element_array_index"],
                                                       item["gauss_array_index"], 0])
                              for item in selections))
        # Numerical differences among nominally identical x-planes are possible;
        # each coordinate is validated once before the CUF comparison.
        lookups = validate_checkpoint_domain_lookups(compiled, csf_field, lookup_x)
    elif sampling == "all":
        point_ids = None
        selections = ({"element_array_index": ei, "gauss_array_index": gi}
                      for ei in range(len(fem.ids)) for gi in range(8))
        xs = np.unique(fem.gauss_coordinates[:,:,0])
        lookups = validate_checkpoint_domain_lookups(compiled, csf_field, xs)
    else:
        raise ValueError(f"Unknown Gauss sampling mode: {sampling!r}")
    rows = []
    for selection in selections:
            ei = selection["element_array_index"]
            gi = selection["gauss_array_index"]
            x, y, z = map(float, fem.gauss_coordinates[ei,gi])
            section = csf_field.section(x) if sampling == "all" else None
            if sampling == "plot":
                pi = selection["polygon_index"]
            else:
                owners = []
                for pi_candidate, polygon in enumerate(section.polygons, 1):
                    polygon_xy = np.asarray([(v.x,v.y) for v in polygon.vertices], dtype=float)
                    scale = max(1., float(np.abs(polygon_xy).max()))
                    if PolygonPath(polygon_xy).contains_point((y,z), radius=-1e-10*scale):
                        owners.append(pi_candidate)
                if len(owners) != 1:
                    raise ValueError(
                        f"Gauss point FEM element {fem.ids[ei]}, point {gi+1} at {(x,y,z)} "
                        f"has {len(owners)} CSF material-side owners {owners}; refine/align the FEM mesh"
                    )
                pi = owners[0]
                if polygon_ids is not None and pi - 1 not in polygon_ids:
                    continue
            lookup = lookups[x]
            if lookup is None:
                strain = np.asarray(compiled.strain(x,y,z), dtype=float)
            else:
                strain = np.asarray(compiled.strain(x,y,z,domain_index=lookup[pi]), dtype=float)
            C = np.asarray(provider.matrix(x=x,domain_id=pi,y=y,z=z),dtype=float)
            if strain.shape != (6,) or C.shape != (6,6):
                raise ValueError("Invalid CUF strain or constitutive matrix at native Gauss point")
            sigma_cuf = C @ strain
            sigma_fem = fem.native_stresses[ei,gi]
            if not np.isfinite(sigma_cuf).all():
                raise ValueError("Non-finite CUF stress at Gauss point")
            rows.append({"element_id":int(fem.ids[ei]), "gauss_index":gi+1,
                         "polygon_index":pi,
                         "polygon_name":(selection["polygon_name"] if sampling == "plot"
                                         else section.polygons[pi-1].name),
                         "x":x, "y":y, "z":z, "x_over_L":(x-x0)/(x1-x0),
                         "stress_fem":sigma_fem, "stress_cuf":sigma_cuf,
                         "stress_difference":sigma_fem-sigma_cuf,
                         "strain_cuf":strain,
                         **({key:selection[key] for key in (
                             "point", "vertex_index", "target_y", "target_z", "transverse_offset")}
                            if sampling == "plot" else {})})
    return rows


def _save_gauss_figure_csv(figure_path: Path, rows, comp_idx: int, comp: str, panels):
    """Write the exact visible Gauss comparison samples for one figure/page."""
    records = []
    plot_mode = bool(rows and "point" in rows[0])
    for panel_id, (panel_title, chosen) in enumerate(panels, 1):
        panel_rows = []
        for row in chosen:
            common = {
                "record_type": "sample", "panel_id": panel_id, "panel_title": panel_title,
                "component": comp, "polygon_index": row["polygon_index"],
                "polygon_name": row["polygon_name"], "element_id": row["element_id"],
                "gauss_index": row["gauss_index"], "point": row.get("point", ""),
                "vertex_index": row.get("vertex_index", ""), "target_y": row.get("target_y", ""),
                "target_z": row.get("target_z", ""),
                "transverse_offset": row.get("transverse_offset", ""),
                "x": row["x"], "x_over_L": row["x_over_L"], "y": row["y"], "z": row["z"],
            }
            fem = dict(common)
            fem.update(series="OpenSees native Gauss", value=row["stress_fem"][comp_idx])
            cuf = dict(common)
            cuf.update(series=("CUF at same Gauss points" if plot_mode
                               else "CUF at FEM Gauss points"),
                       value=row["stress_cuf"][comp_idx])
            panel_rows.extend((fem, cuf))
        records.extend(_append_panel_extrema(panel_rows))
    columns = (
        "record_type", "panel_id", "panel_title", "series", "component", "point",
        "polygon_index", "polygon_name", "element_id", "gauss_index", "vertex_index",
        "target_y", "target_z", "transverse_offset", "x", "x_over_L", "y", "z", "value",
    )
    return _write_figure_csv(figure_path, columns, records)


def save_gauss_comparison(output_dir: Path, rows, dpi: int, *, no_plots: bool,
                          max_vertices_per_plot: int = 8, figure_csv: bool = True):
    """Save exact native Gauss values and per-figure numerical companions."""
    output_dir.mkdir(parents=True, exist_ok=True)
    keys = ("element_id", "gauss_index", "polygon_index", "polygon_name",
            "x", "y", "z", "x_over_L")
    if rows and "point" in rows[0]:
        keys = (*keys, "point", "vertex_index", "target_y", "target_z",
                "transverse_offset")
    records = {key: np.asarray([r[key] for r in rows]) for key in keys}
    for col in ("stress_fem", "stress_cuf", "stress_difference", "strain_cuf"):
        records[col] = np.asarray([r[col] for r in rows], dtype=float)
    records["stress_components"] = np.asarray(
        ["sigma_xx", "sigma_yy", "sigma_zz", "tau_yz", "tau_xz", "tau_xy"])
    records["stress_fem_source"] = np.asarray("OpenSees native stdBrick Gauss stresses")
    records["stress_cuf_source"] = np.asarray("CUF strain times CSF constitutive matrix at the same point")
    path = output_dir / "sampled_gauss_native_comparison.npz"
    np.savez_compressed(path, **records)
    print(f"[ok] {path} ({len(rows)} native Gauss points)", flush=True)
    csv_path = output_dir / "sampled_gauss_native_comparison.csv"
    with csv_path.open("w", newline="") as out:
        writer = csv.writer(out)
        comps = list(records["stress_components"])
        writer.writerow(list(keys) + [f"fem_{c}" for c in comps]
                        + [f"cuf_{c}" for c in comps] + [f"fem_minus_cuf_{c}" for c in comps])
        for row in rows:
            writer.writerow([row[k] for k in keys] + list(row["stress_fem"])
                            + list(row["stress_cuf"]) + list(row["stress_difference"]))
    print(f"[ok] {csv_path}", flush=True)

    if rows and "point" in rows[0]:
        trace_ids = list(dict.fromkeys(row["point"] for row in rows))
        for comp_idx, comp in enumerate(records["stress_components"]):
            for page_start in range(0, len(trace_ids), max_vertices_per_plot):
                page_ids = trace_ids[page_start:page_start + max_vertices_per_plot]
                filename = (f"{comp}_along_gauss_part{1 + page_start // max_vertices_per_plot:02d}.png"
                            if len(trace_ids) > max_vertices_per_plot else f"{comp}_along_gauss.png")
                figure_path = output_dir / filename
                panels = []
                for point_id in page_ids:
                    selected = sorted((r for r in rows if r["point"] == point_id),
                                      key=lambda r: r["x_over_L"])
                    panels.append((point_id.replace("_", " "), selected))
                if figure_csv:
                    _save_gauss_figure_csv(figure_path, rows, comp_idx, str(comp), panels)
                if no_plots:
                    continue
                nrows = math.ceil(len(page_ids) / 2)
                fig, axes = plt.subplots(nrows, 2, figsize=(13.4, 3.4 * nrows),
                                         constrained_layout=True, sharex=True)
                axes = np.atleast_1d(axes).ravel()
                for ax in axes[len(page_ids):]:
                    ax.set_visible(False)
                for ax, point_id in zip(axes, page_ids):
                    selected = sorted((r for r in rows if r["point"] == point_id),
                                      key=lambda r: r["x_over_L"])
                    t = [r["x_over_L"] for r in selected]
                    ax.scatter(t, [r["stress_fem"][comp_idx] for r in selected], s=9,
                               label="OpenSees native Gauss", alpha=.8)
                    ax.scatter(t, [r["stress_cuf"][comp_idx] for r in selected], s=9,
                               label="CUF at same Gauss points", alpha=.8)
                    max_dist = max(r["transverse_offset"] for r in selected)
                    ax.set_title(f"{point_id.replace('_', ' ')} (offset <= {max_dist:.3g})")
                    ax.grid(True, alpha=.25)
                    ax.legend(fontsize=7)
                fig.suptitle(f"{comp}: nearest native Gauss points to CSF plotted vertices")
                fig.supxlabel("s=(x-x0)/L (actual FEM Gauss stations)")
                fig.supylabel(comp)
                fig.savefig(figure_path, dpi=dpi)
                plt.close(fig)
        return

    polygon_ids = sorted(set(row["polygon_index"] for row in rows))
    for comp_idx, comp in enumerate(records["stress_components"]):
        figure_path = output_dir / f"{comp}_along_gauss.png"
        panels = []
        for pi in polygon_ids:
            chosen = [r for r in rows if r["polygon_index"] == pi]
            panels.append((f"polygon {pi}: {chosen[0]['polygon_name']}", chosen))
        if figure_csv:
            _save_gauss_figure_csv(figure_path, rows, comp_idx, str(comp), panels)
        if no_plots:
            continue
        ncols = 2
        nrows = math.ceil(len(polygon_ids) / ncols)
        fig, axes = plt.subplots(nrows, ncols, figsize=(13, 3.6 * nrows),
                                 constrained_layout=True, sharex=True)
        axes = np.atleast_1d(axes).ravel()
        for ax in axes[len(polygon_ids):]:
            ax.set_visible(False)
        for ax, pi in zip(axes, polygon_ids):
            chosen = [r for r in rows if r["polygon_index"] == pi]
            x = [r["x_over_L"] for r in chosen]
            fem_values = [r["stress_fem"][comp_idx] for r in chosen]
            cuf_values = [r["stress_cuf"][comp_idx] for r in chosen]
            ax.scatter(x, cuf_values, s=5, alpha=.4, label="CUF at FEM Gauss points")
            ax.scatter(x, fem_values, s=5, alpha=.4, label="OpenSees native Gauss stresses")
            ax.set_title(f"polygon {pi}: {chosen[0]['polygon_name']}")
            ax.grid(True, alpha=.25)
            ax.legend(fontsize=7)
        fig.suptitle(f"{comp}: exact Gauss point comparison (no averaging)")
        fig.supxlabel("s = (x - x0)/L")
        fig.supylabel(comp)
        fig.savefig(figure_path, dpi=dpi)
        plt.close(fig)


def _clip_polygon_to_rectangle(vertices, bounds):
    """Clip a polygon against an axis-aligned rectangle in the Y-Z plane.

    Parameters
    ----------
    vertices : array-like, shape (n, 2)
        Polygon vertices as (y, z) pairs.
    bounds : tuple(float, float, float, float)
        Rectangle bounds (ymin, ymax, zmin, zmax).

    Returns
    -------
    np.ndarray, shape (m, 2)
        Vertices of the clipped polygon. Empty if the intersection has no area.
    """
    polygon = [(float(y), float(z)) for y, z in np.asarray(vertices, dtype=float)]
    ymin, ymax, zmin, zmax = map(float, bounds)
    if len(polygon) < 3:
        return np.empty((0, 2), dtype=float)
    a = np.asarray(polygon, dtype=float)
    if (float(a[:, 0].max()) <= ymin or float(a[:, 0].min()) >= ymax
            or float(a[:, 1].max()) <= zmin or float(a[:, 1].min()) >= zmax):
        return np.empty((0, 2), dtype=float)
    for axis, bound, sign in ((0, ymin, 1), (0, ymax, -1),
                              (1, zmin, 1), (1, zmax, -1)):
        if not polygon:
            return np.empty((0, 2), dtype=float)
        clipped = []
        previous = polygon[-1]
        prev_signed = sign * (previous[axis] - bound)
        for current in polygon:
            curr_signed = sign * (current[axis] - bound)
            curr_inside = curr_signed >= 0.0
            prev_inside = prev_signed >= 0.0
            if curr_inside != prev_inside:
                fraction = prev_signed / (prev_signed - curr_signed)
                clipped.append((
                    previous[0] + fraction * (current[0] - previous[0]),
                    previous[1] + fraction * (current[1] - previous[1]),
                ))
            if curr_inside:
                clipped.append(current)
            previous, prev_signed = current, curr_signed
        polygon = clipped
    if len(polygon) < 3:
        return np.empty((0, 2), dtype=float)
    p = np.asarray(polygon, dtype=float)
    scale = max(1., abs(ymax - ymin), abs(zmax - zmin), float(np.ptp(a[:, 0])), float(np.ptp(a[:, 1])))
    # Remove duplicate consecutive points introduced by clipping on aligned edges.
    keep = [0]
    tol = 64.0 * np.finfo(float).eps * scale
    for i in range(1, len(p)):
        if np.linalg.norm(p[i] - p[keep[-1]]) > tol:
            keep.append(i)
    p = p[keep]
    if len(p) >= 2 and np.linalg.norm(p[0] - p[-1]) <= tol:
        p = p[:-1]
    if len(p) < 3:
        return np.empty((0, 2), dtype=float)
    area2 = float(np.dot(p[:, 0], np.roll(p[:, 1], -1)) - np.dot(p[:, 1], np.roll(p[:, 0], -1)))
    area_tol = 64.0 * np.finfo(float).eps * scale**2
    if 0.5 * abs(area2) <= area_tol:
        return np.empty((0, 2), dtype=float)
    return p


def _polygon_area_centroid(vertices):
    """Return positive area and centroid of a nondegenerate planar polygon."""
    p = np.asarray(vertices, dtype=float)
    if p.ndim != 2 or p.shape[0] < 3 or p.shape[1] != 2:
        raise ValueError("Expected polygon vertices with shape (n, 2)")
    x = p[:, 0]
    y = p[:, 1]
    cross = x * np.roll(y, -1) - np.roll(x, -1) * y
    area2 = float(np.sum(cross))
    area = 0.5 * abs(area2)
    if area <= 0.0:
        raise ValueError("Degenerate polygon has zero area")
    centroid = np.array([
        np.sum((x + np.roll(x, -1)) * cross),
        np.sum((y + np.roll(y, -1)) * cross),
    ], dtype=float) / (3.0 * area2)
    return area, centroid


def _evaluate_cuf_state(field, provider, domain_lookup, domain_id: int, x: float, y: float, z: float):
    u = np.asarray(field(x, y, z), dtype=float)
    if domain_lookup is None:
        eps = np.asarray(field.strain(x, y, z), dtype=float)
    else:
        eps = np.asarray(field.strain(x, y, z, domain_index=domain_lookup[domain_id]), dtype=float)
    C = np.asarray(provider.matrix(x=x, domain_id=domain_id, y=y, z=z), dtype=float)
    if u.shape != (3,) or eps.shape != (6,) or C.shape != (6, 6):
        raise RuntimeError(f"Unexpected CUF field/material shape at x,y,z=({x:g},{y:g},{z:g})")
    sigma = C @ eps
    if not (np.isfinite(u).all() and np.isfinite(eps).all() and np.isfinite(sigma).all()):
        raise ValueError(f"Non-finite CUF value in polygon {domain_id} at ({x:g},{y:g},{z:g})")
    return u, eps, sigma


def _sample_polygon_cells(field, provider, domain_lookup, domain_id: int, x: float,
                          vertices, target_step: float, void_vertices=()):
    """Directly sample one CUF value per local polygon cell.

    The local grid is built from the polygon bounding box using an approximately
    uniform target step. Every cell whose intersection with the polygon has
    positive area is represented, and the CUF state is evaluated at the
    centroid of that clipped cell. No interpolation is used.
    """
    # Work with the existing polygon-rectangle clipping, without shapely.
    # The positive-area material cell is the exterior intersection minus
    # the zero-weight cavity intersections. No CUF evaluations occur in voids.
    from matplotlib.path import Path as PolygonPath
    exterior_path = PolygonPath(np.asarray(vertices, dtype=float))
    cavity_paths = [PolygonPath(np.asarray(v, dtype=float)) for v in void_vertices]
    local_voids = [np.asarray(v, dtype=float) for v in void_vertices]
    vertices = np.asarray(vertices, dtype=float)
    y_min, z_min = np.min(vertices, axis=0)
    y_max, z_max = np.max(vertices, axis=0)
    y_span = float(y_max - y_min)
    z_span = float(z_max - z_min)
    if y_span <= 0.0 or z_span <= 0.0:
        raise ValueError(f"Degenerate polygon {domain_id} bounding box")
    step = max(float(target_step), 64.0 * np.finfo(float).eps * max(1.0, y_span, z_span))
    ny = max(1, int(math.ceil(y_span / step)))
    nz = max(1, int(math.ceil(z_span / step)))
    y_edges = np.linspace(y_min, y_max, ny + 1)
    z_edges = np.linspace(z_min, z_max, nz + 1)
    mask = np.zeros((nz, ny), dtype=bool)
    sample_y = np.full((nz, ny), np.nan, dtype=float)
    sample_z = np.full((nz, ny), np.nan, dtype=float)
    displacement = np.full((nz, ny, 3), np.nan, dtype=float)
    strain = np.full((nz, ny, 6), np.nan, dtype=float)
    stress = np.full((nz, ny, 6), np.nan, dtype=float)
    for iz in range(nz):
        for iy in range(ny):
            rect = (y_edges[iy], y_edges[iy + 1], z_edges[iz], z_edges[iz + 1])
            clipped = _clip_polygon_to_rectangle(vertices, rect)
            if len(clipped) < 3:
                continue
            exterior_area, exterior_center = _polygon_area_centroid(clipped)
            # A clipped cavity must be subtracted only where it overlaps
            # the exterior. In CSF, cavities are nested inside the exterior.
            hole_area = 0.0
            hole_moment = np.zeros(2, dtype=float)
            for hole in local_voids:
                clipped_hole = _clip_polygon_to_rectangle(hole, rect)
                if len(clipped_hole) >= 3:
                    area, center = _polygon_area_centroid(clipped_hole)
                    hole_area += area
                    hole_moment += area * center
            physical_area = exterior_area - hole_area
            area_tol = 1.0e-12 * max(1.0, exterior_area)
            if physical_area <= area_tol:
                continue
            candidate = (exterior_area * exterior_center - hole_moment) / physical_area
            def is_material(point):
                return (exterior_path.contains_point(point) and
                        not any(path.contains_point(point) for path in cavity_paths))
            if not is_material(candidate):
                # The centroid of a disconnected or ring-like cell can lie
                # within a hole. Pick an actual material point instead.
                ya, yb, za, zb = rect
                candidate = None
                for resolution in (3, 7, 15):
                    for fz in (np.arange(resolution) + 0.5) / resolution:
                        for fy in (np.arange(resolution) + 0.5) / resolution:
                            point = (ya + fy*(yb-ya), za + fz*(zb-za))
                            if is_material(point):
                                candidate = point
                                break
                        if candidate is not None:
                            break
                    if candidate is not None:
                        break
                if candidate is None:
                    raise ValueError(f"Unable to select physical sample in polygon {domain_id} at x={x:g}")
            y, z = float(candidate[0]), float(candidate[1])
            u, eps, sigma = _evaluate_cuf_state(field, provider, domain_lookup, domain_id, x, y, z)
            mask[iz, iy] = True
            sample_y[iz, iy] = y
            sample_z[iz, iy] = z
            displacement[iz, iy] = u
            strain[iz, iy] = eps
            stress[iz, iy] = sigma
    if not np.any(mask):
        raise ValueError(f"No positive-area local cells inside CSF polygon {domain_id}")
    return {
        "domain_id": int(domain_id),
        "vertices": vertices,
        "y_edges": y_edges,
        "z_edges": z_edges,
        "mask": mask,
        "sample_y": sample_y,
        "sample_z": sample_z,
        "displacement": displacement,
        "strain": strain,
        "stress": stress,
    }


def _section_absolute_weights(section) -> tuple[float, ...]:
    """Read evaluated absolute carriers from a CSF Section, without inference.

    ``section`` must be the object returned by ``csf_field.section(x)``.
    CSF exposes ``weightabs`` separately from the algebraic ``weight`` used
    for section composition.  In particular, ``abs(polygon.weight)`` is NOT
    the absolute constitutive carrier.  No YAML access, endpoint queries,
    reconstructed laws, guessed defaults, or near-zero thresholds belong here.
    """
    weights = []
    for domain_id, polygon in enumerate(section.polygons, start=1):
        try:
            raw = polygon.weightabs
        except AttributeError as exc:
            raise ValueError(
                f"CSF polygon {domain_id} has no evaluated weightabs; "
                "supply a Section returned by csf_field.section(x)"
            ) from exc
        if raw is None:
            raise ValueError(
                f"CSF polygon {domain_id} has weightabs=None; "
                "an evaluated absolute carrier is required"
            )
        try:
            weightabs = float(raw)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(
                f"CSF polygon {domain_id} has invalid weightabs={raw!r}"
            ) from exc
        if not math.isfinite(weightabs) or weightabs < 0.0:
            raise ValueError(
                f"CSF polygon {domain_id} has invalid weightabs={weightabs!r}; "
                "expected a finite, nonnegative absolute carrier"
            )
        weights.append(weightabs)
    return tuple(weights)


def recover_transverse_fields(npz_path: Path, csf_yaml: Path, x: float, grid: int, vector_grid: int = 60,
                              *, polygon_ids=None):
    """Load the two models through their public APIs, then sample the section.

    The bridge owns CSF loading/validation and the constitutive provider.
    There is deliberately no second CSFReader, raw YAML parsing, or checkpoint
    decoding here.  Geometry and weights are obtained from its evaluated field.
    """
    from csf.cuf.csf_bridge import CSFCUFModelBridge
    from csf.cuf.solver.compiled_field import CompiledDisplacementField

    field = CompiledDisplacementField.load(npz_path)
    bridge = CSFCUFModelBridge.from_yaml(csf_yaml)
    return _sample_transverse_fields(field, bridge, x, grid, vector_grid,
                                     polygon_ids=polygon_ids)


def _sample_transverse_fields(field, bridge, x: float, grid: int, vector_grid: int = 60,
                             *, polygon_ids=None):
    """Sample already loaded CSF/CUF models using only their public APIs.

    The evaluated Section is authoritative for current geometry, names and
    absolute weights.  The bridge remains authoritative for constitutive
    matrices; the compiled CUF field remains authoritative for displacement
    and strain.  This routine performs no model-file I/O.
    """
    from matplotlib.path import Path as PolygonPath

    if grid < 2:
        raise ValueError("--transverse-grid must be >= 2")
    if vector_grid < 1:
        raise ValueError("--transverse-vector-grid must be >= 1")
    if not math.isfinite(x):
        raise ValueError("--transverse-x must be finite")

    provider = bridge.constitutive_provider
    csf_field = bridge.field
    start, end = map(float, bridge.longitudinal_domain())
    if end <= start:
        raise ValueError("CSF longitudinal end must exceed its start")
    if not start <= x <= end:
        raise ValueError(f"--transverse-x={x:g} outside CSF interval [{start:g}, {end:g}]")

    field_domain = np.asarray((field.x_start, field.x_end), dtype=float)
    csf_domain = np.asarray((start, end), dtype=float)
    scale = max(1.0, float(np.max(np.abs(np.r_[field_domain, csf_domain]))))
    atol = 64.0 * np.finfo(float).eps * scale
    if not np.allclose(field_domain, csf_domain, rtol=0.0, atol=atol):
        raise ValueError(
            "NPZ and CSF YAML longitudinal domains differ: "
            f"NPZ={tuple(field_domain)}, CSF={tuple(csf_domain)}"
        )

    section = csf_field.section(x)
    polygons = tuple(section.polygons)
    if not polygons:
        raise ValueError(f"No CSF polygons at x={x:g}")
    # Verify the checkpoint's mathematical domain geometry and identity at x.
    # Unlike the older v12.1 mapping, this also supports moving v5 domains.
    domain_lookups = validate_checkpoint_domain_lookups(field, csf_field, (start, x))
    domain_lookup = domain_lookups[float(x)]
    polygon_vertices = [
        np.asarray([(v.x, v.y) for v in polygon.vertices], dtype=float)
        for polygon in polygons
    ]
    if any(len(vertices) < 3 for vertices in polygon_vertices):
        raise ValueError("Transverse maps require polygons with at least three vertices")
    weightabs = _section_absolute_weights(section)
    is_void = tuple(value == 0.0 for value in weightabs)
    material_ids = [i for i, void in enumerate(is_void) if not void]
    void_vertices = [polygon_vertices[i] for i, void in enumerate(is_void) if void]
    if not material_ids:
        raise ValueError("No nonzero-weight material polygons in this CSF section")
    print(f"[transverse] section(x={x:g}) polygon.weightabs: "
          f"{list(weightabs)}", flush=True)
    print(f"[transverse] zero-absolute-weight void polygons: "
          f"{[i+1 for i, void in enumerate(is_void) if void]}", flush=True)
    if polygon_ids is not None:
        material_ids = [i for i in material_ids if i in polygon_ids]
    vertices_all = np.concatenate(polygon_vertices, axis=0)
    y_min, z_min = np.min(vertices_all, axis=0)
    y_max, z_max = np.max(vertices_all, axis=0)
    if y_max <= y_min or z_max <= z_min:
        raise ValueError("CSF section has a degenerate transverse bounding box")

    target_step = max(float(y_max - y_min), float(z_max - z_min)) / float(grid)
    polygon_cells = [
        _sample_polygon_cells(field, provider, domain_lookup, pi, x, polygon_vertices[pi-1],
                              target_step, void_vertices=void_vertices)
        for pi in (i+1 for i in material_ids)
    ]

    # The SAME physical arrow spacing applies throughout the full Y-Z section;
    # polygons are only clipping/sampling domains, never independent scale units.
    section_span = max(float(y_max - y_min), float(z_max - z_min))
    vector_step = section_span / float(vector_grid)
    vector_cells = [
        _sample_polygon_cells(field, provider, domain_lookup, pi, x, polygon_vertices[pi-1],
                              vector_step, void_vertices=void_vertices)
        for pi in (i+1 for i in material_ids)
    ]

    y_edges = np.linspace(y_min, y_max, grid + 1)
    z_edges = np.linspace(z_min, z_max, grid + 1)
    y_centers = 0.5 * (y_edges[:-1] + y_edges[1:])
    z_centers = 0.5 * (z_edges[:-1] + z_edges[1:])
    yy, zz = np.meshgrid(y_centers, z_centers)
    transverse_points = np.column_stack((yy.ravel(), zz.ravel()))
    polygon_index = np.zeros((grid, grid), dtype=np.int32)
    displacement = np.full((grid, grid, 3), np.nan, dtype=float)
    strain = np.full((grid, grid, 6), np.nan, dtype=float)
    stress = np.full((grid, grid, 6), np.nan, dtype=float)

    # Exclude geometrical edges: do not accidentally select one-sided derivatives
    # at shared interfaces. Clip drawn cells back to the exact polygon outline.
    boundary_tol = 64.0 * np.finfo(float).eps * max(
        1.0, float(np.max(np.abs(vertices_all)))
    )
    void_mask = np.zeros((grid, grid), dtype=bool)
    for vertices in void_vertices:
        path = PolygonPath(np.vstack((vertices, vertices[0])), closed=True)
        void_mask |= path.contains_points(transverse_points, radius=boundary_tol).reshape(grid, grid)
    for pi in (i+1 for i in material_ids):
        vertices = polygon_vertices[pi-1]
        path = PolygonPath(np.vstack((vertices, vertices[0])), closed=True)
        inside = path.contains_points(transverse_points, radius=-boundary_tol).reshape(grid, grid)
        inside &= ~void_mask
        if np.any(inside & (polygon_index != 0)):
            raise ValueError(f"Overlapping CSF polygon interiors at x={x:g} (polygon {pi})")
        if not np.any(inside):
            # The legacy global-grid NPZ has no center in this thin polygon.
            # Its direct per-polygon samples still cover it in every plot.
            continue
        polygon_index[inside] = pi
        for iz, iy in np.argwhere(inside):
            y, z = float(y_centers[iy]), float(z_centers[iz])
            u, eps, sigma = _evaluate_cuf_state(field, provider, domain_lookup, pi, x, y, z)
            displacement[iz, iy] = u
            strain[iz, iy] = eps
            stress[iz, iy] = sigma

    return {
        "x": float(x),
        "x_over_L": float((x - start) / (end - start)),
        "y_edges": y_edges,
        "z_edges": z_edges,
        "polygon_index": polygon_index,
        "section_vertices": polygon_vertices,
        "void_vertices": void_vertices,
        "polygon_names": [str(p.name) for p in polygons],
        "polygon_weightabs": np.asarray(weightabs, dtype=float),
        "polygon_is_void": np.asarray(is_void, dtype=bool),
        "displacement": displacement,
        "strain": strain,
        "stress": stress,
        # Direct, independent field samples.  One global physical step controls
        # the arrows even when the section contains polygons of different sizes.
        "polygon_cells": polygon_cells,
        "vector_cells": vector_cells,
        "vector_grid": int(vector_grid),
        "vector_step": float(vector_step),
    }


def save_transverse_npz(path: Path, samples):
    """Save original global-grid samples and the direct plotted polygon samples."""
    path.parent.mkdir(parents=True, exist_ok=True)
    # Keep legacy dense-array keys for existing NPZ consumers, and additionally
    # persist exact per-polygon evaluation points used by all current plots.
    polygons = samples.get("polygon_cells") or []
    extra = {}
    # Add authoritative section metadata without removing any legacy NPZ key.
    if "polygon_weightabs" in samples:
        extra["polygon_weightabs"] = np.asarray(samples["polygon_weightabs"], dtype=float)
        extra["polygon_is_void"] = np.asarray(samples["polygon_is_void"], dtype=bool)
    if polygons:
        extra.update({
            "polygon_sample_domain": np.concatenate([
                np.full(int(poly["mask"].sum()), poly["domain_id"], dtype=np.int32)
                for poly in polygons
            ]),
            "polygon_sample_y": np.concatenate([
                poly["sample_y"][poly["mask"]] for poly in polygons
            ]),
            "polygon_sample_z": np.concatenate([
                poly["sample_z"][poly["mask"]] for poly in polygons
            ]),
            "polygon_sample_displacement": np.concatenate([
                poly["displacement"][poly["mask"]] for poly in polygons
            ]),
            "polygon_sample_strain": np.concatenate([
                poly["strain"][poly["mask"]] for poly in polygons
            ]),
            "polygon_sample_stress": np.concatenate([
                poly["stress"][poly["mask"]] for poly in polygons
            ]),
        })
    vector_cells = samples.get("vector_cells") or []
    if vector_cells:
        extra.update({
            "vector_sample_domain": np.concatenate([
                np.full(int(poly["mask"].sum()), poly["domain_id"], dtype=np.int32)
                for poly in vector_cells
            ]),
            "vector_sample_y": np.concatenate([
                poly["sample_y"][poly["mask"]] for poly in vector_cells
            ]),
            "vector_sample_z": np.concatenate([
                poly["sample_z"][poly["mask"]] for poly in vector_cells
            ]),
            "vector_sample_tau_xy": np.concatenate([
                poly["stress"][:, :, 5][poly["mask"]] for poly in vector_cells
            ]),
            "vector_sample_tau_xz": np.concatenate([
                poly["stress"][:, :, 4][poly["mask"]] for poly in vector_cells
            ]),
            "vector_step": np.array(samples["vector_step"]),
        })
    np.savez_compressed(
        path,
        coordinate_system=np.array("CUF"),
        x=np.array(samples["x"]),
        x_over_L=np.array(samples["x_over_L"]),
        y_edges=samples["y_edges"],
        z_edges=samples["z_edges"],
        polygon_index=samples["polygon_index"],  # 0 means outside the section
        polygon_names=np.asarray(samples["polygon_names"]),
        displacement=samples["displacement"],
        strain=samples["strain"],
        stress=samples["stress"],
        **extra,
    )
    return path


def _save_transverse_map_figure_csv(samples, curve, figure_path: Path):
    """Write direct samples represented in one scalar transverse map."""
    name, component, kind, _, _ = curve
    records = []
    polygons = samples.get("polygon_cells") or []
    if polygons:
        for poly in polygons:
            pi = int(poly["domain_id"])
            polygon_name = samples["polygon_names"][pi - 1]
            values = poly[kind][:, :, component]
            for iz, iy in np.argwhere(poly["mask"]):
                value = values[iz, iy]
                if not np.isfinite(value):
                    continue
                records.append({
                    "record_type": "sample", "panel_id": 1, "panel_title": "section",
                    "series": "CSF-CUF", "component": name, "kind": kind,
                    "polygon_index": pi, "polygon_name": polygon_name,
                    "x": samples["x"], "x_over_L": samples["x_over_L"],
                    "y": poly["sample_y"][iz, iy], "z": poly["sample_z"][iz, iy],
                    "value": value,
                })
    else:
        values = samples[kind][:, :, component]
        polygon_index = samples["polygon_index"]
        y_edges, z_edges = samples["y_edges"], samples["z_edges"]
        y_centers = 0.5 * (y_edges[:-1] + y_edges[1:])
        z_centers = 0.5 * (z_edges[:-1] + z_edges[1:])
        for iz, iy in np.argwhere(np.isfinite(values) & (polygon_index != 0)):
            pi = int(polygon_index[iz, iy])
            records.append({
                "record_type": "sample", "panel_id": 1, "panel_title": "section",
                "series": "CSF-CUF", "component": name, "kind": kind,
                "polygon_index": pi, "polygon_name": samples["polygon_names"][pi - 1],
                "x": samples["x"], "x_over_L": samples["x_over_L"],
                "y": y_centers[iy], "z": z_centers[iz], "value": values[iz, iy],
            })
    records = _append_panel_extrema(records)
    columns = (
        "record_type", "panel_id", "panel_title", "series", "component", "kind",
        "polygon_index", "polygon_name", "x", "x_over_L", "y", "z", "value",
    )
    return _write_figure_csv(figure_path, columns, records)


def save_transverse_map(samples, curve, output_dir: Path, dpi: int, *,
                        render: bool = True, figure_csv: bool = True):
    """Plot direct cell samples polygon by polygon, with no interpolation."""
    from matplotlib.patches import Polygon as PolygonPatch

    name, component, kind, colorbar_label, title = curve
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{name}_transverse.png"
    if figure_csv:
        _save_transverse_map_figure_csv(samples, curve, path)
    if not render:
        return path

    polygons = samples.get("polygon_cells")
    if polygons:
        finite_list = []
        for poly in polygons:
            values = poly[kind][:, :, component]
            finite = values[np.isfinite(values)]
            if finite.size:
                finite_list.append(finite)
        if not finite_list:
            raise ValueError(f"No finite transverse samples for {name}")
        finite_values = np.concatenate(finite_list)
        vmin, vmax = float(finite_values.min()), float(finite_values.max())
        fig, ax = plt.subplots(figsize=(8.0, 6.2), constrained_layout=True)
        try:
            mesh = None
            for poly in polygons:
                vertices = np.asarray(poly["vertices"], dtype=float)
                values = np.ma.masked_where(~poly["mask"], poly[kind][:, :, component])
                mesh = ax.pcolormesh(
                    poly["y_edges"], poly["z_edges"], values,
                    cmap="coolwarm", vmin=vmin, vmax=vmax, shading="flat",
                    antialiased=False,
                )
                boundary = PolygonPatch(vertices, closed=True, fill=False, edgecolor="black", linewidth=0.8)
                ax.add_patch(boundary)
                mesh.set_clip_path(boundary)
            plotted_ids = {poly["domain_id"] for poly in polygons}
            for pi, vertices in enumerate(samples["section_vertices"], start=1):
                if pi not in plotted_ids:
                    ax.add_patch(PolygonPatch(vertices, closed=True, fill=False,
                                              edgecolor="black", linewidth=0.8, zorder=4))
            for void in samples.get("void_vertices", ()):
                ax.add_patch(PolygonPatch(void, closed=True, facecolor="white",
                                          edgecolor="black", linewidth=0.9, zorder=10))
            verts_all = np.concatenate(samples["section_vertices"], axis=0)
            fig.colorbar(mesh, ax=ax, label=colorbar_label)
            ax.set_xlim(float(np.min(verts_all[:, 0])), float(np.max(verts_all[:, 0])))
            ax.set_ylim(float(np.min(verts_all[:, 1])), float(np.max(verts_all[:, 1])))
            ax.set_aspect("equal", adjustable="box")
            ax.set_xlabel("y")
            ax.set_ylabel("z")
            ax.set_title(
                f"{title} on Y-Z section at x={samples['x']:g} "
                f"(s={samples['x_over_L']:.5g})"
            )
            fig.savefig(path, dpi=dpi, bbox_inches="tight", pad_inches=0.10)
            return path
        finally:
            plt.close(fig)

    # Fallback for legacy sample dictionaries without polygon_cells.
    values = samples[kind][:, :, component]
    y_edges, z_edges = samples["y_edges"], samples["z_edges"]
    polygon_index = samples["polygon_index"]
    finite_values = values[np.isfinite(values)]
    if not finite_values.size:
        raise ValueError(f"No finite transverse samples for {name}")
    vmin, vmax = float(finite_values.min()), float(finite_values.max())

    fig, ax = plt.subplots(figsize=(8.0, 6.2), constrained_layout=True)
    try:
        mesh = None
        for pi, vertices in enumerate(samples["section_vertices"], start=1):
            iz, iy = np.where(polygon_index == pi)
            if not len(iy):
                continue
            iz0, iz1 = int(iz.min()), int(iz.max()) + 1
            iy0, iy1 = int(iy.min()), int(iy.max()) + 1
            sl = (slice(iz0, iz1), slice(iy0, iy1))
            pixels = np.ma.masked_where(polygon_index[sl] != pi, values[sl])
            mesh = ax.pcolormesh(
                y_edges[iy0:iy1 + 1], z_edges[iz0:iz1 + 1], pixels,
                cmap="coolwarm", vmin=vmin, vmax=vmax, shading="flat",
                antialiased=False,
            )
            boundary = PolygonPatch(vertices, closed=True, fill=False, edgecolor="black", linewidth=0.8)
            ax.add_patch(boundary)
            mesh.set_clip_path(boundary)

        for pi, vertices in enumerate(samples["section_vertices"], start=1):
            if not np.any(polygon_index == pi):
                ax.add_patch(PolygonPatch(vertices, closed=True, fill=False,
                                          edgecolor="black", linewidth=0.8, zorder=4))
        fig.colorbar(mesh, ax=ax, label=colorbar_label)
        ax.set_xlim(y_edges[0], y_edges[-1])
        ax.set_ylim(z_edges[0], z_edges[-1])
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("y")
        ax.set_ylabel("z")
        ax.set_title(
            f"{title} on Y-Z section at x={samples['x']:g} "
            f"(s={samples['x_over_L']:.5g})"
        )
        fig.savefig(path, dpi=dpi, bbox_inches="tight", pad_inches=0.10)
        return path
    finally:
        plt.close(fig)


def save_shear_stress_vector_transverse(samples, output_dir: Path, dpi: int, arrow_grid: int = 60,
                                         *, render: bool = True, figure_csv: bool = True):
    """Display transverse shear traction with globally scaled direct CUF arrows."""
    from matplotlib.patches import Polygon as PolygonPatch

    if arrow_grid < 1:
        raise ValueError("--transverse-vector-grid must be >= 1")
    polygons = samples["polygon_cells"]
    vector_cells = samples["vector_cells"]
    if int(samples["vector_grid"]) != int(arrow_grid) or len(vector_cells) != len(polygons):
        raise ValueError("Arrow samples must match the requested vector grid and CSF polygons")

    vertices_all = np.concatenate([np.asarray(p["vertices"], dtype=float) for p in polygons])
    y_min, z_min = np.min(vertices_all, axis=0)
    y_max, z_max = np.max(vertices_all, axis=0)
    section_span = max(float(y_max - y_min), float(z_max - z_min))
    spacing = float(samples["vector_step"])
    arrow_length = min(0.70 * spacing, 0.032 * section_span)
    arrow_width = min(0.0022, 0.060 / float(arrow_grid))

    scalar_values = [np.hypot(poly["stress"][:, :, 5], poly["stress"][:, :, 4])
                     for poly in polygons]
    vector_values = [np.hypot(poly["stress"][:, :, 5], poly["stress"][:, :, 4])
                     for poly in vector_cells]
    finite = [a[np.isfinite(a)] for a in scalar_values + vector_values if np.isfinite(a).any()]
    if not finite:
        raise ValueError("No finite shear stress samples for the vector map")
    peak = max(float(np.max(a)) for a in finite)
    threshold = peak * 1.0e-6
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "shear_stress_vector_transverse.png"

    if figure_csv:
        records = []
        for poly, vectors, magnitude in zip(polygons, vector_cells, scalar_values):
            pi = int(poly["domain_id"])
            polygon_name = samples["polygon_names"][pi - 1]
            tau_y = poly["stress"][:, :, 5]
            tau_z = poly["stress"][:, :, 4]
            for iz, iy in np.argwhere(poly["mask"] & np.isfinite(magnitude)):
                records.append({
                    "record_type": "sample", "panel_id": 1, "panel_title": "section",
                    "series": "shear magnitude", "data_role": "color_field",
                    "polygon_index": pi, "polygon_name": polygon_name,
                    "x": samples["x"], "x_over_L": samples["x_over_L"],
                    "y": poly["sample_y"][iz, iy], "z": poly["sample_z"][iz, iy],
                    "tau_xy": tau_y[iz, iy], "tau_xz": tau_z[iz, iy],
                    "value": magnitude[iz, iy],
                })
            v_stress = vectors["stress"]
            v_tau_y = v_stress[:, :, 5]
            v_tau_z = v_stress[:, :, 4]
            v_magnitude = np.hypot(v_tau_y, v_tau_z)
            selection = (vectors["mask"] & np.isfinite(v_tau_y) & np.isfinite(v_tau_z)
                         & (v_magnitude > threshold))
            for iz, iy in np.argwhere(selection):
                records.append({
                    "record_type": "sample", "panel_id": 1, "panel_title": "section",
                    "series": "shear vector", "data_role": "vector_arrow",
                    "polygon_index": pi, "polygon_name": polygon_name,
                    "x": samples["x"], "x_over_L": samples["x_over_L"],
                    "y": vectors["sample_y"][iz, iy], "z": vectors["sample_z"][iz, iy],
                    "tau_xy": v_tau_y[iz, iy], "tau_xz": v_tau_z[iz, iy],
                    "value": v_magnitude[iz, iy],
                })
        records = _append_panel_extrema(records)
        columns = (
            "record_type", "panel_id", "panel_title", "series", "data_role",
            "polygon_index", "polygon_name", "x", "x_over_L", "y", "z",
            "tau_xy", "tau_xz", "value",
        )
        _write_figure_csv(path, columns, records)

    if not render:
        return path

    fig, ax = plt.subplots(figsize=(9.5, 6.4), constrained_layout=True)
    try:
        mesh = None
        count = 0
        for poly, vectors, magnitude in zip(polygons, vector_cells, scalar_values):
            vertices = np.asarray(poly["vertices"], dtype=float)
            pixels = np.ma.masked_where(~poly["mask"], magnitude)
            mesh = ax.pcolormesh(
                poly["y_edges"], poly["z_edges"], pixels,
                cmap="turbo", vmin=0.0, vmax=peak if peak > 0.0 else 1.0,
                shading="flat", antialiased=False, zorder=1,
            )
            boundary = PolygonPatch(
                vertices, closed=True, fill=False,
                edgecolor="black", linewidth=0.85, zorder=4,
            )
            ax.add_patch(boundary)
            mesh.set_clip_path(boundary)

            v_stress = vectors["stress"]
            tau_y = v_stress[:, :, 5]
            tau_z = v_stress[:, :, 4]
            v_magnitude = np.hypot(tau_y, tau_z)
            selection = (vectors["mask"] & np.isfinite(tau_y) &
                         np.isfinite(tau_z) & (v_magnitude > threshold))
            rows, cols = np.where(selection)
            if len(rows):
                mod = v_magnitude[rows, cols]
                quiver = ax.quiver(
                    vectors["sample_y"][rows, cols],
                    vectors["sample_z"][rows, cols],
                    (tau_y[rows, cols] / mod) * arrow_length,
                    (tau_z[rows, cols] / mod) * arrow_length,
                    angles="xy", scale_units="xy", scale=1,
                    pivot="mid", color="black", edgecolors="white",
                    linewidths=0.12, width=arrow_width,
                    headwidth=3.8, headlength=5.0, headaxislength=4.4,
                    zorder=3,
                )
                quiver.set_clip_path(boundary)
                count += len(rows)

        plotted_ids = {poly["domain_id"] for poly in polygons}
        for pi, vertices in enumerate(samples["section_vertices"], start=1):
            if pi not in plotted_ids:
                ax.add_patch(PolygonPatch(vertices, closed=True, fill=False,
                                          edgecolor="black", linewidth=0.85, zorder=4))
        for void in samples.get("void_vertices", ()):
            ax.add_patch(PolygonPatch(void, closed=True, facecolor="white",
                                      edgecolor="black", linewidth=0.9, zorder=10))
        full_vertices = np.concatenate(samples["section_vertices"], axis=0)
        display_min, display_max = full_vertices.min(axis=0), full_vertices.max(axis=0)
        fig.colorbar(mesh, ax=ax, label=r"$\sqrt{\tau_{xy}^2+\tau_{xz}^2}$")
        ax.set_xlim(float(display_min[0]), float(display_max[0]))
        ax.set_ylim(float(display_min[1]), float(display_max[1]))
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("y")
        ax.set_ylabel("z")
        ax.set_title(
            f"Vectorial shear stress distribution at x={samples['x']:g} "
            f"(s={samples['x_over_L']:.5g})"
        )
        if peak == 0:
            ax.text(0.5, 0.98, "Zero shear stress: no directions to display",
                    transform=ax.transAxes, ha="center", va="top", fontsize=8)
        fig.savefig(path, dpi=dpi, bbox_inches="tight", pad_inches=0.10)
        print(
            f"[transverse] shear vector arrows={count}; "
            f"global vector step={spacing:g}; arrow length={arrow_length:g}; "
            f"output={path}", flush=True,
        )
        return path
    finally:
        plt.close(fig)


# -----------------------------------------------------------------------------
# Fixed-x polygon-perimeter recovery (additive to all legacy plotting modes).
# -----------------------------------------------------------------------------


def _perimeter_tolerance(vertices: np.ndarray) -> float:
    """Return a dimensional tolerance without assuming any physical unit system."""
    scale = max(float(np.ptp(vertices, axis=0).max()),
                float(np.abs(vertices).max()), np.finfo(float).tiny)
    return 128.0 * np.finfo(float).eps * scale


def _perimeter_cross(a, b):
    """Two-dimensional cross product, also accepting arrays of vectors."""
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def _perimeter_segments_meet(a, b, c, d, tol: float) -> bool:
    """Detect segment crossings, collinear overlaps and endpoint contacts."""
    if np.any(np.maximum(a, b) < np.minimum(c, d) - tol) or np.any(
        np.maximum(c, d) < np.minimum(a, b) - tol
    ):
        return False
    ab, cd = b - a, d - c
    lab, lcd = float(np.linalg.norm(ab)), float(np.linalg.norm(cd))
    if min(lab, lcd) <= tol:
        raise ValueError("Cannot intersect a degenerate perimeter segment")
    s1, s2 = _perimeter_cross(ab, c - a) / lab, _perimeter_cross(ab, d - a) / lab
    t1, t2 = _perimeter_cross(cd, a - c) / lcd, _perimeter_cross(cd, b - c) / lcd
    return not ((s1 > tol and s2 > tol) or (s1 < -tol and s2 < -tol)
                or (t1 > tol and t2 > tol) or (t1 < -tol and t2 < -tol))


def _perimeter_point_segment_distance(point, a, b) -> float:
    edge = b - a
    length = float(np.linalg.norm(edge))
    unit = edge / length
    projected = np.clip(np.dot(point - a, unit), 0.0, length)
    return float(np.linalg.norm(point - (a + projected * unit)))


def _perimeter_locations(points, vertices, tol: float) -> np.ndarray:
    """Classify points as exterior (-1), on the boundary (0), or interior (1).

    Boundary classification is explicit: no point is shifted to choose a side.
    Work in a translated frame to reduce cancellation at large coordinates.
    """
    origin = vertices[0]
    q = np.asarray(points, dtype=float).reshape(-1, 2) - origin
    p = vertices - origin
    inside = np.zeros(len(q), dtype=bool)
    boundary = np.zeros(len(q), dtype=bool)
    for a, b in zip(p, np.roll(p, -1, axis=0)):
        edge = b - a
        length = float(np.linalg.norm(edge))
        unit = edge / length
        t = np.clip((q - a) @ unit, 0.0, length)
        distance = np.linalg.norm(q - (a + t[:, None] * unit), axis=1)
        boundary |= distance <= tol
        if edge[1] != 0.0:
            crosses = (a[1] > q[:, 1]) != (b[1] > q[:, 1])
            x_cross = a[0] + (q[:, 1] - a[1]) * edge[0] / edge[1]
            inside ^= crosses & (q[:, 0] < x_cross)
    return np.where(boundary, 0, np.where(inside, 1, -1))


def _validated_perimeter_ring(vertices, *, label: str):
    """Validate a finite simple ring without reordering or deleting CSF vertices."""
    p = np.asarray(vertices, dtype=float)
    if p.ndim != 2 or p.shape[1] != 2 or len(p) < 3 or not np.isfinite(p).all():
        raise ValueError(f"{label}: expected at least three finite (y,z) vertices")
    p = p.copy()
    tol = _perimeter_tolerance(p)
    edges = np.roll(p, -1, axis=0) - p
    lengths = np.linalg.norm(edges, axis=1)
    if np.any(lengths <= tol):
        raise ValueError(f"{label}: zero-length or numerically unresolved edge")
    # A forward collinear vertex is retained; a folded-back adjacent edge is not.
    units = edges / lengths[:, None]
    if np.any(np.linalg.norm(units + np.roll(units, 1, axis=0), axis=1)
              <= 128.0 * np.finfo(float).eps):
        raise ValueError(f"{label}: adjacent edges reverse direction")
    span = float(np.ptp(p, axis=0).max())
    local = (p - p[0]) / span
    area2 = float(np.sum(_perimeter_cross(local, np.roll(local, -1, axis=0))))
    if abs(area2) <= 256.0 * np.finfo(float).eps:
        raise ValueError(f"{label}: zero or numerically unresolved signed area")
    for i in range(len(p)):
        for j in range(i + 1, len(p)):
            if j == i + 1 or (i == 0 and j == len(p) - 1):
                continue
            if _perimeter_segments_meet(p[i], p[(i + 1) % len(p)],
                                        p[j], p[(j + 1) % len(p)], tol):
                raise ValueError(f"{label}: self-intersection or nonadjacent edge contact")
    return p, lengths, (1.0 if area2 > 0.0 else -1.0), tol


def inward_polygon_perimeter(vertices, distance: float) -> np.ndarray:
    """Construct a parallel-edge inward polygon with mitered corners.

    Each supporting edge line moves by ``distance`` in its inward normal
    direction. Adjacent offset lines intersect at the new vertex. Unlike the
    legacy longitudinal bisector shift, distance is measured NORMAL TO EDGES.
    Original vertex order and collinear vertices are retained.

    Only a valid single ring with the same edge correspondence is returned.
    Collapse, edge reversal, self-contact, splitting, and insufficient clearance
    are rejected, never repaired, clipped, rounded or silently rescaled.
    """
    distance = float(distance)
    if not math.isfinite(distance) or distance <= 0.0:
        raise ValueError("Transverse inward distance must be positive and finite")
    p, lengths, orientation, tol = _validated_perimeter_ring(
        vertices, label="Original inward polygon")
    if distance <= tol:
        raise ValueError("Transverse inward distance is below geometric resolution")
    edges = np.roll(p, -1, axis=0) - p
    units = edges / lengths[:, None]
    normals = orientation * np.column_stack((-units[:, 1], units[:, 0]))
    previous = np.roll(normals, 1, axis=0)
    denominator = 1.0 + np.einsum("ij,ij->i", previous, normals)
    if np.any(denominator <= 128.0 * np.finfo(float).eps):
        raise ValueError("Transverse inward corner has no stable miter intersection")
    inset = p + distance * (previous + normals) / denominator[:, None]
    inset, _, new_orientation, inset_tol = _validated_perimeter_ring(
        inset, label="Inward polygon (no automatic topology repair)")
    tol = max(tol, inset_tol)
    new_edges = np.roll(inset, -1, axis=0) - inset
    if new_orientation != orientation or np.any(np.einsum("ij,ij->i", new_edges, units) <= tol):
        raise ValueError("Transverse inward offset collapses or reverses an edge; no topology change is allowed")
    if np.any(_perimeter_locations(inset, p, tol) != 1):
        raise ValueError("Transverse inward polygon is not strictly inside the original polygon")
    # Check entire segments, not only vertices or plotted sample points.
    for a, b in zip(inset, np.roll(inset, -1, axis=0)):
        for c, d in zip(p, np.roll(p, -1, axis=0)):
            if _perimeter_segments_meet(a, b, c, d, tol):
                raise ValueError("Transverse inward edge meets the original boundary")
            clearance = min(_perimeter_point_segment_distance(a, c, d),
                            _perimeter_point_segment_distance(b, c, d),
                            _perimeter_point_segment_distance(c, a, b),
                            _perimeter_point_segment_distance(d, a, b))
            if clearance < distance - 8.0 * tol:
                raise ValueError("Transverse inward offset loses clearance to a nonlocal edge; no topology change is allowed")
    return inset


def sample_polygon_perimeter(vertices, points: int = 201):
    """Sample every edge in order, retaining every vertex and closing the loop.

    ``points`` is a minimum target including closure. With perimeter P, every
    edge is divided into ceil(edge_length / (P / (points-1))) intervals. Thus
    no interval exceeds P/(points-1), and corners are never skipped. Values
    of strain and stress are NOT interpolated by this geometry-only routine.
    """
    if isinstance(points, bool) or not isinstance(points, (int, np.integer)) or points < 2:
        raise ValueError("--transverse-perimeter-points must be an integer >= 2")
    p, lengths, _, _ = _validated_perimeter_ring(vertices, label="Sampled perimeter")
    perimeter = float(np.sum(lengths))
    if not math.isfinite(perimeter) or perimeter <= 0.0:
        raise ValueError("Non-finite or zero perimeter length")
    maximum_step = perimeter / (int(points) - 1)
    cumulative = np.r_[0.0, np.cumsum(lengths)]
    yz, arc, edge_ids, fractions, vertex_ids = [], [], [], [], []
    for i, length in enumerate(lengths):
        intervals = max(1, int(math.ceil(float(length) / maximum_step)))
        t = np.arange(intervals, dtype=float) / intervals
        yz.append(p[i] + t[:, None] * (p[(i + 1) % len(p)] - p[i]))
        arc.append(cumulative[i] + t * length)
        edge_ids.extend([i] * intervals)
        fractions.extend(t)
        vertex_ids.extend([i] + [-1] * (intervals - 1))
    return {
        "vertices": p,
        "yz": np.vstack((*yz, p[0][None, :])),
        "s": np.r_[np.concatenate(arc), perimeter],
        "edge_index": np.asarray(edge_ids + [len(p) - 1], dtype=np.int32),
        "edge_fraction": np.asarray(fractions + [1.0]),
        "vertex_index": np.asarray(vertex_ids + [0], dtype=np.int32),
        "vertex_s": cumulative,
        "perimeter_length": perimeter,
        "target_points": int(points),
    }


def _validate_perimeter_material_path(vertices, excluded_vertices, *, polygon_index: int):
    """Ensure the whole contour avoids the direct children reported by CSF.

    Child topology comes exclusively from bridge.section_provider.domains(x).
    No containment hierarchy is inferred from names, weights or model files.
    """
    for child_index, raw_child in enumerate(excluded_vertices):
        child, _, _, child_tol = _validated_perimeter_ring(
            raw_child, label=f"CSF polygon {polygon_index} excluded child {child_index}")
        tol = max(child_tol, _perimeter_tolerance(vertices))
        if np.any(_perimeter_locations(vertices, child, tol) >= 0):
            raise ValueError(f"Polygon {polygon_index}: perimeter enters or touches an excluded CSF child; material side is not reassigned")
        for a, b in zip(vertices, np.roll(vertices, -1, axis=0)):
            for c, d in zip(child, np.roll(child, -1, axis=0)):
                if _perimeter_segments_meet(a, b, c, d, tol):
                    raise ValueError(f"Polygon {polygon_index}: perimeter crosses or touches an excluded CSF child; no clipping is performed")


def _sample_transverse_perimeter_fields(field, bridge, x: float, points: int = 201,
                                        inward_offset: float | None = None,
                                        *, polygon_ids=None):
    """Recover fixed-x strain/stress from loaded CSF/CUF public APIs only.

    One-sided derivatives are selected with the existing checkpoint-domain
    mapping. Inward contours retain the material identity of their original
    polygon. Zero-absolute-weight polygons are recorded but not evaluated,
    consistently with the existing transverse maps.
    """
    x = float(x)
    if not math.isfinite(x):
        raise ValueError("--transverse-x must be finite")
    if isinstance(points, bool) or not isinstance(points, (int, np.integer)) or points < 2:
        raise ValueError("--transverse-perimeter-points must be an integer >= 2")
    if inward_offset is not None:
        inward_offset = float(inward_offset)
        if not math.isfinite(inward_offset) or inward_offset <= 0.0:
            raise ValueError("--transverse-inward-offset must be positive and finite")
    start, end = map(float, bridge.longitudinal_domain())
    if not (math.isfinite(start) and math.isfinite(end) and start < end and start <= x <= end):
        raise ValueError(f"Invalid transverse station x={x:g} for CSF interval [{start:g}, {end:g}]")
    scale = max(1.0, abs(start), abs(end), abs(float(field.x_start)), abs(float(field.x_end)))
    if not np.allclose((field.x_start, field.x_end), (start, end), rtol=0.0,
                       atol=64.0 * np.finfo(float).eps * scale):
        raise ValueError("CUF checkpoint and CSF longitudinal intervals differ")
    csf_field = bridge.field
    section = csf_field.section(x)
    polygons = tuple(section.polygons)
    weights = _section_absolute_weights(section)
    if not polygons or not any(w > 0.0 for w in weights):
        raise ValueError("No material polygon available for transverse perimeter recovery")
    lookup = validate_checkpoint_domain_lookups(field, csf_field, (start, x))[x]
    # The public adapter supplies excluded children without raw YAML access.
    domains = tuple(bridge.section_provider.domains(x))
    domains_by_id = {int(domain.domain_id): domain for domain in domains}
    if len(domains) != len(polygons) or set(domains_by_id) != set(range(1, len(polygons) + 1)):
        raise ValueError("CSF section and public domain provider have inconsistent polygon identities")
    section_vertices = [np.asarray([(v.x, v.y) for v in poly.vertices], dtype=float)
                        for poly in polygons]
    modes = (("boundary", 0.0),) + ((("inward", inward_offset),) if inward_offset is not None else ())
    datasets = []
    # Validate every requested contour before making a field evaluation.
    for mode, distance in modes:
        contours = []
        for pi, (polygon, original, weight) in enumerate(zip(polygons, section_vertices, weights), 1):
            if polygon_ids is not None and pi - 1 not in polygon_ids:
                continue
            if weight == 0.0:
                continue
            domain = domains_by_id[pi]
            reported = np.asarray(domain.vertices, dtype=float)
            if reported.shape != original.shape or not np.array_equal(reported, original):
                raise ValueError(f"Public CSF domain {pi} geometry differs from section(x)")
            try:
                vertices = (inward_polygon_perimeter(original, distance)
                            if mode == "inward" else original.copy())
                sampled = sample_polygon_perimeter(vertices, points)
                _validate_perimeter_material_path(sampled["vertices"], domain.excluded_vertices,
                                                  polygon_index=pi)
            except ValueError as exc:
                raise ValueError(f"{mode} perimeter, polygon {pi}, x={x:g}: {exc}") from exc
            sampled.update(polygon_index=pi, polygon_name=str(polygon.name),
                           checkpoint_domain_index=(-1 if lookup is None else int(lookup[pi])))
            contours.append(sampled)
        datasets.append({"mode": mode, "inward_offset": float(distance), "contours": contours})
    provider = bridge.constitutive_provider
    for dataset in datasets:
        for contour in dataset["contours"]:
            pi = contour["polygon_index"]
            count = len(contour["s"])
            displacement = np.empty((count, 3))
            strain = np.empty((count, 6))
            stress = np.empty((count, 6))
            for i, (y, z) in enumerate(contour["yz"]):
                displacement[i], strain[i], stress[i] = _evaluate_cuf_state(
                    field, provider, lookup, pi, x, float(y), float(z))
            contour.update(displacement=displacement, strain=strain, stress=stress)
    void_ids = [i + 1 for i, w in enumerate(weights) if w == 0.0]
    print(f"[perimeter] x={x:g}; material polygons={len(polygons) - len(void_ids)}; "
          f"skipped zero-weightabs polygons={void_ids}; target points={points}", flush=True)
    return {
        "x": x, "x_over_L": (x - start) / (end - start),
        "section_vertices": section_vertices,
        "polygon_names": [str(p.name) for p in polygons],
        "polygon_weightabs": np.asarray(weights, dtype=float),
        "polygon_is_void": np.asarray([w == 0.0 for w in weights], dtype=bool),
        "datasets": datasets,
    }


def _sample_fem_transverse_perimeter_fields(fem, samples, bridge, *, stress_source="none"):
    """Attach native H8 samples at the existing CUF perimeter coordinates.

    The established longitudinal recovery chooses the polygon side and retains
    every containing element on that side. No averaging, snapping to Gauss
    points, nearest-element fallback or interpolation of stored stresses occurs.
    All datasets are validated before the input sample dictionary is updated.
    """
    if stress_source not in ("none", "csf", "element"):
        raise ValueError(f"Unknown FEM perimeter stress source: {stress_source!r}")
    if stress_source == "element" and any(
        getattr(fem, key, None) is None for key in ("element_E", "element_G", "element_nu")
    ):
        raise ValueError("--fem-stress-from-element requires FEM NPZ element_E, element_G and element_nu metadata")
    provider = bridge.constitutive_provider if stress_source == "csf" else None
    csf_field = bridge.field
    pending = []
    total = 0
    for dataset in samples["datasets"]:
        for contour in dataset["contours"]:
            geometry = []
            for index, (y, z) in enumerate(contour["yz"]):
                geometry.append({
                    "polygon_index": int(contour["polygon_index"]),
                    "polygon_name": str(contour["polygon_name"]),
                    "checkpoint_domain_index": int(contour["checkpoint_domain_index"]),
                    "sample_index": index,
                    "vertex_index": int(contour["vertex_index"][index]),
                    "edge_index": int(contour["edge_index"][index]),
                    "edge_fraction": float(contour["edge_fraction"][index]),
                    "x": float(samples["x"]), "x_over_L": float(samples["x_over_L"]),
                    "y": float(y), "z": float(z), "s": float(contour["s"][index]),
                    "s_over_perimeter": float(contour["s"][index] / contour["perimeter_length"]),
                    "perimeter_length": float(contour["perimeter_length"]),
                })
            try:
                rows = recover_fem_boundary(
                    fem, geometry, csf_field, provider, stress_source=stress_source,
                )
            except (ValueError, np.linalg.LinAlgError) as exc:
                raise ValueError(
                    f"FEM3D {dataset['mode']} perimeter, polygon {contour['polygon_index']}, "
                    f"x={samples['x']:g}: {exc}"
                ) from exc
            counts = np.zeros(len(geometry), dtype=np.int64)
            for row in rows:
                index = int(row["sample_index"])
                if not 0 <= index < len(geometry):
                    raise RuntimeError("FEM recovery returned an invalid perimeter sample index")
                expected = geometry[index]
                for key in ("polygon_index", "x", "y", "z", "s"):
                    if row[key] != expected[key]:
                        raise RuntimeError(f"FEM recovery changed perimeter coordinate/identity {key}")
                for key, shape in (("displacement", (3,)), ("strain", (6,)), ("stress", (6,))):
                    value = np.asarray(row[key], dtype=float)
                    if value.shape != shape:
                        raise ValueError(f"Invalid FEM {key} shape in polygon {contour['polygon_index']}")
                    if key == "stress" and stress_source == "none":
                        if not np.isnan(value).all():
                            raise ValueError("Unrecovered FEM stress must be explicitly unavailable (NaN)")
                    elif not np.isfinite(value).all():
                        raise ValueError(f"Non-finite FEM {key} at perimeter sample {index}, element {row['element_id']}")
                counts[index] += 1
            if np.any(counts == 0):
                raise ValueError(f"FEM3D does not cover every sample of polygon {contour['polygon_index']}")
            pending.append((dataset, contour, rows))
            total += len(rows)
    for dataset, contour, rows in pending:
        contour["fem_rows"] = rows
        dataset["fem_stress_source"] = stress_source
    samples["fem_units"] = str(fem.units)
    samples["fem_source_schema"] = str(fem.source_schema)
    print(f"[perimeter] FEM3D: {total} unaveraged element-side samples; "
          f"stress material={stress_source}; exact CUF coordinates", flush=True)
    return samples


def recover_transverse_perimeter_fields(npz_path: Path, csf_yaml: Path, x: float,
                                         points: int = 201, inward_offset: float | None = None,
                                         *, fem=None, fem_stress_source: str = "none",
                                         polygon_ids=None):
    """Load through public APIs, then recover CUF and optional FEM perimeters."""
    from csf.cuf.csf_bridge import CSFCUFModelBridge
    from csf.cuf.solver.compiled_field import CompiledDisplacementField

    field = CompiledDisplacementField.load(npz_path)
    bridge = CSFCUFModelBridge.from_yaml(csf_yaml)
    samples = _sample_transverse_perimeter_fields(field, bridge, x, points, inward_offset,
                                                polygon_ids=polygon_ids)
    if fem is not None:
        _sample_fem_transverse_perimeter_fields(fem, samples, bridge, stress_source=fem_stress_source)
    return samples


def _recover_transverse_maps_and_perimeters(npz_path, csf_yaml, x, grid, vector_grid,
                                           perimeter_points, inward_offset,
                                           *, fem=None, fem_stress_source: str = "none",
                                           polygon_ids=None):
    """Share one CSF/CUF load with the maps and both perimeter recoveries."""
    from csf.cuf.csf_bridge import CSFCUFModelBridge
    from csf.cuf.solver.compiled_field import CompiledDisplacementField

    field = CompiledDisplacementField.load(npz_path)
    bridge = CSFCUFModelBridge.from_yaml(csf_yaml)
    # Reject invalid perimeter geometry before the more expensive map sampling.
    perimeters = _sample_transverse_perimeter_fields(field, bridge, x, perimeter_points, inward_offset,
                                                   polygon_ids=polygon_ids)
    if fem is not None:
        _sample_fem_transverse_perimeter_fields(fem, perimeters, bridge, stress_source=fem_stress_source)
    maps = _sample_transverse_fields(field, bridge, x, grid, vector_grid,
                                    polygon_ids=polygon_ids)
    return maps, perimeters


def _perimeter_export_arrays(samples, dataset):
    """Build explicit, pickle-free arrays for exactly the points used in plots."""
    contours = dataset["contours"]
    strain_names = [c[0] for c in CURVES if c[2] == "strain"]
    stress_names = [c[0] for c in CURVES if c[2] == "stress"]
    counts = np.asarray([len(c["s"]) for c in contours], dtype=np.int64)
    total = int(counts.sum())
    arrays = {
        "format": np.array("csf_cuf_transverse_perimeter"), "format_version": np.array(1),
        "coordinate_system": np.array("CUF"), "section_x": np.array(samples["x"]),
        "mode": np.array(dataset["mode"]), "offset_distance": np.array(dataset["inward_offset"]),
        "strain_components": np.asarray(strain_names), "stress_components": np.asarray(stress_names),
        "polygon_names": np.asarray(samples["polygon_names"]),
        "polygon_weightabs": samples["polygon_weightabs"], "polygon_is_void": samples["polygon_is_void"],
        "section_vertices_yz": np.concatenate(samples["section_vertices"]),
        "section_vertex_offsets": np.r_[0, np.cumsum([len(v) for v in samples["section_vertices"]])],
        "contour_polygon_index": np.asarray([c["polygon_index"] for c in contours], dtype=np.int32),
        "contour_vertices_yz": np.concatenate([c["vertices"] for c in contours]),
        "contour_vertex_offsets": np.r_[0, np.cumsum([len(c["vertices"]) for c in contours])],
        "contour_sample_offsets": np.r_[0, np.cumsum(counts)],
        "target_points": np.asarray([c["target_points"] for c in contours], dtype=np.int64),
        "x": np.full(total, samples["x"]), "x_over_L": np.full(total, samples["x_over_L"]),
    }
    for key, dtype in (("polygon_index", np.int32), ("checkpoint_domain_index", np.int32),
                       ("polygon_name", str), ("perimeter_length", float)):
        # Build string arrays with inferred width, never np.full(..., dtype=str).
        arrays[key] = np.concatenate([np.asarray([c[key]] * len(c["s"]), dtype=dtype) for c in contours])
    for key in ("s", "edge_index", "edge_fraction", "vertex_index", "displacement", "strain", "stress"):
        arrays[key] = np.concatenate([c[key] for c in contours])
    yz = np.concatenate([c["yz"] for c in contours])
    arrays.update(y=yz[:, 0], z=yz[:, 1],
                  s_over_perimeter=arrays["s"] / arrays["perimeter_length"],
                  sample_index=np.concatenate([np.arange(n, dtype=np.int64) for n in counts]))
    return arrays


def save_transverse_perimeter_data(samples, dataset, output_dir: Path):
    """Save independent NPZ and CSV outputs; never change a legacy export schema."""
    output_dir.mkdir(parents=True, exist_ok=True)
    arrays = _perimeter_export_arrays(samples, dataset)
    npz_path = output_dir / "sampled_perimeter_fields.npz"
    csv_path = output_dir / "sampled_perimeter_fields.csv"
    np.savez_compressed(npz_path, **arrays)
    columns = ("polygon_index", "polygon_name", "checkpoint_domain_index", "sample_index",
               "vertex_index", "edge_index", "edge_fraction", "x", "x_over_L", "y", "z",
               "s", "s_over_perimeter", "perimeter_length")
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["mode", "inward_offset", *columns, "ux", "uy", "uz",
                         *arrays["strain_components"], *arrays["stress_components"]])
        for i in range(len(arrays["s"])):
            writer.writerow([dataset["mode"], dataset["inward_offset"],
                             *(arrays[k][i] for k in columns), *arrays["displacement"][i],
                             *arrays["strain"][i], *arrays["stress"][i]])
    return npz_path, csv_path


def _fem_perimeter_export_arrays(samples, dataset):
    """Build a separate FEM schema with explicit CUF sample correspondence.

    A sample can have multiple rows at an H8 interface. The pair
    (polygon_index, sample_index) points to the unchanged CUF dataset;
    element_id identifies the unaveraged FEM side for that same point.
    """
    if "fem_stress_source" not in dataset:
        raise ValueError("No FEM recovery is attached to this perimeter dataset")
    contours = dataset["contours"]
    if any("fem_rows" not in contour for contour in contours):
        raise ValueError("Incomplete FEM perimeter dataset")
    rows = [row for contour in contours for row in contour["fem_rows"]]
    if not rows:
        raise ValueError("Cannot export an empty FEM perimeter dataset")
    # Reuse authoritative section/contour geometry, not an independently rebuilt model.
    reference = _perimeter_export_arrays(samples, dataset)
    metadata = ("coordinate_system", "section_x", "mode", "offset_distance",
                "strain_components", "stress_components", "polygon_names",
                "polygon_weightabs", "polygon_is_void", "section_vertices_yz",
                "section_vertex_offsets", "contour_polygon_index", "contour_vertices_yz",
                "contour_vertex_offsets", "target_points")
    arrays = {key: reference[key] for key in metadata}
    arrays.update(
        format=np.array("csf_cuf_fem3d_transverse_perimeter"), format_version=np.array(1),
        stress_source=np.array(dataset["fem_stress_source"]),
        fem_units=np.array(samples["fem_units"]),
        fem_source_schema=np.array(samples["fem_source_schema"]),
        field_source=np.array("Native H8 displacement/strain at exact CUF perimeter coordinates; unaveraged"),
        cuf_contour_sample_offsets=reference["contour_sample_offsets"],
        contour_record_offsets=np.r_[0, np.cumsum([len(c["fem_rows"]) for c in contours])],
    )
    integers = ("polygon_index", "checkpoint_domain_index", "sample_index", "vertex_index",
                "edge_index", "element_id")
    floats = ("edge_fraction", "x", "x_over_L", "y", "z", "s", "s_over_perimeter", "perimeter_length")
    for key in integers:
        arrays[key] = np.asarray([r[key] for r in rows], dtype=np.int64)
    for key in floats + ("displacement", "strain", "stress"):
        arrays[key] = np.asarray([r[key] for r in rows], dtype=float)
    arrays["polygon_name"] = np.asarray([r["polygon_name"] for r in rows], dtype=str)
    return arrays


def save_fem_transverse_perimeter_data(samples, dataset, output_dir: Path):
    """Persist every FEM element-side value without modifying the CUF exports."""
    arrays = _fem_perimeter_export_arrays(samples, dataset)
    output_dir.mkdir(parents=True, exist_ok=True)
    npz_path = output_dir / "sampled_fem3d_perimeter_fields.npz"
    csv_path = output_dir / "sampled_fem3d_perimeter_fields.csv"
    np.savez_compressed(npz_path, **arrays)
    columns = ("polygon_index", "polygon_name", "checkpoint_domain_index", "sample_index",
               "vertex_index", "edge_index", "edge_fraction", "x", "x_over_L", "y", "z",
               "s", "s_over_perimeter", "perimeter_length", "element_id")
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["mode", "inward_offset", "stress_source", *columns, "ux", "uy", "uz",
                         *arrays["strain_components"], *arrays["stress_components"]])
        for i in range(len(arrays["s"])):
            writer.writerow([dataset["mode"], dataset["inward_offset"], dataset["fem_stress_source"],
                             *(arrays[k][i] for k in columns), *arrays["displacement"][i],
                             *arrays["strain"][i], *arrays["stress"][i]])
    return npz_path, csv_path


def save_transverse_perimeter_figure_csv(samples, dataset, contour, curve,
                                         output_dir: Path):
    """Write the numerical counterpart of one perimeter component figure."""
    name, component, kind, _, _ = curve
    if kind not in ("strain", "stress"):
        raise ValueError("Transverse perimeter figure CSV supports strain/stress only")
    figure_path = Path(output_dir) / f"{name}_along_perimeter.png"
    panel_title = f"polygon {contour['polygon_index']}: {contour['polygon_name']}"
    records = []
    for i, (s, yz) in enumerate(zip(contour["s"], contour["yz"])):
        records.append({
            "record_type": "sample", "panel_id": 1, "panel_title": panel_title,
            "series": "CSF-CUF", "component": name, "kind": kind,
            "polygon_index": contour["polygon_index"], "polygon_name": contour["polygon_name"],
            "sample_index": i, "vertex_index": contour["vertex_index"][i],
            "edge_index": contour["edge_index"][i], "edge_fraction": contour["edge_fraction"][i],
            "element_id": "", "stress_source": "",
            "x": samples["x"], "x_over_L": samples["x_over_L"],
            "y": yz[0], "z": yz[1], "s": s,
            "s_over_perimeter": s / contour["perimeter_length"],
            "perimeter_length": contour["perimeter_length"],
            "value": contour[kind][i, component],
        })
    fem_rows = contour.get("fem_rows")
    fem_source = dataset.get("fem_stress_source", "none")
    if fem_rows is not None and (kind != "stress" or fem_source != "none"):
        label = ("FEM3D (" + fem_source + " material)" if kind == "stress"
                 else "FEM3D (native displacement/strain)")
        for row in fem_rows:
            records.append({
                "record_type": "sample", "panel_id": 1, "panel_title": panel_title,
                "series": label, "component": name, "kind": kind,
                "polygon_index": row["polygon_index"], "polygon_name": row["polygon_name"],
                "sample_index": row["sample_index"], "vertex_index": row["vertex_index"],
                "edge_index": row["edge_index"], "edge_fraction": row["edge_fraction"],
                "element_id": row.get("element_id", ""), "stress_source": row.get("stress_source", ""),
                "x": row["x"], "x_over_L": row["x_over_L"], "y": row["y"], "z": row["z"],
                "s": row["s"], "s_over_perimeter": row["s_over_perimeter"],
                "perimeter_length": row["perimeter_length"], "value": row[kind][component],
            })
    records = _append_panel_extrema(records)
    columns = (
        "record_type", "panel_id", "panel_title", "series", "component", "kind",
        "polygon_index", "polygon_name", "sample_index", "vertex_index", "edge_index",
        "edge_fraction", "element_id", "stress_source", "x", "x_over_L", "y", "z",
        "s", "s_over_perimeter", "perimeter_length", "value",
    )
    return _write_figure_csv(figure_path, columns, records)


def save_transverse_perimeter_plot(samples, dataset, contour, curve, output_dir: Path, dpi: int,
                                   *, figure_csv: bool = True):
    """Plot one perimeter component and, by default, its same-basename CSV companion."""
    name, component, kind, ylabel, title = curve
    if kind not in ("strain", "stress"):
        raise ValueError("Transverse perimeter plots support strain and stress components only")
    if figure_csv:
        save_transverse_perimeter_figure_csv(samples, dataset, contour, curve, output_dir)
    fig, ax = plt.subplots(figsize=(10.4, 4.8), constrained_layout=True)
    try:
        s = contour["s"]
        ax.plot(s, contour[kind][:, component], linewidth=1.1, label="CSF-CUF")
        fem_rows = contour.get("fem_rows")
        fem_source = dataset.get("fem_stress_source", "none")
        if fem_rows is not None and (kind != "stress" or fem_source != "none"):
            # Keep the longitudinal legend, marker size, color, opacity and z-order.
            label = ("FEM3D (" + fem_source + " material)" if kind == "stress"
                     else "FEM3D (native displacement/strain)")
            ax.scatter([row["s"] for row in fem_rows], curve_values(fem_rows, kind, component),
                       s=7, color="tab:orange", alpha=0.65, label=label, zorder=3)
        elif fem_rows is not None and kind == "stress":
            ax.text(0.03, 0.04, "FEM3D stress unavailable: no material source selected",
                    transform=ax.transAxes, fontsize=8.5)
        ax.axhline(0.0, linewidth=0.7)
        ax.grid(True, linestyle="--", linewidth=0.5, alpha=0.6)
        for value in contour["vertex_s"]:
            ax.axvline(value, linewidth=0.5, linestyle=":", alpha=0.35)
        length = contour["perimeter_length"]
        ax.set_xlim(-0.015 * length, 1.015 * length)
        ax.set_xlabel("s: distance along polygon perimeter (native section units)")
        ax.set_ylabel(ylabel)
        # A second axis ties the unwrapped contour to the original CSF identities.
        vertex_axis = ax.secondary_xaxis("top")
        n = len(contour["vertices"])
        # Thin labels by physical spacing, not vertex count, so thin-section
        # corners do not overlap. Every corner line and exported index remains.
        indices = [0]
        minimum_gap = 0.09 * length
        for i in range(1, n):
            if (contour["vertex_s"][i] - contour["vertex_s"][indices[-1]] >= minimum_gap
                    and length - contour["vertex_s"][i] >= minimum_gap):
                indices.append(i)
        indices.append(n)
        vertex_axis.set_xticks(contour["vertex_s"][indices])
        vertex_axis.set_xticklabels([f"V{i}" if i < n else "V0 (close)" for i in indices], fontsize=8)
        location = ("original boundary" if dataset["mode"] == "boundary"
                    else f"inward parallel-edge polygon, d={dataset['inward_offset']:g}")
        ax.set_title(
            f"{title} | Polygon ID {contour['polygon_index'] - 1}: {contour['polygon_name']}\n"
            f"x={samples['x']:g}; {location}", fontsize=11, pad=30
        )
        ax.legend(loc="best", fontsize=8)
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / f"{name}_along_perimeter.png"
        fig.savefig(path, dpi=dpi, bbox_inches="tight", pad_inches=0.10)
        return path
    finally:
        plt.close(fig)


def _transverse_perimeter_directory(dataset) -> str:
    """Avoid collisions between distinct inward distances in new output paths."""
    if dataset["mode"] == "boundary":
        return "boundary"
    if dataset["mode"] != "inward":
        raise ValueError("Unknown transverse perimeter dataset mode")
    tag = repr(float(dataset["inward_offset"]))
    if tag.endswith(".0"):
        tag = tag[:-2]
    return "inward_" + tag.replace("-", "m").replace("+", "").replace(".", "p")


def save_transverse_perimeters(samples, output_dir: Path, dpi: int, *, no_plots: bool = False,
                               figure_csv: bool = True):
    """Persist contour datasets and preserve one CSV companion per planned figure."""
    targets = []
    for dataset in samples["datasets"]:
        directory = _transverse_perimeter_directory(dataset)
        target = output_dir / directory
        for path in save_transverse_perimeter_data(samples, dataset, target):
            print(f"[ok] {path}", flush=True)
        if "fem_stress_source" in dataset:
            for path in save_fem_transverse_perimeter_data(samples, dataset, target):
                print(f"[ok] {path}", flush=True)
        targets.append((dataset, target))
    if no_plots:
        if figure_csv:
            for dataset, target in targets:
                for contour in dataset["contours"]:
                    polygon_dir = target / f"polygon_{contour['polygon_index']:03d}"
                    for curve in CURVES:
                        if curve[2] in ("strain", "stress"):
                            save_transverse_perimeter_figure_csv(
                                samples, dataset, contour, curve, polygon_dir,
                            )
    else:
        _plot_transverse_perimeter_datasets(samples, targets, dpi, figure_csv=figure_csv)


def _plot_transverse_perimeter_datasets(samples, targets, dpi: int, *, figure_csv: bool = True):
    """Render already persisted datasets, optionally writing the per-figure CSV companions."""
    for dataset, target in targets:
        for contour in dataset["contours"]:
            polygon_dir = target / f"polygon_{contour['polygon_index']:03d}"
            for curve in CURVES:
                if curve[2] in ("strain", "stress"):
                    save_transverse_perimeter_plot(
                        samples, dataset, contour, curve, polygon_dir, dpi,
                        figure_csv=figure_csv,
                    )
            print(f"[perimeter] 12 strain/stress plots: {polygon_dir}", flush=True)


# Pointwise height profiles on a longitudinal slice through the section.
def _shear_unique_breaks(values, tol):
    ordered = sorted(float(v) for v in values)
    result = []
    for value in ordered:
        if not result or value - result[-1] > tol:
            result.append(value)
    return np.asarray(result, dtype=float)


def _shear_fem_section_layers(fem, x, tol):
    """Exact rectangular slice footprints of straight/tapered H8/H20 bricks.

    At an internal longitudinal interface the two traces remain separate. A
    warped/nonrectangular slice is deliberately rejected, not approximated by
    a bounding box. The existing FEM3D loader validates H20 midside positions.
    """
    layers = {}
    for ei in np.flatnonzero((fem.low[:, 0] <= x + tol) & (fem.high[:, 0] >= x - tol)):
        corners = np.asarray(fem.coords[ei, :8], dtype=float)
        xa, xb = float(corners[:, 0].min()), float(corners[:, 0].max())
        if xb - xa <= tol:
            raise ValueError(f"Degenerate FEM longitudinal extent in element {fem.ids[ei]}")
        start = corners[np.abs(corners[:, 0] - xa) <= tol]
        end = corners[np.abs(corners[:, 0] - xb) <= tol]
        def rectangle(face):
            if len(face) != 4:
                return False
            p = face[:, 1:]
            lo, hi = p.min(axis=0), p.max(axis=0)
            if np.any(hi-lo <= tol):
                return False
            targets = np.asarray([(y,z) for y in (lo[0],hi[0]) for z in (lo[1],hi[1])])
            return all(np.count_nonzero(np.max(np.abs(p-q),axis=1) <= tol) == 1 for q in targets)
        if not rectangle(start) or not rectangle(end):
            raise ValueError(f"Shear profile FEM element {fem.ids[ei]} needs rectangular fixed-x faces")
        # For a true straight-sided tapered rectangle, corresponding corners
        # must retain their lower/upper transverse labels. Verify the H8 edge
        # topology rather than accepting a twisted element's bounding box.
        longitudinal_axes = np.flatnonzero([
            np.all(np.abs(corners[fem.SIGNS[:, j] < 0, 0] - xa) <= tol)
            and np.all(np.abs(corners[fem.SIGNS[:, j] > 0, 0] - xb) <= tol)
            or np.all(np.abs(corners[fem.SIGNS[:, j] < 0, 0] - xb) <= tol)
            and np.all(np.abs(corners[fem.SIGNS[:, j] > 0, 0] - xa) <= tol)
            for j in range(3)])
        if len(longitudinal_axes) != 1:
            raise ValueError(f"FEM element {fem.ids[ei]} has no unique longitudinal natural axis")
        j = int(longitudinal_axes[0])
        transverse_axes = [k for k in range(3) if k != j]
        for i in np.flatnonzero(np.abs(corners[:,0]-xa) <= tol):
            match = np.flatnonzero((np.abs(corners[:,0]-xb) <= tol) &
                       np.all(fem.SIGNS[:,transverse_axes] == fem.SIGNS[i,transverse_axes],axis=1))
            if len(match) != 1:
                raise ValueError("Invalid longitudinal H8 corner correspondence")
            p, q = corners[i,1:], corners[match[0],1:]
            if np.any((np.abs(p-start[:,1:].min(axis=0)) <= tol) !=
                      (np.abs(q-end[:,1:].min(axis=0)) <= tol)):
                raise ValueError(f"FEM element {fem.ids[ei]} twists between transverse faces")
        t = np.clip((x-xa)/(xb-xa), 0.0, 1.0)
        lo = (1-t)*start[:,1:].min(axis=0) + t*end[:,1:].min(axis=0)
        hi = (1-t)*start[:,1:].max(axis=0) + t*end[:,1:].max(axis=0)
        side = "right" if abs(x-xa) <= tol else "left" if abs(x-xb) <= tol else "interior"
        layers.setdefault(side, []).append((int(ei), lo, hi))
    if not layers:
        raise ValueError(f"No FEM3D section at x={x:g}")
    if "interior" in layers and len(layers) > 1:
        raise ValueError("Nonmatching longitudinal FEM layers at the selected x; choose an interior station")
    return {side: (np.asarray([r[0] for r in cells], dtype=int),
                   np.asarray([r[1] for r in cells]), np.asarray([r[2] for r in cells]))
            for side, cells in sorted(layers.items())}


def _shear_ring_y_sides(ring, y, z, tol):
    """Local material availability on each side of a vertical boundary.

    Intersect the horizontal line at an OPEN z-interval midpoint. The symbolic
    left/right limits use endpoint comparisons, without shifting a stress point.
    """
    crossings = []
    for a, b in zip(ring, np.roll(ring, -1, axis=0)):
        if (a[1] > z) != (b[1] > z):
            crossings.append(float(a[0] + (z - a[1]) * (b[0] - a[0]) / (b[1] - a[1])))
    crossings.sort()
    if len(crossings) % 2:
        raise ValueError("Invalid polygon intersection while selecting a material-side trace")
    intervals = list(zip(crossings[::2], crossings[1::2]))
    left = any(a < y - tol and y <= b + tol for a, b in intervals)
    right = any(a - tol <= y and y < b - tol for a, b in intervals)
    return left, right


def _shear_line_segments(domains, y, tol):
    """Closed material-side intersections with (y,z), with y fixed.

    Unlike integration chords, boundary-coincident lines retain BOTH material
    traces. Only positive-length intervals are sampled. Child interiors are
    excluded. A child boundary retains a parent trace only when actual parent
    material remains locally on at least one side.
    """
    segments = []
    for pi, exterior, children in domains:
        cuts = []
        for ring in (exterior, *children):
            for a, b in zip(ring, np.roll(ring, -1, axis=0)):
                if abs(a[0] - y) <= tol:
                    cuts.append(a[1])
                if abs(b[0] - y) <= tol:
                    cuts.append(b[1])
                if min(a[0], b[0]) < y < max(a[0], b[0]):
                    fraction = (y - a[0]) / (b[0] - a[0])
                    cuts.append(a[1] + fraction * (b[1] - a[1]))
        cuts = _shear_unique_breaks(cuts, tol)
        current = []
        for a, b in zip(cuts[:-1], cuts[1:]):
            if b - a <= tol:
                continue
            point = np.array([[y, a + 0.5 * (b - a)]])
            outer = int(_perimeter_locations(point, exterior, tol)[0])
            inner = [int(_perimeter_locations(point, child, tol)[0]) for child in children]
            if outer < 0 or any(location > 0 for location in inner):
                continue
            trace = "boundary" if outer == 0 or 0 in inner else "interior"
            if trace == "boundary":
                available = list(_shear_ring_y_sides(exterior, y, point[0, 1], tol))
                for child in children:
                    child_sides = _shear_ring_y_sides(child, y, point[0, 1], tol)
                    available = [present and not excluded
                                 for present, excluded in zip(available, child_sides)]
                if not any(available):
                    continue
            if current and abs(current[-1]["z_max"] - a) <= tol and current[-1]["domain_trace"] == trace:
                current[-1]["z_max"] = float(b)
            else:
                current.append(dict(polygon_index=int(pi), z_min=float(a),
                                    z_max=float(b), domain_trace=trace))
        segments.extend(current)
    segments.sort(key=lambda item: (item["z_min"], item["z_max"], item["polygon_index"]))
    for i, first in enumerate(segments):
        for second in segments[i + 1:]:
            if second["z_min"] >= first["z_max"] - tol:
                break
            if (first["domain_trace"] == second["domain_trace"] == "interior"
                    and first["polygon_index"] != second["polygon_index"]):
                raise ValueError("Overlapping net CSF material interiors on the requested shear line")
    return segments


def _shear_net_rectangle_overlap(exterior, children, low, high):
    """Positive-area net material overlap, used only to select FEM traces."""
    origin = np.asarray(low, dtype=float)
    physical_span = np.asarray(high, dtype=float) - origin
    scale = max(float(np.max(physical_span)), float(np.ptp(exterior, axis=0).max()),
                np.finfo(float).tiny)
    span = physical_span / scale
    bounds = (0.0, float(span[0]), 0.0, float(span[1]))
    def area(ring):
        # Normalize before using the shared clipper's legacy tolerance floor.
        # This leaves all older callers unchanged and makes this test invariant
        # to a uniform change of physical length units.
        clipped = _clip_polygon_to_rectangle((np.asarray(ring) - origin) / scale, bounds)
        return _polygon_area_centroid(clipped)[0] if len(clipped) >= 3 else 0.0
    outer_area = area(exterior)
    net_area = outer_area - sum(area(child) for child in children)
    area_tol = 256 * np.finfo(float).eps * max(outer_area, float(np.prod(span)),
                                              np.finfo(float).tiny)
    if net_area < -area_tol:
        raise ValueError("Inconsistent excluded CSF child areas in a FEM section")
    return net_area > area_tol


def _shear_fem_line_pieces(layers, domains, segments, y, tol):
    """Exact cell intervals, including both sides of any coincident mesh face."""
    geometry = {pi: (exterior, children) for pi, exterior, children in domains}
    result = {}
    for sid, segment in enumerate(segments, 1):
        a, b = segment["z_min"], segment["z_max"]
        exterior, children = geometry[segment["polygon_index"]]
        pieces = []
        for side, (ids, lows, highs) in layers.items():
            side_pieces = []
            for ei, low, high in zip(ids, lows, highs):
                left, right = max(a, float(low[1])), min(b, float(high[1]))
                if not low[0] - tol <= y <= high[0] + tol or right - left <= tol:
                    continue
                if not _shear_net_rectangle_overlap(exterior, children, low, high):
                    continue
                side_pieces.append(dict(ei=int(ei), side=side, z_min=left, z_max=right))
            # Coverage is a UNION: coincident y faces legitimately have several
            # element-side values. They must not be averaged or counted as errors.
            cursor = a
            for piece in sorted(side_pieces, key=lambda item: (item["z_min"], item["z_max"])):
                if piece["z_min"] > cursor + tol:
                    raise ValueError(f"FEM {side} has a gap on CSF shear segment {sid}")
                cursor = max(cursor, piece["z_max"])
            if cursor < b - tol:
                raise ValueError(f"FEM {side} does not cover CSF shear segment {sid}")
            pieces.extend(side_pieces)
        result[sid] = pieces
    return result


def _shear_profile_fields(field, bridge, x, points=201, *, y=0.0,
                          fem=None, fem_stress_source="none", polygon_ids=None):
    """Pointwise signed tau_xz(x,y,z), along physical height.

    The visualization slice is the longitudinal plane y=constant. At the
    selected x, sample its vertical material intersection. No quadrature,
    stress averaging, smoothing, extrapolation or analytical beam profile.
    """
    x, y = float(x), float(y)
    if not math.isfinite(y):
        raise ValueError("--transverse-shear-profile-y must be finite")
    if isinstance(points, bool) or not isinstance(points, (int, np.integer)) or points < 2:
        raise ValueError("Shear profile points must be an integer >= 2")
    start, end = map(float, bridge.longitudinal_domain())
    if not (math.isfinite(x) and math.isfinite(start) and math.isfinite(end)
            and start < end and start <= x <= end):
        raise ValueError(f"Invalid shear-profile station x={x:g}")
    scale = max(1.0, abs(start), abs(end))
    if not np.allclose((field.x_start, field.x_end), (start, end), rtol=0.0,
                       atol=64 * np.finfo(float).eps * scale):
        raise ValueError("CUF checkpoint and CSF longitudinal intervals differ")
    section = bridge.field.section(x)
    weights = _section_absolute_weights(section)
    lookup = validate_checkpoint_domain_lookups(field, bridge.field, (start, x))[x]
    vertices = [np.asarray([(v.x, v.y) for v in p.vertices], dtype=float) for p in section.polygons]
    public = tuple(bridge.section_provider.domains(x))
    by_id = {int(domain.domain_id): domain for domain in public}
    if (len(public) != len(vertices) or set(by_id) != set(range(1, len(vertices) + 1))
            or not any(weight > 0 for weight in weights)):
        raise ValueError("Missing or inconsistent CSF material domains")
    domains, rings = [], []
    for pi, (v, weight) in enumerate(zip(vertices, weights), 1):
        domain = by_id[pi]
        if not np.array_equal(v, np.asarray(domain.vertices, dtype=float)):
            raise ValueError(f"CSF section/domain provider geometry differs for polygon {pi}")
        if weight == 0.0:
            continue
        exterior = _validated_perimeter_ring(v, label=f"CSF domain {pi}")[0]
        children = tuple(_validated_perimeter_ring(child, label=f"CSF child of {pi}")[0]
                         for child in domain.excluded_vertices)
        domains.append((pi, exterior, children))
        rings.extend((exterior, *children))
    tol = max(_perimeter_tolerance(ring) for ring in rings)
    segments = _shear_line_segments(domains, y, tol)
    if not segments:
        raise ValueError(f"The line y={y:g} does not intersect a material interval at x={x:g}")
    layers, pieces = {}, {}
    if fem is not None:
        if fem_stress_source not in ("element", "csf"):
            raise ValueError("FEM shear profiles require element material metadata or explicit --fem-stress-from-csf")
        if fem_stress_source == "element" and any(getattr(fem, key, None) is None
                                                for key in ("element_E", "element_G", "element_nu")):
            raise ValueError("Missing FEM element material for shear profiles")
        layers = _shear_fem_section_layers(fem, x, 128 * np.finfo(float).eps * scale)
        pieces = _shear_fem_line_pieces(layers, domains, segments, y, tol)
    height = max(item["z_max"] for item in segments) - min(item["z_min"] for item in segments)
    step = height / (points - 1)
    provider = bridge.constitutive_provider
    rows = []
    for sid, segment in enumerate(segments, 1):
        pi = segment["polygon_index"]
        if polygon_ids is not None and pi - 1 not in polygon_ids:
            continue
        a, b = segment["z_min"], segment["z_max"]
        count = max(2, int(math.ceil((b - a) / step)) + 1)
        positions = list(np.linspace(a, b, count))
        for piece in pieces.get(sid, ()):
            positions.extend((piece["z_min"], piece["z_max"]))
        positions = _shear_unique_breaks(positions, tol)
        positions[0], positions[-1] = a, b
        for sample_id, z in enumerate(positions):
            z = float(z)
            common = dict(panel_id=1, component="tau_xz", x=x, y=y, z=z,
                          x_over_L=(x - start) / (end - start),
                          coordinate_axis="z", coordinate=z,
                          polygon_index=pi, polygon_name=str(section.polygons[pi - 1].name),
                          checkpoint_domain_index=-1 if lookup is None else int(lookup[pi]),
                          segment=sid, segment_z_min=a, segment_z_max=b,
                          domain_trace=segment["domain_trace"], sample_id=sample_id)
            sigma = _evaluate_cuf_state(field, provider, lookup, pi, x, y, z)[2]
            rows.append(dict(common, series="CSF-CUF", element_id=-1,
                             longitudinal_trace="checkpoint API",
                             value=float(sigma[4]), stress_source="CSF constitutive law"))
            if fem is None:
                continue
            recovered = {int(ei): (u, eps) for ei, u, eps in fem.evaluate(np.array([x, y, z]))}
            requested = [piece for piece in pieces[sid]
                         if piece["z_min"] - tol <= z <= piece["z_max"] + tol]
            for piece in requested:
                ei, side = piece["ei"], piece["side"]
                if ei not in recovered:
                    raise ValueError(f"FEM element {fem.ids[ei]} does not cover ({x:g}, {y:g}, {z:g})")
                strain = np.asarray(recovered[ei][1], dtype=float)
                C = (isotropic_element_C(fem.element_E[ei], fem.element_G[ei], fem.element_nu[ei])
                     if fem_stress_source == "element" else np.asarray(provider.matrix(
                         x=x, domain_id=pi, y=y, z=z), dtype=float))
                if C.shape != (6, 6) or strain.shape != (6,) or not np.isfinite(C).all() or not np.isfinite(strain).all():
                    raise ValueError("Invalid FEM shear constitutive/strain state")
                sigma_fem = C @ strain
                if not np.isfinite(sigma_fem).all():
                    raise ValueError("Non-finite FEM stress on the shear line")
                rows.append(dict(common, series=f"FEM3D ({side})",
                                 element_id=int(fem.ids[ei]), longitudinal_trace=side,
                                 value=float(sigma_fem[4]), stress_source=fem_stress_source))
    return dict(x=x, y=y, x_over_L=(x - start) / (end - start), rows=rows,
                vertices=vertices, weights=weights,
                segments=(segments if polygon_ids is None else
                          [s for s in segments if s["polygon_index"] - 1 in polygon_ids]),
                points=int(points),
                fem_stress_source=fem_stress_source if fem is not None else None,
                fem_sides=list(layers), length_unit="model units", stress_unit="model units")


def _remove_obsolete_shear_plots(output_dir):
    """Remove only named artifacts of the replaced, averaged shear workflow."""
    removed = []
    for stem in ("tau_xz_transverse_shear_profile", "tau_xy_transverse_shear_profile",
                 "engineering_shear_diagram"):
        for path in (output_dir / f"{stem}.png", output_dir / f"{stem}.csv",
                     figure_csv_path(output_dir / f"{stem}.png")):
            if path.is_file():
                path.unlink()
                removed.append(path.name)
    if removed:
        print(f"[shear profile] removed obsolete shear figures/CSVs: {', '.join(removed)}", flush=True)


def _save_shear_profiles(samples, output_dir, dpi, *, no_plots=False, figure_csv=True):
    """Save ONE signed height profile, with geometry and exact material traces."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    rows = samples["rows"]
    columns = list(rows[0])
    with (output_dir / "sampled_shear_profiles.csv").open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    np.savez_compressed(output_dir / "sampled_shear_profiles.npz",
                        **{key: np.asarray([row[key] for row in rows]) for key in columns})
    summary = dict(
        profile_schema="pointwise_height_v1", component="tau_xz",
        x=samples["x"], y=samples["y"], x_over_L=samples["x_over_L"],
        profile_points_target=samples["points"], material_segments=samples["segments"],
        length_unit=samples.get("length_unit", "model units"),
        stress_unit=samples.get("stress_unit", "model units"),
        fem_stress_source=samples["fem_stress_source"], fem_longitudinal_traces=samples["fem_sides"],
        definition="Signed pointwise tau_xz(x0,y0,z). y=y0 is a longitudinal slice; x=x0 selects its height profile.",
        recovery="Direct checkpoint strain and constitutive stress. No width/thickness/longitudinal averaging, quadrature, smoothing or stress extrapolation.",
        interfaces="Material domains and FEM elements retain their own traces. CUF longitudinal trace follows the compiled-field API. Curves never join different domains/elements or cross voids.",
        sampling="Physical z points with exact material and FEM interval endpoints. Point count may exceed target to preserve interfaces.",
    )
    for key in ("checkpoint", "csf_yaml"):
        if key in samples:
            summary[key] = samples[key]
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    path = output_dir / "tau_xz_height_profile.png"
    if figure_csv:
        _write_figure_csv(path, ["record_type", *columns], _append_panel_extrema(rows))
    if not no_plots:
        from matplotlib.patches import Polygon
        all_yz = np.concatenate(samples["vertices"])
        lower, upper = all_yz.min(axis=0), all_yz.max(axis=0)
        yspan, zspan = upper - lower
        h, fig_h, plot_w = 5.2, 6.7, 5.4
        geom_w = min(8.0, max(1.35, h * yspan / zspan))
        fig_w = 0.88 + geom_w + 0.48 + plot_w + 0.25
        fig = plt.figure(figsize=(fig_w, fig_h))
        geom = fig.add_axes([0.88 / fig_w, 0.83 / fig_h, geom_w / fig_w, h / fig_h])
        ax = fig.add_axes([(0.88 + geom_w + 0.48) / fig_w, 0.83 / fig_h,
                           plot_w / fig_w, h / fig_h], sharey=geom)
        # Larger polygons first, so nested children/voids remain visible.
        ordered = sorted(zip(samples["vertices"], samples["weights"]),
                         key=lambda item: _polygon_area_centroid(item[0] - item[0][0])[0], reverse=True)
        for vertices, weight in ordered:
            geom.add_patch(Polygon(vertices, closed=True, facecolor="#e8ecf1" if weight else "white",
                                   edgecolor="0.45", linewidth=0.7,
                                   linestyle="-" if weight else "--", zorder=1))
        zrange = 1.10 * zspan
        yrange = max(1.10 * yspan, zrange * geom_w / h)
        midpoint = 0.5 * (lower + upper)
        geom.set_xlim(midpoint[0] - 0.5 * yrange, midpoint[0] + 0.5 * yrange)
        geom.set_ylim(midpoint[1] - 0.5 * zrange, midpoint[1] + 0.5 * zrange)
        for segment in samples["segments"]:
            geom.plot([samples["y"], samples["y"]], [segment["z_min"], segment["z_max"]],
                      color="#a51c30", linewidth=2.1, zorder=3)
        length_unit = samples.get("length_unit", "model units")
        stress_unit = samples.get("stress_unit", "model units")
        geom.set_xlabel(f"y [{length_unit}]")
        geom.set_ylabel(f"z [{length_unit}]")
        geom.set_title(f"Section at x = {samples['x']:g}\nSampling line: y = {samples['y']:g}")
        ax.tick_params(labelleft=False)
        colors = {"CSF-CUF": "#1764ab", "FEM3D (interior)": "#d26a0c",
                  "FEM3D (left)": "#d26a0c", "FEM3D (right)": "#29863f"}
        groups = {}
        for row in rows:
            key = (row["series"], row["segment"], row["element_id"])
            groups.setdefault(key, []).append(row)
        seen = set()
        for (series, _, _), selected in groups.items():
            selected = sorted(selected, key=lambda row: row["z"])
            label = series if series not in seen else None
            seen.add(series)
            z = [row["z"] for row in selected]
            value = [row["value"] for row in selected]
            ax.plot(value, z, color=colors[series], linewidth=1.6 if series == "CSF-CUF" else 1.0,
                    linestyle="-" if series == "CSF-CUF" else "--",
                    marker=None if series == "CSF-CUF" else ".", markersize=2.8,
                    label=label)
            # CUF endpoint dots make distinct material-side traces visible.
            if series == "CSF-CUF":
                ax.plot([value[0], value[-1]], [z[0], z[-1]], "o",
                        color=colors[series], markersize=2.8)
        ax.axvline(0, color="0.5", linewidth=0.8)
        ax.set_xlabel(r"$\tau_{xz}$" + f" [{stress_unit}]")
        ax.set_title(r"Shear stress along the height: $\tau_{xz}(x_0,y_0,z)$")
        ax.grid(True, alpha=0.22)
        ax.legend(fontsize=9, loc="best")
        fig.text(0.5, 0.028,
                 f"x = {samples['x']:g}; y = {samples['y']:g}  |  Pointwise stresses; material/element traces kept separate",
                 ha="center", fontsize=9)
        try:
            fig.savefig(path, dpi=dpi, bbox_inches="tight")
        finally:
            plt.close(fig)
    _remove_obsolete_shear_plots(output_dir)
    # Do not leave a PNG/figure CSV from another y or a prior dataset when that
    # export was explicitly disabled in this run.
    if no_plots and path.is_file():
        path.unlink()
    if not figure_csv and figure_csv_path(path).is_file():
        figure_csv_path(path).unlink()
    print(f"[shear profile] pointwise tau_xz; x={samples['x']:g}, y={samples['y']:g}; "
          f"material intervals={len(samples['segments'])}; outputs: {output_dir}", flush=True)


def _transverse_shear_profiles_enabled(args):
    return bool(getattr(args, "transverse_shear_profile", False)
                or getattr(args, "transverse_shear_profile_only", False))


def _validate_transverse_shear_arguments(args):
    enabled = _transverse_shear_profiles_enabled(args)
    points = getattr(args, "transverse_shear_profile_points", None)
    y = getattr(args, "transverse_shear_profile_y", None)
    order = getattr(args, "transverse_shear_profile_gauss_order", None)
    if order is not None:
        raise ValueError("--transverse-shear-profile-gauss-order was removed: the new pointwise height profile performs no integration. Remove this option.")
    units = [getattr(args, key, None) for key in ("shear_length_unit", "shear_stress_unit")]
    if not enabled and any(value is not None for value in (points, y, *units)):
        raise ValueError("Shear profile sampling/unit options require a shear profile flag")
    if enabled and args.transverse_x is None:
        raise ValueError("Shear profiles require --transverse-x")
    if points is not None and points < 2:
        raise ValueError("Shear profile points must be >= 2")
    if y is not None and not math.isfinite(y):
        raise ValueError("--transverse-shear-profile-y must be finite")
    if any(unit is not None and (not unit.strip() or "\n" in unit or "\r" in unit) for unit in units):
        raise ValueError("Shear unit labels must be nonempty single-line strings")
    if enabled and (getattr(args, "transverse_perimeter_only", False) or
                    (getattr(args, "transverse_shear_profile_only", False) and _transverse_perimeters_enabled(args))):
        raise ValueError("Shear-profile-only and perimeter workflows cannot be combined with another ONLY flag; use additive flags for maps + both")


def _recover_shear_profiles(checkpoint, csf_yaml, x, points, *, y=0.0,
                            fem=None, fem_stress_source="none", polygon_ids=None):
    from csf.cuf.csf_bridge import CSFCUFModelBridge
    from csf.cuf.solver.compiled_field import CompiledDisplacementField
    samples = _shear_profile_fields(CompiledDisplacementField.load(checkpoint),
                                    CSFCUFModelBridge.from_yaml(csf_yaml), x, points, y=y,
                                    fem=fem, fem_stress_source=fem_stress_source,
                                    polygon_ids=polygon_ids)
    samples.update(checkpoint=str(Path(checkpoint).resolve()),
                   csf_yaml=str(Path(csf_yaml).resolve()))
    return samples


def _transverse_perimeters_enabled(args) -> bool:
    """Recognize either opt-in flag, including older programmatic namespaces."""
    return bool(getattr(args, "transverse_perimeter", False)
                or getattr(args, "transverse_perimeter_only", False))


def _validate_transverse_perimeter_arguments(args):
    """Keep new options opt-in and reject combinations that would be ignored."""
    enabled = _transverse_perimeters_enabled(args)
    points = getattr(args, "transverse_perimeter_points", None)
    distance = getattr(args, "transverse_inward_offset", None)
    if not enabled and (points is not None or distance is not None):
        raise ValueError("--transverse-perimeter-points and --transverse-inward-offset require "
                         "--transverse-perimeter or --transverse-perimeter-only")
    if enabled and args.transverse_x is None:
        flag = ("--transverse-perimeter-only" if getattr(args, "transverse_perimeter_only", False)
                else "--transverse-perimeter")
        raise ValueError(f"{flag} requires the existing --transverse-x station")
    if points is not None and points < 2:
        raise ValueError("--transverse-perimeter-points must be >= 2")
    if distance is not None and (not math.isfinite(distance) or distance <= 0.0):
        raise ValueError("--transverse-inward-offset must be positive and finite")


def run_transverse_mode(args, checkpoints: list[Path], output_root: Path):
    """Run fixed-x maps, perimeters and/or shear profiles, never the longitudinal loop."""
    _validate_transverse_perimeter_arguments(args)
    _validate_transverse_shear_arguments(args)
    shear_only = bool(getattr(args, "transverse_shear_profile_only", False))
    shear_enabled = _transverse_shear_profiles_enabled(args)
    perimeter_only = bool(getattr(args, "transverse_perimeter_only", False))
    # Unused map densities must not trigger map validation or grid allocation.
    if not perimeter_only and not shear_only:
        if args.transverse_grid < 2:
            raise ValueError("--transverse-grid must be >= 2")
        if args.transverse_vector_grid < 1:
            raise ValueError("--transverse-vector-grid must be >= 1")
    if not math.isfinite(args.transverse_x):
        raise ValueError("--transverse-x must be finite")
    if args.inward_offset is not None or args.csv is not None:
        raise ValueError(
            "--transverse-x cannot be combined with --inward-offset or --csv; "
            "use --transverse-inward-offset for perimeters (CSV is saved automatically)"
        )
    if (args.fem_stress_from_csf or args.fem_stress_from_element) and args.fem3d is None:
        raise ValueError("--fem-stress-from-* requires --fem3d")
    if args.fem3d is not None and not (_transverse_perimeters_enabled(args) or shear_enabled):
        raise ValueError("--transverse-x with --fem3d requires a perimeter or shear profile flag; maps remain CUF-only")
    if args.fem3d is not None and args.stress_mode in ("gauss", "both"):
        raise ValueError(
            "FEM transverse perimeters/shear profiles require --stress-mode auto or boundary; "
            "Gauss comparison is a separate longitudinal mode and cannot use the same perimeter coordinates"
        )
    fem = load_fem3d(args.fem3d) if args.fem3d is not None else None
    if fem is not None:
        check_material_consistency(fem, args.csf_yaml, args.output_dir,
                                   "csf" if args.fem_stress_from_csf else
                                   "element" if fem.element_E is not None else "none")
    # Apply the same stress-source selection as the longitudinal boundary branch.
    if args.fem_stress_from_element:
        source = "element"
    elif args.fem_stress_from_csf:
        source = "csf"
    elif fem is not None and fem.element_E is not None:
        source = "element"
    else:
        source = "none"
    if source == "element" and (fem is None or fem.element_E is None):
        raise ValueError("--fem-stress-from-element requires FEM NPZ element_E, element_G and element_nu metadata")
    if shear_enabled and fem is not None and source == "none":
        raise ValueError("FEM shear profiles require stress material metadata or explicit --fem-stress-from-csf")
    if fem is not None:
        print(f"[transverse] FEM3D overlay enabled; stress material={source}", flush=True)
        if source == "none":
            print("[perimeter] FEM strain is available; FEM stress is unavailable without material metadata. "
                  "Use --fem-stress-from-csf only when the CSF law is the intended reference.", flush=True)

    x_tag = f"{args.transverse_x:.12g}".replace("-", "m").replace("+", "").replace(".", "p")
    for checkpoint in checkpoints:
        if shear_enabled:
            shear = _recover_shear_profiles(
                checkpoint, args.csf_yaml, args.transverse_x,
                getattr(args, "transverse_shear_profile_points", None) or 201,
                y=getattr(args, "transverse_shear_profile_y", None) or 0.0,
                fem=fem, fem_stress_source=source,
                polygon_ids=getattr(args, "polygon_ids", None),
            )
            shear["length_unit"] = (getattr(args, "shear_length_unit", None) or "model units").strip()
            shear["stress_unit"] = (getattr(args, "shear_stress_unit", None) or "model units").strip()
            shear_dir = output_root / checkpoint_output_name(checkpoint) / f"transverse_x_{x_tag}" / "shear_profile"
            _save_shear_profiles(shear, shear_dir, args.dpi, no_plots=args.no_plots,
                                 figure_csv=not args.no_figure_csv)
            if shear_only:
                continue
        if perimeter_only:
            # Use the existing independent loader: no map recovery/export calls.
            perimeters = recover_transverse_perimeter_fields(
                checkpoint, args.csf_yaml, args.transverse_x,
                points=getattr(args, "transverse_perimeter_points", None) or 201,
                inward_offset=getattr(args, "transverse_inward_offset", None),
                fem=fem, fem_stress_source=source,
                polygon_ids=getattr(args, "polygon_ids", None),
            )
            case_output_dir = (
                output_root / checkpoint_output_name(checkpoint) / f"transverse_x_{x_tag}"
            )
            print(f"[transverse] x={perimeters['x']:g}; perimeter-only: "
                  "map sampling, map NPZ and map PNGs skipped; "
                  "--transverse-grid and --transverse-vector-grid are unused", flush=True)
            # Persist all CUF/FEM datasets before any perimeter PNG rendering.
            save_transverse_perimeters(
                perimeters, case_output_dir / "perimeter", args.dpi, no_plots=args.no_plots,
                figure_csv=not args.no_figure_csv,
            )
            print(f"[transverse] output directory: {case_output_dir}", flush=True)
            continue
        perimeters = None
        if getattr(args, "transverse_perimeter", False):
            samples, perimeters = _recover_transverse_maps_and_perimeters(
                checkpoint, args.csf_yaml, args.transverse_x, args.transverse_grid,
                args.transverse_vector_grid,
                getattr(args, "transverse_perimeter_points", None) or 201,
                getattr(args, "transverse_inward_offset", None),
                fem=fem, fem_stress_source=source,
                polygon_ids=getattr(args, "polygon_ids", None),
            )
        else:
            samples = recover_transverse_fields(
                checkpoint, args.csf_yaml, args.transverse_x, args.transverse_grid,
                vector_grid=args.transverse_vector_grid,
                polygon_ids=getattr(args, "polygon_ids", None),
            )
        case_output_dir = (
            output_root / checkpoint_output_name(checkpoint) / f"transverse_x_{x_tag}"
        )
        color_evaluations = sum(int(poly["mask"].sum()) for poly in samples["polygon_cells"])
        vector_evaluations = sum(int(poly["mask"].sum()) for poly in samples["vector_cells"])
        print(
            f"[transverse] x={samples['x']:g}; "
            f"section grid={args.transverse_grid}; vector grid={args.transverse_vector_grid}; "
            f"direct CUF color evaluations={color_evaluations}; "
            f"direct CUF vector evaluations={vector_evaluations}", flush=True
        )
        sampled_path = save_transverse_npz(
            case_output_dir / "sampled_transverse_fields.npz", samples
        )
        print(f"[ok] {sampled_path}", flush=True)
        if perimeters is not None:
            # Save both contour datasets before ANY map/perimeter PNG rendering.
            save_transverse_perimeters(
                perimeters, case_output_dir / "perimeter", args.dpi, no_plots=True,
                figure_csv=not args.no_figure_csv,
            )
        for curve in CURVES:
            path = save_transverse_map(
                samples, curve, case_output_dir, args.dpi,
                render=not args.no_plots, figure_csv=not args.no_figure_csv,
            )
            if not args.no_plots:
                print(f"[ok] {path}", flush=True)
        save_shear_stress_vector_transverse(
            samples, case_output_dir, args.dpi, args.transverse_vector_grid,
            render=not args.no_plots, figure_csv=not args.no_figure_csv,
        )
        if perimeters is not None and not args.no_plots:
            targets = [
                (dataset, case_output_dir / "perimeter" / _transverse_perimeter_directory(dataset))
                for dataset in perimeters["datasets"]
            ]
            _plot_transverse_perimeter_datasets(
                perimeters, targets, args.dpi, figure_csv=False,
            )
        print(f"[transverse] output directory: {case_output_dir}", flush=True)


def _validate_longitudinal_line_arguments(args):
    """Validate only the new opt-in workflow; leave existing modes untouched."""
    coordinates = (args.line_y, args.line_z)
    if not args.longitudinal_line:
        if any(value is not None for value in coordinates):
            raise ValueError("--line-y and --line-z require --longitudinal-line")
        return
    if any(value is None or not math.isfinite(value) for value in coordinates):
        raise ValueError("--longitudinal-line requires finite --line-y and --line-z")
    if (args.transverse_x is not None or args.inward_offset is not None
            or args.fem3d is not None or args.fem_stress_from_csf
            or args.fem_stress_from_element or args.stress_mode not in ("auto", "boundary")
            or args.vertices != "all" or args.gauss_sampling != "plot"):
        raise ValueError("Longitudinal line mode is CUF-only and cannot be combined with "
                         "transverse, inward, vertex-selection or FEM/Gauss workflows")


def _longitudinal_line_fields(field, bridge, points, *, y, z, polygon_ids=None):
    """Evaluate the physical line (x,y,z), with constant transverse coordinates.

    Check each station against evaluated CSF material domains, including holes.
    Ambiguous material-side derivatives require explicit polygon selection.
    No geometry extrapolation, interpolation or constitutive averaging.
    """
    y, z = float(y), float(z)
    if points < 2 or not (math.isfinite(y) and math.isfinite(z)):
        raise ValueError("Line requires finite coordinates and at least two stations")
    start, end = map(float, bridge.longitudinal_domain())
    if not (math.isfinite(start) and math.isfinite(end) and start < end):
        raise ValueError("Invalid CSF longitudinal interval")
    scale = max(1.0, abs(start), abs(end))
    if not np.allclose((field.x_start, field.x_end), (start, end), rtol=0.0,
                       atol=64 * np.finfo(float).eps * scale):
        raise ValueError("CUF checkpoint and CSF longitudinal intervals differ")

    xs = np.linspace(start, end, points)
    lookups = validate_checkpoint_domain_lookups(field, bridge.field, xs)
    point = np.array([[y, z]], dtype=float)
    selected = None if polygon_ids is None else set(polygon_ids)
    rows = []
    for x in map(float, xs):
        section = bridge.field.section(x)
        polygons = tuple(section.polygons)
        weights = _section_absolute_weights(section)
        domains = tuple(bridge.section_provider.domains(x))
        by_id = {int(domain.domain_id): domain for domain in domains}
        if len(domains) != len(polygons) or set(by_id) != set(range(1, len(polygons) + 1)):
            raise ValueError(f"Inconsistent CSF material domains at x={x:g}")
        if selected is not None and not selected.issubset(range(len(polygons))):
            raise ValueError(f"Unknown zero-based polygon ID at x={x:g}")

        candidates = []
        for pi, (polygon, weight) in enumerate(zip(polygons, weights), 1):
            domain = by_id[pi]
            vertices = np.asarray([(v.x, v.y) for v in polygon.vertices], dtype=float)
            if not np.array_equal(vertices, np.asarray(domain.vertices, dtype=float)):
                raise ValueError(f"CSF section/domain provider geometry differs for polygon {pi}")
            if weight == 0.0:
                continue
            exterior, _, _, tol = _validated_perimeter_ring(vertices, label=f"CSF domain {pi}")
            outer = int(_perimeter_locations(point, exterior, tol)[0])
            if outer < 0:
                continue
            children = tuple(_validated_perimeter_ring(child, label=f"CSF child of {pi}")
                             for child in domain.excluded_vertices)
            inner = [int(_perimeter_locations(point, child[0], child[3])[0])
                     for child in children]
            if any(location > 0 for location in inner):
                continue
            # At an excluded-child boundary, retain the parent trace only
            # if material exists next to that boundary; otherwise fail safely.
            if 0 in inner and outer == 0:
                raise ValueError(f"Unresolved coincident parent/child boundary at ({x:g}, {y:g}, {z:g})")
            if selected is None or pi - 1 in selected:
                candidates.append(pi)
        if not candidates:
            raise ValueError(f"Line point ({x:g}, {y:g}, {z:g}) lies outside selected material")
        if len(candidates) != 1:
            raise ValueError(f"Ambiguous material side at ({x:g}, {y:g}, {z:g}); "
                             f"select one zero-based --polygon-ids from {[pi-1 for pi in candidates]}")
        pi = candidates[0]
        u, eps, sigma = _evaluate_cuf_state(field, bridge.constitutive_provider,
                                             lookups[x], pi, x, y, z)
        rows.append(dict(point="longitudinal_line", polygon_index=pi,
                         polygon_name=str(polygons[pi-1].name), vertex_index=-1,
                         vertex_aliases="", x=x, x_over_L=(x-start)/(end-start),
                         y=y, z=z, displacement=u, strain=eps, stress=sigma))
    return rows


def _save_longitudinal_line_plot(rows, curve, directory, dpi, *, render=True, figure_csv=True):
    """Use physical x, and never connect samples across a material-side change."""
    name, index, kind, ylabel, title = curve
    path = directory / f"{name}_along_line.png"
    if figure_csv:
        save_curve_figure_csv(("longitudinal_line",), rows, curve, path)
    if not render:
        return
    fig, ax = plt.subplots(figsize=(7.0, 4.2), constrained_layout=True)
    # Split into contiguous runs of equal polygon identity, so derivatives
    # from different material sides are not joined by invented values.
    cuts = [0] + [i for i in range(1, len(rows))
                  if rows[i]["polygon_index"] != rows[i-1]["polygon_index"]] + [len(rows)]
    plotted = set()
    for a, b in zip(cuts[:-1], cuts[1:]):
        pi = rows[a]["polygon_index"]
        ax.plot([row["x"] for row in rows[a:b]], [row[kind][index] for row in rows[a:b]],
                color=f"C{(pi-1) % 10}", marker="." if b-a == 1 else None,
                label=f"CSF-CUF, polygon ID {pi-1}" if pi not in plotted else None)
        plotted.add(pi)
    ax.set_xlabel("x [model units]")
    ax.set_ylabel(ylabel)
    ax.set_title(f"{title} at y={rows[0]['y']:g}, z={rows[0]['z']:g}")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="best")
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def run_longitudinal_line_mode(args, checkpoints, output_root):
    """Dedicated output leaf; never overwrite existing boundary/map/perimeter files."""
    from csf.cuf.csf_bridge import CSFCUFModelBridge
    from csf.cuf.solver.compiled_field import CompiledDisplacementField

    bridge = CSFCUFModelBridge.from_yaml(args.csf_yaml)
    for checkpoint in checkpoints:
        field = CompiledDisplacementField.load(checkpoint)
        rows = _longitudinal_line_fields(field, bridge, args.points,
                                         y=args.line_y, z=args.line_z,
                                         polygon_ids=args.polygon_ids)
        tag = f"longitudinal_line_y_{args.line_y!r}_z_{args.line_z!r}"
        if args.polygon_ids is not None:
            tag += "_polygons_" + "_".join(map(str, sorted(set(args.polygon_ids))))
        directory = output_root / checkpoint_output_name(checkpoint) / tag
        directory.mkdir(parents=True, exist_ok=True)
        save_npz(directory / "sampled_longitudinal_line_fields.npz", rows)
        save_csv(directory / "sampled_longitudinal_line_fields.csv", rows)
        if args.csv is not None:
            target = args.csv.expanduser().resolve()
            if len(checkpoints) != 1 or target.suffix.lower() != ".csv":
                target = target / f"{checkpoint_output_name(checkpoint)}.csv"
            save_csv(target, rows)
        for curve in CURVES:
            _save_longitudinal_line_plot(rows, curve, directory, args.dpi,
                                         render=not args.no_plots,
                                         figure_csv=not args.no_figure_csv)
        print(f"[ok] longitudinal line: {len(rows)} stations; {directory}", flush=True)


def build_parser():
    """Describe all supported workflows without loading any model for --help."""
    parser = argparse.ArgumentParser(
        description=(
            "CSF-CUF field postprocessor v14.9.0\n"
            "Evaluate existing CUF checkpoints; optionally compare native FEM3D H8/H20 fields.\n"
            "Choose longitudinal traces/lines, section maps, polygon perimeters or pointwise shear profiles.\n"
            "Geometry comes from CSF APIs at the requested x, never from direct YAML parsing."
        ),
        epilog="""WORKFLOW SELECTION
  --longitudinal-line --line-y Y --line-z Z:
    CUF-only fixed physical (y,z) line over the full longitudinal interval.
    --points sets the number of stations. All 15 components are evaluated directly.
    Every sample must belong to a material domain; ambiguous sides require
    --polygon-ids. No extrapolation or averaging. No FEM overlay in this mode.
    Automatic combined CSV/NPZ, 15 plots using physical x, and figure CSVs
    in a dedicated longitudinal_line_y_..._z_... output directory.
  Neither --transverse-x nor --longitudinal-line:
    Longitudinal boundary/inward traces and/or native Gauss comparison, as selected
    by --stress-mode. Boundary: 3 displacement, 6 strain and 6 stress components.
  --transverse-x X:
    CUF maps only: 15 scalar PNGs and one shear-vector PNG, plus map NPZ data.
  --transverse-x X --transverse-perimeter:
    Keep all maps; add 6 strain + 6 stress PNGs for each material polygon perimeter.
  --transverse-x X --transverse-perimeter-only:
    Perimeters ONLY: do not compute map grids/fields or write map NPZ/PNG files.
    Implies --transverse-perimeter; supplying both flags is allowed, and ONLY wins.
    --transverse-grid and --transverse-vector-grid are unused (including their bounds).
  --transverse-x X --transverse-shear-profile:
    Add signed pointwise tau_xz(X,Y,z) versus physical height to section maps.
  --transverse-x X --transverse-shear-profile-only:
    Produce ONE shear height diagram with section geometry; skip maps/perimeters.
    Y is --transverse-shear-profile-y (default 0, through the centered web).
    No averaging or quadrature; no stresses/curve segments in section voids.
    Outputs: transverse_x_<X>/shear_profile/{sampled_shear_profiles.csv,
    sampled_shear_profiles.npz,summary.json,tau_xz_height_profile.png}.
    The figure CSV preserves domain/element identities and endpoint values.
    --transverse-shear-profile-points controls the target height samples (201).
    Optional --shear-length-unit / --shear-stress-unit are labels, not conversions.
    Old averaged shear PNG/CSV files in this output leaf are removed on success.
  Add --transverse-inward-offset D to either perimeter workflow:
    Keep the original contour and add a separate inward contour and 12 PNGs per polygon.
  Add --fem3d FEM.npz to either perimeter workflow:
    Overlay FEM on the SAME plots (CUF line, orange FEM scatter), not a second PNG set.
  Figure CSV companions are ON by default:
    Every planned PNG has figure_csv/<same-basename>.csv with the exact visible samples
    and per-panel extrema. --no-plots skips PNG rendering but keeps the same CSV grouping.
    Use --no-figure-csv to disable these companions explicitly.
  Add --no-plots:
    Save numerical results and figure CSVs but skip ALL PNGs. This flag alone does NOT
    skip map calculation; combine it with --transverse-perimeter-only for perimeter data only.

REQUIRED COMBINATIONS AND SCOPE
  * Each perimeter flag requires --transverse-x X; X is a physical longitudinal
    coordinate, not x/L, and must be finite and inside the matching CSF/CUF domain.
  * --transverse-perimeter-points and --transverse-inward-offset require either
    --transverse-perimeter or --transverse-perimeter-only.
  * With --transverse-x, FEM requires a perimeter or shear profile flag. Maps stay CUF-only.
  * Shear profiles require --transverse-x; FEM stress material is required.
    FEM overlays require rectangular straight/tapered slices; at a FEM x-face,
    left/right traces remain separate. ONLY modes are mutually exclusive.
  * Transverse FEM accepts --stress-mode auto or boundary, NOT gauss or both.
    auto here never starts Gauss sampling, even if the FEM checkpoint has Gauss data.
    Without FEM, --stress-mode does not select transverse outputs.
  * --fem-stress-from-element and --fem-stress-from-csf are mutually exclusive and
    require --fem3d. Gauss-only mode does not accept either reconstruction option.
  * --transverse-x rejects --inward-offset and --csv. Use --transverse-inward-offset;
    perimeter CSV files are automatic. Longitudinal inward is a different geometry.
  * --points and --vertices apply to longitudinal/targeted Gauss sampling, not to
    perimeter density. --max-vertices-per-plot does not group perimeter figures.
    --gauss-sampling has no effect on transverse maps or perimeters.

FEM STRESS SOURCES
  Default with --fem3d: use element material when element_E, element_G and element_nu
  exist. Otherwise compare FEM strain only; FEM stress is unavailable (NaN in exports,
  explicitly labelled on stress plots), never assumed zero.
  --fem-stress-from-element: require those metadata; use each element's isotropic law.
  --fem-stress-from-csf: use the CSF constitutive matrix at the actual point and side.
  Boundary/perimeter FEM stresses are reconstructed from H8 displacement derivatives,
  NOT native Gauss stresses projected to the contour. Multiple element-side values
  remain separate. CUF and FEM use exactly the same physical perimeter coordinates;
  there is no nodal averaging, nearest-Gauss substitution or map interpolation.
  Longitudinal Gauss mode instead compares native OpenSees stresses with CUF stresses
  at the original integration coordinates. --gauss-sampling plot selects a subset;
  all visits every point. Both require native Gauss stresses and coordinate metadata.

PERIMETER SAMPLING AND INWARD GEOMETRY
  The horizontal axis s is physical arc length along each closed polygon contour,
  starting at its first CSF vertex and following CSF vertex order. Each polygon
  keeps its material-side identity, including coincident interfaces.
  N = --transverse-perimeter-points is a minimum target including loop closure.
  For perimeter P, h = P/(N-1); each edge of length ell uses ceil(ell/h) intervals.
  All vertices are retained; the actual count may exceed N. N >= 2; default: 201.
  Strain and stress are evaluated directly at every sample. Engineering shear strains
  are gamma_yz, gamma_xz, gamma_xy; component order is xx, yy, zz, yz, xz, xy.
  --transverse-inward-offset D is a positive finite NORMAL EDGE distance in native
  section units. Adjacent shifted edge lines meet at sharp (miter) corners; this is
  not a centroid scaling, rounded buffer or the longitudinal vertex-bisector offset.
  Boundary and inward contours have their own arc lengths and separate output folders.
  Collapsed/self-intersecting contours or paths crossing excluded CSF children fail
  explicitly: no silent clipping, topology repair or automatic offset reduction.
  Zero-absolute-weight polygons are excluded using evaluated CSF weightabs.

OUTPUTS
  Root: --output-dir/<checkpoint basename without .cuf.npz>/
  Longitudinal boundary: sampled_boundary_fields.npz and component PNGs; optional
    CUF boundary CSV via --csv. Inward adds separately named NPZ/PNGs. FEM adds NPZ/CSV.
  Native Gauss: gauss/sampled_gauss_native_comparison.npz and .csv, plus stress PNGs.
  Figure companions: every planned PNG has figure_csv/<same-basename>.csv in the PNG
    directory. These remain grouped identically under --no-plots; --no-figure-csv disables them.
  Transverse: transverse_x_<X>/sampled_transverse_fields.npz and 16 map PNGs, unless ONLY.
  Perimeters: transverse_x_<X>/perimeter/boundary/ and, when requested, inward_<D>/:
    sampled_perimeter_fields.npz and .csv (CUF, all material polygons in that contour);
    sampled_fem3d_perimeter_fields.npz and .csv (only when --fem3d is supplied);
    polygon_<NNN>/<component>_along_perimeter.png (12 per polygon per contour).
  Perimeter data are saved before rendering. No map NPZ exists for a fresh ONLY run.
  No unit conversion or automatic stress scaling is performed. Check axes, units,
  loads, geometry and material regions before interpreting a CUF/FEM comparison.
  Existing unrelated output files are retained: old maps remain if you reuse a directory.
  The pointwise shear workflow replaces its own data and removes the named obsolete
  averaged shear PNG/CSV files from that case's shear_profile directory.
  Use a fresh output root to isolate a run. Same checkpoint basenames can collide.

COMPLETE EXAMPLES (replace illustrative paths, X and D with your model values)
  Longitudinal CUF boundary and inward:
    python %(prog)s --csf-yaml model.yaml --checkpoint result.cuf.npz \\
      --points 201 --inward-offset 0.1 --output-dir longitudinal
  Longitudinal FEM boundary with the element material:
    python %(prog)s --csf-yaml model.yaml --checkpoint result.cuf.npz \\
      --fem3d fem.npz --stress-mode boundary --fem-stress-from-element
  Native Gauss comparison (add --stress-mode both for a separate boundary comparison):
    python %(prog)s --csf-yaml model.yaml --checkpoint result.cuf.npz \\
      --fem3d fem_with_gauss.npz --stress-mode gauss --gauss-sampling plot
  Maps only:
    python %(prog)s --csf-yaml model.yaml --checkpoint result.cuf.npz \\
      --transverse-x 5 --transverse-grid 120 --transverse-vector-grid 60
  Maps PLUS CUF/FEM perimeters:
    python %(prog)s --csf-yaml model.yaml --checkpoint result.cuf.npz \\
      --fem3d fem.npz --transverse-x 5 --transverse-perimeter
  Perimeters ONLY, with FEM and inward (no map computations):
    python %(prog)s --csf-yaml model.yaml --checkpoint result.cuf.npz \\
      --fem3d fem.npz --transverse-x 5 --transverse-perimeter-only \\
      --transverse-perimeter-points 201 --transverse-inward-offset 0.1 \\
      --output-dir perimeter_only
  Perimeter-only CUF/FEM data, with the CSF material and no figures:
    python %(prog)s --csf-yaml model.yaml --checkpoint result.cuf.npz \\
      --fem3d fem.npz --transverse-x 5 --transverse-perimeter-only \\
      --fem-stress-from-csf --no-plots --output-dir perimeter_data
  All matching checkpoints (the SAME CSF model must match every checkpoint):
    python %(prog)s --csf-yaml model.yaml --cuf-output-root output \\
      --transverse-x 5 --transverse-perimeter-only --output-dir batch_perimeters

For installed modules, replace 'python <script>.py' with
'python -m csf.cuf.tools.<installed_script_name>' using the filename without .py.
--help does not open model/checkpoint files. See README.md for NPZ schemas and APIs.
""",
        formatter_class=lambda prog: argparse.RawDescriptionHelpFormatter(
            prog, width=100, max_help_position=34),
    )
    inputs = parser.add_argument_group("input files and checkpoint discovery")
    inputs.add_argument("--csf-yaml", type=Path, required=True, metavar="MODEL.yaml",
                        help="Required matching CSF model, loaded through CSF APIs. No geometry is reconstructed by parsing YAML in this tool.")
    inputs.add_argument("--cuf-output-root", type=Path, default=Path("output"), metavar="DIR",
                        help="Recursively scan DIR for *.cuf.npz; default: ./output. Used only when --checkpoint is omitted. All cases must match the same CSF model.")
    inputs.add_argument("--checkpoint", type=Path, default=None, metavar="CASE.cuf.npz",
                        help="One existing CUF checkpoint; overrides the recursive --cuf-output-root scan. Filename must end with .cuf.npz.")
    inputs.add_argument("--fem3d", type=Path, default=None, metavar="FEM.npz",
                        help="Optional H8/stdBrick or H20 reference for longitudinal or perimeter overlays. Supports standardized v1 and legacy I-Shape displacement NPZ. Native Gauss mode needs additional Gauss metadata.")
    methods = parser.add_argument_group("FEM comparison and stress reconstruction")
    methods.add_argument("--stress-mode", choices=("auto", "boundary", "gauss", "both"), default="auto",
                         help="Longitudinal: auto (default) chooses both if FEM has native Gauss stresses, else boundary; gauss/both require that data. Transverse FEM: only auto/boundary; either selects same-point perimeter recovery, never Gauss.")
    source = methods.add_mutually_exclusive_group()
    source.add_argument("--fem-stress-from-csf", action="store_true",
                        help="Longitudinal/perimeter FEM stress = FEM strain times the CSF constitutive matrix at the exact point and polygon side. Requires --fem3d; not available in Gauss-only mode.")
    source.add_argument("--fem-stress-from-element", action="store_true",
                        help="Longitudinal/perimeter FEM stress from the element's exact E/G/nu metadata (required). Default when metadata exist. Requires --fem3d; not available in Gauss-only mode.")
    methods.add_argument("--gauss-sampling", choices=("plot", "all"), default="plot",
                         help="Native Gauss only: plot (default) selects actual near-vertex Gauss points inside each polygon at nearest available x planes; all compares every point (costly). Actual coordinates and offsets are exported; no extrapolation to vertices.")
    transverse_args = parser.add_argument_group("fixed-x section and CUF maps")
    transverse_args.add_argument("--transverse-x", type=float, default=None, metavar="X",
                                help="Finite physical longitudinal x for a Y-Z section. Bypasses longitudinal/Gauss processing. By default computes maps; add --transverse-perimeter for maps+perimeters or --transverse-perimeter-only to skip maps entirely; --transverse-shear-profile-only likewise skips maps.")
    transverse_args.add_argument("--transverse-grid", type=int, default=120, metavar="N",
                                help="Approximate map cells across the largest section dimension; N >= 2, default: 120. Does not control perimeter sampling; unused with --transverse-perimeter-only.")
    transverse_args.add_argument("--transverse-vector-grid", type=int, default=60, metavar="N",
                                help="Approximate shear arrows along the longest section dimension; N >= 1, default: 60. One global physical spacing. Unused with --transverse-perimeter-only.")
    shear_args = parser.add_argument_group("pointwise shear height profile")
    shear_args.add_argument("--transverse-shear-profile", action="store_true",
                            help="Add pointwise tau_xz(X,Y,z) versus height at --transverse-x; optional FEM3D overlay. Replaces the old averaged shear plots.")
    shear_args.add_argument("--transverse-shear-profile-only", action="store_true",
                            help="Produce only the shear height diagram and its data. Skip all map/perimeter sampling.")
    shear_args.add_argument("--transverse-shear-profile-y", type=float, default=None, metavar="Y",
                            help="Fixed physical y of the longitudinal slice; default 0. Choose a y inside the web to obtain its height profile.")
    shear_args.add_argument("--transverse-shear-profile-points", type=int, default=None, metavar="N",
                            help="Target samples along height; default 201, N>=2. Material and FEM endpoints are included, so the actual count may exceed N.")
    shear_args.add_argument("--shear-length-unit", default=None, metavar="UNIT",
                            help="Axis label for model length units, e.g. mm. Does not convert coordinates.")
    shear_args.add_argument("--shear-stress-unit", default=None, metavar="UNIT",
                            help="Axis label for model stress units, e.g. MPa. Does not convert stresses.")
    # Recognize the retired flag only to issue a precise migration error.
    shear_args.add_argument("--transverse-shear-profile-gauss-order", type=int, default=None,
                            help=argparse.SUPPRESS)
    perimeter_args = parser.add_argument_group("polygon perimeters and optional same-plot FEM3D")
    perimeter_args.add_argument("--transverse-perimeter", action="store_true",
                               help="With --transverse-x, retain maps and add 6 strain + 6 stress plots per material polygon along physical arc length. Optional --fem3d overlays those plots. Disabled by default.")
    perimeter_args.add_argument("--transverse-perimeter-only", action="store_true",
                               help="With --transverse-x, enable perimeters and skip ALL map sampling, map exports and map figures. Implies --transverse-perimeter; may be combined with it (only wins). FEM and inward are supported. Disabled by default.")
    perimeter_args.add_argument("--transverse-perimeter-points", type=int, default=None, metavar="N",
                               help="Minimum target samples per closed contour, including closure; N >= 2, effective default: 201. Requires either perimeter flag. Preserves every vertex, so actual count may exceed N.")
    perimeter_args.add_argument("--transverse-inward-offset", type=float, default=None, metavar="D",
                               help="Add an inward polygon at positive finite NORMAL EDGE distance D in native section units, keeping boundary results. Requires either perimeter flag. Different from longitudinal --inward-offset.")
    sampling = parser.add_argument_group("longitudinal boundary and targeted Gauss sampling")
    sampling.add_argument("--points", type=int, default=201, metavar="N",
                          help="N >= 2, default: 201. Boundary/line: longitudinal stations including endpoints; Gauss plot: target stations snapped to actual Gauss x planes. Does not control perimeters.")
    sampling.add_argument("--polygon-ids", type=int, nargs="+", default=None, metavar="ID",
                          help="Process only these zero-based CSF polygon positions (e.g. 0 3 7). Omit for all. Existing output polygon_index/domain_id conventions are unchanged (one-based).")
    sampling.add_argument("--vertices", choices=("unique", "all"), default="all",
                          help="all (default) retains polygon-side vertex identities; unique merges coincident longitudinal/Gauss traces (not recommended at material interfaces). Perimeters always retain every polygon identity.")
    sampling.add_argument("--inward-offset", type=float, default=None, metavar="D",
                          help="Longitudinal boundary/both only: also sample D > 0 along each vertex's internal bisector, in native section units. Keeps boundary results. Incompatible with --transverse-x and Gauss-only mode.")
    line_args = parser.add_argument_group("fixed physical longitudinal line (CUF only)")
    line_args.add_argument("--longitudinal-line", action="store_true",
                           help="Sample all displacement, strain and stress components along x at constant physical y,z. Separate output workflow.")
    line_args.add_argument("--line-y", type=float, default=None, metavar="Y",
                           help="Fixed physical transverse y in solver coordinates; required for line mode.")
    line_args.add_argument("--line-z", type=float, default=None, metavar="Z",
                           help="Fixed physical transverse z in solver coordinates; required for line mode.")
    outputs = parser.add_argument_group("outputs and rendering")
    outputs.add_argument("--output-dir", type=Path, default=Path("strain_stress_boundary"), metavar="DIR",
                         help="Root for per-checkpoint outputs; default: ./strain_stress_boundary. Perimeters live under transverse_x_<X>/perimeter/{boundary,inward_<D>}. Existing unrelated files are not removed.")
    outputs.add_argument("--csv", type=Path, default=None, metavar="PATH",
                         help="Optional extra CUF longitudinal boundary CSV: a .csv path for one checkpoint, otherwise a directory. Not accepted with --transverse-x. Perimeter, FEM and Gauss CSVs are automatic.")
    outputs.add_argument("--no-plots", action="store_true",
                         help="Skip every PNG while preserving numerical recovery, existing exports and the default per-figure CSV grouping. Does NOT skip map calculations; use --transverse-perimeter-only to exclude maps. Disabled by default.")
    outputs.add_argument("--no-figure-csv", action="store_true",
                         help="Disable the default figure_csv/<PNG-basename>.csv companions. Independent of --no-plots; use both flags to suppress both rendered figures and their per-figure CSV datasets.")
    outputs.add_argument("--dpi", type=int, default=220, metavar="N",
                         help="PNG resolution; N >= 1, default: 220. Applies to every enabled plot.")
    outputs.add_argument("--max-vertices-per-plot", type=int, default=8, metavar="N",
                         help="N >= 1, default: 8. Maximum vertex panels per longitudinal/targeted Gauss PNG page. Does not group perimeter plots: one component/polygon/contour per PNG.")
    return parser


def discover_checkpoints(cuf_output_root: Path, checkpoint: Path | None) -> list[Path]:
    if checkpoint is not None:
        path = checkpoint.expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(path)
        if not path.name.endswith(".cuf.npz"):
            raise ValueError(f"Checkpoint must end with .cuf.npz: {path}")
        return [path]

    root = cuf_output_root.expanduser().resolve()
    if not root.is_dir():
        raise FileNotFoundError(root)
    paths = sorted(path.resolve() for path in root.rglob("*.cuf.npz") if path.is_file())
    if not paths:
        raise FileNotFoundError(f"No .cuf.npz checkpoints found below {root}")
    return paths


def checkpoint_output_name(path: Path) -> str:
    return path.name.removesuffix(".cuf.npz")


def main():
    args = build_parser().parse_args()
    _validate_transverse_perimeter_arguments(args)
    _validate_transverse_shear_arguments(args)
    _validate_longitudinal_line_arguments(args)
    print(f"[visualizer] v14.9.0 + fixed physical longitudinal line + zero-based boundary/perimeter titles + full-section outlines on filtered maps + zero-based polygon selection + H20 overlay + OpenSees native NPZ + pointwise shear height: {Path(__file__).resolve()}", flush=True)
    if args.max_vertices_per_plot < 1 or args.dpi < 1 or args.points < 2:
        raise ValueError("--points must be >=2 and --dpi / --max-vertices-per-plot >=1")
    if args.inward_offset is not None and (not math.isfinite(args.inward_offset) or args.inward_offset <= 0):
        raise ValueError("--inward-offset requires a strictly positive finite distance")
    if (args.fem_stress_from_csf or args.fem_stress_from_element) and args.fem3d is None:
        raise ValueError("--fem-stress-from-* requires --fem3d")
    if args.longitudinal_line:
        checkpoints = discover_checkpoints(args.cuf_output_root, args.checkpoint)
        run_longitudinal_line_mode(args, checkpoints, args.output_dir.expanduser().resolve())
        return
    if args.transverse_x is not None:
        checkpoints = discover_checkpoints(args.cuf_output_root, args.checkpoint)
        run_transverse_mode(args, checkpoints, args.output_dir.expanduser().resolve())
        return
    fem = load_fem3d(args.fem3d) if args.fem3d is not None else None
    mode = args.stress_mode
    if mode == "auto":
        mode = "both" if fem is not None and fem.native_stresses is not None else "boundary"
    if fem is not None:
        check_material_consistency(fem, args.csf_yaml, args.output_dir,
                                   "native_gauss" if mode == "gauss" else
                                   "csf" if args.fem_stress_from_csf else
                                   "element" if fem.element_E is not None else "none")
    if mode in ("gauss", "both") and (fem is None or fem.native_stresses is None):
        raise ValueError(f"--stress-mode {mode} requires --fem3d with native Gauss stresses (rerun updated stdBrick FEM solver)")
    if mode == "gauss" and (args.fem_stress_from_csf or args.fem_stress_from_element or args.inward_offset is not None):
        raise ValueError("--fem-stress-from-* and --inward-offset apply only to boundary/both, not gauss-only mode")
    if args.fem_stress_from_element:
        source = "element"
    elif args.fem_stress_from_csf:
        source = "csf"
    elif fem is not None and fem.element_E is not None:
        source = "element"
    else:
        source = "none"
    if mode in ("boundary","both") and source == "element" and (fem is None or fem.element_E is None):
        raise ValueError("--fem-stress-from-element requires FEM NPZ element_E, element_G and element_nu metadata")
    print(f"[visualizer] stress-mode={mode}; boundary FEM stress material={source}; "
          f"gauss-sampling={args.gauss_sampling}")
    result = None
    provider = None
    if fem is not None and mode in ("boundary", "both"):
        from csf.io.csf_reader import CSFReader
        from csf.io.csf_issues import CSFIssues
        result=CSFReader().read_file(str(args.csf_yaml))
        if not result.ok or result.field is None:
            raise ValueError(CSFIssues.format_report(result.issues))
        if source == "csf":
            from csf.cuf.csf_bridge import CSFCUFModelBridge
            provider = CSFCUFModelBridge.from_yaml(args.csf_yaml).constitutive_provider
    checkpoints = discover_checkpoints(args.cuf_output_root, args.checkpoint)
    output_root=args.output_dir.expanduser().resolve()
    for checkpoint in checkpoints:
        case_dir=output_root/checkpoint_output_name(checkpoint)
        case_dir.mkdir(parents=True,exist_ok=True)
        if mode in ("boundary","both"):
            if args.inward_offset is None:
                ids, rows = recover_boundary_fields(
                    checkpoint,args.csf_yaml,points=args.points,vertices=args.vertices,
                    polygon_ids=args.polygon_ids)
                inward_rows=None
            else:
                ids, rows, inward_rows = recover_boundary_and_inward_fields(
                    checkpoint,args.csf_yaml,points=args.points,vertices=args.vertices,
                    inward_offset=args.inward_offset,polygon_ids=args.polygon_ids)
            save_npz(case_dir/"sampled_boundary_fields.npz",rows)
            fem_rows = None
            fem_inward_rows = None
            if fem is not None:
                fem_rows = recover_fem_boundary(fem,rows,result.field,provider,stress_source=source)
                save_npz(case_dir/"sampled_fem3d_boundary_fields.npz",fem_rows)
                save_csv(case_dir/"sampled_fem3d_boundary_fields.csv",fem_rows)
                print(f"[ok] boundary FEM values: {len(fem_rows)} one-sided element samples")
                if inward_rows is not None:
                    fem_inward_rows=recover_fem_boundary(fem,inward_rows,result.field,provider,stress_source=source)
                    tag=offset_tag(args.inward_offset)
                    save_npz(case_dir/f"sampled_fem3d_boundary_fields_inward_{tag}.npz",fem_inward_rows)
                    save_csv(case_dir/f"sampled_fem3d_boundary_fields_inward_{tag}.csv",fem_inward_rows)
            if inward_rows is not None:
                tag=offset_tag(args.inward_offset)
                save_npz(case_dir/f"sampled_boundary_fields_inward_{tag}.npz",inward_rows)
            page_size=args.max_vertices_per_plot
            pages=[ids[i:i+page_size] for i in range(0,len(ids),page_size)]
            for curve in CURVES:
                for j, page in enumerate(pages,1):
                    suffix=f"_part{j:02d}" if len(pages)>1 else ""
                    save_curve_plot(
                        page,rows,curve,case_dir,args.dpi,fem_rows,source!="none",
                        filename_suffix=suffix, render=not args.no_plots,
                        figure_csv=not args.no_figure_csv,
                    )
                    if inward_rows is not None:
                        save_curve_plot(
                            page,inward_rows,curve,case_dir,args.dpi,
                            fem_inward_rows,source!="none",
                            filename_suffix=f"_inward_{tag}{suffix}",
                            location_title=f"CSF polygon inward points (offset={args.inward_offset:g})",
                            render=not args.no_plots, figure_csv=not args.no_figure_csv,
                        )
            if args.csv is not None:
                csv_root=args.csv.expanduser().resolve()
                if len(checkpoints)==1 and csv_root.suffix.lower()==".csv":
                    csv_path=csv_root
                else:
                    csv_root.mkdir(parents=True,exist_ok=True)
                    csv_path=csv_root/f"{checkpoint_output_name(checkpoint)}.csv"
                save_csv(csv_path,rows)
            print(f"[ok] boundary results: {case_dir}",flush=True)
        if mode in ("gauss", "both"):
            gauss_rows=recover_gauss_native_comparison(
                fem,checkpoint,args.csf_yaml,points=args.points,
                vertices=args.vertices,sampling=args.gauss_sampling,
                polygon_ids=args.polygon_ids)
            save_gauss_comparison(case_dir/"gauss",gauss_rows,args.dpi,
                                  no_plots=args.no_plots,
                                  max_vertices_per_plot=args.max_vertices_per_plot,
                                  figure_csv=not args.no_figure_csv)
    print(f"[ok] comparisons completed: {output_root}",flush=True)


if __name__ == "__main__":
    main()
