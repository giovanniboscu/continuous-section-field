# OPT-04 SHARED FIXED-X POST CACHE
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from scipy.optimize import minimize


# ============================================================================
# Generic use of the solved CUF field
# ============================================================================

_COMPONENT_INDEX = {"x": 0, "y": 1, "z": 2}


def _paper_displacement(u, x: float, y: float, z: float) -> np.ndarray:
    """
    Evaluate the solved CUF field and map solver components to the
    Carrera-Giunta paper components.

    Solver:
        x = member axis
        y,z = transverse coordinates

    Paper:
        u_x = -u_z,solver
        u_y =  u_y,solver
        u_z =  u_x,solver
    """
    solver_u = np.asarray(u(float(x), float(y), float(z)), dtype=float)

    if solver_u.shape != (3,):
        raise ValueError("u(x,y,z) must return a 3-component vector")

    return np.asarray(
        (
            -float(solver_u[2]),
            float(solver_u[1]),
            float(solver_u[0]),
        ),
        dtype=float,
    )


def _paper_displacement_fixed_x(u_at_x, y: float, z: float) -> np.ndarray:
    """
    Evaluate a solved CUF section field at fixed x and map solver components
    to the Carrera-Giunta paper components.
    """
    solver_u = np.asarray(u_at_x(float(y), float(z)), dtype=float)

    if solver_u.shape != (3,):
        raise ValueError("u_at_x(y,z) must return a 3-component vector")

    return np.asarray(
        (
            -float(solver_u[2]),
            float(solver_u[1]),
            float(solver_u[0]),
        ),
        dtype=float,
    )


def _compiled_field_for_postprocessing(u):
    """Use the already-compiled field held by a live CSFCUFSolution.

    ``csf-cuf`` passes a CSFCUFSolution to output adapters while the
    checkpoint loader returns CompiledDisplacementField directly.  They
    evaluate the same solved displacement but expose different attributes.
    Only the exact-search implementation needs the compiled coefficients.
    """
    compiled = getattr(u, "_compiled_displacement", None)
    if compiled is not None and callable(getattr(compiled, "section_evaluator", None)):
        return compiled
    return u


# Optional displacement-only acceleration for solved-domain checkpoints.
# Fallback to the original evaluator for other field representations.
def fast_section_evaluator(field, x: float):
    """Return a fixed-x displacement-only callable; preserve original semantics."""
    nodal = getattr(field, "_solved_nodal_domain_power_coefficients", None)
    if nodal is None:
        return field.section_evaluator(float(x))

    x = float(x)
    element = field._element_index(x)
    a = float(field._element_x_starts[element])
    b = float(field._element_x_ends[element])
    xi = 2.0 * (x - a) / (b - a) - 1.0

    shape_matrix = field._longitudinal_shape_coefficients
    shape_values = shape_matrix @ np.power(xi, np.arange(shape_matrix.shape[1]))
    # C[k, p, q, i] = sum_a N_a(x) U[e,a,k,p,q,i].
    coeff = np.einsum('a,akpqi->kpqi', shape_values, nodal[element], optimize=False)
    vertices = np.asarray(field._solved_domain_vertices, dtype=float)
    # Coarse bounding boxes skip expensive polygon tests for faraway domains.
    ymin = np.min(vertices[:, :, 0], axis=1)
    ymax = np.max(vertices[:, :, 0], axis=1)
    zmin = np.min(vertices[:, :, 1], axis=1)
    zmax = np.max(vertices[:, :, 1], axis=1)

    def evaluate(y: float, z: float) -> np.ndarray:
        y = float(y)
        z = float(z)
        if not (np.isfinite(y) and np.isfinite(z)):
            raise ValueError('y and z must be finite')

        domain = None
        for k, polygon in enumerate(vertices):
            # This tolerance is intentionally conservative; the *original*
            # inclusive polygon predicate remains the authoritative test.
            scale = max(1.0, abs(y), abs(z), float(np.max(np.abs(polygon))))
            tol = 1.0e-10 * scale
            if y < ymin[k] - tol or y > ymax[k] + tol:
                continue
            if z < zmin[k] - tol or z > zmax[k] + tol:
                continue
            if field._point_in_polygon_inclusive_2d(y, z, polygon):
                domain = k
                break  # first persisted domain wins on interfaces

        if domain is None:
            raise ValueError(f'point (y={y}, z={z}) lies outside solved transverse domains')

        # Horner evaluation for C[p,q,i] y**p z**q (vector of 3 components).
        c = coeff[domain]
        v = np.zeros(3, dtype=float)
        for p in range(c.shape[0] - 1, -1, -1):
            w = np.zeros(3, dtype=float)
            for q in range(c.shape[1] - 1, -1, -1):
                w = w * z + c[p, q]
            v = v * y + w
        return v

    return evaluate



def _inside_polygon(vertices, y: float, z: float) -> bool:
    pts = [(float(a), float(b)) for a, b in vertices]
    tol = 1.0e-10 * max(
        1.0,
        abs(y),
        abs(z),
        *(abs(value) for point in pts for value in point),
    )

    inside = False
    n = len(pts)

    for i in range(n):
        y0, z0 = pts[i]
        y1, z1 = pts[(i + 1) % n]

        dy = y1 - y0
        dz = z1 - z0
        seg2 = dy * dy + dz * dz

        if seg2 > 0.0:
            t = ((y - y0) * dy + (z - z0) * dz) / seg2
            if -tol <= t <= 1.0 + tol:
                yp = y0 + t * dy
                zp = z0 + t * dz
                if (y - yp) ** 2 + (z - zp) ** 2 <= tol ** 2:
                    return True

        if (z0 > z) != (z1 > z):
            y_cross = y0 + (z - z0) * (y1 - y0) / (z1 - z0)
            if y < y_cross:
                inside = not inside

    return inside


def _domain_bounds(domain):
    vertices = np.asarray(domain.vertices, dtype=float)
    if vertices.ndim != 2 or vertices.shape[1] != 2:
        raise ValueError("section domain vertices must have shape (n,2)")

    return (
        float(np.min(vertices[:, 0])),
        float(np.max(vertices[:, 0])),
        float(np.min(vertices[:, 1])),
        float(np.max(vertices[:, 1])),
    )


def _is_axis_aligned_rectangle(domain) -> bool:
    vertices = np.asarray(domain.vertices, dtype=float)
    y_min, y_max, z_min, z_max = _domain_bounds(domain)

    tol = 1.0e-10 * max(
        1.0,
        abs(y_min),
        abs(y_max),
        abs(z_min),
        abs(z_max),
    )

    for y, z in vertices:
        on_y = abs(float(y) - y_min) <= tol or abs(float(y) - y_max) <= tol
        on_z = abs(float(z) - z_min) <= tol or abs(float(z) - z_max) <= tol
        if not (on_y or on_z):
            return False

    corners = (
        (y_min, z_min),
        (y_min, z_max),
        (y_max, z_min),
        (y_max, z_max),
    )

    for corner_y, corner_z in corners:
        if not any(
            abs(float(y) - corner_y) <= tol and abs(float(z) - corner_z) <= tol
            for y, z in vertices
        ):
            return False

    return True


def _criterion_score(value: float, operation: str) -> float:
    if operation == "max_abs":
        return abs(float(value))
    if operation == "max":
        return float(value)
    if operation == "min":
        return -float(value)
    raise ValueError(f"unsupported extrema operation: {operation}")


