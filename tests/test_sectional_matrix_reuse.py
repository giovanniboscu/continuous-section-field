from types import SimpleNamespace

import numpy as np
import pytest

from csf.cuf.core.basis import MaclaurinCUFBasis
from csf.cuf.core.sectional import SectionalCoefficientProvider
from csf.cuf.core.sectional_geometry import SectionalGeometryProvider
from csf.cuf.numerics import FixedGaussPolygonIntegrator


FAMILIES = (
    (None, None, 1, 1),
    ("y", None, 1, 1),
    (None, None, 2, 2),
)


class GeometryProbe(SectionalGeometryProvider):

    def __init__(self, mode="constant", reuse_buffers=False):
        self.mode = mode
        self.reuse_buffers = reuse_buffers

        self.buffers = (
            np.empty(2),
            np.empty(2),
            np.empty(2),
            np.empty((2, 6, 6)),
        )

    def number_of_domains(self, x):
        return 2

    def quadrature_data(self, *, x, domain_id, integrator):
        y = np.array([0.2, 0.7]) + 0.05 * domain_id
        z = np.array([0.3, 0.8])
        weights = np.array([1.0, 2.0])

        material = np.zeros((2, 6, 6))
        material[:, 0, 0] = 1.0 + domain_id

        if self.mode == "coordinate":
            y += x

        if self.mode == "weight":
            weights *= 1.0 + x

        if self.mode == "material":
            material[:, 0, 0] += x

        if self.mode == "nonmonotonic":
            material[:, 0, 0] += x * (1.0 - x)

        arrays = (y, z, weights, material)

        if self.reuse_buffers:
            for target, values in zip(self.buffers, arrays):
                target[:] = values

            y, z, weights, material = self.buffers

        return SimpleNamespace(
            y_points=y,
            z_points=z,
            weights=weights,
            constitutive_matrices=material,
            material_weight=1.0,
        )


class VariableBasis(MaclaurinCUFBasis):

    def value(self, tau, y, z, *, x=None):
        return (1.0 + float(x or 0)) * super().value(
            tau, y, z, x=x
        )

    def derivative(self, tau, direction, y, z, *, x=None):
        return (1.0 + float(x or 0)) * super().derivative(
            tau, direction, y, z, x=x
        )


def provider(mode="constant", reuse_buffers=False, basis=None):
    if basis is None:
        basis = (
            VariableBasis(2)
            if mode == "basis"
            else MaclaurinCUFBasis(2)
        )

    result = SectionalCoefficientProvider(
        geometry_provider=GeometryProbe(mode, reuse_buffers),
        basis=basis,
        integrator=FixedGaussPolygonIntegrator(order=2),
        cache_enabled=True,
    )

    result._basis_diagnostic_enabled = False
    result._run_gauss_stability_diagnostic = lambda **kw: None

    return result


def independent(sectional, x):
    keys = tuple((x, *f) for f in FAMILIES)

    sectional._compute_J_matrix_families(
        x=x, family_keys=keys
    )

    return tuple(
        sectional._J_matrix_family_cache[k]
        for k in keys
    )


def assert_equal(first, second):
    for a, b in zip(first, second):
        if a is None:
            assert b is None
        else:
            assert b is not None
            np.testing.assert_array_equal(a, b)


def test_constant_data_reused():
    p = provider()

    first = p.J_matrices(0.25, FAMILIES)
    second = p.J_matrices(0.75, FAMILIES)

    assert all(a is b for a, b in zip(first, second))
    assert first[-1] is None

    info = p.cache_info()

    assert info["J_matrix_family_integrations"] == 2
    assert info["J_matrix_family_cross_station_reuses"] == 1
    assert info["J_matrix_family_entries"] == len(FAMILIES)

    p.clear_cache()

    assert p.cache_info()["block_matrix_snapshot_bytes"] == 0
    assert p.cache_info()["J_matrix_family_entries"] == 0


@pytest.mark.parametrize(
    "mode", ["coordinate", "weight", "material", "basis"]
)
def test_variable_inputs_are_reintegrated(mode):
    p = provider(mode)
    reference = provider(mode)

    first = p.J_matrices(0.25, FAMILIES)
    second = p.J_matrices(0.75, FAMILIES)

    assert_equal(first, independent(reference, 0.25))
    assert_equal(second, independent(reference, 0.75))

    assert not np.array_equal(first[0], second[0])

    info = p.cache_info()

    assert info["J_matrix_family_integrations"] == 4
    assert info["J_matrix_family_cross_station_reuses"] == 0
    assert info["J_matrix_family_entries"] == len(FAMILIES)


