# CSF–CUF longitudinal convergence: reproducible command sequence

**Study:** 15-domain L9 tapered I-section with longitudinally varying web material  
**Scope:** CSF–CUF bending and torsion; longitudinal finite-element *h/p* convergence  
**Execution record:** 12 December 2026  
**Working directory:** `cuf/I-Shape_benchmarks/I-Shape_convergence_study`, relative to the repository root

This document records the essential steps for regenerating the **12 CSF–CUF solutions**, assessing displacement convergence, and identifying the two selected longitudinal configurations. The solutions were executed and inspected individually. For reproducibility, the commands are presented in the required sequence. Exploratory commands, YAML comparisons (`diff`), and historical checkpoint recovery are deliberately omitted.

> **Scope note.** This is the **tapered, variable-material** model, **not** the prismatic Carrera–Giunta reference configuration. The independent FEM3D/OpenSees convergence campaigns and higher-resolution 60-domain cross-sectional studies are separate activities and are not included here.

## 1. Input files and model definition

Run all commands from the study directory. An environment with the repository's `csf-cuf` command installed and working is required.

| File or directory | Purpose |
|---|---|
| [`models/model_cuf.yaml`](../models/model_cuf.yaml) | Common CSF geometry and material definition. |
| [`problems/bending_problem.yaml`](../problems/bending_problem.yaml) | Bending load case, boundary conditions, and problem settings. |
| [`problems/torsion_halfwave.yaml`](../problems/torsion_halfwave.yaml) | Torsional half-wave load case, boundary conditions, and MITC settings. |
| `cases/tapered_bending_*.yaml` | Six bending configurations, differing in longitudinal element count and Lagrange order. |
| `cases/tapered_torsion_*.yaml` | Six torsion configurations, differing in longitudinal element count and Lagrange order. |

**Fixed model characteristics across the convergence series:**

- I-section represented by **15 CSF transverse domains**: six upper-flange domains, three web domains, and six lower-flange domains.
- Transverse basis: **L9**, with isoparametric mapping and shared-point connectivity.
- Beam length: **1,000 mm**. The total section height varies from **150 mm** at the first station to **70 mm** at the last station; the flange dimensions remain unchanged.
- Flange Young's modulus: **71,700 MPa**. The web Young's modulus varies longitudinally from **71,700 MPa** to **51,700 MPa**. Poisson's ratio: **0.3**.
- Longitudinal approximation: **Lagrange finite elements**; longitudinal element count `e` and polynomial order `p` vary as tabulated below.
- Longitudinal Gauss order: **15**; material polynomial degree: **1**; polygon section integration order: **12**.
- Each run computes **five equilibration solutions**, with the final output in `response_eq5.txt` and the associated `*_eq5.cuf.npz` checkpoint.
- Bending uses the bending problem settings (MITC correction disabled); torsion uses the torsion problem settings (MITC correction and assembly verification enabled).

The individual series YAML files contain the complete solver settings, problem reference, and output directory. No YAML file needs to be edited between runs.

## 2. Bending: six sequential solver runs

| Series YAML | Longitudinal elements (`e`) | Lagrange order (`p`) |
|---|---:|---:|
| [`cases/tapered_bending_3_3.yaml`](../cases/tapered_bending_3_3.yaml) | 3 | 3 |
| [`cases/tapered_bending_4_6.yaml`](../cases/tapered_bending_4_6.yaml) | 4 | 6 |
| [`cases/tapered_bending_5_8.yaml`](../cases/tapered_bending_5_8.yaml) | **5** | **8** |
| [`cases/tapered_bending_5_9.yaml`](../cases/tapered_bending_5_9.yaml) | 5 | 9 |
| [`cases/tapered_bending_6_8.yaml`](../cases/tapered_bending_6_8.yaml) | 6 | 8 |
| [`cases/tapered_bending_6_9.yaml`](../cases/tapered_bending_6_9.yaml) | 6 | 9 |

From the **repository root**, first enter the study directory:

```bash
cd cuf/I-Shape_benchmarks/I-Shape_convergence_study
```

Execute the six cases in sequence (each command may be run independently):

```bash
time csf-cuf cases/tapered_bending_3_3.yaml
time csf-cuf cases/tapered_bending_4_6.yaml
time csf-cuf cases/tapered_bending_5_8.yaml
time csf-cuf cases/tapered_bending_5_9.yaml
time csf-cuf cases/tapered_bending_6_8.yaml
time csf-cuf cases/tapered_bending_6_9.yaml
```

For each case `<e>_<p>`, the final displacement-sample file is:

`output/tapered_bending_<e>_<p>/response_eq5.txt`

## 3. Torsion: six sequential solver runs

