# CSF-CUF / FEM3D I-shaped cantilever - Linux reproducibility workflow

**Revision 06 | Linux Bash | Direct execution first**

This guide provides two independent ways to use the benchmark: execute the previously selected configurations directly, or reproduce the refinement studies that established their selection. All analysis commands are issued from `cuf/I-Shape_cantilever` in the complete `continuous-section-field` repository, with the intended Python environment active. Run the commands sequentially in the same Bash session and stop on errors. Choose the direct-execution path (Section 1) or the convergence path (Section 3), then continue with Section 4. Section 4 never assigns a default FEM3D checkpoint.

## 1. Selected configurations and direct execution

The following are the configurations selected for the original, unchanged physical problem. They share the CSF geometry and material model and the problem definition; neither solver reconstructs the physical model independently. The numerical discretizations are separate.

| Parameter | CSF-CUF | FEM3D (OpenSees) |
|---|---|---|
| Case file | `cases/convergence_h_v02/step_003.yaml` | `cases/convergence_p_v02/step_003.yaml` |
| Longitudinal elements | 6 | 80 |
| Longitudinal polynomial degree | 12 (Lagrange) | 1 (H8) |
| Transverse approximation | L9, shared points | 6 × 6 subdivisions per CSF domain |
| Longitudinal Gauss order | 15 | Native H8 quadrature |
| CUF sectional Gauss order | 12 | Not applicable |
| Selection evidence | Two consecutive displacement changes ≤ 0.5% in h-series | GCI 0.47775504%, triplet (40,60,80) |
| H8 elements / nodes | Not applicable | 25,920 / 31,185 |

The independent p-series also passes at N=10, p=4; that is not the selected CUF reference. The selection concerns the monitored displacement, with fixed transverse approximations.

### 1.1. Run CSF-CUF directly

```bash
csf-cuf cases/convergence_h_v02/step_003.yaml
```

Output checkpoint:

```text
output/cuf_convergence/h_v02/step_003/csf_cuf_h_v02_step_003_eq1.cuf.npz
```

The case controls the output directory. Before rerunning, preserve any existing case output as described in Section 2.2, especially if it contains a convergence-study manifest. The direct CLI does not create or refresh the study runner's `step_manifest.json`.

### 1.2. Run FEM3D directly

```bash
mkdir -p diagnostics/timing/linux

python fem3d/run_opensees_csf.py \
  cases/convergence_p_v02/step_003.yaml \
  diagnostics/timing/linux/fem3d_80.npz \
  --nx 80 --nu 6 --nv 6
```

The FEM3D case is the physical-problem entry point; its CUF-specific N and p do not control the H8 mesh. The driver samples material through CSF at each element's volumetric centroid and stores native OpenSees Gauss stresses. Use the native-stress driver supplied with this scenario. The output path is explicit; preserve an existing file before rerunning.

#### Inspect the direct FEM3D checkpoint

Only after the direct FEM3D command has completed successfully, select its output. This assignment belongs exclusively to the direct-execution path; do not run it after selecting a GCI checkpoint in Section 3.4.

```bash
if [ -f diagnostics/timing/linux/fem3d_80.npz ]; then
  FEM_NPZ=diagnostics/timing/linux/fem3d_80.npz
  ls -lh "$FEM_NPZ"
else
  unset FEM_NPZ
  echo "Direct FEM3D checkpoint missing. Complete Section 1.2 first." >&2
fi
```

```bash
python - "${FEM_NPZ:?No FEM3D checkpoint selected}" <<'PY'
import sys
import numpy as np

with np.load(sys.argv[1], allow_pickle=False) as f:
    print("Mesh divisions:", f["mesh_divisions"])
    print("Nodes:", len(f["nodes"]))
    print("H8 elements:", len(f["elements"]))
    print("Gauss stress shape:", f["gauss_stress"].shape)
    print("Gauss stresses finite:", np.isfinite(f["gauss_stress"]).all())
PY
```

Expected output for the original benchmark:

```text
Mesh divisions: [80  6  6]
Nodes: 31185
H8 elements: 25920
Gauss stress shape: (25920, 8, 6)
Gauss stresses finite: True
```

The three stress-array dimensions represent the number of H8 elements, the eight Gauss integration points per element, and the six stress components per point. This inspection displays the stored data; it does not independently establish convergence. Stop and investigate if the output differs from the expected values for the unchanged benchmark.

