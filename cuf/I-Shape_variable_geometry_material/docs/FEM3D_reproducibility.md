# FEM3D OpenSees H8 reference: shared CSF model and reproducibility

Companion: [CSF–CUF model evolution and reproducibility](CSF_CUF_reproducibility.md). Run commands from `tapper_car_clean` with CSF–CUF, NumPy and OpenSeesPy installed in the active Python environment.

## 1. One physical model, two numerical discretizations

The [FEM3D driver v2.2.0](../fem_driver_v2_2_0.py) is an independent H8 displacement discretization using the **same CSF physical geometry, constitutive material laws, load definition and boundary-condition model as CSF–CUF**. It reads the same case → problem → CSF model chain through the project APIs and problem adapters. There is no separate hand-built FEM physical model. CUF expansion orders and longitudinal basis do not define the H8 mesh: `--nx`, `--nu`, `--nv` control that discretization.

| Model | CSF model | Bending case / problem | Torsion case / problem |
|---|---|---|---|
| PC | [model](../models/double_t_PC.yaml) | [case](../cases/bending_PC.yaml) / [problem](../problem/bending_PC.yaml) | [case](../cases/torsion_PC.yaml) / [problem](../problem/torsion_PC.yaml) |
| PV | [model](../models/double_t_PV.yaml) | [case](../cases/bending_PV.yaml) / [problem](../problem/bending_PV.yaml) | [case](../cases/torsion_PV.yaml) / [problem](../problem/torsion_PV.yaml) |
| TV | [model](../models/double_t_TV.yaml) | [case](../cases/bending_TV.yaml) / [problem](../problem/bending_TV.yaml) | [case](../cases/torsion_TV.yaml) / [problem](../problem/torsion_TV.yaml) |

The same three physical domains remain throughout. The driver creates conforming quadrilateral cross-section subdivisions, including partial-side interfaces, and extrudes them along the axis into H8 bricks. Numerical subdivisions do not create new CSF physical domains. The driver checks positive H8 Jacobians and uses the CSF constitutive matrix at each brick's volume centroid (constant within that brick). Thus the continuous physical material is approximated piecewise in FEM3D, rather than represented exactly throughout each brick. The load adapter supplies the half-wave surface load or line-force pair; the driver integrates equivalent nodal loads and applies transverse end supports plus the axial gauge. The two methods share the physical problem, not identical numerical quadrature or discretization.

