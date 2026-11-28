# Manual benchmark reproduction - Linux Bash

Execute the blocks individually, in order, reading the output before continuing. Use Bash on Linux, keep one shell active, and run the analyses sequentially. A failed guarded command terminates the current Bash session; reopen the shell, reactivate the environment and investigate the error before continuing. Do not repeat the fresh-run backup when resuming. The final models are **CSF–CUF N=6, p=12** and **FEM3D 80 × 6 × 6**. The transverse L9 expansion and FEM subdivisions are fixed numerical choices. The separate exploratory crossed h–p study is outside this workflow.

This scenario must be inside the **complete `continuous-section-field` repository**, which supplies `src/csf` and the package installation files. The scenario ZIP alone is not an installable solver distribution. Use the source revision distributed with the benchmark and record the actual revision and environment below. The reference executions used Windows, Python 3.12.10 and an OpenSees engine reporting version 3.8.0. This Linux guide uses the same scientific configuration; numerical results should agree within appropriate numerical precision, rather than requiring byte-identical checkpoints across operating systems.

These operations expand the seven scientific stages in the [complete workflow](CSF_CUF_FEM3D_Full_Reproducibility_Workflow_EN_v02.md).

## 0. Prepare the environment and a fresh run

### 0.1. Open the repository root and activate Python

Replace this path with your checkout location. Installation is performed from the repository root. Python 3.12 with virtual-environment support, Git (for a Git checkout), and GNU `time` (`/usr/bin/time`) must be available. On Debian/Ubuntu, the `time` package provides GNU `time`; the Python 3.12 and venv packages depend on the distribution release. Use a compatible Python 3.12 installation and do not change the system Python. The OpenSeesPy dependency is installed through the repository package declaration; the import check below verifies that its native Linux engine loads.

```bash
cd ~/continuous-section-field || exit 1
```

For a new environment, create `.venv` with Python 3.12. Skip creation if the intended Python 3.12 environment already exists. Check the interpreter and timing utility first:

```bash
python3.12 --version || exit 1
test -x /usr/bin/time || { echo "GNU time is required at /usr/bin/time." >&2; exit 1; }
```

```bash
python3.12 -m venv .venv || exit 1
```

```bash
source .venv/bin/activate || exit 1
```

Install this checkout and the test runner:

```bash
python -m pip install -e . || { printf '%s\n' 'Repository installation failed.' >&2; exit 1; }
```

```bash
python -m pip install pytest || { printf '%s\n' 'Test-runner installation failed.' >&2; exit 1; }
```

```bash
python -m pip check || { printf '%s\n' 'Resolve dependency conflicts before continuing.' >&2; exit 1; }
```

Installation uses the repository dependency declarations. This is not a frozen reconstruction of the author's environment: retain the resolved versions recorded below.

### 0.2. Check interpreter and imports

```bash
python -c "import sys, csf, numpy, scipy, yaml, matplotlib; import openseespy.opensees as ops; print(sys.version); print(sys.executable); print(csf.__file__); print('OpenSees engine:', ops.version())" || { printf '%s\n' 'Environment check failed.' >&2; exit 1; }
```

The interpreter must belong to the intended `.venv`; `csf.__file__` must resolve to this checkout. `ops.version()` reports the engine version, while `pip freeze` records Python distribution versions.

```bash
cd cuf/I-Shape_cantilever || exit 1
export MPLBACKEND=Agg
```

All remaining commands use this scenario directory as their working directory. `MPLBACKEND=Agg` allows the plotting tools to save figures on a headless Linux system without opening a GUI.

### 0.3. Preserve existing results before starting again

Run this block **once at the start of a new reproduction**, before either solver. It moves existing outputs into a new backup directory without deleting them. If the checkout or supplied archive contains solved cases, this block preserves them. A fresh source-only checkout may contain no outputs. Do not run this block during a study you intend to resume.

