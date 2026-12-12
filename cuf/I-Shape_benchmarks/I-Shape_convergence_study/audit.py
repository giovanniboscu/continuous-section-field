"""Audit H8 checkpoints against the CSF model and FE balance identities."""
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent


def _model_file_from_checkpoint(data):
    """Resolve the CSF model recorded by FEM3D, even after moving the repo."""
    recorded = Path(str(data['model_path']))
    candidates = [ROOT / 'models' / recorded.name, recorded]
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError(
        f"CSF model {recorded.name!r} is unavailable. "
        "Keep the model YAML in the local models/ directory."
    )


def _verify_materials_against_csf(d, regions, names, x0, x1):
    """Query authoritative CSF states; never reproduce E(x) inside the audit.

    Domain state depends on x and domain ID. Repeated centroid x coordinates
    are queried only once per domain. Every H8 element is then compared.
    The constitutive matrix is additionally checked at representative
    element centroids, where the CSF provider can also depend on y and z.
    """
    from csf.cuf.csf_bridge import CSFCUFModelBridge

    bridge = CSFCUFModelBridge.from_yaml(_model_file_from_checkpoint(d))
    a, b = map(float, bridge.longitudinal_domain())
    np.testing.assert_allclose([x0, x1], [a, b], rtol=1e-12, atol=1e-9)
    provider = bridge.section_provider
    nd = provider.number_of_domains(a)
    assert nd == len(names), 'CSF domain count differs from FEM3D checkpoint'
    authoritative_names = [
        ent['s0_name'] for ent in provider.inspect_section_entities(a)
    ]
    assert list(names) == authoritative_names, 'CSF domain ordering differs'

    points = np.asarray(d['element_geometric_centroid'], dtype=float)
    assert points.shape == (len(regions), 3) and np.isfinite(points).all()
    for k in range(nd):
        ids = np.flatnonzero(regions == k)
        if not len(ids):
            raise AssertionError(f'No H8 elements in CSF domain {k + 1}')
        x_unique, ix = np.unique(points[ids, 0], return_inverse=True)
        states = [bridge.domain_state(float(x), k + 1) for x in x_unique]
        expected_E = np.array([s.E for s in states], dtype=float)[ix]
        expected_G = np.array([s.G for s in states], dtype=float)[ix]
        expected_nu = np.array([
            np.nan if s.poisson is None else s.poisson for s in states
        ], dtype=float)[ix]
        np.testing.assert_allclose(d['element_E'][ids], expected_E,
                                   rtol=2e-9, atol=1e-7)
        np.testing.assert_allclose(d['element_G'][ids], expected_G,
                                   rtol=2e-9, atol=1e-7)
        np.testing.assert_allclose(d['element_nu'][ids], expected_nu,
                                   rtol=2e-9, atol=1e-9, equal_nan=True)

        # The full set of E, G and nu is checked above. For the 6x6
        # constitutive matrix also sample the beginning, middle and end
        # of the member for every material domain.
        sample = np.unique(np.linspace(0, len(ids)-1, min(7, len(ids)),
                                       dtype=int))
        for i in ids[sample]:
            x, y, z = map(float, points[i])
            expected_C = bridge.constitutive_provider.matrix(
                x=x, domain_id=k+1, y=y, z=z)
            np.testing.assert_allclose(d['element_C'][i], expected_C,
                                       rtol=2e-9, atol=1e-7)


