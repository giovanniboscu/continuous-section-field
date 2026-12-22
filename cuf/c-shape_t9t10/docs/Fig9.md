[Overview](../README.md) · [Figure 10](Fig10.md)

## Reproducibility

The following guides provide step-by-step instructions for independently
reproducing the numerical results, starting from the YAML input files
and proceeding through solution, numerical verification and graphical
post-processing.

- **[Figure 9 - Displacement and axial stress distributions](reproducibility_Figure9.md)**  
  Reproduce the longitudinal displacement and axial stress profiles
  for the four selected kinematic models.

- **[Figure 10 - Accuracy versus degrees of freedom](reproducibility_Figure10.md)**  
  Reproduce all 26 numerical configurations, calculate relative errors
  against the full LE solution and compare the results with Table 1
  of the original paper.

Both guides also describe how to recover and visualize displacement,
strain and stress fields directly from the computed CSF–CUF solutions.


# Figure 9 · Displacement and axial stress along the free edge

Start with the full LE model. Then shorten the region that uses LE9 and change the Taylor order outside it. The upper panel shows the deflection along the edge. The lower panel shows how sharply axial stress rises beneath the load.

![Computed edge profiles for four CSF–CUF models with the digitized ABAQUS trace](images/Fig9.png)

The coloured curves come from four CSF–CUF runs. The black ABAQUS line is a digitized reference from the published figure. Gaps in the stress trace mark obscured sections. The reproduction requires no ABAQUS installation.

## Before you start

Use a checkout of the repository that provides the registered basis `nodal_te_le9`. In an active Python virtual environment, start at the repository root. Commands use Bash.

```bash
python -m pip install -e .
python -m pip install numpy matplotlib pyyaml
csf-cuf --help
cd cuf/c-shape_t9t10
```

The commands below start in `cuf/c-shape_t9t10`. Save previous results before rerunning. The case files use `../../problem/C12_edge.yaml` and `../../output_adapter.py` relative to the cases directory. Confirm that `cuf.basis` is `nodal_te_le9`. The longitudinal and section Gauss orders are 5 and 9 respectively, with MITC correction off.

## 1. Compute the four profiles

From `cuf/c-shape_t9t10` run the commands below. Parentheses keep the directory change local to this block.

```bash
(
  set -e
  cd Fig9
  for tag in LE LE13_TE4 LE9_TE7 LE5_TE8; do
    csf-cuf "cases/Fig9_${tag}.yaml"
  done
  python generate_fig9.py --cuf-only
)
```

Each case writes `Fig9/output/Fig9_<tag>/profile.csv`. The generator creates `Fig9_CSF_CUF_solo_CUF.png`, its PDF counterpart and `Table1_Fig9.csv` in `Fig9/output/Fig9/`.

## 2. Add the published trace if available

With `Fig9/fig9/abaqus_w.csv` and `Fig9/fig9/abaqus_stress.csv` present, run the following command. The lower-case directory name matters on Linux.

```bash
(cd Fig9 && python generate_fig9.py)
```

This also writes `Fig9_CSF_CUF.png` and `Fig9_CSF_CUF.pdf`. The overlay uses only the plotting inputs. The Table 1 check uses the calculated midpoint values.

## 3. Check point B

Each profile has 67 data rows. The 34th sample (index 33) is at x = 0.5 m. Use the stress on the left side of shared nodes, since a displacement derivative can differ between neighbouring elements.

| CSV field | Meaning |
|---|---|
| `x_m` | Distance from the first clamp in metres |
| `w_mm` | Vertical displacement in millimetres |
| `sigma_left_MPa` | Axial stress approached from smaller x, used in both figures |
| `sigma_right_MPa` | Opposite limit, retained for inspection |

| Case | LE9 / TE nodes | DOFs | w (mm) | Axial stress (MPa) |
|---|---:|---:|---:|---:|
| LE | 67 / 0 | 15,075 | −3.325693 | 218.018389 |
| LE13_TE4 | 41 / 26 | 10,395 | −3.226943 | 217.366662 |
| LE9_TE7 | 29 / 38 | 10,629 | −3.205673 | 219.000845 |
| LE5_TE8 | 17 / 50 | 10,575 | −2.938077 | 219.933326 |

These samples agree with Table 1 at its printed precision for all four models. The stress axis uses units of 100 MPa, so 218.018 MPa plots at 2.18018. For a quick check, print the header and midpoint from each CSV.

```bash
for f in Fig9/output/Fig9_*/profile.csv; do
  echo "$f"
  sed -n '1p;35p' "$f"
done
```

**What to look for.** LE5_TE8 tracks the central stress peak within 1% of full LE while its displacement magnitude is about 11.7% smaller. Compare the smaller stress dips away from midspan as well. A match at B alone leaves most of the curve untested.

## 4. Additional results from the standard CSF–CUF post-processor

The following plots illustrate the fields available from the computed displacement solution using the standard CSF–CUF post-processing tool, `plot_strain_stress_boundary_v10.py`. They are generated from the numerical solution, independently of the published reference curves; they are not excerpts from the article.

