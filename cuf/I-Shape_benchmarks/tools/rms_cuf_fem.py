#!/usr/bin/env python3
"""RMS di U_CUF-U_FEM a partire da due checkpoint .npz, in qualunque ordine.

    python3 rms_cuf_fem.py solution.npz risultato.cuf.npz --sampling gauss2

I due campi sono valutati alle stesse coordinate (x,y,z). La quadratura
sugli elementi FEM considera solo i punti in cui e' definito anche il campo
CUF (intersezione campionata dei domini); stampa la frazione di volume
campionato usata. Non confronta direttamente array nodali di mesh diverse.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np

try:
    from csf.cuf.solver.compiled_field import CompiledDisplacementField
except ImportError as exc:
    raise SystemExit("Manca csf: attiva il venv del repository continuous-section-field") from exc

SIGNS = np.asarray(((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
                    (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)), dtype=float)


def shape(q):
    return np.prod(1.0 + SIGNS * q, axis=1) / 8.0


def grad_shape(q):
    out = np.empty((8, 3))
    for j in range(3):
        k, l = (i for i in range(3) if i != j)
        out[:, j] = SIGNS[:, j] * (1+SIGNS[:, k]*q[k]) * (1+SIGNS[:, l]*q[l]) / 8
    return out


def load_fem(path):
    with np.load(path, allow_pickle=False) as data:
        required = {"nodes", "elements", "displacement", "status"}
        if not required.issubset(data.files):
            raise ValueError(f"FEM NPZ: mancano {sorted(required-set(data.files))}")
        if str(data["status"].item()) != "solved_opensees":
            raise ValueError("Il checkpoint FEM non dichiara status=solved_opensees")
        xyz = np.asarray(data["nodes"], float)
        elements = np.asarray(data["elements"])
        u = np.asarray(data["displacement"], float)
        x0 = float(data["x0"].item()) if "x0" in data.files else float(xyz[:, 0].min())
        x1 = float(data["x1"].item()) if "x1" in data.files else float(xyz[:, 0].max())
    if xyz.ndim != 2 or xyz.shape[1] != 3 or u.shape != xyz.shape:
        raise ValueError("FEM nodes/displacement devono avere forma (N,3)")
    if (elements.ndim != 2 or elements.shape[1] != 8 or not len(elements)
            or not np.issubdtype(elements.dtype, np.integer)):
        raise ValueError("FEM elements deve essere intero, forma (M,8)")
    if (len(xyz) == 0 or elements.min() < 0 or elements.max() >= len(xyz)
            or not np.isfinite(xyz).all() or not np.isfinite(u).all() or x1 <= x0):
        raise ValueError("Dati FEM invalidi o non finiti")
    return xyz, elements, u, x0, x1


def identify_checkpoints(first, second):
    """Distingue i formati dai contenuti NPZ, senza dipendere dai nomi dei file."""
    kinds = []
    for path in (first, second):
        with np.load(path, allow_pickle=False) as data:
            keys = set(data.files)
        if {"nodes", "elements", "displacement"} <= keys:
            kinds.append("fem")
        elif {"element_x_starts", "element_x_ends"} <= keys:
            kinds.append("cuf")
        else:
            raise ValueError(f"Formato NPZ non riconosciuto: {path}")
    if kinds == ["cuf", "fem"]:
        return first, second
    if kinds == ["fem", "cuf"]:
        return second, first
    raise ValueError("Servono un NPZ CUF e un NPZ FEM, in qualunque ordine; "
                     f"formati ricevuti: {kinds}")


def paired_statistics(field, nodes, elements, u_nodes, *, sampling, chunk):
    g = 1/math.sqrt(3)
    qs = [(0.,0.,0.)] if sampling == "centers" else [
        (a,b,c) for a in (-g,g) for b in (-g,g) for c in (-g,g)]
    sum_w = 0.; total_w = 0.
    comp_delta2 = np.zeros(3); comp_ref2 = np.zeros(3)
    npoints = 0; total_points = 0; max_norm = 0.
    for start in range(0, len(elements), chunk):
        ids = elements[start:start+chunk]
        p = nodes[ids]
        u = u_nodes[ids]
        for natural in qs:
            q = np.asarray(natural)
            N = shape(q)
            xyz = np.einsum("n,end->ed", N, p)
            ufem = np.einsum("n,end->ed", N, u)
            dN = grad_shape(q)
            jac = np.einsum("eni,nj->eij", p, dN)
            det = np.linalg.det(jac)
            if not np.isfinite(det).all() or (det <= 0).any():
                raise ValueError(f"H8 invertito/degenerato nel blocco di elementi {start+1}...")
            w = (8. * det if sampling == "centers" else det)
            total_w += float(w.sum())
            total_points += len(w)
            keep = np.zeros(len(w), dtype=bool)
            ucuf = np.empty_like(ufem)
            # Stesse coordinate fisiche per entrambi i campi: si escludono
            # esclusivamente punti esterni al dominio CUF.
            for i, (x, y, z) in enumerate(xyz):
                if not field.x_start <= x <= field.x_end:
                    continue
                try:
                    ucuf[i] = field(float(x), float(y), float(z))
                except ValueError as exc:
                    if "lies outside solved transverse domains" in str(exc):
                        continue
                    raise
                keep[i] = True
            if not np.any(keep):
                continue
            u_valid, fem_valid, w_valid = ucuf[keep], ufem[keep], w[keep]
            if not np.isfinite(u_valid).all():
                raise ValueError("Valori CUF non finiti")
            delta = u_valid-fem_valid
            d2 = delta*delta
            r2 = fem_valid*fem_valid
            comp_delta2 += np.einsum("n,nd->d", w_valid, d2)
            comp_ref2 += np.einsum("n,nd->d", w_valid, r2)
            sum_w += float(w_valid.sum())
            npoints += len(w_valid)
            max_norm = max(max_norm, float(np.linalg.norm(delta, axis=1).max()))
    if not npoints:
        raise ValueError("Nessun punto di quadratura appartiene a entrambi i domini")
    sum_delta2 = float(comp_delta2.sum()); sum_ref2 = float(comp_ref2.sum())
    return {
        "points": npoints, "total_points": total_points,
        "volume": sum_w, "total_volume": total_w,
        "rms_vector": math.sqrt(sum_delta2/sum_w),
        "l2_relative_percent": 100*math.sqrt(sum_delta2/sum_ref2) if sum_ref2 else None,
        "max_point_difference": max_norm,
        "rms_components": np.sqrt(comp_delta2/sum_w),
        "relative_components_percent": [
            100*math.sqrt(d/r) if r > 1e-24*sum_ref2 else None
            for d,r in zip(comp_delta2,comp_ref2)],
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("npz1", type=Path, help="checkpoint CUF oppure FEM OpenSees")
    ap.add_argument("npz2", type=Path, help="l'altro checkpoint (ordine libero)")
    ap.add_argument("--sampling", choices=("centers", "gauss2"), default="centers",
                    help="centri H8 (1 punto) oppure quadratura 2x2x2; default centers")
    ap.add_argument("--chunk", type=int, default=1000, help="H8 per blocco; default 1000")
    args = ap.parse_args()
    if args.chunk < 1:
        ap.error("--chunk deve essere positivo")
    cuf_path, fem_path = identify_checkpoints(args.npz1, args.npz2)
    field = CompiledDisplacementField.load(cuf_path)
    xyz, elements, u, _, _ = load_fem(fem_path)
    s = paired_statistics(field, xyz, elements, u, sampling=args.sampling, chunk=args.chunk)
    print(f"CUF: {cuf_path}\nFEM: {fem_path}\n"
          f"Punti comuni: {s['points']}/{s['total_points']}; "
          f"volume campionato comune: {s['volume']:.9g}/{s['total_volume']:.9g} "
          f"({100*s['volume']/s['total_volume']:.5g}% del FEM); "
          f"campionamento: {args.sampling}")
    print("RMS vettoriale = sqrt(Σ w ||U_CUF-U_FEM||² / Σ w): "
          f"{s['rms_vector']:.9g} unita di spostamento")
    print("L2 relativo = 100 sqrt(Σ w ||U_CUF-U_FEM||² / Σ w ||U_FEM||²): "
          f"{s['l2_relative_percent']:.9g}%" if s['l2_relative_percent'] is not None
          else "L2 relativo indefinito: campo FEM nullo")
    print(f"Max ||differenza|| ai punti campionati: {s['max_point_difference']:.9g}")
    for i, name in enumerate(("ux", "uy", "uz")):
        rel = s['relative_components_percent'][i]
        print(f"{name}: RMS={s['rms_components'][i]:.9g}; "
              f"L2 relativo={'indefinito' if rel is None else f'{rel:.9g}%'}")


if __name__ == "__main__":
    main()
