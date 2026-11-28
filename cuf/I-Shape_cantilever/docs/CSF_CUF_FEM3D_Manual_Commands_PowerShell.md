# Manual benchmark reproduction — Windows PowerShell

Execute the blocks individually, in order, reading the output before continuing. Use one shell and run the analyses sequentially. The final models are **CSF–CUF N=6, p=12** and **FEM3D 80 × 6 × 6**. The transverse L9 expansion and FEM subdivisions are fixed numerical choices. The separate exploratory crossed h–p study is outside this workflow.

This scenario must be inside the **complete `continuous-section-field` repository**, which supplies `src/csf` and the package installation files. The scenario ZIP alone is not an installable solver distribution. Use the source revision distributed with the benchmark and record the actual revision and environment below. The reference executions used Windows, Python 3.12.10 and an OpenSees engine reporting version 3.8.0.

These operations expand the seven scientific stages in the [complete workflow](CSF_CUF_FEM3D_Full_Reproducibility_Workflow_EN_v02.md).

## 0. Prepare the environment and a fresh run

### 0.1. Open the repository root and activate Python

Replace this path with your checkout location. Installation is performed from the repository root.

```powershell
Set-Location C:\Users\Gio\temp4\continuous-section-field
```

For a new environment, create `.venv` with Python 3.12. Skip creation if the intended Python 3.12 environment already exists.

```powershell
py -3.12 -m venv .venv
```

```powershell
.\.venv\Scripts\Activate.ps1
```

Install this checkout and the test runner:

```powershell
python -m pip install -e .
if ($LASTEXITCODE -ne 0) { throw 'Repository installation failed.' }
```

```powershell
python -m pip install pytest
if ($LASTEXITCODE -ne 0) { throw 'Test-runner installation failed.' }
```

```powershell
python -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Resolve dependency conflicts before continuing.' }
```

Installation uses the repository dependency declarations. This is not a frozen reconstruction of the author's environment: retain the resolved versions recorded below.

### 0.2. Check interpreter and imports

```powershell
python -c "import sys, csf, numpy, scipy, yaml, matplotlib; import openseespy.opensees as ops; print(sys.version); print(sys.executable); print(csf.__file__); print('OpenSees engine:', ops.version())"
if ($LASTEXITCODE -ne 0) { throw 'Environment check failed.' }
```

The interpreter must belong to the intended `.venv`; `csf.__file__` must resolve to this checkout. `ops.version()` reports the engine version, while `pip freeze` records Python distribution versions.

```powershell
Set-Location .\cuf\I-Shape_cantilever
```

All remaining commands use this scenario directory as their working directory.

### 0.3. Preserve existing results before starting again

Run this block **once at the start of a new reproduction**, before either solver. It moves existing outputs into a new backup directory without deleting them. The supplied archive already contains solved cases. Do not run this block during a study you intend to resume.

```powershell
$backup = Join-Path '.\saved_results' (Get-Date -Format 'yyyyMMdd_HHmmss_fff')
New-Item -ItemType Directory -Path $backup -ErrorAction Stop | Out-Null
foreach ($relative in @('output', 'diagnostics', 'fem3d/convergence_gci', 'fem3d/solution_NTM_80.npz')) {
    if (Test-Path -LiteralPath $relative) {
        $target = Join-Path $backup $relative
        New-Item -ItemType Directory -Path (Split-Path $target -Parent) -Force | Out-Null
        Move-Item -LiteralPath $relative -Destination $target -ErrorAction Stop
    }
}
$backup
```

The CUF runner refuses to overwrite nonempty case directories. `--skip-completed` verifies saved hashes **and absolute input paths**. Use it to resume unchanged inputs at the same checkout location. Copied historical outputs remain evidence; moving them to another checkout does not make them a resumable new execution.

### 0.4. Record source and dependency versions

```powershell
New-Item -ItemType Directory -Path .\diagnostics\reproducibility -Force | Out-Null
```

```powershell
python -m pip freeze | Set-Content -Encoding UTF8 .\diagnostics\reproducibility\requirements-resolved.txt
```

```powershell
python -c "import sys, platform, csf; import openseespy.opensees as ops; print(sys.version); print(sys.executable); print(platform.platform()); print(csf.__file__); print('OpenSees engine:', ops.version())" | Set-Content -Encoding UTF8 .\diagnostics\reproducibility\runtime.txt
```

For a Git checkout, record the commit and working-tree status:

```powershell
git -C ..\.. rev-parse HEAD | Set-Content -Encoding UTF8 .\diagnostics\reproducibility\source-commit.txt
if ($LASTEXITCODE -ne 0) { throw 'For a source archive, record its exact release identity and checksum instead.' }
```

```powershell
git -C ..\.. status --short | Set-Content -Encoding UTF8 .\diagnostics\reproducibility\source-status.txt
```

If source files are modified or untracked, retain those actual files with the run: a commit identifier alone does not identify an uncommitted working tree. The reference scenario archive does not contain a complete dependency lock or the full CSF repository commit; they cannot be inferred from output hashes.