### 1.3. Choose the next step

| Objective | Path |
|---|---|
| Run or modify one physical input without repeating refinement | Sections 1.1–1.2 (environment in Section 2) |
| Compare displacement fields from the direct solutions | Section 4.1 |
| Reproduce the convergence evidence | Section 3 |
| Run the manifested sectional-action verification | Sections 3.2 and 4.2–4.3 |
| Measure end-to-end solver execution times | Section 5 |

For a new physical problem, the previously selected discretizations are useful starting configurations, not newly demonstrated convergence. If the physical model or load changes, solve both models again before comparing them. Both case files reference `problems/geometry_material_80pct_composite.yaml`, which references `models/i_shaped_taper80_l9_web3.yaml`. The existing adapters provide loads and constraints; the CSF APIs supply geometry and material. Change the common physical input rather than creating separate definitions for each solver.

## 2. Linux environment and output management

If the environment is not already installed, complete this section before Section 1.

### 2.1. Open the repository root and activate Python

Replace this path with your checkout location. Installation is performed from the repository root. Python 3.12 with virtual-environment support, Git (for a Git checkout), and GNU `time` (`/usr/bin/time`) must be available. On Debian/Ubuntu, the `time` package provides GNU `time`; the Python 3.12 and venv packages depend on the distribution release. Use a compatible Python 3.12 installation and do not change the system Python. The OpenSeesPy dependency is installed through the repository package declaration; the import check below verifies that its native Linux engine loads.

```bash
cd ~/continuous-section-field
```

For a new environment, create `.venv` with Python 3.12. Skip creation if the intended Python 3.12 environment already exists. Check the interpreter and timing utility first:

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

Install this checkout and the test runner:

```bash
python -m pip install -e .
pip install pypardiso
```

```bash
python -m pip install pytest
```

```bash
python -m pip check
```

Installation uses the repository dependency declarations. This is not a frozen reconstruction of the author's environment: retain the resolved versions recorded below.

#### Check interpreter and imports

```bash
python -c "import sys, csf, numpy, scipy, yaml, matplotlib; import openseespy.opensees as ops; print(sys.version); print(sys.executable); print(csf.__file__); print('OpenSees engine:', ops.version())"
```

The interpreter must belong to the intended `.venv`; `csf.__file__` must resolve to this checkout. `ops.version()` reports the engine version, while `pip freeze` records Python distribution versions.

```bash
cd cuf/I-Shape_cantilever && export MPLBACKEND=Agg
```

All remaining commands use this scenario directory as their working directory. `MPLBACKEND=Agg` allows the plotting tools to save figures on a headless Linux system without opening a GUI.

### 2.2. Preserve results before a direct rerun or a new study

Only move the outputs you intend to regenerate. The following Bash block preserves the selected direct CUF directory and direct FEM3D checkpoint, if present. Run it before Section 1 when necessary; do not run it after solving unless preparing another run. It leaves all other study results untouched.

```bash
backup=$(mktemp -d saved_direct_XXXXXXXX)
for path in output/cuf_convergence/h_v02/step_003 diagnostics/timing/linux/fem3d_80.npz; do
  if [ -e "$path" ]; then
    mkdir -p "$backup/$(dirname "$path")" && mv -- "$path" "$backup/$path" || break
  fi
done
printf 'Backup: %s\n' "$backup"
```

Check that the intended paths have been moved successfully before solving. Preserve input files and source revisions alongside any results that you intend to reuse.

### 2.3. Check the installed tools

```bash
command -v csf-cuf
python fem3d/run_opensees_csf.py --help
python tools/compare_cuf_fem_displacements.py --help
python tools/compare_cuf_fem3d_N_T_M.py --help
```

For the full workflow, check the FEM3D implementation tests with `python -m pytest -v fem3d`. The tests are software checks, separate from mesh convergence. The scenario must include the native-stress FEM3D driver, the v03 native-stress sectional postprocessor with `--sampling center`, and the existing CSF/CUF stress evaluator used by the matched comparator.

## 3. Optional reproduction of the convergence studies

These studies are independent of one another. They are not prerequisites for a direct calculation with an already selected configuration. For full reproduction, run both CUF refinement paths and the FEM3D GCI study. Keep the transverse approximations fixed.

