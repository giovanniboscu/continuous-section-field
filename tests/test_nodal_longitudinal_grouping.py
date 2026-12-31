from types import SimpleNamespace

import numpy as np
import pytest

from csf.cuf.solver.element import CUFElementMatrixBuilder
from test_sectional_matrix_reuse import provider


KEY = (0, 0)
FAMILIES = ((None, None, 1, 1),)
BLOCKS = (((0, 0), ((0, KEY),)),)
TERMS = ((1, 3), (2,))

group = CUFElementMatrixBuilder._group_reused_sectional_products


class SequenceSectional:

    def __init__(self, matrices):
        self.matrices = matrices

    def J_matrices(self, x, families):
        return self.matrices[int(x)]


def longitudinal_data(count):
    return tuple(
        (float(i), {KEY: np.ones((2, 2))}, 1.0)
        for i in range(count)
    )


def test_identical_matrices_are_grouped():
    a = np.eye(3)
    p = SequenceSectional([(a, None)] * 5)

    data = longitudinal_data(5)

    groups = list(group(p, FAMILIES, data, (KEY,)))

    assert len(groups) == 1
    assert groups[0][0][0] is a
    assert groups[0][0][1] is None

    np.testing.assert_array_equal(
        groups[0][1][KEY],
        np.full((2, 2), 5.0),
    )

    for _, products, _ in data:
        np.testing.assert_array_equal(
            products[KEY], np.ones((2, 2))
        )


def test_equal_but_distinct_matrices_not_grouped():
    a = np.eye(3)
    b = a.copy()

    p = SequenceSectional([(a,), (b,)])

    groups = list(group(
        p, FAMILIES, longitudinal_data(2), (KEY,)
    ))

    assert len(groups) == 2


def test_only_consecutive_groups_are_combined():
    a = np.eye(3)
    b = 2.0 * a

    p = SequenceSectional([
        (a,), (a,), (b,), (a,)
    ])

    groups = list(group(
        p, FAMILIES, longitudinal_data(4), (KEY,)
    ))

    assert len(groups) == 3

    assert groups[0][0][0] is a
    assert groups[1][0][0] is b
    assert groups[2][0][0] is a

    assert groups[0][1][KEY][0, 0] == 2.0
    assert groups[1][1][KEY][0, 0] == 1.0
    assert groups[2][1][KEY][0, 0] == 1.0


def test_overflow_prevents_grouping():
    a = np.eye(3)
    p = SequenceSectional([(a,), (a,)])

    weights = np.full(
        (2, 2), np.finfo(float).max
    )

    data = (
        (0.0, {KEY: weights}, 1.0),
        (1.0, {KEY: weights}, 1.0),
    )

    groups = list(group(
        p, FAMILIES, data, (KEY,)
    ))

    assert len(groups) == 2

    assert all(
        np.all(np.isfinite(w[KEY]))
        for _, w in groups
    )


def test_empty_longitudinal_data():
    assert list(group(
        SequenceSectional([]), FAMILIES, (), (KEY,)
    )) == []


def make_builder(sectional, data):
    builder = object.__new__(CUFElementMatrixBuilder)

    builder.nucleus = SimpleNamespace(
        sectional_coefficients=sectional
    )

    builder.correctionMITC = False
    builder.verifyMITCAssembly = False

    builder._term_template = (
        lambda tau, s: ((FAMILIES, BLOCKS), None)
    )

    builder._longitudinal_product_data = (
        lambda element: data
    )

    return builder


def expected_blocks(matrices, data):
    result = {}
    indices = [
        np.asarray(row) - 1
        for row in TERMS
    ]

    for a, left in enumerate(indices):
        for b, right in enumerate(indices):
            block = np.zeros((
                3 * len(left),
                3 * len(right),
            ))

            for matrix, (_, products, scale) in zip(
                matrices, data
            ):
                block[::3, ::3] += (
                    scale * products[KEY][a, b]
                    * matrix[np.ix_(left, right)]
                )

            result[a, b] = block

    return result


def test_custom_provider_with_mutable_buffer():
    class MutableSectional:

        def __init__(self):
            self.buffer = np.empty((3, 3))

        def J_matrices(self, x, families):
            self.buffer[:] = x + 1.0
            return (self.buffer,)

    data = longitudinal_data(2)
    builder = make_builder(MutableSectional(), data)

    element = SimpleNamespace(local_size=2, index=0)

    actual = builder.nodal_blocks(element, TERMS)

    expected = expected_blocks(
        [np.ones((3, 3)), np.full((3, 3), 2.0)],
        data,
    )

    for key in expected:
        np.testing.assert_array_equal(
            actual[key], expected[key]
        )


@pytest.mark.parametrize(
    "mode, expected_groups",
    [("constant", 1), ("material", 2)],
)
def test_standard_provider_assembly(mode, expected_groups):
    sectional = provider(mode)
    reference = provider(mode)

    data = (
        (0.25, {KEY: np.ones((2, 2))}, 0.3),
        (0.75, {KEY: np.full((2, 2), 1.3)}, 0.7),
    )

    builder = make_builder(sectional, data)
    element = SimpleNamespace(local_size=2, index=0)

    groups = []

    def observed(*args):
        for item in group(*args):
            groups.append(item)
            yield item

    builder._group_reused_sectional_products = observed

    actual = builder.nodal_blocks(element, TERMS)

    matrices = []

    for x, _, _ in data:
        key = (x, *FAMILIES[0])

        reference._compute_J_matrix_families(
            x=x, family_keys=(key,)
        )

        matrices.append(
            reference._J_matrix_family_cache[key]
        )

    expected = expected_blocks(matrices, data)

    assert len(groups) == expected_groups

    for key in expected:
        np.testing.assert_allclose(
            actual[key], expected[key],
            rtol=1e-14, atol=1e-14,
        )
