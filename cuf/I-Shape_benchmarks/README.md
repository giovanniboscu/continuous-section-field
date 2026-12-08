# DRAFT
# I-section benchmarks: from a prismatic beam to a tapered member with variable material

## 1. Purpose and scope

The numerical analysis of a beam with a variable cross-section involves two distinct tasks. The first is to describe the physical member: its geometry, material distribution, applied loads and boundary conditions. The second is to select a numerical representation of its displacement field and solve the corresponding mechanical problem. Although these tasks are closely related, a change in the physical model should not, in general, require a change in the numerical implementation.

This tutorial demonstrates that separation through a single progressive example. We first define, solve and verify a prismatic I-section beam with constant material properties. We then derive a new physical configuration from that verified baseline: a tapered I-section member with a longitudinally varying elastic modulus in the web. The second configuration is not introduced as a separate numerical implementation. It is constructed by copying the initial scenario into a new directory and changing only the final section in the shared physical model.

Both configurations are analysed using two different numerical approaches:

- **CSF-CUF**, a beam formulation combining a Continuous Section Field (CSF) with the Carrera Unified Formulation (CUF);
- **FEM3D**, an independent three-dimensional finite element model based on eight-node hexahedral elements (H8), solved using OpenSees.

The central demonstration is that the same physical-model interface, problem adapter, numerical configurations and verification tools can be reused as the physical member changes. Neither numerical solver needs to be rewritten for this compatible change of geometry and material.

The progression is:

```text
Prismatic, constant-material model
              |
              v
Solve with CSF-CUF and OpenSees H8
Verify and compare the numerical fields
              |
              v
Copy the scenario inputs into a new root directory
Modify ONLY S1 in models/model_cuf.yaml
              |
              v
Tapered, variable-material model
              |
              v
Repeat the same analyses and verification procedures
```

The repository also includes the completed [I-Shape_tapered_variable](I-Shape_tapered_variable/) directory. It is the reference snapshot of the transformation demonstrated in Section 7, supplied so that the reader can reproduce the final configuration directly or compare it with a configuration created independently. In the tutorial, however, the reader starts from [I-Shape_prismatic_constant](I-Shape_prismatic_constant/) and creates the second scenario.

This README is the **model-construction tutorial**: the reader starts from Case A, changes only the physical CSF file, and obtains Case B. The companion **Reproducibility - I-section benchmarks** guide is the **execution protocol**: it runs either supplied scenario with an identical `run_benchmark` function. The detailed commands and optional diagnostics are retained in [execution_commands_with_resultants.txt](execution_commands_with_resultants.txt). The reader should not confuse constructing a scenario with executing a scenario that has already been supplied.

### How to use this tutorial with the reproducibility guide

There are two complementary paths, and they lead to the same Case B physical input:

1. **Model-construction demonstration :** solve Case A, copy only its `models/`, `problems/` and `cases/` input directories, modify `CSF.sections.S1` in the copied `models/model_cuf.yaml`, and run the unchanged analysis workflow on the resulting local scenario. This demonstrates that **only one CSF file needs modification**.
2. **Direct numerical reproduction:** run the two ready-made directories, `I-Shape_prismatic_constant` and `I-Shape_tapered_variable`, using the Reproducibility guide. No model file is modified in this route; it checks the supplied benchmark results.

Both paths use `solution_eq1.cuf.npz` and OpenSees H8 with `--nx 80 --nu 6 --nv 6` (25,920 elements). Case A alone additionally runs the Table 9-derived L9/Maclaurin displacement-extrema check. Convergence of mesh, order and stress-recovery quadrature is a separate numerical assessment, not an outcome of repeating this workflow.

## 2. Starting point: the prismatic constant-material beam

### 2.1 Geometry and material properties

The initial member has a length of $L=1000$ mm and a constant I-shaped cross-section. The longitudinal coordinate is denoted by $x$, while $y$ and $z$ are the transverse coordinates used by the numerical solvers. The section is symmetric about both transverse axes.

The two defining sections, $S_0$ at $x=0$ and $S_1$ at $x=L$, have identical geometry and material properties:

