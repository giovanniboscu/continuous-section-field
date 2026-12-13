# CSF–CUF longitudinal convergence: reproducible command sequence

## Prismatic I-section with constant material properties - 15 L9 domains

**Study:** Prismatic, homogeneous I-section defined by the Continuous Section Field (CSF) model  
**Scope:** CSF–CUF bending and torsion; longitudinal finite-element *h/p* displacement convergence  
**Execution record:** 12 December 2026  
**Working directory:** `cuf/I-Shape_benchmarks/I-Shape_convergence_study`, relative to the repository root  
**Acceptance tolerance:** **0.1%** relative L2 change of the sampled displacement vector

This document contains the commands needed to **regenerate all six numerical solutions from their existing YAML files**, calculate the four longitudinal refinement comparisons, and recover the two selected configurations. It follows the organization of `CSF_CUF_longitudinal_convergence_reproducibility.md`, which addresses a *different*, tapered and variable-material model. The present prismatic campaign is an independent verification; it is not a replay of the tapered problem.

**Important:** The six case YAML files are part of the repository inputs. **Do not recreate, copy, generate, or edit them during reproduction.** The commands below start directly from those existing files. Exploratory calculations and historical checkpoint reuse are omitted.

> **Scope limitation.** This is a longitudinal *h/p* sensitivity study at a **fixed 15-domain L9 transverse discretization**. It is not a transverse-domain refinement study, an exact-solution error estimate, or a demonstration of convergence of stress or strain fields. The separate 60-domain experiments, FEM3D/OpenSees reference calculations, and three-domain Maclaurin/Navier benchmark are not included.

## 1. Input files and model definition

Run all commands from `I-Shape_convergence_study`, with the repository environment and `csf-cuf` executable available. Paths below are relative to that working directory.

| Existing input | Purpose |
|---|---|
| [`models/model_cuf_prism_p15.yaml`](../models/model_cuf_prism_p15.yaml) | Common prismatic CSF geometry and homogeneous material definition. |
| [`problems/bending_prism_problem.yaml`](../problems/bending_prism_problem.yaml) | Bending load and physical boundary-condition definition. |
| [`problems/torsion_prism_problem.yaml`](../problems/torsion_prism_problem.yaml) | Torsional half-wave load and physical boundary-condition definition. |
| `cases/prismatic_bending_*.yaml` | Three existing bending configurations. |
| `cases/prismatic_torsion_*.yaml` | Three existing torsion configurations. |

Each case YAML links to its problem file, and each problem refers to the same prismatic CSF model. The relative references inside a YAML file are interpreted relative to **that YAML file's directory**, not to the shell's working directory.

**Fixed physical and numerical characteristics:**

- Beam length: **1,000 mm**; prismatic I-section with a **150 mm** total depth, **100 mm** clear web height, approximately **66.667 mm** flange width, **25 mm** flange thickness, and **25 mm** web thickness.
- Homogeneous, longitudinally constant material: **Young's modulus 71,700 MPa** and **Poisson's ratio 0.3** in all CSF domains. Units are mm, N and MPa.
- Cross-section represented by **15 CSF domains**: six upper-flange, three web, and six lower-flange domains.
- Transverse basis: `lagrangeL9`, `order: 2` (Q9/L9), isoparametric mapping, shared-point connectivity, and boundary tolerance `1.0e-10`.
- Longitudinal approximation: `finite_element` with Lagrange basis. Only the element count **e** and polynomial order **p** change between the three configurations of each load case.
- Longitudinal Gauss order: **15**; material polynomial degree: **1**; polygon section integration Gauss order: **12**.
- Standard output adapter: `csf.cuf.adapters.output.post`.
- Each solve requests **five KKT equilibration variants**, `iterations: [1, 2, 3, 4, 5]`, and writes `response_eq1.txt` through `response_eq5.txt` plus corresponding checkpoints. The convergence study consistently uses **`response_eq5.txt`**.
- Bending: `surface_halfwave_transverse_supported`; `correctionMITC: false`, `verifyMITCAssembly: false`.
- Torsion: `torsion_halfwave_transverse_supported`; `correctionMITC: true`, `verifyMITCAssembly: true`.

The case/problem/model YAML files remain authoritative for the exact loads, constraints, geometry, material fields, and solver settings. These descriptions do **not** substitute a second implementation of the physical model.

## 2. Bending: three solver runs

