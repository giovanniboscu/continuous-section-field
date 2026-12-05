# DRAFT

# I-section benchmarks: a shared physical model for CSF-CUF and three-dimensional finite element analysis

## 1. Purpose and scope

The numerical analysis of a beam with a variable cross-section involves two distinct tasks. The first is to describe the physical member: its geometry, material distribution, applied loads and boundary conditions. The second is to select a numerical representation of its displacement field and solve the corresponding mechanical problem. Although these tasks are closely related, a change in the physical model should not, in general, require a change in the numerical implementation.

This benchmark family illustrates that separation through two I-section members. The first is prismatic and homogeneous; the second has a tapered cross-section and a longitudinally varying elastic modulus in the web. Both are analysed using the same software infrastructure and two different numerical approaches:

- **CSF-CUF**, a beam formulation combining a Continuous Section Field (CSF) with the Carrera Unified Formulation (CUF);
- **FEM3D**, an independent three-dimensional finite element model based on eight-node hexahedral elements (H8), solved using OpenSees.

The purpose is to examine whether a common physical description can support different numerical formulations while maintaining consistency in geometry, loading and material properties. The benchmark also illustrates how changes in the physical model can be accommodated without rewriting either solver for a compatible problem.

The complete executable procedure, including the individual commands for both scenarios, is provided separately in **[execution_commands_with_resultants.txt](execution_commands_with_resultants.txt)**. This README introduces the mechanical problem, the organisation of the software and the meaning of the verification procedures. The command file is the operational reference for reproducing the analyses.

## 2. Physical definition of the benchmarks

### 2.1 Geometry and material properties

Both members have a length of $L=1000$ mm and an I-shaped cross-section. The longitudinal coordinate is denoted by $x$, while $y$ and $z$ are the transverse coordinates used by the numerical solvers. The section is symmetric about both transverse axes.

In the first scenario, the dimensions and elastic properties are constant along the member. In the second, the clear height of the web decreases from 100 mm to 20 mm, while the flange thickness and web thickness remain constant. The geometry is defined by corresponding vertices of the two end sections, and the Young's modulus of the web decreases linearly along the member. The elastic modulus of the flanges remains unchanged.

| Physical quantity | Prismatic, constant material | Tapered, variable material |
|---|---:|---:|
| Member length, $L$ [mm] | 1000 | 1000 |
| Clear web height, $h_w$ [mm] | 100 | 100 → 20 |
| Total section height, $h$ [mm] | 150 | 150 → 70 |
| Flange width, $b_f$ [mm] | 200/3 | 66 |
| Flange thickness, $t_f$ [mm] | 25 | 25 |
| Web thickness, $t_w$ [mm] | 25 | 25 |
| Flange Young's modulus, $E_f$ [MPa] | 71,700 | 71,700 |
| Web Young's modulus, $E_w$ [MPa] | 71,700 | 71,700 → 51,700 |
| Poisson's ratio, $\nu$ | 0.3 | 0.3 |

Arrows indicate the variation from the initial section to the final section. The slightly different flange widths are retained as specified in the supplied inputs rather than normalised. Consequently, the second scenario should be interpreted as a different physical configuration, not as a controlled study in which only one parameter is varied.

Each cross-section is described by nine conforming quadrilateral domains: three in the upper flange, three in the web and three in the lower flange. This partition provides a common description of the physical section. It does not prescribe the numerical resolution of either solver.

```text
                  y →
            ┌──────┬──────┬──────┐
            │  1   │  2   │  3   │
            └──────├──────┤──────┘
                   │  6   │
                   ├──────┤
            z ↑    │  5   │
                   ├──────┤
                   │  4   │
            ┌──────├──────┤──────┐
            │  7   │  8   │  9   │
            └──────┴──────┴──────┘
              Loaded lower face
```

The domain numbers follow the supplied CSF polygon ordering. The diagram is schematic and not to scale.

### 2.2 Loading and boundary conditions

Both members are subjected to a distributed surface traction acting in the negative global $z$ direction on the lower face of the bottom flange. Its intensity follows a half-wave sinusoidal distribution:

$$
\mathbf{t}(x)=\begin{bmatrix}0&0&-p_0\sin(\pi x/L)\end{bmatrix}^{\mathsf T},
\qquad p_0=1\ \mathrm{MPa}.
$$

The traction is prescribed per unit of actual surface area. This distinction matters in the tapered scenario, where the lower surface is inclined relative to the longitudinal axis. The direction of the traction remains global and is not the local surface normal.

