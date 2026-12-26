# CSF–CUF I-section benchmarks: model evolution and reproducibility

Companion document: [FEM3D reference and convergence](FEM3D_reproducibility.md). All shell commands run from the benchmark root (`tapper_car_clean`), with the project Python environment active. Units: N, mm, MPa. Reference: E. Carrera and G. Giunta (2010), *Refined Beam Theories Based on a Unified Formulation*, IJAM 2(1), 117–143, [DOI](https://doi.org/10.1142/S1758825110000500), Tables 9–10, l/a=10.

## 1. Physical model: three successive steps

The physical description is independent of the CUF approximation. All models retain exactly three CSF domains: `top_flange`, `web`, `bottom_flange`. The axial coordinate in CSF laws is `z` (0–1000 mm); the solver reports axial position as `x`. The cross-section has flange width 66.6667 mm, flange thickness 25 mm and web thickness 25 mm. Poisson ratio is 0.3 throughout.

| Step | CSF model | Geometry | Material |
|---|---|---|---|
| PC | [double_t_PC.yaml](../models/double_t_PC.yaml) | Constant, web height 100 mm | E=71700 MPa |
| PV | [double_t_PV.yaml](../models/double_t_PV.yaml) | Same as PC | Three continuous E laws |
| TV | [double_t_TV.yaml](../models/double_t_TV.yaml) | Web height 100 → 70 mm; flange width/thickness unchanged | Same laws as PV |

PC → PV isolates material variation. PV → TV introduces geometry variation without changing the material laws or physical domain count. The overall height decreases from 150 to 120 mm in TV. The two flange polygons include collinear interface vertices; these are not additional physical domains.

### Material laws (PV and TV)

With s=z/1000, the absolute Young moduli in MPa are:

- Web: E=71700(1−0.28s²).
- Top flange: E=71700(1−0.4s³).
- Bottom flange: E=71700[1−1.2s(1−s)].

| z [mm] | Web | Top flange | Bottom flange |
|---:|---:|---:|---:|
| 0 | 71700 | 71700 | 71700 |
| 500 | 66681 | 68115 | 50190 |
| 1000 | 51624 | 43020 | 71700 |

**Required correction to the original archive:** `weight_laws` are absolute, not multipliers. Both PV and TV YAMLs must contain:

```yaml
weight_laws:
  - 'web,web:71700.0 * (1.0 - 0.28 * (z / 1000.0)**2)'
  - 'top_flange,top_flange:71700.0 * (1.0 - 0.4 * (z / 1000.0)**3)'
  - 'bottom_flange,bottom_flange:71700.0 * (1.0 - 1.2 * (z / 1000.0) * (1.0 - z / 1000.0))'
```

Keep `shear_weight_laws: ['iso(0.3)']` (G=E/[2(1+ν)]). Earlier results using unscaled E laws are invalid and must not be reused.

## 2. Problems and case files

Each case references its problem YAML, which references the physical CSF model. The same chain is consumed by FEM3D; no independent geometry, material, load or support definition is required there.

| Model | Bending problem | Torsion problem | Baseline cases |
|---|---|---|---|
| PC | [problem](../problem/bending_PC.yaml) | [problem](../problem/torsion_PC.yaml) | [bending](../cases/bending_PC.yaml), [torsion](../cases/torsion_PC.yaml) |
| PV | [problem](../problem/bending_PV.yaml) | [problem](../problem/torsion_PV.yaml) | [bending](../cases/bending_PV.yaml), [torsion](../cases/torsion_PV.yaml) |
| TV | [problem](../problem/bending_TV.yaml) | [problem](../problem/torsion_TV.yaml) | [bending](../cases/bending_TV.yaml), [torsion](../cases/torsion_TV.yaml) |

Bending uses `csf.cuf.adapters.problem.surface_halfwave_transverse_supported`, amplitude −1, bottom flange edge starting at vertex 0. Torsion uses `csf.cuf.adapters.problem.torsion_halfwave_transverse_supported`, amplitude +1, a longitudinal half-wave line-force pair. Both use transverse end supports and an axial gauge. Consult the problem adapter for the precise load and constraint definitions; the TV surface load is integrated over the actual tapered surface.

## 3. From Navier to longitudinal Lagrange FE

The PC benchmark follows the Carrera–Giunta reference using scaled Maclaurin N18 (bending) and N21 (torsion). The implementation uses one `navier_nodal` finite element of order 2, a nodal trigonometric basis, not literally the paper's global one-mode ansatz. Its restricted longitudinal shapes reproduce the reference half-wave behaviour but impose endpoint/shape restrictions on the associated displacement modes. In particular sine-associated terms vanish at the ends; cosine-associated terms need not. For variable geometry and material, the actual response need not follow these prescribed shapes. Lagrange FE was introduced to remove these extra kinematic restrictions, while retaining the same physical supports and loads. It does not remove physical zero-displacement constraints.

PV retains the Navier nodal basis because its global extrema already agree sufficiently with FEM3D. TV uses Lagrange FE for both problems. The TV bending N18→N20 Navier trial barely changed the discrepancy, whereas changing the longitudinal basis at fixed N18 reduced it substantially. This is evidence for the importance of longitudinal kinematics, not a proof of a universal limitation of Navier methods.

| Case | Transverse N | Longitudinal basis | Elements | Order | Equilibrations used for report |
|---|---:|---|---:|---:|---|
| PC bending/torsion | 18/21 | navier_nodal | 1 | 2 | 3 (historical) |
| PV bending/torsion | 18/21 | navier_nodal | 1 | 2 | 3 |
| TV bending/torsion | 18/21 | lagrange | 2 | 6 | 1 |

All use longitudinal Gauss order 30 and fixed polygon Gauss order 6; PV/TV material polynomial degree 3. TV E3 P6 is the longitudinal refinement check.

## 4. Run PC and PV

PC historical reports use `carrera_post` for the dimensionless paper comparison. PV and TV must use `csf.cuf.adapters.output.displacement_post` (no E normalization). Check the `output.adapter` in each YAML before running; the original archive predates this correction. Keep PC paper-format reports separately if switching PC to dimensional output.

```bash
for m in PC PV; do
  for p in bending torsion; do
    time csf-cuf cases/${p}_${m}.yaml
  done
done
cat output/PV/bending/displacement_eq3.txt
cat output/PV/torsion/displacement_eq3.txt
```

Historical PC EQ3 paper-format values: bending (4.050879, 3.039452, 8.745212), torsion (2.291586, 4.936618, 4.672079). See [bending report](../output/PC/bending/table9_style_eq3.txt) and [torsion report](../output/PC/torsion/table10_style_eq3.txt). These are scaled values, not mm. PC historical local FEM checkpoints and timing logs are not available in the supplied archive.

## 5. Run TV baseline and final configurations

```bash
time csf-cuf cases/bending_TV.yaml
# Optional historical N20 Navier trial, if retained:
time csf-cuf cases/bending_TV_N20.yaml
```

Final and refinement cases: [bending E2](../cases/longitudinal_FE/bending_TV_N18_E2_P6.yaml), [bending E3](../cases/longitudinal_FE/bending_TV_N18_E3_P6.yaml), [torsion E2](../cases/longitudinal_FE/torsion_TV_N21_E2_P6.yaml), [torsion E3](../cases/longitudinal_FE/torsion_TV_N21_E3_P6.yaml). If absent, generate the four files from the corrected baseline YAMLs (requires PyYAML):

```bash
python - <<'PY'
from pathlib import Path
import yaml
out = Path('cases/longitudinal_FE'); out.mkdir(exist_ok=True)
for p,n in [('bending',18),('torsion',21)]:
    for e in (2,3):
        d = yaml.safe_load(Path(f'cases/{p}_TV.yaml').read_text())
        name = f'{p}_TV_N{n}_E{e}_P6'
        d['case']['name'] = name
        d['problem']['yaml'] = f'../../problem/{p}_TV.yaml'
        d['longitudinal'].update(elements=e,basis='lagrange',order=6)
        d['solver']['equilibration']['iterations'] = [1]
        d['output'].update(adapter='csf.cuf.adapters.output.displacement_post',directory=f'../../output/TV/longitudinal_FE/{p}_N{n}_E{e}_P6')
        (out/f'{name}.yaml').write_text(yaml.safe_dump(d,sort_keys=False))
PY
for e in 2 3; do
  time csf-cuf cases/longitudinal_FE/bending_TV_N18_E${e}_P6.yaml
  time csf-cuf cases/longitudinal_FE/torsion_TV_N21_E${e}_P6.yaml
  cat output/TV/longitudinal_FE/bending_N18_E${e}_P6/displacement_eq1.txt
  cat output/TV/longitudinal_FE/torsion_N21_E${e}_P6/displacement_eq1.txt
done
```

Historical bending E2/E3 runs performed three equilibrations; EQ1 is selected because the reported extrema are stable across all three. Torsion E2/E3 actually ran one equilibration. The commands above reproduce the selected EQ1 configuration, not the historical three-equilibration timings.

## 6. Numerical results

Report axes: (ux,uy,uz)=(-uz_solver,uy_solver,ux_solver). Bending reports max ux, max |uy|, max uz; torsion reports max |ux|, max |uy|, max uz. Locations use solver coordinates. CUF longitudinal search uses 201 stations. All values below are mm.

| Case | ux criterion | abs uy | uz max |
|---|---:|---:|---:|
| PV bending EQ3 | 8.227142718e-1 | 6.577604687e-3 | 1.831437215e-1 |
| PV torsion EQ3 | 6.784205265e-3 | 1.572791943e-2 | 1.495919672e-3 |
| TV bending Navier N18 EQ3 | 1.069662447 | 7.599817344e-3 | 2.211802241e-1 |
| TV bending Navier N20 EQ3 | 1.069969215 | 7.608342129e-3 | 2.212056783e-1 |
| TV bending E2 EQ1 | 1.093292900 | 8.057293726e-3 | 2.128312845e-1 |
| TV bending E3 EQ1 | 1.093304230 | 8.058517773e-3 | 2.128312659e-1 |
| TV torsion E2 EQ1 | 7.368171721e-3 | 1.542539969e-2 | 1.428781210e-3 |
| TV torsion E3 EQ1 | 7.368136537e-3 | 1.542533888e-2 | 1.428653069e-3 |

Relative longitudinal change = 100 abs(E3−E2)/abs(E2). Bending: 0.00104%, 0.01519%, 0.000009%; torsion: 0.000478%, 0.000394%, 0.008969%. Both pass the adopted 0.1% criterion for all three extrema. Select E2.

Signed FEM error = 100(CUF−FEM)/FEM, using the reference in the [FEM3D document](FEM3D_reproducibility.md).

| Selected case | ux error % | uy error % | uz error % |
|---|---:|---:|---:|
| PV bending | −0.464 | −4.322 | −0.902 |
| PV torsion | −3.266 | −3.565 | +0.042 |
| TV bending | −0.118 | −0.966 | +0.010 |
| TV torsion | −2.280 | −2.866 | −3.990 |

Carrera–Giunta Table 9 N18 reports approximately 0.197%, 1.999%, 0.034% absolute deviations from FEM; Table 10 N21 reports 4.776%, 4.357%, 4.004%. The present operational 5% comparison criterion is not a formal acceptance threshold established by that paper. All four variable cases satisfy it. The comparison concerns global displacement extrema, not stress or full-field convergence.

## 7. Timing and numerical diagnostics

| TV CUF run | Real s | User s | Sys s |
|---|---:|---:|---:|
| Bending Navier N18 | 50.162 | 323.582 | 1.580 |
| Bending Navier N20 | 53.182 | 339.965 | 1.795 |
| Bending E2 (3 eq) | not recorded | — | — |
| Bending E3 (3 eq) | 103.531 | 794.346 | 13.293 |
| Torsion E2 (1 eq) | 78.521 | 475.830 | 10.428 |
| Torsion E3 (1 eq) | 104.585 | 644.754 | 11.839 |

Bending E2 internal elapsed: 82.221 s (not shell wall time). Torsion E2: 9867 primary DOFs, KKT 10880; E3: 14421 primary DOFs, KKT 15434. Dense solver reported rcond 8.48738e−19 and 6.9687e−19 respectively; relative residuals 1.12334e−19 and 1.62573e−19. Small residuals do not guarantee forward accuracy; retain the conditioning warnings. Torsion E2 observed wall-time speedup versus FEM3D is 12.55×; bending E3 (three equilibrations) is 7.56×. Hardware, threads and solver versions must be recorded before claiming a controlled performance benchmark. PC/PV CUF wall times are not available here.
