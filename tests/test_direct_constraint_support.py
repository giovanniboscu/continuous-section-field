"""Tests for structural direct-elimination candidate recognition."""

import unittest

import numpy as np
from scipy.sparse import csr_matrix

from csf.cuf.solver.constraint_elimination import analyze_direct_constraint_support


class DirectConstraintSupportTests(unittest.TestCase):
    def test_noncontiguous_active_columns(self):
        matrix = csr_matrix([[2., 0., 3., 0.], [1., 0., 4., 0.]])
        candidate, reason = analyze_direct_constraint_support(matrix)
        self.assertEqual(reason, "candidate")
        self.assertIsNotNone(candidate)
        np.testing.assert_array_equal(candidate.columns, [0, 2])
        np.testing.assert_array_equal(candidate.block.toarray(), [[2., 3.], [1., 4.]])

    def test_exact_zeros_and_cancelling_duplicates(self):
        matrix = csr_matrix(
            ([1., 0., 2., -2., 3.], [0, 1, 3, 3, 2], [0, 4, 5]),
            shape=(2, 4),
        )
        original = (matrix.data.copy(), matrix.indices.copy(), matrix.indptr.copy())
        candidate, reason = analyze_direct_constraint_support(matrix)
        self.assertEqual(reason, "candidate")
        np.testing.assert_array_equal(candidate.columns, [0, 2])
        np.testing.assert_array_equal(candidate.block.toarray(), [[1., 0.], [0., 3.]])
        for before, after in zip(original, (matrix.data, matrix.indices, matrix.indptr)):
            np.testing.assert_array_equal(before, after)

    def test_tiny_nonzero_is_not_discarded(self):
        matrix = csr_matrix([[1., 1e-100, 0.], [0., 0., 1.]])
        candidate, reason = analyze_direct_constraint_support(matrix)
        self.assertIsNone(candidate)
        self.assertEqual(reason, "active-column-count-differs-from-constraint-count")

    def test_too_few_active_columns(self):
        candidate, reason = analyze_direct_constraint_support(csr_matrix([[1., 0.], [2., 0.]]))
        self.assertIsNone(candidate)
        self.assertEqual(reason, "active-column-count-differs-from-constraint-count")

    def test_structural_rank_deficiency(self):
        matrix = csr_matrix([[1., 0., 0.], [1., 0., 0.], [0., 1., 1.]])
        candidate, reason = analyze_direct_constraint_support(matrix)
        self.assertIsNone(candidate)
        self.assertEqual(reason, "structurally-rank-deficient-constraint-block")

    def test_numerical_dependence_requires_later_check(self):
        matrix = csr_matrix([[1., 2.], [2., 4.]])
        candidate, reason = analyze_direct_constraint_support(matrix)
        self.assertIsNotNone(candidate)
        self.assertEqual(reason, "candidate")

    def test_no_constraints(self):
        candidate, reason = analyze_direct_constraint_support(csr_matrix((0, 5)))
        self.assertIsNone(candidate)
        self.assertEqual(reason, "no-constraints")

    def test_nonfinite_values(self):
        with self.assertRaises(ValueError):
            analyze_direct_constraint_support(csr_matrix([[np.nan]]))


if __name__ == "__main__":
    unittest.main()
