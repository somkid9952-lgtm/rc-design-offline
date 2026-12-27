# -*- coding: utf-8 -*-
"""Swimming pool on a building floor (or sunk into it) — liquid-retaining RC to ACI 350 (strength design with the
environmental durability factor Sd = 1.3, fluid load factor 1.7, service steel stress limit for crack control, shrinkage
and temperature steel by the length between movement joints, 5 cm cover on the water faces) ; seismic to ACI 350.3
(Housner: impulsive + convective water, sloshing height against the freeboard).

Analysis: every wall panel and the base slab as Kirchhoff plates (ACM rectangle, flatfem._elem):
  wall  : width = the inside length between the corner walls, height = water depth + freeboard ; base and both sides fixed
          (monolithic corners), top free ; hydrostatic pressure γw·(Hw − y) ; side-edge reactions = axial tension in the
          adjacent walls, base reactions = the wall base shear ;
  base  : the inside plan, all edges fixed (edge / negative moments) and all edges simply supported (span / positive moments)
          under water + base self-weight + finishes ; edge moment ≥ the wall base moment (the corner bars continue).
Units kg, m (moments kg·m/m, forces kg/m) ; section design per 1.00 m strip in cm.

The building model takes the pool as: slabs of the pool footprint replaced by pool-base cells (qD = base + finishes + water,
designed here, not as S1), and the wall weight as line loads on the beams under the walls (engine.py) ; the water mass is in
the seismic weight of that level through the slab loads."""
import math
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl
from flatfem import _elem, _Pk

NU = 0.2
GW = 1000.0          # water (kg/m³)
SD = 1.3             # ACI 350 environmental durability factor
LF = 1.7             # fluid load factor (ACI 350-01 / the skill's 1.4D + 1.7L)
FIN = 100.0          # tiles + waterproofing + screed on the base (kg/m²)
BARS = (12, 16, 20)
SPC = (0.25, 0.20, 0.175, 0.15, 0.125, 0.10)
BAR_A = {12: 1.131, 16: 2.011, 20: 3.142, 25: 4.909}


