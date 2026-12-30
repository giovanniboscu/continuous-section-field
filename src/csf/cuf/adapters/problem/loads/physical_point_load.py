"""Independent concentrated physical point load for composite problems.
Extracted from double_clamped_point_load; assembly algorithm unchanged.
"""


from dataclasses import dataclass
import math
from typing import Any, Mapping

import numpy as np



PROBLEM_TYPE = "composite"


def _require_mapping(value: Any, *, path: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise TypeError(f"{path} must be a YAML mapping")
    return value


def _reject_unknown_keys(
    mapping: Mapping[str, Any],
    *,
    allowed: set[str],
    path: str,
) -> None:
    unknown = sorted(str(key) for key in mapping if key not in allowed)
    if unknown:
        raise ValueError(
            f"{path} contains unsupported key(s): {', '.join(unknown)}; "
            f"allowed: {', '.join(sorted(allowed))}"
        )


def _finite_float(value: Any, *, path: str) -> float:
    if isinstance(value, bool):
        raise TypeError(f"{path} must be a finite number, got {value!r}")
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise TypeError(
            f"{path} must be a finite number, got {value!r}"
        ) from exc
    if not math.isfinite(result):
        raise ValueError(f"{path} must be finite, got {value!r}")
    return result


@dataclass(frozen=True)
class PhysicalPointLoadState:
    """Resolved physical location and force vector used by the adapter."""

    x: float
    y: float
    z: float
    components: tuple[tuple[str, float], ...]


def _assemble_point_load(
    *,
    vector: np.ndarray,
    mesh: Any,
    dof_layout: Any,
    tau: int,
    component: int,
    x: float,
    value: float,
) -> None:
    """Project one concentrated longitudinal load through FE shapes."""

    x = float(x)
    scale = max(1.0, abs(float(mesh.x_start)), abs(float(mesh.x_end)))
    tol = 1.0e-12 * scale

    if x < float(mesh.x_start) - tol or x > float(mesh.x_end) + tol:
        raise ValueError(
            f"point load x={x} lies outside longitudinal domain "
            f"[{mesh.x_start}, {mesh.x_end}]"
        )

    if abs(x - float(mesh.x_start)) <= tol:
        x = float(mesh.x_start)
    elif abs(x - float(mesh.x_end)) <= tol:
        x = float(mesh.x_end)

    selected = None
    for element in mesh.elements:
        if element is mesh.elements[-1]:
            inside = element.x_start - tol <= x <= element.x_end + tol
        else:
            inside = element.x_start - tol <= x < element.x_end - tol
        if inside:
            selected = element
            break

    if selected is None:
        for element in mesh.elements:
            if element.x_start - tol <= x <= element.x_end + tol:
                selected = element
                break

    if selected is None:
        raise RuntimeError(
            f"could not locate longitudinal element for point load x={x}"
        )


    xi = (
        2.0 * x - float(selected.x_start) - float(selected.x_end)
    ) / float(selected.length)
    shape = np.asarray(selected.shape_values(xi), dtype=float)

    for a, global_node in enumerate(selected.node_ids):
        coefficient = float(shape[a])
        if coefficient == 0.0:
            continue
        terms = dof_layout.active_terms(global_node)
        if tau not in terms:
            continue
        dof = dof_layout.index(
            node=global_node,
            tau=terms.index(tau) + 1,
            component=component,
        )
        vector[dof] += coefficient * float(value)


class PhysicalPointLoad:
    """One concentrated physical point force, independent of constraints."""

    def __init__(
        self,
        *,
        x_fraction: float,
        y: float,
        z: float,
        components: Mapping[str, float],
    ) -> None:
        self.x_fraction = float(x_fraction)
        self.y = float(y)
        self.z = float(z)
        self.components = {
            str(component): float(value)
            for component, value in components.items()
        }

    physical_load_definition = "concentrated_point_force"

    def physical_point_loads(self, *, section_provider, x0, x1):
        """Physical coordinates and force components, in the model's native units."""
        del section_provider
        return ({"point": (x0 + self.x_fraction * (x1 - x0), self.y, self.z),
                 "force": tuple(self.components.get(c, 0.0) for c in ("x", "y", "z"))},)

    def build_load_vector(
        self,
        *,
        section_provider: Any,
        basis: Any,
        mesh: Any,
        dof_layout: Any,
        longitudinal_integrator: Any,
        x0: float,
        x1: float,
    ):
        del section_provider, longitudinal_integrator

        x0 = float(x0)
        x1 = float(x1)
        x = x0 + self.x_fraction * (x1 - x0)

        load_vector = np.zeros(dof_layout.total_dofs, dtype=float)
        component_index = {
            "x": 0,
            "y": 1,
            "z": 2,
        }

        for component, physical_force in self.components.items():
            if physical_force == 0.0:
                continue
            component_number = component_index[component]
            for tau in range(1, int(basis.size) + 1):
                factor = float(
                    basis.value(
                        tau,
                        self.y,
                        self.z,
                        x=x,
                    )
                )
                _assemble_point_load(
                    vector=load_vector,
                    mesh=mesh,
                    dof_layout=dof_layout,
                    tau=tau,
                    component=component_number,
                    x=x,
                    value=physical_force * factor,
                )

        state = PhysicalPointLoadState(
            x=x,
            y=self.y,
            z=self.z,
            components=tuple(self.components.items()),
        )
        return load_vector, state

    def tracked_points(self, section_provider: Any, x: float):
        del section_provider, x
        return (("point_load", self.y, self.z),)


def _parse_point(options: Mapping[str, Any]) -> tuple[float, float]:
    if "point" not in options:
        raise ValueError("problem.load.point is required")
    point = _require_mapping(options["point"], path="problem.load.point")
    _reject_unknown_keys(
        point,
        allowed={"y", "z"},
        path="problem.load.point",
    )
    missing = {"y", "z"} - set(point)
    if missing:
        raise ValueError(
            "problem.load.point is missing key(s): " + ", ".join(sorted(missing))
        )
    return (
        _finite_float(point["y"], path="problem.load.point.y"),
        _finite_float(point["z"], path="problem.load.point.z"),
    )


def _parse_components(options: Mapping[str, Any]) -> dict[str, float]:
    if "components" not in options:
        raise ValueError("problem.load.components is required")
    components = _require_mapping(
        options["components"],
        path="problem.load.components",
    )
    _reject_unknown_keys(
        components,
        allowed={"x", "y", "z"},
        path="problem.load.components",
    )
    if not components:
        raise ValueError("problem.load.components must contain at least one component")

    parsed = {
        str(component): _finite_float(
            value,
            path=f"problem.load.components.{component}",
        )
        for component, value in components.items()
    }
    if not any(value != 0.0 for value in parsed.values()):
        raise ValueError("problem.load.components must contain a non-zero force")
    return parsed


def build_problem(problem_type: str, options: dict):
    """Standard problem-adapter entry point used by the CSF-CUF loader."""

    if problem_type != PROBLEM_TYPE:
        raise ValueError(
            f"unsupported problem.type: {problem_type!r}; expected "
            f"{PROBLEM_TYPE!r}"
        )

    options = _require_mapping(options, path="problem.load")
    _reject_unknown_keys(
        options,
        allowed={"x_fraction", "point", "components"},
        path="problem.load",
    )

    if "x_fraction" not in options:
        raise ValueError("problem.load.x_fraction is required")
    x_fraction = _finite_float(
        options["x_fraction"],
        path="problem.load.x_fraction",
    )
    if not 0.0 <= x_fraction <= 1.0:
        raise ValueError("problem.load.x_fraction must lie in [0, 1]")

    y, z = _parse_point(options)
    components = _parse_components(options)

    return PhysicalPointLoad(
        x_fraction=x_fraction,
        y=y,
        z=z,
        components=components,
    )


__all__ = (
    "PhysicalPointLoad",
    "PhysicalPointLoadState",
    "PROBLEM_TYPE",
    "build_problem",
)
