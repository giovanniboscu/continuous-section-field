# Version: 2.1.0 | CSF-CUF OpenSees H8 driver | 2026-12-07
"""OpenSees-only stdBrick H8 verification model for a CSF-CUF case.

Material is homogeneous inside each OpenSees stdBrick and sampled at its
material-independent VOLUME CENTROID. Independent E/G are supported through
ElasticOrthotropic when CUF supplies the uncoupled diagonal 6x6 matrix.
The present stdBrick geometry is isoparametric and does not exactly represent
arbitrary CSF longitudinal curvature. Do not use as a general CSF FEM3D solver.

Uses only established public CSF/CUF APIs to obtain the model and problem:
    load_case -> load_problem -> load_problem_adapter / build_local_composite_problem
    CSFCUFModelBridge -> field.L / section_provider / domain_state
    field.section_area_by_weight / csf.section_field.get_edge_length
    constitutive_provider.matrix
    local physical_surface_tractions / physical_line_loads /
    physical_boundary_condition

No YAML is parsed or interpreted by this FEM driver.  No number of CSF domains,
I-section geometry, material names, surface names or load magnitude is built in.
The solver writes a complete reproducible checkpoint, including native OpenSees Gauss stresses.

Initial geometric scope is strict: conforming, convex, CCW Q4 domains with
matching full-edge interfaces and no cutouts/voids.  Unsupported topology is
rejected instead of generating disconnected or distorted elements.
"""
from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from csf.section_field import get_edge_length
from csf.cuf.case import load_case
from csf.cuf.csf_bridge import CSFCUFModelBridge
from csf.cuf.problem.problem_api import (load_problem, build_local_composite_problem,
                                         load_problem_adapter, compose_problem)


@dataclass(frozen=True)
class H8Mesh:
    nodes: np.ndarray                    # (nnode,3), x,y,z [mm]
    elements: np.ndarray                 # (nel,8), 0-based standard OpenSees ordering
    element_region: np.ndarray           # zero-based CSF domain index
    element_xmid: np.ndarray             # legacy checkpoint field ONLY; never used to sample materials
    end0_nodes: np.ndarray
    end1_nodes: np.ndarray
    loaded_faces: np.ndarray             # (nface,4) zero-based
    loaded_face_pz: np.ndarray           # signed traction amplitude (measure defined by problem)
    loaded_face_domain: np.ndarray       # one-based CSF domain ID
    shared_interface_pairs: int


def _q4_vertices(provider, x: float, domain_id: int, area: float) -> np.ndarray:
    """Get geometry only through the authoritative CSF section provider."""
    domain = provider.domain(x, domain_id)
    if domain.excluded_vertices:
        raise ValueError(
            f"CSF domain {domain_id} has holes / child polygons: "
            "the initial conforming H8 mesher does not support exclusions"
        )
    V = np.asarray(domain.vertices, dtype=float)
    if V.shape != (4, 2) or not np.all(np.isfinite(V)):
        raise ValueError(f"CSF domain {domain_id} must be a finite quadrilateral Q4")
    # Each cross product measures the turn at one corner. A strictly positive turn at
    # every corner enforces counterclockwise order and rules out flat or concave corners.
    edges = np.roll(V, -1, axis=0) - V
    next_edges = np.roll(edges, -1, axis=0)
    cross = edges[:,0] * next_edges[:,1] - edges[:,1] * next_edges[:,0]
    if not np.isfinite(area) or area <= 1e-12 or np.min(cross) <= 1e-12:
        raise ValueError(
            f"CSF domain {domain_id} must have nondegenerate convex CCW Q4 geometry at x={x:g}"
        )
    return V


def _q4_point(V: np.ndarray, u: float, v: float) -> np.ndarray:
    """Bilinear Q4 interpolation in the section only; CSF supplies all corners."""
    # Here u and v range from 0 to 1. The surface quadrature below uses [-1, 1].
    return ((1-u)*(1-v)*V[0] + u*(1-v)*V[1]
            + u*v*V[2] + (1-u)*v*V[3])


def _cross2(a, b):
    """Signed two-dimensional scalar cross product (NumPy 2 compatible)."""
    return float(a[0]*b[1] - a[1]*b[0])


def _edge_intersection_kind(A: np.ndarray, B: np.ndarray, lengths_a, lengths_b, tol: float):
    """Detect shared full edges, and reject partial/T-junction overlaps.

    Geometric topology belongs to CSF.  This check is only the FEM-specific
    *conformity* requirement of the H8 mesher: two adjacent domains must be
    represented by exactly matching interface grids.
    """
    shared = []
    for ea in range(4):
        a, b = A[ea], A[(ea+1) % 4]
        ab = b - a
        length = lengths_a[ea]
        for eb in range(4):
            c, d = B[eb], B[(eb+1) % 4]
            cd = d - c
            length2 = lengths_b[eb]
            if length < tol or length2 < tol:
                continue
            # Segment must lie on the same supporting line, and overlap.
            if abs(_cross2(ab, c-a)) > tol*length or abs(_cross2(ab, d-a)) > tol*length:
                continue
            if abs(_cross2(ab, cd)) > tol * length2:
                continue
            # Project both endpoints onto AB, where A maps to 0 and B to 1.
            # Clipping to that interval separates a shared edge from a single touching point.
            t0, t1 = float(np.dot(c-a, ab)/length**2), float(np.dot(d-a, ab)/length**2)
            overlap = min(1.0, max(t0,t1)) - max(0.0, min(t0,t1))
            if overlap*length <= tol:
                continue
            full = (np.linalg.norm(a-d) <= tol and np.linalg.norm(b-c) <= tol) or (
                np.linalg.norm(a-c) <= tol and np.linalg.norm(b-d) <= tol
            )
            if not full:
                raise ValueError(
                    "Nonconforming CSF interface: polygons share a partial edge / "
                    "T-junction. The H8 v01 mesher supports matching entire edges only."
                )
            shared.append((ea,eb))
    return shared


def _edge_nodes(grid: np.ndarray, edge: int) -> np.ndarray:
    # Follow the polygon around its perimeter, reversing the grid traversal on the last two edges.
    if edge == 0:
        return grid[0, :]
    if edge == 1:
        return grid[:, -1]
    if edge == 2:
        return grid[-1, ::-1]
    if edge == 3:
        return grid[::-1, 0]
    raise ValueError(f"invalid Q4 edge {edge}")


