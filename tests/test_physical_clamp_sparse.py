from types import SimpleNamespace

import numpy as np
from scipy.sparse import issparse

from csf.cuf.adapters.problem.constraints.physical_start_section_clamp import (
    PhysicalStartSectionClamp,
    _full_rank_trace_probe,
)


class Section:

    def number_of_domains(self, x):
        return 1

    def domain(self, x, k):
        return SimpleNamespace(
            vertices=[
                [0., 0.],
                [1., 0.],
                [1., 1.],
                [0., 1.],
            ],
            excluded_vertices=(),
        )


class Basis:

    size = 2

    def __init__(self, dependent=False):
        self.dependent = dependent

    def value(self, tau, y, z, *, x=None):
        if tau == 1 or self.dependent:
            return 1.
        return y


class Layout:

    total_dofs = 15

    def active_terms(self, node):
        return (1, 2)

    def index(self, *, node, tau, component):
        assert node == 0
        return (
            (4, 8, 12),
            (1, 7, 10),
        )[tau-1][component]


def build_constraints(basis):

    clamp = PhysicalStartSectionClamp(location="start")

    clamp.bind_section_context(
        section_provider=Section(),
        x0=0.,
        x1=1.,
    )

    return clamp.build_constraints(
        assembled=SimpleNamespace(dof_layout=Layout()),
        mesh=None,
        basis=basis,
        longitudinal_integrator=None,
    )


def test_full_rank_probe():
    condition = _full_rank_trace_probe(
        Basis(), Section(), 0., (1, 2)
    )

    assert condition is not None
    assert np.isfinite(condition)


def test_dependent_rank_probe():
    assert _full_rank_trace_probe(
        Basis(dependent=True), Section(), 0., (1, 2)
    ) is None


def test_direct_sparse_clamp(capsys):
    result = build_constraints(Basis())

    assert issparse(result.matrix)
    assert result.matrix.shape == (6, 15)
    assert result.matrix.nnz == 6

    expected = np.zeros((6, 15))
    expected[np.arange(6), [4, 8, 12, 1, 7, 10]] = 1.

    np.testing.assert_array_equal(
        result.matrix.toarray(), expected
    )

    np.testing.assert_array_equal(
        result.rhs, np.zeros(6)
    )

    assert "direct-unit-constraints" in capsys.readouterr().out


def test_dependent_basis_fallback():
    result = build_constraints(Basis(dependent=True))

    assert result.matrix.shape == (3, 15)
    assert np.linalg.matrix_rank(result.matrix) == 3


def test_probe_memory_guard():

    class LargeSection(Section):
        def number_of_domains(self, x):
            return 10000000

    assert _full_rank_trace_probe(
        Basis(), LargeSection(), 0., (1, 2)
    ) is None
