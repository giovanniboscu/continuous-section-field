#!/usr/bin/env python3
"""Generate Markdown comparison tables from a directory of Carrera TXT reports.

Requirements
------------
Python 3.9 or newer. No third-party packages are required.

Expected input layout
---------------------
The input is a DIRECTORY, not an archive. The program searches recursively:

    L9_9/tapered_bending/output/solution/table9_style_eq1.txt
    L9_9/tapered_torsion/output/solution/table10_style_eq1.txt
    L9_15/...
    L9_120/...

Intermediate directory names are unrestricted. Each report must have an
ancestor named L9_<integer>; that integer identifies the refinement level.
Levels are discovered automatically and sorted numerically.

Numerical meaning
-----------------
The program reads the three global normalized displacement extrema already
printed by the CSF-CUF postprocessor. It does not reconstruct displacement
fields, search for extrema, apply normalization, or calculate a field RMS.
FEM triples must already use the SAME axes, criteria, units and normalization.
Signed percentage differences are 100 * (CSF-CUF / FEM - 1).

Equilibration policy
--------------------
By default, all available equilibrations are read. Reports for the same case
and level must contain identical printed triples; otherwise the program stops
instead of averaging or silently choosing a result. Use --eq N to select one
equilibration explicitly. Equality of printed values does not imply equality
of the complete numerical solutions.

Example (run from the directory containing the L9_* directories)
--------------------------------------------------------------
python3 comparisons_tables.py . \\
    --fem-bending 9.999964 5.378937 18.784846 \\
    --fem-torsion 3.053334 4.908348 5.174285 \\
    -o confronto.md

The generated report, code comments, docstrings, CLI help and error messages
are entirely in English. Without -o, Markdown is written to stdout.

Output interpretation
---------------------
Four Markdown tables are generated when both load cases are available:
normalized bending maxima, signed bending differences, normalized torsion
maxima, and signed torsion differences. Values are printed to six decimals;
percentage differences are calculated before formatting and printed to three.
A positive percentage means the CSF-CUF value exceeds the FEM reference.
A negative percentage means it is below that reference. The supplied FEM
solution is a numerical reference, not an assumed exact continuum solution.
Smaller changes between refinement levels indicate stabilization of these
reported extrema, but do not by themselves establish full-field convergence.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path
import re
import sys
from typing import Iterator

VERSION = "1.2-directory-english"

# Only these report filenames are recognized. The captured numbers identify
# the physical case (9 = bending, 10 = torsion) and equilibration iteration.
REPORT = re.compile(r"table(9|10)_style_eq(\d+)\.txt")

# A complete directory-name match prevents confusing L9_9 with L9_90, or
# accepting unrelated names that merely contain a similar substring.
LEVEL = re.compile(r"L9_(\d+)")

# Match a complete CSF-CUF summary row, not the subsequent component/location
# rows. Float conversion below accepts ordinary and scientific notation.
ROW = re.compile(r"^CSF-CUF\s+(\S+)\s+(\S+)\s+(\S+)\s*$", re.MULTILINE)

# A key identifies one case/level pair. Values retain the report's component
# order: paper ux, paper uy, paper uz, with the report's scales already applied.
Triple = tuple[float, float, float]
Key = tuple[int, int]


def iter_reports(source: Path) -> Iterator[tuple[Path, str]]:
    """Yield recognized report paths and decoded contents below source.

    No archives are opened or extracted. UTF-8 with an optional byte-order
    mark is accepted. Sorting makes processing deterministic across systems.
    """
    if not source.is_dir():
        raise ValueError(f"Input must be an existing directory, not an archive: {source}")
    for path in sorted(source.rglob("*.txt")):
        # Ignore unrelated TXT files, including any user-written notes.
        if path.is_file() and REPORT.fullmatch(path.name):
            yield path, path.read_text(encoding="utf-8-sig")


def refinement_level(path: Path) -> int:
    """Find the unique L9_<integer> ancestor identifying a report's level."""
    levels = [int(match.group(1)) for parent in path.parents
              if (match := LEVEL.fullmatch(parent.name))]
    # Nested level directories would be ambiguous, so do not guess which to use.
    if len(levels) != 1:
        raise ValueError(f"Expected exactly one L9_<integer> ancestor: {path}")
    return levels[0]