On both end sections, the two transverse displacement components are constrained:

$$
u_y(0,y,z)=u_z(0,y,z)=u_y(L,y,z)=u_z(L,y,z)=0.
$$

The longitudinal component $u_x$ is otherwise unconstrained. A common mean-axial displacement condition removes the remaining rigid translation:

$$
\frac{1}{L}\int_0^L u_x(x,0,0)\,\mathrm{d}x=0.
$$

This condition fixes the displacement reference without imposing an axial restraint on an end section. The physical problem is therefore one of transverse end supports with an axial displacement gauge, rather than a fully clamped beam.

## 3. Continuous Section Field: the physical model

### 3.1 From individual sections to a continuous member

A Continuous Section Field (CSF) describes the cross-section of a structural member as a function of its longitudinal position. Instead of storing a separate geometry for every numerical element, CSF provides the physical section and the corresponding material properties at a requested station.

For the present models, the field is defined by two end sections, $S_0$ and $S_1$. Corresponding polygon vertices establish the section geometry along the member, while material properties are associated with the polygon domains. The supplied models use linear longitudinal variation of the vertex coordinates and, where required, of Young's modulus.

At any longitudinal position, the physical model provides:

- the cross-sectional geometry $A(x)$ and its polygon domains $\Omega^k(x)$;
- the location of their vertices and boundaries;
- the material state and constitutive properties associated with each domain.

The numerical codes obtain this information through the CSF interfaces. They do not need a separate definition of the beam dimensions or material variation in their own input files.

CSF is not, by itself, the displacement solution or a finite element mesh. It provides the physical information from which the numerical models are constructed. In the CSF input convention the longitudinal coordinate is named `z`; the numerical solvers use $x$ for this direction. The coordinate mapping is $(x,y,z)_{\mathrm{solver}}=(Z,X,Y)_{\mathrm{CSF}}$.

### 3.2 Separation of the three input levels

The physical and numerical data are organised in three YAML files within each scenario:

| File | Responsibility |
|---|---|
| `models/model_cuf.yaml` | CSF geometry and material distribution, including the defining end sections |
| `problems/problem.yaml` | Physical problem: model reference, loaded surfaces and traction amplitude; the problem type identifies the support and loading contract |
| `cases/case.yaml` | Numerical CSF-CUF configuration: transverse expansion, longitudinal discretisation, quadrature, solver settings, output and problem adapter reference |

The name `model_cuf.yaml` is retained from the existing repository convention. Despite its name, this file describes the physical model used by both CSF-CUF and FEM3D; it is not a CUF-only numerical mesh.

The physical problem is implemented by the installed, shared adapter `csf.cuf.adapters.problem.surface_halfwave_transverse_supported`. The adapter resolves the loaded polygon edges and provides the traction law and support prescription. It is not duplicated inside the individual scenario directories.

The resulting organisation may be represented as follows:

```text
        models/model_cuf.yaml      problems/problem.yaml
                  │                         │
                  ▼                         ▼
        Continuous Section Field    Shared problem adapter
        Geometry and constitutive   Tractions and supports
        properties                         │
                  └────────────┬────────────┘
                               │
                      Common physical model
                               │
                ┌──────────────┴──────────────┐
                ▼                             ▼
         CSF-CUF formulation             FEM3D formulation
         L9 transverse expansion         Independent H8 mesh
         Longitudinal finite elements    OpenSees stdBrick
                │                             │
                ▼                             ▼
           CUF checkpoint                FEM3D checkpoint
                └──────────────┬──────────────┘
                               ▼
                     Verification and comparison
                  Displacements, strains, stresses,
                     sectional stress resultants
```

The two numerical models share the physical inputs, but they do not share their stiffness matrices, displacement solutions or numerical approximations.

## 4. Numerical representations

### 4.1 CSF-CUF formulation

The Carrera Unified Formulation expresses the three-dimensional displacement field through a transverse expansion and a set of longitudinal unknowns. In the present implementation, the displacement field can be written schematically as

$$
\mathbf{u}(x,y,z)=\sum_{\tau=1}^{n_F}F_\tau(y,z;x)\,\mathbf{q}_\tau(x),
$$

where $F_\tau$ denotes a transverse expansion function and $\mathbf{q}_\tau$ contains its longitudinal displacement amplitudes. The explicit dependence on $x$ allows the transverse representation to follow the changing section geometry.

