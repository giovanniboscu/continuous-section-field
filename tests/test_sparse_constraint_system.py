from types import SimpleNamespace

import numpy as np
import pytest

from scipy.sparse import csr_matrix, coo_matrix, csr_array

from csf.cuf.problem.point_bc import LinearConstraintSystem
from csf.cuf.solver.linear_constraint import LinearConstraintAugmenter


def make_system():
    return SimpleNamespace(
        stiffness=csr_matrix([
            [4., 1., 0.],
            [1., 5., 2.],
            [0., 2., 6.],
        ]),
        load=np.array([1., 2., 3.]),
        dof_layout=SimpleNamespace(total_dofs=3),
    )


def augment(matrix, rhs):
    return LinearConstraintAugmenter().apply(
        system=make_system(),
        constraints=LinearConstraintSystem(
            matrix=matrix,
            rhs=np.asarray(rhs, dtype=float),
            constraints=(None,) * len(rhs),
        ),
    )


@pytest.mark.parametrize(
    "converter",
    [np.asarray, csr_matrix, coo_matrix, csr_array],
)
def test_identical_augmented_system(converter):
    A = np.array([
        [1., 0., 2.],
        [0., 3., 0.],
    ])

    b = np.array([4., 5.])

    reference = augment(A, b)
    candidate = augment(converter(A), b)

    np.testing.assert_array_equal(
        reference.matrix.toarray(),
        candidate.matrix.toarray(),
    )

    np.testing.assert_array_equal(
        reference.rhs,
        candidate.rhs,
    )

    assert candidate.primal_size == 3
    assert candidate.constraint_count == 2


def test_duplicate_sparse_entries():
    A = csr_matrix(
        (
            np.array([1., 2.]),
            np.array([0, 0]),
            np.array([0, 2]),
        ),
        shape=(1, 3),
    )

    reference = augment(
        np.array([[3., 0., 0.]]), [0.]
    )

    candidate = augment(A, [0.])

    np.testing.assert_array_equal(
        candidate.matrix.toarray(),
        reference.matrix.toarray(),
    )

    assert A.nnz == 2


@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf])
def test_nonfinite_sparse_values(value):
    with pytest.raises(ValueError, match="non-finite"):
        augment(
            csr_matrix([[value, 0., 0.]]),
            [0.],
        )


def test_empty_constraints():
    result = augment(csr_matrix((0, 3)), [])

    np.testing.assert_array_equal(
        result.matrix.toarray(),
        make_system().stiffness.toarray(),
    )

    assert result.constraint_count == 0


def test_wrong_constraint_width():
    with pytest.raises(ValueError, match="width"):
        augment(csr_matrix((1, 4)), [0.])
