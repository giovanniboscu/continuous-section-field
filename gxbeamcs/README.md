# CSF–GXBeamCS Integration

A standalone demonstration of the interoperability between
Continuous Section Field (CSF) and GXBeamCS.

CSF provides the variable cross-sectional geometry and material
properties. GXBeamCS computes the sectional compliance and
stiffness matrices.

No modifications to either kernel are required.
No CSF–CUF dependency is involved.

## Benchmark

- [CSF model used in this demonstration](model.yaml)
- [Original CSF model used by CUF and OpenSees 3D FEM](https://github.com/giovanniboscu/continuous-section-field/blob/integration/gxbeamcs/cuf/I-Shape_cantilever/models/i_shaped_taper80_l9_web3.yaml)

The two files contain the same physical description. An unchanged local
copy is provided for standalone reproducibility.

- Beam length: 1000 mm
- I-shaped cross section with nine polygonal domains
- Section height: 150 to 70 mm
- Web Young's modulus: 71700 to 51700 MPa
- Flange Young's modulus: 71700 MPa
- Poisson's ratio: 0.3

## Model reuse and modification

The physical model was not developed specifically for GXBeamCS.
It is the same CSF model already employed in the CUF and OpenSees
3D FEM cantilever benchmarks.

Geometry and material distributions can be modified directly in
[model.yaml](model.yaml), without changing either solver or the
integration code, provided the model remains within the supported
geometrical and constitutive assumptions and longitudinal extent
of this demonstration.

The bridge does not implement any longitudinal geometry or material
interpolation. It queries CSF at the requested stations, generates
a conforming Q4 mesh, and transfers the evaluated geometry and elastic
material data to GXBeamCS.

This illustrates the advantage of operating at the physical modelling
level rather than at the solver level: a common computational description
can be reused by different numerical formulations.

> The analytical checks and stored numerical references are specific to
> the original benchmark and must be updated if the physical model is
> modified.

## Reproducibility

### 1. Sparse checkout

```bash
git clone --branch integration/gxbeamcs --single-branch \
    --filter=blob:none --sparse \
    https://github.com/giovanniboscu/continuous-section-field.git csf-gxbeamcs-demo

cd csf-gxbeamcs-demo
git sparse-checkout set gxbeamcs
cd gxbeamcs
```

### 2. Install CSF from PyPI

```bash
python -m venv venv
source venv/bin/activate
python -m pip install csfpy==0.3.0
```

#### Visualize the CSF model (optional)

To inspect the member geometry directly using CSF, run the following
command with `action.yaml` in the same directory as `model.yaml`:

```bash
csf-actions model.yaml action.yaml
```

This visualization is independent of GXBeamCS and can be used to
inspect changes to the physical model before running the sectional analysis.

### 3. Install Julia (if not already installed)

```bash
curl -fsSL https://install.julialang.org | sh
export PATH="$HOME/.juliaup/bin:$PATH"
julia --version
```

### 4. Install GXBeamCS

```bash
git clone https://github.com/byuflowlab/GXBeamCS.git
git -C GXBeamCS checkout --detach 2b8ce0f39e827f5e2169588d28500136048fd6af

GXBEAMCS="$(realpath GXBeamCS)"

julia --project="$GXBEAMCS" -e 'using Pkg; Pkg.instantiate(); using GXBeamCS'
```

### 5. Run unit tests

```bash
python -m unittest -v test_bridge
```

### 6. Run convergence study

```bash
for n in 4 8 16; do
    python run.py --n "$n" --stations 0 250 500 750 1000 --output "output/n${n}" --gxbeamcs "$GXBEAMCS"
    python check.py --output "output/n${n}" --stations 0 250 500 750 1000
done
```

#### Expected output

The convergence study performs 15 sectional analyses: five longitudinal stations for each of the three mesh resolutions.

The expected results are:

- All 15 sectional analyses complete successfully.
- Mesh area, axial stiffness and bending stiffnesses agree with the analytical references within the implemented tolerances.
- The bending stiffness errors decrease with mesh refinement.
- Three numerical summary files are generated:
  - `output/n4/summary.csv`
  - `output/n8/summary.csv`
  - `output/n16/summary.csv`

The complete reference execution log is available in [reference/convergence.txt](reference/convergence.txt).


The reference calculations were performed with Julia 1.13.5.

### 7. Independent sectionproperties comparison (optional)

The existing CSF–sectionproperties integration is used to evaluate the
same five cross-sections directly from the same YAML model.

```bash
python -m pip install "csfpy[sp]==0.3.0"
python compare_sp.py --mesh 0.5
```

[compare_sp.py](compare_sp.py) compares against the stored GXBeamCS n16
results by default and writes `output/sp_comparison.csv`. The mesh
parameter is the maximum area of an element in the sectionproperties
mesh, in mm². To compare against freshly reproduced GXBeamCS results,
use `--gx-summary output/n16/summary.csv`.

## Results

All 15 sectional analyses completed successfully.

Maximum relative errors against analytical references:

| Q4 elements | EA | EI_u | EI_v |
|---:|---:|---:|---:|
| 144 | ~0% | 0.088576% | 0.217928% |
| 576 | ~0% | 0.022198% | 0.054494% |
| 2304 | ~0% | 0.005554% | 0.013624% |

Maximum relative changes across the five stations, measured
against the finer mesh in each pair:

| Stiffness | n4 to n8 | n8 to n16 |
|---|---:|---:|
| EA | ~0% | ~0% |
| GA_u | 1.0761% | 0.3465% |
| GA_v | 1.3270% | 0.4491% |
| GJ | 1.7416% | 0.5910% |
| EI_u | 0.0664% | 0.0166% |
| EI_v | 0.1633% | 0.0409% |

Reference numerical results:

- [n4 - 144 Q4 elements](reference/n4/summary.csv)
- [n8 - 576 Q4 elements](reference/n8/summary.csv)
- [n16 - 2304 Q4 elements](reference/n16/summary.csv)

## Independent numerical comparison with sectionproperties

Both GXBeamCS and sectionproperties are driven by the same CSF physical
model. They use independent sectional finite-element formulations and
different meshes. No additional geometry or material law is implemented
for the comparison.

### Torsional stiffness: the G-carrier approach

For sections with assigned materials, the native sectionproperties
torsional result `get_ej()` is weighted by the local Young's modulus
(E-carrier), rather than by the local shear modulus required for GJ.
A scalar correction based on effective moduli need not reproduce the
local shear-modulus distribution when G/E differs between regions.

CSF addresses this limitation using its existing
`analyse_torsion_carrier()` API: the torsion analysis is repeated with
each region's evaluated shear modulus G as the elastic carrier passed
to sectionproperties. The resulting weighted torsional quantity is
interpreted directly as GJ. The CSF geometry and material model remain
unchanged.

The approach and its independent finite-element verification with
scikit-fem are documented in the
[G-carrier torsional stiffness verification note](https://github.com/giovanniboscu/continuous-section-field/blob/main/docs/sectionproperties/validation_local_g_carrier_torsional_stiffness.md).

In this particular isotropic benchmark, the Poisson ratio is uniform
(0.3), so G/E = 1/2.6 in every domain. A uniform scalar conversion of
the E-weighted torsional result would therefore also be valid. The
dedicated G-carrier API is retained to use the CSF shear field directly.

For the shear stiffnesses, the script converts the E-weighted shear
areas reported by sectionproperties using the same uniform G/E ratio:

```text
GA_u = EAs_u * (G/E)
GA_v = EAs_v * (G/E)
```

The script verifies the local isotropic carriers, their uniform G/E
ratio at each station, and consistency with the effective Poisson ratio
reported by sectionproperties. This shear-area conversion is not
presented as a general procedure for arbitrary anisotropic or
nonuniform-Poisson materials.

### Comparison results

GXBeamCS uses 2304 Q4 elements per section (n16), while
sectionproperties uses a maximum element area of 0.5 mm².

Maximum absolute relative difference across the five longitudinal
stations, using sectionproperties as the comparison denominator:

| Stiffness | Maximum relative difference |
|---|---:|
| EA | ~0% |
| GA_u | 0.163159% |
| GA_v | 0.207371% |
| GJ | 0.295811% |
| EI_u | 0.005554% |
| EI_v | 0.013624% |

All 30 stiffness comparisons (six stiffnesses at five stations) agree
within 0.3%. These values quantify agreement between two independent
numerical analyses of the same CSF model; they are not absolute error
bounds.

Full numerical comparison: [reference/sp/summary.csv](reference/sp/summary.csv).

## Scope

This demonstration targets elastic cross-sectional analysis.
The Q4 mesher is restricted to the conforming rectangular domains
of the supplied benchmark with isotropic elastic materials.

Coordinates are expressed in mm and elastic moduli in MPa.
Matrices follow the native GXBeam ordering and retain the
CSF section origin.

Shear and torsional stiffnesses are assessed through mesh refinement
and an independent numerical comparison with sectionproperties.
No independent analytical references are claimed for these quantities.

Mass properties are excluded because the CSF model does not
specify material density.
