# CSF-CUF / FEM3D I-shaped cantilever: complete manual reproducibility workflow

**Purpose.** Reproduce the seven stages of the final CSF-CUF benchmark on a clean working directory, using the project's existing solvers and postprocessors. All commands below are run **from the case directory** (`cuf/I-Shape_cantilever` or the equivalent clean copy). Activate the repository's Python environment first.

**Shell convention.** The command blocks in this document use **Bash**. On Windows, follow the [manual PowerShell sequence](CSF_CUF_FEM3D_Manual_Commands_PowerShell.md), including its environment setup and preparation of fresh output directories. Execute commands in order and stop if a command fails. The [FEM3D implementation review](FEM3D_REVIEW_EN.md) explains the physical-data contract and verification scope.

**Scientific scope.** The transverse CUF L9 approximation is fixed. CUF convergence is assessed independently from consecutive CUF displacement solutions under longitudinal h- and p-refinement. FEM3D selects its longitudinal H8 mesh through its separate three-grid GCI study, at fixed transverse divisions. Sectional force/moment verification and CUF-FEM3D displacement-field comparisons are **post-selection verification results, not criteria used to select either model**. No exterior-surface traction/stress comparison is included.

## 0. Prerequisites and preflight

- Use the **full** `continuous-section-field` repository and install its CSF package in the active environment. The scenario archive alone does not contain the CSF library or the repository's package configuration. Record the repository revision and dependency versions used for the new run.
- Start with fresh result directories. If the scenario includes archived results, preserve them outside the active output directories before solving. The CUF runners refuse to overwrite nonempty, unverified directories. The PowerShell guide provides the preparation commands.
- Required directories include `cases/convergence_h_v02/`, `cases/convergence_p_v02/`, `models/`, `problems/`, `adapters/`, `tools/`, and `fem3d/`.
- `tools/converge_opensees_csf.py` must be present; it runs the independent FEM3D refinement study.
- `fem3d/run_opensees_csf.py` must be present. It records native `stdBrick` Gauss stresses, as well as nodal support reactions.
- The current `tools/plot_fem3d_N_T_M_from_npz.py` must be the **native-stress v03 version**, supporting `--sampling center`.
- `tools/compare_cuf_fem3d_N_T_M.py` requires `tools/check_cuf_single_tensor_surface.py`, `tools/plot_fem3d_N_T_M_from_npz.py`, and the existing CSF/CUF code.
- For the final displacement comparison, `tools/compare_cuf_fem_displacements.py` must be available. The current CUF series runners must support `--max-steps`.
- Python packages must include the CSF package, OpenSeesPy, NumPy, SciPy, PyYAML and Matplotlib, together with the repository's declared dependencies.

Check the environment and commands:

```bash
python -c "import sys, csf, numpy, scipy, yaml, matplotlib; import openseespy.opensees as ops; print(sys.executable); print(csf.__file__); print('OpenSees:', ops.version())"
test -f tools/converge_opensees_csf.py && echo 'GCI orchestrator OK'
test -f fem3d/run_opensees_csf.py && echo 'Native-stress FEM3D driver OK'
python tools/run_cuf_h_study_v02.py --max-steps 3 --dry-run
python tools/run_cuf_p_study_v02.py --max-steps 3 --dry-run
python tools/converge_opensees_csf.py --help
python tools/compare_cuf_fem_displacements.py --help
```

Confirm that the printed Python executable and CSF source path belong to the intended environment and repository. The dry runs validate the first three configurations in each CUF study; they do not solve the model. Do not proceed if a required command or input is missing.

## 1. Solve the CSF-CUF cases (longitudinal h and p series)

The transverse L9 basis and physical CSF model remain unchanged.

**h series:** first three solutions, `N = 2, 4, 6`; `p = 12` fixed. First solve N=2 and N=4:

```bash
python tools/run_cuf_h_study_v02.py --max-steps 2
```

Then validate and reuse those two completed cases while solving N=6:

