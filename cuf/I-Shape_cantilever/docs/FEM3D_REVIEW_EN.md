# FEM3D implementation review and benchmark verification

## Scope and design

This revision addresses the origin of physical model information in the supplied `I-Shape_cantilever` scenario. The CSF implementation supplied in `src(3).zip` was used as the API reference and was not modified. The case, model and problem YAML files were not changed. No new CSF API or physical law was introduced.

The numerical solver is still OpenSees `stdBrick`. The original H8 geometry interpolation, material sampling at the H8 geometric centroid, consistent projected-area loading, and native stress acquisition remain in place. Changes are limited to physical-data access, validation, export and the corresponding consumers of the exported data.

## Changes by file

| File | Revision |
|---|---|
| `fem3d/run_opensees_csf.py` | Obtain member length, unweighted polygon area, physical edge lengths, E, G, Poisson and C directly from existing CSF APIs. Check mesh-interface compatibility at each sampled station. Export original state and constitutive matrices, retain native stresses and legacy support balance fields. |
| `fem3d/check_opensees_residuals.py` | Use exported C with engineering shear strain; remove isotropic material reconstruction and physical-data fallbacks. Require the load and constraint metadata. |
| `adapters/loads/vertical_face_tractions.py` | Use CSF's existing signed-area inspection field instead of local polygon area calculation. Remove the unused longitudinal slope in the CUF projected-area quadrature; its projected Jacobian is independent of that slope. |
| `tools/converge_opensees_csf.py` | Use the exported CSF `member_length` for numerical mesh size, and require consistent saved length across convergence steps. |
| `tools/plot_fem3d_N_T_M_from_npz.py` | Use the CSF length and physical edge-length API in normalization and reference load quadrature. Obtain the separately reported unweighted section area, `csf_area_mm2`, directly from `field.section_area_by_weight(x)["total_area_geometric"]`; do not reconstruct it from the sectional integration weights. |
| `tools/compare_cuf_fem3d_N_T_M.py` | Use the CSF length and a separate projected-load quadrature using CSF physical edge lengths. No assumed longitudinal geometry derivative is needed for this projected load. |
| `tools/compare_cuf_fem_displacements.py` | Use and propagate CSF member length instead of deriving it from endpoints. |
| FEM3D tests | Update material-state tests and add actual CSF API, projected-load, matrix-order, residual and strict-data-contract tests. |


The obsolete `fem3dold/` directory and the duplicate `run_opensees_csf_native_stresses_v02.py` driver were removed from the revised source distribution. The single driver exports native Gauss stresses, element tags, support reactions and global force/moment balances. Reproducibility commands now use that driver.

## API provenance

The actual supplied source was checked, rather than assuming API names from documentation. In particular:

- `csf/continuous_section_field.py`: `ContinuousSectionField.L`, `section()`, `section_area_by_weight()` and `inspect_section_entities()`. `per_polygon[].area_geom` and `area_signed` are unweighted signed outer areas. The public `polygon_area_centroid()` helper in this version multiplies by `poly.weight` and is therefore not used for the physical area.
- `csf/section_field.py`: `get_edge_length(polygon, edge_idx)` uses one-based edge numbering.
- `csf/cuf/csf_bridge.py`: `domain_state(x, domain_id)` exposes E, G and optional Poisson; `constitutive_provider.matrix()` delegates to the existing material provider.
- `csf/cuf/core/section.py`: the section provider's domain ID is a one-based index into evaluated polygons. This is an indexing convention, not a physical inference.
- `csf/cuf/core/nucleus.py`: the CUF constitutive order is `(xx, yy, zz, yz, xz, xy)`.

The adapter constructs an expected solver matrix only to test whether OpenSees can represent the state supplied by CSF. It does not use that calculation to replace the state or the exported C. Local edge matching, node hashing, H8 volumes, centroids, Jacobians and residuals are numerical meshing/solution operations, not sources of physical model properties.

## Historical pre-solve regression and automated tests

The real CSF source was placed on `PYTHONPATH`; the original and revised drivers were executed in `--mesh-only` mode on the supplied model and case. These runs use the real CSF reader, material providers and local problem adapters. The regression compared the original and revised arrays, not just printed resultants.

| Mesh divisions (nx, nu, nv) | H8 | Nodes | Regression result |
|---|---:|---:|---|
| (2, 2, 2) | 72 | 171 | Geometry, connectivity, domain mapping, material sample points, volumes, supports and nodal loads identical. E and G identical; max Poisson difference 1.67e-16. |
| (8, 3, 3) | 648 | 1008 | Same geometry and load arrays identical. Max E difference 1.46e-11, G identical, max Poisson difference 2.22e-16. |

Both meshes give the same load resultant, `(0, 0, -473220) N`, and bending moment about the global y axis, `+236610000 N mm`, before and after the revision. All compared arrays pass `assert_allclose` with `rtol=1e-12, atol=1e-10`. The small physical material differences are from obtaining the values directly rather than algebraically recovering them from C. These are pre-solve regressions, not displacement or stress convergence results.

