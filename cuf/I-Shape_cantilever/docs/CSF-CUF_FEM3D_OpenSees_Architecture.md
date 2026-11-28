# CSF–CUF and OpenSees FEM3D: Implementation and Architecture

## 1. Purpose and scope

This document explains the OpenSees FEM3D verification driver identified in the source as **CSF/CUF OpenSees H8 unified solver – physical property contract**. It describes how a three-dimensional finite element model is constructed from an existing CSF–CUF case without independently reading or interpreting its YAML files.

The implementation follows a fundamental architectural principle:

> The physical model is defined once. Different numerical methods obtain its geometry, material properties, loads and boundary prescriptions through the same model interfaces.

CSF (Continuous Section Field) provides the continuous description of the member. The CSF–CUF library exposes the geometry, material state and problem definition through its APIs. The FEM3D driver uses these interfaces to construct a solid finite element model and delegates the structural solution to OpenSees.

Although the driver imports modules from `csf.cuf`, it does not solve the governing equations using the Carrera Unified Formulation (CUF). Its numerical model consists of three-dimensional, eight-node hexahedral elements (`stdBrick`).

This is a verification implementation with an explicitly restricted geometric and loading scope, not a general-purpose FEM3D solver for every possible CSF model.

## 2. Overall architecture

```mermaid
flowchart TD
    A[Case YAML] --> B[Problem YAML]
    B --> C[CSF model YAML]
    A --> D[CSF-CUF public APIs]
    B --> D
    C --> D
    D --> E[Physical model and problem interfaces]
    E --> F[CUF numerical formulation]
    E --> G[FEM3D verification driver]
    F --> H[CUF solution]
    G --> I[H8 mesh and OpenSees model]
    I --> J[OpenSees static solution]
    J --> K[Displacements, reactions and native Gauss stresses]
```

The diagram separates three responsibilities:

| Layer | Responsibility |
| --- | --- |
| Physical definition | YAML files describe the case, problem and CSF model. |
| Model access | CSF–CUF APIs interpret the inputs and expose the physical information. |
| Numerical representation | CUF or FEM3D constructs its own discretization and solves the problem using its own numerical method. |

The FEM3D branch does not obtain the CUF displacement solution, stiffness matrix or recovered stress field. It obtains the information necessary to construct its own solid model.

This separation enables a cross-method numerical comparison while avoiding two independently maintained descriptions of the same physical problem. The two numerical models still share the underlying physical-model APIs; therefore, the comparison does not independently validate errors that might be common to those APIs.

## 3. Entry point and YAML access

The driver receives the path of a CSF–CUF case YAML. Its central entry point is:

```python
run(case_yaml, output, *, nx, nu, nv, mesh_only=False)
```

The initial model-loading sequence is:

```python
case = load_case(case_yaml)
definition = load_problem(case.problem_path)
problem = build_local_composite_problem(definition)
bridge = CSFCUFModelBridge.from_yaml(definition.model_path)
```

These functions and classes are imported from the existing library:

```python
from csf.section_field import get_edge_length
from csf.cuf.case import load_case
from csf.cuf.csf_bridge import CSFCUFModelBridge
from csf.cuf.problem.problem_api import (
    load_problem,
    build_local_composite_problem,
)
```

### 3.1 Input resolution

```mermaid
flowchart TD
    A[Case YAML path] --> B[load_case]
    B --> C[Case object]
    C -->|problem_path| D[load_problem]
    D --> E[Problem definition]
    E -->|model_path| F[CSFCUFModelBridge.from_yaml]
    E --> G[build_local_composite_problem]
    F --> H[Geometry and constitutive interfaces]
    G --> I[Load and constraint objects]
    H --> J[FEM3D driver]
    I --> J
```

| Input | Library operation | Information obtained |
| --- | --- | --- |
| Case YAML | `load_case(case_yaml)` | Case object, including the problem path. |
| Problem YAML | `load_problem(case.problem_path)` | Problem definition, including the model path. |
| Problem definition | `build_local_composite_problem(definition)` | Local load and constraint objects. |
| Model YAML | `CSFCUFModelBridge.from_yaml(definition.model_path)` | Continuous section field and its geometry and constitutive providers. |

The driver does not import a YAML parser, open the YAML files for parsing, or implement its own interpretation of their physical contents. It does inspect the resulting case and problem objects to enforce compatibility with its supported scope.

