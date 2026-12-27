import numpy as np
# -*- coding: utf-8 -*-
"""Quantity take-off rules (mirrored by Excel formulas)."""
import math, pickle
from engine import *

COVER = MAT["cover"] / 100.0; CF = MAT["cover_ftg"] / 100.0
HOOK = 0.075          # stirrup 135deg hook length each end (m)
def cel(x): return math.ceil(round(x, 6))
def anch(db): return 25 * db / 1000.0   # anchorage / lap allowance each end (m)

QTO = dict(footing=[], pedestal=[], column=[], beam=[], slab=[], steel=[])
# ---------------- footings
for f in FOOT:
    col = [c for c in COLUMNS if c["id"] == f["id"]][0]
    b = col["psec"]["b"] / 100; hb_ = col["psec"]["h"] / 100
    B, L, t = f["B"], f.get("L", f["B"]), f["t"]; dbf = f.get("db", 12)
    exc = (B + 0.50) * (L + 0.50) * (DTOP + t)
    A_, Pm_, Be_, Le_ = f.get("A", B * L), f.get("per", 2 * (B + L)), f.get("Be", B), f.get("Le", L)     # chamfered caps (3 / 7 piles): true area, perimeter, average bar lengths
    sand = A_ * 0.05; lean = A_ * 0.05
    conc = A_ * t; form = Pm_ * t
    hkm = ((f.get("det") or {}).get("hook") or 12 * dbf / 10) / 100            # bent-up leg H − 15 cm (≥ 12db), engine.ftg_detail
    nbar = f["n"]; nbar_y = f.get("ny", f["n"]); Lbar = Be_ - 2 * CF + 2 * hkm; Lbar_y = Le_ - 2 * CF + 2 * hkm
    wbot = (nbar * Lbar + nbar_y * Lbar_y) * BAR_W[dbf]
    tri_ = (f.get("det") or {}).get("tri")
    if tri_:                                   # 3-pile cap: 3 families ⟂ the long sides (engine.tri_bars), clipped lengths + bent-up legs both ends
        nbar, nbar_y = tri_["n"], 0; Lbar = (tri_["L"] + 2 * hkm * tri_["n"]) / max(tri_["n"], 1); Lbar_y = 0.0
        wbot = (tri_["L"] + 2 * hkm * tri_["n"]) * BAR_W[tri_["db"]]
    dt_ = f.get("det") or {}; tp_ = dt_.get("top") or {}; rg_ = dt_.get("ring") or {}
    ntx, nty, dbt = tp_.get("nx", 0), tp_.get("ny", 0), tp_.get("db", 12)            # top mat (pile caps / uplift) and side rings (pile caps): engine.ftg_detail
    wtop = (ntx * (Be_ - 2 * CF + 2 * 12 * dbt / 1000) + nty * (Le_ - 2 * CF + 2 * 12 * dbt / 1000)) * BAR_W[dbt] if tp_ else 0.0
    nring, dbr, Lring = rg_.get("n", 0), rg_.get("db", 9), rg_.get("L", 0.0); wring = nring * Lring * BAR_W[dbr] if rg_ else 0.0
    bk_ = dt_.get("basket") or {}; lp_ = dt_.get("loop") or {}
    if bk_ or lp_:                             # single pile: basket / closed loops replace the bottom mat
        nbar = nbar_y = 0; wbot = 0.0
    nLx, nLy, LLx, LLy = lp_.get("nx", 0), lp_.get("ny", 0), lp_.get("Lx", 0.0), lp_.get("Ly", 0.0)
    wloop = (nLx * LLx + nLy * LLy) * BAR_W[dbf] if lp_ else 0.0
    nUx, nUy, dbk, LUx, LUy = bk_.get("nUx", 0), bk_.get("nUy", 0), bk_.get("db", 12), bk_.get("LUx", 0.0), bk_.get("LUy", 0.0)
    ntie_b, Lt1, Lt2 = bk_.get("nt", 0), bk_.get("Lt1", 0.0), bk_.get("Lt2", 0.0)
    wbU = (nUx * LUx + nUy * LUy) * BAR_W[dbk] if bk_ else 0.0; wbT = ntie_b * (Lt1 + Lt2) * BAR_W[9] if bk_ else 0.0
    wt = wbot + wtop + wring + wbU + wbT + wloop
    ped_below = b * hb_ * (DTOP - 0.10)          # pedestal volume below ground (to +-0.00)
    backfill = exc - conc - sand - lean - ped_below
    QTO["footing"].append(dict(npile=f["npile"], pile=f.get("pile", ""), pL=f.get("pL", 0), id=f["id"], type=f["type"], B=B, L=L, t=t, A=A_, per=Pm_, Be=Be_, Le=Le_, shape=f.get("shape", "rect"), db=dbf, nbar_y=nbar_y, wbot=wbot, ntx=ntx, nty=nty, dbt=dbt, wtop=wtop, nring=nring, dbr=dbr, Lring=Lring, wring=wring, hkm=hkm, nLx=nLx, nLy=nLy, LLx=LLx, LLy=LLy, wloop=wloop, nUx=nUx, nUy=nUy, dbk=dbk, LUx=LUx, LUy=LUy, wbU=wbU, ntie_b=ntie_b, Lt1=Lt1, Lt2=Lt2, wbT=wbT, Lbar_y=Lbar_y, kind=f.get("kind", "pile"), exc=exc, sand=sand, lean=lean, conc=conc,
                               form=form, nbar=nbar, Lbar=Lbar, w12=wt, backfill=backfill, ped_below=ped_below))