def _reported_value(value: float, operation: str) -> float:
    if operation == "max_abs":
        return abs(float(value))
    if operation in ("max", "min"):
        return float(value)
    raise ValueError(f"unsupported extrema operation: {operation}")


class _SectionEvaluationCache:
    """Cache the full three-component paper displacement at one fixed x."""

    def __init__(self, *, u, x: float, u_at_x=None):
        self.u = u
        self.x = float(x)
        self.u_at_x = u_at_x
        self._values = {}

    def vector(self, y: float, z: float) -> np.ndarray:
        y = float(y)
        z = float(z)
        key = (y, z)

        value = self._values.get(key)
        if value is not None:
            return value

        if self.u_at_x is None:
            value = _paper_displacement(self.u, self.x, y, z)
        else:
            value = _paper_displacement_fixed_x(self.u_at_x, y, z)

        self._values[key] = value
        return value


def _is_void_domain(domain):
    return getattr(domain, "weightabs", None) == 0.0


def _net_domain_patches(domain, grid_n):
    """Cover a polygon minus its children with closed, material-only strips.

    Use the same net transverse slices as the sectional integrator. Between
    successive vertex abscissae, the interval endpoints are affine. Their
    values at two interior stations define the trapezoid (possibly triangular).
    Each strip is searched on a unit square mapped into the actual material.
    """
    from csf.cuf.numerics import FixedGaussPolygonIntegrator

    slicer = FixedGaussPolygonIntegrator
    for lo, hi in slicer._y_subintervals(domain):
        left = slicer._net_z_intervals_at_y(domain, lo + .25*(hi-lo))
        right = slicer._net_z_intervals_at_y(domain, lo + .75*(hi-lo))
        if len(left) != len(right):
            raise ValueError("Unsupported changing net-domain topology in section extrema")
        for a, b in zip(left, right):
            z0 = 1.5*np.asarray(a) - .5*np.asarray(b)
            z1 = 1.5*np.asarray(b) - .5*np.asarray(a)
            if np.any(~np.isfinite([z0,z1])):
                raise ValueError("Nonfinite net-domain boundaries in section extrema")
            tol = 1.e-10 * max(1., *np.abs(z0), *np.abs(z1))
            if z0[1] < z0[0]-tol or z1[1] < z1[0]-tol:
                raise ValueError("Invalid net-domain interval in section extrema")
            # Clamp only collapsed endpoints affected by roundoff.
            z0[1] = max(z0[0], z0[1])
            z1[1] = max(z1[0], z1[1])

            def mapping(q, lo=lo, hi=hi, z0=z0, z1=z1):
                t, r = np.clip(q, 0., 1.)
                low, high = (1.-t)*z0 + t*z1
                return float((1.-t)*lo + t*hi), float((1.-r)*low + r*high)

            grid = np.linspace(0., 1., grid_n)
            coordinates = [(float(t),float(r)) for t in grid for r in grid]
            yield {
                "bounds": (0., 1., 0., 1.),
                "is_rectangle": True,
                "points": [mapping(q) for q in coordinates],
                "parameters": coordinates,
                "mapping": mapping,
            }


def _prepare_section_domains(section_provider, x: float, grid_n: int):
    """Build section sampling geometry once and reuse it for all components."""
    x = float(x)
    local_grid_n = max(9, int(grid_n))
    prepared = []

    for domain in section_provider.domains(x):
        if _is_void_domain(domain):
            continue
        if getattr(domain, "excluded_vertices", ()):
            prepared.extend(_net_domain_patches(domain, local_grid_n))
            continue
        y_min, y_max, z_min, z_max = _domain_bounds(domain)
        is_rectangle = _is_axis_aligned_rectangle(domain)

        ys = np.linspace(y_min, y_max, local_grid_n)
        zs = np.linspace(z_min, z_max, local_grid_n)

        points = []
        if is_rectangle:
            # Every tensor-grid point lies in an axis-aligned rectangle, so the
            # generic point-in-polygon test would only repeat work.
            for y in ys:
                for z in zs:
                    points.append((float(y), float(z)))
        else:
            for y in ys:
                for z in zs:
                    if not _inside_polygon(domain.vertices, float(y), float(z)):
                        continue
                    points.append((float(y), float(z)))

        # Keep the original behaviour exactly: vertices are appended even when
        # they duplicate grid corners.
        for y, z in np.asarray(domain.vertices, dtype=float):
            points.append((float(y), float(z)))

        prepared.append(
            {
                "bounds": (y_min, y_max, z_min, z_max),
                "is_rectangle": is_rectangle,
                "points": points,
            }
        )

    return prepared


def section_displacement_extremum(
    *,
    u,
    section_provider,
    x: float,
    component: str,
    operation: str,
    grid_n: int = 25,
    u_at_x=None,
    _evaluation_cache=None,
    _prepared_domains=None,
):
    """
    Search one paper-coordinate displacement component on one CSF section.

    The post-processor knows only:
        - the callable solved field u(x,y,z);
        - the CSF section geometry.

    It does not inspect CUF DOFs, basis coefficients, FE nodes, or solver state.
    """
    if component not in _COMPONENT_INDEX:
        raise ValueError(f"unsupported component: {component}")

    component_index = _COMPONENT_INDEX[component]
    x = float(x)
    best = None

    field = _compiled_field_for_postprocessing(u)
    if (getattr(field, "_solved_nodal_domain_power_coefficients", None) is not None
            or getattr(field, "_solved_nodal_domain_natural_coefficients", None) is not None):
        if any(_is_void_domain(d) or getattr(d, "excluded_vertices", ())
               for d in section_provider.domains(x)):
            raise ValueError(
                "Generic domain-wise extrema with voids or nested domains "
                "require an explicit material-side evaluator"
            )

    if u_at_x is None and callable(getattr(u, "section_evaluator", None)):
        u_at_x = fast_section_evaluator(u, x)

    if _evaluation_cache is None:
        _evaluation_cache = _SectionEvaluationCache(
            u=u,
            x=x,
            u_at_x=u_at_x,
        )

    if _prepared_domains is None:
        _prepared_domains = _prepare_section_domains(
            section_provider,
            x,
            grid_n,
        )

    # Optional analytic gradient. Domain-wise (C0) fields intentionally raise
    # NotImplementedError unless the caller has chosen a one-sided domain.
    gradient_at_x = None
    gradient_factory = getattr(u, "section_gradient_evaluator", None)
    if callable(gradient_factory):
        try:
            gradient_at_x = gradient_factory(x)
        except NotImplementedError:
            pass  # Preserve the historical finite-difference path.

    def signed_value(y, z):
        return float(_evaluation_cache.vector(y, z)[component_index])

    for prepared in _prepared_domains:
        y_min, y_max, z_min, z_max = prepared["bounds"]
        points = prepared["points"]

        samples = [
            (signed_value(y, z), y, z)
            for y, z in points
        ]

        if not samples:
            continue

        for value, y, z in samples:
            score = _criterion_score(value, operation)
            if best is None or score > best[0]:
                best = (score, value, y, z)

        # For the benchmark rectangular CSF domains, refine the continuous
        # solution directly inside the exact rectangle bounds.
        if prepared["is_rectangle"]:
            if operation == "max_abs":
                signs = (+1.0, -1.0)
            elif operation == "max":
                signs = (+1.0,)
            elif operation == "min":
                signs = (-1.0,)
            else:
                raise ValueError(f"unsupported extrema operation: {operation}")

            for sign in signs:
                scored = np.asarray(
                    [sign * item[0] for item in samples],
                    dtype=float,
                )
                start_count = min(12, len(samples))
                start_indices = np.argpartition(
                    scored,
                    -start_count,
                )[-start_count:]

                for index in start_indices:
                    _, y0, z0 = samples[int(index)]
                    mapping = prepared.get("mapping")
                    start = ((y0, z0) if mapping is None
                             else prepared["parameters"][int(index)])

                    # Paper components: ux=-solver uz; uy=solver uy;
                    # uz=solver ux. Supply the exact objective gradient only
                    # when the public solved-field API makes it available.
                    jac = None
                    if gradient_at_x is not None and mapping is None:
                        solver_row = (2, 1, 0)[component_index]
                        paper_sign = (-1.0, 1.0, 1.0)[component_index]
                        def jac(q):
                            g = np.asarray(gradient_at_x(q[0], q[1]), dtype=float)
                            if g.shape != (3, 2):
                                raise ValueError("section gradient must have shape (3,2)")
                            return -sign * paper_sign * g[solver_row, :]

                    result = minimize(
                        (lambda q: -sign * signed_value(q[0], q[1]))
                        if mapping is None else
                        (lambda q: -sign * signed_value(*mapping(q))),
                        x0=np.asarray(start, dtype=float),
                        method="L-BFGS-B",
                        jac=jac,
                        bounds=((y_min, y_max), (z_min, z_max)),
                        options={
                            "ftol": 1.0e-14,
                            "gtol": 1.0e-11,
                            "maxiter": 300,
                        },
                    )

                    if mapping is None:
                        y_opt = float(result.x[0])
                        z_opt = float(result.x[1])
                    else:
                        y_opt, z_opt = mapping(result.x)
                    value_opt = signed_value(y_opt, z_opt)
                    score_opt = _criterion_score(value_opt, operation)

                    if best is None or score_opt > best[0]:
                        best = (score_opt, value_opt, y_opt, z_opt)

    if best is None:
        raise RuntimeError(f"no section points found at x={x}")

    _, signed, y, z = best

    return {
        "component": component,
        "operation": operation,
        "value": _reported_value(signed, operation),
        "signed_value": float(signed),
        "x": x,
        "y": float(y),
        "z": float(z),
    }


