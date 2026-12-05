# Reproducibility

All commands are executed from the scenario root. The input chain is identical for the CUF and H8 solvers:

```text
cases/case.yaml
    -> problems/problem.yaml
        -> models/model_cuf.yaml
    -> validation/surface_halfwave_multi.py
```

## 1. Environment

Install a compatible CSF/CUF package and the shared OpenSees requirements in the active environment. Record the CSF commit/version and Python, NumPy, SciPy and OpenSeesPy versions for published comparisons.

```bash
python -m pip install -r ../fem3d_opensees/requirements.txt
```

## 2. Inspect the physical model

```bash
csf-actions models/model_cuf.yaml models/action.yaml
```

Check the current section geometry, connectivity, material fields, load edge selectors and physical boundary conditions before solving.

## 3. CUF solution

```bash
csf-cuf cases/case.yaml
python ../tools/verify_cuf_eq_stability.py
```

With the supplied configuration the CUF checkpoint prefix is `solution`, the output directory is `output/cuf/`, and the first equilibration checkpoint is `output/cuf/solution_eq1.cuf.npz`. The stability check writes its reports to `diagnostics/cuf_eq_stability/`. If modifying the case, adjust the output names and tool options to the new configuration.

## 4. Independent H8 reference

```bash
python ../fem3d_opensees/run_opensees_csf.py cases/case.yaml output/fem3d_opensees/mesh_check.npz --nx 8 --nu 2 --nv 2 --mesh-only
python ../fem3d_opensees/run_opensees_csf.py cases/case.yaml output/fem3d_opensees/solution.npz --nx 40 --nu 3 --nv 3
python ../fem3d_opensees/check_opensees_residuals.py output/fem3d_opensees/solution.npz --output-dir output/fem3d_opensees/residuals
```

The H8 reference uses the same physical geometry, material field and adapter as CUF, but its own mesh. These mesh settings are examples only. Repeat with progressively refined meshes and distinct output checkpoint names; establish displacement and stress convergence before reporting comparisons. Material sampling and stress storage follow the shared H8 driver contract.

## 5. Post-processing

Use post-processors compatible with the H8 checkpoint schema and the corresponding CUF checkpoint. No H20-only comparison scripts are used here. Store comparison diagnostics under `diagnostics/` and figures under `plot_results/`.

The optional `../tools/compare_table9_N18_L9.py` compares against the CSF-CUF Maclaurin N=18 reference for the exact original prismatic benchmark, not directly against the published paper values. Do not apply it to a tapered or variable-material variant. Its separate reference text is required; see `../tools/README.md`.

No convergence claims or computed numerical results are carried over from the previous H20 workflow.