def plate(a, b, qf, bc, D, h=0.15):
    """Kirchhoff plate a (x) × b (y), pressure qf(x, y) (kg/m², + along w), edges bc = dict(b=, t=, l=, r=) each 'fix' | 'ss' | 'free'
    (b: y = 0, t: y = b, l: x = 0, r: x = a) ; returns dict(mx, my (n×m grids at element corners+centres, sagging +), Rb, Rl, Rr (reactions per m
    along the bottom / left / right edges), w (max deflection, m, for D))"""
    nx = max(6, int(math.ceil(a / h - 1e-9))); ny = max(6, int(math.ceil(b / h - 1e-9)))
    ex, ey = a / nx, b / ny
    A, Ku, fq, Db = _elem(ex, ey)
    nn = (nx + 1) * (ny + 1); N = 3 * nn
    nid = lambda i, j: j * (nx + 1) + i
    rows, cols, vals = [], [], []; F = np.zeros(N)
    K_e = D * Ku
    # consistent load for a linear pressure: centre value × fq (fine mesh)
    for j in range(ny):
        for i in range(nx):
            ns = [nid(i, j), nid(i + 1, j), nid(i + 1, j + 1), nid(i, j + 1)]
            dofs = [3 * n_ + k for n_ in ns for k in range(3)]
            q = qf((i + 0.5) * ex, (j + 0.5) * ey)
            F[dofs] += q * fq
            for p_ in range(12):
                for r_ in range(12):
                    rows.append(dofs[p_]); cols.append(dofs[r_]); vals.append(K_e[p_, r_])
    K = sp.csr_matrix((vals, (rows, cols)), shape=(N, N))
    fixed = set()
    def edge(nodes, kind, along):
        for n_ in nodes:
            if kind == "fix": fixed.update((3 * n_, 3 * n_ + 1, 3 * n_ + 2))
            elif kind == "ss": fixed.update((3 * n_, 3 * n_ + (1 if along == "x" else 2)))
    edge([nid(i, 0) for i in range(nx + 1)], bc.get("b", "free"), "x")
    edge([nid(i, ny) for i in range(nx + 1)], bc.get("t", "free"), "x")
    edge([nid(0, j) for j in range(ny + 1)], bc.get("l", "free"), "y")
    edge([nid(nx, j) for j in range(ny + 1)], bc.get("r", "free"), "y")
    free = np.array(sorted(set(range(N)) - fixed)); u = np.zeros(N)
    u[free] = spl.spsolve(K[free][:, free].tocsc(), F[free])
    R = K @ u - F                                     # reactions (w dofs: force, kg)
    pts = [(0, 0), (ex, 0), (ex, ey), (0, ey), (ex / 2, ey / 2)]
    MX = np.full((ny + 1, nx + 1), np.nan); MY = np.full((ny + 1, nx + 1), np.nan)
    mxc = np.zeros((ny, nx)); myc = np.zeros((ny, nx))
    for j in range(ny):
        for i in range(nx):
            ns = [nid(i, j), nid(i + 1, j), nid(i + 1, j + 1), nid(i, j + 1)]
            ue = u[[3 * n_ + k for n_ in ns for k in range(3)]]; cc = A @ ue
            for k_, (px, py) in enumerate(pts):
                m = -D * (Db @ (_Pk(px, py) @ cc))
                if k_ == 4: mxc[j, i], myc[j, i] = m[0], m[1]; continue
                ii, jj = i + (1 if k_ in (1, 2) else 0), j + (1 if k_ in (2, 3) else 0)
                for G, v in ((MX, m[0]), (MY, m[1])):        # nodal value: average of the elements around
                    G[jj, ii] = v if np.isnan(G[jj, ii]) else (G[jj, ii] + v) / 2
    Rb = np.array([R[3 * nid(i, 0)] for i in range(nx + 1)]); Rt = np.array([R[3 * nid(i, ny)] for i in range(nx + 1)])
    Rl = np.array([R[3 * nid(0, j)] for j in range(ny + 1)]); Rr = np.array([R[3 * nid(nx, j)] for j in range(ny + 1)])
    def per_m(Rv, e):                                  # nodal forces → per metre (end nodes have half the tributary length)
        out = Rv / e; out[0] *= 2; out[-1] *= 2; return out
    return dict(mx=MX, my=MY, mxc=mxc, myc=myc, Rb=per_m(Rb, ex), Rt=per_m(Rt, ex), Rl=per_m(Rl, ey), Rr=per_m(Rr, ey), w=float(np.max(np.abs(u[0::3]))), nx=nx, ny=ny, ex=ex, ey=ey)


def wall_panel(L, H, Hw, t, Ec, top="free"):
    """one wall: width L, height H (base fixed, sides fixed, top free — or top="ss": held by a beam / slab at the rim), water depth Hw ;
    moments per m (sign: + = tension on the outer (dry) face) ; Rt = top reaction per m (horizontal, into the rim beam)"""
    D = Ec * 1e4 * t ** 3 / (12 * (1 - NU * NU))        # Ec ksc → kg/m²
    r = plate(L, H, lambda x, y: GW * max(0.0, Hw - y), dict(b="fix", l="fix", r="fix", t=top), D, h=min(0.15, H / 8, L / 8))
    my, mx = r["my"], r["mx"]
    # plate w + = towards the outside (water pushes out) → sagging + = tension on the outer face
    Mv_in = max(0.0, -float(np.nanmin(my[0, :])))                       # vertical bars, water face, at the base
    Mv_out = max(0.0, float(np.nanmax(my)))                              # vertical bars, outer face (span)
    Mh_in = max(0.0, -float(np.nanmin(np.r_[mx[:, 0], mx[:, -1]])))      # horizontal bars, water face, at the corners
    Mh_out = max(0.0, float(np.nanmax(mx)))                              # horizontal bars, outer face (span)
    V = float(np.max(np.abs(r["Rb"])))                                    # base shear per m
    Ns = float(np.max(np.abs(np.r_[r["Rl"], r["Rr"]])))                   # side reaction per m of height → tension in the adjacent wall
    Rt = float(np.max(np.abs(r["Rt"]))) if top != "free" else 0.0
    return dict(L=L, H=H, top=top, Mv_in=Mv_in, Mv_out=Mv_out, Mh_in=Mh_in, Mh_out=Mh_out, V=V, Nside=Ns, Rt=Rt, w=r["w"] * 1000,
                cant=GW * Hw ** 3 / 6.0)