Fifteen automated tests passed. They include the original H8 centroid/native-stress contract tests, exact comparison of saved E/G/Poisson/C with the actual CSF API at every sample point of a small mesh, independent projected-load quadratures, rejection of incompatible material state, the zero-versus-absent Poisson distinction, verification of the engineering shear order, a constant-gradient residual patch test, and rejection of a checkpoint missing the constitutive matrix. All Python sources in `adapters`, `fem3d` and `tools` compiled successfully. The detailed console results are in `fem3d/verification/`.

## Subsequent numerical verification on Windows 11

The original review was conducted without OpenSeesPy in its test environment. The following results were obtained subsequently in the target environment (Python 3.12.10, OpenSeesPy 3.8.0), using the revised workflow. They are benchmark results, not a rerun of the original before/after regression.

### Shared physical model and independent discretizations

Both methods reference the same physical problem, `problems/geometry_material_80pct_composite.yaml`, and CSF model, `models/i_shaped_taper80_l9_web3.yaml`. Geometry and material are obtained through CSF APIs; loads and constraints are supplied through the problem interfaces. Numerical discretization remains solver-specific.

| Parameter | CSF–CUF | FEM3D OpenSees |
|---|---|---|
| Case (relative to `cases/`) | `convergence_h_v02/step_003.yaml` | `convergence_p_v02/step_003.yaml` |
| Longitudinal discretization | 6 elements, degree 12 | 80 H8 divisions |
| Transverse discretization | L9, nine domains | 6 × 6 per domain |
| H8 elements | — | 25,920 |
| Displacement DOFs before constraints | 12,483 | 93,555 |
| Vertical displacement at P [mm] | -80.412288 | -80.123116 |
| Recorded end-to-end time [s] | 134.3671455 | 60.807686 |

P = (1000, -33, 35) mm in the analysis coordinate system. The CUF parameters in the FEM case file do not control the H8 mesh. The transverse discretizations are prescribed choices, not results of transverse convergence studies.

### Longitudinal convergence and displacement comparison

The CUF h-study used N = 2, 4, 6 with p = 12; the independent p-study used p = 2, 3, 4 with N = 10. Both satisfied the documented two-successive-change criterion of 0.5% for the monitored displacement. The selected CUF configuration is N = 6, p = 12.

The FEM3D longitudinal GCI study used nx = 20, 40, 60, 80, 100, 125 with fixed nu = nv = 6. The selected nx = 80 mesh has a reported GCI of 0.47775504% for the monitored displacement. The asymptotic regime was not assessed.

| Displacement sampling | Relative vector L2 difference [%] |
|---|---:|
| H8 centers | 0.3583452 |
| FEM3D nodes | 0.3604194 |
| Volume-weighted H8 centers | 0.358272 |

All displacement samples are retained, including those near the clamp. The FEM3D displacement norm is the reference for these relative differences.

### Sectional resultant comparison

The two solutions are evaluated at the same 20 physical section stations. CSF–CUF stresses are evaluated from its solution; FEM3D uses the arithmetic mean of the eight native OpenSees Gauss-point stresses per H8 (P0 per cell). Both are integrated over the CSF section. The prescribed-load equilibrium resultants provide an independent reference.

| Excluded distance [mm] | Action | Maximum CUF deviation | Maximum FEM3D deviation | Unit |
|---:|---|---:|---:|---|
| 100 | N | 17.576921 | 25.542127 | N |
| 100 | Tz | 440.72825 | 72.529936 | N |
| 100 | My | 187547.49 | 481406.66 | N mm |
| 200 | N | 3.520443 | 22.844722 | N |
| 200 | Tz | 3.2652931 | 65.169003 | N |
| 200 | My | 631.54362 | 419067.75 | N mm |

The 100 mm and 200 mm cutoffs retain 18 and 16 stations respectively for quantitative statistics; all 20 stations remain in the full results. These cutoffs do not establish the physical extent of the clamp-affected region. No pointwise stress convergence or general superiority claim is made.

## Current scope and reproducibility

The supported H8 mesher remains limited to convex Q4 domains with conforming full-edge interfaces, no holes, and compatible subdivisions. The local load and clamp prescriptions remain deliberately specific. The separate CUF-only surface-stress diagnostics are outside the FEM3D revision. A dedicated solved before/after regression of the original and revised drivers is not established by the subsequent benchmark runs.

Use the single `fem3d/run_opensees_csf.py` driver. Retain the exported `member_length`, native `gauss_stress`, and `element_C` with its component-order metadata where required by the residual checker. Regenerate incompatible historical checkpoints and retain source and input provenance; do not bypass validation checks.

For a complete manual reproduction, starting from the scenario directory, follow [Manual commands — PowerShell](CSF_CUF_FEM3D_Manual_Commands_PowerShell.md). For the quantitative results, checkpoint identities and detailed evaluation scope, see [Benchmark results](CSF_CUF_FEM3D_Benchmark_Results.md). The [full reproducibility workflow](CSF_CUF_FEM3D_Full_Reproducibility_Workflow_EN_v02.md) provides the broader procedure.

This review preserves the historical implementation audit and records the subsequent benchmark evidence. Updating this document does not constitute a new solver execution or a fresh source-code audit.
