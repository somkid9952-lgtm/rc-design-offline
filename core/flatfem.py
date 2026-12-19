# -*- coding: utf-8 -*-
"""Plate finite-element analysis of the flat-slab roof (whole slab as one continuous plate).

Kirchhoff plate, 4-node rectangular ACM element (12 dof: w, dw/dx, dw/dy per node), units kg, m.
Mesh lines: every column line, every column face (so the critical sections fall on element edges),
subdivided to at most `h` m. Columns: point support w = 0 at the column centre + rotational springs
k = 4·Ec·Ic / H about both axes (column fixed at its base). Drop panels: thicker elements.
Loads: D (slab + SDL + drop panel weight) and L (uniform); with L > 0.75·D (ACI 6.4.3.2) the live load
is also placed in patterns (checkerboard and alternate rows / columns of panels).
Design moments: Wood–Armer (m± = m ± |mxy|) integrated over the column / middle strips at the column
faces (−M) and at the section of largest +M inside the panel."""
import math
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl

NU = 0.2
G3 = [(-math.sqrt(0.6), 5 / 9.0), (0.0, 8 / 9.0), (math.sqrt(0.6), 5 / 9.0)]


def _P(x, y):
    return np.array([1, x, y, x * x, x * y, y * y, x ** 3, x * x * y, x * y * y, y ** 3, x ** 3 * y, x * y ** 3])


def _Px(x, y):
    return np.array([0, 1, 0, 2 * x, y, 0, 3 * x * x, 2 * x * y, y * y, 0, 3 * x * x * y, y ** 3])


def _Py(x, y):
    return np.array([0, 0, 1, 0, x, 2 * y, 0, x * x, 2 * x * y, 3 * y * y, x ** 3, 3 * x * y * y])


def _Pk(x, y):
    """curvatures (w,xx ; w,yy ; 2 w,xy) of the 12 polynomial terms"""
    return np.array([[0, 0, 0, 2, 0, 0, 6 * x, 2 * y, 0, 0, 6 * x * y, 0],
                     [0, 0, 0, 0, 0, 2, 0, 0, 2 * x, 6 * y, 0, 6 * x * y],
                     [0, 0, 0, 0, 2, 0, 0, 4 * x, 4 * y, 0, 6 * x * x, 6 * y * y]], dtype=float)


_CACHE = {}


def _elem(a, b):
    """A (12×12 inverse of the nodal matrix), Kunit (stiffness for D = 1), fq (load vector for q = 1)"""
    key = (round(a, 6), round(b, 6))
    if key in _CACHE: return _CACHE[key]
    C = []
    for (x, y) in ((0, 0), (a, 0), (a, b), (0, b)):
        C += [_P(x, y), _Px(x, y), _Py(x, y)]
    A = np.linalg.inv(np.array(C))
    Db = np.array([[1, NU, 0], [NU, 1, 0], [0, 0, (1 - NU) / 2.0]])
    K = np.zeros((12, 12)); f = np.zeros(12)
    for gx, wx in G3:
        for gy, wy in G3:
            x, y = a / 2 * (1 + gx), b / 2 * (1 + gy); w = wx * wy * a * b / 4
            Bk = _Pk(x, y); K += w * Bk.T @ Db @ Bk; f += w * _P(x, y)
    r = (A, A.T @ K @ A, A.T @ f, Db)
    _CACHE[key] = r
    return r


def _lines(base, faces, h):
    """grid lines: every base line (column / panel lines) kept exactly ; a face line only when ≥ 2 cm from the lines already kept ; gaps split to ≤ h"""
    keep = sorted(set(round(x, 4) for x in base))
    for f in sorted(set(round(x, 4) for x in faces)):
        if all(abs(f - k) >= 0.02 for k in keep): keep.append(f); keep.sort()
    out = [keep[0]]
    for x in keep[1:]:
        g = x - out[-1]
        n = max(1, int(math.ceil(g / h - 1e-9)))
        out += [out[-1] + g * (k + 1) / n for k in range(n - 1)] + [x]
    return out