The implementation requires `problem.type: composite`. It rejects case-level problem, load or constraint adapter paths and uses the local composite problem constructed by the library.

## 4. Physical information obtained from CSF–CUF

The following table is the interface contract between the physical model and the FEM3D driver.

| Physical information | API or interface | Use in FEM3D |
| --- | --- | --- |
| Member length | `bridge.field.L` | End-node identification tolerance and output metadata. |
| Longitudinal domain | `bridge.longitudinal_domain()` | Start and end coordinates and longitudinal mesh stations. |
| Number of domains | `section_provider.number_of_domains(x)` | Determines how many material regions must be meshed. |
| Domain vertices | `section_provider.domain(x, domain_id)` | Supplies the four corners of each supported sectional domain. |
| Unweighted geometric area | `bridge.field.section_area_by_weight(x, include_per_polygon=True)` | Uses `area_geom` to validate the geometry. |
| Polygon edges | `bridge.field.section(x).polygons` | Provides the polygons passed to the edge-length API. |
| Physical edge length | `get_edge_length(polygon, edge)` | Supports the interface-conformity check. |
| Young's modulus, shear modulus and Poisson ratio | `bridge.domain_state(x, domain_id)` | Supplies the material state. |
| Constitutive matrix | `bridge.constitutive_provider.matrix(x=x, domain_id=domain_id, y=y, z=z)` | Supplies the authoritative constitutive law for solver compatibility. |
| Surface traction descriptors | `load.physical_surface_tractions(...)` | Determines the loaded domain edges and signed traction intensities. |
| Boundary prescription | `constraint.physical_boundary_condition()` | Identifies the supported physical constraint. |
| Domain names | `section_provider.inspect_section_entities(x0)` | Labels the regions in the result checkpoint. |

No I-section dimensions, number of material domains, material names, elastic modulus values or load amplitudes are embedded in the FEM3D driver. The requirements of four vertices per sectional domain and eight nodes per solid element are numerical restrictions of this implementation, not prescribed physical dimensions.

The longitudinal coordinate used by the FEM driver is `x`; the other two coordinates are `y` and `z`. It consumes the geometry returned by the bridge in that convention rather than applying an additional user-defined coordinate transformation.

## 5. Complete execution pipeline

```mermaid
flowchart TD
    A[Load CSF-CUF case and problem] --> B[Construct model bridge]
    B --> C[Check supported load and boundary types]
    C --> D[Obtain loaded CSF edges]
    D --> E[Generate conforming H8 mesh]
    E --> F[Check element Jacobians]
    F --> G[Compute geometric H8 centroids and volumes]
    G --> H[Query material state and constitutive matrix]
    H --> I[Validate OpenSees material equivalence]
    I --> J[Integrate equivalent nodal loads]
    J --> K{Mesh-only mode?}
    K -->|Yes| L[Write mesh and physical data]
    K -->|No| M[Build and solve OpenSees model]
    M --> N[Read displacements, reactions and Gauss stresses]
    N --> O[Write compressed NPZ checkpoint]
    L --> O
```

Each stage is described in the following sections in the order in which the driver performs it.

## 6. Generation of the three-dimensional mesh

The mesh is generated by `build_h8_mesh()`. The parameters `nx`, `nu` and `nv` control the numerical resolution:

| Parameter | Meaning |
| --- | --- |
| `nx` | Number of intervals along the longitudinal direction. |
| `nu` | Number of subdivisions along the first local Q4 direction of each domain. |
| `nv` | Number of subdivisions along the second local Q4 direction of each domain. |

These are numerical parameters. They do not alter the continuous geometry stored in CSF.

### 6.1 Longitudinal stations

The driver first queries the longitudinal extent:

```python
x0, x1 = bridge.longitudinal_domain()
xs = np.linspace(x0, x1, nx + 1)
```

The station coordinates are

$$
x_i = x_0 + \frac{i}{n_x}(x_1-x_0),
\qquad i=0,1,\ldots,n_x.
$$

At every station the driver queries the section provider. It does not interpolate the complete physical geometry independently from two terminal sections.

```python
domains = tuple(range(1, section_provider.number_of_domains(x0) + 1))
domain = section_provider.domain(x, domain_id)
V = np.asarray(domain.vertices, dtype=float)
```

Consequently, the number of domains and the coordinates of their vertices originate from CSF. The driver checks that the domain count and interface layout remain compatible at all meshing stations.

### 6.2 Discretization of a sectional domain