### 0.5. Check the requested cases and FEM contracts

```powershell
python .\tools\run_cuf_h_study_v02.py --max-steps 3 --dry-run
if ($LASTEXITCODE -ne 0) { throw 'CUF h preflight failed.' }
```

```powershell
python .\tools\run_cuf_p_study_v02.py --max-steps 3 --dry-run
if ($LASTEXITCODE -ne 0) { throw 'CUF p preflight failed.' }
```

These commands validate the three requested cases in each series; they do not solve the model. The complete prepared schedules contain eight h cases and eleven p cases.

```powershell
python -m pytest -v fem3d
if ($LASTEXITCODE -ne 0) { throw 'FEM3D contract tests failed.' }
```

The supplied suite contains 15 tests. These are software checks; the refinement studies below assess the monitored displacement separately.

## 1. Run the first two h cases

This solves N=2 and N=4, with p=12 fixed. The output directories must be fresh.

```powershell
python .\tools\run_cuf_h_study_v02.py --max-steps 2
if ($LASTEXITCODE -ne 0) { throw 'CUF h steps 1–2 failed.' }
```

## 2. Solve and time the third h case

The runner verifies and skips the two completed cases, then solves **N=6, p=12** and writes its checkpoint, response and matching manifest.

```powershell
$tempoCuf = Measure-Command {
    python .\tools\run_cuf_h_study_v02.py --max-steps 3 --skip-completed | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'CUF h step 3 failed.' }
}
$tempoCuf.TotalSeconds
$tempoCuf.TotalMinutes
```

Check that the console says `SKIP` for steps 1 and 2 and `solve step 003` for step 3. If step 3 is also skipped, this is not a solve-time measurement. The new timing includes runner validation and report writing. The archived **134.3671455 s** was measured with a direct `csf-cuf` execution and remains a separate timing protocol.

```powershell
$tempoCuf.TotalSeconds | Set-Content -Encoding UTF8 .\diagnostics\reproducibility\cuf-h003-orchestrated-seconds.txt
```

Use this manifested N=6 checkpoint for the comparisons. A direct solver rerun into the same output directory may change the checkpoint or response without updating `step_manifest.json`; it is not part of this sequence.

## 3. Run the three p cases

N=10 remains fixed; p=2,3,4. This is an independent refinement path.

```powershell
python .\tools\run_cuf_p_study_v02.py --max-steps 3
if ($LASTEXITCODE -ne 0) { throw 'CUF p study failed.' }
```

## 4. Verify CUF longitudinal stabilization

```powershell
python .\tools\check_cuf_longitudinal_convergence.py `
  --input .\output\cuf_convergence `
  --cases .\cases `
  --tolerance-pct 0.5 `
  --point 1000 -33 35
if ($LASTEXITCODE -ne 0) { throw 'CUF checkpoint/convergence verification failed.' }
```

Read the printed first passing configurations and generated report. The checker validates data and reports stabilization; exit code zero alone does not mean that the threshold was met. Expected selections are **h: N=6, p=12** and **p: N=10, p=4**. Investigate a different selection before proceeding. The benchmark uses the h result; the two paths do not establish the uncomputed combination N=6, p=4.

## 5. Run the six-mesh FEM3D GCI study

The p-series case supplies the shared physical problem. Its CUF N and p do not set the H8 mesh.

```powershell
python .\tools\converge_opensees_csf.py `
  .\cases\convergence_p_v02\step_003.yaml `
  --driver .\fem3d\run_opensees_csf.py `
  --method gci `
  --nx 20 40 60 80 100 125 `
  --nu 6 --nv 6 `
  --point 1000 -33 35 `
  --tolerance-pct 0.5 `
  --run-all `
  --output-root .\fem3d\convergence_gci