# ---------------- strap beams (ฐานคานเชื่อม): column → column ; bottom flush with the edge footing ; clear part between the footings + the part above each footing top
QTO["strap"] = []
for S in STRAPS:
    f1 = [x for x in FOOT if x["id"] == S["frm"]][0]; f2 = [x for x in FOOT if x["id"] == S["to"]][0]
    a1 = f1["B"] if S["ax"] == "x" else f1["L"]; a2 = f2["B"] if S["ax"] == "x" else f2["L"]; bS, hS, t1 = S["b"], S["h"], f1["t"]
    Lclr = max(S["cdist"] + S["l"] - a1 - a2 / 2, 0.0); hup = max(hS - t1, 0.0)
    conc = bS * (hS * Lclr + hup * (a1 + a2 / 2)); form = 2 * hS * Lclr + 2 * hup * (a1 + a2 / 2)
    dexc = DTOP + t1 + 0.10; exc = (bS + 0.50) * Lclr * dexc; lean = bS * Lclr * 0.05; sand = bS * Lclr * 0.05; backfill = exc - bS * hS * Lclr - lean - sand
    Lt = S["cdist"] + S["l"] + 0.30 - 0.075 + 12 * S["db_top"] / 1000; Lb = S["cdist"] + S["l"] + 0.30 - 0.075
    nst = int(np.ceil(S["l"] / (S["s_st"] / 100) - 1e-9)) + 1; Lst = 2 * ((bS - 0.08) + (hS - 0.08)) + 2 * 0.075
    wt = S["n_top"] * Lt * BAR_W[S["db_top"]]; wb = S["n_bot"] * Lb * BAR_W[S["db_bot"]]; ws = nst * Lst * BAR_W[9]
    QTO["strap"].append(dict(id="SB-" + S["frm"], frm=S["frm"], to=S["to"], b=bS, h=hS, l=S["l"], cdist=S["cdist"], a1=a1, t1=t1, a2=a2, Lclr=Lclr, hup=hup, conc=conc, form=form,
                             dexc=dexc, exc=exc, lean=lean, sand=sand, backfill=backfill, n_top=S["n_top"], db_top=S["db_top"], Lt=Lt, wt=wt, n_bot=S["n_bot"], db_bot=S["db_bot"], Lb=Lb, wb=wb,
                             s_st=S["s_st"] / 100, nst=nst, Lst=Lst, ws=ws))
# ---------------- pedestals & columns
def tie_inner(b, hh, tp, sec_):
    """extra bar length (m) of one tie set beyond the outer hoop (engine.tie_coef: crossties / diamond / inner hoops)"""
    bi, hi = b - 2 * COVER, hh - 2 * COVER; A, B, K, Dg = tie_coef(tp, sec_)
    return A * bi + B * hi + K * HOOK + Dg * 4 * math.hypot(bi / 2, hi / 2)
def nzone(L, s, se=None, le=0.0):
    """number of stirrups / ties over a clear length L at spacing s, with the closer spacing se over le at both ends (มยผ. 1301/1302-61 ข้อ 5.2.7) — same as the Excel formula"""
    if se and se < s - 1e-9:
        k = min(le, L / 2.0); return 2 * cel(k / se - 1e-9) + cel(max(L - 2 * le, 0.0) / s - 1e-9) + 1
    return cel(L / s) + 1
def seis_zone(d):
    """(spacing override for the whole member or None, end spacing, end length) from a SEIS_DET record (m)"""
    if not d: return None, None, 0.0
    if d.get("zone") == "ตลอดความสูง": return d["s0"] / 100.0, None, 0.0
    return None, d.get("s0", d.get("s_end")) / 100.0, d.get("l0", d.get("l_end", 0.0)) / 100.0
for c in COLUMNS:
    s = c["psec"]; b = s["b"] / 100; hh = s["h"] / 100; n = s["n"]; db = s["db"]; td, ts = c.get("ptie", (6, 0.15)); tp_ = c.get("ptp", "S")   # pedestal (own section if edited)
    hp = ped_h
    _so, se_p, le_p = seis_zone(c.get("imf_p"))
    if _so: ts = min(ts, _so)
    tie_len = 2 * ((b - 2 * COVER) + (hh - 2 * COVER)) + 2 * HOOK + tie_inner(b, hh, tp_, s)
    if not c.get("planted"): QTO["pedestal"].append(dict(id=c["id"], type=c["ptype"], b=b, hh=hh, h=hp, n=n, db=db, td=td, ts=ts,
                                conc=b * hh * hp, form=2 * (b + hh) * hp,
                                Lmain=hp + 0.30 + 40 * db / 1000, wmain=n * (hp + 0.30 + 40 * db / 1000) * BAR_W[db],
                                ntie=nzone(hp, ts, se_p, le_p), Ltie=tie_len, tp=tp_, tcoef=tie_coef(tp_, s), se=se_p, le=le_p,
                                wtie=nzone(hp, ts, se_p, le_p) * tie_len * BAR_W[td]))
    if c["id"] in NO_UPPER: continue          # stair posts: pedestal only
    s = c["sec"]; b = s["b"] / 100; hh = s["h"] / 100; n = s["n"]; db = s["db"]; td, ts = c.get("tie", (6, 0.15)); tp_ = c.get("tp", "S")
    tie_len = 2 * ((b - 2 * COVER) + (hh - 2 * COVER)) + 2 * HOOK + tie_inner(b, hh, tp_, s)
    # depth of the deepest RC roof beam framing into this column (deducted from the column height) ; steel roof beams sit on the column top → nothing
    hrb = max([LN[l_]["h_"] for l_ in LN if LN[l_]["level"] == Rf and LN[l_]["mat"] != ST and any(s_[0] == c["id"] for s_ in LN[l_]["sups"])] or [0.0])
    Hc = COLH.get(c["id"], GEO["col_h"]) + (HAB(c["id"]) if NSTORY > 1 else 0.0)     # per-column height (Quick Action) else the storey height ; storeys 2..N above (6D: to the level it reaches)
    if c["id"] in COLH: hrb = 0.0             # no roof beam on a column with its own height
    hn = Hc - hrb
    _so, se_c, le_c = seis_zone(c.get("imf"))
    if _so: ts = min(ts, _so)
    QTO["column"].append(dict(id=c["id"], type=c["type"], b=b, hh=hh, H=Hc, hrb=hrb, hn=hn, n=n, db=db, td=td, ts=ts,
                              conc=b * hh * hn, form=2 * (b + hh) * hn,
                              Lmain=Hc + 0.30 + (min(NSTORY, COLTOP(c["id"]) - 1) - 1) * 40 * db / 1000.0, wmain=n * (Hc + 0.30 + (min(NSTORY, COLTOP(c["id"]) - 1) - 1) * 40 * db / 1000.0) * BAR_W[db],          # footing anchorage 0.30 + one lap 40db at every floor above
                              ntie=nzone(hn, ts, se_c, le_c), Ltie=tie_len, tp=tp_, tcoef=tie_coef(tp_, s), se=se_c, le=le_c,
                              wtie=nzone(hn, ts, se_c, le_c) * tie_len * BAR_W[td]))
# ---------------- beams
def col_w(sid):
    for c in COLUMNS:
        if c["id"] == sid: return c["sec"]["b"] / 100
    return LN[sid]["b_"] if sid in LN else 0.0          # girder width ; "FREE" = cantilever tip
