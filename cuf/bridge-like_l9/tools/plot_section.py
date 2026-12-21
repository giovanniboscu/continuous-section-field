"""Draw the exact 14-domain geometry and shared L9 interpolation points."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]


def main():
    model = yaml.safe_load((ROOT/"models/bridge_geometry_L9_14domains.yaml").read_text())
    polygons = model["CSF"]["sections"]["S0"]["polygons"]
    fig, ax = plt.subplots(figsize=(13, 4.8))
    colors = plt.get_cmap("tab20")
    points = []
    for i, p in enumerate(polygons):
        vertices = np.array(p["vertices"], float)
        ax.add_patch(Polygon(vertices, facecolor=colors(i), edgecolor="#273343", linewidth=1.1, alpha=.65))
        center = vertices.mean(axis=0)
        ax.text(*center, str(i+1), ha="center", va="center", fontsize=9, zorder=5,
                bbox=dict(facecolor="white", alpha=.85, edgecolor="none", pad=.6))
        local = [*vertices, *[(a+b)/2 for a,b in zip(vertices,np.roll(vertices,-1,axis=0))], center]
        for point in local:
            if not any(np.max(np.abs(point-q))<1e-10 for q in points): points.append(point)
    points=np.array(points)
    ax.scatter(points[:,0], points[:,1], s=8, c="#172c46", zorder=4)
    ax.set_aspect("equal");ax.autoscale();ax.margins(.03,.18)
    ax.set_xlabel("y [m]");ax.set_ylabel("z [m]")
    ax.set_title(f"Bridge-like section: 14 L9 domains, {len(points)} global interpolation points")
    ax.grid(alpha=.18);fig.tight_layout()
    out=ROOT/"img/section_L9_14domains.png";out.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(out,dpi=180);plt.close(fig)
    print(out)


if __name__ == "__main__":main()
