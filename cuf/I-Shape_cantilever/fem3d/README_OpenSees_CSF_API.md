# CSF-driven OpenSees FEM3D

This directory contains one OpenSees `stdBrick` (H8) implementation for the I-shaped cantilever verification case. The model is defined by the existing CSF model and composite problem, not by the FEM3D driver. The number of polygons, dimensions, material values and longitudinal variations are not embedded in the driver.

## 1. Follow the data from CSF to OpenSees

The driver first resolves the case and its physical problem using `load_case()`, `load_problem()` and `build_local_composite_problem()`. `CSFCUFModelBridge.from_yaml()` loads the continuous field using the existing CSF reader. FEM3D itself does not parse a model YAML file.

| Information needed by FEM3D | Existing public API |
|---|---|
| Physical longitudinal endpoints | `bridge.longitudinal_domain()` |
| Member length | `bridge.field.L` |
| Number of physical domains | `bridge.section_provider.number_of_domains(x)` |
| Polygon geometry and exclusions | `bridge.section_provider.domain(x, domain_id)` |
| Unweighted, signed outer polygon area | `bridge.field.section_area_by_weight(x, include_per_polygon=True)`; use `per_polygon[].area_geom` |
| Physical edge length | `csf.section_field.get_edge_length(polygon, edge_idx)` |
| Young's modulus, shear modulus, Poisson coefficient | `bridge.domain_state(x, domain_id)`; read `E`, `G`, `poisson` |
| Constitutive matrix | `bridge.constitutive_provider.matrix(x, domain_id, y, z)` |
| Selected loaded edges and signed intensities | `load.physical_surface_tractions(...)` |
| Physical support | `constraint.physical_boundary_condition()` |

The mesher uses `area_geom`, the signed, unweighted geometric area supplied by CSF. The `polygon_area_centroid()` API returns a **weighted** signed area and is not used for this purpose. The net area field `area` also differs from `area_geom` when child polygons exist. The H8 mesher uses the original outer area and rejects exclusions. The shared load adapter obtains the same unweighted signed area from the existing `inspect_section_entities(x)` API (`area_signed`).

The CSF edge API is one-based; the numerical mesh's local edges are zero-based. The conversion `edge + 1` changes an index, not a geometric property. The raw polygon passed to the edge API comes from `bridge.field.section(x).polygons`; it is not reconstructed by FEM3D.

## 2. Build the H8 mesh

`build_h8_mesh()` queries CSF at each longitudinal mesh station. The returned four polygon corners are used for the ordinary bilinear Q4 interpolation of transverse **mesh nodes**. Adjacent Q4 grids are checked for matching edges and merged. Each H8 is then formed from two successive numerical layers.

The signed CSF area and physical edge lengths are supplied by CSF; the cross-product and endpoint-coincidence tests are local mesher compatibility tests. They do not supply physical area, edge length or a longitudinal geometry law. Interface layouts are checked at every sampled station. H8 Jacobians must be positive at the eight Gauss points. The node matching tolerance is a numerical parameter; its longitudinal scale is obtained from `bridge.field.L`.

This is a conforming Q4-to-H8 verification mesher, not a general-purpose solid mesher. It supports convex counterclockwise quadrilaterals, no holes, stable full-edge interfaces and compatible transverse subdivisions. Between two mesh stations the solid geometry is the H8 isoparametric approximation. The continuous CSF geometry is never independently interpolated to obtain model properties.

## 3. Assign material at the geometric H8 centroid

Each `stdBrick` uses one homogeneous material. The sample point is its geometric volume centroid:

```
V_e = integral over H8 of dV
p_c = (integral over H8 of p dV) / V_e
```

The volume and centroid belong to the discrete H8 cell; they use only the mesh coordinates. They are not CSF section properties and do not involve material weighting. The driver evaluates both volume integrals using three Gauss points per natural direction (27 points in total), with the H8 isoparametric Jacobian. The centroid is not the arithmetic mean of the eight vertices or the image of the natural center, although these points may coincide for particular element geometries.

