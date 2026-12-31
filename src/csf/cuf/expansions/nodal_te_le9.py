"""Static nodal TE and LE9 assignment for the prismatic"""
from functools import lru_cache

import numpy as np

from csf.cuf.core.basis import CUFBasis, MaclaurinCUFBasis
from csf.cuf.core.basis_plugins import (
    CUFBasisPlugin, get_cuf_basis_plugin, register_cuf_basis_plugin,
)


class NodalBasis(CUFBasis):
    """Expose the union of functions for integration and an ordered subset per node."""

    def __init__(self, labels, bases, order, *, section_provider=None):
        self.order = order
        self._section_provider = section_provider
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

    def _compiled_te_representation(self):
        """Export pure TE monomials on the existing prismatic CSF domains."""
        provider = self._section_provider
        if provider is None:
            return None

        # Do not freeze variable geometry or encode excluded child domains
        # as solid polygons in a static v4 checkpoint.
        x0, x1 = provider.longitudinal_domain()
        left = tuple(provider.domains(x0))
        right = tuple(provider.domains(x1))
        if not left or len(left) != len(right):
            return None
        for a, b in zip(left, right):
            if (a.domain_id != b.domain_id
                    or a.excluded_vertices or b.excluded_vertices
                    or a.weightabs == 0 or b.weightabs == 0
                    or len(a.vertices) != 4 or len(b.vertices) != 4
                    or not np.array_equal(a.vertices, b.vertices)):
                return None

        vertices = np.asarray([d.vertices for d in left], dtype=float)
        if not np.all(np.isfinite(vertices)):
            return None

        # F_tau(y,z) = y**p * z**q on every domain. There is no LE9
        # interpolation and no change to the nodal catalogue or solved DOFs.
        width = self.order + 1
        coeff = np.zeros((len(left), self.size, width, width), dtype=float)
        for column, (base, local) in enumerate(self._terms):
            p, q = base.exponents(local)
            coeff[:, column, p, q] = 1.0

        return {"kind": "domain_y_z_power", "domain_vertices": vertices,
                "coefficients": coeff}

    def compiled_transverse_representation(self):
        """Export the catalogue in physical powers on prismatic CSF domains."""
        if self._le9 is None:
            return self._compiled_te_representation()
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
        """Compile grouped transverse factors preserving catalogue order."""
        terms = tuple((*self._term(t), d) for t, d in keys)

        groups = {}

        for position, (base, local, derivative) in enumerate(terms):
            group = groups.setdefault(
                id(base), (base, [], [])
            )
            group[1].append(position)
            group[2].append((local, derivative))

        plans = []

        for base, positions, local_keys in groups.values():
            local_keys = tuple(local_keys)
            compiler = getattr(base, "compile_factors", None)

            compiled = (
                compiler(local_keys)
                if callable(compiler)
                and all(d in (None, "y", "z") for _, d in local_keys)
                else None
            )

            plans.append((
                base,
                np.asarray(positions, dtype=np.intp),
                local_keys,
                compiled,
            ))

        @lru_cache(maxsize=8192)
        def row(y, z):
            result = np.empty(len(terms), dtype=float)

            for base, positions, local_keys, compiled in plans:
                if compiled is not None:
                    result[positions] = compiled(y, z, x=None)
                else:
                    result[positions] = [
                        base.value(t, y, z)
                        if d is None
                        else base.derivative(t, d, y, z)
                        for t, d in local_keys
                    ]

            return tuple(result.tolist())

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
    return NodalBasis(labels, bases, order, section_provider=section_provider)


register_cuf_basis_plugin(CUFBasisPlugin(
    name='nodal_te_le9', builder=build,
    section_gauss_minimum=lambda b: max(3, b.order+1),
    longitudinal_transverse_degree=lambda b: 0))