# ============================================================================
# Carrera-Giunta Table 9 / Table 10 report definitions
# ============================================================================

def _horizontal_section_intervals(vertices, z, tol):
    """Intersect a CSF polygon with a horizontal line in the physical yz plane."""
    vertices = np.asarray(vertices, dtype=float)
    if vertices.ndim != 2 or vertices.shape[1] != 2 or len(vertices) < 3:
        raise ValueError("Invalid CSF polygon vertices for Carrera normalization")
    hits = []
    for (y0, z0), (y1, z1) in zip(vertices, np.roll(vertices, -1, axis=0)):
        # Sampling strictly between distinct vertex heights avoids horizontal edges.
        if (z0 < z < z1) or (z1 < z < z0):
            hits.append(float(y0 + (z-z0)*(y1-y0)/(z1-z0)))
    hits.sort()
    if len(hits) % 2:
        raise ValueError("Ambiguous polygon intersection in Carrera normalization")
    return [(hits[i], hits[i+1]) for i in range(0, len(hits), 2)
            if hits[i+1] - hits[i] > tol]


def _physical_width_at_z(domains, z, tol):
    """Width of the union of CSF domains, independent of their partition."""
    intervals = []
    for domain in domains:
        intervals.extend(_horizontal_section_intervals(domain.vertices, z, tol))
    if not intervals:
        raise ValueError("Empty section slice in Carrera normalization")
    intervals.sort()
    merged = [[*intervals[0]]]
    for left, right in intervals[1:]:
        if left <= merged[-1][1] + tol:
            merged[-1][1] = max(merged[-1][1], right)
        else:
            merged.append([left, right])
    if len(merged) != 1:
        raise ValueError("Carrera double-T requires a connected horizontal section slice")
    return merged[0][1] - merged[0][0]


def _double_t_reference_data(model_bridge, x: float):
    """Infer Carrera's a and b from the *physical union* of CSF polygons.

    This is benchmark report logic, not CUF solver logic.  No domain count,
    ordering, naming, or 3+3+3 partition is assumed. The only required shape
    is the prismatic double-T reference: wide top and bottom flange bands,
    separated by a narrower, constant-width web band.
    """
    x = float(x)
    domains = tuple(model_bridge.section_provider.domains(x))
    if not domains:
        raise ValueError("Carrera normalization requires a nonempty CSF section")
    polygons = [np.asarray(d.vertices, dtype=float) for d in domains]
    z_levels = sorted({float(z) for vertices in polygons for z in vertices[:, 1]})
    y_levels = [float(y) for vertices in polygons for y in vertices[:, 0]]
    scale = max(1.0, *(abs(v) for v in z_levels), *(abs(v) for v in y_levels))
    tol = 1e-9 * scale
    z_levels = [v for i, v in enumerate(z_levels)
                if i == 0 or v-z_levels[i-1] > tol]
    if len(z_levels) < 4:
        raise ValueError("Carrera double-T requires three physical height bands")

    # Evaluate each slab twice to detect sloped outer boundaries. Extra CSF
    # subdivision vertices may introduce many slabs, without changing the shape.
    slabs = []
    for lo, hi in zip(z_levels[:-1], z_levels[1:]):
        if hi-lo <= tol:
            continue
        w1 = _physical_width_at_z(domains, lo+0.25*(hi-lo), tol)
        w2 = _physical_width_at_z(domains, lo+0.75*(hi-lo), tol)
        if not np.isclose(w1, w2, rtol=1e-9, atol=tol):
            raise ValueError("Carrera normalization requires constant physical width within each height band")
        slabs.append((lo, hi, 0.5*(w1+w2)))
    if not slabs:
        raise ValueError("Empty Carrera reference section")

    widths = [item[2] for item in slabs]
    wide, narrow = max(widths), min(widths)
    if wide-narrow <= tol:
        raise ValueError("Carrera double-T requires narrower web than flanges")
    # Classify by physical span, NOT by any polygon label or domain count.
    classes = []
    for lo, hi, width in slabs:
        if np.isclose(width, wide, rtol=1e-9, atol=tol):
            classes.append("flange")
        elif np.isclose(width, narrow, rtol=1e-9, atol=tol):
            classes.append("web")
        else:
            raise ValueError("Carrera reference section is not a three-band double-T")
    bands = []
    for (lo, hi, width), kind in zip(slabs, classes):
        if bands and kind == bands[-1][0] and abs(lo-bands[-1][2]) <= tol:
            bands[-1] = (kind, bands[-1][1], hi, width)
        else:
            bands.append((kind, lo, hi, width))
    if [band[0] for band in bands] != ["flange", "web", "flange"]:
        raise ValueError("Carrera reference section must have bottom flange, web and top flange")
    bottom, web, top = bands
    if not np.isclose(bottom[3], top[3], rtol=1e-9, atol=tol):
        raise ValueError("Carrera Table 9/10 requires equal physical flange widths")
    a = float(web[2]-web[1])
    b = float(0.5*(bottom[3]+top[3]))

    E_values = [float(model_bridge.domain_state(x, domain_id).E)
                for domain_id in range(1, len(domains)+1)]
    if not np.all(np.isfinite(E_values)) or min(E_values) <= 0:
        raise ValueError("Carrera reference requires finite positive E values")
    if max(E_values)-min(E_values) > 1e-9*max(1.0, *map(abs, E_values)):
        raise ValueError("Carrera Table 9/10 normalization requires one reference E")
    return {"a": a, "b": b, "E_ref": float(np.mean(E_values))}


