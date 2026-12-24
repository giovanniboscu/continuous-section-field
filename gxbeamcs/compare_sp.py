"""Optional CSF–sectionproperties / GXBeamCS cross-check for the I-section demo."""

import argparse
import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROPERTIES = ("EA", "GA_u", "GA_v", "GJ", "EI_u", "EI_v")


def uniform_isotropic_ratio(field, z):
    """Check that the scalar isotropic G/E ratio is uniform at this station."""
    ratios = []
    for polygon in field.section(z).polygons:
        E, G = float(polygon.weightabs), float(polygon.shear_weightabs)
        if not (math.isfinite(E) and math.isfinite(G) and E > 0 and G > 0):
            raise ValueError(f"Invalid material carriers at station {z:g} mm")
        nu = E / (2 * G) - 1
        if not -1 < nu < 0.5:
            raise ValueError(f"Invalid isotropic Poisson ratio at station {z:g} mm")
        declared_nu = getattr(polygon, "poisson", None)
        if declared_nu is not None and not math.isclose(
            nu, float(declared_nu), rel_tol=1e-8, abs_tol=1e-8
        ):
            raise ValueError(f"Inconsistent material carriers at station {z:g} mm")
        ratios.append(G / E)
    if not ratios or not all(
        math.isclose(r, ratios[0], rel_tol=1e-8, abs_tol=1e-12) for r in ratios
    ):
        raise ValueError(
            f"Nonuniform G/E at station {z:g} mm; "
            "the E-weighted shear-area conversion is not supported."a
        )
    return ratios[0]


def compare(model, gx_summary, mesh, output):
    # Existing CSF API: no duplicate geometry or material model.
    from csf.utils.csf_sp import load_yaml, analyse, analyse_torsion_carrier

    field = load_yaml(str(model))
    with gx_summary.open(newline="") as stream:
        gx_rows = list(csv.DictReader(stream))

    if not gx_rows:
        raise ValueError(f"No GXBeamCS result rows in {gx_summary}")
    if len({float(row["station_mm"]) for row in gx_rows}) != len(gx_rows):
        raise ValueError("Duplicate stations in GXBeamCS summary")

    results = []
    print(f"GXBeamCS input : {gx_summary}")
    print(f"CSF model      : {model}")
    print(f"SP maximum element area: {mesh:g} mm²")

    for gx in gx_rows:
        z = float(gx["station_mm"])

        # Native SP elastic carrier: EA and EI about the original section axes.
        sec = analyse(field, z=z, mesh=mesh, warping=True)
        ei_u, ei_v, ei_uv = sec.get_eig()

        # Dedicated CSF G-carrier solution: GJ, not E-weighted EJ.
        sp = {
            "EA": float(sec.get_ea()),
            "EI_u": float(ei_u),
            "EI_v": float(ei_v),
            "GJ": float(analyse_torsion_carrier(field, z=z, mesh=mesh)),
        }

        # SP shear areas are E-weighted. For this isotropic benchmark,
        # uniform G/E permits GA = (G/E) * EAs.
        eas_u, eas_v = sec.get_eas()
        nu_eff = float(sec.get_nu_eff())
        ratio = uniform_isotropic_ratio(field, z)
        csf_nu = 1 / (2 * ratio) - 1
        if not math.isclose(nu_eff, csf_nu, rel_tol=1e-8, abs_tol=1e-8):
            raise ValueError(
                f"SP/CSF Poisson mismatch at station {z:g} mm: "
                f"SP={nu_eff:g}, CSF={csf_nu:g}"
            )
        sp["GA_u"] = float(eas_u) * ratio
        sp["GA_v"] = float(eas_v) * ratio

        row = {
            "station_mm": z,
            "sp_mesh_max_area_mm2": mesh,
            "gx_nodes": int(gx["nodes"]),
            "gx_elements": int(gx["elements"]),
            "sp_EI_uv": float(ei_uv),
            "sp_nu_eff": nu_eff,
            "csf_nu": csf_nu,
            "csf_G_over_E": ratio,
            "sp_EAs_u": float(eas_u),
            "sp_EAs_v": float(eas_v),
        }

        print(f"\nStation {z:g} mm")
        for name in PROPERTIES:
            native = float(gx[name])
            reference = sp[name]
            if not all(math.isfinite(v) and v > 0 for v in (native, reference)):
                raise ValueError(f"Invalid {name} at station {z:g} mm")
            delta = 100.0 * (native - reference) / reference
            row[f"gx_{name}"] = native
            row[f"sp_{name}"] = reference
            row[f"delta_{name}_pct"] = delta
            print(f"  {name:5}: GXBeamCS={native:.9e}  SP={reference:.9e}  "
                  f"delta={delta:+.6f}%")
        print(f"  Shear conversion: G/E={ratio:.9g}, nu={csf_nu:.6g}")
        results.append(row)

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)

    print("\nMaximum absolute relative difference across stations:")
    for name in PROPERTIES:
        maximum = max(abs(row[f"delta_{name}_pct"]) for row in results)
        print(f"  {name:5}: {maximum:.6f}%")
    print(f"\nComparison saved to {output}")
    print("GA comparison assumes the symmetric isotropic benchmark and uniform G/E.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=ROOT / "model.yaml")
    parser.add_argument("--gx-summary", type=Path,
                        default=ROOT / "reference/n16/summary.csv",
                        help="GXBeamCS summary.csv to compare")
    parser.add_argument("--mesh", type=float, default=1.0,
                        help="SP maximum element area in mm²")
    parser.add_argument("--output", type=Path,
                        default=ROOT / "output/sp_comparison.csv")
    args = parser.parse_args()
    if not math.isfinite(args.mesh) or args.mesh <= 0:
        parser.error("--mesh must be positive and finite")
    if not args.model.is_file():
        parser.error(f"Model not found: {args.model}")
    if not args.gx_summary.is_file():
        parser.error(f"GXBeamCS summary not found: {args.gx_summary}")
    if args.output.resolve() in (args.model.resolve(), args.gx_summary.resolve()):
        parser.error("Output must not overwrite an input file")
    compare(args.model, args.gx_summary, args.mesh, args.output)


if __name__ == "__main__":
    main()
