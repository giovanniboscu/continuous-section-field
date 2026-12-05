#!/usr/bin/env python3
"""Native OpenSees H8 N, Tz, My vs static equilibrium for either benchmark.

Uses only the FEM3D solution checkpoint, case YAML and existing CSF APIs.
Integrates four native transverse Gauss stresses on each axial Gauss plane.
Default outputs both native planes and equal-weight longitudinal layer averages.
No CUF solution is required. No stress extrapolation, transverse P0 or smoothing.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np
import compare_cuf_fem3d_N_T_M as common


def run(args):
    _,_,bridge,load,constraint = common.load_physical_problem(args.case)
    x0,x1 = bridge.longitudinal_domain()
    fem,meta = common.read_fem(args.fem_npz)
    common.require_close([meta['x0'],meta['x1']],[x0,x1],'FEM longitudinal domain',rtol=0,atol=1e-9)
    names=[str(e['s0_name']) for e in bridge.section_provider.inspect_section_entities(x0)]
    if names!=meta['names']:
        raise ValueError('FEM CSF domain names/order do not match the supplied model')
    planes=common.integrate_h8_planes(fem,x0,x1)
    xs=np.array([p['x'] for p in planes]); layers=np.array([p['layer'] for p in planes])
    if not np.array_equal(layers,np.repeat(np.arange(1,len(xs)//2+1),2)):
        raise ValueError('Expected exactly two consecutive native Gauss planes per H8 layer')
    a=1/np.sqrt(3.)
    common.require_close([p['r'] for p in planes],np.tile([-a,a],len(xs)//2),'Native axial Gauss order',rtol=0,atol=1e-12)
    actual=np.array([p['result'] for p in planes])
    static,statics=common.static_reference(common.make_line_load(bridge,load,constraint),xs,x0,x1)
    common.audit_load_and_support(meta,statics,x0,x1)
    common.audit_fem_materials(bridge,meta)
    # CSF geometry audit, independent of H8 stress integration and of any CUF solution.
    areas=np.array([area for _,_,area in common.section_quadrature(bridge,xs,args.section_gauss,planes=planes,region=meta['region'])])
    details=dict(H8_elements=len(fem.ids),longitudinal_intervals=len(xs)//2,
                 section_gauss_order_for_geometry_audit=args.section_gauss,
                 stress='native OpenSees stdBrick, 2x2 direct transverse quadrature on each axial Gauss plane; no stress reconstruction or transverse P0',
                 limitation='Native point association follows checkpoint metadata and the existing FEM3DH8 reader. The mean is a two-point longitudinal quadrature of integrated resultants, not a local midpoint stress or proof of local equilibrium. Static load uses the shared adapter surface measure.')
    modes=('element-average','all-gauss') if args.sampling=='both' else (args.sampling,)
    for mode in modes:
        avg=mode=='element-average'
        convert=(lambda v:common.average_layers(xs,v)) if avg else (lambda v:v)
        common.write_single_outputs(args.output_dir/mode,convert(xs),convert(actual),convert(static),convert(areas),
            model='FEM3D',sampling=mode,x0=x0,x1=x1,case=args.case,checkpoint=args.fem_npz,
            statics=statics,metadata=details,layer=layers[::2] if avg else layers,
            no_plots=args.no_plots,dpi=args.dpi)


def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--case',type=Path,required=True)
    p.add_argument('--fem-npz','--fem3d',dest='fem_npz',type=Path,required=True)
    p.add_argument('--section-gauss',type=int,default=4,help='CSF geometry audit quadrature order; does not change native H8 stress quadrature')
    p.add_argument('--sampling',choices=('both','element-average','all-gauss'),default='both')
    p.add_argument('--output-dir',type=Path,default=Path('diagnostics/fem3d_section_resultants'))
    p.add_argument('--no-plots',action='store_true')
    p.add_argument('--dpi',type=int,default=180)
    a=p.parse_args()
    if a.section_gauss<2 or a.dpi<1:p.error('section-gauss >= 2 and dpi >= 1 required')
    run(a)


if __name__=='__main__':main()
