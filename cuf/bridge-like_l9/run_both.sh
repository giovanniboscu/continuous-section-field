#!/usr/bin/env bash
# Adapted from upstream cuf/bridge-like/run_both.sh; GPL-3.0-only.
set -uo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if command -v csf-cuf >/dev/null 2>&1; then
  runner=(csf-cuf)
else
  PYTHON="${PYTHON:-python3}"
  if ! "$PYTHON" -c 'import csf.cuf.__main__' >/dev/null 2>&1; then
    echo 'Error: activate the CSF-CUF environment (csf-cuf or importable csf required).' >&2
    exit 127
  fi
  runner=("$PYTHON" -m csf.cuf)
fi
shopt -s nullglob
cases=("$ROOT"/cases/*.yaml)
if (( ${#cases[@]} == 0 )); then
  echo 'Error: no case YAML files found.' >&2
  exit 1
fi
failed=0
for case_file in "${cases[@]}"; do
  echo "===== Running $(basename "$case_file") ====="
  if ! "${runner[@]}" "$case_file"; then
    echo "FAILED: $(basename "$case_file")" >&2
    ((failed+=1))
  fi
done
echo "Completed: ${#cases[@]} cases, $failed failed."
(( failed == 0 ))
