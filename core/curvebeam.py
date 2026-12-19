# -*- coding: utf-8 -*-
"""Curved (arc-in-plan) RC beams: geometry from 2 end points + rise x, grillage analysis (w, θx, θy per node),
and the segment slab between the chord and the arc.  Pure functions — engine.py adds loads / design;
viewer_tpl.html has the same algorithm in JS (curveGeomJ / curveSolveJ) and must give the same numbers.

Drawing (3D page): point 1 and point 2 on columns or beams, then x = distance from the chord (the line joining the two
supports) to the middle of the arc (the rise / sagitta, NOT the radius), side = +1 bulge to the left of 1→2, −1 to the right.
"""
import math

NSEG = 36                      # straight segments along the arc


def geom(p1, p2, x, side=1, n=NSEG):
    """arc through p1, p2 with rise x (m) ; returns dict(R, c (centre), chord, L (arc length), th (central angle), pts, mid, area (segment))"""
    (x1, y1), (x2, y2) = p1, p2
    dx, dy = x2 - x1, y2 - y1; c = math.hypot(dx, dy)
    if c < 0.3 or x <= 0.02: raise ValueError("ระยะระหว่างจุดรองรับต้อง ≥ 0.30 ม. และ x > 0")
    if x > c / 2 + 1e-9: raise ValueError("x ต้องไม่เกินครึ่งหนึ่งของระยะระหว่างจุดรองรับ (%.2f ม. = ครึ่งวงกลม)" % (c / 2))
    ux, uy = dx / c, dy / c; nx, ny = -uy * side, ux * side               # unit normal towards the bulge
    R = (c * c / 4 + x * x) / (2 * x)
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    cx, cy = mx + nx * (x - R), my + ny * (x - R)                          # centre (on the other side of the chord when x < R)
    a1 = math.atan2(y1 - cy, x1 - cx); a2 = math.atan2(y2 - cy, x2 - cx)
    am = math.atan2(my + ny * x - cy, mx + nx * x - cx)                      # direction of the arc middle
    th = 2 * math.asin(min(1.0, c / (2 * R)))
    if x > R + 1e-9: th = 2 * math.pi - th                                  # never (x ≤ c/2 ⇒ x ≤ R)
    # sweep from a1 through am to a2
    def nrm(a): return (a + math.pi) % (2 * math.pi) - math.pi
    s = 1 if nrm(am - a1) > 0 else -1
    pts = [(cx + R * math.cos(a1 + s * th * i / n), cy + R * math.sin(a1 + s * th * i / n)) for i in range(n + 1)]
    pts[0] = (x1, y1); pts[-1] = (x2, y2)
    area = R * R * (th - math.sin(th)) / 2
    return dict(R=R, c=(cx, cy), chord=c, L=R * th, th=th, a1=a1, sweep=s, pts=pts, mid=(mx + nx * x, my + ny * x), area=area, n=(nx, ny), u=(ux, uy))


def _solve_lin(A, b):
    n = len(b); M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for k in range(n):
        p = max(range(k, n), key=lambda i: abs(M[i][k]))
        if abs(M[p][k]) < 1e-30: raise ValueError("โครงสร้างไม่เสถียร (จุดรองรับไม่พอ)")
        M[k], M[p] = M[p], M[k]
        for i in range(k + 1, n):
            f = M[i][k] / M[k][k]
            if f:
                for j in range(k, n + 1): M[i][j] -= f * M[k][j]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (M[i][n] - sum(M[i][j] * x[j] for j in range(i + 1, n))) / M[i][i]
    return x