Each supported domain is a convex quadrilateral with counterclockwise vertex ordering, denoted by $\mathbf V_0,\mathbf V_1,\mathbf V_2,\mathbf V_3$.

The FEM driver creates an internal grid using bilinear Q4 interpolation:

$$
\mathbf r(u,v) = (1-u)(1-v)\mathbf V_0
+u(1-v)\mathbf V_1+uv\mathbf V_2+(1-u)v\mathbf V_3,
$$

where $0\leq u,v\leq1$ are dimensionless local grid coordinates. Grid nodes are sampled at $u=i/n_u$ and $v=j/n_v$.

```mermaid
flowchart LR
    A[CSF section at x_i] --> B[Domain corners from section provider]
    B --> C[Bilinear Q4 subdivision]
    C --> D[Sectional node grid]
    E[CSF section at x_i+1] --> F[Same domain and grid layout]
    D --> G[Connect corresponding grid cells]
    F --> G
    G --> H[Eight-node solid elements]
```

The bilinear map is a numerical meshing operation. CSF remains responsible for the corner geometry.

### 6.3 Interfaces between material domains

For adjacent domains, the driver detects coincident full edges, using CSF-provided vertices and edge lengths. It merges coincident grid nodes at each station and verifies that both domains have identical node sets on each shared edge.

This makes adjacent solids share the same displacement degrees of freedom at their interfaces. The implementation does not introduce an interface constitutive law, contact or sliding.

Partial-edge connections and T-junctions are rejected. If neighboring domains use incompatible subdivisions, the driver raises an error instead of creating a nonconforming mesh.

### 6.4 Assembly of H8 elements

The corresponding Q4 cells at two consecutive stations are connected to form H8 elements. Each element has eight nodes, ordered according to the OpenSees `stdBrick` convention, and stores the index of its originating CSF domain.

For $N_d$ supported domains, the number of generated elements is

$$
N_{\mathrm{H8}} = N_d\,n_x\,n_u\,n_v.
$$

The node count is generally smaller than the sum of the separate domain grids because coincident interface nodes are merged.

The determinant of the isoparametric Jacobian is checked at all eight standard $2\times2\times2$ Gauss points of every H8. Nonfinite or nonpositive values cause the mesh to be rejected.

The generated geometry is a discrete trilinear solid approximation. Arbitrary longitudinal curvature of the continuous CSF geometry is not represented exactly by a finite number of H8 elements.

## 7. Material assignment: from continuous CSF to discrete H8

A standard OpenSees `stdBrick` in this implementation receives one homogeneous material. If the CSF material varies continuously along the member, that variation is represented by different constant material states in different elements.

### 7.1 Geometric volume centroid

For each discrete H8, `geometric_h8_centroid()` computes its volume and geometric centroid. Let $\mathbf X_a$ denote the coordinates of node $a$, and let $N_a(r,s,t)$ be the standard trilinear H8 shape functions on the reference cube.

$$
\mathbf X(r,s,t)=\sum_{a=1}^{8}N_a(r,s,t)\,\mathbf X_a.
$$

The physical volume element is

$$
dV = \det(\mathbf J)\,dr\,ds\,dt,
$$

where $\mathbf J$ is the Jacobian matrix of the H8 mapping.

The element volume and centroid are

$$
V_e = \int_{\Omega_e}dV,
\qquad
\mathbf X_c = \frac{1}{V_e}\int_{\Omega_e}\mathbf X\,dV.
$$

Here $\Omega_e$ is the volume of the discrete H8, not the exact continuous CSF subdomain. The implementation evaluates the integrals using three Gauss points in each reference direction, for a total of 27 integration points per element.

The centroid is material-independent: it is neither the average of the eight vertex coordinates nor a stiffness-weighted centroid. In particular, the legacy field `element_xmid` is retained in the checkpoint but is not used to assign material properties.

### 7.2 Querying the physical material state

At the geometric centroid $\mathbf X_c=(x_c,y_c,z_c)$, the code executes:

```python
point, volume = geometric_h8_centroid(mesh.nodes[conn])
x, y, z = map(float, point)
domain_id = int(k0) + 1

state = bridge.domain_state(x, domain_id)
C = bridge.constitutive_provider.matrix(
    x=x, domain_id=domain_id, y=y, z=z
)
```

The material state API returns `E`, `G` and `poisson` for the longitudinal position and domain. The constitutive provider is additionally passed the transverse coordinates of the centroid.

