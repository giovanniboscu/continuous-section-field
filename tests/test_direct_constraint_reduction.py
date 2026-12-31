"""Tests for memory-bounded formation of the reduced equilibrium system."""

import unittest
from unittest.mock import patch

import numpy as np
from scipy.sparse import bmat, csr_matrix

from csf.cuf.solver.constraint_elimination import (
    analyze_direct_constraint_support,
    build_direct_reduced_system,
    factor_direct_constraint_support,
)


class DirectConstraintReductionTests(unittest.TestCase):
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
        return M, rhs, n, support, factor

    def reduce(self, prepared, budget=64 * 1024**2):
        M, rhs, n, support, factor = prepared
        return build_direct_reduced_system(
            M, rhs, primal_size=n, support=support, factor=factor,
            available_memory_bytes=budget,
        )

    def example(self, b):
        K = np.array([
            [10., 2., 1., 3., 0.],
            [2., 9., 4., 1., 1.],
            [1., 4., 12., 1., 2.],
            [3., 1., 1., 11., 0.],
            [0., 1., 2., 0., 8.],
        ])
        A = np.array([[2., 0., 3., 0., 0.], [1., 0., 4., 0., 0.]])
        f = np.array([3., 4., 5., 6., 7.])
        return K, A, f, np.asarray(b, dtype=float)

    def test_homogeneous_noncontiguous_constraints(self):
        K, A, f, b = self.example([0., 0.])
        reduced, reason = self.reduce(self.prepare(K, A, f, b))
        self.assertEqual(reason, "reduced")
        free = [1, 3, 4]
        np.testing.assert_array_equal(reduced.free_columns, free)
        np.testing.assert_array_equal(reduced.constrained_columns, [0, 2])
        np.testing.assert_array_equal(reduced.matrix.toarray(), K[np.ix_(free, free)])
        np.testing.assert_array_equal(reduced.rhs, f[free])
        np.testing.assert_array_equal(reduced.prescribed, [0., 0.])

    def test_nonhomogeneous_constraints(self):
        K, A, f, b = self.example([3., 5.])
        reduced, reason = self.reduce(self.prepare(K, A, f, b))
        self.assertEqual(reason, "reduced")
        c, free = [0, 2], [1, 3, 4]
        qc = np.linalg.solve(A[:, c], b)
        np.testing.assert_allclose(reduced.prescribed, qc, rtol=1e-12, atol=1e-13)
        np.testing.assert_allclose(
            reduced.rhs, f[free] - K[np.ix_(free, c)] @ qc, rtol=1e-12, atol=1e-13
        )

    def test_multiple_chunks_empty_rows_and_no_mutation(self):
        K, A, f, b = self.example([1., 2.])
        K[3, :] = 0.
        K[:, 3] = 0.
        prepared = self.prepare(K, A, f, b)
        M, rhs, *_ = prepared
        before = (M.data.copy(), M.indices.copy(), M.indptr.copy(), rhs.copy())
        with patch("csf.cuf.solver.constraint_elimination._REDUCTION_CHUNK_ENTRIES", 3):
            reduced, reason = self.reduce(prepared)
        self.assertEqual(reason, "reduced")
        free = [1, 3, 4]
        np.testing.assert_array_equal(reduced.matrix.toarray(), K[np.ix_(free, free)])
        for old, new in zip(before, (M.data, M.indices, M.indptr, rhs)):
            np.testing.assert_array_equal(old, new)

    def test_stored_zeros_and_duplicates_preserved(self):
        K, A, f, b = self.example([0., 0.])
        M, rhs, n, support, factor = self.prepare(K, A, f, b)
        # Add an unsorted cancelling pair and a stored zero to free row 1.
        position = int(M.indptr[2])
        pointers = M.indptr.copy()
        pointers[2:] += 3
        M = csr_matrix(
            (
                np.insert(M.data, position, [7., -7., 0.]),
                np.insert(M.indices, position, [4, 4, 3]),
                pointers,
            ),
            shape=M.shape,
        )
        with patch("csf.cuf.solver.constraint_elimination._REDUCTION_CHUNK_ENTRIES", 3):
            reduced, reason = self.reduce((M, rhs, n, support, factor))
        self.assertEqual(reason, "reduced")
        free = [1, 3, 4]
        np.testing.assert_array_equal(reduced.matrix.toarray(), K[np.ix_(free, free)])
        self.assertEqual(reduced.matrix.nnz, np.count_nonzero(K[np.ix_(free, free)]) + 3)
        row_end = reduced.matrix.indptr[1]
        np.testing.assert_array_equal(reduced.matrix.data[row_end - 3:row_end], [7., -7., 0.])

    def test_fully_constrained_system(self):
        K = np.array([[3., 1.], [1., 2.]])
        A = np.array([[0., 1.], [2., 0.]])
        reduced, reason = self.reduce(self.prepare(K, A, [1., 2.], [4., 6.]))
        self.assertEqual(reason, "reduced")
        self.assertEqual(reduced.matrix.shape, (0, 0))
        self.assertEqual(reduced.rhs.size, 0)
        np.testing.assert_array_equal(reduced.prescribed, [3., 4.])

    def test_no_memory_for_workspace(self):
        reduced, reason = self.reduce(self.prepare(*self.example([0., 0.])), budget=0)
        self.assertIsNone(reduced)
        self.assertEqual(reason, "reduced-system-workspace-memory-budget")

    def test_no_memory_for_output(self):
        prepared = self.prepare(*self.example([0., 0.]))
        M, _, n, *_ = prepared
        workspace = 128 * (M.shape[0] + 1) + 64 * int(M.indptr[n])
        reduced, reason = self.reduce(prepared, budget=workspace)
        self.assertIsNone(reduced)
        self.assertEqual(reason, "reduced-system-output-memory-budget")

    def test_random_sparse_reduction(self):
        rng = np.random.default_rng(42)
        for _ in range(20):
            n, m = 13, 4
            c = np.sort(rng.choice(n, m, replace=False))
            free = np.setdiff1d(np.arange(n), c)
            K = rng.normal(size=(n, n))
            K[rng.random(size=K.shape) < 0.6] = 0.
            A = np.zeros((m, n))
            A[:, c] = rng.normal(size=(m, m)) + 6 * np.eye(m)
            f, b = rng.normal(size=n), rng.normal(size=m)
            with patch("csf.cuf.solver.constraint_elimination._REDUCTION_CHUNK_ENTRIES", 7):
                reduced, reason = self.reduce(self.prepare(K, A, f, b))
            self.assertEqual(reason, "reduced")
            np.testing.assert_array_equal(reduced.free_columns, free)
            np.testing.assert_array_equal(reduced.matrix.toarray(), K[np.ix_(free, free)])
            np.testing.assert_allclose(
                reduced.rhs, f[free] - K[np.ix_(free, c)] @ np.linalg.solve(A[:, c], b),
                rtol=1e-12, atol=1e-12,
            )


if __name__ == "__main__":
    unittest.main()
