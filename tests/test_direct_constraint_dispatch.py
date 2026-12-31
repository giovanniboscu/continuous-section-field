"""Public solver routing and unchanged full augmented verification."""

import contextlib
import io
import unittest
from unittest.mock import patch

import numpy as np
from scipy.sparse import bmat, csr_matrix
from scipy.sparse.linalg import spsolve

from csf.cuf.solver.augmented_solver import AugmentedSparseLinearSolver
from csf.cuf.solver.linear_constraint import AugmentedLinearConstraintSystem


class DirectConstraintDispatchTests(unittest.TestCase):
    def system(self, A, b=None, *, K=None, upper=None, lower=None):
        A = csr_matrix(A, dtype=float)
        m, n = A.shape
        K = csr_matrix(4 * np.eye(n) + np.ones((n, n))) if K is None else csr_matrix(K)
        upper = A.T if upper is None else csr_matrix(upper)
        lower = csr_matrix((m, m)) if lower is None else csr_matrix(lower)
        M = bmat([[K, upper], [A, lower]], format="csr")
        rhs = np.r_[np.arange(1., n + 1.), np.zeros(m) if b is None else b]
        return AugmentedLinearConstraintSystem(M, rhs, n, m)

    def invoke(self, system, *, iterations=None, budget=64 * 1024**2, fail_call=None):
        solver = AugmentedSparseLinearSolver(equilibration_iterations=2)
        shapes = []
        checkpoint = []
        stream = io.StringIO()

        def backend(matrix, rhs):
            shapes.append(matrix.shape)
            if fail_call == len(shapes):
                raise RuntimeError("test numerical failure")
            return spsolve(matrix, rhs)

        def save(matrix, rhs):
            checkpoint.append((matrix.copy(), rhs.copy()))

        with (
            patch.object(AugmentedSparseLinearSolver, "_available_physical_memory_bytes", return_value=budget),
            patch.object(AugmentedSparseLinearSolver, "_memory_adaptive_direct_solve", side_effect=backend),
            patch.object(AugmentedSparseLinearSolver, "_write_pre_spsolve_checkpoint", side_effect=save),
            contextlib.redirect_stdout(stream),
        ):
            if iterations is None:
                results = [(2, solver.solve(system))]
            else:
                results = list(solver.solve_many(system, equilibration_iterations=iterations))

        self.assertEqual(len(checkpoint), 1)
        np.testing.assert_array_equal(checkpoint[0][0].data, system.matrix.data)
        np.testing.assert_array_equal(checkpoint[0][0].indices, system.matrix.indices)
        np.testing.assert_array_equal(checkpoint[0][0].indptr, system.matrix.indptr)
        np.testing.assert_array_equal(checkpoint[0][1], system.rhs)
        expected = np.linalg.solve(system.matrix.toarray(), system.rhs)
        for _, result in results:
            np.testing.assert_allclose(result.augmented, expected, rtol=1e-11, atol=1e-11)
            np.testing.assert_array_equal(result.primal, result.augmented[:system.primal_size])
            np.testing.assert_array_equal(result.lagrange, result.augmented[system.primal_size:])
            np.testing.assert_allclose(result.residuals, system.matrix @ result.augmented - system.rhs)
            terms = system.matrix.data * result.augmented[system.matrix.indices]
            self.assertAlmostEqual(result.equation_term_scale, np.std(terms))
        return results, shapes, stream.getvalue()

    def test_scalar_automatic_nonhomogeneous(self):
        system = self.system([[2., 0., 3., 0.], [1., 0., 4., 0.]], [3., 5.])
        results, shapes, log = self.invoke(system)
        self.assertEqual(shapes, [(2, 2)])
        self.assertEqual([it for it, _ in results], [2])
        self.assertIn("method=direct-elimination", log)
        self.assertIn("[direct-reduction-diagnostic]", log)

    def test_sweep_automatic(self):
        system = self.system([[1., 0., 0.]])
        results, shapes, log = self.invoke(system, iterations=(0, 1, 3))
        self.assertEqual(shapes, [(2, 2)] * 3)
        self.assertEqual([it for it, _ in results], [0, 1, 3])
        self.assertNotIn("method=augmented", log)

    def test_general_constraints_use_augmented_path(self):
        system = self.system([[1., 2., 0.]])
        _, shapes, log = self.invoke(system)
        self.assertEqual(shapes, [(4, 4)])
        self.assertIn("method=augmented reason=active-column-count", log)

    def test_ill_conditioned_constraints_use_augmented_path(self):
        system = self.system([[1., 0., 0.], [0., 1e-12, 0.]])
        _, shapes, log = self.invoke(system)
        self.assertEqual(shapes, [(5, 5)])
        self.assertIn("numerically-singular-or-ill-conditioned", log)

    def test_memory_guard_uses_augmented_path(self):
        system = self.system([[1., 0., 0.]])
        _, shapes, log = self.invoke(system, budget=0)
        self.assertEqual(shapes, [(4, 4)])
        self.assertIn("constraint-analysis-memory-budget", log)

    def test_failure_falls_back_without_rewriting_checkpoint(self):
        system = self.system([[1., 0., 0.]])
        results, shapes, log = self.invoke(system, fail_call=1)
        self.assertEqual(shapes, [(2, 2), (4, 4)])
        self.assertEqual([it for it, _ in results], [2])
        self.assertIn("reduced-numerical-failure", log)

    def test_partial_sweep_fallback_preserves_order(self):
        system = self.system([[1., 0., 0.]])
        results, shapes, log = self.invoke(system, iterations=(0, 1, 3), fail_call=2)
        self.assertEqual(shapes, [(2, 2), (2, 2), (4, 4), (4, 4)])
        self.assertEqual([it for it, _ in results], [0, 1, 3])
        self.assertIn("requested_iterations=1,3", log)

    def test_constraint_transpose_mismatch(self):
        system = self.system([[1., 0., 0.]], upper=[[2.], [0.], [0.]])
        _, shapes, log = self.invoke(system)
        self.assertEqual(shapes, [(4, 4)])
        self.assertIn("constraint-transpose-mismatch", log)

    def test_nonzero_multiplier_block(self):
        system = self.system([[1., 0., 0.]], lower=[[0.5]])
        _, shapes, log = self.invoke(system)
        self.assertEqual(shapes, [(4, 4)])
        self.assertIn("nonzero-multiplier-block", log)

    def test_no_constraints(self):
        system = self.system(np.empty((0, 3)))
        _, shapes, log = self.invoke(system)
        self.assertEqual(shapes, [(3, 3)])
        self.assertIn("reason=no-constraints", log)

    def test_large_chunked_equation_term_scale(self):
        # A dense-in-storage row crossing the million-entry chunk boundary.
        count = 1_000_003
        values = np.linspace(-2., 3., count)
        indices = np.zeros(count, dtype=np.int32)
        matrix = csr_matrix((values, indices, [0, count]), shape=(1, 1))
        solution = np.array([3.])
        rhs = matrix @ solution
        _, _, _, scale = AugmentedSparseLinearSolver._verification(matrix, solution, rhs)
        np.testing.assert_allclose(scale, np.std(values * 3.), rtol=1e-14)
        np.testing.assert_allclose(
            AugmentedSparseLinearSolver._original_kkt_infinity_norm(matrix),
            abs(matrix).sum(), rtol=1e-14,
        )


if __name__ == "__main__":
    unittest.main()
