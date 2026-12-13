# Reproducible FEM3D Mesh-Convergence Study

## Tapered I-section with longitudinally varying web material

**Purpose.** Establish mesh-independent-enough three-dimensional finite-element (FEM3D) displacement references, under a stated engineering tolerance, for the bending and torsion load cases of a tapered I-shaped beam defined by the Continuous Section Field (CSF) model.

This document records the **successful, reproducible workflow only**. All FEM3D solutions are generated from the case definitions; none of the previously computed CUF or FEM3D `.npz` solutions is used as input.

## 1. Starting point and intended result

The starting point is **one physical beam model** with **two distinct load cases**. Both use the same CSF geometry and material data, but are solved separately by OpenSees with three-dimensional eight-node brick elements (H8).

| Item | Definition |
| --- | --- |
| Working directory | `cuf/I-Shape_benchmarks/I-Shape_convergence_study` |
| CSF model | [`models/model_cuf.yaml`](../models/model_cuf.yaml) |
| Bending case | [`cases/tapered_bending_5_8.yaml`](../cases/tapered_bending_5_8.yaml) |
| Torsion case | [`cases/tapered_torsion_12_10.yaml`](../cases/tapered_torsion_12_10.yaml) |
| FEM3D executable | `fem_driver.py` |
| Validation and observables | `audit.py` (`check`, `observable`) |
| Solver | OpenSees; MUMPS configured as the primary linear system solver, with the driver's existing fallback available |
| Element family | H8 (`stdBrick`), conforming across 15 CSF section domains |
| Convergence tolerance | **0.2%** relative change in the specified observable |

The CSF input describes a beam of length 1000 mm whose I-section tapers along its axis, while the web's Young modulus also varies longitudinally. In this study, the total section depth changes from 150 mm to 70 mm; the clear web height changes from 100 mm to 20 mm. Flange thickness (25 mm), web thickness (25 mm), and flange width (approximately 66.667 mm) remain fixed. The web modulus changes linearly from 71,700 to 51,700 MPa, while the other domains retain 71,700 MPa; Poisson's ratio is 0.3. **The YAML inputs, not this descriptive paragraph, are the authoritative model definition.**

The intended result is a justified **production FEM3D mesh for each load case**, plus the evidence that the monitored response changes by no more than 0.2% under both longitudinal and transverse mesh refinement.

**Scope.** This is a FEM3D mesh-sensitivity study, not a pointwise CUF-versus-FEM3D field comparison or a stress-convergence assessment. CUF and FEM3D share the CSF physical description but follow separate numerical solution paths.

## 2. What is being tested

The driver generates an H8 mesh by subdividing each of the 15 CSF section domains with `nu` and `nv` transverse subdivisions, and the beam axis with `nx` longitudinal subdivisions. Thus:

$$
N_{\mathrm{H8}} = n_d\,n_x\,n_u\,n_v, \qquad n_d = 15.
$$

### 2.1 Bending observable

The monitored scalar is the **minimum nodal vertical displacement** in the solved mesh, in millimetres:

```python
u_bending = float(data["displacement"][:, 2].min())
```

It is deliberately a displacement observable, not a stress or strain measure. The recorded bending load resultant is approximately `Fz = -42475.257642 N`, with `My = 2.12376288e7 N mm` (consistent across all three bending meshes).

### 2.2 Torsion observable

The monitored scalar is the **rotation of the midspan section**, in radians, reconstructed from the solved nodal displacement field using the project's existing routine:

```python
theta_torsion = float(observable(data, "torsion"))
```

The recorded torsional moment resultant is approximately `Mx = -42441.3182 N mm`; the net applied force is numerically zero. The definition of this observable is implemented in `audit.py`.

### 2.3 Relative-change criterion

For two successive meshes, where `q_coarse` is the response on the earlier/coarser mesh and `q_refined` is the response on its refinement, compute the relative percentage change:

$$
\delta_{\mathrm{rel}}(\%) = 100\,\frac{\left|q_{\mathrm{refined}}-q_{\mathrm{coarse}}\right|}{\left|q_{\mathrm{coarse}}\right|}.
$$

The mesh pair passes when $\delta_{\mathrm{rel}} \leq 0.2\%$.

Two **independent checks** are made for each problem:

