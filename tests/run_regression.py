"""Run CSF-CUF regression cases in two clones and compare numerical fingerprints.

Uses the same case YAML files in each checkout. Requires installed `csf-cuf` in
current environment. Runs sequentially so the common diagnostics/kkt_checkpoint
location is not overwritten by simultaneous cases.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import re
import shlex
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Suite:
    key: str
    cwd: str
    command: tuple[str, ...]
    expected: tuple[str, ...]


SUITES = (
    Suite("table10_n5_navier", "cuf/refined_beam_theories_tables_9_10",
          ("csf-cuf", "cases/table10navier/maclaurin_table10_N05_navier_nodal.yaml"),
          ("cuf_scaled_maclaurin_taper00_table10_N05_navier_nodal",)),
    Suite("table10_n6_lagrange", "cuf/refined_beam_theories_tables_9_10",
          ("csf-cuf", "cases/table10/maclaurin_table10_N06.yaml"),
          ("cuf_scaled_maclaurin_taper00_table10_N06",)),
    Suite("t_section_n8", "cuf/tutorials/variable_material_t_section/t_section",
          ("csf-cuf", "cases/bending_halfwave_lagrange_N08.yaml"),
          ("double_t_bending_halfwave_lagrang_N08",)),
    Suite("i_shape_taper_n18", "cuf/I-Shape",
          ("csf-cuf", "cases/taper/lagrange_table9_N18_E1.yaml"),
          ("cuf_scaled_lagrange_taper_table9_N18",)),
    Suite("i_shape_cantilever_l9", "cuf/I-Shape_cantilever",
          ("csf-cuf", "cases/convergence_h_v02/step_003.yaml"),
          ("csf_cuf_h_v02_step_003",)),
    Suite("mitc_paper41", "cuf/mitc/paper41", ("bash", "run_paper41.sh"),
          tuple(f"mitc_paper41_L9_B{b}_{flag}" for b in (2, 3, 4) for flag in ("off", "on"))),
)

# Values whose equality is expected for a true regression; elapsed time and
# available memory are deliberately excluded.
FIELDS = {
    "cuf_order": r"^CUF order\s*=\s*(.+)$",
    "longitudinal_fe": r"^longitudinal FE\s*=\s*(.+)$",
    "longitudinal_basis": r"^longitudinal basis\s*=\s*(.+)$",
    "section_gauss": r"^\[quadrature\] section Gauss effective\s*=\s*(.+)$",
    "longitudinal_gauss": r"^\[quadrature\] longitudinal Gauss effective\s*=\s*(.+)$",
    "material_varies": r"^\[quadrature\] longitudinal material varies\s*=\s*(.+)$",
    "mitc_flags": r"^\[MITC\] (.+)$",
    "transverse_M": r"^\[1/4\] model/basis ready:.*\bM=(\d+)",
    "dofs": r"^\[2/4\] global assembly complete: DOFs=(\d+)",
    "kkt": r"^\[matrix-diagnostic\] KKT shape=(\(\d+, \d+\)) nnz=(\d+)",
    "stiffness_symmetry": r"^\[verification\] global stiffness symmetry: relative=(\S+)",
    "residual_mean": r"^\[verification\] residual mean =\s*(\S+)",
    "residual_std": r"^\[verification\] residual standard deviation =\s*(\S+)",
    "relative_residual": r"^\[kkt-solution-diagnostic\].*? relative_residual_inf=(\S+)",
    "equilibration": r"^\[kkt-equilibration\] iterations=(\d+) iterations_requested=(\d+) iterations_performed=(\d+)",
    "force": r"^\[vertical-faces\] total prescribed F=(.+)$",
    "point_load": r"^\[CUF point load\] physical force \(N\): (.+)$",
}
NUMERIC_FIELDS = {"stiffness_symmetry", "residual_mean", "residual_std", "relative_residual"}
HASHES = ("indptr", "indices", "data", "rhs")


def parse_case(chunk: str) -> dict:
    case_match = re.search(r"^case\s*=\s*(\S+)", chunk, re.M)
    if not case_match:
        raise ValueError("Missing 'case = ...' header")
    obj = {"name": case_match.group(1), "fields": {}, "hashes": {}, "checkpoint": None,
           "checkpoint_status": "missing", "mitc_verification": [], "completed": False}
    for key, pattern in FIELDS.items():
        matches = re.findall(pattern, chunk, re.M)
        if matches:
            obj["fields"][key] = list(matches[-1]) if isinstance(matches[-1], tuple) else matches[-1].strip()
    hashes = re.search(r"^\[diagnostic-v3\] SHA256 (.+)$", chunk, re.M)
    if hashes:
        for key in HASHES:
            found = re.search(r"\b" + key + r"=([0-9a-f]{64})\b", hashes.group(1))
            if found:
                obj["hashes"][key] = found.group(1)
    cp = re.search(r"^\[solution-checkpoint\] saved=\S+ sha256=([0-9a-f]{64})", chunk, re.M)
    if cp:
        obj["checkpoint"] = cp.group(1)
        obj["checkpoint_status"] = "saved"
    elif re.search(r"^\[solution-checkpoint\] skipped:", chunk, re.M):
        obj["checkpoint_status"] = "skipped"
    obj["mitc_verification"] = re.findall(r"^\[MITC assembly verify\].*? status=(\w+)", chunk, re.M)
    obj["completed"] = bool(re.search(r"^\[4/4\].*?ready:", chunk, re.M))
    # The MITC script also reports an output ready on the next line, but [4/4] is enough.
    return obj


def parse_log(log: str) -> dict[str, dict]:
    chunks = re.split(r"(?=^CSF-CUF solver\s*$)", log, flags=re.M)
    cases = {}
    for chunk in chunks:
        if not re.search(r"^CSF-CUF solver\s*$", chunk, re.M):
            continue
        obj = parse_case(chunk)
        if obj["name"] in cases:
            raise ValueError(f"Duplicate case in log: {obj['name']}")
        cases[obj["name"]] = obj
    return cases


def run_suite(repo: Path, suite: Suite, log_path: Path) -> tuple[int, float]:
    cwd = repo / suite.cwd
    if not cwd.is_dir():
        log_path.write_text(f"ERROR: missing working directory {cwd}\n", encoding="utf-8")
        return 2, 0.0
    if suite.command[0] == "csf-cuf" and not (cwd / suite.command[1]).is_file():
        log_path.write_text(f"ERROR: missing case {cwd / suite.command[1]}\n", encoding="utf-8")
        return 2, 0.0
    if suite.key == "mitc_paper41" and not (cwd / "run_paper41.sh").is_file():
        log_path.write_text(f"ERROR: missing script {cwd / 'run_paper41.sh'}\n", encoding="utf-8")
        return 2, 0.0
    print(f"  $ (cd {cwd} && {shlex.join(suite.command)})", flush=True)
    start = time.monotonic()
    with log_path.open("w", encoding="utf-8") as fp:
        try:
            # Inherit current environment (venv, BLAS settings, etc.).
            proc = subprocess.run(suite.command, cwd=cwd, stdout=fp, stderr=subprocess.STDOUT,
                                  check=False)
            status = proc.returncode
        except OSError as exc:
            fp.write(f"\nRUNNER ERROR: {exc}\n")
            status = 127
    return status, time.monotonic() - start


def compare_case(a: dict, b: dict, *, allow_missing_navier_checkpoint: bool) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    if not a["completed"] or not b["completed"]:
        errors.append("Incomplete solver execution in at least one clone")
    for h in HASHES:
        if h not in a["hashes"] or h not in b["hashes"]:
            errors.append(f"SHA256 {h} missing")
        elif a["hashes"][h] != b["hashes"][h]:
            errors.append(f"SHA256 {h} DIFFERENT")
    for field in FIELDS:
        left, right = a["fields"].get(field), b["fields"].get(field)
        if left is None and right is None:
            # Some fields are case-specific, e.g. point-load or vertical-faces.
            if field not in {"force", "point_load"}:
                errors.append(f"Field {field} missing in both runs")
            continue
        if left is None or right is None:
            errors.append(f"Field {field} missing from one run")
        elif field in NUMERIC_FIELDS:
            if not math.isclose(float(left), float(right), rel_tol=1e-12, abs_tol=1e-15):
                errors.append(f"Field {field} differs: {left} vs {right}")
        elif left != right:
            errors.append(f"Field {field} differs: {left} vs {right}")
    if a["mitc_verification"] != b["mitc_verification"]:
        errors.append("MITC verification status differs")
    if any(x != "PASS" for x in a["mitc_verification"] + b["mitc_verification"]):
        errors.append("MITC verification not PASS")
    if a["checkpoint"] is not None and b["checkpoint"] is not None:
        if a["checkpoint"] != b["checkpoint"]:
            errors.append("Solution checkpoint SHA256 DIFFERENT")
    elif (a["checkpoint_status"] != b["checkpoint_status"] and allow_missing_navier_checkpoint
          and {a["checkpoint_status"], b["checkpoint_status"]} == {"saved", "skipped"}):
        warnings.append("Expected Navier patch difference: checkpoint saved in one clone, skipped in the other")
    else:
        errors.append("Solution checkpoint missing or status differs unexpectedly")
    return errors, warnings


def write_markdown(results: list[dict], path: Path, *, smoke: bool = False) -> None:
    rows = ["# CSF-CUF regression report", "", "| Suite | Case | Result | Notes |",
            "|---|---|---|---|"]
    for result in results:
        for case in result["cases"]:
            notes = "; ".join(case["errors"] + case["warnings"]) or ("Solver completed" if smoke else "Identical fingerprints")
            notes = notes.replace("|", "\\|").replace("\n", " ")
            rows.append(f"| {result['suite']} | `{case['name']}` | **{case['status']}** | {notes} |")
    passed = sum(c["status"] == "PASS" for r in results for c in r["cases"])
    total = sum(len(r["cases"]) for r in results)
    meaning = ("PASS means the single-clone solver run completed; it does not establish numerical reproducibility."
               if smoke else "PASS means reproducibility between clones, not independent validation against an analytical/FEM3D solution.")
    rows.extend(["", f"**Result: {passed}/{total} PASS**", "", meaning,
                 "Timing is recorded in JSON but is not a pass/fail criterion."])
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def run_global_single_clone(candidate: Path, output: Path, *, reuse_logs: bool) -> int:
    """Run every suite in one checkout; this is a smoke test, not a clone comparison."""
    if not reuse_logs and not candidate.is_dir():
        raise ValueError(f"Repository directory not found: {candidate}")
    output.mkdir(parents=True, exist_ok=True)
    results = []
    failed = False
    for suite in SUITES:
        print(f"\n[{suite.key}]", flush=True)
        log = output / f"{suite.key}.candidate.log"
        if reuse_logs:
            if not log.is_file():
                raise ValueError(f"Cannot reuse missing log: {log}")
            rc, elapsed = 0, None
        else:
            rc, elapsed = run_suite(candidate, suite, log)
            print(f"  exit={rc}, elapsed={elapsed:.2f}s", flush=True)
        try:
            parsed = parse_log(log.read_text(encoding="utf-8", errors="replace"))
            parse_error = None
        except ValueError as exc:
            parsed, parse_error = {}, str(exc)
        cases = []
        for name in suite.expected:
            errs = []
            if rc:
                errs.append(f"Process exit code: {rc}")
            if parse_error:
                errs.append(f"Log parse error: {parse_error}")
            if name not in parsed:
                errs.append("Expected case missing from solver log")
            else:
                item = parsed[name]
                if not item["completed"]:
                    errs.append("Solver did not report completion")
                if any(x != "PASS" for x in item["mitc_verification"]):
                    errs.append("MITC verification not PASS")
                if suite.key == "mitc_paper41":
                    enabled = name.endswith("_on")
                    expected_flag = f"correctionMITC={enabled}"
                    if expected_flag not in item["fields"].get("mitc_flags", ""):
                        errs.append("Unexpected MITC enabled flag")
                    if enabled and not item["mitc_verification"]:
                        errs.append("Missing MITC assembly verification")
            status = "FAIL" if errs else "PASS"
            failed |= bool(errs)
            cases.append({"name": name, "status": status, "errors": errs, "warnings": []})
            print(f"  {status}: {name}" + (" | " + "; ".join(errs) if errs else ""), flush=True)
        extras = sorted(set(parsed) - set(suite.expected))
        if extras:
            failed = True
            print(f"  FAIL: unexpected cases: {extras}", flush=True)
        results.append({"suite": suite.key, "commands": list(suite.command),
                        "return_codes": {"candidate": rc},
                        "elapsed_seconds": {"candidate": elapsed},
                        "cases": cases, "unexpected_cases": extras})
    report = {"created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
              "mode": "single-clone-smoke-test", "candidate": str(candidate),
              "suites": results, "status": "FAIL" if failed else "PASS"}
    (output / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_markdown(results, output / "report.md", smoke=True)
    print(f"\nOVERALL: {report['status']} | {output / 'report.md'} | {output / 'report.json'}", flush=True)
    return 1 if failed else 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reference", type=Path, help="Path to reference repository checkout (comparison mode)")
    p.add_argument("--candidate", type=Path, default=Path(__file__).resolve().parent.parent, help="Candidate checkout (default: repository containing this script)")
    p.add_argument("--all", action="store_true", help="Run all suites; without --reference use a single-clone smoke test")
    p.add_argument("--output", type=Path, default=Path("regression_results"))
    p.add_argument("--only", nargs="+", choices=[s.key for s in SUITES], help="Run only selected suite(s)")
    p.add_argument("--reuse-logs", action="store_true", help="Compare existing logs without running solvers")
    p.add_argument("--strict-navier-checkpoint", action="store_true",
                   help="Fail if Navier checkpoint is saved in one clone but skipped in the other")
    args = p.parse_args()
    candidate = args.candidate.expanduser().resolve()
    if args.all and args.only:
        p.error("--all and --only cannot be used together")
    if args.all and args.reference is None:
        try:
            return run_global_single_clone(candidate, args.output.resolve(), reuse_logs=args.reuse_logs)
        except ValueError as exc:
            p.error(str(exc))
    if args.reference is None:
        p.error("--reference is required for clone comparison (or use --all for a single-clone test)")
    reference = args.reference.expanduser().resolve()
    if not args.reuse_logs:
        for repo in (reference, candidate):
            if not repo.is_dir():
                p.error(f"Repository directory not found: {repo}")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    selected = [s for s in SUITES if args.only is None or s.key in args.only]
    results = []
    any_failure = False
    for suite in selected:
        print(f"\n[{suite.key}]", flush=True)
        logs = {role: output / f"{suite.key}.{role}.log" for role in ("reference", "candidate")}
        returns, timings = {}, {}
        for role, repo in (("reference", reference), ("candidate", candidate)):
            if args.reuse_logs:
                if not logs[role].is_file():
                    p.error(f"Cannot reuse missing log: {logs[role]}")
                returns[role], timings[role] = 0, None
            else:
                returns[role], timings[role] = run_suite(repo, suite, logs[role])
                print(f"  {role}: exit={returns[role]}, elapsed={timings[role]:.2f}s", flush=True)
        suite_result = {"suite": suite.key, "commands": list(suite.command),
                        "return_codes": returns, "elapsed_seconds": timings, "cases": []}
        try:
            a = parse_log(logs["reference"].read_text(encoding="utf-8", errors="replace"))
            b = parse_log(logs["candidate"].read_text(encoding="utf-8", errors="replace"))
        except ValueError as exc:
            a, b = {}, {}
            suite_result["parse_error"] = str(exc)
        for case_name in suite.expected:
            errs, warns = [], []
            if returns["reference"] != 0 or returns["candidate"] != 0:
                errs.append(f"Process return codes: {returns}")
            if case_name not in a or case_name not in b:
                errs.append(f"Case missing from log(s): reference={case_name in a}, candidate={case_name in b}")
            else:
                case_errors, case_warnings = compare_case(
                    a[case_name], b[case_name],
                    allow_missing_navier_checkpoint=(suite.key == "table10_n5_navier"
                                                    and not args.strict_navier_checkpoint))
                errs.extend(case_errors)
                warns.extend(case_warnings)
                if suite.key == "mitc_paper41":
                    expected_on = case_name.endswith("_on")
                    for role, parsed in (("reference", a[case_name]), ("candidate", b[case_name])):
                        flags = parsed["fields"].get("mitc_flags", "")
                        desired = "correctionMITC=True" if expected_on else "correctionMITC=False"
                        if desired not in flags:
                            errs.append(f"{role}: MITC enabled flag unexpected")
                        if expected_on and not parsed["mitc_verification"]:
                            errs.append(f"{role}: missing MITC assembly verification")
            status = "FAIL" if errs else "PASS"
            any_failure |= bool(errs)
            suite_result["cases"].append({"name": case_name, "status": status,
                                          "errors": errs, "warnings": warns})
            print(f"  {status}: {case_name}" + (" | " + "; ".join(errs + warns) if errs or warns else ""),
                  flush=True)
        extra_a, extra_b = set(a) - set(suite.expected), set(b) - set(suite.expected)
        if extra_a or extra_b or "parse_error" in suite_result:
            suite_result["unexpected_cases"] = {"reference": sorted(extra_a), "candidate": sorted(extra_b)}
            any_failure = True
        results.append(suite_result)
    report = {"created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
              "reference": str(reference), "candidate": str(candidate), "suites": results,
              "status": "FAIL" if any_failure else "PASS"}
    (output / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_markdown(results, output / "report.md")
    print(f"\nOVERALL: {report['status']} | {output / 'report.md'} | {output / 'report.json'}", flush=True)
    return 1 if any_failure else 0


if __name__ == "__main__":
    sys.exit(main())
