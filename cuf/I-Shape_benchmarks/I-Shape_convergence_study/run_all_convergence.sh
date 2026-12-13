#!/usr/bin/env bash
# Run from the study directory or place this file alongside audit.py.
set -euo pipefail
if [[ -f $(dirname "$0")/fem_driver.py ]]; then cd -- "$(dirname "$0")"; fi
mode=${1:-run}
case "$mode" in run|--dry-run) ;; *) echo "Usage: bash $0 [--dry-run]" >&2; exit 2;; esac
need() { [[ -s "$1" ]] || { echo "Missing or empty: $1" >&2; exit 1; }; }
need audit.py
need fem_driver.py
if [[ $mode == run ]]; then
    command -v csf-cuf
    command -v timeout
    python -c 'import numpy, openseespy.opensees, fem_driver; from audit import check, observable'
    mkdir -p results/reproduction
    log=$(mktemp -d results/reproduction/logs.XXXXXXXX)
    echo "Logs: $log"
    exec > >(tee "$log/run.log") 2>&1
fi
i=0
solve() {
    local target=$1 input=$2
    shift 2
    need "$input"
    ((++i))
    printf '[%02d/30] ' "$i"
    printf '%q ' "$@"
    echo
    if [[ $mode == --dry-run ]]; then return; fi
    mkdir -p "$(dirname "$target")"
    local marker="$log/$i.start"
    touch "$marker"
    "$@" 2>&1 | tee "$log/$i.log"
    need "$target"
    if [[ ! "$target" -nt "$marker" ]]; then echo "Stale output: $target" >&2; exit 1; fi
    if [[ $target == *.npz ]]; then
        grep -q 'status=solved_opensees' "$log/$i.log" || { echo "OpenSees solve not confirmed" >&2; exit 1; }
    fi
}

echo "=== CUF prismatic ==="
solve output/prismatic_bending_5_8/response_eq5.txt cases/prismatic_bending_5_8.yaml csf-cuf cases/prismatic_bending_5_8.yaml
solve output/prismatic_bending_6_8/response_eq5.txt cases/prismatic_bending_6_8.yaml csf-cuf cases/prismatic_bending_6_8.yaml
solve output/prismatic_bending_5_9/response_eq5.txt cases/prismatic_bending_5_9.yaml csf-cuf cases/prismatic_bending_5_9.yaml
solve output/prismatic_torsion_12_10/response_eq5.txt cases/prismatic_torsion_12_10.yaml csf-cuf cases/prismatic_torsion_12_10.yaml
solve output/prismatic_torsion_13_10/response_eq5.txt cases/prismatic_torsion_13_10.yaml csf-cuf cases/prismatic_torsion_13_10.yaml
solve output/prismatic_torsion_12_11/response_eq5.txt cases/prismatic_torsion_12_11.yaml csf-cuf cases/prismatic_torsion_12_11.yaml
if [[ $mode == run ]]; then
python - <<'PY'
from pathlib import Path
from math import fsum, isclose, isfinite, sqrt

root = Path('output')
point_order = ('center', 'plus', 'minus', 'bottom_mid')
station_order = (0.0, 0.25, 0.50, 0.75, 1.0)
expected_keys = [(station, point)
                 for station in station_order for point in point_order]
tolerance_percent = 0.1


def load_samples(case):
    path = root / case / 'response_eq5.txt'
    rows = {}
    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) != 8 or parts[4] not in point_order:
            continue
        key = (float(parts[0]), parts[4])
        if key in rows:
            raise ValueError(f'{path}: duplicate sample {key}')
        coords = tuple(float(v) for v in parts[1:4])
        displacement = tuple(float(v) for v in parts[5:8])
        if not all(isfinite(v) for v in (*coords, *displacement)):
            raise ValueError(f'{path}: non-finite numeric sample {key}')
        rows[key] = (coords, displacement)
    if set(rows) != set(expected_keys):
        raise ValueError(f'{path}: expected exactly 20 specified points; '
                         f'found {len(rows)}')
    return rows


