import numpy as np
import pytest

from scipy.sparse import csr_matrix, load_npz

from csf.cuf.solver.augmented_solver import (
    AugmentedSparseLinearSolver,
)


ENV = "CSF_CUF_KKT_CHECKPOINT_DIR"
write_checkpoint = (
    AugmentedSparseLinearSolver._write_pre_spsolve_checkpoint
)


@pytest.fixture
def system():
    matrix = csr_matrix([
        [4.0, 1.0, 1.0],
        [1.0, 3.0, 0.0],
        [1.0, 0.0, 0.0],
    ])
    rhs = np.array([1.0, 2.0, 0.0])
    return matrix, rhs


@pytest.mark.parametrize("value", [None, "", "   "])
def test_checkpoint_disabled(
    tmp_path, monkeypatch, system, value
):
    monkeypatch.chdir(tmp_path)

    if value is None:
        monkeypatch.delenv(ENV, raising=False)
    else:
        monkeypatch.setenv(ENV, value)

    write_checkpoint(*system)

    assert not list(tmp_path.iterdir())


def test_checkpoint_roundtrip(
    tmp_path, monkeypatch, system
):
    monkeypatch.setenv(ENV, str(tmp_path))
    matrix, rhs = system

    write_checkpoint(matrix, rhs)

    runs = list(tmp_path.glob("run_*"))
    assert len(runs) == 1

    run = runs[0]

    assert (run / "COMPLETE").is_file()

    restored = load_npz(run / "kkt_matrix.npz")
    restored_rhs = np.load(
        run / "rhs.npy", allow_pickle=False
    )

    assert restored.shape == matrix.shape

    np.testing.assert_array_equal(
        restored.data, matrix.data
    )
    np.testing.assert_array_equal(
        restored.indices, matrix.indices
    )
    np.testing.assert_array_equal(
        restored.indptr, matrix.indptr
    )
    np.testing.assert_array_equal(restored_rhs, rhs)


def test_consecutive_checkpoints(
    tmp_path, monkeypatch, system
):
    monkeypatch.setenv(ENV, str(tmp_path))
    matrix, rhs = system

    write_checkpoint(matrix, rhs)

    first = next(tmp_path.glob("run_*"))
    original_matrix = (
        first / "kkt_matrix.npz"
    ).read_bytes()
    original_rhs = (first / "rhs.npy").read_bytes()

    write_checkpoint(matrix * 2, rhs * 2)

    runs = list(tmp_path.glob("run_*"))

    assert len(runs) == 2
    assert all(
        (run / "COMPLETE").is_file()
        for run in runs
    )

    assert (
        first / "kkt_matrix.npz"
    ).read_bytes() == original_matrix

    assert (
        first / "rhs.npy"
    ).read_bytes() == original_rhs


def test_legacy_checkpoint_preserved(
    tmp_path, monkeypatch, system
):
    monkeypatch.setenv(ENV, str(tmp_path))

    old_matrix = tmp_path / "kkt_matrix.npz"
    old_rhs = tmp_path / "rhs.npy"

    old_matrix.write_bytes(b"original matrix")
    old_rhs.write_bytes(b"original rhs")

    write_checkpoint(*system)

    assert old_matrix.read_bytes() == b"original matrix"
    assert old_rhs.read_bytes() == b"original rhs"

    assert len(list(tmp_path.glob("run_*"))) == 1


def test_interrupted_checkpoint(
    tmp_path, monkeypatch, system
):
    monkeypatch.setenv(ENV, str(tmp_path))

    def fail_save(*args, **kwargs):
        raise OSError("Simulated write failure")

    monkeypatch.setattr(np, "save", fail_save)

    with pytest.raises(OSError):
        write_checkpoint(*system)

    runs = list(tmp_path.glob("run_*"))

    assert len(runs) == 1
    assert not (runs[0] / "COMPLETE").exists()
