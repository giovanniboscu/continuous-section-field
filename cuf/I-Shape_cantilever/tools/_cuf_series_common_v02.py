"""Shared validated orchestration for the independent CUF longitudinal studies v02.

This module runs the independent longitudinal h- and p-series only.
Displacement and sectional-resultant comparisons are separate postprocessors.
"""
from __future__ import annotations
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone
import zipfile
import yaml


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for piece in iter(lambda: f.read(1048576), b''):
            h.update(piece)
    return h.hexdigest()

def read_json(path):
    value = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(value, dict):
        raise ValueError(f'Expected JSON object: {path}')
    return value


def new_run(root):
    root.mkdir(parents=True,exist_ok=True)
    for n in range(1,100000):
        candidate=root/f'run_{n:04d}'
        try:
            candidate.mkdir(exist_ok=False)
            return candidate
        except FileExistsError:pass
    raise RuntimeError('No free run directory')


# Numerical definitions from the author's earlier p- and h-refinement plans.
BASE_NAME = 'i_shaped_taper80_lagrangeL9_v4_E10_web3_composite.yaml'
H_ELEMENTS = (2, 4, 6, 8, 10, 12, 16, 20)
P_ORDERS = tuple(range(2, 13))
VERSION = 'CSF-CUF independent longitudinal studies v02 (2026-11-20)'


def sequence(kind):
    if kind == 'p':
        return tuple((10, p) for p in P_ORDERS)
    if kind == 'h':
        return tuple((n, 12) for n in H_ELEMENTS)
    raise ValueError(f'Unsupported CUF study: {kind}')


def contained(path: Path, directory: Path, label: str) -> Path:
    p = Path(path).resolve()
    root = Path(directory).resolve()
    if not p.is_relative_to(root):
        raise ValueError(f'{label} leaves the I-Shape_cantilever project: {p} (root: {root})')
    return p


def json_save(path: Path, data: dict):
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False,
                                    allow_nan=False) + '\n', encoding='utf-8')
    temporary.replace(path)


def fixed_signature(case):
    """All resolved physical and numerical controls except longitudinal h and p.

    Excludes case.name and output.directory, which are deliberately unique.
    Includes external basis options and adapter references to catch accidental
    changes beyond the designated longitudinal discretization.
    """
    return (
        str(case.problem_path.resolve()),
        str(case.problem_adapter_path),
        str(case.problem_load_adapter_path),
        str(case.problem_constraint_adapter_path),
        case.cuf.basis, case.cuf.order,
        json.dumps(case.cuf.basis_options, sort_keys=True, default=str),
        json.dumps(case.cuf.segments, sort_keys=True, default=str),
        case.longitudinal.method, case.longitudinal.basis,
        json.dumps(case.longitudinal.basis_options, sort_keys=True, default=str),
        case.longitudinal.gauss_order,
        case.longitudinal.material_polynomial_degree,
        case.section_integration.method, case.section_integration.gauss_order,
        case.solver.correctionMITC, case.solver.verifyMITCAssembly,
        case.solver.mitcDiagnostic,
        tuple(case.solver.equilibration.iteration_values),
        case.solver.equilibration.is_sweep,
        tuple(case.sampling.stations), case.sampling.displacement_samples,
        case.sampling.stress_grid, str(case.output_adapter_path),
    )


def expected_raw(base_dict: dict, kind: str, idx: int, elems: int, p_order: int):
    """Exact permitted transformation of the original YAML (no other changes)."""
    d = copy.deepcopy(base_dict)
    d['case']['name'] = f'csf_cuf_{kind}_v02_step_{idx:03d}'
    d['problem']['yaml'] = '../../problems/geometry_material_80pct_composite.yaml'
    d['longitudinal'].pop('element_boundaries', None)
    d['longitudinal']['elements'] = elems
    d['longitudinal']['order'] = p_order
    d['output']['directory'] = (
        f'../../output/cuf_convergence/{kind}_v02/step_{idx:03d}'
    )
    return d


