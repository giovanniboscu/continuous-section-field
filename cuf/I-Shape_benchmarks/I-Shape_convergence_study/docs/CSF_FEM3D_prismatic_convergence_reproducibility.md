# Reproducible FEM3D Mesh-Convergence Study

## Prismatic I-section with constant material properties

**Purpose.** Establish reproducible three-dimensional finite-element (FEM3D) displacement references for the bending and torsion of a **prismatic, homogeneous I-shaped beam** defined by the Continuous Section Field (CSF) model. Select one computationally economical H8 mesh for each load case, supported by explicit longitudinal and transverse mesh-sensitivity checks with a **0.2% relative-change tolerance**.

This is a **self-contained reproduction procedure**. It specifies the physical inputs, numerical observables, mesh sequences, execution commands, validation procedure, recorded results and mesh-selection decision. Every FEM3D solution is regenerated from the case definitions; previously saved CUF or FEM3D solutions are **not** used as input.

## 1. Starting point and intended result

The starting point is **one prismatic CSF beam model** and **two distinct physical load cases**. Both load cases refer to the same constant geometry and material distribution, but are solved separately with OpenSees eight-node solid elements (`stdBrick`, H8).

| Item | Definition |
| --- | --- |
| Working directory | `cuf/I-Shape_benchmarks/I-Shape_convergence_study` (the directory containing `fem_driver.py`) |
| Physical CSF model | [`models/model_cuf_prism_p15.yaml`](../models/model_cuf_prism_p15.yaml) |
| Bending case | [`cases/prismatic_bending_5_8.yaml`](../cases/prismatic_bending_5_8.yaml) |
| Bending problem | [`problems/bending_prism_problem.yaml`](../problems/bending_prism_problem.yaml) |
| Torsion case | [`cases/prismatic_torsion_12_10.yaml`](../cases/prismatic_torsion_12_10.yaml) |
| Torsion problem | [`problems/torsion_prism_problem.yaml`](../problems/torsion_prism_problem.yaml) |
| FEM3D driver | `fem_driver.py` |
| Validation and observables | `audit.py`: `check()` and `observable()` |
| Solver | OpenSees with MUMPS as the primary linear-system solver |
| Mesh family | Conforming H8 solids, constructed over 15 CSF section domains |
| Acceptance threshold | **0.2%** change in the specified displacement observable |

### 1.1 Physical beam

The physical model is specified by [`models/model_cuf_prism_p15.yaml`](../models/model_cuf_prism_p15.yaml). Its two longitudinal CSF stations have identical polygon geometry and material weights; the YAML anchor/alias makes the second station reuse the first station's polygon definitions.

| Property | Value |
| --- | --- |
| Length, $L$ | 1,000 mm |
| Cross-section | Prismatic double-T / I-section |
| Total section depth | 150 mm |
| Clear web height | 100 mm |
| Flange width | Approximately 66.667 mm |
| Flange thickness | 25 mm |
| Web thickness | 25 mm |
| CSF domains | 15: six top-flange, three web and six bottom-flange domains |
| Young's modulus | $E=71{,}700\ \mathrm{MPa}$ in all domains and along the full beam |
| Poisson's ratio | $\nu=0.3$ |
| Units | mm, N and MPa |

The **YAML model and shared CSF APIs are authoritative**; the table is a human-readable description, not a second geometry or constitutive definition.

### 1.2 Case-to-model connections

The two case files must lead to the same prismatic model through their respective problem definitions:

```text
cases/prismatic_bending_5_8.yaml
  -> problems/bending_prism_problem.yaml
     -> models/model_cuf_prism_p15.yaml

cases/prismatic_torsion_12_10.yaml
  -> problems/torsion_prism_problem.yaml
     -> models/model_cuf_prism_p15.yaml
```

The bending case uses the shared `surface_halfwave_transverse_supported` adapter; the torsion case uses `torsion_halfwave_transverse_supported`. The physical load definitions are read through the established CSF–CUF problem APIs. The FEM3D driver does not implement a separate parser or independent physical model.

### 1.3 Target of the study

For **each** load case, the objective is to:

