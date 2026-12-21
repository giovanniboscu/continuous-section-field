#!/usr/bin/env bash
# Place this script alongside cases/ and problems/ in the existing example.
# Run after activating the CSF-CUF environment:
#   bash run_convergenza_L9_21_28.sh
# Runs ONLY the four refinement cases, sequentially; not the 14-domain baseline.
set -uo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
CASES=(
  bending_lagrangeL9_21domains_FEM10.yaml
  torsion_lagrangeL9_21domains_FEM10.yaml
  bending_lagrangeL9_28domains_FEM10.yaml
  torsion_lagrangeL9_28domains_FEM10.yaml
)

# Check all input paths before starting any solve.
for name in "${CASES[@]}"; do
  if [[ ! -f "$ROOT/cases/$name" ]]; then
    printf 'ERROR: missing case: %s\n' "$ROOT/cases/$name" >&2
    printf 'Place this script beside the cases/ and problems/ folders.\n' >&2
    exit 2
  fi
done
for name in bending_L9_21domains.yaml torsion_L9_21domains.yaml \
            bending_L9_28domains.yaml torsion_L9_28domains.yaml; do
  if [[ ! -f "$ROOT/problems/$name" ]]; then
    printf 'ERROR: missing problem: %s\n' "$ROOT/problems/$name" >&2
    exit 2
  fi
done

if command -v csf-cuf >/dev/null 2>&1; then
  runner=(csf-cuf)
else
  PYTHON="${PYTHON:-python3}"
  if ! "$PYTHON" -c 'import csf.cuf.__main__' >/dev/null 2>&1; then
    printf 'ERROR: activate the CSF-CUF environment first.\n' >&2
    exit 127
  fi
  runner=("$PYTHON" -m csf.cuf)
fi

# Keep any relative solver diagnostics inside the example directory.
cd -- "$ROOT" || exit 2
failed=0
failures=()
for name in "${CASES[@]}"; do
  printf '\n===== Running %s =====\n' "$name"
  if "${runner[@]}" "$ROOT/cases/$name"; then
    printf 'OK: %s\n' "$name"
  else
    printf 'FAILED: %s\n' "$name" >&2
    failures+=("$name")
    failed=$((failed + 1))
  fi
done

printf '\nCompleted: %d cases, %d failed.\n' "${#CASES[@]}" "$failed"
if (( failed > 0 )); then
  printf 'Failed cases:\n' >&2
  printf '  %s\n' "${failures[@]}" >&2
  exit 1
fi
exit 0