def base_slab(Lx, Ly, q, t, Ec):
    """base slab Lx × Ly under q (kg/m²): fixed edges → edge moments ; simply supported → span moments ; service deflection (ss, 0.5 Ig)"""
    D = Ec * 1e4 * t ** 3 / (12 * (1 - NU * NU)); h = min(0.20, min(Lx, Ly) / 10)
    rf = plate(Lx, Ly, lambda x, y: q, dict(b="fix", t="fix", l="fix", r="fix"), D, h)
    rs = plate(Lx, Ly, lambda x, y: q, dict(b="ss", t="ss", l="ss", r="ss"), D * 0.5, h)
    Mxn = max(0.0, -float(np.nanmin(np.r_[rf["mx"][:, 0], rf["mx"][:, -1]]))); Myn = max(0.0, -float(np.nanmin(np.r_[rf["my"][0, :], rf["my"][-1, :]])))
    Mxp = max(0.0, float(np.nanmax(rs["mxc"]))); Myp = max(0.0, float(np.nanmax(rs["myc"])))
    return dict(Mxn=Mxn, Myn=Myn, Mxp=Mxp, Myp=Myp, w=rs["w"] * 1000, wfix=rf["w"] * 1000)


def rho_sh(Lj):
    """ACI 350 fig. 7.12.2.1 (Grade 60): shrinkage + temperature ratio (both faces together) by the length between movement joints"""
    Lft = Lj / 0.3048
    return 0.003 if Lft <= 20 else (0.005 if Lft >= 40 else 0.003 + 0.002 * (Lft - 20) / 20.0)


def fs_max(t_cm, s_m, db, cover_cm):
    """ACI 350-06 10.6.4 normal environmental exposure, one-way : fs,max = 320 / (β √(s² + 4(c + db/2)²)) ksi, 20 ≤ fs,max ≤ 36 ksi → ksc"""
    beta = 1.2 if t_cm >= 16 * 2.54 else 1.35
    s_in = s_m / 0.0254; c_in = cover_cm / 2.54; db_in = db / 25.4
    f = 320.0 / (beta * math.sqrt(s_in ** 2 + 4 * (c_in + db_in / 2) ** 2))
    return min(36.0, max(20.0, f)) * 70.307


def fs_serv(M, As, d, n):
    """service steel stress (cracked section, per 1.00 m) : kd from ρn, j = 1 − k/3 ; M kg·m/m, As cm²/m, d cm → ksc"""
    if M <= 0: return 0.0
    rho = As / (100.0 * d); k = math.sqrt(2 * rho * n + (rho * n) ** 2) - rho * n
    return M * 100.0 / (As * (1 - k / 3) * d)


def As_req(Mu, d, fc, fy, phi=0.9):
    """per 1.00 m strip: Mu kg·m → cm²"""
    if Mu <= 0: return 0.0
    Rn = Mu * 100.0 / (phi * 100 * d * d); m = fy / (0.85 * fc)
    x = 1 - 2 * m * Rn / fy
    return 1e9 if x < 0 else (1 - math.sqrt(x)) / m * 100 * d


