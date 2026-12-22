"""Static nodal TE and LE9 assignment for the prismatic"""
from functools import lru_cache

import numpy as np

from csf.cuf.core.basis import CUFBasis, MaclaurinCUFBasis
from csf.cuf.core.basis_plugins import (
    CUFBasisPlugin, get_cuf_basis_plugin, register_cuf_basis_plugin,
)


class NodalBasis(CUFBasis):
    """Expose the union of functions for integration and an ordered subset per node."""

    def __init__(self, labels, bases, order):
        self.order = order
        self._le9 = bases.get("LE9")
        self._nodes = tuple(bases[label] for label in labels)
        terms = []
        indices = {}
        for label, base in bases.items():
            first = len(terms) + 1
            terms.extend((base, t) for t in range(1, base.size + 1))
            indices[label] = tuple(range(first, len(terms) + 1))
        self._terms = tuple(terms)
        self.node_basis_indices = tuple(indices[label] for label in labels)

    def at_node(self, i):
        if not 0 <= i < len(self._nodes):
            raise IndexError(i)
        return self._nodes[i]

    @property
    def size(self):
        return len(self._terms)

    def _term(self, tau):
        if not 1 <= tau <= self.size:
            raise IndexError(tau)
        return self._terms[tau - 1]

    def value(self, tau, y, z, *, x=None):
        base, local = self._term(tau)
        return base.value(local, y, z, x=x)

    def derivative(self, tau, direction, y, z, *, x=None):
        base, local = self._term(tau)
        return base.derivative(local, direction, y, z, x=x)

    def compiled_transverse_representation(self):
        """Export the catalogue in physical powers on each prismatic L9 cell."""
        if self._le9 is None:
            return None
        le = self._le9.compiled_transverse_representation()
        if le is None or le["kind"] != "domain_y_z_power":
            return None
        l9 = le["coefficients"]
        width = max(self.order + 1, *l9.shape[2:])
        coeff = np.zeros((len(l9), self.size, width, width), dtype=float)
        for column, (base, local) in enumerate(self._terms):
            if base is self._le9:
                coeff[:, column, :l9.shape[2], :l9.shape[3]] = l9[:, local - 1]
            else:
                p, q = base.exponents(local)
                coeff[:, column, p, q] = 1.0
        return {"kind": "domain_y_z_power", "domain_vertices": le["domain_vertices"],
                "coefficients": coeff}

    def compile_factors(self, keys):
        # Only the prismatic transverse factors are constant in x.
        # The core still integrates the constitutive law at every station.
        terms = tuple((*self._term(t), d) for t, d in keys)

        @lru_cache(maxsize=8192)
        def row(y, z):
            return tuple(b.value(t, y, z) if d is None else b.derivative(t, d, y, z)
                         for b, t, d in terms)

        return lambda y, z, *, x: row(y, z)


def build(*, order, section_provider, continuous_section_field, options):
    if set(options) != {'node_bases'}:
        raise ValueError('Expected only node_bases')
    labels = options['node_bases']
    if not isinstance(labels, list) or not labels or set(labels)-{'TE','LE9'}:
        raise ValueError('Use one TE or LE9 label per global node')
    bases = {}
    if 'TE' in labels:
        bases['TE'] = MaclaurinCUFBasis(order)
    if 'LE9' in labels:
        bases['LE9'] = get_cuf_basis_plugin('lagrangeL9').build(
            order=2, section_provider=section_provider,
            continuous_section_field=continuous_section_field,
            options={'require_prismatic': True})
        if bases['LE9'].provides_longitudinal_derivative:
            raise ValueError('Figure 9 requires prismatic geometry')
    return NodalBasis(labels, bases, order)


register_cuf_basis_plugin(CUFBasisPlugin(
    name='nodal_te_le9', builder=build,
    section_gauss_minimum=lambda b: max(3, b.order+1),
    longitudinal_transverse_degree=lambda b: 0))
