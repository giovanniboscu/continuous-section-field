#!/usr/bin/env python3
"""Check one-sided CUF displacement and traction traces on shared CSF edges.

Requires domain-wise NPZ v4/v5, NumPy, Matplotlib and the installed CSF-CUF.
Outputs SI-unit samples, weighted RMS/max summaries and interface plots.
"""
import argparse
import csv
from itertools import combinations
from pathlib import Path
import numpy as np


def shared_edges(a, b, tol):
    """Find collinear overlapping edge segments, including partial edges."""
    for p, q in zip(a, np.roll(a, -1, axis=0)):
        d = q-p
        length = np.linalg.norm(d)
        if length <= tol:
            continue
        t = d/length
        n = np.array([-t[1], t[0]])
        for r, s in zip(b, np.roll(b, -1, axis=0)):
            if max(abs((r-p)@n), abs((s-p)@n)) > tol:
                continue
            lo, hi = sorted(((r-p)@t, (s-p)@t))
            lo, hi = max(0., lo), min(length, hi)
            if hi-lo > tol:
                yield p+lo*t, p+hi*t, n


def state(field, provider, domain, index, x, yz):
    """Select the displacement trace explicitly, never the default edge side."""
    evaluator = (field._moving_field_values_and_derivatives
                 if field._solved_nodal_domain_natural_coefficients is not None
                 else field._solved_field_values_and_derivatives)
    u, dx, dy, dz = evaluator(x, *yz, domain_index=index)
    grad = np.column_stack((dx, dy, dz))
    e = np.array([grad[0,0], grad[1,1], grad[2,2], grad[1,2]+grad[2,1],
                  grad[0,2]+grad[2,0], grad[0,1]+grad[1,0]])
    s = provider.matrix(x=x, domain_id=domain, y=yz[0], z=yz[1]) @ e
    xx, yy, zz, yz_s, xz, xy = s
    return u, grad, np.array([[xx,xy,xz],[xy,yy,yz_s],[xz,yz_s,zz]])


