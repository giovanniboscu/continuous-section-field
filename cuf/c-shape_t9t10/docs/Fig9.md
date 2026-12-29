[Overview](../README.md) · [Figure 10](Fig10.md)

## Numerical reproducibility


- [Figure 10 - Accuracy versus degrees of freedom](Fig10.md)
- [CSF–CUF implementation details](https://github.com/giovanniboscu/continuous-section-field/blob/main/cuf/c-shape_t9t10/docs/Implementation.md)

# Figure 9 · Displacement and axial stress along the free edge

Start with the full LE model. Then shorten the region that uses LE9 and change the Taylor order outside it. The upper panel shows the deflection along the edge. The lower panel shows how sharply axial stress rises beneath the load.

![Computed edge profiles for four CSF–CUF models compared with the converged OpenSees H20 solution](images/Fig9_CSF_CUF.png)

The coloured curves come from four CSF–CUF runs. The black curve represents the converged three-dimensional finite element reference computed with OpenSees using quadratic H20 solid elements (NX118 T5 S50). The reference solution and its convergence study are documented in the [CSF–CUF benchmarks repository](https://github.com/giovanniboscu/csf-cuf-benchmarks/tree/main/C-Shape_local_volumetric_enrichment). The numerical reference profiles are included in this benchmark; no OpenSees installation is required to reproduce the comparison.

## Before you start

Use a checkout of the repository that provides the registered basis `nodal_te_le9`. In an active Python virtual environment, start at the repository root. Commands use Bash.

```bash
python -m pip install -e .
python -m pip install numpy matplotlib pyyaml pypardiso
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

 or

```
cd Fig9
time csf-cuf cases/Fig9_LE.yaml
time csf-cuf cases/Fig9_LE13_TE4.yaml
time csf-cuf cases/Fig9_LE9_TE7.yaml
time csf-cuf cases/Fig9_LE5_TE8.yaml

python generate_fig9.py --cuf-only
```

Each case writes `Fig9/output/Fig9_<tag>/profile.csv`. The generator creates `Fig9_CSF_CUF_solo_CUF.png`, its PDF counterpart and `Table1_Fig9.csv` in `Fig9/output/Fig9/`.

## 2. Compare with the converged OpenSees FEM3D solution

The numerical reference files are:

- `Fig9/fig9/opensees_w.csv`
- `Fig9/fig9/opensees_stress.csv`

Both profiles contain 1,220 numerical samples over the full beam span. The axial stress profile uses the left-hand element trace at shared nodes. The lower-case directory name matters on Linux.

From `cuf/c-shape_t9t10`, run:

```bash
(cd Fig9 && python generate_fig9.py)
```

This also writes `Fig9_CSF_CUF.png` and `Fig9_CSF_CUF.pdf` in `Fig9/output/Fig9/`. The OpenSees overlay uses only the plotting inputs. The Table 1 check uses the calculated midpoint values and the original published numerical reference values.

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

### Comparison with the independent 3D reference

| Quantity at point B | CSF-CUF LE | OpenSees H20 | Relative difference in magnitude |
|---|---:|---:|---:|
| Vertical displacement (mm) | -3.325693 | -3.430925 | -3.07% |
| Axial stress (MPa) | 218.018389 | 248.012733 | -12.09% |

Agreement with the published CUF results does not imply
agreement with the independent three-dimensional reference
solution. The differences reported above distinguish
the reproduction of the published CUF models from their
numerical assessment against the converged OpenSees H20 solution.


These samples agree with Table 1 at its printed precision for all four models. The stress axis uses units of 100 MPa, so 218.018 MPa plots at 2.18018. For a quick check, print the header and midpoint from each CSV.

```bash
for f in Fig9/output/Fig9_*/profile.csv; do
  echo "$f"
  sed -n '1p;35p' "$f"
done
```

**What to look for.** LE5_TE8 tracks the central stress peak within 1% of full LE while its displacement magnitude is about 11.7% smaller. Compare the smaller stress dips away from midspan as well. A match at B alone leaves most of the curve untested.

### 3.1 Complete reproduction of Table 1

The comparison at point B is extended to all 26 CUF configurations
reported in Table 1 of Carrera, Zappino and Li (2018), including
uniform Lagrange expansions, uniform Taylor expansions and
node-dependent combinations of both.

The following table compares the published results with those
obtained independently using CSF-CUF. The original model
designations, units and numerical precision are preserved.

![Table 1 - Published results and CSF-CUF reproduction](images/Table1_comparison.webp)

Differences at the published numerical precision are highlighted
in orange.

- **25 out of 26** vertical displacements agree at the published precision.
- **24 out of 26** axial stresses agree at the published precision.
- **25 out of 26** displacement DOF counts coincide exactly.

The maximum absolute relative differences are **0.03003%**
for vertical displacement and **0.06886%** for axial stress.

For the LE13_TE5 configuration, the nodal distribution of
41 LE9 nodes and 26 TE5 nodes gives

$$
N_{\mathrm{DOF}} = 3(41 \times 75 + 26 \times 21) = 10\,863
$$

compared with 10,963 reported in the original publication.
Both displacement and axial stress agree at the published precision.

The converged OpenSees H20 reference model (NX118 T5 S50)
contains 38,940 quadratic solid elements, 182,263 nodes and
546,789 displacement degrees of freedom.

The complete numerical procedure for reproducing the 26
configurations is documented in the
[Figure 10 reproducibility guide](Fig10.md).


To generate the Table 1 images from the existing
`Table1_comparison.csv`, run the following command
from `cuf/c-shape_t9t10`:

```bash
(cd Fig10 && python generate_table1_webp.py)
```

The resulting images are saved in `Fig10/output/Fig10/`.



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
