# Figure 9 — Uniform LE reference

[Shared YAML guide](Fig9_YAML.md) · [Implementation](Implementation.md) · [Figure 9 reproduction](Fig9.md)

**Case input:** [Fig9_LE.yaml](../Fig9/cases/Fig9_LE.yaml).

## 1. Numerical purpose

This is the uniform Lagrange-type beam model used as the internal reference for the mixed kinematic models in Figures 9 and 10. All 67 longitudinal nodes use the same refined cross-sectional interpolation. It is not the independent ABAQUS solid model, nor an exact three-dimensional solution.

## 2. Physical inputs (unchanged)

The case uses the [shared CSF model](../models/C12_reconstructed.yaml) and [shared mechanical problem](../problem/C12_edge.yaml). The model defines a 1 m prismatic beam with a 100 × 100 mm C-section, 5 mm wall thickness, E = 71.7 GPa, and Poisson’s ratio 0.30. The point force is −1000 N in z at (0.5, 0.100, 0.050) m; both end sections are fully clamped. The edge response is evaluated on the underside of the loaded flange. See the [shared guide](Fig9_YAML.md#2-model-geometry-and-material) for the model and [problem definition](Fig9_YAML.md#3-problem-external-load-and-end-conditions).

## 3. Reading the case YAML

The following extracts identify this specific calculation. The labels are the complete ordered list of 67 entries from the case; they are displayed over multiple lines solely for readability. The unchanged longitudinal, sectional quadrature, solver and sampling blocks are described with their actual values in [the common guide](Fig9_YAML.md#4-case-approximation-and-numerical-controls). The linked case file remains the executable input.

~~~yaml
case:
  name: Fig9_LE
problem:
  yaml: ../../problem/C12_edge.yaml
  load_adapter: csf.cuf.adapters.problem.loads.double_clamped_point_load
  constraint_adapter: csf.cuf.adapters.problem.constraints.full_clamp_node_dependent
cuf:
  basis: nodal_te_le9
  order: 4
  basis_options:
    node_bases: [
      LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9,
      LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9,
      LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9,
      LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9,
      LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9,
      LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9,
      LE9, LE9, LE9, LE9, LE9, LE9, LE9
    ]
output:
  adapter: ../../output_adapter.py
  directory: ../output/Fig9_LE
~~~

The integer `cuf.order: 4` is part of the common plugin configuration; there are no TE labels, so no Taylor functions are activated. The transverse approximation is quadratic LE9, not quartic Lagrange. The longitudinal order is separately specified as 3.

## 4. Nodal assignment and element classification

All four cases use the same 22 cubic B4 elements and 67 global longitudinal nodes. Number the nodes from 0 to 66 and the elements from 1 to 22. Element e has node indices 3(e−1), 3(e−1)+1, 3(e−1)+2 and 3e. These indices are longitudinal mesh nodes, not CSF cross-section polygon IDs.

| Global node indices (inclusive) | Section basis | Number of nodes | First and last x [m] |
|---|---|---:|---|
| 0–66 | LE9 | 67 | 0–1 |

| Element numbers (inclusive) | Classification | x interval [m] |
|---|---|---|
| 1–22 | LE9 | 0–1 |

Every element has four LE9 nodal fields, so no mixed transition elements occur. Each local element has 4 × 225 = 900 displacement coefficients before shared global nodes are assembled.

## 5. Degrees of freedom and end constraints

Each scalar transverse function contributes three displacement coefficients at an active longitudinal node. The section catalogue size and the active nodal dimension therefore have different meanings.

All nodes use 75 scalar LE9 functions, or 225 displacement coefficients per node. The solver catalogue is M = 75. The total is 67 × 225 = **15,075 DOFs**. Both ends are LE9 nodes, so the two full clamps contribute 2 × 225 = 450 multiplier rows, giving an expected augmented system of dimension 15,525 × 15,525.

The DOF count used for the article comparison is the original displacement dimension, excluding these constraint multipliers. The load station x = 0.5 m is global node 33, which is an LE9 node in every case. The load adapter evaluates the transverse basis at A; the constraint adapter uses the active end-node dimensions. Neither requires a case-specific stiffness formulation.

## 6. Run and inspect the solution

Use the environment described in [Fig9.md](Fig9.md). From the repository root:

~~~bash
cd cuf/c-shape_t9t10
csf-cuf Fig9/cases/Fig9_LE.yaml
~~~

The output directory is `Fig9/output/Fig9_LE/`. It contains the calculated solution checkpoint `Fig9_LE.cuf.npz` and the edge `profile.csv`. The solver output should report 15075 displacement DOFs. Inspect the midpoint (index 33); with the CSV header, it is physical line 35.

~~~bash
sed -n '1p;35p' Fig9/output/Fig9_LE/profile.csv
~~~

The benchmark response records the vertical displacement at B and the left-hand axial stress at B. The table gives the previously documented CSF–CUF values and the printed Table 1 values from the article (the latter stress column is in units of 100 MPa). These are comparison values, not numerical inputs.

| Quantity | CSF–CUF | Published Table 1 |
|---|---:|---:|
| Vertical displacement [mm] | -3.325693 | -3.326 |
| Axial stress [100 MPa] | 2.18018389 | 2.180 |
| Displacement DOFs | 15,075 | 15,075 |

This computed LE solution supplies the zero-error reference for the Figure 10 convergence plot. It should not be confused with the separately published ABAQUS reference.

The displayed values at B provide a quick numerical check, but Figure 9 also tests the full edge profiles. After all four cases have been solved, follow [the reproduction guide](Fig9.md) to regenerate Figure 9 using the native output files. The standard field post-processor requires the corresponding computed solution checkpoint to exist beforehand.
