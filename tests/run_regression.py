
    
  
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


def write_markdown(results: list[dict], path: Path) -> None:
    rows = ["# CSF-CUF regression report", "", "| Suite | Case | Result | Notes |",
            "|---|---|---|---|"]
    for result in results:
        for case in result["cases"]:
            notes = "; ".join(case["errors"] + case["warnings"]) or "Identical fingerprints"
            notes = notes.replace("|", "\\|").replace("\n", " ")
            rows.append(f"| {result['suite']} | `{case['name']}` | **{case['status']}** | {notes} |")
    passed = sum(c["status"] == "PASS" for r in results for c in r["cases"])
    total = sum(len(r["cases"]) for r in results)
    rows.extend(["", f"**Result: {passed}/{total} PASS**", "",
                 "PASS means reproducibility between clones, not independent validation against an analytical/FEM3D solution.",
                 "Timing is recorded in JSON but is not a pass/fail criterion."])
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reference", type=Path, required=True, help="Path to reference repository checkout")
    p.add_argument("--candidate", type=Path, required=True, help="Path to candidate repository checkout")
    p.add_argument("--output", type=Path, default=Path("regression_results"))
    p.add_argument("--only", nargs="+", choices=[s.key for s in SUITES], help="Run only selected suite(s)")
    p.add_argument("--reuse-logs", action="store_true", help="Compare existing logs without running solvers")
    p.add_argument("--strict-navier-checkpoint", action="store_true",
                   help="Fail if Navier checkpoint is saved in one clone but skipped in the other")
    args = p.parse_args()
    reference, candidate = args.reference.expanduser().resolve(), args.candidate.expanduser().resolve()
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
