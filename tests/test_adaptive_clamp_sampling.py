import pytest

from csf.cuf.adapters.problem.constraints.physical_start_section_clamp import (
    _trace_probe_side_count,
)


@pytest.mark.parametrize(
    "domains,m,expected",
    [
        (33, 1236, 12),
        (69, 2904, 12),
        (87, 2988, 11),
    ],
)
def test_validated_models(domains, m, expected):
    side = _trace_probe_side_count(110, domains, m)

    assert side == expected
    assert 8 * domains * m * side**2 <= 256 * 1024**2


@pytest.mark.parametrize(
    "domains,m",
    [
        (100, 4000),
        (200, 5000),
        (500, 10000),
    ],
)
def test_memory_budget_and_maximal_grid(domains, m):
    budget = 256 * 1024**2

    side = _trace_probe_side_count(200, domains, m)

    assert 0 < side <= 12
    assert 8 * domains * m * side**2 <= budget

    if side < 12:
        assert 8 * domains * m * (side + 1)**2 > budget


def test_small_original_grid():
    assert _trace_probe_side_count(7, 1, 2) == 7


def test_impossible_memory_budget():
    assert _trace_probe_side_count(
        100, 100000, 100000
    ) == 0


@pytest.mark.parametrize(
    "nside,domains,m",
    [
        (0, 10, 10),
        (10, 0, 10),
        (10, 10, 0),
    ],
)
def test_empty_input(nside, domains, m):
    assert _trace_probe_side_count(nside, domains, m) == 0
