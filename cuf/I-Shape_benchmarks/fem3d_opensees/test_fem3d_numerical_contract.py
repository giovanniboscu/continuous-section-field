"""Numerical QA with explicit CSF API test doubles (NOT a real CSF run).

The production driver never parses geometry YAML. This test-only fixture reads
local scenario input to exercise the exact mesh/load algorithms with test doubles.
The shared physical adapter is loaded from the installed CSF-CUF package.
"""
import ast
import sys
import types
from pathlib import Path
from types import SimpleNamespace as NS
import numpy as np
import pytest
from check_opensees_residuals import _read_npz, _volume_and_nodal, _faces, _volumetric_batch

HERE=Path(__file__).resolve().parent
SCENARIOS = [HERE.parent / name for name in (
    'I-Shape_prismatic_constant', 'I-Shape_tapered_variable')]

@pytest.fixture(scope='module', params=SCENARIOS, ids=lambda path: path.name)
def scenario(request):
    return request.param


def standalone_module(path,name):
    # Retain numerical and adapter code exactly, replacing only unavailable
    # CSF imports with explicit test doubles. No production fallback exists.
    tree=ast.parse(path.read_text(encoding='utf-8'))
    tree.body=[node for node in tree.body if not (isinstance(node,ast.ImportFrom) and (node.module or '').startswith('csf.'))]
    mod=types.ModuleType(name); sys.modules[name]=mod
    exec(compile(ast.fix_missing_locations(tree),str(path),'exec'),mod.__dict__)
    return mod


@pytest.fixture(scope='module')
def modules(scenario):
    driver=standalone_module(HERE/'run_opensees_csf.py','_fem_numerical_test')
    driver.get_edge_length=lambda polygon,i: np.linalg.norm(polygon[i%len(polygon)]-polygon[i-1])
    from csf.cuf.case import load_case
    from csf.cuf.problem.problem_api import load_problem_adapter
    case=load_case(scenario/'cases'/'case.yaml')
    adapter=load_problem_adapter(case.problem_adapter_path)
    return driver,adapter


def bridge_from_test_yaml(model):
    import yaml
    raw=yaml.safe_load(model.read_text())['CSF']['sections']
    a,b=raw['S0'],raw['S1']; x0,x1=float(a['z']),float(b['z'])
    A,B=a['polygons'],b['polygons']
    def poly(x,k):
        r=(x-x0)/(x1-x0)
        return (1-r)*np.asarray(A[k-1]['vertices'],float)+r*np.asarray(B[k-1]['vertices'],float)
    def domain(x,k): return NS(vertices=poly(x,k),excluded_vertices=[])
    def area(x,k):
        V=poly(x,k); Q=np.roll(V,-1,axis=0)
        return .5*np.sum(V[:,0]*Q[:,1]-V[:,1]*Q[:,0])
    provider=NS(domain=domain,number_of_domains=lambda x:len(A),
        inspect_section_entities=lambda x:[{'idx':i,'s0_name':p['name']} for i,p in enumerate(A)])
    field=NS(L=x1-x0,section=lambda x:NS(polygons=[poly(x,k) for k in range(1,len(A)+1)]),
        section_area_by_weight=lambda x,**kw:{'per_polygon':[{'idx':i,'area_geom':area(x,i+1)} for i in range(len(A))]})
    def state(x,k):
        r=(x-x0)/(x1-x0); E=(1-r)*A[k-1]['weight']+r*B[k-1]['weight']; nu=.3
        return NS(E=E,G=E/(2*(1+nu)),poisson=nu)
    def matrix(x,domain_id,y,z):
        m=state(x,domain_id); G=m.G; lam=m.E*m.poisson/((1+m.poisson)*(1-2*m.poisson))
        C=np.zeros((6,6)); C[:3,:3]=lam; np.fill_diagonal(C[:3,:3],lam+2*G); np.fill_diagonal(C[3:,3:],G)
        return C
    return NS(section_provider=provider,field=field,longitudinal_domain=lambda:(x0,x1),domain_state=state,
        constitutive_provider=NS(matrix=matrix))


