import unittest
from types import SimpleNamespace as S
from bridge import mesh_section
from check import mesh_integrals, reference


def rectangle(u0,u1,v0,v1,E,name):
    return S(vertices=[(u0,v0),(u1,v0),(u1,v1),(u0,v1)],
             weightabs=E,shear_weightabs=E/2.6,poisson=.3,name=name)


def fixture(x):
    # Synthetic CSF-like objects solely for unit tests. Real runs call CSFReader.
    h = 100 - .08*x
    E_w = 71700 - 20*x
    polygons = []
    for lo,hi in [(-h/2-25,-h/2),(h/2,h/2+25)]:
        for u0,u1 in [(-33,-12.5),(-12.5,12.5),(12.5,33)]:
            polygons.append(rectangle(u0,u1,lo,hi,71700,'flange'))
    for i in range(3):
        polygons.append(rectangle(-12.5,12.5,-h/2+i*h/3,-h/2+(i+1)*h/3,E_w,'web'))
    return S(polygons=polygons)


class TestMesh(unittest.TestCase):
    def test_shared_edge(self):
        nodes,elements=mesh_section(S(polygons=[rectangle(0,1,0,1,26,'a'),
                                                rectangle(1,2,0,1,26,'b')]),4)
        self.assertEqual(len(nodes),45)
        self.assertEqual(len(elements),32)
        self.assertAlmostEqual(elements[0][-1],.3)
        self.assertEqual(len({(round(x,9),round(y,9)) for _,x,y in nodes}),45)

    def test_benchmark_integrals_and_counts(self):
        for x in (0,250,500,750,1000):
            for n,nn,ne in ((4,185,144),(8,657,576)):
                with self.subTest(x=x,n=n):
                    nodes,elements = mesh_section(fixture(x),n)
                    self.assertEqual((len(nodes),len(elements)),(nn,ne))
                    actual = mesh_integrals(nodes,elements)
                    for key,expected in reference(x).items():
                        self.assertAlmostEqual(actual[key]/expected,1,places=10)

    def test_nonisotropic_rejected(self):
        polygon = rectangle(0,1,0,1,26,'a')
        polygon.shear_weightabs = 12.
        with self.assertRaisesRegex(ValueError,'Inconsistent isotropic'):
            mesh_section(S(polygons=[polygon]),1)


if __name__=='__main__': unittest.main()