```bash
mkdir -p saved_results || exit 1
backup=$(mktemp -d saved_results/reproduction_XXXXXXXX) || exit 1
for relative in output diagnostics fem3d/convergence_gci fem3d/solution_NTM_80.npz; do
    if [ -e "$relative" ] || [ -L "$relative" ]; then
        target="$backup/$relative"
        mkdir -p "$(dirname "$target")" || exit 1
        mv -- "$relative" "$target" || exit 1
    fi
done
printf 'Backup: %s\n' "$backup"
```

The CUF runner refuses to overwrite nonempty case directories. `--skip-completed` verifies saved hashes **and absolute input paths**. Use it to resume unchanged inputs at the same checkout location. Copied historical outputs remain evidence; moving them to another checkout does not make them a resumable new execution.

### 0.4. Record source and dependency versions

```bash
mkdir -p diagnostics/reproducibility || exit 1
```

```bash
python -m pip freeze > ./diagnostics/reproducibility/requirements-resolved.txt || exit 1
```

```bash
python -c "import sys, platform, csf; import openseespy.opensees as ops; print(sys.version); print(sys.executable); print(platform.platform()); print(csf.__file__); print('OpenSees engine:', ops.version())" > ./diagnostics/reproducibility/runtime.txt || exit 1
```

For a Git checkout, record the commit and working-tree status (for a source archive without `.git`, record its exact release identity and archive SHA-256 instead of these two Git commands):

```bash
git -C ../.. rev-parse HEAD > ./diagnostics/reproducibility/source-commit.txt || { printf '%s\n' 'For a source archive, record its exact release identity and checksum instead.' >&2; exit 1; }
```

```bash
git -C ../.. status --short > ./diagnostics/reproducibility/source-status.txt || exit 1
```

If source files are modified or untracked, retain those actual files with the run: a commit identifier alone does not identify an uncommitted working tree. The historical scenario archive does not contain a complete dependency lock or the full CSF repository commit; they cannot be inferred from output hashes.

### 0.5. Check the requested cases and FEM contracts

```bash
python ./tools/run_cuf_h_study_v02.py --max-steps 3 --dry-run || { printf '%s\n' 'CUF h preflight failed.' >&2; exit 1; }
```

```bash
python ./tools/run_cuf_p_study_v02.py --max-steps 3 --dry-run || { printf '%s\n' 'CUF p preflight failed.' >&2; exit 1; }
```

These commands validate the three requested cases in each series; they do not solve the model. The complete prepared schedules contain eight h cases and eleven p cases.

```bash
python -m pytest -v fem3d || { printf '%s\n' 'FEM3D contract tests failed.' >&2; exit 1; }
```

The supplied suite contains 15 tests. These are software checks; the refinement studies below assess the monitored displacement separately.

## 1. Run the first two h cases

This solves N=2 and N=4, with p=12 fixed. The output directories must be fresh.

```bash
python ./tools/run_cuf_h_study_v02.py --max-steps 2 || { printf '%s\n' 'CUF h steps 1-2 failed.' >&2; exit 1; }
```

## 2. Solve and time the third h case

The runner verifies and skips the two completed cases, then solves **N=6, p=12** and writes its checkpoint, response and matching manifest.

```bash
LC_ALL=C /usr/bin/time -f '%e' \
  -o diagnostics/reproducibility/cuf-h003-orchestrated-seconds.txt \
  python ./tools/run_cuf_h_study_v02.py --max-steps 3 --skip-completed || { printf '%s\n' 'CUF h step 3 failed.' >&2; exit 1; }
```

Check that the console says `SKIP` for steps 1 and 2 and `solve step 003` for step 3. If step 3 is also skipped, this is not a solve-time measurement. GNU `time` records elapsed wall-clock seconds (not CPU time) directly in the indicated text file and leaves solver output visible. The new timing includes runner validation and report writing. The archived **134.3671455 s** was measured with a direct `csf-cuf` execution and remains a separate timing protocol.

Read the recorded elapsed seconds:

```bash
cat diagnostics/reproducibility/cuf-h003-orchestrated-seconds.txt || exit 1
```

