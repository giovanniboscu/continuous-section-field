"""Tests for the OpenSees native-stress export contract without an installed solver."""
from pathlib import Path
import ast
import unittest
import numpy as np

SOURCE = Path(__file__).with_name('run_opensees_csf.py')
tree = ast.parse(SOURCE.read_text(encoding='utf-8'))
node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'capture_native_stdbrick_stresses')
namespace = {'np': np}
exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])), str(SOURCE), 'exec'), namespace)
reader = namespace['capture_native_stdbrick_stresses']

class Stub:
    def __init__(self, invalid=None):
        self.calls = []
        self.invalid = invalid
    def eleResponse(self, elem, response):
        self.calls.append((elem, response))
        if elem == self.invalid:
            return [1., 2.]
        return (np.arange(48, dtype=float) + elem * 100).tolist()

class StressTests(unittest.TestCase):
    def test_collects_all_eight_points_six_components(self):
        stub = Stub()
        out = reader(stub, 3)
        self.assertEqual(out.shape, (3,8,6))
        self.assertEqual(stub.calls, [(1,'stresses'), (2,'stresses'), (3,'stresses')])
        np.testing.assert_array_equal(out[1,0], np.arange(6)+200.)
        np.testing.assert_array_equal(out[2,7], np.arange(42,48)+300.)
    def test_rejects_missing_native_stress(self):
        with self.assertRaisesRegex(RuntimeError, 'expected 48'):
            reader(Stub(invalid=2), 2)
    def test_nonfinite_native_stress_is_rejected(self):
        class Nonfinite(Stub):
            def eleResponse(self, elem, response):
                arr = super().eleResponse(elem, response)
                arr[3] = float('nan')
                return arr
        with self.assertRaisesRegex(RuntimeError, 'expected 48'):
            reader(Nonfinite(), 1)

if __name__ == '__main__':
    unittest.main()
