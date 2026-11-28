# Final I-shaped cantilever benchmark: results and traceability

This document records the selected numerical configurations and the results of the reported executions. It complements the [reproducibility workflow](CSF_CUF_FEM3D_Full_Reproducibility_Workflow_EN_v02.md); it does not introduce a new solver or a new convergence criterion.

## 1. One physical model, two numerical approximations

Both cases reference `problems/geometry_material_80pct_composite.yaml` and `models/i_shaped_taper80_l9_web3.yaml`. The archived sectional-comparison provenance records these common paths. The displacement and sectional-action reports identify the same two checkpoint hashes. The physical data are supplied by CSF, whereas the numerical approximation is solver-specific.

| Setting | CSF–CUF | OpenSees FEM3D |
|---|---|---|
| Case | `convergence_h_v02/step_003.yaml` | `convergence_p_v02/step_003.yaml` |
| Longitudinal discretization | N=6, p=12 | nx=80 |
| Transverse discretization | Nine-domain quadratic L9 | nu=nv=6 per domain |
| Longitudinal Gauss order | 15 | Native H8 integration |
| CUF sectional Gauss order | 12 | Not applicable to H8 stiffness |
| CUF MITC / equilibration | false / 1 | Not applicable |
| H8 elements | — | 25,920 |
| Displacement DOFs before constraints | 12,483 | 93,555 |
| u_z(P) [mm] | -80.41228828343 | -80.1231155666 |
| End-to-end measured time [s] | 134.3671455 | 60.807686 |

P = (1000,-33,35) mm in the CUF/OpenSees frame, with x longitudinal and z vertical. The DOF counts exclude auxiliary constraint multipliers. The CUF-specific N=10, p=4 entries in the FEM case do not specify the FEM mesh. They belong to the independent CUF p-study. The final CUF reference is the h-study step 003, N=6, p=12.

The timing values are from separate user-reported direct solver executions; they include the command's full execution and output writing. The current manual times the third h case through the CUF runner to preserve its manifest; that new measurement also includes validation of the first two cases and orchestration. Keep its timing label distinct from the archived direct measurement above. A lower number of DOFs does not imply a shorter wall-clock time. The figures do not establish a general performance ranking.

## 2. Displacement comparison

The following values are transcribed from `displacement_comparison/summary.md`. All samples are retained, including those near the clamp. Relative L2 is normalized by the FEM displacement norm.

| Sampling | Points | Vector RMS [mm] | Maximum vector difference [mm] | Relative L2 [%] |
|---|---:|---:|---:|---:|
| H8 centers | 25,920 | 0.14101497 | 0.28689789 | 0.3583452 |
| H8 nodes | 31,185 | 0.14279407 | 0.28972209 | 0.3604194 |
| Volume-weighted centers | 25,920 | 0.13154696 | — | 0.358272 |

These measures compare two discretized solutions, not either solution against an exact displacement field.

## 3. Sectional actions

The common stations are x=6.25+50k mm, k=0,...,19. The reference is the prescribed-load equilibrium resultant. Both models use CSF sectional quadrature; CUF evaluates its displacement-derived stress and FEM3D uses an eight-Gauss arithmetic mean of native H8 stresses (P0 per cell). These are distinct stress recovery procedures, declared explicitly rather than treated as identical pointwise stress representations.

For each cutoff, define the maximum deviation as max over admitted stations of the absolute difference. The following values are transcribed from the two archived `comparison_report.md` files.

| Cutoff [mm] | Action | CUF vs theory | FEM3D vs theory | CUF vs FEM3D | Unit |
|---:|---|---:|---:|---:|---|
| 100 (18 cuts) | N | 17.576921 | 25.542127 | 41.097245 | N |
| 100 | Tz | 440.72825 | 72.529936 | 476.33818 | N |
| 100 | My | 187547.49 | 481406.66 | 638701.79 | N mm |
| 200 (16 cuts) | N | 3.520443 | 22.844722 | 22.893146 | N |
| 200 | Tz | 3.2652931 | 65.169003 | 63.152328 | N |
| 200 | My | 631.54362 | 419067.75 | 419589.48 | N mm |

For a dimensionless comparison, divide the maximum absolute deviation by the maximum absolute theoretical action on the same admitted stations and multiply by 100. For N the theoretical action is zero, so the relative error is undefined.

| Cutoff [mm] | Action | CUF vs theory [%] | FEM3D vs theory [%] | CUF vs FEM3D [%] |
|---:|---|---:|---:|---:|
| 100 | Tz | 0.10421 | 0.01715 | 0.11263 |
| 100 | My | 0.09923 | 0.25471 | 0.33793 |
| 200 | Tz | 0.000869 | 0.01735 | 0.01681 |
| 200 | My | 0.000424 | 0.28111 | 0.28146 |

The cutoffs define evaluation intervals only. Neither establishes the physical length of the clamp-affected region, which is outside the present study. Keep the full 20-station data and plots. No claim of pointwise stress superiority or complete stress-field convergence follows from these comparisons.

## 4. Recorded input identities

The displacement summary JSON and sectional comparison provenance agree on the following SHA-256 identifiers:

- CUF: `4bb2fceeff6b217d84b2fab99e76b7592897f396aba6abdeea299f9c4a880d6d`
- FEM3D: `a5098a9cd3fe349a69498dcdc002d6ebec424e74bc4f25dc68132f5d729f0659`

The hashes identify the archived inputs, not a mandatory bitwise match across platforms. Archive the actual input files and source revision when publishing the benchmark. The GCI values are recorded in the included convergence reports, and the wall-clock measurements were reported with the direct execution commands. The comparisons and six-case CUF stabilization values come from the archived post-processing reports. The documentation revision does not rerun either solver.

The scenario archive does not identify the full CSF repository commit or freeze every installed dependency. Do not infer these from checkpoint hashes. The manual records the actual source commit, working-tree status and resolved package versions for each new reproduction; publish those records with the corresponding results.

## 5. Scope

The prescribed L9 expansion and transverse FEM3D 6 × 6 subdivision are fixed numerical choices. Only longitudinal stabilization is assessed, separately for CUF and FEM3D. The exploratory crossed h–p study, transverse sensitivity and determination of the clamp-affected region are not prerequisites for reproducing this benchmark.