def _report_spec(case, problem_definition, model_bridge, u):
    x0 = float(u.x_start)
    x1 = float(u.x_end)
    length = x1 - x0

    if length <= 0.0:
        raise ValueError("solution longitudinal domain must have positive length")

    ref = _double_t_reference_data(model_bridge, x0)
    a = ref["a"]
    b = ref["b"]
    E_ref = ref["E_ref"]

    amplitude = float(problem_definition.problem_options.get("amplitude", 1.0))
    if amplitude == 0.0:
        raise ValueError("paper-style normalization requires non-zero amplitude")

    l_over_a = length / a
    problem_type = str(problem_definition.problem_type)

    if problem_type in (
        "carrera_bending_halfwave",
        "carrera_bending_bottom_surface_halfwave",
        "surface_halfwave_transverse_supported",
    ):
        p0 = (
            -amplitude
            if problem_type == "surface_halfwave_transverse_supported"
            else amplitude
        )

        factor = (
            (math.pi ** 4) / 12.0
            * (a ** 3) / (length ** 4)
            * E_ref / p0
        )

        if math.isclose(l_over_a, 10.0, rel_tol=1.0e-9, abs_tol=1.0e-9):
            scales = {"ux": 10.0, "uy": 1.0e3, "uz": 1.0e2}
            headers = ("10 |u_x*|", "10^3 |u_y*|", "10^2 u_z*")
        elif math.isclose(l_over_a, 100.0, rel_tol=1.0e-9, abs_tol=1.0e-9):
            scales = {"ux": 10.0, "uy": 1.0e5, "uz": 1.0e3}
            headers = ("10 |u_x*|", "10^5 |u_y*|", "10^3 u_z*")
        else:
            raise ValueError(
                f"Table 9 display supports L/a=10 or 100, got {l_over_a:g}"
            )

        return {
            "table": 9,
            "title": "TABLE 9 - CSF-CUF",
            "factor": factor,
            "scales": scales,
            "headers": headers,
            "operations": {
                "ux": "max",
                "uy": "max_abs",
                "uz": "max",
            },
        }

    if problem_type in ("torsion_halfwave_transverse_supported", "carrera_torsion_halfwave"):
        factor = (
            (math.pi ** 4) / 12.0
            * (a ** 3) * b / (length ** 4)
            * E_ref / amplitude
        )

        return {
            "table": 10,
            "title": "TABLE 10 - CSF-CUF",
            "factor": factor,
            "scales": {
                "ux": 10.0,
                "uy": 10.0,
                "uz": 1.0e2,
            },
            "headers": (
                "10 |u_x*|",
                "10 |u_y*|",
                "10^2 u_z*",
            ),
            "operations": {
                "ux": "max_abs",
                "uy": "max_abs",
                "uz": "max",
            },
        }

    raise ValueError(
        "paper-style displacement report is not defined for "
        f"problem.type={problem_type!r}"
    )


# ============================================================================
# Exact transverse extrema for solved nodal-domain polynomial checkpoints
# ============================================================================
# For a persisted L9/Q9 solved field the displacement on each rectangular
# domain is a polynomial with degrees <= 2 in y and <= 2 in z. Its extrema on
# that rectangle are among its corners, its one-dimensional edge stationary
# points, and its interior stationary points. We examine all of them instead of
# repeatedly sampling thousands of points and invoking scipy.optimize.minimize.
# The standard generic postprocessing path is unchanged for other field types.


def _affine_power_matrix(center: float, half_width: float, degree_count: int):
    """Monomial substitution y=center+half_width*t, as a coefficient matrix."""
    from math import comb

    mat = np.zeros((degree_count, degree_count), dtype=float)
    for p in range(degree_count):
        for j in range(p + 1):
            mat[p, j] = comb(p, j) * center ** (p - j) * half_width ** j
    return mat


def _rectangle_biquadratic_candidates(c):
    """Stationary/corner candidates for f(t,s), (t,s) in [-1,1]^2.

    c[p,q] multiplies t**p * s**q. Only the degree-(2,2) case is admitted.
    Interior stationary solutions are reduced to a one-variable polynomial of
    degree at most five. This is NOT a grid approximation.
    """
    from numpy.polynomial import Polynomial

    candidates = [(-1., -1.), (-1., 1.), (1., -1.), (1., 1.)]

    # Edges t=constant; the restriction is quadratic in s.
    for t in (-1., 1.):
        edge = np.einsum('p,pq->q', t ** np.arange(c.shape[0]), c)
        if edge.size >= 3 and edge[2] != 0.:
            s = -edge[1] / (2. * edge[2])
            if np.isfinite(s) and -1. <= s <= 1.:
                candidates.append((t, float(s)))

    # Edges s=constant; the restriction is quadratic in t.
    for s in (-1., 1.):
        edge = np.einsum('q,pq->p', s ** np.arange(c.shape[1]), c)
        if edge.size >= 3 and edge[2] != 0.:
            t = -edge[1] / (2. * edge[2])
            if np.isfinite(t) and -1. <= t <= 1.:
                candidates.append((float(t), s))

    # Write f(t,s)=a0(s)+a1(s)t+a2(s)t^2.
    # f_t=0 -> t=-a1/(2*a2), assuming a2 != 0.
    # Substitution in f_s=0 gives the quintic resultant
    #   4 a2^2 a0' - 2 a1 a1' a2 + a2' a1^2 = 0.
    # If a2 is identically zero, f is affine in t, and all extrema are
    # attained on the already-checked t=+-1 edges.
    a0 = Polynomial(c[0])
    a1 = Polynomial(c[1]) if c.shape[0] > 1 else Polynomial([0.])
    a2 = Polynomial(c[2]) if c.shape[0] > 2 else Polynomial([0.])
    if np.any(a2.coef != 0.):
        result = (4. * a2*a2*a0.deriv()
                  - 2. * a1*a1.deriv()*a2
                  + a2.deriv()*a1*a1).trim(tol=0.)
        if result.degree() > 0:
            for root in result.roots():
                if abs(root.imag) > 1.e-9 * max(1., abs(root.real)):
                    continue
                s = float(root.real)
                if not (-1. - 1.e-10 <= s <= 1. + 1.e-10):
                    continue
                denom = 2. * a2(s)
                if denom == 0.:
                    # Singular elimination point. In this degenerate case a
                    # maximum is also attained on a rectangle boundary.
                    continue
                t = float(-a1(s) / denom)
                if np.isfinite(t) and -1. - 1.e-10 <= t <= 1. + 1.e-10:
                    candidates.append((float(np.clip(t, -1., 1.)),
                                       float(np.clip(s, -1., 1.))))

    return candidates



