"""Adapter-side helpers for building global load vectors.

These helpers use only generic numerical services supplied by the CUF core.
The core does not import or interpret any physical load type.
"""

from __future__ import annotations

from typing import Iterable

import numpy as np


def assemble_distributed_load_vector(
    *,
    mesh,
    dof_layout,
    longitudinal_integrator,
    component: str,
    fields: Iterable,
) -> np.ndarray:
    """Assemble adapter-defined scalar longitudinal fields into one global vector.

    Fields are ordered by the one-based transverse basis catalogue index.
    The DOF index, in contrast, is the one-based position of that catalogue
    term in the active terms of the individual longitudinal node.
    """

    component_index = {
        "x": 0,
        "y": 1,
        "z": 2,
    }
    component_number = component_index[component]

    fields = tuple(fields)
    if len(fields) > dof_layout.basis_size:
        raise ValueError(
            f"load tau={dof_layout.basis_size + 1} exceeds "
            f"maximum basis size {dof_layout.basis_size}"
        )

    vector = np.zeros(dof_layout.total_dofs, dtype=float)

    for element in mesh.elements:
        # Build the element's catalogue-to-DOF scatter map. A term can be
        # active at any subset of the nodes, at different local positions.
        scatter = {}
        for a, global_node in enumerate(element.node_ids):
            for tau_local, alpha in enumerate(
                dof_layout.active_terms(global_node), start=1
            ):
                if alpha > len(fields):
                    continue
                global_dof = dof_layout.index(
                    node=global_node,
                    tau=tau_local,
                    component=component_number,
                )
                scatter.setdefault(alpha, []).append((a, global_dof))

        # Integrate each active catalogue field once per element, then add
        # only its contributions to nodes where that catalogue term is active.
        for alpha in sorted(scatter):
            local_vector = longitudinal_integrator.integrate_linear(
                element=element,
                load=fields[alpha - 1].value,
            )

            expected_size = len(element.node_ids)
            if local_vector.shape != (expected_size,):
                raise ValueError("local load vector has inconsistent size")

            for a, global_dof in scatter[alpha]:
                vector[global_dof] += float(local_vector[a])

    return vector