def collect(source: Path, eq: int | None) -> tuple[dict[Key, Triple], int]:
    """Validate reports, group equilibrations, and return unique triples.

    The returned count is the number of selected TXT reports, not the number
    of output rows. With six levels, two cases and 3/5 equilibrations per case,
    48 input reports produce 12 unique CSF-CUF rows.
    """
    groups: dict[Key, list[tuple[Path, Triple]]] = {}
    for path, text in iter_reports(source):
        match = REPORT.fullmatch(path.name)
        assert match is not None  # iter_reports already checked this condition.
        table, iteration = map(int, match.groups())
        if eq is not None and iteration != eq:
            continue
        level = refinement_level(path)

        # Cross-check the content against the filename to detect mislabeled files.
        header = rf"^TABLE\s+{table}\s+-\s+CSF-CUF\s*$"
        if not re.search(header, text, re.MULTILINE):
            raise ValueError(f"Missing or inconsistent table header: {path}")
        matches = ROW.findall(text)
        if len(matches) != 1:
            raise ValueError(f"Expected exactly one global CSF-CUF maxima row: {path}")
        values = tuple(float(value) for value in matches[0])
        if not all(math.isfinite(value) for value in values):
            raise ValueError(f"Non-finite maxima: {path}")
        groups.setdefault((table, level), []).append((path, values))

    if not groups:
        raise ValueError("No matching Carrera reports found for the requested selection.")
    result: dict[Key, Triple] = {}
    for key, records in groups.items():
        values = records[0][1]
        # Compare printed values exactly: no hidden tolerance or averaging is used.
        if any(record[1] != values for record in records):
            names = "\n  ".join(str(record[0]) for record in records)
            raise ValueError(
                f"Different reported maxima for table {key[0]}, L9_{key[1]}. "
                f"Select one equilibration with --eq.\n  {names}"
            )
        result[key] = values
    return result, sum(len(records) for records in groups.values())


def markdown_table(headers: list[str], rows: list[list[str]]) -> str:
    """Format a Markdown table with a left-aligned label and numeric columns."""
    # Escape user-provided labels so a pipe cannot introduce an extra column.
    def cell(value: str) -> str:
        return value.replace("|", "\\|").replace("\n", " ").replace("\r", " ")

    lines = ["| " + " | ".join(cell(h) for h in headers) + " |",
             "| " + " | ".join(["---"] + ["---:"] * (len(headers) - 1)) + " |"]
    lines.extend("| " + " | ".join(cell(value) for value in row) + " |" for row in rows)
    return "\n".join(lines)


