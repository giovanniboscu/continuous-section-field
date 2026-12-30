"""Continuous end-face torque; independent composite load adapter.

Supports non-overlapping, convex quadrilateral physical domains without holes.
All coordinates and loads use the model's native units. No material weighting.
"""
import math
from typing import Mapping
import numpy as np

PROBLEM_TYPE = 'composite'


def _samples(provider, x, order):
    g, w = np.polynomial.legendre.leggauss(order)
    points = []
    for k in range(1, provider.number_of_domains(x) + 1):
        domain = provider.domain(x, k)
        v = np.asarray(domain.vertices, dtype=float)
        if v.shape != (4, 2) or not np.isfinite(v).all() or getattr(domain, 'excluded_vertices', ()):
            raise ValueError('Torque requires quadrilateral domains without cut-outs')
        edges = np.roll(v, -1, axis=0) - v
        cross = edges[:, 0]*np.roll(edges[:, 1], -1)-edges[:, 1]*np.roll(edges[:, 0], -1)
        if not np.all(cross > 0):
            raise ValueError('Torque requires convex counterclockwise domains')
        for a, wa in zip(g, w):
            for b, wb in zip(g, w):
                n = .25*np.array([(1-a)*(1-b),(1+a)*(1-b),(1+a)*(1+b),(1-a)*(1+b)])
                da = .25*np.array([-(1-b),1-b,1+b,-(1+b)])
                db = .25*np.array([-(1-a),-(1+a),1+a,1-a])
                jac = np.linalg.det(np.stack((da@v, db@v)))
                if jac <= 0:
                    raise ValueError('Invalid physical domain Jacobian')
                points.append((* (n@v), wa*wb*jac))
    if not points:
        raise ValueError('Empty end section')
    return np.asarray(points)


class PhysicalEndSectionTorque:
    physical_load_definition = 'continuous_end_section_torque'

    def __init__(self, moment_x, gauss_order=12):
        self.moment_x = float(moment_x)
        self.gauss_order = gauss_order
        if not math.isfinite(self.moment_x) or self.moment_x == 0:
            raise ValueError('moment_x must be finite and nonzero')
        if not isinstance(gauss_order, int) or isinstance(gauss_order, bool) or gauss_order < 3:
            raise ValueError('gauss_order must be an integer >= 3')

    def _field(self, provider, x):
        p = _samples(provider, x, self.gauss_order)
        yz, w = p[:, :2], p[:, 2]
        area = float(w.sum())
        center = w @ yz / area
        r = yz - center
        polar = float(w @ np.sum(r*r, axis=1))
        if not math.isfinite(polar) or polar <= 0:
            raise ValueError('Invalid geometric polar moment')
        traction = self.moment_x / polar * np.column_stack((-r[:, 1], r[:, 0]))
        force = w @ traction
        torque = float(w @ (r[:, 0]*traction[:, 1]-r[:, 1]*traction[:, 0]))
        force_scale = float(w @ np.linalg.norm(traction, axis=1))
        if np.linalg.norm(force) > 1e-10*force_scale or not math.isclose(torque, self.moment_x, rel_tol=1e-10):
            raise RuntimeError('End torque resultant verification failed')
        return yz, w, traction, dict(x=x, area=area, centroid_y=float(center[0]), centroid_z=float(center[1]), polar_moment=polar, force_x=0., force_y=float(force[0]), force_z=float(force[1]), moment_x=torque, moment_y=0., moment_z=0.)

    def physical_end_section_traction(self, *, section_provider, x0, x1):
        """Solver-neutral continuous load description, not a nodal load list."""
        _, _, _, state = self._field(section_provider, float(x1))
        return dict(kind=self.physical_load_definition, **state)

    def build_load_vector(self, *, section_provider, basis, mesh, dof_layout, longitudinal_integrator, x0, x1):
        del longitudinal_integrator, x0
        x = float(x1)
        yz, w, traction, state = self._field(section_provider, x)
        element = mesh.elements[-1]
        if not math.isclose(float(element.x_end), x, rel_tol=1e-12, abs_tol=1e-12):
            raise ValueError('Mesh end does not match physical end')
        shape = np.asarray(element.shape_values(1.0), dtype=float)
        if len(shape) != len(element.node_ids):
            raise ValueError('Longitudinal shape/node mismatch')
        vector = np.zeros(dof_layout.total_dofs)
        for a, node in enumerate(element.node_ids):
            if shape[a] == 0:
                continue
            for local, tau in enumerate(dof_layout.active_terms(node), 1):
                values = np.array([basis.value(tau, float(y), float(z), x=x) for y,z in yz])
                generalized = (w*values) @ traction * shape[a]
                for c, value in enumerate(generalized, 1):
                    vector[dof_layout.index(node=node, tau=local, component=c)] += value
        if not np.isfinite(vector).all():
            raise RuntimeError('Nonfinite generalized torque load')
        print('[physical-end-section-torque] ' + '; '.join(f'{k}={v:.12g}' for k,v in state.items()), flush=True)
        return vector, state

    def tracked_points(self, section_provider, x):
        p = _samples(section_provider, float(x), 3)
        center = p[:, 2] @ p[:, :2] / p[:, 2].sum()
        return (('section_centroid', float(center[0]), float(center[1])),)


def build_problem(problem_type, options):
    if problem_type != PROBLEM_TYPE or not isinstance(options, Mapping):
        raise ValueError('Expected composite problem and load mapping')
    if set(options) - {'moment_x', 'gauss_order'} or 'moment_x' not in options:
        raise ValueError('Expected moment_x and optional gauss_order')
    if isinstance(options['moment_x'], bool):
        raise ValueError('moment_x must be numeric')
    return PhysicalEndSectionTorque(options['moment_x'], options.get('gauss_order', 12))
