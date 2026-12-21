#!/usr/bin/env bash
# Checkpoint plot commands adapted from upstream bridge-like/plot_traverse.sh.
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
MODE="${1:-bending}"
EQ="${2:-1}"
if [[ "$MODE" != bending && "$MODE" != torsion ]] || [[ ! "$EQ" =~ ^[1-5]$ ]]; then
  echo "Usage: bash $0 [bending|torsion] [1|2|3|4|5]" >&2
  exit 2
fi
CHECKPOINT="$ROOT/output/${MODE}_lagrangeL9_14domains_FEM10/bridge_${MODE}_lagrangeL9_14domains_FEM10_eq${EQ}.cuf.npz"
if [[ ! -f "$CHECKPOINT" ]]; then
  echo "Missing checkpoint: $CHECKPOINT. Run the corresponding case first." >&2
  exit 1
fi
cd "$ROOT"
"${PYTHON:-python3}" -m csf.cuf.tools.plot_strain_stress_boundary_v10 \
  --csf-yaml "$ROOT/models/bridge_geometry_L9_14domains.yaml" \
  --checkpoint "$CHECKPOINT" \
  --transverse-x 20 --transverse-grid 120 --transverse-vector-grid 50