| Physical quantity | Prismatic baseline (both end sections) |
|---|---:|
| Member length, $L$ [mm] | 1000 |
| Clear web height, $h_w$ [mm] | 100 |
| Total section height, $h$ [mm] | 150 |
| Flange width, $b_f$ [mm] | $200/3$ |
| Flange thickness, $t_f$ [mm] | 25 |
| Web thickness, $t_w$ [mm] | 25 |
| Flange Young's modulus, $E_f$ [MPa] | 71,700 |
| Web Young's modulus, $E_w$ [MPa] | 71,700 |
| Poisson's ratio, $\nu$ | 0.3 |

The physical geometry and material are the starting point. The numerical discretisations are defined separately in Section 4. The geometry and material changes needed to derive the second configuration are introduced only after the baseline analysis in Section 7.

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

The prismatic member is subjected to a distributed surface traction acting in the negative global $z$ direction on the lower face of the bottom flange. Its intensity follows a half-wave sinusoidal distribution:

$$
\mathbf{t}(x)=\begin{bmatrix}0&0&-p_0\sin(\pi x/L)\end{bmatrix}^{\mathsf T},
\qquad p_0=1\ \mathrm{MPa}.
$$

The traction is prescribed per unit of actual surface area. This definition is retained when the member is subsequently tapered. In that case the inclined surface changes the actual loaded area and hence the equivalent line load, even though the prescribed traction intensity and direction are unchanged. The direction of the traction remains global and is not the local surface normal.

On both end sections, the two transverse displacement components are constrained:

$$
u_y(0,y,z)=u_z(0,y,z)=u_y(L,y,z)=u_z(L,y,z)=0.
$$

The longitudinal component $u_x$ is otherwise unconstrained. A common mean-axial displacement reference removes the remaining rigid translation:

$$
\frac{1}{L}\int_0^L u_x(x,0,0)\,\mathrm{d}x=0.
$$

This condition fixes the displacement reference without imposing an axial restraint on an end section. The physical problem is therefore one of transverse end supports with an axial displacement gauge, rather than a fully clamped beam.

## 3. Continuous Section Field: the physical model

### 3.1 From individual sections to a continuous member

A Continuous Section Field (CSF) describes the cross-section of a structural member as a function of its longitudinal position. Instead of storing a separate geometry for every numerical element, CSF provides the physical section and the corresponding material properties at a requested station.

For this example, the field is defined by two end sections, $S_0$ and $S_1$. Corresponding polygon vertices establish the section geometry along the member, while material properties are associated with the polygon domains. The field uses linear longitudinal variation of the vertex coordinates and of Young's modulus. The prismatic case is obtained simply by assigning the same values to both end sections; the same representation also admits the unequal end-section values introduced in Section 7.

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

The following numerical configuration is selected for the initial prismatic case. It will be retained unchanged for the derived tapered configuration:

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

The material state is obtained from CSF at the volume centroid of each H8 element. The current OpenSees model assigns a homogeneous material to each individual element; hence the continuous material variation is approximated by a piecewise-constant numerical representation. The applied tractions are integrated over the actual discrete H8 surface. The same transverse support conditions are enforced. For the axial displacement reference, OpenSees first removes the rigid axial translation by fixing one axial degree of freedom, then shifts the solved axial displacements to satisfy the common mean-axial gauge. The driver checks that the artificial anchor does not introduce a significant axial reaction; the translation does not change strains or stresses.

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

## 5. Execute the prismatic baseline

### 5.1 Install the software and enter the benchmark family

Use Section 1 of **Reproducibility - I-section benchmarks** for the installation procedure (`git clone --depth 1`, Python virtual environment, editable package installation and H8 dependencies). The full prerequisite checks are in [execution_commands_with_resultants.txt](execution_commands_with_resultants.txt). Do not use a sparse checkout: the package source and the benchmark data must be present. The shared FEM3D regression suite should pass before the structural analyses are started.

The H8 dependencies and implementation are also described in [the H8 implementation and API documentation](fem3d_opensees/README_OpenSees_CSF_API.md).

The tutorial initially requires only the following part of the benchmark directory:

```text
I-Shape_benchmarks/
├── README.md
├── execution_commands_with_resultants.txt
├── fem3d_opensees/                 # Shared H8 driver, audit and tests
├── tools/                         # Shared comparison and verification tools
└── I-Shape_prismatic_constant/    # Starting scenario
    ├── models/
    │   ├── model_cuf.yaml
    │   └── action.yaml
    ├── problems/problem.yaml
    └── cases/case.yaml
```

The scenario directory identifies the physical model. Filenames inside the directory are deliberately neutral, and all scenario input references are relative. The shared numerical implementation and postprocessors are outside the scenario root. The completed tapered reference snapshot is intentionally omitted from this initial logical tree; its presence in the checkout is not a prerequisite for solving the baseline or deriving a new configuration.

### 5.2 Solve the prismatic problem

From `cuf/I-Shape_benchmarks/`, with the virtual environment active, enter the prismatic scenario and prepare the output directories:

```bash
cd I-Shape_prismatic_constant
mkdir -p output/cuf output/fem3d_opensees diagnostics plot_results
```

Solve CSF-CUF and verify the stability of its equilibration runs:

```bash
csf-cuf cases/case.yaml
python ../tools/verify_cuf_eq_stability.py
```

Construct and solve the independent FEM3D model from the same physical inputs, then audit its equilibrium:

```bash
python ../fem3d_opensees/run_opensees_csf.py \
    cases/case.yaml output/fem3d_opensees/solution.npz \
    --nx 80 --nu 6 --nv 6

python ../fem3d_opensees/check_opensees_residuals.py \
    output/fem3d_opensees/solution.npz \
    --output-dir diagnostics/fem3d_residuals
```

The two primary solution files are `output/cuf/solution_eq1.cuf.npz` and `output/fem3d_opensees/solution.npz`. The comparison and verification tools operate on these saved checkpoints. Consequently, the analyses can be postprocessed repeatedly without solving either numerical problem again.

### 5.3 Complete the baseline verification

Run the remaining steps of the common workflow in Section 2 of **Reproducibility - I-section benchmarks**, from the prismatic scenario directory. The workflow below lists its operations; the detailed arguments are in the companion guide and in the linked command file.

| Workflow stage | Operation | Purpose |
|---|---|---|
| 1 | CSF-CUF solve and equilibration stability | Establish the beam solution and assess the selected checkpoint |
| 2 | OpenSees H8 solve and equilibrium audit | Establish an independent numerical solution and inspect residuals |
| 3 | Displacements at nodes and element centres | Compare both vector fields at common physical coordinates |
| 4 | Longitudinal field profiles | Compare displacement, strain and stress along the member |
| 5 | Transverse perimeter profiles and sectional maps | Examine the field distribution on the physical section |
| Optional | Native Gauss stress comparison | Inspect stresses directly at the H8 integration points |
| Case A only | L9 versus Maclaurin $N=18$ | Compare normalised displacement extrema with the prismatic Table 9 reproduction |
| 6 | CUF resultants versus statics | Check the integral equilibrium of the recovered CUF stress field |
| 7 | FEM3D resultants versus statics | Check the independently integrated native H8 stress resultants |
| 8 | CUF, FEM3D and statics | Compare all three evaluations at common sections |

Section 6 explains the interpretation of these checks. Inspect the results before deriving the tapered member. In particular, keep the baseline inputs, numerical settings and checkpoints available for later comparison. The present workflow uses H8 checkpoints only. It does not rely on the former scenario-local validation adapters or the legacy H20 comparison workflow. H20-specific postprocessors must not be used with the H8 solution files.

Return to the benchmark family root before deriving Case B:

```bash
cd ..
```

## 6. Verification strategy

The following verification procedure is first applied to the prismatic baseline and subsequently reused for the derived tapered model. The verification is organised in complementary stages. Agreement in one mechanical quantity does not, by itself, establish the accuracy of all other quantities.

### 6.1 Numerical consistency and displacement fields