| Series YAML | Longitudinal elements (`e`) | Lagrange order (`p`) |
|---|---:|---:|
| [`cases/tapered_torsion_3_3.yaml`](../cases/tapered_torsion_3_3.yaml) | 3 | 3 |
| [`cases/tapered_torsion_8_7.yaml`](../cases/tapered_torsion_8_7.yaml) | 8 | 7 |
| [`cases/tapered_torsion_12_9.yaml`](../cases/tapered_torsion_12_9.yaml) | 12 | 9 |
| [`cases/tapered_torsion_12_10.yaml`](../cases/tapered_torsion_12_10.yaml) | **12** | **10** |
| [`cases/tapered_torsion_13_9.yaml`](../cases/tapered_torsion_13_9.yaml) | 13 | 9 |
| [`cases/tapered_torsion_13_10.yaml`](../cases/tapered_torsion_13_10.yaml) | 13 | 10 |

Still in the same study directory, execute:

```bash
time csf-cuf cases/tapered_torsion_3_3.yaml
time csf-cuf cases/tapered_torsion_8_7.yaml
time csf-cuf cases/tapered_torsion_12_9.yaml
time csf-cuf cases/tapered_torsion_12_10.yaml
time csf-cuf cases/tapered_torsion_13_9.yaml
time csf-cuf cases/tapered_torsion_13_10.yaml
```

For each case `<e>_<p>`, the final displacement-sample file is:

`output/tapered_torsion_<e>_<p>/response_eq5.txt`

**Observed solver behavior:** the larger torsion runs can change solver method depending on available physical memory. In the recorded executions, `(12,9)` and `(13,9)` used the dense solver, while `(12,10)` and `(13,10)` used PARDISO. These solver selections do not change the YAML-defined *h/p* test configurations.

## 4. Convergence criterion and reproducible verification

Each `response_eq5.txt` contains displacement samples at **three longitudinal stations**, `x/L = 0, 0.1, 1`, and **four cross-sectional points** (`center`, `plus`, `minus`, and `bottom_mid`). Each point contributes `ux`, `uy`, and `uz`, for **12 × 3 = 36 scalar values**.

For two configurations `A` (earlier/coarser) and `B` (later/refined), the relative Euclidean change is

\[
\delta_{A\rightarrow B}\;(\%) = 100\,\frac{\|\mathbf u_B-\mathbf u_A\|_2}{\|\mathbf u_B\|_2}.
\]

The adopted displacement-sample stability tolerance is **0.1%**. The same 12 physical locations and component order must be compared. A change below the tolerance demonstrates stability of these sampled displacements under the **longitudinal** refinement being tested; it does **not** establish full stress-field or transverse-discretization convergence.

The following self-contained command reads the fresh text outputs and performs the checks using **only the Python standard library**. Run it from the study directory after completing Sections 2–3:

```bash
python - <<'PY'
from pathlib import Path
from math import fsum, isclose, sqrt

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
    return percent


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
PY
```

A `FAIL` in an **early coarse-to-intermediate** comparison is not, by itself, a failure of the final selected configuration. The selection is justified by refinements **around the selected case**, holding either element count or polynomial order fixed and checking the joint refinement.

## 5. Numerical outcomes of the recorded runs

The tables below summarize the 12 manually executed configurations and the displacement comparisons. Values are percentages, not displacement magnitudes.

### Bending

| Comparison | Refinement type | Relative L2 change | Versus 0.1% |
|---|---|---:|---|
| `(3,3) → (4,6)` | Initial joint refinement | 0.147161% | FAIL (coarse transition) |
| `(4,6) → (5,8)` | Joint refinement | 0.000470699% | PASS |
| `(5,8) → (6,8)` | Element refinement `h` | 0.000053353% | PASS |
| `(5,8) → (5,9)` | Order refinement `p` | 0.000060863% | PASS |
| `(5,8) → (6,9)` | Joint refinement `h/p` | 0.00008947% | PASS |

**Selected bending configuration:** **5 longitudinal elements, Lagrange order 8** ([`cases/tapered_bending_5_8.yaml`](../cases/tapered_bending_5_8.yaml)). It satisfies the adopted sample-displacement stability criterion against the three refinements surrounding it.

### Torsion

| Comparison | Refinement type | Relative L2 change | Versus 0.1% |
|---|---|---:|---|
| `(3,3) → (8,7)` | Initial joint refinement | 0.043394442% | PASS |
| `(8,7) → (12,9)` | Joint refinement | 0.001521726% | PASS |
| `(12,9) → (12,10)` | Order refinement `p` | 0.000117636% | PASS |
| `(12,9) → (13,9)` | Element refinement `h` | 0.000058029% | PASS |
| **`(12,10) → (13,10)`** | **Element refinement `h` at `p=10`** | **0.000027684%** | **PASS** |
| `(13,9) → (13,10)` | Order refinement `p` | 0.000087391% | PASS |
| `(12,9) → (13,10)` | Joint refinement | 0.000145314% | PASS |

**Selected torsion configuration:** **12 longitudinal elements, Lagrange order 10** ([`cases/tapered_torsion_12_10.yaml`](../cases/tapered_torsion_12_10.yaml)). The `(12,9)` configuration also meets the adopted tolerance, but `(12,10)` is retained as the previously selected, now independently verified production choice.

