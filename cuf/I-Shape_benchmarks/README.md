# DRAFT

# I-section beam benchmarks: CSF–CUF and FEM 3D

This directory brings together numerical studies of I-section beams under **bending and torsion**. An I-section has two flanges joined by a central web. The studies use **CSF (Continuous Section Field)** to describe geometry and material properties, and **CUF (Carrera Unified Formulation)** to approximate structural displacements. Independently computed three-dimensional finite-element solutions, using OpenSees eight-node brick elements (H8), provide numerical references.

The documentation is organised into three complementary guides:

| Guide | Purpose |
|---|---|
| [Convergence study](I-Shape_convergence_study/README.md) | Documents the numerical refinement studies used to assess the sensitivity of selected quantities to the longitudinal CSF–CUF discretization and the FEM 3D mesh, for the prismatic and tapered configurations. |
| [Prismatic I-section with constant material](I-Shape_prismatic_constant/README.md) | Describes the constant-section, homogeneous beam and the reproduction of its bending and torsion comparisons using a 15-domain L9 cross-sectional approximation and previously computed FEM 3D references. |
| [Tapered I-section with variable material](I-Shape_tapered_variable/README.md) | Describes a beam whose section height and web stiffness vary along its length. It covers the 9-, 15-, 30-, 60-, 90- and 120-domain cross-sectional models, case execution, and displacement-extrema comparisons with the corresponding FEM 3D references. |

