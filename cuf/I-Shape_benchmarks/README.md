# DRAFT

# I-section beam benchmarks: CSF–CUF and FEM 3D

This directory brings together numerical studies of I-section beams under **bending and torsion**. An I-section has two flanges joined by a central web. The studies use **CSF (Continuous Section Field)** to describe geometry and material properties, and **CUF (Carrera Unified Formulation)** to approximate structural displacements. Independently computed three-dimensional finite-element solutions, using OpenSees eight-node brick elements (H8), provide numerical references.

The documentation is organised into three complementary guides:

| Guide | Purpose |
|---|---|
| [Convergence study](I-Shape_convergence_study/README.md) | Documents the numerical refinement studies used to assess the sensitivity of selected quantities to the longitudinal CSF–CUF discretization and the FEM 3D mesh, for the prismatic and tapered configurations. |
| [Prismatic I-section with constant material](I-Shape_prismatic_constant/README.md) | Describes the constant-section, homogeneous beam and the reproduction of its bending and torsion comparisons using a 15-domain L9 cross-sectional approximation and previously computed FEM 3D references. |
| [Tapered I-section with variable material](I-Shape_tapered_variable/README.md) | Describes a beam whose section height and web stiffness vary along its length. It covers the 9-, 15-, 30-, 60-, 90- and 120-domain cross-sectional models, case execution, and displacement-extrema comparisons with the corresponding FEM 3D references. |


## Framework documentation

The references below follow a recommended reading order: framework overview, physical model and material description, mathematical coupling, analysis configuration, and execution. This is a presentation order, not a computational pipeline: the physical model, structural problem, and numerical case remain separate descriptions composed within the same analysis.

| Order | Documentation | Purpose |
|---|---|---|
| 1 | [CSF–CUF overview](https://github.com/giovanniboscu/continuous-section-field/blob/main/cuf/readme.md) | Introduces the framework and distinguishes the physical sectional description, CUF approximation, and numerical solver. |
| 2 | [CSF: continuous physical section model](https://github.com/giovanniboscu/continuous-section-field/blob/main/docs/model/architecture.md) | Explains how geometry and material participation are represented continuously along the member, independently of the structural approximation. |
| 3 | [Coordinate systems and displacement conventions](https://github.com/giovanniboscu/continuous-section-field/blob/main/cuf/docs/coordinate_systems.md) | Defines the correspondence between CSF and CUF coordinates and displacement components before interpreting geometry, loads, and results. |
| 4 | [Weight and shear-weight laws](https://github.com/giovanniboscu/continuous-section-field/blob/main/docs/CSFLongitudinally-varying-homogenization-user-guide.md) · [CUF constitutive interface](https://github.com/giovanniboscu/continuous-section-field/blob/main/docs/model/csf_cuf_sectional_constitutive_interface.md) | Explains longitudinal participation laws, their constitutive interpretation in CUF, and the distinction between implemented material laws and the general constitutive-provider interface. |
| 5 | [Continuous geometry–material field formulation](https://github.com/giovanniboscu/continuous-section-field/blob/main/docs/model/CSF_CUF_Continuous_Geometry_and_Material_Field_Formulation.md) | Derives how the physical field and CUF approximation enter sectional coefficients, weak-form matrices, and longitudinal operators, including longitudinal derivatives of section-dependent bases. |
| 6 | [YAML configuration reference](https://github.com/giovanniboscu/continuous-section-field/blob/main/cuf/docs/yaml_reference/readme.md) | Introduces the configuration structure and the distinct responsibilities of the physical model, structural problem, and numerical case. |
| 7 | [Problem YAML: physical problem configuration](https://github.com/giovanniboscu/continuous-section-field/blob/main/cuf/docs/yaml_reference/problem_configuration.md) | Explains how `problem.yaml` references the CSF model and specifies physical data interpreted by the selected adapter, including load parameters, surface selectors, and boundary-condition conventions. |
| 8 | [Load and constraint adapter reference](https://github.com/giovanniboscu/continuous-section-field/blob/main/cuf/docs/problem-adapters-reference.md) | Documents the available structural schemes, adapter-specific parameters, and load and constraint implementations, including combined adapters and explicit composition. |
| 9 | [Case YAML: numerical analysis configuration](https://github.com/giovanniboscu/continuous-section-field/blob/main/cuf/docs/yaml_reference/case_configuration.md) | Explains how `case.yaml` selects the problem and adapters, CUF expansion, longitudinal discretization, quadrature, solver, sampling, and output. Includes defaults and compatibility rules for the inspected loader. |
| 10 | [Solver equilibration and the meaning of eq1–eqN](https://github.com/giovanniboscu/continuous-section-field/blob/main/cuf/docs/CSF_CUF_solver_equilibration_iterations.md) | Explains the equilibration settings and checkpoint labels encountered when configuring and comparing runs. Distinguishes algebraic equilibration from mesh refinement, approximation-order convergence, and stress-equilibrium recovery. |
| 11 | [CSF–CUF quick start](https://github.com/giovanniboscu/continuous-section-field/blob/main/cuf/quickstart/README.md) | Brings the preceding concepts together in a runnable example, covering input files, consistent units, execution, and initial result interpretation. Readers seeking immediate execution may start here and return to the references as needed. |