The first stage assesses the stability of the CUF equilibration runs and verifies the OpenSees equilibrium residuals. The FEM3D audit distinguishes discrete nodal and global force equilibrium from local stress equilibrium and traction continuity. These checks serve different purposes and should not be interpreted interchangeably.

The displacement comparison evaluates both numerical fields at identical physical coordinates, using FEM3D nodes and element centres. At the nodes it uses the solved FEM nodal displacements; at the element centres it evaluates the H8 shape functions at the natural origin $(0,0,0)$. These reference-element centres are not necessarily the geometric volume centroids used for material sampling. It reports absolute and relative errors, including the relative vector $L_2$ error. For paired samples $i$, define

$$
e_i=\left\|\mathbf{u}^{\mathrm{CUF}}_i-\mathbf{u}^{\mathrm{FEM}}_i\right\|_2,\qquad
E_{L_2}=100\sqrt{\frac{\sum_i e_i^2}{\sum_i\|\mathbf{u}^{\mathrm{FEM}}_i\|_2^2}}\quad [\%].
$$

The longitudinal error plots (`error_vs_x_nodes.png` and `error_vs_x_centers.png`) show the RMS and maximum of $e_i$ in each longitudinal bin. They measure absolute vector-field discrepancies in millimetres, not the displacement components themselves. The element-centre sampling also supports a separate volume-quadrature-weighted error measure. Keep the two unweighted sampling populations and the volume-weighted measure distinct when comparing reports. Selected longitudinal profiles follow actual nodal trajectories of the member, which is particularly important for the tapered geometry. Off-symmetry points are included so that secondary transverse displacements are not masked by symmetry.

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

## 7. Derive a tapered member by changing the physical model only

The baseline has now been analysed with two independent numerical formulations and a common verification procedure. The objective of the next step is not to implement a second benchmark program, but to change the physical member and reuse the complete computational process.

### 7.1 Create a new scenario by copying the prismatic inputs

The second scenario has the same input directory structure as the first. Only the name of its root directory distinguishes the new physical configuration and keeps the results separate.

**This is the central demonstration of the tutorial.** The reader does not need a different CUF solver, a new OpenSees driver, or a new numerical case: starting from Case A, a **single CSF input file** is edited to create Case B. The repository already includes [I-Shape_tapered_variable](I-Shape_tapered_variable/) as the completed reference; create `I-Shape_tapered_variable_local` to demonstrate the transformation without overwriting it. The direct two-scenario execution in the Reproducibility guide is an alternative path for checking supplied results, not a substitute for this construction exercise.

From `cuf/I-Shape_benchmarks/`, after completing the prismatic analysis and returning to the benchmark root, run:

```bash
mkdir I-Shape_tapered_variable_local
cp -r I-Shape_prismatic_constant/models \
      I-Shape_prismatic_constant/problems \
      I-Shape_prismatic_constant/cases \
      I-Shape_tapered_variable_local/
cd I-Shape_tapered_variable_local
```

The first command creates the new scenario root; use a new directory name if it already exists. The second copies the three input directories, with their original filenames and relative references. Copy only these inputs, not the previously computed prismatic checkpoints, diagnostics or plots. The final command enters the new scenario. The usual execution procedure will create the result directories, exactly as for the prismatic case. The shared solvers, adapter and postprocessors are not copied.

At this point the new scenario is still physically identical to the prismatic one:

```text
I-Shape_tapered_variable_local/
├── models/
│   ├── model_cuf.yaml
│   └── action.yaml
├── problems/
│   └── problem.yaml
└── cases/
    └── case.yaml
```

### 7.2 Replace the physical model with the tapered configuration

Open `models/model_cuf.yaml` inside the new scenario. Replace its entire contents with the following YAML, leaving the other input files untouched. This is the complete corrected [reference model](I-Shape_tapered_variable/models/model_cuf.yaml), including both end sections and all nine domains; it is not a fragment or a new numerical configuration.