def compare(label, before, after):
    old = load_samples(before)
    new = load_samples(after)
    a, b = [], []
    for key in expected_keys:
        xyz_old, u_old = old[key]
        xyz_new, u_new = new[key]
        if not all(isclose(v, w, rel_tol=0.0, abs_tol=1e-8)
                   for v, w in zip(xyz_old, xyz_new)):
            raise ValueError(f'{label}: physical coordinates differ at {key}')
        a.extend(u_old)
        b.extend(u_new)
    if len(a) != 60 or len(b) != 60:
        raise ValueError(f'{label}: expected exactly 60 displacement values')
    diff_norm = sqrt(fsum((v - w)**2 for v, w in zip(a, b)))
    refined_norm = sqrt(fsum(w*w for w in b))
    if refined_norm == 0.0:
        raise ValueError(f'{label}: zero norm for refined solution')
    percent = 100.0 * diff_norm / refined_norm
    status = 'PASS' if percent <= tolerance_percent else 'FAIL'
    print(f'{label:11s} {before} -> {after}: '
          f'{percent:.12g}%  {status}')
    return percent <= tolerance_percent


checks = (
    ('BENDING h', 'prismatic_bending_5_8', 'prismatic_bending_6_8'),
    ('BENDING p', 'prismatic_bending_5_8', 'prismatic_bending_5_9'),
    ('TORSION h', 'prismatic_torsion_12_10', 'prismatic_torsion_13_10'),
    ('TORSION p', 'prismatic_torsion_12_10', 'prismatic_torsion_12_11'),
)
passed = [compare(label, before, after) for label, before, after in checks]
if not all(passed):
    raise SystemExit('At least one longitudinal convergence check FAILED')
print('All four longitudinal displacement checks PASSED (<= 0.1%).')
PY
fi

echo "=== CUF tapered ==="
solve output/tapered_bending_3_3/response_eq5.txt cases/tapered_bending_3_3.yaml csf-cuf cases/tapered_bending_3_3.yaml
solve output/tapered_bending_4_6/response_eq5.txt cases/tapered_bending_4_6.yaml csf-cuf cases/tapered_bending_4_6.yaml
solve output/tapered_bending_5_8/response_eq5.txt cases/tapered_bending_5_8.yaml csf-cuf cases/tapered_bending_5_8.yaml
solve output/tapered_bending_5_9/response_eq5.txt cases/tapered_bending_5_9.yaml csf-cuf cases/tapered_bending_5_9.yaml
solve output/tapered_bending_6_8/response_eq5.txt cases/tapered_bending_6_8.yaml csf-cuf cases/tapered_bending_6_8.yaml
solve output/tapered_bending_6_9/response_eq5.txt cases/tapered_bending_6_9.yaml csf-cuf cases/tapered_bending_6_9.yaml
solve output/tapered_torsion_3_3/response_eq5.txt cases/tapered_torsion_3_3.yaml csf-cuf cases/tapered_torsion_3_3.yaml
solve output/tapered_torsion_8_7/response_eq5.txt cases/tapered_torsion_8_7.yaml csf-cuf cases/tapered_torsion_8_7.yaml
solve output/tapered_torsion_12_9/response_eq5.txt cases/tapered_torsion_12_9.yaml csf-cuf cases/tapered_torsion_12_9.yaml
solve output/tapered_torsion_12_10/response_eq5.txt cases/tapered_torsion_12_10.yaml csf-cuf cases/tapered_torsion_12_10.yaml
solve output/tapered_torsion_13_9/response_eq5.txt cases/tapered_torsion_13_9.yaml csf-cuf cases/tapered_torsion_13_9.yaml
solve output/tapered_torsion_13_10/response_eq5.txt cases/tapered_torsion_13_10.yaml csf-cuf cases/tapered_torsion_13_10.yaml
if [[ $mode == run ]]; then
python - <<'PY'
from pathlib import Path
from math import fsum, isclose, sqrt, isfinite

