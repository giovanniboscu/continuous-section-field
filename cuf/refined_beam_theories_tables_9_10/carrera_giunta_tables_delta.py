#!/usr/bin/env python3
"""Generate Carrera-Giunta Tables 9/10 as aligned plain-text comparisons.

Place this script in cuf/refined_beam_theories_tables_9_10/.
Published values: Carrera-Giunta (2010), l/a=10.
Parentheses: round(CSF-CUF, 3) minus the published Carrera-Giunta value.
CSF-CUF results are read from actual table*_style_eqN.txt files.
"""

from __future__ import annotations

import argparse
from decimal import Decimal, ROUND_HALF_UP
import math
from pathlib import Path
import re

# Published values, in the same component order as the paper (l/a = 10).
PUBLISHED = {
    9: {
        18: (4.051, 3.040, 8.745),
        10: (4.038, 2.973, 8.742),
         9: (4.038, 2.967, 8.742),
         8: (4.035, 2.958, 8.740),
         7: (4.034, 2.946, 8.740),
         6: (4.026, 2.941, 8.738),
         5: (4.025, 2.929, 8.738),
         4: (4.014, 2.867, 8.743),
         3: (4.014, 2.814, 8.743),
         2: (3.878, 2.805, 8.593),
         1: (3.886, 0.058, 8.669),
    },
    10: {
        21: (2.293, 4.939, 4.675),
        20: (2.289, 4.937, 4.673),
        19: (2.261, 4.872, 4.612),
        10: (2.031, 4.412, 4.112),
         9: (1.899, 4.118, 3.777),
         8: (1.891, 4.118, 3.779),
         7: (1.655, 3.593, 3.118),
         6: (1.644, 3.598, 3.128),
         5: (1.609, 3.520, 3.013),
         4: (1.598, 3.510, 3.011),
         3: (0.656, 1.401, 1.332),
         2: (0.629, 1.388, 1.328),
         1: (0.209, 0.429, 0.201),
    },
}

HEADERS = {
    9: ("10*u_x,max", "10^3*|u_y,max|", "10^2*u_z,max"),
    10: ("10*|u_x,max|", "10*|u_y,max|", "10^2*u_z,max"),
}

FLOAT = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
ROW = re.compile(rf"^CSF-CUF\s+({FLOAT})\s+({FLOAT})\s+({FLOAT})\s*$", re.MULTILINE)


def load_csf_values(root: Path, table: int, n: int, eq: int) -> tuple[float, float, float]:
    report = (
        root / "output" / "taper00_prismatic"
        / f"table{table}_N{n}_navier_nodal"
        / f"table{table}_style_eq{eq}.txt"
    )
    if not report.is_file():
        raise FileNotFoundError(f"Missing Table {table}, N={n}, eq={eq}: {report}")

    content = report.read_text(encoding="utf-8")
    if not content.startswith(f"TABLE {table} - CSF-CUF"):
        raise ValueError(f"Unexpected report title: {report}")

    matches = ROW.findall(content)
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one CSF-CUF row, found {len(matches)}: {report}")
    values = tuple(float(value) for value in matches[0])
    if not all(math.isfinite(value) for value in values):
        raise ValueError(f"Non-finite values in: {report}")
    return values


def build_table(root: Path, table: int, eq: int) -> str:
    title = "BENDING" if table == 9 else "TORSION"
    widths = (5, 23, 23, 23)
    total_width = sum(widths) + 3  # spaces between four columns
    lines = [
        f"CARRERA-GIUNTA - TABLE {table} - {title} - l/a = 10",
        "=" * total_width,
        "Published Carrera-Giunta value (difference: CSF-CUF rounded - published)",
        f"CSF-CUF source: table{table}_style_eq{eq}.txt; rounding to 3 decimals",
        "",
        f"{'N':>{widths[0]}} " + " ".join(
            f"{name:>{width}}" for name, width in zip(HEADERS[table], widths[1:])
        ),
        "-" * total_width,
    ]

    for n in sorted(PUBLISHED[table], reverse=True):
        reference = PUBLISHED[table][n]
        computed = load_csf_values(root, table, n, eq)
        cells = []
        for ref, value in zip(reference, computed):
            rounded = Decimal(str(value)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
            delta = rounded - Decimal(str(ref))
            sign = "+" if delta > 0 else ""
            cells.append(f"{ref:.3f} ({sign}{delta:.3f})")
        lines.append(
            f"{n:>{widths[0]}} "
            + " ".join(f"{cell:>{width}}" for cell, width in zip(cells, widths[1:]))
        )

    lines.extend([
        "-" * total_width,
        "Note: N=1 in the paper includes a Poisson-locking correction;",
        "      standard CSF-CUF results do not include that correction.",
        "",
    ])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eq", type=int, choices=(1, 2, 3), default=3,
                        help="KKT equilibration iteration (default: 3)")
    parser.add_argument("--table", choices=("9", "10", "both"), default="both",
                        help="Choose Table 9, Table 10, or both (default: both)")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent
    tables = (9, 10) if args.table == "both" else (int(args.table),)

    # Validate all inputs before writing any output.
    generated = {table: build_table(root, table, args.eq) for table in tables}

    log_dir = root / "log"
    log_dir.mkdir(parents=True, exist_ok=True)
    for table, content in generated.items():
        destination = log_dir / f"carrera_giunta_table{table}_eq{args.eq}.txt"
        destination.write_text(content, encoding="utf-8")
        print(content)
        print(f"Saved: {destination}\n")


if __name__ == "__main__":
    main()
