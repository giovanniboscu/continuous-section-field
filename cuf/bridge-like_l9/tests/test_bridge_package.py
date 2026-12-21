"""Integration checks using the REAL CSF reader, providers and plugin registry."""
from pathlib import Path
from types import SimpleNamespace as NS
import copy
import os
import subprocess
import tempfile
import unittest
import numpy as np
import yaml

from csf.cuf.case import load_case
from csf.cuf.csf_bridge import CSFCUFModelBridge
from csf.cuf.core.basis_plugins import get_cuf_basis_plugin
from csf.cuf.problem.problem_api import load_problem, build_local_composite_problem, load_problem_adapter, compose_problem
from csf.cuf.adapters.problem.constraints.full_clamp import FullClampConstraints as UpstreamClamp
import test_uniform_surface_multi as helper

ROOT = Path(__file__).resolve().parents[1]


class BridgePackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {mode: load_case(ROOT/f"cases/{mode}_lagrangeL9_14domains_FEM10.yaml")
                     for mode in ("bending", "torsion")}
        cls.definitions = {mode: load_problem(case.problem_path) for mode,case in cls.cases.items()}
        cls.model = CSFCUFModelBridge.from_yaml(cls.definitions["bending"].model_path)
        cls.provider = cls.model.section_provider
        case = cls.cases["bending"]
        cls.basis = get_cuf_basis_plugin(case.cuf.basis).build(
            order=case.cuf.order, section_provider=cls.provider,
            continuous_section_field=cls.model.field, options=dict(case.cuf.basis_options))
        cls.layout = helper.Layout(cls.basis.size)
        cls.mesh = NS(number_of_nodes=3,x_start=0.,x_end=100.,elements=(
            NS(node_ids=(0,1),a=0.,b=50.),NS(node_ids=(1,2),a=50.,b=100.)))
        cls.integrator = helper.LinearTestIntegrator()
        cls.kwargs = dict(section_provider=cls.provider,basis=cls.basis,mesh=cls.mesh,
                          dof_layout=cls.layout,longitudinal_integrator=cls.integrator,x0=0.,x1=100.)
        cls.problems = {mode:build_local_composite_problem(d) for mode,d in cls.definitions.items()}
        cls.loads = {mode:p.build_load_vector(**cls.kwargs) for mode,p in cls.problems.items()}
        cls.y=np.array([p.y for p in cls.basis.global_points])

    def test_01_real_cases_model_and_material(self):
        self.assertEqual(self.model.longitudinal_domain(),(0.,100.))
        self.assertEqual(self.basis.size,84)
        for x in (0.,50.,100.):
            self.assertEqual(self.provider.number_of_domains(x),14)
            for k in range(1,15):
                state=self.model.domain_state(x,k)
                self.assertAlmostEqual(state.E,210e9)
                self.assertAlmostEqual(state.G,210e9/2.6,delta=1e-4)
                self.assertAlmostEqual(state.poisson,.3)

    def test_02_real_bending_projection(self):
        _,p=self.loads['bending'];q=p.generalized_vector(50.)
        self.assertAlmostEqual(float(q.sum()),-152000.,places=7)
        self.assertAlmostEqual(float(self.y@q),0.,places=7)
        self.assertEqual(np.count_nonzero(abs(q)>1e-8),19)

    def test_03_original_torsion_points(self):
        module=load_problem_adapter(ROOT/'adapters/loads/bridge_top_edge_torsion_uniform.py')
        self.assertEqual(module.moving_load_points(self.provider,50.),((-7.6,1.295),(7.6,1.295)))

    def test_04_real_torsion_force_and_moment(self):
        f,p=self.loads['torsion'];q=p.generalized_vector(50.)
        self.assertAlmostEqual(float(q.sum()),0.,places=7)
        self.assertAlmostEqual(float(self.y@q),1520000.,places=6)
        self.assertEqual(np.count_nonzero(abs(q)>1e-8),2)
        self.assertAlmostEqual(float(np.sum(f.reshape(3,84,3)[:,:,2]*self.y[None,:])),152000000.,places=5)

    def test_05_torsion_is_uniform_including_endpoints(self):
        _,p=self.loads['torsion']
        for x in (0.,25.,50.,75.,100.):
            np.testing.assert_allclose(p.generalized_vector(x),p.generalized_vector(50.),atol=1e-8,rtol=1e-12)

    def test_06_both_loads_are_constraint_free(self):
        for p in self.problems.values():
            self.assertFalse(hasattr(p.load_problem,'build_constraints'))
            self.assertTrue(hasattr(p.constraint_problem,'build_constraints'))

    def test_07_local_constraints_equal_upstream_exactly(self):
        kw=dict(assembled=NS(dof_layout=self.layout),mesh=self.mesh,basis=self.basis,
                longitudinal_integrator=self.integrator)
        expected=UpstreamClamp().build_constraints(**kw)
        for p in self.problems.values():
            got=p.build_constraints(**kw)
            np.testing.assert_array_equal(got.matrix,expected.matrix)
            np.testing.assert_array_equal(got.rhs,expected.rhs)

    def test_08_torsion_rejects_invalid_factory_options(self):
        m=load_problem_adapter(ROOT/'adapters/loads/bridge_top_edge_torsion_uniform.py')
        for opts in ({'amplitude':True},{'amplitude':float('nan')},{'amplitude':float('inf')},{'unknown':1}):
            with self.subTest(options=opts),self.assertRaises((ValueError,TypeError)):
                m.build_problem('composite',opts)
        with self.assertRaises(ValueError):m.build_problem('bridge_top_edge_torsion_uniform',{})

    def test_09_torsion_zero_and_reversed(self):
        m=load_problem_adapter(ROOT/'adapters/loads/bridge_top_edge_torsion_uniform.py')
        for a,scale in ((0.,0.),(100000.,-1.)):
            f,_=m.build_problem('composite',{'amplitude':a}).build_load_vector(**self.kwargs)
            np.testing.assert_allclose(f,scale*self.loads['torsion'][0],atol=1e-7,rtol=1e-12)

    def test_10_response_samples_physical_material(self):
        m=load_problem_adapter(ROOT/'adapters/loads/bridge_top_edge_torsion_uniform.py')
        # Output adapter has a different factory contract; import through CLI.
        from csf.cuf.__main__ import _load_output_adapter
        output=_load_output_adapter(ROOT/'adapters/output/bridge_response.py')
        names=[]
        for name,y,z in output.physical_points(self.provider,50.):
            names.append(name)
            self.assertTrue(self.basis.locate_domains(y,z,x=50.))
            self.assertNotEqual((y,z),(0.,0.))
        self.assertIn('top_right',names)
        self.assertEqual(len(names),6)

    def test_11_output_adapter_contract(self):
        from csf.cuf.__main__ import _load_output_adapter
        output=_load_output_adapter(ROOT/'adapters/output/bridge_response.py')
        class U:
            x_start=0.;x_end=100.
            def __call__(self,x,y,z):
                if (y,z)==(0.,0.):raise AssertionError('Cavity sample')
                return (x*0.,y*0.,z*0.)
        with tempfile.TemporaryDirectory() as tmp:
            case=NS(name='test',output_dir=Path(tmp),sampling=NS(stations=(0.,.5,1.)))
            paths=output.write_outputs(U(),self.model,case,self.definitions['torsion'],equilibration_iterations=2)
            self.assertEqual(paths[0].name,'response_eq2.txt')
            text=paths[0].read_text();self.assertIn('top_right',text);self.assertNotIn('center ',text)

    def test_12_baseline_settings_preserved(self):
        for c in self.cases.values():
            self.assertEqual(c.longitudinal.number_of_elements,10)
            self.assertEqual(c.longitudinal.order,6)
            self.assertEqual(c.cuf.order,2)
            self.assertIsNone(c.problem_adapter_path)
            self.assertEqual(c.solver.equilibration.iteration_values,(1,2,3,4,5))

    def test_13_run_script_reports_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);exe=folder/'csf-cuf';log=folder/'calls'
            exe.write_text('#!/bin/sh\nprintf "%s\\n" "$1" >> "$TEST_CALLS"\ncase "$1" in *torsion*) exit 1;; esac\nexit 0\n')
            exe.chmod(0o755)
            env={**os.environ,'PATH':str(folder)+os.pathsep+os.environ['PATH'],'TEST_CALLS':str(log)}
            result=subprocess.run(['bash',str(ROOT/'run_both.sh')],env=env,text=True,capture_output=True)
            self.assertEqual(result.returncode,1)
            self.assertEqual(len(log.read_text().splitlines()),2)
            self.assertIn('2 cases, 1 failed',result.stdout)

    def test_14_plot_script_checks_checkpoint(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            script=Path(tmp)/'plot_traverse.sh';shutil.copy2(ROOT/'plot_traverse.sh',script)
            result=subprocess.run(['bash',str(script),'torsion','1'],text=True,capture_output=True)
            self.assertEqual(result.returncode,1)
            self.assertIn('Missing checkpoint',result.stderr)

    def test_15_full_clamp_factory_is_separate_and_strict(self):
        m=load_problem_adapter(ROOT/'adapters/constraints/full_clamp.py')
        self.assertFalse(hasattr(m.build_problem('composite',{}),'build_load_vector'))
        with self.assertRaises(ValueError):m.build_problem('composite',{'location':'start'})


if __name__=='__main__':unittest.main()
