# CSF–GXBeamCS Integration

A standalone demonstration of the interoperability between
Continuous Section Field (CSF) and GXBeamCS.

CSF provides the variable cross-sectional geometry and material
properties. GXBeamCS computes the sectional compliance and
stiffness matrices.

No modifications to either kernel are required.
No CSF–CUF dependency is involved.

## Benchmark

- Beam length: 1000 mm
- I-shaped cross section with nine polygonal domains
- Section height: 150 to 70 mm
- Web Young's modulus: 71700 to 51700 MPa
- Flange Young's modulus: 71700 MPa
- Poisson's ratio: 0.3

## Reproducibility

From the repository root, with CSF installed in the active
Python environment:

```bash
cd gxbeamcs

git clone https://github.com/byuflowlab/GXBeamCS.git
git -C GXBeamCS checkout --detach 2b8ce0f39e827f5e2169588d28500136048fd6af

GXBEAMCS="$(realpath GXBeamCS)"

julia --project="$GXBEAMCS" -e 'using Pkg; Pkg.instantiate(); using GXBeamCS'

python -m unittest -v test_bridge

for n in 4 8 16; do
    python run.py --n "$n" \
        --stations 0 250 500 750 1000 \
        --output "output/n${n}" \
        --gxbeamcs "$GXBEAMCS"

    python check.py --output "output/n${n}" \
        --stations 0 250 500 750 1000
done
```

Tested with Julia 1.13.5.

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

Reference numerical results are provided in reference/n4,
reference/n8 and reference/n16.

## Scope

This demonstration targets elastic cross-sectional analysis.
The Q4 mesher is restricted to the rectangular domains of
the supplied benchmark.

Coordinates are expressed in mm and elastic moduli in MPa.
Matrices follow the native GXBeam ordering and retain the
CSF section origin.

Shear and torsional stiffnesses are assessed through mesh
refinement, not against independent analytical references.

Mass properties are excluded because the CSF model does not
specify material density.