1. Solve three meshes, changing only one refinement direction per comparison.
2. Validate every computed checkpoint against the CSF physical description and numerical balance checks.
3. Extract one clearly defined displacement observable.
4. Check that its relative change is at most 0.2% under both longitudinal and transverse refinement.
5. Retain the **less expensive candidate mesh**, with the finer transverse mesh used as verification.

**Scope.** This is an observable-based FEM3D mesh-sensitivity study. It does not establish a bound on exact-solution error, demonstrate convergence of the complete stress field, or compare pointwise CUF and FEM3D fields.

## 2. Numerical model and convergence method

### 2.1 H8 discretization

The FEM3D branch obtains the section domains, geometry and material states from CSF. It builds its own conforming H8 mesh and solves the three-dimensional elasticity problem with OpenSees, independently of the CUF solution system.

For each of the 15 transverse CSF domains, the driver uses `nu` and `nv` subdivisions and uses `nx` subdivisions along the beam axis. The resulting number of H8 elements is

$$
N_{\mathrm{H8}}=n_d\,n_x\,n_u\,n_v,\qquad n_d=15.
$$

Here `nx`, `nu` and `nv` are **meshing parameters**, not changes to the physical CSF model. Isoparametric H8 geometry, element-level material sampling and finite-element load integration are responsibilities of the FEM3D discretization; the underlying geometry, constitutive law, loading and boundary conditions remain supplied through the CSF–CUF interfaces.

### 2.2 Bending: monitored displacement

The bending case applies the prescribed transverse half-wave surface load on the named bottom-flange edges. The recorded applied resultants are approximately

- $F_z=-42{,}441.31815784\ \mathrm{N}$;
- $M_y=2.12206591\times10^7\ \mathrm{N\,mm}$.

The monitored scalar is the **minimum nodal displacement in the global $z$ direction**:

```python
u_bending = float(observable(data, "bending"))
# Equivalent to: float(data["displacement"][:, 2].min())
```

This observable is reported in millimetres. It is not a stress or strain measure.

### 2.3 Torsion: monitored rotation

The torsion case applies the prescribed opposing half-wave line loads. The total force is numerically zero and the applied twisting moment is approximately

$$
M_x=-42{,}441.3182\ \mathrm{N\,mm}.
$$

The monitored scalar is the **rotation of the midspan section**, $\theta(L/2)$, reconstructed from the solved nodal displacement field using the shared audit routine:

```python
theta_torsion = float(observable(data, "torsion"))
```

This observable is reported in radians; its numerical definition is implemented in `audit.py`.

### 2.4 Acceptance criterion

For an earlier/coarser mesh response $q_c$ and a subsequently refined mesh response $q_r$, define

$$
\delta_{\mathrm{rel}}(\%)=100\,\frac{|q_r-q_c|}{|q_c|}.
$$

The comparison is accepted when

$$
\delta_{\mathrm{rel}}\leq 0.2\%.
$$

Two separate comparisons are required for **each** load case:

1. **Longitudinal:** increase `nx`, leaving `nu` and `nv` unchanged.
2. **Transverse:** increase `nu` and `nv`, leaving `nx` unchanged.

The physical model, applied loads and constraints must be identical within a three-mesh sequence. The criterion measures **relative change between the specified meshes**, not the absolute discretization error.

## 3. Mesh sequences and comparisons

### 3.1 Bending

| Case | `nx` | `nu` | `nv` | H8 elements | Role |
| --- | ---: | ---: | ---: | ---: | --- |
| B1 | 160 | 4 | 4 | 38,400 | Longitudinal baseline |
| **B2** | **320** | **4** | **4** | **76,800** | Longitudinal refinement and candidate production mesh |
| B3 | 320 | 6 | 6 | 172,800 | Transverse verification of B2 |

Compare **B1 → B2** for longitudinal sensitivity and **B2 → B3** for transverse sensitivity.

### 3.2 Torsion

| Case | `nx` | `nu` | `nv` | H8 elements | Role |
| --- | ---: | ---: | ---: | ---: | --- |
| T1 | 60 | 8 | 8 | 57,600 | Longitudinal baseline |
| **T2** | **80** | **8** | **8** | **76,800** | Longitudinal refinement and candidate production mesh |
| T3 | 80 | 10 | 10 | 120,000 | Transverse verification of T2 |

