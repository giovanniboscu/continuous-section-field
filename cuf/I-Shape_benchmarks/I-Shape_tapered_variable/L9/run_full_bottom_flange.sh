#!/usr/bin/env bash
# Version: 1.1 - full bottom flange, L15/L120, bending/torsion, transverse and longitudinal.
# Run from the L9 directory with the repository Python environment activated:
#   bash run_full_bottom_flange.sh
#
# Requires plot_strain_stress_boundary_v10.py v14.8.3 or later for consistent
# zero-based polygon IDs in PNG titles. Calculations are unchanged.
#
# All polygon IDs below are zero-based and include the 'inner' flange layer:
#   L15:  6 7 8 12 13 14
#   L120: 48..71 and 96..119
#
# L120 paths assume the same layout as L15, under L9_120/. Change those paths
# below if your matching model/checkpoints are stored elsewhere.
# Each discretization uses the same model.yaml for bending and torsion here;
# change it if your load cases use separate geometry/material model files.
#
# Runs eight jobs sequentially: four transverse jobs at x=500, followed by
# four longitudinal jobs along the full beam at the selected polygon vertices.
# Maps contain CUF fields; perimeter and longitudinal plots include FEM overlays.
# Longitudinal jobs export all three displacement components, all six stress
# components and all six strain components; no solver or recovery changes.
# Selected polygons are not merged into a single flange contour.
# All eight output directories are separate and located under comparison/.
# Re-running may overwrite matching files in those output directories.
# Stop on the first failed command; do not start subsequent jobs after failure.
set -euo pipefail

printf '\n[1/8] L15 bending: full bottom flange at x=500\n'
python3 -m csf.cuf.tools.plot_strain_stress_boundary_v10 \
  --csf-yaml L9_15/model.yaml \
  --checkpoint L9_15/tapered_bending/output/solution/tapered_bending_L9_15_eq1.cuf.npz \
  --fem3d ../../I-Shape_convergence_study/results/reproduction/fem_bending/B2/solution.npz \
  --stress-mode boundary \
  --transverse-x 500 \
  --transverse-perimeter \
  --polygon-ids 6 7 8 12 13 14 \
  --output-dir comparison/bending_L15_full_bottom_flange_x500

printf '\n[2/8] L120 bending: full bottom flange at x=500\n'
python3 -m csf.cuf.tools.plot_strain_stress_boundary_v10 \
  --csf-yaml L9_120/model.yaml \
  --checkpoint L9_120/tapered_bending/output/solution/tapered_bending_L9_120_eq1.cuf.npz \
  --fem3d ../../I-Shape_convergence_study/results/reproduction/fem_bending/B2/solution.npz \
  --stress-mode boundary \
  --transverse-x 500 \
  --transverse-perimeter \
  --polygon-ids {48..71} {96..119} \
  --output-dir comparison/bending_L120_full_bottom_flange_x500

printf '\n[3/8] L15 torsion: full bottom flange at x=500\n'
python3 -m csf.cuf.tools.plot_strain_stress_boundary_v10 \
  --csf-yaml L9_15/model.yaml \
  --checkpoint L9_15/tapered_torsion/output/solution/tapered_torsion_L9_15_eq1.cuf.npz \
  --fem3d ../../I-Shape_convergence_study/results/reproduction/fem_torsion/T2/solution.npz \
  --stress-mode boundary \
  --transverse-x 500 \
  --transverse-perimeter \
  --polygon-ids 6 7 8 12 13 14 \
  --output-dir comparison/torsion_L15_full_bottom_flange_x500

printf '\n[4/8] L120 torsion: full bottom flange at x=500\n'
python3 -m csf.cuf.tools.plot_strain_stress_boundary_v10 \
  --csf-yaml L9_120/model.yaml \
  --checkpoint L9_120/tapered_torsion/output/solution/tapered_torsion_L9_120_eq1.cuf.npz \
  --fem3d ../../I-Shape_convergence_study/results/reproduction/fem_torsion/T2/solution.npz \
  --stress-mode boundary \
  --transverse-x 500 \
  --transverse-perimeter \
  --polygon-ids {48..71} {96..119} \
  --output-dir comparison/torsion_L120_full_bottom_flange_x500

# Longitudinal mode is selected by omitting BOTH --transverse-x and
# --transverse-perimeter. The default longitudinal sampling is 201 stations.
# These curves follow the selected polygon vertices as the section varies.

printf '\n[5/8] L15 bending: full bottom flange along the beam\n'
python3 -m csf.cuf.tools.plot_strain_stress_boundary_v10 \
  --csf-yaml L9_15/model.yaml \
  --checkpoint L9_15/tapered_bending/output/solution/tapered_bending_L9_15_eq1.cuf.npz \
  --fem3d ../../I-Shape_convergence_study/results/reproduction/fem_bending/B2/solution.npz \
  --stress-mode boundary \
  --polygon-ids 6 7 8 12 13 14 \
  --output-dir comparison/bending_L15_full_bottom_flange_longitudinal

printf '\n[6/8] L120 bending: full bottom flange along the beam\n'
python3 -m csf.cuf.tools.plot_strain_stress_boundary_v10 \
  --csf-yaml L9_120/model.yaml \
  --checkpoint L9_120/tapered_bending/output/solution/tapered_bending_L9_120_eq1.cuf.npz \
  --fem3d ../../I-Shape_convergence_study/results/reproduction/fem_bending/B2/solution.npz \
  --stress-mode boundary \
  --polygon-ids {48..71} {96..119} \
  --output-dir comparison/bending_L120_full_bottom_flange_longitudinal

printf '\n[7/8] L15 torsion: full bottom flange along the beam\n'
python3 -m csf.cuf.tools.plot_strain_stress_boundary_v10 \
  --csf-yaml L9_15/model.yaml \
  --checkpoint L9_15/tapered_torsion/output/solution/tapered_torsion_L9_15_eq1.cuf.npz \
  --fem3d ../../I-Shape_convergence_study/results/reproduction/fem_torsion/T2/solution.npz \
  --stress-mode boundary \
  --polygon-ids 6 7 8 12 13 14 \
  --output-dir comparison/torsion_L15_full_bottom_flange_longitudinal

printf '\n[8/8] L120 torsion: full bottom flange along the beam\n'
python3 -m csf.cuf.tools.plot_strain_stress_boundary_v10 \
  --csf-yaml L9_120/model.yaml \
  --checkpoint L9_120/tapered_torsion/output/solution/tapered_torsion_L9_120_eq1.cuf.npz \
  --fem3d ../../I-Shape_convergence_study/results/reproduction/fem_torsion/T2/solution.npz \
  --stress-mode boundary \
  --polygon-ids {48..71} {96..119} \
  --output-dir comparison/torsion_L120_full_bottom_flange_longitudinal

printf '\nCompleted all eight full-bottom-flange transverse and longitudinal jobs.\n'
