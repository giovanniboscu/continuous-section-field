# DRAFT

# CSF–CUF transverse refinement of a tapered I-beam with variable material

The study includes **six transverse discretizations: 9, 15, 30, 60, 90 and 120 domains**, with bending and torsion at each level. The new nine-domain level is stored in `L9_9/`; the `L9` prefix identifies the sectional interpolation, not the number of domains.

Each level owns one physical model. Both load cases refer to it through
`model.csf_yaml: ../model.yaml` in their respective problem files.
Keep each level together when moving it. The two solver runs write to
separate `output/solution` folders. The original case names are preserved.

| Domains | CSF model | Bending input | Torsion input |
|---:|---|---|---|
| 9 | [model](L9_9/model.yaml) | [case](L9_9/tapered_bending/case.yaml) · [problem](L9_9/tapered_bending/problem.yaml) | [case](L9_9/tapered_torsion/case.yaml) · [problem](L9_9/tapered_torsion/problem.yaml) |
| 15 | [model](L9_15/model.yaml) | [case](L9_15/tapered_bending/case.yaml) · [problem](L9_15/tapered_bending/problem.yaml) | [case](L9_15/tapered_torsion/case.yaml) · [problem](L9_15/tapered_torsion/problem.yaml) |
| 30 | [model](L9_30/model.yaml) | [case](L9_30/tapered_bending/case.yaml) · [problem](L9_30/tapered_bending/problem.yaml) | [case](L9_30/tapered_torsion/case.yaml) · [problem](L9_30/tapered_torsion/problem.yaml) |
| 60 | [model](L9_60/model.yaml) | [case](L9_60/tapered_bending/case.yaml) · [problem](L9_60/tapered_bending/problem.yaml) | [case](L9_60/tapered_torsion/case.yaml) · [problem](L9_60/tapered_torsion/problem.yaml) |
| 90 | [model](L9_90/model.yaml) | [case](L9_90/tapered_bending/case.yaml) · [problem](L9_90/tapered_bending/problem.yaml) | [case](L9_90/tapered_torsion/case.yaml) · [problem](L9_90/tapered_torsion/problem.yaml) |
| 120 | [model](L9_120/model.yaml) | [case](L9_120/tapered_bending/case.yaml) · [problem](L9_120/tapered_bending/problem.yaml) | [case](L9_120/tapered_torsion/case.yaml) · [problem](L9_120/tapered_torsion/problem.yaml) |

## Reproduce the study

Place this README in the study directory alongside `L9_9/`, `L9_15/`, `L9_30/`, `L9_60/`, `L9_90/`, `L9_120/` and the processing scripts. Extract the supplied `L9_9.zip` there, preserving its directory structure.

 Wait for any active solver to finish before starting it. Use a clean copy for a fresh run or use `bash run.sh all` to overwrite previous runs. Inspect `output/run.log` inside each load-case directory for solver diagnostics and MITC checks.

To run the new nine-domain level manually:

```bash
csf-cuf L9_9/tapered_bending/case.yaml
csf-cuf L9_9/tapered_torsion/case.yaml
```

The other levels use the same command structure with their corresponding directory names. The optional `L9_30/action.yaml` supports geometry inspection only.

## Discretization and analysis settings

Bending uses **5 longitudinal elements of order 8**, MITC off and equilibrations **eq1–3**. Torsion uses **12 longitudinal elements of order 9**, MITC on and equilibrations **eq1–5**. These settings are also present in the supplied `L9_9` case files.

The nine-domain section contains three top-flange polygons, three web polygons and three bottom-flange polygons. Its bottom-flange polygon names are `bottom_flange_left`, `bottom_flange_center` and `bottom_flange_right`. The bending input selects their exterior bottom edges; internal interfaces are excluded.

The existing 15-to-30 refinement splits along y. The 60-, 90- and 120-domain partitions split the 30-domain rectangles along z into 2, 3 and 4 parts respectively. The 60-domain order follows z rows then y columns. The nine-domain level is an additional partition; do not infer a nested 9-to-15 subdivision from the domain counts alone.

## Compare displacements

For each load and equilibration, `rms.cjs` reconstructs the fields and integrates over physical intersections. For each component and the vector, divide the volume RMS of the difference by the volume RMS of the finer solution and multiply by 100. The vector uses the sum of squared components. The finest solution is a numerical reference, not an exact solution.

- `rms.csv` contains all unordered pairs of levels at 12 × 3 × 3 Gauss points per integration subdomain. `check.csv` repeats them at 16 × 4 × 4.
- With six levels there are **15 pairs per load and equilibration**. The new pairs are 9–15, 9–30, 9–60, 9–90 and 9–120.
- Each pair and equilibration has four entries: `u`, `ux`, `uy` and `uz`.
- `sintesi.csv` gives eq3 and the range across equilibrations in percentage points. ND marks unavailable entries. Include the new pairs involving 9 domains.
- `convergenza.png` compares eq3 against 120 domains, using **9, 15, 30, 60 and 90 domains** on the horizontal axis.

### Expected complete-study counts

| Load | Levels | Equilibrations per level | Checkpoints | Pairs per equilibration | Rows per detailed CSV |
|---|---:|---:|---:|---:|---:|
| Bending | 6 | 3 | 18 | 15 | 180 |
| Torsion | 6 | 5 | 30 | 15 | 300 |
| **Total** | **6 distinct levels** | — | **48** | — | **480** |

The detailed row counts apply separately to `rms.csv` and `check.csv`, excluding their header rows. For the complete study: `15 pairs × (3 bending + 5 torsion equilibrations) × 4 components = 480 rows`.

### Supplied files and incomplete runs

The supplied `L9_9.zip` contains all **eight checkpoint files** for that level: bending eq1–3 and torsion eq1–5. Their paths are:

```text
L9_9/tapered_bending/output/solution/tapered_bending_L9_9_eq1.cuf.npz
L9_9/tapered_bending/output/solution/tapered_bending_L9_9_eq2.cuf.npz
L9_9/tapered_bending/output/solution/tapered_bending_L9_9_eq3.cuf.npz
L9_9/tapered_torsion/output/solution/tapered_torsion_L9_9_eq1.cuf.npz
L9_9/tapered_torsion/output/solution/tapered_torsion_L9_9_eq2.cuf.npz
L9_9/tapered_torsion/output/solution/tapered_torsion_L9_9_eq3.cuf.npz
L9_9/tapered_torsion/output/solution/tapered_torsion_L9_9_eq4.cuf.npz
L9_9/tapered_torsion/output/solution/tapered_torsion_L9_9_eq5.cuf.npz
```

The previous README reported that the five torsion checkpoints at 60 domains were missing. Their current availability has not been rechecked here. **If those are still the only missing checkpoints**, the six-level study has **43 checkpoints** and produces **380 rows per detailed CSV**: 180 bending rows and 200 torsion rows. The missing torsion group removes five pairs involving 60 domains, each with five equilibrations and four components, for a total of 100 unavailable rows.

Thus the earlier five-level counts of **40/35 checkpoints** and **320/240 rows** become **48/43 checkpoints** and **480/380 rows**, respectively. Other missing groups give different totals; do not treat every incomplete dataset as a 380-row case. Run processing only after all intended solver outputs have finished writing.
