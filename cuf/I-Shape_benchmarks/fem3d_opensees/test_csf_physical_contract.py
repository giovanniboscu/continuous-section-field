"""Integration checks against the installed CSF API and the local scenario.

Run from the benchmark family root after installing the matching CSF/CUF version.
No external tools directory and no OpenSees binary are required.
"""
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pytest

pytest.importorskip('csf', reason='Real CSF integration requires the installed library')
from run_opensees_csf import run, load_physical_problem, resolve_physical_contract
from run_opensees_csf import _opensees_material_from_csf_state
from check_opensees_residuals import _stress_from_gradient, _volumetric_batch, _read_npz

FAMILY = Path(__file__).resolve().parent.parent
CASES = [FAMILY / name / 'cases/case.yaml' for name in (
    'I-Shape_prismatic_constant', 'I-Shape_tapered_variable')]


@pytest.mark.parametrize('CASE', CASES, ids=lambda path: path.parent.parent.name)
def test_real_csf_checkpoint_properties(tmp_path, CASE):
    assert CASE.is_file(), f'Missing benchmark case: {CASE}'
    _,definition,bridge,load,constraint=load_physical_problem(CASE)
    law,measure,traction,edges,boundary=resolve_physical_contract(bridge,load,constraint)
    checkpoint=tmp_path/'mesh_only.npz'
    run(CASE,checkpoint,nx=4,nu=2,nv=2,mesh_only=True)
    with np.load(checkpoint,allow_pickle=False) as data:
        assert data['status'].item()=='mesh_only'
        assert data['member_length'].item()==bridge.field.L
        assert tuple(data['element_C_component_order'])==('xx','yy','zz','yz','xz','xy')
        assert tuple(data['gauss_stress_component_order'])==('xx','yy','zz','xy','yz','xz')
        assert data['displacement'].shape==(0,3)
        assert data['gauss_stress'].shape==(0,8,6)
        assert data['load_definition'].item()==law
        for i,(x,y,z) in enumerate(data['element_geometric_centroid']):
            k=int(data['element_region'][i])+1
            state=bridge.domain_state(float(x),k)
            assert data['element_E'][i]==state.E
            assert data['element_G'][i]==state.G
            if state.poisson is None:
                assert np.isnan(data['element_nu'][i])
            else:
                assert data['element_nu'][i]==state.poisson
            np.testing.assert_array_equal(data['element_C'][i],bridge.constitutive_provider.matrix(float(x),k,float(y),float(z)))
        if boundary['kind']=='transverse_end_supports':
            mask=data['fixed_dof_mask']; ends=np.r_[data['end0_nodes'],data['end1_nodes']]
            assert mask[ends,1:].all() and mask[:,0].sum()==1
            assert mask[:,1].sum()==len(ends) and mask[:,2].sum()==len(ends)
            np.testing.assert_allclose(data['axial_gauge_weights'].sum(),1.)
        # Independent actual-section resultant integration for the ruled horizontal edges.
        if measure=='actual':
            x0,x1=bridge.longitudinal_domain()
            provider=bridge.section_provider
            g,w=np.polynomial.legendre.leggauss(32)
            force=np.zeros(3); moment=np.zeros(3)
            for k,e,p,_ in edges:
                V0=np.asarray(provider.domain(x0,k).vertices,float)
                V1=np.asarray(provider.domain(x1,k).vertices,float)
                slope=(V1[e,1]-V0[e,1])/(x1-x0)
                for qi,wi in zip(g,w):
                    x=x0+(qi+1)*(x1-x0)/2
                    V=np.asarray(provider.domain(x,k).vertices,float)
                    a,b=V[e],V[(e+1)%len(V)]
                    width=abs(b[0]-a[0]); area=width*np.hypot(1.,slope)*wi*(x1-x0)/2
                    df=np.array([0.,0.,traction(p,x)*area]); force+=df
                    moment+=np.cross(np.r_[x,(a+b)/2],df)
            np.testing.assert_allclose(data['force_resultant_N'],force,rtol=1e-10,atol=1e-7)
            np.testing.assert_allclose(data['moment_resultant_Nmm'],moment,rtol=1e-10,atol=1e-4)


def test_reject_inconsistent_physical_state():
    with pytest.raises(ValueError,match='incompatible'):
        _opensees_material_from_csf_state(SimpleNamespace(E=100.,G=30.,poisson=.25),np.diag([100.]*3+[30.]*3),element_id=1)


def test_residual_stress_uses_cuf_engineering_shear_order():
    C=np.diag([11.,13.,17.,19.,23.,29.])[None,:,:]
    du=np.array([[[1.,2.,3.],[4.,5.,6.],[7.,8.,9.]]])
    np.testing.assert_array_equal(_stress_from_gradient(C,du),[[[11.,174.,230.],[174.,65.,266.],[230.,266.,153.]]])


def test_residual_constant_gradient_patch():
    X=np.array([[[0.,0.,0.],[2.,0.,0.],[2.,3.,0.],[0.,3.,0.],[0.,0.,4.],[2.,0.,4.],[2.,3.,4.],[0.,3.,4.]]])
    U=X@np.array([[.1,.2,.3],[.0,.4,.5],[.0,.0,.6]]).T
    C=np.diag([100.]*3+[30.]*3)[None,:,:]
    fint,vol,div=_volumetric_batch(X,U,C)
    np.testing.assert_allclose(vol,[24.],atol=1e-12)
    np.testing.assert_allclose(div,0.,atol=1e-12)
    np.testing.assert_allclose(fint.sum(axis=1),0.,atol=1e-12)


def test_residual_rejects_missing_constitutive_checkpoint(tmp_path):
    path=tmp_path/'legacy.npz'; np.savez(path,status='solved_opensees')
    with pytest.raises(ValueError,match='element_C'):
        _read_npz(path)
