[Overview](../README.md) · [Implementation](Implementation.md#6-rectangular-nodal-blocks-and-global-assembly) · [Figure 9](Fig9.md) · [YAML configuration](Fig9_YAML.md)

# Transition elements and rectangular stiffness blocks

The three mixed Lagrange–Taylor models used to reproduce Figure 9
illustrate the same node-dependent CUF formulation with different
Taylor expansion orders and different lengths of the LE region.
The geometry, materials and physical problem are shared.

This document complements [Section 6 of the implementation guide](Implementation.md#6-rectangular-nodal-blocks-and-global-assembly)
by presenting the actual dimensions of the element stiffness blocks
for all three models.

## 1. How to read the diagrams

A longitudinal B4 element has four nodes and cubic Lagrange shape
functions. Each node $a$ carries its own transverse basis with
$M_a$ scalar functions and $n_a=3M_a$ displacement unknowns.

In the C-section model, LE9 supplies 75 distinct scalar basis functions,
accounting for shared sectional interpolation nodes. Each LE9 node has
225 displacement unknowns. A complete Taylor expansion of order $N$
contains

$$
M_{\mathrm{TE}}=\frac{(N+1)(N+2)}{2}.
$$

The interaction between a test node $a$ and a trial node $b$ gives
a stiffness block of size $n_a\times n_b$. The four test nodes and
four trial nodes therefore define 16 blocks.

In each diagram:

- Rows correspond to the test nodes; columns correspond to the trial nodes.
- Orange identifies TE–TE blocks.
- Yellow identifies TE–LE and LE–TE coupling blocks.
- Green identifies LE–LE blocks.
- The width and height of each rectangle are proportional to its number
  of columns and rows, respectively.

The diagrams describe matrix dimensions, **not the values of the
stiffness coefficients or their numerical sparsity**.

## 2. LE13–TE4: first transition element (element 5)

![LE13–TE4: element 5, rectangular stiffness blocks](images/transition_blocks.webp)

The local nodal sequence is TE4, LE9, LE9, LE9.
The fourth-order Taylor expansion has 15 scalar functions and
45 displacement unknowns per TE node.

The stiffness matrix has 720 rows and 720 columns because

$$
n_e=45+3\times225=720.
$$

The TE–TE block is 45 × 45, the mixed blocks are 45 × 225
or 225 × 45, and the LE–LE blocks are 225 × 225.

The second transition element is element 18, with the reverse
nodal ordering.

Configuration: [Fig9_LE13_TE4.yaml](../Fig9/cases/Fig9_LE13_TE4.yaml) ·
[Detailed case description](Fig9_LE13_TE4_YAML.md)

## 3. LE9–TE7: first transition element (element 7)

![LE9–TE7: element 7, rectangular stiffness blocks](images/transition_blocks_LE9_TE7.webp)

The local nodal sequence is TE7, LE9, LE9, LE9.
The seventh-order Taylor expansion has 36 scalar functions and
108 displacement unknowns per TE node.

The element stiffness matrix has 783 rows and 783 columns because

$$
n_e=108+3\times225=783.
$$

The TE–TE block is 108 × 108, the mixed blocks are 108 × 225
or 225 × 108, and the LE–LE blocks are 225 × 225.

The second transition element is element 16, with the reverse
nodal ordering.

Configuration: [Fig9_LE9_TE7.yaml](../Fig9/cases/Fig9_LE9_TE7.yaml) ·
[Detailed case description](Fig9_LE9_TE7_YAML.md)

## 4. LE5–TE8: first transition element (element 9)

![LE5–TE8: element 9, rectangular stiffness blocks](images/transition_blocks_LE5_TE8.webp)

The local nodal sequence is TE8, LE9, LE9, LE9.
The eighth-order Taylor expansion has 45 scalar functions and
135 displacement unknowns per TE node.

The element stiffness matrix has 810 rows and 810 columns because

$$
n_e=135+3\times225=810.
$$

The TE–TE block is 135 × 135, the mixed blocks are 135 × 225
or 225 × 135, and the LE–LE blocks are 225 × 225.

The second transition element is element 14, with the reverse
nodal ordering.

Configuration: [Fig9_LE5_TE8.yaml](../Fig9/cases/Fig9_LE5_TE8.yaml) ·
[Detailed case description](Fig9_LE5_TE8_YAML.md)

## 5. Comparison

The first transition element of each model contains one TE node
and three LE9 nodes. Consequently, all three matrices contain one
TE–TE block, six mixed blocks and nine LE–LE blocks. Only the
dimensions associated with Taylor kinematics change.

| Quantity | LE13–TE4 | LE9–TE7 | LE5–TE8 |
|---|---:|---:|---:|
| Transition elements (one-based numbering) | 5, 18 | 7, 16 | 9, 14 |
| Scalar functions per TE node | 15 | 36 | 45 |
| Displacement DOFs per TE node | 45 | 108 | 135 |
| Displacement DOFs per LE9 node | 225 | 225 | 225 |
| TE–TE block | 45 × 45 | 108 × 108 | 135 × 135 |
| TE–LE block | 45 × 225 | 108 × 225 | 135 × 225 |
| LE–TE block | 225 × 45 | 225 × 108 | 225 × 135 |
| LE–LE block | 225 × 225 | 225 × 225 | 225 × 225 |
| **Transition element matrix** | **720 × 720** | **783 × 783** | **810 × 810** |
| Potential matrix entries | 518,400 | 613,089 | 656,100 |
| Reduction relative to a uniform LE9 element | 36.00% | 24.31% | 19.00% |
| Pure TE element dimension | 180 × 180 | 432 × 432 | 540 × 540 |
| Pure LE9 element dimension | 900 × 900 | 900 × 900 | 900 × 900 |
| Global displacement DOFs before constraint augmentation | 10,395 | 10,629 | 10,575 |

The reference is a B4 element with four LE9 nodes: it has
900 unknowns and 810,000 potential matrix entries.
The reported reduction is a comparison of local matrix dimensions,
not a measured reduction in execution time or global sparse storage.

The second transition element of each model reverses the nodal ordering,
placing its TE–TE block at the lower right instead of the upper left.
The local matrix size and the dimensions of its constituent blocks are
unchanged; this does not imply identical numerical coefficients.

## 6. Implications for the implementation

The rectangular blocks correspond to the interactions between
different nodal kinematic descriptions, as discussed in Section 4.2
and Figure 6 of the original paper.

The dimensions follow from the nodal assignments in the YAML files.
There is no need to change the element stiffness formulation when
the Taylor order or the spatial extent of the LE region changes.

The node-dependent approximation selects the active transverse
functions; the block assembly algorithm constructs and accumulates
their stiffness contributions using the corresponding local and global
indices. These are distinct mechanisms: the former changes the
approximation space, whereas the latter organizes its numerical
assembly.

The mixed regions participate in one global variational problem,
without solving separate TE and LE models or padding the smaller
nodal spaces with artificial unknowns.

For the implementation details, see
[Rectangular nodal blocks and global assembly](Implementation.md#6-rectangular-nodal-blocks-and-global-assembly).