root = Path('output')
point_order = ('center', 'plus', 'minus', 'bottom_mid')
station_order = (0.0, 0.1, 1.0)
expected_keys = [(station, point) for station in station_order for point in point_order]
tolerance_percent = 0.1


def load_samples(method, case):
    path = root / f'{method}_{case}' / 'response_eq5.txt'
    rows = {}
    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) != 8 or parts[4] not in point_order:
            continue
        key = (float(parts[0]), parts[4])
        if key in rows:
            raise ValueError(f'{path}: duplicate sample {key}')
        coordinates = tuple(float(v) for v in parts[1:4])
        displacement = tuple(float(v) for v in parts[5:8])
        rows[key] = (coordinates, displacement)
    if set(rows) != set(expected_keys):
        raise ValueError(f'{path}: expected exactly 12 specified samples, got {len(rows)}')
    return rows


def compare(method, before, after):
    old = load_samples(method, before)
    new = load_samples(method, after)
    a, b = [], []
    for key in expected_keys:
        xyz_old, u_old = old[key]
        xyz_new, u_new = new[key]
        if not all(isclose(v, w, rel_tol=0.0, abs_tol=1e-8)
                   for v, w in zip(xyz_old, xyz_new)):
            raise ValueError(f'{method}: coordinates differ at {key}')
        a.extend(u_old)
        b.extend(u_new)
    assert len(a) == len(b) == 36
    difference = sqrt(fsum((v - w)**2 for v, w in zip(a, b)))
    denominator = sqrt(fsum(w*w for w in b))
    if denominator == 0:
        raise ValueError(f'{method} {after}: zero displacement norm')
    percent = 100.0 * difference / denominator
    status = 'PASS' if percent <= tolerance_percent else 'FAIL'
    print(f'{method:11s} {before:5s} -> {after:5s}  '
          f'{percent:.9f}%  {status}')
    if not isfinite(percent):
        raise ValueError('Non-finite relative change')
    if before == '3_3' or (method == 'tapered_torsion' and before == '8_7') or (method == 'tapered_bending' and before == '4_6'):
        print('  Preliminary comparison only')
    elif percent > tolerance_percent:
        failures.append((method, before, after))
    return percent


failures = []
print('BENDING (36 displacement components per case):')
for before, after in (
    ('3_3', '4_6'),
    ('4_6', '5_8'),
    ('5_8', '6_8'),
    ('5_8', '5_9'),
    ('5_8', '6_9'),
):
    compare('tapered_bending', before, after)

print('\nTORSION (36 displacement components per case):')
for before, after in (
    ('3_3', '8_7'),
    ('8_7', '12_9'),
    ('12_9', '12_10'),
    ('12_9', '13_9'),
    ('12_10', '13_10'),
    ('13_9', '13_10'),
    ('12_9', '13_10'),
):
    compare('tapered_torsion', before, after)
if failures:
    raise SystemExit(f'Failed refinement checks: {failures}')
PY
fi

