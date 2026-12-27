# -*- coding: utf-8 -*-
"""Stair FEM (analysis = "fem"): the waist slabs and the landing as one folded plate of flat shell elements.

Element: 4-node rectangle in its own plane — ACM plate bending (flatfem._elem, w / w,x / w,y) + bilinear plane-stress
membrane (2×2 Gauss) + a small drilling stiffness ; local axes e1 (along a), e2 (along b), e3 = e1 × e2 (upward) ;
rotated to global x, y, z (6 dof a node).  Units kg, m.
Mesh: every flight a grid along its slope (≤ 0.25 m) × across its width (≥ 4 divisions) ; the landing a grid that holds the
flights' edge nodes, so flight and landing share the kink line (the folded plate is continuous there).
Supports (as the tributary method assumes them): the bottom edge of flight 1 pinned (x, y, z) ; the top edge of the last
flight held vertically and across the run (free along the run: no arching thrust) ; the far edge of the landing held
vertically (the landing beam on its two posts).
Loads: vertical, per plan area — flights wD (waist + steps + SDL) / LL_stair, landing 2400·t + SDL / LL_stair, lumped at the nodes.
Results: moments per metre at the element centres (local, sagging +) for cases D and L ; support reactions by group."""
import math
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl
from frame3d import _PMAP
from flatfem import _elem, _Pk

NU = 0.2


def _membrane(a, b, E, t):
    """bilinear plane-stress rectangle, dofs (u, v) at (0,0), (a,0), (a,b), (0,b)"""
    C = E * t / (1 - NU * NU) * np.array([[1, NU, 0], [NU, 1, 0], [0, 0, (1 - NU) / 2]])
    K = np.zeros((8, 8)); g = 1 / math.sqrt(3)
    for xi in (-g, g):
        for et in (-g, g):
            dN = [(-(1 - et) / 4, -(1 - xi) / 4), ((1 - et) / 4, -(1 + xi) / 4), ((1 + et) / 4, (1 + xi) / 4), (-(1 + et) / 4, (1 - xi) / 4)]
            B = np.zeros((3, 8))
            for k, (dx, dy) in enumerate(dN):
                nx, ny = dx * 2 / a, dy * 2 / b
                B[0, 2 * k] = nx; B[1, 2 * k + 1] = ny; B[2, 2 * k] = ny; B[2, 2 * k + 1] = nx
            K += B.T @ C @ B * (a * b / 4)
    return K


def _shell(a, b, E, t):
    """24×24 local stiffness (6 dof a node: u, v, w, rx, ry, rz in e1, e2, e3) + the ACM pieces for the moments"""
    A, Ku, fq, Db = _elem(a, b)
    D = E * t ** 3 / (12 * (1 - NU * NU))
    T = np.zeros((12, 24))
    for k in range(4):
        for j, (g, sgn) in enumerate(_PMAP): T[3 * k + j, 6 * k + g] = sgn
    K = T.T @ (D * Ku) @ T
    Km = _membrane(a, b, E, t)
    for i in range(4):
        for j in range(4):
            for p in range(2):
                for q in range(2): K[6 * i + p, 6 * j + q] += Km[2 * i + p, 2 * j + q]
    kd = 1e-3 * E * t * a * b                      # drilling (rz) — keeps the coplanar nodes non-singular
    for i in range(4): K[6 * i + 5, 6 * i + 5] += kd
    return K, dict(A=A, T=T, Db=Db, D=D)