The L9 expansion used here employs nine-node biquadratic Lagrange functions within each of the nine quadrilateral domains. Shared expansion points maintain displacement compatibility between neighbouring domains. The longitudinal amplitudes are discretised using Lagrange finite elements.

The same numerical configuration is retained for both physical scenarios:

| Numerical setting | Value |
|---|---|
| Transverse basis | `lagrangeL9`, order 2, isoparametric mapping |
| Transverse connectivity | Shared points |
| Longitudinal discretisation | 10 uniform finite elements |
| Longitudinal polynomial order | 6 |
| Longitudinal Gauss order | 15 |
| Material polynomial degree | 1 |
| Sectional integration | Fixed polygon Gauss quadrature, order 12 |
| MITC correction and assembly verification | Enabled |
| Equilibration runs | 1–5 |
| Checkpoint used for comparisons | `solution_eq1.cuf.npz` |

The equilibration verification is part of the execution procedure and is used to assess the selected checkpoint. The quadrature order used later to recover and integrate sectional stresses is a separate postprocessing parameter, not a change to the stiffness assembly settings.

### 4.2 Three-dimensional OpenSees reference model

The FEM3D model is constructed independently using eight-node hexahedral solid elements (`stdBrick`). The driver requests the geometry of the CSF polygons at the longitudinal mesh stations and discretises the quadrilateral domains into conforming solid elements. It does not use the CUF L9 expansion.

The material state is obtained from CSF at the volume centroid of each H8 element. The current OpenSees model assigns a homogeneous material to each individual element; hence the continuous material variation is approximated by a piecewise-constant numerical representation. The applied tractions are integrated over the actual discrete H8 surface. The same transverse support conditions and mean-axial displacement gauge are enforced.

The execution file adopts the following common baseline mesh for both scenarios:

| H8 mesh parameter | Value |
|---|---:|
| Longitudinal subdivisions (`nx`) | 80 |
| Transverse subdivisions per domain (`nu`, `nv`) | 6 × 6 |
| Physical CSF domains | 9 |
| Total H8 elements | 25,920 |
| Native integration points per H8 element | 8 |
| Native longitudinal Gauss planes | 160 |

The H8 model is a numerical reference, not an exact solution. Its mesh resolution and material sampling must be assessed independently of the CSF-CUF discretisation. The prescribed baseline is an execution and comparison configuration, rather than a demonstrated mesh-converged reference.

## 5. Execution and reproducibility

The benchmark directory contains the two scenario roots and shared implementations:

```text
I-Shape_benchmarks/
├── README.md
├── execution_commands_with_resultants.txt
├── fem3d_opensees/                 # Shared H8 driver, audit and tests
├── tools/                         # Shared comparison and verification tools
├── I-Shape_prismatic_constant/
│   ├── models/model_cuf.yaml
│   ├── problems/problem.yaml
│   ├── cases/case.yaml
│   ├── output/
│   ├── diagnostics/
│   └── plot_results/
└── I-Shape_tapered_variable/
    └── ...                        # Same internal layout
```

The scenario directory identifies the physical model; the filenames inside it are deliberately neutral. Results from the two scenarios must remain separate, even though the same filenames and numerical tools are used.

A compatible CSF-CUF installation is required in the active Python environment. The H8 dependencies, including OpenSeesPy, are described in [the H8 implementation and API documentation](fem3d_opensees/README_OpenSees_CSF_API.md). The dependencies can be installed from the benchmark root if necessary:

```bash
python -m pip install -r fem3d_opensees/requirements.txt
```

**Follow [execution_commands_with_resultants.txt](execution_commands_with_resultants.txt) for the complete sequence.** Its commands are intended to be executed individually, in order, from the specified working directory. It includes the shared adapter import check, installation and command-interface checks for the postprocessors, the CSF-CUF and OpenSees solves, the equilibrium audits, and all field and resultant comparisons.

The two primary solution files are `output/cuf/solution_eq1.cuf.npz` and `output/fem3d_opensees/solution.npz`. The comparison and verification tools operate on these saved checkpoints. Consequently, the analyses can be postprocessed repeatedly without solving either numerical problem again.

The present workflow uses H8 checkpoints only. It does not rely on the former scenario-local validation adapters or the legacy H20 comparison workflow. H20-specific postprocessors must not be used with the H8 solution files. Where older repository documentation gives different execution examples, the command file linked above defines the current procedure.

## 6. Verification strategy

