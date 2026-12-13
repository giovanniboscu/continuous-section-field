# CSF-Driven FEM3D: Architecture and Separation of Responsibilities

## 1. Purpose and design principle

The FEM3D branch provides a **three-dimensional numerical reference** for structural problems defined by the **Continuous Section Field (CSF)** model. Its purpose is not to introduce a second physical description of the beam. Instead, it constructs and solves a three-dimensional finite-element discretization of the *same* geometry, material field, loading, and boundary conditions used by the CSF–CUF branch.

The governing separation is:

> **CSF and the shared physical-problem adapters define what is being analysed. FEM3D defines how that physical problem is discretized and solved with OpenSees.**

Thus, FEM3D is numerically independent of the CUF formulation, but it is intentionally **not independent of the CSF physical model**. This shared source prevents the two numerical branches from accidentally solving different physical problems; it does not, by itself, validate the correctness of the shared physical inputs.

This document describes the implementation contract of [`fem_driver.py`](../fem_driver.py). The related numerical mesh-convergence procedure is documented separately in [`CSF_FEM3D_convergence_reproducibility.md`](CSF_FEM3D_convergence_reproducibility.md).

## 2. Architectural overview

```text
                       Physical model and problem definitions
                  models/model_cuf.yaml   problems/*.yaml
                                     |
                        Shared CSF / CSF-CUF APIs
             load_case() / load_problem() / problem adapters
                         CSFCUFModelBridge
                                     |
                 +-------------------+-------------------+
                 |                                       |
       CSF-CUF numerical branch                      FEM3D branch
       Transverse expansion,                         CSF sampling,
       longitudinal approximation,                   conforming H8 mesh,
       CUF assembly and solution                     OpenSees assembly/solve
                 |                                       |
            CUF results                            FEM3D results
                 +-------------------+-------------------+
                                     |
                    Comparison of selected observables
```

The common layer resolves the *physical problem*. The branches diverge only at the **numerical approximation**. Importing shared functions from the `csf.cuf` package does not mean that FEM3D assembles or solves the CUF equations.

## 3. Ownership contract

| Concern | Authoritative provider | FEM3D responsibility |
| --- | --- | --- |
| Input-file interpretation | Shared case/problem loaders and CSF bridge | Supply the case path; do not parse model/problem YAML directly |
| Member extent and section locations | CSF bridge | Choose numerical axial stations inside the supplied extent |
| Cross-sectional domains and vertices | CSF section provider | Build a conforming H8 mesh inside the supplied domains |
| Domain geometry and material distribution | CSF field and bridge | Query the physical state at selected FEM sample points |
| Constitutive matrix | CSF constitutive provider | Check that OpenSees can represent it, then create an equivalent material |
| Load locations, directions, amplitudes, and laws | Shared physical-problem adapter | Integrate the supplied loads against H8 shape functions |
| Physical support conditions | Shared physical-problem adapter | Translate supported conditions into nodal OpenSees constraints |
| Element interpolation, mesh density, quadrature | FEM3D | Select H8 discretization and integration rules |
| Linear system and computed response | OpenSees | Assemble `stdBrick` elements, solve and collect results |
| Convergence acceptance | Study-specific numerical protocol | Compare defined response observables across meshes |

**Rule:** the FEM3D driver must not contain a second set of I-section dimensions, a hard-coded CSF domain count, a second material grading law, or a duplicate definition of physical load intensity.

## 4. How FEM3D obtains the physical problem

The implementation enters through a case path, for example:

```bash
python -u fem_driver.py \
  cases/tapered_bending_5_8.yaml results/fem_bending/B2/solution.npz \
  --nx 320 --nu 4 --nv 4
```

A YAML file is therefore passed to the program, **but the driver does not open or interpret its contents itself**. The resolution is delegated to the shared APIs in `load_physical_problem()`:

1. `load_case(case_yaml)` resolves the case and its problem/adapter references.
2. `load_problem(case.problem_path)` resolves the physical-problem definition.
3. `load_problem_adapter(...)` or `build_local_composite_problem(...)` constructs the physical load and constraint objects.
4. `CSFCUFModelBridge.from_yaml(definition.model_path)` constructs the shared CSF model interface.
5. The driver subsequently queries the bridge and adapter objects, rather than independently interpreting the original file structure.

The `from_yaml` method is part of the shared bridge: **YAML is still read by the model-loading layer**, not by a competing FEM-specific parser.

The case files may also contain CUF-specific numerical settings (such as basis and expansion order). Those settings are **not used to formulate the OpenSees H8 solution**.

## 5. Geometry: CSF supplies the section; FEM3D supplies the mesh

Let the CSF section at longitudinal coordinate $x$ comprise material domains

