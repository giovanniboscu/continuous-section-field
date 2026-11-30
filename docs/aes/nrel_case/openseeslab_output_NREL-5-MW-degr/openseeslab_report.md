# CSF/OpenSees controlled model-comparison report

## Inputs

- YAML file: `NREL-5-MW-degr.yaml`
- Gauss points per element: `2`
- Element counts: `(4, 6, 8, 12, 16, 24, 32)`

## Modelling choices encoded in the script

- The YAML input is loaded only through `CSFReader`.
- Section quantities are obtained from `section_full_analysis(section_field.section(z))`.
- No geometric quantity is reconstructed directly from raw YAML vertices.
- The 3D volume plot is generated from `Visualizer(section_field)`.
- CSF section properties are passed to OpenSees with unit E and G scalars.
- `J_sv_cell` is used as the torsional constant for the closed-cell tower case.
- Beam stiffness is sampled at Gauss integration points through UserDefined beamIntegration.
- The beam line follows the CSF centroidal axis; rigid links connect reference nodes to centroidal nodes.

## Loads

- FY_tip = 1.200000e+06
- MX_tip = 8.000000e+06
- MZ_tip = 3.000000e+06
- WY_dist = 8.000000e+03

## Tip response

| Model | N_elems | CSF section calls | Uy_tip | Rz_tip |
|---|---:|---:|---:|---:|
| uniform 4 | 4 | 13 | 4.51533740e-01 | 1.38413570e-03 |
| uniform 6 | 6 | 19 | 4.51769754e-01 | 1.38329622e-03 |
| uniform 8 | 8 | 25 | 4.50283389e-01 | 1.37837422e-03 |
| uniform 12 | 12 | 37 | 4.51438770e-01 | 1.38221125e-03 |
| uniform 16 | 16 | 49 | 4.51045917e-01 | 1.38107119e-03 |
| uniform 24 | 24 | 73 | 4.51069604e-01 | 1.38111146e-03 |
| uniform 32 | 32 | 97 | 4.51066547e-01 | 1.38110148e-03 |

## Output files

- `openseeslab_tip_response.csv`
- `plot_csf_volume_3d.png`
- `plot_tip_displacement_convergence.png`
- `plot_tip_torsional_rotation_convergence.png`