```mermaid
flowchart TD
    A[Discrete H8 nodal geometry] --> B[Geometric volume integration]
    B --> C[Centroid and CSF domain ID]
    C --> D[bridge.domain_state]
    C --> E[bridge.constitutive_provider.matrix]
    D --> F[E, G and Poisson ratio]
    E --> G[Authoritative 6x6 constitutive matrix]
    F --> H[OpenSees material translation]
    G --> I[Constitutive equivalence check]
    H --> I
    I -->|Compatible| J[One homogeneous material per H8]
    I -->|Incompatible| K[Reject unsupported material]
```

The FEM3D driver does not reconstruct the longitudinal material interpolation law or reinterpret polygon weights as a new constitutive law. It samples the state supplied by the library.

### 7.3 Constitutive compatibility with OpenSees

`_opensees_material_from_csf_state()` converts the physical state into an OpenSees material definition. It computes a candidate constitutive matrix only to verify that the chosen OpenSees material reproduces the matrix returned by the CSF–CUF constitutive provider.

| CSF–CUF material state | OpenSees material | Compatibility requirement |
| --- | --- | --- |
| A Poisson ratio is supplied | `ElasticIsotropic` | The supplied $E$, $G$ and $\nu$ must be isotropically consistent, and the complete matrix must match. |
| No Poisson ratio is supplied | `ElasticOrthotropic` | The supplied matrix must be the supported uncoupled diagonal form with independent $E$ and $G$. |

For the isotropic case, the solver parameterization implies

$$
G_{\mathrm{iso}}=\frac{E}{2(1+\nu)},
\qquad
\lambda=\frac{E\nu}{(1+\nu)(1-2\nu)}.
$$

Using normal components followed by shear components, the candidate matrix is

$$
\mathbf C_{\mathrm{iso}}=
\begin{bmatrix}
\lambda+2G_{\mathrm{iso}}&\lambda&\lambda&0&0&0\\
\lambda&\lambda+2G_{\mathrm{iso}}&\lambda&0&0&0\\
\lambda&\lambda&\lambda+2G_{\mathrm{iso}}&0&0&0\\
0&0&0&G_{\mathrm{iso}}&0&0\\
0&0&0&0&G_{\mathrm{iso}}&0\\
0&0&0&0&0&G_{\mathrm{iso}}
\end{bmatrix}.
$$

The driver requires the supplied shear modulus to agree with $G_{\mathrm{iso}}$. If no Poisson ratio is provided, the supported matrix is

$$
\mathbf C_{\mathrm{diag}}=\operatorname{diag}(E,E,E,G,G,G).
$$

The three zero Poisson-ratio arguments passed to `ElasticOrthotropic` are solver parameterization values needed to reproduce this uncoupled matrix; they are not an inferred physical Poisson ratio in CSF.

The full candidate matrix must agree numerically with the provider matrix. Invalid, unsupported or incompatible states are rejected rather than silently modifying the supplied physical properties.

In the result file, the constitutive matrix component order is explicitly recorded as `xx, yy, zz, yz, xz, xy`.

## 8. Loads and boundary conditions

### 8.1 Obtaining the physical prescriptions

The problem object supplies both interfaces:

```python
load = problem.load_problem
constraint = problem.constraint_problem

boundary = constraint.physical_boundary_condition()
edges = load.physical_surface_tractions(
    section_provider=section_provider,
    x0=x0,
    x1=x1,
)
```

The current implementation requires the load object to be of type `VerticalFaceTractions`. It also requires the exact supported boundary prescription:

```python
{"kind": "full_section_clamp", "location": "start"}
```

The driver therefore obtains the physical prescriptions from the library, but it implements only the numerical translation of these specific supported prescriptions.

### 8.2 From loaded CSF edges to H8 surface faces

The surface traction API returns descriptors consumed by the mesh builder in the form `(domain_id, edge, pz, side)`. The `edge` value used by the driver is zero-based; the `side` descriptor is not used by this numerical kernel.

For every supported loaded edge, the driver connects the edge nodes at consecutive longitudinal stations to generate four-node solid surface faces. The signed vertical traction intensity `pz` is stored with each face.

```mermaid
flowchart TD
    A[Problem load adapter] --> B[Loaded domain edges and signed pz]
    B --> C[Identify corresponding mesh edge nodes]
    C --> D[Generate H8 boundary faces]
    D --> E[Check that each face is exterior]
    E --> F[Integrate consistent nodal forces]
    F --> G[OpenSees nodal loads]
```

