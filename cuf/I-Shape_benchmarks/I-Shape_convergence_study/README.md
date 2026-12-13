# DRAFT

# I-Section Convergence Study - CSF–CUF and FEM3D

This directory contains the reproducible numerical-convergence studies for an I-shaped beam represented by a **Continuous Section Field (CSF)**. Two physical models are considered: a **prismatic, constant-material** beam and a **tapered beam with a longitudinally varying web material**. Each is analysed in **bending** and **torsion** using two numerical branches:

- **CSF–CUF:** a beam formulation with a 15-domain L9 cross-sectional approximation and longitudinal Lagrange finite elements.
- **FEM3D:** a conforming H8 (`stdBrick`) solid discretization solved with OpenSees.

Both branches obtain the physical geometry, material field, loads, and boundary conditions from the CSF model and shared problem adapters. They use distinct numerical discretizations and solution systems. See [FEM3D architecture](docs/CSF_FEM3D_architecture.md) for the separation of responsibilities.

## Convergence methodology

**CSF–CUF - longitudinal h/p sensitivity.** The 15-domain L9 cross-sectional discretization is held fixed. The number of longitudinal finite elements (`e`, or *h* refinement) and their Lagrange polynomial order (`p`, or *p* refinement) are varied. For two solutions sampled at the same physical locations, the relative change is

```math
\delta_{L2}(\%) =
100\,\frac{\|\mathbf{u}_{\mathrm{refined}}-\mathbf{u}_{\mathrm{base}}\|_2}
{\|\mathbf{u}_{\mathrm{refined}}\|_2}
```

The acceptance threshold is **0.1%**. The tapered study compares **36 displacement components** (3 longitudinal stations, 4 section points, 3 displacement components); the prismatic study compares **60 components** (5 stations, 4 points, 3 components). The comparisons use the `response_eq5.txt` outputs of the fifth KKT equilibration variant. **Equilibration is a numerical-solution diagnostic, not mesh refinement.** The prismatic study tests separate *h* and *p* refinements; the tapered campaign additionally includes coarser and joint-refinement checks.

**FEM3D - H8 mesh sensitivity.** The physical CSF model is unchanged while `nx` (longitudinal subdivisions) or `nu`, `nv` (transverse subdivisions per CSF domain) are refined. The monitored observable is the **minimum nodal vertical displacement** for bending or the **midspan section rotation** for torsion. For a coarser and a refined mesh, the relative change is

```math
\delta_q(\%) =
100\,\frac{|q_{\mathrm{refined}}-q_{\mathrm{coarse}}|}
{|q_{\mathrm{coarse}}|}
```
The acceptance threshold is **0.2%** for both the longitudinal and transverse mesh comparisons. FEM3D checkpoints are checked with `audit.py` in addition to the observable comparison.

**Interpretation.** These criteria demonstrate stability of the **specified displacement observables under the tested refinements**. They are not certified error bounds for the exact elasticity solution or convergence claims for every stress, strain, displacement component, or local gradient. In particular, the CUF studies **do not claim transverse convergence from 15 to 60 L9 domains**; the separate, computationally expensive 60-domain experiments are outside these campaigns.

## Completed campaigns and detailed reproduction guides

Each guide contains its actual input files, full sequence of convergence runs, output locations, acceptance checks, recorded numerical results, and selection rationale. The following **four campaigns (eight bending/torsion selections)** meet their stated criteria.

| Physical model | Numerical branch | Bending | Torsion | Detailed procedure |
|---|---|---|---|---|
| Prismatic, constant material | CSF–CUF, 15 L9 domains | PASS | PASS | [CUF prismatic longitudinal h/p convergence](docs/CSF_CUF_prismatic_longitudinal_convergence_reproducibility.md) |
| Tapered, varying web material | CSF–CUF, 15 L9 domains | PASS | PASS | [CUF tapered longitudinal h/p convergence](docs/CSF_CUF_longitudinal_convergence_reproducibility.md) |
| Prismatic, constant material | FEM3D OpenSees H8 | PASS | PASS | [FEM3D prismatic mesh convergence](docs/CSF_FEM3D_prismatic_convergence_reproducibility.md) |
| Tapered, varying web material | FEM3D OpenSees H8 | PASS | PASS | [FEM3D tapered mesh convergence](docs/CSF_FEM3D_convergence_reproducibility.md) |

To **reproduce the convergence evidence**, follow the relevant guide, including its refinement runs and comparison/audit commands. To **run only the already-selected numerical configurations**, use the final section of this README instead.

## Directory layout

| Path | Role |
|---|---|
| `models/` | Shared CSF section geometry and material definitions for prismatic and tapered models. |
| `problems/` | Physical bending and torsion load cases and boundary conditions. |
| [`cases/`](cases/) | 18 CSF–CUF configurations. FEM3D uses the same four selected case files as CSF–CUF. |
| `docs/` | The four detailed convergence guides and FEM3D architecture description. |
| `direct_output/` | Selected final tapered CSF–CUF displacement samples and checkpoints. |
| `prismatic_constant/output/` | Selected final prismatic CSF–CUF displacement samples and checkpoints. |
| `results/fem_bending/`, `results/fem_torsion/` | Selected final tapered FEM3D checkpoints. |
| `results/fem_prismatic/` | Selected final prismatic FEM3D checkpoints. |
| `output/` | Derived reports and post-processed output. |
| `fem_driver.py`, `audit.py` | FEM3D solver driver and model/solution validation routines. |

The YAML files are **repository inputs**: reproducing a run does not require recreating or editing them. Intermediate convergence outputs and historical experiments are intentionally excluded from this cleaned distribution. The detailed guides provide the commands needed to regenerate the convergence studies.

