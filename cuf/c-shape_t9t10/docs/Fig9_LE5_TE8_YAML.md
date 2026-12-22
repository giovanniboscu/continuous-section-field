# Figure 9 - Small central LE region with TE8

[Shared YAML guide](Fig9_YAML.md) · [Implementation](Implementation.md) · [Figure 9 reproduction](Fig9.md)

**Case input:** [Fig9_LE5_TE8.yaml](../Fig9/cases/Fig9_LE5_TE8.yaml).

## 1. Numerical purpose

This is the small-central-region model of the paper, denoted LE × 5 – TE8 × 15. It concentrates LE9 kinematics tightly around the applied force and uses a complete eighth-degree Taylor polynomial field over most of the beam. The point force and observation location remain unchanged. The model tests the trade-off between a shorter detailed zone and a higher Taylor order elsewhere.

## 2. Physical inputs (unchanged)

The case uses the [shared CSF model](../models/C12_reconstructed.yaml) and [shared mechanical problem](../problem/C12_edge.yaml). The model defines a 1 m prismatic beam with a 100 × 100 mm C-section, 5 mm wall thickness, E = 71.7 GPa, and Poisson’s ratio 0.30. The point force is −1000 N in z at (0.5, 0.100, 0.050) m; both end sections are fully clamped. The edge response is evaluated on the underside of the loaded flange. See the [shared guide](Fig9_YAML.md#2-model-geometry-and-material) for the model and [problem definition](Fig9_YAML.md#3-problem-external-load-and-end-conditions).

## 3. Reading the case YAML

The following extracts identify this specific calculation. The labels are the complete ordered list of 67 entries from the case; they are displayed over multiple lines solely for readability. The unchanged longitudinal, sectional quadrature, solver and sampling blocks are described with their actual values in [the common guide](Fig9_YAML.md#4-case-approximation-and-numerical-controls). The linked case file remains the executable input.

~~~yaml
case:
  name: Fig9_LE5_TE8
problem:
  yaml: ../../problem/C12_edge.yaml
  load_adapter: csf.cuf.adapters.problem.loads.double_clamped_point_load
  constraint_adapter: csf.cuf.adapters.problem.constraints.full_clamp_node_dependent
cuf:
  basis: nodal_te_le9
  order: 8
  basis_options:
    node_bases: [
      TE, TE, TE, TE, TE, TE, TE, TE, TE, TE,
      TE, TE, TE, TE, TE, TE, TE, TE, TE, TE,
      TE, TE, TE, TE, TE, LE9, LE9, LE9, LE9, LE9,
      LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9, LE9,
      LE9, LE9, TE, TE, TE, TE, TE, TE, TE, TE,
      TE, TE, TE, TE, TE, TE, TE, TE, TE, TE,
      TE, TE, TE, TE, TE, TE, TE
    ]
output:
  adapter: ../../output_adapter.py
  directory: ../output/Fig9_LE5_TE8
~~~

The integer `cuf.order: 8` means total Taylor degree 8 only where the nodal label is TE. LE9 nodes retain the fixed quadratic nine-point patch interpolation. Each TE node has 45 scalar section functions, whereas an LE9 node has 75.

## 4. Nodal assignment and element classification

All four cases use the same 22 cubic B4 elements and 67 global longitudinal nodes. Number the nodes from 0 to 66 and the elements from 1 to 22. Element e has node indices 3(e−1), 3(e−1)+1, 3(e−1)+2 and 3e. These indices are longitudinal mesh nodes, not CSF cross-section polygon IDs.

| Global node indices (inclusive) | Section basis | Number of nodes | First and last x [m] |
|---|---|---:|---|
| 0–24 | TE | 25 | 0–0.425 |
| 25–41 | LE9 | 17 | 0.433333333–0.566666667 |
| 42–66 | TE | 25 | 0.575–1 |

| Element numbers (inclusive) | Classification | x interval [m] |
|---|---|---|
| 1–8 | TE | 0–0.425 |
| 9 | Transition | 0.425–0.45 |
| 10–13 | LE9 | 0.45–0.55 |
| 14 | Transition | 0.55–0.575 |
| 15–22 | TE | 0.575–1 |

The two transition elements have the following actual local assignments (from smaller to larger x):

| Element | Global nodes | Four nodal bases | Local displacement dimension |
|---:|---|---|---:|
| 9 | 24–27 | TE, LE9, LE9, LE9 | 810 |
| 14 | 39–42 | LE9, LE9, LE9, TE | 810 |

There are 16 pure TE elements, 4 pure LE9 elements and 2 mixed elements. The family name uses the nominal region notation of the publication. Its superscripts should not be read as literal counts of elements whose four nodes all use the same basis. The explicit nodal assignments above, including the two transition elements, define the reproduced configuration. Cubic shape functions blend nodal fields within an element; the shared node carries the same unknowns on either side. See [Implementation, Section 4](Implementation.md#4-how-the-transition-works).

## 5. Degrees of freedom and end constraints

Each scalar transverse function contributes three displacement coefficients at an active longitudinal node. The section catalogue size and the active nodal dimension therefore have different meanings.

| Basis | Scalar functions per node | Displacement coefficients per node | Number of nodes | Contribution to global DOFs |
|---|---:|---:|---:|---:|
| TE8 | 45 | 135 | 50 | 6,750 |
| LE9 | 75 | 225 | 17 | 3,825 |
| Total | - | - | 67 | **10,575** |

The full catalogue contains 120 scalar functions (75 LE9 + 45 TE8). This is the `M` reported by the model/basis log; it is not the number of functions active at every node. The pure TE element dimension is 540 and the pure LE9 element dimension is 900. The two mixed elements have dimensions shown above. The variable block dimensions are accounted for in global assembly.

Both end nodes are TE8 nodes. Enforcing the full clamp contributes 2 × 135 = 270 multiplier rows, giving an expected augmented system of dimension 10,845 × 10,845.

The DOF count used for the article comparison is the original displacement dimension, excluding these constraint multipliers. The load station x = 0.5 m is global node 33, which is an LE9 node in every case. The load adapter evaluates the transverse basis at A; the constraint adapter uses the active end-node dimensions. Neither requires a case-specific stiffness formulation.

## 6. Run and inspect the solution

Use the environment described in [Fig9.md](Fig9.md). From the repository root:

~~~bash
cd cuf/c-shape_t9t10
csf-cuf Fig9/cases/Fig9_LE5_TE8.yaml
~~~

The output directory is `Fig9/output/Fig9_LE5_TE8/`. It contains the calculated solution checkpoint `Fig9_LE5_TE8.cuf.npz` and the edge `profile.csv`. The solver output should report 10575 displacement DOFs. Inspect the midpoint (index 33); with the CSV header, it is physical line 35.

~~~bash
sed -n '1p;35p' Fig9/output/Fig9_LE5_TE8/profile.csv
~~~

The benchmark response records the vertical displacement at B and the left-hand axial stress at B. The table gives the previously documented CSF–CUF values and the printed Table 1 values from the article (the latter stress column is in units of 100 MPa). These are comparison values, not numerical inputs.

| Quantity | CSF–CUF | Published Table 1 |
|---|---:|---:|
| Vertical displacement [mm] | -2.938077 | -2.938 |
| Axial stress [100 MPa] | 2.19933326 | 2.199 |
| Displacement DOFs | 10,575 | 10,575 |

Relative to the computed full LE solution, this model reduces the displacement DOFs by 29.85%, with a midpoint displacement-magnitude error of 11.66% and a signed axial-stress difference of +0.88%. These are differences from a numerical reference at B, not errors relative to an exact continuum solution.

The displayed values at B provide a quick numerical check, but Figure 9 also tests the full edge profiles. After all four cases have been solved, follow [the reproduction guide](Fig9.md) to regenerate Figure 9 using the native output files. The standard field post-processor requires the corresponding computed solution checkpoint to exist beforehand.
