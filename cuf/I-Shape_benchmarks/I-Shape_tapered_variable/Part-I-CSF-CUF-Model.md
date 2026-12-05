# CSF-CUF physical model and discretization

The physical geometry and materials are defined by `models/model_cuf.yaml`. It contains S0 and S1 and nine quadrilateral domains: three in each flange and three in the web. The shared OpenSees H8 driver reads this same physical model and builds an independent solid mesh. CSF supplies the geometry and material fields at each longitudinal station. The section-plane coordinates `Pt.x` and `Pt.y` correspond to solver `y` and `z`, respectively; CSF longitudinal `z` corresponds to solver `x`.

The input chain is `cases/case.yaml` -> `problems/problem.yaml` -> `models/model_cuf.yaml`; the case selects the problem adapter `validation/surface_halfwave_multi.py`. Geometry and material properties are independent of the chosen numerical expansion and longitudinal discretization. The following describes the supplied L9 case configuration. For any subsequent variant, the current YAML inputs take precedence over the example values in this document.

## 4. CUF approximation and numerical discretization

### 4.1 Transverse Lagrange L9 expansion

The displacement field is represented in the CUF form

$$
u_i(x,y,z)=\sum_{\tau=1}^{M}F_{\tau}(x,y,z)\,q_{\tau i}(x),
\qquad i\in\{x,y,z\}.
$$

Here `F_tau` denotes a transverse expansion function, `q_tau i` is its generalized axial displacement amplitude, and `M` is the number of assembled transverse functions. Each quadrilateral carries **nine local quadratic Lagrange interpolation points**; coincident points on adjacent domain edges are shared.

The `shared_points` connectivity produces **C0 displacement continuity** across the interfaces between adjacent L9 domains. The associated transverse derivative and stress fields may have different one-sided values at those interfaces.

For a longitudinally varying section, the L9 interpolation retains the same local natural-coordinate definition while its **physical evaluation depends on the current CSF section**. The plugin also evaluates the longitudinal derivative of the transverse functions arising from the changing geometry. The isoparametric mapping and its in-plane Jacobian are used to evaluate physical derivatives and quadrature over the quadrilateral domains.

| Transverse setting | Selected value | Meaning |
|---|---|---|
| `cuf.basis` | `lagrangeL9` | Registered transverse plugin |
| `cuf.order` | `2` | Quadratic Lagrange interpolation |
| `domain_source` | `csf_polygons` | L9 domains correspond to CSF polygons |
| `mapping` | `isoparametric` | Local quadrilateral-to-physical-section mapping |
| `connectivity` | `shared_points` | Shared global amplitudes at coincident transverse nodes |
| `boundary_tolerance` | `1.0e-10` | Tolerance in topology/connectivity checks |
| `require_prismatic` | `false` | Legacy option; ignored by the current L9 plugin |

### 4.2 Longitudinal finite elements

Each generalized amplitude is discretized along the beam axis as

$$
q_{\tau i}(x) = \sum_{a}N_a(x)\,d_{a\tau i},
$$

where `N_a` is a longitudinal Lagrange shape function and `d_a tau i` is a generalized displacement degree of freedom.

| Longitudinal setting | Value | Interpretation |
|---|---|---|
| Method | `finite_element` | One-dimensional finite elements along the axis |
| Element boundaries | `[0.0, 0.1, ..., 1.0]` | Eleven normalized boundaries defining **ten elements** |
| Longitudinal basis | `lagrange` | Polynomial FE interpolation |
| Polynomial order | `6` | Sixth-order basis in each element |
| Longitudinal quadrature | `gauss_order: 15` | Requested Gauss order |
| Material polynomial degree | `1` | Linear variation of the material coefficients |
| Sectional integration | `fixed_gauss_polygon` | Quadrature over the CSF domains |
| Sectional Gauss order | `12` | Requested sectional integration order |

The normalized element boundaries correspond to `x = 0, 100, ..., 1000 mm`. **There are ten intervals, not eleven:** eleven values delimit ten elements.

The operative numerical settings are those inside `cases/case.yaml`.

### 4.3 Solver and sampling

| Case parameter | Value | Function |
|---|---|---|
| `solver.correctionMITC` | `true` | Enables the implemented MITC correction |
| `solver.verifyMITCAssembly` | `true` | Requests MITC assembly verification |
| `solver.equilibration.iterations` | `[1, 2, 3, 4, 5]` | Requested equilibration settings |
| `sampling.stations` | `[0.0, 0.1, 1.0]` | Normalized output stations |
| `sampling.displacement_samples` | `201` | Displacement-output sampling |
| `sampling.stress_grid` | `41` | Stress-output sampling grid |
| `output.adapter` | `csf.cuf.adapters.output.post` | Output/postprocessing component |
| `output.directory` | `../output/cuf` | Output destination as declared relative to the case file |

Sampling options control the reported data and do not redefine the physical geometry, boundary conditions or longitudinal finite-element mesh.

## 5. Structural problem: applied load

### 5.1 Physical loading law

The member is subjected to a **distributed half-wave surface traction** acting in the **global transverse `z` direction** on its complete bottom face:

$$
t_z(x) = A\sin\!\left(\pi\frac{x}{L}\right),
\qquad L=1000\ \mathrm{mm},\quad A=-1.0.
$$

In the adopted `mm-N-MPa` system, this traction amplitude is expressed in `N/mm²`. The negative sign selects the negative global `z` direction.

| Loading characteristic | Definition |
|---|---|
| Load type | Surface traction, not a point force |
| Distribution along `x` | Half-sine wave |
| Amplitude in problem YAML | `-1.0` |
| Direction | Fixed global `z` direction |
| At `x = 0` and `x = L` | Zero traction |
| At `x = L/2` | Peak signed traction `-1.0` |
| Physical loaded region | Entire lower external surface of the bottom flange |

### 5.2 Edges selected by the problem YAML

The problem configuration is [`problems/problem.yaml`](problems/problem.yaml):

```yaml
model:
  csf_yaml: ../models/model_cuf.yaml
problem:
  type: surface_halfwave_transverse_supported
  surfaces:
    - polygon_name: bottom_flange_left
      edge_start_point_id: 0
    - polygon_name: bottom_flange_center
      edge_start_point_id: 0
    - polygon_name: bottom_flange_right
      edge_start_point_id: 0
  amplitude: -1.0
```

The edge identifier `0` selects the segment from the first to the second polygon vertex. In all three bottom-flange domains, that is the **external lower edge**.

The three edge contributions are summed to represent the entire lower surface. The edge coordinates are read from the current CSF model; if the surface is inclined, the adapter integrates its actual physical measure. The traction direction remains global `z`.

### 5.3 Python adapter and generalized loading

[`validation/surface_halfwave_multi.py`](validation/surface_halfwave_multi.py) implements the structural-problem adapter selected by the case. Its principal responsibilities are:

1. Resolve each named CSF polygon and the specified local edge at the current section.
2. Evaluate the half-wave traction and integrate the L9 functions along each selected edge, using the actual surface measure.
3. Add the three contributions and assemble the corresponding global `z`-direction generalized load vector through the longitudinal integrator.
4. Construct the displacement constraints and axial gauge described in Section 6.

The **problem YAML contains the physical parameters and surface selectors**; the **Python adapter contains their computational interpretation**. This separation allows the same adapter to work with other CSF surfaces without embedding I-section dimensions in its implementation.

## 6. Structural problem: constraints

### 6.1 Transverse restraint at both beam ends

At the complete end sections `x = 0` and `x = L`, both transverse displacement components are prescribed as zero:

$$
u_y(0,y,z)=u_z(0,y,z)=0,
\qquad
u_y(L,y,z)=u_z(L,y,z)=0.
$$

The axial component `u_x` remains physically free. The conditions therefore suppress transverse motion on each **entire end section**, not merely at isolated support points.

| Location | `u_x` | `u_y` | `u_z` |
|---|---|---|---|
| Entire section at `x = 0` | Free | 0 | 0 |
| Entire section at `x = 1000 mm` | Free | 0 | 0 |

In the CUF implementation, the adapter constrains the `y` and `z` generalized amplitudes at the first and last longitudinal nodes for **every assembled transverse mode**. This enforces the transverse end-section condition in the chosen expansion space.

### 6.2 Mean axial gauge

Because the end constraints leave a rigid translation in the axial direction, the adapter adds one scalar gauge condition:

$$
\frac{1}{L}\int_0^L u_x(x,0,0)\,dx=0.
$$

The mean axial displacement at the section reference point `(y,z)=(0,0)` is set to zero. This fixes the arbitrary axial displacement reference while preserving axial deformation; it is **not an additional physical axial support**.

The gauge is assembled by integrating the longitudinal basis multiplied by the transverse L9 functions evaluated at the current axial station. The problem thus has two distinct sets of constraints: physical transverse restraints and one numerical rigid-motion normalization.

## 7. From configuration to solution

### 7.1 Configuration chain

The operative chain is:

```text
cases/case.yaml
    |
    +-- problem.yaml -> problems/problem.yaml
    |                       |
    |                       +-- model.csf_yaml
    |                               -> models/model_cuf.yaml
    |
    +-- problem.adapter -> validation/surface_halfwave_multi.py
    |
    +-- cuf.basis -> registered lagrangeL9 plugin
    |
    +-- longitudinal / section_integration / solver / sampling / output
```

The solver reads the case, loads the physical problem and CSF model, constructs the transverse and longitudinal approximations, performs sectional and longitudinal integration, assembles the generalized system, applies the constraints, and solves for the generalized displacement unknowns. The physical displacement, strain, and stress fields can then be reconstructed at requested locations.

### 7.2 Run the CSF-CUF case

From the scenario root:

```bash
csf-cuf cases/case.yaml
```

To inspect the common physical model, from the scenario root:

```bash
csf-actions models/model_cuf.yaml models/action.yaml
```

The `csf-actions` commands inspect geometry, material weights and sectional properties; they do not perform the structural CSF-CUF analysis. The complete reproducibility and comparison procedures are available in [`reproducibility.md`](reproducibility.md).