The driver rejects loaded faces that do not belong to exactly one H8 solid. In particular, internal interfaces between two solid elements must not be treated as exposed loaded surfaces.

### 8.3 Consistent nodal force integration

The supported load is a vertical traction in the global $z$ direction defined per unit area projected onto the global $xy$ plane. This is not a pressure normal to the inclined surface and is not integrated per unit actual surface area.

Let $a,b\in[-1,1]$ denote the natural coordinates of a four-node surface face. Its geometry is

$$
\mathbf X(a,b)=\sum_{j=1}^{4}N_j(a,b)\mathbf X_j,
$$

with $N_j$ the bilinear Q4 shape functions. The projected area differential is

$$
dA_{xy} = \left|\left(\frac{\partial\mathbf X}{\partial a}
\times\frac{\partial\mathbf X}{\partial b}\right)_z\right|\,da\,db.
$$

For the signed intensity $p_z$ supplied by the load adapter, the corresponding force differential is

$$
d\mathbf F = \begin{bmatrix}0\\0\\p_z\end{bmatrix}dA_{xy}.
$$

The consistent contribution to face node $j$ is

$$
\mathbf f_j=\int_{-1}^{1}\int_{-1}^{1}N_j(a,b)\,d\mathbf F.
$$

The driver evaluates these integrals by Gauss quadrature using the `axial_gauss` and `edge_gauss` values exposed by the load object. The implementation applies the single signed `pz` value supplied for each descriptor to its generated faces; it does not evaluate an arbitrary longitudinal traction function at the quadrature points.

The function `assemble_projected_vertical_face_forces()` also computes direct quadrature resultants and checks that the assembled nodal forces preserve the same total force and moment:

$$
\sum_i\mathbf f_i=\mathbf F_{\mathrm{direct}},
\qquad
\sum_i\mathbf X_i\times\mathbf f_i=\mathbf M_{\mathrm{direct}},
$$

within the tolerances implemented in the code. Moments are computed about the global coordinate origin.

### 8.4 Applying the supported constraint

The full-section clamp at the start of the member is translated into three restrained translational degrees of freedom at each mesh node on the initial section:

```python
for idx in mesh.end0_nodes:
    ops.fix(int(idx) + 1, 1, 1, 1)
```

Thus the particular supported boundary condition is not inferred from geometry or prescribed independently of the problem object. The driver explicitly validates the physical boundary descriptor before applying its OpenSees implementation.

## 9. OpenSees structural solution

The function `solve_opensees()` constructs and solves the numerical model with OpenSeesPy.

```mermaid
flowchart TD
    A[H8 mesh nodes] --> D[OpenSees 3D model]
    B[Material definitions] --> D
    C[H8 connectivity] --> D
    D --> E[Create stdBrick elements]
    E --> F[Apply clamp and nodal forces]
    F --> G[Linear static analysis]
    G --> H{Converged?}
    H -->|Yes| I[Read native OpenSees results]
    H -->|No, first attempt| J[Retry with SparseGeneral]
    J -->|Success| I
    J -->|Failure| K[Raise analysis error]
```

The main solver operations are:

```python
ops.model('basic', '-ndm', 3, '-ndf', 3)
ops.node(node_tag, x, y, z)
ops.nDMaterial(material_name, material_tag, *material_args)
ops.element('stdBrick', element_tag, *node_tags, material_tag)
```

The driver reuses material tags for identical material definitions. Different material states can therefore be assigned to different H8 elements without requiring redundant material objects for identical properties.

OpenSees assembles the solid finite element equations and computes the linear static solution, conceptually

$$
\mathbf K_{\mathrm{H8}}\mathbf u=\mathbf f,
$$

with the supported boundary conditions applied. The stiffness matrix is assembled by OpenSees, not by a separate CUF or FEM solver embedded in the driver.

The initial linear system uses `UmfPack`. If the analysis fails, the driver reconfigures the analysis to use `SparseGeneral` with pivoting and attempts the solution again. A remaining failure raises a runtime error.

## 10. Native stress results and equilibrium diagnostics

After a successful solution, the driver obtains nodal displacements and support reactions from OpenSees. It also reads the native integration-point stresses of every element:

```python
raw = np.asarray(
    ops.eleResponse(element_id, 'stresses'), dtype=float
)
result[element_id - 1] = raw.reshape(8, 6)
```