for s in BEAM_SPANS:
    b, h = s["b"] / 100, s["h"] / 100
    Ln = s["L"] - col_w(s["sup1"]) / 2 - col_w(s["sup2"]) / 2
    nt, dt = s["top"]; nb, dbb = s["bot"]
    st = s["stir"]["s"] / 100
    Ls = 2 * ((b - 2 * COVER) + (h - 2 * COVER)) + 2 * HOOK
    nl_ = s.get("nl", 2)                     # 3 legs: + crosstie (height + 2 hooks) ; 4 legs: + inner hoop round the middle bars (~ 1/3 of the width)
    if nl_ == 3: Ls += (h - 2 * COVER) + 2 * HOOK
    elif nl_ == 4: Ls += 2 * ((b - 2 * COVER) / 3 + (h - 2 * COVER)) + 2 * HOOK
    _so, se_b, le_b = seis_zone(s.get("imf"))
    if s["stir"].get("s2"):                  # page: ends L/4 at s, middle half at s2 (the closer of this and the seismic end zone)
        st = s["stir"]["s2"] / 100; se_b = min(se_b or 9.0, s["stir"]["s"] / 100); le_b = max(le_b or 0.0, Ln / 4)
    ns = nzone(Ln, st, se_b, le_b)
    QTO["beam"].append(dict(id="%s-%d" % (s["line"], s["span_no"]), level=s["level"], storey=LN[s["line"]].get("lev", 1), group=s["group"], orig=s["orig"],
                            b=b, h=h, L=s["L"], Ln=Ln, conc=b * h * Ln, form=(b + 2 * h) * Ln,
                            nt=nt, dt=dt, Lt=s["L"] + 2 * anch(dt), nb=nb, db=dbb, Lb=s["L"] + 2 * anch(dbb),
                            ss=st, ns=ns, Ls=Ls, sd=s.get("sd", 6), nl=nl_, se=se_b, le=le_b,
                            n2t=s["top2"][0], d2t=s["top2"][1], L2t=s["L"] / s.get("cut", 4) + anch(s["top2"][1]),
                            n2b=s["bot2"][0], d2b=s["bot2"][1], L2b=0.75 * s["L"],
                            ntor=s.get("tor", (0, 12))[0], dtor=s.get("tor", (0, 12))[1], Ltor=s["L"] + 2 * anch(s.get("tor", (0, 12))[1])))
_SPB = {"%s-%d" % (s_["line"], s_["span_no"]): s_ for s_ in BEAM_SPANS}
for st_ in STUB_INFO:                         # col_min: beam stubs past exterior columns (concrete, forms, top bars run on, bottom bars, stirrups)
    s = _SPB.get("%s-%d" % (st_["line"], st_["span"]))
    if not s: continue
    b, h, Ls_ = st_["b"], st_["h"], st_["L"]; nt, dt = s["top"]; nb, dbb = s["bot"]; sd_ = s.get("sd", 6)
    Ls = 2 * ((b - 2 * COVER) + (h - 2 * COVER)) + 2 * HOOK
    QTO["beam"].append(dict(id="%s-หัวคาน%s" % (st_["line"], "ต้น" if st_["end"] == "a" else "ปลาย"), level=st_["level"], storey=st_["lev"], group=s["group"], orig=s["orig"],
                            b=b, h=h, L=Ls_, Ln=Ls_, conc=b * h * Ls_, form=(b + 2 * h) * Ls_ + b * h,
                            nt=nt, dt=dt, Lt=Ls_, nb=2, db=dbb, Lb=Ls_ + 12 * dbb / 1000.0,
                            ss=0.10, ns=int(math.ceil(Ls_ / 0.10)) + 1, Ls=Ls, sd=sd_, nl=2, se=None, le=0.0,
                            n2t=0, d2t=12, L2t=0.0, n2b=0, d2b=12, L2b=0.0, ntor=0, dtor=12, Ltor=0.0, stub=True))
for it in B1_ITEMS:
    for k in range(it["n"]):
        b, h = it["b"] / 100, it["h"] / 100
        Ln = it["L"]
        Ls = 2 * ((b - 2 * COVER) + (h - 2 * COVER)) + 2 * HOOK
        QTO["beam"].append(dict(id="%s-%d" % (it["id"], k + 1), level=F, group="B1", orig="B1", b=b, h=h, L=Ln, Ln=Ln,
                                conc=b * h * Ln, form=(b + 2 * h) * Ln, nt=2, dt=12, Lt=Ln + 2 * anch(12) + 0.30,
                                nb=2, db=12, Lb=Ln + 2 * anch(12), ss=0.125, ns=cel(Ln / 0.125) + 1, Ls=Ls))
# ---------------- curved beams (length along the arc ; deduct half a column width at a column end)
for cv in CBEAMS:
    b, h = cv["b"] / 100, cv["h"] / 100; d_ = cv["des"]; La = cv["g"]["L"]
    Ln = La - sum(col_w(e_[1]) / 2 for e_ in cv["ends"] if e_[0] == "col") - sum(col_w(e_[1]) / 2 for e_ in cv["ends"] if e_[0] == "beam")
    st = d_["s"] / 100; Ls = 2 * ((b - 2 * COVER) + (h - 2 * COVER)) + 2 * HOOK
    QTO["beam"].append(dict(id=cv["id"], level=F if cv["level"] == F else Rf, group=cv["id"], orig="คานโค้ง", b=b, h=h, L=La, Ln=Ln, conc=b * h * Ln, form=(b + 2 * h) * Ln,
                            nt=d_["top"][0], dt=d_["top"][1], Lt=La + 2 * anch(d_["top"][1]), nb=d_["bot"][0], db=d_["bot"][1], Lb=La + 2 * anch(d_["bot"][1]),
                            ss=st, ns=cel(Ln / st) + 1, Ls=Ls, sd=d_["sd"], n2t=0, d2t=12, L2t=0, n2b=0, d2b=12, L2b=0,
                            ntor=d_["nside"], dtor=12, Ltor=La + 2 * anch(12)))