The centroid is used only to select the material sampling position. At that position CSF supplies the physical material properties. The displacement-field comparison uses separate sampling rules, as described in [Displacement-field verification](../docs/CSF_CUF_FEM3D_Displacement_Verification_Methodology_Paper.md).

At the resulting `(x, y, z)` and CSF domain ID, `evaluate_materials()` requests both the physical state and its constitutive matrix:

```python
state = bridge.domain_state(x, domain_id)
E, G, nu = state.E, state.G, state.poisson
C = bridge.constitutive_provider.matrix(x=x, domain_id=domain_id, y=y, z=z)
```

No value of E, G or Poisson's ratio is inferred from C. No physical value is interpolated between the end sections by FEM3D. The CSF bridge evaluates these carriers by longitudinal coordinate and domain; its matrix API also accepts the transverse coordinates. The H8 material remains piecewise constant as a numerical approximation.

`_opensees_material_from_csf_state()` selects a solver representation using the returned state:

- If `poisson` is defined, use `ElasticIsotropic(E, nu)`. Verify that the solver's corresponding shear coefficient and full stiffness matrix match the CSF values. The predicted coefficients are used only to verify the numerical representation, not to set the CSF state.
- If `poisson` is `None`, use the existing uncoupled two-modulus representation, `ElasticOrthotropic(E,E,E,0,0,0,G,G,G)`. The zero coupling parameters are arguments of that solver representation; the physical Poisson value remains absent.
- Reject incompatible or unsupported material states and matrices. Do not repair, infer, or approximate missing physical data. A supplied Poisson value of zero is distinct from an absent value.

This supports the isotropic and reduced uncoupled CSF material forms, not arbitrary anisotropy. The full matrix equivalence is checked numerically to the tolerance stated in the adapter before OpenSees is called.

## 4. Assemble, solve and export

The existing `VerticalFaceTractions` problem adapter defines the loaded edges, global-Z direction and signed pressure per projected XY area. `assemble_projected_vertical_face_forces()` performs consistent H8 face quadrature. The original full start-section clamp is converted to fixed translational DOFs. OpenSees assembles and solves the H8 system and supplies the native Gauss-point stresses.

The NPZ contains the original CSF data (`x0`, `x1`, `member_length`, domain association, `element_E`, `element_G`, `element_nu`, `element_C`), the numerical mesh and material sample points, load and reaction resultants, displacements, and native stresses. `element_nu` is NaN only when the CSF state has no Poisson value. `element_C` is the matrix returned by the CSF provider and validated against the assigned solver representation; it is not a matrix recovered from OpenSees.

Constitutive matrices use CUF engineering-shear order:

```
[xx, yy, zz, yz, xz, xy]
```

Native OpenSees stresses use the separate exported order:

```
[xx, yy, zz, xy, yz, xz]
```

The residual checker uses the exported matrix and the H8 displacement gradient, including the engineering shear factors, when evaluating stresses away from native Gauss points. It never derives material constants. Missing required data causes an error instead of a fallback. Native-stress sectional recovery remains separate from this residual calculation.

## 5. Run the case

Run from the scenario root, with the supplied compatible CSF package installed and, for a solve, OpenSeesPy available.

```bash
python fem3d/run_opensees_csf.py cases/step_003.yaml fem3d/mesh_check.npz --nx 8 --nu 3 --nv 3 --mesh-only
python -m pytest -q fem3d
```

The first command is a geometry, material, mesh and load check only. Its displacement and Gauss stress arrays are empty and its status is `mesh_only`.

For a small solved regression before starting a convergence study:

```bash
python fem3d/run_opensees_csf.py cases/step_003.yaml fem3d/solution_check.npz --nx 8 --nu 3 --nv 3
python fem3d/check_opensees_residuals.py fem3d/solution_check.npz --output-dir fem3d/residuals_check
```

Use a fresh output directory for each verification run. Supply a solved checkpoint containing all required fields, including `element_C` for residual evaluation and `member_length` for convergence analysis. The mesh-only check and unit tests do not replace a solved OpenSees verification or a mesh convergence study.