The torsion percentages above were recalculated from the full 36-component samples pasted from the recorded outputs. The bending percentages reflect the preceding recorded convergence comparisons and can be regenerated with the Section 4 command from the saved output files.

## 6. Final converged configurations and output files

| Problem | Selected YAML | Longitudinal elements (`e`) | Lagrange order (`p`) | Final output |
|---|---|---:|---:|---|
| **Bending** | [`cases/tapered_bending_5_8.yaml`](../cases/tapered_bending_5_8.yaml) | **5** | **8** | `output/tapered_bending_5_8/response_eq5.txt` |
| **Torsion** | [`cases/tapered_torsion_12_10.yaml`](../cases/tapered_torsion_12_10.yaml) | **12** | **10** | `output/tapered_torsion_12_10/response_eq5.txt` |

The corresponding selected **equilibrium-5 checkpoints** are:

```text
output/tapered_bending_5_8/cuf_bending_5_8_eq5.cuf.npz
output/tapered_torsion_12_10/cuf_torsion_12_10_eq5.cuf.npz
```

The two selected cases **have already been run** as part of Sections 2 and 3. To **regenerate only these two final solutions** from their YAML configurations, use:

```bash
time csf-cuf cases/tapered_bending_5_8.yaml
time csf-cuf cases/tapered_torsion_12_10.yaml
```

These optional commands rerun the selected calculations; they are **not additional convergence configurations** and may replace files in the configured output directories. Separate production YAML files for other geometry/material scenarios, and separate FEM3D reference runs, require their own reproducibility sections.

**Final result:** for the **15-domain L9 tapered + variable-material CSF model**, use **`e=5, p=8` for bending** and **`e=12, p=10` for torsion**, based on the stated 36-sample relative L2 displacement-stability tests.

## YAML inputs

Each row follows the references stored in the case and problem files. Links open the files on GitHub. Run the shell commands from the working directory specified in the guide.

| Case | Problem | Model |
|---|---|---|
| [`cases/tapered_bending_6_8.yaml`](../cases/tapered_bending_6_8.yaml) | [`bending_problem.yaml`](../problems/bending_problem.yaml) | [`model_cuf.yaml`](../models/model_cuf.yaml) |
| [`cases/tapered_bending_5_9.yaml`](../cases/tapered_bending_5_9.yaml) | [`bending_problem.yaml`](../problems/bending_problem.yaml) | [`model_cuf.yaml`](../models/model_cuf.yaml) |
| [`cases/tapered_bending_4_6.yaml`](../cases/tapered_bending_4_6.yaml) | [`bending_problem.yaml`](../problems/bending_problem.yaml) | [`model_cuf.yaml`](../models/model_cuf.yaml) |
| [`cases/tapered_bending_6_9.yaml`](../cases/tapered_bending_6_9.yaml) | [`bending_problem.yaml`](../problems/bending_problem.yaml) | [`model_cuf.yaml`](../models/model_cuf.yaml) |
| [`cases/tapered_bending_5_8.yaml`](../cases/tapered_bending_5_8.yaml) | [`bending_problem.yaml`](../problems/bending_problem.yaml) | [`model_cuf.yaml`](../models/model_cuf.yaml) |
| [`cases/tapered_bending_3_3.yaml`](../cases/tapered_bending_3_3.yaml) | [`bending_problem.yaml`](../problems/bending_problem.yaml) | [`model_cuf.yaml`](../models/model_cuf.yaml) |
| [`cases/tapered_torsion_13_10.yaml`](../cases/tapered_torsion_13_10.yaml) | [`torsion_halfwave.yaml`](../problems/torsion_halfwave.yaml) | [`model_cuf.yaml`](../models/model_cuf.yaml) |
| [`cases/tapered_torsion_12_9.yaml`](../cases/tapered_torsion_12_9.yaml) | [`torsion_halfwave.yaml`](../problems/torsion_halfwave.yaml) | [`model_cuf.yaml`](../models/model_cuf.yaml) |
| [`cases/tapered_torsion_12_10.yaml`](../cases/tapered_torsion_12_10.yaml) | [`torsion_halfwave.yaml`](../problems/torsion_halfwave.yaml) | [`model_cuf.yaml`](../models/model_cuf.yaml) |
| [`cases/tapered_torsion_13_9.yaml`](../cases/tapered_torsion_13_9.yaml) | [`torsion_halfwave.yaml`](../problems/torsion_halfwave.yaml) | [`model_cuf.yaml`](../models/model_cuf.yaml) |
| [`cases/tapered_torsion_8_7.yaml`](../cases/tapered_torsion_8_7.yaml) | [`torsion_halfwave.yaml`](../problems/torsion_halfwave.yaml) | [`model_cuf.yaml`](../models/model_cuf.yaml) |
| [`cases/tapered_torsion_3_3.yaml`](../cases/tapered_torsion_3_3.yaml) | [`torsion_halfwave.yaml`](../problems/torsion_halfwave.yaml) | [`model_cuf.yaml`](../models/model_cuf.yaml) |
