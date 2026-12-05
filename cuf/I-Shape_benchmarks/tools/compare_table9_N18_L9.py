#!/usr/bin/env python3
"""Compare a prismatic CSF-CUF v4 L9 checkpoint with Table 9, N=18.

Reference: carrera_giunta_tables_9_10.txt (CSF-CUF results, not original
published paper values). The normalization and component mapping follow
validation/carrera_post.py in refined_beam_theories_tables_9_10.

The checkpoint contains displacements, not material/loading metadata.
E and traction amplitude must correspond to the solved physical model.
Only the static solved-field v4 checkpoint schema is supported here.
"""
from pathlib import Path
import argparse
import math
import re
import numpy as np
from numpy.polynomial import polynomial as poly
from scipy.optimize import minimize


def read_table9_n18(path):
    text = Path(path).read_text(encoding="utf-8")
    match = re.search(
        r"(?ms)^\s*TABLE\s+9\b.*?(?=^\s*TABLE\s+10\b|\Z)", text
    )
    if not match:
        raise ValueError("TABLE 9 not found in reference file")
    rows = [line.split() for line in match.group().splitlines()
            if re.match(r"^\s*18\s+", line)]
    if len(rows) != 1 or len(rows[0]) != 4:
        raise ValueError("Expected exactly one Table 9 row for N=18")
    return np.array([float(v) for v in rows[0][1:]])


def transform(center, half, n):
    """Physical power coefficients -> normalized rectangle coordinates."""
    return np.array([
        [math.comb(j, i) * center**(j-i) * half**i if j >= i else 0.0
         for j in range(n)]
        for i in range(n)
    ])


