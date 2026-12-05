#!/usr/bin/env python3
"""Section resultants for the shared supported half-wave CSF-CUF/H8 benchmarks.

CSF-CUF: C(x,y,z) @ compiled displacement strain, independent sectional
quadrature over the actual CSF domains. FEM3D: native OpenSees stdBrick
stresses, 2x2 quadrature at each of the two longitudinal Gauss planes of
each H8 layer. Neither averaging nor extrapolation of FEM stresses.

All coordinates use solver axes (x longitudinal); positive-x cut face:
N = integral sigma_xx, Tz = integral tau_xz, My = integral z*sigma_xx.
My is about the fixed global y axis through (y,z)=(0,0), not a moving centroid.
The static reference uses the declared physical load and end supports. It
reuses the current shared horizontal-ruled-surface adapter's measure; it is
independent of both displacement solutions, not an independent audit of that
adapter's surface law. This tool is intentionally not a general H8 slicer.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np
from matplotlib.path import Path as PolygonPath

from csf.cuf.numerics.integration import FixedGaussPolygonIntegrator
from csf.cuf.solver.compiled_field import CompiledDisplacementField
from csf.cuf.tools.plot_strain_stress_boundary_v10 import (
    FEM3DH8, validate_checkpoint_domain_lookups,
)
from csf.cuf.adapters.problem.surface_halfwave_transverse_supported import (
    HorizontalRuledSurface, SurfaceSelector,
)

# Reuse the exact shared physical-contract loader from the sibling FEM driver.
# Importing this driver does not import OpenSees or run a solve.
DRIVER_DIR = Path(__file__).resolve().parents[1] / 'fem3d_opensees'
if not (DRIVER_DIR / 'run_opensees_csf.py').is_file():
    raise ImportError(f'Place this script in I-Shape_benchmarks/tools; missing {DRIVER_DIR}')
sys.path.insert(0, str(DRIVER_DIR))
from run_opensees_csf import load_physical_problem, resolve_physical_contract

NAMES = ('N', 'Tz', 'My')
UNITS = ('N', 'N', 'N mm')


def require_close(actual, expected, label, *, rtol=1e-8, atol=1e-8):
    if not np.allclose(actual, expected, rtol=rtol, atol=atol):
        raise ValueError(f'{label}: mismatch (max abs difference '
                         f'{np.max(np.abs(np.asarray(actual)-np.asarray(expected))):.8g})')


def finite_array(data, key, shape=None):
    a = np.asarray(data[key], dtype=float)
    if (shape is not None and a.shape != shape) or not np.isfinite(a).all():
        raise ValueError(f'Invalid checkpoint array {key}: shape={a.shape}, expected={shape}')
    return a


def read_fem(path):
    """Use the existing native H8 reader, preserving its Voigt permutation."""
    fem = FEM3DH8(path)
    if fem.native_stresses is None:
        raise ValueError('Native OpenSees Gauss stresses are required; no stress reconstruction fallback.')
    with np.load(path, allow_pickle=False) as data:
        for k, expected in (
            ('status', 'solved_opensees'),
            ('load_definition', 'actual_surface_halfwave_global_z'),
            ('boundary_definition', 'transverse_end_supports_axial_gauge'),
        ):
            if str(data[k].item()) != expected:
                raise ValueError(f'FEM checkpoint {k} must be {expected!r}')
        raw_regions = np.asarray(data['element_region'])
        if raw_regions.shape != (len(fem.ids),) or not np.issubdtype(raw_regions.dtype, np.integer):
            raise ValueError('Invalid FEM element_region; expected zero-based integer CSF domain IDs.')
        if list(data['element_C_component_order']) != ['xx','yy','zz','yz','xz','xy']:
            raise ValueError('Unexpected element_C component order')
        nodes = finite_array(data, 'nodes')
        support_ids = np.asarray(data['support_nodes'])
        if (support_ids.ndim != 1 or not np.issubdtype(support_ids.dtype, np.integer)
                or np.any(support_ids < 0) or np.any(support_ids >= len(nodes))):
            raise ValueError('Invalid support node indices')
        fixity = np.asarray(data['fixed_dof_mask'],dtype=bool)
        if fixity.shape!=nodes.shape:
            raise ValueError('Invalid FEM fixity array')
        if not np.array_equal(np.flatnonzero(fixity.any(axis=1)),np.sort(support_ids)):
            raise ValueError('Support nodes do not match FEM fixity')
        gauge = int(data['gauge_node'].item())
        if not np.array_equal(np.flatnonzero(fixity[:,0]),[gauge]):
            raise ValueError('Expected exactly one axial gauge restraint')
        metadata = dict(
            nodes_x=nodes[:,0], fixity=fixity,
            support_fixity=fixity[support_ids], gauge_node=gauge,
            region=raw_regions.astype(int) + 1,
            names=list(map(str, data['element_region_names'])),
            centroids=finite_array(data, 'element_geometric_centroid', (len(fem.ids),3)),
            matrices=finite_array(data, 'element_C', (len(fem.ids),6,6)),
            force=finite_array(data, 'force_resultant_N', (3,)),
            moment=finite_array(data, 'moment_resultant_Nmm', (3,)),
            support_x=nodes[support_ids,0],
            reactions=finite_array(data, 'support_reactions', (len(support_ids),3)),
            x0=float(data['x0'].item()), x1=float(data['x1'].item()),
        )
    return fem, metadata


def integrate_h8_planes(fem, x0, x1):
    """Integrate native stresses on constant-physical-x H8 Gauss planes.

    Shared driver puts local r along x. Each fixed-r plane has four s,t
    Gauss points of unit weight. dA=det(d(y,z)/d(s,t)) ds dt; not det(J3D).
    """
    X = fem.coords
    tol = 1e-10 * max(1., abs(x0), abs(x1), x1-x0)
    minus = fem.SIGNS[:,0] < 0
    plus = ~minus
    xl = X[:,minus,0].mean(axis=1)
    xr = X[:,plus,0].mean(axis=1)
    if (np.max(np.abs(X[:,minus,0] - xl[:,None])) > tol
            or np.max(np.abs(X[:,plus,0] - xr[:,None])) > tol
            or np.any(xr-xl <= tol)):
        raise ValueError('Only H8 layers with planar constant-x r-faces and positive x direction are supported.')
    # Use one actual node coordinate on each face to avoid roundoff in grouping.
    intervals, layer = np.unique(np.column_stack((X[:,0,0], X[:,1,0])), axis=0, return_inverse=True)
    require_close(intervals[0,0], x0, 'FEM start', rtol=0, atol=tol)
    require_close(intervals[-1,1], x1, 'FEM end', rtol=0, atol=tol)
    require_close(intervals[1:,0], intervals[:-1,1], 'Contiguous FEM layers', rtol=0, atol=tol)
    if np.any(np.bincount(layer) != np.bincount(layer)[0]):
        raise ValueError('FEM layers do not have a constant transverse mesh count')
    natural = fem.gauss_natural
    a = 1 / np.sqrt(3.)
    weights = np.empty((len(X),8))
    for gi, q in enumerate(natural):
        _, d = fem.shape(q)
        J = np.einsum('eai,aj->eij', X, d, optimize=True)
        if np.max(np.abs(J[:,0,1:])) > tol or np.any(J[:,0,0] <= 0):
            raise ValueError('Native Gauss planes are not constant physical x')
        weights[:,gi] = np.linalg.det(J[:,1:,1:])
    if not np.isfinite(weights).all() or np.any(weights <= 0):
        raise ValueError('Nonpositive or nonfinite transverse H8 Jacobian')
    planes = []
    for i, (left,right) in enumerate(intervals):
        ids = np.flatnonzero(layer == i)
        for r in (-a,a):
            g = np.flatnonzero(np.isclose(natural[:,0],r,rtol=0,atol=1e-12))
            if len(g) != 4:
                raise ValueError('Expected exactly four native transverse Gauss points per H8 plane')
            x = float(left + (1+r)*0.5*(right-left))
            coords = fem.gauss_coordinates[ids][:,g,:]
            require_close(coords[...,0],x,'Physical Gauss station',rtol=0,atol=tol)
            w = weights[ids][:,g].reshape(-1)
            yz = coords[...,1:].reshape(-1,2)
            s = fem.native_stresses[ids][:,g,:].reshape(-1,6)
            # native_stresses has already been permuted into CUF order xx,yy,zz,yz,xz,xy.
            result = np.array([w @ s[:,0], w @ s[:,4], w @ (yz[:,1]*s[:,0])])
            planes.append(dict(x=x, layer=i+1, r=float(r), ids=ids, yz=yz,
                               weights=w, result=result))
    return planes


def section_quadrature(bridge, xs, order, *, planes=None, region=None):
    """Yield the CSF domains and quadrature for each physical section.

    If H8 Gauss planes are supplied, audit their geometry independently;
    no H8 stress or displacement is needed for CUF-only integration.
    """
    provider = bridge.section_provider
    n = provider.number_of_domains(float(xs[0]))
    integrator = FixedGaussPolygonIntegrator(order=order)
    if planes is not None:
        if len(planes) != len(xs) or region is None or set(region.tolist()) != set(range(1,n+1)):
            raise ValueError('FEM region IDs/planes do not match CSF domains')
    for i,x in enumerate(xs):
        x = float(x)
        domains = provider.domains(x)
        if len(domains) != n:
            raise ValueError(f'Changing CSF domain count at x={x}')
        p = None if planes is None else planes[i]
        if p is not None:
            require_close(x,p['x'],'Section station',rtol=0,atol=1e-9)
            ids = np.repeat(region[p['ids']],4)
        quadrature = []
        area = 0.
        for k,domain in enumerate(domains,1):
            if domain.excluded_vertices or domain.weightabs is None or domain.weightabs <= 0:
                raise ValueError('The shared H8 benchmark requires nonvoid domains without exclusions')
            ys,zs,w = integrator.quadrature_points(domain)
            if p is not None:
                selected = ids == k
                fyz,fw = p['yz'][selected], p['weights'][selected]
                if not len(fw):
                    raise ValueError(f'Missing FEM region {k} at x={x}')
                if not np.all(PolygonPath(domain.vertices).contains_points(fyz)):
                    raise ValueError(f'FEM Gauss points outside CSF region {k} at x={x}')
                require_close([fw.sum(), fw @ fyz[:,0], fw @ fyz[:,1]],
                              [w.sum(), w @ ys, w @ zs],
                              f'FEM/CSF area and first moments, x={x:g}, region={k}',
                              rtol=1e-8, atol=1e-6)
            area += float(w.sum())
            quadrature.append((k,ys,zs,w))
        if p is not None:
            p['area'] = area
        yield x, quadrature, area


def integrate_cuf_sections(bridge, field, xs, *, order, planes=None, region=None):
    """Integrate CUF C times kinematic strain without any FEM dependency."""
    x0,x1 = bridge.longitudinal_domain()
    xs = np.asarray(xs,dtype=float)
    require_close([field.x_start,field.x_end],[x0,x1],'CUF longitudinal domain',rtol=0,atol=1e-9)
    lookup = validate_checkpoint_domain_lookups(field, bridge.field, [x0,*xs,x1])
    if lookup[x0] is None or any(lookup[float(x)] is None for x in xs):
        raise ValueError('Explicit solved-field domains (v4 or v5) required for material-side integration')
    material = bridge.constitutive_provider
    results, areas = [], []
    for i,(x,quadrature,area) in enumerate(section_quadrature(bridge,xs,order,planes=planes,region=region)):
        result = np.zeros(3)
        for k,ys,zs,w in quadrature:
            for y,z,weight in zip(ys,zs,w):
                y,z,weight = map(float,(y,z,weight))
                eps = np.asarray(field.strain(x,y,z,domain_index=lookup[x][k]),dtype=float)
                C = np.asarray(material.matrix(x=x,domain_id=k,y=y,z=z),dtype=float)
                if eps.shape != (6,) or C.shape != (6,6):
                    raise ValueError('Unexpected CUF strain or CSF constitutive dimensions')
                sigma = C @ eps
                if not np.isfinite(sigma).all():
                    raise ValueError(f'Non-finite CUF stress at {(x,y,z)}')
                result += weight * np.array([sigma[0],sigma[4],z*sigma[0]])
        results.append(result)
        areas.append(area)
        if i==0 or (i+1)%10==0 or i+1==len(xs):
            print(f'[CUF] section {i+1}/{len(xs)}, x={x:.8g} mm',flush=True)
    return np.asarray(results),np.asarray(areas)


def section_values(bridge, field, planes, region, *, order):
    """Preserve the original combined comparator interface and geometry audit."""
    values,_ = integrate_cuf_sections(bridge,field,[p['x'] for p in planes],
                                       order=order,planes=planes,region=region)
    return values


def audit_fem_materials(bridge, meta):
    """Verify FEM's saved constant element C at the saved sampling centroid."""
    for i,(p,k) in enumerate(zip(meta['centroids'],meta['region'])):
        x,y,z = map(float,p)
        expected = bridge.constitutive_provider.matrix(x=x,domain_id=int(k),y=y,z=z)
        require_close(meta['matrices'][i], expected, f'FEM element {i+1} centroid material')
    print(f'[audit] all {len(meta["region"])} FEM element constitutive matrices match CSF at saved centroids',flush=True)