### Longitudinal displacement and axial stress

The longitudinal profiles are evaluated along the polygon vertices. The thin red rectangles identify the profiles relevant to the Figure 9 comparison. The horizontal coordinate is the normalized distance along the beam, from 0 to 1.

**Vertical displacement,** $u_z$.

![Longitudinal vertical displacement at the vertices of polygons 8 and 9, with the comparison profile highlighted](images/uz_along_boundary_part05_highlighted.webp)

**Axial stress,** $\sigma_{xx}$.

![Longitudinal axial stress at the vertices of polygons 8 and 9, with the comparison profile highlighted](images/sigma_xx_along_boundary_part05_highlighted.webp)

In the CSF coordinate system, x is the longitudinal direction. The axial stress component is therefore `sigma_xx`, corresponding to the axial stress reported in the article. Its highlighted profile is on Polygon ID 9, vertex 1, at y = 0.100 m and z = 0.045 m.

### Stress distributions around a transverse polygon perimeter

These plots show stress components along the perimeter of a polygon in the midspan section (x = 0.5 m). The horizontal coordinate is the actual cumulative perimeter distance, in metres, rather than a normalized coordinate. V0, V1, V2 and V3 identify the vertices; V0 (close) closes the contour.

**Axial stress.**

![Axial stress along the polygon perimeter at midspan](images/sigma_xx_along_perimeter.webp)

**Vertical normal stress.**

![Vertical normal stress along the polygon perimeter at midspan](images/sigma_zz_along_perimeter.webp)

The plot titles and the `--polygon-ids` option use zero-based CSF polygon IDs. The perimeter output directories and exported `polygon_index` use one-based numbering. For example, Polygon ID 9 corresponds to `polygon_010`. Use the plot title to identify the sampled polygon.

### Transverse field maps at midspan

The standard post-processor also evaluates displacement, strain and stress fields across the Y–Z section. The maps preserve the polygon subdivision of the CSF model.

**Horizontal displacement,** $u_y$.

![Horizontal displacement on the transverse Y–Z section](images/uy_transverse.webp)

**Engineering shear strain,** $\gamma_{xz}$.

![Engineering shear strain on the transverse Y–Z section](images/gamma_xz_transverse.webp)

**Shear stress,** $\tau_{xz}$.

![Shear stress on the transverse Y–Z section](images/tau_xz_transverse.webp)

**Transverse shear stress vector field.**

![Shear stress vector field on the transverse Y–Z section](images/shear_stress_vector_transverse.webp)

These additional plots demonstrate the field-recovery capabilities of the framework beyond the two profiles selected in the published Figure 9. They are illustrative computed results, not additional comparisons with the paper.


## Extended strain and stress recovery

The computed CSF–CUF solution is not limited to the quantities
presented in the published benchmark.

The general-purpose CSF–CUF post-processing tool provides:

- Longitudinal strain and stress distributions along polygon vertices.
- Transverse strain and stress distributions along polygon perimeters.
- Full cross-sectional strain and stress maps.
- Numerical data associated with the generated figures.

All quantities are recovered directly from the computed displacement
field and the CSF geometry and material definitions.

No published numerical results are required for this post-processing,
and no additional solution of the mechanical problem is necessary.

The following examples use the `LE13_TE4` solution.
Run them from `cuf/c-shape_t9t10` after computing the case.

### 1. Longitudinal distributions


Before running the post-processing commands, compute the CSF–CUF solutions
as described in Section 1. The corresponding `.cuf.npz` solution files
must already exist.

Run the following commands from the `c-shape_t9t10/` directory.

```bash
python -m csf.cuf.tools.plot_strain_stress_boundary_v10 \
  --csf-yaml models/C12_reconstructed.yaml \
  --checkpoint Fig9/output/Fig9_LE13_TE4/Fig9_LE13_TE4.cuf.npz \
  --points 201 \
  --output-dir Fig9/output/stress_longitudinal
```

### 2. Transverse perimeter distributions at midspan

```bash
python -m csf.cuf.tools.plot_strain_stress_boundary_v10 \
  --csf-yaml models/C12_reconstructed.yaml \
  --checkpoint Fig9/output/Fig9_LE13_TE4/Fig9_LE13_TE4.cuf.npz \
  --transverse-x 0.5 \
  --transverse-perimeter-only \
  --transverse-perimeter-points 201 \
  --output-dir Fig9/output/stress_transverse
```

### 3. Cross-sectional strain and stress maps at midspan

```bash
python -m csf.cuf.tools.plot_strain_stress_boundary_v10 \
  --csf-yaml models/C12_reconstructed.yaml \
  --checkpoint Fig9/output/Fig9_LE13_TE4/Fig9_LE13_TE4.cuf.npz \
  --transverse-x 0.5 \
  --transverse-grid 120 \
  --transverse-vector-grid 60 \
  --output-dir Fig9/output/stress_maps
```

The longitudinal coordinate is expressed in metres and stresses
are expressed in pascals, consistently with the CSF model.

The same commands can be applied to any computed configuration
by selecting the corresponding displacement checkpoint.
