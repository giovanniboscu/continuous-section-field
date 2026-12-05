"""Standalone unit tests for material-independent H8 centroid and CSF/CUF mapping.

No CSF or OpenSees binary is needed for these contract checks.
"""
import ast
from pathlib import Path
import unittest
from types import SimpleNamespace

import numpy as np

SOURCE = Path(__file__).with_name('run_opensees_csf.py')
TREE = ast.parse(SOURCE.read_text(encoding='utf-8'))
WANTED = {'_h8_shape_and_gradients', 'geometric_h8_centroid',
          '_opensees_material_from_csf_state', 'evaluate_materials'}
NODES = [node for node in TREE.body if isinstance(node, ast.FunctionDef) and node.name in WANTED]
ENV = {'np': np, 'CSFCUFModelBridge': object, 'H8Mesh': object,
       '_H8_SIGNS': np.array([[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],
                             [-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]], float)}
exec(compile(ast.fix_missing_locations(ast.Module(body=NODES, type_ignores=[])), str(SOURCE), 'exec'), ENV)


def brick(x0=0., x1=2., y0=0., y1=3., z0=0., z1=4.):
    return np.array([[x0,y0,z0],[x1,y0,z0],[x1,y1,z0],[x0,y1,z0],
                     [x0,y0,z1],[x1,y0,z1],[x1,y1,z1],[x0,y1,z1]])


class FEMCentroidContract(unittest.TestCase):
    def test_centroid_rectangular_brick(self):
        center, volume = ENV['geometric_h8_centroid'](brick())
        np.testing.assert_allclose(center, [1.,1.5,2.], atol=1e-12)
        self.assertAlmostEqual(volume, 24.)

    def test_centroid_independent_of_material(self):
        nodes = brick()
        calls = []
        class Provider:
            def matrix(self, *, x, domain_id, y, z):
                calls.append((x,y,z,domain_id))
                # E,G different from endpoint averages and independent.
                E = 30000 + 4000*np.sin(x)
                G = 9000 + 1000*np.cos(x)
                return np.diag([E,E,E,G,G,G])
        bridge = SimpleNamespace(constitutive_provider=Provider(),
            domain_state=lambda x, k: SimpleNamespace(E=30000+4000*np.sin(x),
                G=9000+1000*np.cos(x), poisson=None))
        mesh = SimpleNamespace(nodes=nodes, elements=np.array([range(8)]),
                               element_region=np.array([0]))
        E,G,nu,centroids,volumes,definitions,matrices = ENV['evaluate_materials'](bridge, mesh)
        np.testing.assert_allclose(calls[0][:3], [1.,1.5,2.], atol=1e-12)
        self.assertEqual(calls[0][3], 1)
        self.assertAlmostEqual(E[0], 30000 + 4000*np.sin(1.))
        self.assertAlmostEqual(G[0], 9000 + 1000*np.cos(1.))
        self.assertEqual(definitions[0][0], 'ElasticOrthotropic')
        self.assertTrue(np.isnan(nu[0]))

    def test_orthotropic_reproduces_uncoupled_C(self):
        C = np.diag([30000.]*3 + [11000.]*3)
        name, params = ENV['_opensees_material_from_csf_state'](SimpleNamespace(E=30000., G=11000., poisson=None), C, element_id=1)
        self.assertEqual(name, 'ElasticOrthotropic')
        self.assertEqual(params, (30000.,)*3 + (0.,)*3 + (11000.,)*3)

    def test_isotropic_matrix_map(self):
        E, nu = 210000., .3
        G = E / (2*(1+nu))
        lam = E*nu / ((1+nu)*(1-2*nu))
        C = np.zeros((6,6))
        C[:3,:3] = lam
        np.fill_diagonal(C[:3,:3],lam+2*G)
        np.fill_diagonal(C[3:,3:], G)
        name, args = ENV['_opensees_material_from_csf_state'](SimpleNamespace(E=E, G=G, poisson=nu), C, element_id=2)
        self.assertEqual(name, 'ElasticIsotropic')
        np.testing.assert_allclose(args,[E,nu], rtol=1e-12)

    def test_reject_unsupported_matrix(self):
        C = np.eye(6)
        C[0,3] = C[3,0] = 0.1
        with self.assertRaises(NotImplementedError):
            ENV['_opensees_material_from_csf_state'](SimpleNamespace(E=1., G=1., poisson=None), C, element_id=3)


if __name__ == '__main__':
    unittest.main()
