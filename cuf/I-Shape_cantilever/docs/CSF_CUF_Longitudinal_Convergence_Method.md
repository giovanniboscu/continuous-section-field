# CSF-CUF independent longitudinal convergence

## Objective and scope

The numerical stabilization of the CSF-CUF solution is assessed independently of the FEM3D reference. The physical model, boundary conditions, applied loads and transverse CUF approximation are unchanged during the study. The transverse kinematics use the nine-domain quadratic Lagrange expansion (**L9**); **the L9 subdivision is not refined** here. The convergence variables are solely the discretization of the one-dimensional longitudinal problem:

- **Longitudinal h-refinement:** number of beam finite elements \(N\), holding the longitudinal Lagrange degree \(p\) fixed.
- **Longitudinal p-refinement:** degree \(p\) of the longitudinal shape functions, holding \(N\) fixed.

The final benchmark uses the first three solved cases in each series: N=2,4,6 at p=12, and p=2,3,4 at N=10. Longer case schedules are available but are not required for the reported selection.

## Monitored quantity

The primary observable is the vertical displacement at the **same physical point for every CUF discretization**:

\[
P=(x,y,z)=(1000,-33,35)\;\mathrm{mm},\qquad q_k=u_z^{(k)}(P).
\]

The values are read from the existing CUF response output (`response_eq1.txt`), which records the evaluated physical position and all three displacement components. The script matches the requested coordinates and rejects a missing or non-unique sample. It does **not** approximate geometry, material fields or the CUF displacement field anew. The corresponding solved CUF NPZ files are checked for consistency and traceability.

## Successive-change criterion

For the \(k\)-th computed configuration in one refinement sequence, define

\[
\delta_k=100\frac{|q_k-q_{k-1}|}{|q_k|}\quad[\%].
\]

The first configuration for which **two consecutive available differences** satisfy

\[
\delta_{k-1}\leq\varepsilon,\qquad \delta_k\leq\varepsilon,
\qquad \varepsilon=0.5\%,
\]

is identified as *stabilized according to the adopted study criterion*. A zero denominator makes the relative criterion undefined and is rejected. This is a study-specific stabilization threshold, rather than a GCI/Richardson error estimate. It applies to the monitored displacement only and must not be described as proof of convergence of the entire three-dimensional displacement or stress field.

The two studies are evaluated independently; **the difference between CUF and FEM3D displacements does not enter this criterion**.

## Results from the available archived solutions

| Study | Fixed numerical parameter | First configuration meeting the two-increment rule | \(u_z(P)\) [mm] |
|---|---|---|---:|
| h-refinement | \(p=12\) | \(N=6\) | \(-80.41228828343\) |
| p-refinement | \(N=10\) | \(p=4\) | \(-80.34557893125\) |

The actual successive changes are:

| Series | N | p | u_z(P) [mm] | Change [%] |
|---|---:|---:|---:|---:|
| h | 2 | 12 | -80.38357591872 | — |
| h | 4 | 12 | -80.40934727931 | 0.032050205 |
| h | 6 | 12 | -80.41228828343 | 0.003657406 |
| p | 10 | 2 | -79.95240801610 | — |
| p | 10 | 3 | -80.24585595689 | 0.365686100 |
| p | 10 | 4 | -80.34557893125 | 0.124117563 |

The final benchmark uses **N=6, p=12** (`cases/convergence_h_v02/step_003.yaml`), the first passing h configuration. N=10, p=4 is the separate p-path result. Neither path establishes that N=6, p=4 is stabilized, nor that the selected pair is optimal. Sectional resultants are evaluated separately; their convergence is not established by this probe.

## Source integrity and reproducibility

The postprocessor reads the archived runs organized as follows:

```text
output/cuf_convergence/
  h_v02/step_001/...step_003/
  p_v02/step_001/...step_003/
```

For every step it checks the SHA-256 hashes of `response_eq1.txt` and the solved `*.cuf.npz` against `step_manifest.json`; checks the NPZ's longitudinal element count and coefficient order; and checks that the CSF-model, problem, load-adapter and constraint-adapter hashes agree across all runs. If the numerical case YAML files are provided through `--cases`, it also validates their hashes, case identifiers, longitudinal element counts and polynomial degrees. Its comparison of fixed numerical settings covers the quadratic L9 basis and its options, the longitudinal basis and Gauss order, the section integration method and Gauss order, and the MITC correction flag. The execution runners perform a broader fixed-configuration check before solving. The case YAML is used only for **numerical configuration verification**, never to reconstruct a CSF geometry, domain or material law.

The script does not call a FEM solver, a CUF solver, or FEM3D field evaluation. It uses only archived CUF solution data; it does not need to interrogate CSF physical APIs because it does not compute any new physical quantity.

## Paper-ready methodological paragraph

> The longitudinal discretization of the CSF-CUF model was assessed through two independent refinement studies with a fixed transverse quadratic Lagrange (L9) expansion. In the h-study, the number of one-dimensional finite elements was increased while keeping the longitudinal polynomial degree fixed at \(p=12\); in the p-study, the polynomial degree was increased at fixed \(N=10\). At each configuration, the vertical displacement was evaluated at the same physical point \(P=(1000,-33,35)\) mm. A study-specific stabilization criterion required two successive relative changes in this displacement not exceeding 0.5%. The criterion was evaluated exclusively from CSF-CUF solutions, without reference to FEM3D displacements. The resulting stabilization assessment concerns this displacement observable and does not constitute an independent convergence estimate for the recovered sectional stress resultants.

## Exclusions

- No CUF-FEM3D displacement discrepancy is used to establish CUF convergence.
- No external surface stress/traction recovery is analyzed.
- No FEM3D results or reactions are included in the convergence decision.
- The L9 transverse basis is fixed, not refined.
- Sectional forces and moments \(N(x),T_z(x),M_y(x)\) require their own evaluation on the chosen solved configuration.

## Reproduce the six-case study

```bash
python tools/run_cuf_h_study_v02.py --max-steps 3
python tools/run_cuf_p_study_v02.py --max-steps 3
python tools/check_cuf_longitudinal_convergence.py --input output/cuf_convergence --cases cases --tolerance-pct 0.5 --point 1000 -33 35
```

Use clean output directories for an exact six-case replication. The archived report was generated without `--cases`; supplying it in a new run adds numerical YAML consistency checks.