$$
\Omega(x)=\bigcup_{k=1}^{n_d}\Omega^k(x).
$$

The driver obtains the member interval from `bridge.longitudinal_domain()`, the domain count from `section_provider.number_of_domains(x)`, and each domain's vertices from `section_provider.domain(x, domain_id)`. It also calls `bridge.field.section_area_by_weight(...)` and the CSF edge-length API for geometric checks.

In `build_h8_mesh()` the driver then:

1. Chooses $n_x+1$ longitudinal mesh stations and **queries CSF at each station**.
2. Subdivides each CSF quadrilateral into $n_u\times n_v$ transverse cells using bilinear Q4 interpolation of the **CSF-supplied vertices**.
3. Connects corresponding transverse cells between stations to form three-dimensional eight-node bricks (H8).
4. Merges coincident nodes, checks matching full-edge interfaces and rejects incompatible/nonconforming meshes.
5. Checks that the H8 Jacobians remain positive at the element integration points.

Consequently, the driver does perform **numerical geometric interpolation** to create the finite-element mesh. This is not a second law of section variation: the physical section geometry is queried from CSF, while the H8 mesh is a discrete approximation of that geometry.

For $n_d$ domains, each subdivided uniformly, the element count is

$$
N_{H8}=n_d\,n_x\,n_u\,n_v.
$$

For the current I-section benchmark, $n_d=15$, obtained from CSF rather than hard-coded into the mesher.

## 6. Materials: no FEM-owned interpolation law

The material data flow is particularly important for geometrically tapered and functionally graded members.

For every H8 element $e$, the driver first computes the **geometric volume centroid of the discrete element**:

$$
\mathbf{x}_e=\frac{1}{V_e}\int_{V_e}\mathbf{x}\,\mathrm{d}V.
$$

Given the element's CSF domain identifier $k_e$, `evaluate_materials()` then calls:

```python
state = bridge.domain_state(x, domain_id)
C = bridge.constitutive_provider.matrix(
    x=x, domain_id=domain_id, y=y, z=z
)
```

Here $(x,y,z)=\mathbf{x}_e$. The returned state supplies $E$, $G$ and, when defined, $\nu$; the constitutive provider supplies the matrix $\mathbf C$.

The driver **does not**:

- read endpoint Young's moduli and interpolate $E(x)$ itself;
- define an alternative grading function for the web;
- infer material properties from polygon names; or
- replace an unsupported CSF constitutive law with a convenient approximation.

Instead, `_opensees_material_from_csf_state()` checks whether the CSF state/matrix is representable by the supported OpenSees `ElasticIsotropic` or uncoupled diagonal `ElasticOrthotropic` material. An incompatible law is rejected.

**Discretization qualification.** Each OpenSees `stdBrick` receives **one homogeneous material**, sampled at its geometric centroid. The continuous CSF material field is therefore represented by an **elementwise constant approximation**:

$$
\mathbf C_h\big|_{V_e}=\mathbf C^{k_e}(\mathbf{x}_e).
$$

This approximation is owned by the FEM discretization; the underlying spatial material law remains owned by CSF.

## 7. Loads: shared physical prescription, FEM-specific nodal projection

The shared problem adapter provides the physical load contract through methods including:

- `physical_surface_tractions(...)` and `physical_traction_z(...)` for supported surface loading;
- `physical_line_loads(...)` and `physical_line_intensity(...)` for supported torsional line loading;
- `physical_load_definition` to identify the supported load law.

The FEM driver does not independently select I-section corner names, loaded polygon names, physical load magnitudes or the half-wave distribution.

Its responsibility is to convert the prescribed physical load into **consistent finite-element nodal forces**. For a supported surface traction this has the form

$$
\mathbf f_e=\int_{\Gamma_e}\mathbf N^\mathsf{T}\mathbf t\,\mathrm d\Gamma,
$$

and for a supported longitudinal line load,

$$
\mathbf f_e=\int_{x_a}^{x_b}\mathbf N^\mathsf{T}\mathbf q(x)\,\mathrm dx.
$$

The shape functions, surface metrics and Gaussian quadrature are FEM numerical operations; the intensity and supported physical location originate from the adapter. The driver verifies force and moment resultants after projection.

**Current torsion-specific scope.** The line-load adapter supplies start/end cross-sectional coordinates and a prescribed intensity. `assemble_line_forces()` evaluates the location between those endpoints by **linear interpolation** and requires it to coincide with a continuous longitudinal H8 edge. This is consistent with the currently supported straight-line trajectories of the tapered benchmark. It is an **explicit implementation limitation**, not a general-purpose interpolation of arbitrary physical load paths. Other trajectories would require an extended adapter/driver contract.

## 8. Boundary conditions: interpretation versus enforcement