### 3.1. Prepare fresh study outputs

If Section 1 has already been executed, preserve the direct CUF output before running the study. The study runner refuses unverified existing output directories. For a new full study (not a resume), move the CUF convergence tree to a backup; this leaves the direct FEM3D checkpoint in place.

```bash
if [ -d output/cuf_convergence ]; then
  backup=$(mktemp -d saved_cuf_study_XXXXXXXX)
  mv -- output/cuf_convergence "$backup/"
fi
```

Do not repeat this block when resuming a verified study at the same checkout location. Check the required commands before solving:

```bash
python tools/run_cuf_h_study_v02.py --max-steps 3 --dry-run
python tools/run_cuf_p_study_v02.py --max-steps 3 --dry-run
python tools/converge_opensees_csf.py --help
```

### 3.2. Solve the CSF-CUF cases (longitudinal h and p series)

The transverse L9 basis and physical CSF model remain unchanged.

**h series:** first three solutions, `N = 2, 4, 6`; `p = 12` fixed. First solve N=2 and N=4:

```bash
python tools/run_cuf_h_study_v02.py --max-steps 2
```

Then validate and reuse those two completed cases while solving N=6:

```bash
python tools/run_cuf_h_study_v02.py --max-steps 3 --skip-completed
```

On a fresh run, the second command must report that steps 001 and 002 are skipped after verification and step 003 is solved. It creates the final CUF checkpoint and its manifest together. This checkpoint can be reused for the manifested post-processing in Section 4.

**p series:** first three solutions, `p = 2, 3, 4`; `N = 10` fixed:

```bash
python tools/run_cuf_p_study_v02.py --max-steps 3
```

These scripts write checkpoint/response/manifest records to case-defined paths under `output/cuf_convergence/` and execution reports under `diagnostics/`. Run the h and p commands sequentially. They do not use FEM3D.

For an interrupted run at the **same resolved project location**, `--skip-completed` reuses only outputs whose manifest, absolute input paths and hashes match the current inputs. It cannot generally resume archived outputs copied from another computer or directory. If a partially written or unverified directory blocks a rerun, preserve it outside the active output tree and rerun that case through the study runner. Do not edit hashes or bypass manifest checks.

### 3.3. Check independent CSF-CUF longitudinal convergence

**Prerequisite:** both the h-series and p-series in Section 3.2 must have at least three valid solved steps. Completing only the h-series is not sufficient for this command. If the p-series has not been run, complete it first.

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

### 3.4. Solve FEM3D and perform its independent GCI study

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

#### Select the FEM3D checkpoint from this run

Use the **actual new run directory printed by the GCI program**. For example, if it reports `run_0001`, set:

```bash
GCI_RUN=fem3d/convergence_gci/run_0001
```

Do not automatically assume the new run number is `0001` if the directory is not empty.

After completing the GCI convergence study, the FEM3D checkpoint selected by the convergence procedure must be identified and verified before being used in subsequent comparisons with CSF–CUF.

The command below reads `convergence_result.json` and performs the checks listed below.

| Verification | Acceptance condition | Purpose |
|---|---|---|
| Convergence method | `method == "gci"` | Ensures that the checkpoint was selected through the GCI procedure. |
| Convergence status | `status == "gci_selection_criterion_met"` | Confirms that the convergence procedure reports a successful mesh selection. |
| Selection criterion | `gci_selection_criterion_met == True` | Confirms that the prescribed GCI selection criterion has been satisfied. |
| Selected step | Positive integer | Identifies the selected mesh refinement step. |
| Checkpoint availability | `solution.npz` exists | Ensures that the numerical solution is available for post-processing. |
| Native stress availability | `gauss_stress` exists in the checkpoint | Ensures that the checkpoint contains the stress data required by the native-stress recovery procedure. |
| Stress data validity | All stored stress values are finite | Rejects stress arrays containing NaN or infinite values. |
| Mesh consistency | Stored mesh divisions match `selected_mesh_divisions` | Ensures consistency between the checkpoint and the mesh selected by the GCI procedure. |

If any check fails, the command reports an error and does not retain a selected checkpoint in `FEM_NPZ`. Do not proceed to post-processing. These checks verify the reported selection and checkpoint consistency; they do not independently recompute the GCI or assess stress-field convergence.

