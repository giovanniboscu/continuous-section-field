# DRAFT

# CSF–CUF: Beams with Continuously Varying Geometry and Material Properties

## Overview

This benchmark suite illustrates the integration of the **Continuous Section Field (CSF)** with the **Carrera Unified Formulation (CUF)** for the structural analysis of beams with constant or continuously varying cross-sectional geometry and material properties.

CSF provides the physical description of the beam, including its cross-sectional domains, geometry and constitutive properties along the longitudinal axis.

CUF provides the kinematic approximation of the three-dimensional displacement field through transverse expansions and longitudinal interpolation functions.

The physical description and the kinematic approximation are defined separately, allowing different numerical approximations to be applied to the same CSF model without modifying its physical definition.

## Benchmark models

Three configurations are considered, progressively introducing material and geometrical variability while preserving the same three physical cross-sectional domains:

- Top flange.
- Web.
- Bottom flange.

| Model | Geometry | Material properties | CSF model |
|---|---|---|---|
| PC - Prismatic Constant | Constant | Constant | [double_t_PC.yaml](models/double_t_PC.yaml) |
| PV - Prismatic Variable | Constant | Continuously variable | [double_t_PV.yaml](models/double_t_PV.yaml) |
| TV - Tapered Variable | Continuously variable | Continuously variable | [double_t_TV.yaml](models/double_t_TV.yaml) |

Each configuration is investigated under bending and torsional loading.

The benchmark sequence progressively extends the original physical problem:

1. **PC:** reproduces the prismatic constant-material configuration investigated by Carrera and Giunta (2010).
2. **PV:** preserves the original cross-sectional geometry while introducing continuously varying material properties.
3. **TV:** preserves the material variation introduced in PV while additionally introducing a continuously varying cross-sectional geometry.

The number of physical CSF domains remains unchanged throughout the entire benchmark sequence.

## Numerical approximation

The transverse displacement approximation is based on scaled Maclaurin expansions:

- Order N18 for bending.
- Order N21 for torsion.

Two longitudinal representations are considered:

| Representation | Description | Selected application |
|---|---|---|
| Navier | Single-half-wave longitudinal representation following Carrera–Giunta (2010) | PC and PV |
| Lagrange finite elements | Piecewise polynomial longitudinal interpolation | TV |

The single-half-wave Navier representation introduces prescribed longitudinal displacement distributions, including the vanishing of the displacement contributions associated with sinusoidal functions at the beam ends.

For beams with variable geometry and material properties, these restrictions may limit the representation of the actual structural response.

Lagrange finite elements allow a more general longitudinal displacement distribution while enforcing the prescribed physical boundary conditions.

The transition from Navier to Lagrange interpolation is performed without modifying the underlying CSF geometry, material properties, loading or boundary conditions.

## Project organization

The benchmark suite separates the physical model, structural problem, numerical approximation and computed results.

| Directory | Description |
|---|---|
| [models/](models/) | CSF geometry and material definitions |
| [problem/](problem/) | Structural problems, loads and boundary conditions |
| [cases/](cases/) | CSF–CUF numerical configurations |
| [cases/longitudinal_FE/](cases/longitudinal_FE/) | Lagrange longitudinal discretizations and convergence cases |
| [output/](output/) | Numerical solution checkpoints and displacement reports |
| [docs/](docs/) | Reproducibility and convergence documentation |

The YAML configuration files are organized into three distinct levels:

| Configuration level | Responsibility |
|---|---|
| Model | Physical geometry, cross-sectional domains and material properties |
| Problem | Association of the physical model with loads and boundary conditions |
| Case | Numerical approximation, integration, solver and output configuration |

This separation allows the same physical problem to be investigated using different numerical discretizations.

## Python scripts

The following Python scripts are used to generate FEM3D reference solutions and perform displacement post-processing.

| Python script | Description | Application |
|---|---|---|
| [fem_driver_v2_2_0.py](fem_driver_v2_2_0.py) | Generates the H8 solid mesh from the CSF model, assigns material properties, applies loads and boundary conditions, solves the structural problem using OpenSees and saves the numerical solution. | FEM3D reference analysis |
| [fem_carrera_tables.py](fem_carrera_tables.py) | Extracts and normalizes displacement maxima according to the conventions adopted in Tables 9 and 10 of Carrera–Giunta (2010). | PC benchmark post-processing |
| [fem_displacement_tables.py](fem_displacement_tables.py) | Extracts dimensional displacement maxima and their spatial locations from FEM3D solution checkpoints, without material-based normalization. | PV and TV benchmark post-processing |

The CSF–CUF analyses are executed through the `csf-cuf` command provided by the installed CSF–CUF package.

## CSF–CUF benchmark cases

The following table provides direct access to the physical models, structural problems and selected numerical configurations.

