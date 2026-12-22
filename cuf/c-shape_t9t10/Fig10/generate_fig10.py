"""Generate Figure 10 and compare published Table 1."""

import argparse
import csv
from decimal import Decimal

import numpy as np
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from fig10_common import ROOT, TAGS, read_result


GROUPS = [
    (
        "LE",
        ["LE"],
        "black",
        "s",
    ),
    (
        "TE",
        [f"TE{i}" for i in range(2, 9)],
        "red",
        "o",
    ),
    (
        r"LE$^{13}$–TE$_n^{7}$",
        [f"LE13_TE{i}" for i in range(2, 9)],
        "blue",
        "^",
    ),
    (
        r"LE$^{9}$–TE$_n^{11}$",
        [f"LE9_TE{i}" for i in range(3, 9)],
        "#d000c7",
        "v",
    ),
    (
        r"LE$^{5}$–TE$_n^{15}$",
        [f"LE5_TE{i}" for i in range(4, 9)],
        "green",
        "D",
    ),
]


def errors(results):
    _, w0, s0 = results["LE"]

    if w0 == 0 or s0 == 0:
        raise ValueError("LE reference is zero")

    return {
        tag: (
            d,
            100 * abs((w - w0) / w0),
            100 * (s - s0) / s0,
        )
        for tag, (d, w, s) in results.items()
    }


def draw(ax, data, column):

    for label, tags, color, marker in GROUPS:

        ax.plot(
            [data[t][0] for t in tags],
            [data[t][column] for t in tags],
            color=color,
            marker=marker,
            lw=0.9,
            ms=4,
            label=label,
        )

    ax.axhline(0, color=".75", lw=0.65)
    ax.grid(True, linestyle=":", alpha=0.5)

    ax.set_xlim(
        left=0,
        right=max(x[0] for x in data.values()) * 1.055,
    )


def plot(data, out):

    fig = plt.figure(
        figsize=(7, 8.6),
        layout="constrained",
    )

    gs = fig.add_gridspec(2, 1)

    ax = fig.add_subplot(gs[0])

    draw(ax, data, 1)

    ax.set(
        xlabel="DOFs",
        ylabel="Relative displacement error [%]",
        title="(a) Vertical displacement",
    )

    ax.legend(loc="upper right", fontsize=9)

    vals = np.array([v[2] for v in data.values()])

    broken = (
        vals.min() < -10
        and not np.any(
            (vals > -10) & (vals < -2.5)
        )
        and vals.max() >= -2.5
    )

    if broken:

        sub = gs[1].subgridspec(
            2,
            1,
            height_ratios=[2.6, 1],
            hspace=0.06,
        )

        top = fig.add_subplot(sub[0])
        bot = fig.add_subplot(sub[1], sharex=top)

        draw(top, data, 2)
        draw(bot, data, 2)

        top.set_ylim(
            -2.5,
            max(2.5, vals.max() + 0.2),
        )

        bot.set_ylim(
            min(-105, vals.min() - 4),
            -10,
        )

        top.spines["bottom"].set_visible(False)
        bot.spines["top"].set_visible(False)

        top.tick_params(
            bottom=False,
            labelbottom=False,
        )

        for a, y in ((top, 0), (bot, 1)):
            for x in (0, 1):
                a.plot(
                    [x - 0.012, x + 0.012],
                    [y - 0.015, y + 0.015],
                    transform=a.transAxes,
                    color="black",
                    clip_on=False,
                    lw=0.8,
                )

        top.set(
            title="(b) Axial stress",
            ylabel="Signed stress error [%]",
        )

        bot.set_xlabel("DOFs")
        top.legend(loc="upper left", fontsize=9)

    else:

        ax2 = fig.add_subplot(gs[1])

        draw(ax2, data, 2)

        ax2.set(
            xlabel="DOFs",
            ylabel="Signed stress error [%]",
            title="(b) Axial stress",
        )

        ax2.legend(fontsize=9)

    fig.suptitle(
        "C-section beam — CSF–CUF\n"
        "Reference: computed full LE solution",
        fontsize=12,
    )

    for ext in ("png", "pdf"):
        fig.savefig(
            out / f"Fig10_CSF_CUF.{ext}",
            dpi=240,
        )

    plt.close(fig)


def write_errors(data, results, out):

    with (out / "Fig10_errors.csv").open(
        "w", newline=""
    ) as stream:

        writer = csv.writer(stream)

        writer.writerow([
            "tag",
            "dofs_solver",
            "w_CUF_mm",
            "sigma_CUF_MPa",
            "w_error_pct",
            "sigma_signed_error_pct",
        ])

        for tag in TAGS:

            d, w, s = results[tag]

            writer.writerow([
                tag,
                d,
                w,
                s,
                *data[tag][1:],
            ])


def write_comparison(results, out):

    # Published values are used only for comparison.
    with (ROOT / "fig10_reference_table1.csv").open(
        newline=""
    ) as stream:

        rows = {
            r["tag"]: r
            for r in csv.DictReader(stream)
        }

    if set(rows) != set(TAGS):
        raise ValueError(
            "Paper table contains missing/extra cases"
        )

    with (out / "Table1_comparison.csv").open(
        "w", newline=""
    ) as stream:

        writer = csv.writer(stream)

        writer.writerow([
            "tag",
            "dofs_solver",
            "dofs_paper",
            "dof_difference",
            "w_CUF_mm",
            "w_paper_mm",
            "w_abs_diff_pct",
            "sigma_CUF_MPa",
            "sigma_paper_MPa",
            "sigma_abs_diff_pct",
            "w_matches_printed",
            "sigma_matches_printed",
        ])

        for tag in TAGS:

            d, w, s = results[tag]
            r = rows[tag]

            wp = Decimal(r["w_paper_mm"])
            sp = Decimal(r["sigma_paper_MPa"])

            stress_quantum = Decimal(1).scaleb(
                sp.as_tuple().exponent + 2
            )

            wm = (
                Decimal(str(w)).quantize(
                    Decimal(1).scaleb(
                        wp.as_tuple().exponent
                    )
                ) == wp
            )

            sm = (
                Decimal(str(s)).quantize(
                    stress_quantum
                ) == sp
            )

            writer.writerow([
                tag,
                d,
                r["dofs_paper"],
                d - int(r["dofs_paper"]),
                w,
                wp,
                100 * abs(w - float(wp)) / abs(float(wp)),
                s,
                sp,
                100 * abs(s - float(sp)) / abs(float(sp)),
                wm,
                sm,
            ])


def main():

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument(
        "--no-paper",
        action="store_true",
        help="Skip published Table 1 comparison",
    )

    args = parser.parse_args()

    results = {
        tag: read_result(tag)
        for tag in TAGS
    }

    data = errors(results)

    out = ROOT / "output" / "Fig10"
    out.mkdir(parents=True, exist_ok=True)

    write_errors(data, results, out)
    plot(data, out)

    if not args.no_paper:
        write_comparison(results, out)

    print(out)


if __name__ == "__main__":
    main()