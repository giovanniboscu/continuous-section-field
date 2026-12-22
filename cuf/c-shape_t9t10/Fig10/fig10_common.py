"""Shared configuration for Figure 10."""

from pathlib import Path
import re
import numpy as np
import yaml


ROOT = Path(__file__).resolve().parent

TAGS = (
    ["LE"]
    + [f"TE{n}" for n in range(2, 9)]
    + [f"LE13_TE{n}" for n in range(2, 9)]
    + [f"LE9_TE{n}" for n in range(3, 9)]
    + [f"LE5_TE{n}" for n in range(4, 9)]
)

FIELDS = (
    "x_m",
    "w_mm",
    "sigma_left_MPa",
    "sigma_right_MPa",
)

DOF_RE = re.compile(
    r"global assembly complete:\s*DOFs=(\d+)"
)


def case_path(tag):
    return ROOT / "cases" / f"Fig10_{tag}.yaml"


def out_dir(tag):
    return ROOT / "output" / f"Fig10_{tag}"


def config(tag):
    return yaml.safe_load(case_path(tag).read_text())


def expected_dofs(tag):
    c = config(tag)

    order = c["cuf"]["order"]
    labels = c["cuf"]["basis_options"]["node_bases"]

    if len(labels) != 67 or set(labels) - {"TE", "LE9"}:
        raise ValueError(f"{tag}: invalid nodal assignment")

    return 3 * (
        labels.count("LE9") * 75
        + labels.count("TE") * (order + 1) * (order + 2) // 2
    )


def profile(tag):
    path = out_dir(tag) / "profile.csv"

    arr = np.genfromtxt(
        path,
        delimiter=",",
        names=True,
        encoding="utf-8-sig",
    )

    if arr.dtype.names != FIELDS:
        raise ValueError(f"{path}: wrong columns")

    data = np.column_stack([arr[f] for f in FIELDS])

    if data.shape != (67, 4) or not np.isfinite(data).all():
        raise ValueError(f"{path}: expected 67 finite rows")

    c = config(tag)["longitudinal"]
    edges = c["element_boundaries"]
    degree = c["order"]

    grid = np.r_[
        edges[0],
        np.concatenate([
            np.linspace(a, b, degree + 1)[1:]
            for a, b in zip(edges, edges[1:])
        ]),
    ]

    np.testing.assert_allclose(
        data[:, 0], grid, rtol=0, atol=1e-12
    )

    if abs(data[33, 0] - 0.5) > 1e-12:
        raise ValueError(f"{path}: missing midspan")

    return data


def read_result(tag):
    data = profile(tag)

    return (
        expected_dofs(tag),
        float(data[33, 1]),
        float(data[33, 2]),
    )