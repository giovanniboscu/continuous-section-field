#!/usr/bin/env python3
"""Run the published Carrera-Giunta Tables 9 and 10 Navier cases."""

from pathlib import Path
import csv
import subprocess
import sys
import time

# Only approximation orders reported in the paper.
series = {
    "table9navier": list(range(1, 11)) + [18],
    "table10navier": list(range(1, 11)) + [19, 20, 21],
}

root = Path(__file__).resolve().parent
log_root = root / "log"
log_root.mkdir(exist_ok=True)

summary_path = log_root / "timings.tsv"

with summary_path.open("w", newline="") as summary:
    writer = csv.writer(summary, delimiter="\t")
    writer.writerow(["table", "N", "elapsed_seconds", "status"])

    for table, orders in series.items():
        table_number = 9 if table == "table9navier" else 10
        table_log = log_root / table
        table_log.mkdir(exist_ok=True)

        for n in orders:
            case = root / "cases" / table / (
                f"maclaurin_table{table_number}_N{n:02d}_navier_nodal.yaml"
            )
            logfile = table_log / f"N{n:02d}.log"

            if not case.is_file():
                raise FileNotFoundError(case)

            cmd = [sys.executable, "-m", "csf.cuf", str(case)]

            print(f"[{table}] N={n:02d} START", flush=True)

            start = time.perf_counter()

            with logfile.open("w") as log:
                log.write("COMMAND: " + " ".join(cmd) + "\n\n")
                log.flush()

                result = subprocess.run(
                    cmd,
                    cwd=root,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    check=False,
                )

                elapsed = time.perf_counter() - start
                status = "OK" if result.returncode == 0 else "FAILED"

                log.write(
                    f"\nELAPSED_SECONDS: {elapsed:.3f}\n"
                    f"STATUS: {status}\n"
                    f"RETURN_CODE: {result.returncode}\n"
                )

            writer.writerow([table, n, f"{elapsed:.3f}", status])
            summary.flush()

            print(
                f"[{table}] N={n:02d} {status} "
                f"elapsed={elapsed:.3f}s",
                flush=True,
            )

            if result.returncode != 0:
                raise SystemExit(
                    f"Execution failed: {case}\nLog: {logfile}"
                )

print(f"\nCompleted. Timing summary: {summary_path}")