```bash
python tools/run_cuf_h_study_v02.py --max-steps 3 --skip-completed
```

On a fresh run, the second command must report that steps 001 and 002 are skipped after verification and step 003 is solved. It creates the final CUF checkpoint and its manifest together. The PowerShell guide times this command; no additional CUF solve is needed later in this workflow.

**p series:** first three solutions, `p = 2, 3, 4`; `N = 10` fixed:

```bash
python tools/run_cuf_p_study_v02.py --max-steps 3
```

These scripts write checkpoint/response/manifest records to case-defined paths under `output/cuf_convergence/` and execution reports under `diagnostics/`. Run the h and p commands sequentially. They do not use FEM3D.

For an interrupted run at the **same resolved project location**, `--skip-completed` reuses only outputs whose manifest, absolute input paths and hashes match the current inputs. It cannot generally resume archived outputs copied from another computer or directory. If a partially written or unverified directory blocks a rerun, preserve it outside the active output tree and rerun that case through the study runner. Do not edit hashes or bypass manifest checks.

## 2. Check independent CSF-CUF longitudinal convergence

```bash
python tools/check_cuf_longitudinal_convergence.py \
  --input output/cuf_convergence \
  --cases cases \
  --tolerance-pct 0.5 \
  --point 1000 -33 35
```

The program verifies six checkpoint/response pairs in a clean three-step-per-series run against their saved SHA-256 provenance and computes consecutive **CUF-to-CUF** changes of the vertical displacement at the fixed physical point `P = (1000, -33, 35) mm`. The study rule requires **two consecutive relative changes no greater than 0.5%**, applied separately to h and p series. It is a **displacement stabilization criterion**, not an estimate of convergence of the entire stress field.

Previously observed first passing configurations (reference values, to be checked on the new run):

| Study | First two-increment pass | Tip displacement u_z(P) |
|---|---|---:|
| h, p=12 fixed | N=6 | -80.41228828343 mm |
| p, N=10 fixed | p=4 | -80.34557893125 mm |

Check that the new report identifies these first passing configurations. If it does not, investigate the inputs and results before continuing with the final benchmark comparisons.

Use **N = 6, p = 12**, the first passing h-series configuration, for every final CUF comparison. Its case is `cases/convergence_h_v02/step_003.yaml`. The p-series result (N=10, p=4) is a separate refinement-path result, not the final reference. Do not combine the independently selected N and p without solving that combination. The fixed L9 basis is a prescribed numerical choice. The selected solution does not establish joint h–p optimality or transverse convergence.

Output: `diagnostics/cuf_longitudinal_convergence/<dataset-hash>/` with `h_series.csv`, `p_series.csv`, `convergence_h.png`, `convergence_p.png`, the Markdown report, and `provenance.json`.

## 3. Solve FEM3D and perform its independent GCI study

Use the GCI orchestrator with the **native-stress OpenSees driver**:

```bash
python tools/converge_opensees_csf.py \
  cases/convergence_p_v02/step_003.yaml \
  --driver fem3d/run_opensees_csf.py \
  --method gci \
  --nx 20 40 60 80 100 125 \
  --nu 6 --nv 6 \
  --point 1000 -33 35 \
  --tolerance-pct 0.5 \
  --run-all \
  --output-root fem3d/convergence_gci
```

This generates **a new uniquely numbered** `fem3d/convergence_gci/run_NNNN/` directory and a `convergence_result.json`. The GCI is computed from three FEM3D mesh levels based on the displacement `u_z(P)`; transverse H8 subdivisions per CSF domain are fixed at `nu=6`, `nv=6`. The 0.5% threshold is study-specific. The Richardson/GCI estimate **assumes** asymptotic behavior; the script does not independently verify that regime and does not certify stress-field convergence.

The final benchmark study selected `80 x 6 x 6` (25,920 H8 elements) with GCI `0.47775504%`, observed order 1.8328233, triplet (40,60,80), and u_z(P) = -80.1231155666 mm; **do not hard-code this result** for the clean replication.

