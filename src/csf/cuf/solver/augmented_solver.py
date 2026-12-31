"""
Generic direct solver for an augmented linear-constraint system.

The complete system is assumed to have the form

    [ K   A^T ] [ q      ] = [ f ]
    [ A    0  ] [ lambda ]   [ b ]

as produced by ``LinearConstraintAugmenter``.

After the numerical solution has been obtained, the solver performs a purely
descriptive algebraic verification.  No residual tolerance is used as an
acceptance threshold and no PASS/FAIL status is assigned to a finite solution.

The verification reports three quantities for the complete augmented system:

1. the arithmetic mean of the equation residuals;
2. the population standard deviation of the equation residuals;
3. the population standard deviation of the individual active equation terms
   M_ij * x_j, used as the numerical scale of the terms forming the equations.

A calculation is stopped only when a usable numerical solution cannot be
obtained, for example because the system is rank deficient, dimensions are
invalid, or non-finite values are present.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterator
import gc
import hashlib
import os
import warnings

import numpy as np
from scipy.linalg import LinAlgWarning, solve as dense_solve
from scipy.sparse import diags, save_npz
from scipy.sparse.linalg import MatrixRankWarning, spsolve

from csf.cuf.solver.constraint_elimination import (
    DirectReductionFailure,
    _csr_row_ranges,
    analyze_direct_constraint_support,
    build_direct_reduced_system,
    diagnose_direct_solution,
    factor_direct_constraint_support,
    solve_direct_reduced_many,
)
from csf.cuf.solver.linear_constraint import (
    AugmentedLinearConstraintSystem,
)


@dataclass(frozen=True)
class AugmentedConstraintSolution:
    """Solution and descriptive verification of an augmented linear system."""

    primal: np.ndarray
    lagrange: np.ndarray
    augmented: np.ndarray

    # One residual for every equation of the complete augmented system.
    residuals: np.ndarray

    # Descriptive statistics of the residual vector.
    residual_mean: float
    residual_standard_deviation: float

    # Standard deviation of the individual active terms M_ij * x_j.
    equation_term_scale: float


class AugmentedSparseLinearSolver:
    """
    Direct solution of a generic augmented constraint system.

    Structurally and numerically eligible constraints are eliminated
    automatically; all other constraints use the historical augmented path.
    The KKT system is assembled and equilibrated in sparse CSR form.  Immediately
    before each requested solve, the solver compares the sparse and dense memory
    requirements with the currently available physical memory.  ``spsolve``
    remains the normal path; a dense symmetric solve is used as a memory fallback
    when the dense representation is physically more sustainable.

    Once a finite solution exists, it is returned regardless of the magnitude of
    its residuals.  Residuals are measured and reported descriptively; they are
    not compared with acceptance tolerances.

    Diagnostic v3 optionally writes the original augmented system before solving.
    The checkpoint does not modify either object.
    """

    def __init__(self, *, equilibration_iterations: int = 3):
        equilibration_iterations = int(equilibration_iterations)
        if equilibration_iterations < 0:
            raise ValueError("equilibration_iterations must be >= 0")
        self.equilibration_iterations = equilibration_iterations

    @staticmethod
    def _sha256_array(array) -> str:
        """Return SHA256 of the exact contiguous bytes of a NumPy array."""
        values = np.ascontiguousarray(array)
        return hashlib.sha256(values.view(np.uint8)).hexdigest()

    @staticmethod
    def _positive_min_max(values) -> tuple[float, float, int]:
        values = np.asarray(values, dtype=float).ravel()
        positive = values[values > 0.0]
        if positive.size == 0:
            return 0.0, 0.0, int(values.size)
        return (
            float(np.min(positive)),
            float(np.max(positive)),
            int(values.size - positive.size),
        )

    @staticmethod
    def _sparse_abs_min_max(matrix) -> tuple[float, float]:
        """Return nonzero absolute extrema without copying all matrix data."""
        data = np.asarray(matrix.data, dtype=float)
        if data.size == 0:
            return 0.0, 0.0

        minimum = np.inf
        maximum = 0.0
        chunk_size = 1_000_000
        for start in range(0, data.size, chunk_size):
            chunk = np.abs(data[start:start + chunk_size])
            active = chunk[chunk > 0.0]
            if active.size:
                minimum = min(minimum, float(np.min(active)))
                maximum = max(maximum, float(np.max(active)))

        if not np.isfinite(minimum):
            return 0.0, 0.0
        return float(minimum), float(maximum)

    @staticmethod
    def _sparse_axis_l2(matrix, *, axis: int) -> np.ndarray:
        matrix = matrix.tocsr()
        data = np.asarray(matrix.data, dtype=float)

        if axis == 1:
            result = np.zeros(matrix.shape[0], dtype=float)
            for row in range(matrix.shape[0]):
                start = int(matrix.indptr[row])
                stop = int(matrix.indptr[row + 1])
                result[row] = np.linalg.norm(data[start:stop])
            return result

        if axis == 0:
            squared_sums = np.zeros(matrix.shape[1], dtype=float)
            chunk_size = 1_000_000
            for start in range(0, data.size, chunk_size):
                stop = min(start + chunk_size, data.size)
                squared_sums += np.bincount(
                    matrix.indices[start:stop],
                    weights=data[start:stop] ** 2,
                    minlength=matrix.shape[1],
                )
            return np.sqrt(squared_sums)

        raise ValueError("axis must be 0 or 1")

    @staticmethod
    def _summary(values) -> tuple[float, float, float]:
        values = np.asarray(values, dtype=float).ravel()
        if values.size == 0:
            return 0.0, 0.0, 0.0
        return (
            float(np.min(values)),
            float(np.median(values)),
            float(np.max(values)),
        )

    @staticmethod
    def _matrix_value_profile(matrix) -> dict:
        """Return an algebra-agnostic profile of stored matrix magnitudes."""
        matrix = matrix.tocsr()
        data = np.asarray(matrix.data)
        decade_counts: dict[int, int] = {}
        exact_zero_count = 0
        nonfinite_count = 0
        nonzero_count = 0
        absolute_minimum = np.inf
        absolute_maximum = 0.0

        chunk_size = 1_000_000
        for start in range(0, data.size, chunk_size):
            values = np.asarray(data[start:start + chunk_size])
            finite = np.isfinite(values)
            nonfinite_count += int(values.size - np.count_nonzero(finite))
            finite_absolute = np.abs(values[finite])
            exact_zero_count += int(np.count_nonzero(finite_absolute == 0.0))
            active = finite_absolute[finite_absolute > 0.0]
            if active.size == 0:
                continue

            nonzero_count += int(active.size)
            absolute_minimum = min(absolute_minimum, float(np.min(active)))
            absolute_maximum = max(absolute_maximum, float(np.max(active)))
            decades = np.floor(np.log10(active)).astype(np.int64)
            unique, counts = np.unique(decades, return_counts=True)
            for decade, count in zip(unique, counts):
                key = int(decade)
                decade_counts[key] = decade_counts.get(key, 0) + int(count)

        if not np.isfinite(absolute_minimum):
            absolute_minimum = 0.0

        total_entries = int(matrix.shape[0]) * int(matrix.shape[1])
        return {
            "decade_counts": decade_counts,
            "stored_count": int(matrix.nnz),
            "nonzero_count": nonzero_count,
            "exact_zero_count": exact_zero_count,
            "implicit_zero_count": total_entries - int(matrix.nnz),
            "nonfinite_count": nonfinite_count,
            "absolute_minimum": absolute_minimum,
            "absolute_maximum": absolute_maximum,
        }

    @staticmethod
    def _print_matrix_value_distribution(
        matrix,
        *,
        label: str,
        profile: dict | None = None,
    ) -> None:
        """Describe stored values of one matrix without changing the matrix.

        The analysis is deliberately algebra-agnostic: it uses neither block
        boundaries nor physical meanings.  Absolute nonzero values are counted
        by decimal decade.  No threshold is selected and no entry is removed.
        """
        matrix = matrix.tocsr()
        if profile is None:
            profile = AugmentedSparseLinearSolver._matrix_value_profile(matrix)
        decade_counts = profile["decade_counts"]
        nonzero_count = int(profile["nonzero_count"])
        print(
            "[matrix-values] "
            f"label={label} shape={matrix.shape} "
            f"stored={profile['stored_count']} "
            f"nonzero={nonzero_count} "
            f"explicit_zeros={profile['exact_zero_count']} "
            f"implicit_zeros={profile['implicit_zero_count']} "
            f"nonfinite={profile['nonfinite_count']} "
            f"abs_nonzero_min={profile['absolute_minimum']:.12e} "
            f"abs_nonzero_max={profile['absolute_maximum']:.12e}",
            flush=True,
        )

        if not decade_counts:
            print(
                f"[matrix-values] label={label} decades=none",
                flush=True,
            )
            return

        minimum_decade = min(decade_counts)
        maximum_decade = max(decade_counts)
        for decade in range(minimum_decade, maximum_decade + 1):
            count = decade_counts.get(decade, 0)
            fraction = (
                float(count) / float(nonzero_count)
                if nonzero_count > 0
                else 0.0
            )
            print(
                "[matrix-values] "
                f"label={label} decade=1e{decade:+d} "
                f"count={count} fraction_nonzero={fraction:.12e}",
                flush=True,
            )

    @staticmethod
    def _print_structural_matrix_diagnostic(system) -> None:
        """Report scale indicators for the augmented KKT matrix.

        K and A are intentionally not retained by the augmented system. Once
        the KKT matrix has been built they are no longer required by the
        numerical solve, and keeping them alive duplicates a large fraction of
        the sparse storage.
        """
        M = system.matrix.tocsr()

        m_abs_min, m_abs_max = AugmentedSparseLinearSolver._sparse_abs_min_max(M)
        m_row = AugmentedSparseLinearSolver._sparse_axis_l2(M, axis=1)
        m_fro = float(np.linalg.norm(np.asarray(M.data, dtype=float)))
        print(
            "[matrix-diagnostic] KKT "
            f"shape={M.shape} nnz={M.nnz} "
            f"abs_nonzero_min={m_abs_min:.12e} "
            f"abs_nonzero_max={m_abs_max:.12e} "
            f"frobenius={m_fro:.12e} "
            f"row_l2_min_median_max={AugmentedSparseLinearSolver._summary(m_row)}",
            flush=True,
        )

    @staticmethod
    def _write_pre_spsolve_checkpoint(matrix, rhs: np.ndarray) -> None:
        """Optionally persist the original system without overwriting prior runs."""
        root_text = os.environ.get(
            "CSF_CUF_KKT_CHECKPOINT_DIR", ""
        ).strip()

        if not root_text:
            return

        from tempfile import mkdtemp

        root = Path(root_text).expanduser().resolve()
        root.mkdir(parents=True, exist_ok=True)

        run_dir = Path(mkdtemp(prefix="run_", dir=root))

        matrix_path = run_dir / "kkt_matrix.npz"
        rhs_path = run_dir / "rhs.npy"

        save_npz(
            matrix_path,
            matrix,
            compressed=False,
        )
        np.save(
            rhs_path,
            rhs,
            allow_pickle=False,
        )

        (run_dir / "COMPLETE").touch(exist_ok=False)

        print(
            "[diagnostic-v3] pre-spsolve checkpoint saved: "
            f"matrix={matrix_path} rhs={rhs_path} "
            f"shape={matrix.shape} nnz={matrix.nnz} "
            f"data_dtype={matrix.data.dtype} "
            f"indices_dtype={matrix.indices.dtype} "
            f"indptr_dtype={matrix.indptr.dtype} "
            f"rhs_dtype={rhs.dtype} "
            f"has_sorted_indices={matrix.has_sorted_indices} "
            f"has_canonical_format={matrix.has_canonical_format}"
        )

        print(
            "[diagnostic-v3] SHA256 "
            f"indptr={AugmentedSparseLinearSolver._sha256_array(matrix.indptr)} "
            f"indices={AugmentedSparseLinearSolver._sha256_array(matrix.indices)} "
            f"data={AugmentedSparseLinearSolver._sha256_array(matrix.data)} "
            f"rhs={AugmentedSparseLinearSolver._sha256_array(rhs)}"
        )

    @staticmethod
    def _available_physical_memory_bytes() -> int | None:
        """Return currently available physical memory without external packages."""
        if os.name == "nt":
            # GlobalMemoryStatusEx exposes usable physical RAM on Windows.
            # Without this branch the selector reports available=unknown and
            # incorrectly falls back to PARDISO even when dense fits.
            try:
                import ctypes

                class MEMORYSTATUSEX(ctypes.Structure):
                    _fields_ = [
                        ("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                    ]

                status = MEMORYSTATUSEX()
                status.dwLength = ctypes.sizeof(status)
                if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                    available = int(status.ullAvailPhys)
                    if available > 0:
                        return available
            except (AttributeError, OSError, ValueError):
                pass

        try:
            with open("/proc/meminfo", "r", encoding="utf-8") as handle:
                for line in handle:
                    if line.startswith("MemAvailable:"):
                        fields = line.split()
                        return int(fields[1]) * 1024
        except (OSError, ValueError, IndexError):
            pass

        try:
            pages = int(os.sysconf("SC_AVPHYS_PAGES"))
            page_size = int(os.sysconf("SC_PAGE_SIZE"))
            if pages > 0 and page_size > 0:
                return pages * page_size
        except (AttributeError, OSError, ValueError):
            pass

        return None

    @staticmethod
    def _csr_storage_bytes(matrix) -> int:
        """Exact storage occupied by the three CSR arrays."""
        return int(
            matrix.data.nbytes
            + matrix.indices.nbytes
            + matrix.indptr.nbytes
        )

    @staticmethod
    def _dense_storage_bytes(matrix) -> int:
        """Exact storage of one dense matrix with the same shape and dtype."""
        rows, columns = matrix.shape
        return int(rows) * int(columns) * int(matrix.dtype.itemsize)

    @staticmethod
    def _dense_incremental_solve_bytes(matrix, rhs: np.ndarray) -> int:
        """Estimate additional RAM needed by conversion plus dense factorization.

        The estimate deliberately counts two dense matrix-sized work areas: one
        for the dense KKT itself and one for conversion/factorization workspace.
        The already-live sparse matrices are not counted here because available
        physical memory is measured after those objects already exist.
        """
        dense_bytes = AugmentedSparseLinearSolver._dense_storage_bytes(matrix)
        vector_bytes = 4 * int(np.asarray(rhs).nbytes)
        return int(2 * dense_bytes + vector_bytes)

    @staticmethod
    def _sparse_factor_storage_upper_bytes(matrix, rhs: np.ndarray) -> int:
        """Conservative storage bound for fully filled sparse LU factors.

        Sparse LU fill-in cannot be predicted exactly without performing the
        factorization.  This bound assumes that L and U together become fully
        populated and remain stored with the matrix data/index dtypes.

        This value describes factor storage only.  It is not, by itself, an
        estimate of the peak additional RAM required by ``spsolve``.
        """
        n = int(matrix.shape[0])
        data_bytes = int(matrix.data.dtype.itemsize)
        index_bytes = int(matrix.indices.dtype.itemsize)
        indptr_bytes = int(matrix.indptr.dtype.itemsize)

        factor_entries = n * n + n
        factor_bytes = factor_entries * (data_bytes + index_bytes)
        factor_bytes += 2 * (n + 1) * indptr_bytes

        # Permutations and RHS/solution vectors.
        vector_bytes = 8 * int(np.asarray(rhs).nbytes)
        return int(factor_bytes + vector_bytes)

    @staticmethod
    def _sparse_incremental_solve_bytes(matrix, rhs: np.ndarray) -> int:
        """Estimate peak additional RAM needed by the sparse direct solve.

        ``MemAvailable`` is sampled while the input CSR matrix is already
        resident, so that existing CSR storage must not be counted again.

        ``spsolve``/SuperLU can nevertheless require, concurrently:

        1. a CSC-format copy of the input matrix;
        2. the sparse LU factors;
        3. temporary factorization workspace.

        The CSC copy is conservatively taken equal to the current CSR storage.
        The factorization workspace is bounded by one additional copy of the
        fully-filled factor storage estimate.  This deliberately estimates the
        peak incremental allocation rather than only the final L/U storage.
        """
        csr_copy_bytes = AugmentedSparseLinearSolver._csr_storage_bytes(matrix)
        factor_bytes = (
            AugmentedSparseLinearSolver._sparse_factor_storage_upper_bytes(
                matrix,
                rhs,
            )
        )
        workspace_bytes = factor_bytes
        return int(csr_copy_bytes + factor_bytes + workspace_bytes)

    @staticmethod
    def _format_gib(byte_count: int | None) -> str:
        if byte_count is None:
            return "unknown"
        return f"{float(byte_count) / (1024.0 ** 3):.3f}GiB"

    @staticmethod
    def _select_direct_solver(matrix, rhs: np.ndarray) -> str:
        """Select sparse or dense direct solve using memory only."""
        gc.collect()

        available = AugmentedSparseLinearSolver._available_physical_memory_bytes()
        csr_bytes = AugmentedSparseLinearSolver._csr_storage_bytes(matrix)
        dense_bytes = AugmentedSparseLinearSolver._dense_storage_bytes(matrix)

        dense_incremental = (
            AugmentedSparseLinearSolver._dense_incremental_solve_bytes(
                matrix,
                rhs,
            )
        )

        sparse_factor_upper = (
            AugmentedSparseLinearSolver._sparse_factor_storage_upper_bytes(
                matrix,
                rhs,
            )
        )

        sparse_incremental = (
            AugmentedSparseLinearSolver._sparse_incremental_solve_bytes(
                matrix,
                rhs,
            )
        )

        dense_fits = (
            available is not None
            and dense_incremental <= available
        )

        sparse_fits = (
            available is not None
            and sparse_incremental <= available
        )

        if dense_fits and sparse_fits:
            # Both methods fit in physical memory:
            # choose the one with the lower estimated peak memory usage.
            if dense_incremental < sparse_incremental:
                selected = "dense"
                reason = "dense-lower-estimated-physical-memory-peak"
            else:
                selected = "sparse"
                reason = "sparse-lower-estimated-physical-memory-peak"

        elif dense_fits:
            selected = "dense"
            reason = "dense-only-method-fits-physical-memory"

        elif sparse_fits:
            selected = "sparse"
            reason = "sparse-only-method-fits-physical-memory"

        else:
            # Neither of the standard solver paths fits in physical memory.
            # PARDISO can use the virtual-memory path.
            selected = "pardiso"
            reason = "physical-memory-insufficient-for-dense-and-sparse"



        print(
            "[memory-solver] "
            f"available={AugmentedSparseLinearSolver._format_gib(available)} "
            f"csr={AugmentedSparseLinearSolver._format_gib(csr_bytes)} "
            f"dense={AugmentedSparseLinearSolver._format_gib(dense_bytes)} "
            "dense_incremental="
            f"{AugmentedSparseLinearSolver._format_gib(dense_incremental)} "
            "sparse_factor_upper="
            f"{AugmentedSparseLinearSolver._format_gib(sparse_factor_upper)} "
            "sparse_incremental="
            f"{AugmentedSparseLinearSolver._format_gib(sparse_incremental)} "
            f"selected={selected} reason={reason}",
            flush=True,
        )

        return selected

    @staticmethod
    def _dense_symmetric_solve(matrix, rhs: np.ndarray) -> np.ndarray:
        """Solve one symmetric-indefinite KKT system in dense form."""
        dense_matrix = None
        dense_rhs = None
        try:
            dense_matrix = matrix.toarray(order="F")
            dense_rhs = np.array(rhs, dtype=float, copy=True)

            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always", LinAlgWarning)
                solution = dense_solve(
                    dense_matrix,
                    dense_rhs,
                    assume_a="sym",
                    overwrite_a=True,
                    overwrite_b=True,
                    check_finite=False,
                )

            for warning in caught:
                print(
                    "[memory-solver] dense-warning "
                    f"{warning.category.__name__}: {warning.message}",
                    flush=True,
                )

            return np.asarray(solution, dtype=float)
        except (MemoryError, np.linalg.LinAlgError, ValueError) as exc:
            raise RuntimeError(f"dense direct solve failed: {exc}") from exc
        finally:
            del dense_rhs
            del dense_matrix
            gc.collect()

    @staticmethod
    def _pardiso_oom_fallback(
        matrix,
        rhs: np.ndarray,
        *,
        primary_error: BaseException,
    ) -> np.ndarray:
        """Use PARDISO only after the selected direct solver runs out of memory."""
        gc.collect()
        print(
            "[memory-solver] historical direct solver unavailable by memory; "
            "falling back to PARDISO",
            flush=True,
        )

        try:
            from pypardiso import spsolve as pardiso_spsolve
        except ImportError:
            print(
                "[memory-solver] PARDISO fallback unavailable; "
                "re-raising primary out-of-memory failure",
                flush=True,
            )
            raise primary_error

        return np.asarray(
            pardiso_spsolve(matrix, rhs),
            dtype=float,
        )

    @staticmethod
    def _memory_adaptive_direct_solve(matrix, rhs: np.ndarray) -> np.ndarray:
        """Solve one checkpoint using the memory-selected direct method."""
        method = AugmentedSparseLinearSolver._select_direct_solver(matrix, rhs)

        if method == "pardiso":
            estimated_oom = MemoryError(
                "both historical direct-solver paths exceed available physical memory"
            )
            return AugmentedSparseLinearSolver._pardiso_oom_fallback(
                matrix,
                rhs,
                primary_error=estimated_oom,
            )

        if method == "dense":
            try:
                return AugmentedSparseLinearSolver._dense_symmetric_solve(
                    matrix,
                    rhs,
                )
            except RuntimeError as exc:
                if not isinstance(exc.__cause__, MemoryError):
                    raise
                return AugmentedSparseLinearSolver._pardiso_oom_fallback(
                    matrix,
                    rhs,
                    primary_error=exc,
                )

        try:
            return np.asarray(spsolve(matrix, rhs), dtype=float)
        except MemoryError as exc:
            return AugmentedSparseLinearSolver._pardiso_oom_fallback(
                matrix,
                rhs,
                primary_error=exc,
            )

    @staticmethod
    def _direct_sparse_solve_many(
        matrix,
        rhs: np.ndarray,
        *,
        primal_size: int,
        equilibration_iterations: tuple[int, ...],
        write_checkpoint: bool = True,
    ) -> Iterator[tuple[int, np.ndarray]]:
        """Yield solved vectors at requested progressive equilibration steps.

        The KKT matrix remains sparse during assembly and equilibration.  At each
        requested checkpoint, temporary equilibration objects are released,
        available physical memory is measured, and the direct solve is selected
        from sparse ``spsolve`` or dense symmetric LAPACK without any matrix-
        density threshold.  Equilibration itself remains cumulative and unchanged.
        """

        requested = tuple(sorted(set(int(v) for v in equilibration_iterations)))
        if not requested or requested[0] < 0:
            raise ValueError(
                "equilibration_iterations must contain values >= 0"
            )

        print(
            "[kkt-equilibration] "
            "requested_iterations="
            + ",".join(str(value) for value in requested),
            flush=True,
        )



        with warnings.catch_warnings():
            warnings.simplefilter(
                "error",
                MatrixRankWarning,
            )

            if write_checkpoint:
                AugmentedSparseLinearSolver._write_pre_spsolve_checkpoint(
                    matrix,
                    rhs,
                )

            # Iteration 0 is a valid checkpoint: solve the original sparse KKT
            # system exactly as assembled, with no equilibration scaling.
            zero_candidate = None
            if 0 in requested:
                try:
                    zero_solution = (
                        AugmentedSparseLinearSolver._memory_adaptive_direct_solve(
                            matrix,
                            rhs,
                        )
                    )
                    zero_candidate = np.asarray(zero_solution, dtype=float)
                    if zero_candidate.shape != rhs.shape:
                        raise RuntimeError(
                            "augmented solver returned an unexpected solution shape"
                        )
                    if not np.all(np.isfinite(zero_candidate)):
                        raise RuntimeError(
                            "augmented solver returned non-finite values"
                        )

                    print(
                        "[kkt-equilibration] "
                        "iterations=0 "
                        "iterations_requested=0 "
                        "iterations_performed=0 "
                        "scale_min=1.000000000000e+00 "
                        "scale_max=1.000000000000e+00",
                        flush=True,
                    )
                    unit_scale = np.ones(matrix.shape[0], dtype=float)
                    primal_scale = unit_scale[:primal_size]
                    multiplier_scale = unit_scale[primal_size:]
                    print(
                        "[matrix-diagnostic] equilibration-scales "
                        "primal_min_median_max="
                        f"{AugmentedSparseLinearSolver._summary(primal_scale)} "
                        "multiplier_min_median_max="
                        f"{AugmentedSparseLinearSolver._summary(multiplier_scale)}",
                        flush=True,
                    )
                except (RuntimeError, MatrixRankWarning) as exc:
                    print(
                        "[kkt-equilibration] "
                        f"iterations=0 failed: {exc}; "
                        "continuing with later requested iterations",
                        flush=True,
                    )
                    zero_candidate = None

            if zero_candidate is not None:
                yield 0, zero_candidate
                del zero_candidate

            equilibrated = matrix.copy().tocsr()
            equilibrated_rhs = np.asarray(rhs, dtype=float).copy()
            accumulated_scale = np.ones(matrix.shape[0], dtype=float)
            requested_set = set(requested)
            maximum_iterations = requested[-1]

            distribution_enabled = os.environ.get(
                "CSF_CUF_MATRIX_VALUE_DISTRIBUTION",
                "",
            ).strip().lower() in {"1", "true", "yes", "on"}

            for current_iteration in range(1, maximum_iterations + 1):
                # This toarray() is only on an n x 1 vector of row maxima, not
                # on the n x n KKT matrix, so the KKT itself remains sparse.
                row_max = np.asarray(
                    abs(equilibrated).max(axis=1).toarray(),
                    dtype=float,
                ).ravel()
                step = np.ones_like(row_max)
                active = row_max > 0.0
                step[active] = 1.0 / np.sqrt(row_max[active])
                D = diags(step, offsets=0, format="csr")
                equilibrated = (D @ equilibrated @ D).tocsr()
                equilibrated_rhs *= step
                accumulated_scale *= step

                # Release equilibration temporaries before any memory estimate
                # or numerical factorization.  The sparse ``equilibrated`` KKT
                # itself must remain alive because later sweep checkpoints build
                # cumulatively from the current scaling.
                del D
                del active
                del row_max
                del step
                gc.collect()

                if current_iteration not in requested_set:
                    continue

                scaled_solution = None
                candidate_solution = None

                try:
                    if distribution_enabled:
                        value_profile = (
                            AugmentedSparseLinearSolver._matrix_value_profile(
                                equilibrated
                            )
                        )
                        AugmentedSparseLinearSolver._print_matrix_value_distribution(
                            equilibrated,
                            label=(
                                "final-equilibrated-matrix"
                                if len(requested) == 1
                                else f"equilibrated-matrix-eq{current_iteration}"
                            ),
                            profile=value_profile,
                        )

                    scaled_solution = (
                        AugmentedSparseLinearSolver._memory_adaptive_direct_solve(
                            equilibrated,
                            equilibrated_rhs,
                        )
                    )
                    candidate_solution = np.asarray(
                        accumulated_scale * scaled_solution,
                        dtype=float,
                    )

                    if candidate_solution.shape != rhs.shape:
                        raise RuntimeError(
                            "augmented solver returned an unexpected solution shape"
                        )
                    if not np.all(np.isfinite(candidate_solution)):
                        raise RuntimeError(
                            "augmented solver returned non-finite values"
                        )

                    print(
                        "[kkt-equilibration] "
                        f"iterations={current_iteration} "
                        f"iterations_requested={current_iteration} "
                        f"iterations_performed={current_iteration} "
                        f"scale_min={float(np.min(accumulated_scale)):.12e} "
                        f"scale_max={float(np.max(accumulated_scale)):.12e}",
                        flush=True,
                    )
                    primal_scale = accumulated_scale[:primal_size]
                    multiplier_scale = accumulated_scale[primal_size:]
                    print(
                        "[matrix-diagnostic] equilibration-scales "
                        "primal_min_median_max="
                        f"{AugmentedSparseLinearSolver._summary(primal_scale)} "
                        "multiplier_min_median_max="
                        f"{AugmentedSparseLinearSolver._summary(multiplier_scale)}",
                        flush=True,
                    )

                except (RuntimeError, MatrixRankWarning) as exc:
                    print(
                        "[kkt-equilibration] "
                        f"iterations={current_iteration} failed: {exc}; "
                        "continuing with later requested iterations",
                        flush=True,
                    )
                    candidate_solution = None
                finally:
                    del scaled_solution

                if candidate_solution is not None:
                    yield current_iteration, candidate_solution
                    del candidate_solution

    @staticmethod
    def _prepare_direct_reduction(matrix, rhs, primal_size):
        """Check exact augmented structure and prepare a conservative reduction."""
        solver = AugmentedSparseLinearSolver
        n = int(primal_size)
        m = int(matrix.shape[0]) - n
        if m == 0:
            return None, None, "no-constraints"
        if n <= 0 or m < 0:
            return None, None, "invalid-augmented-block-dimensions"

        # Account for the constraint slices, canonicalization, support and
        # exact transpose comparison. Never scan/densify the primal stiffness.
        available = solver._available_physical_memory_bytes()
        constraint_nnz = int(matrix.nnz) - int(matrix.indptr[n])
        work_bytes = 64 * constraint_nnz + 128 * (n + m + 1)
        if available is None or work_bytes > available:
            return None, None, "constraint-analysis-memory-budget"

        try:
            lower_right = matrix[n:, n:].tocsr()
            lower_right.sum_duplicates()
            lower_right.eliminate_zeros()
            if lower_right.nnz:
                return None, None, "nonzero-multiplier-block"
            del lower_right

            constraints = matrix[n:, :n].tocsr()
            support, reason = analyze_direct_constraint_support(constraints)
            if support is None:
                return None, None, reason

            # LinearConstraintAugmenter constructs precisely the transpose of
            # this block. Guard against externally supplied malformed systems.
            upper = matrix[:n, n:].tocsr()
            mismatch = upper != constraints.T
            if mismatch.nnz:
                return None, None, "constraint-transpose-mismatch"
            del mismatch, upper, constraints
            gc.collect()

            factor, reason = factor_direct_constraint_support(
                support, available_memory_bytes=solver._available_physical_memory_bytes()
            )
            if factor is None:
                return None, None, reason

            reduced, reason = build_direct_reduced_system(
                matrix, rhs, primal_size=n, support=support, factor=factor,
                available_memory_bytes=solver._available_physical_memory_bytes(),
            )
            if reduced is None:
                return None, None, reason

            return reduced, factor, "direct-elimination"
        except MemoryError:
            return None, None, "direct-reduction-preparation-memory-error"

    @staticmethod
    def _automatic_sparse_solve_many(
        matrix,
        rhs: np.ndarray,
        *,
        primal_size: int,
        equilibration_iterations: tuple[int, ...],
    ) -> Iterator[tuple[int, np.ndarray]]:
        """Choose the algebraic path automatically and preserve sweep order.

        If a reduced checkpoint fails, release the reduced data and resume
        with the historical augmented solver at the failed iteration and all
        later requested iterations. Previously yielded results are not repeated.
        Residuals of finite solutions remain descriptive, not acceptance tests.
        """
        solver = AugmentedSparseLinearSolver
        requested = tuple(sorted(set(int(v) for v in equilibration_iterations)))
        if not requested or requested[0] < 0:
            raise ValueError("equilibration_iterations must contain values >= 0")

        # Keep the original augmented checkpoint, regardless of the path.
        solver._write_pre_spsolve_checkpoint(matrix, rhs)
        reduced, factor, reason = solver._prepare_direct_reduction(
            matrix, rhs, primal_size
        )
        remaining = requested
        if reduced is not None:
            print(
                "[algebraic-solver] method=direct-elimination "
                f"constrained={reduced.constrained_columns.size} "
                f"free={reduced.free_columns.size} "
                f"condition_number_2={factor.condition_number_2:.12e}",
                flush=True,
            )
            distribution_enabled = os.environ.get(
                "CSF_CUF_MATRIX_VALUE_DISTRIBUTION", ""
            ).strip().lower() in {"1", "true", "yes", "on"}

            def reduced_backend(stiffness, load):
                if distribution_enabled:
                    solver._print_matrix_value_distribution(
                        stiffness, label="equilibrated-reduced-matrix"
                    )
                return solver._memory_adaptive_direct_solve(stiffness, load)

            runs = solve_direct_reduced_many(
                matrix, rhs, reduced, factor,
                equilibration_iterations=requested,
                solve_linear=reduced_backend,
                stop_on_failure=True,
            )
            previous = None
            reason = "reduced-sweep-incomplete"
            try:
                for iterations, solution in runs:
                    diagnostic = diagnose_direct_solution(matrix, rhs, solution, reduced)
                    print(
                        "[direct-reduction-diagnostic] "
                        f"iterations={iterations} "
                        f"free_equilibrium_residual_abs_inf={diagnostic.free_equilibrium_abs_inf:.12e} "
                        f"constrained_equilibrium_residual_abs_inf={diagnostic.constrained_equilibrium_abs_inf:.12e} "
                        f"constraint_residual_abs_inf={diagnostic.constraint_abs_inf:.12e} "
                        f"free_equilibrium_backward_error={diagnostic.free_equilibrium_backward_error:.12e} "
                        f"constrained_equilibrium_backward_error={diagnostic.constrained_equilibrium_backward_error:.12e} "
                        f"constraint_backward_error={diagnostic.constraint_backward_error:.12e} "
                        "residual_check=diagnostic_only",
                        flush=True,
                    )
                    previous = iterations
                    yield iterations, solution
            except (DirectReductionFailure, FloatingPointError, MemoryError,
                    np.linalg.LinAlgError, MatrixRankWarning) as exc:
                reason = f"reduced-numerical-failure: {exc}"
            finally:
                runs.close()
                del runs, reduced, factor
                gc.collect()

            remaining = tuple(
                iteration for iteration in requested
                if previous is None or iteration > previous
            )
            if not remaining:
                return

        print(
            "[algebraic-solver] method=augmented "
            f"reason={reason} requested_iterations="
            + ",".join(str(iteration) for iteration in remaining),
            flush=True,
        )
        yield from solver._direct_sparse_solve_many(
            matrix, rhs, primal_size=primal_size,
            equilibration_iterations=remaining,
            write_checkpoint=False,
        )

    @staticmethod
    def _direct_sparse_solve(
        matrix,
        rhs: np.ndarray,
        *,
        primal_size: int,
        equilibration_iterations: int,
    ) -> np.ndarray:
        """Solve one system using the historical scalar interface."""

        results = AugmentedSparseLinearSolver._direct_sparse_solve_many(
            matrix,
            rhs,
            primal_size=primal_size,
            equilibration_iterations=(int(equilibration_iterations),),
        )
        try:
            try:
                _iterations, solution = next(results)
            except StopIteration as exc:
                raise RuntimeError(
                    "augmented linear solve failed at the requested "
                    "equilibration iteration"
                ) from exc
            return solution
        finally:
            results.close()

    @staticmethod
    def _verification(
        matrix,
        solution: np.ndarray,
        rhs: np.ndarray,
    ) -> tuple[np.ndarray, float, float, float]:
        """
        Verify the solved complete linear system without acceptance thresholds.

        For the complete system M x = d, one residual is retained for every
        equation:

            r = M x - d

        The residual population is summarized by its arithmetic mean and its
        population standard deviation.

        For each active sparse coefficient M_ij, the corresponding equation
        term is

            t_ij = M_ij * x_j

        The population standard deviation of all active t_ij values is reported
        as the equation-term scale.  Implicit zero coefficients are not counted:
        they are not terms participating in the assembled sparse equations.
        """
        residuals = np.asarray(
            matrix @ solution - rhs,
            dtype=float,
        )

        if residuals.shape != rhs.shape:
            raise RuntimeError(
                "algebraic verification returned an unexpected residual shape"
            )

        if not np.all(np.isfinite(residuals)):
            raise RuntimeError(
                "algebraic verification produced non-finite residuals"
            )

        residual_mean = (
            float(np.mean(residuals))
            if residuals.size
            else 0.0
        )
        residual_standard_deviation = (
            float(np.std(residuals, ddof=0))
            if residuals.size
            else 0.0
        )

        # In CSR format, matrix.data[k] belongs to column matrix.indices[k].
        # Therefore every stored coefficient contributes exactly one active
        # equation term M_ij * x_j.
        if matrix.nnz:
            # Combine population moments of bounded chunks. This gives the
            # same statistic (up to floating-point summation order), while
            # avoiding temporary arrays with one entry per matrix coefficient.
            count = 0
            mean = 0.0
            sum_squared_deviations = 0.0
            for start in range(0, matrix.nnz, 1_000_000):
                stop = min(start + 1_000_000, matrix.nnz)
                terms = (
                    np.asarray(matrix.data[start:stop], dtype=float)
                    * solution[matrix.indices[start:stop]]
                )
                chunk_count = int(terms.size)
                chunk_mean = float(np.mean(terms))
                chunk_variance = float(np.var(terms, ddof=0))
                if count == 0:
                    mean = chunk_mean
                    sum_squared_deviations = chunk_count * chunk_variance
                    count = chunk_count
                    continue
                combined_count = count + chunk_count
                delta = chunk_mean - mean
                sum_squared_deviations += (
                    chunk_count * chunk_variance
                    + delta * delta * (count / combined_count) * chunk_count
                )
                mean += delta * (chunk_count / combined_count)
                count = combined_count
            equation_term_scale = float(np.sqrt(sum_squared_deviations / count))
        else:
            equation_term_scale = 0.0

        if not np.isfinite(residual_mean):
            raise RuntimeError(
                "algebraic verification produced a non-finite residual mean"
            )
        if not np.isfinite(residual_standard_deviation):
            raise RuntimeError(
                "algebraic verification produced a non-finite residual standard deviation"
            )
        if not np.isfinite(equation_term_scale):
            raise RuntimeError(
                "algebraic verification produced a non-finite equation-term scale"
            )

        residuals.setflags(write=False)

        return (
            residuals,
            residual_mean,
            residual_standard_deviation,
            equation_term_scale,
        )

    @staticmethod
    def _relative_kkt_residual(
        residuals: np.ndarray,
        solution: np.ndarray,
        rhs: np.ndarray,
        matrix_infinity_norm: float,
    ) -> float:
        """Normwise backward-error indicator on the ORIGINAL KKT system.

        Uses the infinity norm; no dense conversion or factorization is needed.
        This is descriptive and is not an acceptance/rejection criterion.
        """
        residual_norm = float(np.linalg.norm(residuals, ord=np.inf))
        solution_norm = float(np.linalg.norm(solution, ord=np.inf))
        rhs_norm = float(np.linalg.norm(rhs, ord=np.inf))
        denominator = matrix_infinity_norm * solution_norm + rhs_norm
        if denominator == 0.0:
            return 0.0 if residual_norm == 0.0 else float("inf")
        return residual_norm / denominator

    @staticmethod
    def _original_kkt_infinity_norm(matrix) -> float:
        """Maximum absolute row sum of the original sparse KKT matrix."""
        if not matrix.has_canonical_format:
            matrix = matrix.copy()
            matrix.sum_duplicates()
        maximum = 0.0
        for start, stop, first, last in _csr_row_ranges(matrix):
            lengths = np.diff(matrix.indptr[start:stop + 1])
            active = lengths > 0
            if np.any(active):
                offsets = matrix.indptr[start:stop][active] - first
                row_sums = np.add.reduceat(np.abs(matrix.data[first:last]), offsets)
                maximum = max(maximum, float(np.max(row_sums)))
        return maximum

    @staticmethod
    def _block_residual_diagnostic(
        residuals: np.ndarray,
        primal_size: int,
    ) -> str:
        """Report separate absolute infinity norms in original KKT coordinates.

        The equilibrium and constraint blocks have different physical scales.
        These values are descriptive only, with no numerical acceptance test.
        The existing global relative residual is reported separately.
        """
        equilibrium = residuals[:primal_size]
        constraints = residuals[primal_size:]
        equilibrium_text = (
            f"{np.max(np.abs(equilibrium)):.12e}"
            if equilibrium.size else "not_applicable"
        )
        constraint_text = (
            f"{np.max(np.abs(constraints)):.12e}"
            if constraints.size else "not_applicable"
        )
        return (
            f"equilibrium_residual_abs_inf={equilibrium_text} "
            f"constraint_residual_abs_inf={constraint_text} "
            "residual_check=diagnostic_only"
        )

    @staticmethod
    def _relative_solution_change(current: np.ndarray, previous: np.ndarray) -> float:
        """Relative Euclidean difference of two solutions in original coordinates."""
        current_norm = float(np.linalg.norm(current))
        previous_norm = float(np.linalg.norm(previous))
        difference_norm = float(np.linalg.norm(current - previous))
        denominator = max(current_norm, previous_norm)
        return difference_norm / denominator if denominator else 0.0

    def solve(
        self,
        system: AugmentedLinearConstraintSystem,
    ) -> AugmentedConstraintSolution:
        matrix = system.matrix.tocsr()
        rhs = np.asarray(
            system.rhs,
            dtype=float,
        )

        if matrix.shape[0] != matrix.shape[1]:
            raise ValueError(
                "augmented matrix must be square"
            )

        if rhs.shape != (matrix.shape[0],):
            raise ValueError(
                "augmented rhs size does not match matrix"
            )

        if not np.all(np.isfinite(matrix.data)):
            raise ValueError(
                "augmented matrix contains non-finite values"
            )

        if not np.all(np.isfinite(rhs)):
            raise ValueError(
                "augmented rhs contains non-finite values"
            )

        self._print_structural_matrix_diagnostic(system)

        runs = self._automatic_sparse_solve_many(
            matrix, rhs, primal_size=system.primal_size,
            equilibration_iterations=(self.equilibration_iterations,),
        )
        try:
            try:
                _, solution = next(runs)
            except StopIteration as exc:
                raise RuntimeError(
                    "augmented linear solve failed at the requested equilibration iteration"
                ) from exc
        finally:
            runs.close()

        q, lagrange = system.split_solution(
            solution
        )

        (
            residuals,
            residual_mean,
            residual_standard_deviation,
            equation_term_scale,
        ) = self._verification(
            matrix,
            solution,
            rhs,
        )

        relative_residual = self._relative_kkt_residual(
            residuals, solution, rhs, self._original_kkt_infinity_norm(matrix)
        )
        print(
            "[kkt-solution-diagnostic] "
            f"iterations={self.equilibration_iterations} "
            f"relative_residual_inf={relative_residual:.12e} "
            f"{self._block_residual_diagnostic(residuals, system.primal_size)} "
            "relative_solution_change_2=not_applicable",
            flush=True,
        )

        return AugmentedConstraintSolution(
            primal=q,
            lagrange=lagrange,
            augmented=solution,
            residuals=residuals,
            residual_mean=residual_mean,
            residual_standard_deviation=residual_standard_deviation,
            equation_term_scale=equation_term_scale,
        )

    def solve_many(
        self,
        system: AugmentedLinearConstraintSystem,
        *,
        equilibration_iterations,
    ) -> Iterator[tuple[int, AugmentedConstraintSolution]]:
        """Yield ``(iterations, solution)`` for successful sweep checkpoints.

        Structural validation and diagnostics are performed once. A failed
        candidate produces no yielded solution; later requested iteration
        counts are still attempted. If no requested candidate succeeds, the
        method raises ``RuntimeError`` after all candidates have been tried.
        """

        requested = tuple(
            sorted(set(int(value) for value in equilibration_iterations))
        )
        if not requested or requested[0] < 0:
            raise ValueError(
                "equilibration_iterations must contain values >= 0"
            )

        matrix = system.matrix.tocsr()
        rhs = np.asarray(system.rhs, dtype=float)

        if matrix.shape[0] != matrix.shape[1]:
            raise ValueError(
                "augmented matrix must be square"
            )
        if rhs.shape != (matrix.shape[0],):
            raise ValueError(
                "augmented rhs size does not match matrix"
            )
        if not np.all(np.isfinite(matrix.data)):
            raise ValueError(
                "augmented matrix contains non-finite values"
            )
        if not np.all(np.isfinite(rhs)):
            raise ValueError(
                "augmented rhs contains non-finite values"
            )

        self._print_structural_matrix_diagnostic(system)

        successful = 0
        previous_solution = None
        previous_iterations = None
        matrix_infinity_norm = self._original_kkt_infinity_norm(matrix)
        for iterations, solution in self._automatic_sparse_solve_many(
            matrix,
            rhs,
            primal_size=system.primal_size,
            equilibration_iterations=requested,
        ):
            try:
                q, lagrange = system.split_solution(solution)
                (
                    residuals,
                    residual_mean,
                    residual_standard_deviation,
                    equation_term_scale,
                ) = self._verification(
                    matrix,
                    solution,
                    rhs,
                )
            except RuntimeError as exc:
                print(
                    "[kkt-equilibration] "
                    f"iterations={iterations} verification failed: {exc}; "
                    "continuing with later requested iterations",
                    flush=True,
                )
                continue

            relative_residual = self._relative_kkt_residual(
                residuals, solution, rhs, matrix_infinity_norm
            )
            if previous_solution is None:
                change_text = "not_applicable"
                previous_text = "none"
            else:
                change_text = (
                    f"{self._relative_solution_change(solution, previous_solution):.12e}"
                )
                previous_text = str(previous_iterations)
            print(
                "[kkt-solution-diagnostic] "
                f"iterations={iterations} "
                f"relative_residual_inf={relative_residual:.12e} "
                f"{self._block_residual_diagnostic(residuals, system.primal_size)} "
                f"previous_iterations={previous_text} "
                f"relative_solution_change_2={change_text}",
                flush=True,
            )
            # Keep only one previous solution vector, not all checkpoint vectors.
            # Copy before yielding so callers cannot alter the comparison baseline.
            previous_solution = solution.copy()
            previous_iterations = iterations
            successful += 1
            yield iterations, AugmentedConstraintSolution(
                primal=q,
                lagrange=lagrange,
                augmented=solution,
                residuals=residuals,
                residual_mean=residual_mean,
                residual_standard_deviation=residual_standard_deviation,
                equation_term_scale=equation_term_scale,
            )

        if successful == 0:
            raise RuntimeError(
                "all requested equilibration solves failed"
            )