def pick(Mu, Ms, Nu, t, fc, fy, cover, n, Asmin_face, fix=None):
    """bars of one face: the lightest DB/spacing with φMn (with ½ of the factored tension Nu on this face) ≥ Mu, fs (service) ≤ fs,max, As ≥ Asmin
    fix = (db, s) to check only ; returns dict(db, s, As, Areq, fs, fsmax, ok)"""
    cands = [fix] if fix else sorted(((db, s_) for db in BARS for s_ in SPC), key=lambda p: BAR_A[p[0]] / p[1])
    best = None
    for db, s_ in cands:
        d = t - cover - db / 20.0; As = BAR_A[db] / s_
        Areq = max(As_req(Mu, d, fc, fy) + Nu / (2 * 0.9 * fy), Asmin_face)
        fs = fs_serv(Ms, As, d, n); fm = fs_max(t, s_, db, cover)
        r = dict(db=db, s=s_, As=As, Areq=Areq, fs=fs, fsmax=fm, d=d, ok=As >= Areq - 1e-6 and fs <= fm + 1e-6)
        if r["ok"]: return r
        best = best or r
        if fix: return r
    return best


def housner(L, Hw):
    """ACI 350.3 rectangular tank, length L along the motion, water depth Hw : weight ratios, heights, convective period"""
    r = L / Hw
    Wi = math.tanh(0.866 * r) / (0.866 * r); Wc = 0.264 * r * math.tanh(3.16 / r)
    hi = 0.375 if r >= 1.333 else 0.5 - 0.09375 * r
    x = 3.16 / r; hc = 1 - (math.cosh(x) - 1) / (x * math.sinh(x))
    lam = math.sqrt(3.16 * 9.81 * math.tanh(x)); Tc = 2 * math.pi / (lam / math.sqrt(L))
    return dict(Wi=Wi, Wc=Wc, hi=hi * Hw, hc=hc * Hw, Tc=Tc)