echo "=== FEM3D prismatic ==="
solve results/reproduction/fem_prismatic/bending/B1/solution.npz cases/prismatic_bending_5_8.yaml timeout -k 10s 20m python -u fem_driver.py cases/prismatic_bending_5_8.yaml results/reproduction/fem_prismatic/bending/B1/solution.npz --nx 160 --nu 4 --nv 4
solve results/reproduction/fem_prismatic/bending/B2/solution.npz cases/prismatic_bending_5_8.yaml timeout -k 10s 20m python -u fem_driver.py cases/prismatic_bending_5_8.yaml results/reproduction/fem_prismatic/bending/B2/solution.npz --nx 320 --nu 4 --nv 4
solve results/reproduction/fem_prismatic/bending/B3/solution.npz cases/prismatic_bending_5_8.yaml timeout -k 10s 20m python -u fem_driver.py cases/prismatic_bending_5_8.yaml results/reproduction/fem_prismatic/bending/B3/solution.npz --nx 320 --nu 6 --nv 6
solve results/reproduction/fem_prismatic/torsion/T1/solution.npz cases/prismatic_torsion_12_10.yaml timeout -k 10s 20m python -u fem_driver.py cases/prismatic_torsion_12_10.yaml results/reproduction/fem_prismatic/torsion/T1/solution.npz --nx 60 --nu 8 --nv 8
solve results/reproduction/fem_prismatic/torsion/T2/solution.npz cases/prismatic_torsion_12_10.yaml timeout -k 10s 20m python -u fem_driver.py cases/prismatic_torsion_12_10.yaml results/reproduction/fem_prismatic/torsion/T2/solution.npz --nx 80 --nu 8 --nv 8
solve results/reproduction/fem_prismatic/torsion/T3/solution.npz cases/prismatic_torsion_12_10.yaml timeout -k 10s 20m python -u fem_driver.py cases/prismatic_torsion_12_10.yaml results/reproduction/fem_prismatic/torsion/T3/solution.npz --nx 80 --nu 10 --nv 10
if [[ $mode == run ]]; then
python - <<'PY'
from pathlib import Path
import numpy as np
from audit import check, observable

TOLERANCE_PERCENT = 0.2
EXPECTED_MODEL = "model_cuf_prism_p15.yaml"

cases = {
    "B1": ("bending", 160, 4, "results/reproduction/fem_prismatic/bending/B1/solution.npz"),
    "B2": ("bending", 320, 4, "results/reproduction/fem_prismatic/bending/B2/solution.npz"),
    "B3": ("bending", 320, 6, "results/reproduction/fem_prismatic/bending/B3/solution.npz"),
    "T1": ("torsion", 60, 8, "results/reproduction/fem_prismatic/torsion/T1/solution.npz"),
    "T2": ("torsion", 80, 8, "results/reproduction/fem_prismatic/torsion/T2/solution.npz"),
    "T3": ("torsion", 80, 10, "results/reproduction/fem_prismatic/torsion/T3/solution.npz"),
}

values = {}
for name, (problem, nx, n, filename) in cases.items():
    with np.load(filename) as data:
        recorded_model = Path(str(data["model_path"])).name
        if recorded_model != EXPECTED_MODEL:
            raise AssertionError(f"{name}: unexpected model {recorded_model}")

        check(data, problem, nx, n, solved=True)
        q = float(observable(data, problem))

    if not np.isfinite(q):
        raise ValueError(f"{name}: non-finite displacement observable")
    values[name] = q
    units = "mm" if problem == "bending" else "rad"
    print(f"{name}: {q:.12e} {units} (audit PASS)")

comparisons = [
    ("Bending longitudinal", "B1", "B2"),
    ("Bending transverse", "B2", "B3"),
    ("Torsion longitudinal", "T1", "T2"),
    ("Torsion transverse", "T2", "T3"),
]

all_pass = True
for label, coarse, refined in comparisons:
    if values[coarse] == 0.0:
        raise ZeroDivisionError(f"{coarse}: zero baseline observable")
    change = 100.0 * abs(values[refined] - values[coarse]) / abs(values[coarse])
    passed = change <= TOLERANCE_PERCENT
    print(f"{label}: {change:.8f}% - {'PASS' if passed else 'FAIL'}")
    all_pass &= passed

if not all_pass:
    raise SystemExit("Mesh-sensitivity criterion not met")

print("Selected BENDING reference: B2 (320 x 4 x 4, 76,800 H8)")
print("Selected TORSION reference: T2 (80 x 8 x 8, 76,800 H8)")
PY
fi

