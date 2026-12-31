import pytest

from csf.cuf.core.basis import MaclaurinCUFBasis
from csf.cuf.expansions.nodal_te_le9 import NodalBasis


class CompiledProbe:
    size = 3

    def __init__(self, offset=0):
        self.offset = offset
        self.compilations = []
        self.evaluations = []

    def value(self, tau, y, z, *, x=None):
        return self.offset + tau * y + z

    def derivative(self, tau, direction, y, z, *, x=None):
        return {
            "x": 0.0,
            "y": float(tau),
            "z": 1.0,
        }[direction]

    def compile_factors(self, keys):
        keys = tuple(keys)
        self.compilations.append(keys)

        def evaluate(y, z, *, x=None):
            self.evaluations.append((y, z, x))
            return tuple(
                self.value(t, y, z)
                if d is None
                else self.derivative(t, d, y, z)
                for t, d in keys
            )

        return evaluate


def scalar_reference(basis, keys, y, z):
    return tuple(
        basis.value(t, y, z)
        if d is None
        else basis.derivative(t, d, y, z)
        for t, d in keys
    )


def test_mixed_groups_order_and_duplicates():
    scalar = MaclaurinCUFBasis(2)
    grouped = CompiledProbe()

    basis = NodalBasis(
        ("TE", "LE9", "TE"),
        {"TE": scalar, "LE9": grouped},
        2,
    )

    n = scalar.size

    keys = (
        (n + 2, "y"),
        (1, None),
        (n + 1, None),
        (3, "z"),
        (n + 2, "y"),
        (n + 3, "z"),
    )

    evaluate = basis.compile_factors(keys)

    assert evaluate(0.2, 0.3, x=0.5) == scalar_reference(
        basis, keys, 0.2, 0.3
    )

    assert grouped.compilations == [
        ((2, "y"), (1, None), (2, "y"), (3, "z"))
    ]


def test_cache_reuses_transverse_point():
    grouped = CompiledProbe()
    basis = NodalBasis(
        ("LE9",), {"LE9": grouped}, 2
    )

    evaluate = basis.compile_factors(((1, None), (2, "y")))

    first = evaluate(0.2, 0.3, x=0.0)
    second = evaluate(0.2, 0.3, x=0.8)

    assert first == second
    assert len(grouped.evaluations) == 1

    evaluate(0.3, 0.4, x=0.8)

    assert len(grouped.evaluations) == 2


def test_longitudinal_selector_preserves_scalar_path():
    grouped = CompiledProbe()
    basis = NodalBasis(
        ("LE9",), {"LE9": grouped}, 2
    )

    keys = ((1, None), (2, "x"))
    evaluate = basis.compile_factors(keys)

    assert evaluate(0.2, 0.3, x=0.5) == scalar_reference(
        basis, keys, 0.2, 0.3
    )

    assert grouped.compilations == []


def test_distinct_base_instances():
    first = CompiledProbe(offset=10)
    second = CompiledProbe(offset=20)

    basis = NodalBasis(
        ("TE", "LE9"),
        {"TE": first, "LE9": second},
        2,
    )

    keys = ((4, None), (1, None), (6, "y"), (2, None))
    evaluate = basis.compile_factors(keys)

    assert evaluate(0.2, 0.3, x=0.5) == scalar_reference(
        basis, keys, 0.2, 0.3
    )

    assert len(first.compilations) == 1
    assert len(second.compilations) == 1


def test_empty_request():
    basis = NodalBasis(
        ("TE",), {"TE": MaclaurinCUFBasis(2)}, 2
    )

    evaluate = basis.compile_factors(())
    assert evaluate(0.2, 0.3, x=0.5) == ()


def test_invalid_index():
    basis = NodalBasis(
        ("TE",), {"TE": MaclaurinCUFBasis(2)}, 2
    )

    with pytest.raises(IndexError):
        basis.compile_factors(((basis.size + 1, None),))