def _h8_jacobian_check(nodes: np.ndarray, elements: np.ndarray):
    """Check detJ of every H8 element at all 2x2x2 Gauss points."""
    # The OpenSees stdBrick local node ordering is
    # (-,-,-),(+,-,-),(+,+,-),(-,+,-),(-,-,+),(+,-,+),(+,+,+),(-,+,+).
    signs = np.array([
        [-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],
        [-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1],
    ], dtype=float)
    g = 1.0 / np.sqrt(3.0)
    # Test all eight integration points. A positive determinant at the center alone
    # can miss a local inversion in a distorted brick.
    for a in (-g,g):
        for b in (-g,g):
            for c in (-g,g):
                points = np.array([a,b,c])
                derivs = np.empty((8,3), dtype=float)
                for k in range(3):
                    rest = [j for j in range(3) if j != k]
                    derivs[:,k] = (signs[:,k]/8.0
                        * (1.0+signs[:,rest[0]]*points[rest[0]])
                        * (1.0+signs[:,rest[1]]*points[rest[1]]))
                # Contract the node index to form one 3 x 3 Jacobian per element.
                J = np.einsum('eai,aj->eij', nodes[elements], derivs)
                determinants = np.linalg.det(J)
                bad = np.flatnonzero(~np.isfinite(determinants) | (determinants <= 0))
                if len(bad):
                    eid = int(bad[0])
                    raise ValueError(
                        f"Invalid/inverted OpenSees H8 element={eid+1}, "
                        f"detJ={determinants[eid]:g} at Gauss ({a:g},{b:g},{c:g})"
                    )


def build_h8_mesh(bridge, *, nx: int, nu: int, nv: int, loaded_edges) -> H8Mesh:
    """Generate conforming multi-domain H8 directly from CSF sections.

    Domain count and cross-sectional dimensions are always queried from CSF.
    A single (nu,nv) refinement per Q4 is used, with checks that neighbors
    produce exactly the same node grids on each shared full interface.
    """
    if min(nx,nu,nv) < 1:
        raise ValueError("FEM mesh requires nx, nu, nv >= 1")
    section_provider = bridge.section_provider
    x0,x1 = bridge.longitudinal_domain()
    xs = np.linspace(x0,x1,nx+1)
    domains = tuple(range(1,section_provider.number_of_domains(x0)+1))
    if not domains:
        raise ValueError("CSF model contains no material domains")
    if section_provider.number_of_domains(x1) != len(domains):
        raise ValueError("CSF domain count changes between S0 and S1")
    def station_geometry(x):
        # CSF reports the signed, unweighted outer area in area_geom.
        # polygon_area_centroid() is weighted and is deliberately NOT used.
        report = bridge.field.section_area_by_weight(x, include_per_polygon=True)
        areas = {record['idx'] + 1: record['area_geom']
                 for record in report['per_polygon']}
        return {k: _q4_vertices(section_provider, x, k, areas[k]) for k in domains}

    def station_edge_lengths(x):
        # CSF's public edge API is one-based; mesh edge numbers are zero-based.
        polygons = bridge.field.section(x).polygons
        return {k: tuple(get_edge_length(polygons[k - 1], edge + 1)
                         for edge in range(4)) for k in domains}

    geometry0 = station_geometry(x0)
    geometry1 = station_geometry(x1)
    scale = max(1.0, max(float(np.max(np.abs(V)))
                         for V in (*geometry0.values(), *geometry1.values())))
    tol = 1e-9 * scale

    def interface_pairs(geometry, lengths):
        # These are H8 meshing compatibility checks, not a second physical
        # topology model. CSF supplies both corners and physical edge lengths.
        pairs = []
        for i, k in enumerate(domains):
            for j in domains[i + 1:]:
                for edge_k, edge_j in _edge_intersection_kind(
                    geometry[k], geometry[j], lengths[k], lengths[j], tol
                ):
                    pairs.append((k, edge_k, j, edge_j))
        return pairs

    # Use the first section as the reference for which domain edges must stay connected.
    shared = interface_pairs(geometry0, station_edge_lengths(x0))

    # Merge coincident Q4 nodes across all CSF domains at every x station.
    vertices = []
    layers = []
    for x in xs:
        if section_provider.number_of_domains(float(x)) != len(domains):
            raise ValueError("CSF domain count changes at an interior station")
        geometry = station_geometry(float(x))
        if interface_pairs(geometry, station_edge_lengths(float(x))) != shared:
            raise ValueError(f"Incompatible H8 interface layout at x={x:g}")
        # Reset the lookup at each station so equal (y, z) coordinates at different x values stay distinct.
        cmap = {}
        layer = {}
        for k in domains:
            V = geometry[k]
            grid = np.empty((nv+1,nu+1),dtype=np.int64)
            for iv in range(nv+1):
                for iu in range(nu+1):
                    yz = _q4_point(V, iu/nu, iv/nv)
                    # Rounding identifies a candidate node. The distance check below guards against
                    # merging distinct points that fall into the same bin.
                    key = tuple(int(round(float(q)/tol)) for q in yz)
                    if key not in cmap:
                        cmap[key] = len(vertices)
                        vertices.append((float(x),float(yz[0]),float(yz[1])))
                    else:
                        p = np.asarray(vertices[cmap[key]][1:])
                        if np.linalg.norm(p-yz) > 0.5*tol:
                            raise ValueError("CSF mesh node hash collision; refine the geometric tolerance")
                    grid[iv,iu] = cmap[key]
            layer[k] = grid
        # Adjacent polygons may traverse the interface in opposite directions.
        # Compare node IDs as sets to detect unmatched subdivisions in either direction.
        for k,ek,j,ej in shared:
            a = set(map(int,_edge_nodes(layer[k],ek)))
            b = set(map(int,_edge_nodes(layer[j],ej)))
            if a != b:
                raise ValueError(
                    f"Nonconforming H8 nodes on CSF interface {k}:{ek} - {j}:{ej}. "
                    "Choose compatible nu,nv or use the same count in both directions."
                )
        layers.append(layer)

    nodes = np.asarray(vertices,dtype=np.float64)
    elements, region, xmid = [], [], []
    for ix in range(nx):
        for k in domains:
            g0,g1=layers[ix][k],layers[ix+1][k]
            for iv in range(nv):
                for iu in range(nu):
                    # The three local brick axes follow x, u and v, in that order.
                    elements.append((
                        g0[iv,iu],g1[iv,iu],g1[iv,iu+1],g0[iv,iu+1],
                        g0[iv+1,iu],g1[iv+1,iu],g1[iv+1,iu+1],g0[iv+1,iu+1],
                    ))
                    region.append(k-1)
                    xmid.append(0.5*(xs[ix]+xs[ix+1]))
    elems = np.asarray(elements,dtype=np.int64)
    _h8_jacobian_check(nodes,elems)

    # Generate loaded 3D faces from *adapter-resolved* CSF polygon edges.
    # Torsional line loads use loaded_edges=() and are integrated separately.
    faces, face_p, face_domain = [], [], []
    # Repeated selected edges superimpose (also in the CUF adapter).
    edge_amplitudes = {}
    for k, edge, pz, _side in loaded_edges:
        key = (int(k), int(edge))
        edge_amplitudes[key] = edge_amplitudes.get(key, 0.0) + float(pz)
    for (k, edge), pz in edge_amplitudes.items():
        if k not in domains or not 0 <= edge <= 3:
            raise ValueError(f"Invalid loaded CSF edge {k}:{edge}")
        for ix in range(nx):
            strip0 = _edge_nodes(layers[ix][k],edge)
            strip1 = _edge_nodes(layers[ix+1][k],edge)
            for i in range(len(strip0)-1):
                faces.append((strip0[i],strip1[i],strip1[i+1],strip0[i+1]))
                face_p.append(float(pz))
                face_domain.append(int(k))

    # Reject a loaded face that appears on two H8 solids (internal interface).
    face_counts=Counter()
    for e in elems:
        for local in ((0,1,2,3),(4,5,6,7),(0,1,5,4),
                      (1,2,6,5),(2,3,7,6),(3,0,4,7)):
            # Sorting gives both owners of an internal face the same key.
            face_counts[tuple(sorted(int(e[i]) for i in local))]+=1
    for face in faces:
        appearances=face_counts[tuple(sorted(map(int,face)))]
        if appearances != 1:
            raise ValueError(
                f"Loaded face {tuple(map(int,face))} is not a unique exterior H8 face; "
                f"H8 adjacency count={appearances}"
            )

    tolx=1e-10*max(1.0, bridge.field.L)
    end0=np.flatnonzero(np.abs(nodes[:,0]-x0)<=tolx)
    end1=np.flatnonzero(np.abs(nodes[:,0]-x1)<=tolx)
    return H8Mesh(
        nodes=nodes,elements=elems,element_region=np.asarray(region,dtype=np.int64),
        element_xmid=np.asarray(xmid,dtype=float),end0_nodes=end0,end1_nodes=end1,
        loaded_faces=np.asarray(faces,dtype=np.int64).reshape(-1,4),
        loaded_face_pz=np.asarray(face_p,dtype=float),
        loaded_face_domain=np.asarray(face_domain,dtype=np.int64),
        shared_interface_pairs=len(shared),
    )