```bash
if FEM_NPZ=$(python - "${GCI_RUN:?Set GCI_RUN to the actual GCI run directory first}" <<'PY'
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
); then
  echo "Selected native-stress FEM3D checkpoint: $FEM_NPZ"
else
  unset FEM_NPZ
  echo "Checkpoint verification failed. Stop before post-processing." >&2
fi
```

#### Inspect the selected FEM3D checkpoint

After successful selection, confirm the file exists:

```bash
ls -lh "${FEM_NPZ:?No verified GCI checkpoint selected}"
```

Display the actual mesh and native stress information:

```bash
python - "${FEM_NPZ:?No FEM3D checkpoint selected}" <<'PY'
import sys
import numpy as np

with np.load(sys.argv[1], allow_pickle=False) as f:
    print("Mesh divisions:", f["mesh_divisions"])
    print("Nodes:", len(f["nodes"]))
    print("H8 elements:", len(f["elements"]))
    print("Gauss stress shape:", f["gauss_stress"].shape)
    print("Gauss stresses finite:", np.isfinite(f["gauss_stress"]).all())
PY
```

Expected output for the original benchmark:

```text
Mesh divisions: [80  6  6]
Nodes: 31185
H8 elements: 25920
Gauss stress shape: (25920, 8, 6)
Gauss stresses finite: True
```

The three stress-array dimensions represent the number of H8 elements, the eight Gauss integration points per element, and the six stress components per point. This inspection displays the stored data; it does not independently establish convergence. Stop and investigate if the output differs from the expected values for the unchanged benchmark.

For the original benchmark, the GCI report selects step 004 with GCI 0.47775504%. The actual run directory and selected step must come from the current study, not from these historical reference values.

Save the original `convergence_result.json`, `manifest.json` and selected NPZ, including their checksums, as the FEM3D study evidence. The verified checkpoint can subsequently be used for displacement comparisons, sectional resultant integration and stress-field post-processing.

## 4. Comparison and post-processing

No solver is rerun in this section. Use the checkpoint selected by the execution path you actually completed. Do not replace it with a default path.

### 4.0. Confirm the input checkpoints before post-processing

| Execution path | FEM3D checkpoint selection |
|---|---|
| A - Direct execution | Section 1.2 sets `FEM_NPZ` to `diagnostics/timing/linux/fem3d_80.npz` after the direct solve. |
| B - GCI convergence study | Section 3.4 sets `FEM_NPZ` to the verified checkpoint in the actual GCI run directory. For the original benchmark in `run_0001`, this is `fem3d/convergence_gci/run_0001/step_004/solution.npz`. |

**Choose one path.** If you completed Path B, do not execute the assignment in Section 1.2 again. The example GCI path above is not a default: the run number and selected step may differ. If you opened a new Bash session, repeat only the checkpoint selection and inspection in the relevant section (1.2 or 3.4), not the solver command.

Run the following common preflight check. It displays both actual paths and checks that the files exist and are readable. It does not change the FEM3D selection.

```bash
CUF_NPZ=output/cuf_convergence/h_v02/step_003/csf_cuf_h_v02_step_003_eq1.cuf.npz
if [ -n "${FEM_NPZ:-}" ] && [ -f "$FEM_NPZ" ] && [ -r "$FEM_NPZ" ] && \
   [ -f "$CUF_NPZ" ] && [ -r "$CUF_NPZ" ]; then
  ls -lh "$CUF_NPZ" "$FEM_NPZ"
  echo "Both checkpoints are available. Proceed with Section 4.1."
else
  echo "Checkpoint missing or unreadable. Stop before post-processing." >&2
  printf 'CUF: %s\nFEM3D: %s\n' "$CUF_NPZ" "${FEM_NPZ:-NOT SET}" >&2
  false
fi
```

Proceed only after the success message. If the FEM3D file is missing, recover the path from the appropriate execution section; do not rerun FEM3D merely to create the file from the other path. If the CUF file is missing, complete the selected CUF execution path first.

The CUF checkpoint path is the same for the direct and study paths; its provenance differs. The displacement comparator supports direct solutions, but the supplied sectional-action tools require a CUF study manifest. For those tools use the manifested h-series result from Section 3.2, not a direct checkpoint with an old or fabricated manifest. Do not bypass the validation or copy manifests between solves. If only the manifested CUF result is needed, run `python tools/run_cuf_h_study_v02.py --max-steps 3` after preparing fresh study outputs; a p-series or FEM3D GCI rerun is not required for this purpose.

