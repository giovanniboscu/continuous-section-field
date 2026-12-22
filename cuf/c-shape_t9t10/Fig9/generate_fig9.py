"""Reproduce Fig. 9 and the four associated Table 1 rows from CSF-CUF profiles.

python generate_fig9.py
python generate_fig9.py "risultati_Fig9(1).zip"
python generate_fig9.py output --out output/Fig9 --cuf-only
"""
import argparse
import csv
import zipfile
from pathlib import Path

import numpy as np
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator, FormatStrFormatter

ROOT = Path(__file__).resolve().parent
STYLES = [
    ("LE", "LE", "red", "o", "-"),
    ("LE13_TE4", r"LE$^{×13}$-TE4$^{×7}$", "blue", "^", (0, (3, 2))),
    ("LE9_TE7", r"LE$^{×9}$-TE7$^{×11}$", "#ff00ff", "s", "-"),
    ("LE5_TE8", r"LE$^{×5}$-TE8$^{×15}$", "green", "D", (0, (2.5, 2))),
]
# Carrera, Zappino & Li, Table 1. Used only for the comparison CSV.
REFERENCES = {"LE": (-3.326, 218.0), "LE13_TE4": (-3.227, 217.4),
              "LE9_TE7": (-3.206, 219.0), "LE5_TE8": (-2.938, 219.9)}
FIELDS = ("x_m", "w_mm", "sigma_left_MPa", "sigma_right_MPa")


def read_profiles(source):
    profiles = {}
    archive = zipfile.ZipFile(source) if source.is_file() else None
    try:
        for tag, *_ in STYLES:
            name = f"Fig9_{tag}/profile.csv"
            if archive:
                matches = [p for p in archive.namelist() if ("/"+p).endswith("/"+name)]
                if len(matches) != 1:
                    raise ValueError(f"Expected exactly one {name} in {source}")
                stream = archive.open(matches[0])
            else:
                path = source / name
                if not path.exists():
                    path = source / "output" / name
                stream = path.open("rb")
            with stream:
                raw = np.genfromtxt(stream, delimiter=",", names=True, encoding="utf-8-sig")
            if not set(FIELDS).issubset(raw.dtype.names or ()):
                raise ValueError(f"Invalid columns in {name}. Expected {FIELDS}")
            rows = np.column_stack([raw[f] for f in FIELDS])
            if rows.shape != (67, 4) or not np.isfinite(rows).all():
                raise ValueError(f"Expected 67 finite rows in {name}")
            x = rows[:, 0]
            if not np.all(np.diff(x) > 0) or not np.allclose(x[[0,33,66]], [0,.5,1]):
                raise ValueError(f"Invalid longitudinal coordinates in {name}")
            if profiles:
                np.testing.assert_allclose(x, profiles["LE"][:, 0], atol=1e-12, rtol=0)
            profiles[tag] = rows
    finally:
        if archive:
            archive.close()
    return profiles


def write_table(data, out):
    with (out / "Table1_Fig9.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["model", "w_paper_mm", "w_CUF_mm", "abs_delta_w_mm",
                         "abs_delta_w_pct", "sigma_paper_MPa", "sigma_CUF_MPa",
                         "abs_delta_sigma_MPa", "abs_delta_sigma_pct", "match_printed"])
        for tag, rows in data.items():
            w0, s0 = REFERENCES[tag]
            _, w, s, _ = rows[33]
            dw, ds = abs(w-w0), abs(s-s0)
            match = round(float(w), 3) == w0 and round(float(s), 1) == s0
            writer.writerow([tag, w0, w, dw, 100*dw/abs(w0), s0, s, ds, 100*ds/abs(s0), match])
            print(f"{tag:12}  w = {w:.6f} mm   sigma = {s:.6f} MPa   match = {match}")