1. **Longitudinal:** increase `nx` while holding `nu` and `nv` fixed.
2. **Transverse:** increase `nu` and `nv` while holding `nx` fixed.

Only one refinement direction changes in each comparison; the physical model, constraints and loads stay unchanged. These checks quantify mesh sensitivity of the **specified displacement observable** under the tested refinements. They are **not a rigorous upper bound on error against an exact solution** and do not establish convergence of every displacement component or stress field.

## 3. Planned mesh sequences

### Bending

| Case | `nx` | `nu` | `nv` | H8 elements | Role |
| --- | ---: | ---: | ---: | ---: | --- |
| B1 | 160 | 4 | 4 | 38,400 | Longitudinal baseline |
| **B2** | **320** | **4** | **4** | **76,800** | Longitudinal refinement; candidate production mesh |
| B3 | 320 | 6 | 6 | 172,800 | Transverse refinement of B2 |

Compare **B1 -> B2** for longitudinal sensitivity and **B2 -> B3** for transverse sensitivity.

### Torsion

| Case | `nx` | `nu` | `nv` | H8 elements | Role |
| --- | ---: | ---: | ---: | ---: | --- |
| T1 | 60 | 8 | 8 | 57,600 | Longitudinal baseline |
| **T2** | **80** | **8** | **8** | **76,800** | Longitudinal refinement; candidate production mesh |
| T3 | 80 | 10 | 10 | 120,000 | Transverse refinement of T2 |

Compare **T1 -> T2** for longitudinal sensitivity and **T2 -> T3** for transverse sensitivity.

The two load cases do **not** have to use identical mesh dimensions: their observables and mesh sensitivities differ.

## 4. Reproduce the six FEM3D solutions

Start in `I-Shape_convergence_study`, with the project's working Python environment activated, its dependencies installed (including a compatible OpenSeesPy build), and `fem_driver.py` configured to use MUMPS as its primary solver.

To reproduce from scratch, generate all six solutions in separate `results/reproduction/` directories. The published B2 and T2 checkpoints are not deleted or overwritten.

```bash
# Run from I-Shape_convergence_study.
# Independent reproduction: preserve the published reference checkpoints.

mkdir -p \
  results/reproduction/fem_bending/B1 results/reproduction/fem_bending/B2 results/reproduction/fem_bending/B3 \
  results/reproduction/fem_torsion/T1 results/reproduction/fem_torsion/T2 results/reproduction/fem_torsion/T3
```

Run the following commands in order. `set -e` stops the sequence on a failed or timed-out solve; the `timeout` is a runtime safeguard, **not** part of the mathematical convergence criterion.

```bash
set -e

# BENDING: longitudinal pair, then transverse refinement.
timeout -k 10s 20m python -u fem_driver.py \
  cases/tapered_bending_5_8.yaml results/reproduction/fem_bending/B1/solution.npz \
  --nx 160 --nu 4 --nv 4

timeout -k 10s 20m python -u fem_driver.py \
  cases/tapered_bending_5_8.yaml results/reproduction/fem_bending/B2/solution.npz \
  --nx 320 --nu 4 --nv 4

timeout -k 10s 20m python -u fem_driver.py \
  cases/tapered_bending_5_8.yaml results/reproduction/fem_bending/B3/solution.npz \
  --nx 320 --nu 6 --nv 6

# TORSION: longitudinal pair, then transverse refinement.
timeout -k 10s 20m python -u fem_driver.py \
  cases/tapered_torsion_12_10.yaml results/reproduction/fem_torsion/T1/solution.npz \
  --nx 60 --nu 8 --nv 8

timeout -k 10s 20m python -u fem_driver.py \
  cases/tapered_torsion_12_10.yaml results/reproduction/fem_torsion/T2/solution.npz \
  --nx 80 --nu 8 --nv 8

timeout -k 10s 20m python -u fem_driver.py \
  cases/tapered_torsion_12_10.yaml results/reproduction/fem_torsion/T3/solution.npz \
  --nx 80 --nu 10 --nv 10
```

For **each** run, require a successful process exit and the driver message `status=solved_opensees`. A saved file alone is not sufficient proof of a valid solution; proceed to the independent checks below. If a timeout is triggered on different hardware, investigate or adjust the runtime limit without silently changing the mesh or tolerance.

## 5. Validate the solutions and calculate convergence