# ---------------- slabs
def slab_q(z, kind=None):
    """quantities of one slab panel ; kind = "twoway" on the upper floors for a slab on grade (suspended S1 there)"""
    kind = kind or z["kind"]
    x1, x2 = z["x"]; y1, y2 = z["y"]; A = (x2 - x1) * (y2 - y1)
    Lx, Ly = x2 - x1, y2 - y1
    d = dict(id=z["id"], mark="S1" if kind == "twoway" else z["mark"], kind=kind, Lx=Lx, Ly=Ly, area=A, room=z["room"], storey=z.get("lev", 1))
    if kind == "plank":
        d.update(plank=A, topping=A * 0.05, mesh=A, conc=A * 0.05, form=0.0, t=0.05, w9=0.0)
    elif kind == "twoway":
        tS, sS = SLAB_SEC["S1"]["t"], SLAB_SEC["S1"]["s"]
        nx = cel(Ly / sS) + 1; ny = cel(Lx / sS) + 1
        bot = nx * (Lx + 0.30) + ny * (Ly + 0.30)
        S = min(Lx, Ly)
        top = 2 * nx * (S / 4 + 0.20) + 2 * ny * (S / 4 + 0.20)
        d.update(t=tS, s=sS, conc=A * tS, form=A, Lrb9=bot + top, w9=(bot + top) * BAR_W[9], plank=0, mesh=0, topping=0)
    else:
        tS, sS = SLAB_SEC["GS"]["t"], SLAB_SEC["GS"]["s"]
        nx = cel(Ly / sS) + 1; ny = cel(Lx / sS) + 1
        L9 = nx * (Lx + 0.10) + ny * (Ly + 0.10)
        d.update(t=tS, s=sS, conc=A * tS, form=2 * (Lx + Ly) * tS, sand=A * 0.05, Lrb9=L9, w9=L9 * BAR_W[9], plank=0, mesh=0, topping=0)
    return d
for z in SLABS:
    if not z.get("pool"): QTO["slab"].append(slab_q(z))          # pool base cells: QTO["pool"]
_SLZ = {z["id"]: z for z in SLABS}
# curved (segment) slabs between the chord and the arc: written as an equivalent rectangle chord × area/chord (same area, concrete, formwork)
for cv in CBEAMS:
    sl = cv["slab"]
    if not sl["on"]: continue
    A = cv["g"]["area"]; Lx = cv["g"]["chord"]; Ly = A / Lx; ds_ = cv["des"].get("slab") or {}
    d = dict(id="S-" + cv["id"], mark={"ground": "GS", "plank": "PS"}.get(sl["kind"], "S1"), kind=sl["kind"] if sl["kind"] in ("ground", "plank") else "twoway", Lx=Lx, Ly=Ly, area=A,
             room="พื้นโค้งของ %s (สี่เหลี่ยมเทียบเท่า พื้นที่เท่ากัน)" % cv["id"])
    t_, s_ = ds_.get("t", sl["t"]), ds_.get("s", 0.20)
    nx = cel(Ly / s_) + 1; ny = cel(Lx / s_) + 1
    if sl["kind"] == "plank":
        d.update(plank=A, topping=A * 0.05, mesh=A, conc=A * 0.05, form=0.0, t=0.05, w9=0.0)
    elif sl["kind"] == "ground":
        L9 = nx * (Lx + 0.10) + ny * (Ly + 0.10)
        d.update(t=t_, s=s_, conc=A * t_, form=2 * (Lx + Ly) * t_, sand=A * 0.05, Lrb9=L9, w9=L9 * BAR_W[9], plank=0, mesh=0, topping=0)
    else:
        bot = nx * (Lx + 0.30) + ny * (Ly + 0.30); S = min(Lx, Ly); top = 2 * nx * (S / 4 + 0.20) + 2 * ny * (S / 4 + 0.20)
        d.update(t=t_, s=s_, conc=A * t_, form=A, Lrb9=bot + top, w9=(bot + top) * BAR_W[9], plank=0, mesh=0, topping=0)
    QTO["slab"].append(d)
# ---------------- cantilever slabs CS
QTO["cs"] = []
for c in CSLABS:
    if c.get("kind") == "corner":             # corner panel: top bars both ways + 3 diagonal bars, bottom RB9 mesh
        Ax, Ay = c["x"][1] - c["x"][0], c["y"][1] - c["y"][0]; A = Ax * Ay
        nmx = cel(Ay / c["s"]) + 1; nmy = cel(Ax / c["s"]) + 1; Lmx, Lmy = Ax + 0.60, Ay + 0.60; Ldg = 0.8 * math.hypot(Ax, Ay)
        Lb = (cel(Ay / c["s_dist"]) + 1) * (Ax + 0.10) + (cel(Ax / c["s_dist"]) + 1) * (Ay + 0.10)
        QTO["cs"].append(dict(id=c["id"], line=c["line"] + "/" + c["l2"], Lw=Ax, Lc=Ay, t=c["t"], area=A, conc=A * c["t"], form=A + (Ax + Ay) * c["t"], db=c["db"],
                              nm=nmx + nmy + 3, Lm=(nmx * Lmx + nmy * Lmy + 3 * Ldg) / (nmx + nmy + 3), wm=(nmx * Lmx + nmy * Lmy + 3 * Ldg) * BAR_W[c["db"]],
                              nd=0, Ld=0.0, Lb=Lb, w9=Lb * BAR_W[9], mode="corner"))
        continue
    Lw = c["b"] - c["a"]; A = Lw * c["Lc"]
    nm = cel(Lw / c["s"]) + 1; Lm = c["anch"]                                   # top main bars across the beam
    nd = cel(c["Lc"] / c["s_dist"]) + 1; Ld = Lw + 0.10                         # top distribution bars RB9 along the beam
    nbx = cel(c["Lc"] / c["s_dist"]) + 1; nby = cel(Lw / c["s_dist"]) + 1       # bottom crack mesh RB9 both ways
    Lb = nbx * (Lw + 0.10) + nby * (c["Lc"] + 0.10)
    QTO["cs"].append(dict(id=c["id"], line=c["line"], Lw=Lw, Lc=c["Lc"], t=c["t"], area=A, conc=A * c["t"], form=A + (Lw + 2 * c["Lc"]) * c["t"],
                          db=c["db"], nm=nm, Lm=Lm, wm=nm * Lm * BAR_W[c["db"]], nd=nd, Ld=Ld, Lb=Lb, w9=(nd * Ld + Lb) * BAR_W[9], mode=c["mode"]))
# ---------------- roof steel (weights from section, steel 7,850 kg/m3)
def bw(sec): return round(sprops(sec)["w"], 2)
NM = lambda sec: secname(sec)
STEEL_W = {}
def add(id_, member, sec, L, n=1):
    STEEL_W[NM(sec)] = bw(sec)
    QTO["steel"].append(dict(id=id_, member=member, sec=NM(sec), L=round(L, 3), n=n, w=bw(sec)))
