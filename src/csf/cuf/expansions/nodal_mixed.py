"""Nested node-dependent Taylor and LE9 catalogues with optional local interior modes."""
from numbers import Integral
import re
import numpy as np
from csf.cuf.core.basis import MaclaurinCUFBasis
from csf.cuf.core.basis_plugins import (CUFBasisPlugin, get_cuf_basis_plugin,
                                         register_cuf_basis_plugin)
from csf.cuf.expansions.nodal_te_le9 import NodalBasis


def multiply_map(c, m):
    """Multiply ascending tensor coefficients by a bilinear coordinate map."""
    out = np.zeros((len(c)+1, len(c)+1))
    for i in range(2):
        for j in range(2):
            out[i:i+len(c), j:j+len(c)] += m[i,j]*c
    return out


def te_degree(label, order):
    """TE is the legacy maximum order; explicit TEn selects a nested prefix."""
    if label == "TE":
        return order
    if isinstance(label, str) and re.fullmatch(r"TE(0|[1-9][0-9]*)", label):
        return int(label[2:])
    return None


class NodalMixedBasis(NodalBasis):
    def __init__(self, labels, bases, order, *, section_provider=None):
        # The full union contains each sectional function exactly once.
        # LE9 standard uses the prefix of the enriched LE9 catalogue, not
        # a second copy of the same 75 L9 functions.
        super().__init__(["TE" if te_degree(label, order) is not None
                          else "LE9" if label == "LE_enriched" else label
                          for label in labels], bases, order,
                         section_provider=section_provider)
        ordinary = self._le9._base if "LE_enriched" in labels else None
        te = bases.get("TE")
        by_degree = {} if te is None else {order:te}
        indices, nodes = [], []
        for label,row,node in zip(labels,self.node_basis_indices,self._nodes):
            degree = te_degree(label, order)
            if degree is not None:
                if degree not in by_degree:
                    by_degree[degree] = MaclaurinCUFBasis(degree)
                    small = by_degree[degree]
                    if any(small.exponents(t) != te.exponents(t)
                           for t in range(1,small.size+1)):
                        raise ValueError("Taylor catalogue is not nested")
                node = by_degree[degree]
                row = row[:node.size]
            elif ordinary is not None and label == "LE9":
                node = ordinary
                row = row[:node.size]
            indices.append(row)
            nodes.append(node)
        self.node_basis_indices = tuple(indices)
        self._nodes = tuple(nodes)

    def compiled_transverse_representation(self):
        if self._le9 is None:
            return super().compiled_transverse_representation()
        le = self._le9.compiled_transverse_representation()
        if le is None or le["kind"] == "domain_y_z_power":
            return super().compiled_transverse_representation()
        if le["kind"] != "domain_natural_power_affine_x":
            raise ValueError("Unexpected LE representation")
        lc = le["coefficients"]
        width = max(self.order+1, *lc.shape[2:])
        coeff = np.zeros((len(lc),self.size,width,width))
        for k, v in enumerate(le["domain_vertex_endpoints"][0]):
            # y(a,b), z(a,b) on the same natural grid as the enriched L9.
            maps = (np.array([[1,1,1,1],[-1,-1,1,1],
                              [-1,1,1,-1],[1,-1,1,-1]]) @ v / 4).reshape(2,2,2)
            for col,(base,t) in enumerate(self._terms):
                if base is self._le9:
                    coeff[k,col,:lc.shape[2],:lc.shape[3]]=lc[k,t-1]
                else:
                    c=np.ones((1,1))
                    for axis,power in enumerate(base.exponents(t)):
                        for _ in range(power):
                            c=multiply_map(c,maps[:,:,axis])
                    coeff[k,col,:len(c),:len(c)]=c
        return dict(le, coefficients=coeff)


