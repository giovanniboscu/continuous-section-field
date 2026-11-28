"""Integration and numerical contract checks for the reviewable FEM3D driver.

The real CSF package is required. OpenSees is not required for these tests:
mesh_only deliberately stops before the numerical solve.
"""
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from csf.cuf.case import load_case
from csf.cuf.csf_bridge import CSFCUFModelBridge
from csf.cuf.problem.problem_api import load_problem, build_local_composite_problem

from run_opensees_csf import run, _opensees_material_from_csf_state
from check_opensees_residuals import _stress_from_gradient, _volumetric_batch, _read_npz
from tools.plot_fem3d_N_T_M_from_npz import _reference_resultants
from tools.compare_cuf_fem3d_N_T_M import _projected_load_resultants

CASE = Path(__file__).resolve().parent.parent / 'cases' / 'step_003.yaml'


@pytest.fixture(scope='module')
def physical_model():
    """Load the actual benchmark through its public APIs, not by parsing YAML."""
    definition = load_problem(load_case(CASE).problem_path)
    bridge = CSFCUFModelBridge.from_yaml(definition.model_path)
    load = build_local_composite_problem(definition).load_problem
    x0, x1 = bridge.longitudinal_domain()
    faces = load.physical_surface_tractions(
        section_provider=bridge.section_provider, x0=x0, x1=x1)
    return bridge, load, faces


def test_real_csf_checkpoint_properties(tmp_path, physical_model):
    """Every saved physical material value must equal the CSF API response."""
    bridge, load, faces = physical_model
    checkpoint = tmp_path / 'mesh_only.npz'
    run(CASE, checkpoint, nx=2, nu=2, nv=2, mesh_only=True)
    with np.load(checkpoint, allow_pickle=False) as data:
        assert data['status'].item() == 'mesh_only'
        assert data['member_length'].item() == bridge.field.L
        assert tuple(data['element_C_component_order']) == ('xx','yy','zz','yz','xz','xy')
        assert tuple(data['gauss_stress_component_order']) == ('xx','yy','zz','xy','yz','xz')
        assert data['displacement'].shape == (0, 3)
        assert data['gauss_stress'].shape == (0, 8, 6)
        assert len(data['element_C']) == len(data['elements'])
        for i, point in enumerate(data['element_geometric_centroid']):
            x, y, z = map(float, point)
            domain_id = int(data['element_region'][i]) + 1
            state = bridge.domain_state(x, domain_id)
            assert data['element_E'][i] == state.E
            assert data['element_G'][i] == state.G
            if state.poisson is None:
                assert np.isnan(data['element_nu'][i])
            else:
                assert data['element_nu'][i] == state.poisson
            expected = bridge.constitutive_provider.matrix(x, domain_id, y, z)
            np.testing.assert_array_equal(data['element_C'][i], expected)
        x0, x1 = bridge.longitudinal_domain()
        external = _projected_load_resultants(bridge, faces, x0, x1,
                                              load.axial_gauss, load.edge_gauss)
        # The driver's resultant is about the global origin, not the cut.
        moment = external['M'] + np.cross([x0, 0, 0], external['F'])
        np.testing.assert_allclose(data['force_resultant_N'], external['F'], atol=1e-8)
        np.testing.assert_allclose(data['moment_resultant_Nmm'], moment, rtol=1e-12, atol=1e-7)


def test_independent_projected_load_quadratures(physical_model):
    bridge, load, faces = physical_model
    x0, x1 = bridge.longitudinal_domain()
    x = x0 + 0.37 * bridge.field.L
    ref = _reference_resultants(bridge.section_provider, bridge.field, faces, x, x1, 24)
    result = _projected_load_resultants(bridge, faces, x, x1, load.axial_gauss, load.edge_gauss)
    np.testing.assert_allclose(ref, [result['F'][0], result['F'][2], result['M'][1]],
                               rtol=1e-12, atol=1e-7)


def test_reject_inconsistent_physical_state():
    """A solver adapter must reject, not repair, incompatible CSF properties."""
    state = SimpleNamespace(E=100., G=30., poisson=0.25)
    C = np.diag([100.] * 3 + [30.] * 3)
    with pytest.raises(ValueError, match='incompatible'):
        _opensees_material_from_csf_state(state, C, element_id=1)


def test_zero_poisson_is_not_missing_poisson():
    state = SimpleNamespace(E=100., G=50., poisson=0.0)
    C = np.diag([100.] * 3 + [50.] * 3)
    name, args = _opensees_material_from_csf_state(state, C, element_id=1)
    assert name == 'ElasticIsotropic'
    assert args == (100., 0.0)


def test_residual_stress_uses_cuf_engineering_shear_order():
    """Unequal shear coefficients make accidental shear swaps observable."""
    C = np.diag([11., 13., 17., 19., 23., 29.])[None, :, :]
    du = np.array([[[1., 2., 3.], [4., 5., 6.], [7., 8., 9.]]])
    expected = np.array([[[11., 174., 230.], [174., 65., 266.],
                          [230., 266., 153.]]])
    np.testing.assert_array_equal(_stress_from_gradient(C, du), expected)


def test_residual_constant_gradient_patch():
    """A constant H8 displacement gradient and constant C give div(sigma)=0."""
    X = np.array([[[0.,0.,0.],[2.,0.,0.],[2.,3.,0.],[0.,3.,0.],
                   [0.,0.,4.],[2.,0.,4.],[2.,3.,4.],[0.,3.,4.]]])
    U = X @ np.array([[.1,.2,.3],[.0,.4,.5],[.0,.0,.6]]).T
    C = np.diag([100., 100., 100., 30., 30., 30.])[None, :, :]
    fint, volume, divergence = _volumetric_batch(X, U, C)
    np.testing.assert_allclose(volume, [24.], atol=1e-12)
    np.testing.assert_allclose(divergence, 0., atol=1e-12)
    np.testing.assert_allclose(fint.sum(axis=1), 0., atol=1e-12)


def test_residual_rejects_missing_constitutive_checkpoint(tmp_path):
    path = tmp_path / 'legacy.npz'
    np.savez(path, status='solved_opensees')
    with pytest.raises(ValueError, match='element_C'):
        _read_npz(path)
