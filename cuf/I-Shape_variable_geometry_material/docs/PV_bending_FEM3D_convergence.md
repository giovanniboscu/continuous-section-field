# FEM3D convergence — PV bending

## Model and scope

Prismatic I-section with longitudinally varying material (PV), three physical CSF polygons, bending under actual surface half-wave loading in global z. Driver: `fem_driver_v2_2_0.py`, OpenSees H8. Case: `cases/bending_PV.yaml`.

The material laws return absolute Young's moduli in MPa, with reference value 71700 MPa. All displacement results below are dimensional (mm), without normalization. Reported components follow the Carrera convention: `ux = -uz_solver`, `uy = uy_solver`, `uz = ux_solver`.

## Reproduction commands

Run from the `tapper_car_clean` directory, with the project environment activated and the corrected PV model and dimensional postprocessor available.

```bash
for nx in 80 160 320; do
    dir="output/PV/fem_bending/${nx}_8_8"
    mkdir -p "$dir"
    time python fem_driver_v2_2_0.py \
        cases/bending_PV.yaml "$dir/solution.npz" \
        --nx "$nx" --nu 8 --nv 8
    python fem_displacement_tables.py "$dir/solution.npz" \
        | tee "$dir/displacement.txt"
done
```

All three runs returned `status=solved_opensees`. Each used three CSF domains, two CSF interface pairs and 1533 constrained DOFs. The applied resultant was Fz = -42441.31815784 N and My = 2.12206591e7 N mm.

## Mesh sizes and execution times

| nx | nu | nv | H8 elements | Nodes | Wall time |
|---:|---:|---:|---:|---:|---:|
| 80 | 8 | 8 | 26880 | 31023 | 2m 8.404s |
| 160 | 8 | 8 | 53760 | 61663 | 4m 55.190s |
| 320 | 8 | 8 | 107520 | 122943 | 12m 49.079s |

## Global displacement maxima (mm)

| Mesh | ux max | abs(uy) max | uz max |
|---|---:|---:|---:|
| 80x8x8 | 8.247056085e-01 | 6.861645476e-03 | 1.844172845e-01 |
| 160x8x8 | 8.262045781e-01 | 6.871819550e-03 | 1.847321873e-01 |
| 320x8x8 | 8.265480527e-01 | 6.874696133e-03 | 1.848110668e-01 |

## Longitudinal convergence

For each reported maximum q, the relative change is `100 * abs(q_fine - q_coarse) / abs(q_coarse)`.

| Refinement | ux | abs(uy) | uz |
|---|---:|---:|---:|
| 80 to 160 | 0.1818% | 0.1483% | 0.1708% |
| 160 to 320 | 0.0416% | 0.0419% | 0.0427% |

All three changes for the final refinement are below the adopted 0.1% tolerance.

## Selected FEM3D reference

`output/PV/fem_bending/320_8_8/solution.npz`

Locations of the selected reference maxima (solver coordinates, mm):

| Component | Signed displacement (mm) | x | y | z |
|---|---:|---:|---:|---:|
| ux | 8.265480527e-01 | 506.250 | -33.333 | -50.000 |
| uy | -6.874696133e-03 | 509.375 | 33.333 | -75.000 |
| uz | 1.848110668e-01 | 1000.000 | 0.000 | -75.000 |

## Comparison with CSF-CUF

Maclaurin N18, three physical polygons, existing longitudinal Navier configuration. Reproduce with:

```bash
csf-cuf cases/bending_PV.yaml
cat output/PV/bending/displacement_eq3.txt
```

Signed relative difference: `100 * (q_CUF - q_FEM) / abs(q_FEM)`.

| Component | CSF-CUF eq3 (mm) | FEM reference (mm) | Relative difference |
|---|---:|---:|---:|
| ux max | 8.227142718e-01 | 8.265480527e-01 | -0.464% |
| abs(uy) max | 6.577604687e-03 | 6.874696133e-03 | -4.322% |
| uz max | 1.831437215e-01 | 1.848110668e-01 | -0.902% |

## Conclusion and limitations

The 320x8x8 mesh is selected as the FEM3D reference for the present exploratory displacement study. Longitudinal convergence of the three global displacement maxima is verified at fixed transverse resolution (nu=nv=8). Independent transverse convergence, full-field displacement convergence and stress convergence have not been established. FEM extrema are nodal, whereas CUF extrema are searched over the transverse field at 201 longitudinal stations. The reported execution times and numerical results are taken from the supplied run logs; no additional simulations were performed.