def solve(pts, EI, GJ, ends):
    """grillage under a unit downward load (1 kg/m along the beam) ; ends = ('fix'|'beam', 'fix'|'beam')
    fix = column (w, θx, θy = 0) ; beam = resting on a beam (w = 0, twist about the arc tangent restrained, bending free).
    returns per-element results (sagging +M) and end reactions / moments — scale by the actual uniform load."""
    nn = len(pts); nd = 3 * nn; K = [[0.0] * nd for _ in range(nd)]; F = [0.0] * nd
    els = []
    for i in range(nn - 1):
        (xa, ya), (xb, yb) = pts[i], pts[i + 1]; L = math.hypot(xb - xa, yb - ya); c, s = (xb - xa) / L, (yb - ya) / L
        e = EI / L ** 3; g = GJ / L
        kb = [[12 * e, 6 * L * e, -12 * e, 6 * L * e], [6 * L * e, 4 * L * L * e, -6 * L * e, 2 * L * L * e],
              [-12 * e, -6 * L * e, 12 * e, -6 * L * e], [6 * L * e, 2 * L * L * e, -6 * L * e, 4 * L * L * e]]
        sg = [1, -1, 1, -1]                                   # φ = dw/ds = −θn
        kl = [[0.0] * 6 for _ in range(6)]; mb = [0, 2, 3, 5]
        for a in range(4):
            for b in range(4): kl[mb[a]][mb[b]] = kb[a][b] * sg[a] * sg[b]
        kl[1][1] += g; kl[4][4] += g; kl[1][4] -= g; kl[4][1] -= g
        T = [[0.0] * 6 for _ in range(6)]
        for o in (0, 3): T[o][o] = 1.0; T[o + 1][o + 1] = c; T[o + 1][o + 2] = s; T[o + 2][o + 1] = -s; T[o + 2][o + 2] = c
        fl = [-L / 2, 0.0, L * L / 12, -L / 2, 0.0, -L * L / 12]      # unit load down ; θn-moments = −(φ-moments)
        kg = [[sum(T[a][i_] * kl[a][b] * T[b][j_] for a in range(6) for b in range(6)) for j_ in range(6)] for i_ in range(6)]
        fg = [sum(T[a][i_] * fl[a] for a in range(6)) for i_ in range(6)]
        dofs = [3 * i, 3 * i + 1, 3 * i + 2, 3 * i + 3, 3 * i + 4, 3 * i + 5]
        for a in range(6):
            F[dofs[a]] += fg[a]
            for b in range(6): K[dofs[a]][dofs[b]] += kg[a][b]
        els.append(dict(L=L, T=T, kl=kl, fl=fl, dofs=dofs, c=c, s=s))
    big = 1e6 * max(K[i][i] for i in range(nd))
    for k_, node, el in ((0, 0, els[0]), (1, nn - 1, els[-1])):
        d = 3 * node; K[d][d] += big
        if ends[k_] == "fix": K[d + 1][d + 1] += big; K[d + 2][d + 2] += big
        else:
            c, s = el["c"], el["s"]
            K[d + 1][d + 1] += big * c * c; K[d + 1][d + 2] += big * c * s; K[d + 2][d + 1] += big * c * s; K[d + 2][d + 2] += big * s * s
    u = _solve_lin(K, F)
    out = []; sacc = 0.0; ends_m = []
    for el in els:
        dg = [u[j] for j in el["dofs"]]; dl = [sum(el["T"][a][b] * dg[b] for b in range(6)) for a in range(6)]
        f = [sum(el["kl"][a][b] * dl[b] for b in range(6)) - el["fl"][a] for a in range(6)]
        L = el["L"]; m1, m2 = -f[2], -f[5]                       # φ-convention nodal moments
        M0, M1 = -m1, m2; Mm = (M0 + M1) / 2 + L * L / 8
        out.append(dict(s0=sacc, s1=sacc + L, M0=M0, Mm=Mm, M1=M1, V0=f[0], V1=-f[3], T=-f[1], w0=dg[0], w1=dg[3]))
        ends_m.append(((f[1] * el["c"] - f[2] * el["s"], f[1] * el["s"] + f[2] * el["c"]), (f[4] * el["c"] - f[5] * el["s"], f[4] * el["s"] + f[5] * el["c"])))
        sacc += L
    # torsion at the nodes: straight segments carry a constant torque, the arc varies smoothly → average at inner nodes, extrapolate at the ends
    Ts = [o["T"] for o in out]; ne = len(Ts)
    Tn = [1.5 * Ts[0] - 0.5 * Ts[1]] + [(Ts[i - 1] + Ts[i]) / 2 for i in range(1, ne)] + [1.5 * Ts[-1] - 0.5 * Ts[-2]] if ne > 1 else [Ts[0], Ts[0]]
    for i, o in enumerate(out): o["Ta"], o["Tb"] = Tn[i], Tn[i + 1]
    e0, e1 = out[0], out[-1]
    return dict(el=out, R1=e0["V0"], R2=-e1["V1"], M1=e0["M0"], M2=e1["M1"], T1=e0["T"], T2=e1["T"],
                wmax=max(abs(min(o["w0"], o["w1"])) for o in out), Mpos=max(max(o["Mm"], o["M0"], o["M1"]) for o in out),
                Mneg=min(min(o["M0"], o["M1"], o["Mm"]) for o in out), Vmax=max(max(abs(o["V0"]), abs(o["V1"])) for o in out),
                Tmax=max(abs(t) for t in Tn), Larc=sacc, Mv1=ends_m[0][0], Mv2=ends_m[-1][1])


def props(b_cm, h_cm, Ec):
    """EI, GJ (kg·m²) with 0.5 of the gross stiffness for both (cracked RC, same ratio as uncracked — keeps torsion conservative)"""
    b, h = b_cm / 100.0, h_cm / 100.0; I = b * h ** 3 / 12
    a_, c_ = min(b, h), max(b, h); beta = 1 / 3.0 - 0.21 * (a_ / c_) * (1 - (a_ / c_) ** 4 / 12)
    J = beta * a_ ** 3 * c_; E = Ec * 1e4; G = E / 2.4
    return 0.5 * E * I, 0.5 * G * J
