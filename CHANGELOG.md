# Changelog

## v0.4.0 - 2026-12-29

### CSF-CUF: node-dependent kinematics and local volumetric enrichment

* Added the `nodal_te_le9` and `nodal_mixed` transverse expansion plugins for assigning different kinematic approximation spaces to longitudinal nodes, including Taylor expansions of different orders and Lagrange L9 expansions.
* Introduced the `lagrangeL9_hierarchical` plugin for selective enrichment of named CSF polygons with hierarchical interior modes that vanish on polygon boundaries, preserving the existing L9 interface traces and global numbering.
* Added YAML support for freely named TE and LE expansion definitions and their assignment to groups of longitudinal nodes. Independent polygon selections and enrichment orders can be combined with different longitudinal supports to achieve localized three-dimensional kinematic enrichment.
* Extended the global DOF layout, elemental block assembly, load and constraint evaluation, displacement recovery, and compiled-field export to respect node-specific subsets of a shared transverse basis catalogue.
* Mixed LE and hierarchical L9 enrichment currently require prismatic geometry; standard CSF-CUF variable-geometry and variable-material analyses remain available.

### Longitudinal approximation and numerical performance

* Added the `navier_nodal` trigonometric C0 longitudinal finite-element basis, which exactly represents the first Navier sine and cosine harmonics for element order >= 2, together with basis-specific quadrature recommendations and harmonic checkpoint support.
* Optimized sectional integration and element assembly through compiled basis-factor evaluation, batched sectional coefficient computation, cached Lagrange L9 geometry and derivative evaluations, optimized Scaled Lagrange evaluation, and reduced redundant polynomial and coefficient evaluations.
* Optimized CUF block assembly for uniform and node-dependent kinematics, with selectable auto, classic and block assembly modes.
* Improved augmented-system solver diagnostics and Windows available-memory detection for solver selection.
* Changed longitudinal quadrature selection to use the explicitly declared material polynomial degree rather than infer it from sampled constitutive matrices; when unspecified, a warning is emitted and exact integration of material variation is not guaranteed.

### Material consistency, problem definition, and post-processing

* Strengthened isotropic constitutive validation: when Poisson coupling is specified, E, G and nu must be physically admissible and mutually consistent (relative tolerance 1e-10 for G = E / [2(1 + nu)]). No supplied material modulus is silently changed.
* Added problem adapters for transversely supported half-wave bending and torsion, uniform multisurface loading, and uniform top-edge torsion.
* Added declarative composite problem configuration, physical point-load and full-section clamp descriptors, displacement reporting, and Carrera-style benchmark post-processing.
* Extended NPZ checkpoint export and evaluation for nodal, pure Taylor, locally enriched, and harmonic longitudinal fields, including fixed-section displacement-gradient evaluation.
* Expanded strain/stress boundary and perimeter post-processing, including native OpenSees H8 Gauss-point stresses, material sampling centroids, H20 reference overlays, and material-side field recovery.
* Added a tool to check one-sided displacement and traction compatibility across CSF polygon interfaces.
* Removed obsolete internal solver and case implementations (`case_pre.py`, `element_old.py`, `element_pre.py`, and `engine_pre.py`).

### Packaging

* Retained Python >= 3.10 and SciPy >= 1.15, < 1.16, together with the existing command-line entry points and optional `examples`, `sp` and `pardiso` dependency groups.
* Restored the published package's author and license-file metadata and the setuptools minimum required for SPDX license metadata.

## v0.3.0

* Added CSF-CUF C-shaped beam benchmarks with FEM3D comparisons and displacement, strain, and stress results.
* Added bridge-like variable-section bending and torsion cases, including convergence analysis and shear-stress comparisons.
* Added custom transverse expansion examples and documentation for the generalized expansion interface.
* Integrated the Lagrange L9 transverse expansion into the library and refined its derivative evaluation for variable sections.
* Extended numerical diagnostics with stiffness symmetry checks, KKT equilibration verification, and optional MITC assembly diagnostics.
* Added displacement-difference visualization and expanded boundary-field post-processing.
* Expanded technical documentation covering variable-section formulation, Gaussian quadrature, stress recovery, YAML configuration, and reproducibility workflows.

## v0.2.9

* Refactored CSF-CUF to support external transverse expansions and longitudinal shape functions.


## v0.2.5
* Added CSF-CUF I-Shape cases.


# v0.2.4
* CSF-CUF Generalize longitudinal basis handling


# v0.2.3
* CSF-CUF validation against Carrera and Giunta (2010)

# v0.2.1

* added packaged CUF problem and output adapters for bending, torsion, and physical-surface loading
* added support for loading CUF adapters from importable Python modules as well as filesystem paths
* improved the numerical robustness of the Serendipity-Lagrange basis evaluation
* added tools and reference workflows for evaluating compiled displacement checkpoints and validating CSF-CUF models against FEM3D



# v0.2.0

* implemented the Carrera Unified Formulation (CUF) model
* added `container_idx` to polygon class


## v0.1.9.7
* added container_idx on polygon class

## v0.1.9.6

* Separated the polygon stress analysis into `polygon_stress.py` and added the shear-stress formulations.


## v0.1.9.5

* home page fixed yaml.

## v0.1.9.4

* Added PCHIP interpolation support for `T_lookup` and `E_lookup`.


## v0.1.9.3

* Added the `equalize_z` parameter to `plot_volume_3d`.
* Added the `show_legenda` parameter to `plot_section_2d`.


## v0.1.9.2
add explicit CSF model length


## v0.1.9.1 
fixed 