def _q4_surface_values(a: float, b: float):
    """Q4 face interpolation for consistent H8 surface nodal loads."""
    N = np.asarray(((1-a)*(1-b),(1+a)*(1-b),(1+a)*(1+b),(1-a)*(1+b)),dtype=float)*0.25
    Na = np.asarray((-(1-b),(1-b),(1+b),-(1+b)),dtype=float)*0.25
    Nb = np.asarray((-(1-a),-(1+a),(1+a),(1-a)),dtype=float)*0.25
    return N,Na,Nb


def assemble_surface_forces(mesh: H8Mesh, *, axial_gauss: int, edge_gauss: int,
                            traction_z, measure: str):
    """FE-consistent global-z nodal loads from a physical traction callback.

    The problem supplies the signed intensity at the physical coordinate.
    The FEM supplies only the discrete surface metric and interpolation.
    """
    if measure not in ('actual', 'projected_xy'):
        raise ValueError(f'Unsupported surface measure: {measure}')
    if min(axial_gauss, edge_gauss) < 1:
        raise ValueError('Surface quadrature orders must be positive')
    gx,wx = np.polynomial.legendre.leggauss(int(axial_gauss))
    gt,wt = np.polynomial.legendre.leggauss(int(edge_gauss))
    nodal = np.zeros((len(mesh.nodes),3),dtype=float)
    direct_force=np.zeros(3)
    direct_moment=np.zeros(3)
    for face,amplitude in zip(mesh.loaded_faces,mesh.loaded_face_pz):
        xyz=mesh.nodes[face]
        for a,wa in zip(gx,wx):
            for b,wb in zip(gt,wt):
                N,Na,Nb = _q4_surface_values(float(a),float(b))
                point = N @ xyz
                # The tangent cross product gives the oriented area vector. Its magnitude measures
                # the physical area, while its absolute z component measures the projection onto xy.
                cross = np.cross(Na @ xyz, Nb @ xyz)
                jac = (np.linalg.norm(cross) if measure == 'actual' else abs(cross[2]))
                pz = float(traction_z(float(amplitude), float(point[0])))
                if not np.isfinite(pz) or not np.isfinite(jac):
                    raise ValueError('Nonfinite surface traction or Jacobian')
                dforce=np.array([0.0,0.0,pz*jac*float(wa*wb)])
                # Use the same shape functions for geometry and force distribution so the
                # nodal forces preserve the moment of this quadrature contribution.
                for j,nid in enumerate(face):
                    nodal[nid]+=N[j]*dforce
                direct_force+=dforce
                direct_moment+=np.cross(point,dforce)
    # Compare the assembled loads with the integrals accumulated before distribution.
    if not np.allclose(nodal.sum(axis=0),direct_force,rtol=2e-12,atol=1e-7):
        raise RuntimeError('Surface load integration loses resultant force')
    moments=np.cross(mesh.nodes,nodal).sum(axis=0)
    if not np.allclose(moments,direct_moment,rtol=2e-12,atol=1e-4):
        raise RuntimeError('Surface load integration loses resultant moment')
    return nodal,direct_force,direct_moment