```yaml
# Equivalent CSF physical model: nine quadrilateral CUF domains.
# Units: mm, N, MPa.
#
# Starting from the prismatic constant-material model,
# only the geometry and material properties of section S1
# are modified.

CSF:
  sections:

    # Initial section: unchanged from the prismatic model.
    S0:
      z: 0.0
      polygons:
        - name: top_flange_left
          weight: 71700.0
          vertices:
            - [-33.3333333333333, 50]
            - [-12.5, 50]
            - [-12.5, 75]
            - [-33.3333333333333, 75]
        - name: top_flange_center
          weight: 71700.0
          vertices:
            - [-12.5, 50]
            - [12.5, 50]
            - [12.5, 75]
            - [-12.5, 75]
        - name: top_flange_right
          weight: 71700.0
          vertices:
            - [12.5, 50]
            - [33.3333333333333, 50]
            - [33.3333333333333, 75]
            - [12.5, 75]
        - name: web_bottom
          weight: 71700.0
          vertices:
            - [-12.5, -50]
            - [12.5, -50]
            - [12.5, -16.666666666666668]
            - [-12.5, -16.666666666666668]
        - name: web_middle
          weight: 71700.0
          vertices:
            - [-12.5, -16.666666666666668]
            - [12.5, -16.666666666666668]
            - [12.5, 16.666666666666668]
            - [-12.5, 16.666666666666668]
        - name: web_top
          weight: 71700.0
          vertices:
            - [-12.5, 16.666666666666668]
            - [12.5, 16.666666666666668]
            - [12.5, 50]
            - [-12.5, 50]
        - name: bottom_flange_left
          weight: 71700.0
          vertices:
            - [-33.3333333333333, -75]
            - [-12.5, -75]
            - [-12.5, -50]
            - [-33.3333333333333, -50]
        - name: bottom_flange_center
          weight: 71700.0
          vertices:
            - [-12.5, -75]
            - [12.5, -75]
            - [12.5, -50]
            - [-12.5, -50]
        - name: bottom_flange_right
          weight: 71700.0
          vertices:
            - [12.5, -75]
            - [33.3333333333333, -75]
            - [33.3333333333333, -50]
            - [12.5, -50]

    # =====================================================
    # MODIFIED SECTION
    #
    # Clear web height:     100 -> 20 mm
    # Total section height: 150 -> 70 mm
    # Web Young's modulus:  71700 -> 51700 MPa
    #
    # Unchanged properties:
    # - Member length
    # - Flange width and thickness
    # - Web thickness
    # - Flange Young's modulus
    # - Polygon names, ordering and connectivity
    # =====================================================

    S1:
      z: 1000
      polygons:

        # GEOMETRY MODIFICATION: upper flange.
        # Inner boundary: +50 -> +10 mm.
        # Outer boundary: +75 -> +35 mm.
        # Width, thickness and material remain unchanged.

        - name: top_flange_left
          weight: 71700.0
          vertices:
            - [-33.3333333333333, 10]
            - [-12.5, 10]
            - [-12.5, 35]
            - [-33.3333333333333, 35]
        - name: top_flange_center
          weight: 71700.0
          vertices:
            - [-12.5, 10]
            - [12.5, 10]
            - [12.5, 35]
            - [-12.5, 35]
        - name: top_flange_right
          weight: 71700.0
          vertices:
            - [12.5, 10]
            - [33.3333333333333, 10]
            - [33.3333333333333, 35]
            - [12.5, 35]

        # GEOMETRY AND MATERIAL MODIFICATION: web.
        # Clear height reduced from 100 to 20 mm.
        # The three equal-height domains are preserved.
        # Web thickness remains 25 mm.
        # Young's modulus reduced from 71700 to 51700 MPa.

        - name: web_bottom
          weight: 51700.0  # Modified Young's modulus
          vertices:
            - [-12.5, -10]
            - [12.5, -10]
            - [12.5, -3.3333333333333335]
            - [-12.5, -3.3333333333333335]
        - name: web_middle
          weight: 51700.0  # Modified Young's modulus
          vertices:
            - [-12.5, -3.3333333333333335]
            - [12.5, -3.3333333333333335]
            - [12.5, 3.3333333333333335]
            - [-12.5, 3.3333333333333335]
        - name: web_top
          weight: 51700.0  # Modified Young's modulus
          vertices:
            - [-12.5, 3.3333333333333335]
            - [12.5, 3.3333333333333335]
            - [12.5, 10]
            - [-12.5, 10]

        # GEOMETRY MODIFICATION: lower flange.
        # Inner boundary: -50 -> -10 mm.
        # Outer boundary: -75 -> -35 mm.
        # Width, thickness and material remain unchanged.

        - name: bottom_flange_left
          weight: 71700.0
          vertices:
            - [-33.3333333333333, -35]
            - [-12.5, -35]
            - [-12.5, -10]
            - [-33.3333333333333, -10]
        - name: bottom_flange_center
          weight: 71700.0
          vertices:
            - [-12.5, -35]
            - [12.5, -35]
            - [12.5, -10]
            - [-12.5, -10]
        - name: bottom_flange_right
          weight: 71700.0
          vertices:
            - [12.5, -35]
            - [33.3333333333333, -35]
            - [33.3333333333333, -10]
            - [12.5, -10]

  # Unchanged isotropic constitutive law.
  # Poisson's ratio remains constant throughout the member.
  shear_weight_laws:
    - 'iso(0.3)'
```

