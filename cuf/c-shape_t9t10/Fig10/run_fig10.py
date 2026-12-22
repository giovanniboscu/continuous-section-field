"""Run the CSF-CUF cases for Figure 10."""

import argparse
import os
import shutil
import subprocess
import time

from fig10_common import (
    ROOT,
    TAGS,
    case_path,
    out_dir,
    expected_dofs,
    profile,
    DOF_RE,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument("--solver", default="csf-cuf")
    parser.add_argument("--case", nargs="+", choices=TAGS)

    args = parser.parse_args()

    exe = shutil.which(args.solver)

    if exe is None:
        parser.error(f"Cannot find {args.solver}")

    env = os.environ.copy()

    env.update(
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        PYTHONUNBUFFERED="1",
    )

    logs = ROOT / "output" / "Fig10" / "logs"
    logs.mkdir(parents=True, exist_ok=True)

    tags = args.case or TAGS
    total_start = time.perf_counter()

    for i, tag in enumerate(tags, 1):

        folder = out_dir(tag)
        folder.mkdir(parents=True, exist_ok=True)

        # Remove stale numerical results.
        (folder / "profile.csv").unlink(missing_ok=True)
        (folder / f"Fig10_{tag}.cuf.npz").unlink(
            missing_ok=True
        )

        log = logs / f"{tag}.log"

        cmd = [
            exe,
            str(case_path(tag).relative_to(ROOT)),
        ]

        start = time.perf_counter()

        print(
            f"\n[{i}/{len(tags)}] Running {tag}",
            flush=True,
        )

        with log.open("w", encoding="utf-8") as stream:

            proc = subprocess.Popen(
                cmd,
                cwd=ROOT,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                errors="replace",
            )

            for line in proc.stdout:
                stream.write(line)
                stream.flush()
                print(line, end="", flush=True)

            status = proc.wait()

        if status:
            raise SystemExit(
                f"{tag}: solver failed ({status}); "
                f"inspect {log}"
            )

        counts = DOF_RE.findall(
            log.read_text(errors="replace")
        )

        if counts != [str(expected_dofs(tag))]:
            raise SystemExit(
                f"{tag}: unexpected DOF count {counts}"
            )

        profile(tag)

        elapsed = time.perf_counter() - start

        print(
            f"{tag}: PASS "
            f"({counts[0]} DOFs, {elapsed:.2f} s)",
            flush=True,
        )

    elapsed = time.perf_counter() - total_start

    print(
        f"\nCompleted {len(tags)} cases "
        f"in {elapsed:.2f} s"
    )


if __name__ == "__main__":
    main()