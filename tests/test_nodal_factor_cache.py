import gc
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import numpy as np
import pytest

from csf.cuf.core.basis import MaclaurinCUFBasis
from csf.cuf.expansions.nodal_te_le9 import (
    NodalBasis,
    _CompactFactorCache,
)


def compute(y, z):
    return np.array([y, z], dtype=float)


def make_basis():
    return NodalBasis(
        ("TE",),
        {"TE": MaclaurinCUFBasis(2)},
        2,
    )


def test_reuse_and_memory_accounting():
    cache = _CompactFactorCache(budget_bytes=2048)
    token = object()

    first = cache.get_or_compute(token, 1.0, 2.0, compute)
    second = cache.get_or_compute(token, 1.0, 2.0, compute)

    assert first is second
    assert not first.flags.writeable

    info = cache.cache_info()

    assert info["entries"] == 1
    assert info["hits"] == 1
    assert info["misses"] == 1
    assert info["estimated_bytes"] == first.nbytes + 512


def test_eviction_respects_shared_budget():
    row_cost = compute(1.0, 2.0).nbytes + 512

    cache = _CompactFactorCache(
        budget_bytes=2 * row_cost
    )

    a, b, c = object(), object(), object()

    first = cache.get_or_compute(a, 1.0, 2.0, compute)
    second = cache.get_or_compute(b, 1.0, 2.0, compute)

    # Refresh the first entry.
    cache.get_or_compute(a, 1.0, 2.0, compute)

    # The second entry must be evicted.
    cache.get_or_compute(c, 1.0, 2.0, compute)

    assert cache.get_or_compute(
        a, 1.0, 2.0, compute
    ) is first

    assert cache.get_or_compute(
        b, 1.0, 2.0, compute
    ) is not second

    info = cache.cache_info()

    assert info["entries"] == 2
    assert info["estimated_bytes"] <= info["budget_bytes"]


def test_oversized_row_is_not_cached():
    cache = _CompactFactorCache(budget_bytes=100)
    token = object()

    first = cache.get_or_compute(token, 1.0, 2.0, compute)
    second = cache.get_or_compute(token, 1.0, 2.0, compute)

    np.testing.assert_array_equal(first, second)

    assert first is not second
    assert cache.cache_info()["entries"] == 0
    assert cache.cache_info()["estimated_bytes"] == 0


def test_failed_evaluation_is_not_cached():
    cache = _CompactFactorCache()
    token = object()

    def fail(y, z):
        raise ValueError("Evaluation failed")

    with pytest.raises(ValueError):
        cache.get_or_compute(token, 1.0, 2.0, fail)

    assert cache.cache_info()["entries"] == 0

    result = cache.get_or_compute(token, 1.0, 2.0, compute)

    np.testing.assert_array_equal(result, [1.0, 2.0])


def test_plan_sharing_and_automatic_release():
    basis = make_basis()

    first = basis.compile_factors(((1, None),))
    reference = basis._factor_cache_ref

    second = basis.compile_factors(((1, "y"),))
    cache = reference()

    assert basis._factor_cache_ref() is cache

    assert first(0.2, 0.3, x=0.0) != second(
        0.2, 0.3, x=0.0
    )

    assert cache.cache_info()["entries"] == 2

    del first
    gc.collect()

    assert cache.cache_info()["entries"] == 1

    second(0.2, 0.3, x=0.5)

    assert cache.cache_info()["hits"] == 1

    del second
    gc.collect()

    assert cache.cache_info()["entries"] == 0
    assert cache.cache_info()["estimated_bytes"] == 0

    del cache
    gc.collect()

    assert reference() is None


def test_independent_basis_instances():
    first = make_basis()
    second = make_basis()

    plan1 = first.compile_factors(((1, None),))
    plan2 = second.compile_factors(((1, None),))

    assert first._factor_cache_ref() is not (
        second._factor_cache_ref()
    )

    assert plan1(0.2, 0.3, x=0.0) == plan2(
        0.2, 0.3, x=0.0
    )


def test_concurrent_insert_does_not_duplicate_storage():
    cache = _CompactFactorCache()
    token = object()
    barrier = Barrier(2)

    def synchronized_compute(y, z):
        barrier.wait(timeout=5)
        return compute(y, z)

    def evaluate():
        return cache.get_or_compute(
            token, 1.0, 2.0, synchronized_compute
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        a = executor.submit(evaluate)
        b = executor.submit(evaluate)

        first = a.result(timeout=10)
        second = b.result(timeout=10)

    assert first is second

    info = cache.cache_info()

    assert info["entries"] == 1
    assert info["estimated_bytes"] == first.nbytes + 512
