# DRAFT

# Tapered I-section beam with variable material: model definition and reproducibility

This benchmark studies how the numerical description of a beam cross-section affects a structural solution. The same tapered I-section beam is represented using **9, 15, 30, 60, 90 or 120 cross-sectional domains**, and each representation is analysed under two different loads: bending and torsion.

This guide has two parts:

1. [What the models represent and why there are six of them](#part-1--what-the-models-represent).
2. [How to run the cases, individually or with one command](#part-2--how-to-reproduce-the-calculations).

**Location of this document:** `I-Shape_benchmarks/I-Shape_tapered_variable/README.md`. File links are relative to that location. Unless a step explicitly says otherwise, terminal commands start from the repository directory **`I-Shape_benchmarks/`**.

## Part 1 - What the models represent

### 1.1 Purpose of the study

An I-section consists of two horizontal **flanges** joined by a vertical **web**. In this benchmark, the distance between the flanges decreases along the beam. The material stiffness also changes: the web becomes less stiff towards the second end, whereas the flanges retain the same stiffness.

The purpose of the six models is to examine **cross-sectional refinement**: representing the same physical beam with progressively more, smaller cross-sectional regions. Each region is a quadrilateral, called a *domain* in the input files. Its continuation along the beam describes a portion of the three-dimensional member.

The number in `L9_120`, for example, means **120 cross-sectional domains**. It does not mean 120 elements along the beam. The `L9` prefix identifies the interpolation used within each domain: a quadratic Lagrange representation with nine local interpolation points. Points on shared boundaries are connected between adjacent domains; they are not nine independent points for every domain in the assembled model.

The method combines:

- **CSF - Continuous Section Field:** supplies the changing cross-sectional geometry and material properties along the beam.
- **CUF - Carrera Unified Formulation:** combines cross-sectional interpolation with finite elements along the beam axis to approximate the three displacement components.

Within each load family, the physical beam, loading, supports and longitudinal numerical settings remain unchanged. The cross-sectional partition changes. This allows differences between the solutions to be investigated as a consequence of that partition, rather than an intentional change of the physical problem.

A finer partition is not, by itself, proof of a more accurate result. The 120-domain solution is another numerical approximation, not an exact analytical solution. This guide defines and runs the cases; it does not report a convergence result or establish an independent validation.

### 1.2 Coordinates, dimensions and units

The structural solver uses:

- `x`: distance along the beam;
- `y`: horizontal coordinate across the section;
- `z`: vertical coordinate across the section.

Displacements `ux`, `uy` and `uz` refer to these directions. The units are **millimetres (mm), newtons (N) and megapascals (MPa)**; `1 MPa = 1 N/mm²`.

The beam is **1000 mm long**. The two sections named `S0` and `S1` in each model describe its ends. Corresponding vertices are interpolated linearly between them.

| Geometrical quantity | First end: x = 0 mm | Second end: x = 1000 mm |
|---|---:|---:|
| Overall section height | 150 mm | 70 mm |
| Flange width | 66.6666667 mm | 66.6666667 mm |
| Thickness of each flange | 25 mm | 25 mm |
| Web thickness, measured along y | 25 mm | 25 mm |
| Clear web height between flanges | 100 mm | 20 mm |
| Upper external surface coordinate z | +75 mm | +35 mm |
| Lower external surface coordinate z | −75 mm | −35 mm |

Thus *tapered* refers here to the changing section height, not to a changing flange width or thickness.

**Input-coordinate convention:** the CSF YAML uses the key `z` for the longitudinal station of a section. That station corresponds to the solver's `x`. A vertex pair in the CSF section corresponds to the solver's transverse `(y, z)` coordinates. Do not interpret the section-station key as the vertical structural coordinate.

### 1.3 Material definition

Young's modulus, `E`, measures resistance to elastic stretching. The supplied inputs define:

| Region | E at x = 0 mm | E at x = 1000 mm | Variation along the beam |
|---|---:|---:|---|
| Upper flange | 71,700 MPa | 71,700 MPa | Constant |
| Web | 71,700 MPa | 51,700 MPa | Linear |
| Lower flange | 71,700 MPa | 71,700 MPa | Constant |

Writing `s = x / 1000 mm`, the web law is `E_web(s) = 71,700 − 20,000 s MPa`. At a given section, the supplied web domains share the same modulus. The variation is therefore along the beam, with a material-property difference between web and flanges away from the first end.

In these CSF inputs, `weight` carries the Young's-modulus value; it is **not gravitational weight**. The law `shear_weight_laws: ['iso(0.3)']` specifies the isotropic relation `G = E / [2(1 + ν)]`, with Poisson's ratio `ν = 0.3`. Here `G` is the shear modulus.

### 1.4 The six cross-sectional partitions

Every level has one `model.yaml`, shared by its bending and torsion cases. The files can be inspected directly:

| Domains | Domains in each flange | Domains in web | Geometry and material | Bending case | Torsion case |
|---:|---:|---:|---|---|---|
| 9 | 3 | 3 | [model](L9/L9_9/model.yaml) | [case](L9/L9_9/tapered_bending/case.yaml) | [case](L9/L9_9/tapered_torsion/case.yaml) |
| 15 | 6 | 3 | [model](L9/L9_15/model.yaml) | [case](L9/L9_15/tapered_bending/case.yaml) | [case](L9/L9_15/tapered_torsion/case.yaml) |
| 30 | 12 | 6 | [model](L9/L9_30/model.yaml) | [case](L9/L9_30/tapered_bending/case.yaml) | [case](L9/L9_30/tapered_torsion/case.yaml) |
| 60 | 24 | 12 | [model](L9/L9_60/model.yaml) | [case](L9/L9_60/tapered_bending/case.yaml) | [case](L9/L9_60/tapered_torsion/case.yaml) |
| 90 | 36 | 18 | [model](L9/L9_90/model.yaml) | [case](L9/L9_90/tapered_bending/case.yaml) | [case](L9/L9_90/tapered_torsion/case.yaml) |
| 120 | 48 | 24 | [model](L9/L9_120/model.yaml) | [case](L9/L9_120/tapered_bending/case.yaml) | [case](L9/L9_120/tapered_torsion/case.yaml) |

The partitions are related as follows:

- **9 → 15:** divide each flange domain into two layers through the flange thickness; retain the three web domains.
- **15 → 30:** divide each domain into two parts along `y`.
- **30 → 60, 90 or 120:** divide each 30-domain rectangle into respectively two, three or four parts along `z`.

The last three are refinements of the 30-domain partition. They must not all be described as consecutive nested refinements: for example, the three-way and four-way divisions introduce different internal boundaries.

### 1.5 Bending and torsion loads

A *load case* combines an applied load with supports. There are two load cases at each level.

**Bending.** A distributed surface force acts vertically downwards on the complete external bottom face of the lower flange. Its intensity follows a half-sine wave:

$$
 t_z(x) = -1.0\sin(\pi x/L)\ \mathrm{N/mm^2},\qquad L=1000\ \mathrm{mm}.
$$

The traction is zero at the ends and reaches −1.0 N/mm² at midspan. It acts in the fixed global `z` direction, not normal to the inclined face. The adapter uses the actual inclined surface area. The selected polygon edges collectively cover the same exterior bottom face at every refinement level; internal subdivision boundaries are not loaded.

**Torsion.** Two opposite vertical line loads produce a twisting action. At each station, the positive load follows the upper-left external corner and the negative load follows the lower-right external corner, as viewed in the `(y, z)` section plane:

$$
 q_z^{+}(x)=+1.0\sin(\pi x/L)\ \mathrm{N/mm},\qquad
 q_z^{-}(x)=-1.0\sin(\pi x/L)\ \mathrm{N/mm}.
$$

The corner trajectories join their respective end-section positions by straight lines. These intensities are defined **per unit longitudinal coordinate `dx`**, not per unit length of the inclined trajectory. They are line loads, not surface tractions, so their units differ from those of the bending load.

The respective adapters are `csf.cuf.adapters.problem.surface_halfwave_transverse_supported` and `csf.cuf.adapters.problem.torsion_halfwave_transverse_supported`. Each case's adjacent `problem.yaml` provides its physical parameters.

### 1.6 Supports and axial displacement reference

Both load cases restrain the entire first and last cross-sections against transverse movement:

$$
 u_y(0,y,z)=u_z(0,y,z)=0,\qquad
 u_y(L,y,z)=u_z(L,y,z)=0.
$$

The axial displacement `ux` is not clamped at either end. One additional condition fixes its otherwise arbitrary rigid-translation reference:

$$
 \frac{1}{L}\int_0^L u_x(x,0,0)\,dx=0.
$$

In words, the mean axial displacement along the section reference line is set to zero. This is a numerical reference condition, not an additional physical axial support. The model is not a cantilever and does not fix all three displacement components at the ends.

### 1.7 Numerical settings held fixed

Finite elements divide the beam length into intervals. Their polynomial order determines how the generalized displacements vary within each interval. This longitudinal discretization is separate from the cross-sectional domains.

| Setting | Bending: all six levels | Torsion: all six levels |
|---|---|---|
| Cross-sectional basis | `lagrangeL9`, order 2 | `lagrangeL9`, order 2 |
| Mapping / connectivity | `isoparametric` / `shared_points` | `isoparametric` / `shared_points` |
| Longitudinal elements | 5 | 12 |
| Longitudinal polynomial order | 8 | 9 |
| Longitudinal `gauss_order` | 15 | 15 |
| `material_polynomial_degree` | 1 | 1 |
| Sectional integration method | `fixed_gauss_polygon` | `fixed_gauss_polygon` |
| Sectional `gauss_order` | 12 | 12 |
| `solver.correctionMITC` | `false` | `true` |
| `solver.verifyMITCAssembly` | `false` | `true` |
| `solver.equilibration.iterations` | `[1, 2, 3]` | `[1, 2, 3, 4, 5]` |
| Output adapter | `csf.cuf.adapters.output.carrera_post` | Same |

Gaussian quadrature is the numerical procedure used to evaluate integrals; the table gives the requested input parameters. MITC means *Mixed Interpolation of Tensorial Components* and identifies the implemented strain-interpolation correction. For torsion, its assembly verification is also requested; inspect the solver diagnostics rather than inferring successful activation solely from the YAML.

The equilibration values control algebraic scaling in the linear solver. Each requested value produces a separate solution checkpoint, identified by `eq1`, `eq2`, etc. These labels do not denote additional loads or time steps.

Torsion also explicitly requests `sampling.stations: [0.0, 0.1, 1.0]`, `displacement_samples: 201` and `stress_grid: 41`. These are output-sampling settings, not counts of longitudinal finite elements. The bending files do not explicitly set those sampling options; their effective defaults depend on the solver version.

## Part 2 - How to reproduce the calculations

### 2.1 Repository layout and prerequisites

The relevant directory structure is:

```text
I-Shape_benchmarks/
├── tools/
│   ├── run_l9.py
│   ├── fem_carrera_tables.py
│   └── comparisons_tables.py
└── I-Shape_tapered_variable/
    ├── README.md
    └── L9/
        ├── L9_9/
        ├── L9_15/
        ├── L9_30/
        ├── L9_60/
        ├── L9_90/
        └── L9_120/
```

Every level follows this layout, illustrated for nine domains:

```text
L9_9/
├── model.yaml
├── tapered_bending/
│   ├── case.yaml
│   └── problem.yaml
└── tapered_torsion/
    ├── case.yaml
    └── problem.yaml
```

The file roles are:

| File | What it defines |
|---|---|
| `model.yaml` | Cross-sectional geometry and material values at the two end sections |
| `case.yaml` | Numerical approximation, integration, solver settings and output directory |
| `problem.yaml` | Load parameters and reference to the shared physical model |
| `tools/run_l9.py` | Sequential execution and bookkeeping for all twelve cases |
| `tools/fem_carrera_tables.py` | Extracts and normalizes FEM displacement extrema from existing OpenSees H8 checkpoints |
| `tools/comparisons_tables.py` | Reads the generated displacement-extrema TXT reports and writes Markdown comparison tables |

The input chain is `case.yaml` → adjacent `problem.yaml` → `../model.yaml`. Keep these relative positions when moving files.

Before running:

1. Use Linux and a Python environment containing a compatible CSF–CUF installation. The Python runner uses the POSIX `fcntl` module for locking and declares Python 3.8 or later; the solver may impose additional version requirements.
2. Activate that environment using its normal activation procedure.
3. Open a terminal in `I-Shape_benchmarks/`, the directory containing `tools/` and `I-Shape_tapered_variable/`.
4. Check that the solver command can be found:

```bash
command -v csf-cuf
python --version
```

The first command should print the executable path. If it prints nothing, install or activate the required solver environment before continuing. An installation command is not prescribed here because the supplied benchmark inputs do not specify a package release or installation source.

**For a published run, record the software versions.** From the relevant Git checkout, record the commit identifier and any local changes; record the active Python environment as well:

```bash
git rev-parse HEAD
git status --short
python -m pip freeze
```

Keep these outputs with the results, and record the CSF–CUF source revision separately if it is installed from another checkout. Package listings alone do not identify all native numerical-library versions. The provided inputs do not pin a complete execution environment or establish bit-for-bit reproducibility across machines.

### 2.2 Run a case manually

For example, to run the nine-domain bending case from `I-Shape_benchmarks/`:

```bash
csf-cuf I-Shape_tapered_variable/L9/L9_9/tapered_bending/case.yaml
```

The solver reads the case, resolves its problem and model files, assembles the numerical system and writes the requested solutions. Follow the terminal messages for errors and numerical diagnostics. Do not change the YAML paths or numerical settings merely to launch the case from the repository root.

The twelve individual commands are listed below. Run the commands for the cases you need; each invocation handles all equilibration values requested in that case.

**Bending:**

```bash
csf-cuf I-Shape_tapered_variable/L9/L9_9/tapered_bending/case.yaml
csf-cuf I-Shape_tapered_variable/L9/L9_15/tapered_bending/case.yaml
csf-cuf I-Shape_tapered_variable/L9/L9_30/tapered_bending/case.yaml
csf-cuf I-Shape_tapered_variable/L9/L9_60/tapered_bending/case.yaml
csf-cuf I-Shape_tapered_variable/L9/L9_90/tapered_bending/case.yaml
csf-cuf I-Shape_tapered_variable/L9/L9_120/tapered_bending/case.yaml
```

**Torsion:**

```bash
csf-cuf I-Shape_tapered_variable/L9/L9_9/tapered_torsion/case.yaml
csf-cuf I-Shape_tapered_variable/L9/L9_15/tapered_torsion/case.yaml
csf-cuf I-Shape_tapered_variable/L9/L9_30/tapered_torsion/case.yaml
csf-cuf I-Shape_tapered_variable/L9/L9_60/tapered_torsion/case.yaml
csf-cuf I-Shape_tapered_variable/L9/L9_90/tapered_torsion/case.yaml
csf-cuf I-Shape_tapered_variable/L9/L9_120/tapered_torsion/case.yaml
```

**Existing outputs may be overwritten.** Preserve a previous campaign before rerunning into the same output directories. The Python runner's lock does not prevent a separately launched manual solver from writing to the same case.

### 2.3 One-time path check for the Python runner

The runner is stored in [`../tools/run_l9.py`](../tools/run_l9.py), whereas the case folders are under `I-Shape_tapered_variable/L9/`.

**The supplied runner revision sets `ROOT = Path(__file__).resolve().parent`. That expression points to `tools/`, so it is not compatible with the layout above without a correction.** Before using the commands in the next section, replace that assignment in `tools/run_l9.py` with:

```python
ROOT = (
    Path(__file__).resolve().parent.parent
    / "I-Shape_tapered_variable"
    / "L9"
)
```

This changes case discovery, the subprocess working directory and the location of runner logs and lock files. It does not change the physical model or solver settings. Merely changing the terminal's current directory cannot fix the original assignment, because it is based on the script's own location.

The runner already lists all six levels in `LEVELS = (9, 15, 30, 60, 90, 120)` and both load families in `LOADS = {"bending": 3, "torsion": 5}`. No additional level needs to be added to those lists.

### 2.4 Run the complete campaign with one command

After the path correction, from `I-Shape_benchmarks/` run:

```bash
python tools/run_l9.py all --fail-fast
```

The runner executes the twelve cases **sequentially**: nine-domain bending, nine-domain torsion, then the same pair at 15, 30, 60, 90 and 120 domains. It waits for each solver process before starting the next. `--fail-fast` stops the campaign after its first failed case.

The `all` mode reruns every case and may overwrite existing checkpoints. Without `--fail-fast`, the runner continues to later cases after a failure and returns an unsuccessful overall status if a failure occurred. Omitting the mode defaults to `all`; use an explicit mode to avoid accidental reruns.

Two other modes are useful:

| Command | Behaviour |
|---|---|
| `python tools/run_l9.py status` | Checks expected checkpoint files and incomplete-run markers without launching the solver. It still creates a timestamped log directory. |
| `python tools/run_l9.py missing --fail-fast` | Runs a whole case if at least one expected checkpoint is absent or empty, or an incomplete-run marker is present. Otherwise skips that case. |

`missing` resumes a campaign at **case level**, not from the last completed internal solver iteration. If one checkpoint is missing, all requested equilibration settings for that case are rerun.

Do not use `status` as a physical validation test. A case counted as complete has the expected nonempty files and no incomplete marker; the runner does not open those files to check their arrays or compare them with the current input parameters. If the inputs have changed, `missing` alone may retain old results. Use a deliberate fresh campaign or `all` instead.

### 2.5 Output files and expected counts

Each case writes its solution checkpoints to its own `output/solution/` directory. For nine domains, the expected names are:

```text
L9_9/tapered_bending/output/solution/
├── tapered_bending_L9_9_eq1.cuf.npz
├── tapered_bending_L9_9_eq2.cuf.npz
└── tapered_bending_L9_9_eq3.cuf.npz

L9_9/tapered_torsion/output/solution/
├── tapered_torsion_L9_9_eq1.cuf.npz
├── tapered_torsion_L9_9_eq2.cuf.npz
├── tapered_torsion_L9_9_eq3.cuf.npz
├── tapered_torsion_L9_9_eq4.cuf.npz
└── tapered_torsion_L9_9_eq5.cuf.npz
```

These paths are relative to `I-Shape_tapered_variable/L9/`. Other levels replace `9` in both directory and case name with their domain count. The `.npz` extension identifies a NumPy archive used here as a numerical solution checkpoint.

| Load family | Cases | Checkpoints per case | Expected checkpoints |
|---|---:|---:|---:|
| Bending | 6 | 3 | 18 |
| Torsion | 6 | 5 | 30 |
| **Total** | **12** | - | **48** |

These are expected outputs of a complete campaign, not a claim that a particular checkout already contains them or that a new campaign has succeeded. Previously generated checkpoint files do not, by themselves, establish which software revision or input files produced them.

The runner executes the solvers only. It does **not** automatically calculate RMS comparison tables or generate the longitudinal and transverse comparison plots. Section 2.7 explains how to obtain the FEM reference extrema. The separate comparison-table step in Section 2.8 compares reported displacement extrema, not RMS fields.

### 2.6 Logs, interruption and success criteria

With `ROOT` corrected as above, every runner invocation creates:

```text
I-Shape_tapered_variable/L9/logs/<timestamp>/
├── run.log
├── summary.csv
└── L9_<N>_<load>.log
```

`run.log` records campaign messages and solver output. `summary.csv` records case status, timing, exit code, number of nonempty checkpoints and number updated. A separate case log is created only for a case that the runner attempts to execute; skipped cases and status-only checks do not get those individual logs.

For an executed case to receive status `OK`, the runner requires:

1. A solver exit code of zero.
2. Every expected checkpoint to exist and be nonempty.
3. Every expected checkpoint's filesystem signature to differ from its pre-run signature.

The signature uses inode, size and modification/change timestamps, not a content hash. This check detects missing or apparently unchanged outputs; it is not a numerical correctness test or a complete provenance check.

Before launching a case, the runner creates `output/.run_l9_incomplete` in that case. It removes the marker only after the execution checks succeed. If a run fails or is interrupted, inspect its logs and use `missing` to rerun the affected case. Do not remove the marker merely to make the case appear complete.

The `.run_l9.lock` file under `I-Shape_tapered_variable/L9/` supports a process lock preventing simultaneous executing instances of this Python runner in the same study directory. The file may remain after a run; its presence alone does not mean a process is active. It does not coordinate independent manual solver commands or other launchers.

Finally, separate **execution success** from **scientific validation**. A complete set of 48 files shows that the requested outputs were produced according to the runner's checks. Assessing physical accuracy requires additional examination of solver diagnostics, numerical sensitivity and suitable independent references. Retain the input files, software revisions, logs and results together when using a campaign as supporting material for a scientific article.

### 2.7 Calculate the FEM 3D reference values

Use [`../tools/fem_carrera_tables.py`](../tools/fem_carrera_tables.py) to obtain the normalized displacement extrema from **existing FEM 3D/OpenSees H8 solutions**. This is a postprocessing step: it does not solve a new FEM problem or use CUF displacement results. It requires NumPy and a compatible CSF–CUF installation, including the Carrera output adapter.

The utility reads the FEM nodal coordinates and displacements, transforms the components to the report axes, selects the requested extrema and applies the normalization and display scales. It obtains those definitions from the same `_report_spec` function used by the CSF–CUF output adapter, using the model and problem identified by the FEM checkpoint. This shares the reporting convention, not the numerical displacement solution.

#### Use the tapered checkpoints, not the prismatic ones

For the scenario in Part 1, the reference checkpoints are under:

```text
I-Shape_convergence_study/results/reproduction/fem_bending/B2/solution.npz
I-Shape_convergence_study/results/reproduction/fem_torsion/T2/solution.npz
```

These are the tapered-case paths used by the supplied convergence-study launcher. The corresponding physical model is `I-Shape_convergence_study/models/model_cuf.yaml`; its two end sections and material weights match the 15-domain tapered model in this study. The bending and torsion problem files are respectively `problems/bending_problem.yaml` and `problems/torsion_halfwave.yaml` within the convergence-study directory.

**Do not substitute the similarly named checkpoints under `results/reproduction/fem_prismatic/`.** Those use `model_cuf_prism_p15.yaml`, with constant section geometry and material, and describe a different physical problem. A shared label such as B2 or T2 does not make the checkpoints interchangeable.

The checkpoint files must already exist. Calculating their reference extrema does not generate the FEM solutions, check their equilibrium residuals or establish mesh convergence.

#### Extract bending and torsion extrema

From `I-Shape_benchmarks/`, run:

```bash
python3 tools/fem_carrera_tables.py I-Shape_convergence_study/results/reproduction/fem_bending/B2/solution.npz
python3 tools/fem_carrera_tables.py I-Shape_convergence_study/results/reproduction/fem_torsion/T2/solution.npz
```

Each invocation prints the source checkpoint, model and problem paths, mesh divisions, node count, normalized values and the nodal locations of the selected extrema. Verify these identifiers before using the numbers.

Alternatively, process both checkpoints in one invocation and save the terminal report:

```bash
python3 tools/fem_carrera_tables.py \
  I-Shape_convergence_study/results/reproduction/fem_bending/B2/solution.npz \
  I-Shape_convergence_study/results/reproduction/fem_torsion/T2/solution.npz \
  > I-Shape_tapered_variable/fem_reference_tables.txt
```

This writes a plain-text report, not a new numerical checkpoint. Shell redirection overwrites an existing report with that name.

#### Understand the reported extrema

The component mapping is `ux_report = -uz_FEM`, `uy_report = uy_FEM`, and `uz_report = ux_FEM`. Normalization then follows the model-dependent report specification. The selected operations are:

| Report | ux criterion | uy criterion | uz criterion |
|---|---|---|---|
| Bending / Table 9 | Signed maximum | Maximum absolute value | Signed maximum |
| Torsion / Table 10 | Maximum absolute value | Maximum absolute value | Signed maximum |

Follow the printed `criterion` column rather than assuming all three operations take absolute values. Each component is selected independently and may reach its extremum at a different node.

For a valid standard eight-node brick (H8), each displacement component inside an element is a convex combination of its nodal values: the interpolation weights are nonnegative and sum to one. Its component extrema can therefore be found at mesh nodes without an extra sampling grid. This describes extrema of the **discrete H8 displacement field**, not exact extrema of the continuum solution. It does not extend automatically to stress fields or higher-order elements.

The utility expects checkpoint status `solved_opensees` and validates the coordinate/displacement arrays. A matching status string is not, by itself, independent certification of the mesh formulation or physical model.

#### Recorded tapered-case reference values

The following numbers are transcribed from the recorded terminal reports for the tapered B2 and T2 checkpoints. They are not newly computed results from preparing this document.

| FEM reference | nx | nu | nv | Nodes |
|---|---:|---:|---:|---:|
| Bending B2 | 320 | 4 | 4 | 92,769 |
| Torsion T2 | 80 | 8 | 8 | 85,617 |

Here `nx` is the number of mesh divisions along the beam; `nu` and `nv` are the subdivisions of each cross-sectional quadrilateral in its two local directions. They are not node counts. `Nodes` is the total number of assembled FEM mesh nodes.

| Load | First normalized value | Second normalized value | Third normalized value |
|---|---:|---:|---:|
| Bending B2: `10 ux*`, `1000 abs(uy*)`, `100 uz*` | 9.999964 | 5.378937 | 18.784846 |
| Torsion T2: `10 abs(ux*)`, `10 abs(uy*)`, `100 uz*` | 3.053334 | 4.908348 | 5.174285 |

Use the six-decimal `FEM3D` row, not the shortened `Three decimals` row, as input to the comparison script. These values belong to the identified campaign. Re-extract them if the FEM solution, physical inputs or postprocessor revision changes. The reporting utility does not by itself establish that B2 and T2 are sufficiently refined for every quantity being compared.

#### If a checkpoint was moved to another machine

The checkpoint stores paths to the model and problem YAML. If those original paths no longer exist, provide the relocated files explicitly. For bending:

```bash
python3 tools/fem_carrera_tables.py \
  I-Shape_convergence_study/results/reproduction/fem_bending/B2/solution.npz \
  --model I-Shape_convergence_study/models/model_cuf.yaml \
  --problem I-Shape_convergence_study/problems/bending_problem.yaml
```

For torsion, use its checkpoint and `I-Shape_convergence_study/problems/torsion_halfwave.yaml`. The options `--model` and `--problem` are supported with **one checkpoint at a time**.

Overrides must point to the same physical definitions used to generate the FEM solution. The utility cannot establish that correspondence merely from relocated filenames. In particular, do not override a prismatic checkpoint with the tapered model: doing so changes the reporting inputs, not the FEM solution, and would produce an inconsistent comparison.

### 2.8 Generate the Markdown comparison tables

After solving, use [`../tools/comparisons_tables.py`](../tools/comparisons_tables.py) to assemble the reported displacement extrema into tables suitable for GitHub. This section describes version **`1.2-directory-english`**, corresponding to the supplied comparison script. Store it under the repository name `tools/comparisons_tables.py`. It requires **Python 3.9 or later** and no third-party packages.

From `I-Shape_benchmarks/`, check the version and available options:

```bash
python tools/comparisons_tables.py --version
python tools/comparisons_tables.py --help
```

#### What the program reads

The input must be an **existing directory**, not a ZIP or TAR archive. The program searches that directory recursively for files with these names:

```text
I-Shape_tapered_variable/L9/L9_9/tapered_bending/output/solution/table9_style_eq1.txt
I-Shape_tapered_variable/L9/L9_9/tapered_torsion/output/solution/table10_style_eq1.txt
```

The same pattern applies to the other levels and requested equilibrations. These TXT reports are written by the `carrera_post` output adapter; they are separate from the `.cuf.npz` checkpoints. Having checkpoint files alone is not sufficient for this table-generation step.

`table9` identifies the bending report format and `table10` the torsion report format. These names do not establish that a tapered, variable-material case reproduces the original prismatic, constant-material publication benchmark.

Each report must have exactly one ancestor directory named `L9_<integer>`. The program discovers levels automatically, so it includes `L9_9` without a hard-coded change. Use the directory of a single intended campaign: unrelated backup reports under the same search root may also be read.

The program extracts the three numbers from the report's global `CSF-CUF` summary row. It **does not read the numerical checkpoint arrays, reconstruct the displacement field, search for new extrema or normalize the results again**.

#### Supply compatible FEM reference values

FEM means *finite element method*; here it identifies the independently supplied three-dimensional numerical reference. You must provide two triples of reference values, one for bending and one for torsion. Both options are mandatory in this script version, even if reports for only one load family are present.

These triples must already match the **report's component order, axes, extremum definitions, normalization and display multipliers**. They are not raw displacements in millimetres. The output column conventions are:

| Load family | First value | Second value | Third value |
|---|---|---|---|
| Bending | `10 ux*` | `1000 abs(uy*)` | `100 uz*` |
| Torsion | `10 abs(ux*)` | `10 abs(uy*)` | `100 uz*` |

The asterisk denotes the normalized displacement used by the source report. `abs` denotes an absolute-value extremum. The script retains the printed values and applies no additional multipliers. Consult the source report and the corresponding postprocessor revision for the normalization formula and extremum criterion; a heading alone is not a substitute for that definition.

**Axis warning:** the Carrera-style report uses a different component convention from the solver coordinates in Section 1.2. In the inspected `carrera_post` implementation, the displacement mapping is `ux_report = -uz_solver`, `uy_report = uy_solver`, and `uz_report = ux_solver`, before normalization and extremum selection. The comparison script does not perform this mapping. Prepare the FEM values using the same convention as the reports being compared.

Matching the axes is not enough: verify that the FEM model represents the same geometry, material variation, loads and supports. The script cannot check these physical conditions or establish FEM mesh convergence. Reference numbers from another example must not be reused merely because they appear in a script docstring.

#### Run the comparison

The complete sequence below starts from `I-Shape_benchmarks/`. It separates **extracting the FEM results**, **storing the reference numbers**, and **generating the comparison tables**.

**Step 1 - Extract the reference values from the existing FEM checkpoints.**

```bash
python3 tools/fem_carrera_tables.py \
  I-Shape_convergence_study/results/reproduction/fem_bending/B2/solution.npz

python3 tools/fem_carrera_tables.py \
  I-Shape_convergence_study/results/reproduction/fem_torsion/T2/solution.npz
```

These commands calculate the reported extrema and normalization from the saved FEM solutions. They do **not** rerun OpenSees. Use the six-decimal `FEM3D` row, not the final three-decimal display. If the stored model or problem paths are unavailable, use the matching `--model` and `--problem` overrides described in Section 2.7.

For the recorded tapered campaign, the rows are:

```text
Bending:  9.999964  5.378937  18.784846
Torsion:  3.053334  4.908348   5.174285
```

**Step 2 - Store those six numbers in Bash variables.**

```bash
FEM_B_UX=9.999964
FEM_B_UY=5.378937
FEM_B_UZ=18.784846

FEM_T_UX=3.053334
FEM_T_UY=4.908348
FEM_T_UZ=5.174285
```

These assignments reproduce the recorded reference triples without interactive typing. Execute them in the same terminal session as the next command. The variable suffixes `UX`, `UY` and `UZ` identify the three **already normalized and display-scaled report columns**, not raw solver-coordinate displacements. For a new campaign, replace the values with its newly extracted results.

**Step 3 - Generate the Markdown comparison tables.**

```bash
python3 tools/comparisons_tables.py I-Shape_tapered_variable/L9 \
  --eq 3 \
  --fem-bending "$FEM_B_UX" "$FEM_B_UY" "$FEM_B_UZ" \
  --fem-torsion "$FEM_T_UX" "$FEM_T_UY" "$FEM_T_UZ" \
  --bending-label "FEM 3D tapered B2 (320 x 4 x 4)" \
  --torsion-label "FEM 3D tapered T2 (80 x 8 x 8)" \
  -o I-Shape_tapered_variable/comparison_tables.md
```

This writes `comparison_tables.md` next to this README. It does not run either structural solver.

**Optional alternative to Step 2 - Enter the values interactively.**

Instead of the six assignments, the following Bash commands ask you to type each triple:

```bash
read -r -p "Normalized FEM bending triple (UX UY UZ): " FEM_B_UX FEM_B_UY FEM_B_UZ
read -r -p "Normalized FEM torsion triple (UX UY UZ): " FEM_T_UX FEM_T_UY FEM_T_UZ
```

**`read` does not calculate or extract FEM results.** It only stores the numbers you enter. At each prompt, paste the three space-separated numbers from the corresponding six-decimal report row, without the `FEM3D` label, then press Enter. After both prompts, execute Step 3 in the same terminal session.

For another campaign, first regenerate its reference values with `fem_carrera_tables.py`, then replace both triples and the reference labels. All six values must be finite and nonzero because they are used as divisors. Do not replace them with the earlier prismatic-case values.

This selects **eq3**, which is requested by both load families. It is an explicit selection for a reproducible comparison, not a claim that eq3 is the most accurate setting. The output is a Markdown file in the scenario directory. Missing parent output directories are created automatically; an existing output file is overwritten. Without `-o`, the report is printed in the terminal instead.

The labels in the command are descriptive only. Replace them with identifiable reference-model names when available and retain the FEM source paths, normalization procedure and exact input triples with the campaign records. If labels are omitted, the script defaults to `FEM 3D B2` and `FEM 3D T2`; those defaults do not prove which reference model the entered values came from.

#### Equilibration policy and completeness

With `--eq 3`, only TXT files ending in `_eq3.txt` are selected. A complete six-level campaign supplies **12 such reports**, one for each load/level pair.

If `--eq` is omitted, the program reads all available equilibrations. For a complete campaign that means **48 reports**, grouped into **12 distinct load/level triples**. For each group, the three numbers parsed from all printed summary rows must be equal, with no numerical tolerance. If they differ, the program stops rather than averaging them or choosing one silently. Select an equilibration explicitly when that occurs.

Equal printed extrema do not imply equal full numerical solutions: the reports are already rounded. The program also does not enforce the presence of all six levels or every expected equilibration. Missing levels may be absent from the output, and a missing load family is explicitly reported. Check the reported number of input files and the listed levels before treating a table as a complete study.

#### Read the resulting tables correctly

When both load families are available, the output contains four tables:

1. Bending: normalized reported extrema and the supplied FEM triple.
2. Bending: signed percentage differences relative to FEM.
3. Torsion: normalized reported extrema and the supplied FEM triple.
4. Torsion: signed percentage differences relative to FEM.

For each component, the program calculates:

```text
signed difference (%) = 100 × (CSF-CUF value / FEM value − 1)
```

For a positive FEM reference, a positive percentage means that the CSF–CUF value is greater than the reference; a negative percentage means it is smaller. More generally, the sign describes the signed ratio relative to one and should not be interpreted as a magnitude error for negative reference values. The program accepts finite, nonzero signed references and does not take absolute values when computing this ratio. Normalized values are displayed to six decimal places; percentages are calculated from the parsed input values before display formatting and shown to three decimal places.

These are comparisons of **reported global extrema**, which can occur at different physical positions. They are **not pointwise errors, displacement-field RMS values or volume-integrated errors**. Smaller changes between refinement levels indicate stabilization of the selected reported extrema, not proof of full-field convergence or exact agreement with the physical solution.