def check(d, problem, nx, c, solved=True):
    """Model-independent H8 audit for tapered and prismatic CSF cases.

    Material expectations come from CSF public APIs, never a hard-coded
    taper or Young-modulus law. The structural and force/moment checks
    use the independently stored FEM3D numerical fields.
    """
    eq = np.testing.assert_allclose
    if problem not in ('bending', 'torsion'):
        raise ValueError(f'Unsupported problem: {problem!r}')
    assert str(d['status']) == ('solved_opensees' if solved else 'mesh_only')
    eq(d['mesh_divisions'], [nx, c, c])

    nodes = np.asarray(d['nodes'], dtype=float)
    elements = np.asarray(d['elements'])
    assert nodes.ndim == 2 and nodes.shape[1] == 3
    assert np.isfinite(nodes).all()
    assert elements.ndim == 2 and elements.shape[1] == 8
    assert np.issubdtype(elements.dtype, np.integer)
    assert np.all((elements >= 0) & (elements < len(nodes)))

    names = np.asarray(d['element_region_names']).astype(str)
    regions = np.asarray(d['element_region'], dtype=int)
    nd = len(names)
    assert nd > 0 and len(regions) == len(elements)
    assert np.all((regions >= 0) & (regions < nd))
    eq(np.bincount(regions, minlength=nd), np.full(nd, nx*c*c))
    assert len(elements) == nd*nx*c*c

    volumes = np.asarray(d['element_volume'], dtype=float)
    assert volumes.shape == (len(elements),)
    assert np.isfinite(volumes).all() and np.all(volumes > 0)
    x0, x1 = float(d['x0']), float(d['x1'])
    assert x1 > x0
    eq([nodes[:, 0].min(), nodes[:, 0].max()], [x0, x1], atol=1e-8)
    eq(float(d['member_length']), x1-x0, atol=1e-8)
    _verify_materials_against_csf(d, regions, names, x0, x1)

    # Supported physical boundary contract: end supports plus axial gauge.
    assert str(d['boundary_definition']) == 'transverse_end_supports_axial_gauge'
    ends = np.isclose(nodes[:, 0], x0, rtol=0, atol=1e-8) | np.isclose(
        nodes[:, 0], x1, rtol=0, atol=1e-8)
    fixity = np.asarray(d['fixed_dof_mask'], dtype=bool)
    assert fixity.shape == nodes.shape
    np.testing.assert_array_equal(fixity[:, 1], ends)
    np.testing.assert_array_equal(fixity[:, 2], ends)
    assert int(fixity[:, 0].sum()) == 1
    eq(d['axial_gauge_point'], [0, 0], atol=1e-10)

    loads = np.asarray(d['nodal_loads'], dtype=float)
    assert loads.shape == nodes.shape and np.isfinite(loads).all()
    F = loads.sum(axis=0)
    M = np.cross(nodes, loads).sum(axis=0)
    eq(F, d['force_resultant_N'], rtol=1e-9, atol=1e-6)
    eq(M, d['moment_resultant_Nmm'], rtol=1e-9, atol=1e-4)

    if problem == 'bending':
        assert str(d['load_definition']) == 'actual_surface_halfwave_global_z'
        assert len(d['loaded_faces']) > 0
        assert float(F[2]) < 0, 'Expected negative global-z bending load'
        eq(F[:2], 0, atol=1e-6)
    else:
        assert str(d['load_definition']) == 'torsion_halfwave_line_pair_global_z_dx'
        assert len(d['loaded_line_amplitude_N_per_mm']) == 2
        assert d['loaded_line_start_yz'].shape == (2, 2)
        assert d['loaded_line_end_yz'].shape == (2, 2)
        assert np.linalg.norm(F) < 1e-8 * max(1.0, np.abs(loads).sum())
        assert float(M[0]) != 0

    if solved:
        disp = np.asarray(d['displacement'], dtype=float)
        assert disp.shape == nodes.shape and np.isfinite(disp).all()
        fscale = np.linalg.norm(loads, axis=1).sum()
        eq(d['global_force_balance_N'], 0, atol=1e-6*fscale)
        eq(d['global_moment_balance_Nmm'], 0,
           atol=1e-6*fscale*(x1-x0))
        eq(d['axial_gauge_residual'], 0, atol=1e-8)

def observable(d, problem):
    u, nodes = d['displacement'], d['nodes']
    assert nodes.shape == u.shape and np.isfinite(u).all()
    if problem == 'bending':
        q = float(u[:,2].min())
        assert q < 0
        return q
    # Fit the rigid rotation at midspan. Double symmetry places the centroid
    # at the origin, so rigid translations do not contribute to the integral.
    elems = d['elements']
    faces = elems[np.isclose(nodes[elems[:,0],0],500,atol=1e-8,rtol=0)][:,[0,3,7,4]]
    assert len(faces) == len(elems)//int(d['mesh_divisions'][0])
    yz, disp = nodes[faces,1:], u[faces,1:]
    area = np.abs((yz[:,1,0]-yz[:,0,0])*(yz[:,3,1]-yz[:,0,1]))
    assert np.all(area>0)
    num = den = 0.
    for a in (-1/np.sqrt(3),1/np.sqrt(3)):
        for b in (-1/np.sqrt(3),1/np.sqrt(3)):
            N = np.array([(1-a)*(1-b),(1+a)*(1-b),(1+a)*(1+b),(1-a)*(1+b)])/4
            y,z = (N@yz).T
            uy,uz = (N@disp).T
            num += area @ (y*uz-z*uy)
            den += area @ (y*y+z*z)
    q = float(num/den)
    assert np.isfinite(q) and q != 0
    return q


