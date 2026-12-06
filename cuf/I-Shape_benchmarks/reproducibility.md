# Reproducibility - I-section benchmarks

This guide reproduces the **complete standard results** for both supplied scenarios:

- **Case A:** `I-Shape_prismatic_constant` - prismatic geometry and constant material, including the Carrera–Giunta Table 9 comparison.
- **Case B:** `I-Shape_tapered_variable` - tapered geometry and longitudinally variable material, without the Table 9 comparison.

Both cases use the same CSF–CUF configuration, the same OpenSees H8 mesh parameters, and the same postprocessing commands. Numerical **mesh/order convergence** is justified separately; it is not rerun here. The detailed commands and optional diagnostics remain in [`execution_commands_with_resultants.txt`](execution_commands_with_resultants.txt). The physical models and numerical assumptions are documented in [`README.md`](README.md).

## 1. Install once

On Linux, with Git and a compatible Python 3.12/3.13 environment:

```bash
git clone --depth 1 https://github.com/giovanniboscu/continuous-section-field.git
cd continuous-section-field
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e . -r requirements.txt -r cuf/I-Shape_benchmarks/fem3d_opensees/requirements.txt

git rev-parse HEAD > cuf/I-Shape_benchmarks/revision.txt
python -m pip freeze > cuf/I-Shape_benchmarks/packages.txt
cd cuf/I-Shape_benchmarks
```

Run all subsequent commands with this environment active. A clean clone contains the two scenario inputs and the shared tools. The selected CUF output is `solution_eq1.cuf.npz` for both cases; FEM3D uses `--nx 80 --nu 6 --nv 6` (25,920 H8 elements across nine domains). Do not mix output files from different scenarios or input revisions.

## 2. Run the complete workflow for both scenarios

Execute the following block **from `cuf/I-Shape_benchmarks/`**. The function runs each scenario independently; all relative paths are resolved inside that scenario.

```bash
run_benchmark() (
  set -e
  cd "$1"
  echo "=== Reproducing $1 ==="
  mkdir -p output/cuf output/fem3d_opensees diagnostics plot_results

  # 1. CSF–CUF solution and equilibration check
  csf-cuf cases/case.yaml
  python ../tools/verify_cuf_eq_stability.py

  # 2. Independent OpenSees H8 solution and equilibrium check
  python ../fem3d_opensees/run_opensees_csf.py \
    cases/case.yaml output/fem3d_opensees/solution.npz \
    --nx 80 --nu 6 --nv 6
  python ../fem3d_opensees/check_opensees_residuals.py \
    output/fem3d_opensees/solution.npz \
    --output-dir diagnostics/fem3d_residuals

  # 3. CUF–FEM3D displacements at matching physical coordinates
  python ../tools/compare_cuf_fem_displacements.py \
    --case cases/case.yaml \
    --cuf output/cuf/solution_eq1.cuf.npz \
    --fem3d output/fem3d_opensees/solution.npz \
    --sampling both \
    --profile-start-yz -33.3333333333 75 \
    --profile-start-yz 33.3333333333 75 \
    --profile-start-yz 4.16666666667 -62.5 \
    --output-dir diagnostics/displacement_comparison_custom

  # 4. Longitudinal displacement, strain and stress profiles
  python -m csf.cuf.tools.plot_strain_stress_boundary_v10 \
    --csf-yaml models/model_cuf.yaml \
    --checkpoint output/cuf/solution_eq1.cuf.npz \
    --fem3d output/fem3d_opensees/solution.npz \
    --stress-mode boundary --fem-stress-from-element \
    --points 401 --vertices all --inward-offset 0.1 \
    --output-dir plot_results/longitudinal

  # 5. Transverse perimeter strain/stress comparisons and CUF sectional maps
  python -m csf.cuf.tools.plot_strain_stress_boundary_v10 \
    --csf-yaml models/model_cuf.yaml \
    --checkpoint output/cuf/solution_eq1.cuf.npz \
    --fem3d output/fem3d_opensees/solution.npz \
    --stress-mode boundary --fem-stress-from-element \
    --transverse-x 500 \
    --transverse-perimeter --transverse-perimeter-points 201 \
    --transverse-grid 120 --transverse-vector-grid 60 \
    --output-dir plot_results/transverse

  # 6. CUF sectional resultants N, Tz, My vs static equilibrium
  python ../tools/plot_cuf_N_T_M_from_npz.py \
    --case cases/case.yaml \
    --checkpoint output/cuf/solution_eq1.cuf.npz \
    --points 80 --section-gauss 4 --sampling both \
    --output-dir diagnostics/cuf_section_resultants

  # 7. FEM3D sectional resultants N, Tz, My vs static equilibrium
  python ../tools/plot_fem3d_N_T_M_from_npz.py \
    --case cases/case.yaml \
    --fem-npz output/fem3d_opensees/solution.npz \
    --section-gauss 4 --sampling both \
    --output-dir diagnostics/fem3d_section_resultants

  # 8. CUF–FEM3D–static comparison at common native Gauss sections
  python ../tools/compare_cuf_fem3d_N_T_M.py \
    --case cases/case.yaml \
    --cuf output/cuf/solution_eq1.cuf.npz \
    --fem3d output/fem3d_opensees/solution.npz \
    --section-gauss 4 \
    --output-dir diagnostics/section_resultants
)

run_benchmark I-Shape_prismatic_constant
run_benchmark I-Shape_tapered_variable
```