| Existing YAML | Longitudinal elements (`e`) | Lagrange order (`p`) | Role |
|---|---:|---:|---|
| [`cases/prismatic_bending_5_8.yaml`](../cases/prismatic_bending_5_8.yaml) | **5** | **8** | Candidate selected configuration |
| [`cases/prismatic_bending_6_8.yaml`](../cases/prismatic_bending_6_8.yaml) | 6 | 8 | Longitudinal element refinement (*h*) |
| [`cases/prismatic_bending_5_9.yaml`](../cases/prismatic_bending_5_9.yaml) | 5 | 9 | Longitudinal order refinement (*p*) |

From the **repository root**, enter the working directory once:

```bash
cd cuf/I-Shape_benchmarks/I-Shape_convergence_study
```

Run the three existing cases:

```bash
time csf-cuf cases/prismatic_bending_5_8.yaml
time csf-cuf cases/prismatic_bending_6_8.yaml
time csf-cuf cases/prismatic_bending_5_9.yaml
```

Their final displacement samples are written to:

```text
output/prismatic_bending_5_8/response_eq5.txt
output/prismatic_bending_6_8/response_eq5.txt
output/prismatic_bending_5_9/response_eq5.txt
```

Only one longitudinal parameter changes in each refinement from the candidate. The transverse discretization, physical model, loading, boundary conditions, quadrature and output sampling remain unchanged.

## 3. Torsion: three solver runs

| Existing YAML | Longitudinal elements (`e`) | Lagrange order (`p`) | Role |
|---|---:|---:|---|
| [`cases/prismatic_torsion_12_10.yaml`](../cases/prismatic_torsion_12_10.yaml) | **12** | **10** | Candidate selected configuration |
| [`cases/prismatic_torsion_13_10.yaml`](../cases/prismatic_torsion_13_10.yaml) | 13 | 10 | Longitudinal element refinement (*h*) |
| [`cases/prismatic_torsion_12_11.yaml`](../cases/prismatic_torsion_12_11.yaml) | 12 | 11 | Longitudinal order refinement (*p*) |

Still in `I-Shape_convergence_study`, run:

```bash
time csf-cuf cases/prismatic_torsion_12_10.yaml
time csf-cuf cases/prismatic_torsion_13_10.yaml
time csf-cuf cases/prismatic_torsion_12_11.yaml
```

Their final displacement samples are written to:

```text
output/prismatic_torsion_12_10/response_eq5.txt
output/prismatic_torsion_13_10/response_eq5.txt
output/prismatic_torsion_12_11/response_eq5.txt
```

**Solver note.** The recorded torsion solves used PARDISO because the memory estimate did not permit a dense solve. Solver selection is governed by available memory and does not change the prescribed YAML refinement parameters. Keep MITC correction and assembly verification enabled in all three torsion cases.

## 4. Convergence criterion and reproducible verification

Each `response_eq5.txt` contains displacements at **five axial stations**:

`x/L = 0, 0.25, 0.50, 0.75, 1.00`.

At each station, the four cross-sectional sample points are `center`, `plus`, `minus`, and `bottom_mid`. Each point supplies `ux`, `uy` and `uz`, giving **5 × 4 × 3 = 60 scalar displacement components** in millimetres.

For an initial configuration `A` and its longitudinally refined configuration `B`, define

\[
\delta_{A\rightarrow B}\;(\%)
=100\,\frac{\|\mathbf u_B-\mathbf u_A\|_2}{\|\mathbf u_B\|_2}.
\]

Here the vectors contain the **same 60 displacement components at the same physical sample coordinates**. The denominator is the norm of the **refined** solution. A comparison passes if `delta <= 0.1%`.

The self-contained command below reads the **freshly generated `response_eq5.txt` files**. It uses only Python's standard library, rejects missing/duplicate/non-finite samples, checks that the physical coordinates agree, and calculates all four relative L2 changes. Run it from `I-Shape_convergence_study` **after Sections 2 and 3**:

```bash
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
```

**Interpretation:** A small difference establishes *stability of the specified sampled displacements under the tested longitudinal refinement*. It does not certify transverse convergence, stress convergence, or an exact-solution error bound. The five solver **equilibration** variants are numerical solution diagnostics, **not** five stages of longitudinal mesh refinement. Only `eq5` is used here to keep the numerical comparison consistent.

## 5. Numerical outcomes of the recorded runs

Values below were recalculated from the recorded `response_eq5.txt` numerical samples, using the same relative L2 definition and all **60 components**. Percentages are relative differences, **not displacement magnitudes**.

