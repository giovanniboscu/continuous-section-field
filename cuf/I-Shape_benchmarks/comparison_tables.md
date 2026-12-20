# DRAFT

# CSF-CUF and FEM 3D: displacement-extrema comparison

CSF-CUF source directory: `I-Shape_tapered_variable/L9`. Reports read: 48.

The tables compare the three global displacement extrema already printed in the CSF-CUF Carrera reports with the FEM reference triples supplied on the command line. Each component is dimensionless and retains the paper-axis convention, extremum criterion and scale used by its source report.

**Signed percentage difference:** `100 * (CSF-CUF / FEM - 1)`. Positive values indicate a CSF-CUF value above the FEM reference; negative values indicate a value below it. Percentages are calculated from the input values before display rounding.

**Scope:** these are comparisons of reported global extrema, which may occur at different physical locations. They are not displacement-field RMS values, volume integrals, or pointwise comparisons. No additional normalization is applied by this program.

**Reference compatibility:** matching geometry, materials, loading, boundary conditions, coordinate conventions and normalization must be verified separately. The FEM result is a discretized numerical reference, not an assumed exact solution. Stabilization of extrema alone does not establish convergence of the complete displacement field.

**Equilibration handling:** for each load case and refinement level, all available reports have identical printed extrema and are grouped into one row. The program does not average different values and does not require every level to contain the same set of equilibrations.

## Bending - normalized global extrema (Table 9)

| Model | 10 ux* | 1000 abs(uy*) | 100 uz* |
| --- | ---: | ---: | ---: |
| FEM 3D B2 | 9.999964 | 5.378937 | 18.784846 |
| CSF–CUF L9_9 | 10.003324 | 5.393623 | 18.793434 |
| CSF–CUF L9_15 | 10.005029 | 5.395386 | 18.794035 |
| CSF–CUF L9_30 | 10.007161 | 5.399283 | 18.795518 |
| CSF–CUF L9_60 | 10.008368 | 5.401967 | 18.795977 |
| CSF–CUF L9_90 | 10.008591 | 5.402534 | 18.796050 |
| CSF–CUF L9_120 | 10.008661 | 5.402739 | 18.796069 |

## Bending - signed differences relative to FEM 3D (%)

| Model | ux | uy | uz |
| --- | ---: | ---: | ---: |
| L9_9 | +0.034 | +0.273 | +0.046 |
| L9_15 | +0.051 | +0.306 | +0.049 |
| L9_30 | +0.072 | +0.378 | +0.057 |
| L9_60 | +0.084 | +0.428 | +0.059 |
| L9_90 | +0.086 | +0.439 | +0.060 |
| L9_120 | +0.087 | +0.443 | +0.060 |

## Torsion - normalized global extrema (Table 10)

| Model | 10 abs(ux*) | 10 abs(uy*) | 100 uz* |
| --- | ---: | ---: | ---: |
| FEM 3D tapered T2 (80 x 8 x 8) | 3.053334 | 4.908348 | 5.174285 |
| CSF–CUF L9_9 | 2.932136 | 4.734697 | 4.970079 |
| CSF–CUF L9_15 | 2.989322 | 4.822283 | 5.067255 |
| CSF–CUF L9_30 | 3.033553 | 4.883111 | 5.139182 |
| CSF–CUF L9_60 | 3.049251 | 4.907055 | 5.172362 |
| CSF–CUF L9_90 | 3.051766 | 4.911054 | 5.178081 |
| CSF–CUF L9_120 | 3.052508 | 4.912254 | 5.179875 |

## Torsion - signed differences relative to FEM 3D (%)

| Model | ux | uy | uz |
| --- | ---: | ---: | ---: |
| L9_9 | -3.969 | -3.538 | -3.947 |
| L9_15 | -2.096 | -1.753 | -2.068 |
| L9_30 | -0.648 | -0.514 | -0.678 |
| L9_60 | -0.134 | -0.026 | -0.037 |
| L9_90 | -0.051 | +0.055 | +0.073 |
| L9_120 | -0.027 | +0.080 | +0.108 |


## Discussion of numerical results

For a detailed discussion of the displacement-extrema comparison,
refinement trends, and self-convergence results, see
[Discussion of displacement comparison and refinement results](./discussion.md).