def resolve_basis_options(order, options):
    """Normalize legacy/grouped YAML to TE, LE9 and optional LE_enriched labels."""
    if "node_bases" in options:
        if set(options) - {"node_bases", "polygon_orders"}:
            raise ValueError("Do not mix legacy node_bases with grouped options")
        labels = options["node_bases"]
        if not isinstance(labels, list) or any(t not in ("TE", "LE9") for t in labels):
            raise ValueError("Legacy node_bases requires TE or LE9")
        polygon_orders = options.get("polygon_orders", {})
    else:
        if set(options) != {"expansions", "node_groups"}:
            raise ValueError("Expected expansions and node_groups")
        expansions = options["expansions"]
        if (not isinstance(expansions, dict) or not expansions
                or any(name not in ("LE", "LE_enriched") and te_degree(name, order) is None
                       for name in expansions)):
            raise ValueError("Define TE or TEn (e.g. TE4), LE, and/or LE_enriched")
        for name, te in expansions.items():
            declared = te_degree(name, order)
            if declared is None:
                continue
            if not isinstance(te, dict) or set(te) != {"order"}:
                raise ValueError(f"{name} requires order")
            n = te["order"]
            if (isinstance(n, bool) or not isinstance(n, Integral)
                    or n < 0 or n != declared or n > order):
                raise ValueError(f"{name}.order must match its name (TE means cuf.order) and not exceed cuf.order")
        polygon_orders = {}
        for name in ("LE", "LE_enriched"):
            if name not in expansions:
                continue
            le = expansions[name]
            if not isinstance(le, dict) or set(le) != {"default_order", "polygon_orders"}:
                raise ValueError("expansions.LE requires default_order and polygon_orders")
            if (isinstance(le["default_order"], bool)
                    or not isinstance(le["default_order"], Integral)
                    or le["default_order"] != 2):
                raise ValueError("expansions.LE.default_order must be 2 for the underlying L9")
            orders = le["polygon_orders"]
            if not isinstance(orders, dict):
                raise ValueError(f"{name}.polygon_orders must be a mapping")
            if name == "LE" and "LE_enriched" in expansions:
                if orders:
                    raise ValueError("LE must have an empty polygon_orders map when LE_enriched is defined")
            else:
                polygon_orders = orders
            if name == "LE_enriched":
                if not orders or not any(isinstance(v, Integral)
                                         and not isinstance(v, bool) and v > 2
                                         for v in orders.values()):
                    raise ValueError("LE_enriched requires at least one degree above 2")
        groups = options["node_groups"]
        if not isinstance(groups, list) or not groups:
            raise ValueError("node_groups must be a non-empty list")
        labels = []
        for group in groups:
            if not isinstance(group, dict) or set(group) != {"nodes", "expansion"}:
                raise ValueError("Each node group requires nodes and expansion")
            nodes, name = group["nodes"], group["expansion"]
            if (not isinstance(nodes, list) or len(nodes) != 2
                    or any(isinstance(i, bool) or not isinstance(i, Integral) for i in nodes)):
                raise ValueError("nodes must be [first, last] with inclusive integer endpoints")
            first, last = nodes
            if first != len(labels) or last < first:
                raise ValueError("Node ranges must start at 0 and be consecutive, without gaps or overlaps")
            if not isinstance(name, str) or name not in expansions:
                raise ValueError("Node group refers to an undefined expansion")
            label = "LE9" if name == "LE" else name
            labels.extend([label] * (last - first + 1))
        if "LE_enriched" in expansions and "LE_enriched" not in labels:
            raise ValueError("LE_enriched is defined but not assigned to any node")
    if (not isinstance(labels, list) or not labels
            or any(t not in ("LE9", "LE_enriched") and te_degree(t, order) is None for t in labels)):
        raise ValueError("Provide at least one node, with labels TE or LE9")
    active_te = [te_degree(t, order) for t in labels if te_degree(t, order) is not None]
    if active_te and max(active_te) != order:
        raise ValueError("cuf.order must equal maximum active Taylor order")
    if not isinstance(polygon_orders, dict):
        raise ValueError("polygon_orders must map polygon names to interior degrees")
    if polygon_orders and not any(t in labels for t in ("LE9", "LE_enriched")):
        raise ValueError("Polygon enrichment requires at least one LE node")
    return labels, polygon_orders


def build(*, order, section_provider, continuous_section_field, options):
    labels, polygon_orders = resolve_basis_options(order, options)
    bases = {}

    # Preserve the built-in TE-first, LE-second catalogue convention.
    # An inactive expansion must not contribute even unused integration terms.
    if any(te_degree(label, order) is not None for label in labels):
        bases["TE"] = MaclaurinCUFBasis(order)

    if any(t in labels for t in ("LE9", "LE_enriched")):
        if polygon_orders:
            plugin = get_cuf_basis_plugin("lagrangeL9_hierarchical")
            le_options = {
                "require_prismatic": True,
                "polygon_orders": polygon_orders,
            }
        else:
            plugin = get_cuf_basis_plugin("lagrangeL9")
            le_options = {"require_prismatic": True}

        le = plugin.build(
            order=2,
            section_provider=section_provider,
            continuous_section_field=continuous_section_field,
            options=le_options,
        )

        if le.provides_longitudinal_derivative:
            raise ValueError(
                "nodal_mixed currently requires prismatic geometry"
            )

        bases["LE9"] = le

    # For pure TE, NodalBasis uses its existing native physical-power exporter.
    # Without added modes, pure LE and mixed cases use its unchanged v4 path.
    return NodalMixedBasis(
        labels, bases, order,
        section_provider=section_provider,
    )

def section_gauss_minimum(basis):
    # Preserve the original minimum for all un-enriched configurations.
    # Include the higher LE degree if interior enrichment is enabled.
    return max(3, basis.order + 1,
               0 if basis._le9 is None else basis._le9.order + 1)


register_cuf_basis_plugin(CUFBasisPlugin(
    name="nodal_mixed", builder=build,
    section_gauss_minimum=section_gauss_minimum,
    longitudinal_transverse_degree=lambda b: 0))
