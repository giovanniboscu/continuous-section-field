"""Conforming local interior enrichment of L9 on prismatic CSF quadrilaterals.

The existing L9 basis and its global numbering are preserved. Each selected
polygon receives independent interior modes
    (1-a^2)(1-b^2) P_i(a) P_j(b),
where P_i denotes the Legendre polynomial in natural coordinates. The (0,0)
mode already belongs to L9 and is excluded. No new interface DOFs exist.
"""
from __future__ import annotations

from collections import Counter
from functools import lru_cache
import math
from numbers import Integral

import numpy as np
from numpy.polynomial import Legendre, Polynomial

from csf.cuf.core.basis import CUFBasis
from csf.cuf.core.basis_plugins import (
    CUFBasisPlugin,
    get_cuf_basis_plugin,
    register_cuf_basis_plugin,
)


class HierarchicalL9Basis(CUFBasis):
    """L9 traces with independent hierarchical interior modes per CSF polygon."""

    def __init__(self, base, section_provider, polygon_orders):
        self._base = base
        self._x0, self._x1 = map(float, section_provider.longitudinal_domain())
        if base.provides_longitudinal_derivative:
            raise ValueError("lagrangeL9_hierarchical currently requires prismatic geometry")
        self._domains = tuple(base.domains)
        if not isinstance(polygon_orders, dict):
            raise ValueError("polygon_orders must map a CSF polygon name to an integer degree")
        # CSF may label interpolated polygons "S0_name:S1_name".
        inspect = getattr(section_provider, "inspect_section_entities", None)
        if callable(inspect):
            declared = {int(e["idx"])+1: e["s0_name"] for e in inspect(self._x0)}
            self._names = tuple(declared[d.domain_id] for d in self._domains)
        else:
            self._names = tuple(d.name for d in self._domains)
        counts = Counter(self._names)
        for name, degree in polygon_orders.items():
            if not isinstance(name, str) or counts[name] != 1:
                raise ValueError(f"Unknown or ambiguous CSF polygon name: {name!r}")
            if isinstance(degree, bool) or not isinstance(degree, Integral) or degree < 2:
                raise ValueError(f"{name}: polygon degree must be an integer >= 2")
        self._orders = tuple(int(polygon_orders.get(name, 2)) for name in self._names)
        self.order = max(self._orders, default=2)
        # Interior terms must be supported by active material, not voids.
        for x in (self._x0, self._x1):
            for raw in section_provider.domains(x):
                if self._orders[int(raw.domain_id)-1] > 2:
                    weight = getattr(raw, "weightabs", None)
                    if weight is not None and (not math.isfinite(float(weight))
                                               or float(weight) <= 0):
                        raise ValueError(f"{raw.name}: cannot enrich an inactive domain")
        self._vertices = np.asarray([d.vertices for d in self._domains], dtype=float)
        self._vertices.setflags(write=False)
        # A regular convex bilinear quadrilateral has a nonzero Jacobian of
        # constant sign at its four natural corners. The determinant is affine
        # in the natural coordinates, so this also excludes folded maps.
        for domain, vertices in zip(self._domains, self._vertices):
            determinants = np.array([
                np.linalg.det(self._jacobian(vertices, a, b))
                for a, b in ((-1.,-1.), (1.,-1.), (1.,1.), (-1.,1.))
            ])
            scale = np.max(np.ptp(vertices, axis=0))
            floor = 64 * np.finfo(float).eps * scale**2
            if (not np.all(np.isfinite(determinants))
                    or not (np.all(determinants > floor)
                            or np.all(determinants < -floor))):
                raise ValueError(f"{domain.name}: invalid or folded quadrilateral")

        self._modes = []
        self._domain_modes = {}
        for domain, degree in zip(self._domains, self._orders):
            modes = []
            for i in range(degree - 1):
                for j in range(degree - 1):
                    if i == 0 and j == 0:
                        continue
                    modes.append((len(self._modes), i, j))
                    self._modes.append((domain.domain_id, i, j))
            self._domain_modes[domain.domain_id] = tuple(modes)
        self._modes = tuple(self._modes)
        self._legendre = tuple(Legendre.basis(i) for i in range(self.order - 1))
        self._legendre_derivatives = tuple(p.deriv() for p in self._legendre)

    @property
    def size(self):
        return self._base.size + len(self._modes)

    @property
    def base_size(self):
        return self._base.size

    @property
    def domain_orders(self):
        return tuple((d.domain_id, self._names[d.domain_id-1], p) for d, p in zip(self._domains, self._orders))

    @property
    def enrichment_modes(self):
        """One record per new term: (one-based CSF domain_id, Legendre i, j)."""
        return self._modes

    def _check_tau(self, tau):
        if isinstance(tau, bool) or not isinstance(tau, Integral) or not 1 <= tau <= self.size:
            raise IndexError(f"tau must be an integer in 1..{self.size}")

    def _check_x(self, x):
        if x is not None and (not math.isfinite(float(x))
                              or not self._x0 <= float(x) <= self._x1):
            raise ValueError("x is outside the CSF longitudinal domain")

    @staticmethod
    def _jacobian(vertices, a, b):
        d_a = 0.25 * np.array([-(1-b), 1-b, 1+b, -(1+b)])
        d_b = 0.25 * np.array([-(1-a), -(1+a), 1+a, 1-a])
        # columns: derivative of (y,z) with respect to a and b
        return np.column_stack((d_a @ vertices, d_b @ vertices))

    def _factors(self, t, count):
        # Factored evaluation makes the new modes exactly zero at +/-1.
        h = 1.0 - t*t
        p = np.array([f(t) for f in self._legendre[:count]])
        dp = np.array([f(t) for f in self._legendre_derivatives[:count]])
        return h*p, h*dp - 2*t*p

    @lru_cache(maxsize=2048)
    def _extra_rows(self, y, z):
        """Return (matched domains, values, dy, dz) for all extra terms."""
        values = np.zeros(len(self._modes), dtype=float)
        dy = np.zeros_like(values)
        dz = np.zeros_like(values)
        matches = self._base.locate_domains(y, z, x=self._x0)
        if len(matches) != 1:
            # Outside the section or on its internal skeleton, all bubbles
            # vanish. Derivatives on internal interfaces require a side.
            return matches, values, dy, dz
        domain_id = matches[0]
        modes = self._domain_modes[domain_id]
        if not modes:
            return matches, values, dy, dz
        a, b = self._base.natural_coordinates(domain_id, y, z, x=self._x0)
        count = self._orders[domain_id - 1] - 1
        ha, dha = self._factors(a, count)
        hb, dhb = self._factors(b, count)
        J = self._jacobian(self._vertices[domain_id - 1], a, b)
        columns = np.array([m[0] for m in modes], dtype=int)
        i = np.array([m[1] for m in modes], dtype=int)
        j = np.array([m[2] for m in modes], dtype=int)
        values[columns] = ha[i] * hb[j]
        gradients = np.linalg.solve(J.T, np.stack((dha[i]*hb[j], ha[i]*dhb[j])))
        dy[columns], dz[columns] = gradients
        return matches, values, dy, dz

    @staticmethod
    def _select_extra(rows, derivative):
        if derivative is None:
            return rows[1]
        if len(rows[0]) > 1:
            raise ValueError("Transverse derivatives on a shared CSF interface "
                             "are polygon-side dependent; select a one-sided point")
        return rows[2 if derivative == "y" else 3]

    def value(self, tau, y, z, *, x=None):
        self._check_tau(tau)
        self._check_x(x)
        if tau <= self.base_size:
            return self._base.value(tau, y, z, x=x)
        rows = self._extra_rows(float(y), float(z))
        return float(rows[1][tau - self.base_size - 1])

    def derivative(self, tau, direction, y, z, *, x=None):
        self._check_tau(tau)
        self._check_x(x)
        if direction not in ("y", "z"):
            raise ValueError("direction must be 'y' or 'z'")
        if tau <= self.base_size:
            return self._base.derivative(tau, direction, y, z, x=x)
        rows = self._extra_rows(float(y), float(z))
        return float(self._select_extra(rows, direction)[tau - self.base_size - 1])

    def compile_factors(self, factors):
        """Reuse the L9 factor evaluator and evaluate all local modes together."""
        entries = tuple(factors)
        base_positions, base_keys, extra = [], [], []
        for pos, (tau, derivative) in enumerate(entries):
            self._check_tau(tau)
            if derivative not in (None, "y", "z"):
                raise ValueError("prismatic factors must be None, 'y' or 'z'")
            if tau <= self.base_size:
                base_positions.append(pos)
                base_keys.append((tau, derivative))
            else:
                extra.append((pos, tau-self.base_size-1, derivative))
        base_plan = self._base.compile_factors(base_keys) if base_keys else None
        base_positions = np.asarray(base_positions, dtype=int)

        def evaluate(y, z, *, x=None):
            self._check_x(x)
            result = np.empty(len(entries), dtype=float)
            if base_plan is not None:
                result[base_positions] = base_plan(y, z, x=x)
            if extra:
                rows = self._extra_rows(float(y), float(z))
                for pos, idx, derivative in extra:
                    result[pos] = self._select_extra(rows, derivative)[idx]
            return result
        return evaluate

    def compiled_transverse_representation(self):
        """Exact natural-coordinate polynomial export using existing NPZ v5.

        Equal endpoint vertices represent a prismatic field. Keeping powers in
        [-1,1]^2 avoids expanding high-degree bubbles into dimensional powers.
        """
        if not self._modes:
            return self._base.compiled_transverse_representation()
        width = self.order + 1
        coeff = np.zeros((len(self._domains), self.size, width, width), dtype=float)
        # Recover the exact quadratic L9 coefficients from its public local
        # shape evaluator on the tensor cardinal grid. All operations here
        # involve the exactly representable nodes -1, 0, 1.
        grid = (-1., 0., 1.)
        inverse = np.linalg.inv(np.vander(grid, N=3, increasing=True))
        values = np.array([[self._base.local_shape_values(a, b)
                            for b in grid] for a in grid])
        local = np.einsum("pa,qb,abt->tpq", inverse, inverse, values)
        for k, connectivity in enumerate(self._base.connectivity):
            for i, tau in enumerate(connectivity):
                coeff[k, tau-1, :3, :3] = local[i]
        h = Polynomial((1., 0., -1.))
        polys = [(h * p.convert(kind=Polynomial)).coef for p in self._legendre]
        for index, (domain_id, i, j) in enumerate(self._modes, self.base_size):
            c = np.outer(polys[i], polys[j])
            coeff[domain_id-1, index, :c.shape[0], :c.shape[1]] = c
        return {
            "kind": "domain_natural_power_affine_x",
            "x_bounds": np.asarray((self._x0, self._x1)),
            "domain_vertex_endpoints": np.stack((self._vertices, self._vertices)),
            "coefficients": coeff,
        }


def build(*, order, section_provider, continuous_section_field, options):
    if order != 2:
        raise ValueError("Set cuf.order: 2 for the underlying L9 expansion; "
                         "set local degrees through basis_options.polygon_orders")
    opts = dict(options)
    polygon_orders = opts.pop("polygon_orders", {})
    # Other options, if provided, belong to the existing L9 plugin.
    # It validates its own options.
    base = get_cuf_basis_plugin("lagrangeL9").build(
        order=2, section_provider=section_provider,
        continuous_section_field=continuous_section_field, options=opts)
    return HierarchicalL9Basis(base, section_provider, polygon_orders)


register_cuf_basis_plugin(CUFBasisPlugin(
    name="lagrangeL9_hierarchical",
    builder=build,
    section_gauss_minimum=lambda basis: basis.order + 1,
    longitudinal_transverse_degree=lambda basis: 0,
))