@pytest.fixture(scope='module')
def physical(modules,scenario):
    import yaml
    driver,adapter=modules
    model=scenario/'models'/'model_cuf.yaml'
    problem=scenario/'problems'/'problem.yaml'
    if not model.is_file() or not problem.is_file(): pytest.fail(f'Missing benchmark YAMLs: {scenario}')
    bridge=bridge_from_test_yaml(model)
    raw=yaml.safe_load(problem.read_text())['problem']; options=dict(raw); kind=options.pop('type')
    load=adapter.build_problem(kind,options)
    law,measure,traction,edges,boundary=driver.resolve_physical_contract(bridge,load,load)
    return bridge,load,law,measure,traction,edges,boundary


@pytest.mark.parametrize('n',[1,2,3])
def test_actual_scenario_mesh_load_gauge(modules,physical,n):
    d,_=modules; b,load,law,measure,traction,edges,boundary=physical
    mesh=d.build_h8_mesh(b,nx=4,nu=n,nv=n,loaded_edges=edges)
    assert len(mesh.elements)==4*n*n*b.section_provider.number_of_domains(0.)
    plan=d.build_boundary_plan(mesh,boundary)
    x0,x1=b.longitudinal_domain(); L=x1-x0
    assert plan.fixity[:,0].sum()==1
    assert plan.fixity[np.r_[mesh.end0_nodes,mesh.end1_nodes],1:].all()
    # Exact linear displacement field evaluated at the gauge point, even when
    # the point is not a mesh node (odd subdivisions).
    y,z=plan.gauge_point
    u=3+2*mesh.nodes[:,0]/L+4*mesh.nodes[:,1]-7*mesh.nodes[:,2]
    np.testing.assert_allclose(plan.gauge_weights @ u,3+(x0+x1)/L+4*y-7*z,atol=1e-10)
    nodal,F,M=d.assemble_surface_forces(mesh,axial_gauss=8,edge_gauss=2,traction_z=traction,measure=measure)
    # Independent analytical check for the scenario's constant edge widths
    # and linearly inclined horizontal surfaces.
    Fz=0.; Mx=0.; My=0.
    for k,e,p,_ in edges:
        V0=b.section_provider.domain(x0,k).vertices; V1=b.section_provider.domain(x1,k).vertices
        a,c=V0[e],V0[(e+1)%4]; width=abs(c[0]-a[0])
        slope=(V1[e,1]-a[1])/L
        f=p*2*L/np.pi*width*np.hypot(1.,slope)
        Fz+=f; Mx+=f*(a[0]+c[0])/2; My-=f*(x0+x1)/2
    np.testing.assert_allclose(F,[0,0,Fz],rtol=1e-12,atol=1e-8)
    np.testing.assert_allclose(M,[Mx,My,0],rtol=1e-12,atol=1e-6)
    np.testing.assert_allclose(nodal.sum(axis=0),F,atol=1e-8)
    if n==1:
        E,G,nu,c,v,defs,C=d.evaluate_materials(b,mesh)
        for i,(x,_,_) in enumerate(c):
            assert E[i]==b.domain_state(x,int(mesh.element_region[i])+1).E
        # Independent volume integral for linearly varying cross sections.
        q,w=np.polynomial.legendre.leggauss(5)
        expected=sum(wi*L/2*sum(p['area_geom'] for p in b.field.section_area_by_weight(x0+(qi+1)*L/2)['per_polygon']) for qi,wi in zip(q,w))
        np.testing.assert_allclose(v.sum(),expected,rtol=1e-12)


def test_legacy_and_actual_surface_measure(modules,physical):
    d,_=modules; b,load,law,measure,traction,edges,boundary=physical
    mesh=d.build_h8_mesh(b,nx=2,nu=1,nv=1,loaded_edges=edges)
    _,F,_=d.assemble_projected_vertical_face_forces(mesh,axial_gauss=4,edge_gauss=2)
    # Projected reference from face coordinates only, independent polygon area.
    area=0.
    for face,p in zip(mesh.loaded_faces,mesh.loaded_face_pz):
        V=mesh.nodes[face,:2]; W=np.roll(V,-1,axis=0)
        area+=p*abs(.5*np.sum(V[:,0]*W[:,1]-V[:,1]*W[:,0]))
    np.testing.assert_allclose(F,[0,0,area],atol=1e-8)
    plan=d.build_boundary_plan(mesh,{'kind':'full_section_clamp','location':'start'})
    assert plan.fixity[mesh.end0_nodes].all() and plan.fixity.sum()==3*len(mesh.end0_nodes)


