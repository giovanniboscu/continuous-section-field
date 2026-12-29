
## Numerical reproducibility

- [Figure 9 - Displacement and axial stress distributions](docs/Fig9.md)
- [Figure 10 - Accuracy versus degrees of freedom](docs/Fig10.md)
- [CSF–CUF implementation details](docs/Implementation.md)


# Node-dependent beam kinematics with CSF–CUF



This example reproduces the thin-walled C-section beam studied in Section 5.1 of the following paper.

> E. Carrera, E. Zappino and G. Li (2018). [Finite element models with node-dependent kinematics for the analysis of composite beam structures](https://doi.org/10.1016/j.compositesb.2017.08.008). *Composites Part B: Engineering*, **132**, 35–48. [Politecnico di Torino repository](https://iris.polito.it/handle/11583/2692893).

The authors ask a practical question. **Can we describe the beam in detail near a concentrated load and use a simpler description elsewhere?** Their method lets neighbouring points along the same beam use different mathematical descriptions of how the cross-section deforms. This is what *node-dependent kinematics* means.

Here we reconstruct the example with CSF–CUF. Figures 9 and 10 of the paper examine the same physical problem from two perspectives. One follows the response along the beam. The other measures how much the predictions at a single point change as we reduce the number of unknowns.

## The physical problem

Picture a one-metre aluminium channel clamped at both ends. At midspan a downward force of 1,000 N presses on the free edge of the upper flange. The whole beam deflects, and the thin flange also bends locally. The local deformation makes the region under the force especially demanding to model.

![Cross-section with twelve patches and side view showing both clamps, the load and point B](docs/images/beam.png)

## CSF model verification

From the c-shape_t9t10 root directory, evaluate the cross-sectional geometry
and sectional properties using the CSF action configuration.

```bash
csf-actions models/C12_reconstructed.yaml models/action.yaml
```

The section is 100 mm wide and 100 mm high, with a uniform thickness of 5 mm. The material is isotropic, with Young’s modulus 71.7 GPa and Poisson’s ratio 0.30.

We follow the lower surface of the upper flange along its free edge. At midspan this line passes through **point B**, 5 mm below the applied force. At each sample we ask how far the flange moves vertically and what normal stress acts along the beam.

### Reading the coordinates

The paper uses **y** along the beam. CSF–CUF uses **x** along the beam. The paper’s vertical displacement w and axial stress σᵧᵧ therefore correspond to the solver’s vertical displacement u_z and axial stress σₓₓ.

| Location in this reconstruction | x along the beam | y across the flange | z above the section centreline |
|---|---:|---:|---:|
| Load point A | 500 mm | 100 mm | 50 mm |
| Observation point B | 500 mm | 100 mm | 45 mm |
| Sampled line | 0–1,000 mm | 100 mm | 45 mm |

**Transverse origin.** In Figure 7 of the paper, the transverse origin lies at the inner face of the web. In the CSF model it lies at the outer face. The paper’s coordinate a − t = 95 mm therefore corresponds to y = 100 mm in CSF–CUF. Both identify the same physical free edge. The transformation and the point definitions are illustrated in the detailed implementation document.

## How CSF–CUF solves the problem

### 1. Describe the section once

The **Continuous Section Field (CSF)** provides the geometry and material at each position along the beam. In this example the section stays constant. The same twelve quadrilateral patches describe the web, the two flanges and their junctions in every calculation. Changing the approximation leaves this physical model unchanged.

### 2. Choose how each section can deform

The **Carrera Unified Formulation (CUF)** represents the three displacement components using functions defined across the section. Each longitudinal node can use a different set of functions.

- **Lagrange expansion (LE9).** Each patch has nine interpolation points. Neighbouring patches share boundary points, leaving 75 distinct points across the section. This gives the flange considerable freedom to bend locally.
- **Taylor expansion (TE).** A polynomial of order n describes each displacement component across the whole section. Raising n adds terms and increases the number of unknowns.

For example, the case named `LE13_TE4` assigns Taylor order 4 to the first 13 nodes, LE9 to the central 41 nodes and Taylor order 4 to the final 13 nodes. The case name follows the paper’s element grouping. The YAML list `node_bases` gives the actual assignment node by node.

![Four nodal assignments along the beam. Green marks LE9 and orange marks Taylor. Vertical lines mark element boundaries.](docs/images/nodes.png)

### 3. Connect the descriptions along the span

The longitudinal mesh contains 22 cubic elements with four nodes each. Adjacent elements share an endpoint, giving 67 distinct nodes. The mesh is finer near midspan.

Within each element, the solver first evaluates the section displacement associated with each node. It then weights these contributions using the longitudinal shape functions. In each of the two transition elements, Taylor and Lagrange contributions enter the same interpolation. This lets the model change its description of the section while keeping a shared displacement field at element boundaries.

### 4. Solve and sample the field

The solver integrates the section contributions, assembles the global stiffness matrix, imposes the two clamps and solves for the unknown displacement coefficients. The output adapter evaluates the resulting field at all 67 stations. At a shared node the stress may differ on either side because it depends on displacement derivatives. Both studies use the left-hand value.

| Shared input | What it controls |
|---|---|
| `models/C12_reconstructed.yaml` | Section geometry and material |
| `problem/C12_edge.yaml` | Clamps, load position and force |
| `Fig9/cases/` and `Fig10/cases/` | Nodal assignments and numerical settings for each run |
| `output_adapter.py` | Common sampling line, units and CSV columns |

## From the paper to the implementation

The detailed technical document traces the node-dependent approximation in Equation (13) through the sectional integrals, fundamental nucleus, rectangular nodal stiffness blocks, global assembly, end conditions and physical field recovery. It also maps the equations and figures in the paper to the corresponding CSF–CUF classes and methods.

**[Read the detailed implementation and its correspondence with the paper](docs/Implementation.md)**

## Two ways to reproduce the study

### Figure 9 · Where do the models differ?

Compare four models over the entire span. Start with the displacement curves, then inspect the sharp stress peak at B and the smaller variations near the transition regions. 

The four CSF–CUF models are compared with the converged three-dimensional
OpenSees H20 solution developed in the
[CSF–CUF benchmarks repository](https://github.com/giovanniboscu/csf-cuf-benchmarks/tree/main/C-Shape_local_volumetric_enrichment).
The numerical reference is obtained directly from the finite element
solution.


**[Reproduce Figure 9 - Four displacement and stress profiles](docs/Fig9.md)**

### Figure 10 · How much accuracy does a smaller model retain?

Compare 26 models at B. Each point relates the number of displacement unknowns to the difference from a full Lagrange calculation. A separate comparison with Table 1 checks how closely the calculated values reproduce the published numbers.

**[Reproduce Figure 10 - Model size, relative errors and Table 1](docs/Fig10.md)**

Each guide includes its own setup, commands, expected files and numerical checks. Either study can run first.