def yaml_study_signature(raw: dict):
    """Compare only case configuration; avoid depending on an external base YAML."""
    if not isinstance(raw, dict):
        raise ValueError('Expected case YAML mapping')
    d = copy.deepcopy(raw)
    d.get('case', {}).pop('name', None)
    d.get('output', {}).pop('directory', None)
    d.get('longitudinal', {}).pop('elements', None)
    d.get('longitudinal', {}).pop('order', None)
    return d


def load_series(kind: str, project: Path, base_path: Path | None, cases_dir: Path, *, max_steps: int | None = None):
    """Load independent study cases via the project case API, without a base YAML."""
    from csf.cuf.case import load_case
    project = project.resolve()
    if cases_dir.resolve() != project / 'cases' / f'convergence_{kind}_v02':
        raise ValueError('Study cases must be in project/cases/convergence_<kind>_v02')
    if not cases_dir.is_dir():
        raise FileNotFoundError(f'Missing study folder: {cases_dir}')
    specs = sequence(kind)
    files_expected = [f'step_{i:03d}.yaml' for i in range(1, len(specs)+1)]
    files_actual = sorted(f.name for f in cases_dir.glob('step_*.yaml'))
    if files_expected != files_actual:
        raise ValueError(f'Incorrect {kind}-series step files. Expected {files_expected}, got {files_actual}')
    items = []
    reference_signature = None
    reference_yaml_signature = None
    reference_problem = None
    for i, (elems, p_order) in enumerate(specs[:max_steps], 1):
        path = (cases_dir / f'step_{i:03d}.yaml').resolve()
        actual_raw = yaml.safe_load(path.read_text(encoding='utf-8'))
        current_yaml_signature = yaml_study_signature(actual_raw)
        if reference_yaml_signature is None:
            reference_yaml_signature = current_yaml_signature
        elif current_yaml_signature != reference_yaml_signature:
            raise ValueError(f'{path}: case settings differ beyond p/h and output labels')
        c = load_case(path)
        if not c.problem_path.is_file():
            raise FileNotFoundError(f'Missing CUF physical problem referenced by {path}: {c.problem_path}')
        current_signature = fixed_signature(c)
        if reference_signature is None:
            reference_signature = current_signature
            reference_problem = c.problem_path.resolve()
        elif current_signature != reference_signature:
            raise ValueError(f'{path}: physical or fixed numerical settings changed')
        if (c.cuf.basis, c.cuf.order) != ('lagrangeL9', 2):
            raise ValueError(f'{path}: expected fixed L9 transverse approximation')
        if (c.longitudinal.elements != elems or c.longitudinal.element_boundaries is not None
                or c.longitudinal.order != p_order or c.longitudinal.number_of_elements != elems):
            raise ValueError(f'{path}: incorrect CUF longitudinal discretization')
        if (not c.solver.equilibration.is_sweep or
                tuple(c.solver.equilibration.iteration_values) != (1,)):
            raise ValueError(f'{path}: expected a single eq1 sweep checkpoint')
        target = (project / 'output' / 'cuf_convergence' / f'{kind}_v02' /
                  f'step_{i:03d}').resolve()
        if c.output_dir.resolve() != target:
            raise ValueError(f'{path}: wrong output.directory {c.output_dir}; expected {target}')
        contained(c.output_dir, project / 'output', 'CUF checkpoint location')
        items.append({
            'step': i, 'elements': elems, 'order': p_order, 'case_name': c.name,
            'case_file': path, 'output_dir': target,
            'checkpoint': target/f'{c.name}_eq1.cuf.npz',
            'response': target/'response_eq1.txt',
        })
    if len({q['case_name'] for q in items}) != len(items):
        raise ValueError('Nonunique case names')
    if len({q['output_dir'] for q in items}) != len(items):
        raise ValueError('Nonunique output paths')
    # Optional base-case is only relevant to the later FEM3D comparison.
    # The CUF study itself never requires or loads it.
    if base_path is not None:
        base = load_case(base_path)
        if base.problem_path.resolve() != reference_problem:
            raise ValueError('FEM3D base case and CUF study refer to different physical problems')
    return items