def solve(pan, cols, cdim, drops, t, dt, head, wD, wL, mat, h=0.30):
    """pan: panels (x, y, c) ; cols {id: (x, y)} ; cdim(cid, ax) column size (m) ; drops {cid: (Dx, Dy)} or {} ;
    wD, wL service loads kg/m2 on the plain slab ; returns dict with section integrator, reactions, spring moments, deflection, mesh"""
    E = 15100.0 * math.sqrt(mat["fc"]) * 1e4                     # kg/m2
    Hc = float(mat.get("Hc", 3.0))
    inside = lambda x, y: any(P["x"][0] - 1e-6 <= x <= P["x"][1] + 1e-6 and P["y"][0] - 1e-6 <= y <= P["y"][1] + 1e-6 for P in pan)
    bx = [v for P in pan for v in P["x"]]; by = [v for P in pan for v in P["y"]]
    fx, fy = [], []
    for cid, (x, y) in cols.items():
        fx += [x, x - cdim(cid, "x") / 2, x + cdim(cid, "x") / 2]; fy += [y, y - cdim(cid, "y") / 2, y + cdim(cid, "y") / 2]
        if cid in drops: fx += [x - drops[cid][0] / 2, x + drops[cid][0] / 2]; fy += [y - drops[cid][1] / 2, y + drops[cid][1] / 2]
    lo_x, hi_x, lo_y, hi_y = min(bx), max(bx), min(by), max(by)
    xs = [v for v in _lines(bx, [v for v in fx if lo_x - 1e-6 <= v <= hi_x + 1e-6], h)]
    ys = [v for v in _lines(by, [v for v in fy if lo_y - 1e-6 <= v <= hi_y + 1e-6], h)]
    elems = []                                                    # (i, j, a, b, D, qDextra)
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            xc, yc = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if not inside(xc, yc): continue
            tt, extra = t, 0.0
            for cid, (Dx, Dy) in drops.items():
                x0, y0 = cols[cid]
                if abs(xc - x0) <= Dx / 2 and abs(yc - y0) <= Dy / 2: tt, extra = t + dt, dt * mat["gamma"]; break
            elems.append((i, j, xs[i + 1] - xs[i], ys[j + 1] - ys[j], E * tt ** 3 / (12 * (1 - NU * NU)), extra))
    nid = {}
    for (i, j, *_r) in elems:
        for k in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
            if k not in nid: nid[k] = len(nid)
    nd = 3 * len(nid)
    fD = np.zeros(nd); fL = np.zeros(nd)
    pidx = {P["id"]: k for k, P in enumerate(pan)}
    fP = np.zeros((nd, len(pan)))                                 # unit-LL load per panel (for patterns)
    edofs = []; KE = []
    for (i, j, a, b, D, extra) in elems:
        A, Ku, fq, _ = _elem(a, b)
        ns = [nid[(i, j)], nid[(i + 1, j)], nid[(i + 1, j + 1)], nid[(i, j + 1)]]
        dofs = [3 * n + k for n in ns for k in range(3)]; edofs.append(dofs); KE.append(D * Ku)
        fD[dofs] += (wD + extra) * fq; fL[dofs] += wL * fq
        xc, yc = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
        for P in pan:
            if P["x"][0] <= xc <= P["x"][1] and P["y"][0] <= yc <= P["y"][1]: fP[dofs, pidx[P["id"]]] += wL * fq; break
    ED = np.array(edofs); KE = np.array(KE)
    rows = np.repeat(ED, 12, axis=1).ravel(); cols_ = np.tile(ED, (1, 12)).ravel(); vals = KE.reshape(len(elems), 144).ravel()
    K = sp.coo_matrix((vals, (rows, cols_)), shape=(nd, nd)).tocsr()
    # supports: w = 0 at the column centre ; rotational springs
    Xi = {round(x, 4): k for k, x in enumerate(xs)}; Yi = {round(y, 4): k for k, y in enumerate(ys)}
    sup, kth = {}, {}
    spring = sp.lil_matrix((nd, nd))
    for cid, (x, y) in cols.items():
        k = (Xi.get(round(x, 4)), Yi.get(round(y, 4)))
        if k not in nid: continue
        n = nid[k]; sup[cid] = n
        cx, cy = cdim(cid, "x"), cdim(cid, "y")
        kx = 4 * E * (cy * cx ** 3 / 12) / Hc                    # bending in x (rotation about y → dw/dx)
        ky = 4 * E * (cx * cy ** 3 / 12) / Hc
        kth[cid] = (kx, ky); spring[3 * n + 1, 3 * n + 1] = kx; spring[3 * n + 2, 3 * n + 2] = ky
    K = (K + spring.tocsr()).tocsr()
    fixed = sorted(3 * n for n in sup.values())
    free = np.setdiff1d(np.arange(nd), fixed)
    lu = spl.splu(K[free][:, free].tocsc())
    def sol(f):
        u = np.zeros(nd); u[free] = lu.solve(f[free]); return u
    uD, uL = sol(fD), sol(fL)
    uP = np.column_stack([sol(fP[:, k]) for k in range(len(pan))]) if len(pan) else np.zeros((nd, 0))
    kD, kL = mat["kD"], mat["kL"]
    # live-load arrangements (factored combinations as displacement vectors)
    combos = [kD * uD + kL * uL]
    if wL > 0.75 * wD and len(pan) > 1:
        ctr = {P["id"]: ((P["x"][0] + P["x"][1]) / 2, (P["y"][0] + P["y"][1]) / 2) for P in pan}
        xsP = sorted(set(round(c[0], 2) for c in ctr.values())); ysP = sorted(set(round(c[1], 2) for c in ctr.values()))
        ix = {P["id"]: xsP.index(round(ctr[P["id"]][0], 2)) for P in pan}; iy = {P["id"]: ysP.index(round(ctr[P["id"]][1], 2)) for P in pan}
        for rule in (lambda p: (ix[p] + iy[p]) % 2 == 0, lambda p: (ix[p] + iy[p]) % 2 == 1, lambda p: ix[p] % 2 == 0, lambda p: ix[p] % 2 == 1, lambda p: iy[p] % 2 == 0, lambda p: iy[p] % 2 == 1):
            sel = np.array([1.0 if rule(P["id"]) else 0.0 for P in pan])
            combos.append(kD * uD + kL * (uP @ sel))
    emap = {(e[0], e[1]): k for k, e in enumerate(elems)}

    def mom(u, k, x, y):
        """mx, my, mxy (kg-m/m, sagging +) in element k at global point (x, y)"""
        i, j, a, b, D, _ = elems[k]; A, _, _, Db = _elem(a, b)
        c = A @ u[edofs[k]]
        return -D * (Db @ (_Pk(x - xs[i], y - ys[j]) @ c))

    def strip(ax, line, s0, s1, side, sign):
        """∫ Wood–Armer design moment over [s0, s1] on the section `line` (x = line for ax 'x'), evaluated in the elements on `side`
        (+1: elements beyond the line, −1: before) ; sign +1 bottom (positive) / −1 top (negative, returned ≤ 0) ; envelope of the combinations"""
        best = 0.0
        L_ = xs if ax == "x" else ys; S_ = ys if ax == "x" else xs
        li = min(range(len(L_)), key=lambda q: abs(L_[q] - line))
        ei = li if side > 0 else li - 1
        if ei < 0 or ei >= len(L_) - 1: return 0.0
        for u in combos:
            tot = 0.0
            for q in range(len(S_) - 1):
                a0, a1 = max(S_[q], s0), min(S_[q + 1], s1)
                if a1 - a0 < 1e-6: continue
                k = emap.get((ei, q) if ax == "x" else (q, ei))
                if k is None: continue
                for g, w in ((-1 / math.sqrt(3), 0.5), (1 / math.sqrt(3), 0.5)):
                    sv = (a0 + a1) / 2 + g * (a1 - a0) / 2
                    m = mom(u, k, L_[li], sv) if ax == "x" else mom(u, k, sv, L_[li])
                    mm, mt = (m[0], abs(m[2])) if ax == "x" else (m[1], abs(m[2]))
                    v = max(mm + mt, 0.0) if sign > 0 else min(mm - mt, 0.0)
                    tot += v * w * (a1 - a0)
            best = max(best, tot) if sign > 0 else min(best, tot)
        return best

    def max_pos(ax, l0, l1, s0, s1):
        L_ = xs if ax == "x" else ys
        q0, q1 = l0 + 0.25 * (l1 - l0), l1 - 0.25 * (l1 - l0)                 # +M sought in the middle half of the clear span
        cand = [x for x in L_ if q0 - 1e-6 <= x <= q1 + 1e-6] or [min(L_, key=lambda v: abs(v - (l0 + l1) / 2))]
        return max(strip(ax, x, s0, s1, +1, +1) for x in cand)

    uS = uD + uL
    reac = {}
    for cid, n in sup.items():
        row = K.getrow(3 * n)
        R = lambda u, f: -float(row.dot(u)[0] - f)                # upward support reaction = −(K·u − load at the support dof)
        f0 = kD * fD[3 * n] + kL * fL[3 * n]
        kx, ky = kth[cid]
        reac[cid] = dict(RD=R(uD, fD[3 * n]), RL=R(uL, fL[3 * n]), Ru=max(R(u, f0) for u in combos),
                         Mx=max(abs(kx * u[3 * n + 1]) for u in combos), My=max(abs(ky * u[3 * n + 2]) for u in combos))
    wmax = float(np.max(uS[0::3])); wD_ = float(np.max(uD[0::3]))
    nodes = sorted(nid.items(), key=lambda kv: kv[1])
    mesh = dict(xs=[round(v, 4) for v in xs], ys=[round(v, 4) for v in ys],
                el=[[e[0], e[1]] for e in elems],
                w=[round(float(uS[3 * n]) * 1000, 3) for (_k, n) in nodes], wn=[[k[0], k[1]] for (k, _n) in nodes],
                m=[[round(float(v), 1) for v in mom(combos[0], k, (xs[e[0]] + xs[e[0] + 1]) / 2, (ys[e[1]] + ys[e[1] + 1]) / 2)] for k, e in enumerate(elems)])
    return dict(strip=strip, max_pos=max_pos, reac=reac, wmax=wmax, wD=wD_, mesh=mesh, n_el=len(elems), n_node=len(nid), h=h, E=E,
                patterns=len(combos) - 1)