for x in STEEL_LINES:
    add("%s-%d" % (x["line"], x["span"]), ("คานหลังคาเหล็ก" if x.get("level") == Rf else "คานเหล็กรูปพรรณ") + " %s %s-%d" % (x["mark"], x["line"], x["span"]), STEEL_SEC[x["mark"]], x["b"] - x["a"])
from roofgeom import MEM as RMEM, LEN_BY_KIND, CNT_BY_KIND, ROOF_PLAN_AREA
# lengths measured member by member from the complete roof framing model (roofgeom.py)
ROOF_AREA = ROOF_PLAN_AREA
ROOF_AREA_SLOPE = ROOF_AREA / COS
add("CS", "ดั้ง CS รับอกไก่ (%d ต้น)" % CNT_BY_KIND["post"], STEEL["post"]["sec"], LEN_BY_KIND["post"])
if LEN_BY_KIND.get("plate"): add("PL", "คานรับจันทัน (อเส) บนเสาดั้ง (%d แนว)" % CNT_BY_KIND.get("plate", 0), STEEL["plate"]["sec"], LEN_BY_KIND["plate"])
add("RF", "จันทัน @%.2f ม. (%d ตัว รวมจันทันพราง)" % (SP_RAFTER, CNT_BY_KIND["rafter"]), STEEL["rafter"]["sec"], LEN_BY_KIND["rafter"])
add("PU", "แป @%.2f ม. (%d ท่อน)" % (SP_PURLIN, CNT_BY_KIND["purlin"]), STEEL["purlin"]["sec"], LEN_BY_KIND["purlin"])
add("RG", "อกไก่ (ตัวหลัก A-D + ปีกโรงจอดรถ)", STEEL["ridge"]["sec"], LEN_BY_KIND["ridge"])
add("HP", "ตะเข้สัน %d เส้น + ตะเข้ราง %d เส้น" % (CNT_BY_KIND["hip"], CNT_BY_KIND["valley"]), STEEL["ridge"]["sec"], LEN_BY_KIND["hip"] + LEN_BY_KIND["valley"])
add("TR", "โครงขื่อ-ดั้ง (สมมติ) %d ชุด: ขาจันทันเอก + ขื่อ" % len(TRUSSES), STEEL["truss"]["sec"], LEN_BY_KIND["truss"])
add("TRK", "ดั้งโครงขื่อ (king post) %d ชุด" % len(TRUSSES), STEEL["post"]["sec"], LEN_BY_KIND["trusspost"])
# ---------------- SMF (R = 8): extra hoops in the plastic-hinge zones (beams 2h from each face, columns lo at both ends) over the regular stirrups
QTO["smf"] = []
if SMF.get("on"):
    _bsI = {(x_["line"], x_["span_no"]): x_ for x_ in BEAM_SPANS}
    for b_ in SMF["beams"]:
        s_ = _bsI.get((b_["line"], b_["span"]))
        if not s_: continue
        nst = (1 + sum(1 for m_ in range(2, NSTORY + 1) if "%s-%d" % (b_["line"], b_["span"]) not in FVAR[m_]["del_spans"])) if LN[b_["line"]]["level"] == F else 1
        Lz = min(2 * b_["h"], (s_["x2"] - s_["x1"]) * 50.0); sr = s_["stir"]["s"]; sh = b_["hoop"]["s"]
        extra = max(0, 2 * (math.ceil(Lz / sh) - math.ceil(Lz / sr))) * nst
        Lh = (2 * (b_["b"] + b_["h"] - 4 * COVER * 100) + 2 * 12 * b_["hoop"]["db"] / 10) / 100.0 if COVER < 1 else (2 * (b_["b"] + b_["h"] - 4 * COVER) + 2 * 12 * b_["hoop"]["db"] / 10) / 100.0
        QTO["smf"].append(dict(id="%s-%d" % (b_["line"], b_["span"]), kind="beam", db=b_["hoop"]["db"], n=extra, L=Lh, w=extra * Lh * BAR_W[b_["hoop"]["db"]]))
    for c_ in SMF["cols"]:
        S_ = next(q for q in COLUMNS if q["id"] == c_["id"])["sec"]; legs = c_["hoop"]["legs"]
        Lh = (2 * (S_["b"] + S_["h"] - 4 * (COVER if COVER > 1 else COVER * 100)) + 2 * 12 * c_["hoop"]["db"] / 10) / 100.0 + (legs - 2) * (S_["b"] - 2 * (COVER if COVER > 1 else COVER * 100) + 24 * c_["hoop"]["db"] / 10) / 100.0
        n_ = NSTORY * 2 * max(0, math.ceil(c_["lo"] / c_["hoop"]["s"]) - math.ceil(c_["lo"] / 15.0))
        QTO["smf"].append(dict(id=c_["id"], kind="col", db=c_["hoop"]["db"], n=n_, L=Lh, w=n_ * Lh * BAR_W[c_["hoop"]["db"]]))
# ---------------- storeys 2..N (typical floors): the ground-beam level beams and slabs repeated on every suspended floor, listed floor by floor
if NSTORY > 1 and not EXPL:                 # 6D explicit levels: every floor has its own beams / slabs in the lists already
    import copy as _cp
    _fb = [q for q in QTO["beam"] if q.get("level") == F]; _fs = list(QTO["slab"])
    _csF = {c_["id"] for c_ in CSLABS if c_["level"] == F}; _fcs = [q for q in QTO.get("cs", []) if q["id"] in _csF]
    for k_ in range(2, NSTORY + 1):
        _v = FVAR[k_]                       # floor k_ with its own plan (6C): absent beam spans / slabs are not counted
        for q in _fb:
            if q["id"] in _v["del_spans"]: continue
            q2 = _cp.deepcopy(q); q2["id"] = "%s@ชั้น%d" % (q["id"], k_); q2["storey"] = k_; QTO["beam"].append(q2)
        for q in _fcs:                      # cantilever slabs of the floor level, repeated on the upper floors (unless absent there)
            if q["id"] in _v["del_slabs"]: continue
            q2 = _cp.deepcopy(q); q2["id"] = "%s@ชั้น%d" % (q["id"], k_); q2["storey"] = k_; QTO["cs"].append(q2)
        for q in _fs:
            if q.get("id") in _v["del_slabs"]: continue
            q2 = slab_q(_SLZ[q["id"]], "twoway") if q.get("id") in UPPER_GS else _cp.deepcopy(q)       # slab on grade → suspended S1 above
            q2["id"] = "%s@ชั้น%d" % (q.get("id", "S"), k_); q2["storey"] = k_; QTO["slab"].append(q2)
