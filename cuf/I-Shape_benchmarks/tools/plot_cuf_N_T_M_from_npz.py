#!/usr/bin/env python3
"""CUF N, Tz, My vs static equilibrium for either supported half-wave benchmark.

Uses only the CUF solution checkpoint, case YAML and shared CSF APIs.
The existing compare_cuf_fem3d_N_T_M.py (updated version in this package)
provides the common numerical routines. No FEM solution is required.
Default: 80 uniform longitudinal intervals, two Gauss sections per interval.
The reported averages are of sectional resultants, not of stresses.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np
import compare_cuf_fem3d_N_T_M as common


def run(args):
    _,_,bridge,load,constraint = common.load_physical_problem(args.case)
    x0,x1 = bridge.longitudinal_domain()
    field = common.CompiledDisplacementField.load(args.checkpoint)
    # Uniform physical-x intervals, independent of the FE discretization of CUF.
    boundaries = np.linspace(x0,x1,args.points+1)
    xs = common.gauss_layer_stations(boundaries)
    static,statics = common.static_reference(common.make_line_load(bridge,load,constraint),xs,x0,x1)
    actual,areas = common.integrate_cuf_sections(bridge,field,xs,order=args.section_gauss)
    meta = dict(section_gauss_order=args.section_gauss,
                longitudinal_intervals=args.points,
                longitudinal_partition='uniform physical x, independent of CUF longitudinal elements; match --points to H8 nx for a uniform H8 mesh',
                stress='C at the CSF quadrature point times recovered compiled kinematic strain; not an equilibrium-recovered or MITC-corrected stress field',
                limitation='CUF checkpoint does not contain authoritative material/load metadata; case and checkpoint must represent the same solved physical model. Static load uses the shared adapter surface measure.')
    modes = ('element-average','all-gauss') if args.sampling=='both' else (args.sampling,)
    for mode in modes:
        avg = mode=='element-average'
        convert = (lambda v: common.average_layers(xs,v)) if avg else (lambda v:v)
        common.write_single_outputs(args.output_dir/mode,convert(xs),convert(actual),convert(static),convert(areas),
            model='CUF',sampling=mode,x0=x0,x1=x1,case=args.case,checkpoint=args.checkpoint,
            statics=statics,metadata=meta,layer=np.arange(1,args.points+1) if avg else np.repeat(np.arange(1,args.points+1),2),
            no_plots=args.no_plots,dpi=args.dpi)


def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--case',required=True,type=Path)
    p.add_argument('--checkpoint','--cuf',dest='checkpoint',type=Path,required=True)
    p.add_argument('--points',type=int,default=80,help='Number of uniform longitudinal averaging intervals, not number of Gauss planes (default 80)')
    p.add_argument('--section-gauss',type=int,default=4)
    p.add_argument('--sampling',choices=('both','element-average','all-gauss'),default='both')
    p.add_argument('--output-dir',type=Path,default=Path('diagnostics/cuf_section_resultants'))
    p.add_argument('--no-plots',action='store_true')
    p.add_argument('--dpi',type=int,default=180)
    a=p.parse_args()
    if a.points<1 or a.section_gauss<2 or a.dpi<1:p.error('points >= 1, section-gauss >= 2, dpi >= 1 required')
    run(a)


if __name__=='__main__':main()