def solve(g, t, wD, wL, qDland, qLland, E, h=0.25):
    """g = stairs.geometry(...) ; t waist / landing thickness (m) ; wD, wL flight loads (kg/m² plan) ; qDland, qLland landing loads ;
    returns dict(flights=[{Mx+, Mx−, My+} per case], land={…}, R={group: [D, L]}, w (mm, D+L), n elements)"""
    nodes, key = [], {}

    def nd(p):
        k = (round(p[0], 4), round(p[1], 4), round(p[2], 4))
        if k not in key: key[k] = len(nodes); nodes.append(np.array(p, float))
        return key[k]
    fl, lands = g["flights"], g["landings"]
    W = float(g["w"])
    # landing grid first (its lines carry the flights' edge positions)
    els = []                                        # (nodes 4, a, b, R 3×3, q plan factor, region, (qD, qL))
    acr = [-W / 2 + W * i / max(4, math.ceil(W / h - 1e-9)) for i in range(max(4, math.ceil(W / h - 1e-9)) + 1)]
    if lands:
        Ld = lands[0]; cx, cy = Ld["c"]; x0, x1, y0, y1 = cx - Ld["sx"] / 2, cx + Ld["sx"] / 2, cy - Ld["sy"] / 2, cy + Ld["sy"] / 2
        xs = set(np.linspace(x0, x1, max(4, math.ceil((x1 - x0) / h - 1e-9)) + 1)); ys = set(np.linspace(y0, y1, max(4, math.ceil((y1 - y0) / h - 1e-9)) + 1))
        for f in fl:
            e2 = (-f["d"][1], f["d"][0])
            for end in (f["a"], f["b"]):
                for c in acr:
                    px, py = end[0] + e2[0] * c, end[1] + e2[1] * c
                    if x0 - 1e-6 <= px <= x1 + 1e-6 and y0 - 1e-6 <= py <= y1 + 1e-6:
                        if f["d"][0] == 0: xs.add(px)
                        else: ys.add(py)
        xs = sorted({round(v, 4) for v in xs}); ys = sorted({round(v, 4) for v in ys}); z = Ld["z"]
        Rl = np.eye(3)
        for i in range(len(xs) - 1):
            for j in range(len(ys) - 1):
                a_, b_ = xs[i + 1] - xs[i], ys[j + 1] - ys[j]
                if a_ < 1e-4 or b_ < 1e-4: continue
                ns = [nd((xs[i], ys[j], z)), nd((xs[i + 1], ys[j], z)), nd((xs[i + 1], ys[j + 1], z)), nd((xs[i], ys[j + 1], z))]
                els.append((ns, a_, b_, Rl, 1.0, "land", (qDland, qLland)))
    for k, f in enumerate(fl):
        d = f["d"]; run = f["run"]; dz = f["z1"] - f["z0"]; Lt = math.hypot(run, dz); cs = run / Lt
        e1 = np.array([d[0] * cs, d[1] * cs, dz / Lt]); e2 = np.array([-d[1], d[0], 0.0]); e3 = np.cross(e1, e2)
        R = np.array([e1, e2, e3])
        ns_ = max(4, math.ceil(run / h - 1e-9)); ss = [run * i / ns_ for i in range(ns_ + 1)]
        P = lambda s, c: (f["a"][0] + d[0] * s + e2[0] * c, f["a"][1] + d[1] * s + e2[1] * c, f["z0"] + dz * s / run)
        for i in range(ns_):
            for j in range(len(acr) - 1):
                ns = [nd(P(ss[i], acr[j])), nd(P(ss[i + 1], acr[j])), nd(P(ss[i + 1], acr[j + 1])), nd(P(ss[i], acr[j + 1]))]
                els.append((ns, (ss[i + 1] - ss[i]) / cs, acr[j + 1] - acr[j], R, cs, "f%d" % k, (wD, wL)))
    nn = len(nodes); ndof = 6 * nn
    rows, cols, vals = [], [], []; F = {"D": np.zeros(ndof), "L": np.zeros(ndof)}; pre = []
    for (ns, a_, b_, R, cpl, reg, (qd, ql)) in els:
        K, pr = _shell(a_, b_, E, t)
        T = np.kron(np.eye(8), R); Kg = T.T @ K @ T; dof = [6 * n + i for n in ns for i in range(6)]
        for p in range(24):
            for q in range(24):
                if Kg[p, q] != 0.0: rows.append(dof[p]); cols.append(dof[q]); vals.append(Kg[p, q])
        Ap = a_ * b_ * cpl                          # plan area
        for n in ns: F["D"][6 * n + 2] -= qd * Ap / 4; F["L"][6 * n + 2] -= ql * Ap / 4
        pre.append(dict(T=T, dof=dof, pr=pr, a=a_, b=b_, reg=reg))
    Kf = sp.coo_matrix((vals, (rows, cols)), shape=(ndof, ndof)).tocsr()
    # supports
    fix, grp = {}, {}
    f0, fN = fl[0], fl[-1]
    for c in acr:
        e2 = (-f0["d"][1], f0["d"][0]); n = key.get((round(f0["a"][0] + e2[0] * c, 4), round(f0["a"][1] + e2[1] * c, 4), round(f0["z0"], 4)))
        if n is not None: fix[n] = [0, 1, 2]; grp[n] = "bot"
        e2 = (-fN["d"][1], fN["d"][0]); n = key.get((round(fN["b"][0] + e2[0] * c, 4), round(fN["b"][1] + e2[1] * c, 4), round(fN["z1"], 4)))
        if n is not None: fix[n] = [2] + ([0] if fN["d"][0] == 0 else [1]); grp[n] = "top"
    if lands:
        Ld = lands[0]; d0 = fl[0]["d"]; cx, cy = Ld["c"]
        far = (cx + d0[0] * Ld["sx"] / 2, cy + d0[1] * Ld["sy"] / 2)
        for n, p in enumerate(nodes):
            if abs(p[2] - Ld["z"]) > 1e-4 or n in fix: continue
            if (d0[0] != 0 and abs(p[0] - far[0]) < 1e-4) or (d0[1] != 0 and abs(p[1] - far[1]) < 1e-4): fix[n] = [2]; grp[n] = "land"
    held = sorted(6 * n + i for n, v in fix.items() for i in v)
    free = np.setdiff1d(np.arange(ndof), held)
    Kff = Kf[free][:, free]
    out = {}
    for c in ("D", "L"):
        U = np.zeros(ndof); U[free] = spl.spsolve(Kff.tocsc(), F[c][free])
        Rv = Kf @ U - F[c]
        R = {}
        for n, gname in grp.items(): R[gname] = R.get(gname, 0.0) + float(Rv[6 * n + 2])
        M = []
        for e in pre:
            Ul = e["T"] @ U[e["dof"]]; pr = e["pr"]
            cc = pr["A"] @ (pr["T"] @ Ul)
            m = -pr["D"] * (pr["Db"] @ (_Pk(e["a"] / 2, e["b"] / 2) @ cc))      # [mx, my, mxy] at the centre, sagging +
            M.append(m)
        out[c] = dict(U=U, R=R, M=np.array(M))
    regs = sorted({e["reg"] for e in pre})
    res = dict(n=len(pre), nodes=nn, R={k: [out["D"]["R"].get(k, 0.0), out["L"]["R"].get(k, 0.0)] for k in ("bot", "top", "land")},
               w=round(-1000 * float(min(out["D"]["U"][2::6] + out["L"]["U"][2::6])), 2), reg={})
    for r in regs:
        idx = [i for i, e in enumerate(pre) if e["reg"] == r]
        q = {}
        for c in ("D", "L"):
            Mc = out[c]["M"][idx]
            q[c] = dict(xp=float(max(0.0, (Mc[:, 0] + abs(Mc[:, 2])).max())), xn=float(max(0.0, -(Mc[:, 0] - abs(Mc[:, 2])).min())),
                        yp=float(max(0.0, (Mc[:, 1] + abs(Mc[:, 2])).max())), yn=float(max(0.0, -(Mc[:, 1] - abs(Mc[:, 2])).min())))
        res["reg"][r] = q
    return res