### Select the FEM3D checkpoint from this run

Use the **actual new run directory printed by the GCI program**. For example, if it reports `run_0001`, set:

```bash
GCI_RUN=fem3d/convergence_gci/run_0001
```

Do not automatically assume the new run number is `0001` if the directory is not empty.

Then extract and validate the selected checkpoint, using the actual fields in `convergence_result.json`:

```bash
FEM_NPZ=$(python - "$GCI_RUN" <<'PY'
import json
import sys
from pathlib import Path
import numpy as np

run = Path(sys.argv[1]).resolve()
d = json.loads((run / 'convergence_result.json').read_text(encoding='utf-8'))
if (d.get('method') != 'gci'
        or d.get('status') != 'gci_selection_criterion_met'
        or d.get('gci_selection_criterion_met') is not True):
    raise SystemExit('The GCI study did not select an eligible mesh.')
step = d.get('selected_step')
if type(step) is not int or step < 1:
    raise SystemExit('Invalid selected_step in GCI result.')
checkpoint = run / f'step_{step:03d}' / 'solution.npz'
if not checkpoint.is_file():
    raise SystemExit(f'Missing selected checkpoint: {checkpoint}')
with np.load(checkpoint, allow_pickle=False) as f:
    if 'gauss_stress' not in f:
        raise SystemExit('Selected checkpoint lacks native OpenSees gauss_stress.')
    if not np.isfinite(f['gauss_stress']).all():
        raise SystemExit('Nonfinite native OpenSees Gauss stresses.')
    if 'mesh_divisions' not in f or list(map(int, f['mesh_divisions'])) != d.get('selected_mesh_divisions'):
        raise SystemExit('Selected checkpoint and GCI mesh do not agree.')
print(checkpoint)
PY
)

echo "Selected native-stress FEM3D checkpoint: $FEM_NPZ"
```

The saved native stresses are the eight six-component OpenSees Gauss stresses per H8 element. Save the original `convergence_result.json`, `manifest.json` and selected NPZ, including their checksums, as the FEM3D study evidence.

## 4. Prepare the final comparison checkpoints

Use the **N=6, p=12 CUF checkpoint already produced in stage 1 and verified in stage 2**, together with its `step_manifest.json`. Repeating a direct CUF solve in that directory would replace the checkpoint without refreshing the study manifest.

The recorded final comparisons use a separate FEM3D execution at the selected mesh. After checking that the new GCI run selects 80 × 6 × 6, run:

```bash
python fem3d/run_opensees_csf.py \
  cases/convergence_p_v02/step_003.yaml \
  fem3d/solution_NTM_80.npz \
  --nx 80 --nu 6 --nv 6
```

The FEM case is a physical-problem entry point: its CUF-specific N=10 and p=4 do not control the H8 mesh. Both cases reference `problems/geometry_material_80pct_composite.yaml`, which refers to `models/i_shaped_taper80_l9_web3.yaml`. Physical geometry and material data are supplied through CSF APIs; loads and constraints use the problem adapters. The numerical mesh is generated by the respective solver. If a new GCI run selects another mesh, investigate the difference before claiming replication of the published benchmark.

The CUF checkpoint is `output/cuf_convergence/h_v02/step_003/csf_cuf_h_v02_step_003_eq1.cuf.npz`. Both subsequent comparisons must use this checkpoint and `fem3d/solution_NTM_80.npz`.

For timing, use the separate measurements in the PowerShell guide and run without another solver in parallel. The archived end-to-end times were **134.3671455 s for a direct CUF execution** and **60.807686 s for a direct FEM3D execution**. The new timing of the third h-series step also includes verification of the two skipped checkpoints and execution-report writing. Label that value as an **orchestrated third-step time**; it is not the same timing protocol as the archived direct CUF measurement. All values depend on the implementation and machine and include more than the linear solve.