def assemble_line_forces(mesh: H8Mesh, *, lines, line_intensity, axial_gauss: int):
    """Consistent H8 nodal loads from physical *longitudinal line loads*.

    The physical adapter supplies two signed lines, their CSF endpoints and
    the N/mm intensity per global dx.  This routine knows nothing about CUF
    transverse functions, materials or section-specific corner names.

    Current H8 scope: the physical lines must coincide with conforming H8
    longitudinal edges.  Unsupported line trajectories are rejected rather
    than approximated as surface tractions or assigned to nearby nodes.
    """
    if axial_gauss < 1:
        raise ValueError('Line-load axial quadrature order must be positive')
    xs=np.unique(mesh.nodes[:,0])
    if len(xs)<2 or np.any(np.diff(xs)<=0):
        raise ValueError('Line loading requires a longitudinal H8 mesh')
    x0,x1=float(xs[0]),float(xs[-1]); length=x1-x0
    tol=1e-9*max(1.0,float(np.max(np.abs(mesh.nodes))))
    longitudinal_edges=set()
    for element in mesh.elements:
        for a,b in ((0,1),(3,2),(4,5),(7,6)):
            longitudinal_edges.add(tuple(sorted((int(element[a]),int(element[b])))))
    nodes_at_x=[np.flatnonzero(np.abs(mesh.nodes[:,0]-x)<=tol) for x in xs]
    gauss,weights=np.polynomial.legendre.leggauss(int(axial_gauss))
    nodal=np.zeros((len(mesh.nodes),3),dtype=float)
    direct_force=np.zeros(3); direct_moment=np.zeros(3)
    line_nodes=[]; line_starts=[]; line_ends=[]; line_amps=[]; line_names=[]
    for line in lines:
        if (not isinstance(line,Mapping) or line.get('direction')!='z'
                or line.get('measure')!='dx'):
            raise ValueError('Physical line descriptor requires direction=z and measure=dx')
        start=np.asarray(line['start_yz'],dtype=float)
        end=np.asarray(line['end_yz'],dtype=float)
        amplitude=float(line['amplitude'])
        if (start.shape!=(2,) or end.shape!=(2,)
                or not np.isfinite(start).all() or not np.isfinite(end).all()
                or not np.isfinite(amplitude)):
            raise ValueError('Nonfinite or invalid physical line descriptor')
        ids=[]
        # Follow the prescribed straight line through the mesh, one section at a time.
        for x,candidates in zip(xs,nodes_at_x):
            alpha=(float(x)-x0)/length
            yz=(1.0-alpha)*start+alpha*end
            distance=np.linalg.norm(mesh.nodes[candidates,1:]-yz,axis=1)
            matches=candidates[distance<=tol]
            if len(matches)!=1:
                raise ValueError(
                    'Physical line point does not coincide with exactly one H8 node: '
                    f'line={line.get("name","unnamed")}, x={x:g}, yz={yz.tolist()}, '
                    f'matches={len(matches)}')
            ids.append(int(matches[0]))
        ids=np.asarray(ids,dtype=np.int64)
        # Matching the endpoints alone could connect nodes across a cell diagonal.
        for left,right in zip(ids[:-1],ids[1:]):
            if tuple(sorted((int(left),int(right)))) not in longitudinal_edges:
                raise ValueError('Physical line trajectory is not a continuous H8 longitudinal edge')
        for i,(left,right) in enumerate(zip(ids[:-1],ids[1:])):
            # The intensity is specified per unit x. Half the axial span maps the Gauss
            # weights from [-1, 1] to this interval, even when the edge is inclined.
            xa,xb=float(xs[i]),float(xs[i+1]); dx=(xb-xa)*0.5
            for g,w in zip(gauss,weights):
                t=0.5*(1.0+float(g)); x=xa+t*(xb-xa)
                value=float(line_intensity(amplitude,x))
                if not np.isfinite(value):
                    raise ValueError('Nonfinite physical line intensity')
                df=np.array([0.0,0.0,value*dx*float(w)])
                nodal[left]+=df*(1.0-t)
                nodal[right]+=df*t
                yz=(1.0-(x-x0)/length)*start+((x-x0)/length)*end
                direct_force+=df
                direct_moment+=np.cross(np.array([x,yz[0],yz[1]]),df)
        line_nodes.append(ids); line_starts.append(start); line_ends.append(end)
        line_amps.append(amplitude); line_names.append(str(line.get('name','unnamed')))
    if not line_nodes:
        raise ValueError('Physical line load list is empty')
    if not np.allclose(nodal.sum(axis=0),direct_force,rtol=2e-12,atol=1e-7):
        raise RuntimeError('Line-load projection loses resultant force')
    moments=np.cross(mesh.nodes,nodal).sum(axis=0)
    if not np.allclose(moments,direct_moment,rtol=2e-12,atol=1e-4):
        raise RuntimeError('Line-load projection loses resultant moment')
    metadata={'node_ids':np.stack(line_nodes),
              'start_yz':np.stack(line_starts),
              'end_yz':np.stack(line_ends),
              'amplitude_N_per_mm':np.asarray(line_amps,dtype=float),
              'names':np.asarray(line_names,dtype=str)}
    return nodal,direct_force,direct_moment,metadata

def assemble_projected_vertical_face_forces(mesh: H8Mesh, *, axial_gauss: int, edge_gauss: int):
    """Backward-compatible constant traction per projected XY area."""
    return assemble_surface_forces(mesh, axial_gauss=axial_gauss, edge_gauss=edge_gauss,
                                   traction_z=lambda p,x: p, measure='projected_xy')


