## Carrera–Giunta (2010), Tables 9 and 10 - Maclaurin / `navier_nodal` reproducibility

This README reproduces the **CSF–CUF displacement benchmarks** for the prismatic I-shaped beam in Carrera and Giunta (2010), **Table 9 (bending)** and **Table 10 (torsion)**, for the case **`l/a = 10`**. It uses:

- a global **`scaled_maclaurin`** transverse expansion, with order `N` varied across the published table rows;
- a longitudinal **`navier_nodal`** trigonometric finite-element basis;
- the original physical I-section and the corresponding half-wave load cases;
- the existing Carrera-style postprocessor and its saved displacement maxima.

This is a **separate reproduction workflow** from the one using the standard longitudinal Lagrange basis, and from the 15-domain L9 / OpenSees H8 comparisons. It does **not** solve any FEM3D problem.

> **Important distinction:** `navier_nodal` is a *nodal trigonometric finite-element basis*, not the paper's global, one-mode analytical Navier ansatz. The two must not be described as mathematically identical merely because the numerical maxima agree.

The final comparison, at the **three-decimal precision published in the article**, is generated as:

```text
log/carrera_giunta_comparison_eq3.txt
```

This file compares the published Carrera–Giunta values with the corresponding CSF–CUF values after rounding to three decimals. The parentheses contain the signed difference **rounded CSF–CUF minus published value**, not a percentage.

## 1. Reference and numerical model