def render(data: dict[Key, Triple], count: int, args: argparse.Namespace) -> str:
    """Build the complete report without changing or recomputing input maxima."""
    lines = ["# CSF-CUF and FEM 3D: displacement-extrema comparison", "",
             f"CSF-CUF source directory: `{args.source.as_posix()}`. Reports read: {count}.", "",
             "The tables compare the three global displacement extrema already printed "
             "in the CSF-CUF Carrera reports with the FEM reference triples supplied "
             "on the command line. Each component is dimensionless and retains the "
             "paper-axis convention, extremum criterion and scale used by its source report.", "",
             "**Signed percentage difference:** `100 * (CSF-CUF / FEM - 1)`. "
             "Positive values indicate a CSF-CUF value above the FEM reference; "
             "negative values indicate a value below it. Percentages are calculated "
             "from the input values before display rounding.", "",
             "**Scope:** these are comparisons of reported global extrema, which may "
             "occur at different physical locations. They are not displacement-field "
             "RMS values, volume integrals, or pointwise comparisons. No additional "
             "normalization is applied by this program.", "",
             "**Reference compatibility:** matching geometry, materials, loading, "
             "boundary conditions, coordinate conventions and normalization must be "
             "verified separately. The FEM result is a discretized numerical reference, "
             "not an assumed exact solution. Stabilization of extrema alone does not "
             "establish convergence of the complete displacement field."]
    if args.eq is None:
        lines += ["", "**Equilibration handling:** for each load case and refinement level, "
                  "all available reports have identical printed extrema and are grouped "
                  "into one row. The program does not average different values and does "
                  "not require every level to contain the same set of equilibrations."]
    else:
        lines += ["", f"**Selected equilibration:** eq{args.eq}. "
                  "Only reports for this equilibration are included."]

    # Scaling differs between Table 9 and Table 10, especially for uy.
    # These headers describe existing normalized values; no extra factors are applied.
    cases = [
        (9, "Bending", args.fem_bending, args.bending_label,
         ["Model", "10 ux*", "1000 abs(uy*)", "100 uz*"]),
        (10, "Torsion", args.fem_torsion, args.torsion_label,
         ["Model", "10 abs(ux*)", "10 abs(uy*)", "100 uz*"]),
    ]
    for table, title, reference, label, headers in cases:
        levels = sorted(level for case, level in data if case == table)
        if not levels:
            # Missing cases are explicitly reported, never interpolated or invented.
            lines += ["", f"## {title}", "", "No matching reports are available for this load case."]
            continue
        rows = [[label] + [f"{value:.6f}" for value in reference]]
        for level in levels:
            rows.append([f"CSF–CUF L9_{level}"] +
                        [f"{value:.6f}" for value in data[table, level]])
        lines += ["", f"## {title} - normalized global extrema (Table {table})", "",
                  markdown_table(headers, rows)]

        # Divide each component by its own FEM reference. The sign distinguishes
        # overshoot from undershoot; these percentages are not absolute errors.
        errors = []
        for level in levels:
            percentages = [100 * (value / fem - 1)
                           for value, fem in zip(data[table, level], reference)]
            errors.append([f"L9_{level}"] + [f"{value:+.3f}" for value in percentages])
        lines += ["", f"## {title} - signed differences relative to FEM 3D (%)", "",
                  markdown_table(["Model", "ux", "uy", "uz"], errors)]
    return "\n".join(lines) + "\n"


def main() -> None:
    """Parse CLI options, validate references, and save or print Markdown."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    # Omitting the directory means the current working directory, so this also
    # works when the script itself is stored elsewhere (for example in tools/).
    parser.add_argument("source", type=Path, nargs="?", default=Path("."),
                        help="Root report directory (default: current directory; no archives)")
    parser.add_argument("-o", "--output", type=Path,
                        help="Markdown output path (default: stdout; an existing file is overwritten)")
    # Require explicit FEM values rather than embedding a particular benchmark.
    parser.add_argument("--fem-bending", type=float, nargs=3, required=True,
                        metavar=("UX", "UY", "UZ"), help="Normalized FEM bending reference")
    parser.add_argument("--fem-torsion", type=float, nargs=3, required=True,
                        metavar=("UX", "UY", "UZ"), help="Normalized FEM torsion reference")
    parser.add_argument("--bending-label", default="FEM 3D B2")
    parser.add_argument("--torsion-label", default="FEM 3D T2")
    parser.add_argument("--eq", type=int,
                        help="Select one equilibration; otherwise require equal reported maxima")
    parser.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args()
    if args.eq is not None and args.eq < 1:
        parser.error("--eq must be a positive integer.")
    # Relative differences cannot be defined using a zero or non-finite divisor.
    for reference in (args.fem_bending, args.fem_torsion):
        if not all(math.isfinite(value) and value != 0 for value in reference):
            parser.error("FEM references must be finite and nonzero.")
    try:
        data, count = collect(args.source, args.eq)
        text = render(data, count, args)
        if args.output:
            # Do not allow a mistaken output filename to overwrite an input TXT.
            if REPORT.fullmatch(args.output.name):
                raise ValueError("Output must not use a Carrera input-report filename.")
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(text, encoding="utf-8")
            print(f"Written: {args.output}", file=sys.stderr)
        else:
            # Keep stdout clean so shell redirection can also save the report.
            print(text, end="")
    except (OSError, ValueError, UnicodeError) as exc:
        # Expected input errors get concise messages instead of Python tracebacks.
        parser.exit(1, f"Error: {exc}\n")


# Importing this file has no side effects; the CLI runs only when executed.
if __name__ == "__main__":
    main()