| Load case | Comparison | Test | Relative L2 change | Versus 0.1% |
|---|---|---|---:|---|
| Bending | `(5,8) -> (6,8)` | *h* refinement | **1.026353 × 10^-8 %** | **PASS** |
| Bending | `(5,8) -> (5,9)` | *p* refinement | **2.870368 × 10^-8 %** | **PASS** |
| Torsion | `(12,10) -> (13,10)` | *h* refinement | **2.956702 × 10^-8 %** | **PASS** |
| Torsion | `(12,10) -> (12,11)` | *p* refinement | **2.411128 × 10^-7 %** | **PASS** |

**Selected bending configuration:** **5 longitudinal elements, Lagrange order 8**. Both direct refinements from `(5,8)` pass.

**Selected torsion configuration:** **12 longitudinal elements, Lagrange order 10**. Both direct refinements from `(12,10)` pass.

These very small changes are comparable to the recorded sensitivity to numerical equilibration and floating-point solution details. Their exact final digits should not be interpreted as physical accuracy. Reproductions on another solver/library version or machine may not yield identical last digits; the acceptance criterion is the stated **0.1%** threshold.

This prismatic study did **not** execute joint refinement `(e+1,p+1)` or a new coarse-to-fine sweep. The selected configurations originated in a separately documented tapered, variable-material convergence study; the present experiments check them **independently for the prismatic physical case**. No joint-refinement result is claimed here.

## 6. Final selected configurations and outputs

| Problem | Selected existing YAML | `e` | `p` | Selected displacement output |
|---|---|---:|---:|---|
| **Bending** | [`cases/prismatic_bending_5_8.yaml`](../cases/prismatic_bending_5_8.yaml) | **5** | **8** | `output/prismatic_bending_5_8/response_eq5.txt` |
| **Torsion** | [`cases/prismatic_torsion_12_10.yaml`](../cases/prismatic_torsion_12_10.yaml) | **12** | **10** | `output/prismatic_torsion_12_10/response_eq5.txt` |

The corresponding selected equilibrium-5 checkpoints are:

```text
output/prismatic_bending_5_8/solution_eq5.cuf.npz
output/prismatic_torsion_12_10/torsion_halfwave_prismatic_eq5.cuf.npz
```

The two selected cases have **already been run** as part of Sections 2 and 3. No additional production rerun and **no YAML recreation** are needed to reproduce this longitudinal convergence assessment.

**Final result:** For the **fixed 15-domain L9 prismatic homogeneous CSF model**, retain **`e=5, p=8` for bending** and **`e=12, p=10` for torsion**, based on the stated 60-component displacement-sample stability tests. The 60-domain transverse campaign is explicitly outside the scope of this procedure.

## YAML inputs

Each row follows the references stored in the case and problem files. Links open the files on GitHub. Run the shell commands from the working directory specified in the guide.

| Case | Problem | Model |
|---|---|---|
| [`cases/prismatic_bending_5_9.yaml`](../cases/prismatic_bending_5_9.yaml) | [`bending_prism_problem.yaml`](../problems/bending_prism_problem.yaml) | [`model_cuf_prism_p15.yaml`](../models/model_cuf_prism_p15.yaml) |
| [`cases/prismatic_bending_6_8.yaml`](../cases/prismatic_bending_6_8.yaml) | [`bending_prism_problem.yaml`](../problems/bending_prism_problem.yaml) | [`model_cuf_prism_p15.yaml`](../models/model_cuf_prism_p15.yaml) |
| [`cases/prismatic_bending_5_8.yaml`](../cases/prismatic_bending_5_8.yaml) | [`bending_prism_problem.yaml`](../problems/bending_prism_problem.yaml) | [`model_cuf_prism_p15.yaml`](../models/model_cuf_prism_p15.yaml) |
| [`cases/prismatic_torsion_13_10.yaml`](../cases/prismatic_torsion_13_10.yaml) | [`torsion_prism_problem.yaml`](../problems/torsion_prism_problem.yaml) | [`model_cuf_prism_p15.yaml`](../models/model_cuf_prism_p15.yaml) |
| [`cases/prismatic_torsion_12_11.yaml`](../cases/prismatic_torsion_12_11.yaml) | [`torsion_prism_problem.yaml`](../problems/torsion_prism_problem.yaml) | [`model_cuf_prism_p15.yaml`](../models/model_cuf_prism_p15.yaml) |
| [`cases/prismatic_torsion_12_10.yaml`](../cases/prismatic_torsion_12_10.yaml) | [`torsion_prism_problem.yaml`](../problems/torsion_prism_problem.yaml) | [`model_cuf_prism_p15.yaml`](../models/model_cuf_prism_p15.yaml) |
