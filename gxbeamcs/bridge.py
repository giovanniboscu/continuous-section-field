"""CSF-only section export; conforming Q4 mesh for the supplied rectangular domains."""
import csv
import math
from pathlib import Path


def load_field(path):
    from csf.io.csf_reader import CSFReader
    from csf.io.csf_issues import CSFIssues
    result = CSFReader().read_file(str(path))
    if not result.ok or result.field is None:
        raise RuntimeError(CSFIssues.format_report(result.issues))
    return result.field


def mesh_section(section, n):
    if n < 1:
        raise ValueError('n must be positive')
    nodes, elements, lookup = [], [], {}
    def node(x, y):
        key = (round(x, 9), round(y, 9))
        if key not in lookup:
            lookup[key] = len(nodes) + 1
            nodes.append((lookup[key], x, y))
        return lookup[key]
    for p in section.polygons:
        v = [(float(q.x), float(q.y)) if hasattr(q, 'x') else tuple(map(float,q)) for q in p.vertices]
        if len(v) != 4:
            raise ValueError('Only rectangular domains supported')
        a,b = min(x for x,y in v),max(x for x,y in v)
        c,d = min(y for x,y in v),max(y for x,y in v)
        if set(v) != {(a,c),(b,c),(b,d),(a,d)} or a==b or c==d:
            raise ValueError('Expected axis-aligned nondegenerate rectangle')
        E,G = float(p.weightabs),float(p.shear_weightabs)
        if not (math.isfinite(E) and math.isfinite(G) and E>0 and G>0):
            raise ValueError('Invalid material carriers')
        nu = E/(2*G)-1
        if not -1 < nu < .5:
            raise ValueError('Not a valid isotropic material')
        if getattr(p,'poisson',None) is not None and not math.isclose(nu,float(p.poisson),abs_tol=1e-8):
            raise ValueError('Inconsistent isotropic carriers')
        grid = [[node(a+(b-a)*i/n,c+(d-c)*j/n) for j in range(n+1)] for i in range(n+1)]
        for i in range(n):
            for j in range(n):
                elements.append((len(elements)+1,grid[i][j],grid[i+1][j],grid[i+1][j+1],grid[i][j+1],p.name,E,G,nu))
    return nodes,elements


def export_section(field, station, n, directory):
    nodes,elements=mesh_section(field.section(station),n)
    directory.mkdir(parents=True,exist_ok=True)
    for name,header,rows in [('nodes.csv',('id','u','v'),nodes),('elements.csv',('id','n1','n2','n3','n4','domain','E','G','nu'),elements)]:
        with (directory/name).open('w',newline='') as f:
            w=csv.writer(f); w.writerow(header); w.writerows(rows)
    return len(nodes),len(elements)