Compare **T1 → T2** for longitudinal sensitivity and **T2 → T3** for transverse sensitivity. Bending and torsion use different meshes because the observed responses have different numerical sensitivities.

## 4. Reproduce the six FEM3D solutions from scratch

Open a shell in `I-Shape_convergence_study`, activate the working Python environment and ensure the project packages, NumPy and an appropriate OpenSeesPy build are installed. The `csf` package must be importable, `fem_driver.py` must be configured to use MUMPS and `audit.py` must be the **model-independent version that queries CSF for the expected material properties**, rather than imposing a hard-coded material variation.

### 4.1 Prepare independent reproduction outputs

The commands below generate new results in `results/reproduction/`. They do not delete or overwrite the published FEM3D reference checkpoints.

```bash
# Run from I-Shape_convergence_study.

mkdir -p \
  results/reproduction/fem_prismatic/bending/B1 \
  results/reproduction/fem_prismatic/bending/B2 \
  results/reproduction/fem_prismatic/bending/B3 \
  results/reproduction/fem_prismatic/torsion/T1 \
  results/reproduction/fem_prismatic/torsion/T2 \
  results/reproduction/fem_prismatic/torsion/T3
```

### 4.2 Run bending, then torsion

Execute the six commands below in sequence. `set -e` makes the shell stop at the first failed command. The 20-minute `timeout` is a runtime safeguard and may need adjustment on different hardware; it is **not part of the mathematical acceptance criterion**.

```bash
set -e

# BENDING: longitudinal pair and transverse refinement.
timeout -k 10s 20m python -u fem_driver.py \
  cases/prismatic_bending_5_8.yaml \
  results/reproduction/fem_prismatic/bending/B1/solution.npz \
  --nx 160 --nu 4 --nv 4

timeout -k 10s 20m python -u fem_driver.py \
  cases/prismatic_bending_5_8.yaml \
  results/reproduction/fem_prismatic/bending/B2/solution.npz \
  --nx 320 --nu 4 --nv 4

timeout -k 10s 20m python -u fem_driver.py \
  cases/prismatic_bending_5_8.yaml \
  results/reproduction/fem_prismatic/bending/B3/solution.npz \
  --nx 320 --nu 6 --nv 6

# TORSION: longitudinal pair and transverse refinement.
timeout -k 10s 20m python -u fem_driver.py \
  cases/prismatic_torsion_12_10.yaml \
  results/reproduction/fem_prismatic/torsion/T1/solution.npz \
  --nx 60 --nu 8 --nv 8

timeout -k 10s 20m python -u fem_driver.py \
  cases/prismatic_torsion_12_10.yaml \
  results/reproduction/fem_prismatic/torsion/T2/solution.npz \
  --nx 80 --nu 8 --nv 8

timeout -k 10s 20m python -u fem_driver.py \
  cases/prismatic_torsion_12_10.yaml \
  results/reproduction/fem_prismatic/torsion/T3/solution.npz \
  --nx 80 --nu 10 --nv 10
```

For **every** run require a zero process exit code and the driver message `status=solved_opensees`. A saved `.npz` file alone does not demonstrate a valid solution; all six outputs must also pass the audit below.

## 5. Validate the checkpoints and calculate all convergence changes

Run this block after the six solutions have been generated. It checks each checkpoint against the **prismatic CSF model through the unified `audit.check`**, extracts its monitored response and evaluates every refinement pair directly from the newly generated files. It also checks that the checkpoint identifies the intended prismatic model, preventing accidental reuse of a different scenario.

```bash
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
```

The `audit.check()` calls must finish without exceptions and all four convergence comparisons must print `PASS`. The audit verifies the stored FEM3D mesh and solution fields, material states against the CSF provider, the supported boundary conditions, applied force and moment resultants, and global equilibrium.

## 6. Recorded results of the successful campaign

All six solves completed with `status=solved_opensees` and exit code zero; the corresponding checkpoints passed the unified audit. These are the observed results of the prismatic, constant-material campaign.