## v0.1.9
fix Roark shear_weight deviation; move plot_section_variation to Visualizer; unify Lobatto intervals

## v0.1.8
fix _etol_k evaluation, sp_csf allow cell poligon,optimize J_sv_cell computation, optimize J_sv_cell computation ,move visualization logic to Visualizer class

## V0.1.7
NREL validation: updated J_sv_wall thickness computation

## v0.1.5 - v0.1.6 

- 2026-05-16 - Refactor csf_sp and improve handling of closely spaced geometries. Add shear_weight_laws support and legend to plot_volume.

## v0.1.4

- 2026-05-09 - added analyse_torsion_carrier for G_i  -> e.j is G.J on csf_sp

## v0.1.3

- 2026-05-04 - Introduction of the shear_weight field

## v0.1.2.5

- 2026-04-24 -  removed weight comment

## v0.1.2.4

- 2026-04-24 - sectionproperties to csf
- 2026-04-21 - Delete src/csf/io/section_field-gt1.py

## v0.1.2.3

- 2026-04-16 - improved yaml geometry check

## v0.1.2.2

- 2026-04-16 - fixed j_sv_cell inner loop
- 2026-04-15 - Create csf_sp_wall_complex_verification.py
- 2026-04-15 - Create csf_sp_cell_verification.py
- 2026-04-15 - Create csf_sp_complex_integration_verification.py
- 2026-04-11 - Update csf_to_openfast.py
- 2026-04-10 - csf_to_openfast
- 2026-04-10 - Update run_pier50.py
- 2026-04-10 - Update compare_results.py
- 2026-04-10 - Update run_pier50.py
- 2026-04-10 - Update compare_results.py
- 2026-04-10 - Create run_pier50.py
- 2026-04-10 - Create compare_results.py
- 2026-04-06 - Update csf_to_elastodyn.py
- 2026-04-06 - Update bmodes_out_to_elastodyn.py
- 2026-04-06 - Update generate_openfast_case_templates.py
- 2026-04-06 - Update csf_to_elastodyn.py
- 2026-04-06 - Update bmodes_out_to_elastodyn.py
- 2026-04-05 - Create csf_to_elastodyn.py
- 2026-04-05 - Create bmodes_out_to_elastodyn.py
- 2026-04-05 - Create generate_openfast_case_templates.py

## v0.1.2.1

- 2026-04-04 - plot_volume3d modified

## v0.1.2

- 2026-04-02 - set_weight law fixed
- 2026-03-31 - Create csf_polygon_hole_builder.py
- 2026-03-31 - Delete src/csf/utils/csf_create_cone.py
- 2026-03-31 - Create writegeometry_rio_v2.py

## v0.1.1

- 2026-03-27 - fixed plot properties

## v0.1.0

- 2026-03-20 - sap2K export report J_tors desc
- 2026-03-20 - export modified
- 2026-03-19 - J_tors desc skip modified
- 2026-03-19 - fix J_tors
- 2026-03-18 - Create writegeometry_v6_twist.py
- 2026-03-15 - twisttower
- 2026-03-15 - Delete cases directory
- 2026-03-15 - Create writegeometry_v6_twist.py
- 2026-03-14 - add t auto in @cell
- 2026-03-13 - modifies area and volume report
- 2026-03-08 - sectionproperties added
- 2026-03-08 - scf sectionproperties added
- 2026-02-28 - Fix section_field.py polygon_area_centroid
- 2026-02-28 - Fix csf_reader.py
- 2026-02-27 - Delete actions-examples/pycba_wz_demo directory
- 2026-02-27 - Delete actions-examples/Museum-Mercedes-Benz directory
- 2026-02-27 - Delete actions-examples/blade directory
- 2026-02-27 - modifed sap2000/opensees  J=> Ip
- 2026-02-24 - J_sv removed
- 2026-02-23 - plot properties fixed J_sv
- 2026-02-23 - validation yaml weight_laws
- 2026-02-22 - CSFStackd modified
- 2026-02-22 - Create cylinder_withcheck.py
- 2026-02-22 - Delete example/cilinder_withcheck.py
- 2026-02-21 - Expose Visualizer in public API and update CSF reader/section field
- 2026-02-21 - Adopt src layout and fix intra-package imports
- 2026-02-19 - J_sv_cell/wall t modified opensees export
- 2026-02-19 - CSFStacked first release
- 2026-02-09 - fixed @cell/@wall tag
- 2026-02-07 - J_sv_cell modified + plot2d legend
- 2026-02-07 - tornal mixed exmaple
- 2026-02-07 - action examples
- 2026-02-07 - API CSF completed
- 2026-02-07 - WIP before sync


## v0.1.0

- 2026-01-09 - remove: tsection_opensees.py (keep local copy)
- 2026-01-09 - feat: complete OpenSeesPy integration and release V1

## v0.1.0

- 2026-01-09 - feat: complete OpenSeesPy integration and release
- 2026-01-09 - restored:  verifier script from repository
- 2026-01-09 - remove: delete verifier script from repository
- 2026-01-09 - feat: integrate OpenSeesPy and enhance section analysis core
- 2025-12-27 - Update tsection_opensees.py
- 2025-12-27 - Update tsection_opensees.py
- 2025-12-26 - Align core engine with README: implemented torsional estimation
- 2025-12-26 - opensees update
- 2025-12-26 - Counter-Clockwise negative area are forbitten
- 2025-12-25 - assemble_element_stiffness_matrix at 19 points
- 2025-12-25 - fix: update imports from section_field to csf in example scripts