if ($LASTEXITCODE -ne 0) { throw 'FEM3D study did not complete successfully; read its report.' }
```

## 6. Inspect the new GCI selection

With the sequential execution above, the newest numbered directory is the run just printed. Confirm that its path agrees with the console output.

```powershell
$run = Get-ChildItem .\fem3d\convergence_gci -Directory -Filter 'run_*' | Sort-Object Name -Descending | Select-Object -First 1
if ($null -eq $run) { throw 'No GCI run directory found.' }
$run.FullName
$gci = Get-Content (Join-Path $run.FullName 'convergence_result.json') -Raw | ConvertFrom-Json
$gci | Select-Object status, selected_mesh, selected_step, selected_gci_pct, selected_npz, asymptotic_regime_status
if ($gci.method -ne 'gci' -or $gci.gci_selection_criterion_met -ne $true) { throw 'No eligible GCI selection.' }
if (($gci.selected_mesh_divisions -join ',') -ne '80,6,6') { throw 'Selection differs from the reference benchmark; investigate before proceeding.' }
```

Expected: **80 × 6 × 6**, step 4, GCI approximately **0.47775504%**, triplet (40,60,80). The regime remains `not_assessed`; selection does not certify transverse or stress-field convergence. Preserve the run's reports and selected checkpoint.

## 7. Solve and time the final FEM3D case

```powershell
$tempoFem = Measure-Command {
    python .\fem3d\run_opensees_csf.py `
      .\cases\convergence_p_v02\step_003.yaml `
      .\fem3d\solution_NTM_80.npz `
      --nx 80 --nu 6 --nv 6 | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'Final FEM3D solve failed.' }
}
$tempoFem.TotalSeconds
$tempoFem.TotalMinutes
```

Expected: 25,920 H8 elements and 31,185 nodes. The archived direct-command time is **60.807686 s**. Record the new time; do not expect it to equal a measurement on another machine.

```powershell
$tempoFem.TotalSeconds | Set-Content -Encoding UTF8 .\diagnostics\reproducibility\fem80-direct-seconds.txt
```

## 8. Compare displacement fields

```powershell
python .\tools\compare_cuf_fem_displacements.py `
  --case .\cases\convergence_h_v02\step_003.yaml `
  --cuf .\output\cuf_convergence\h_v02\step_003\csf_cuf_h_v02_step_003_eq1.cuf.npz `
  --fem3d .\fem3d\solution_NTM_80.npz `
  --fem-reference-case-name csf_cuf_p_v02_step_003 `
  --sampling both
if ($LASTEXITCODE -ne 0) { throw 'Displacement comparison failed.' }
```

Expected vector relative L2 differences: approximately 0.3583452% at centers, 0.3604194% at nodes and 0.358272% for volume-weighted centers. No clamp exclusion is applied. Results are written under `diagnostics/displacement_comparison/`.

## 9. Recover CUF sectional actions (optional)

This standalone diagnostic is not needed by the matched comparison.

```powershell
python .\tools\plot_cuf_N_T_M_from_npz.py `
  --case .\cases\convergence_h_v02\step_003.yaml `
  --points 20
if ($LASTEXITCODE -ne 0) { throw 'Standalone CUF resultant recovery failed.' }
```

## 10. Recover FEM3D sectional actions (optional)

Use `center` for the same recovery method as the matched comparison: the arithmetic mean of the eight native Gauss stresses per H8 cell.

```powershell
python .\tools\plot_fem3d_N_T_M_from_npz.py `
  --case .\cases\convergence_p_v02\step_003.yaml `
  --fem-npz .\fem3d\solution_NTM_80.npz `
  --sampling center --points 20
if ($LASTEXITCODE -ne 0) { throw 'Standalone FEM3D resultant recovery failed.' }
```

## 11. Compare N, Tz and My — exclude 100 mm

```powershell
python .\tools\compare_cuf_fem3d_N_T_M.py `
  --cuf-case .\cases\convergence_h_v02\step_003.yaml `
  --fem-case .\cases\convergence_p_v02\step_003.yaml `
  --fem-npz .\fem3d\solution_NTM_80.npz `
  --points 20 `
  --exclude-start-mm 100 `
  --output-dir .\diagnostics\cuf_fem3d_N_T_M_exclude100
if ($LASTEXITCODE -ne 0) { throw 'Matched resultant comparison at 100 mm failed.' }
```

Expected: 18 of 20 sections enter the quantitative statistics. Full diagrams and the complete CSV retain all 20 sections.

## 12. Compare N, Tz and My — exclude 200 mm

```powershell
python .\tools\compare_cuf_fem3d_N_T_M.py `
  --cuf-case .\cases\convergence_h_v02\step_003.yaml `
  --fem-case .\cases\convergence_p_v02\step_003.yaml `
  --fem-npz .\fem3d\solution_NTM_80.npz `
  --points 20 `
  --exclude-start-mm 200 `
  --output-dir .\diagnostics\cuf_fem3d_N_T_M_exclude200
if ($LASTEXITCODE -ne 0) { throw 'Matched resultant comparison at 200 mm failed.' }
```

Expected: 16 of 20 sections enter the statistics. Both 100 mm and 200 mm are declared evaluation cutoffs, not proven physical limits of the clamp disturbance. Its physical extent is outside this benchmark. The two output directories preserve both evaluations.

## 13. Preserve the reproduction record

Retain the six CUF checkpoints with their responses and manifests, CUF stabilization report, full FEM GCI run, final FEM checkpoint, displacement comparison, both matched sectional-action comparisons, and `diagnostics/reproducibility/`. Preserve source/model/problem/case/adapter files with the recorded revision. Keep original reference results in `saved_results/` separate from the new run.

Steps 8–12 only postprocess solved results. No solver is rerun there. The [benchmark results](CSF_CUF_FEM3D_Benchmark_Results.md) give the reference values and file identities; the [complete workflow](CSF_CUF_FEM3D_Full_Reproducibility_Workflow_EN_v02.md) explains the seven scientific stages and their limits.
