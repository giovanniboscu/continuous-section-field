# CSF-driven OpenSees FEM3D (H8)

An independent 3D OpenSees `stdBrick` verification model for CSF-CUF cases. One shared Python implementation serves all compatible scenario roots. It does not contain I-section dimensions, polygon names, material constants, load amplitude or scenario names.

## 1. Shared implementation and scenario-local inputs

The benchmark family contains one H8 driver and two independent scenario roots:

```text
I-Shape_benchmarks/
  fem3d_opensees/
    run_opensees_csf.py
    check_opensees_residuals.py
    requirements.txt
    test_*.py
  I-Shape_prismatic_constant/
    models/model_cuf.yaml
    models/model_fem3d.yaml
    problems/problem.yaml
    cases/case.yaml
    validation/surface_halfwave_multi.py
    fem3d/                       # existing H20 implementation
    output/fem3d_opensees/       # H8 results
  I-Shape_tapered_variable/      # identical layout
```

Each scenario has the extended physical problem adapter. No scenario names or scenario paths are embedded in the production H8 driver. The selected case YAML determines the input paths; the explicit output argument determines the result location. Clone a scenario within this family to reuse the same H8 implementation. The regression fixtures explicitly exercise the two original benchmark inputs.

The CSF/CUF package must be installed in the active environment, from the compatible project revision. From the family root, install numerical dependencies if needed (`python -m pip install -r fem3d_opensees/requirements.txt`). OpenSeesPy is needed for solving, not mesh-only checks. `pytest` and PyYAML are used by tests.

## 2. One physical model, two independent numerical discretizations

```text
cases/case.yaml
       |
       | load_case
       v
problems/problem.yaml ---- load_problem ----> CSF model path
       |                                       |
       | load_problem_adapter                  | CSFCUFModelBridge
       v                                       v
physical problem adapter                  continuous CSF field
       |                                       |
       | loaded edges, traction, constraints   | geometry, material, constitutive law
       +------------------+--------------------+
                          |
                    FEM3D H8 mesher
                          |
                    OpenSees stdBrick
                          |
                     solution.npz
```

The H8 implementation follows the exact model referenced by `problem.model.csf_yaml`, currently `models/model_cuf.yaml`. It does not read `models/model_fem3d.yaml` (the older three-region representation has six-vertex flanges). The nine Q4 CSF domains used by the current cases are conforming. CUF's L9 expansion is **not** used by FEM3D; the H8 discretization is independently configured with `--nx`, `--nu` and `--nv`. Future compatible cases may have different numbers of domains, coordinates and materials. The numerical mesh refinement and physical domain partition are separate concepts.

### Public APIs

| Information | API |
|---|---|
| Case, problem and adapter | `load_case`, `load_problem`, `load_problem_adapter` |
| Local composite problem | `build_local_composite_problem` |
| Physical longitudinal interval | `bridge.longitudinal_domain()` |
| Length | `bridge.field.L` |
| Domain count and vertices | `bridge.section_provider.number_of_domains(x)`, `.domain(x,k)` |
| Unweighted signed area | `bridge.field.section_area_by_weight(x, include_per_polygon=True)`; `area_geom` |
| Physical edge length | `csf.section_field.get_edge_length(polygon, edge_idx)` (one-based) |
| Material state | `bridge.domain_state(x,k)` |
| Constitutive matrix | `bridge.constitutive_provider.matrix(x,k,y,z)` |
| Loaded edge descriptors | `load.physical_surface_tractions(...)` |
| Surface intensity | `load.physical_traction_z(amplitude,x,x0,x1)` for the half-wave law |
| Physical support and gauge | `constraint.physical_boundary_condition()` |

The driver does not parse the model, problem or case YAML itself. Geometry and material properties come from CSF. The new shared problem adapter provides the physical problem to both CUF and H8. Existing CUF loading and constraint assembly remain numerically unchanged. The original composite projected-area/clamped contract is also retained in the code.

## 3. Numerical mesh and constitutive mapping

At each longitudinal mesh station, the driver requests all CSF Q4 corners. Bilinear Q4 interpolation creates transverse mesh nodes. Neighboring full-edge interfaces must have matching grids; coincident nodes are merged. Consecutive layers form standard H8 elements, whose Jacobians are checked at the eight Gauss points. Use equal `nu` and `nv` if differently oriented neighboring domains would otherwise have incompatible interface grids.

Scope: convex counterclockwise Q4 domains with no exclusions and stable, matching full-edge interfaces. The mesher rejects unsupported topology rather than silently making a disconnected mesh. It does not handle arbitrary polygons, T-junctions, cutouts, arbitrary anisotropy or every possible problem adapter. Between mesh stations the geometry is the H8 isoparametric approximation. Physical coordinates follow `(x,y,z)_FEM = (Z,X,Y)_CSF`.

Each stdBrick is assigned a single homogeneous material. The driver computes its material-independent volume centroid by 3x3x3 quadrature, then asks CSF for the material state and full constitutive matrix at that centroid. It validates the OpenSees material representation against the CSF matrix. No endpoint interpolation of physical material properties is implemented in FEM3D. `ElasticIsotropic` is used for a supplied Poisson ratio; the original uncoupled `ElasticOrthotropic` representation is retained for compatible independent E/G states without a Poisson value.

## 4. Shared physical loading and supports

For the current unified adapter, the selected edge IDs, amplitude, longitudinal phase and support/gauge prescription come from the physical problem. The adapter exposes:

- `physical_load_definition = "actual_surface_halfwave_global_z"`
- `physical_surface_tractions(...)`: tuples `(domain_id, edge_id, amplitude, "actual")`, resolved against the CSF section provider (domain ID one-based, edge zero-based).
- `physical_traction_z(amplitude,x,x0,x1)`: signed global-z traction intensity, shared with the CUF projection.
- `physical_boundary_condition()`: transverse end supports and the physical gauge point.

The half-wave physical law is `t_z(x) = amplitude * sin(pi*(x-x0)/(x1-x0))`. The FEM kernel integrates the actual discrete surface metric `||dX/da cross dX/db||`, not the projected XY area. This is important for a tapered loaded face. It checks consistency of the nodal load force and moment with direct quadrature. Repeated selected edges superimpose. The original constant projected-area load contract remains supported separately; it uses `abs(cross_z)`.

On both end sections, only the transverse DOFs `u_y`, `u_z` are constrained. A temporary single `u_x` anchor removes the rigid axial translation during the OpenSees solve. The H8 displacement is translated by its integrated axial displacement at the adapter-specified gauge point to enforce the same mean gauge as CUF:

```text
(1/L) integral u_x(x,y_g,z_g) dx = 0
```

The gauge point is resolved in the discrete H8 cross section at eight axial Gauss stations per longitudinal interval, using inverse Q4 interpolation. It need not be a mesh node. The integration weights preserve rigid translations, and the final shift does not change strains or stresses. The temporary anchor reaction is checked to be negligible. If the gauge point is outside the numerical section at an integration station, the driver stops with an explicit error. The gauge is evaluated numerically; no claim of exact quadrature for arbitrary curved geometry is made.

## 5. Run from the scenario root

First check geometry, material mapping, load resultants and constraints without OpenSees:

```bash
python ../fem3d_opensees/run_opensees_csf.py cases/case.yaml output/fem3d_opensees/mesh_check.npz --nx 8 --nu 2 --nv 2 --mesh-only
```

Then solve the same physical problem with OpenSees:

```bash
python ../fem3d_opensees/run_opensees_csf.py cases/case.yaml output/fem3d_opensees/solution.npz --nx 8 --nu 2 --nv 2
```

Check equilibrium:

```bash
python ../fem3d_opensees/check_opensees_residuals.py output/fem3d_opensees/solution.npz --output-dir output/fem3d_opensees/residuals
```

Example refinement commands (illustrative, not a certified convergence criterion):

```bash
python ../fem3d_opensees/run_opensees_csf.py cases/case.yaml output/fem3d_opensees/solution_40_3_3.npz --nx 40 --nu 3 --nv 3
python ../fem3d_opensees/run_opensees_csf.py cases/case.yaml output/fem3d_opensees/solution_80_3_3.npz --nx 80 --nu 3 --nv 3
```

Vary both axial and transverse refinement and compare displacements and stresses before choosing a reference. `--axial-gauss` and `--edge-gauss` control the new actual-surface load integration (defaults 8 and 2). The legacy projected-area path retains its adapter-supplied orders.

## 6. Checkpoint and residual audit

The checkpoint retains zero-based H8 connectivity, native OpenSees Gauss stresses, physical material values, constitutive matrices, volume centroids, loads, displacement, reactions and physical longitudinal coordinates. For the new partial-support case:

- `loaded_face_pz` is the signed **amplitude**; `load_definition` and `x0`, `x1` specify its law.
- `support_nodes` indexes the rows of `support_reactions`; `fixed_dof_mask` is an `(nnode,3)` numerical fixity mask, including the temporary anchor.
- `gauge_node`, `axial_gauge_point`, `axial_gauge_weights`, `axial_gauge_shift`, `axial_gauge_residual` describe the rigid translation correction.
- `gauss_stress` is the native OpenSees output in `[xx,yy,zz,xy,yz,xz]` order. `element_C` uses the CUF engineering shear convention `[xx,yy,zz,yz,xz,xy]`.

The residual checker independently audits weak nodal equilibrium, one-sided stresses, strong volumetric equilibrium and face traction jumps. It uses the exported matrix rather than inferring material constants. Free DOFs are checked component by component. On supported end faces, only the unconstrained traction component is audited; unknown Dirichlet reactions are not compared to zero. Legacy full-clamp projected-area checkpoints remain readable. The supported-face residual is not a measurement of reaction traction accuracy. The face CSV reports traction **amplitude** as `traction_amplitude_N_mm2`.

H8 results must not be sent to H20-specific comparison scripts. This package does not modify or validate any existing H20 post-processing workflow.

## 7. Verification

Run from the benchmark family root.

```bash
python -m pytest -q fem3d_opensees
```

The original independent centroid/material and native-stress reader tests are retained. The additional numerical tests use explicit CSF API test doubles with the local scenario inputs (YAML parsing is confined to the test fixture), verify the mesh, analytic load and moment resultants, material sampling, gauge, and the component-wise residual audit. A small independent SciPy stiffness solve is used strictly as a QA fixture; it is not a production solver or an OpenSees result. Real CSF integration tests separately exercise the installed package and the actual case. In the preparation environment, CSF and OpenSeesPy were unavailable; the numerical test suite passed for both original scenarios, while the actual-library integration tests were skipped. Run the mesh-only and solved OpenSees checks locally before using the results as reference data.