# ---------------- structural walls / lift cores (engine SWALL) + their footings
QTO["swall"] = []; QTO["swall_ftg"] = []
if SWALL.get("on"):
    import shearwall as _SWq
    hw_ = SWALL["hw"]
    for q_ in SWALL["legs"]:
        g_ = q_["leg"]; t_ = q_["t"] / 100.0; v_, h_ = q_["ver"], q_["hor"]; hw_ = float(q_.get("hw") or SWALL["hw"])      # this leg's height (top level / lift overrun)
        nw, nbd = _SWq.bar_counts(q_["lw"], MAT["cover"], q_["curt"], v_["db"], v_["s"], v_["nb"], v_["dbb"], q_["t"])
        Lv = lambda db: hw_ + 0.30 + NSTORY * 40 * db / 1000.0                       # footing anchorage 0.30 + one lap 40db per storey
        nh = q_["curt"] * (cel(hw_ / (h_["s"] / 100.0)) + 1); Lh = g_["lw"] - 2 * COVER + 2 * 12 * h_["db"] / 1000.0
        d = dict(id=g_["id"], wall=g_["wall"], lw=g_["lw"], t=t_, hw=hw_, conc=g_["lw"] * t_ * hw_, form=2 * g_["lw"] * hw_ + 2 * t_ * hw_,
                 dbv=v_["db"], nv=nw, Lv=Lv(v_["db"]), dbb=v_["dbb"], nb=nbd, Lb=Lv(v_["dbb"]), dbh=h_["db"], nh=nh, Lh=Lh, dbe=0, ne=0, Le=0.0)
        if q_["be"]:
            be_ = q_["be"]; hb_ = min(hw_, max(g_["lw"], q_["gov"]["case"]["Mu"] / max(4 * q_["gov"]["case"]["Vu"], 1e-6)))
            d.update(dbe=be_["db"], ne=2 * (cel(hb_ / (be_["s"] / 100.0)) + 1), Le=2 * (be_["L"] / 100.0 + (q_["t"] - 2 * MAT["cover"]) / 100.0) + (be_["legs"] - 2) * (q_["t"] - 2 * MAT["cover"]) / 100.0 + 0.20)
        QTO["swall"].append(d)
    for w_ in SWALL["walls"]:                   # corner-square hoops of a core / multi-leg wall (the 4 corner bars inside a square tie, shearwall.rebar_plan = the page's plan) : one row per wall, no concrete
        lg_ = [q_ for q_ in SWALL["legs"] if q_["leg"]["wall"] == w_["id"]]
        if len(lg_) < 2: continue
        v_ = lg_[0]["ver"]; be_ = next((q_["be"] for q_ in lg_ if q_["be"]), None); h_ = lg_[0]["hor"]
        rp_ = _SWq.rebar_plan([q_["leg"] for q_ in lg_], lg_[0]["t"], lg_[0]["curt"], v_["db"], v_["s"], v_["nb"], v_["dbb"], MAT["cover"], be_["L"] if be_ else 0.0)
        if not rp_["squares"]: continue
        hk_ = max(float(q_.get("hw") or SWALL["hw"]) for q_ in lg_); db_k = be_["db"] if be_ else h_["db"]; s_k = (be_["s"] if be_ else h_["s"]) / 100.0
        QTO["swall"].append(dict(id="%s-CORNER" % w_["id"], wall=w_["id"], corner=True, lw=0.0, t=lg_[0]["t"] / 100.0, hw=hk_, conc=0.0, form=0.0,
                                 dbv=0, nv=0, Lv=0.0, dbb=0, nb=0, Lb=0.0, dbh=0, nh=0, Lh=0.0,
                                 dbe=db_k, ne=len(rp_["squares"]) * (cel(hk_ / s_k) + 1), Le=4 * (lg_[0]["t"] - 2 * MAT["cover"]) / 100.0 + 0.20))
    for wid_, r_ in (SWALL.get("roofs") or {}).items():          # lift-roof slab: lw = length X, hw = width Y, t ; bottom mesh both ways (designed, roof_design) + top bars L/4 at the walls
        Lx_, Ly_ = r_["x"][1] - r_["x"][0], r_["y"][1] - r_["y"][0]; sb_ = float(r_.get("s") or 20) / 100.0; st_ = float(r_.get("ts") or 20) / 100.0; lt_ = float(r_.get("Ltop") or 0.4) + 0.30
        nX = cel(Ly_ / sb_) + 1; nY = cel(Lx_ / sb_) + 1; nT = 2 * (cel(Ly_ / st_) + 1) + 2 * (cel(Lx_ / st_) + 1)
        QTO["swall"].append(dict(id="%s-ROOF" % wid_, wall=wid_, roof=True, lw=Lx_, t=r_["t"], hw=Ly_, conc=Lx_ * Ly_ * r_["t"], form=Lx_ * Ly_ + 2 * (Lx_ + Ly_) * r_["t"],
                                 dbv=int(r_.get("db") or 12), nv=nX + nY, Lv=(nX * (Lx_ - 2 * COVER + 0.30) + nY * (Ly_ - 2 * COVER + 0.30)) / max(nX + nY, 1),
                                 dbb=int(r_.get("tdb") or 12), nb=nT, Lb=lt_, dbh=0, nh=0, Lh=0.0, dbe=0, ne=0, Le=0.0))
    for w_ in SWALL["walls"]:
        f_ = w_["ftg"]; A_ = f_["Bx"] * f_["By"]; sm = f_["s"] / 100.0
        nx, ny = cel(f_["By"] / sm) + 1, cel(f_["Bx"] / sm) + 1; L16 = nx * (f_["Bx"] - 2 * CF + 0.30) + ny * (f_["By"] - 2 * CF + 0.30)
        if f_.get("sump"): sm_ = f_["sump"]; L16 += 2 * sm_["ex"] * sm_["Lx"] + 2 * sm_["ey"] * sm_["Ly"]      # bars beside the sump pit
        stp = float(f_.get("ts") or 0) / 100.0; Ltop = ((cel(f_["By"] / stp) + 1) * (f_["Bx"] - 2 * CF + 0.30) + (cel(f_["Bx"] / stp) + 1) * (f_["By"] - 2 * CF + 0.30)) if stp > 0 else 0.0      # top mesh (pit floor / mat: T + B)
        exc = (f_["Bx"] + 0.50) * (f_["By"] + 0.50) * (DTOP + f_["t"] + float(f_.get("pit") or 0.0))      # lift pit: dug deeper by the pit depth
        QTO["swall_ftg"].append(dict(id=w_["id"], Bx=f_["Bx"], By=f_["By"], t=f_["t"], conc=A_ * f_["t"], form=2 * (f_["Bx"] + f_["By"]) * f_["t"], exc=exc, sand=A_ * 0.05, lean=A_ * 0.05,
                                     L16=L16, w16=L16 * BAR_W[int(f_.get("db") or 16)], db=int(f_.get("db") or 16), fill=max(0.0, exc - A_ * (f_["t"] + 0.10) - A_ * float(f_.get("pit") or 0.0)),
                                     npile=int(f_.get("npile") or 0), pileL=float(LOAD["pile_L"]), pit=float(f_.get("pit") or 0.0),
                                     Ltop=Ltop, tdb=int(f_.get("tdb") or 12), wtop=Ltop * BAR_W[int(f_.get("tdb") or 12)]))