def _static_transverse_polynomial_extrema(u, model_bridge, x: float, spec):
    """Extrema for a static, GLOBAL low-degree Maclaurin polynomial.

    This is distinct from the L9/Q9 domain-wise representation.  The same
    polynomial covers all physical CSF polygons.  A polynomial with degree
    at most two in each transverse coordinate admits the exact stationary-
    point search on each rectangular CSF polygon, regardless of polygon count.
    Higher Maclaurin orders retain the established generic optimizer.
    """
    field = _compiled_field_for_postprocessing(u)
    transverse = getattr(field, '_transverse_power_coefficients', None)
    amplitudes = getattr(field, '_element_coefficients', None)
    if transverse is None or amplitudes is None:
        return None
    if not callable(getattr(field, '_element_index', None)):
        return None
    if not callable(getattr(field, '_longitudinal_values_and_derivatives', None)):
        return None

    domains = tuple(d for d in model_bridge.section_provider.domains(float(x))
                    if not _is_void_domain(d))
    if (not domains or any(getattr(d, "excluded_vertices", ()) for d in domains)
            or not all(_is_axis_aligned_rectangle(d) for d in domains)):
        return None

    element = field._element_index(float(x))
    xlo = float(field._element_x_starts[element])
    xhi = float(field._element_x_ends[element])
    xi = 2. * (float(x) - xlo) / (xhi - xlo) - 1.
    longitudinal, _ = field._longitudinal_values_and_derivatives(xi)
    a = np.tensordot(longitudinal, amplitudes[element], axes=(0, 0))
    # Global coefficients C[p,q,i] for u_i(x,y,z) = sum C[p,q,i]*y**p*z**q.
    c_global = np.tensordot(transverse, a, axes=(0, 0))
    if c_global.ndim != 3 or c_global.shape[-1] != 3:
        return None
    if not np.all(np.isfinite(c_global)):
        return None

    # Safely discard EXACT trailing zeros only (e.g. padded power arrays).
    nonzero_y = np.flatnonzero(np.any(c_global != 0., axis=(1, 2)))
    nonzero_z = np.flatnonzero(np.any(c_global != 0., axis=(0, 2)))
    ny = int(nonzero_y[-1] + 1) if nonzero_y.size else 1
    nz = int(nonzero_z[-1] + 1) if nonzero_z.size else 1
    if ny > 3 or nz > 3:
        return None
    c_global = c_global[:ny, :nz]

    best = {name: None for name in ('ux', 'uy', 'uz')}
    component_map = ((2, -1.), (1, 1.), (0, 1.))
    for domain in domains:
        ylo, yhi, zlo, zhi = _domain_bounds(domain)
        cy, cz = (ylo + yhi) / 2., (zlo + zhi) / 2.
        hy, hz = (yhi - ylo) / 2., (zhi - zlo) / 2.
        if hy <= 0. or hz <= 0.:
            return None
        ty = _affine_power_matrix(cy, hy, ny)
        tz = _affine_power_matrix(cz, hz, nz)
        for name, (index, paper_sign) in zip(best, component_map):
            c = paper_sign * (ty.T @ c_global[:, :, index] @ tz)
            if not np.all(np.isfinite(c)):
                return None
            try:
                candidates = _rectangle_biquadratic_candidates(c)
            except (FloatingPointError, np.linalg.LinAlgError):
                return None
            for t, r in candidates:
                signed = float(np.polynomial.polynomial.polyval2d(t, r, c))
                score = _criterion_score(signed, spec['operations'][name])
                if best[name] is None or score > best[name][0]:
                    best[name] = (score, signed, cy + hy*t, cz + hz*r)

    rows = {}
    for name in best:
        item = best[name]
        if item is None:
            return None
        _, signed, y, z = item
        rows[name] = {
            'component': name[1:],
            'operation': spec['operations'][name],
            'value': _reported_value(signed, spec['operations'][name]),
            'signed_value': float(signed),
            'x': float(x),
            'y': float(y),
            'z': float(z),
        }
        rows[name]['scaled_value'] = (
            spec['scales'][name] * spec['factor'] * float(rows[name]['value'])
        )
    return rows


def _saved_domain_indices(saved_vertices, section_domains):
    """Map CSF domain order to persisted coefficient order by exact geometry.

    Return None if a polygon cannot be matched uniquely.  A different ordering
    must NOT make the field from polygon k be evaluated over another polygon.
    Vertices may be cyclically permuted or oriented differently.
    """
    if len(saved_vertices) != len(section_domains):
        return None
    if not len(saved_vertices):
        return None

    def canonical(polygon):
        coords = np.asarray(polygon, dtype=float)
        if coords.ndim != 2 or coords.shape[1] != 2:
            return None
        if not np.all(np.isfinite(coords)):
            return None
        return coords[np.lexsort((coords[:, 1], coords[:, 0]))]

    persisted = [canonical(p) for p in saved_vertices]
    physical = [canonical(d.vertices) for d in section_domains]
    if any(v is None for v in persisted + physical):
        return None
    scale = max(1.0, *(float(np.max(np.abs(v))) for v in persisted + physical))
    tol = 1.e-9 * scale
    used = set()
    indices = []
    for polygon in physical:
        matches = [k for k, saved in enumerate(persisted)
                   if k not in used and saved.shape == polygon.shape
                   and np.allclose(saved, polygon, rtol=0., atol=tol)]
        if len(matches) != 1:
            return None  # missing/ambiguous polygon: never guess the mapping
        indices.append(matches[0])
        used.add(matches[0])
    return tuple(indices)


def _quad_weights(alpha: float, beta: float) -> np.ndarray:
    """Bilinear Q4 map with the checkpoint's ordered corner convention."""
    return .25 * np.asarray([
        (1. - alpha) * (1. - beta),
        (1. + alpha) * (1. - beta),
        (1. + alpha) * (1. + beta),
        (1. - alpha) * (1. + beta),
    ])


def _quad_regular(vertices: np.ndarray) -> bool:
    """Reject degenerate/folded isoparametric quadrilaterals."""
    vv = np.asarray(vertices, dtype=float)
    if vv.shape != (4, 2) or not np.isfinite(vv).all():
        return False
    length_scale = max(float(np.max(np.ptp(vv, axis=0))), 1e-8)
    determinants = []
    for a, b in ((-1., -1.), (1., -1.), (1., 1.), (-1., 1.), (0., 0.)):
        da = .25 * np.asarray([-(1.-b), 1.-b, 1.+b, -(1.+b)]) @ vv
        db = .25 * np.asarray([-(1.-a), -(1.+a), 1.+a, 1.-a]) @ vv
        determinants.append(float(da[0] * db[1] - da[1] * db[0]))
    d = np.asarray(determinants)
    return bool((np.all(d > 1e-13 * length_scale**2) or
                 np.all(d < -1e-13 * length_scale**2)))


