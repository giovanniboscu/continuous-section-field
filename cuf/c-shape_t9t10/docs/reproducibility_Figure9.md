# Reproducing Figure 9 with CSF–CUF

This benchmark reproduces the four CUF curves in Figure 9 of E. Carrera, E. Zappino and G. Li, *Finite Element Models with Node-dependent Kinematics for the Analysis of Composite Beam Structures*, Section 5.1. Panel (a) shows vertical displacement along the free edge of the upper flange. Panel (b) shows axial stress along the same edge.

**Expected outcome.** Each case produces a 67-row CSV profile and a reloadable v4 NPZ displacement field. At midspan, all four displacements and all four axial stresses agree with Table 1 at its printed precision. The optional black ABAQUS curves are digitized from the paper. These commands do not run ABAQUS.

**Beyond Figure 9.** Each saved displacement field can also be used to recover all
three displacement components, six strain components and six stress components
throughout the beam. The standard CSF–CUF postprocessor produces both numerical
CSV datasets and graphical results, without another solve. See
[Section 10](#10-full-field-post-processing-with-the-standard-csfcuf-tool)
for individual cases, sectional polygons, longitudinal elements, maps and exports.
[Section 8](#8-optional-batch-script-and-section-resultants) documents an optional
batch wrapper from the standalone reproduction package.

## 1. Prepare the checkout

Use the repository version that provides the registered `nodal_te_le9` basis,
node-dependent assembly and compiled NPZ field recovery. The current repository
contains these features natively; no external basis or benchmark-specific solver
patch is required for its Figure 9 case files.

Start in the repository root with a Python virtual environment active.
The commands use Bash.

```bash
python -m pip install -e .
python -m pip install matplotlib
git rev-parse HEAD
git status --short
command -v csf-cuf
csf-cuf --help
python -c "import csf.cuf, numpy, scipy, matplotlib, yaml; print(csf.cuf.__file__)"
python -c "from csf.cuf.solver.assembly import GlobalDOFLayout; assert hasattr(GlobalDOFLayout, 'active_terms')"
```

The printed module path should point to the checkout being tested. Record
the commit and any local changes alongside the computed results.

There are two directory layouts. **Choose one** and use it consistently.

| Layout | Figure 9 working directory | CSF model relative to that directory |
|---|---|---|
| Shared Figure 9 / Figure 10 repository package | `cuf/c-shape_t9t10/Fig9/` | `../models/C12_reconstructed.yaml` |
| Earlier standalone reproduction package | `cuf/c-shape_k/` | `models/C12_reconstructed.yaml` |

For the current shared package, enter:

```bash
cd cuf/c-shape_t9t10/Fig9
export FIG9_MODEL=../models/C12_reconstructed.yaml
```

For the standalone package instead, starting from the repository root:

```bash
cd cuf/c-shape_k
export FIG9_MODEL=models/C12_reconstructed.yaml
```

Confirm the model and cases exist:

```bash
test -f "$FIG9_MODEL"
ls cases/Fig9_*.yaml
export MPLBACKEND=Agg
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
```

All following commands run from the selected **Figure 9 working directory**.
Both layouts have `cases/`, `generate_fig9.py` and `output/` here.
In the shared package the output adapter is `../output_adapter.py`.
The original standalone archive uses `fig9_output.py`.

The earlier verification used Python 3.12.16, NumPy 2.3.5,
SciPy 1.17.0, Matplotlib 3.10.8 and PyYAML 6.0.3. These document
one successful run; they are not mandatory exact versions.

> **Historical standalone archives only.** The original reproduction package
> required installation of the native nodal changes and v4 writer patch.
> Do not apply those old patches over a current checkout. If deliberately
> restoring the original unpatched environment, follow the archived setup
> instructions associated with those archives. The optional helper
> `fig9_all_plots.sh` belongs to that earlier standalone layout; it is not
> required by the direct post-processing workflow in Section 10.

## 2. Generate the CSV profiles and NPZ checkpoints

Run the cases sequentially. The solver can reuse the same diagnostic checkpoint path between runs. Each command automatically writes both files in its own case directory. No export flag is required. Back up previous results before repeating a case.

```bash
time csf-cuf cases/Fig9_LE.yaml
time csf-cuf cases/Fig9_LE13_TE4.yaml
time csf-cuf cases/Fig9_LE9_TE7.yaml
time csf-cuf cases/Fig9_LE5_TE8.yaml
```

Check the `[2/4] global assembly complete: DOFs=...` line against the following counts. These are displacement DOFs before adding the constraint equations. The KKT system is larger.

| Case | Expected DOFs | Expected profile |
|---|---:|---|
| LE | 15,075 | `output/Fig9_LE/profile.csv` |
| LE×13–TE4×7 | 10,395 | `output/Fig9_LE13_TE4/profile.csv` |
| LE×9–TE7×11 | 10,629 | `output/Fig9_LE9_TE7/profile.csv` |
| LE×5–TE8×15 | 10,575 | `output/Fig9_LE5_TE8/profile.csv` |

A successful run reports `[solution-checkpoint] saved=... sha256=...` and `continuous displacement field = READY`. Check the **saved** line for each run. A **skipped** message means that the run did not produce the required checkpoint, even if a CSV or an older NPZ exists. Check the installed module path, checkpoint support and case configuration in Section 1, then rerun the affected case.

## 3. Verify the four NPZ checkpoints

Each case writes a compiled displacement field in the existing v4 format. The following Bash commands list the four files and save their checksums. Compare the hashes with the corresponding solver log entries. Run the final command again after copying the files, keeping the same relative paths and the original checksum list.

```bash
mkdir -p output/Fig9
files=()
for tag in LE LE13_TE4 LE9_TE7 LE5_TE8; do
    files+=("output/Fig9_${tag}/Fig9_${tag}.cuf.npz")
done
ls -lh "${files[@]}"
sha256sum "${files[@]}" > output/Fig9/SHA256SUMS && sha256sum -c output/Fig9/SHA256SUMS
```

Expect four `OK` lines. Checksums detect file changes after the list was created. Use the numerical test below to check field recovery. It reloads each NPZ, evaluates vertical displacement at all 67 stations and reconstructs axial stress from strain and the material matrix in the model YAML. The two stress samples approach each station from opposite sides using the nearest representable floating-point coordinates. At a clamp, one sample lies exactly on the boundary.

Copy the entire block into Bash. It creates a reusable verification script under `output/Fig9/` and runs it without solving the cases again.

```bash
mkdir -p output/Fig9
cat > output/Fig9/verify_npz.py <<'PY'
import importlib.util
from pathlib import Path
import os
import sys
import numpy as np
from csf.cuf.csf_bridge import CSFCUFModelBridge
from csf.cuf.solver.compiled_field import CompiledDisplacementField as Reader

if len(sys.argv) == 2:
    spec = importlib.util.spec_from_file_location("original_reader", sys.argv[1])
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    Reader = module.CompiledDisplacementField

model = CSFCUFModelBridge.from_yaml(os.environ["FIG9_MODEL"])
y, z = 0.100, 0.045
(k, domain), = [
    (i, d) for i, d in enumerate(model.section_provider.domains(0.5))
    if any(np.allclose(v, [y, z]) for v in d.vertices)
]
for tag in ("LE", "LE13_TE4", "LE9_TE7", "LE5_TE8"):
    folder = Path("output") / f"Fig9_{tag}"
    path = folder / f"{folder.name}.cuf.npz"
    data = np.loadtxt(folder / "profile.csv", delimiter=",", skiprows=1)
    if data.shape != (67, 4) or not np.isfinite(data).all():
        raise ValueError(f"{tag} has an invalid profile")
    field = Reader.load(path)
    if field._format_version() != 4:
        raise ValueError(f"{path} is not a v4 field")
    recovered = []
    for x in data[:, 0]:
        row = [field(x, y, z)[2] * 1e3]
        for end in (0.0, 1.0):
            xx = float(np.nextafter(x, end))
            strain = field.strain(xx, y, z, domain_index=k)
            C = model.constitutive_provider.matrix(xx, domain.domain_id, y, z)
            row.append((C @ strain)[0] / 1e6)
        recovered.append(row)
    error = np.abs(np.asarray(recovered) - data[:, 1:])
    dw, ds = error[:, 0].max(), error[:, 1:].max()
    if not (dw <= 1e-6 and ds <= 1e-3):
        raise ValueError(f"{tag} failed with {dw} mm and {ds} MPa")
    print(f"{tag} PASS v4 | 67 stations | max errors {dw:.3e} mm, {ds:.3e} MPa")
PY
python output/Fig9/verify_npz.py
```

Expect one `PASS v4` line per model. The absolute tolerances are 0.000001 mm for displacement and 0.001 MPa for either stress limit. These limits check agreement with the CSV from the same run. Section 5 separately checks the published midspan values and selected transition points.

### Optional compatibility check with the original v4 reader

If you retained the original v4 reader from the historical standalone reproduction, repeat the test using its actual absolute path. This command keeps the installed solver intact. It is not required for the current implementation.

```bash
python output/Fig9/verify_npz.py /absolute/path/to/compiled_field_before_patch.py
```

Expect the same four passes. In the verification run, both readers returned vertical displacements that matched the CSV values exactly. The maximum absolute stress difference across the four cases was approximately 2.22 × 10⁻⁷ MPa. This tests whether the pre-patch v4 reader can consume the new files. It does not establish support in releases that predate v4.

## 4. Generate both panels and the comparison table

```bash
python generate_fig9.py
```

Plotting requires only the four CSV profiles. The script reads them directly. It checks that each contains 67 finite rows on a common, strictly increasing grid. It writes the following files under `output/Fig9/`.

| File | Contents |
|---|---|
| `Fig9_CSF_CUF.pdf` and `Fig9_CSF_CUF.png` | Both panels with the four computed curves and the digitized ABAQUS reference |
| `Fig9_CSF_CUF_solo_CUF.pdf` and `Fig9_CSF_CUF_solo_CUF.png` | Both panels with just the four computed curves |
| `Table1_Fig9.csv` | Midspan results, published values, absolute differences, absolute percentage differences and rounding checks |

The comparison uses the printed Table 1 entries as denominators for percentage differences. The reference values enter only the comparison. The ABAQUS overlay reads `fig9/abaqus_w.csv` and `fig9/abaqus_stress.csv`. The digitized reference is an optional plotting input, not a computed ABAQUS solution. The script regenerates both panels from the four calculated CSV profiles; neither output is a cropped image of the article. Gaps in the digitized trace indicate unavailable reference samples.

To generate only the CUF panels and comparison table without the ABAQUS input files, run the following command.

```bash
python generate_fig9.py --cuf-only
```

## 5. Check the numerical results

The table below gives representative values from the four submitted CSF–CUF profiles at the midspan node, row index 33 counting from zero. Small differences in the final digits can arise from the numerical libraries and linear solver.

| Model | CSF–CUF w [mm] | Table 1 w [mm] | CSF–CUF axial stress [MPa] | Table 1 axial stress [MPa] |
|---|---:|---:|---:|---:|
| LE | −3.325693 | −3.326 | 218.018389 | 218.0 |
| LE×13–TE4×7 | −3.226943 | −3.227 | 217.366662 | 217.4 |
| LE×9–TE7×11 | −3.205673 | −3.206 | 219.000845 | 219.0 |
| LE×5–TE8×15 | −2.938077 | −2.938 | 219.933326 | 219.9 |

**Pass criterion.** The four DOF counts match the solver log, and each row of `Table1_Fig9.csv` has `match_printed=True`. The script rounds displacement to three decimals in mm and stress to one decimal in MPa. Table 1 expresses stress in hundreds of MPa, so its entry 2.174 corresponds to 217.4 MPa.

Use this optional automated check after plotting. It checks the comparison flags, all 67 station positions and selected one-sided stress values away from midspan. The off-centre values and the 0.01 MPa tolerance are numerical regression checks for this implementation.

```bash
python - <<'PY'
import csv
from pathlib import Path
import numpy as np

out = Path("output")
checks = {
    "LE":       (12, -6.389, -6.266),
    "LE13_TE4": (12, -18.815, -25.634),
    "LE9_TE7":  (18, -23.964, -16.801),
    "LE5_TE8":  (24, -10.336, -20.690),
}
with (out / "Fig9" / "Table1_Fig9.csv").open(newline="") as stream:
    table = list(csv.DictReader(stream))
if len(table) != 4 or {r["model"] for r in table} != set(checks):
    raise SystemExit("Missing or duplicate model")
edges = np.linspace(0, 1, 6)
grid = np.concatenate([np.linspace(edges[i], edges[i+1], 3*n, endpoint=False)
                       for i, n in enumerate((4, 3, 8, 3, 4))] + [np.array([1.0])])
for row in table:
    tag = row["model"]
    if row["match_printed"] != "True":
        raise SystemExit(f"{tag} failed the Table 1 comparison")
    data = np.loadtxt(out / f"Fig9_{tag}" / "profile.csv", delimiter=",", skiprows=1)
    np.testing.assert_equal(data.shape, (67, 4))
    np.testing.assert_allclose(data[:, 0], grid, rtol=0, atol=1e-12)
    i, left, right = checks[tag]
    np.testing.assert_allclose(data[i, 2:4], [left, right], rtol=0, atol=0.01)
    print(f"{tag}: PASS")
PY
```

The expected result is four `PASS` lines. Midspan agreement alone does not establish agreement at every plotted station.

## 6. Interpret the curves

The CSV header is `x_m,w_mm,sigma_left_MPa,sigma_right_MPa`. The paper uses longitudinal coordinate y, which corresponds to CSF–CUF x. Its axial stress σᵧᵧ corresponds to solver σₓₓ.

- **Panel (a)** plots `w_mm` directly. Both clamps have zero displacement to numerical precision. The largest downward displacement occurs at 0.500 m.
- **Panel (b)** plots `sigma_left_MPa / 100`. The CSV retains the stress recovered on each side of a shared node. At an end section the available interior value is used. The left limit reproduces the transition features in Figure 9. Averaging the two traces changes those features.
- The 67 plotted positions come from the B4 nodes recovered by the case output adapter. The general sampling settings in the YAML do not set the number of rows in this benchmark.

## 7. Model definition and reconstruction choices

| Input | Value or file |
|---|---|
| Geometry and material | `C12_reconstructed.yaml` (see model path in Section 1) |
| Load and boundary conditions | Shared `C12_edge.yaml` and the separate load and constraint adapters selected in each case |
| Transverse basis | Registered `nodal_te_le9` (historical standalone archive: `expansion/fig9_nodal.py`) |
| Profile extraction | Shared `output_adapter.py` (historical standalone: `fig9_output.py`) |
| Length, outer width, outer height, wall thickness | 1 m, 100 mm, 100 mm, 5 mm |
| Cross-sectional area | 1,450 mm² |
| Isotropic material | E = 71.7 GPa, ν = 0.3 |
| Supports | Full clamps at x = 0 and x = 1 m |
| Force | −1,000 N in z at (0.500, 0.100, 0.050) m in solver coordinates |
| Recovery line | (x, 0.100, 0.045) m along the lower face of the upper flange at its free edge |
| Integration | Longitudinal Gauss order 5, fixed polygon Gauss order 9, MITC disabled |

**Coordinate convention.** The reconstruction uses the transverse origin
inferred from Figure 7: the paper's origin is on the inner web face, whereas
the CSF model uses the outer web face. Both sections have the same physical
overall width of 100 mm and thickness of 5 mm. Under the transformation
`y_CSF = x_paper + t`, the paper's free-edge coordinate of 95 mm becomes
`y = 0.100 m` in CSF–CUF. Points A and B therefore refer to the same physical
edge under this interpretation. Setting `y = 0.095 m` in the CSF model without
translating the origin instead moves the load or recovery point 5 mm inward.
Agreement with the printed results supports the reconstruction but does not
independently establish every detail of the authors' original numerical model.
For the shared package see [coordinate convention and implementation](../docs/Implementation.md#2-geometry-and-coordinate-convention)
(from the `Fig9/` directory) and the general [CSF–CUF coordinate systems](https://github.com/giovanniboscu/continuous-section-field/blob/main/cuf/docs/coordinate_systems.md) documentation.

**Longitudinal mesh.** The 67 markers in Figure 9 give 22 cubic B4 elements. The five successive 0.2 m intervals contain 4, 3, 8, 3 and 4 equally spaced elements, respectively. All four models use the same explicit element boundaries. The 12 transverse L9 cells share 75 nodes. Their internal coordinates were reconstructed from Figure 7 and are recorded in the model YAML.

**Nodal kinematics.** Equation (13) assigns a sectional expansion to each longitudinal node. The solver multiplies each active sectional function by its own longitudinal shape function once. Adjacent elements share the coefficients of their common node. The Taylor bases contain 15, 36 and 45 scalar terms for orders 4, 7 and 8. Each term has three displacement components.

| Paper label | Left TE nodes | Central LE9 nodes | Right TE nodes |
|---|---:|---:|---:|
| LE | 0 | 67 | 0 |
| LE×13–TE4×7 | 13 | 41 | 13 |
| LE×9–TE7×11 | 19 | 29 | 19 |
| LE×5–TE8×15 | 25 | 17 | 25 |

The superscripts above retain the paper's model labels. The table gives the reconstructed **global node counts** used by the YAML files. For example, the first mixed case has 3 × (26 × 15 + 41 × 75) = 10,395 displacement DOFs. The explicit `cuf.basis_options.node_bases` list determines the assignment, including the transition elements.

## 8. Optional batch script and section resultants

This section applies to the **standalone layout** `cuf/c-shape_k/` when the
separate `fig9_all_plots.sh` helper is present. It assumes
`models/C12_reconstructed.yaml` in that directory. If you are using the
shared `c-shape_t9t10/Fig9/` package without this helper, skip directly to
[Section 10](#10-full-field-post-processing-with-the-standard-csfcuf-tool).
The direct standard-tool commands cover the complete displacement, strain,
stress, perimeter and map workflows; the additional section-resultant
integration in this section is specific to the optional helper.

Run the commands with the same environment used for the solves. The Bash script processes **LE, LE13_TE4, LE9_TE7 and LE5_TE8** in sequence. Only the `paper` group reproduces Figure 9. The other groups provide additional engineering plots from the same solutions.

### 8.1. Check the inputs

The commands below assume that `fig9_all_plots.sh` is next to `generate_fig9.py`. The original helper used v14.8.0; the direct commands in Section 10 also document the zero-based polygon selection available in v14.8.1–v14.8.3. The installed help should list `--transverse-perimeter`, `--transverse-shear-profile` and (for individual polygons) `--polygon-ids`.

```bash
bash -n fig9_all_plots.sh
python -m csf.cuf.tools.plot_strain_stress_boundary_v10 --help
for tag in LE LE13_TE4 LE9_TE7 LE5_TE8; do
    dir="output/Fig9_$tag"
    ls -lh "$dir/profile.csv" "$dir/Fig9_$tag.cuf.npz"
done
```

If you need to regenerate all four solutions, the following command runs the four solves in Section 2. Skip it when reusing verified outputs. It can overwrite previous solutions. Run the Section 3 checks after any new solve.

```bash
bash fig9_all_plots.sh solve
```

### 8.2. Run the full workflow or select a group

With all four profiles and checkpoints in place, run this single command to produce every group. It also requires the two digitized reference files listed in Section 4. It does not rerun the solver.

```bash
bash fig9_all_plots.sh all
```

The full run creates thousands of images and associated data files. To generate only the plots you need, choose individual commands below. Each one processes all four configurations.

| Command | Output |
|---|---|
| `bash fig9_all_plots.sh paper` | Both Figure 9 panels with and without the ABAQUS overlay, plus the Table 1 comparison |
| `bash fig9_all_plots.sh resultants` | Six section resultants and three edge displacements per case, plus nine four-model overlays |
| `bash fig9_all_plots.sh longitudinal` | Three displacement, six strain and six stress components along the beam |
| `bash fig9_all_plots.sh sections` | Scalar maps, shear vectors, polygon perimeter plots and a web shear profile at each cut |

The `paper` group writes to `output/Fig9/`. The other groups use `output/Fig9/plots/Fig9_<tag>/` for each case. The four-model overlays are in `output/Fig9/plots/comparison/`. For a CUF-only run without the digitized inputs, use `python generate_fig9.py --cuf-only` and run the three remaining groups individually.

### 8.3. Longitudinal traces and transverse sections

The longitudinal command retains all four vertices of each of the 12 sectional cells, including separate cross-sectional polygon-side traces on shared boundaries. It does not automatically recover both axial limits at each longitudinal FE interface. It uses 201 equally spaced stations. Use the 67-node CSV profiles in Section 4 for the paper comparison.

The default transverse cuts are at 0.25, 0.50 and 0.75 m. These are additional sampling choices for this workflow. The point load at midspan can produce a jump in shear. Inspect both sides of the load when interpreting the central section.

Use physical x coordinates in **metres**. The first example selects midspan only. The second selects nine cuts. The third applies custom cuts to the full workflow. Each command leaves earlier results at other cuts in place.

```bash
X_SECTIONS="0.5" bash fig9_all_plots.sh sections
X_SECTIONS="0.1 0.2 0.3 0.4 0.5 0.6 0.7 0.8 0.9" bash fig9_all_plots.sh sections
X_SECTIONS="0.49 0.51" bash fig9_all_plots.sh all
```

Each cut produces 15 scalar maps and a shear-vector map, with a matching CSV for each PNG. The 12 polygon contours each have six strain plots and six stress plots, with their individual CSV companions and a combined perimeter CSV/NPZ containing displacement as well. The height profile samples signed τ<sub>xz</sub> at the web centre, y = 0.0025 m. The shear labels use metres and pascals. The script sets a 120-cell map grid, a 60-position vector grid and targets 201 samples per contour and per height profile. The actual counts can increase to include vertices or endpoints.

For example, inspect the LE outputs after the default run.

```bash
dir=output/Fig9/plots/Fig9_LE
ls "$dir"/sampled_boundary_fields.npz "$dir"/figure_csv/
ls "$dir"/transverse_x_0p5/*.png
ls "$dir"/transverse_x_0p5/perimeter/boundary/
ls "$dir"/transverse_x_0p5/shear_profile/
```

### 8.4. Section forces, moments and edge displacements

```bash
bash fig9_all_plots.sh resultants
ls -lh output/Fig9/plots/comparison/
```

The script evaluates strain from the compiled field and applies the material matrix from the C12 model. It integrates the traction on the positive x face over all 12 rectangles with a 5 × 5 Gauss rule per rectangle. The moment reference is the area centroid, at y = 0.03525862069 m and z = 0 m. Define Y = y − y<sub>c</sub> and Z = z − z<sub>c</sub>.

| Quantity | Integrand over the cross-section | Unit |
|---|---|---|
| N | σ<sub>xx</sub> | N |
| Ty | τ<sub>xy</sub> | N |
| Tz | τ<sub>xz</sub> | N |
| Mx | Y τ<sub>xz</sub> − Z τ<sub>xy</sub> | N·m |
| My | Z σ<sub>xx</sub> | N·m |
| Mz | −Y σ<sub>xx</sub> | N·m |

The optional integration script samples five positions per B4 element, taking the endpoint values just inside that element. Retain the two neighbouring rows at shared sections to preserve possible jumps. The section resultants are recovered from the computed stresses. They are additional numerical results and have no published reference values in the Figure 9 comparison.

Each case writes nine PNGs and two CSV files under `integrals_and_edge/`.

| File | Expected data |
|---|---|
| `resultants.csv` | 110 rows, with x in m, three forces in N and three moments in N·m |
| `edge.csv` | 401 rows, with x in m and ux, uy, uz in mm at y = 0.100 m and z = 0.045 m |
| `N.png`, `Ty.png`, `Tz.png`, `Mx.png`, `My.png`, `Mz.png`, `ux.png`, `uy.png`, `uz.png` | One plot per quantity. The comparison directory uses the same filenames for the overlays |

### 8.5. Verify the resultant and edge outputs

Run this check after `resultants` or `all`. It verifies 45 nonempty PNGs, checks the dimensions and finite values of the eight CSV files and compares the midspan vertical displacement with the corresponding Figure 9 profile. This is a consistency check. It does not independently validate the integrated forces or moments.

```bash
python - <<'PY'
from pathlib import Path
import numpy as np

base = Path("output/Fig9/plots")
names = "N Ty Tz Mx My Mz ux uy uz".split()

def check_images(folder):
    for name in names:
        path = folder / f"{name}.png"
        if not path.is_file() or path.stat().st_size == 0:
            raise SystemExit(f"Missing or empty image {path}")

for tag in ("LE", "LE13_TE4", "LE9_TE7", "LE5_TE8"):
    case = f"Fig9_{tag}"
    folder = base / case / "integrals_and_edge"
    check_images(folder)
    forces = np.loadtxt(folder / "resultants.csv", delimiter=",", skiprows=1)
    edge = np.loadtxt(folder / "edge.csv", delimiter=",", skiprows=1)
    profile = np.loadtxt(Path("output") / case / "profile.csv", delimiter=",", skiprows=1)
    np.testing.assert_equal(forces.shape, (110, 7))
    np.testing.assert_equal(edge.shape, (401, 4))
    if not (np.isfinite(forces).all() and np.isfinite(edge).all()):
        raise SystemExit(f"Nonfinite result in {case}")
    np.testing.assert_allclose([edge[200, 0], profile[33, 0]], 0.5, atol=1e-12, rtol=0)
    np.testing.assert_allclose(edge[200, 3], profile[33, 1], atol=1e-6, rtol=0)
    print(f"{tag} PASS | 110 section samples | 401 edge samples")
check_images(base / "comparison")
print("PASS | 36 individual plots and 9 overlays")
PY
```

## 9. Archive or replot the four profiles

To share the numerical results without solver checkpoints, create a ZIP from the four explicit paths. Use a fresh archive name for each run if you need to preserve previous results.

```bash
zip risultati_Fig9.zip \
  output/Fig9_LE/profile.csv \
  output/Fig9_LE13_TE4/profile.csv \
  output/Fig9_LE9_TE7/profile.csv \
  output/Fig9_LE5_TE8/profile.csv
python generate_fig9.py risultati_Fig9.zip --out output/Fig9_from_zip
```

The ZIP input bypasses the four solves. Keep the two digitized reference CSVs beside the plotting script in `fig9/` for the ABAQUS overlay.

## 10. Full-field post-processing with the standard CSF–CUF tool

The curves in Figure 9 are only a small subset of the available solution.
The primary output of CSF–CUF is the continuous three-component displacement
field $\mathbf{u}(x,y,z)$. From its spatial derivatives and the constitutive
matrix supplied by CSF, the standard postprocessor recovers the strain and
stress fields.

This is not a new structural analysis. All the commands below reload the
existing `.cuf.npz` solution for a particular case, together with the same
CSF geometry and material used in the solve. They do not assemble or solve
another stiffness system and do not read numerical values from the paper.
A `profile.csv` alone is not sufficient for this stage.

Choose the type of recovery according to the engineering quantity and
location of interest:

| What to inspect | How to select it | Numerical and graphical results |
|---|---|---|
| Distribution along the beam | [§10.3](#103-longitudinal-distributions-from-one-clamp-to-the-other) | All 15 components at polygon vertices, CSV/NPZ and PNG |
| A specific sectional polygon | [§10.4](#104-select-any-individual-sectional-polygon) | All 15 longitudinal components on its four vertices |
| A cross-sectional field at a specified x | [§10.5](#105-transverse-maps-on-the-full-yz-section) | 15 scalar maps and shear vector map, CSV/NPZ and PNG |
| A closed polygon perimeter at a specified x | [§10.6](#106-transverse-distributions-along-polygon-perimeters) | 12 strain/stress diagrams per polygon; CSV/NPZ also include displacements |
| Web shear through the height | [§10.7](#107-pointwise-transverse-shear-profile-through-the-web) | Signed shear diagram and underlying data |
| An individual B4 element or all 22 | [§10.8](#108-select-a-longitudinal-finite-element-or-every-element) | Maps and perimeter datasets at selected sections |
| All four benchmark configurations | [§10.9](#109-run-all-four-cases-without-the-optional-batch-wrapper) | Complete automated post-processing at selected cuts |
| Quantitative use of graph data | [§10.10](#1010-the-csv-files-are-results-not-just-plotting-intermediates) | Read the CSV samples and locate component extrema |


### 10.1 Required inputs and selecting a case

First generate the desired solution as described in Section 2. Run the
following commands from the Figure 9 working directory selected in Section 1.

```bash
TOOL=csf.cuf.tools.plot_strain_stress_boundary_v10
POST=output/postprocessing
TAG=LE13_TE4
CKPT="output/Fig9_${TAG}/Fig9_${TAG}.cuf.npz"

test -f "$FIG9_MODEL" && test -s "$CKPT"
python -m "$TOOL" --help
```

Change only `TAG` and recompute `CKPT` to select another kinematic model:

| `TAG` | Case file | Required checkpoint |
|---|---|---|
| `LE` | `cases/Fig9_LE.yaml` | `output/Fig9_LE/Fig9_LE.cuf.npz` |
| `LE13_TE4` | `cases/Fig9_LE13_TE4.yaml` | `output/Fig9_LE13_TE4/Fig9_LE13_TE4.cuf.npz` |
| `LE9_TE7` | `cases/Fig9_LE9_TE7.yaml` | `output/Fig9_LE9_TE7/Fig9_LE9_TE7.cuf.npz` |
| `LE5_TE8` | `cases/Fig9_LE5_TE8.yaml` | `output/Fig9_LE5_TE8/Fig9_LE5_TE8.cuf.npz` |

For example, to switch to the LE5–TE8 model in the same shell:

```bash
TAG=LE5_TE8
CKPT="output/Fig9_${TAG}/Fig9_${TAG}.cuf.npz"
test -s "$CKPT"
```

Repeat any of the following commands with the selected checkpoint.
Use `--checkpoint` explicitly to avoid accidentally processing old
checkpoints or other cases with a different geometry.

The direct examples below use the v14.8.3 interface of the standard
tool (the help heading may still say v14.8.0). In particular,
`--polygon-ids` must be available to select individual polygons.
The tool is part of CSF–CUF itself; no Figure 9-specific plotting
adapter is needed for full-field recovery.

### 10.2 Available quantities and units

All components are expressed in the global CSF–CUF coordinate system,
with x longitudinal, y across the flange and z vertical.

| Field | Components | Units for this SI model |
|---|---|---|
| Displacement | `ux`, `uy`, `uz` | m |
| Normal strain | `epsilon_xx`, `epsilon_yy`, `epsilon_zz` | dimensionless |
| Engineering shear strain | `gamma_yz`, `gamma_xz`, `gamma_xy` | dimensionless |
| Normal stress | `sigma_xx`, `sigma_yy`, `sigma_zz` | Pa |
| Shear stress | `tau_yz`, `tau_xz`, `tau_xy` | Pa |

The standard tool does not automatically rescale values. To compare
with Figure 9, multiply `uz` in m by 1,000 to obtain mm; divide
`sigma_xx` in Pa by 1,000,000 to obtain MPa, or by 100,000,000 to obtain
the stress units used on the published vertical axis.

Unlike the 67-station benchmark profile, these outputs are additional
evaluations of the continuous field, with independently selectable
sampling density and locations.

### 10.3 Longitudinal distributions: from one clamp to the other

Generate displacement, strain and stress distributions along the four
vertices of **every sectional polygon**, for the selected case.

```bash
python -m "$TOOL" \
    --csf-yaml "$FIG9_MODEL" \
    --checkpoint "$CKPT" \
    --stress-mode boundary \
    --vertices all \
    --points 201 \
    --output-dir "$POST/longitudinal" \
    --csv "$POST/longitudinal/Fig9_${TAG}/sampled_boundary_fields.csv"
```

The horizontal axis is the normalized longitudinal position
(s = (x - x_0)/L). The CSV records both physical `x` and normalized
`x_over_L`, as well as y, z, polygon and vertex identity.
The option `--points` specifies the number of longitudinal stations;
increase it to 401 or 1001 to investigate rapid variations.

The 12 polygons each have four vertices. With `--vertices all`, the
tool preserves all 48 polygon-side traces, even where physical vertices
coincide. With the default eight panels per PNG, this gives six
pages per component: **90 PNGs and 90 matching figure CSVs per case**.
The combined CSV additionally contains every sampled component.

Typical outputs for `TAG=LE13_TE4`:

```text
output/postprocessing/longitudinal/Fig9_LE13_TE4/
├── sampled_boundary_fields.npz
├── sampled_boundary_fields.csv
├── uz_along_boundary_part01.png
├── ...
├── sigma_xx_along_boundary_part05.png
└── figure_csv/
    ├── uz_along_boundary_part01.csv
    ├── ...
    └── sigma_xx_along_boundary_part05.csv
```

The `uz` and `sigma_xx` distributions at the free edge reproduce the
same field studied in Figure 9, but the general-purpose tool samples
201 longitudinal stations by default and selects the corresponding
sectional polygon side. To reproduce the exact *published-profile*
sampling and left axial limit, always use the special
67-row `profile.csv` in Sections 4–6.

### 10.4 Select any individual sectional polygon

The cross-section is divided into twelve rectangular CSF domains. Their
identities are independent of whether the current longitudinal node
uses TE or LE9.

**Do not confuse a CSF sectional polygon with a longitudinal B4
finite element.** There are 12 sectional polygons and 22 longitudinal
elements; the tool's `--polygon-ids` selects the former.

The following mapping is derived from the order of the polygons in
the shared model YAML. The command-line ID is zero-based; the
existing exported `polygon_index` and perimeter directory names
are one-based.

| Command-line / plot ID | CSV `polygon_index` | Perimeter directory | Sectional polygon |
|---:|---:|---|---|
| 0 | 1 | `polygon_001` | Bottom web corner |
| 1 | 2 | `polygon_002` | Web, lower half |
| 2 | 3 | `polygon_003` | Web, upper half |
| 3 | 4 | `polygon_004` | Top web corner |
| 4 | 5 | `polygon_005` | Upper flange, patch 1 |
| 5 | 6 | `polygon_006` | Upper flange, patch 2 |
| 6 | 7 | `polygon_007` | Upper flange, patch 3 |
| 7 | 8 | `polygon_008` | Upper flange, patch 4 |
| 8 | 9 | `polygon_009` | Upper flange, patch 5 |
| **9** | **10** | **`polygon_010`** | **Upper flange, free-edge patch** |
| 10 | 11 | `polygon_011` | Lower flange, inner patch |
| 11 | 12 | `polygon_012` | Lower flange, outer patch |

For example, select polygon ID 9, which contains the load and recovery
edge. This single command produces 15 longitudinal PNGs, each with
four vertex panels and its matching CSV.

```bash
TAG=LE13_TE4
CKPT="output/Fig9_${TAG}/Fig9_${TAG}.cuf.npz"
PID=9

python -m "$TOOL" \
    --csf-yaml "$FIG9_MODEL" \
    --checkpoint "$CKPT" \
    --polygon-ids "$PID" \
    --vertices all --points 401 --stress-mode boundary \
    --output-dir "$POST/longitudinal_polygon_${PID}" \
    --csv "$POST/longitudinal_polygon_${PID}/Fig9_${TAG}/sampled_boundary_fields.csv"
```

The four vertex panels have these (y,z) coordinates in metres:

| Vertex | y | z | Location |
|---:|---:|---:|---|
| 0 | 0.088125 | 0.045 | Inner lower corner |
| 1 | 0.100000 | 0.045 | Free edge through B |
| 2 | 0.100000 | 0.050 | Free edge through A |
| 3 | 0.088125 | 0.050 | Inner upper corner |

To inspect the benchmark curves, open the second panel (vertex 1) of
`uz_along_boundary.png` and `sigma_xx_along_boundary.png`. Their
matching CSV files are in the same directory's `figure_csv/`.

To select several polygons together, replace `--polygon-ids "$PID"`
with, for example, `--polygon-ids 0 1 2 3` for the web and its corners.
Use a distinct output directory for each selection. Omit the option
to process all polygons.

If you prefer an independent set of longitudinal figures for each polygon,
rather than the grouped pages from Section 10.3, the same command can
be run in a loop:

```bash
(
    set -e
    for PID in {0..11}; do
        python -m "$TOOL" \
            --csf-yaml "$FIG9_MODEL" --checkpoint "$CKPT" \
            --polygon-ids "$PID" --vertices all --points 201 \
            --stress-mode boundary \
            --output-dir "$POST/longitudinal_polygon_${PID}" \
            --csv "$POST/longitudinal_polygon_${PID}/Fig9_${TAG}/sampled_boundary_fields.csv"
    done
)
```

This optional alternative produces 180 PNGs and their matching CSVs
for the selected case (15 components × 12 polygons). Repeat after
changing `TAG` and `CKPT` to process another case.

### 10.5 Transverse maps on the full Y–Z section

At any physical longitudinal coordinate x, the postprocessor can evaluate
the fields across the material of the entire section, not just its vertices.

The following command creates the section at midspan, x = 0.5 m,
for the currently selected case:

```bash
X=0.5
python -m "$TOOL" \
    --csf-yaml "$FIG9_MODEL" \
    --checkpoint "$CKPT" \
    --transverse-x "$X" \
    --transverse-grid 120 \
    --transverse-vector-grid 60 \
    --output-dir "$POST/maps"
```

It produces **15 scalar maps and one shear-stress vector map**.
The scalar maps show all displacement, strain and stress components.
The vector map shows the in-plane components of the axial-face shear
traction, `tau_xy` and `tau_xz`, in the Y–Z plane.

The selected model determines the recovered field values. The shared
CSF model determines the actual shape, material regions and physical
coordinates. The section void is not filled with interpolated stress.

Typical output (LE13–TE4):

```text
output/postprocessing/maps/Fig9_LE13_TE4/transverse_x_0p5/
├── sampled_transverse_fields.npz
├── ux_transverse.png
├── uy_transverse.png
├── uz_transverse.png
├── epsilon_xx_transverse.png
├── ...
├── sigma_xx_transverse.png
├── tau_xz_transverse.png
├── shear_stress_vector_transverse.png
└── figure_csv/
    ├── uz_transverse.csv
    ├── sigma_xx_transverse.csv
    └── ...
```

Each map has a numerical companion containing its physical coordinates
and sampled values. The NPZ retains the sampled arrays for all components.

Change `X` to any physical station between 0 and 1 m.
For a map restricted to polygon ID 9, add `--polygon-ids 9`
and use an independent root such as `"$POST/maps_polygon_9"`.
In v14.8.3 the full section outlines are retained, but the reported
colours and vectors belong only to the selected material polygons.

### 10.6 Transverse distributions along polygon perimeters

To recover strain and stress along the closed perimeter of each
sectional polygon, use `--transverse-perimeter-only`:

```bash
X=0.5
python -m "$TOOL" \
    --csf-yaml "$FIG9_MODEL" \
    --checkpoint "$CKPT" \
    --transverse-x "$X" \
    --transverse-perimeter-only \
    --transverse-perimeter-points 201 \
    --output-dir "$POST/perimeters"
```

This produces 12 component PNGs per polygon (six strain and six
stress components), or **144 PNGs and 144 corresponding figure CSVs**
for the entire section at the selected station. It also exports
a combined `sampled_perimeter_fields.csv` and NPZ. Crucially, that
combined dataset includes **all three displacement components**
in addition to the strains and stresses, even though the built-in
perimeter plots are limited to strains and stresses.

To generate the same distributions for **one specific polygon**:

```bash
PID=9
python -m "$TOOL" \
    --csf-yaml "$FIG9_MODEL" \
    --checkpoint "$CKPT" \
    --transverse-x 0.5 \
    --polygon-ids "$PID" \
    --transverse-perimeter-only \
    --transverse-perimeter-points 201 \
    --output-dir "$POST/perimeter_polygon_${PID}"
```

For polygon ID 9 the generated files are under:

```text
output/postprocessing/perimeter_polygon_9/Fig9_LE13_TE4/
└── transverse_x_0p5/perimeter/boundary/
    ├── sampled_perimeter_fields.csv
    ├── sampled_perimeter_fields.npz
    └── polygon_010/
        ├── sigma_xx_along_perimeter.png
        ├── sigma_zz_along_perimeter.png
        ├── gamma_xz_along_perimeter.png
        ├── ...
        └── figure_csv/
            ├── sigma_xx_along_perimeter.csv
            ├── sigma_zz_along_perimeter.csv
            └── ...
```

Here the horizontal axis is the physical arc length `s` along the
closed polygon perimeter in metres, **not normalized**. The first
vertex is V0, followed in YAML vertex order by V1, V2, V3 and V0
again to close the contour. A 5 × 5 mm square therefore has a perimeter
of 0.020 m; the longer flange patches have larger perimeters.

All vertices are retained. The actual number of contour points can
exceed the requested 201 so the corners and closure are included.
At a shared polygon boundary, the evaluation retains the identity
of the selected material side.

To generate maps and perimeters together, replace
`--transverse-perimeter-only` with `--transverse-perimeter` and
specify the desired `--transverse-grid`.

### 10.7 Pointwise transverse shear profile through the web

The pointwise signed shear stress `tau_xz` can also be plotted against
the physical height z at a selected x and fixed y.
Choose y = 0.0025 m, the centre of the 5 mm web.

```bash
python -m "$TOOL" \
    --csf-yaml "$FIG9_MODEL" \
    --checkpoint "$CKPT" \
    --transverse-x 0.49 \
    --transverse-shear-profile-only \
    --transverse-shear-profile-y 0.0025 \
    --transverse-shear-profile-points 201 \
    --shear-length-unit m --shear-stress-unit Pa \
    --output-dir "$POST/shear_profile"
```

This writes `transverse_x_0p49/shear_profile/` inside the case
directory, containing `tau_xz_height_profile.png`,
its figure CSV, `sampled_shear_profiles.csv`,
`sampled_shear_profiles.npz` and `summary.json`.
This is a pointwise profile, not a width-averaged shear stress.
Repeat at x = 0.51 m to inspect the opposite side of the applied
point load.

### 10.8 Select a longitudinal finite element or every element

A section can be generated **inside any one of the 22 B4 longitudinal
elements**, using `--transverse-x` with a physical x coordinate inside
its interval. The tool does not have a longitudinal-element-ID
selection flag.

To inspect a particular element, first calculate its midpoint from
the explicit mesh in the selected case YAML, using one-based element
numbering. The boundaries in these cases are normalized and the beam
length is 1 m.

For example, element 5 is the first TE4–LE9 transition element in
LE13_TE4; it spans x = 0.200–0.266667 m.
The following example works for any of the four cases and any
element number from 1 to 22:

```bash
E=5
X=$(python - "$TAG" "$E" <<'PY'
import sys
import yaml
tag, e = sys.argv[1], int(sys.argv[2])
with open(f"cases/Fig9_{tag}.yaml") as f:
    edges = yaml.safe_load(f)["longitudinal"]["element_boundaries"]
if not 1 <= e < len(edges):
    raise SystemExit("Element must be in 1..22")
# L = 1 m and x0 = 0 m for this benchmark.
print((edges[e-1] + edges[e]) / 2)
PY
)
echo "Element $E, x = $X m"
python -m "$TOOL" \
    --csf-yaml "$FIG9_MODEL" --checkpoint "$CKPT" \
    --transverse-x "$X" \
    --transverse-perimeter \
    --transverse-grid 120 --transverse-vector-grid 60 \
    --transverse-perimeter-points 201 \
    --output-dir "$POST/by_element/element_$E"
```

This gives maps and perimeter data for one representative section
inside the requested longitudinal element. Add `--polygon-ids 9`
to investigate only its free-edge patch. A midpoint section does not
represent every longitudinal position inside the element; additional
cuts can be placed at any desired x within its interval.

For the first and last transition elements of the mixed cases use:

| Case | First transition element | Second transition element |
|---|---:|---:|
| LE13_TE4 | 5 | 18 |
| LE9_TE7 | 7 | 16 |
| LE5_TE8 | 9 | 14 |

**Batch: all 22 element midpoints, for a single selected case.**
The following generates maps and perimeter plots for every midpoint.
Use `--polygon-ids 9` if only the loaded flange patch is of interest.

```bash
python - "$TAG" <<'PY' > /tmp/fig9_element_midpoints.txt
import sys
import yaml
with open(f"cases/Fig9_{sys.argv[1]}.yaml") as f:
    edges = yaml.safe_load(f)["longitudinal"]["element_boundaries"]
for e, (a, b) in enumerate(zip(edges[:-1], edges[1:]), 1):
    print(e, (a+b)/2)
PY

while read -r E X; do
    python -m "$TOOL" \
        --csf-yaml "$FIG9_MODEL" --checkpoint "$CKPT" \
        --transverse-x "$X" --transverse-perimeter \
        --transverse-grid 120 --transverse-vector-grid 60 \
        --transverse-perimeter-points 201 \
        --output-dir "$POST/by_element/element_$E" || break
done < /tmp/fig9_element_midpoints.txt
```

This is intentionally optional: it produces 160 PNGs and their matching
CSV companions per midpoint for the full section, in addition to the
combined perimeter and map datasets. For numerical-only recovery add
`--no-plots`.

For longitudinal curves over one element, the full-length CSV from
Section 10.3 or 10.4 can also be filtered using that element's physical
x interval. Increase the longitudinal sampling density first, and
do not assume that a uniform grid contains all FE boundaries.
The exact nodal left/right values for the Figure 9 edge are retained
separately in `profile.csv`.

### 10.9 Run all four cases without the optional batch wrapper

Each of the commands above operates on one specified solution.
The following Bash loop processes all four configurations without
re-solving them and without requiring `fig9_all_plots.sh`.
It produces longitudinal curves (all polygons), maps and perimeters
at three physical stations, and a web-centre shear profile.
Change `cuts` to select a different set of transverse sections.

```bash
(
    set -e
    cuts=(0.25 0.50 0.75)
    for TAG in LE LE13_TE4 LE9_TE7 LE5_TE8; do
        CKPT="output/Fig9_${TAG}/Fig9_${TAG}.cuf.npz"
        test -s "$CKPT"

        python -m "$TOOL" \
            --csf-yaml "$FIG9_MODEL" --checkpoint "$CKPT" \
            --vertices all --points 201 --stress-mode boundary \
            --output-dir "$POST/longitudinal" \
            --csv "$POST/longitudinal/Fig9_${TAG}/sampled_boundary_fields.csv"

        for X in "${cuts[@]}"; do
            python -m "$TOOL" \
                --csf-yaml "$FIG9_MODEL" --checkpoint "$CKPT" \
                --transverse-x "$X" \
                --transverse-grid 120 --transverse-vector-grid 60 \
                --transverse-perimeter --transverse-perimeter-points 201 \
                --transverse-shear-profile --transverse-shear-profile-y 0.0025 \
                --transverse-shear-profile-points 201 \
                --shear-length-unit m --shear-stress-unit Pa \
                --output-dir "$POST/sections"
        done
    done
)
```

Use a new `POST` directory to preserve an earlier run. The standard
tool creates a separate case directory using each checkpoint basename.
The three cut names are `transverse_x_0p25`, `transverse_x_0p5` and
`transverse_x_0p75`. Do not reuse the same output path for a filtered
and an unfiltered selection: unrelated files from earlier runs are
not necessarily removed.

### 10.10 The CSV files are results, not just plotting intermediates

For every standard-tool figure, a same-basename CSV is generated by
default under the local `figure_csv/` directory. For example:

```text
sigma_xx_along_perimeter.png
figure_csv/sigma_xx_along_perimeter.csv
```

The CSV retains the numerical information needed to inspect,
compare and replot the figure independently from the image. Depending
on the figure, this includes physical coordinates, polygon and vertex
identity, component, plotted series, panel, and sampled value.
The vector-map companion uses vector component columns.

Scalar and curve figure CSVs contain a two-line comment preamble and
`record_type` rows, including `sample`, `minimum` and `maximum`.
When computing statistics from the samples, do not count the extrema
summary rows again.

For example, after generating the single-polygon perimeter plots in
Section 10.6, inspect the samples and extrema of axial stress:

```bash
export TAG
python - <<'PY'
import csv
import os
from pathlib import Path
p = (Path("output/postprocessing/perimeter_polygon_9")
     / f"Fig9_{os.environ['TAG']}"
     / "transverse_x_0p5/perimeter/boundary/polygon_010"
     / "figure_csv/sigma_xx_along_perimeter.csv")
with p.open() as f:
    rows = list(csv.DictReader(line for line in f if not line.startswith("#")))
samples = [r for r in rows if r["record_type"] == "sample"]
assert samples
for r in rows:
    if r["record_type"] in ("minimum", "maximum"):
        print(r["record_type"],
              "s [m] =", r["s"],
              "sigma_xx [MPa] =", float(r["value"])/1e6)
print("Numerical samples:", len(samples))
PY
```

This example assumes the default `POST=output/postprocessing`;
adjust the path if you selected another output root.

Use `--no-plots` to retain numerical recovery and CSV/NPZ exports
without rendering images. Use `--no-figure-csv` only if you deliberately
wish to omit the individual numerical companions. For reproducible
analysis, keep them enabled. The combined longitudinal CSV is written
when `--csv` is supplied; the combined perimeter CSV and NPZ are
automatic, while section maps have their per-figure CSVs and map NPZ.

### 10.11 Inspect and preserve the results

After the all-case workflow in Section 10.9, the following lists
the data and plots for each solved model:

```bash
for TAG in LE LE13_TE4 LE9_TE7 LE5_TE8; do
    echo "=== Fig9_$TAG ==="
    ls -lh "$POST/longitudinal/Fig9_$TAG/sampled_boundary_fields."{csv,npz}
    for cut in 0p25 0p5 0p75; do
        dir="$POST/sections/Fig9_$TAG/transverse_x_$cut"
        ls -lh "$dir/sampled_transverse_fields.npz"
        ls -lh "$dir/perimeter/boundary/sampled_perimeter_fields."{csv,npz}
    done
done
find "$POST" -type f -name '*.png' | wc -l
find "$POST" -type f -path '*/figure_csv/*.csv' | wc -l
```

For a fresh full run of Section 10.9 the expected image count is
4 × (90 + 3 × (16 + 144 + 1)) = **2,292 PNGs**, with one
figure CSV companion for each. Different selections, additional
cuts, inward contours or previously generated files change these
counts. See the combined CSV and NPZ datasets for additional
numerical results.

Check that every image has the expected CSV companion:

```bash
python - "$POST" <<'PY'
from pathlib import Path
import sys
root = Path(sys.argv[1])
images = sorted(root.rglob("*.png"))
if not images:
    raise SystemExit("No PNG images found. Run the plotting workflow first.")
missing = []
for img in images:
    companion = img.parent / "figure_csv" / (img.stem + ".csv")
    if not companion.is_file() or companion.stat().st_size == 0:
        missing.append(companion)
if missing:
    raise SystemExit("Missing or empty companions:\n" +
                     "\n".join(str(p) for p in missing))
print(f"PASS: {len(images)} PNGs with nonempty CSV companions")
PY
```

The check applies to the dedicated standard-tool output root;
the Figure 9 composite plots and optional resultant charts in
Section 8 have their own distinct CSV conventions.

For interpretation, keep in mind:

- Displacements are continuous at longitudinal element boundaries,
  but strains and stresses involve derivatives and can jump.
- The standard boundary and map tool samples its chosen longitudinal
  stations directly. It does not duplicate both axial limits at every
  station as the special Figure 9 adapter does.
- At any longitudinal interface, including the point load at x = 0.5 m,
  inspect nearby sections on either side if the stress limits matter.
  The point-load peak is sensitive to spatial resolution and should
  not be interpreted as a mesh-independent local stress maximum.
- At coincident sectional vertices or edges, retain polygon-side
  identities when investigating stress or strain discontinuities.

The images support visual interpretation; the CSV and NPZ files
allow quantitative checks on the same results. Preserve the case YAML,
CSF model, compiled solution, sampling options and numerical outputs
together when documenting a reproduction. Figure 9 and Table 1 verify
selected quantities of this field; the full-field plots and exports
provide a much broader record of the computed solution.
