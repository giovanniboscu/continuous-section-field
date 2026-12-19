#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mode=${1:-status}
case "$mode" in status|missing|all) ;; *) echo "Usage: bash run.sh [status|missing|all]" >&2; exit 2;; esac
for n in 9 15 30 60 90 120; do
  for t in bending torsion; do
    d="L9_$n/tapered_$t"
    base="$d/output/solution/tapered_${t}_L9_$n"
    max=3
    if [[ $t == torsion ]]; then max=5; fi
    count=0
    for ((i=1;i<=max;i++)); do
      if [[ -s ${base}_eq$i.cuf.npz ]]; then ((count+=1)); fi
    done
    echo "$d  $count/$max"
    if [[ $mode == status || ( $mode == missing && $count == $max ) ]]; then continue; fi
    mkdir -p "$d/output"
    csf-cuf "$d/case.yaml" 2>&1 | tee "$d/output/run.log"
    for ((i=1;i<=max;i++)); do
      [[ -s ${base}_eq$i.cuf.npz ]] || { echo "Missing eq$i in $d" >&2; exit 1; }
    done
  done
done