def _exact_moving_natural_section_extrema(u, model_bridge, x: float, spec):
    """Exact biquadratic extrema for CUF v5 moving-domain checkpoints.

    The saved physical displacement is a polynomial in each domain's natural
    (alpha, beta) coordinates.  On a regular Q4 domain the map from the square
    [-1,1]^2 onto the physical quadrilateral is one-to-one, so searching the
    natural square captures *all* displacement extrema in the physical domain.
    No 25x25 grid, generic domain assumptions, or scipy.optimize calls.
    """
    field = _compiled_field_for_postprocessing(u)
    nodal = getattr(field, '_solved_nodal_domain_natural_coefficients', None)
    if nodal is None or not callable(getattr(field, 'domain_vertices_at', None)):
        return None
    if (nodal.ndim != 6 or nodal.shape[3] < 1 or nodal.shape[4] < 1 or
            nodal.shape[3] > 3 or nodal.shape[4] > 3 or nodal.shape[-1] != 3):
        return None

    x = float(x)
    vertices = np.asarray(field.domain_vertices_at(x), dtype=float)
    if vertices.shape != (nodal.shape[2], 4, 2):
        return None
    physical = tuple(model_bridge.section_provider.domains(x))
    if len(physical) != len(vertices):
        return None
    indices = _saved_domain_indices(vertices, physical)
    if indices is None:
        return None

    element = field._element_index(x)
    a = float(field._element_x_starts[element])
    b = float(field._element_x_ends[element])
    xi = 2. * (x-a)/(b-a) - 1.
    shape, _ = field._longitudinal_values_and_derivatives(xi)
    contracted = np.einsum('a,akpqi->kpqi', shape, nodal[element], optimize=False)
    best = {name: None for name in ('ux', 'uy', 'uz')}
    component_map = ((2, -1.), (1, 1.), (0, 1.))

    for domain, k in zip(physical, indices):
        if _is_void_domain(domain):
            continue
        if getattr(domain, "excluded_vertices", ()):
            return None
        quad = vertices[k]
        if not _quad_regular(quad):
            return None
        for name, (component, paper_sign) in zip(best, component_map):
            c = paper_sign * contracted[k, :, :, component]
            if not np.all(np.isfinite(c)):
                return None
            try:
                candidates = _rectangle_biquadratic_candidates(c)
            except (FloatingPointError, np.linalg.LinAlgError):
                return None
            for alpha, beta in candidates:
                value = float(np.polynomial.polynomial.polyval2d(alpha, beta, c))
                score = _criterion_score(value, spec['operations'][name])
                previous = best[name]
                if previous is None or score > previous[0]:
                    y, z = _quad_weights(alpha, beta) @ quad
                    best[name] = (score, value, float(y), float(z))

    rows = {}
    for name in best:
        result = best[name]
        if result is None:
            return None
        _, signed, y, z = result
        rows[name] = {
            'component': name[1:],
            'operation': spec['operations'][name],
            'value': _reported_value(signed, spec['operations'][name]),
            'signed_value': float(signed),
            'x': x,
            'y': y,
            'z': z,
        }
        rows[name]['scaled_value'] = (
            spec['scales'][name] * spec['factor'] * float(rows[name]['value'])
        )
    return rows


def _exact_fallback_reason(u, model_bridge, x):
    """Diagnose the common reasons for falling back to slow sampling."""
    u = _compiled_field_for_postprocessing(u)
    nodal = getattr(u, '_solved_nodal_domain_power_coefficients', None)
    vertices = getattr(u, '_solved_domain_vertices', None)
    if nodal is None or vertices is None:
        moving = getattr(u, '_solved_nodal_domain_natural_coefficients', None)
        if moving is not None:
            if (moving.ndim != 6 or moving.shape[-1] != 3 or
                    moving.shape[3] > 3 or moving.shape[4] > 3):
                return f'v5 natural polynomial has unsupported shape {moving.shape}'
            at_x = getattr(u, 'domain_vertices_at', None)
            if not callable(at_x):
                return 'v5 field does not provide domain_vertices_at(x)'
            vertices_at_x = np.asarray(at_x(float(x)), dtype=float)
            domains = tuple(model_bridge.section_provider.domains(float(x)))
            if len(domains) != len(vertices_at_x):
                return (f'v5 checkpoint has {len(vertices_at_x)} domains '
                        f'but current CSF model has {len(domains)} domains at x={x:g}')
            indices = _saved_domain_indices(vertices_at_x, domains)
            if indices is None:
                return (f'v5 checkpoint polygons do not match the current '
                        f'CSF domains at x={x:g}')
            invalid = [k+1 for k in indices if not _quad_regular(vertices_at_x[k])]
            if invalid:
                return (f'v5 checkpoint has degenerate or folded quadrilaterals '
                        f'at x={x:g}: {invalid[:8]}')
            return 'v5 numerical failure while finding natural-polynomial extrema'
        return ('the solution has neither a v4 physical-domain nor a v5 '
                'natural-domain solved polynomial checkpoint representation')
    if not callable(getattr(u, '_element_index', None)):
        return 'the field does not expose a compatible longitudinal element evaluator'
    if nodal.ndim != 6 or nodal.shape[3] > 3 or nodal.shape[4] > 3 or nodal.shape[-1] != 3:
        return f'polynomial coefficients have unsupported shape {nodal.shape}'
    domains = tuple(model_bridge.section_provider.domains(float(x)))
    if len(vertices) != len(domains):
        return f'checkpoint has {len(vertices)} polygons but CSF model has {len(domains)} at x={x:g}'
    not_rect = [k + 1 for k, d in enumerate(domains) if not _is_axis_aligned_rectangle(d)]
    if not_rect:
        return f'non-axis-aligned/irregular polygons at x={x:g}: {not_rect[:8]}'
    if _saved_domain_indices(vertices, domains) is None:
        return f'CSF physical polygons do not match checkpoint polygons at x={x:g}'
    return 'numerical issue while finding polynomial stationary points'


def _exact_nodal_section_extrema(u, model_bridge, x: float, spec):
    """Return exact domain-polynomial extrema, or None for generic fallback.

    This is restricted to v4 solved-domain displacement fields with polynomial
    degrees <=2 in EACH transverse coordinate and rectangular matched domains.
    No grid resolution or number of domains is assumed.
    """
    u = _compiled_field_for_postprocessing(u)
    nodal = getattr(u, '_solved_nodal_domain_power_coefficients', None)
    vertices = getattr(u, '_solved_domain_vertices', None)
    if nodal is None or vertices is None or not callable(getattr(u, '_element_index', None)):
        return None
    if nodal.ndim != 6 or nodal.shape[3] > 3 or nodal.shape[4] > 3 or nodal.shape[-1] != 3:
        return None

    domains = tuple(model_bridge.section_provider.domains(float(x)))
    if not domains:
        return None
    domain_indices = _saved_domain_indices(vertices, domains)
    if domain_indices is None:
        return None
    if not all(_is_axis_aligned_rectangle(domain) for domain in domains):
        return None

    element = u._element_index(float(x))
    start = float(u._element_x_starts[element])
    end = float(u._element_x_ends[element])
    xi = 2. * (float(x)-start)/(end-start) - 1.
    shape_matrix = u._longitudinal_shape_coefficients
    shape = shape_matrix @ np.power(xi, np.arange(shape_matrix.shape[1]))
    # C[k,p,q,i] = sum_a N_a(x) U[e,a,k,p,q,i]
    contracted = np.einsum('a,akpqi->kpqi', shape, nodal[element], optimize=False)
    best = {name: None for name in ('ux', 'uy', 'uz')}
    component_map = ((2, -1.), (1, 1.), (0, 1.))

    for k, domain in enumerate(domains):
        if _is_void_domain(domain):
            continue
        if getattr(domain, "excluded_vertices", ()):
            return None
        ylo, yhi, zlo, zhi = _domain_bounds(domain)
        cy, cz = (ylo+yhi)/2., (zlo+zhi)/2.
        hy, hz = (yhi-ylo)/2., (zhi-zlo)/2.
        if hy <= 0. or hz <= 0.:
            return None
        ty = _affine_power_matrix(cy, hy, contracted.shape[1])
        tz = _affine_power_matrix(cz, hz, contracted.shape[2])

        for name, (index, paper_sign) in zip(best, component_map):
            # Affine substitution, using local normalized coordinates to keep
            # root-finding well conditioned even with dimensional y and z.
            c = paper_sign * (ty.T @ contracted[domain_indices[k], :, :, index] @ tz)
            if not np.all(np.isfinite(c)):
                return None  # generic fallback for pathological coefficients
            operation = spec['operations'][name]
            try:
                candidates = _rectangle_biquadratic_candidates(c)
            except (np.linalg.LinAlgError, FloatingPointError):
                return None  # retain generic numerical search as fallback
            for t, s in candidates:
                value = float(np.polynomial.polynomial.polyval2d(t, s, c))
                score = _criterion_score(value, operation)
                previous = best[name]
                if previous is None or score > previous[0]:
                    best[name] = (score, value, cy + hy*t, cz + hz*s)

    rows = {}
    for name in best:
        result = best[name]
        if result is None:
            return None
        _, signed, y, z = result
        rows[name] = {
            'component': name[1:],
            'operation': spec['operations'][name],
            'value': _reported_value(signed, spec['operations'][name]),
            'signed_value': float(signed),
            'x': float(x),
            'y': float(y),
            'z': float(z),
        }
        rows[name]['scaled_value'] = (
            spec['scales'][name] * spec['factor'] * float(rows[name]['value'])
        )
    return rows