# The 8 local positions of the standard H8, in the same order as the mesh.
_H8_SIGNS = np.array([
    [-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
    [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1],
], dtype=float)


def _h8_shape_and_gradients(r: float, s: float, t: float):
    """Trilinear H8 shape functions and derivatives in natural coordinates."""
    q = np.array([r, s, t], dtype=float)
    factors = 1.0 + _H8_SIGNS * q
    shape = np.prod(factors, axis=1) / 8.0
    deriv = np.empty((8, 3), dtype=float)
    for i in range(3):
        j, k = (v for v in range(3) if v != i)
        deriv[:, i] = _H8_SIGNS[:, i] * factors[:, j] * factors[:, k] / 8.0
    return shape, deriv


def geometric_h8_centroid(xyz: np.ndarray) -> tuple[np.ndarray, float]:
    """Volume centroid of the DISCRETE H8, without any material weighting.

    x_c = (integral_V x dV) / (integral_V dV).
    This is NOT the arithmetic mean of eight vertices and NOT a
    reconstruction of CSF geometry from its terminal sections.

    3-point Gauss integration per direction evaluates the polynomial
    isoparametric volume integrals of a trilinear H8 accurately.
    """
    xyz = np.asarray(xyz, dtype=float)
    if xyz.shape != (8, 3) or not np.all(np.isfinite(xyz)):
        raise ValueError('H8 geometric centroid needs eight finite 3D nodes')
    gauss, weights = np.polynomial.legendre.leggauss(3)
    volume = 0.0
    first_moment = np.zeros(3, dtype=float)
    for r, wr in zip(gauss, weights):
        for q, wq in zip(gauss, weights):
            for t, wt in zip(gauss, weights):
                N, dN = _h8_shape_and_gradients(r, q, t)
                jac = xyz.T @ dN
                # The determinant converts a reference volume into physical volume. In a tapered
                # brick, larger sections contribute more to the first moment.
                dv = float(np.linalg.det(jac)) * wr * wq * wt
                if not np.isfinite(dv) or dv <= 0.0:
                    raise ValueError('Invalid H8 Jacobian during geometric centroid integration')
                volume += dv
                first_moment += (N @ xyz) * dv
    if not np.isfinite(volume) or volume <= 0.0:
        raise ValueError('Invalid H8 volume for geometric centroid')
    return first_moment / volume, volume


def _opensees_material_from_csf_state(state, C: np.ndarray, *, element_id: int):
    """Translate CSF's physical state into an equivalent OpenSees material.

    The candidate matrix below is solely a solver compatibility check. It
    never supplies or replaces any physical property returned by CSF.
    """
    E, G, nu = state.E, state.G, state.poisson
    C = np.asarray(C, dtype=float)
    if C.shape != (6, 6) or not np.isfinite(C).all():
        raise ValueError(f'Invalid CSF matrix for element {element_id}')
    if not np.isfinite([E, G]).all() or E <= 0 or G <= 0:
        raise ValueError(f'Invalid or void CSF material for element {element_id}')

    if nu is None:
        # No Poisson coefficient was supplied. The zeros are solver arguments,
        # not inferred physical Poisson ratios.
        name = 'ElasticOrthotropic'
        args = (E, E, E, 0.0, 0.0, 0.0, G, G, G)
        expected = np.diag([E, E, E, G, G, G])
    else:
        if not np.isfinite(nu) or not -1.0 < nu < 0.5:
            raise ValueError(f'Invalid CSF Poisson ratio for element {element_id}')
        name = 'ElasticIsotropic'
        args = (E, nu)
        # Evaluate the matrix that this OpenSees parameterization represents.
        solver_shear = E / (2.0 * (1.0 + nu))
        solver_lambda = E * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
        expected = np.zeros((6, 6))
        expected[:3, :3] = solver_lambda
        np.fill_diagonal(expected[:3, :3], solver_lambda + 2.0 * solver_shear)
        np.fill_diagonal(expected[3:, 3:], solver_shear)
        if not np.isclose(G, solver_shear, rtol=2e-9, atol=1e-8):
            raise ValueError(f'CSF E, G and nu are incompatible with {name} in element {element_id}')

    # Compare the full matrix so unsupported coupling terms cannot silently disappear.
    scale = max(1.0, float(np.max(np.abs(C))))
    if not np.allclose(C, expected, rtol=2e-9, atol=2e-10 * scale):
        raise NotImplementedError(
            f'CSF matrix cannot be represented by {name} in element {element_id}; '
            'no physical properties have been changed.'
        )
    return name, args


def evaluate_materials(bridge: CSFCUFModelBridge, mesh: H8Mesh):
    """Sample CSF/CUF at the material-independent geometric H8 centroids.

    Each stdBrick gets ONE material (piecewise constant approximation).
    E/G distributions between elements are owned exclusively by CSF.
    """
    ne = len(mesh.elements)
    centroid = np.empty((ne, 3), dtype=float)
    volumes = np.empty(ne, dtype=float)
    E = np.empty(ne, dtype=float)
    G = np.empty(ne, dtype=float)
    nu = np.empty(ne, dtype=float)
    definitions = []
    matrices = np.empty((ne, 6, 6), dtype=float)
    for i, (conn, k0) in enumerate(zip(mesh.elements, mesh.element_region)):
        point, volume = geometric_h8_centroid(mesh.nodes[conn])
        centroid[i] = point
        volumes[i] = volume
        x, y, z = map(float, point)
        domain_id = int(k0) + 1
        # Query the physical state and constitutive law at the same point.
        state = bridge.domain_state(x, domain_id)
        E[i], G[i] = state.E, state.G
        # Keep a missing Poisson ratio distinguishable from an explicitly supplied zero.
        nu[i] = np.nan if state.poisson is None else state.poisson
        C = bridge.constitutive_provider.matrix(x=x, domain_id=domain_id, y=y, z=z)
        definitions.append(_opensees_material_from_csf_state(state, C, element_id=i + 1))
        matrices[i] = C
    return E, G, nu, centroid, volumes, definitions, matrices


def capture_native_stdbrick_stresses(ops, element_count: int) -> np.ndarray:
    """Read native OpenSees stresses, without reconstructing a material law.

    Each stdBrick supplies 8 Gauss points and 6 stress components:
    xx, yy, zz, xy, yz, xz.  Element tags start at 1.
    """
    result = np.empty((element_count, 8, 6), dtype=np.float64)
    for element_id in range(1, element_count + 1):
        raw = np.asarray(ops.eleResponse(element_id, 'stresses'), dtype=float)
        if raw.size != 48 or not np.isfinite(raw).all():
            raise RuntimeError(
                f'OpenSees stdBrick {element_id}: expected 48 finite native '
                f'Gauss stress values, received {raw.size}'
            )
        # Keep the native order of the eight Gauss points and six components per point.
        result[element_id - 1] = raw.reshape(8, 6)
    return result


@dataclass(frozen=True)
class BoundaryPlan:
    kind: str
    fixity: np.ndarray  # actual numerical constrained DOFs (including temporary gauge anchor)
    gauge_weights: np.ndarray
    gauge_point: np.ndarray
    gauge_anchor: int


def _inverse_q4(vertices, point, tol):
    """Find natural coordinates of a physical point in a convex Q4 mesh cell."""
    # Start Newton iteration at the center of the reference square.
    a = b = 0.0
    for _ in range(24):
        N, Na, Nb = _q4_surface_values(a,b)
        err = N @ vertices - point
        if np.linalg.norm(err) <= tol:
            # A converged inverse can lie outside the cell. Accept only points in the reference square.
            if max(abs(a), abs(b)) <= 1.0 + 1e-8:
                return N
            return None
        J = np.column_stack((Na @ vertices, Nb @ vertices))
        try:
            delta = np.linalg.solve(J, err)
        except np.linalg.LinAlgError:
            return None
        a -= delta[0]; b -= delta[1]
        if not np.isfinite([a,b]).all() or max(abs(a),abs(b)) > 1e6:
            return None
    return None


def axial_gauge_weights(mesh: H8Mesh, point, *, gauss_order=8):
    """FE integral of u_x(x,y0,z0)/L at a fixed physical section point.

    Locate the point in the actual discrete transverse mesh at each axial
    quadrature station, rather than requiring it to coincide with a node.
    """
    point=np.asarray(point,dtype=float)
    if point.shape != (2,) or not np.isfinite(point).all():
        raise ValueError('Axial gauge requires two finite transverse coordinates')
    X=mesh.nodes[mesh.elements]
    left=X[:,0,0]; right=X[:,1,0]
    xs=np.unique(np.r_[left,right]); length=xs[-1]-xs[0]
    tol=1e-10*max(1.0,float(np.max(np.abs(X[:,:,1:]))),float(np.max(np.abs(point))))
    if length <= 0 or gauss_order < 1:
        raise ValueError('Invalid axial gauge integration domain or quadrature')
    q,w=np.polynomial.legendre.leggauss(gauss_order)
    weights=np.zeros(len(mesh.nodes))
    il=np.array([0,3,7,4]); ir=np.array([1,2,6,5])
    for lo,hi in zip(xs[:-1],xs[1:]):
        ids=np.flatnonzero((left==lo)&(right==hi))
        if not len(ids):
            raise ValueError('Missing H8 cells in longitudinal interval')
        for qi,wi in zip(q,w):
            t=(1.0+qi)/2.0
            # Slice the bricks at this axial quadrature point. Bounding boxes cheaply
            # exclude cells before the inverse bilinear map tests the remaining candidates.
            V=(1-t)*X[ids[:,None],il[None,:],1:]+t*X[ids[:,None],ir[None,:],1:]
            candidates=np.flatnonzero(np.all(point >= V.min(axis=1)-tol,axis=1)&
                                      np.all(point <= V.max(axis=1)+tol,axis=1))
            found=False
            for i in candidates:
                N=_inverse_q4(V[i],point,tol)
                if N is None:
                    continue
                conn=mesh.elements[ids[i]]
                # Divide by the total length to compute a mean displacement along the gauge line.
                # Split each section weight between the two stations using axial interpolation.
                factor=wi*(hi-lo)/(2*length)
                weights[conn[il]]+=factor*(1-t)*N
                weights[conn[ir]]+=factor*t*N
                found=True
                break  # field is continuous on a conforming shared edge
            if not found:
                raise ValueError(f'Axial gauge point {point.tolist()} outside discrete section at x={lo+t*(hi-lo):g}')
    # A uniform unit displacement must produce a unit mean for any mesh density.
    if not np.isclose(weights.sum(),1.0,rtol=1e-10,atol=1e-12):
        raise RuntimeError('Axial gauge weights do not preserve a rigid translation')
    return weights


def build_boundary_plan(mesh, boundary):
    fixity=np.zeros((len(mesh.nodes),3),dtype=bool)
    if boundary == {'kind':'full_section_clamp','location':'start'}:
        fixity[mesh.end0_nodes,:]=True
        return BoundaryPlan('full_section_clamp_start', fixity, np.zeros(len(mesh.nodes)),
                            np.empty(0), -1)
    if (boundary.get('kind') == 'transverse_end_supports' and
        tuple(boundary.get('locations',())) == ('start','end') and
        tuple(boundary.get('fixed_components',())) == (1,2)):
        fixity[np.r_[mesh.end0_nodes,mesh.end1_nodes],1:]=True
        point=np.asarray(boundary['axial_gauge_point'],dtype=float)
        weights=axial_gauge_weights(mesh,point)
        # Temporarily pin one axial degree of freedom. After the solve, a uniform
        # shift sets the weighted mean axial displacement to zero.
        anchor=int(np.argmax(weights))
        fixity[anchor,0]=True  # removes only the rigid axial translation
        return BoundaryPlan('transverse_end_supports_axial_gauge',fixity,weights,point,anchor)
    raise NotImplementedError(f'Unsupported FEM3D boundary prescription: {boundary!r}')


def load_physical_problem(case_yaml):
    """Resolve the same physical problem as CUF, through public loaders."""
    case=load_case(case_yaml)
    definition=load_problem(case.problem_path)
    unified=case.problem_adapter_path
    load_ref=case.problem_load_adapter_path
    constraint_ref=case.problem_constraint_adapter_path
    # A unified adapter supplies both roles. Split adapters must be provided as a pair.
    if unified is not None:
        if load_ref is not None or constraint_ref is not None:
            raise ValueError('Conflicting unified and split problem adapter references')
        problem=load_problem_adapter(unified).build_problem(
            definition.problem_type, definition.problem_options)
        load=constraint=problem
    elif load_ref is not None and constraint_ref is not None:
        load=load_problem_adapter(load_ref).build_problem(definition.problem_type, definition.problem_options)
        constraint=load_problem_adapter(constraint_ref).build_problem(definition.problem_type, definition.problem_options)
        compose_problem(load,constraint)
    elif definition.problem_type == 'composite' and load_ref is None and constraint_ref is None:
        problem=build_local_composite_problem(definition)
        load, constraint=problem.load_problem,problem.constraint_problem
    else:
        raise ValueError('No supported physical problem adapter configuration')
    bridge=CSFCUFModelBridge.from_yaml(definition.model_path)
    return case,definition,bridge,load,constraint


def resolve_physical_contract(bridge,load,constraint):
    x0,x1=bridge.longitudinal_domain()
    loads_api=getattr(load,'physical_surface_tractions',None)
    lines_api=getattr(load,'physical_line_loads',None)
    bc_api=getattr(constraint,'physical_boundary_condition',None)
    if not callable(bc_api):
        raise TypeError('Problem adapter must expose physical_boundary_condition()')
    law=getattr(load,'physical_load_definition',None)
    if callable(lines_api):
        if callable(loads_api):
            raise TypeError('Ambiguous physical adapter: surface and line loads both defined')
        if law!='torsion_halfwave_line_pair_global_z_dx':
            raise NotImplementedError(f'Unsupported physical line-load definition: {law!r}')
        intensity_api=getattr(load,'physical_line_intensity',None)
        if not callable(intensity_api):
            raise TypeError('Physical line-load adapter must expose physical_line_intensity()')
        lines=tuple(lines_api(section_provider=bridge.section_provider,x0=x0,x1=x1))
        if not lines:
            raise ValueError('No physical line loads to assemble')
        for line in lines:
            if (not isinstance(line,Mapping) or line.get('direction')!='z'
                    or line.get('measure')!='dx'):
                raise ValueError('Invalid physical line-load descriptor')
        intensity=lambda amplitude,x: intensity_api(amplitude,x,x0,x1)
        return law,'line_dx',intensity,lines,bc_api()
    if not callable(loads_api):
        raise TypeError('Surface adapter must expose physical_surface_tractions()')
    if law is None and type(load).__name__=='VerticalFaceTractions':
        law='projected_xy_vertical_global_z'  # original composite adapter contract
    # Pair each traction law with the area measure used to define its amplitude.
    if law=='actual_surface_halfwave_global_z':
        callback=getattr(load,'physical_traction_z',None)
        if not callable(callback):
            raise TypeError('Actual-surface adapter must expose physical_traction_z()')
        traction=lambda p,x: callback(p,x,x0,x1)
        measure='actual'
    elif law=='projected_xy_vertical_global_z':
        traction=lambda p,x: p
        measure='projected_xy'
    else:
        raise NotImplementedError(f'Unsupported physical surface load definition: {law!r}')
    edges=tuple(loads_api(section_provider=bridge.section_provider,x0=x0,x1=x1))
    if not edges:
        raise ValueError('No physical surface tractions to assemble')
    for k,e,p,side in edges:
        if not np.isfinite(p) or (measure=='actual' and side!='actual'):
            raise ValueError('Invalid physical surface traction descriptor')
    return law,measure,traction,edges,bc_api()


def solve_opensees(mesh: H8Mesh, material_definitions, nodal_loads: np.ndarray, boundary: BoundaryPlan):
    """Build and solve OpenSees stdBrick H8; no independent FEM solver."""
    try:
        import openseespy.opensees as ops
    except ImportError as exc:
        raise RuntimeError('OpenSeesPy is required (openseespy).') from exc
    ops.wipe()
    ops.model('basic', '-ndm', 3, '-ndf', 3)
    for idx, (x, y, z) in enumerate(mesh.nodes, start=1):
        ops.node(idx, float(x), float(y), float(z))
    tags = {}
    mat = np.empty(len(mesh.elements), dtype=np.int64)
    # Reuse material tags only when the model name and all solver parameters match.
    for i, (name, args) in enumerate(material_definitions):
        key = (name, *map(float, args))
        if key not in tags:
            tag = len(tags) + 1
            tags[key] = tag
            ops.nDMaterial(name, tag, *map(float, args))
        mat[i] = tags[key]
    # Convert zero-based mesh connectivity to the one-based node tags created above.
    for eid, (conn, tag) in enumerate(zip(mesh.elements, mat), start=1):
        ops.element('stdBrick', eid, *[int(a) + 1 for a in conn], int(tag))
    support_nodes=np.flatnonzero(boundary.fixity.any(axis=1))
    for idx in support_nodes:
        ops.fix(int(idx) + 1, *map(int,boundary.fixity[idx]))
    ops.timeSeries('Linear', 1)
    ops.pattern('Plain', 1, 1)
    for i, force in enumerate(nodal_loads, start=1):
        if np.any(force != 0):
            ops.load(i, *map(float, force))
    def configure(system):
        ops.wipeAnalysis()
        if system == 'Mumps':
            ops.system('Mumps')
        else:
            ops.system('SparseGeneral', '-piv')
        ops.numberer('RCM')
        ops.constraints('Plain')
        ops.integrator('LoadControl', 1.0)
        ops.algorithm('Linear')
        ops.analysis('Static')
    configure('Mumps')
    status = ops.analyze(1)
    # Retry with a pivoting sparse solver if the first analysis returns a failure code.
    if status != 0:
        configure('SparseGeneral')
        status = ops.analyze(1)
    if status != 0:
        raise RuntimeError(f'OpenSees static analysis failed: code {status}')
    u = np.asarray([ops.nodeDisp(i) for i in range(1, len(mesh.nodes) + 1)], dtype=float)
    ops.reactions()
    reactions = np.asarray([ops.nodeReaction(int(i) + 1) for i in support_nodes], dtype=float)
    # Free DOF residuals are audited separately; reactions are constrained components only.
    reactions=np.where(boundary.fixity[support_nodes],reactions,0.0)
    shift=0.0
    if boundary.gauge_anchor>=0:
        shift=float(boundary.gauge_weights @ u[:,0])
        u[:,0]-=shift  # pure translation, so strain and native stresses are unchanged
        # A significant axial reaction would mean the temporary pin carries physical load.
        anchor_reaction=reactions[np.where(support_nodes==boundary.gauge_anchor)[0][0],0]
        if abs(anchor_reaction)>1e-7*max(1.0,float(np.sum(np.abs(nodal_loads)))):
            raise RuntimeError(f'Nonzero artificial axial anchor reaction: {anchor_reaction:g} N')
    stresses = capture_native_stdbrick_stresses(ops, len(mesh.elements))
    return u, mat, reactions, stresses, shift


def run(case_yaml: str|Path, output: str|Path, *, nx:int, nu:int, nv:int,
        mesh_only:bool=False, axial_gauss:int=8, edge_gauss:int=2):
    """No direct YAML reads: all model/problem decoding belongs to CSF/CUF APIs."""
    case,definition,bridge,load,constraint=load_physical_problem(case_yaml)
    section_provider=bridge.section_provider
    x0,x1=bridge.longitudinal_domain()
    law,measure,traction,edges,boundary=resolve_physical_contract(bridge,load,constraint)
    # Line loads are FEM *edge* loads, not surface tractions.  The same
    # physical description is used for CUF, but assembled with H8 functions.
    mesh=build_h8_mesh(bridge,nx=nx,nu=nu,nv=nv,
                       loaded_edges=() if measure=='line_dx' else edges)
    E,G,nu_el,centroids,volumes,material_definitions,matrices=evaluate_materials(bridge,mesh)
    plan=build_boundary_plan(mesh,boundary)
    support_nodes=np.flatnonzero(plan.fixity.any(axis=1))
    # Keep the same checkpoint keys for both load types. Surface cases retain empty line arrays.
    line_info={'node_ids':np.empty((0,0),dtype=np.int64),
               'start_yz':np.empty((0,2),dtype=float),
               'end_yz':np.empty((0,2),dtype=float),
               'amplitude_N_per_mm':np.empty(0,dtype=float),
               'names':np.empty(0,dtype=str)}
    if measure=='line_dx':
        nodal,force,moment,line_info=assemble_line_forces(
            mesh,lines=edges,line_intensity=traction,axial_gauss=axial_gauss)
        edge_gauss=0  # no surface-edge quadrature for line loads
    else:
        # Retain original projected-surface integration without changes.
        if measure=='projected_xy':
            axial_gauss=int(load.axial_gauss); edge_gauss=int(load.edge_gauss)
        nodal,force,moment=assemble_surface_forces(mesh,axial_gauss=axial_gauss,
            edge_gauss=edge_gauss,traction_z=traction,measure=measure)
    print(f'[FEM3D] CSF domains={section_provider.number_of_domains(x0)}; '
          f'H8 elements={len(mesh.elements)}; nodes={len(mesh.nodes)}; '
          f'CSF interface pairs={mesh.shared_interface_pairs}',flush=True)
    print(f'[FEM3D] F={force} N; M={moment} Nmm; constrained DOFs={plan.fixity.sum()}',flush=True)
    if mesh_only:
        # Empty result arrays distinguish a skipped solve from a solved case with zero response.
        displacement=np.empty((0,3),dtype=float)
        material_tags=np.full(len(mesh.elements),-1,dtype=np.int64)
        support_reactions=np.empty((0,3),dtype=float)
        gauss_stress=np.empty((0,8,6),dtype=float)
        gauge_shift=np.nan; gauge_residual=np.nan
    else:
        displacement,material_tags,support_reactions,gauss_stress,gauge_shift=solve_opensees(
            mesh,material_definitions,nodal,plan)
        if not np.all(np.isfinite(displacement)):
            raise RuntimeError('OpenSees returned a non-finite displacement field')
        gauge_residual=(float(plan.gauge_weights @ displacement[:,0]) if plan.gauge_anchor>=0 else np.nan)
    # Take reaction moments about the same origin used during load assembly.
    reaction_force = support_reactions.sum(axis=0)
    reaction_moment = (np.cross(mesh.nodes[support_nodes], support_reactions).sum(axis=0)
                       if not mesh_only else np.zeros(3))
    output=Path(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    names = [d['s0_name'] for d in section_provider.inspect_section_entities(x0)]
    # Store the mesh, material samples and applied loads alongside the solution
    # so the balance checks can be repeated from the checkpoint.
    np.savez_compressed(
        output,
        nodes=mesh.nodes,elements=mesh.elements,
        element_region=mesh.element_region,element_region_names=np.asarray(names,dtype=str),
        element_xmid=mesh.element_xmid,element_E=E,element_G=G,element_nu=nu_el,
        element_C=matrices,
        element_C_component_order=np.asarray(['xx','yy','zz','yz','xz','xy']),
        element_geometric_centroid=centroids,element_volume=volumes,
        element_material_kind=np.asarray([k for k,_ in material_definitions],dtype=str),
        element_material_tag=material_tags,
        loaded_faces=mesh.loaded_faces,loaded_face_pz=mesh.loaded_face_pz,
        loaded_face_domain=mesh.loaded_face_domain,
        loaded_line_node_ids=line_info['node_ids'],
        loaded_line_start_yz=line_info['start_yz'],
        loaded_line_end_yz=line_info['end_yz'],
        loaded_line_amplitude_N_per_mm=line_info['amplitude_N_per_mm'],
        loaded_line_names=line_info['names'],
        displacement=displacement,nodal_loads=nodal,
        end0_nodes=mesh.end0_nodes,end1_nodes=mesh.end1_nodes,
        support_nodes=support_nodes, fixed_dof_mask=plan.fixity,
        support_reactions=support_reactions,
        gauge_node=np.asarray(plan.gauge_anchor), axial_gauge_point=plan.gauge_point,
        axial_gauge_weights=plan.gauge_weights, axial_gauge_shift=np.asarray(gauge_shift),
        axial_gauge_residual=np.asarray(gauge_residual),
        surface_quadrature=np.asarray([axial_gauss,edge_gauss],dtype=np.int64),
        support_reaction_force_N=reaction_force,
        support_reaction_moment_Nmm=reaction_moment,
        global_force_balance_N=force+reaction_force if not mesh_only else np.full(3,np.nan),
        global_moment_balance_Nmm=moment+reaction_moment if not mesh_only else np.full(3,np.nan),
        element_tag=np.arange(1,len(mesh.elements)+1,dtype=np.int64),
        gauss_stress_origin=np.asarray('ops.eleResponse(element_tag, stresses)'),
        gauss_stress=gauss_stress,
        gauss_stress_component_order=np.asarray(['xx','yy','zz','xy','yz','xz']),
        gauss_stress_point_order=np.asarray(
            'OpenSees stdBrick native: r(-,+) outer, s(-,+) middle, t(-,+) inner'),
        gauss_stress_source=np.asarray('ops.eleResponse(element_id, stresses)'),
        force_resultant_N=force,moment_resultant_Nmm=moment,
        case_name=np.asarray(case.name),
        model_path=np.asarray(str(definition.model_path)),
        problem_path=np.asarray(str(definition.path)),
        x0=np.asarray(x0),x1=np.asarray(x1),member_length=np.asarray(bridge.field.L),
        mesh_divisions=np.asarray([nx,nu,nv],dtype=np.int64),
        status=np.asarray('mesh_only' if mesh_only else 'solved_opensees'),
        load_definition=np.asarray(law),
        boundary_definition=np.asarray(plan.kind),
    )
    print(f'[FEM3D] saved={output} status={"mesh_only" if mesh_only else "solved_opensees"}',flush=True)
    return mesh, nodal, displacement


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case',type=Path,help='CSF-CUF case YAML, decoded only by load_case()')
    parser.add_argument('output',type=Path,help='Result NPZ')
    parser.add_argument('--nx',type=int,default=8,help='H8 divisions along x')
    parser.add_argument('--nu',type=int,default=2,help='Q4 divisions along local first edge')
    parser.add_argument('--nv',type=int,default=2,help='Q4 divisions along local second edge')
    parser.add_argument('--mesh-only',action='store_true',help='validate mesh, materials and loads; no OpenSees solve')
    parser.add_argument('--axial-gauss',type=int,default=8,help='Longitudinal surface or line-load quadrature order')
    parser.add_argument('--edge-gauss',type=int,default=2,help='Transverse surface quadrature order')
    a=parser.parse_args()
    run(a.case,a.output,nx=a.nx,nu=a.nu,nv=a.nv,mesh_only=a.mesh_only,
        axial_gauss=a.axial_gauss,edge_gauss=a.edge_gauss)


if __name__=='__main__':
    main()