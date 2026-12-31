"""Numerical tests for direct constraint factorization and reuse."""

import unittest
from unittest.mock import patch

import numpy as np
from scipy.sparse import csr_matrix

from csf.cuf.solver.constraint_elimination import (
    analyze_direct_constraint_support,
    factor_direct_constraint_support,
)


class DirectConstraintFactorizationTests(unittest.TestCase):
    def factor(self, matrix, available=64 * 1024**2):
        candidate, reason = analyze_direct_constraint_support(csr_matrix(matrix))
        self.assertEqual(reason, "candidate")
        self.assertIsNotNone(candidate)
        return factor_direct_constraint_support(candidate, available_memory_bytes=available)

    def test_solve_and_transpose(self):
        matrix = np.array([[2., 3.], [1., 4.]])
        factor, reason = self.factor(matrix)
        self.assertEqual(reason, "factorized")
        rhs = np.array([3., 5.])
        np.testing.assert_allclose(
            factor.solve(rhs), np.linalg.solve(matrix, rhs), rtol=1e-12, atol=1e-13
        )
        np.testing.assert_allclose(
            factor.solve(rhs, transpose=True), np.linalg.solve(matrix.T, rhs),
            rtol=1e-12, atol=1e-13,
        )
        self.assertAlmostEqual(factor.condition_number_2, np.linalg.cond(matrix))
        np.testing.assert_array_equal(factor.solve(np.zeros(2)), np.zeros(2))

    def test_independent_permuted_blocks(self):
        matrix = np.array([
            [2., 3., 0., 0., 0.],
            [1., 4., 0., 0., 0.],
            [0., 0., 1., 2., 0.],
            [0., 0., 3., 4., 0.],
            [0., 0., 0., 0., -5.],
        ])
        matrix = matrix[[4, 1, 3, 0, 2], :][:, [2, 0, 4, 3, 1]]
        factor, reason = self.factor(matrix)
        self.assertEqual(reason, "factorized")
        self.assertEqual(len(factor.dense_blocks), 2)
        self.assertEqual(factor.scalar_values.size, 1)
        rhs = np.arange(1., 6.)
        np.testing.assert_allclose(
            factor.solve(rhs), np.linalg.solve(matrix, rhs), rtol=1e-12, atol=1e-13
        )
        np.testing.assert_allclose(
            factor.solve(rhs, transpose=True), np.linalg.solve(matrix.T, rhs),
            rtol=1e-12, atol=1e-13,
        )
        self.assertAlmostEqual(factor.condition_number_2, np.linalg.cond(matrix))

    def test_permutation_diagonal_does_not_build_graph(self):
        matrix = np.array([[0., 3., 0.], [0., 0., -4.], [2., 0., 0.]])
        with patch(
            "csf.cuf.solver.constraint_elimination._constraint_components",
            side_effect=AssertionError("permutation path should not build graph"),
        ):
            factor, reason = self.factor(matrix, available=None)
        self.assertEqual(reason, "factorized")
        rhs = np.array([2., 4., 6.])
        np.testing.assert_allclose(
            factor.solve(rhs), np.linalg.solve(matrix, rhs), rtol=1e-12, atol=1e-13
        )
        np.testing.assert_allclose(
            factor.solve(rhs, transpose=True), np.linalg.solve(matrix.T, rhs),
            rtol=1e-12, atol=1e-13,
        )
        self.assertAlmostEqual(factor.condition_number_2, 2.)

    def test_numerically_singular(self):
        factor, reason = self.factor(np.array([[1., 2.], [2., 4.]]))
        self.assertIsNone(factor)
        self.assertEqual(reason, "numerically-singular-or-ill-conditioned-constraint-block")

    def test_global_condition_across_independent_blocks(self):
        factor, reason = self.factor(np.diag([1., 1e-12]))
        self.assertIsNone(factor)
        self.assertEqual(reason, "numerically-singular-or-ill-conditioned-constraint-block")

    def test_small_well_conditioned_coefficients(self):
        matrix = np.diag([1e-100, 2e-100])
        factor, reason = self.factor(matrix)
        self.assertEqual(reason, "factorized")
        np.testing.assert_allclose(factor.solve(np.array([2e-100, 6e-100])), [2., 3.])
        self.assertEqual(factor.condition_number_2, 2.)

    def test_unknown_memory_defers_nontrivial_factorization(self):
        factor, reason = self.factor(np.array([[2., 3.], [1., 4.]]), available=None)
        self.assertIsNone(factor)
        self.assertEqual(reason, "constraint-graph-memory-budget")

    def test_factorization_memory_guard(self):
        matrix = np.eye(10) + np.ones((10, 10))
        factor, reason = self.factor(matrix, available=8000)
        self.assertIsNone(factor)
        self.assertEqual(reason, "constraint-factorization-memory-budget")

    def test_rhs_validation(self):
        factor, reason = self.factor(np.eye(2))
        self.assertEqual(reason, "factorized")
        with self.assertRaises(ValueError):
            factor.solve(np.ones(3))
        with self.assertRaises(ValueError):
            factor.solve(np.array([np.nan, 1.]))

    def test_factorization_failure_is_reported(self):
        with patch(
            "csf.cuf.solver.constraint_elimination.svd",
            side_effect=np.linalg.LinAlgError("test convergence failure"),
        ):
            factor, reason = self.factor(np.array([[2., 3.], [1., 4.]]))
        self.assertIsNone(factor)
        self.assertEqual(reason, "constraint-factorization-failed")


if __name__ == "__main__":
    unittest.main()