## 5. Compare the three-dimensional displacement fields

```bash
python tools/compare_cuf_fem_displacements.py \
  --case cases/convergence_h_v02/step_003.yaml \
  --cuf output/cuf_convergence/h_v02/step_003/csf_cuf_h_v02_step_003_eq1.cuf.npz \
  --fem3d fem3d/solution_NTM_80.npz \
  --fem-reference-case-name csf_cuf_p_v02_step_003 \
  --sampling both
```

This postprocessor compares all three displacement components at identical physical coordinates: 25,920 element centers and 31,185 nodes. No clamp exclusion is applied. Retain the generated `summary.md`, `summary.json`, CSV/NPZ files and figures under the displacement comparison output directory. The relative vector L2 differences are 0.3583452% (centers), 0.3604194% (nodes) and 0.358272% (volume-weighted centers). These are inter-model discrepancies, not errors against an exact solution.

## 6. Recover sectional actions separately (optional diagnostic)

```bash
python tools/plot_cuf_N_T_M_from_npz.py --case cases/convergence_h_v02/step_003.yaml --points 20
python tools/plot_fem3d_N_T_M_from_npz.py --case cases/convergence_p_v02/step_003.yaml --fem-npz fem3d/solution_NTM_80.npz --sampling center --points 20
```

CUF evaluates stress from its solved displacement field using the existing stress evaluator and CSF constitutive and sectional providers. FEM3D uses the arithmetic mean of the eight native OpenSees Gauss stresses per H8 cell (P0 recovery), not a native center-point stress. The standalone CUF sampling need not coincide with FEM3D centers; use the next stage for matched sections. Neither solver is rerun.

## 7. Compare N, Tz and My at matched sections

```bash
python tools/compare_cuf_fem3d_N_T_M.py \
  --cuf-case cases/convergence_h_v02/step_003.yaml \
  --fem-case cases/convergence_p_v02/step_003.yaml \
  --fem-npz fem3d/solution_NTM_80.npz \
  --points 20 --exclude-start-mm 100 \
  --output-dir diagnostics/cuf_fem3d_N_T_M_exclude100
```

Then evaluate the 200 mm cutoff in a separate output directory:

```bash
python tools/compare_cuf_fem3d_N_T_M.py \
  --cuf-case cases/convergence_h_v02/step_003.yaml \
  --fem-case cases/convergence_p_v02/step_003.yaml \
  --fem-npz fem3d/solution_NTM_80.npz \
  --points 20 --exclude-start-mm 200 \
  --output-dir diagnostics/cuf_fem3d_N_T_M_exclude200
```

The 20 physical stations are x = 6.25 + 50k mm (k=0,...,19). The cutoffs affect only the quantitative evaluation: 18 and 16 stations respectively. They are not established physical bounds of the clamp-affected region. Its extent is reserved for future work. Retain the complete plots and CSV, the evaluated CSV, comparison report and provenance, including the native FEM3D center subdirectory.

## Acceptance and archiving checklist

| Stage | Required evidence |
|---|---|
| 1 | Three solved CUF h cases and three p cases, responses and manifests |
| 2 | Independent successive-change results and first passing cases |
| 3 | GCI manifest, convergence result, selected native-stress NPZ |
| 4 | Final CUF and FEM3D checkpoints, case files, timing records |
| 5 | Full displacement comparison, summaries and paired data |
| 6 | Optional separate sectional-action diagnostics |
| 7 | Matched sectional CSVs, plots, reports and provenance for both cutoffs |

Archive the source revision, dependency versions, physical model and problem, numerical cases and adapters together with the outputs. See [benchmark results and traceability](CSF_CUF_FEM3D_Benchmark_Results.md) for the recorded values and checkpoint identities. Numerical equivalence, not necessarily bitwise identity or identical timing across platforms, is the reproducibility objective. The exploratory crossed h–p study is separate and is not required to reproduce this benchmark.
