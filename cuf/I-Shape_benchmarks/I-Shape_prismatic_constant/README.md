# DRAFT

# Prismatic I-section, 15-domain L9 - reproducibility of the CSF–CUF / FEM3D comparison

**Benchmark:** constant-section, homogeneous I-beam under half-wave bending and torsion (Carrera–Giunta, Tables 9 and 10, `l/a = 10`)  
**Primary CSF–CUF cases:** `cases/case_bending.yaml` and `cases/case_torsion.yaml`  
**Reference FEM3D:** **previously computed** OpenSees `stdBrick` H8 checkpoints: bending `B2` and torsion `T2`  
**Working directory:** `cuf/I-Shape_benchmarks/I-Shape_prismatic_constant`  
**Units:** mm, N, MPa  

> **Reproducibility prerequisite - read before running:** the OpenSees FEM3D solution **must already have been calculated** during the independent mesh-convergence campaign. This guide **does not execute FEM3D**. It reads the saved `solution.npz` checkpoints and compares their physical displacement maxima with the corresponding CSF–CUF solutions. In particular, do not substitute the *tapered* `results/reproduction/fem_torsion/T2/solution.npz`: it is a different physical problem.

## 1. Scientific reference and scope

The physical benchmark is taken from:

**Erasmo Carrera and Gaetano Giunta**, “**Refined Beam Theories Based on a Unified Formulation**,” *International Journal of Applied Mechanics*, **2**(1), 117–143 (2010), DOI: [10.1142/S1758825110000500](https://doi.org/10.1142/S1758825110000500). Manuscript received **20 April 2009**; accepted **19 August 2009**.

Original author affiliations:

- **Erasmo Carrera:** Aeronautic and Space Engineering Department, Politecnico di Torino, 24 Corso Duca degli Abruzzi, 10129 Turin, Italy.
- **Gaetano Giunta:** Advanced Materials and Structures Department, Centre de Recherche Public Henri Tudor, 29 Avenue John F. Kennedy, L-1855 Luxembourg-Kirchberg, Luxembourg.

The pertinent source is the I-shaped cross-section benchmark, together with the original **Table 9** (bending) and **Table 10** (torsion). Those published tables are the reference for the normalized displacement quantities; the present 15-domain L9 model is an independent discretization of the same physical benchmark.

The controlled numerical changes relative to the paper are summarized here:

| Feature | Carrera–Giunta reference | Present CSF–CUF L9 application |
|---|---|---|
| Physical I-shaped section | Constant, with the specified `a/b`, `s1/a`, `s2/a` | **Unchanged** |
| Material and span | Homogeneous isotropic solid; `l/a = 10` | **Unchanged** |
| Cross-sectional description | Three rectangular physical regions | Fifteen CSF numerical domains (6 upper, 3 web, 6 lower) |
| Transverse kinematics | Global `N`-order Maclaurin polynomial | Local nine-node Lagrange (`L9`) field per domain |
| Axial solution | Navier-type closed-form solution | Longitudinal Lagrange finite elements (`e=12`, `p=10` for torsion) |
| Independent comparison | Original paper's FEM3D reference | Existing OpenSees H8 checkpoint, selected after a separate convergence study |

The goal here is **not** to reproduce the original high-order Maclaurin calculation with the same transverse expansion. That comparison is documented in the Carrera–Giunta benchmark series. The present experiment **holds the physical I-section, material, and load case fixed** and **replaces the global Maclaurin transverse kinematics by a 15-domain local Lagrange L9 representation**. A separate, precomputed three-dimensional H8 model provides a numerical reference.

## 2. What is physically unchanged?

In the original paper the I-section geometry satisfies

$$
\frac{a}{b}=\frac32,\qquad \frac{s_1}{a}=\frac14,\qquad
\frac{s_2}{a}=\frac14,\qquad \frac{l}{a}=10.
$$

For this repository's dimensional version:

| Physical quantity | Value | Meaning |
|---|---:|---|
| `l` | 1000 mm | Beam length |
| `a` | 100 mm | Clear web height |
| `b` | 66.6667 mm | Full flange width |
| `s1` | 25 mm | Flange thickness |
| `s2` | 25 mm | Web thickness |
| `a + 2 s1` | 150 mm | Overall cross-sectional height |
| `E` | 71,700 MPa | Constant Young's modulus in web and flanges |
| `nu` | 0.3 | Constant Poisson ratio |

The CSF section is **prismatic**: the polygon coordinates and material properties do not depend on the longitudinal coordinate. Specifically, the total height remains 150 mm from the first end to the last; there is **no taper and no graded material** in this experiment.

The solver coordinates are `(x,y,z)`, where **`x` is the beam axis**, `y` is the flange-width direction and `z` is the section-height direction. Thus the physical section occupies approximately `-b/2 <= y <= b/2` and `-75 <= z <= +75` mm, with the web between `z = -50` and `z = +50` mm and web width `25` mm. The paper instead calls the beam-axis coordinate `z`; coordinate labels must therefore be converted before comparison (§7).

### Text figure 1 - fixed physical section, not to scale

```text
                      solver z (section height)
                                ^
                +-------------------------------+   z = +75 mm
                |         TOP FLANGE            |   thickness s1 = 25
                +--------+------------+---------+   z = +50 mm
                         |            |
                         |            |
                         |    WEB     |                    clear height a = 100
                         |            |                    web width s2 = 25
                         |            |
                +--------+------------+----------+   z = -50 mm
                |        BOTTOM FLANGE           |   thickness s1 = 25
                +--------------------------------+   z = -75 mm
       y = -b/2                                       y = +b/2
                <--------- b = 66.6667 mm ------->

     The same section exists at x = 0 and x = l = 1000 mm.
```

This figure identifies **physical regions**. It is not a finite-element or L9 diagram: splitting a physical region into several polygons must not change its exterior boundary or material.

## 3. What changes in CSF–CUF? Three regions versus fifteen L9 domains

The distinction is between **physical geometry** and **numerical approximation**:

1. **Original Carrera–Giunta model:** the I-shaped material section can be represented as the union of **three rectangles** (upper flange, web, lower flange). The displacement field is approximated across the section by a **global Maclaurin polynomial expansion** of order `N`; a Navier-type closed-form solution is used longitudinally.
2. **CSF geometric model:** the *same* I-shaped physical area is described by a collection of CSF polygons. Interfaces are internal: they do not represent gaps, joints, or changes of material.
3. **Present L9 approximation:** the section is partitioned into **15 non-overlapping Q4 geometric domains**: **six in the upper flange, three in the web, and six in the lower flange**. Each domain carries a local **nine-node Lagrange (`lagrangeL9`) transverse approximation**, with an isoparametric Q4 geometry description and shared kinematic connectivity at interfaces.

### Text figure 2 - actual 15-domain sectional subdivision (not to scale)

The following text figure follows the **z-levels and polygon groups** in
[`model_cuf_prism_p15.yaml`](../I-Shape_convergence_study/models/model_cuf_prism_p15.yaml).
It shows three columns across each flange, two strips through its thickness,
and three vertical cells through the web. For readability, abbreviated names
are used; consult the YAML for exact polygon names and vertex order.

```text
                     y = -33.333        -12.5         +12.5       +33.333 mm
 z = +75       +------------------+-------------+------------------+
               | top_left         | top_center  | top_right        |  3 domains
 z = +62.5     +------------------+-------------+------------------+
               | top_left_inner   | top_center_ | top_right_inner  |  3 domains
               |                  | inner       |                  |
 z = +50       +------------------+-------------+------------------+
                                  | web_top     |
 z = +16.667                      +-------------+
                                  | web_middle  |                    3 domains
 z = -16.667                      +-------------+
                                  | web_bottom  |
 z = -50       +------------------+-------------+------------------+
               | bottom_left_     | bottom_     | bottom_right_    |  3 domains
               | inner            | center_inner| inner            |
 z = -62.5     +------------------+-------------+------------------+
               | bottom_left      | bottom_     | bottom_right     |  3 domains
               |                  | center      |                  |
 z = -75       +------------------+-------------+------------------+

                      6 top + 3 web + 6 bottom = 15 domains
```

The **external I-shaped boundary** and material remain unchanged when the
three physical regions are subdivided. The figure is a textual schematic,
not a replacement for the polygon coordinates in the YAML. In particular,
the interface lines are numerical-domain boundaries, not physical joints.

### Text figure 3 - one local L9 element

```text
               eta = +1
            o-----o-----o
            |           |
            o     o     o        9 Lagrange interpolation points
            |           |        Q4 geometry: four corner vertices
            o-----o-----o
               eta = -1
            xi=-1    xi=+1
```

At each local L9 point the three displacement components are unknowns of the **assembled CUF algebraic system**; they are **not obtained by sampling or fitting an already solved displacement field**. The transverse field is assembled from local shape functions and the longitudinal finite-element interpolation; interface degrees of freedom are coupled to give a continuous displacement approximation across adjacent domains.

**The change from three physical rectangles to fifteen numerical domains is not a change of physical section.** It is a change of transverse trial space. The passage from an earlier nine-domain L9 subdivision to fifteen domains similarly refines the transverse approximation without altering the exterior section outline, loads, or material.

## 4. Physical loading and boundary conditions

This README focuses on the **torsion** case of Fig. 9(b)/Table 10. The physical problem is defined by the repository's *problem YAML and adapter*, not reconstructed from a separate ad hoc force formula in the post-processor:

- Two longitudinal line-load contributions, of opposite sign, produce a **torsional resultant moment** with approximately zero resultant vertical force.
- The loading follows the half-wave longitudinal law represented in the existing torsion problem adapter.
- The ends have transverse supports, with the longitudinal rigid-translation gauge treated consistently in the CSF–CUF and FEM3D descriptions.
- The source model is homogeneous and prismatic; the load and supports must be the same in both discretizations.

The repository YAML and its referenced problem/model files are the **authoritative inputs** for the exact load intensity, application lines, and constraint definitions. Do not copy load magnitudes from the FEM3D output into the YAML; both solvers obtain the physical data through CSF–CUF interfaces.

For bending, the companion problem uses the relevant half-wave surface load and Table 9 normalization, rather than the torsional line-pair load.

## 5. Converged inputs and `I-Shape_convergence_study` selected discretizations

The working checkout contains two related locations with different roles. Relative paths in this table are defined **from `I-Shape_prismatic_constant/`**; files already observed in your local working copy must still be committed before they become GitHub links:

| Location / input | Purpose |
|---|---|
| [`I-Shape_prismatic_constant/cases/case_torsion.yaml`](cases/case_torsion.yaml) | Existing **production CSF–CUF torsion** input in this working directory. |
| [`I-Shape_prismatic_constant/cases/case_bending.yaml`](cases/case_bending.yaml) | Companion prismatic bending case. |
| [`I-Shape_convergence_study/models/model_cuf_prism_p15.yaml`](../I-Shape_convergence_study/models/model_cuf_prism_p15.yaml) | Physical 15-domain prismatic CSF model used by the recorded FEM3D reference. |
| [`I-Shape_convergence_study/problems/torsion_prism_problem.yaml`](../I-Shape_convergence_study/problems/torsion_prism_problem.yaml) | Torsional half-wave physical problem of the recorded FEM3D checkpoint. |
| [`I-Shape_convergence_study/problems/bending_prism_problem.yaml`](../I-Shape_convergence_study/problems/bending_prism_problem.yaml) | Bending half-wave physical problem of the recorded FEM3D checkpoint. |
| [`I-Shape_convergence_study/cases/prismatic_torsion_12_10.yaml`](../I-Shape_convergence_study/cases/prismatic_torsion_12_10.yaml) | Previously verified CSF–CUF longitudinal configuration for torsion. |
| [`I-Shape_convergence_study/cases/prismatic_bending_5_8.yaml`](../I-Shape_convergence_study/cases/prismatic_bending_5_8.yaml) | Previously verified longitudinal configuration for bending. |
| [`I-Shape_convergence_study/fem_driver.py`](../I-Shape_convergence_study/fem_driver.py) | Driver **already used** to produce the H8 FEM3D solution; **not executed in this README**. |
| [`cuf/I-Shape_benchmarks/tools/fem_carrera_tables.py`](../tools/fem_carrera_tables.py) | Post-processor reading a **precomputed** OpenSees checkpoint. |

Selected longitudinal CSF–CUF settings (from the separate convergence study):

| Physical problem | Longitudinal elements (`e`) | Longitudinal Lagrange order (`p`) | Transverse approximation |
|---|---:|---:|---|
| Bending | 5 | 8 | Fixed 15-domain L9 |
| Torsion | **12** | **10** | Fixed 15-domain L9 |

These are **longitudinal** discretization parameters. The `L9` label refers to the **transverse** nine-node basis and must not be confused with longitudinal polynomial order `p = 10`.

The longitudinal `h/p` tests were carried out separately, comparing the same **60 sampled displacement components** in each refinement. Both direct refinements of the selected torsion case `(12,10)` (toward `(13,10)` and `(12,11)`) satisfied the recorded 0.1% displacement stability tolerance. This guide uses the selected settings, **not an exploratory sweep**.

## 6. FEM3D reference already calculated - mandatory prerequisite

The **two prismatic OpenSees results must already exist**. Both refer to the same constant-section, 15-domain homogeneous geometry, but to their respective physical loading problems:

| Load case | Existing checkpoint (relative to this directory) | Problem YAML | H8 mesh | Nodes |
|---|---|---|---|---:|
| **Bending (Table 9), B2** | `../I-Shape_convergence_study/results/reproduction/fem_prismatic/bending/B2/solution.npz` | `bending_prism_problem.yaml` | `nx=320, nu=4, nv=4` (76,800 elements) | 92,769 |
| **Torsion (Table 10), T2** | `../I-Shape_convergence_study/results/reproduction/fem_prismatic/torsion/T2/solution.npz` | `torsion_prism_problem.yaml` | `nx=80, nu=8, nv=8` (76,800 elements) | 85,617 |

Each reference uses OpenSees eight-node `stdBrick` H8 elements and has recorded checkpoint status `solved_opensees`. The geometric source for both is `model_cuf_prism_p15.yaml`.

**Selection was downstream of a FEM3D convergence campaign.** For torsion, the recorded study compared T1 (`60×8×8`), T2 (`80×8×8`), and T3 (`80×10×10`), adopting **T2** at a 0.2% tolerance on the *mid-span twist observable*. The changes were 0.110993% (T1→T2) and 0.154060% (T2→T3). This selected observable and tolerance must not be misrepresented as a 0.2% convergence proof for **every** individual Table 10 displacement maximum.

Do **not** run `fem_driver.py`, `run_all_convergence.sh`, or any other OpenSees solve just to regenerate the Table 9 or Table 10 reports. The post-processing steps below read the previously calculated B2 and T2 checkpoints only.

## 7. Solver coordinates and normalization

The source paper uses `(x_paper, y_paper)` across the section and `z_paper` along the beam. In this implementation, `x_solver` is longitudinal and `(y_solver,z_solver)` are transverse. The post-processing follows the established displacement-component conversion:

```math
\begin{aligned}
u_{x,\mathrm{paper}} &= -u_{z,\mathrm{solver}} \\
u_{y,\mathrm{paper}} &= u_{y,\mathrm{solver}} \\
u_{z,\mathrm{paper}} &= u_{x,\mathrm{solver}}
\end{aligned}
```

Here the three expressions are **displacement components**, not a change to the physical solution. **The sign of the first component must be retained**: the torsion Table 10 report uses `max_abs` for the first two components, but the bending Table 9 report uses the **signed `max`** for the first component, as defined in the output adapter. The report criteria are not interchangeable.

The output adapter uses the **same paper-style nondimensionalization for CUF and FEM3D**. For torsion, it first applies the common displacement factor

$$
F_T=\frac{\pi^4}{12}\,\frac{a^3 b}{l^4}\,\frac{E}{P_T},
\qquad
\mathbf u^*_{\rm paper}=F_T\mathbf u_{\rm paper},
$$

where `P_T` denotes the torsional load-amplitude parameter defined in the physical problem YAML. The reported Table 10 columns are

```math
10\max|u_x^*|,\qquad
10\max|u_y^*|,\qquad
10^2\max u_z^*
```

These are **three different component-wise global extrema**, not necessarily values of the three components at a single point. In Table 10 the first two criteria are `max_abs` and the third is signed `max`. The bending (Table 9) adapter instead uses its own surface-load factor and multipliers `10`, `10^3`, `10^2`, with the criteria **signed `max` for the first component, `max_abs` for the second, and signed `max` for the third**.

For FEM3D H8, `fem_carrera_tables.py` searches the calculated **nodal** displacement values; for an isoparametric trilinear H8 component, a global component extremum is attained at a node. For CSF–CUF, `carrera_post.py` searches the **reconstructed continuous displacement field** on the CSF section, using the available polynomial-extrema or numerical search path.

## 8. Reproduction commands (no FEM3D rerun)

Activate the repository's existing Python environment, then enter the benchmark directory **from the repository root**:

```bash
cd cuf/I-Shape_benchmarks/I-Shape_prismatic_constant
```

### Step 1 - check that both already-computed FEM3D checkpoints exist

```bash
test -s ../I-Shape_convergence_study/results/reproduction/fem_prismatic/bending/B2/solution.npz
test -s ../I-Shape_convergence_study/results/reproduction/fem_prismatic/torsion/T2/solution.npz
```

Both commands return zero exit status without printing output if the files exist and are nonempty. The saved OpenSees status and provenance are checked when the post-processor reads each NPZ. **Do not substitute** `results/reproduction/fem_torsion/T2/solution.npz`: that separate checkpoint refers to the tapered case.

### Step 2 - reproduce the two CSF–CUF L9 solutions

Run from `I-Shape_prismatic_constant/`:

```bash
time csf-cuf cases/case_bending.yaml
time csf-cuf cases/case_torsion.yaml
```

The Table 9 and Table 10 results discussed below are the existing equilibrium-1 reports:

```text
output/prismatic_bending_5_8/table9_style_eq1.txt
cat output/prismatic_bending_5_8/table9_style_eq1.txt
TABLE 9 - CSF-CUF
=================

GLOBAL MAXIMUM DISPLACEMENTS - PAPER FORMAT
-------------------------------------------
model                10 |u_x*|         10^3 |u_y*|         10^2 u_z*
CSF-CUF               4.056744            3.082206          8.746262

LOCATIONS OF GLOBAL MAXIMA
---------------------------
component   criterion                x           y           z
ux          max                500.000     -33.333     -50.000
uy          max_abs            500.000     -33.333     -75.000
uz          max                  0.000      -0.000      75.000

COMMANDED SECTIONS
------------------
x/L = 0.000, 0.500

SECTION x/L = 0.000   x = 0.000
------------------------------------------------------
component   criterion      scaled displacement           y           z
ux          max                       0.000000      -2.439      56.509
uy          max_abs                   0.000000      24.735     -65.410
uz          max                       8.746262      -0.000      75.000

SECTION x/L = 0.500   x = 500.000
------------------------------------------------------
component   criterion      scaled displacement           y           z
ux          max                       4.056744     -33.333     -50.000
uy          max_abs                   3.082206     -33.333     -75.000
uz          max                       0.000000     -33.333     -50.000


output/prismatic_torsion_12_10/table10_style_eq1.txt

 cat output/prismatic_torsion_12_10/table10_style_eq1.txt
TABLE 10 - CSF-CUF
==================

GLOBAL MAXIMUM DISPLACEMENTS - PAPER FORMAT
-------------------------------------------
model                10 |u_x*|           10 |u_y*|         10^2 u_z*
CSF-CUF               2.335909            5.058391          4.804053

LOCATIONS OF GLOBAL MAXIMA
---------------------------
component   criterion                x           y           z
ux          max_abs            500.000      33.333     -75.000
uy          max_abs            500.000      33.333     -75.000
uz          max                  0.000      33.333     -50.000

COMMANDED SECTIONS
------------------
x/L = 0.000, 0.500

SECTION x/L = 0.000   x = 0.000
------------------------------------------------------
component   criterion      scaled displacement           y           z
ux          max_abs                   0.000000     -33.333      75.000
uy          max_abs                   0.000000      33.333     -75.000
uz          max                       4.804053      33.333     -50.000

SECTION x/L = 0.500   x = 500.000
------------------------------------------------------
component   criterion      scaled displacement           y           z
ux          max_abs                   2.335909      33.333     -75.000
uy          max_abs                   5.058391      33.333     -75.000
uz          max                       0.000000      33.333      50.000


```


```text
```




Both cases also produce their other configured equilibration variants (`eq2`, `eq3`). Those variants solve the same physical problem and are **not** transverse or longitudinal mesh refinements.

### Step 3 - post-process the saved FEM3D checkpoints (no OpenSees run)

**Table 9 - bending (B2):**

```bash
python3 ../tools/fem_carrera_tables.py \
  ../I-Shape_convergence_study/results/reproduction/fem_prismatic/bending/B2/solution.npz \
  --model ../I-Shape_convergence_study/models/model_cuf_prism_p15.yaml \
  --problem ../I-Shape_convergence_study/problems/bending_prism_problem.yaml \
  > output/prismatic_bending_5_8/fem3d_table9_B2.txt

cat output/prismatic_bending_5_8/fem3d_table9_B2.txt
```

**Table 10 - torsion (T2):**

```bash
python3 ../tools/fem_carrera_tables.py \
  ../I-Shape_convergence_study/results/reproduction/fem_prismatic/torsion/T2/solution.npz \
  --model ../I-Shape_convergence_study/models/model_cuf_prism_p15.yaml \
  --problem ../I-Shape_convergence_study/problems/torsion_prism_problem.yaml \
  > output/prismatic_torsion_12_10/fem3d_table10_T2.txt

cat output/prismatic_torsion_12_10/fem3d_table10_T2.txt
```

Both invocations deliberately use the **same argument structure**: saved FEM3D checkpoint, matching prismatic model YAML, matching physical problem YAML, and redirected text report. The `--model` and `--problem` arguments replace only the stored source-file paths used to calculate the Carrera normalizations and extrema criteria; the mesh and displacement arrays still come from the specified NPZ. The script checks `status=solved_opensees`, reads `nodes` and `displacement`, and does **not** assemble or solve any FEM3D system.

### Step 4 - compare maxima and locations

For bending, compare `output/prismatic_bending_5_8/table9_style_eq1.txt` with `output/prismatic_bending_5_8/fem3d_table9_B2.txt`. For torsion, compare `output/prismatic_torsion_12_10/table10_style_eq1.txt` with `output/prismatic_torsion_12_10/fem3d_table10_T2.txt`. Each pair uses the same physical geometry, matching load case, corresponding paper axes, and Table 9/10 normalization. The recorded values are presented next.

## 9. Recorded results: Table 10, constant prismatic case

| Quantity | Carrera–Giunta, Maclaurin N=21 | CSF–CUF, 15-domain L9 | FEM3D H8, T2 (80×8×8) | (CUF−FEM)/FEM |
|---|---:|---:|---:|---:|
| $10\max\lvert u_x^*\rvert$ | 2.293 | **2.335909** | **2.384319** | **−2.030%** |
| $10\max\lvert u_y^*\rvert$ | 4.939 | **5.058391** | **5.137635** | **−1.542%** |
| $10^2\max u_z^*$ | 4.675 | **4.804053** | **4.904300** | **−2.044%** |

These results use the **same prismatic geometry and constant material**, but two different transverse numerical approximations (global Maclaurin versus 15-domain L9) and an independently solved H8 reference. The three Carrera values are the published `N=21` row, not FEM3D values from the original publication. The displayed percentages refer to the **precomputed OpenSees T2** checkpoint, not a separately refined FEM result.

### Recorded maximum locations (solver coordinates, mm)

| Displacement criterion | CSF–CUF L9 | FEM3D H8 T2 |
|---|---|---|
| $\max\lvert u_x^*\rvert$ | (500.000, 33.333, −75.000) | (500.000, 33.333, −75.000) |
| $\max\lvert u_y^*\rvert$ | (500.000, 33.333, −75.000) | (500.000, 33.333, −75.000) |
| $\max u_z^*$ | (0.000, 33.333, −50.000) | (0.000, 33.333, −50.000) |





The reported coordinates **match exactly at the displayed precision** for this pair of output reports. Equivalent sign-reflected points on the symmetric section can be selected in other CUF equilibration reports; this is not, by itself, a change in the maximum displacement.

**Interpretation:** for each of the three displayed global maxima, the 15-domain L9 prediction falls between the high-order (`N=21`) Maclaurin value and the independently computed FEM3D T2 value. Relative to this FEM3D benchmark, its displacement maxima differ by about 1.5–2.1%. This comparison validates the *specified observables*; it does not by itself prove pointwise identity of all displacement, strain, or stress fields.

## 10. Companion bending case (Table 9)

The bending benchmark uses the same prismatic geometry and homogeneous material as the torsion benchmark. Unlike the torsion case, which uses two opposing longitudinal line loads, the bending case uses a half-wave surface load. Both CSF–CUF and FEM3D solve the same physical bending problem, and their displacement results are normalized according to Table 9 of Carrera–Giunta (2010). The selected CSF–CUF longitudinal discretization is `e=5, p=8`, and the separately computed FEM3D bending reference is:

```text
../I-Shape_convergence_study/results/reproduction/fem_prismatic/bending/B2/solution.npz
```

The recorded FEM3D B2 mesh is `nx=320, nu=4, nv=4`. Its selection also followed the separate FEM convergence campaign. The **complete, explicit bending commands** are given in §8, Step 3; no new OpenSees calculation is needed. The bending report applies Table 9 normalization, not the torsion-specific Table 10 normalization.

### Recorded Table 9 maxima - bending, prismatic constant section

The output in `output/prismatic_bending_5_8/table9_style_eq1.txt` and the
previously computed `B2/solution.npz` give:



| Normalized maximum | Carrera–Giunta, Maclaurin N=18 | CSF–CUF, 15-domain L9 | FEM3D H8, B2 (320×4×4) | (CUF−FEM)/FEM |
|---|---:|---:|---:|---:|
| $10\max u_x^*$ | 4.051 | 4.056744 | 4.055969 | +0.0191% |
| $10^3\max\lvert u_y^*\rvert$ | 3.040 | 3.082206 | 3.077655 | +0.1479% |
| $10^2\max u_z^*$ | 8.745 | 8.746262 | 8.743421 | +0.0325% |


The two independently computed displacement fields also locate corresponding
extrema at the same or symmetry-reflected points:


| Criterion | CSF–CUF L9 location (x,y,z), mm | FEM3D B2 location (x,y,z), mm |
|---|---|---|
| $\max u_x^*$ | (500, −33.333, −50) | (500, +33.333, −50) |
| $\max\lvert u_y^*\rvert$ | (500, −33.333, −75) | (500, −33.333, −75) |
| $\max u_z^*$ | (0, 0, +75) | (0, 0, +75) |

In the first row the y coordinates are mirror images on the symmetric I-section.
These are maxima of **different** components evaluated separately. The FEM
reference is the **already saved B2 checkpoint**, not a new OpenSees run.


## 11. Reproducibility boundaries and source of truth

- **Physical source:** Carrera–Giunta 2010, I-section geometry and loading types (§6.2; Figs. 1 and 9). The specific dimensional implementation is in the repository's CSF model/problem YAML files.
- **CUF source:** the original case YAML, its linked CSF geometry/material, the local transverse `lagrangeL9` basis, the selected longitudinal FE order and element count, and the reported equilibration variant.
- **FEM source:** the **existing** `solution.npz` from the prior OpenSees convergence-and-production workflow. The checkpoint includes the FEM mesh, applied loads, solved nodal displacements, and provenance paths.
- **Post-processing source:** `csf.cuf.adapters.output.carrera_post` for normalization and CUF extrema; `../tools/fem_carrera_tables.py` for H8 nodal extrema. The latter must exist in the working checkout; a public `main` URL was not confirmed during preparation.
- **Do not conflate scenarios:** prismatic/constant and tapered/variable-material cases can have the same number of CSF polygons but are **different physical models**.
- **Do not conflate discretizations:** Maclaurin order `N=21`, L9 transverse nodes, longitudinal FE order `p=10`, and FEM mesh `80×8×8` are **different quantities**.
- **Do not overstate convergence:** the previous h/p CUF study checks sampled displacement stability; the FEM3D study selected T2 using a specified twist observable. Neither check alone certifies convergence of every local stress or strain component.

This README is an **application-case reproducibility guide** for both bending and torsion. The full convergence campaign remains separately documented under `I-Shape_convergence_study`; no exploratory mesh sweeps or additional OpenSees solves are part of the commands above.
