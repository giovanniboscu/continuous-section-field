[Overview](../README.md) · [Figure 9](Fig9.md)

# Figure 10 · Accuracy versus degrees of freedom

Each point represents one solution at midspan B. Moving right means the solver has more displacement unknowns, called degrees of freedom (DOFs). Moving closer to zero means closer agreement with the **computed full LE solution** for the quantity shown.

![Relative displacement error and signed axial stress error at B versus DOFs for 26 models](images/Fig10.webp)

The stress plot has a broken vertical axis. Read the tick labels on each side of the break before comparing the red Taylor series with the mixed models.

## Before you start

Use a checkout of the repository that provides the registered basis `nodal_te_le9`. In an active Python virtual environment, start at the repository root. Commands use Bash.

```bash
python -m pip install -e .
python -m pip install numpy matplotlib pyyaml
csf-cuf --help
cd cuf/c-shape_t9t10
```

The commands below start in `cuf/c-shape_t9t10`. Save previous results before rerunning. The case files use `../../problem/C12_edge.yaml` and `../../output_adapter.py` relative to the cases directory. Confirm that `cuf.basis` is `nodal_te_le9`. The longitudinal and section Gauss orders are 5 and 9 respectively, with MITC correction off.

## 1. Run the study

This study computes its own LE reference and runs independently of Figure 9.

```bash
(
  set -e
  cd Fig10
  python run_fig10.py
  python generate_fig10.py
)
```

For a quick installation check, run `(cd Fig10 && python run_fig10.py --case LE)`. Expect 15,075 DOFs and a 67-row profile. The full plot requires all 26 cases.

| Family | Taylor orders | LE9 / TE nodes | Cases |
|---|---|---:|---:|
| LE | None | 67 / 0 | 1 |
| TE | 2–8 | 0 / 67 | 7 |
| LE13_TE | 2–8 | 41 / 26 | 7 |
| LE9_TE | 3–8 | 29 / 38 | 6 |
| LE5_TE | 4–8 | 17 / 50 | 5 |

The mixed labels follow the paper’s element groups. The two transition elements bring the total to 22. For the actual node assignment read `cuf.basis_options.node_bases` in each YAML. LE5_TE2 falls outside this Table 1 sweep.

## 2. Locate the results

The runner executes the cases sequentially. Check each solver log for the global assembly DOF count. The profile for each case is in `Fig10/output/Fig10_<tag>/profile.csv`. The generator reads displacement and left-limit stress at x = 0.500 m, row index 33. It needs no solution checkpoint.

| File under `Fig10/output/Fig10/` | Contents |
|---|---|
| `Fig10_CSF_CUF.png` and `Fig10_CSF_CUF.pdf` | Both panels |
| `Fig10_errors.csv` | DOFs, midpoint values and errors relative to LE |
| `Table1_comparison.csv` | Separate comparison with the published numbers |
| `logs/` | Solver output for individual cases |

The comparison reads `Fig10/fig10_reference_table1.csv`. To regenerate the plots from existing profiles without that table, use `(cd Fig10 && python generate_fig10.py --no-paper)`.

## 3. Check how each point is calculated

Each LE9 node contributes 75 section functions after shared section points are counted once. A Taylor expansion of total degree n contributes (n + 1)(n + 2)/2. Multiply by three for the displacement components.

$$
N_{\\mathrm{DOF}}=3\\left(75N_{\\mathrm{LE9}}+N_{\\mathrm{TE}}\\frac{(n+1)(n+2)}{2}\\right)
$$

Use the displacement DOFs before adding constraint multipliers. For example, LE5_TE8 gives 3 × (17 × 75 + 50 × 45) = 10,575. The constrained system has 10,845 rows.

The plot uses an absolute relative displacement error and a signed relative stress error. Use unrounded LE values in both denominators.

$$
e_w=100\\left|\\frac{w-w_{\\mathrm{LE}}}{w_{\\mathrm{LE}}}\\right|,\\qquad
e_{\\sigma}=100\\frac{\\sigma-\\sigma_{\\mathrm{LE}}}{\\sigma_{\\mathrm{LE}}}
$$

| Case | DOFs | Displacement error (%) | Signed stress error (%) |
|---|---:|---:|---:|
| LE | 15,075 | 0.000 | 0.000 |
| TE8 | 9,045 | 25.218 | −14.360 |
| LE13_TE4 | 10,395 | 2.969 | −0.299 |
| LE9_TE7 | 10,629 | 3.609 | +0.451 |
| LE5_TE8 | 10,575 | 11.655 | +0.878 |

At nearly the same model size, LE13_TE4 gives a smaller displacement error than LE5_TE8. Both agree with LE to within 1% in stress at B. This comparison illustrates why the extent of the refined region matters alongside Taylor order. The LE point lies at zero by definition.

## 4. Compare with the paper separately

In the supplied run, 25 of 26 displacement values and 24 of 26 stress values round to the printed Table 1 entries. The authors report stress in units of 100 MPa. Compare in consistent units and retain full precision until the final rounding step.

| Exception | CSF–CUF | Table 1 |
|---|---:|---:|
| LE9_TE8 displacement (mm) | −3.247025 | −3.248 |
| TE5 axial stress (MPa) | 103.971542 | 103.9 |
| TE6 axial stress (MPa) | 178.774294 | 178.7 |
| LE13_TE5 DOFs | 10,863 | 10,963 |

The largest absolute relative differences from the printed values are 0.03003% for displacement and 0.06886% for stress. For LE13_TE5 the assignment gives 3 × (41 × 75 + 26 × 21) = 10,863. The discrepancy remains visible in the comparison. The plot uses the model count.

These checks concern a single observation point. See the [edge profiles](Fig9.md) for spatial variation and the [reconstruction notes](../README.md) for the choice of transverse coordinate.