def test_discrete_residual_audit_with_partial_supports(modules,physical,tmp_path):
    """Independent small SciPy stiffness solve for QA ONLY, not a production solver."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import spsolve
    d,_=modules; b,load,law,measure,traction,edges,boundary=physical
    mesh=d.build_h8_mesh(b,nx=4,nu=1,nv=1,loaded_edges=edges)
    _,_,_,_,_,_,C=d.evaluate_materials(b,mesh)
    plan=d.build_boundary_plan(mesh,boundary)
    nodal,F,M=d.assemble_surface_forces(mesh,axial_gauss=8,edge_gauss=2,traction_z=traction,measure=measure)
    rows=[]; cols=[]; vals=[]; g=1/np.sqrt(3.)
    for conn,Ce in zip(mesh.elements,C):
        X=mesh.nodes[conn]; K=np.zeros((24,24))
        for r in (-g,g):
            for s in (-g,g):
                for t in (-g,g):
                    _,dn=d._h8_shape_and_gradients(r,s,t); J=X.T@dn; grad=dn@np.linalg.inv(J)
                    B=np.zeros((6,24))
                    B[0,0::3]=grad[:,0]; B[1,1::3]=grad[:,1]; B[2,2::3]=grad[:,2]
                    B[3,1::3]=grad[:,2]; B[3,2::3]=grad[:,1]
                    B[4,0::3]=grad[:,2]; B[4,2::3]=grad[:,0]
                    B[5,0::3]=grad[:,1]; B[5,1::3]=grad[:,0]
                    K+=B.T@Ce@B*np.linalg.det(J)
        ids=(3*conn[:,None]+np.arange(3)).ravel()
        rows.extend(np.repeat(ids,24)); cols.extend(np.tile(ids,24)); vals.extend(K.ravel())
    K=coo_matrix((vals,(rows,cols)),shape=(nodal.size,nodal.size)).tocsr()
    free=~plan.fixity.ravel(); u=np.zeros(nodal.size); u[free]=spsolve(K[free][:,free],nodal.ravel()[free]); R=(K@u-nodal.ravel()).reshape(-1,3)
    U=u.reshape(-1,3); U[:,0]-=plan.gauge_weights@U[:,0]
    fixed=np.flatnonzero(plan.fixity.any(axis=1)); reactions=np.where(plan.fixity[fixed],R[fixed],0.)
    assert abs(plan.gauge_weights@U[:,0])<1e-10
    np.testing.assert_allclose(reactions.sum(axis=0)+F,0.,atol=1e-6)
    # Write a synthetic solved checkpoint for the independent read-only audit.
    # Do not publish it as an OpenSees solution.
    path=tmp_path/'synthetic_audit.npz'; x0,x1=b.longitudinal_domain()
    np.savez(path,status='solved_opensees',nodes=mesh.nodes,elements=mesh.elements,displacement=U,
        element_C=C,element_C_component_order=np.array(['xx','yy','zz','yz','xz','xy']),element_region=mesh.element_region,
        x0=x0,x1=x1,nodal_loads=nodal,end0_nodes=mesh.end0_nodes,support_reactions=reactions,
        support_nodes=fixed,fixed_dof_mask=plan.fixity,loaded_faces=mesh.loaded_faces,loaded_face_pz=mesh.loaded_face_pz,
        load_definition=law,boundary_definition=plan.kind)
    data=_read_npz(path); summary,_,_=_volume_and_nodal(data,32,tmp_path)
    assert summary['nodal_free_relative_l2']<1e-8
    assert summary['reaction_difference_l2_N']<1e-6
    face_summary,_,_=_faces(data,tmp_path,32)
    assert face_summary['supported']['faces']>0
    assert face_summary['loaded']['faces']==len(mesh.loaded_faces)