The `--sampling both` runs preserve local Gauss-section results **and** longitudinal layer averages. The combined CUF–FEM3D comparison uses common native H8 Gauss stations without averaging. Transverse sectional maps are CUF-only; FEM3D is overlaid on the transverse perimeter profiles, not on the maps.

## 3. Prismatic case only - Carrera & Giunta (2010), Table 9

From `cuf/I-Shape_benchmarks/`, after the prismatic CUF run:

```bash
cd I-Shape_prismatic_constant
python ../tools/compare_table9_N18_L9.py \
  output/cuf/solution_eq1.cuf.npz \
  --reference ../../refined_beam_theories_tables_9_10/carrera_giunta_tables_9_10.txt \
  --young 71700 --amplitude 1.0 \
  --stations 401 --grid 25 --candidates 32
cd ..
```

This command compares the L9 displacement extrema with the repository's **CSF–CUF Maclaurin N=18 reproduction** associated with Table 9. The reference file is **not a direct transcription of the published table**. This comparison does not apply to the tapered, variable-material case.

## 4. Expected results (in each scenario directory)

| Result | Path |
|---|---|
| CSF–CUF checkpoint | `output/cuf/solution_eq1.cuf.npz` |
| OpenSees H8 checkpoint | `output/fem3d_opensees/solution.npz` |
| CUF equilibration verification | `diagnostics/cuf_eq_stability/summary.md` |
| FEM3D equilibrium verification | `diagnostics/fem3d_residuals/` |
| Displacement comparison | `diagnostics/displacement_comparison_custom/summary.md` |
| Longitudinal displacement / strain / stress | `plot_results/longitudinal/solution_eq1/` |
| Perimeter profiles and CUF sectional maps | `plot_results/transverse/solution_eq1/transverse_x_500/` |
| CUF vs static resultants | `diagnostics/cuf_section_resultants/{all-gauss,element-average}/` |
| FEM3D vs static resultants | `diagnostics/fem3d_section_resultants/{all-gauss,element-average}/` |
| CUF vs FEM3D vs static resultants | `diagnostics/section_resultants/summary.md` |

Each resultant check produces `N`, `Tz`, `My` plots and numerical summaries. The comparison with Table 9 additionally prints the L9/Maclaurin displacement-extrema comparison for Case A only.

**Optional native-stress diagnostic (both cases):** if native FEM3D integration-point stress plots are needed in addition to the complete standard results, run from either scenario directory:

```bash
python -m csf.cuf.tools.plot_strain_stress_boundary_v10 \
  --csf-yaml models/model_cuf.yaml \
  --checkpoint output/cuf/solution_eq1.cuf.npz \
  --fem3d output/fem3d_opensees/solution.npz \
  --stress-mode gauss --gauss-sampling all \
  --output-dir plot_results/gauss
```

The standard run reproduces the supplied numerical comparisons; it does **not** establish discretization convergence or prove the independent physical accuracy of either solver. Those assessments belong to the separate numerical-convergence documentation.
