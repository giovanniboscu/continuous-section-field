"""Figure 9 profiles recovered exclusively from the native CSF-CUF field."""
import csv
import numpy as np


def write_outputs(u, model, case, problem_definition):
    y = float(problem_definition.problem_options['point']['y'])
    domains = model.section_provider.domains(0.5)
    domain, = [d for d in domains if any(np.allclose(v, [y, .045]) for v in d.vertices)]
    z = .045
    edges = case.longitudinal.element_boundaries
    nodes = np.r_[edges[0], np.concatenate([
        np.linspace(a,b,case.longitudinal.order+1)[1:] for a,b in zip(edges,edges[1:])
    ])]
    case.output_dir.mkdir(parents=True,exist_ok=True)
    path = case.output_dir/'profile.csv'
    with path.open('w',newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['x_m','w_mm','sigma_left_MPa','sigma_right_MPa'])
        for x in nodes:
            w = float(u(x,y,z)[2])*1000
            stresses = [float(u.stress(np.nextafter(x,end), y,z,domain.domain_id)[0])/1e6
                        for end in (0.,1.)]
            writer.writerow([x,w,*stresses])
    return [path]