def physical_input_hashes(base_path: Path | None, case_path: Path):
    """Fingerprint the actual step's references through official CSF APIs."""
    from csf.cuf.case import load_case
    from csf.cuf.problem.problem_api import load_problem
    c = load_case(case_path)
    p = load_problem(c.problem_path)
    filepaths = {'step_case': case_path, 'problem_yaml': Path(p.path),
                 'csf_model_yaml': Path(p.model_path)}
    for kind in ('load', 'constraint'):
        entry = p.problem_options.get(kind)
        if isinstance(entry, dict) and 'adapter' in entry:
            name = str(entry['adapter'])
            if name.endswith('.py') or '/' in name or '\\' in name:
                q = Path(name)
                filepaths[kind+'_adapter'] = q if q.is_absolute() else Path(p.path).parent / q
    return {key:{'path':str(Path(f).resolve()), 'sha256':sha(Path(f).resolve())}
            for key,f in filepaths.items()}

def valid_npz(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size <= 0 or not zipfile.is_zipfile(path):
        return False
    try:
        with zipfile.ZipFile(path) as zf:
            return bool(zf.namelist())
    except (OSError, zipfile.BadZipFile):
        return False


def checkpoint_valid(item: dict, inputs: dict):
    path = item['output_dir'] / 'step_manifest.json'
    ck, resp = item['checkpoint'], item['response']
    if not valid_npz(ck) or not resp.is_file() or not resp.stat().st_size or not path.is_file():
        return False
    try:
        doc = read_json(path)
    except (OSError, ValueError, json.JSONDecodeError):
        return False
    return (doc.get('version') == VERSION and doc.get('status') == 'completed'
            and doc.get('inputs') == inputs and doc.get('case_name') == item['case_name']
            and doc.get('elements') == item['elements'] and doc.get('order') == item['order']
            and doc.get('checkpoint_sha256') == sha(ck)
            and doc.get('response_sha256') == sha(resp))


def report_root(project: Path, path: Path) -> Path:
    if not path.is_absolute():
        path = project / path
    return contained(path, project / 'diagnostics', 'Study diagnostic report')


def run_series(kind: str, argv=None):
    ap = argparse.ArgumentParser(description=f'Execute CUF longitudinal {kind}-series, solver ONLY')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--skip-completed', action='store_true')
    ap.add_argument('--keep-going', action='store_true')
    ap.add_argument('--max-steps', type=int, default=None,
                    help='Run only the first N prepared steps (default: entire series)')
    ap.add_argument('--cases-dir', type=Path, default=Path(f'cases/convergence_{kind}_v02'))
    ap.add_argument('--reports-root', type=Path,
                    default=Path(f'diagnostics/cuf_{kind}_execution_v02'))
    a = ap.parse_args(argv)
    if a.max_steps is not None and not 1 <= a.max_steps <= len(sequence(kind)):
        ap.error(f'--max-steps must be between 1 and {len(sequence(kind))}')
    project = a.cases_dir.resolve().parent.parent
    try:
        # Validate the requested prefix without changing step identities.
        planned_steps = len(sequence(kind))
        items = load_series(kind, project, None, a.cases_dir.resolve(),
                            max_steps=a.max_steps)
        identities = [physical_input_hashes(None, it['case_file']) for it in items]
        root = report_root(project, a.reports_root)
    except (ImportError, OSError, TypeError, ValueError, KeyError) as exc:
        ap.error(str(exc))
    print(f'[CUF {kind} v02] project: {project}',flush=True)
    print(f'[CUF {kind} v02] requested steps: {len(items)}/{planned_steps}', flush=True)
    for it in items:
        print(f"  step {it['step']:03d} N={it['elements']:2d} p={it['order']:2d} => {it['output_dir']}",flush=True)
    if a.dry_run:
        print('[DRY RUN] all resolved files and output paths validated; nothing executed',flush=True)
        return 0
    folder = new_run(root)
    records = [{"step":it['step'],"elements":it['elements'],"order":it['order'],
                "case":str(it['case_file']),"output":str(it['output_dir']),
                "checkpoint":str(it['checkpoint']),"status":"pending",
                "solver_log":None,"reason":None}
               for it in items]
    def save_execution():
        json_save(folder/'execution_result.json',{
            'version':VERSION, 'type':kind, 'status':
            ('completed' if all(r['status'] in ('completed','skipped') for r in records)
             else 'in_progress'), 'records':records,
            'created_utc':datetime.now(timezone.utc).isoformat(),
            'planned_steps':planned_steps, 'requested_steps':len(items),
            'comparison_performed':False, 'fem3d_executed':False})
    save_execution()
    for it, inputs, record in zip(items, identities, records):
        output=it['output_dir']
        if a.skip_completed and checkpoint_valid(it, inputs):
            record['status']='skipped'
            print(f"[CUF {kind} v02] step {it['step']:03d}: SKIP, manifest and hashes verified",flush=True)
            save_execution()
            continue
        if output.exists() and any(output.iterdir()):
            record['status']='blocked'
            record['reason']='Nonempty output, unverified or not allowed to overwrite'
            print(f"[CUF {kind} v02] BLOCKED {output}: not overwriting",file=sys.stderr,flush=True)
            save_execution()
            if not a.keep_going:break
            continue
        # Do not create a series checkpoint before input validation succeeds.
        output.mkdir(parents=True, exist_ok=True)
        log=folder/f"step_{it['step']:03d}.log"
        record['solver_log']=str(log)
        cmd=[sys.executable,'-m','csf.cuf',str(it['case_file'])]
        print(f"[CUF {kind} v02] solve step {it['step']:03d}: N={it['elements']}, p={it['order']}",flush=True)
        try:
            with log.open('w',encoding='utf-8') as stream:
                stream.write('COMMAND: '+' '.join(cmd)+'\nCWD: '+str(project)+'\n\n')
                stream.flush()
                result=subprocess.run(cmd,cwd=project,stdout=stream,
                                      stderr=subprocess.STDOUT,check=False)
            if (result.returncode or not valid_npz(it['checkpoint'])
                    or not it['response'].is_file()
                    or not it['response'].stat().st_size):
                raise RuntimeError(f'Solver exit={result.returncode}, checkpoint/response missing or malformed')
            # Reject changing inputs while the numerical run is executing.
            if physical_input_hashes(None,it['case_file']) != inputs:
                raise RuntimeError('Physical or case inputs changed during solver execution')
            json_save(output/'step_manifest.json',{
                'version':VERSION, 'status':'completed', 'inputs':inputs,
                'case_name':it['case_name'], 'elements':it['elements'],
                'order':it['order'], 'checkpoint_sha256':sha(it['checkpoint']),
                'response_sha256':sha(it['response'])})
            record['status']='completed'
            print(f"[CUF {kind} v02] done step {it['step']:03d}",flush=True)
        except (OSError, RuntimeError, ImportError) as exc:
            record['status']='failed';record['reason']=str(exc)
            print(f"[CUF {kind} v02] FAILED step {it['step']:03d}: {exc}",file=sys.stderr,flush=True)
        save_execution()
        if record['status']=='failed' and not a.keep_going:break
    count=sum(r['status'] in ('completed','skipped') for r in records)
    print(f'[CUF {kind} v02] {count}/{len(items)} valid checkpoints; report: {folder}',flush=True)
    return 0 if count==len(items) else 1
