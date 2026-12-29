# Node-dependent kinematics in CSF–CUF

[Back to the benchmark](../README.md) · [Figure 9](Fig9.md) · [Figure 10](Fig10.md)

## 1. Scope and theoretical reference

This document explains how the node-dependent beam formulation of Carrera, Zappino and Li is implemented in CSF–CUF for the C-section benchmark. It follows the displacement approximation, the fundamental nucleus, the assembly of elements with different nodal dimensions, the load projection, the boundary conditions and the recovery of the physical fields.

**Reference.** E. Carrera, E. Zappino and G. Li (2018), [Finite element models with node-dependent kinematics for the analysis of composite beam structures](https://doi.org/10.1016/j.compositesb.2017.08.008), *Composites Part B: Engineering*, 132, 35–48. The equation and section numbers below refer to the [accepted manuscript](https://iris.polito.it/handle/11583/2692893).

The theoretical correspondence is established against Sections 2–4 and the Appendix of that manuscript. The numerical configuration is that of Section 5.1. The source paths refer to the CSF–CUF implementation under `src/csf/cuf/`.

CSF supplies the physical section and material field. CUF supplies the displacement approximation. Their separation permits the same geometry and problem definition to be used for the uniform TE, uniform LE and mixed TE/LE models. The implementation uses the same variational construction for all three families.

## 2. Geometry and coordinate convention

In the paper the longitudinal coordinate is $y_p$, and the section coordinates are $(x_p,z_p)$. Here the subscript $p$ identifies the paper's coordinates. CSF–CUF uses $(x,y,z)$, with $x$ along the beam and $y,z$ in the cross-section.

Figure 7 also reveals a translation of the transverse origin. Its vertical axis passes through the **inner face of the web**, a distance $t=5$ mm from the outer face. The CSF section is defined with $y=0$ at the outer face. Consequently, with both origins at the same longitudinal end and the same midheight,

$$
x=y_p,\qquad y=x_p+t,\qquad z=z_p.
$$

![Comparison of the transverse origins, reconstructed from Figure 7 and C12_reconstructed.yaml](images/coordinate_origins.png)

*Coordinate schematic derived from Figure 7 and the CSF polygon model.
Both cross-sections have identical physical dimensions, with an overall
width of 100 mm and a wall thickness of 5 mm. The difference between
95 mm and 100 mm arises solely from the choice of transverse coordinate
origin: the inner face of the web in the paper and the outer face in
CSF-CUF. Points A and B therefore occupy exactly the same physical
positions in both representations.*

For a general description of the coordinate conventions adopted
by CSF-CUF, see [Coordinate systems](../../docs/coordinate_systems.md).


---


| Quantity | Paper, §5.1 and Fig. 7 | CSF–CUF (m) |
|---|---|---|
| A, force application | $(a-t,b/2,h/2)$ in $(x_p,y_p,z_p)$ | $(0.5,0.100,0.050)$ |
| B, observation | $(a-t,b/2,h/2-t)$ | $(0.5,0.100,0.045)$ |
| Width measured from outer face | $a=0.1$ m | 0.100 |
| Thickness | $t=0.005$ m | 0.005 |

Thus the paper's coordinate $a-t=0.095$ m and the CSF coordinate $y=0.100$ m describe the same edge under the origin indicated by Figure 7. The prose introducing Figure 9 uses a different edge notation. The diagram of A and B and the point definition in Table 1 support the transformation above.

This translation is also compatible with TE kinematics. A complete polynomial basis of total degree $n$ remains the same approximation space after a constant translation, since every monomial $(y-t)^r z^s$, with $r+s\leq n$, expands into monomials of total degree at most $n$. Its coefficients and numerical conditioning can change. Physical displacements and stresses are expressed in the translated and relabelled coordinate system.

### CSF supplies the section

The shared model `models/C12_reconstructed.yaml` describes twelve quadrilateral patches. The longitudinal domain is 0–1 m, the dimensions stay constant, and the constitutive law is isotropic with $E=71.7$ GPa and $\nu=0.30$.

`CSFCUFModelBridge.from_yaml()` in `csf_bridge.py` reads the CSF model and exposes its section and constitutive providers. At an integration station the underlying field returns the polygonal section and material state. `SectionalGeometryProvider` in `core/sectional_geometry.py` supplies the domains, quadrature arrays and constitutive values to the sectional coefficient provider. The section data remain independent of the selected kinematic order.

## 3. From Equation (13) to the nodal basis

Equations (7)–(9) of the paper introduce the transverse expansion and longitudinal FE interpolation. Equation (13) makes the transverse basis depend on the FE node. In CSF–CUF coordinates, with explicit summation limits, the displacement over element $e$ is

$$
\mathbf u^e(x,y,z)=
\sum_{a=1}^{4} N_a^e(x)
\sum_{\tau=1}^{M_a}F^{(a)}_\tau(y,z)\,\mathbf q_{a\tau},
\qquad
\mathbf q_{a\tau}\in\mathbb R^3 .
$$

Here $a$ identifies a local longitudinal node, $M_a$ is the number of transverse functions at that node, and $\mathbf q_{a\tau}$ contains the three displacement coefficients. The virtual field has the identical approximation structure. This is the discrete trial and test space used in the paper.

### Taylor and Lagrange functions

The registered basis `nodal_te_le9` is implemented in `expansions/nodal_te_le9.py`. Its builder chooses existing expansions according to the ordered `node_bases` list.

| Label | Actual implementation | Section functions |
|---|---|---|
| TE | `MaclaurinCUFBasis(order)` in `core/basis.py` | Physical monomials $y^r z^s$, $r+s\leq n$ |
| LE9 | Registered `lagrangeL9` plugin in `expansions/lagrangeL9_v4.py` | Quadratic interpolation in each section patch |

TE corresponds to the complete expansion of Section 3.1, including the constant and all lower-order terms. Its scalar dimension is

$$
M_{\mathrm{TE}}=\frac{(n+1)(n+2)}{2}.
$$

LE9 corresponds to the Lagrange-type approximation of Section 3.2 and the subdivision in Figure 7. In each patch, with natural coordinates $\alpha,\beta\in[-1,1]$, the nine functions are tensor products of the three one-dimensional quadratic Lagrange polynomials

$$
\ell_{-1}(r)=\frac{r(r-1)}{2},\quad
\ell_0(r)=1-r^2,\quad
\ell_{+1}(r)=\frac{r(r+1)}{2}.
$$

The mapping to physical section coordinates is supplied by the L9 geometry representation. Shared interpolation points are assembled across the twelve patches. There are 75 distinct scalar section functions, rather than 108 independent local patch points. The resulting section field is continuous across matching patch edges.

### One catalogue, a different active subset at each node

`NodalBasis` constructs a catalogue of the functions belonging to the families present in the case. Its `node_basis_indices` stores the one-based catalogue indices active at each global longitudinal node. The methods `value()` and `derivative()` delegate evaluation of a catalogue entry to the corresponding existing TE or L9 basis.

Equivalently, if $F_\alpha$ denotes a catalogue function and $S_a(\tau)$ maps a local term to its catalogue index,

$$
F^{(a)}_\tau=F_{S_a(\tau)}.
$$

For TE4/LE9 the catalogue contains 15 Taylor functions and 75 Lagrange functions, hence `M=90` in the solver's model/basis log. A TE4 node still has only 45 displacement unknowns, while an LE9 node has 225. The full catalogue is used for sectional integration and does not create inactive unknowns in the algebraic system.

The core discovers the registered name through `core/basis_plugins.py`. In the case YAML the selector is simply `cuf.basis: nodal_te_le9`. The plugin is reused by every configuration in this benchmark.

**Scope of the plugin.** The mixed basis is implemented for static nodal TE/LE9 assignments. When LE9 is requested it explicitly requires prismatic geometry and rejects a basis with an explicit longitudinal derivative. The more general CSF–CUF nucleus supports longitudinally varying section functions, including product-rule terms, but that capability is outside this mixed-basis benchmark.

## 4. How the transition works

The longitudinal discretization uses `LagrangeLongitudinalBasis` in `longitudinal_expansions/lagrange.py` and the mesh in `solver/longitudinal.py`. With cubic elements the local reference coordinates are $(-1,-1/3,1/3,1)$. There are 22 elements and 67 global nodes, with shared endpoint indices.
The longitudinal mesh is reconstructed using three symmetric regions
of 0.4 m, 0.2 m and 0.4 m, discretized into 7, 8 and 7 B4 elements,
respectively. This interpretation is consistent with the total beam
length of 1 m and the longitudinal coordinate range shown in Figure 9
of the reference publication.


The cardinal property is

$$
N_a(x_b)=\delta_{ab}.
$$

At a node the reconstructed section displacement is exactly its own expansion field. Inside an element the longitudinal polynomials combine the four section fields. A transition element can therefore contain both TE and LE9 node contributions simultaneously. This is the mechanism shown in Figures 3–5 of the manuscript.

Adjacent elements share the same unknowns and the same active transverse basis at their common node. Their displacement traces therefore agree over the whole cross-section. The longitudinal interpolation is $C^0$ across elements. Neither the axial derivatives nor the stresses are required to be continuous pointwise at longitudinal element boundaries.

The following table gives the actual classification of the reconstructed YAML assignments. Elements are numbered starting at one. The case-family names retain the paper’s nominal element-group notation.

| Case family | TE / LE9 nodes | Pure TE / mixed / pure LE elements | Transition element numbers | Transition intervals (m) |
|---|---:|---:|---:|---|
| LE | 0 / 67 | 0 / 0 / 22 | - | - |
| LE13_TE | 26 / 41 | 8 / 2 / 12 | 5, 18 | 0.200–0.266667; 0.733333–0.800 |
| LE9_TE | 38 / 29 | 12 / 2 / 8 | 7, 16 | 0.333333–0.400; 0.600–0.666667 |
| LE5_TE | 50 / 17 | 16 / 2 / 4 | 9, 14 | 0.425–0.450; 0.550–0.575 |

The counts of pure elements are derived directly from the four labels at each element’s nodes. They differ by one in the LE and TE categories from the nominal groups of 13/7, 9/11 and 5/15, if those groups are interpreted as pure elements. The reconstructed nodal counts yield the published DOF totals, apart from the isolated Table 1 count discussed in Section 9 below. The exact YAML assignment is the definition of the reproducible model.

For example, element 5 of LE13_TE4 has global nodes 12–15 in zero-based numbering. Their labels are TE, LE9, LE9, LE9. Its opposite transition contains the mirrored ordering. The polynomial weights combine independent nodal fields, with all cross-family interaction terms retained.

No extra continuity constraint is added between these TE and LE9 nodes. The transition is contained within a single B4 element. The Lagrange multipliers used later to enforce the end clamps have a separate role.

## 5. From Equations (14)–(16) to the stiffness blocks

The paper derives the element equations from the principle of virtual displacements. The implementation uses the same three-dimensional small-strain kinematics (paper Equations (4)–(5)) and linear constitutive law (Equation (6)).

Using CSF–CUF's Voigt order ($(xx,yy,zz,yz,xz,xy)$), with engineering shear strains, define

$$
\begin{aligned}
\boldsymbol\varepsilon &= D\mathbf u,\\
\boldsymbol\sigma &= C\boldsymbol\varepsilon,\\
\delta W_{\rm int} &= \int_0^L\int_{\Omega(x)}
\delta\boldsymbol\varepsilon^T C(x,y,z)\boldsymbol\varepsilon\,dA\,dx .
\end{aligned}
$$

The component and shear ordering of the paper is different. With the coordinate relabelling and engineering shear convention applied consistently, the physical virtual work is unchanged.

### Generalized sectional coefficients

For a fixed longitudinal station $x$, define the sectional coefficients used by the CSF–CUF nucleus as

$$
J_{\alpha,d;\beta,f}^{mn}(x)=
\sum_k\int_{\Omega_k(x)}
(D_d F_\alpha)\,C_{mn}(x,y,z)\,(D_f F_\beta)\,dA ,
$$

where $D_0$ is the identity and $D_y,D_z$ differentiate the section functions. Each CSF polygon contributes with its own constitutive law and physical quadrature. This expression uses the full constitutive coefficient inside the sectional integration.

For this prismatic homogeneous case, the constitutive matrix and section are constant. Consequently the coefficient reduces to $C_{mn}$ times a transverse product integral of the type $E^{ij}_{\tau s}$ in Equation (21) of the paper's Appendix. Selecting catalogue indices $\alpha=S_a(\tau)$ and $\beta=S_b(s)$ gives the coefficients for a particular test/trial pair of nodal expansions.

`core/sectional.py`, method `SectionalCoefficientProvider.J_matrices()`, evaluates matrix families of these products. In `_compute_J_matrix_families()` the sampled section basis arrays are contracted as

$$
J=\sum_k B_{\rm test,k}^{T}\,\mathrm{diag}(w_q C_{mn,q})\,B_{\rm trial,k}.
$$

This matrix expression implements the same weighted integrals for every pair of functions. The integration rule is provided by `FixedGaussPolygonIntegrator` in `numerics/integration.py`. For the rectangular domains in this benchmark, the configured order 9 integrates polynomial products with up to degree 17 in each transverse coordinate in exact arithmetic. The highest Taylor order is 8. The required products of TE and quadratic LE functions fit within this degree limit.

### The fundamental nucleus

`FundamentalNucleusProvider` in `core/nucleus.py` describes each strain component as a list of contributions, using the displacement component, the derivative of the section function and the longitudinal derivative order. `K_block_structure()` generates the compatible test/trial terms involving $C_{mn}$. The construction includes the full three-dimensional elastic coupling.

At element level, one pair of transverse functions produces a 3 × 3 stiffness nucleus, as in Equation (16). To express it in the code's notation, define

$$
B_{a\tau}=D\big[N_a F_{S_a(\tau)} I_3\big],
\qquad
K_{a\tau,b s}^{e}=\int_{L_e}\int_{\Omega(x)}
B_{a\tau}^{T} C B_{b s}\,dA\,dx .
$$

The row index denotes the test function and the column index the trial function. Equations (21) and (22) of the Appendix enumerate products of transverse functions and of longitudinal shape functions. CSF–CUF represents these combinations as generalized sectional coefficients and their longitudinal factors. For a constant section the two integrations factorize.

For example, let $F=F_{S_a(\tau)}$ and $H=F_{S_b(s)}$. The axial–axial component for this isotropic material is

$$
K_{a\tau,b s}^{xx} =
(\lambda+2G)\left(\int_{\Omega} FH\,dA\right)
\left(\int_{L_e} N'_a N'_b\,dx\right)
+G\left(\int_{\Omega} (F_{,y}H_{,y}+F_{,z}H_{,z})\,dA\right)
\left(\int_{L_e}N_aN_b\,dx\right).
$$

Here $G=E/[2(1+\nu)]$ and $\lambda=E\nu/[(1+\nu)(1-2\nu)]$. The expression includes axial strain and both axial shear strains. It corresponds to the axial block of the paper's nucleus after relabelling the longitudinal direction. The code constructs this pattern from strain contributions, along with all remaining component couplings.

With a variable section or material the more general $J(x)$ remains inside the longitudinal integration. For this benchmark the longitudinal basis functions are cubic, the transverse basis functions are independent of $x$, and the configured longitudinal Gauss order is 5. The ordinary shape products have degree at most six. MITC correction is disabled, so the assembly uses the ordinary Galerkin products of $N$ and $N'$ throughout.











## 6. Rectangular nodal blocks and global assembly

Section 4.2 and Figure 6 of the original paper describe the
construction of rectangular stiffness blocks when different
longitudinal nodes possess different numbers of unknowns.

CSF-CUF implements this concept directly, without requiring
a uniform number of generalized displacement coefficients
at every node.

### 6.1 From nodal kinematics to element stiffness matrices

Consider a longitudinal B4 finite element, with four nodes
and cubic Lagrange shape functions.

In a conventional CUF element, the same transverse expansion
is assigned to every longitudinal node. Consequently, every
node has the same number of generalized displacement
coefficients.

In a node-dependent CUF element, this restriction is removed.
Each longitudinal node can possess its own transverse
expansion.

Let $M_a$ denote the number of scalar transverse functions
associated with longitudinal node $a$.

Since each transverse function contributes three displacement
components, the number of unknowns associated with that node is

$$
n_a = 3M_a.
$$

The interaction between two longitudinal nodes $a$ and $b$
therefore produces a stiffness block of dimensions

$$
K_{ab} \in \mathbb{R}^{3M_a \times 3M_b}.
$$

The complete B4 element stiffness matrix consists of sixteen
such blocks:

$$
K^{(e)} =
\begin{bmatrix}
K_{11} & K_{12} & K_{13} & K_{14} \\
K_{21} & K_{22} & K_{23} & K_{24} \\
K_{31} & K_{32} & K_{33} & K_{34} \\
K_{41} & K_{42} & K_{43} & K_{44}
\end{bmatrix}.
$$

The number of rows of each block is determined by the
kinematics of the test node, while the number of columns
is determined by the kinematics of the trial node.

When the two nodes have different transverse expansions,
the corresponding stiffness block is generally rectangular.

### 6.2 Reading the transition element diagram

The following figure illustrates element 5 of the
`Fig9_LE13_TE4` case.

This is the first longitudinal transition element between
the Taylor and Lagrange regions. It contains four nodes:
one TE4 node followed by three LE9 nodes.

![Block structure of the first TE4–LE9 transition element](images/transition_blocks.png)

The figure represents the dimensions and organization of
the element stiffness matrix, not the numerical values
of its coefficients.

The local nodal configuration is:

| Local node | Transverse expansion | Scalar functions | Displacement DOFs |
|---:|:---:|---:|---:|
| 1 | TE4 | 15 | 45 |
| 2 | LE9 | 75 | 225 |
| 3 | LE9 | 75 | 225 |
| 4 | LE9 | 75 | 225 |
| **Total** | | **240** | **720** |

For the fourth-order Taylor expansion, the number of
transverse functions is

$$
M_{\mathrm{TE4}} = \frac{(4+1)(4+2)}{2} = 15.
$$

The LE9 discretization of the C-shaped cross-section
provides 75 distinct scalar basis functions after
accounting for shared sectional interpolation nodes.

The element therefore possesses

$$
n_e = 45 + 225 + 225 + 225 = 720
$$

displacement unknowns, resulting in a stiffness matrix
of size 720 × 720.

The horizontal axis of the diagram identifies the trial
nodes, associated with the unknown displacement
coefficients.

The vertical axis identifies the test nodes, associated
with the virtual displacement coefficients in the
variational formulation.

Each coloured rectangle represents the interaction
between one test node and one trial node.

| Colour | Interaction | Block dimensions | Number of blocks |
|---|---|---:|---:|
| Orange | TE4–TE4 | 45 × 45 | 1 |
| Yellow | TE4–LE9 | 45 × 225 | 3 |
| Yellow | LE9–TE4 | 225 × 45 | 3 |
| Green | LE9–LE9 | 225 × 225 | 9 |
| **Total** | | | **16** |

The different sizes of the coloured regions are
proportional to their actual matrix dimensions.

The rectangular yellow blocks are particularly important:
they represent the coupling between two different
transverse kinematic descriptions within the same
longitudinal finite element.

The Taylor and Lagrange regions are therefore not solved
as independent structural models. They participate in
the same variational problem and are coupled through
the longitudinal shape functions.

The diagonal blocks describe the contribution associated
with each individual node, while the off-diagonal blocks
describe the interaction between different nodes.

Blocks having the same dimensions do not necessarily
contain identical numerical coefficients.

### 6.3 Comparison with uniform kinematics

The computational significance of the transition element
can be understood by comparing three possible B4 elements
using the same longitudinal interpolation.

| Element configuration | Element DOFs | Matrix dimensions | Potential matrix entries |
|---|---:|---:|---:|
| Four TE4 nodes | 180 | 180 × 180 | 32,400 |
| One TE4 and three LE9 nodes | 720 | 720 × 720 | 518,400 |
| Four LE9 nodes | 900 | 900 × 900 | 810,000 |

The transition element contains 36% fewer potential
matrix entries than a fully LE9 element.

This reduction follows directly from the nodal kinematic
assignment. It does not involve discarding stiffness
terms, approximating matrix coefficients, or introducing
a separate coupling formulation.

The matrix dimensions reflect exactly the number of
unknowns required by the selected transverse expansions.

The percentage refers to the potential entries of the
local matrix, not to the measured reduction in execution
time or global sparse matrix storage.

> **Extension to all three mixed kinematic models**
>
> The rectangular block structure described above is not
> restricted to the LE13–TE4 configuration.
>
> A detailed graphical comparison of the transition elements
> for LE13–TE4, LE9–TE7 and LE5–TE8, including their nodal
> assignments, individual block dimensions and complete
> element stiffness matrices, is provided in:
>
> [Transition elements and rectangular stiffness blocks](Transition_blocks.md)

### 6.4 Implementation in CSF-CUF

`GlobalDOFLayout` in `solver/assembly.py` assigns each
longitudinal node a consecutive range of $3M_a$
displacement coefficients.

Its `active_terms(node)` method maps the active transverse
functions of that node to the common basis catalogue.

In `solver/element.py`, the method

`CUFElementMatrixBuilder.nodal_blocks()`

constructs the element stiffness matrix directly through
its nodal blocks.

For each element, the following operations are performed:

1. Obtain the nucleus term families and displacement
   component blocks through `_term_template()`.

2. Determine the active transverse functions associated
   with each longitudinal node.

3. Construct the catalogue row and column selections
   for every pair of longitudinal nodes.

4. At each longitudinal Gauss station, evaluate the
   sectional product matrices through `J_matrices()`.

5. Select the sectional products required by the two nodes
   and multiply them by the appropriate longitudinal
   shape-function products and physical Gauss weight.

6. Accumulate the resulting contributions into the
   corresponding rectangular nodal stiffness block.

The inner numerical update takes the form

```python
result[a, b][c::3, d::3] += weights[a, b] * J[selection]
```

where:

- `a` and `b` identify the test and trial nodes;
- `c` and `d` identify the displacement components;
- `J` contains the sectional integrals;
- `selection` identifies the transverse functions active
  at the two nodes;
- `weights[a, b]` contains the relevant longitudinal
  contribution and physical integration weight.

The same computational mechanism handles TE–TE,
TE–LE, LE–TE and LE–LE interactions.

No dedicated stiffness formulation is required for
the transition element.

### 6.5 Global assembly

Once the element blocks have been computed,
`CSFCUFGlobalAssembler.assemble()` uses the global nodal
offsets to place each block in the global stiffness matrix.

Contributions from adjacent elements referring to the
same global node pair are accumulated.

The resulting sparse global stiffness matrix consequently
reflects the actual number of displacement unknowns
associated with each longitudinal node.

No artificial padding is required to make the Taylor
and Lagrange nodes have equal dimensions.

In the inspected implementation, indexed nodal bases
dispatch directly to block assembly.

### 6.6 Kinematic reduction and computational optimization

Two distinct mechanisms must be distinguished:

- **Kinematic reduction:** fewer transverse basis functions
  are assigned to nodes where a less refined description
  is sufficient, reducing the number of unknowns.

- **Block assembly optimization:** sectional integrals,
  longitudinal products and array operations are reused
  efficiently when constructing the stiffness matrix.

The first mechanism changes the approximation space.
The second changes how the corresponding algebraic
system is assembled, without changing its mathematical
formulation.

Every required contribution of the selected variational
formulation is retained.

The transition element diagram therefore illustrates both
the mathematical flexibility of node-dependent CUF
kinematics and the computational organization adopted
by CSF-CUF to implement it.




















## 7. Loading, end conditions and algebraic solution

The concentrated load is defined in `problem/C12_edge.yaml` and handled by `adapters/problem/double_clamped_point_load.py` through the configured load adapter.

For a physical force $\mathbf P$ at $(x_A,y_A,z_A)$, the discrete load contribution is

$$
\mathbf f_{a\tau}=N_a(x_A) F_{S_a(\tau)}(y_A,z_A)\,\mathbf P .
$$

This follows directly from the external virtual work in Equations (17)–(18), applied to a point force. The code evaluates the section basis at A, locates the longitudinal element containing the load, and projects onto the active terms at its nodes. Since A lies at a shared longitudinal mesh node, the load is applied through that node's active basis.

The adapter `full_clamp_node_dependent.py` in `adapters/problem/constraints/` imposes zero coefficients for every component of every active transverse function at the two end nodes. The resulting section displacements vanish at the clamps. The global constraint equations are written in the form $Aq=0$.

`LinearConstraintAugmenter` in `solver/linear_constraint.py` constructs the augmented system

```math
\begin{bmatrix}
K & A^T \\
A & 0
\end{bmatrix}
\begin{bmatrix}
q \\
\mu
\end{bmatrix}
=
\begin{bmatrix}
f \\
0
\end{bmatrix}.
```

The rows associated with $\mu$ impose the end conditions. The counts plotted in Figure 10 are the displacement unknowns prior to augmentation. The augmented algebraic solver can equilibrate this system before solving and map the result back to the original unknowns. Equilibration changes the scaling of the equations and unknowns, preserving the underlying equilibrium system.

The engine checks symmetry of the assembled stiffness matrix before adding constraints, without replacing the matrix by a symmetric average. The algebraic residual is checked after solving. These diagnostics assess numerical consistency of the assembled equations.

## 8. Recovering the physical solution

`solver/engine.py` orchestrates the providers, layout, assembly, loading, constraints and solution. The returned `CSFCUFSolution` exposes the field $\mathbf u(x,y,z)$, its six strain components and its six stress components.

`solver/recovery.py` uses the active catalogue terms at each node to reconstruct the amplitudes and their derivatives. For this problem the transverse functions are independent of $x$. Differentiating the longitudinal shapes in the same expansion gives the axial derivatives, and differentiating the transverse functions yields the sectional derivatives. The strain vector is then multiplied by the material's constitutive matrix at the requested CSF domain.

The solution checkpoint mechanism in `solver/compiled_field.py` can lift the nodal coefficients into a common catalogue representation and store inactive slots as zeros. These are storage/evaluation positions, outside the solved algebraic DOF count.

The shared `output_adapter.py` samples the resulting physical field along the edge defined in Section 2. The displacement reported as $w$ is $10^3u_z$ in mm. The reported axial stress is $\sigma_{xx}/10^6$ in MPa. The adapter retains the two one-sided longitudinal values at shared nodes. The plots and tabulated midpoint comparison use the left-hand value.

The recovered stresses show the local concentration beneath the load and oscillations at some transition elements. The paper describes similar oscillations in Section 5.1. The computed stress profiles are generated from the solution and the constitutive law. The digitized ABAQUS trace and Table 1 values are comparison inputs used during post-processing.

## 9. Correspondence with the numerical benchmark

The nodal dimensions yield

$$
N_{\mathrm{DOF}}=3\left(N_{\mathrm{LE9}}\cdot75+
N_{\mathrm{TE}}\cdot\frac{(n+1)(n+2)}{2}\right).
$$

| Figure 9 case | CSF–CUF DOFs | w at B, mm | Axial stress at B, MPa |
|---|---:|---:|---:|
| LE | 15,075 | −3.325693 | 218.018389 |
| LE13_TE4 | 10,395 | −3.226943 | 217.366662 |
| LE9_TE7 | 10,629 | −3.205673 | 219.000845 |
| LE5_TE8 | 10,575 | −2.938077 | 219.933326 |

The four sets of midpoint values reproduce the corresponding printed displacements and stresses in Table 1. Figure 10 extends the test to 26 configurations. The supplied numerical results reproduce 25 of the 26 displacements and 24 of the 26 stresses to the printed precision. The greatest relative differences from the printed values are about 0.03003% and 0.06886%, respectively.

One DOF discrepancy is worth recording. For LE13_TE5 the YAML assignment gives $3(41\cdot75+26\cdot21)=10{,}863$, while Table 1 reports 10,963. The computed model count is used in the error plot. This discrepancy should remain visible.

Figure 9 checks spatial behaviour along the edge, including the transition regions. Figure 10 checks the accuracy of the mixed formulations relative to full LE at B, and the Table 1 comparison checks the published numerical values separately.

Detailed execution instructions and results are in [Figure 9](Fig9.md) and [Figure 10](Fig10.md). The agreement provides evidence for the implementation on the reconstructed benchmark. It does not by itself establish accuracy for every geometry, material or node-dependent expansion.















## Detailed YAML configuration and case studies

The preceding sections describe the mathematical formulation and its
implementation within CSF-CUF. The following documents explain how this
formulation is translated into executable numerical models using YAML
configuration files.

Particular attention is given to the separation between the continuous
section model (CSF), the physical problem (loads and boundary conditions),
and the CUF kinematic approximation.

This separation allows different kinematic models to be investigated
while preserving the same geometry, material properties and loading
conditions, without modifying the solver source code.

### General configuration

- [CSF model, physical problem and CUF configuration](Fig9_YAML.md)

### Individual kinematic models

- [Uniform Lagrange expansion - LE](Fig9_LE_YAML.md)
- [Mixed Lagrange–Taylor expansion - LE13–TE4](Fig9_LE13_TE4_YAML.md)
- [Mixed Lagrange–Taylor expansion - LE9–TE7](Fig9_LE9_TE7_YAML.md)
- [Mixed Lagrange–Taylor expansion - LE5–TE8](Fig9_LE5_TE8_YAML.md)

Each document explains the configuration parameters, their mechanical
and numerical meaning, the nodal assignment of transverse expansions,
the resulting degrees of freedom, and the correspondence with the
models presented in the original article.

Together, these documents provide a step-by-step connection between
the published theoretical formulation and its fully executable,
reproducible implementation in CSF-CUF.










## 10. Paper-to-code index

| Paper | Mathematical role | CSF–CUF source location |
|---|---|---|
| §2, Eqs. (4)–(6) | Strain operator and constitutive law | `core/nucleus.py`, `core/material.py` |
| §3.1, Eqs. (10)–(11) | Complete Taylor expansion | `core/basis.py`, `MaclaurinCUFBasis` |
| §3.2, LE models | Quadratic Lagrange section interpolation | `expansions/lagrangeL9_v4.py` |
| §4, Eq. (13), Figs. 3–5 | Node-dependent expansion and interpolation | `expansions/nodal_te_le9.py`, `longitudinal_expansions/lagrange.py`, `solver/longitudinal.py` |
| §4.1, Eqs. (14)–(16) | Internal virtual work and nucleus | `core/nucleus.py`, `FundamentalNucleusProvider.K_block_structure()` |
| Appendix, Eq. (21) | Sectional integrals | `core/sectional.py`, `SectionalCoefficientProvider.J_matrices()` |
| Appendix, Eq. (22) | Longitudinal shape products | `solver/element.py`, `_longitudinal_quadrature_data()`, `_longitudinal_product_data()` |
| §4.2, Fig. 6 | Variable nodal dimensions and assembly | `solver/element.py`, `nodal_blocks()`; `solver/assembly.py`, `GlobalDOFLayout`, `CSFCUFGlobalAssembler` |
| §4.1, Eqs. (17)–(19) | External work and algebraic equilibrium | `adapters/problem/double_clamped_point_load.py`, `solver/linear_constraint.py`, `solver/augmented_solver.py` |
| §5.1, Fig. 7 | Geometry and boundary conditions | Shared model/problem YAML and `adapters/problem/constraints/full_clamp_node_dependent.py` |
| §5.1, Table 1, Figs. 9–10 | Field recovery and numerical comparison | `solver/recovery.py`, `solver/engine.py`, benchmark `output_adapter.py` and plotting scripts |