def make_line_load(bridge,load,constraint):
    """Reuse the existing surface measure, not a second geometric law."""
    law,measure,traction,edges,bc = resolve_physical_contract(bridge,load,constraint)
    if (law!='actual_surface_halfwave_global_z' or measure!='actual'
            or bc.get('kind')!='transverse_end_supports'
            or tuple(bc.get('locations',()))!=('start','end')
            or set(bc.get('fixed_components',()))!={1,2}):
        raise ValueError('Only actual global-z half-wave traction with transverse end supports is supported')
    x0,x1 = bridge.longitudinal_domain()
    provider = bridge.section_provider
    names = {int(e['idx'])+1:e['s0_name'] for e in provider.inspect_section_entities(x0)}
    loaded = [(HorizontalRuledSurface(section_provider=provider,
                       selector=SurfaceSelector(names[int(k)],int(e)),x0=x0,x1=x1),float(p))
              for k,e,p,_ in edges]
    def q(x):
        return float(sum(traction(p,x)*surface.edge(x).width*surface.inclination_factor
                         for surface,p in loaded))
    return q


def static_reference(q, xs, x0, x1):
    """Equilibrium of the left free body, with no end moment or axial force.

    F(x)=int q(s)ds, H(x)=int (s-x0)*q(s)ds, R1=-H(L)/L,
    R0=-F(L)-R1. Positive-x-face Tz=-(R0+F), My=(x-x0)*Tz+H.
    """
    L = x1-x0
    stops = np.r_[x0,xs,x1]
    if np.any(np.diff(stops)<=0):
        raise ValueError('Static stations must be strictly ordered inside the span')
    cumulative = np.zeros((len(stops),2))
    # Integrate the force and its normalized first moment together. Compare
    # two independent Gauss orders on every interval; fail rather than assume
    # adequacy for an unsupported or insufficiently resolved load law.
    rules = [np.polynomial.legendre.leggauss(n) for n in (8,12)]
    for i,(a,b) in enumerate(zip(stops[:-1],stops[1:]),1):
        def integral(rule):
            g,w = rule
            x = (a+b)/2 + (b-a)/2*g
            f = np.array([q(float(s)) for s in x])
            return (b-a)/2 * np.array([w @ f, w @ ((x-x0)/L*f)])
        coarse, fine = map(integral,rules)
        if not np.isfinite(fine).all():
            raise ValueError(f'Non-finite static load on [{a},{b}]')
        require_close(coarse,fine,f'Static load quadrature [{a:g},{b:g}]',rtol=1e-9,atol=1e-8)
        cumulative[i] = cumulative[i-1]+fine
    F = cumulative[:,0]
    H = cumulative[:,1]*L
    R1 = -H[-1]/L
    R0 = -F[-1]-R1
    T = -(R0+F)
    M = (stops-x0)*T+H
    # Independently verify the end condition of the analytical equilibrium construction.
    require_close(M[[0,-1]],0.,'Static end moments',rtol=0,atol=1e-8*max(1.,abs(H[-1])))
    return np.column_stack((np.zeros(len(xs)),T[1:-1],M[1:-1])), dict(
        total_Fz_N=float(F[-1]), total_My_global_Nmm=float(-x0*F[-1]-H[-1]),
        R_start_z_N=float(R0),R_end_z_N=float(R1),
        q_sampled_min_N_per_mm=float(min(q(float(x)) for x in stops)),
        q_sampled_max_N_per_mm=float(max(q(float(x)) for x in stops)),
    )