### 7.3 Understand the differences from the prismatic model

Although the complete model file is provided above for convenience, the actual changes are limited to the geometry and material properties of the final section `CSF.sections.S1`. The initial section `S0` is identical to the prismatic model.

| Physical quantity | Prismatic baseline | Derived tapered member |
|---|---:|---:|
| Length [mm] | 1000 | 1000 |
| Clear web height [mm], S0 → S1 | 100 → 100 | 100 → 20 |
| Total section height [mm], S0 → S1 | 150 → 150 | 150 → 70 |
| Flange width [mm] | $200/3$ | $200/3$ |
| Flange thickness [mm] | 25 | 25 |
| Web thickness [mm] | 25 | 25 |
| Flange Young's modulus [MPa] | 71,700 | 71,700 |
| Web Young's modulus [MPa], S0 → S1 | 71,700 → 71,700 | 71,700 → 51,700 |
| Poisson's ratio | 0.3 | 0.3 |

**Geometry.** Each vertex is specified by a pair `[X, Y]` of transverse CSF coordinates, corresponding to solver coordinates `[y, z]`. In S1, the first coordinate of each vertex is unchanged; only the second coordinate changes. The flange width and thickness, the web thickness, the polygon names and the connectivity remain the same. The corresponding vertex coordinates in S1 change as follows:

| Transverse coordinate at S1 | Prismatic [mm] | Tapered [mm] |
|---|---:|---:|
| Upper/lower outer flange faces | $\pm75$ | $\pm35$ |
| Upper/lower inner flange faces (web ends) | $\pm50$ | $\pm10$ |
| Internal web subdivision boundaries | $\pm16.666666666666668$ | $\pm3.3333333333333335$ |

The longitudinal position `S1.z: 1000` and the outer lateral coordinates $\pm33.3333333333333$ mm remain unchanged. The new section therefore has a smaller web height, not thinner flanges or a narrower cross-section in the lateral direction.

**Material.** Within S1, the `weight` value changes from `71700.0` to `51700.0` in the three web domains only: `web_bottom`, `web_middle` and `web_top`. For these isotropic elastic models the CSF polygon weight supplies Young's modulus. All six flange weights remain `71700.0`, and the common `shear_weight_laws: ['iso(0.3)']` definition remains unchanged.

No new interpolation function is introduced in either numerical implementation. CSF already provides the intermediate geometry and material properties from the two end-section descriptions. With $s=x/L$, the new physical laws are

$$
h_w(x)=100-80s\ \mathrm{mm},\qquad h(x)=150-80s\ \mathrm{mm},
$$

$$
E_w(x)=71700-20000s\ \mathrm{MPa},\qquad E_f(x)=71700\ \mathrm{MPa}.
$$

The same nine-domain topology is preserved as the member changes continuously along its length. This is a joint variation of geometry and web material, not an experiment designed to isolate their individual mechanical effects.

To inspect the changes directly, run this optional comparison from the new scenario directory:

```bash
diff -u ../I-Shape_prismatic_constant/models/model_cuf.yaml models/model_cuf.yaml
```

