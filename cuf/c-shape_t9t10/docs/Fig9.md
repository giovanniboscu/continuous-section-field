[Overview](../README.md) · [Figure 10](Fig10.md)

# Figure 9 · Displacement and axial stress along the free edge

Start with the full LE model. Then shorten the region that uses LE9 and change the Taylor order outside it. The upper panel shows the deflection along the edge. The lower panel shows how sharply axial stress rises beneath the load.

![Computed edge profiles for four CSF–CUF models with the digitized ABAQUS trace](images/Fig9.png)


All four CSF–CUF curves are generated directly from independently
computed numerical solutions using the scripts provided in this repository.

The ABAQUS reference curve is reconstructed from numerical coordinate
pairs extracted from the published graph and supplied as CSV files.

The entire figure, including curves, markers, axes and legends, is
generated programmatically. No graphical fragment of the original
figure is used, despite the remarkably close visual agreement.

The reproduction requires no ABAQUS installation.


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