Each element must supply 48 finite stress values: six components at each of the eight Gauss points. The stored array has shape `(number_of_elements, 8, 6)`.

The recorded native stress component order is

```text
xx, yy, zz, xy, yz, xz
```

This differs from the constitutive matrix component order recorded by the driver. Post-processing must respect the two explicit orderings rather than assume they are identical.

The FEM3D driver does not reconstruct these stresses from a CUF displacement field or independently reimplement a stress recovery law; it stores the values returned by OpenSees.

The checkpoint includes the support reaction force and moment and the global equilibrium residuals:

$$
\mathbf R_F=\mathbf F_{\mathrm{applied}}+\mathbf F_{\mathrm{reaction}},
$$

$$
\mathbf R_M=\mathbf M_{\mathrm{applied}}+\mathbf M_{\mathrm{reaction}}.
$$

These quantities are useful for checking global equilibrium. The driver records them; it does not itself perform a full strong-form stress-divergence or surface-equilibrium analysis, nor does it automatically reject a solution based on a specified global equilibrium residual threshold.

## 11. Result checkpoint

The driver writes a compressed NumPy `.npz` checkpoint through `np.savez_compressed()`. It contains both the numerical results and the information used to construct the model.

| Information group | Representative checkpoint keys |
| --- | --- |
| Mesh | `nodes`, `elements`, `element_region`, `element_region_names`, `mesh_divisions` |
| Material state | `element_E`, `element_G`, `element_nu`, `element_C`, `element_C_component_order` |
| Element geometry | `element_geometric_centroid`, `element_volume`, `element_xmid` |
| Solver material | `element_material_kind`, `element_material_tag` |
| Loads | `loaded_faces`, `loaded_face_pz`, `loaded_face_domain`, `nodal_loads`, `force_resultant_N`, `moment_resultant_Nmm` |
| Constraints and reactions | `end0_nodes`, `end1_nodes`, `support_reactions`, `support_reaction_force_N`, `support_reaction_moment_Nmm` |
| Displacements | `displacement` |
| Native stresses | `gauss_stress`, `gauss_stress_component_order`, `gauss_stress_point_order`, `gauss_stress_source` |
| Global equilibrium | `global_force_balance_N`, `global_moment_balance_Nmm` |
| Provenance | `case_name`, `model_path`, `problem_path`, `x0`, `x1`, `member_length`, `status`, `load_definition`, `boundary_definition` |

The checkpoint records the model and problem paths but does not embed the original YAML file contents. Retaining the corresponding case, problem and model files, as well as the driver and relevant library versions, is necessary for full input reproducibility.

## 12. Command-line execution

The driver provides the following CLI arguments. The actual script filename and case path depend on the repository location; replace the illustrative paths below with the appropriate paths.

```bash
python path/to/fem3d_driver.py \
    path/to/case.yaml \
    results/fem3d.npz \
    --nx 40 --nu 4 --nv 4
```

| Argument | Default | Meaning |
| --- | --- | --- |
| `case` | Required | Path to the CSF–CUF case YAML. |
| `output` | Required | Output NPZ file path. |
| `--nx` | 8 | Longitudinal H8 subdivisions. |
| `--nu` | 2 | First local Q4 subdivisions per domain. |
| `--nv` | 2 | Second local Q4 subdivisions per domain. |
| `--mesh-only` | Disabled | Build and validate the model without running OpenSees analysis. |

### 12.1 Mesh-only verification

```bash
python path/to/fem3d_driver.py \
    path/to/case.yaml \
    results/fem3d_mesh.npz \
    --nx 40 --nu 4 --nv 4 --mesh-only
```

Mesh-only mode still constructs the geometry, checks mesh compatibility, samples and validates materials, and integrates equivalent nodal loads. It writes a checkpoint with `status = mesh_only`; displacement, reaction and native stress arrays are empty and the global equilibrium residuals are stored as NaN.

It does not import OpenSeesPy through the solver function or run structural analysis. It is therefore useful for isolating physical-model and mesh compatibility problems before starting the solve.

The full solution requires NumPy, the CSF–CUF library and OpenSeesPy.

## 13. Responsibility matrix

The following matrix makes explicit which operations belong to the common physical-model layer and which belong to the FEM3D numerical layer.