| Benchmark | CSF model | Problem | Selected case |
|---|---|---|---|
| PC bending | [Model](models/double_t_PC.yaml) | [Problem](problem/bending_PC.yaml) | [Navier N18](cases/bending_PC.yaml) |
| PC torsion | [Model](models/double_t_PC.yaml) | [Problem](problem/torsion_PC.yaml) | [Navier N21](cases/torsion_PC.yaml) |
| PV bending | [Model](models/double_t_PV.yaml) | [Problem](problem/bending_PV.yaml) | [Navier N18](cases/bending_PV.yaml) |
| PV torsion | [Model](models/double_t_PV.yaml) | [Problem](problem/torsion_PV.yaml) | [Navier N21](cases/torsion_PV.yaml) |
| TV bending | [Model](models/double_t_TV.yaml) | [Problem](problem/bending_TV.yaml) | [Lagrange N18 E2 P6](cases/longitudinal_FE/bending_TV_N18_E2_P6.yaml) |
| TV torsion | [Model](models/double_t_TV.yaml) | [Problem](problem/torsion_TV.yaml) | [Lagrange N21 E2 P6](cases/longitudinal_FE/torsion_TV_N21_E2_P6.yaml) |

In the Lagrange configurations, E denotes the number of longitudinal finite elements and P denotes the polynomial interpolation order.

### Additional numerical investigations

Additional configurations are retained to document the transition from Navier to Lagrange interpolation and the longitudinal convergence studies.

| Investigation | Case file |
|---|---|
| TV bending - Navier N18 | [bending_TV.yaml](cases/bending_TV.yaml) |
| TV bending - Navier N20 | [bending_TV_N20.yaml](cases/bending_TV_N20.yaml) |
| TV bending - Lagrange refinement | [bending_TV_N18_E3_P6.yaml](cases/longitudinal_FE/bending_TV_N18_E3_P6.yaml) |
| TV torsion - Lagrange refinement | [torsion_TV_N21_E3_P6.yaml](cases/longitudinal_FE/torsion_TV_N21_E3_P6.yaml) |

These investigations support the selection of the final numerical configurations without increasing the number of physical CSF domains.

## Three-dimensional finite element reference

Three-dimensional finite element reference solutions are obtained using OpenSees and eight-node hexahedral solid elements (H8).

The FEM3D implementation directly uses the same CSF physical description as the corresponding CSF–CUF problem, including:

- Cross-sectional geometry and its longitudinal variation.
- Physical domains and material properties.
- Longitudinal material variation.
- Applied loads.
- Boundary conditions.

Consequently, CSF–CUF and FEM3D represent the same physical problem through different numerical discretizations, rather than through independently reconstructed structural models.

The three physical CSF domains remain unchanged during finite element mesh refinement.

The FEM3D driver generates the solid mesh and evaluates the CSF geometry and constitutive properties to construct the corresponding finite element approximation.

## Numerical results

Numerical solutions and displacement reports are stored in the [output/](output/) directory.

| File format | Content |
|---|---|
| `.cuf.npz` | CSF–CUF numerical solution checkpoint |
| `.cuf.manifest.json` | CSF–CUF checkpoint metadata |
| `solution.npz` | FEM3D numerical solution checkpoint |
| `displacement_eq*.txt` | Dimensional CSF–CUF displacement reports |
| `displacement.txt` | Dimensional FEM3D displacement reports |
| `table9_style_eq*.txt` | Normalized bending results following Carrera–Giunta (2010) |
| `table10_style_eq*.txt` | Normalized torsional results following Carrera–Giunta (2010) |

Normalized displacement results are retained for the original PC benchmark.

Dimensional displacement results are used for the variable-material PV and TV benchmarks, avoiding normalization based on a single reference Young's modulus.

The numerical checkpoints allow displacement post-processing to be reproduced without repeating the structural analysis.

## Reproducibility

Detailed reproducibility instructions are provided in two separate, mutually referenced documents.

### CSF–CUF

**[CSF–CUF reproducibility](docs/CSF_CUF_reproducibility.md)**

This document describes:

- Progressive evolution of the physical CSF models.
- Material and geometrical variation.
- Transverse and longitudinal kinematic approximations.
- Transition from Navier to Lagrange interpolation.
- Benchmark execution commands.
- Longitudinal convergence studies.
- Displacement comparisons with FEM3D.
- Recorded computational performance.

### FEM3D

**[FEM3D reproducibility](docs/FEM3D_reproducibility.md)**

This document describes:

- Construction of the H8 solid finite element mesh from the shared CSF model.
- Material assignment, loads and boundary conditions.
- FEM3D execution and post-processing commands.
- Longitudinal mesh convergence studies.
- Selection of reference solutions.
- Numerical displacement results.
- Recorded computational performance.

The two documents are cross-referenced to maintain a consistent description of the shared physical problems and their numerical solutions.

## Reference

Carrera, E., and Giunta, G. (2010). *Refined Beam Theories Based on a Unified Formulation*. International Journal of Applied Mechanics, 2(1), 117–143.

https://doi.org/10.1142/S1758825110000500