The verification is organised in complementary stages. Agreement in one mechanical quantity does not, by itself, establish the accuracy of all other quantities.

### 6.1 Numerical consistency and displacement fields

The first stage assesses the stability of the CUF equilibration runs and verifies the OpenSees equilibrium residuals. The FEM3D audit distinguishes discrete nodal and global force equilibrium from local stress equilibrium and traction continuity. These checks serve different purposes and should not be interpreted interchangeably.

The displacement comparison evaluates both numerical fields at identical physical coordinates, using FEM3D nodes and element centres. It reports absolute and relative errors, including the relative vector $L_2$ error. Selected longitudinal profiles follow actual nodal trajectories of the member, which is particularly important for the tapered geometry. Off-symmetry points are included so that secondary transverse displacements are not masked by symmetry.

For the prismatic member only, a further comparison is made between the normalised displacement extrema obtained using L9 and the CSF-CUF Maclaurin expansion of order $N=18$ from the repository's reproduction of Carrera and Giunta's Table 9. This compares two transverse expansion families. The reference file contains reproduced numerical results, not the original published values.

### 6.2 Strain and stress fields

The next stage examines the distribution of displacement, strain and stress, rather than reducing the solution to a single maximum displacement or global error measure.

The main graphical representation comprises longitudinal profiles at polygon vertices and at points offset towards the interior, transverse perimeter profiles at selected sections, and sectional maps of the CUF field. The default transverse section is at $x=L/2$; other sections can be requested using the same postprocessor. The perimeter profiles preserve the separate material sides of polygon interfaces.

In the boundary and perimeter comparisons, FEM3D stresses are reconstructed from the H8 displacement gradients and exported element material properties. The sectional maps produced by the current plotting module are CUF-only. A distinct optional diagnostic compares CUF stresses with native OpenSees integration-point stresses at their physical Gauss coordinates, without reconstructing the FEM3D stresses from displacements. The full Gauss-point overlays are retained as diagnostics rather than used as the primary longitudinal figures.

### 6.3 Sectional stress resultants

An additional verification concerns the forces and bending moment transmitted through each physical cross-section. These quantities test the integral mechanical consistency of a recovered stress field and can be evaluated independently of the detailed pointwise distribution.

For a section with normal in the positive $x$ direction, the axial force $N$, transverse shear force $T_z$ and bending moment $M_y$ are defined as

$$
N(x)=\int_{A(x)}\sigma_{xx}\,\mathrm{d}A,\qquad
T_z(x)=\int_{A(x)}\tau_{xz}\,\mathrm{d}A,\qquad
M_y(x)=\int_{A(x)}z\,\sigma_{xx}\,\mathrm{d}A.
$$

The bending moment is evaluated about the fixed global $y$ axis through $z=0$, using the same convention in all three reference and numerical evaluations.

**Static reference.** The prescribed surface traction and end supports determine the corresponding reactions and sectional resultants through force and moment equilibrium. This reference does not require the displacement solution or an assumed beam kinematic theory. For the present constant-width, straight ruled loaded surfaces, the equivalent line load has the form $q_z(x)=-q_0\sin(\pi x/L)$, with $q_0>0$ including the actual surface measure per unit longitudinal length. The resulting static reference is

$$
N(x)=0,\qquad
T_z(x)=-\frac{q_0L}{\pi}\cos\left(\frac{\pi x}{L}\right),\qquad
M_y(x)=-\frac{q_0L^2}{\pi^2}\sin\left(\frac{\pi x}{L}\right).
$$

The postprocessors obtain the load definition from the shared problem adapter rather than embedding these benchmark dimensions. The static reference is independent of the solved fields but shares the adapter's existing horizontal ruled-surface law. It therefore does not independently validate that geometric law.

Three complementary checks are implemented:

| Verification | Shared postprocessor | Method |
|---|---|---|
| CSF-CUF versus static equilibrium | `plot_cuf_N_T_M_from_npz.py` | Integrates stresses recovered as $\boldsymbol{\sigma}=\mathbf C\boldsymbol{\varepsilon}$ over the physical CSF section, without imposing stress equilibration during postprocessing. |
| FEM3D versus static equilibrium | `plot_fem3d_N_T_M_from_npz.py` | Integrates the four native transverse H8 Gauss stresses on each axial integration plane with the corresponding transverse Jacobian. |
| CSF-CUF versus FEM3D versus static equilibrium | `compare_cuf_fem3d_N_T_M.py` | Compares the independently integrated stress resultants at common physical longitudinal Gauss stations. |