| Operation | CSF–CUF library / problem interfaces | FEM3D driver | OpenSees |
| --- | :---: | :---: | :---: |
| Parse case, problem and model YAML | Yes | — | — |
| Evaluate continuous geometry | Yes | — | — |
| Provide material state and constitutive law | Yes | — | — |
| Provide physical load and constraint descriptors | Yes | — | — |
| Validate supported FEM scope | — | Yes | — |
| Generate Q4 grids and H8 connectivity | — | Yes | — |
| Check mesh conformity and Jacobians | — | Yes | — |
| Select material sampling coordinates | — | Yes | — |
| Translate and verify material parameterization | — | Yes | — |
| Integrate equivalent nodal forces | — | Yes | — |
| Translate supported constraint to nodal fixities | — | Yes | — |
| Assemble solid finite element stiffness | — | — | Yes |
| Solve the linear static problem | — | — | Yes |
| Compute native element stresses and reactions | — | — | Yes |
| Capture results and save checkpoint | — | Yes | — |

The CSF–CUF library supplies the physical information; the driver selects how to discretize and translate it; OpenSees performs the solid finite element solution.

## 14. Supported scope and numerical verification

The present implementation deliberately restricts itself to:

- Convex, counterclockwise Q4 sectional domains with no excluded child polygons or holes inside a domain.
- Matching complete-edge interfaces, compatible grid subdivisions and a stable domain/interface layout at mesh stations.
- Trilinear H8 solid elements with homogeneous material properties sampled at their geometric volume centroids.
- The two constitutive parameterizations described in Section 7.
- A local composite problem with `VerticalFaceTractions` and the supported start-section clamp.
- Linear static OpenSees analysis.

The restrictions are part of the numerical adapter. They do not imply that CSF itself is restricted to these particular geometries, materials or boundary prescriptions.

For a numerical comparison against CUF, the appropriate procedure is to keep the case, problem and CSF model fixed while refining `nx`, `nu` and `nv`. Compare displacement fields, reaction resultants and stress fields using consistent coordinates and component conventions. The driver itself does not automate that convergence study.

This is particularly relevant when geometry or material stiffness varies continuously along the member: H8 geometric interpolation and elementwise constant material sampling are independent approximations that can change under mesh refinement. Convergence must be assessed for the quantities of interest rather than assumed from the use of the same physical input files.

## 15. Summary

```mermaid
flowchart LR
    A[One physical model] --> B[CSF-CUF APIs]
    B --> C[CUF discretization]
    B --> D[H8 discretization]
    C --> E[CUF numerical solution]
    D --> F[OpenSees numerical solution]
    E --> G[Cross-method verification]
    F --> G
```

The principal feature of this FEM3D implementation is not merely that it generates and solves an OpenSees mesh. It constructs that mesh by querying the same continuous physical-model and problem interfaces used by CSF–CUF.

Geometry, material state, constitutive law, load descriptors and boundary prescriptions are obtained from the library. The FEM3D driver is responsible for their supported discrete representation, while OpenSees is responsible for the three-dimensional finite element solution.

As a result, the CUF and FEM3D discretizations can be compared without maintaining separate, manually synchronized physical models. This illustrates how CSF can serve as a common physical-model layer for different numerical solution methods.

---

### Implementation reference

This document is based on inspection of the supplied Python source headed `CSF/CUF OpenSees H8 unified solver - physical property contract`.

| Source function | Role |
| --- | --- |
| `run()` | Orchestrates library access, validation, meshing, loading, solving and output. |
| `build_h8_mesh()` | Queries CSF geometry and creates conforming H8 connectivity. |
| `_q4_vertices()`, `_q4_point()`, `_edge_intersection_kind()` | Validate domain geometry, subdivide domains and check interfaces. |
| `_h8_jacobian_check()` | Checks Jacobian determinants at the standard H8 Gauss points. |
| `geometric_h8_centroid()` | Computes material-independent element volumes and centroids. |
| `evaluate_materials()` | Samples the CSF–CUF material state and constitutive matrix. |
| `_opensees_material_from_csf_state()` | Verifies and translates supported constitutive laws. |
| `assemble_projected_vertical_face_forces()` | Integrates consistent nodal loads and checks resultant conservation. |
| `solve_opensees()` | Creates the OpenSees model and runs the linear static analysis. |
| `capture_native_stdbrick_stresses()` | Reads the native integration-point stress results. |
| `main()` | Defines the command-line interface. |

The description is derived from source-code inspection, not from an execution or independent numerical validation of the driver.