### 4.1. Compare the three-dimensional displacement fields

```bash
test -f "${CUF_NPZ:?Complete Section 4.0 first}" && \
test -f "${FEM_NPZ:?Select FEM3D in Section 1.2 or 3.4}" && \
python tools/compare_cuf_fem_displacements.py \
  --case cases/convergence_h_v02/step_003.yaml \
  --cuf "$CUF_NPZ" \
  --fem3d "$FEM_NPZ" \
  --fem-reference-case-name csf_cuf_p_v02_step_003 \
  --sampling both
```

This postprocessor compares all three displacement components at identical physical coordinates: 25,920 element centers and 31,185 nodes. No clamp exclusion is applied. Retain the generated `summary.md`, `summary.json`, CSV/NPZ files and figures under the displacement comparison output directory. The relative vector L2 differences are 0.3583452% (centers), 0.3604194% (nodes) and 0.358272% (volume-weighted centers). These are historical reference discrepancies, not errors against an exact solution. Recompute them for the current inputs.

### 4.2. Recover sectional actions separately (optional diagnostic)

```bash
python tools/plot_cuf_N_T_M_from_npz.py --case cases/convergence_h_v02/step_003.yaml --points 20 && \
test -f "${FEM_NPZ:?Select FEM3D in Section 1.2 or 3.4}" && \
python tools/plot_fem3d_N_T_M_from_npz.py --case cases/convergence_p_v02/step_003.yaml --fem-npz "$FEM_NPZ" --sampling center --points 20
```

CUF evaluates stress from its solved displacement field using the existing stress evaluator and CSF constitutive and sectional providers. FEM3D uses the arithmetic mean of the eight native OpenSees Gauss stresses per H8 cell (P0 recovery), not a native center-point stress. The standalone CUF sampling need not coincide with FEM3D centers; use the next stage for matched sections. Neither solver is rerun.

### 4.3. Compare N, Tz and My at matched sections

```bash
test -f "${FEM_NPZ:?Select FEM3D in Section 1.2 or 3.4}" && \
python tools/compare_cuf_fem3d_N_T_M.py \
  --cuf-case cases/convergence_h_v02/step_003.yaml \
  --fem-case cases/convergence_p_v02/step_003.yaml \
  --fem-npz "$FEM_NPZ" \
  --points 20 --exclude-start-mm 100 \
  --output-dir diagnostics/cuf_fem3d_N_T_M_exclude100
```

Then evaluate the 200 mm cutoff in a separate output directory:

```bash
test -f "${FEM_NPZ:?Select FEM3D in Section 1.2 or 3.4}" && \
python tools/compare_cuf_fem3d_N_T_M.py \
  --cuf-case cases/convergence_h_v02/step_003.yaml \
  --fem-case cases/convergence_p_v02/step_003.yaml \
  --fem-npz "$FEM_NPZ" \
  --points 20 --exclude-start-mm 200 \
  --output-dir diagnostics/cuf_fem3d_N_T_M_exclude200
```

The 20 physical stations are x = 6.25 + 50k mm (k=0,...,19). The cutoffs affect only the quantitative evaluation: 18 and 16 stations respectively. They are not established physical bounds of the clamp-affected region. Its extent is reserved for future work. Retain the complete plots and CSV, the evaluated CSV, comparison report and provenance, including the native FEM3D center subdirectory.

### 4.4. Higher-resolution sectional diagnostic (optional)

The later longitudinal h-p investigation uses 80 sections instead of 20. This does not change the solver or stress recovery, and is separate from the original 20-section reproduction. It gives 72 evaluated sections after excluding the first 100 mm, for the original mesh.

```bash
test -f "${FEM_NPZ:?Select FEM3D in Section 1.2 or 3.4}" && \
python tools/compare_cuf_fem3d_N_T_M.py \
  --cuf-case cases/convergence_h_v02/step_003.yaml \
  --fem-case cases/convergence_p_v02/step_003.yaml \
  --fem-npz "$FEM_NPZ" \
  --points 80 --exclude-start-mm 100 \
  --output-dir diagnostics/NTM_80_sections/N6_p12
```