def _section_extrema(u, model_bridge, x: float, spec):
    # Exact domain-wise extrema avoid 25x25 sampling and thousands of
    # minimizations. For non-nodal/non-rectangular cases, preserve the original.
    moving = _exact_moving_natural_section_extrema(u, model_bridge, float(x), spec)
    if moving is not None:
        if __import__('os').environ.get('CSF_CARRERA_TRACE') == '1' and not getattr(_section_extrema, '_reported_exact', False):
            print('[Carrera] Displacement extrema: polynomial search', flush=True)
            _section_extrema._reported_exact = True
        return moving
    exact = _exact_nodal_section_extrema(u, model_bridge, float(x), spec)
    if exact is not None:
        if __import__('os').environ.get('CSF_CARRERA_TRACE') == '1' and not getattr(_section_extrema, '_reported_exact', False):
            print('[Carrera] Displacement extrema: polynomial search', flush=True)
            _section_extrema._reported_exact = True
        return exact
    static_exact = _static_transverse_polynomial_extrema(u, model_bridge, float(x), spec)
    if static_exact is not None:
        if __import__('os').environ.get('CSF_CARRERA_TRACE') == '1' and not getattr(_section_extrema, '_reported_exact', False):
            print('[Carrera] Displacement extrema: polynomial search', flush=True)
            _section_extrema._reported_exact = True
        return static_exact

    # The historic three-polygon Maclaurin benchmark has one GLOBAL static
    # polynomial, not a persisted nodal-domain polynomial.  Use the exact
    # low-degree search where applicable and retain numerical optimization for
    # higher Maclaurin orders.  FAST_ONLY guards accidental slow fallback for
    # domain-wise v4/v5 fields; it does not reject the original Maclaurin case.
    import os
    field = _compiled_field_for_postprocessing(u)
    is_static_maclaurin = getattr(field, '_transverse_power_coefficients', None) is not None
    if is_static_maclaurin:
        if os.environ.get('CSF_CARRERA_TRACE') == '1' and not getattr(_section_extrema, '_reported_static_generic', False):
            print('[Carrera] Displacement extrema: numerical search', flush=True)
            _section_extrema._reported_static_generic = True
    elif (os.environ.get('CSF_CARRERA_TRACE') == '1' or
          os.environ.get('CSF_CARRERA_FAST_ONLY') == '1'):
        reason = _exact_fallback_reason(u, model_bridge, float(x))
        message = f'Carrera polynomial search unavailable at x={x:g}: {reason}'
        if os.environ.get('CSF_CARRERA_FAST_ONLY') == '1':
            raise RuntimeError(message + '. Numerical search is available when CSF_CARRERA_FAST_ONLY is unset.')
        if not getattr(_section_extrema, '_reported_fallback', False):
            print('[Carrera] ' + message + '; using numerical search', flush=True)
            _section_extrema._reported_fallback = True

    rows = {}
    x = float(x)

    u_at_x = None
    if callable(getattr(u, "section_evaluator", None)):
        u_at_x = fast_section_evaluator(u, x)

    # Same fixed-x idea used by the lightweight post-processor, but the full
    # Carrera extrema search is preserved. Geometry and vector field values are
    # shared by ux, uy and uz instead of being rebuilt three times.
    evaluation_cache = _SectionEvaluationCache(
        u=u,
        x=x,
        u_at_x=u_at_x,
    )
    prepared_domains = _prepare_section_domains(
        model_bridge.section_provider,
        x,
        25,
    )

    for component in ("ux", "uy", "uz"):
        short = component[1:]
        row = section_displacement_extremum(
            u=u,
            section_provider=model_bridge.section_provider,
            x=x,
            component=short,
            operation=spec["operations"][component],
            u_at_x=u_at_x,
            _evaluation_cache=evaluation_cache,
            _prepared_domains=prepared_domains,
        )
        row["scaled_value"] = (
            spec["scales"][component]
            * spec["factor"]
            * float(row["value"])
        )
        rows[component] = row

    return rows


def _global_extrema(u, model_bridge, case, spec, section_cache=None):
    sample_count = max(3, int(case.sampling.displacement_samples))
    xs = np.linspace(float(u.x_start), float(u.x_end), sample_count)

    global_rows = {component: None for component in ("ux", "uy", "uz")}

    for x in xs:
        x = float(x)
        section = _section_extrema(u, model_bridge, x, spec)
        if section_cache is not None:
            section_cache[x] = section

        for component, row in section.items():
            operation = spec["operations"][component]
            score = _criterion_score(row["signed_value"], operation)

            previous = global_rows[component]
            if previous is None:
                global_rows[component] = row
                continue

            previous_score = _criterion_score(
                previous["signed_value"],
                operation,
            )

            if score > previous_score:
                global_rows[component] = row

    return global_rows


def _format_report_text(*, u, model_bridge, case, spec):
    sections = tuple(float(value) for value in case.sampling.stations)
    if not sections:
        raise ValueError("sampling.stations must not be empty")

    for value in sections:
        if value < 0.0 or value > 1.0:
            raise ValueError("sampling.stations values must lie in [0,1]")

    section_cache = {}
    global_rows = _global_extrema(
        u,
        model_bridge,
        case,
        spec,
        section_cache=section_cache,
    )

    lines = []
    lines.append(spec["title"])
    lines.append("=" * len(spec["title"]))
    lines.append("")
    lines.append("WARNING: Carrera normalization uses the Young's modulus E")
    lines.append("of the initial section as a fixed reference.")
    lines.append("This normalization is intended for constant E and is not")
    lines.append("applicable to longitudinally varying E.")
    lines.append("Use the dimensional displacement report instead.")
    lines.append("")

    lines.append("GLOBAL MAXIMUM DISPLACEMENTS - PAPER FORMAT")
    lines.append("-------------------------------------------")
    lines.append(
        f"{'model':<12}"
        f"{spec['headers'][0]:>18}"
        f"{spec['headers'][1]:>20}"
        f"{spec['headers'][2]:>18}"
    )
    lines.append(
        f"{'CSF-CUF':<12}"
        f"{global_rows['ux']['scaled_value']:>18.6f}"
        f"{global_rows['uy']['scaled_value']:>20.6f}"
        f"{global_rows['uz']['scaled_value']:>18.6f}"
    )

    lines.append("")
    lines.append("LOCATIONS OF GLOBAL MAXIMA")
    lines.append("---------------------------")
    lines.append(
        f"{'component':<12}{'criterion':<14}"
        f"{'x':>12}{'y':>12}{'z':>12}"
    )

    for component in ("ux", "uy", "uz"):
        row = global_rows[component]
        lines.append(
            f"{component:<12}"
            f"{spec['operations'][component]:<14}"
            f"{row['x']:>12.3f}"
            f"{row['y']:>12.3f}"
            f"{row['z']:>12.3f}"
        )

    lines.append("")
    lines.append("COMMANDED SECTIONS")
    lines.append("------------------")
    lines.append(
        "x/L = " + ", ".join(f"{value:.3f}" for value in sections)
    )

    length = float(u.x_end - u.x_start)

    for fraction in sections:
        x = float(u.x_start + fraction * length)
        rows = section_cache.get(x)
        if rows is None:
            rows = _section_extrema(u, model_bridge, x, spec)

        lines.append("")
        lines.append(
            f"SECTION x/L = {fraction:.3f}   x = {x:.3f}"
        )
        lines.append("-" * 54)
        lines.append(
            f"{'component':<12}{'criterion':<14}"
            f"{'scaled displacement':>20}"
            f"{'y':>12}{'z':>12}"
        )

        for component in ("ux", "uy", "uz"):
            row = rows[component]
            lines.append(
                f"{component:<12}"
                f"{spec['operations'][component]:<14}"
                f"{row['scaled_value']:>20.6f}"
                f"{row['y']:>12.3f}"
                f"{row['z']:>12.3f}"
            )

    return "\n".join(lines) + "\n"


