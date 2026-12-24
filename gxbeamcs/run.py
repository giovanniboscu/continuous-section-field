"""Export CSF sections and optionally run the native Julia solver."""
import argparse
import csv
import subprocess
from pathlib import Path
from bridge import load_field, export_section

ROOT = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--n', type=int, default=4, help='Q4 subdivisions per domain edge')
    p.add_argument('--stations', type=float, nargs='+', default=[0, 500, 1000])
    p.add_argument('--output', type=Path, default=ROOT/'output', help='Output directory')
    p.add_argument('--gxbeamcs', type=Path, help='GXBeamCS checkout (Julia project); omit for export only')
    p.add_argument('--julia', default='julia', help='Julia executable')
    a = p.parse_args()
    if a.n < 1:
        p.error('n must be positive')
    if any(not 0 <= x <= 1000 for x in a.stations):
        p.error('station outside model')
    if a.gxbeamcs and not (a.gxbeamcs/'Project.toml').is_file():
        p.error('--gxbeamcs must point to a GXBeamCS project directory')
    names = [format(x, '.12g') for x in a.stations]
    if len(set(names)) != len(names):
        p.error('duplicate station or colliding station folder name')
    output = a.output.resolve()
    field = load_field(ROOT/'model.yaml')
    directories = []
    # Remove stale solved results only for the stations being regenerated.
    (output/'summary.csv').unlink(missing_ok=True)
    for x, name in zip(a.stations, names):
        directory = output/name
        for result in ('compliance.csv', 'stiffness.csv', 'properties.csv'):
            (directory/result).unlink(missing_ok=True)
        print(x, export_section(field, x, a.n, directory), flush=True)
        directories.append(directory)

    if a.gxbeamcs:
        subprocess.run([a.julia, '--startup-file=no', f'--project={a.gxbeamcs.resolve()}',
                        str(ROOT/'solve.jl'), *map(str, directories)], check=True)
        rows = []
        for x, directory in zip(a.stations, directories):
            with (directory/'properties.csv').open(newline='') as f:
                records = list(csv.DictReader(f))
            if len(records) != 1:
                raise RuntimeError(f'Unexpected properties.csv in {directory}')
            rows.append({'station_mm': x, **records[0]})
        with (output/'summary.csv').open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        print(f'Section properties: {output / "summary.csv"}')


if __name__ == '__main__':
    main()