**Before running:** verify absolute E laws in both PV and TV models as described in the [companion document](CSF_CUF_reproducibility.md#material-laws-pv-and-tv). Earlier unscaled E checkpoints are invalid. Use [fem_displacement_tables.py](../fem_displacement_tables.py), not `fem_carrera_tables.py`, for dimensional comparisons.

## 2. Reproduce the FEM3D convergence runs

For each PV/TV problem, refine only the axial mesh: nx=80,160,320, with nu=nv=8 fixed. The following commands reproduce all twelve recorded runs and retain new timing logs (historical times below were obtained with shell `time`).

```bash
set -o pipefail
for m in PV TV; do
  for p in bending torsion; do
    for nx in 80 160 320; do
      d=output/${m}/fem_${p}/${nx}_8_8
      mkdir -p "$d"
      { time python fem_driver_v2_2_0.py \
          cases/${p}_${m}.yaml "$d/solution.npz" \
          --nx "$nx" --nu 8 --nv 8; } 2>&1 | tee "$d/run.log" || exit 1
      python fem_displacement_tables.py "$d/solution.npz" \
          | tee "$d/displacement.txt" || exit 1
    done
  done
done
```

For PC, the original README refers to historical checkpoints `output/PC/fem3d/bending_80_8_8.npz` and `output/PC/fem3d/torsion_80_8_9.npz`, not included in the supplied archive. Recover these and their logs or run the same loop with `m=PC` to establish a new, consistently refined reference; do not label new PC runs as historical measurements. For the historical dimensionless comparison, use `fem_carrera_tables.py` with explicit `--model models/double_t_PC.yaml --problem problem/bending_PC.yaml` (or torsion problem).

## 3. Mesh and loads

| nx | nu | nv | H8 | Nodes | Primary DOFs (before constraints) |
|---:|---:|---:|---:|---:|---:|
| 80 | 8 | 8 | 26880 | 31023 | 93069 |
| 160 | 8 | 8 | 53760 | 61663 | 184989 |
| 320 | 8 | 8 | 107520 | 122943 | 368829 |

All twelve PV/TV runs solved in OpenSees, with three domains, two CSF interface pairs and 1533 constrained DOFs reported. Bending load `actual_surface_halfwave_global_z`: PV Fz=−42441.31815784 N, TV Fz=−42446.09253759 N; My approximately 2.12206591e7 and 2.12230463e7 Nmm respectively. Torsion load `torsion_halfwave_line_pair_global_z_dx`: net force approximately zero, Mx=−4.24413182e4 Nmm in both models. The small change in bending resultant is consistent with integration on the actual tapered surface.

## 4. Displacement convergence

Dimensional mm, same component convention and extrema criteria as [CSF–CUF](CSF_CUF_reproducibility.md#6-numerical-results). H8 component extrema are attained at nodes because trilinear shape functions are nonnegative on the reference cube. Relative change = 100 abs(fine−coarse)/abs(coarse). Require less than 0.1% for each of the three maxima.

| Case | nx | ux criterion | abs uy | uz max |
|---|---:|---:|---:|---:|
| PV bending | 80 | 8.247056085e-1 | 6.861645476e-3 | 1.844172845e-1 |
| PV bending | 160 | 8.262045781e-1 | 6.871819550e-3 | 1.847321873e-1 |
| PV bending | 320 | 8.265480527e-1 | 6.874696133e-3 | 1.848110668e-1 |
| PV torsion | 80 | 7.004840316e-3 | 1.627842476e-2 | 1.492565572e-3 |
| PV torsion | 160 | 7.011581822e-3 | 1.630264440e-2 | 1.494743400e-3 |
| PV torsion | 320 | 7.013269604e-3 | 1.630937883e-2 | 1.495289670e-3 |
| TV bending | 80 | 1.091745087 | 8.117011748e-3 | 2.122852386e-1 |
| TV bending | 160 | 1.094000373 | 8.132125729e-3 | 2.127054788e-1 |
| TV bending | 320 | 1.094585785 | 8.135913688e-3 | 2.128107558e-1 |
| TV torsion | 80 | 7.532623155e-3 | 1.585570636e-2 | 1.485513905e-3 |
| TV torsion | 160 | 7.538577224e-3 | 1.587547413e-2 | 1.487642787e-3 |
| TV torsion | 320 | 7.540077469e-3 | 1.588045402e-2 | 1.488166377e-3 |

| Case | 80→160 ux/uy/uz [%] | 160→320 ux/uy/uz [%] |
|---|---|---|
| PV bending | 0.1818 / 0.1483 / 0.1708 | 0.0416 / 0.0419 / 0.0427 |
| PV torsion | 0.0962 / 0.1488 / 0.1459 | 0.0241 / 0.0413 / 0.0365 |
| TV bending | 0.2066 / 0.1862 / 0.1980 | 0.0535 / 0.0466 / 0.0495 |
| TV torsion | 0.0790 / 0.1247 / 0.1433 | 0.0199 / 0.0314 / 0.0352 |

Select 320×8×8 for all four variable cases. This establishes axial refinement stability of the three extrema at fixed transverse resolution; independent transverse convergence, stress convergence and full-field convergence have not been established.

## 5. Recorded performance

Times in seconds, from the actual shell `time` logs.

| Case | nx | Real | User | Sys |
|---|---:|---:|---:|---:|
| PV bending | 80 | 128.404 | 130.979 | 1.561 |
| PV bending | 160 | 295.190 | 295.543 | 3.880 |
| PV bending | 320 | 769.079 | 763.034 | 10.240 |
| PV torsion | 80 | 129.590 | 132.168 | 1.662 |
| PV torsion | 160 | 294.669 | 295.708 | 3.181 |
| PV torsion | 320 | 752.496 | 747.563 | 9.164 |
| TV bending | 80 | 125.552 | 128.404 | 1.391 |
| TV bending | 160 | 301.856 | 302.915 | 3.180 |
| TV bending | 320 | 782.448 | 777.199 | 9.454 |
| TV torsion | 80 | 164.750 | 167.361 | 1.631 |
| TV torsion | 160 | 426.328 | 426.629 | 3.921 |
| TV torsion | 320 | 985.202 | 976.459 | 12.898 |

Compare with the [CSF–CUF timing table](CSF_CUF_reproducibility.md#7-timing-and-numerical-diagnostics). Observed wall-time ratios are not controlled hardware-independent speedups. Record hardware, software versions, thread settings and solver configurations for publication.

## 6. Selected reference checkpoints

- [PV bending](../output/PV/fem_bending/320_8_8/solution.npz) / [report](../output/PV/fem_bending/320_8_8/displacement.txt)
- [PV torsion](../output/PV/fem_torsion/320_8_8/solution.npz) / [report](../output/PV/fem_torsion/320_8_8/displacement.txt)
- [TV bending](../output/TV/fem_bending/320_8_8/solution.npz) / [report](../output/TV/fem_bending/320_8_8/displacement.txt)
- [TV torsion](../output/TV/fem_torsion/320_8_8/solution.npz) / [report](../output/TV/fem_torsion/320_8_8/displacement.txt)

These paths correspond to the recorded local executions. The documentation package does not contain the new NPZ files; retain them in the benchmark tree or regenerate using Section 2. The driver checkpoints include mesh, displacement, loads, reactions, material and native OpenSees stress data. Do not mix the original invalid TV checkpoints with the corrected reference set.