The differences should be confined to S1 (a nonzero `diff` exit status is expected when files differ). The corrected reference uses the same flange width as the prismatic baseline, as established in commit `3613fbe1`. Previously generated checkpoints for the earlier 66 mm flange-width model must not be reused.

All other inputs remain exactly as copied from the prismatic scenario:

| Input or implementation | Action |
|---|---|
| Scenario root | New directory |
| `models/model_cuf.yaml` | Replace with the complete model above; only S1 changes physically |
| `models/action.yaml` | Retain unchanged |
| `problems/problem.yaml` | Retain unchanged |
| `cases/case.yaml` | Retain unchanged |
| Shared problem adapter | Retain unchanged |
| CUF transverse and longitudinal discretisations | Retain unchanged |
| OpenSees H8 driver and mesh subdivision settings | Retain unchanged |
| Comparison and verification scripts | Retain unchanged |

Retaining the load description does not mean that the integrated force is artificially held constant: the shared traction law is evaluated on the new inclined physical surface. Likewise, the H8 mesh is regenerated with the same subdivision counts, not copied from the prismatic solution. The two stiffness matrices, numerical fields and static reference resultants are recomputed for the new physical configuration.

### 7.4 Repeat the analysis with the same numerical procedure

You are now inside the derived scenario, where all relative input and output paths have the same meaning as in the prismatic case. **Run exactly the same numerical and postprocessing commands as for Case A**, as documented in Section 2 of **Reproducibility - I-section benchmarks**. Because that guide's `run_benchmark` function accepts a directory name, it can also run the derived `I-Shape_tapered_variable_local` directory without modification. The first operations (shown below) prepare outputs and solve/check both models; continue with all the shared comparison stages afterwards.

```bash
mkdir -p output/cuf output/fem3d_opensees diagnostics plot_results

csf-cuf cases/case.yaml
python ../tools/verify_cuf_eq_stability.py

python ../fem3d_opensees/run_opensees_csf.py \
    cases/case.yaml output/fem3d_opensees/solution.npz \
    --nx 80 --nu 6 --nv 6

python ../fem3d_opensees/check_opensees_residuals.py \
    output/fem3d_opensees/solution.npz \
    --output-dir diagnostics/fem3d_residuals
```

Both solvers obtain the new geometry and material distribution through the shared CSF model and the existing problem adapter. No modification to either numerical implementation is required.

Once both numerical checkpoints are available, execute stages 3–8 of the Reproducibility guide: compare displacements, plot longitudinal and transverse fields, and recover the CUF, FEM3D and combined sectional resultants. Alternatively, return to `cuf/I-Shape_benchmarks/` and use the same `run_benchmark I-Shape_tapered_variable_local` invocation defined in that guide **instead of** the manual solver commands above (do not run both routes, since that would solve twice).

Because S0 is identical to the prismatic model, the same three initial profile points are now valid in both scenarios:

```text
(y, z) = (-33.3333333333, 75)
(y, z) = ( 33.3333333333, 75)
(y, z) = (  4.16666666667, -62.5)
```

The longitudinal trajectories follow the actual physical mesh; the coordinates are initial points, not constant transverse coordinates along a tapered member. The corrected command file uses these same arguments for both scenarios.

Repeat the complete shared verification sequence:

| Workflow stage | Operation |
|---|---|
| 1 | CSF-CUF solve and equilibration stability |
| 2 | OpenSees H8 solve and equilibrium audit |
| 3 | Vector displacement comparison at nodes and element centres |
| 4 | Longitudinal displacement, strain and stress profiles |
| 5 | Transverse perimeter profiles and CUF sectional maps |
| Optional | Native H8 Gauss stress comparison |
| 6 | CUF resultants versus static equilibrium |
| 7 | FEM3D resultants versus static equilibrium |
| 8 | Combined CUF, FEM3D and static resultant comparison |

The auxiliary Maclaurin $N=18$ Table 9 comparison remains restricted to the prismatic case. Every other verification is repeated using the new physical model, with the same numerical and postprocessing settings. The corresponding plots and reports are written under the new scenario root.