echo "=== FEM3D tapered ==="
solve results/reproduction/fem_bending/B1/solution.npz cases/tapered_bending_5_8.yaml timeout -k 10s 20m python -u fem_driver.py cases/tapered_bending_5_8.yaml results/reproduction/fem_bending/B1/solution.npz --nx 160 --nu 4 --nv 4
solve results/reproduction/fem_bending/B2/solution.npz cases/tapered_bending_5_8.yaml timeout -k 10s 20m python -u fem_driver.py cases/tapered_bending_5_8.yaml results/reproduction/fem_bending/B2/solution.npz --nx 320 --nu 4 --nv 4
solve results/reproduction/fem_bending/B3/solution.npz cases/tapered_bending_5_8.yaml timeout -k 10s 20m python -u fem_driver.py cases/tapered_bending_5_8.yaml results/reproduction/fem_bending/B3/solution.npz --nx 320 --nu 6 --nv 6
solve results/reproduction/fem_torsion/T1/solution.npz cases/tapered_torsion_12_10.yaml timeout -k 10s 20m python -u fem_driver.py cases/tapered_torsion_12_10.yaml results/reproduction/fem_torsion/T1/solution.npz --nx 60 --nu 8 --nv 8
solve results/reproduction/fem_torsion/T2/solution.npz cases/tapered_torsion_12_10.yaml timeout -k 10s 20m python -u fem_driver.py cases/tapered_torsion_12_10.yaml results/reproduction/fem_torsion/T2/solution.npz --nx 80 --nu 8 --nv 8
solve results/reproduction/fem_torsion/T3/solution.npz cases/tapered_torsion_12_10.yaml timeout -k 10s 20m python -u fem_driver.py cases/tapered_torsion_12_10.yaml results/reproduction/fem_torsion/T3/solution.npz --nx 80 --nu 10 --nv 10
if [[ $mode == run ]]; then
python - <<'PY'
import numpy as np
from audit import check, observable

TOLERANCE_PERCENT = 0.2

cases = {
    "B1": ("bending", 160, 4, "results/reproduction/fem_bending/B1/solution.npz"),
    "B2": ("bending", 320, 4, "results/reproduction/fem_bending/B2/solution.npz"),
    "B3": ("bending", 320, 6, "results/reproduction/fem_bending/B3/solution.npz"),
    "T1": ("torsion", 60, 8, "results/reproduction/fem_torsion/T1/solution.npz"),
    "T2": ("torsion", 80, 8, "results/reproduction/fem_torsion/T2/solution.npz"),
    "T3": ("torsion", 80, 10, "results/reproduction/fem_torsion/T3/solution.npz"),
}

values = {}
for name, (problem, nx, n, path) in cases.items():
    with np.load(path) as data:
        check(data, problem, nx, n, solved=True)
        if problem == "bending":
            displacements = data["displacement"]
            if not np.isfinite(displacements).all():
                raise ValueError(f"{name}: non-finite displacement field")
            value = float(displacements[:, 2].min())
        else:
            value = float(observable(data, "torsion"))
    if not np.isfinite(value):
        raise ValueError(f"{name}: non-finite observable")
    values[name] = value
    units = "mm" if problem == "bending" else "rad"
    print(f"{name}: {value:.12e} {units} (audit PASS)")

comparisons = [
    ("Bending longitudinal", "B1", "B2"),
    ("Bending transverse", "B2", "B3"),
    ("Torsion longitudinal", "T1", "T2"),
    ("Torsion transverse", "T2", "T3"),
]

all_pass = True
for label, coarse, refined in comparisons:
    if values[coarse] == 0.0:
        raise ZeroDivisionError(f"{coarse}: zero baseline observable")
    change = 100.0 * abs(values[refined] - values[coarse]) / abs(values[coarse])
    passed = change <= TOLERANCE_PERCENT
    print(f"{label}: {change:.8f}% - {'PASS' if passed else 'FAIL'}")
    all_pass &= passed

if not all_pass:
    raise SystemExit("Mesh-sensitivity criterion not met")

print("Selected BENDING reference: B2 (320 x 4 x 4, 76,800 H8)")
print("Selected TORSION reference: T2 (80 x 8 x 8, 76,800 H8)")
PY
fi
[[ $i == 30 ]]
if [[ $mode == run ]]; then
    echo "30 solves complete. All acceptance checks passed."
else
    echo "30 commands listed. No simulations or numerical checks performed."
fi
