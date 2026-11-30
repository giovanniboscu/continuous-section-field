# Version: CSF-CUF numerics package reorganization v1 - 2026-09-30
# OPT-04-SL: compiled hierarchical Lagrange factor evaluation
"""Scaled hierarchical Serendipity-Lagrange transverse basis."""

from __future__ import annotations

import math

from csf.cuf.core.basis import CUFBasis, SerendipityLagrangeReferenceBasis


class ScaledLagrangeBasis(CUFBasis):
    """
    Hierarchical Serendipity-Lagrange basis in scaled coordinates.

    The physical coordinates are converted to reference coordinates as:

        xi  = y / y_scale
        eta = z / z_scale

    The underlying reference basis constructs the complete hierarchy
    associated with the requested order.
    """

    # OPT-04-SL: opt in to the existing sectional compiled-factor protocol.
    # The fixed global scales make dF/dx identically zero.
    supports_compiled_longitudinal_factors = True

    def compile_factors(self, factors):
        """Compile an ordered sequence of (tau, derivative) requests.

        Share each reference polynomial and its derivative among all requested
        hierarchical functions at the current point.  The plan contains only
        basis definitions and polynomial indices, never geometry, material,
        quadrature coordinates or previously evaluated values.  The scalar
        value/derivative API remains the independent reference path.
        """
        reference = self._reference_basis
        y_scale, z_scale = self.scales
        polynomial_keys = []
        polynomial_indices = {}
        tau_rows = {}
        evaluation_plan = []
        output_plan = []

        def polynomial_index(order, argument):
            # Arguments: xi, eta, -xi, -eta.  Keep the negative arguments
            # distinct; do not exploit parity or reorder root products.
            key = (order, argument)
            if key not in polynomial_indices:
                polynomial_indices[key] = len(polynomial_keys)
                polynomial_keys.append(key)
            return polynomial_indices[key]

        components = {None: 0, "y": 1, "z": 2, "x": 0}
        for tau, direction in factors:
            if direction not in components:
                raise ValueError(
                    "derivative selector must be None, 'x', 'y', or 'z'"
                )
            kind, r, side, n, m = reference.definition(tau)
            if direction == "x":
                # Row zero is reserved for the exact longitudinal zero.
                output_plan.append((0, 0))
                continue

            if tau not in tau_rows:
                if kind == "I":
                    a, b = reference._CORNERS[side - 1]
                    entry = (0, a, b)
                elif kind in ("IIA", "IIB"):
                    if side not in (1, 2, 3, 4):
                        raise RuntimeError("invalid SL edge index")
                    entry = (side, polynomial_index(r, side - 1), None)
                elif kind == "III":
                    entry = (5, polynomial_index(n, 0), polynomial_index(m, 1))
                else:
                    raise RuntimeError(f"unsupported SL function type {kind!r}")
                evaluation_plan.append(entry)
                tau_rows[tau] = len(evaluation_plan)

            output_plan.append((tau_rows[tau], components[direction]))

        polynomial_keys = tuple(polynomial_keys)
        evaluation_plan = tuple(evaluation_plan)
        output_plan = tuple(output_plan)
        if not evaluation_plan:
            zeros = (0.0,) * len(output_plan)

            def evaluate_zeros(y, z, *, x=None):
                return zeros

            return evaluate_zeros

        evaluate_polynomial = reference._p

        def evaluate(y, z, *, x=None):
            xi = float(y) / y_scale
            eta = float(z) / z_scale
            arguments = (xi, eta, -xi, -eta)
            # Use the original root-product recurrence, in its original order.
            polynomials = [
                evaluate_polynomial(order, arguments[argument])
                for order, argument in polynomial_keys
            ]
            rows = [(0.0, 0.0, 0.0)]

            # These expressions deliberately mirror _evaluate_reference in
            # core/basis.py, including operation order and signs.  Only shared
            # polynomial evaluations and request dispatch are hoisted.
            for kind, a, b in evaluation_plan:
                if kind == 0:
                    xi_s, eta_s = a, b
                    row = (
                        0.25 * (1.0 + xi_s * xi) * (1.0 + eta_s * eta),
                        0.25 * xi_s * (1.0 + eta_s * eta),
                        0.25 * eta_s * (1.0 + xi_s * xi),
                    )
                elif kind == 1:
                    p, dp = polynomials[a]
                    row = (
                        0.5 * (1.0 - eta) * p,
                        0.5 * (1.0 - eta) * dp,
                        -0.5 * p,
                    )
                elif kind == 2:
                    p, dp = polynomials[a]
                    row = (
                        0.5 * (1.0 + xi) * p,
                        0.5 * p,
                        0.5 * (1.0 + xi) * dp,
                    )
                elif kind == 3:
                    p, dp_argument = polynomials[a]
                    row = (
                        0.5 * (1.0 + eta) * p,
                        -0.5 * (1.0 + eta) * dp_argument,
                        0.5 * p,
                    )
                elif kind == 4:
                    p, dp_argument = polynomials[a]
                    row = (
                        0.5 * (1.0 - xi) * p,
                        -0.5 * p,
                        -0.5 * (1.0 - xi) * dp_argument,
                    )
                else:  # kind == 5: interior bubble
                    p_xi, dp_xi = polynomials[a]
                    p_eta, dp_eta = polynomials[b]
                    row = (
                        p_xi * p_eta,
                        dp_xi * p_eta,
                        p_xi * dp_eta,
                    )
                rows.append(row)

            # Preserve division by the actual scale, not multiplication by
            # a precomputed reciprocal (which could change rounding).
            return [
                rows[row][0] if component == 0 else
                rows[row][1] / y_scale if component == 1 else
                rows[row][2] / z_scale
                for row, component in output_plan
            ]

        return evaluate

    def __init__(
        self,
        *,
        order: int,
        y_scale: float,
        z_scale: float,
    ) -> None:
        """Construct the scaled hierarchical basis."""

        if not isinstance(order, int):
            raise TypeError(
                "scaled_lagrange order must be an integer"
            )

        if order < 1:
            raise ValueError(
                "scaled_lagrange order must be >= 1"
            )

        y_scale = float(y_scale)
        z_scale = float(z_scale)

        if not math.isfinite(y_scale) or y_scale <= 0.0:
            raise ValueError(
                "y_scale must be positive and finite"
            )

        if not math.isfinite(z_scale) or z_scale <= 0.0:
            raise ValueError(
                "z_scale must be positive and finite"
            )

        # This object owns the hierarchical term definitions,
        # reference values, and reference derivatives.
        self._reference_basis = (
            SerendipityLagrangeReferenceBasis(order)
        )

        self._y_scale = y_scale
        self._z_scale = z_scale



    @property
    def order(self) -> int:
        """Return the hierarchy order requested by the YAML file."""

        return self._reference_basis.order

    @property
    def size(self) -> int:
        """Return the total number of transverse expansion functions."""

        return self._reference_basis.size

    @property
    def scales(self) -> tuple[float, float]:
        """Return the fixed transverse coordinate scales."""

        return self._y_scale, self._z_scale

    def definition(self, tau: int):
        """Return the hierarchical definition associated with tau."""

        return self._reference_basis.definition(tau)

    


    def value(
        self,
        tau: int,
        y: float,
        z: float,
        *,
        x: float | None = None,
    ) -> float:
        """
        Evaluate one basis function at physical coordinates.

        The current expansion uses fixed global scales and therefore
        does not depend explicitly on x.
        """

        xi = float(y) / self._y_scale
        eta = float(z) / self._z_scale

        return float(
            self._reference_basis.value(
                tau,
                xi,
                eta,
            )
        )

    def derivative(
        self,
        tau: int,
        direction: str,
        y: float,
        z: float,
        *,
        x: float | None = None,
    ) -> float:
        """
        Evaluate one physical transverse derivative.

        The reference derivatives are converted through:

            d/dy = (1/y_scale) d/dxi
            d/dz = (1/z_scale) d/deta
        """

        xi = float(y) / self._y_scale
        eta = float(z) / self._z_scale

        if direction == "y":
            derivative_xi = (
                self._reference_basis.derivative(
                    tau,
                    "y",
                    xi,
                    eta,
                )
            )

            return float(
                derivative_xi / self._y_scale
            )

        if direction == "z":
            derivative_eta = (
                self._reference_basis.derivative(
                    tau,
                    "z",
                    xi,
                    eta,
                )
            )

            return float(
                derivative_eta / self._z_scale
            )

        raise ValueError(
            "direction must be 'y' or 'z'"
        )
