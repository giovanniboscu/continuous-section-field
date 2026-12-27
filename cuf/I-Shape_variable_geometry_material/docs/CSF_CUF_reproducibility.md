# CSF–CUF I-section: variable geometry and material

[Benchmark overview](../README.md) · [FEM3D reference and reproducibility](FEM3D_reproducibility.md) · [PV longitudinal approximation study](PV_longitudinal_basis.md)

This document reproduces the displacement analysis of three I-section models, using three CSF polygonal domains and a transverse scaled Maclaurin expansion. It also documents the selection of the longitudinal approximation and the comparison with the FEM3D reference.

Reference: E. Carrera and G. Giunta (2010), *Refined Beam Theories Based on a Unified Formulation*, IJAM 2(1), 117–143, [DOI](https://doi.org/10.1142/S1758825110000500), Tables 9 and 10, (l/a=10) (constant-section, constant-material model).

## 1. Physical models

The CSF model defines the physical geometry and material independently of the numerical approximation. All three models use the same three polygonal domains: top flange, web and bottom flange.

| Model | CSF definition | Geometry | Material |
|---|---|---|---|
| PC | [double_t_PC.yaml](../models/double_t_PC.yaml) | Prismatic | Constant Young's modulus |
| PV | [double_t_PV.yaml](../models/double_t_PV.yaml) | Prismatic, identical to PC | Longitudinally varying Young's modulus |
| TV | [double_t_TV.yaml](../models/double_t_TV.yaml) | Tapered | Same material laws as PV |

The span is 1000 mm, flange width 66.6667 mm, flange thickness 25 mm and web thickness 25 mm. In PC and PV the clear web height is 100 mm. In TV it decreases linearly from 100 to 70 mm; the overall section height decreases from 150 to 120 mm. Poisson's ratio is 0.3 in every model. PC → PV introduces material variation only; PV → TV introduces geometry variation only.

### Material laws (PV and TV)

Let z be the longitudinal coordinate in the CSF YAML and s = z/1000. The solver uses x as its longitudinal coordinate. Young's modulus E is in MPa.

| Domain | E(s) [MPa] | E(0) | E(0.5) | E(1) |
|---|---|---:|---:|---:|
| Web | 71700(1 − 0.28s²) | 71700 | 66681 | 51624 |
| Top flange | 71700(1 − 0.4s³) | 71700 | 68115 | 43020 |
| Bottom flange | 71700[1 − 1.2s(1 − s)] | 71700 | 50190 | 71700 |

PC uses E = 71700 MPa throughout. The PV and TV definitions use absolute Young's modulus values, not dimensionless multipliers. Before execution, verify that the two linked model files contain the following definitions:

```yaml
shear_weight_laws: ['iso(0.3)']
weight_laws:
  - 'web,web:71700.0 * (1.0 - 0.28 * (z / 1000.0)**2)'
  - 'top_flange,top_flange:71700.0 * (1.0 - 0.4 * (z / 1000.0)**3)'
  - 'bottom_flange,bottom_flange:71700.0 * (1.0 - 1.2 * (z / 1000.0) * (1.0 - z / 1000.0))'
```

The isotropic shear modulus is G = E/[2(1 + 0.3)].

## 2. Physical problems and input files

The input chain is **case YAML → problem YAML → CSF model YAML**.

- The model defines geometry and material.
- The problem defines loads and physical support conditions.
- The case selects the problem adapter, CUF expansion, longitudinal discretization, integration and output adapter.

| Model | Bending problem | Torsion problem |
|---|---|---|
| PC | [bending_PC.yaml](../problem/bending_PC.yaml) | [torsion_PC.yaml](../problem/torsion_PC.yaml) |
| PV | [bending_PV.yaml](../problem/bending_PV.yaml) | [torsion_PV.yaml](../problem/torsion_PV.yaml) |
| TV | [bending_TV.yaml](../problem/bending_TV.yaml) | [torsion_TV.yaml](../problem/torsion_TV.yaml) |

Bending uses the [surface_halfwave_transverse_supported adapter](../../../src/csf/cuf/adapters/problem/surface_halfwave_transverse_supported.py). A half-wave surface load acts in the negative solver z direction on the bottom flange (amplitude −1; N/mm²). In TV the load is integrated over the actual tapered surface.

Torsion uses the [torsion_halfwave_transverse_supported adapter](../../../src/csf/cuf/adapters/problem/torsion_halfwave_transverse_supported.py). Oppositely directed half-wave line loads act at diagonally opposite flange corners (amplitude 1; N/mm).

Both problems constrain transverse displacements at the two ends. An axial gauge removes the rigid axial translation by setting the mean axial displacement along the centroid line to zero; it is not an axial clamp. The FEM3D driver uses the same CSF geometry, constitutive laws, loads and physical support definition, but discretizes the solid with H8 elements.

### Execution environment

All commands below are run from the benchmark root with the project Python environment active:

```bash
cd cuf/I-Shape_variable_geometry_material
```

The `cd` command assumes the current directory is the repository root. All required case YAML files must already exist. No case-generation script is required.

## 3. Displacement quantities and numerical criteria

### 3.1 Approximation

The transverse expansion is scaled Maclaurin of order N = 18 for bending and N = 21 for torsion. N describes the transverse approximation, not the number of longitudinal elements.

The PC case uses one longitudinal finite element with `navier_nodal` basis and configured order 2, consistent with the half-wave response of the reference problem. This is a nodal trigonometric basis, not literally the global one-mode analytical Navier ansatz.

For variable coefficients, the longitudinal response is not necessarily a prescribed half-wave. Lagrange interpolation allows a more general displacement distribution without releasing the physical end supports. E2 P6 denotes two longitudinal elements of polynomial degree 6; E3 P6 denotes three elements of the same degree. The transverse Maclaurin basis and the three physical polygons remain unchanged.

The cases request longitudinal Gauss order 30 and fixed polygon Gauss order 6. The solver may increase the effective quadrature orders according to the CUF basis and material variation. PV and TV specify material polynomial degree 3.

### 3.2 From the solved field to the TXT report

CSF–CUF solves for the displacement field and writes a compiled solution checkpoint (`.cuf.npz`). The output adapter evaluates the solved displacement field to produce a TXT report.

For dimensional results use [displacement_post.py](../../../src/csf/cuf/adapters/output/displacement_post.py):

```yaml
output:
  adapter: csf.cuf.adapters.output.displacement_post
```

The components in the reports follow the Carrera–Giunta axis convention:
`ux = -uz_solver`, `uy = uy_solver`, `uz = ux_solver`.
Locations are reported in solver coordinates, with x along the beam. The reported maxima are obtained using 201 longitudinal search stations and a transverse extrema search. These are numerical estimates of the global extrema. The adapter does not normalize with E or any reference length.

The numeric data row of the block `GLOBAL MAXIMUM DISPLACEMENTS [mm]` is the source of every dimensional value in the tables below.

| Load | First column | Second column | Third column |
|---|---|---|---|
| Bending | `ux_max` (maximum signed ux) | `\|uy\|_max` (maximum absolute uy) | `uz_max` (maximum signed uz) |
| Torsion | `\|ux\|_max` (maximum absolute ux) | `\|uy\|_max` (maximum absolute uy) | `uz_max` (maximum signed uz) |

The suffix `eq1` denotes the solution obtained with one KKT equilibration iteration; `eq3` denotes three iterations. Equilibration is numerical matrix scaling, not a change to the physical model.

### 3.3 Comparison of TXT reports

[compare_displacement_tables.py](../compare_displacement_tables.py) reads the global displacement table in the two reports. It checks that both are dimensional and that their three column labels match. It does not read the NPZ field or apply another normalization.

Two separate criteria are adopted in this benchmark:

**Longitudinal refinement.** Let U2 and U3 be one of the three reported extrema with E2 and E3. The relative change is

```math
\Delta = 100\frac{|U_3-U_2|}{|U_2|}
```

The criterion is Δ < 0.1% for each of the three quantities.

**Comparison with FEM3D.** Let UC be the CSF–CUF extremum and UF the corresponding FEM3D extremum. The signed relative difference is

```math
\varepsilon=100\frac{U_C-U_F}{U_F}
```

The criterion is |ε| < 5% for every quantity. The 5% value is adopted for this study; it is not a tolerance prescribed by Carrera and Giunta. The criteria apply only to the reported displacement extrema, not to stresses or the complete displacement field.

The FEM3D reference reports must be generated using the commands in [FEM3D_reproducibility.md](FEM3D_reproducibility.md). The PV and TV reference mesh is 320 × 8 × 8 (107,520 H8 elements), selected after axial mesh refinement with the transverse resolution fixed.

## 4. PC - validation against Carrera–Giunta

Run the constant geometry and material problems using [bending_PC.yaml](../cases/bending_PC.yaml) and [torsion_PC.yaml](../cases/torsion_PC.yaml).

For the literature comparison, use [carrera_post.py](../../../src/csf/cuf/adapters/output/carrera_post.py) as the output adapter in these two cases:

```yaml
output:
  adapter: csf.cuf.adapters.output.carrera_post
```

If the PC cases currently select the dimensional adapter, change only the adapter entry for this comparison, retaining the existing output directory and numerical configuration. Use the three equilibration iterations configured for the reference comparison.

```bash
time csf-cuf cases/bending_PC.yaml
cat output/PC/bending/table9_style_eq3.txt

time csf-cuf cases/torsion_PC.yaml
cat output/PC/torsion/table10_style_eq3.txt
```

Read the row under `GLOBAL MAXIMUM DISPLACEMENTS - PAPER FORMAT`. These values are dimensionless and scaled as in Tables 9 and 10 of the reference paper.

| Load / CUF order | CSF–CUF report | Carrera–Giunta CUF values |
|---|---|---|
| Bending N18 | 4.050879, 3.039452, 8.745212 | 4.051, 3.040, 8.745 |
| Torsion N21 | 2.291586, 4.936618, 4.672079 | 2.293, 4.939, 4.675 |

The three numbers in each row are in the order of the corresponding paper table. They are not displacements in mm. Never pass these reports to the dimensional comparison script.

For dimensional PC reports, the same saved solutions can be post-processed without solving again:

```bash
python -m csf.cuf.adapters.output.displacement_post \
  output/PC/bending/bending_PC_eq3.cuf.npz \
  --model models/double_t_PC.yaml --problem problem/bending_PC.yaml \
  --samples 201 --output output/PC/bending/displacement_eq3.txt

python -m csf.cuf.adapters.output.displacement_post \
  output/PC/torsion/torsion_PC_eq3.cuf.npz \
  --model models/double_t_PC.yaml --problem problem/torsion_PC.yaml \
  --samples 201 --output output/PC/torsion/displacement_eq3.txt
```

## 5. PV and TV - longitudinal approximation

For all cases in this section, the output adapter must be `displacement_post`. The following tables identify the case files and corresponding report selections. E2 and E3 use one equilibration for the selected comparison; if a case is configured to perform additional iterations, the comparison still reads EQ1.

### 5.1 PV - material variation at constant geometry

Compare the one-element nodal Navier approximation with two degree-six Lagrange elements, at fixed transverse order and physical problem. The [PV longitudinal approximation study](PV_longitudinal_basis.md) also compares the sampled displacement profiles.

| Case | Input YAML | Output report |
|---|---|---|
| bending Navier | [bending_PV.yaml](../cases/bending_PV.yaml) | [TXT](../output/PV/bending/displacement_eq3.txt) |
| torsion Navier | [torsion_PV.yaml](../cases/torsion_PV.yaml) | [TXT](../output/PV/torsion/displacement_eq3.txt) |
| bending E2 P6 | [bending_PV_N18_E2_P6.yaml](../cases/longitudinal_FE/bending_PV_N18_E2_P6.yaml) | [TXT](../output/PV/longitudinal_FE/bending_N18_E2_P6/displacement_eq1.txt) |
| torsion E2 P6 | [torsion_PV_N21_E2_P6.yaml](../cases/longitudinal_FE/torsion_PV_N21_E2_P6.yaml) | [TXT](../output/PV/longitudinal_FE/torsion_N21_E2_P6/displacement_eq1.txt) |

**Execute bending and torsion, and read each generated report:**

```bash
time csf-cuf cases/bending_PV.yaml
cat output/PV/bending/displacement_eq3.txt

time csf-cuf cases/torsion_PV.yaml
cat output/PV/torsion/displacement_eq3.txt

time csf-cuf cases/longitudinal_FE/bending_PV_N18_E2_P6.yaml
cat output/PV/longitudinal_FE/bending_N18_E2_P6/displacement_eq1.txt

time csf-cuf cases/longitudinal_FE/torsion_PV_N21_E2_P6.yaml
cat output/PV/longitudinal_FE/torsion_N21_E2_P6/displacement_eq1.txt
```

### 5.2 TV - effect of transverse order with the Navier basis

The two bending cases differ in transverse Maclaurin order only (N18 and N20). This study checks whether increasing the transverse resolution reduces the discrepancy with FEM3D before changing the longitudinal approximation.

| Case | Input YAML | Output report |
|---|---|---|
| bending Navier N18 | [bending_TV.yaml](../cases/bending_TV.yaml) | [TXT](../output/TV/bending/displacement_eq3.txt) |
| bending Navier N20 | [bending_TV_N20.yaml](../cases/bending_TV_N20.yaml) | [TXT](../output/TV/bending_N20/displacement_eq3.txt) |

```bash
time csf-cuf cases/bending_TV.yaml
cat output/TV/bending/displacement_eq3.txt

time csf-cuf cases/bending_TV_N20.yaml
cat output/TV/bending_N20/displacement_eq3.txt
```

### 5.3 TV - Lagrange approximation and longitudinal refinement

Use two degree-six longitudinal elements, then three, at fixed transverse order. The physical inputs are unchanged.

| Case | Input YAML | Output report |
|---|---|---|
| bending E2 P6 | [bending_TV_N18_E2_P6.yaml](../cases/longitudinal_FE/bending_TV_N18_E2_P6.yaml) | [TXT](../output/TV/longitudinal_FE/bending_N18_E2_P6/displacement_eq1.txt) |
| bending E3 P6 | [bending_TV_N18_E3_P6.yaml](../cases/longitudinal_FE/bending_TV_N18_E3_P6.yaml) | [TXT](../output/TV/longitudinal_FE/bending_N18_E3_P6/displacement_eq1.txt) |
| torsion E2 P6 | [torsion_TV_N21_E2_P6.yaml](../cases/longitudinal_FE/torsion_TV_N21_E2_P6.yaml) | [TXT](../output/TV/longitudinal_FE/torsion_N21_E2_P6/displacement_eq1.txt) |
| torsion E3 P6 | [torsion_TV_N21_E3_P6.yaml](../cases/longitudinal_FE/torsion_TV_N21_E3_P6.yaml) | [TXT](../output/TV/longitudinal_FE/torsion_N21_E3_P6/displacement_eq1.txt) |

```bash
time csf-cuf cases/longitudinal_FE/bending_TV_N18_E2_P6.yaml
cat output/TV/longitudinal_FE/bending_N18_E2_P6/displacement_eq1.txt

time csf-cuf cases/longitudinal_FE/bending_TV_N18_E3_P6.yaml
cat output/TV/longitudinal_FE/bending_N18_E3_P6/displacement_eq1.txt

time csf-cuf cases/longitudinal_FE/torsion_TV_N21_E2_P6.yaml
cat output/TV/longitudinal_FE/torsion_N21_E2_P6/displacement_eq1.txt

time csf-cuf cases/longitudinal_FE/torsion_TV_N21_E3_P6.yaml
cat output/TV/longitudinal_FE/torsion_N21_E3_P6/displacement_eq1.txt
```


## 6. Numerical results

### 6.1 Direct extraction of displacement extrema

For example, after running TV bending E2 P6, the output of

```bash
cat output/TV/longitudinal_FE/bending_N18_E2_P6/displacement_eq1.txt
```

contains:

```text
GLOBAL MAXIMUM DISPLACEMENTS [mm]
model                    ux_max           |uy|_max             uz_max
CSF-CUF         1.093292900e+00    8.057293726e-03    2.128312845e-01
```

The three numeric entries are copied directly into the TV bending E2 P6 row below. All rows identify the exact input TXT, including the equilibration suffix. The comparison script in the following sections reads these same entries automatically.

#### Bending - global displacement extrema [mm]

| Model / approximation | Report | ux_max | \|uy\|_max | uz_max |
|---|---|---:|---:|---:|
| PV Navier | [TXT](../output/PV/bending/displacement_eq3.txt) | 8.227142718e-1 | 6.577604687e-3 | 1.831437215e-1 |
| PV E2 P6 | [TXT](../output/PV/longitudinal_FE/bending_N18_E2_P6/displacement_eq1.txt) | 8.256030302e-1 | 6.784759161e-3 | 1.848961263e-1 |
| PV FEM3D | [TXT](../output/PV/fem_bending/320_8_8/displacement.txt) | 8.265480527e-1 | 6.874696133e-3 | 1.848110668e-1 |
| TV Navier N18 | [TXT](../output/TV/bending/displacement_eq3.txt) | 1.069662447 | 7.599817344e-3 | 2.211802241e-1 |
| TV Navier N20 | [TXT](../output/TV/bending_N20/displacement_eq3.txt) | 1.069969215 | 7.608342129e-3 | 2.212056783e-1 |
| TV E2 P6 | [TXT](../output/TV/longitudinal_FE/bending_N18_E2_P6/displacement_eq1.txt) | 1.093292900 | 8.057293726e-3 | 2.128312845e-1 |
| TV E3 P6 | [TXT](../output/TV/longitudinal_FE/bending_N18_E3_P6/displacement_eq1.txt) | 1.093304230 | 8.058517773e-3 | 2.128312659e-1 |
| TV FEM3D | [TXT](../output/TV/fem_bending/320_8_8/displacement.txt) | 1.094585785 | 8.135913688e-3 | 2.128107558e-1 |

#### Torsion - global displacement extrema [mm]

| Model / approximation | Report | \|ux\|_max | \|uy\|_max | uz_max |
|---|---|---:|---:|---:|
| PV Navier | [TXT](../output/PV/torsion/displacement_eq3.txt) | 6.784205265e-3 | 1.572791943e-2 | 1.495919672e-3 |
| PV E2 P6 | [TXT](../output/PV/longitudinal_FE/torsion_N21_E2_P6/displacement_eq1.txt) | 6.874492435e-3 | 1.587194726e-2 | 1.434733629e-3 |
| PV FEM3D | [TXT](../output/PV/fem_torsion/320_8_8/displacement.txt) | 7.013269604e-3 | 1.630937883e-2 | 1.495289670e-3 |
| TV E2 P6 | [TXT](../output/TV/longitudinal_FE/torsion_N21_E2_P6/displacement_eq1.txt) | 7.368171721e-3 | 1.542539969e-2 | 1.428781210e-3 |
| TV E3 P6 | [TXT](../output/TV/longitudinal_FE/torsion_N21_E3_P6/displacement_eq1.txt) | 7.368136537e-3 | 1.542533888e-2 | 1.428653069e-3 |
| TV FEM3D | [TXT](../output/TV/fem_torsion/320_8_8/displacement.txt) | 7.540077469e-3 | 1.588045402e-2 | 1.488166377e-3 |

### 6.2 TV longitudinal refinement (E2 → E3)

Read the E2 report as the reference and the E3 report as the refined solution. The script applies the relative change formula of Section 3.3 and writes the source values, all three percentages and PASS/FAIL to Markdown. The output files are under the corresponding model directory.

**Bending**

```bash
python compare_displacement_tables.py refinement \
  output/TV/longitudinal_FE/bending_N18_E2_P6/displacement_eq1.txt \
  output/TV/longitudinal_FE/bending_N18_E3_P6/displacement_eq1.txt \
  | tee output/TV/bending_refinement_comparison.md
```

| Report comparison | ux_max | \|uy\|_max | uz_max | Result |
|---|---:|---:|---:|---|
| E2 → E3 [%] | 0.001036319 | 0.015191788 | 0.000008739 | PASS |

**Torsion**

```bash
python compare_displacement_tables.py refinement \
  output/TV/longitudinal_FE/torsion_N21_E2_P6/displacement_eq1.txt \
  output/TV/longitudinal_FE/torsion_N21_E3_P6/displacement_eq1.txt \
  | tee output/TV/torsion_refinement_comparison.md
```

| Report comparison | \|ux\|_max | \|uy\|_max | uz_max | Result |
|---|---:|---:|---:|---|
| E2 → E3 [%] | 0.000477513 | 0.000394220 | 0.008968553 | PASS |

All three variations are below 0.1% for both TV problems. Select E2 P6. This is a longitudinal refinement check at fixed transverse order, not a proof of convergence in all discretization parameters. The same E2 P6 configuration is adopted for PV on the basis of the FEM3D comparison and the sampled profile errors; a separate PV E2 → E3 test is not included in the documented results.

### 6.3 Dimensional comparison with FEM3D

The first argument after `fem` is the FEM3D TXT reference; each remaining TXT is a CSF–CUF solution. The script computes 100 × (CUF − FEM3D) / FEM3D for every component and applies the 5% criterion to the absolute differences. No normalized values enter this calculation.

Generate the FEM3D reports first using [FEM3D_reproducibility.md](FEM3D_reproducibility.md). Execute the comparisons below from the benchmark root.

**PV bending**

```bash
python compare_displacement_tables.py fem \
  output/PV/fem_bending/320_8_8/displacement.txt \
  output/PV/bending/displacement_eq3.txt \
  output/PV/longitudinal_FE/bending_N18_E2_P6/displacement_eq1.txt \
  | tee output/PV/bending_fem_comparison.md
```

| CSF–CUF approximation | ux_max | \|uy\|_max | uz_max | Result |
|---|---:|---:|---:|---|
| Navier [%] | -0.464 | -4.322 | -0.902 | PASS |
| E2 P6 [%] | -0.114 | -1.308 | +0.046 | PASS |

**PV torsion**

```bash
python compare_displacement_tables.py fem \
  output/PV/fem_torsion/320_8_8/displacement.txt \
  output/PV/torsion/displacement_eq3.txt \
  output/PV/longitudinal_FE/torsion_N21_E2_P6/displacement_eq1.txt \
  | tee output/PV/torsion_fem_comparison.md
```

| CSF–CUF approximation | \|ux\|_max | \|uy\|_max | uz_max | Result |
|---|---:|---:|---:|---|
| Navier [%] | -3.266 | -3.565 | +0.042 | PASS |
| E2 P6 [%] | -1.979 | -2.682 | -4.050 | PASS |

**TV bending**

```bash
python compare_displacement_tables.py fem \
  output/TV/fem_bending/320_8_8/displacement.txt \
  output/TV/bending/displacement_eq3.txt \
  output/TV/bending_N20/displacement_eq3.txt \
  output/TV/longitudinal_FE/bending_N18_E2_P6/displacement_eq1.txt \
  | tee output/TV/bending_fem_comparison.md
```

| CSF–CUF approximation | ux_max | \|uy\|_max | uz_max | Result |
|---|---:|---:|---:|---|
| Navier N18 [%] | -2.277 | -6.589 | +3.933 | FAIL |
| Navier N20 [%] | -2.249 | -6.484 | +3.945 | FAIL |
| E2 P6 [%] | -0.118 | -0.966 | +0.010 | PASS |

**TV torsion**

```bash
python compare_displacement_tables.py fem \
  output/TV/fem_torsion/320_8_8/displacement.txt \
  output/TV/longitudinal_FE/torsion_N21_E2_P6/displacement_eq1.txt \
  | tee output/TV/torsion_fem_comparison.md
```

| CSF–CUF approximation | \|ux\|_max | \|uy\|_max | uz_max | Result |
|---|---:|---:|---:|---|
| E2 P6 [%] | -2.280 | -2.865 | -3.990 | PASS |

For TV bending, increasing N18 to N20 with the Navier basis changes the agreement little, whereas the E2 P6 Lagrange approximation improves it. For PV, the E2 P6 configuration also improves sampled displacement profiles for both loads (see [PV longitudinal approximation study](PV_longitudinal_basis.md)). In PV torsion, the Lagrange maximum longitudinal displacement is less close to FEM3D than the corresponding Navier maximum, despite the improved sampled profile error.

The selected PV and TV E2 P6 configurations meet the 5% comparison criterion for all three global displacement quantities.

### 6.4 Selected numerical configurations

| Model | Bending case | Torsion case | Longitudinal approximation | Report |
|---|---|---|---|---|
| PC | [N18](../cases/bending_PC.yaml) | [N21](../cases/torsion_PC.yaml) | One nodal Navier element, order 2 | EQ3 |
| PV | [N18](../cases/longitudinal_FE/bending_PV_N18_E2_P6.yaml) | [N21](../cases/longitudinal_FE/torsion_PV_N21_E2_P6.yaml) | Two Lagrange elements, degree 6 | EQ1 |
| TV | [N18](../cases/longitudinal_FE/bending_TV_N18_E2_P6.yaml) | [N21](../cases/longitudinal_FE/torsion_TV_N21_E2_P6.yaml) | Two Lagrange elements, degree 6 | EQ1 |

For comparisons of longitudinal displacement profiles rather than global maxima, use the separate plotting workflow described in [PV longitudinal approximation study](PV_longitudinal_basis.md) and the [benchmark overview](../README.md).

## 7. Timing and numerical diagnostics

The measured elapsed wall times from shell `time` are reported in seconds. FEM3D uses 320 × 8 × 8 in all rows.

| Model / load | CSF–CUF E2 P6, one equilibration [s] | FEM3D [s] | FEM3D / CSF–CUF |
|---|---:|---:|---:|
| PV bending | 51.791 | 769.079 | 14.85 |
| PV torsion | 77.350 | 752.496 | 9.73 |
| TV bending | Not measured | 782.448 | - |
| TV torsion | 78.521 | 985.202 | 12.55 |

The TV bending E2 run with three equilibrations reported 82.221 s internal solver elapsed time; this is not a shell wall-time measurement for the selected one-equilibration configuration. To obtain the comparable wall time, execute the E2 P6 bending case with `solver.equilibration.iterations: [1]` and record `real`. PC CSF–CUF wall times are not available in the results used here.

Additional measurements: TV bending Navier N18 50.162 s, Navier N20 53.182 s; TV bending E3 with three equilibrations 103.531 s; TV torsion E3 with one equilibration 104.585 s.

The primary displacement DOF counts for Lagrange E2 P6 are 7,410 (bending) and 9,867 (torsion), before Lagrange multipliers. FEM3D has 122,943 nodes and 368,829 primary displacement DOFs before constraints.

The PV torsion E2 KKT matrix emitted a reciprocal-condition estimate of 1.93e−19; TV torsion E2 and E3 emitted 8.49e−19 and 6.97e−19. Retain the conditioning warnings. Small algebraic residuals alone do not establish forward accuracy. The reference FEM3D mesh was refined longitudinally at fixed transverse resolution; independent transverse convergence has not been established.

Record hardware, thread settings, solver versions and equilibration settings when repeating timing measurements; the ratios above describe the observed runs, not controlled hardware-independent speedups.
