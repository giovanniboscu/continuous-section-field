# DRAFT

## Discussion of displacement comparison and refinement results

The results show distinct numerical behaviours under bending and torsion, despite the use of the same CSF–CUF framework and transverse refinement sequence. Their significance lies not only in the close agreement with the FEM 3D reference but also in the systematic evolution of the displacement extrema with sectional refinement.

### Bending

![Bending: signed differences relative to FEM 3D](img/bending_displacement_differences.png)

**Figure 1.** Signed percentage differences between the normalized CSF–CUF and FEM 3D global displacement extrema under bending.

Even with nine L9 sectional domains, all three displacement extrema are close to the FEM 3D reference. As the transverse discretization is refined, the CSF–CUF extrema stabilize while their differences relative to the FEM reference increase slightly.

This does not necessarily indicate a deterioration in accuracy: FEM 3D is itself a discretized numerical reference, and agreement between two finite-resolution solutions is not a direct measure of error relative to the exact solution.

At 120 domains, the signed differences for `ux`, `uy` and `uz` are +0.087%, +0.443% and +0.060%, respectively. All absolute differences remain below 0.45%.

### Torsion

![Torsion: signed differences relative to FEM 3D](img/torsion_displacement_differences.png)

**Figure 2.** Signed percentage differences between the normalized CSF–CUF and FEM 3D global displacement extrema under torsion.

Torsion exhibits a more pronounced sensitivity to transverse refinement. All three signed differences increase systematically from negative initial values towards zero, with two components eventually crossing zero. The maximum absolute discrepancy decreases from 3.969% at nine domains to 0.108% at 120 domains, a reduction by a factor of approximately 37.

The closest agreement with FEM 3D does not necessarily occur at the finest refinement level: the maximum absolute discrepancy is 0.073% at 90 domains. Nevertheless, the continued stabilization of the CSF–CUF extrema provides independent evidence of the effectiveness of transverse refinement for this torsional configuration.

### CSF–CUF self-convergence of displacement extrema

Independently of the FEM 3D comparison, the relative change in each reported extremum between 90 and 120 domains can be evaluated using L9_120 as the internal reference. The absolute percentage change is calculated as `100 * abs(q90 / q120 - 1)`.

| Component | Bending (%) | Torsion (%) |
| --- | ---: | ---: |
| ux | 0.000699 | 0.024308 |
| uy | 0.003794 | 0.024429 |
| uz | 0.000101 | 0.034634 |

These values are calculated from the displayed extrema and are therefore subject to their rounding precision. All changes remain below 0.035%.

The results are consistent with the separate self-convergence analysis of the complete displacement field:

| Relative vector-field L2 difference | L9_90 to L9_120 (%) |
| --- | ---: |
| Bending | 0.000622 |
| Torsion | 0.021483 |

The two analyses provide complementary evidence: one quantifies the stabilization of global extrema, while the other measures changes in the displacement field. Neither establishes the error relative to the exact continuum solution, and a small global L2 difference does not guarantee equally small local differences.

