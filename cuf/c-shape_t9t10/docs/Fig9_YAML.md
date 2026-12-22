# Figure 9 - From the physical problem to the YAML configuration

[Benchmark overview](../README.md) · [Theoretical implementation](Implementation.md) · [Figure 9 reproduction](Fig9.md) · [Figure 10 reproduction](Fig10.md)

This guide explains how to express the C-section benchmark in CSF–CUF, starting from the physical structure rather than from the software. It accompanies the numerical reproduction of Figure 9 in Carrera, Zappino and Li, [*Finite element models with node-dependent kinematics for the analysis of composite beam structures*](https://doi.org/10.1016/j.compositesb.2017.08.008), Composites Part B: Engineering, 132 (2018), 35–48, Section 5.1. The [Implementation guide](Implementation.md) explains the corresponding variational formulation and its realization in the solver.

## 1. Three independent descriptions of one analysis

The physical structure, the mechanical problem and the approximation used to solve it are described separately.

| Description | Input | Question answered |
|---|---|---|
| Model | [C12_reconstructed.yaml](../models/C12_reconstructed.yaml) | What is the beam: its geometry, dimensions and material? |
| Problem | [C12_edge.yaml](../problem/C12_edge.yaml) | How is that beam loaded and supported? |
| Case | One of the four files below | Which approximation, integration and output settings are used to solve the problem? |

YAML is a human-readable configuration format. It is not a programming language for expressing the governing equations. A line such as `order: 4` assigns a value to a named parameter. Indentation groups related parameters, and a list contains ordered entries. A line beginning with `#` is a comment. A path beginning with `../` refers to a parent directory of the file that contains the reference.

The solver reads the case, follows its reference to the problem and then follows the problem's reference to the model. The same geometry and load can consequently be combined with several different approximation spaces without replicating the geometric data or modifying the solver.

```text
Fig9/cases/Fig9_*.yaml
          |
          | problem.yaml
          v
problem/C12_edge.yaml
          |
          | model.csf_yaml
          v
models/C12_reconstructed.yaml
```

CSF (Continuous Section Field) supplies geometry and material properties at any longitudinal station. CUF (Carrera Unified Formulation) defines the displacement approximation, the variational stiffness and the numerical solution. The case selects how CUF uses the CSF model. A polygon in the CSF model is not a three-dimensional finite element, and its definition does not prescribe a Taylor or Lagrange expansion.

## 2. Model: geometry and material

**Source:** [models/C12_reconstructed.yaml](../models/C12_reconstructed.yaml).

![The C-section geometry, load and observation point](images/beam.png)

### 2.1 Coordinate systems and units

The benchmark uses a beam of length 1 m, overall width 0.1 m and depth 0.1 m, with a wall thickness of 0.005 m. The numerical configuration is expressed in consistent SI units: metres, newtons and pascals. Displayed displacements and stresses can be converted to mm and MPa after recovery.

CSF–CUF uses `x` along the beam and `(y,z)` in its cross-section. The original CSF model format calls its longitudinal section station `z`, and the two entries of a polygon vertex are its local planar coordinates. When that model is used by CSF–CUF, the station becomes the physical beam coordinate `x`, and the two planar vertex entries become `(y,z)`.

**Do not confuse `CSF.sections.S0.z` with the vertical coordinate of a CUF point.** The former specifies a longitudinal station; the latter is the second coordinate of a section vertex.

The longitudinal coordinate in the article is its y-axis. The cross-sectional origin shown in its Figure 7 is at the inner face of the web, while CSF places the origin at the outer face. The corresponding position transformation is described in [Implementation, Section 2](Implementation.md#2-geometry-and-coordinate-convention).

![Coordinate origins and the physical location of A and B](images/coordinate_origins.png)

### 2.2 Cross-section stations

At the top level, `CSF.sections` contains two named section definitions, `S0` and `S1`. Their station values are 0 and 1, respectively. Both contain the same twelve ordered polygons and the same material properties. The continuous section field between these two identical descriptions is prismatic.

The complete YAML contains the polygon lists at both stations. The following is an illustrative extract for the loaded flange patch from S0, not a replacement model:

```yaml
CSF:
  sections:
    S0:
      z: 0.0
      polygons:
      - name: top_flange_5_0
        weight: 71700000000.0
        vertices:
        - [0.088125, 0.045]
        - [0.100000, 0.045]
        - [0.100000, 0.050]
        - [0.088125, 0.050]
  shear_weight_laws:
  - iso(0.3)
```

- `name` identifies the same material patch at different section stations. The ordered lists and vertex correspondence must remain consistent.
- `vertices` defines the closed polygon through its ordered corners. The closing edge is implicit; no duplicate first vertex is needed.
- `weight` is the CSF stiffness weight. For this elastic CUF model it carries the Young modulus in pascals, not a mass density.
- `shear_weight_laws: [iso(0.3)]` supplies the isotropic relation between Young modulus and shear modulus. It gives Poisson's ratio 0.30 and G = E / (2(1 + ν)) ≈ 27.576923 GPa.

All twelve patches have E = 71.7 GPa. Their boundaries partition one connected elastic cross-section; they do not represent twelve distinct materials or twelve independent beams.

### 2.3 The twelve geometric domains

The following dimensions are calculated from the vertex arrays of `S0`. Values are shown in mm for readability; the actual YAML uses metres.

| CSF polygon ID | Name | Horizontal interval y [mm] | Vertical interval z [mm] |
|---:|---|---|---|
| 0 | bottom_web_corner_0_0 | 0–5 | −50 to −45 |
| 1 | web_0_0 | 0–5 | −45 to 0 |
| 2 | web_0_1 | 0–5 | 0–45 |
| 3 | top_web_corner_0_0 | 0–5 | 45–50 |
| 4 | top_flange_0_0 | 5–28.75 | 45–50 |
| 5 | top_flange_1_0 | 28.75–52.5 | 45–50 |
| 6 | top_flange_2_0 | 52.5–64.375 | 45–50 |
| 7 | top_flange_3_0 | 64.375–76.25 | 45–50 |
| 8 | top_flange_4_0 | 76.25–88.125 | 45–50 |
| 9 | top_flange_5_0 | 88.125–100 | 45–50 |
| 10 | bottom_flange_0_0 | 5–52.5 | −50 to −45 |
| 11 | bottom_flange_1_0 | 52.5–100 | −50 to −45 |

The net area is 1,450 mm². The upper flange has more subdivisions near the load, so its geometry also provides suitable domains for a locally refined Lagrange representation. The same subdivision is used for every case, including the Taylor portions of the beam.

The LE9 basis places nine quadratic interpolation points on each quadrilateral and identifies coincident points on matching edges. The twelve patches have eleven shared edges, each with three interpolation points: 12 × 9 − 11 × 3 = 75 distinct scalar section functions. CSF defines the four corners; the LE9 expansion constructs the midside and interior interpolation points. No extra LE9 points need to be written in the geometry YAML.

For field inspection, CSF polygon positions start at zero (ID 9 is the loaded patch), while internal CUF domain identifiers and the standard perimeter-output folder index in the current tool start at one (domain 10 / `polygon_010`).

## 3. Problem: external load and end conditions

**Source:** [problem/C12_edge.yaml](../problem/C12_edge.yaml).

The mechanical problem is independent of the chosen Taylor or Lagrange kinematics. Its configuration resolves the geometry and supplies the force:

```yaml
model:
  csf_yaml: ../models/C12_reconstructed.yaml

problem:
  type: double_clamped_point_load
  x_fraction: 0.5
  point:
    y: 0.100
    z: 0.050
  components:
    z: -1000.0
```

| Parameter | Physical interpretation |
|---|---|
| `model.csf_yaml` | Selects the shared C-section geometry and material. The path is relative to the problem file. |
| `problem.type` | Identifies the double-clamped beam with a concentrated force. |
| `x_fraction` | Locates the force at a fraction of the beam length: x = x₀ + 0.5(x₁ − x₀) = 0.5 m. |
| `point.y`, `point.z` | Transverse coordinates of the force, measured in metres from the CSF–CUF origin. |
| `components.z` | A vertical force of −1000 N; omitted x and y components are zero. |

The force acts at A = (0.5, 0.100, 0.050) m, the top surface of the free edge. The comparison point B = (0.5, 0.100, 0.045) m lies immediately below A, on the underside of that flange. B is **not another load point**: it is selected by the benchmark output adapter.

The case selects two independent problem adapters:

```yaml
problem:
  yaml: ../../problem/C12_edge.yaml
  load_adapter: csf.cuf.adapters.problem.loads.double_clamped_point_load
  constraint_adapter: csf.cuf.adapters.problem.constraints.full_clamp_node_dependent
```

The first transforms the physical force into the generalized load vector by evaluating the longitudinal and transverse functions at A. The second enforces zero displacement on both end sections by constraining every active generalized coefficient at the first and last nodes, for all three displacement components. The same load and clamp definitions are compatible with different nodal basis dimensions.

No prescribed displacement curve or published stress value is used to assemble the equations.

## 4. Case: approximation and numerical controls

The four case files share all the parameters described below; their names, Taylor orders, nodal labels and output destinations differ.

### 4.1 Choosing the transverse approximation

The `cuf` mapping selects the registered basis `nodal_te_le9` (see [source](../../../src/csf/cuf/expansions/nodal_te_le9.py)). Its `basis_options.node_bases` list contains exactly one label for each global longitudinal FE node, ordered from the first clamp to the last.

- `TE`: complete Taylor/Maclaurin polynomial space in the physical section coordinates with total degree n, specified by `cuf.order`.
- `LE9`: quadratic nine-point interpolation on each quadrilateral, globally connected across the section. The interpolation order is fixed at two by the plugin and is not changed by `cuf.order`.

For TE, the scalar section dimension is

$$
M_{\mathrm{TE}}=\frac{(n+1)(n+2)}{2}.
$$

For LE9 in the C-section model, the scalar dimension is 75. At a given node, three displacement coefficients are associated with each active scalar function. The solver builds a catalogue of the functions used by the case, but only the active subset at a node contributes to the solved DOFs of that node.

This assignment is **nodal, not element-wise**. Within a B4 element, the four cubic longitudinal shape functions interpolate the four independently assigned nodal section fields. At a shared node the two adjacent elements use the same coefficients, with no separate interface constraint.

### 4.2 Longitudinal mesh: common to the four cases

```yaml
longitudinal:
  method: finite_element
  order: 3
  element_boundaries: [0.0, 0.05, 0.1, 0.15000000000000002, 0.2,
    0.26666666666666666, 0.33333333333333337, 0.4,
    0.42500000000000004, 0.45, 0.475, 0.5, 0.525, 0.55,
    0.575, 0.6, 0.6666666666666666, 0.7333333333333334, 0.8,
    0.8500000000000001, 0.9, 0.95, 1.0]
  gauss_order: 5
  material_polynomial_degree: 0
```

The default longitudinal basis is Lagrange. The polynomial order 3 gives four interpolation nodes per B4 element, as in the paper. Shared element endpoints are identified, yielding 22 × 3 + 1 = **67 global nodes**.

The 23 entries in `element_boundaries` are normalized longitudinal element-boundary coordinates, not the 67 interpolation-node coordinates. Here the beam length is 1 m, so their numerical values also coincide with positions in metres. The two interior nodes in each element divide its span into thirds.

| Region x/L | Number of elements | Element length [m] |
|---|---:|---:|
| 0–0.2 and 0.8–1 | 8 | 0.05 |
| 0.2–0.4 and 0.6–0.8 | 6 | 0.2/3 |
| 0.4–0.6 | 8 | 0.025 |

This refinement places smaller elements near the force. The midpoint is global node 33 (zero-based), i.e. node 34 in a one-based list.

The requested longitudinal Gauss order 5 integrates the ordinary products associated with cubic interpolation; `material_polynomial_degree: 0` declares the constant longitudinal material for quadrature degree estimation. The sectional geometry and constitutive properties are constant along this particular beam.

### 4.3 Sectional quadrature

```yaml
section_integration:
  method: fixed_gauss_polygon
  gauss_order: 9
```

The sectional coefficient integrals are evaluated over the CSF polygons. This is separate from longitudinal quadrature and from the choice of transverse interpolation. A nine-point Gauss rule in each local integration direction on these rectangular patches accommodates the polynomial products needed by the highest Taylor order (8) and the quadratic LE9 interpolation. The common rule prevents changing quadrature when comparing the four kinematics.

### 4.4 Solver

```yaml
solver:
  correctionMITC: false
  verifyMITCAssembly: false
```

The benchmark uses the ordinary variational products of the CUF formulation rather than an MITC shear correction. The latter key disables the associated MITC assembly verification; it does not turn off ordinary solver consistency checks. Other algebraic settings not specified here use the solver's defaults. These flags do not define material properties or boundary conditions.

The reported displacement DOF count is taken before augmentation by the end constraints. Lagrange multipliers used to impose the clamps are additional algebraic unknowns, not additional displacement expansion terms.

### 4.5 Sampling and output

```yaml
sampling:
  stations: [0.0, 0.5, 1.0]
  displacement_samples: 201
  stress_grid: 41
output:
  adapter: ../../output_adapter.py
  directory: ../output/Fig9_LE
```

- The sampling mapping supplies generic post-processing settings: normalized section stations, a displacement sampling count and a stress-grid setting. These do not define the solution FE mesh or its quadrature.
- For this benchmark the [shared output adapter](../output_adapter.py) controls the actual edge-profile sampling. It reconstructs the 67 longitudinal FE nodes directly from `element_boundaries` and `order` rather than using the generic count 201. This lets the plotted samples correspond to the nodal discretization.
- The output path is relative to the case YAML. The example is the LE case; each mixed case selects its own output directory.
- The solution checkpoint `*.cuf.npz` stores the computed displacement field representation. The adapter writes `profile.csv`, evaluating the recovered displacement and axial stress along y = 0.100 m, z = 0.045 m. The respective output units are mm and MPa.
- At shared longitudinal element nodes the axial derivative can have different one-sided limits. The benchmark stores both stress values and uses the left-hand value in its comparison. See [Figure 9 reproduction](Fig9.md) for the CSV definition and plot-generation commands.

The standard post-processor can then evaluate further displacement, strain and stress profiles and section maps from the computed checkpoint. It does not need the reference data digitized from the article.

## 5. Four case configurations

![The global nodal assignments of the four models](images/nodes.png)

The family labels retain the nominal groups of the paper. The actual number of pure TE, pure LE9 and transition elements follows from the node lists, not from treating the nominal group counts as a literal partition into pure elements.

| Configuration | Nodal assignment (left to right) | Pure TE / transition / pure LE | Displacement DOFs |
|---|---|---:|---:|
| [LE](Fig9_LE_YAML.md) | 67 LE9 | 0 / 0 / 22 | 15,075 |
| [LE13–TE4](Fig9_LE13_TE4_YAML.md) | 13 TE, 41 LE9, 13 TE | 8 / 2 / 12 | 10,395 |
| [LE9–TE7](Fig9_LE9_TE7_YAML.md) | 19 TE, 29 LE9, 19 TE | 12 / 2 / 8 | 10,629 |
| [LE5–TE8](Fig9_LE5_TE8_YAML.md) | 25 TE, 17 LE9, 25 TE | 16 / 2 / 4 | 10,575 |

The individual guides show the corresponding YAML, the exact relationship between node labels and elements, the dimensions of the assembled system, and the reported comparison values.

Starting from the repository root, an example of a complete run is:

```bash
cd cuf/c-shape_t9t10
csf-cuf Fig9/cases/Fig9_LE.yaml
```

Use the installed environment described in [Fig9.md](Fig9.md). The other three cases are launched with the same command and their own YAML filename. The case references resolve relative to the YAML itself, so no geometry or force data need to be copied elsewhere.

The role of the configuration hierarchy is to make the experiment explicit: all four computations solve the same physical problem while changing only the selected kinematic approximation. New numerical studies can reuse the same physical model and problem description; changes to geometry or load must instead be made in their corresponding input files. See [Implementation.md](Implementation.md) for the theoretical derivation and [Fig10.md](Fig10.md) for the broader accuracy-versus-DOF study.
