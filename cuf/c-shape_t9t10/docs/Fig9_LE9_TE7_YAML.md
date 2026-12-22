# Figure 9 - Intermediate central LE region with TE7

[Shared YAML guide](Fig9_YAML.md) · [Implementation](Implementation.md) · [Figure 9 reproduction](Fig9.md)

**Case input:** [Fig9_LE9_TE7.yaml](../Fig9/cases/Fig9_LE9_TE7.yaml).

## 1. Numerical purpose

This is the intermediate-central-region model of the paper, denoted LE × 9 – TE7 × 11. Compared with LE13–TE4, the number of longitudinal nodes carrying LE9 is reduced, while the Taylor order outside that zone is increased to seven. This is a different distribution of kinematic refinement on the same longitudinal mesh, not a geometry refinement.

## 2. Physical inputs (unchanged)

The case uses the [shared CSF model](../models/C12_reconstructed.yaml) and [shared mechanical problem](../problem/C12_edge.yaml). The model defines a 1 m prismatic beam with a 100 × 100 mm C-section, 5 mm wall thickness, E = 71.7 GPa, and Poisson’s ratio 0.30. The point force is −1000 N in z at (0.5, 0.100, 0.050) m; both end sections are fully clamped. The edge response is evaluated on the underside of the loaded flange. See the [shared guide](Fig9_YAML.md#2-model-geometry-and-material) for the model and [problem definition](Fig9_YAML.md#3-problem-external-load-and-end-conditions).

## 3. Reading the case YAML

The following extracts identify this specific calculation. The labels are the complete ordered list of 67 entries from the case; they are displayed over multiple lines solely for readability. The unchanged longitudinal, sectional quadrature, solver and sampling blocks are described with their actual values in [the common guide](Fig9_YAML.md#4-case-approximation-and-numerical-controls). The linked case file remains the executable input.

~~~yaml
case:
  name: Fig9_LE9_TE7
problem:
  yaml: ../../problem/C12_edge.yaml
  load_adapter: csf.cuf.adapters.problem.loads.double_clamped_point_load
  constraint_adapter: csf.cuf.adapters.problem.constraints.full_clamp_node_dependent
cuf:
  basis: nodal_te_le9
  order: 7
  basis_options:
    node_bases: [
      TE, TE, TE, TE, TE, TE, TE, TE, TE, TE,
      TE, TE, TE, TE, TE, TE, TE, TE, TE, LE9,
      LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9,
      LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9,
      LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, TE, TE,
      TE, TE, TE, TE, TE, TE, TE, TE, TE, TE,
      TE, TE, TE, TE, TE, TE, TE
    ]
output:
  adapter: ../../output_adapter.py
  directory: ../output/Fig9_LE9_TE7
~~~

The integer `cuf.order: 7` means total Taylor degree 7 only where the nodal label is TE. LE9 nodes retain the fixed quadratic nine-point patch interpolation. Each TE node has 36 scalar section functions, whereas an LE9 node has 75.

## 4. Nodal assignment and element classification

All four cases use the same 22 cubic B4 elements and 67 global longitudinal nodes. Number the nodes from 0 to 66 and the elements from 1 to 22. Element e has node indices 3(e−1), 3(e−1)+1, 3(e−1)+2 and 3e. These indices are longitudinal mesh nodes, not CSF cross-section polygon IDs.

| Global node indices (inclusive) | Section basis | Number of nodes | First and last x [m] |
|---|---|---:|---|
| 0–18 | TE | 19 | 0–0.333333333 |
| 19–47 | LE9 | 29 | 0.355555556–0.644444444 |
| 48–66 | TE | 19 | 0.666666667–1 |

| Element numbers (inclusive) | Classification | x interval [m] |
|---|---|---|
| 1–6 | TE | 0–0.333333333 |
| 7 | Transition | 0.333333333–0.4 |
| 8–15 | LE9 | 0.4–0.6 |
| 16 | Transition | 0.6–0.666666667 |
| 17–22 | TE | 0.666666667–1 |

The two transition elements have the following actual local assignments (from smaller to larger x):

| Element | Global nodes | Four nodal bases | Local displacement dimension |
|---:|---|---|---:|
| 7 | 18–21 | TE, LE9, LE9, LE9 | 783 |
| 16 | 45–48 | LE9, LE9, LE9, TE | 783 |

There are 12 pure TE elements, 8 pure LE9 elements and 2 mixed elements. The family name uses the nominal region notation of the publication. Its superscripts should not be read as literal counts of elements whose four nodes all use the same basis. The explicit nodal assignments above, including the two transition elements, define the reproduced configuration. Cubic shape functions blend nodal fields within an element; the shared node carries the same unknowns on either side. See [Implementation, Section 4](Implementation.md#4-how-the-transition-works).

## 5. Degrees of freedom and end constraints

Each scalar transverse function contributes three displacement coefficients at an active longitudinal node. The section catalogue size and the active nodal dimension therefore have different meanings.

| Basis | Scalar functions per node | Displacement coefficients per node | Number of nodes | Contribution to global DOFs |
|---|---:|---:|---:|---:|
| TE7 | 36 | 108 | 38 | 4,104 |
| LE9 | 75 | 225 | 29 | 6,525 |
| Total | - | - | 67 | **10,629** |

The full catalogue contains 111 scalar functions (75 LE9 + 36 TE7). This is the `M` reported by the model/basis log; it is not the number of functions active at every node. The pure TE element dimension is 432 and the pure LE9 element dimension is 900. The two mixed elements have dimensions shown above. The variable block dimensions are accounted for in global assembly.

Both end nodes are TE7 nodes. Enforcing the full clamp contributes 2 × 108 = 216 multiplier rows, giving an expected augmented system of dimension 10,845 × 10,845.

The DOF count used for the article comparison is the original displacement dimension, excluding these constraint multipliers. The load station x = 0.5 m is global node 33, which is an LE9 node in every case. The load adapter evaluates the transverse basis at A; the constraint adapter uses the active end-node dimensions. Neither requires a case-specific stiffness formulation.

## 6. Run and inspect the solution

Use the environment described in [Fig9.md](Fig9.md). From the repository root:

~~~bash
cd cuf/c-shape_t9t10
csf-cuf Fig9/cases/Fig9_LE9_TE7.yaml
~~~

The output directory is `Fig9/output/Fig9_LE9_TE7/`. It contains the calculated solution checkpoint `Fig9_LE9_TE7.cuf.npz` and the edge `profile.csv`. The solver output should report 10629 displacement DOFs. Inspect the midpoint (index 33); with the CSV header, it is physical line 35.

~~~bash
sed -n '1p;35p' Fig9/output/Fig9_LE9_TE7/profile.csv
~~~

The benchmark response records the vertical displacement at B and the left-hand axial stress at B. The table gives the previously documented CSF–CUF values and the printed Table 1 values from the article (the latter stress column is in units of 100 MPa). These are comparison values, not numerical inputs.

| Quantity | CSF–CUF | Published Table 1 |
|---|---:|---:|
| Vertical displacement [mm] | -3.205673 | -3.206 |
| Axial stress [100 MPa] | 2.19000845 | 2.190 |
| Displacement DOFs | 10,629 | 10,629 |

Relative to the computed full LE solution, this model reduces the displacement DOFs by 29.49%, with a midpoint displacement-magnitude error of 3.61% and a signed axial-stress difference of +0.45%. These are differences from a numerical reference at B, not errors relative to an exact continuum solution.

The displayed values at B provide a quick numerical check, but Figure 9 also tests the full edge profiles. After all four cases have been solved, follow [the reproduction guide](Fig9.md) to regenerate Figure 9 using the native output files. The standard field post-processor requires the corresponding computed solution checkpoint to exist beforehand.