### 6.1 Bending

| Case | Nodes | H8 elements | Minimum nodal $u_z$ (mm) |
| --- | ---: | ---: | ---: |
| B1 | 46,529 | 38,400 | -0.696597831 |
| **B2** | **92,769** | **76,800** | **-0.696878839** |
| B3 | 196,773 | 172,800 | -0.697154658 |

| Direction | Mesh comparison | Relative change | Criterion |
| --- | --- | ---: | --- |
| Longitudinal | B1 → B2 | **0.04034007%** | PASS (≤ 0.2%) |
| Transverse | B2 → B3 | **0.03957917%** | PASS (≤ 0.2%) |

### 6.2 Torsion

| Case | Nodes | H8 elements | Midspan rotation $\theta(L/2)$ (rad) |
| --- | ---: | ---: | ---: |
| T1 | 64,477 | 57,600 | -1.749833967614e-04 |
| **T2** | **85,617** | **76,800** | **-1.751776156275e-04** |
| T3 | 131,301 | 120,000 | -1.754474947166e-04 |

| Direction | Mesh comparison | Relative change | Criterion |
| --- | --- | ---: | --- |
| Longitudinal | T1 → T2 | **0.11099274%** | PASS (≤ 0.2%) |
| Transverse | T2 → T3 | **0.15406026%** | PASS (≤ 0.2%) |

## 7. Mesh-selection decision and retained outputs

For each load case, the candidate mesh is selected because the monitored response satisfies **both** the longitudinal and transverse 0.2% mesh-sensitivity checks. The more finely subdivided transverse mesh is retained as **verification evidence**, not selected by default as the production reference.

| Load case | Selected solution | Selected mesh (`nx x nu x nv`) | H8 elements | Monitored response |
| --- | --- | --- | ---: | --- |
| **Bending** | `results/fem_prismatic/bending/B2/solution.npz` | **320 x 4 x 4** | **76,800** | $u_{z,\min}=-0.696878839\ \mathrm{mm}$ |
| **Torsion** | `results/fem_prismatic/torsion/T2/solution.npz` | **80 x 8 x 8** | **76,800** | $\theta(L/2)=-1.751776156275\times10^{-4}\ \mathrm{rad}$ |

Keep the six NPZ files if readers should be able to re-run the audit and mesh comparisons **without** running OpenSees. Otherwise, Section 4 regenerates all six solutions without any prior NPZ checkpoints. For full reproducibility, also retain the five relevant YAML files (one model, two cases and two problems), `fem_driver.py`, the unified `audit.py`, and the repository revision used for the reported runs.

### Interpretation and limits

- The 0.2% criterion is a **mesh-to-mesh change threshold** for the selected displacement observable, not a certified maximum error against the exact elasticity solution.
- It does not imply the same accuracy for local stresses, strain gradients, all displacement components, or section resultants.
- The reported results refer exclusively to the **prismatic I-section with constant material properties** and the bending and torsion problems defined by the files listed in Section 1.
- Runtime and last digits may vary with hardware, Python/OpenSeesPy versions and linear solver configuration. Record the repository commit and numerical software versions when archiving the campaign.

## YAML inputs

The element count and order in each filename apply to CSF–CUF. FEM3D takes its mesh dimensions from `--nx`, `--nu` and `--nv`.

Each row follows the references stored in the case and problem files. Links open the files on GitHub. Run the shell commands from the working directory specified in the guide.

| Case | Problem | Model |
|---|---|---|
| [`cases/prismatic_bending_5_8.yaml`](../cases/prismatic_bending_5_8.yaml) | [`bending_prism_problem.yaml`](../problems/bending_prism_problem.yaml) | [`model_cuf_prism_p15.yaml`](../models/model_cuf_prism_p15.yaml) |
| [`cases/prismatic_torsion_12_10.yaml`](../cases/prismatic_torsion_12_10.yaml) | [`torsion_prism_problem.yaml`](../problems/torsion_prism_problem.yaml) | [`model_cuf_prism_p15.yaml`](../models/model_cuf_prism_p15.yaml) |
