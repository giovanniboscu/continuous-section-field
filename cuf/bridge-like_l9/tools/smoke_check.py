"""Run TWO reduced end-to-end checks using the real CSF-CUF runner.

This is not the 10-element, order-6 baseline and not a convergence study.
Uses 2 longitudinal elements of degree 1, Gauss order 3 on each section,
MITC enabled and one equilibration setting. Temporary outputs are discarded.
"""
from pathlib import Path
import argparse
import os
import tempfile
import numpy as np
import yaml
from csf.cuf.__main__ import run
from csf.cuf.solver.compiled_field import CompiledDisplacementField
from csf.cuf.csf_bridge import CSFCUFModelBridge
from csf.cuf.problem.problem_api import load_problem

ROOT = Path(__file__).resolve().parents[1]


def smoke(mode):
    source = ROOT/f"cases/{mode}_lagrangeL9_14domains_FEM10.yaml"
    raw = yaml.safe_load(source.read_text())
    raw["case"]["name"] = f"bridge_{mode}_L9_smoke"
    raw["problem"]["yaml"] = str((ROOT/f"problems/{mode}.yaml").resolve())
    raw["output"]["adapter"] = str((ROOT/"adapters/output/bridge_response.py").resolve())
    raw["longitudinal"] = {"method": "finite_element", "elements": 2,
                            "basis": "lagrange", "order": 1}
    raw["section_integration"]["gauss_order"] = 3
    raw["solver"]["equilibration"]["iterations"] = 1
    raw["sampling"] = {"stations": [0., .5, 1.], "displacement_samples": 5, "stress_grid": 5}
    with tempfile.TemporaryDirectory(prefix=f"bridge_L9_{mode}_") as tmp:
        folder = Path(tmp)
        raw["output"]["directory"] = str(folder/"output")
        path = folder/"case.yaml"
        path.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")
        # The upstream solver writes additional relative diagnostics paths.
        # Keep those temporary too; never pollute the caller's workspace.
        previous_cwd = Path.cwd()
        try:
            os.chdir(folder)
            u = run(path, progress=False)
        finally:
            os.chdir(previous_cwd)
        values = [np.asarray(u(50., y, z), dtype=float)
                  for y, z in ((-7.6, 1.295), (0., 1.295), (7.6, 1.295), (0., -2.155))]
        if not np.all(np.isfinite(values)):
            raise AssertionError("Non-finite smoke displacement")
        if max(np.linalg.norm(v) for v in values) <= 1e-15:
            raise AssertionError("Trivial response under nonzero loading")
        if mode == "bending" and values[1][2] >= 0.:
            raise AssertionError("Downward bending load produced a nonnegative deck displacement")
        for x in (0., 100.):
            for y, z in ((-7.6, 1.295), (0., 1.295), (7.6, 1.295), (0., -2.155)):
                if not np.allclose(u(x, y, z), 0., atol=1e-8, rtol=0.):
                    raise AssertionError("End clamp not satisfied in smoke solution")
        if not (folder/"output/response.txt").is_file():
            raise AssertionError("Response report missing")
        checkpoints = tuple((folder/"output").glob("*.cuf.npz"))
        if not checkpoints:
            raise AssertionError("Compiled checkpoint missing")
        restored = CompiledDisplacementField.load(checkpoints[0])
        interior = (37.5, 0., 1.1)
        if not np.allclose(restored(*interior), u(*interior), atol=1e-10, rtol=1e-9):
            raise AssertionError("Checkpoint displacement roundtrip mismatch")
        # Current checkpoints contain kinematics, not material properties.
        # Reconstruct stress with C supplied independently by the CSF model,
        # exactly as the current plotting tool does.
        definition = load_problem(ROOT/f"problems/{mode}.yaml")
        model = CSFCUFModelBridge.from_yaml(definition.model_path)
        entity = next(e for e in model.section_provider.inspect_section_entities(interior[0])
                      if e["s0_name"] == "top_flange_05")
        C = model.constitutive_provider.matrix(
            x=interior[0], y=interior[1], z=interior[2], domain_id=int(entity["idx"])+1,
        )
        stress = C @ restored.strain(*interior)
        if not np.all(np.isfinite(stress)):
            raise AssertionError("Non-finite reconstructed stress from checkpoint + CSF")
        print(f"SMOKE {mode}: PASS (nontrivial response, end clamps, report, checkpoint roundtrip and stress)")
        return values


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("bending", "torsion", "both"), nargs="?", default="both")
    args = parser.parse_args()
    for mode in (("bending", "torsion") if args.mode == "both" else (args.mode,)):
        smoke(mode)