def _field_for_carrera_report(u, case, *, equilibration_iterations=None):
    """Use an equivalent saved polynomial field if the live facade hides it.

    This is deliberately defensive: never adopt an on-disk checkpoint without
    checking its longitudinal range and comparing actual displacement values
    against the just-solved object.  Incompatible or stale files raise an error
    instead of silently reporting data from another solution.
    """
    compiled = _compiled_field_for_postprocessing(u)
    # Always reuse an in-memory compiled evaluator, including the original
    # Maclaurin checkpoint representation (v1), not only the L9 v4/v5 fields.
    if compiled is not u:
        return compiled
    if (getattr(compiled, '_transverse_power_coefficients', None) is not None or
            getattr(compiled, '_solved_nodal_domain_power_coefficients', None) is not None or
            getattr(compiled, '_solved_nodal_domain_natural_coefficients', None) is not None):
        return compiled

    case_name = str(case.name).strip()
    if not case_name or case_name != Path(case_name).name:
        raise ValueError(f'Cannot locate checkpoint: invalid case.name={case_name!r}')

    if equilibration_iterations is not None:
        name = f'{case_name}_eq{int(equilibration_iterations)}.cuf.npz'
    elif getattr(getattr(case.solver, 'equilibration', None), 'is_sweep', False):
        raise RuntimeError(
            'Carrera needs the current sweep iteration to select its saved checkpoint. '
            'Use an output adapter that accepts equilibration_iterations or '
            'run the report from an explicit checkpoint.'
        )
    else:
        name = f'{case_name}.cuf.npz'

    checkpoint = Path(case.output_dir) / name
    if not checkpoint.is_file():
        # Preserve normal generic support for old field representations, but
        # reject a missing checkpoint when strict polynomial mode is requested.
        import os
        if os.environ.get('CSF_CARRERA_FAST_ONLY') == '1':
            raise RuntimeError(
                f'Carrera cannot find a polynomial field in the live solution or '
                f'the expected checkpoint {checkpoint}. '
                'The CUF solution is not necessarily invalid.'
            )
        return u

    from csf.cuf.solver.compiled_field import CompiledDisplacementField
    field = CompiledDisplacementField.load(checkpoint)
    has_v4 = getattr(field, '_solved_nodal_domain_power_coefficients', None) is not None
    has_v5 = getattr(field, '_solved_nodal_domain_natural_coefficients', None) is not None
    if not (has_v4 or has_v5):
        if __import__('os').environ.get('CSF_CARRERA_FAST_ONLY') == '1':
            raise RuntimeError(
                f'Carrera checkpoint {checkpoint} has no supported solved-domain '
                f'polynomial coefficients (v4 or v5). NPZ fields must be inspected.'
            )
        return u

    if not (np.isclose(float(field.x_start), float(u.x_start), rtol=0., atol=1e-10)
            and np.isclose(float(field.x_end), float(u.x_end), rtol=0., atol=1e-10)):
        raise RuntimeError(f'Carrera checkpoint {checkpoint} has a different x range')

    verts = np.asarray(field.domain_vertices_at(float(field.x_start)), dtype=float)
    if verts.ndim != 3 or verts.shape[2] != 2 or not len(verts):
        raise RuntimeError(f'Carrera checkpoint {checkpoint} has invalid domain vertices')
    # Interior points of representative convex quadrilateral domains.
    indices = sorted({0, len(verts) // 2, len(verts) - 1})
    x0, x1 = float(field.x_start), float(field.x_end)
    samples = []
    for fraction in (0.17, 0.5, 0.83):
        x = x0 + fraction * (x1 - x0)
        for k in indices:
            vx = np.asarray(field.domain_vertices_at(x), dtype=float)
            y, z = np.mean(vx[k], axis=0)
            samples.append((x, float(y), float(z)))

    original = np.asarray([u(x, y, z) for x, y, z in samples], dtype=float)
    persisted = np.asarray([field(x, y, z) for x, y, z in samples], dtype=float)
    if original.shape != persisted.shape or original.shape != (len(samples), 3):
        raise RuntimeError('Carrera checkpoint comparison returned unexpected displacement dimensions')
    if not (np.all(np.isfinite(original)) and np.all(np.isfinite(persisted))):
        raise RuntimeError('Carrera checkpoint comparison contains non-finite displacement')
    max_error = float(np.max(np.abs(original - persisted)))
    magnitude = max(float(np.max(np.abs(original))), float(np.max(np.abs(persisted))))
    limit = 1e-12 * max(1., magnitude)
    if max_error > limit:
        raise RuntimeError(
            f'Carrera refuses checkpoint {checkpoint}: displacement mismatch '
            f'{max_error:.3e} exceeds {limit:.3e}. '
            'Do not use a checkpoint from a different CUF solution.'
        )
    print(f'[Carrera] verified saved polynomial field: {checkpoint.name}; '
          f'max displacement difference={max_error:.3e}', flush=True)
    return field


def write_outputs(u, model_bridge, case, problem_definition, *, equilibration_iterations=None):
    """
    Post-process a solved CUF displacement field.

    Postprocessing uses the solved field u(x,y,z) and section geometry.
    For compiled solved-domain checkpoints, a displacement-only fixed-x
    acceleration reads their persisted polynomial coefficients. The CUF
    solver, algebraic DOFs, basis construction, and checkpoint are unchanged.
    """
    if not callable(u):
        raise TypeError("u must be the callable solved displacement field")

    if not hasattr(u, "x_start") or not hasattr(u, "x_end"):
        raise TypeError("u must expose x_start and x_end")

    output_dir = Path(case.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    post_field = _field_for_carrera_report(
        u, case, equilibration_iterations=equilibration_iterations,
    )
    spec = _report_spec(case, problem_definition, model_bridge, post_field)
    text = _format_report_text(
        u=post_field,
        model_bridge=model_bridge,
        case=case,
        spec=spec,
    )

    # Keep one report for each KKT equilibration attempt, just like post.py.
    # The traditional filename is retained for single-run calls.
    filename = f"table{spec['table']}_style"
    if equilibration_iterations is not None:
        filename += f"_eq{int(equilibration_iterations)}"
    path = output_dir / f"{filename}.txt"
    path.write_text(text, encoding="utf-8")

    return (path,)