## 5. Computational performance on Linux

Measure the same direct CLI commands as in Section 1, not the convergence orchestrators. Use GNU `/usr/bin/time`, record elapsed wall-clock seconds and run one solver at a time with unchanged thread settings. Preserve any existing CUF study output before timing, since the direct command writes to the case-defined path. Keep manifested output outside the active path while timing; restore it only after archiving the direct results if further manifested verification is needed.

### 5.1. Record source and dependency versions

```bash
mkdir -p diagnostics/reproducibility
```

```bash
python -m pip freeze > ./diagnostics/reproducibility/requirements-resolved.txt
```

```bash
python -c "import sys, platform, csf; import openseespy.opensees as ops; print(sys.version); print(sys.executable); print(platform.platform()); print(csf.__file__); print('OpenSees engine:', ops.version())" > ./diagnostics/reproducibility/runtime.txt
```

For a Git checkout, record the commit and working-tree status (for a source archive without `.git`, record its exact release identity and archive SHA-256 instead of these two Git commands):

```bash
git -C ../.. rev-parse HEAD > ./diagnostics/reproducibility/source-commit.txt
```

```bash
git -C ../.. status --short > ./diagnostics/reproducibility/source-status.txt
```

If source files are modified or untracked, retain those actual files with the run: a commit identifier alone does not identify an uncommitted working tree. The historical scenario archive does not contain a complete dependency lock or the full CSF repository commit; they cannot be inferred from output hashes.

### 5.2. Measure the direct commands

```bash
mkdir -p diagnostics/timing/linux

LC_ALL=C /usr/bin/time -f '%e' \
  -o diagnostics/timing/linux/cuf-seconds.txt \
  csf-cuf cases/convergence_h_v02/step_003.yaml
```

```bash
LC_ALL=C /usr/bin/time -f '%e' \
  -o diagnostics/timing/linux/fem3d-seconds.txt \
  python fem3d/run_opensees_csf.py \
    cases/convergence_p_v02/step_003.yaml \
    diagnostics/timing/linux/fem3d_80.npz \
    --nx 80 --nu 6 --nv 6
```

```bash
cat diagnostics/timing/linux/cuf-seconds.txt
cat diagnostics/timing/linux/fem3d-seconds.txt
```

For three repetitions, use distinct timing filenames (e.g. `cuf-seconds-1.txt` through `cuf-seconds-3.txt` and corresponding FEM3D files), preserving checkpoints before each repeated direct solve. Record the median. The measured time includes initialization, assembly, solution and ordinary output writing; external comparisons and convergence studies are excluded.

### 5.3. Repeatable cross-platform timing benchmark

For the standard three-repetition benchmark, use the existing `tools/benchmark_timing.py` script from the scenario directory:

```bash
python tools/benchmark_timing.py
```

The script alternates the direct CSF-CUF and FEM3D commands, measures elapsed wall-clock time with `time.perf_counter()`, and records three repetitions and their medians in `timing_summary.csv`. It preserves existing CUF outputs and archives each repetition separately. The same Python command can be used on Windows. On Linux, the results are stored under `diagnostics/timing/linux/run_<timestamp>/`; WSL2 is classified as Linux by the script.

### 5.4. Recorded Linux (WSL2) timing reference

The following reference measurements were obtained on 29 November 2026 using `benchmark_timing.py` and the selected configurations in Section 1.

#### Hardware and execution environment

| Parameter | Specification |
|---|---|
| Operating system | Debian GNU/Linux 12 (Bookworm) |
| Execution environment | Windows Subsystem for Linux 2 (WSL2) |
| Kernel | 5.15.167.4-microsoft-standard-WSL2 |
| Architecture | x86_64 |
| Processor | AMD Ryzen 7 8745HS |
| Physical cores / logical processors reported by WSL2 | 8 / 16 |
| L1 data / instruction cache | 256 KiB / 256 KiB (aggregate) |
| L2 / L3 cache | 8 MiB / 16 MiB |
| Memory visible to WSL2 | 15 GiB |
| Swap visible to WSL2 | 64 GiB |
| GNU C library | glibc 2.36 |
| Timing method | Python `time.perf_counter()` (wall-clock seconds) |
| Execution strategy | Sequential, alternating solvers; three repetitions each |

#### Software environment

