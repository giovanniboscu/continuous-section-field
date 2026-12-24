"""Independent closed-form checks for the supplied I-section only (not used by the bridge)."""
import argparse
import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def reference(x):
    """Area, EA, EI_u and EI_v from the benchmark's rectangular geometry."""
    h = 100 - 80*x/1000
    E_f, E_w = 71700., 71700. - 20000*x/1000
    A_f, A_w = 66*25, 25*h
    d = h/2 + 25/2
    return {
        'A': 2*A_f + A_w,
        'EA': 2*E_f*A_f + E_w*A_w,
        'EI_u': 2*E_f*(66*25**3/12 + A_f*d*d) + E_w*25*h**3/12,
        'EI_v': 2*E_f*25*66**3/12 + E_w*h*25**3/12,
    }


def mesh_integrals(nodes, elements):
    """Integrals over exported axis-aligned rectangular Q4s."""
    points = {i: (u,v) for i,u,v in nodes}
    result = dict.fromkeys(('A', 'EA', 'EI_u', 'EI_v'), 0.0)
    for _, n1,n2,n3,n4, _,E,_,_ in elements:
        corners = [points[i] for i in (n1,n2,n3,n4)]
        u0,u1 = min(p[0] for p in corners),max(p[0] for p in corners)
        v0,v1 = min(p[1] for p in corners),max(p[1] for p in corners)
        a,b = u1-u0,v1-v0
        A = a*b
        result['A'] += A
        result['EA'] += E*A
        result['EI_u'] += E*A*(b*b/12 + ((v0+v1)/2)**2)
        result['EI_v'] += E*A*(a*a/12 + ((u0+u1)/2)**2)
    return result


def read_mesh(directory):
    with (directory/'nodes.csv').open(newline='') as f:
        nodes = [(int(r['id']), float(r['u']), float(r['v'])) for r in csv.DictReader(f)]
    with (directory/'elements.csv').open(newline='') as f:
        elements = [(int(r['id']), *(int(r[f'n{i}']) for i in range(1,5)), r['domain'],
                     float(r['E']), float(r['G']), float(r['nu'])) for r in csv.DictReader(f)]
    return nodes, elements


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, default=ROOT/'output')
    p.add_argument('--stations', type=float, nargs='+', default=[0,500,1000])
    a = p.parse_args()
    for x in a.stations:
        d = a.output/format(x, '.12g')
        ref = reference(x)
        actual = mesh_integrals(*read_mesh(d))
        for key in ref:
            if not math.isclose(actual[key], ref[key], rel_tol=1e-8):
                raise ValueError(f'{x:g} mm: exported {key} {actual[key]} != reference {ref[key]}')
        print(f'{x:g} mm: mesh A, EA, EI_u, EI_v agree with analytical reference.')
        props = d/'properties.csv'
        if props.is_file():
            with props.open(newline='') as f:
                row = next(csv.DictReader(f))
            for key in ('EA','EI_u','EI_v'):
                value = float(row[key])
                error = (value/ref[key]-1)*100
                print(f'  {key:5}: GXBeamCS={value:.9e}  reference={ref[key]:.9e}  error={error:+.6f}%')
                if key == 'EA' and (not math.isfinite(error) or abs(error) > 1e-4):
                    raise ValueError(f'{x:g} mm: axial stiffness check failed')
            scale = 150.0
            centers = [float(row[key]) for key in ('sc_u','sc_v','tc_u','tc_v')]
            if any(not math.isfinite(v) or abs(v) > 1e-6*scale for v in centers):
                raise ValueError(f'{x:g} mm: unexpected nonzero sectional center')
        else:
            print('  No GXBeamCS properties yet; numerical validation pending.')


if __name__ == '__main__':
    main()