# ---------------- summary
def tot(lst, k): return sum(x.get(k, 0) for x in lst)
def rebar_beam(lst):
    out = {6: 0, 9: 0, 12: 0, 16: 0, 20: 0, 25: 0}
    for q in lst:
        out[q["dt"]] += q["nt"] * q["Lt"] * BAR_W[q["dt"]]
        out[q["db"]] += q["nb"] * q["Lb"] * BAR_W[q["db"]]
        out[q.get("sd", 6)] += q["ns"] * q["Ls"] * BAR_W[q.get("sd", 6)]
        out[q.get("d2t", 12)] += 2 * q.get("n2t", 0) * q.get("L2t", 0) * BAR_W[q.get("d2t", 12)]
        out[q.get("d2b", 12)] += q.get("n2b", 0) * q.get("L2b", 0) * BAR_W[q.get("d2b", 12)]
        out[q.get("dtor", 12)] += 2 * q.get("ntor", 0) * q.get("Ltor", 0) * BAR_W[q.get("dtor", 12)]     # torsion side bars, both faces
    return out
SUM = {}
SUM["smf"] = {d_: sum(q["w"] for q in QTO["smf"] if q["db"] == d_) for d_ in (9, 12)}
SUM["footing"] = dict(exc=tot(QTO["footing"], "exc"), sand=tot(QTO["footing"], "sand"), lean=tot(QTO["footing"], "lean"),
                      conc=tot(QTO["footing"], "conc"), form=tot(QTO["footing"], "form"), w12=tot(QTO["footing"], "w12"),
                      backfill=tot(QTO["footing"], "backfill"), piles=tot(QTO["footing"], "npile"))
PILE_GROUPS = {}                     # (catalogue key, length m) -> number of piles
for qf in QTO["footing"]:
    if qf["npile"]: PILE_GROUPS[(qf["pile"], qf["pL"])] = PILE_GROUPS.get((qf["pile"], qf["pL"]), 0) + qf["npile"]
SUM["footing"]["pile_groups"] = PILE_GROUPS
_sr = {12: 0.0, 16: 0.0, 20: 0.0, 25: 0.0}
for q in QTO["strap"]: _sr[q["db_top"]] = _sr.get(q["db_top"], 0.0) + q["wt"]; _sr[q["db_bot"]] = _sr.get(q["db_bot"], 0.0) + q["wb"]
SUM["strap"] = dict(n=len(QTO["strap"]), exc=tot(QTO["strap"], "exc"), sand=tot(QTO["strap"], "sand"), lean=tot(QTO["strap"], "lean"), conc=tot(QTO["strap"], "conc"),
                    form=tot(QTO["strap"], "form"), backfill=tot(QTO["strap"], "backfill"), rebar=_sr, w9=tot(QTO["strap"], "ws"))
pc = {6: 0, 9: 0, 12: 0, 16: 0, 20: 0, 25: 0}
for q in QTO["pedestal"] + QTO["column"]:
    pc[q["db"]] += q["wmain"]; pc[6] += q["wtie"]
SUM["column"] = dict(conc_ped=tot(QTO["pedestal"], "conc"), form_ped=tot(QTO["pedestal"], "form"),
                     conc_col=tot(QTO["column"], "conc"), form_col=tot(QTO["column"], "form"), rebar=pc)
fb = [q for q in QTO["beam"] if q["level"] == F]; rb = [q for q in QTO["beam"] if q["level"] != F]      # roof + mid-height RC beams
SUM["beam"] = dict(conc_f=tot(fb, "conc"), form_f=tot(fb, "form"), conc_r=tot(rb, "conc"), form_r=tot(rb, "form"),
                   rebar_f=rebar_beam(fb), rebar_r=rebar_beam(rb))
SUM["cs"] = dict(conc=tot(QTO["cs"], "conc"), form=tot(QTO["cs"], "form"), w9=tot(QTO["cs"], "w9") + sum(x["wm"] for x in QTO["cs"] if x["db"] == 9),
                 w12=sum(x["wm"] for x in QTO["cs"] if x["db"] == 12))
sl = QTO["slab"]
SUM["slab"] = dict(plank=sum(q["plank"] for q in sl), topping=sum(q["topping"] for q in sl), mesh=sum(q["mesh"] for q in sl),
                   conc_s1=sum(q["conc"] for q in sl if q["kind"] == "twoway"), form_s1=sum(q["form"] for q in sl if q["kind"] == "twoway"),
                   w9_s1=sum(q["w9"] for q in sl if q["kind"] == "twoway"),
                   conc_gs=sum(q["conc"] for q in sl if q["kind"] == "ground"), form_gs=sum(q["form"] for q in sl if q["kind"] == "ground"),
                   sand_gs=sum(q.get("sand", 0) for q in sl if q["kind"] == "ground"),
                   w9_gs=sum(q["w9"] for q in sl if q["kind"] == "ground"))
