#!/usr/bin/env python3
# Version: 1.1 - resolve the tapered study from the repository tools directory.
"""Sequential CSF-CUF runner. Place at I-Shape_benchmarks/tools/run_l9.py.

Python 3.8+ on Linux. Cases and logs are under I-Shape_tapered_variable/L9.
"""
import argparse
import csv
import os
import platform
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = (
    Path(__file__).resolve().parent.parent
    / "I-Shape_tapered_variable"
    / "L9"
)
LEVELS = (9, 15, 30, 60, 90, 120)
LOADS = {"bending": 3, "torsion": 5}


def timestamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def signature(path):
    try:
        info = path.stat()
        if info.st_size and path.is_file():
            return (info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    except FileNotFoundError:
        pass
    return None


def solve(command, emit):
    with subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, errors="replace",
                          env=dict(os.environ, PYTHONUNBUFFERED="1")) as proc:
        try:
            for line in proc.stdout:
                emit(line.rstrip("\n"), raw=True)
            return proc.wait()
        except BaseException:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["all", "missing", "status"], nargs="?",
                        default="all", help="Default: all (may overwrite solver outputs)")
    parser.add_argument("--fail-fast", action="store_true", help="Stop after first failure")
    args = parser.parse_args()
    running = args.mode != "status"
    if running:
        import fcntl
        lock = (ROOT / ".run_l9.lock").open("a")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error("Another run_l9.py process is active in this directory.")
        solver = shutil.which("csf-cuf")
        if not solver:
            parser.error("csf-cuf not found on PATH. Activate your project environment.")
    folder = ROOT / "logs" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    folder.mkdir(parents=True)
    print("Logs:", folder, flush=True)
    failures = 0
    start = time.monotonic()
    with (folder / "run.log").open("w", encoding="utf-8", buffering=1) as log, \
         (folder / "summary.csv").open("w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["case", "start", "end", "seconds", "status", "exit_code",
                         "nonempty", "expected", "updated", "details"])
        detail = None

        def emit(text, raw=False):
            line = text if raw else f"[{timestamp()}] {text}"
            print(line, flush=True)
            print(line, file=log)
            if detail is not None:
                print(line, file=detail)

        emit(f"Mode={args.mode} root={ROOT} Python={platform.python_version()}")
        if running:
            emit(f"Solver={solver}")
        jobs = [(n, load, count) for n in LEVELS for load, count in LOADS.items()]
        for index, (n, load, count) in enumerate(jobs, 1):
            name = f"L9_{n}/tapered_{load}"
            path = ROOT / name
            config = path / "case.yaml"
            output = path / "output"
            marker = output / ".run_l9_incomplete"
            files = [output / "solution" / f"tapered_{load}_L9_{n}_eq{i}.cuf.npz"
                     for i in range(1, count+1)]
            before = list(map(signature, files))
            complete = all(before) and not marker.exists()
            begin, tick = timestamp(), time.monotonic()
            code, note = "", ""
            state = "COMPLETE" if complete else "INCOMPLETE"
            execute = running and (args.mode == "all" or not complete)
            if running and not execute:
                state = "SKIPPED"
            if execute:
                detail = (folder / f"L9_{n}_{load}.log").open("w", encoding="utf-8", buffering=1)
            emit(f"[{index}/{len(jobs)}] {name}")
            try:
                if execute:
                    if not config.is_file():
                        raise FileNotFoundError(str(config))
                    output.mkdir(exist_ok=True)
                    marker.write_text(begin, encoding="utf-8")
                    command = [solver, str(config.relative_to(ROOT))]
                    emit(" ".join(command))
                    code = solve(command, emit)
                    stale = [p.name for p, old in zip(files, before)
                             if not signature(p) or signature(p) == old]
                    if code or stale:
                        state = "FAILED"
                        note = f"exit={code}"
                        if stale:
                            note += " missing/unchanged: " + ", ".join(stale)
                    else:
                        marker.unlink()
                        state = "OK"
                elif marker.exists():
                    note = "Previous run failed or was interrupted"
            except KeyboardInterrupt:
                state, note = "INTERRUPTED", "Stopped by user"
            except OSError as exc:
                state, note = "FAILED", str(exc)
            after = list(map(signature, files))
            found = sum(bool(s) for s in after)
            updated = sum(a is not None and a != b for a, b in zip(after, before))
            elapsed = round(time.monotonic() - tick, 3)
            writer.writerow([name, begin, timestamp(), elapsed, state, code,
                             found, count, updated, note])
            out.flush()
            emit(f"{name} {state} {found}/{count} checkpoints, {elapsed}s {note}")
            if detail is not None:
                detail.close()
                detail = None
            if state == "INTERRUPTED":
                return 130
            if state in ("FAILED", "INCOMPLETE"):
                failures += 1
                if args.fail_fast and running:
                    break
        emit(f"Checked {index}/{len(jobs)} cases, failed/incomplete={failures}, "
             f"elapsed={time.monotonic()-start:.1f}s")
    return int(failures > 0)


if __name__ == "__main__":
    sys.exit(main())