## YAML inputs for the selected runs

Each row follows the references stored in the case and problem files. Links open the files on GitHub. Run the shell commands from the working directory specified in the guide.


| Case | Problem | Model |
|---|---|---|
| [`cases/prismatic_bending_5_8.yaml`](cases/prismatic_bending_5_8.yaml) | [`bending_prism_problem.yaml`](problems/bending_prism_problem.yaml) | [`model_cuf_prism_p15.yaml`](models/model_cuf_prism_p15.yaml) |
| [`cases/prismatic_torsion_12_10.yaml`](cases/prismatic_torsion_12_10.yaml) | [`torsion_prism_problem.yaml`](problems/torsion_prism_problem.yaml) | [`model_cuf_prism_p15.yaml`](models/model_cuf_prism_p15.yaml) |
| [`cases/tapered_bending_5_8.yaml`](cases/tapered_bending_5_8.yaml) | [`bending_problem.yaml`](problems/bending_problem.yaml) | [`model_cuf.yaml`](models/model_cuf.yaml) |
| [`cases/tapered_torsion_12_10.yaml`](cases/tapered_torsion_12_10.yaml) | [`torsion_halfwave.yaml`](problems/torsion_halfwave.yaml) | [`model_cuf.yaml`](models/model_cuf.yaml) |


Run all commands from `I-Shape_convergence_study/`. In each case filename, the last two numbers specify the CUF longitudinal element count and polynomial order. FEM3D reads the shared physical problem and uses `--nx`, `--nu` and `--nv` for its mesh.

## Run only the selected configurations

This is the **short execution path**, not a new convergence study: it reruns the selected discretization for any desired load case **without running the coarser or further-refined verification cases**. Every solver command below is independent; run only the cases you need. The repository Python environment must already provide `csf-cuf`, its dependencies, and (for FEM3D) a compatible OpenSeesPy installation. Commands assume the **repository root** as the starting location.

### Selected settings

| Physical model | Method | Bending | Torsion |
|---|---|---|---|
| Prismatic, constant material | CSF–CUF, 15 L9 domains | `e=5, p=8` | `e=12, p=10` |
| Tapered, varying web material | CSF–CUF, 15 L9 domains | `e=5, p=8` | `e=12, p=10` |
| Prismatic, constant material | FEM3D OpenSees | `nx=320, nu=4, nv=4` (76,800 H8) | `nx=80, nu=8, nv=8` (76,800 H8) |
| Tapered, varying web material | FEM3D OpenSees | `nx=320, nu=4, nv=4` (76,800 H8) | `nx=80, nu=8, nv=8` (76,800 H8) |

First enter the study root (once):

```bash
cd cuf/I-Shape_benchmarks/I-Shape_convergence_study
```

### A. CSF–CUF, prismatic constant material

```bash
time csf-cuf cases/prismatic_bending_5_8.yaml
time csf-cuf cases/prismatic_torsion_12_10.yaml
```

Selected displacement outputs:

- `prismatic_constant/output/prismatic_l9_15/bending_e5_p8/response_eq5.txt`
- `prismatic_constant/output/prismatic_l9_15/torsion_e12_p10/response_eq5.txt`

### B. CSF–CUF, tapered with varying web material

Run from `I-Shape_convergence_study/`:

```bash
time csf-cuf cases/tapered_bending_5_8.yaml
time csf-cuf cases/tapered_torsion_12_10.yaml
```

Selected displacement outputs:

- `direct_output/cuf_bending/5_8/response_eq5.txt`
- `direct_output/cuf_torsion/12_10/response_eq5.txt`

### C. FEM3D OpenSees, prismatic constant material

Run from `I-Shape_convergence_study/`. The `mkdir -p` command creates **only missing output folders**, not model inputs. Each `fem_driver.py` invocation performs a new OpenSees solve on the selected mesh:

```bash
mkdir -p results/reproduction/fem_prismatic/bending/B2 results/reproduction/fem_prismatic/torsion/T2

time python -u fem_driver.py \
  cases/prismatic_bending_5_8.yaml results/reproduction/fem_prismatic/bending/B2/solution.npz \
  --nx 320 --nu 4 --nv 4

time python -u fem_driver.py \
  cases/prismatic_torsion_12_10.yaml results/reproduction/fem_prismatic/torsion/T2/solution.npz \
  --nx 80 --nu 8 --nv 8
```

Published reference checkpoints (not overwritten by these commands):

- `results/fem_prismatic/bending/B2/solution.npz`
- `results/fem_prismatic/torsion/T2/solution.npz`

### D. FEM3D OpenSees, tapered with varying web material

Run from `I-Shape_convergence_study/`:

```bash
mkdir -p results/reproduction/fem_bending/B2 results/reproduction/fem_torsion/T2

time python -u fem_driver.py \
  cases/tapered_bending_5_8.yaml results/reproduction/fem_bending/B2/solution.npz \
  --nx 320 --nu 4 --nv 4

time python -u fem_driver.py \
  cases/tapered_torsion_12_10.yaml results/reproduction/fem_torsion/T2/solution.npz \
  --nx 80 --nu 8 --nv 8
```

Published reference checkpoints (not overwritten by these commands):

- `results/fem_bending/B2/solution.npz`
- `results/fem_torsion/T2/solution.npz`

**Output validation:** require a successful process exit for each run. For FEM3D also require `status=solved_opensees` and validate the generated checkpoint with `audit.check(..., solved=True)` using the case-specific parameters described in the linked guides. A `.npz` file's presence alone does not establish that the solve passed validation. Running a selected case again may overwrite output files in its configured location; retain or back up any results you need before rerunning.
