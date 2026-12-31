"""Tests for progressive reduced solves, reactions and original diagnostics."""

import contextlib
import io
import unittest
from unittest.mock import patch

import numpy as np
from scipy.sparse import bmat, csr_matrix
from scipy.sparse.linalg import spsolve

from csf.cuf.solver.constraint_elimination import (
    analyze_direct_constraint_support,
    build_direct_reduced_system,
    diagnose_direct_solution,
    factor_direct_constraint_support,
    solve_direct_reduced_many,
)


class DirectConstraintSolutionTests(unittest.TestCase):
    def prepare(self, K, A, f, b):
        K, A = csr_matrix(K), csr_matrix(A)
        n, m = K.shape[0], A.shape[0]
        M = bmat([[K, A.T], [A, csr_matrix((m, m))]], format="csr")
        rhs = np.concatenate((f, b)).astype(float)
        support, reason = analyze_direct_constraint_support(A)
        self.assertEqual(reason, "candidate")
        factor, reason = factor_direct_constraint_support(
            support, available_memory_bytes=64 * 1024**2
        )
        self.assertEqual(reason, "factorized")
        reduced, reason = build_direct_reduced_system(
            M, rhs, primal_size=n, support=support, factor=factor,
            available_memory_bytes=64 * 1024**2,
        )
        self.assertEqual(reason, "reduced")
        return M, rhs, reduced, factor

    def example(self, b=(0., 0.)):
        K = np.array([
            [10., 2., 1., 3., 0.],
            [2., 9., 4., 1., 1.],
            [1., 4., 12., 1., 2.],
            [3., 1., 1., 0.5, 0.],
            [0., 1., 2., 0., 8.],
        ])
        A = np.array([[2., 0., 3., 0., 0.], [1., 0., 4., 0., 0.]])
        return self.prepare(K, A, [3., 4., 5., 6., 7.], b)

    def run_sweep(self, prepared, iterations=(1,), backend=spsolve):
        with contextlib.redirect_stdout(io.StringIO()):
            return list(solve_direct_reduced_many(
                *prepared, equilibration_iterations=iterations, solve_linear=backend
            ))

    def test_homogeneous_solution_and_reactions(self):
        prepared = self.example()
        M, rhs, reduced, _ = prepared
        before = M.copy()
        before_rhs = rhs.copy()
        before_reduced_rhs = reduced.rhs.copy()
        [(iteration, solution)] = self.run_sweep(prepared)
        self.assertEqual(iteration, 1)
        np.testing.assert_allclose(solution, np.linalg.solve(M.toarray(), rhs),
                                   rtol=1e-12, atol=1e-12)
        np.testing.assert_array_equal(M.data, before.data)
        np.testing.assert_array_equal(M.indices, before.indices)
        np.testing.assert_array_equal(M.indptr, before.indptr)
        np.testing.assert_array_equal(rhs, before_rhs)
        np.testing.assert_array_equal(reduced.rhs, before_reduced_rhs)
        np.testing.assert_array_equal(solution[reduced.constrained_columns], [0., 0.])

    def test_nonhomogeneous_solution_and_reactions(self):
        prepared = self.example((3., 5.))
        M, rhs, reduced, _ = prepared
        [(iteration, solution)] = self.run_sweep(prepared, (3,))
        self.assertEqual(iteration, 3)
        np.testing.assert_allclose(solution, np.linalg.solve(M.toarray(), rhs),
                                   rtol=1e-12, atol=1e-12)
        d = diagnose_direct_solution(M, rhs, solution, reduced)
        self.assertLess(d.free_equilibrium_abs_inf, 1e-11)
        self.assertLess(d.constrained_equilibrium_abs_inf, 1e-11)
        self.assertLess(d.constraint_abs_inf, 1e-11)

    def test_genuine_progressive_equilibration(self):
        prepared = self.example((1., 2.))
        M, rhs, reduced, _ = prepared
        original_K = reduced.matrix.toarray().copy()
        original_b = reduced.rhs.copy()
        calls = []

        def backend(K, b):
            calls.append((K.toarray().copy(), b.copy()))
            return spsolve(K, b)

        with patch("csf.cuf.solver.constraint_elimination._REDUCTION_CHUNK_ENTRIES", 3):
            results = self.run_sweep(prepared, (0, 1, 3), backend)
        self.assertEqual([it for it, _ in results], [0, 1, 3])
        self.assertEqual(len(calls), 3)
        expected_K = original_K
        expected_b = original_b
        previous = 0
        for (iteration, solution), (K, b) in zip(results, calls):
            for _ in range(previous, iteration):
                row_max = np.max(np.abs(expected_K), axis=1)
                step = np.ones_like(row_max)
                step[row_max > 0] = 1. / np.sqrt(row_max[row_max > 0])
                expected_K = step[:, None] * expected_K * step[None, :]
                expected_b = step * expected_b
            previous = iteration
            np.testing.assert_allclose(K, expected_K, rtol=1e-14, atol=1e-14)
            np.testing.assert_allclose(b, expected_b, rtol=1e-14, atol=1e-14)
            np.testing.assert_allclose(solution, np.linalg.solve(M.toarray(), rhs),
                                       rtol=1e-12, atol=1e-12)
        self.assertFalse(np.array_equal(calls[0][0], calls[1][0]))

    def test_fully_constrained_no_backend(self):
        prepared = self.prepare([[3., 1.], [1., 2.]], [[0., 1.], [2., 0.]],
                                [1., 2.], [4., 6.])

        def backend(*args):
            raise AssertionError("there are no free equations")

        results = self.run_sweep(prepared, (1, 3), backend)
        self.assertEqual([it for it, _ in results], [1, 3])
        M, rhs, *_ = prepared
        for _, solution in results:
            np.testing.assert_allclose(solution, np.linalg.solve(M.toarray(), rhs))

    def test_indefinite_reduced_stiffness(self):
        prepared = self.prepare([[3., 1., 0.], [1., 0., 2.], [0., 2., 0.]],
                                [[1., 0., 0.]], [2., -1., 3.], [0.])
        M, rhs, *_ = prepared
        [(_, solution)] = self.run_sweep(prepared, (2,))
        np.testing.assert_allclose(solution, np.linalg.solve(M.toarray(), rhs))

    def test_failed_iteration_continues(self):
        prepared = self.example()
        calls = 0

        def backend(K, b):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise RuntimeError("test solve failure")
            return spsolve(K, b)

        results = self.run_sweep(prepared, (0, 2), backend)
        self.assertEqual([it for it, _ in results], [2])
        self.assertEqual(calls, 2)

    def test_singular_reduced_system(self):
        prepared = self.prepare([[1., 0.], [0., 0.]], [[1., 0.]], [0., 1.], [0.])
        with self.assertRaisesRegex(RuntimeError, "all requested reduced"):
            self.run_sweep(prepared, (0, 1))

    def test_original_diagnostics_match_dense(self):
        prepared = self.example((1., 2.))
        M, rhs, reduced, _ = prepared
        [(_, solution)] = self.run_sweep(prepared)
        solution = solution.copy()
        solution[reduced.free_columns[0]] += 0.01
        solution[reduced.constrained_columns[0]] += 0.02
        with patch("csf.cuf.solver.constraint_elimination._REDUCTION_CHUNK_ENTRIES", 3):
            d = diagnose_direct_solution(M, rhs, solution, reduced)
        absolute = np.abs(M.toarray() @ solution - rhs)
        scale = np.abs(M.toarray()) @ np.abs(solution) + np.abs(rhs)
        relative = np.divide(absolute, scale, out=np.zeros_like(scale), where=scale > 0)
        free, c = reduced.free_columns, reduced.constrained_columns
        n = len(free) + len(c)
        expected = [max(absolute[free]), max(absolute[c]), max(absolute[n:]),
                    max(relative[free]), max(relative[c]), max(relative[n:])]
        np.testing.assert_allclose(
            [d.free_equilibrium_abs_inf, d.constrained_equilibrium_abs_inf,
             d.constraint_abs_inf, d.free_equilibrium_backward_error,
             d.constrained_equilibrium_backward_error, d.constraint_backward_error],
            expected, rtol=1e-12, atol=1e-13,
        )


if __name__ == "__main__":
    unittest.main()