The CUF stress recovery uses kinematic strains, which need not coincide with the MITC-corrected strain representation used during assembly. Its transverse quadrature order is set to 4 in the execution file and should be checked independently for convergence. The FEM3D resultant integration uses native stresses, not a displacement-based stress reconstruction or a transverse mean of those stresses.

Two longitudinal representations are available in the separate resultant tools. The `all-gauss` representation preserves the individual resultants on the 160 integration planes. The `element-average` representation reports the two-point quadrature average over each of the 80 longitudinal intervals. For a resultant $R$ this average is

$$
\overline R_i\approx\frac{R(x_i^-)+R(x_i^+)}{2},
$$

where $x_i^-$ and $x_i^+$ are the two Gauss stations of the interval. The corresponding theoretical resultants undergo the same operation. The CUF sampling intervals coincide with the uniform FEM3D layers in the supplied execution settings.

The combined comparator retains the unaveraged, common Gauss stations. Layer averages are not local midpoint stresses, and opposite errors at the two integration planes can cancel. Consequently, the unaveraged diagnostics remain essential; the association of native stress values with their physical Gauss coordinates should be independently confirmed before interpreting systematic oscillations as an element-formulation effect. Excellent sectional resultant agreement also does not establish accuracy of every pointwise stress component.

## 7. Organisation and interpretation of the results

Each scenario writes its own diagnostics and graphical outputs. The principal locations are:

| Output location (relative to a scenario) | Contents |
|---|---|
| `diagnostics/cuf_eq_stability/` | Equilibration stability report |
| `diagnostics/fem3d_residuals/` | FEM3D discrete and local equilibrium audits |
| `diagnostics/displacement_comparison_custom/` | Displacement errors and selected longitudinal profiles |
| `plot_results/longitudinal/` | Longitudinal field comparisons |
| `plot_results/transverse/` | Transverse perimeter profiles and CUF maps |
| `plot_results/gauss/` | Optional native Gauss stress comparison |
| `diagnostics/cuf_section_resultants/` | CUF versus static reference, local and interval-average results |
| `diagnostics/fem3d_section_resultants/` | FEM3D versus static reference, local and interval-average results |
| `diagnostics/section_resultants/` | Combined three-way comparison at common stations |

The resultant tools save graphical comparisons, CSV and NPZ data, and Markdown and JSON summaries. Their individual plots show the numerical resultants and the static reference together with their residuals. Because the theoretical axial force is zero, its agreement is assessed through absolute residuals rather than a relative percentage. The relative $L_2$ errors for nonzero resultants complement the absolute RMS and maximum residuals.

For a reproducible interpretation, the repository revision, package versions, physical input files, numerical settings and checkpoint selection should be recorded with the results. Mesh convergence and postprocessing quadrature convergence should be established before assigning reference accuracy or drawing conclusions about the relative performance of the two numerical methods. The present execution procedure provides a common baseline for those subsequent studies; it is not itself a convergence campaign.

## 8. Reusing the infrastructure for another physical scenario

A new compatible I-section scenario can be created by copying a clean scenario directory and retaining the shared tools. The geometry and material distribution are modified in `models/model_cuf.yaml`, supported load parameters in `problems/problem.yaml`, and the CUF discretisation in `cases/case.yaml`. The H8 mesh resolution is controlled independently through the driver command-line options.

No change to the common numerical implementation is required for compatible changes of geometry and material. A new loading law, support contract or unsupported section topology may require an extension of the corresponding shared adapter or mesher. In particular, the current H8 driver is intended for conforming convex quadrilateral CSF domains with matching full-edge interfaces and supported physical problem contracts.

The central feature of this benchmark family is the distinction between the physical description of a structural member and the numerical methods used to solve it. The transition from a homogeneous prismatic beam to a tapered member with variable web material is achieved through the physical input model, while the CUF and H8 implementations, the shared problem adapter and the verification procedures remain common.

## Further documentation

- **[Complete execution and verification commands](execution_commands_with_resultants.txt)** — the step-by-step operational procedure for both scenarios.
- [Prismatic constant-material scenario](I-Shape_prismatic_constant/README.md)
- [Tapered variable-material scenario](I-Shape_tapered_variable/README.md)
- [OpenSees H8 implementation and CSF API documentation](fem3d_opensees/README_OpenSees_CSF_API.md)
