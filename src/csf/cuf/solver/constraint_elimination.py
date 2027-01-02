"""Structural and numerical analysis for direct elimination of linear constraints."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterator
import warnings

import numpy as np
from scipy.sparse import csr_matrix, issparse
from scipy.linalg import svd
from scipy.sparse.csgraph import connected_components, structural_rank
from scipy.sparse.linalg import MatrixRankWarning


@dataclass(frozen=True)
class DirectConstraintSupport:
    """Active primal columns and the corresponding square constraint block."""

    columns: np.ndarray
    block: csr_matrix


def analyze_direct_constraint_support(
    constraint_matrix,
) -> tuple[DirectConstraintSupport | None, str]:
    """Find a structurally admissible direct-elimination candidate.

    The input is the sparse matrix A in A q = b, not the augmented system.
    Column indices refer to the original primal vector q. Exact stored zeros
    and duplicate entries cancelling to zero do not count as active terms.
    No numerical threshold is used to delete nonzero coefficients.

    A positive result is necessary but not sufficient for direct elimination:
    a structurally nonsingular square block can still be numerically singular.
    """
    if not issparse(constraint_matrix):
        raise TypeError("constraint matrix must be sparse")

    # Work on a private copy of the constraint block only, not the stiffness.
    A = csr_matrix(constraint_matrix, copy=True)
    m, n = A.shape
    if not np.all(np.isfinite(A.data)):
        raise ValueError("constraint matrix contains non-finite values")
    if m == 0:
        return None, "no-constraints"

    A.sum_duplicates()
    if not np.all(np.isfinite(A.data)):
        raise ValueError(
            "constraint matrix contains non-finite coefficients after summation"
        )
    A.eliminate_zeros()
    A.sort_indices()

    columns = np.unique(A.indices)
    if columns.size != m:
        return None, "active-column-count-differs-from-constraint-count"

    block = A[:, columns].tocsr()
    if structural_rank(block) != m:
        return None, "structurally-rank-deficient-constraint-block"

    columns.setflags(write=False)
    return DirectConstraintSupport(columns=columns, block=block), "candidate"


@dataclass(frozen=True)
class _DenseConstraintFactor:
    """Singular-value factorization of one independent square block."""

    rows: np.ndarray
    columns: np.ndarray
    u: np.ndarray
    singular_values: np.ndarray
    vh: np.ndarray


@dataclass(frozen=True)
class DirectConstraintFactorization:
    """Reusable factors of the square block in the original row/column order."""

    size: int
    scalar_rows: np.ndarray
    scalar_columns: np.ndarray
    scalar_values: np.ndarray
    dense_blocks: tuple[_DenseConstraintFactor, ...]
    condition_number_2: float

    def solve(self, rhs: np.ndarray, *, transpose: bool = False) -> np.ndarray:
        """Solve Cc x = rhs, or Cc.T x = rhs, without forming an inverse."""
        rhs = np.asarray(rhs, dtype=np.float64)
        if rhs.shape != (self.size,):
            raise ValueError("constraint right-hand side has inconsistent size")
        if not np.all(np.isfinite(rhs)):
            raise ValueError("constraint right-hand side contains non-finite values")

        result = np.empty(self.size, dtype=np.float64)
        with np.errstate(divide="raise", invalid="raise", over="raise"):
            if transpose:
                result[self.scalar_rows] = (
                    rhs[self.scalar_columns] / self.scalar_values
                )
                for factor in self.dense_blocks:
                    result[factor.rows] = factor.u @ (
                        (factor.vh @ rhs[factor.columns]) / factor.singular_values
                    )
            else:
                result[self.scalar_columns] = (
                    rhs[self.scalar_rows] / self.scalar_values
                )
                for factor in self.dense_blocks:
                    result[factor.columns] = factor.vh.T @ (
                        (factor.u.T @ rhs[factor.rows]) / factor.singular_values
                    )

        if not np.all(np.isfinite(result)):
            raise FloatingPointError("constraint solve produced non-finite values")
        return result


def _constraint_components(block: csr_matrix):
    """Group rows and columns connected by exact nonzero coefficients.

    The bipartite graph is intentionally one-directional in storage. The
    connected-components algorithm treats it as undirected, so no dense
    adjacency matrix or explicit second copy of the edges is needed here.
    """
    m = block.shape[0]
    adjacency = csr_matrix(
        (
            np.ones(block.nnz, dtype=np.int8),
            block.indices.astype(np.int64, copy=False) + m,
            np.concatenate(
                (block.indptr, np.full(m, block.nnz, dtype=block.indptr.dtype))
            ),
        ),
        shape=(2 * m, 2 * m),
    )
    count, labels = connected_components(adjacency, directed=False)
    return count, labels[:m], labels[m:]


def factor_direct_constraint_support(
    support: DirectConstraintSupport,
    *,
    available_memory_bytes: int | None,
) -> tuple[DirectConstraintFactorization | None, str]:
    """Factor a structural candidate and check numerical conditioning.

    The singular values of independent blocks form the singular values of
    the complete square block (row/column permutations preserve them).
    Single-entry blocks are handled analytically without dense matrices.

    Direct elimination is deliberately conservative: reject candidates
    whose smallest-to-largest singular-value ratio is below sqrt(eps),
    where eps is float64 machine epsilon. The criterion limits the estimated
    condition-related loss of precision to roughly half the available digits;
    it is a routing criterion, not a residual acceptance tolerance.

    Memory is checked before graph construction and each dense factorization.
    The estimates include working copies and retained factors; they are
    conservative estimates, not a guarantee of actual process peak memory.
    Unknown memory permits the permutation/diagonal path only.
    """
    block = support.block
    m = block.shape[0]
    if m == 0 or block.shape != (m, m):
        raise ValueError("direct-constraint candidate must be nonempty and square")

    budget = (
        None if available_memory_bytes is None
        else max(0, int(available_memory_bytes))
    )
    # Approximate four graph-sized index/data work areas (64 bytes per
    # edge) and linear-sized labels, row pointers and ordering vectors.
    graph_peak = 64 * int(block.nnz) + 128 * m
    epsilon_limit = np.sqrt(np.finfo(np.float64).eps)

    if budget is not None and 128 * m > budget:
        return None, "constraint-factorization-memory-budget"

    try:
        # A structurally full-rank matrix with exactly one entry per row is
        # a permutation of a diagonal matrix. No graph or SVD is necessary.
        if np.all(np.diff(block.indptr) == 1):
            scalar_rows = np.arange(m, dtype=np.intp)
            scalar_columns = block.indices.astype(np.intp, copy=True)
            scalar_values = block.data.astype(np.float64, copy=True)
            groups = ()
        else:
            if budget is None or graph_peak > budget:
                return None, "constraint-graph-memory-budget"

            count, row_labels, column_labels = _constraint_components(block)
            row_sizes = np.bincount(row_labels, minlength=count)
            column_sizes = np.bincount(column_labels, minlength=count)
            if not np.array_equal(row_sizes, column_sizes) or np.any(row_sizes == 0):
                return None, "non-square-independent-constraint-block"

            row_order = np.argsort(row_labels, kind="stable")
            column_order = np.argsort(column_labels, kind="stable")
            offsets = np.concatenate(([0], np.cumsum(row_sizes)))
            singles = np.flatnonzero(row_sizes == 1)
            scalar_rows = row_order[offsets[singles]]
            scalar_columns = column_order[offsets[singles]]
            scalar_values = (
                np.asarray(block[scalar_rows, scalar_columns], dtype=np.float64).ravel()
                if singles.size else np.empty(0, dtype=np.float64)
            )
            groups = tuple(
                (
                    row_order[offsets[group]:offsets[group + 1]],
                    column_order[offsets[group]:offsets[group + 1]],
                )
                for group in np.flatnonzero(row_sizes > 1)
            )

        scalar_magnitudes = np.abs(scalar_values)
        smallest = float(np.min(scalar_magnitudes)) if scalar_values.size else np.inf
        largest = float(np.max(scalar_magnitudes)) if scalar_values.size else 0.0
        if not np.all(np.isfinite(scalar_magnitudes)):
            return None, "non-finite-constraint-singular-values"

        factors = []
        # Account for retained linear-sized graph/group/solution metadata.
        retained = 128 * m
        for rows, columns in groups:
            size = int(rows.size)
            # Twelve float64 matrix-sized buffers cover sparse extraction,
            # dense conversion, singular vectors, LAPACK workspace and copies.
            # Add linear workspace and factors retained from preceding blocks.
            peak = retained + 12 * 8 * size * size + 256 * size
            if budget is None or peak > budget:
                return None, "constraint-factorization-memory-budget"

            dense = np.asarray(
                block[rows, :][:, columns].toarray(order="F"),
                dtype=np.float64,
                order="F",
            )
            u, singular_values, vh = svd(
                dense,
                full_matrices=False,
                overwrite_a=True,
                check_finite=False,
                lapack_driver="gesdd",
            )
            del dense
            if not np.all(np.isfinite(singular_values)):
                return None, "non-finite-constraint-singular-values"
            smallest = min(smallest, float(singular_values[-1]))
            largest = max(largest, float(singular_values[0]))
            if largest <= 0.0 or smallest / largest < epsilon_limit:
                return None, "numerically-singular-or-ill-conditioned-constraint-block"
            factors.append(_DenseConstraintFactor(rows, columns, u, singular_values, vh))
            retained += u.nbytes + singular_values.nbytes + vh.nbytes

        if largest <= 0.0 or smallest / largest < epsilon_limit:
            return None, "numerically-singular-or-ill-conditioned-constraint-block"

        return DirectConstraintFactorization(
            size=m,
            scalar_rows=scalar_rows,
            scalar_columns=scalar_columns,
            scalar_values=scalar_values,
            dense_blocks=tuple(factors),
            condition_number_2=largest / smallest,
        ), "factorized"
    except MemoryError:
        return None, "constraint-factorization-memory-error"
    except np.linalg.LinAlgError:
        return None, "constraint-factorization-failed"


@dataclass(frozen=True)
class DirectReducedSystem:
    """Equilibrium system restricted to the unconstrained primal coefficients."""

    matrix: csr_matrix
    rhs: np.ndarray
    free_columns: np.ndarray
    constrained_columns: np.ndarray
    prescribed: np.ndarray


# Bound temporary entry arrays without imposing any numerical filtering.
_REDUCTION_CHUNK_ENTRIES = 1_000_000


def _reduced_row_chunks(matrix, primal_size, free_mask, column_map):
    """Yield bounded chunks of entries belonging to free rows and columns."""
    pointers = matrix.indptr[:primal_size + 1]
    row_start = 0
    while row_start < primal_size:
        first = int(pointers[row_start])
        target = first + _REDUCTION_CHUNK_ENTRIES
        row_stop = min(
            primal_size,
            max(row_start + 1, int(np.searchsorted(pointers, target, side="right")) - 1),
        )
        selected_rows = free_mask[row_start:row_stop]
        if np.any(selected_rows):
            last = int(pointers[row_stop])
            mapped = column_map[matrix.indices[first:last]]
            keep = mapped >= 0
            if not np.all(selected_rows):
                keep &= np.repeat(
                    selected_rows, np.diff(pointers[row_start:row_stop + 1])
                )
            yield row_start, row_stop, first, last, mapped, keep
        row_start = row_stop


def _extract_free_stiffness(
    matrix: csr_matrix,
    *,
    primal_size: int,
    free_columns: np.ndarray,
    free_mask: np.ndarray,
    budget: int | None,
) -> tuple[csr_matrix | None, str]:
    """Extract K_ff directly from the augmented CSR storage in two passes.

    The first pass counts the stored coefficients belonging to the free rows
    and columns; the second fills an exactly sized sparse result. This avoids
    materializing the full primal stiffness or an intermediate full row slice.
    Explicit zeros and duplicate coefficients are preserved.
    """
    size = int(free_columns.size)
    if size == 0:
        return csr_matrix((0, 0), dtype=matrix.dtype), "extracted"

    total = int(matrix.shape[0])
    primal_nnz = int(matrix.indptr[primal_size])
    max_row_entries = int(np.diff(matrix.indptr[:primal_size + 1]).max(initial=0))
    chunk_entries = min(
        primal_nnz, max(_REDUCTION_CHUNK_ENTRIES, max_row_entries)
    )
    # Conservative linear/vector and bounded-entry workspace estimate.
    workspace = 128 * (total + 1) + 64 * chunk_entries
    if budget is None or workspace > budget:
        return None, "reduced-system-workspace-memory-budget"

    column_map = np.full(total, -1, dtype=np.intp)
    column_map[free_columns] = np.arange(size, dtype=np.intp)
    row_counts = np.empty(size, dtype=np.int64)
    pointers = matrix.indptr
    row_offset = 0

    for start, stop, first, _, mapped, keep in _reduced_row_chunks(
        matrix, primal_size, free_mask, column_map
    ):
        # Prefix differences also handle rows with no stored entries.
        prefix = np.empty(keep.size + 1, dtype=np.int64)
        prefix[0] = 0
        np.cumsum(keep, dtype=np.int64, out=prefix[1:])
        offsets = pointers[start:stop + 1] - first
        counts = np.diff(prefix[offsets])[free_mask[start:stop]]
        row_counts[row_offset:row_offset + counts.size] = counts
        row_offset += counts.size
        del prefix, offsets, counts, mapped, keep

    if row_offset != size:
        raise RuntimeError("reduced stiffness row count is inconsistent")

    nonzeros = int(np.sum(row_counts, dtype=np.int64))
    index_dtype = (
        np.int32 if max(size, nonzeros) <= np.iinfo(np.int32).max else np.int64
    )
    index_bytes = np.dtype(index_dtype).itemsize
    output_bytes = (
        nonzeros * (matrix.dtype.itemsize + index_bytes)
        + (size + 1) * index_bytes
    )
    if workspace + output_bytes > budget:
        return None, "reduced-system-output-memory-budget"

    indptr = np.empty(size + 1, dtype=index_dtype)
    indptr[0] = 0
    np.cumsum(row_counts, dtype=index_dtype, out=indptr[1:])
    del row_counts
    indices = np.empty(nonzeros, dtype=index_dtype)
    data = np.empty(nonzeros, dtype=matrix.dtype)
    offset = 0

    for _, _, first, last, mapped, keep in _reduced_row_chunks(
        matrix, primal_size, free_mask, column_map
    ):
        count = int(np.count_nonzero(keep))
        indices[offset:offset + count] = mapped[keep]
        data[offset:offset + count] = matrix.data[first:last][keep]
        offset += count
        del mapped, keep

    if offset != nonzeros:
        raise RuntimeError("reduced stiffness coefficient count is inconsistent")

    return csr_matrix((data, indices, indptr), shape=(size, size), copy=False), "extracted"


def build_direct_reduced_system(
    matrix: csr_matrix,
    rhs: np.ndarray,
    *,
    primal_size: int,
    support: DirectConstraintSupport,
    factor: DirectConstraintFactorization,
    available_memory_bytes: int | None,
) -> tuple[DirectReducedSystem | None, str]:
    """Form K_ff q_f = f_f - K_fc q_c from a valid augmented system.

    The supplied support and factor must come from the constraint rows of
    this same augmented matrix. No full-size stiffness or dense copy of it is
    formed. This function prepares, but does not solve, the reduced equilibrium
    system; the original augmented matrix and right-hand side are untouched.
    """
    if not issparse(matrix) or matrix.format != "csr":
        raise TypeError("augmented matrix must be sparse CSR")
    if matrix.dtype.kind not in "fiu":
        raise TypeError("augmented matrix must be real")
    rhs = np.asarray(rhs, dtype=np.float64)
    n = int(primal_size)
    total = int(matrix.shape[0])
    m = total - n
    if n < 0 or m <= 0 or matrix.shape != (total, total):
        raise ValueError("invalid augmented system dimensions")
    if rhs.shape != (total,) or not np.all(np.isfinite(rhs)):
        raise ValueError("invalid augmented right-hand side")
    constrained = np.asarray(support.columns)
    if (
        constrained.shape != (m,)
        or constrained.dtype.kind not in "iu"
        or np.any(constrained < 0)
        or np.any(constrained >= n)
        or np.any(constrained[1:] <= constrained[:-1])
        or support.block.shape != (m, m)
        or factor.size != m
    ):
        raise ValueError("constraint factorization does not match augmented dimensions")

    budget = (
        None if available_memory_bytes is None
        else max(0, int(available_memory_bytes))
    )
    if budget is not None and 128 * (total + 1) > budget:
        return None, "reduced-system-workspace-memory-budget"

    try:
        # The homogeneous case has the exact prescribed solution q_c = 0.
        prescribed = (
            factor.solve(rhs[n:]) if np.any(rhs[n:])
            else np.zeros(m, dtype=np.float64)
        )
        free_mask = np.ones(n, dtype=bool)
        free_mask[constrained] = False
        free = np.flatnonzero(free_mask)

        reduced_rhs = rhs[free]
        if np.any(prescribed):
            # Multiply the original augmented matrix by a vector containing
            # only q_c. The free entries are precisely K_fc @ q_c.
            known = np.zeros(total, dtype=np.float64)
            known[constrained] = prescribed
            reduced_rhs -= (matrix @ known)[free]
            del known
        if not np.all(np.isfinite(reduced_rhs)):
            return None, "non-finite-reduced-right-hand-side"

        reduced_matrix, reason = _extract_free_stiffness(
            matrix,
            primal_size=n,
            free_columns=free,
            free_mask=free_mask,
            budget=budget,
        )
        if reduced_matrix is None:
            return None, reason

        free.setflags(write=False)
        prescribed.setflags(write=False)
        return DirectReducedSystem(
            matrix=reduced_matrix,
            rhs=reduced_rhs,
            free_columns=free,
            constrained_columns=constrained,
            prescribed=prescribed,
        ), "reduced"
    except MemoryError:
        return None, "reduced-system-memory-error"
    except FloatingPointError:
        return None, "non-finite-prescribed-coefficients"


def reconstruct_direct_solution(
    matrix: csr_matrix,
    rhs: np.ndarray,
    reduced: DirectReducedSystem,
    factor: DirectConstraintFactorization,
    free_solution: np.ndarray,
) -> np.ndarray:
    """Recover primal coefficients and original Lagrange multipliers.

    Compute equilibrium reactions using the original augmented matrix and
    recover lambda from Cc.T lambda = f_c - (K q)_c.
    """
    rhs = np.asarray(rhs, dtype=np.float64)
    free_solution = np.asarray(free_solution, dtype=np.float64)
    if free_solution.shape != reduced.rhs.shape:
        raise ValueError("free solution has inconsistent size")
    if not np.all(np.isfinite(free_solution)):
        raise FloatingPointError("free solution contains non-finite values")
    m = factor.size
    n = matrix.shape[0] - m
    if matrix.shape != (n + m, n + m) or rhs.shape != (n + m,):
        raise ValueError("augmented system dimensions are inconsistent")
    if reduced.free_columns.size + reduced.constrained_columns.size != n:
        raise ValueError("reduced coefficient count is inconsistent")

    solution = np.zeros(n + m, dtype=np.float64)
    solution[reduced.free_columns] = free_solution
    solution[reduced.constrained_columns] = reduced.prescribed
    # The multiplier entries are still zero, so the primal entries of the
    # matrix-vector product contain precisely K @ q.
    constrained = reduced.constrained_columns
    multiplier_rhs = rhs[constrained] - (matrix @ solution)[constrained]
    if not np.all(np.isfinite(multiplier_rhs)):
        raise FloatingPointError("non-finite constrained equilibrium reaction")
    solution[n:] = factor.solve(multiplier_rhs, transpose=True)
    if not np.all(np.isfinite(solution)):
        raise FloatingPointError("reconstructed solution contains non-finite values")
    return solution


def _csr_row_ranges(matrix):
    """Cover sparse rows in bounded entry chunks, including empty rows."""
    pointers = matrix.indptr
    row_count = matrix.shape[0]
    start = 0
    while start < row_count:
        first = int(pointers[start])
        stop = min(
            row_count,
            max(
                start + 1,
                int(np.searchsorted(
                    pointers, first + _REDUCTION_CHUNK_ENTRIES, side="right"
                )) - 1,
            ),
        )
        yield start, stop, first, int(pointers[stop])
        start = stop


def _equilibrate_reduced_inplace(matrix, rhs, accumulated_scale):
    """Perform one historical row-maximum congruence scaling, in chunks."""
    row_max = np.zeros(matrix.shape[0], dtype=np.float64)
    for start, stop, first, last in _csr_row_ranges(matrix):
        lengths = np.diff(matrix.indptr[start:stop + 1])
        active = lengths > 0
        if np.any(active):
            offsets = matrix.indptr[start:stop][active] - first
            row_max[start:stop][active] = np.maximum.reduceat(
                np.abs(matrix.data[first:last]), offsets
            )
    if not np.all(np.isfinite(row_max)):
        raise FloatingPointError("non-finite reduced stiffness row maximum")

    step = np.ones_like(row_max)
    active = row_max > 0.0
    with np.errstate(divide="raise", invalid="raise", over="raise", under="ignore"):
        step[active] = 1.0 / np.sqrt(row_max[active])
        # Each entry receives its row factor and its column factor. Only the
        # disposable reduced matrix is changed, not the original system.
        for start, stop, first, last in _csr_row_ranges(matrix):
            rows = np.repeat(step[start:stop], np.diff(matrix.indptr[start:stop + 1]))
            data = matrix.data[first:last]
            data *= rows
            data *= step[matrix.indices[first:last]]
        rhs *= step
        accumulated_scale *= step
    if (
        not np.all(np.isfinite(rhs))
        or not np.all(np.isfinite(accumulated_scale))
        or np.any(accumulated_scale <= 0.0)
    ):
        raise FloatingPointError("invalid reduced equilibration scale")


class DirectReductionFailure(RuntimeError):
    """Numerical failure of a requested reduced solve checkpoint."""


def solve_direct_reduced_many(
    matrix: csr_matrix,
    rhs: np.ndarray,
    reduced: DirectReducedSystem,
    factor: DirectConstraintFactorization,
    *,
    equilibration_iterations,
    solve_linear: Callable[[csr_matrix, np.ndarray], np.ndarray],
    stop_on_failure: bool = False,
) -> Iterator[tuple[int, np.ndarray]]:
    """Progressively equilibrate the reduced system and recover full solutions.

    The caller transfers ownership of reduced.matrix to this generator.
    Its coefficients may be scaled in place to avoid duplicating a potentially
    very large stiffness. Build a fresh reduction before starting a new sweep.
    The original augmented matrix and both original right-hand sides remain
    unchanged. The injected backend solves each requested checkpoint separately.
    """
    requested = tuple(sorted(set(int(v) for v in equilibration_iterations)))
    if not requested or requested[0] < 0:
        raise ValueError("equilibration_iterations must contain values >= 0")

    if reduced.free_columns.size == 0:
        # There is no equilibrium subsystem to factor or equilibrate; report
        # this explicitly rather than pretending to perform redundant solves.
        solution = reconstruct_direct_solution(
            matrix, rhs, reduced, factor, np.empty(0, dtype=np.float64)
        )
        for iterations in requested:
            print(
                "[direct-reduction] "
                f"iterations_requested={iterations} iterations_performed=0 "
                "equilibration=not-applicable-no-free-coefficients",
                flush=True,
            )
            yield iterations, solution.copy()
        return

    stiffness = reduced.matrix.astype(np.float64, copy=False)
    stiffness.sum_duplicates()
    stiffness.sort_indices()
    reduced_rhs = np.array(reduced.rhs, dtype=np.float64, copy=True)
    accumulated_scale = np.ones(stiffness.shape[0], dtype=np.float64)
    current = 0
    successful = 0

    for iterations in requested:
        while current < iterations:
            _equilibrate_reduced_inplace(stiffness, reduced_rhs, accumulated_scale)
            current += 1
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", MatrixRankWarning)
                # Protect the cumulative RHS against backend-side mutation.
                scaled_solution = np.asarray(
                    solve_linear(stiffness, reduced_rhs.copy()), dtype=np.float64
                )
            if scaled_solution.shape != reduced_rhs.shape:
                raise RuntimeError("reduced solver returned an unexpected solution shape")
            with np.errstate(over="raise", invalid="raise"):
                free_solution = accumulated_scale * scaled_solution
            solution = reconstruct_direct_solution(
                matrix, rhs, reduced, factor, free_solution
            )
        except (RuntimeError, FloatingPointError, MemoryError,
                np.linalg.LinAlgError, MatrixRankWarning) as exc:
            if stop_on_failure:
                raise DirectReductionFailure(f"iterations={iterations}: {exc}") from exc
            print(
                "[direct-reduction] "
                f"iterations={iterations} failed: {exc}; "
                "continuing with later requested iterations",
                flush=True,
            )
            continue

        print(
            "[direct-reduction] "
            f"iterations_requested={iterations} iterations_performed={current} "
            f"scale_min={np.min(accumulated_scale):.12e} "
            f"scale_max={np.max(accumulated_scale):.12e}",
            flush=True,
        )
        successful += 1
        yield iterations, solution

    if successful == 0:
        raise DirectReductionFailure("all requested reduced equilibration solves failed")


@dataclass(frozen=True)
class DirectResidualDiagnostic:
    """Original-system diagnostics, split by physical equation type."""

    free_equilibrium_abs_inf: float
    constrained_equilibrium_abs_inf: float
    constraint_abs_inf: float
    free_equilibrium_backward_error: float
    constrained_equilibrium_backward_error: float
    constraint_backward_error: float


def diagnose_direct_solution(
    matrix: csr_matrix,
    rhs: np.ndarray,
    solution: np.ndarray,
    reduced: DirectReducedSystem,
) -> DirectResidualDiagnostic:
    """Measure residuals and componentwise backward errors of original equations.

    For row i the denominator is sum_j(abs(M_ij * x_j)) + abs(rhs_i).
    The maximum error is reported separately for free equilibrium, constrained
    equilibrium and constraint equations. No acceptance threshold is imposed.
    The denominator is formed in bounded sparse chunks, without abs(M) or
    arrays proportional to the complete number of stored coefficients.
    """
    rhs = np.asarray(rhs, dtype=np.float64)
    solution = np.asarray(solution, dtype=np.float64)
    if rhs.shape != (matrix.shape[0],) or solution.shape != (matrix.shape[1],):
        raise ValueError("diagnostic vector dimensions are inconsistent")
    residual = np.asarray(matrix @ solution - rhs, dtype=np.float64)
    if not np.all(np.isfinite(residual)):
        raise FloatingPointError("original-system residual contains non-finite values")

    denominator = np.abs(rhs)
    abs_solution = np.abs(solution)
    for start, stop, first, last in _csr_row_ranges(matrix):
        lengths = np.diff(matrix.indptr[start:stop + 1])
        active = lengths > 0
        if np.any(active):
            offsets = matrix.indptr[start:stop][active] - first
            terms = np.abs(matrix.data[first:last]) * abs_solution[matrix.indices[first:last]]
            denominator[start:stop][active] += np.add.reduceat(terms, offsets)
    if not np.all(np.isfinite(denominator)):
        raise FloatingPointError("original-system equation scale contains non-finite values")

    absolute = np.abs(residual)
    relative = np.zeros_like(absolute)
    np.divide(absolute, denominator, out=relative, where=denominator > 0.0)
    relative[(denominator == 0.0) & (absolute > 0.0)] = np.inf
    n = reduced.free_columns.size + reduced.constrained_columns.size
    free, constrained = reduced.free_columns, reduced.constrained_columns

    def maximum(values):
        return float(np.max(values)) if values.size else 0.0

    return DirectResidualDiagnostic(
        free_equilibrium_abs_inf=maximum(absolute[free]),
        constrained_equilibrium_abs_inf=maximum(absolute[constrained]),
        constraint_abs_inf=maximum(absolute[n:]),
        free_equilibrium_backward_error=maximum(relative[free]),
        constrained_equilibrium_backward_error=maximum(relative[constrained]),
        constraint_backward_error=maximum(relative[n:]),
    )