def extrema(checkpoint, stations=201, grid=25, candidates=32):
    with np.load(checkpoint, allow_pickle=False) as data:
        if not {"solved_domain_vertices",
                "solved_nodal_domain_power_coefficients"}.issubset(data.files):
            raise ValueError("This tool requires a static solved-field v4 checkpoint")
        v = data["solved_domain_vertices"]
        C = data["solved_nodal_domain_power_coefficients"]
        starts = data["element_x_starts"]
        ends = data["element_x_ends"]
        shape = data["longitudinal_shape_coefficients"]
    if v.shape != (9, 4, 2) or C.shape[2:] != (9, 3, 3, 3):
        raise ValueError("Expected nine rectangular biquadratic L9 domains")
    bounds = np.stack([v.min(axis=1), v.max(axis=1)], axis=1)
    centers = bounds.mean(axis=1)
    halves = (bounds[:, 1] - bounds[:, 0]) / 2
    if np.any(halves <= 0):
        raise ValueError("Degenerate domain")
    # Verify exact benchmark outline and rectangular partition.
    width = np.ptp(v[..., 0])
    height = np.ptp(v[..., 1])
    area = np.sum(4 * halves[:, 0] * halves[:, 1])
    L = float(ends[-1] - starts[0])
    if not np.allclose([width, height, area, L],
                       [200/3, 150, 17500/3, 1000], rtol=1e-10, atol=1e-8):
        raise ValueError(f"Geometry differs from the benchmark: "
                         f"width={width}, height={height}, area={area}, L={L}")
    for k in range(len(v)):
        corners = np.array([[y, z] for y in bounds[k, :, 0]
                            for z in bounds[k, :, 1]])
        if not all(np.any(np.all(np.isclose(v[k], p, atol=1e-9, rtol=0),
                                 axis=1)) for p in corners):
            raise ValueError(f"Domain {k+1} is not rectangular")
    xs = np.linspace(starts[0], ends[-1], stations)
    ei = np.minimum(np.searchsorted(ends, xs, side="right"), len(ends)-1)
    xi = 2*(xs-starts[ei])/(ends[ei]-starts[ei])-1
    N = xi[:, None]**np.arange(shape.shape[1]) @ shape.T
    P = np.einsum("xa,xakpqc->xkpqc", N, C[ei])
    Q = np.stack([
        np.einsum("ip,xpqc,jq->xijc",
                  transform(c[0], h[0], 3), P[:, k],
                  transform(c[1], h[1], 3))
        for k, (c, h) in enumerate(zip(centers, halves))
    ], axis=1)
    # Paper components: (-u_z_solver, u_y_solver, u_x_solver).
    Q = Q[..., [2, 1, 0]] * np.array([-1., 1., 1.])
    g = np.linspace(-1, 1, grid)
    G = g[:, None]**np.arange(3)
    values = np.einsum("ip,xkpqc,jq->xkijc", G, Q, G, optimize=True)
    best = []
    # Match the original Table 9 operations: max, max_abs, max.
    # Screen all 201 sections and nine domains; refine the most promising
    # section/domain extrema in the exact continuous biquadratic field.
    for i in range(3):
        results = []
        for sign in ([1, -1] if i == 1 else [1]):
            S = sign * values[..., i]
            maxima = S.max(axis=(2, 3))
            selected = np.argsort(maxima.ravel())[-candidates:]
            for flat in selected:
                ix, k = np.unravel_index(flat, maxima.shape)
                iy, iz = np.unravel_index(np.argmax(S[ix, k]), S.shape[2:])
                q = sign * Q[ix, k, :, :, i]
                qy = poly.polyder(q, axis=0)
                qz = poly.polyder(q, axis=1)

                def fun(p):
                    return -poly.polyval2d(p[0], p[1], q)

                def jac(p):
                    return -np.array([poly.polyval2d(*p, qy),
                                      poly.polyval2d(*p, qz)])

                start = np.array([g[iy], g[iz]])
                res = minimize(fun, start, jac=jac,
                               bounds=[(-1., 1.)]*2, method="L-BFGS-B",
                               options={"ftol": 1e-15, "gtol": 1e-13})
                p = res.x if fun(res.x) < fun(start) else start
                y, z = centers[k] + halves[k]*p
                results.append((-fun(p), xs[ix], y, z, k+1, sign))
        best.append(max(results))
    return np.array(best), L


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    reference_rel = Path("refined_beam_theories_tables_9_10/carrera_giunta_tables_9_10.txt")
    script_dir = Path(__file__).resolve().parent
    candidates = [parent / reference_rel for parent in (script_dir, *script_dir.parents)]
    default_reference = next((p for p in candidates if p.is_file()), script_dir / reference_rel)
    parser.add_argument("--reference", type=Path, default=default_reference)
    parser.add_argument("--young", type=float, default=71700.0)
    parser.add_argument("--amplitude", type=float, default=1.0,
                        help="Positive magnitude of the applied traction (MPa)")
    parser.add_argument("--stations", type=int, default=201)
    parser.add_argument("--grid", type=int, default=25)
    parser.add_argument("--candidates", type=int, default=32)
    args = parser.parse_args()
    if args.young <= 0 or args.amplitude <= 0 or args.stations < 3 or args.grid < 3 or args.candidates < 1:
        parser.error("Use positive E, amplitude and candidates; stations/grid >= 3")
    if not args.reference.is_file():
        parser.error(f"Reference file not found: {args.reference}; supply --reference PATH")
    ref = read_table9_n18(args.reference)
    rows, L = extrema(args.checkpoint, args.stations, args.grid, args.candidates)
    a = 100.0  # clear web height, mm, from the verified benchmark geometry
    factor = math.pi**4 / 12 * a**3 / L**4 * args.young / args.amplitude
    values = factor * rows[:, 0] * np.array([10., 1000., 100.])
    error = 100 * (values / ref - 1)
    print("CARRERA-GIUNTA TABLE 9: CSF-CUF Maclaurin N=18 vs L9")
    print(f"Reference: {args.reference}")
    print(f"Checkpoint: {args.checkpoint}")
    print(f"Normalization factor: {factor:.12g}")
    print(f"Stations={args.stations}; transverse grid={args.grid}; "
          f"refinement candidates={args.candidates}")
    print(f"{'Quantity':<20}{'N=18':>14}{'L9':>14}{'Diff (%)':>14}")
    for label, r, val, err in zip(
            ("10 |ux*|", "10^3 |uy*|", "10^2 uz*"), ref, values, error):
        print(f"{label:<20}{r:14.6f}{val:14.6f}{err:14.6f}")
    print("\nExtrema locations in solver axes (mm):")
    print(f"{'Paper component':<20}{'Magnitude':>14}{'x':>12}{'y':>12}{'z':>12}")
    for label, row in zip(("ux", "uy", "uz"), rows):
        print(f"{label:<20}{row[0]:14.9f}{row[1]:12.5f}"
              f"{row[2]:12.5f}{row[3]:12.5f}")
    print("\nNote: checkpoint has no material/load metadata; "
          "E and amplitude must match the solved model.")


if __name__ == "__main__":
    main()