Use this manifested N=6 checkpoint for the comparisons. A direct solver rerun into the same output directory may change the checkpoint or response without updating `step_manifest.json`; it is not part of this sequence.

## 3. Run the three p cases

N=10 remains fixed; p=2,3,4. This is an independent refinement path.

```bash
python ./tools/run_cuf_p_study_v02.py --max-steps 3 || { printf '%s\n' 'CUF p study failed.' >&2; exit 1; }
```

## 4. Verify CUF longitudinal stabilization

```bash
python ./tools/check_cuf_longitudinal_convergence.py \
  --input ./output/cuf_convergence \
  --cases ./cases \
  --tolerance-pct 0.5 \
  --point 1000 -33 35 || { printf '%s\n' 'CUF checkpoint/convergence verification failed.' >&2; exit 1; }
```

Read the printed first passing configurations and generated report. The checker validates data and reports stabilization; exit code zero alone does not mean that the threshold was met. Expected selections are **h: N=6, p=12** and **p: N=10, p=4**. Investigate a different selection before proceeding. The benchmark uses the h result; the two paths do not establish the uncomputed combination N=6, p=4.

## 5. Run the six-mesh FEM3D GCI study

The p-series case supplies the shared physical problem. Its CUF N and p do not set the H8 mesh.

```bash
python ./tools/converge_opensees_csf.py \
  ./cases/convergence_p_v02/step_003.yaml \
  --driver ./fem3d/run_opensees_csf.py \
  --method gci \
  --nx 20 40 60 80 100 125 \
  --nu 6 --nv 6 \
  --point 1000 -33 35 \
  --tolerance-pct 0.5 \
  --run-all \
  --output-root ./fem3d/convergence_gci || { printf '%s\n' 'FEM3D study did not complete successfully; read its report.' >&2; exit 1; }
```

## 6. Inspect the new GCI selection

With the sequential execution above, the newest numbered directory is the run just printed. The following read-only Python command (using the standard library, no extra dependency) prints its selection and checks the recorded mesh. Confirm that its path agrees with the console output.

```bash
python - <<'PYTHON' || exit 1
import json
from pathlib import Path

root = Path("fem3d/convergence_gci")
runs = sorted(
    (p for p in root.glob("run_*")
     if p.is_dir() and p.name[4:].isdigit()),
    key=lambda p: int(p.name[4:]),
)
if not runs:
    raise SystemExit("No GCI run directory found.")
run = runs[-1]
print(run.resolve())
gci = json.loads((run / "convergence_result.json").read_text(encoding="utf-8-sig"))
for key in ("status", "selected_mesh", "selected_step", "selected_gci_pct",
            "selected_npz", "asymptotic_regime_status"):
    print(f"{key}: {gci.get(key)}")
if gci.get("method") != "gci" or gci.get("gci_selection_criterion_met") is not True:
    raise SystemExit("No eligible GCI selection.")
if gci.get("selected_mesh_divisions") != [80, 6, 6]:
    raise SystemExit("Selection differs from the reference benchmark; investigate before proceeding.")
PYTHON
```

Expected: **80 × 6 × 6**, step 4, GCI approximately **0.47775504%**, triplet (40,60,80). The regime remains `not_assessed`; selection does not certify transverse or stress-field convergence. Preserve the run's reports and selected checkpoint.

## 7. Solve and time the final FEM3D case

```bash
LC_ALL=C /usr/bin/time -f '%e' \
  -o diagnostics/reproducibility/fem80-direct-seconds.txt \
  python ./fem3d/run_opensees_csf.py \
    ./cases/convergence_p_v02/step_003.yaml \
    ./fem3d/solution_NTM_80.npz \
    --nx 80 --nu 6 --nv 6 || { printf '%s\n' 'Final FEM3D solve failed.' >&2; exit 1; }
```

Expected: 25,920 H8 elements and 31,185 nodes. The archived direct-command time is **60.807686 s**. GNU `time` writes the elapsed seconds to the file shown below. Do not expect the timing to equal a measurement on another machine or operating system.

Read the recorded elapsed seconds:

```bash
cat diagnostics/reproducibility/fem80-direct-seconds.txt || exit 1
```

## 8. Compare displacement fields

```bash
python ./tools/compare_cuf_fem_displacements.py \
  --case ./cases/convergence_h_v02/step_003.yaml \
  --cuf ./output/cuf_convergence/h_v02/step_003/csf_cuf_h_v02_step_003_eq1.cuf.npz \
  --fem3d ./fem3d/solution_NTM_80.npz \
  --fem-reference-case-name csf_cuf_p_v02_step_003 \
  --sampling both || { printf '%s\n' 'Displacement comparison failed.' >&2; exit 1; }
```

Expected vector relative L2 differences: approximately 0.3583452% at centers, 0.3604194% at nodes and 0.358272% for volume-weighted centers. No clamp exclusion is applied. Results are written under `diagnostics/displacement_comparison/`.

## 9. Recover CUF sectional actions (optional)

This standalone diagnostic is not needed by the matched comparison.

```bash
python ./tools/plot_cuf_N_T_M_from_npz.py \
  --case ./cases/convergence_h_v02/step_003.yaml \
  --points 20 || { printf '%s\n' 'Standalone CUF resultant recovery failed.' >&2; exit 1; }
```

## 10. Recover FEM3D sectional actions (optional)

Use `center` for the same recovery method as the matched comparison: the arithmetic mean of the eight native Gauss stresses per H8 cell.

```bash
python ./tools/plot_fem3d_N_T_M_from_npz.py \
  --case ./cases/convergence_p_v02/step_003.yaml \
  --fem-npz ./fem3d/solution_NTM_80.npz \
  --sampling center --points 20 || { printf '%s\n' 'Standalone FEM3D resultant recovery failed.' >&2; exit 1; }
```

## 11. Compare N, Tz and My - exclude 100 mm

```bash
python ./tools/compare_cuf_fem3d_N_T_M.py \
  --cuf-case ./cases/convergence_h_v02/step_003.yaml \
  --fem-case ./cases/convergence_p_v02/step_003.yaml \
  --fem-npz ./fem3d/solution_NTM_80.npz \
  --points 20 \
  --exclude-start-mm 100 \
  --output-dir ./diagnostics/cuf_fem3d_N_T_M_exclude100 || { printf '%s\n' 'Matched resultant comparison at 100 mm failed.' >&2; exit 1; }
```

Expected: 18 of 20 sections enter the quantitative statistics. Full diagrams and the complete CSV retain all 20 sections.

## 12. Compare N, Tz and My - exclude 200 mm

```bash
python ./tools/compare_cuf_fem3d_N_T_M.py \
  --cuf-case ./cases/convergence_h_v02/step_003.yaml \
  --fem-case ./cases/convergence_p_v02/step_003.yaml \
  --fem-npz ./fem3d/solution_NTM_80.npz \
  --points 20 \
  --exclude-start-mm 200 \
  --output-dir ./diagnostics/cuf_fem3d_N_T_M_exclude200 || { printf '%s\n' 'Matched resultant comparison at 200 mm failed.' >&2; exit 1; }
```

Expected: 16 of 20 sections enter the statistics. Both 100 mm and 200 mm are declared evaluation cutoffs, not proven physical limits of the clamp disturbance. Its physical extent is outside this benchmark. The two output directories preserve both evaluations.

## 13. Preserve the reproduction record

Retain the six CUF checkpoints with their responses and manifests, CUF stabilization report, full FEM GCI run, final FEM checkpoint, displacement comparison, both matched sectional-action comparisons, and `diagnostics/reproducibility/`. Preserve source/model/problem/case/adapter files with the recorded revision. Keep original reference results in `saved_results/` separate from the new run.

Steps 8–12 only postprocess solved results. No solver is rerun there. The [benchmark results](CSF_CUF_FEM3D_Benchmark_Results.md) give the reference values and file identities; the [complete workflow](CSF_CUF_FEM3D_Full_Reproducibility_Workflow_EN_v02.md) explains the seven scientific stages and their limits.