| Component | Version |
|---|---|
| Python | 3.13.12 |
| NumPy | 2.4.6 |
| SciPy | 1.15.3 |
| PyPardiso | 0.4.7 |
| Intel MKL | 2026.2.2 |
| Intel OpenMP | 2026.2.1 |
| OpenSeesPy | 3.8.0.0 |
| OpenSeesPy Linux package | 3.8.0.0 |
| OpenSees engine | 3.8.0 |
| Matplotlib | 3.11.2 |
| PyYAML | 6.0.4 |
| Pytest | 9.2.0 |

The editable CSF installation reported by `pip freeze` references commit [`ef15e753d9666f3df48aa241148170202e37c40e`](https://github.com/giovanniboscu/continuous-section-field/commit/ef15e753d9666f3df48aa241148170202e37c40e). The working-tree status must be recorded separately as described in Section 5.1; the editable-install commit alone does not establish that all files were unmodified.

#### Measured execution times

| Repetition | CSF-CUF [s] | FEM3D [s] |
|---|---:|---:|
| 1 | 104.84049330900052 | 111.37938210799985 |
| 2 | 104.84366256500016 | 112.01469704900046 |
| 3 | 104.98872380400007 | 111.57740071599983 |
| Median | **104.84366256500016** | **111.57740071599983** |

The median CSF-CUF elapsed time is 6.03% lower than the FEM3D median. The nominal DOF counts are 12,483 and 93,555 respectively (86.66% reduction). These measurements replace the earlier Linux timing reference; historical Windows results remain separate.

#### Resolved Python dependencies

The complete `pip freeze` output for the recorded WSL2 environment is:

```text
contourpy==1.4.0
-e git+https://github.com/giovanniboscu/continuous-section-field.git@ef15e753d9666f3df48aa241148170202e37c40e#egg=csfpy
cycler==0.12.1
fonttools==4.69.1
iniconfig==2.3.1
intel-cmplr-lib-ur==2026.2.1
intel-openmp==2026.2.1
kiwisolver==1.5.1
matplotlib==3.11.2
mkl==2026.2.2
numpy==2.4.6
openseespy==3.8.0.0
openseespylinux==3.8.0.0
packaging==26.4
pillow==13.0.0
pluggy==1.7.0
Pygments==2.21.0
pypardiso==0.4.7
pyparsing==3.3.3
pytest==9.2.0
python-dateutil==4.0.0
PyYAML==6.0.4
scipy==1.15.3
tbb==2023.2.0
tcmlib==1.6.0
tzdata==2026.6
umf==1.2.0
```

This is the recorded environment, not a requirement to use these exact versions for every execution of the scenario.

## 6. Reproduction record and related documentation

| Path | Evidence to retain |
|---|---|
| Direct execution | Case and physical inputs, CUF and FEM3D checkpoints, runtime and revision |
| CUF convergence (optional) | Three h and three p solutions, responses, manifests and independent stabilization report |
| FEM3D convergence (optional) | GCI run manifest, convergence result and selected native-stress checkpoint |
| Post-processing | Displacement summaries, paired data, plots, sectional CSVs, reports and provenance |
| Performance (optional) | Individual wall-clock times and median, source and environment information |

Archive the source revision, dependency versions, model, problem, numerical cases and adapters. Keep old outputs separate from new ones. Numerical reproducibility does not require bitwise identical outputs across operating systems.

Related documents in this directory:

- [Benchmark results and traceability](CSF_CUF_FEM3D_Benchmark_Results.md)
- [FEM3D implementation review](FEM3D_REVIEW_EN.md)
- [CUF longitudinal convergence method](CSF_CUF_Longitudinal_Convergence_Method.md)
- [FEM3D GCI method](README_FEM3D_GCI_ASME_VV10_1.md)
- [Displacement verification methodology](CSF_CUF_FEM3D_Displacement_Verification_Methodology_Paper.md)
- [Sectional action comparison method](CSF_CUF_FEM3D_Sectional_Action_Comparison_Method.md)
- [Native FEM3D section resultants](FEM3D_NATIVE_SECTION_RESULTANTS.md)

The exploratory crossed h-p study remains separate. The present workflow includes the original displacement and sectional-action checks; exterior-surface traction/stress comparisons and local field maps are not part of the original reproduction procedure.
