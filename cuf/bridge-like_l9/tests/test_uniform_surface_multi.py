"""Isolated adapter/loader tests; not a stiffness or structural-solution test.

Run with the CSF package available:
    python3 -m unittest discover -s tests -v
"""
from pathlib import Path
from types import SimpleNamespace as NS
import copy
import unittest
import numpy as np
import yaml

from csf.cuf.problem.problem_api import (
    load_problem, build_local_composite_problem, compose_problem,
)
from csf.cuf.expansions.lagrangeL9_v4 import LagrangeL9Basis

ROOT = Path(__file__).resolve().parents[1]


class YAMLSectionProvider:
    """Small test fixture, not a substitute for a full CSF integration test."""
    def __init__(self, path):
        sections = yaml.safe_load(path.read_text())["CSF"]["sections"]
        self.s0, self.s1 = sections["S0"], sections["S1"]

    def longitudinal_domain(self):
        return float(self.s0["z"]), float(self.s1["z"])

    def domains(self, x):
        x0, x1 = self.longitudinal_domain()
        t = (float(x) - x0) / (x1 - x0)
        return tuple(
            NS(domain_id=i+1, name=p["name"], excluded_vertices=(),
               vertices=tuple(map(tuple, (1-t)*np.array(p["vertices"])
                                  + t*np.array(q["vertices"]))))
            for i, (p, q) in enumerate(zip(self.s0["polygons"], self.s1["polygons"]))
        )

    def domain(self, x, domain_id):
        return self.domains(x)[domain_id-1]

    def inspect_section_entities(self, x):
        return tuple({"idx": i, "s0_name": p["name"], "s1_name": q["name"]}
                     for i, (p, q) in enumerate(zip(self.s0["polygons"], self.s1["polygons"])))


class Layout:
    def __init__(self, size):
        self.basis_size, self.number_of_nodes = size, 3
        self.total_dofs = 9*size

    def basis_size_at_node(self, node):
        return self.basis_size

    def index(self, *, node, tau, component):
        return (node*self.basis_size + tau-1)*3 + component


class LinearTestIntegrator:
    def integrate_linear(self, *, element, load):
        points, weights = np.polynomial.legendre.leggauss(4)
        result = np.zeros(2)
        for eta, w in zip(points, weights):
            x = (element.a+element.b)/2 + (element.b-element.a)*eta/2
            result += w*(element.b-element.a)/2*np.array([(1-eta)/2, (1+eta)/2])*load(x)
        return result


class UniformSurfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        definition = load_problem(ROOT/"problems/bending.yaml")
        cls.problem = build_local_composite_problem(definition)
        cls.provider = YAMLSectionProvider(definition.model_path)
        cls.basis = LagrangeL9Basis(
            section_provider=cls.provider, domain_source="csf_polygons",
            mapping="isoparametric", connectivity="shared_points",
            boundary_tolerance=1e-10, require_prismatic=True,
        )
        cls.layout = Layout(cls.basis.size)
        cls.mesh = NS(number_of_nodes=3, x_start=0., x_end=100., elements=(
            NS(node_ids=(0, 1), a=0., b=50.), NS(node_ids=(1, 2), a=50., b=100.),
        ))
        cls.integrator = LinearTestIntegrator()
        cls.kwargs = dict(section_provider=cls.provider, basis=cls.basis,
                          mesh=cls.mesh, dof_layout=cls.layout,
                          longitudinal_integrator=cls.integrator, x0=0., x1=100.)
        cls.vector, cls.projector = cls.problem.build_load_vector(**cls.kwargs)
        cls.q = cls.projector.generalized_vector(50.)
        cls.y = np.array([p.y for p in cls.basis.global_points])
        cls.options = yaml.safe_load((ROOT/"problems/bending.yaml").read_text())["problem"]["load"]
        cls.options = {k: v for k, v in cls.options.items() if k != "adapter"}
        # Retrieve the loaded factory using the normal adapter loader.
        from csf.cuf.problem.problem_api import load_problem_adapter
        cls.module = load_problem_adapter(ROOT/"adapters/loads/uniform_surface_multi.py")

    def build(self, options):
        return self.module.build_problem("composite", options)

    def test_01_real_composite_loader(self):
        self.assertEqual(self.basis.size, 84)
        self.assertFalse(hasattr(self.problem.load_problem, "build_constraints"))
        self.assertTrue(hasattr(self.problem.constraint_problem, "build_constraints"))
        self.assertEqual(len(self.projector.surfaces), 9)

    def test_02_uniform_at_ends_and_interior(self):
        for x in (0., 12.5, 50., 87.5, 100.):
            np.testing.assert_allclose(self.projector.generalized_vector(x), self.q, atol=1e-9, rtol=1e-12)

    def test_03_force_and_torque(self):
        self.assertAlmostEqual(float(self.q.sum()), -152000., places=7)
        self.assertAlmostEqual(float(self.y@self.q), 0., places=7)
        self.assertEqual(np.count_nonzero(abs(self.q)>1e-8), 19)

    def test_04_analytical_consistent_edge_loads(self):
        expected = np.zeros(self.basis.size)
        for i, domain in enumerate(self.basis.domains[:9]):
            width = abs(domain.vertices[2][0]-domain.vertices[3][0])
            tau = np.array(self.basis.connectivity[i])[[4, 5, 6]]-1
            expected[tau] += -10000.*width*np.array([1., 4., 1.])/6
        np.testing.assert_allclose(self.q, expected, atol=1e-8, rtol=1e-12)

    def test_05_quadratic_virtual_work(self):
        # Nodal y^2 exactly reproduces y^2 on every horizontal Q2 edge.
        expected = -10000.*2*7.6**3/3
        self.assertAlmostEqual(float(self.q@(self.y**2)), expected, places=6)

    def test_06_longitudinal_assembly(self):
        f = self.vector.reshape(3, self.basis.size, 3)
        np.testing.assert_allclose(f[:, :, :2], 0.)
        np.testing.assert_allclose(f[:, :, 2], np.array([25., 50., 25.])[:, None]*self.q, atol=1e-7, rtol=1e-12)
        self.assertAlmostEqual(float(f[:, :, 2].sum()), -15200000., places=6)

    def test_07_constraints_unchanged(self):
        c = self.problem.build_constraints(
            assembled=NS(dof_layout=self.layout), mesh=self.mesh,
            basis=self.basis, longitudinal_integrator=self.integrator,
        )
        self.assertEqual(c.matrix.shape, (504, 756))
        self.assertTrue(np.all(np.count_nonzero(c.matrix, axis=1)==1))
        self.assertEqual(len(set(np.argmax(c.matrix, axis=1))), 504)
        self.assertTrue(np.all(c.rhs==0.))

    def test_08_replace_constraints_without_changing_load(self):
        class OtherConstraints:
            def build_constraints(self, **kwargs):
                return "independent replacement"
        other = compose_problem(self.problem.load_problem, OtherConstraints())
        f, _ = other.build_load_vector(**self.kwargs)
        np.testing.assert_array_equal(f, self.vector)
        self.assertEqual(other.build_constraints(), "independent replacement")

    def test_09_single_surface_compatibility(self):
        opts = {"surface": self.options["surfaces"][0], "components": {"z": -10000.}}
        _, p = self.build(opts).build_load_vector(**self.kwargs)
        self.assertAlmostEqual(float(p.generalized_vector(50.).sum()), -31090., places=7)

    def test_10_repeated_selectors_superimpose(self):
        edge = self.options["surfaces"][0]
        opts = {"surfaces": [edge, edge], "components": {"z": -10000.}}
        _, p = self.build(opts).build_load_vector(**self.kwargs)
        self.assertAlmostEqual(float(p.generalized_vector(50.).sum()), -62180., places=7)

    def test_11_zero_and_reversed_traction(self):
        for value, scale in ((0., 0.), (10000., -1.)):
            opts = copy.deepcopy(self.options); opts["components"]["z"] = value
            f, _ = self.build(opts).build_load_vector(**self.kwargs)
            np.testing.assert_allclose(f, scale*self.vector, atol=1e-7, rtol=1e-12)

    def test_12_reject_invalid_options(self):
        bad = [
            {}, {"surfaces": [], "components": {"z": -1}},
            {**self.options, "surface": self.options["surfaces"][0]},
            {**self.options, "unexpected": 1},
        ]
        bad += [{**self.options, "components": c} for c in (
            {"x": 1}, {"z": True}, {"z": float("nan")}, {"z": float("inf")}, {"z": "bad"},
        )]
        bad += [{**self.options, "surfaces": [e]} for e in (
            {"polygon_name": "top_flange_01", "edge_start_point_id": True},
            {"polygon_name": "top_flange_01", "edge_start_point_id": -1},
            {"polygon_name": "", "edge_start_point_id": 2},
        )]
        for opts in bad:
            with self.subTest(options=opts), self.assertRaises((ValueError, TypeError)):
                self.build(opts)
        with self.assertRaises(ValueError):
            self.module.build_problem("uniform_surface", self.options)

    def test_13_reject_invalid_surface_geometry(self):
        for name, edge in (("missing", 2), ("top_flange_01", 11), ("top_flange_01", 0)):
            opts = {"surface": {"polygon_name": name, "edge_start_point_id": edge}, "components": {"z": -1.}}
            with self.subTest(name=name, edge=edge), self.assertRaises((ValueError, IndexError)):
                self.build(opts).build_load_vector(**self.kwargs)

    def test_14_tracked_points_and_readonly_projection(self):
        self.assertEqual(len(self.problem.tracked_points(self.provider, 50.)), 18)
        self.assertFalse(self.q.flags.writeable)
        self.assertTrue(all(p.transverse_gauss_order==2 for p in self.projector.projectors))

    def test_15_no_axial_origin_anchor(self):
        self.assertEqual(self.basis.locate_domains(0., 0., x=0.), ())
        # The independent full-clamp component never evaluates an origin anchor.
        c = self.problem.build_constraints(assembled=NS(dof_layout=self.layout),
            mesh=self.mesh, basis=self.basis, longitudinal_integrator=self.integrator)
        self.assertEqual(np.count_nonzero(np.count_nonzero(c.matrix, axis=1)==0), 0)


if __name__ == "__main__":
    unittest.main()