def test_equal_stations_do_not_imply_global_invariance():
    p = provider("nonmonotonic")

    first = p.J_matrices(0.25, FAMILIES)
    second = p.J_matrices(0.75, FAMILIES)

    assert first[0] is second[0]

    third = p.J_matrices(0.5, FAMILIES)

    assert not np.array_equal(first[0], third[0])

    assert p.cache_info()["J_matrix_family_integrations"] == 4
    assert p.cache_info()["J_matrix_family_cross_station_reuses"] == 1


def test_snapshot_memory_limit():
    p = provider()
    p._BLOCK_INPUT_SNAPSHOT_BUDGET = 1

    first = p.J_matrices(0.25, FAMILIES)
    second = p.J_matrices(0.75, FAMILIES)

    assert_equal(first, second)

    info = p.cache_info()

    assert info["block_matrix_snapshot_bytes"] == 0
    assert info["J_matrix_family_integrations"] == 4
    assert info["J_matrix_family_entries"] == len(FAMILIES)


def test_independent_classic_entries_preserved():
    p = provider()

    independent(p, 0.0)

    p.J_matrices(0.25, FAMILIES)
    p.J_matrices(0.75, FAMILIES)

    cached_stations = {
        key[0]
        for key in p._J_matrix_family_cache
    }

    assert cached_stations == {0.0, 0.75}


def test_reused_geometry_buffers():
    p = provider("material", reuse_buffers=True)
    reference = provider("material", reuse_buffers=True)

    for x in (0.25, 0.75):
        assert_equal(
            p.J_matrices(x, FAMILIES),
            independent(reference, x),
        )


def test_diagnostics_called_after_reuse():
    p = provider()
    stations = []

    p._run_gauss_stability_diagnostic = (
        lambda **kw: stations.append(kw["x"])
    )

    p.J_matrices(0.25, FAMILIES)
    p.J_matrices(0.75, FAMILIES)

    assert stations == [0.25, 0.75]


def make_nodal_basis(cls=None):
    from csf.cuf.expansions.nodal_te_le9 import NodalBasis

    cls = NodalBasis if cls is None else cls

    return cls(
        ("TE",),
        {"TE": MaclaurinCUFBasis(2)},
        2,
    )


def test_invariant_nodal_basis_skips_factor_evaluation():
    basis = make_nodal_basis()
    p = provider(basis=basis)

    first = p.J_matrices(0.25, FAMILIES)

    cache = basis._factor_cache_ref()
    before = cache.cache_info()

    second = p.J_matrices(0.75, FAMILIES)

    assert all(a is b for a, b in zip(first, second))
    assert cache.cache_info() == before

    assert all(
        len(domain) == 4
        for domain in p._block_matrix_snapshot[1]
    )

    assert_equal(second, independent(provider(), 0.75))


@pytest.mark.parametrize(
    "mode", ["coordinate", "weight", "material"]
)
def test_invariant_basis_with_variable_section(mode):
    p = provider(
        mode,
        reuse_buffers=True,
        basis=make_nodal_basis(),
    )

    reference = provider(mode, reuse_buffers=True)

    for x in (0.25, 0.75):
        assert_equal(
            p.J_matrices(x, FAMILIES),
            independent(reference, x),
        )

    assert p.cache_info()["J_matrix_family_integrations"] == 4
    assert p.cache_info()["J_matrix_family_cross_station_reuses"] == 0


def test_overridden_compiler_does_not_claim_invariance():
    from csf.cuf.expansions.nodal_te_le9 import NodalBasis

    class VariableNodalBasis(NodalBasis):

        def compile_factors(self, keys):
            compiled = super().compile_factors(keys)

            def evaluate(y, z, *, x):
                return tuple(
                    (1.0 + x) * v
                    for v in compiled(y, z, x=x)
                )

            return evaluate

    basis = make_nodal_basis(VariableNodalBasis)
    p = provider(basis=basis)

    assert not basis._compiled_transverse_factors_independent_of_x

    first = p.J_matrices(0.25, FAMILIES)
    second = p.J_matrices(0.75, FAMILIES)

    assert not np.array_equal(first[0], second[0])
    assert p.cache_info()["J_matrix_family_integrations"] == 4
    assert p.cache_info()["J_matrix_family_cross_station_reuses"] == 0


def test_invariant_basis_snapshot_budget_fallback():
    p = provider(basis=make_nodal_basis())
    p._BLOCK_INPUT_SNAPSHOT_BUDGET = 1

    for x in (0.25, 0.75):
        assert_equal(
            p.J_matrices(x, FAMILIES),
            independent(provider(), x),
        )

    assert p.cache_info()["block_matrix_snapshot_bytes"] == 0
    assert p.cache_info()["J_matrix_family_integrations"] == 4