def plot(data, out, full):
    fig = plt.figure(figsize=(5.9, 8.85))
    for j in (0, 1):
        ax = fig.add_axes([.138, .621 if not j else .178, .796, .342])
        if full:
            filename = "abaqus_stress.csv" if j else "abaqus_w.csv"
            x, v = np.loadtxt(ROOT / "fig9" / filename, delimiter=",", skiprows=1).T
            if j:
                # Leave gaps where the published ABAQUS trace is obscured.
                jumps = np.where(np.diff(x) > .012)[0] + 1
                x, v = np.insert(x, jumps, np.nan), np.insert(v, jumps, np.nan)
            ax.plot(x, v/(100 if j else 1), color="black", lw=.72, label="ABAQUS")
        for tag, label, col, marker, style in STYLES:
            x, w, left, right = data[tag].T
            size = (4.2 if marker == "o" else 3.2) if j else (2.65 if marker == "^" else 2.2)
            ax.plot(x, left/100 if j else w, c=col, marker=marker, ms=size,
                    mew=.55 if j else .38, mfc="white" if marker in "os" else col,
                    ls=style, lw=.55, label=label)
        ax.set_xlim(-.01, 1.01)
        ax.set_ylim((-.5, 2.75) if j else (-3.75, .5))
        for axis, step in [(ax.xaxis, .1), (ax.yaxis, .5)]:
            axis.set_major_locator(MultipleLocator(step))
            axis.set_minor_locator(MultipleLocator(step/2))
            axis.set_major_formatter(FormatStrFormatter("%.1f"))
        ax.tick_params(which="major", length=4, width=.65, labelsize=9.4)
        ax.tick_params(which="minor", length=2.1, width=.55)
        ax.grid(ls=(0, (2.5, 2.5)), color="#a0a0a0" if j else "#525252", lw=.45)
        ax.set_axisbelow(True)
        ax.set_xlabel("y/m", fontsize=11, labelpad=5)
        ax.set_ylabel(r"$\sigma_{yy}$ / [100 MPa]" if j else "w / [mm]", fontsize=11, labelpad=5)
        ax.legend(loc="upper right" if j else "center right",
                  bbox_to_anchor=(.99, .935 if j else .36), fontsize=10.6, frameon=False,
                  borderaxespad=.4, labelspacing=.32, handletextpad=.32, handlelength=2.3)
        title = r"(b) Axial stress, $\sigma_{yy}$." if j else "(a) Vertical displacement, $w$."
        fig.text(.53, .105 if j else .548, title, fontfamily="DejaVu Serif", ha="center", fontsize=10.4)
    fig.text(.5, .065, "Figure 9.  Vertical displacement and axial stress along the free edge of the C-section beam.",
             ha="center", fontfamily="DejaVu Serif", fontsize=8.5)
    note = ("All four CSF–CUF curves use the supplied results at 67 longitudinal nodes per model.\n"
            "ABAQUS digitized from Carrera, Zappino & Li, Fig. 9. Shared nodes use the left stress limit."
            if full else "Four CSF–CUF profiles, each evaluated at 67 longitudinal nodes. Shared nodes use the left stress limit.")
    fig.text(.5, .033, note, ha="center", va="center", fontsize=7.6, color="#444444")
    name = "Fig9_CSF_CUF" if full else "Fig9_CSF_CUF_solo_CUF"
    fig.savefig(out / (name+".pdf"))
    fig.savefig(out / (name+".png"), dpi=220)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?", default=ROOT/"output")
    parser.add_argument("--out", type=Path, default=ROOT/"output"/"Fig9")
    parser.add_argument("--cuf-only", action="store_true", help="Skip the ABAQUS overlay")
    args = parser.parse_args()
    data = read_profiles(args.source)
    args.out.mkdir(exist_ok=True, parents=True)
    from matplotlib import font_manager
    # Use the original typography only when all required faces are available.
    try:
        for style, weight in (("normal", "normal"), ("italic", "normal"), ("normal", "bold")):
            prop = font_manager.FontProperties(family="Liberation Sans", style=style, weight=weight)
            font_manager.findfont(prop, fallback_to_default=False)
    except ValueError:
        fonts = {"font.family": "DejaVu Sans", "mathtext.fontset": "dejavusans"}
    else:
        fonts = {"font.family": "Liberation Sans", "mathtext.fontset": "custom",
                 "mathtext.rm": "Liberation Sans", "mathtext.it": "Liberation Sans:italic",
                 "mathtext.bf": "Liberation Sans:bold", "mathtext.cal": "DejaVu Sans"}
    mpl.rcParams.update({**fonts, "font.size": 10, "pdf.fonttype": 42,
                         "axes.linewidth": .65, "axes.unicode_minus": False})
    write_table(data, args.out)
    plot(data, args.out, False)
    if not args.cuf_only:
        plot(data, args.out, True)
    print(args.out.resolve())


if __name__ == "__main__":
    main()