Execute the following block **after all six solutions have been generated**. It reads the new NPZ outputs, uses the repository's `audit.check(..., solved=True)` on every case, extracts the appropriate physical observable and computes all four relative changes **directly from the saved solutions**.

```bash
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
```

The individual `audit.check` calls must finish without raising an exception. All four printed convergence comparisons must be `PASS`.

## 6. Recorded results of the successful campaign

### 6.1 Bending

| Case | Nodes | H8 elements | Minimum nodal `uz` (mm) |
| --- | ---: | ---: | ---: |
| B1 | 46,529 | 38,400 | -1.716664179 |
| **B2** | **92,769** | **76,800** | **-1.718149852** |
| B3 | 196,773 | 172,800 | -1.718827049 |

| Direction | Mesh comparison | Relative change | Criterion |
| --- | --- | ---: | --- |
| Longitudinal | B1 -> B2 | **0.08654418%** | PASS (<= 0.2%) |
| Transverse | B2 -> B3 | **0.03941432%** | PASS (<= 0.2%) |

### 6.2 Torsion

| Case | Nodes | H8 elements | Midspan rotation `theta(L/2)` (rad) |
| --- | ---: | ---: | ---: |
| T1 | 64,477 | 57,600 | -2.272922266079e-04 |
| **T2** | **85,617** | **76,800** | **-2.274754436196e-04** |
| T3 | 131,301 | 120,000 | -2.278516286379e-04 |

| Direction | Mesh comparison | Relative change | Criterion |
| --- | --- | ---: | --- |
| Longitudinal | T1 -> T2 | **0.08060857%** | PASS (<= 0.2%) |
| Transverse | T2 -> T3 | **0.16537390%** | PASS (<= 0.2%) |

Every reported solve finished with `status=solved_opensees` and exit code 0. All six output files passed their corresponding `audit.check` calls.

## 7. Mesh-selection decision and retained outputs

The candidate mesh for each load case is accepted because **both directional comparisons** satisfy the preselected 0.2% criterion for that case's monitored response. The further refined mesh (B3 or T3) serves as a verification run, not the default production mesh.

| Load case | Selected solution | Mesh (`nx x nu x nv`) | H8 elements | Monitored response |
| --- | --- | --- | ---: | --- |
| **Bending** | `results/fem_bending/B2/solution.npz` | **320 x 4 x 4** | **76,800** | `uz,min = -1.718149852 mm` |
| **Torsion** | `results/fem_torsion/T2/solution.npz` | **80 x 8 x 8** | **76,800** | `theta(L/2) = -2.274754436196e-04 rad` |

Retain all six simulation outputs if a reader should be able to re-run the convergence verification **without rerunning OpenSees**. Alternatively, the commands in Section 4 regenerate them without any prior NPZ results. Retain the YAML definitions, `fem_driver.py`, `audit.py`, and the repository revision used for the campaign.

### Interpretation and limits

- The selected meshes are validated **for the specified displacement observables** and the explicit 0.2% mesh-sensitivity rule.
- They are not certified to the same tolerance for the entire 3D displacement field, shear stresses, section resultants or local gradients.
- This document covers **only the tapered, longitudinally variable-material scenario**. The tapered constant-material and prismatic constant-material scenarios require their own case runs and convergence evidence.
- Exact numerical repetition also depends on the software build and numerical environment; record the repository commit and relevant Python/OpenSeesPy solver versions when archiving the study.

## YAML inputs

The element count and order in each filename apply to CSF–CUF. FEM3D takes its mesh dimensions from `--nx`, `--nu` and `--nv`.

Each row follows the references stored in the case and problem files. Links open the files on GitHub. Run the shell commands from the working directory specified in the guide.

| Case | Problem | Model |
|---|---|---|
| [`cases/tapered_bending_5_8.yaml`](../cases/tapered_bending_5_8.yaml) | [`bending_problem.yaml`](../problems/bending_problem.yaml) | [`model_cuf.yaml`](../models/model_cuf.yaml) |
| [`cases/tapered_torsion_12_10.yaml`](../cases/tapered_torsion_12_10.yaml) | [`torsion_halfwave.yaml`](../problems/torsion_halfwave.yaml) | [`model_cuf.yaml`](../models/model_cuf.yaml) |