def write_csv(path, rows):
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--csf-yaml', required=True, type=Path)
    p.add_argument('--checkpoint', required=True, nargs='+', type=Path)
    p.add_argument('--stations', type=int, default=3, help='Gauss stations per longitudinal element')
    p.add_argument('--edge-points', type=int, default=8, help='Gauss points per shared edge')
    p.add_argument('--output-dir', type=Path, default=Path('interface_checks'))
    p.add_argument('--tol', type=float, default=1e-10, help='Geometric matching tolerance in metres')
    args = p.parse_args()
    if min(args.stations,args.edge_points)<1 or args.tol<=0:
        p.error('Positive quadrature counts and tolerance required')
    from csf.cuf.csf_bridge import CSFCUFModelBridge
    from csf.cuf.solver.compiled_field import CompiledDisplacementField
    from csf.cuf.tools.plot_strain_stress_boundary_v10 import validate_checkpoint_domain_lookups
    bridge = CSFCUFModelBridge.from_yaml(args.csf_yaml)
    provider = bridge.constitutive_provider
    fields = [CompiledDisplacementField.load(path) for path in args.checkpoint]
    for f in fields:
        if f._solved_nodal_domain_natural_coefficients is None and f._solved_nodal_domain_power_coefficients is None:
            raise ValueError('Domain-wise checkpoint v4/v5 required')
    edges = np.unique(np.r_[fields[0]._element_x_starts, fields[0]._element_x_ends])
    for f in fields:
        if not np.array_equal(edges,np.unique(np.r_[f._element_x_starts,f._element_x_ends])):
            raise ValueError('Checkpoints must share the longitudinal mesh')
    gx, wx = np.polynomial.legendre.leggauss(args.stations)
    gs, ws = np.polynomial.legendre.leggauss(args.edge_points)
    stations = [(i, float((a+b)/2+(b-a)*g/2), float(w*(b-a)/2))
                for i,(a,b) in enumerate(zip(edges,edges[1:])) for g,w in zip(gx,wx)]
    lookups = [validate_checkpoint_domain_lookups(f,bridge.field,[x for _,x,_ in stations]) for f in fields]
    rows=[]
    for element,x,weight_x in stations:
        section=bridge.field.section(x)
        domains=[d for d in bridge.section_provider.domains(x) if section.polygons[int(d.domain_id)-1].weightabs>0]
        if any(len(d.excluded_vertices) for d in domains):
            raise NotImplementedError('Nested/excluded domains require explicit interface topology')
        for a,b in combinations(domains,2):
            ia,ib=int(a.domain_id),int(b.domain_id)
            va,vb=np.asarray(a.vertices),np.asarray(b.vertices)
            for start,end,n in shared_edges(va,vb,args.tol):
                # For moving sections, include the axial component of the surface normal.
                # Estimate edge velocity from corresponding checkpoint vertices.
                for g,w in zip(gs,ws):
                    yz=(start+end)/2+g*(end-start)/2
                    normal=np.r_[0.,n]; jac=1.
                    f0=fields[0]
                    if f0._solved_nodal_domain_natural_coefficients is not None:
                        di=lookups[0][x][ia]
                        verts=f0.domain_vertices_at(x)[di]
                        _,weights,_=f0._moving_natural_coordinates(*yz,verts)
                        velocity=weights @ ((f0._moving_domain_vertex_endpoints[1,di]-f0._moving_domain_vertex_endpoints[0,di])/np.diff(f0._moving_domain_x_bounds)[0])
                        normal[0]=-n@velocity
                        jac=np.linalg.norm(normal); normal/=jac
                    weight=weight_x*w*np.linalg.norm(end-start)/2*jac
                    reference=None
                    for path,f,lookup in zip(args.checkpoint,fields,lookups):
                        u1,g1,s1=state(f,provider,ia,lookup[x][ia],x,yz)
                        u2,g2,s2=state(f,provider,ib,lookup[x][ib],x,yz)
                        du=u2-u1; t1=s1@normal; t2=s2@normal; dt=t2-t1
                        values=np.r_[u1,u2,t1,t2,s1.ravel(),s2.ravel()]
                        if reference is None: reference=values.copy()
                        row=dict(checkpoint=path.name,element=element+1,domain_a=ia,domain_b=ib,
                                 name_a=section.polygons[ia-1].name,name_b=section.polygons[ib-1].name,
                                 x=x,y=yz[0],z=yz[1],weight=weight,nx=normal[0],ny=normal[1],nz=normal[2],
                                 jump_u=np.linalg.norm(du),jump_t=np.linalg.norm(dt),
                                 jump_gradient=np.linalg.norm(g2-g1),
                                 delta_u_ref=np.linalg.norm(values[:6]-reference[:6]),
                                 delta_t_ref=np.linalg.norm(values[6:12]-reference[6:12]),
                                 delta_sigma_ref=np.linalg.norm(values[12:]-reference[12:]))
                        for k,c in enumerate('xyz'):
                            row['jump_u'+c]=du[k]; row['jump_t'+c]=dt[k]
                        for i,j,c in [(0,0,'xx'),(1,1,'yy'),(2,2,'zz'),(0,1,'xy'),(0,2,'xz'),(1,2,'yz')]:
                            row['sigma_a_'+c]=s1[i,j]; row['sigma_b_'+c]=s2[i,j]
                        rows.append(row)
    if not rows: raise RuntimeError('No shared material edges detected')
    args.output_dir.mkdir(parents=True,exist_ok=True)
    write_csv(args.output_dir/'interface_samples.csv',rows)
    groups={}
    for r in rows: groups.setdefault((r['checkpoint'],r['domain_a'],r['domain_b']),[]).append(r)
    summary=[]
    metrics=['jump_u','jump_t','jump_gradient','delta_u_ref','delta_t_ref','delta_sigma_ref']
    for (cp,a,b),rs in groups.items():
        out=dict(checkpoint=cp,domain_a=a,domain_b=b,name_a=rs[0]['name_a'],name_b=rs[0]['name_b'],samples=len(rs))
        w=np.array([r['weight'] for r in rs])
        for m in metrics:
            v=np.array([r[m] for r in rs]); k=int(np.argmax(v))
            out[m+'_rms']=np.sqrt(np.average(v*v,weights=w)); out[m+'_max']=v[k]
            for c in 'xyz': out[m+'_max_'+c]=rs[k][c]
        summary.append(out)
    write_csv(args.output_dir/'interface_summary.csv',summary)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    for a,b in sorted({(r['domain_a'],r['domain_b']) for r in rows}):
        fig,axes=plt.subplots(2,1,figsize=(10,7),sharex=True)
        for path in args.checkpoint:
            rs=groups.get((path.name,a,b),[])
            if not rs: continue
            xs=sorted({r['x'] for r in rs})
            for ax,m,unit in zip(axes,['jump_u','jump_t'],['m','Pa']):
                ax.plot(xs,[max(r[m] for r in rs if r['x']==x) for x in xs],label=path.stem)
                ax.set_ylabel(f'Max {m} [{unit}]'); ax.grid(True); ax.legend(fontsize=7)
        axes[-1].set_xlabel('x [m]'); fig.suptitle(f'Interface {a} / {b}'); fig.tight_layout()
        fig.savefig(args.output_dir/f'interface_{a}_{b}.png',dpi=150); plt.close(fig)
    print(f'{len(rows)} samples; {len(summary)} interface/checkpoint groups -> {args.output_dir}')


if __name__=='__main__':
    main()
