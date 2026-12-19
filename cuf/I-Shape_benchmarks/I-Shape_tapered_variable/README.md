# DFRAFT
# I-section benchmark: CSF-CUF and OpenSees H8

The scenario is identified by its root directory. The physical and numerical inputs are the authoritative model definition; the same internal filenames and execution commands apply to each scenario.

## Inputs

| File | Responsibility |
|---|---|
| `models/model_cuf.yaml` | Common CSF geometry and material fields for CUF and H8 |
| `models/action.yaml` | Optional geometry and sectional-property visualization |
| `problems/problem.yaml` | Physical problem parameters and loaded surface selectors |
| `cases/case.yaml` | CUF discretization, integration, solver and sampling options |
| `validation/surface_halfwave_multi.py` | Physical problem adapter shared by CUF and H8 |

CSF supplies the geometry and material fields. The CUF solver uses its configured transverse and longitudinal approximations. The shared OpenSees driver builds an independent conforming H8 mesh from the same CSF domains. It does not use the CUF expansion.

## Run from the scenario root

Install the compatible CSF/CUF package and the requirements listed in `../fem3d_opensees/requirements.txt` in the active Python environment.

Inspect the CSF model (optional):

```bash
csf-actions models/model_cuf.yaml models/action.yaml
```

Run CSF-CUF:

```bash
csf-cuf cases/case.yaml
```

Check the H8 mesh and then solve:

```bash
python ../fem3d_opensees/run_opensees_csf.py cases/case.yaml output/fem3d_opensees/mesh_check.npz --nx 8 --nu 2 --nv 2 --mesh-only
python ../fem3d_opensees/run_opensees_csf.py cases/case.yaml output/fem3d_opensees/solution.npz --nx 40 --nu 3 --nv 3
```

These are example mesh settings, not a certified converged reference. Increase the mesh refinement and verify convergence before numerical comparisons.

Check the H8 equilibrium residuals and CUF equilibration stability:

```bash
python ../fem3d_opensees/check_opensees_residuals.py output/fem3d_opensees/solution.npz --output-dir output/fem3d_opensees/residuals
python ../tools/verify_cuf_eq_stability.py
```

The Table 9 auxiliary comparison in `../tools/` is applicable only to the original prismatic constant-material reference configuration with the expected geometry, material, load and checkpoint schema. See the shared tools documentation. H20-only tools are not part of this active workflow and must not be used with H8 results.

See [physical problem and CUF formulation](Part-I-CSF-CUF-Model.md), [reproducibility](reproducibility.md), [shared H8 implementation](../fem3d_opensees/README_OpenSees_CSF_API.md), and [shared tools](../tools/README.md).

## Create a new scenario

Copy this directory within the same benchmark family and rename the copy. Edit `models/model_cuf.yaml` for geometry or material changes, `problems/problem.yaml` for supported physical problem parameters, and `cases/case.yaml` for CUF numerical settings. The local adapter can be extended for new physical laws; the shared H8 driver need not be copied. H8 mesh settings are CLI options. If changing member length, update the optional visualization stations in `models/action.yaml` as needed.

Use a clean source case or remove generated results from the new copy before solving. Keep outputs, diagnostics and plots local to each scenario. The input files and local adapter are the only scenario-specific executable configuration. No generated numerical results are included in this package.