`physical_boundary_condition()` supplies the physical support prescription. `build_boundary_plan()` converts supported prescriptions into OpenSees nodal restraints.

The reviewed driver explicitly implements:

- a full-section clamp at the member start; and
- transverse supports at both ends, together with a numerical axial gauge to remove the remaining rigid-body translation.

The axial gauge is a **numerical normalization**, not an independently invented physical support law. The driver monitors the associated reaction and removes the translational gauge shift from the reported displacement field. Unsupported boundary prescriptions are rejected rather than silently approximated.

## 9. FEM3D solution and output: where the numerical branches differ

Once the physical quantities have been obtained through the shared interfaces, `solve_opensees()` performs a conventional three-dimensional calculation:

1. Creates OpenSees nodes and `stdBrick` H8 elements.
2. Assigns the CSF-derived element materials.
3. Applies the supported physical boundary conditions as nodal constraints.
4. Applies FEM-consistent nodal loads.
5. Solves the linear static system with the configured OpenSees system solver (MUMPS as primary in the validated study driver, with a fallback).
6. Retrieves nodal displacements, support reactions and **native OpenSees Gauss-point stresses**.

The driver does **not** assemble a CUF expansion, use a CUF transverse basis, solve the CUF algebraic system or interpolate CUF displacement coefficients to manufacture a FEM answer.

The output `.npz` checkpoint records both the numerical response and traceability information, including mesh connectivity, CSF domain IDs, sampled material data, loads and resultants, constraints, reactions, displacement fields and solver status. These records support subsequent validation without making the FEM driver a second physical-model provider.

## 10. Verification and limits of the claim

The repository's [`audit.py`](../audit.py) provides a separate
verification layer for both the prismatic constant-material and the
tapered variable-material FEM3D benchmarks.

Its `check()` function verifies:

- H8 mesh structure, connectivity, domain assignments and element volumes;
- material properties against the authoritative CSF model;
- supported boundary conditions and applied loads;
- force and moment balance, solver status and solution consistency.

Material expectations are obtained through the shared CSF interfaces,
rather than through hard-coded geometry or material variation laws.

The `observable()` function extracts the convergence quantities:
the minimum nodal global-z displacement for bending and the
reconstructed midspan section rotation for torsion.

The historical C009/C015 geometry comparison has been removed from
the cleaned study. It is not required by the FEM3D solution or
checkpoint-validation procedures.

The current driver is **not a universal CSF-to-OpenSees converter**. Its implemented scope includes:

- a constant count of conforming, convex CCW Q4 domains with matching full-edge interfaces, without holes or cutouts;
- an H8 isoparametric approximation, which need not exactly represent arbitrary longitudinally curved CSF boundaries;
- materials representable by its supported OpenSees material types, with one material per H8 element;
- the supported physical load and boundary-condition contracts, including the straight-line torsional trajectories discussed above.

These limitations should be stated rather than hidden behind a general assertion that every possible CSF model can already be solved by FEM3D.

## 11. Interpretation for the CSF-CUF study

The intended relationship is **common physics, different numerical formulations**:

| Shared physical definition | CSF-CUF treatment | FEM3D treatment |
| --- | --- | --- |
| CSF section geometry | CUF transverse approximation and section integration | Conforming three-dimensional H8 geometry |
| CSF material/constitutive field | CUF section/longitudinal integration | Centroid-sampled material for each `stdBrick` |
| Physical load and support adapters | CUF generalized forces and constraints | Consistent H8 nodal loads and OpenSees constraints |
| Unknown fields and governing discretization | CUF displacement expansion | Three-dimensional nodal displacement field |
| Solver output | CUF response | OpenSees response |

This establishes a meaningful **numerical cross-check**: the two approaches obtain their properties from the same authoritative model but construct and solve different discrete systems. Agreement can support verification of the numerical formulations; disagreement can reveal discretization, implementation or modelling issues. Because the physical model is shared, such agreement is **not** an independent experimental validation of CSF itself.

**In summary:** CSF owns the physical beam; the shared adapters own the physical problem; FEM3D owns H8 meshing, numerical load projection and the OpenSees solve. The observed mesh-convergence evidence and its acceptance criterion belong in the companion reproducibility document, not in this architectural contract.

## YAML inputs

The element count and order in each filename apply to CSF–CUF. FEM3D takes its mesh dimensions from `--nx`, `--nu` and `--nv`.

Each row follows the references stored in the case and problem files. Links open the files on GitHub. Run the shell commands from the working directory specified in the guide.

| Case | Problem | Model |
|---|---|---|
| [`cases/tapered_bending_5_8.yaml`](../cases/tapered_bending_5_8.yaml) | [`bending_problem.yaml`](../problems/bending_problem.yaml) | [`model_cuf.yaml`](../models/model_cuf.yaml) |