E. Carrera and G. Giunta, *Refined Beam Theories Based on a Unified Formulation*, **International Journal of Applied Mechanics**, 2(1), 117–143 (2010), DOI: [10.1142/S1758825110000500](https://doi.org/10.1142/S1758825110000500), Section 6.2, Tables 9 and 10.

For this benchmark the prismatic beam has `a = 100 mm`, `b = 66.6667 mm`, flange thickness `s1 = 25 mm`, web thickness `s2 = 25 mm`, beam length `l = 1000 mm`, homogeneous elastic modulus `E = 71700 MPa`, and Poisson ratio `nu = 0.3`.

The project keeps the physical geometry, material, and load definitions separate from the chosen CUF expansion:

```text
cases/table9navier/maclaurin_table9_N01_navier_nodal.yaml
    -> problems/bending_surface_halfwave.yaml
       -> models/carrera_double_t_prismatic_csf.yaml
    -> csf.cuf.adapters.problem.surface_halfwave_transverse_supported
    -> validation/carrera_post.py

cases/table10navier/maclaurin_table10_N01_navier_nodal.yaml
    -> problems/torsion_halfwave.yaml
       -> models/carrera_double_t_prismatic_csf.yaml
    -> csf.cuf.adapters.problem.torsion_halfwave_transverse_supported
    -> validation/carrera_post.py
```

Both physical problems use the same three-region CSF representation of the I-section. The bending problem applies a half-wave surface load; the torsion problem applies a half-wave torsional line-load pair. No geometric or constitutive data are changed when the Maclaurin order is changed.

The existing Navier-nodal case definitions use these settings:

```yaml
cuf:
  basis: scaled_maclaurin
  order: 1  # changes with the case file

longitudinal:
  method: finite_element
  elements: 1
  basis: navier_nodal
  order: 2
  gauss_order: 30

section_integration:
  method: fixed_gauss_polygon
  gauss_order: 6

solver:
  equilibration:
    iterations: 4
```

The `eq3` suffix denotes the report from **KKT equilibration iteration 3**. It does not identify a different material, a different transverse order, or a separate physical benchmark.

## 2. Install from a clean checkout (macOS / Linux)

From the desired working directory:

```bash
git clone --depth 1 https://github.com/giovanniboscu/continuous-section-field.git
cd continuous-section-field

git rev-parse HEAD

python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e .

cd cuf/refined_beam_theories_tables_9_10
```

All subsequent commands assume the current working directory is:

```text
continuous-section-field/cuf/refined_beam_theories_tables_9_10/
```

Check that the intended Navier cases and comparison helper are available:

```bash
test -f cases/table9navier/maclaurin_table9_N01_navier_nodal.yaml
test -f cases/table10navier/maclaurin_table10_N01_navier_nodal.yaml
test -f carrera_giunta_tables_delta.py
command -v csf-cuf
```

If `carrera_giunta_tables_delta.py` is not present in the checkout, place the companion copy of that **existing comparison helper** in this directory before Step 5. The helper is independent of the structural solver and reads existing reports; it must not be confused with `run_tables_9_10.py`, which may select a different case family.

## 3. Run a single Navier-nodal case

For example, reproduce the order-10 bending result:

```bash
time csf-cuf cases/table9navier/maclaurin_table9_N10_navier_nodal.yaml
```

Or the published order-21 torsion result:

```bash
time csf-cuf cases/table10navier/maclaurin_table10_N21_navier_nodal.yaml
```

The two case families use **two-digit order numbers in YAML filenames** (`N01`, `N02`, ...), but **un-padded numbers in output directory names** (`table9_N1_navier_nodal`, `table10_N2_navier_nodal`, ...).

For example, the expected source for the three-decimal comparison for Table 9, `N = 10`, is:

```text
output/taper00_prismatic/table9_N10_navier_nodal/table9_style_eq3.txt
```

The report contains the `GLOBAL MAXIMUM DISPLACEMENTS - PAPER FORMAT` block, the maxima locations, and requested section responses. The postprocessor applies the original paper's normalization; no independent normalization is introduced in the comparison step.

## 4. Reproduce the **published order sequence** (both tables)

The original paper does **not** tabulate every order above `N = 10`. For a directly comparable reproduction, run exactly:

| Benchmark | Published transverse orders | Total cases |
|---|---|---:|
| Table 9 - bending | `1 2 3 4 5 6 7 8 9 10 18` | 11 |
| Table 10 - torsion | `1 2 3 4 5 6 7 8 9 10 19 20 21` | 13 |

The following commands work in **macOS zsh and bash**. They **skip a case only when its `eq3` report already exists and is non-empty**. Missing cases stop the sequence; existing files are not overwritten merely to regenerate the comparison table.

```bash
(
    set -e

    run_case() {
        table="$1"
        n="$2"
        id=$(printf '%02d' "$n")
        case_file="cases/table${table}navier/maclaurin_table${table}_N${id}_navier_nodal.yaml"
        report="output/taper00_prismatic/table${table}_N${n}_navier_nodal/table${table}_style_eq3.txt"

        if [ ! -f "$case_file" ]; then
            echo "Missing case: $case_file" >&2
            return 1
        fi
        if [ -s "$report" ]; then
            echo "SKIP Table ${table}, N=${n}: existing eq3 report"
            return 0
        fi

        echo "RUN  Table ${table}, N=${n}"
        csf-cuf "$case_file" || return 1
        if [ ! -s "$report" ]; then
            echo "Missing eq3 report after solve: $report" >&2
            return 1
        fi
    }

    for n in 1 2 3 4 5 6 7 8 9 10 18; do
        run_case 9 "$n"
    done

    for n in 1 2 3 4 5 6 7 8 9 10 19 20 21; do
        run_case 10 "$n"
    done
)
```


Here are the expanded standalone commands:

```

csf-cuf cases/table9navier/maclaurin_table9_N01_navier_nodal.yaml
csf-cuf cases/table9navier/maclaurin_table9_N02_navier_nodal.yaml
csf-cuf cases/table9navier/maclaurin_table9_N03_navier_nodal.yaml
csf-cuf cases/table9navier/maclaurin_table9_N04_navier_nodal.yaml
csf-cuf cases/table9navier/maclaurin_table9_N05_navier_nodal.yaml
csf-cuf cases/table9navier/maclaurin_table9_N06_navier_nodal.yaml
csf-cuf cases/table9navier/maclaurin_table9_N07_navier_nodal.yaml
csf-cuf cases/table9navier/maclaurin_table9_N08_navier_nodal.yaml
csf-cuf cases/table9navier/maclaurin_table9_N09_navier_nodal.yaml
csf-cuf cases/table9navier/maclaurin_table9_N10_navier_nodal.yaml
csf-cuf cases/table9navier/maclaurin_table9_N18_navier_nodal.yaml
csf-cuf cases/table10navier/maclaurin_table10_N01_navier_nodal.yaml
csf-cuf cases/table10navier/maclaurin_table10_N02_navier_nodal.yaml
csf-cuf cases/table10navier/maclaurin_table10_N03_navier_nodal.yaml
csf-cuf cases/table10navier/maclaurin_table10_N04_navier_nodal.yaml
csf-cuf cases/table10navier/maclaurin_table10_N05_navier_nodal.yaml
csf-cuf cases/table10navier/maclaurin_table10_N06_navier_nodal.yaml
csf-cuf cases/table10navier/maclaurin_table10_N07_navier_nodal.yaml
csf-cuf cases/table10navier/maclaurin_table10_N08_navier_nodal.yaml
csf-cuf cases/table10navier/maclaurin_table10_N09_navier_nodal.yaml
csf-cuf cases/table10navier/maclaurin_table10_N10_navier_nodal.yaml
csf-cuf cases/table10navier/maclaurin_table10_N19_navier_nodal.yaml
csf-cuf cases/table10navier/maclaurin_table10_N20_navier_nodal.yaml
csf-cuf cases/table10navier/maclaurin_table10_N21_navier_nodal.yaml

```



The individual case outputs remain in their normal directories; **no additional FEM3D solve** is involved. If a previously saved report has a different equilibration configuration or is stale, inspect the case and rerun that case explicitly rather than assuming a non-empty TXT guarantees numerical freshness.

The generic `run_tables_9_10.py` runner is **not the command used here**: depending on its implementation, it may discover a different Maclaurin case family or execute the intermediate orders that are not printed in the original article. The explicit two loops above select exactly the Navier-nodal cases required for this comparison.

## 5. Generate the Carrera–Giunta comparison TXT, `eq3`

After the selected `eq3` reports exist, execute **only postprocessing**:

```bash
mkdir -p log
python3 carrera_giunta_tables_delta.py --eq 3 --table both \
  > log/carrera_giunta_comparison_eq3.tmp && \
  mv log/carrera_giunta_comparison_eq3.tmp log/carrera_giunta_comparison_eq3.txt

cat log/carrera_giunta_comparison_eq3.txt
```

The existing `carrera_giunta_tables_delta.py` helper:

1. reads the actual `output/taper00_prismatic/table{9,10}_N{N}_navier_nodal/table{9,10}_style_eq3.txt` reports;
2. extracts exactly three paper-format displacement maxima for each order published in 2010;
3. rounds the calculated CSF–CUF values to **three decimal places**, matching the published values;
4. computes `difference = rounded CSF–CUF − published Carrera–Giunta`, also to three decimals;
5. prints the Table 9 and Table 10 comparisons and independently writes `log/carrera_giunta_table9_eq3.txt` and `log/carrera_giunta_table10_eq3.txt`.

The shell redirection above additionally saves the two printed comparisons together as:

```text
log/carrera_giunta_comparison_eq3.txt
```

The temporary file is renamed **only if the comparison script completes successfully**, so a missing source report does not replace an earlier valid combined comparison. This step **does not rerun CUF**, recompute displacements, or use FEM3D results.

For example, a printed value such as `3.040 (-0.001)` means that the paper reports `3.040`, while CSF–CUF rounds to `3.039` at the same precision. Parentheses are signed differences, **not** percentages and **not** raw CSF–CUF values.

### Normalized components

Table 9 (bending):

```text
10 u_x,max*      10^3 |u_y,max*|      10^2 u_z,max*
```

Table 10 (torsion):

```text
10 |u_x,max*|    10 |u_y,max*|        10^2 u_z,max*
```

Do **not** exchange the two different `u_y` scale factors (Table 9: `10^3`; Table 10: `10`). The report value precision and the three-decimal *comparison* precision serve different purposes; retain the full original case reports for auditability.

## 6. Interpret the comparison

- A zero difference at three decimals means agreement **at the published precision**, not mathematical identity of the complete fields or their coefficients.
- At `N = 1`, Carrera and Giunta use a **Poisson-locking constitutive correction** not applied in the standard CSF–CUF cases. Consequently, differences at this order are not directly attributable to the transverse expansion itself. This is **Poisson locking**, not a blanket claim about shear-locking or MITC.
- The different reported `eq` equilibrations are solver variants of the **same** physical problem; they are not new CUF approximation orders.
- The comparison concerns **global displacement maxima** in Tables 9 and 10. It does not by itself establish the convergence of stress components, section resultants, or the full three-dimensional displacement field.

## 7. Minimal reproducibility checklist

From the repository root, record the source revision with `git rev-parse HEAD`, activate the project environment, enter `cuf/refined_beam_theories_tables_9_10`, execute the two loops in Step 4, and then run Step 5.

Verify the final files:

```bash
test -s log/carrera_giunta_comparison_eq3.txt
test -s log/carrera_giunta_table9_eq3.txt
test -s log/carrera_giunta_table10_eq3.txt
```

The original per-case TXT reports and NPZ checkpoints provide the numerical provenance. The comparison TXT is a reproducible, paper-precision summary of those existing results.