SUM["flat"] = dict(FLAT["qto"]) if FLAT else dict(conc=0.0, form=0.0, steel=0.0, area=0.0)
# roof-plane bracing rods (engine ROOF_BRACE): weight incl. 5 % for the threaded ends / turnbuckles
SUM["brace"] = dict(db=ROOF_BRACE["db"], n=ROOF_BRACE["nd"], L=ROOF_BRACE["L"], kg=ROOF_BRACE["wt"]) if ROOF_BRACE.get("on") else None
# tie columns (เสาเอ็น) and lintels (ทับหลัง) of the masonry walls (engine WALLW): RC t × 0.10 m, 2-RB9 (+10 % laps), RB6 ties @0.20 m ;
# formwork both faces 0.10 m ; switch: par.boq_ties (default on)
_ties = []
if WALLW.get("on") and PAR.get("boq_ties", True):
    for w_ in WALLW["walls"]:
        L_ = w_["Ltc"] + w_["Lln"]
        if L_ <= 0: continue
        t_ = w_["t"] / 100.0; ns_ = math.ceil(L_ / 0.20); ls_ = 2 * ((t_ - 0.04) + (0.10 - 0.04)) + 0.10
        _ties.append(dict(line=w_["line"], Ltc=w_["Ltc"], Lln=w_["Lln"], t=t_, conc=t_ * 0.10 * L_, form=2 * 0.10 * L_, w9=2 * L_ * 1.10 * BAR_W[9], w6=ns_ * ls_ * BAR_W[6]))
    for o_ in WALLW.get("openings", []):                 # lintels over the openings (section from engine.lintel_design ; RB6 ties @0.15)
        ln_ = o_.get("lintel")
        if not ln_: continue
        t_ = o_["t"] / 100.0; L_ = ln_["L"]; hl = ln_["hl"]; ns_ = math.ceil(L_ / 0.15) + 1; ls_ = 2 * ((t_ - 0.04) + (hl - 0.04)) + 0.10
        wm = ln_["nb"] * L_ * 1.10 * BAR_W[ln_["db"]]
        _ties.append(dict(line=o_["line"] + " ช่อง " + o_["id"], Ltc=0.0, Lln=0.0, Lop=L_, t=t_, conc=t_ * hl * L_, form=(2 * hl + t_) * L_,
                          w9=wm if ln_["db"] == 9 else 0.0, w12=wm if ln_["db"] == 12 else 0.0, w16=wm if ln_["db"] == 16 else 0.0, w6=ns_ * ls_ * BAR_W[6]))
QTO["ties"] = _ties
# steel connections (steelconn CONNS): number of each joint from the roof model → plates (kg), anchors / bolts (pcs), cleats (kg)
_conns = []
try:
    from roofgeom import MEM as _RMEM, CNT_BY_KIND as _RCNT
except Exception: _RMEM, _RCNT = [], {}
def _n_conn(key):
    if key == "rafter_seat": return int(_RCNT.get("rafter", 0))
    if key == "post_base": return sum(1 for t_ in ROOF_PTS if t_[4] == "CS")
    if key == "purlin_cleat":
        return int(sum(max(1, round(math.dist(m_["a"][:2], m_["b"][:2]) / max(SP_RAFTER, 0.3))) + 1 for m_ in _RMEM if m_.get("kind") == "purlin"))
    if key in ("beam_on_col", "beam_to_col"):
        return len({(x_["line"], round(p_, 3)) for x_ in STEEL_LINES for p_ in (x_["a"], x_["b"]) for sid, ps_ in LN[x_["line"]]["sups"] if abs(ps_ - p_) < 1e-3 and sid not in LN})
    return 0
for c_ in CONNS:
    n_ = _n_conn(c_.get("key"))
    if n_ <= 0: continue
    pl_ = c_.get("plate"); an_ = (c_.get("anchor") or {}) if "-M" in c_["spec"] and "ฝัง" in c_["spec"] else {}; bo_ = c_.get("bolts")
    if pl_ and "PL" not in c_["spec"]: pl_ = None                      # welded seat without its own plate
    _conns.append(dict(key=c_["key"], name=c_["name"], spec=c_["spec"], n=n_, plate=pl_, kg_pl=(n_ * pl_[0] * pl_[1] * pl_[2] * 0.00785) if pl_ else 0.0,
                       anc=(n_ * an_.get("n", 0), an_.get("d", 0)) if an_ else None, bolts=(n_ * bo_[0], bo_[1]) if bo_ else None,
                       kg_cl=(n_ * 0.05 * 3.77) if c_.get("type") == "cleat" else 0.0))
QTO["conns"] = _conns
SUM["ties"] = dict(L=sum(x["Ltc"] + x["Lln"] + x.get("Lop", 0.0) for x in _ties), Ltc=sum(x["Ltc"] for x in _ties), Lln=sum(x["Lln"] for x in _ties), Lop=sum(x.get("Lop", 0.0) for x in _ties),
                   conc=sum(x["conc"] for x in _ties), form=sum(x["form"] for x in _ties), w9=sum(x["w9"] for x in _ties), w12=sum(x.get("w12", 0.0) for x in _ties),
                   w16=sum(x.get("w16", 0.0) for x in _ties), w6=sum(x["w6"] for x in _ties)) if _ties else None
sw = {}
for q in QTO["steel"]:
    sw[q["sec"]] = sw.get(q["sec"], 0) + q["n"] * q["L"] * q["w"]
SUM["steel"] = sw
# swimming pools (pool.py quantities: walls + base, bars by diameter, waterproofing, water stop)
QTO["pool"] = [dict(id=p_["id"], lev=p_["lev"], Lx=p_["Lx"], Ly=p_["Ly"], H=p_["H"], tw=p_["tw"], tb=p_["tb"], **p_["qty"]) for p_ in (POOLS or [])]
SUM["pool"] = dict(conc=sum(q["conc"] for q in QTO["pool"]), form=sum(q["form"] for q in QTO["pool"]), wp=sum(q["wp"] for q in QTO["pool"]),
                   waterstop=sum(q["waterstop"] for q in QTO["pool"]),
                   db={db: sum(q["rebar_db"].get(db, 0.0) for q in QTO["pool"]) for db in sorted({d for q in QTO["pool"] for d in q["rebar_db"]})}) if QTO["pool"] else None

if __name__ == "__main__":
    import pprint
    pprint.pprint(SUM)
    print(STEEL_W, ROOF_AREA)
    pickle.dump(dict(QTO=QTO, SUM=SUM, STEEL_W=STEEL_W, ROOF_AREA=ROOF_AREA, ROOF_AREA_SLOPE=ROOF_AREA_SLOPE), open("qto.pkl", "wb"))