### 7.5 Reproduce the final configuration directly (optional)

The user-created scenario is the main tutorial route. For a direct reproduction of the final model without performing the tutorial edit, the repository also supplies [I-Shape_tapered_variable](I-Shape_tapered_variable/), containing the same input organisation and the completed S1 changes. From the benchmark family root, use the same function from the Reproducibility guide: `run_benchmark I-Shape_tapered_variable`. Compare the generated file `I-Shape_tapered_variable_local/models/model_cuf.yaml` to the supplied reference model with `diff -u` to check the single-file transformation. Use fresh output directories for the corrected geometry.

The supplied directory is a convenience for reproducing published results and checking the independently edited YAML. **The main lesson remains that Case B is obtained from Case A by editing `models/model_cuf.yaml` alone**; the numerical inputs, physical problem adapter, solver code and verification workflow are not rewritten.

## 8. Organisation and interpretation of the results

The prismatic baseline and the derived tapered scenario write their own diagnostics and graphical outputs, using the same relative paths. This makes the presentation of their results directly comparable without conflating the two different physical solutions. The principal locations are:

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

For a concise presentation, retain the same set of displacement-error plots, representative longitudinal and transverse profiles, sectional maps and sectional-resultant comparisons for each configuration. Use the same sampling mode, error definition, stress-recovery convention and units when reporting corresponding results. These comparisons evaluate each numerical solution against its own physical configuration; differences in absolute displacement between the two structures are physical responses, not numerical errors.

The corrected tapered geometry requires fresh CUF and H8 solutions and new postprocessing outputs. Earlier results for the 66 mm flange-width version must not be presented as results for the current model. This README defines the procedure and the interpretation of the checks, rather than claiming new numerical results that have not yet been regenerated.

## 9. Reusing the infrastructure for another physical scenario

The one-file derivation in Section 7 illustrates how further compatible I-section scenarios can be created by copying the executable input tree into a new scenario root and retaining the shared tools. The geometry and material distribution are modified in `models/model_cuf.yaml`, supported load parameters in `problems/problem.yaml`, and the CUF discretisation in `cases/case.yaml`. The H8 mesh resolution is controlled independently through the driver command-line options.

No change to the common numerical implementation is required for compatible changes of geometry and material. A new loading law, support contract or unsupported section topology may require an extension of the corresponding shared adapter or mesher. In particular, the current H8 driver is intended for conforming convex quadrilateral CSF domains with matching full-edge interfaces and supported physical problem contracts.

The central feature of this benchmark family is the distinction between the physical description of a structural member and the numerical methods used to solve it. Starting from a verified homogeneous prismatic beam, the reader creates a tapered member with variable web material by changing a single physical input file, specifically the geometry and constitutive properties of S1. The CUF and H8 implementations, the problem definition, the numerical settings and the verification procedures remain common. The result is one reusable analysis process demonstrated through two successive physical configurations, rather than two independently coded benchmark applications.

## Further documentation

- **[Reproducibility - I-section benchmarks](reproducibility.md)** — the common two-scenario execution workflow (same `run_benchmark` function and identical analysis parameters).
- **[Complete installation, execution and verification commands](execution_commands_with_resultants.txt)** — detailed and optional commands.
- [Prismatic constant-material scenario](I-Shape_prismatic_constant/README.md) — the starting configuration.
- [Tapered variable-material scenario](I-Shape_tapered_variable/README.md) — the supplied final configuration corresponding to the model transformation in Section 7.
- [OpenSees H8 implementation and CSF API documentation](fem3d_opensees/README_OpenSees_CSF_API.md).

Carrera, E., and Petrolo, M. (2012). *Refined beam elements with only displacement variables and plate/shell capabilities*. Meccanica, 47, 537–556.

- DOI: [10.1007/s11012-011-9466-5](https://doi.org/10.1007/s11012-011-9466-5)
- [Open-access author manuscript](https://iris.polito.it/handle/11583/2429994)
- [Erratum](https://doi.org/10.1007/s11012-012-9539-0) (Meccanica, 47, 1049, 2012; contents not assessed here).
