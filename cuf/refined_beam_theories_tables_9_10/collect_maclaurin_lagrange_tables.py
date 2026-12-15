#!/usr/bin/env python3
"""Collect existing CSF-CUF Carrera-Giunta Tables 9/10 (Maclaurin + Lagrange).

Run from cuf/refined_beam_theories_tables_9_10 after all cases have been solved:
    python3 collect_maclaurin_lagrange_tables.py

For third equilibration results rather than the standard reports:
    python3 collect_maclaurin_lagrange_tables.py --report eq3

This script reads outputs; it does not call the solver.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import re
import sys

import yaml

NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
ROW = re.compile(rf"^CSF-CUF\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$", re.MULTILINE)
MARKER = "GLOBAL MAXIMUM DISPLACEMENTS - PAPER FORMAT"
ORDERS = {9: 18, 10: 21}
HEADINGS = {
    9: ("10 |u_x*|", "10^3 |u_y*|", "10^2 u_z*"),
    10: ("10 |u_x*|", "10 |u_y*|", "10^2 u_z*"),
}


def read_case_report(root: Path, table: int, order: int, variant: str) -> tuple[float, float, float]:
    case = root / "cases" / f"table{table}" / f"maclaurin_table{table}_N{order:02d}.yaml"
    if not case.is_file():
        raise FileNotFoundError(f"Missing case: {case}")

    case_config = yaml.safe_load(case.read_text(encoding="utf-8"))
    if not isinstance(case_config, dict):
        raise ValueError(f"Invalid case YAML: {case}")
    basis = (case_config.get("cuf") or {}).get("basis")
    if basis != "scaled_maclaurin":
        raise ValueError(f"Unexpected transverse basis {basis!r} in: {case}")
    declared_order = (case_config.get("cuf") or {}).get("order")
    if declared_order != order:
        raise ValueError(f"Case order {declared_order!r} does not match N={order} in: {case}")

    output_dir = (case_config.get("output") or {}).get("directory")
    if not isinstance(output_dir, str) or not output_dir.strip():
        raise ValueError(f"Missing output.directory in: {case}")
    # output.directory is relative to the YAML file, as in '../../output/...'.
    directory = (case.parent / output_dir).resolve()
    suffix = "" if variant == "plain" else f"_{variant}"
    report = directory / f"table{table}_style{suffix}.txt"
    if not report.is_file():
        raise FileNotFoundError(f"Missing N={order}, Table {table} report: {report}")

    content = report.read_text(encoding="utf-8")
    if not content.startswith(f"TABLE {table} - CSF-CUF"):
        raise ValueError(f"Unexpected report header in: {report}")
    if MARKER not in content:
        raise ValueError(f"Missing global maxima section in: {report}")
    matches = ROW.findall(content.split(MARKER, 1)[1])
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one CSF-CUF maxima row, found {len(matches)}: {report}")

    values = tuple(float(v) for v in matches[0])
    if not all(math.isfinite(v) for v in values):
        raise ValueError(f"Non-finite value in: {report}")
    return values


def format_table(table: int, values_by_order: dict[int, tuple[float, float, float]]) -> str:
    headings = HEADINGS[table]
    lines = [
        f"TABLE {table} - CSF-CUF",
        "=" * len(f"TABLE {table} - CSF-CUF"),
        f"{'N':>6} {headings[0]:>18} {headings[1]:>20} {headings[2]:>18}",
        "-" * 67,
    ]
    for order, values in sorted(values_by_order.items()):
        lines.append(f"{order:>6} {values[0]:>18.6f} {values[1]:>20.6f} {values[2]:>18.6f}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", choices=("plain", "eq1", "eq2", "eq3", "eq4"),
                        default="plain", help="Report file variant (default: plain)")
    parser.add_argument("--root", type=Path, default=Path.cwd(),
                        help="Benchmark directory containing cases/ and output/")
    parser.add_argument("--output", type=Path, default=None,
                        help="Output .txt path (default: benchmark root/carrera_giunta_tables_9_10_lagrange.txt)")
    args = parser.parse_args()

    root = args.root.resolve()
    results: dict[int, dict[int, tuple[float, float, float]]] = {}
    failures: list[str] = []
    for table, last_order in ORDERS.items():
        results[table] = {}
        for order in range(1, last_order + 1):
            try:
                results[table][order] = read_case_report(root, table, order, args.report)
            except (OSError, ValueError, TypeError, yaml.YAMLError) as exc:
                failures.append(str(exc))

    if failures:
        print(f"ERROR: could not collect all {sum(ORDERS.values())} reports.", file=sys.stderr)
        for message in failures:
            print(f"  - {message}", file=sys.stderr)
        print("No combined table was written.", file=sys.stderr)
        return 1

    suffix = "" if args.report == "plain" else f"_{args.report}"
    header = "\n".join((
        "CARRERA & GIUNTA 2010 - CSF-CUF VALIDATION",
        "=" * 44,
        "Requested maximum order: N21",
        "Transverse basis: scaled_maclaurin; longitudinal shape functions: Lagrange",
        f"Source reports: table9_style{suffix}.txt and table10_style{suffix}.txt",
        "Table 9 includes N01-N18; Table 10 includes N01-N21.",
        "",
    ))
    content = header + "\n" + "\n\n".join(
        format_table(table, results[table]) for table in (9, 10)
    ) + "\n"

    destination = args.output or (root / "carrera_giunta_tables_9_10_lagrange.txt")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(content, encoding="utf-8")
    print(content, end="")
    print(f"\nSaved: {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