def design(p, fc, fy, Ec, seis=None, z_rel=0.0, cover=5.0, auto=True):
    """p = dict(id, Lx, Ly (centreline plan), Hw, fb, tw, tb, sunk, joint (m, length between movement joints, default the longer side), bars {key: [db, s]})
    seis = dict(SDS, SD1, Ie) or None ; z_rel = level height / building height (floor acceleration amplification 1 + 2z/h)
    returns the full result (walls x / y, base, seismic, checks, ok, weights)"""
    tw, tb = float(p["tw"]), float(p["tb"]); Hw = float(p["Hw"]); H = Hw + float(p.get("fb", 0.3))
    Lx, Ly = float(p["Lx"]), float(p["Ly"]); Lix, Liy = Lx - tw, Ly - tw          # inside lengths (centreline plan less one wall)
    n = max(6.0, round(2.04e6 / Ec, 1))
    Lj = float(p.get("joint") or max(Lx, Ly)); rs = rho_sh(Lj)
    chk = []; out = dict(id=p["id"], fy=fy, Lx=Lx, Ly=Ly, Hw=Hw, H=H, tw=tw, tb=tb, sunk=bool(p.get("sunk")), rho_sh=rs, Lj=Lj, n=n, cover=cover, Sd=SD, LF=LF)
    twmin = 0.30 if H >= 3.0 else 0.20
    rim = {q: bool(v) for q, v in (p.get("rim") or {}).items()}          # sides S (y1), N (y2), W (x1), E (x2) whose top edge is held by a rim beam
    tries = 0
    while True:
        tw_cm, tb_cm = tw * 100, tb * 100
        W = {}
        for key, Lw, Lo in (("x", Lix, Liy), ("y", Liy, Lix)):          # wall along x (length Lix) gets the side tension of the y walls
            sd_ = ("S", "N") if key == "x" else ("W", "E")                   # rim held on both walls of the pair → top hinged ; else free (one panel designs both walls)
            W[key] = wall_panel(Lw, H, Hw, tw, Ec, top="ss" if all(rim.get(q) for q in sd_) else "free")
            W[key]["Rt_side"] = {q: (W[key]["Rt"] if W[key]["top"] == "ss" else wall_panel(Lw, H, Hw, tw, Ec, top="ss")["Rt"]) for q in sd_ if rim.get(q)}
        for key, other in (("x", "y"), ("y", "x")): W[key]["N"] = W[other]["Nside"]
        q = GW * Hw + 2400 * tb + FIN
        B = base_slab(Lix, Liy, q, tb, Ec)
        # seismic (ACI 350.3) — impulsive Ci = 0.4·SDS·(1 + 2z/h)·Ie (rigid component on the floor), convective Cc from the spectrum
        S = None
        if seis and seis.get("SDS"):
            S = {}
            amp = 1 + 2 * max(0.0, min(1.0, z_rel)); Ci = min(1.6, max(0.3, 0.4 * amp)) * seis["SDS"] * seis.get("Ie", 1.0)
            for key, Lm, Bw in (("x", Lix, Liy), ("y", Liy, Lix)):        # motion along key: the walls ⟂ to it (length Bw) take the pressure
                h_ = housner(Lm, Hw); WL = GW * Lm * Bw * Hw
                Tc = h_["Tc"]; Cc = (1.5 * seis["SD1"] / Tc if Tc <= 4.0 else 6 * seis["SD1"] / Tc ** 2) * seis.get("Ie", 1.0); Cc = min(Cc, 1.5 * seis["SDS"] * seis.get("Ie", 1.0))
                Pi = Ci * h_["Wi"] * WL / 2 / Bw; Pc = Cc * h_["Wc"] * WL / 2 / Bw; Pw = Ci * 2400 * tw * H     # per m of the wall, one wall
                Md = math.hypot(Pi * h_["hi"] + Pw * H / 2, Pc * h_["hc"]); Vd = math.hypot(Pi + Pw, Pc)
                dmax = Lm / 2 * Cc
                S[key] = dict(h_, L=Lm, B=Bw, WL=WL, Ci=Ci, Cc=Cc, Pi=Pi, Pc=Pc, Pw=Pw, Md=Md, Vd=Vd, dmax=dmax)
        out.update(W=W, B=B, q=q, S=S)
        # ---- wall design (per wall direction: water face / outer face ; vertical / horizontal) ----
        Amin_w = rs * 100 * tw_cm / 2                                  # per face
        WD = {}; ok_all = True
        for key in ("x", "y"):
            w_ = W[key]; walls_perp = "y" if key == "x" else "x"
            Md = (S[walls_perp]["Md"] if S else 0.0); Vd = (S[walls_perp]["Vd"] if S else 0.0)   # the wall along x is loaded by motion along y
            Mv = max(SD * LF * w_["Mv_in"], SD * (1.2 * w_["Mv_in"] + Md))
            bars = p.get("bars") or {}
            R = dict(
                v_in=pick(Mv, w_["Mv_in"], 0.0, tw_cm, fc, fy, cover, n, Amin_w, tuple(bars["w%s_vin" % key]) if bars.get("w%s_vin" % key) else None),
                v_out=pick(SD * LF * w_["Mv_out"], w_["Mv_out"], 0.0, tw_cm, fc, fy, cover, n, Amin_w, tuple(bars["w%s_vout" % key]) if bars.get("w%s_vout" % key) else None),
                h_in=pick(SD * LF * w_["Mh_in"], w_["Mh_in"], SD * LF * w_["N"], tw_cm, fc, fy, cover, n, Amin_w, tuple(bars["w%s_hin" % key]) if bars.get("w%s_hin" % key) else None),
                h_out=pick(SD * LF * w_["Mh_out"], w_["Mh_out"], SD * LF * w_["N"], tw_cm, fc, fy, cover, n, Amin_w, tuple(bars["w%s_hout" % key]) if bars.get("w%s_hout" % key) else None))
            d = R["v_in"]["d"]; Vu = max(SD * LF * w_["V"], SD * (1.2 * w_["V"] + Vd)); phiVc = 0.85 * 0.53 * math.sqrt(fc) * 100 * d
            R.update(Mv_u=Mv, Vu=Vu, phiVc=phiVc, Md=Md)
            WD[key] = R
            for nm, r in (("เหล็กยืนผิวน้ำ (โคนผนัง)", R["v_in"]), ("เหล็กยืนผิวนอก", R["v_out"]), ("เหล็กนอนผิวน้ำ (มุมผนัง)", R["h_in"]), ("เหล็กนอนผิวนอก", R["h_out"])):
                chk.append(("ผนังแนว %s: %s DB%d@%.3f As %.2f ≥ %.2f ซม.²/ม." % (key.upper(), nm, r["db"], r["s"], r["As"], r["Areq"]), r["As"] >= r["Areq"] - 1e-6))
                chk.append(("ผนังแนว %s: %s fs ใช้งาน %.0f ≤ fs,max %.0f กก./ซม.² (ACI 350 ควบคุมรอยร้าว)" % (key.upper(), nm, r["fs"], r["fsmax"]), r["fs"] <= r["fsmax"] + 1e-6))
            chk.append(("ผนังแนว %s: แรงเฉือนโคน Vu %.0f ≤ φVc %.0f กก./ม." % (key.upper(), Vu, phiVc), Vu <= phiVc))
        out["WD"] = WD
        # ---- base design ----
        Amin_b = rs * 100 * tb_cm / 2
        Mxn = max(B["Mxn"], W["y"]["Mv_in"]); Myn = max(B["Myn"], W["x"]["Mv_in"])       # edge at the y walls (x edges) takes ≥ their base moment
        fD = 1.4 * (2400 * tb + FIN) / q; fW = LF * GW * Hw / q; fac = SD * (fD + fW)       # factored / service of the base load
        bars = p.get("bars") or {}
        BD = dict(xn=pick(fac * Mxn, Mxn, 0.0, tb_cm, fc, fy, cover, n, Amin_b, tuple(bars["b_xn"]) if bars.get("b_xn") else None),
                  yn=pick(fac * Myn, Myn, 0.0, tb_cm, fc, fy, cover, n, Amin_b, tuple(bars["b_yn"]) if bars.get("b_yn") else None),
                  xp=pick(fac * B["Mxp"], B["Mxp"], 0.0, tb_cm, fc, fy, cover, n, Amin_b, tuple(bars["b_xp"]) if bars.get("b_xp") else None),
                  yp=pick(fac * B["Myp"], B["Myp"], 0.0, tb_cm, fc, fy, cover, n, Amin_b, tuple(bars["b_yp"]) if bars.get("b_yp") else None))
        d = BD["xn"]["d"]; Vu = fac * q * min(Lix, Liy) / 2; phiVc = 0.85 * 0.53 * math.sqrt(fc) * 100 * d
        BD.update(fac=fac, Vu=Vu, phiVc=phiVc, Mxn=Mxn, Myn=Myn)
        out["BD"] = BD
        for nm, r in (("พื้นสระ เหล็กบนขอบ (แนว X)", BD["xn"]), ("พื้นสระ เหล็กบนขอบ (แนว Y)", BD["yn"]), ("พื้นสระ เหล็กล่างกลางช่วง (แนว X)", BD["xp"]), ("พื้นสระ เหล็กล่างกลางช่วง (แนว Y)", BD["yp"])):
            chk.append(("%s DB%d@%.3f As %.2f ≥ %.2f ซม.²/ม." % (nm, r["db"], r["s"], r["As"], r["Areq"]), r["As"] >= r["Areq"] - 1e-6))
            chk.append(("%s fs ใช้งาน %.0f ≤ fs,max %.0f กก./ซม.²" % (nm, r["fs"], r["fsmax"]), r["fs"] <= r["fsmax"] + 1e-6))
        chk.append(("พื้นสระ: แรงเฉือน Vu %.0f ≤ φVc %.0f กก./ม." % (Vu, phiVc), Vu <= phiVc))
        wlim = min(Lix, Liy) * 1000 / 480
        chk.append(("พื้นสระ: การแอ่นตัวใช้งาน (ขอบหมุนได้, 0.5Ig) %.1f ≤ L/480 = %.1f มม." % (B["w"], wlim), B["w"] <= wlim))
        chk.append(("ผนังหนา %.0f ≥ %.0f ซม. (ACI 350: ผนังสูง ≥ 3.0 ม. ≥ 30 ซม.)" % (tw_cm, twmin * 100), tw >= twmin - 1e-9))
        chk.append(("พื้นสระหนา %.0f ≥ 20 ซม." % tb_cm, tb >= 0.20 - 1e-9))
        if S:
            fbv = float(p.get("fb", 0.3)); dm = max(S["x"]["dmax"], S["y"]["dmax"])
            out["slosh_note"] = "คลื่นกระฉอก dmax %.2f ม. %s ระยะเผื่อขอบ %.2f ม.%s" % (dm, "≤" if dm <= fbv else ">", fbv, "" if dm <= fbv else " — น้ำล้นเข้ารางระบายได้ (ไม่กระทบโครงสร้าง) ; ถ้าไม่มีรางล้นให้เพิ่มระยะเผื่อ")
        ok = all(o for _t, o in chk)
        if ok or not auto or tries >= 6: break
        # auto: thicken the member that fails (bars alone could not do it)
        wfail = any(not o for t_, o in chk if t_.startswith("ผนัง"))
        bfail = any(not o for t_, o in chk if t_.startswith("พื้นสระ"))
        if wfail and not p.get("tw_fix"): tw = round(tw + 0.05, 2)
        if bfail and not p.get("tb_fix"): tb = round(tb + 0.05, 2)
        if not ((wfail and not p.get("tw_fix")) or (bfail and not p.get("tb_fix"))): break
        chk = []; tries += 1
    out.update(tw=tw, tb=tb, checks=chk, ok=ok)
    # quantities (centreline plan): concrete, formwork, bars (kg), waterproofing
    Vw = 2 * (Lx + Ly) * tw * H; Vb = (Lx + tw) * (Ly + tw) * tb
    def kgm(r, span, across):                           # bar mass: across / s bars of length span (+ laps 40db each 6 m)
        nb = across / r["s"] + 1; Lb = span + 40 * r["db"] / 1000 * max(0, math.ceil(span / 6.0) - 1)
        return nb * Lb * (r["db"] ** 2 / 162.0)
    kg = {}
    def add(r, span, across):
        kg[r["db"]] = kg.get(r["db"], 0.0) + kgm(r, span, across)
    for key, Lw in (("x", Lx), ("y", Ly)):
        R = out["WD"][key]
        for _ in range(2):
            add(R["v_in"], H + 0.6, Lw); add(R["v_out"], H + 0.6, Lw); add(R["h_in"], Lw + 0.8, H); add(R["h_out"], Lw + 0.8, H)
    BD = out["BD"]
    add(BD["xn"], Lx + 0.8, Ly); add(BD["xp"], Lx + 0.8, Ly); add(BD["yn"], Ly + 0.8, Lx); add(BD["yp"], Ly + 0.8, Lx)
    out["qty"] = dict(conc=Vw + Vb, conc_w=Vw, conc_b=Vb, form=2 * 2 * (Lx + Ly) * H + Lx * Ly, rebar=sum(kg.values()), rebar_db=kg,
                      wp=Lix * Liy + 2 * (Lix + Liy) * H, waterstop=2 * (Lix + Liy), water=Lix * Liy * Hw)
    out["wall_w"] = 2400 * tw * H                          # wall weight per m (kg/m) → beams under the walls
    out["qD"] = 2400 * tb + FIN + GW * Hw                   # base load (kg/m²) → pool cells
    return out