def audit_load_and_support(meta, statics, x0,x1):
    require_close(meta['force'],[0.,0.,statics['total_Fz_N']],
                  'FEM applied force versus static reference',rtol=1e-7,atol=1e-6)
    require_close(meta['moment'][1],statics['total_My_global_Nmm'],
                  'FEM applied global My versus static reference',rtol=1e-7,atol=1e-5)
    tol = 1e-9*max(1.,abs(x0),abs(x1),x1-x0)
    is0 = np.isclose(meta['support_x'],x0,atol=tol,rtol=0)
    is1 = np.isclose(meta['support_x'],x1,atol=tol,rtol=0)
    # The numerical rigid-translation gauge may be inside the span; only
    # transverse supports must be on the two end planes.
    end_nodes=np.isclose(meta['nodes_x'],x0,atol=tol,rtol=0)|np.isclose(meta['nodes_x'],x1,atol=tol,rtol=0)
    if not (is0.any() and is1.any() and np.array_equal(meta['fixity'][:,1],end_nodes)
            and np.array_equal(meta['fixity'][:,2],end_nodes)):
        raise ValueError('FEM transverse supports do not match both complete end planes')
    R = meta['reactions']
    require_close(R[~meta['support_fixity']],0.,'Reaction on unconstrained DOFs',rtol=0,atol=1e-8)
    rz = [float(R[is0,2].sum()),float(R[is1,2].sum())]
    statics['FEM_R_start_z_N'],statics['FEM_R_end_z_N'] = rz
    statics['FEM_Rz_minus_static_N'] = [rz[0]-statics['R_start_z_N'],rz[1]-statics['R_end_z_N']]
    statics['FEM_axial_reaction_N'] = float(R[:,0].sum())
    # A reaction mismatch is a diagnostic to report, not a reason to hide results.


