# **DRAFT** 

# CSF–CUF / FEM3D: reproducibility documentation

This directory contains the **seven-stage reproducibility documentation** for the I-shaped cantilever benchmark. Install and activate the environment from the repository root first; run analysis commands from `cuf/I-Shape_cantilever`, not from `docs/`. The scenario requires the complete repository, including the CSF source and package installation files.

### Manual benchmark reproduction

Choose the command sequence appropriate for your operating system:

- **[Windows (PowerShell)](CSF_CUF_FEM3D_Manual_Commands_PowerShell.md)** - complete step-by-step reproduction procedure for Windows.

- **[Linux (Bash)](CSF_CUF_FEM3D_Manual_Commands_Linux.md)** - equivalent step-by-step reproduction procedure for Linux.

## Documentation index

| File | Purpose |
|---|---|
| [Complete manual workflow](CSF_CUF_FEM3D_Full_Reproducibility_Workflow_EN_v02.md) | Explanation of the seven scientific stages, with Bash commands for independent refinement studies and the final displacement and matched sectional-action comparisons. |
| [CSF–CUF longitudinal convergence method](CSF_CUF_Longitudinal_Convergence_Method.md) | h- and p-refinement, observed tip displacement, two-successive-increment criterion, provenance, and limits. |
| [FEM3D implementation review](FEM3D_REVIEW_EN.md) | Detailed review of the OpenSees H8 implementation, CSF API provenance, physical-data consistency, regression tests, and numerical verification of the final benchmark. |
| [FEM3D GCI method](README_FEM3D_GCI_ASME_VV10_1.md) | Three-grid Richardson/GCI formulation, triplet selection, mesh metrics, reporting, and limitations. |
| [Sectional-action comparison method](CSF_CUF_FEM3D_Sectional_Action_Comparison_Method.md) | Common definitions of N, Tz and My; CSF quadrature; CUF stress calculation; native-stress FEM3D recovery; load reference; section matching. |
| [Native FEM3D sectional resultants](FEM3D_NATIVE_SECTION_RESULTANTS.md) | OpenSees stress component order, Gauss-point sampling, center P0 recovery, and generated data. |
| [Displacement-verification methodology](CSF_CUF_FEM3D_Displacement_Verification_Methodology_Paper.md) | Common physical sampling, vector displacement differences, volume-weighted norms, and verification methodology suitable for the manuscript. |
| [Benchmark results and traceability](CSF_CUF_FEM3D_Benchmark_Results.md) | Final configurations, numerical results, timing and checkpoint identities. |

## Which commands to follow

**On Windows, follow the manual PowerShell sequence.** The complete workflow explains the same scientific stages and gives Bash equivalents; shell continuation syntax differs. The final CUF configuration is N=6, p=12 (h-series step_003); the FEM3D reference is 80 × 6 × 6, generated using the p-series step_003 physical-problem entry point. Read the new CUF and GCI selection records before continuing to the final comparisons.

For a new reproduction, preserve existing outputs and start with fresh result directories. The manual gives the commands. The h-series runner solves N=2 and N=4 first, then solves N=6 with verified skipping of the first two cases, so its checkpoint and manifest remain synchronized. Record the exact repository revision and resolved dependency versions with the new results.

The following distinctions are intentional:

- CSF–CUF h/p stabilization uses successive **CUF-only** tip-displacement changes; it is not a GCI analysis.
- FEM3D GCI is estimated from a **single monitored displacement** under longitudinal mesh refinement at fixed transverse discretization; the asymptotic regime is not independently certified.
- The selected native-stress FEM3D `center` recovery averages eight Gauss stresses per H8 cell; it is not a native stress measurement at the cell center.
- CSF–CUF / FEM3D displacement-field comparisons are **post-selection verification**, not a criterion to choose CUF or FEM3D refinements.
- Matched N, Tz and My comparisons are reported with both 100 mm and 200 mm evaluation cutoffs. These retain 18 and 16 of the 20 sampled sections respectively; all sections remain in the complete data and plots. Neither cutoff defines a validated physical disturbance boundary.
- Surface-traction and volume residual checks are **outside this current benchmark workflow**.

This curated directory intentionally excludes superseded workflows, draft scratchpads, historical case manifests, optional source patches, and the separate residual-diagnostics documentation. Numerical outputs and provenance belong in their respective `diagnostics/`, `output/`, and `fem3d/convergence_gci/` folders, not in this `docs/` directory.