def metric(a,b):
    d = a-b
    denom = np.linalg.norm(b)
    return dict(rms=float(np.sqrt(np.mean(d*d))),max_abs=float(np.max(np.abs(d))),
                relative_L2_percent=float(100*np.linalg.norm(d)/denom) if denom>0 else None)


def write_outputs(out, xs, planes, cuf, fem, exact, statics, args, x0,x1):
    out.mkdir(parents=True,exist_ok=True)
    # Persist precisely the samples used for every comparison and figure.
    header=['x_mm','x_over_L','H8_layer','r_gauss','area_mm2']
    cols=[xs,(xs-x0)/(x1-x0),[p['layer'] for p in planes], [p['r'] for p in planes], [p['area'] for p in planes]]
    for i,name in enumerate(NAMES):
        for label,values in [('CUF',cuf[:,i]),('FEM3D',fem[:,i]),('static',exact[:,i]),
                             ('CUF_minus_FEM3D',cuf[:,i]-fem[:,i]),('CUF_minus_static',cuf[:,i]-exact[:,i]),
                             ('FEM3D_minus_static',fem[:,i]-exact[:,i])]:
            header.append(f'{name}_{label}'); cols.append(values)
    with (out/'section_resultants.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.writer(f);writer.writerow(header);writer.writerows(zip(*cols))
    np.savez_compressed(out/'section_resultants.npz',x=xs,cuf=cuf,fem3d=fem,static=exact,
                       components=np.array(NAMES),units=np.array(UNITS),area=np.array(cols[4]))
    metrics={}
    for i,k in enumerate(NAMES):
        metrics[k]={}
        for tag,a,b in [('CUF_vs_FEM3D',cuf[:,i],fem[:,i]),('CUF_vs_static',cuf[:,i],exact[:,i]),
                        ('FEM3D_vs_static',fem[:,i],exact[:,i])]:
            m=metric(a,b)
            if k=='N': m['relative_L2_percent']=None # near-zero axial force is not a robust denominator
            metrics[k][tag]=m
    result=dict(case=str(args.case.resolve()),cuf=str(args.cuf.resolve()),fem3d=str(args.fem3d.resolve()),
                stations=len(xs),H8_elements=sum(len(p['ids']) for p in planes)//2,
                section_gauss_order=args.section_gauss,interval_mm=[x0,x1],
                station_sampling='all native longitudinal H8 Gauss planes, no exclusions',
                metrics_sampling='unweighted across the reported native Gauss planes',
                moment_axis='fixed global y axis at z=0',static=statics,metrics=metrics,
                cuf_stress='C at CSF point times compiled displacement strain; not an equilibrated stress reconstruction',
                fem_stress='native stdBrick; four transverse Gauss points per element on each plane',
                limitation='CUF checkpoint has no authoritative material or load metadata; matching input and checkpoint are required. CUF stress is recovered from the displacement gradient, not necessarily the MITC-corrected strain used in assembly.')
    (out/'summary.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    lines=['# Section resultant comparison','',f'Case: `{args.case.resolve()}`',
           f'CUF: `{args.cuf.resolve()}`',f'FEM3D: `{args.fem3d.resolve()}`','',
           f'{len(xs)} native longitudinal Gauss planes, {result["H8_elements"]} H8 elements; no excluded sections.',
           f'CUF sectional Gauss order: {args.section_gauss}. Moment about the fixed global y axis (z=0).',
           'Native FEM stresses are integrated independently on each plane. CUF uses C times recovered kinematic strain; this does not reconstruct MITC-corrected or equilibrium-recovered stresses.',
           'The static reference integrates the shared adapter traction and its surface measure, without using FEM reactions.',
           'Relative L2 values are unweighted across stations; no relative axial error is reported because N is theoretically zero.','',
           '| Resultant | Comparison | RMS | Max abs | Relative L2 (%) | Units |','|---|---|---:|---:|---:|---|']
    for k,unit in zip(NAMES,UNITS):
        for tag,m in metrics[k].items():
            rel='n/a' if m['relative_L2_percent'] is None else f'{m["relative_L2_percent"]:.8g}'
            lines.append(f'| {k} | {tag} | {m["rms"]:.8g} | {m["max_abs"]:.8g} | {rel} | {unit} |')
    lines.extend(['','## Static load and FEM reaction audit','']+[f'- {k}: {v}' for k,v in statics.items()]+['',result['limitation'],''])
    (out/'summary.md').write_text('\n'.join(lines),encoding='utf-8')
    if not args.no_plots:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        def curves(ax,i):
            k=NAMES[i]
            ax.plot(xs,exact[:,i],color='black',linestyle='--',linewidth=1.5,label='Static equilibrium')
            ax.plot(xs,cuf[:,i],linewidth=1.4,label='CSF-CUF')
            ax.plot(xs,fem[:,i],marker='.',markersize=3,linewidth=.9,label='OpenSees H8 (native Gauss)')
            ax.set_ylabel(f'{k} [{UNITS[i]}]');ax.grid(alpha=.22);ax.legend(fontsize=8)
        def residuals(ax,i):
            ax.axhline(0,color='black',linewidth=.7)
            ax.plot(xs,cuf[:,i]-exact[:,i],label='CUF - static')
            ax.plot(xs,fem[:,i]-exact[:,i],label='FEM3D - static')
            ax.set_ylabel(f'Residual [{UNITS[i]}]');ax.set_xlabel('x [mm]');ax.grid(alpha=.22);ax.legend(fontsize=8)
        for i,k in enumerate(NAMES):
            fig,axs=plt.subplots(2,1,sharex=True,figsize=(8,6),layout='constrained')
            curves(axs[0],i);residuals(axs[1],i)
            fig.savefig(out/f'comparison_{k}.png',dpi=args.dpi);plt.close(fig)
        fig,axs=plt.subplots(3,1,sharex=True,figsize=(8,9),layout='constrained')
        for i,ax in enumerate(axs): curves(ax,i)
        axs[-1].set_xlabel('x [mm]')
        fig.savefig(out/'comparison_N_Tz_My_overview.png',dpi=args.dpi);plt.close(fig)
    print('\nResultant comparison (all native x-planes)')
    for k in NAMES:
        for tag,m in metrics[k].items():
            rel='n/a' if m['relative_L2_percent'] is None else f'{m["relative_L2_percent"]:.6g}%'
            print(f'{k:3s} {tag:18s} RMS={m["rms"]:.8g} max={m["max_abs"]:.8g} L2={rel}')
    print(f'[output] {out.resolve()}')


def run(args):
    _,definition,bridge,load,constraint=load_physical_problem(args.case)
    x0,x1=bridge.longitudinal_domain()
    field=CompiledDisplacementField.load(args.cuf)
    require_close([field.x_start,field.x_end],[x0,x1],'CUF longitudinal domain',rtol=0,atol=1e-9)
    fem,meta=read_fem(args.fem3d)
    require_close([meta['x0'],meta['x1']],[x0,x1],'FEM longitudinal domain',rtol=0,atol=1e-9)
    names=[str(e['s0_name']) for e in bridge.section_provider.inspect_section_entities(x0)]
    if names!=meta['names']:
        raise ValueError('FEM CSF domain names/order do not match the supplied model')
    planes=integrate_h8_planes(fem,x0,x1)
    xs=np.array([p['x'] for p in planes])
    print(f'[FEM3D] {len(planes)} native longitudinal Gauss planes; {len(fem.ids)} elements',flush=True)
    q=make_line_load(bridge,load,constraint)
    exact,statics=static_reference(q,xs,x0,x1)
    audit_load_and_support(meta,statics,x0,x1)
    print(f'[static] Fz={statics["total_Fz_N"]:.9g} N; R0={statics["R_start_z_N"]:.9g} N; R1={statics["R_end_z_N"]:.9g} N',flush=True)
    audit_fem_materials(bridge,meta)
    cuf=section_values(bridge,field,planes,meta['region'],order=args.section_gauss)
    write_outputs(args.output_dir,xs,planes,cuf,np.array([p['result'] for p in planes]),exact,statics,args,x0,x1)


def main():
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--case',required=True,type=Path)
    parser.add_argument('--cuf',required=True,type=Path)
    parser.add_argument('--fem3d',required=True,type=Path)
    parser.add_argument('--output-dir',required=True,type=Path)
    parser.add_argument('--section-gauss',type=int,default=4,help='Independent CUF transverse quadrature order (default 4; suitable for these rectangular L9 domains). Check with a higher order if needed.')
    parser.add_argument('--no-plots',action='store_true')
    parser.add_argument('--dpi',type=int,default=180)
    args=parser.parse_args()
    if args.section_gauss<2 or args.dpi<1:
        parser.error('section-gauss must be >=2; dpi must be positive')
    run(args)


def gauss_layer_stations(boundaries):
    """Two-point longitudinal quadrature of each interval, in physical x."""
    b = np.asarray(boundaries,dtype=float)
    if b.ndim!=1 or len(b)<2 or not np.isfinite(b).all() or np.any(np.diff(b)<=0):
        raise ValueError('Expected finite, strictly increasing layer boundaries')
    r = np.array([-1.,1.])/np.sqrt(3.)
    return ((b[:-1,None]+b[1:,None])/2 + np.diff(b)[:,None]*r/2).ravel()


def average_layers(xs, values):
    """Average *integrated resultants*, not stresses, on two Gauss planes.

    Valid for affine longitudinal x mapping, with equal Gauss weights.
    The same operation must be applied to the static reference.
    """
    xs=np.asarray(xs,dtype=float)
    values=np.asarray(values,dtype=float)
    if xs.ndim!=1 or len(xs)%2 or len(xs)==0 or values.shape[0]!=len(xs):
        raise ValueError('Expected two Gauss samples per layer')
    if np.any(np.diff(xs)<=0) or not np.isfinite(values).all():
        raise ValueError('Invalid or unordered layer samples')
    return values.reshape((len(xs)//2,2)+values.shape[1:]).mean(axis=1)


def write_single_outputs(out, xs, actual, exact, areas, *, model, sampling,
                         x0,x1,case,checkpoint,statics,metadata,layer=None,
                         no_plots=False,dpi=180):
    """Shared, single-model report and plots. No other solution is loaded."""
    import hashlib
    out=Path(out)
    out.mkdir(parents=True,exist_ok=True)
    xs=np.asarray(xs,dtype=float)
    actual=np.asarray(actual,dtype=float);exact=np.asarray(exact,dtype=float)
    areas=np.asarray(areas,dtype=float)
    if actual.shape!=exact.shape or actual.shape!=(len(xs),3) or areas.shape!=(len(xs),):
        raise ValueError('Invalid single-model output shapes')
    if not all(np.isfinite(v).all() for v in (xs,actual,exact,areas)):
        raise ValueError('Non-finite resultant output')
    header=['x_mm','x_over_L','layer','area_mm2']
    cols=[xs,(xs-x0)/(x1-x0),np.arange(1,len(xs)+1) if layer is None else layer,areas]
    for i,k in enumerate(NAMES):
        header.extend([f'{k}_{model}',f'{k}_static',f'{k}_{model}_minus_static'])
        cols.extend([actual[:,i],exact[:,i],actual[:,i]-exact[:,i]])
    with (out/'section_resultants.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(header);w.writerows(zip(*cols))
    np.savez_compressed(out/'section_resultants.npz',x=xs,actual=actual,static=exact,
                       area=areas,layer=np.asarray(cols[2]),model=model,sampling=sampling,
                       components=np.array(NAMES),units=np.array(UNITS))
    metrics={k:metric(actual[:,i],exact[:,i]) for i,k in enumerate(NAMES)}
    metrics['N']['relative_L2_percent']=None
    h=hashlib.sha256()
    with Path(checkpoint).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    summary=dict(model=model,sampling=sampling,stations=len(xs),case=str(Path(case).resolve()),
                 checkpoint=str(Path(checkpoint).resolve()),checkpoint_sha256=h.hexdigest(),
                 interval_mm=[x0,x1],moment_axis='fixed global y axis at z=0',
                 metrics_sampling='unweighted across reported stations',
                 static=statics,metrics=metrics,**metadata)
    (out/'summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    lines=[f'# {model} section resultants vs static equilibrium','',
           f'- Sampling: `{sampling}`; {len(xs)} reported stations.',
           f'- Case: `{summary["case"]}`',f'- Checkpoint: `{summary["checkpoint"]}`',
           f'- SHA-256: `{summary["checkpoint_sha256"]}`',
           '- Moment about fixed global y axis (z=0); positive-x cut face.',
           '- Axial force uses absolute errors; no relative error for zero theoretical N.',
           '- Static reference: prescribed physical load and end supports via the shared adapter.',
           '- Layer averages (when selected) use equal-weight quadrature of the two independently integrated sectional resultants; reference averaged identically. Not a pointwise midpoint stress or smoothing.','',
           '| Resultant | RMS error | Max abs error | Relative L2 (%) | Units |',
           '|---|---:|---:|---:|---|']
    for k,unit in zip(NAMES,UNITS):
        m=metrics[k];rel='n/a' if m['relative_L2_percent'] is None else f'{m["relative_L2_percent"]:.8g}'
        lines.append(f'| {k} | {m["rms"]:.8g} | {m["max_abs"]:.8g} | {rel} | {unit} |')
    lines+=['','## Method and limitations','']+[f'- {k}: {v}' for k,v in metadata.items()]
    lines+=['','## Static audit','']+[f'- {k}: {v}' for k,v in statics.items()]
    (out/'summary.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    if not no_plots:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        # Use fixed physically meaningful force/moment scales. A numerically
        # negligible N is not inflated to fill the plot: scale relative to max shear.
        force_scale=max(1.,float(np.max(np.abs(exact[:,1]))))
        scales=(1e-3,1e-3,1e-6)
        labels=('N [kN]','Tz [kN]','My [kN m]')
        def curves(ax,i):
            k=NAMES[i];scale=scales[i]
            ax.plot((xs-x0)/(x1-x0),exact[:,i]*scale,'k--',lw=1.5,label='Static equilibrium')
            # Native planes shown as markers only to avoid suggesting a continuous stress field.
            style='o' if sampling=='all-gauss' else 'o-'
            ax.plot((xs-x0)/(x1-x0),actual[:,i]*scale,style,ms=3,mfc='none',lw=1.2,label=f'{model}: {sampling}')
            if i==0:
                limit=max(1e-3*force_scale,float(np.max(np.abs(actual[:,i])))*1.1)*scale
                ax.set_ylim(-limit,limit)
            ax.set_ylabel(labels[i]);ax.grid(alpha=.22);ax.legend(fontsize=8,loc='best')
        def residuals(ax,i):
            d=(actual[:,i]-exact[:,i])*scales[i]
            ax.axhline(0,color='.45',lw=.8,ls='--')
            ax.plot((xs-x0)/(x1-x0),d,'o' if sampling=='all-gauss' else 'o-',ms=2.8,lw=.9)
            if i==0:
                limit=max(1e-3*force_scale*scales[0],float(np.max(np.abs(d)))*1.1)
                ax.set_ylim(-limit,limit)
            ax.set_ylabel('Residual\n'+labels[i]);ax.grid(alpha=.22)
        for i,k in enumerate(NAMES):
            fig,axs=plt.subplots(2,1,sharex=True,figsize=(8,5.5),layout='constrained',gridspec_kw={'height_ratios':[2.6,1]})
            curves(axs[0],i);residuals(axs[1],i);axs[1].set_xlabel('x/L')
            fig.savefig(out/f'comparison_{k}.png',dpi=dpi);plt.close(fig)
        fig,axs=plt.subplots(3,1,sharex=True,figsize=(8,8),layout='constrained')
        for i,ax in enumerate(axs):curves(ax,i)
        axs[-1].set_xlabel('x/L')
        fig.savefig(out/'comparison_N_Tz_My_overview.png',dpi=dpi);plt.close(fig)
    print(f'[{model}] {sampling}: {len(xs)} stations; output={out.resolve()}',flush=True)
    for k,m in metrics.items():
        rel='n/a' if m['relative_L2_percent'] is None else f'{m["relative_L2_percent"]:.8g}%'
        print(f'  {k:3s} RMS={m["rms"]:.8g} max={m["max_abs"]:.8g} L2={rel}',flush=True)
    return summary


if __name__=='__main__':
    main()
