# -*- coding: utf-8 -*-
"""Flat-slab roof (RC slab carried directly by the columns, no beams) — Direct Design Method + punching shear.
วสท. 011008 / ACI 318 (USD), units kg, cm, m.

design(cols, dims, p, mat) -> dict
  cols : {id: (x, y)}  columns under the slab (upper columns of the chosen area)
  dims : {id: (b_cm along x, h_cm along y)}
  p    : t (m), head 'drop' | 'cap' | 'none', drop_t (m, added below the slab), drop_k (drop width / span, ≥ 1/3),
         cap (capital side m), LL, SDL (kg/m2), auto (bool: thicken until punching / thickness pass)
  mat  : fc, fy, kD, kL, phi_b, phi_v, cover (cm), gamma
Panels = grid cells whose 4 corners all have a column.  Each direction: M0 = wu·l2·ln²/8 split by the DDM coefficients
(flat plate, no edge beams: end span 0.26 / 0.52 / 0.70 ; interior 0.65 / 0.35 / 0.65), column strip 75 % (interior −), 100 % (exterior −), 60 % (+).
Punching: critical section d/2 from the column (or capital) face with the drop-panel depth, plus d/2 outside the drop panel
with the slab depth ; unbalanced moment by γv (interior 0.07[(qDu+0.5qLu)l2ln² − qDu l2'ln'²], edge/corner 0.26 M0)."""
import math

DB, AB, WB = 12, 1.131, 0.888          # DB12 bars: diameter mm, area cm2, kg/m


def _uniq(vals, tol=0.03):
    out = []
    for v in sorted(vals):
        if not out or v - out[-1] > tol: out.append(v)
    return out


def _as_req(Mu, b, d, mat):
    """Mu kg-m on width b cm, depth d cm -> As cm2 (rectangular block)"""
    Mu = abs(Mu) * 100.0
    if Mu <= 0: return 0.0
    phi, fc, fy = mat["phi_b"], mat["fc"], mat["fy"]
    Rn = Mu / (phi * b * d * d); k = 1 - 2 * Rn / (0.85 * fc)
    if k <= 0: return float("inf")
    return 0.85 * fc / fy * (1 - math.sqrt(k)) * b * d


BAR_A = lambda db: math.pi * (db / 10.0) ** 2 / 4.0          # cm2
BAR_W = lambda db: 0.00617 * db * db                           # kg/m (DB12 0.888)
BAR_SIZES = (12, 16, 20)


def _bars(As, b, t_cm, db=DB, s_use=None):
    """bar spacing for As on width b (cm) ; As,min 0.0018 b t ; s ≤ min(2t, 45) ; s_use (m) = spacing set by the user (checked, not changed)"""
    Asmin = 0.0018 * b * t_cm; A = max(As, Asmin); smax = min(2 * t_cm, 45.0); ab = BAR_A(db)
    if s_use:
        s = float(s_use) * 100.0
    else:
        s = min(smax, b * ab / A) if A > 0 else smax
        s = math.floor(s / 2.5) * 2.5
        s = max(s, 7.5)
    Ap = ab * b / s
    return dict(As=As, Asmin=Asmin, db=db, s=s / 100.0, smax=smax / 100.0, n=max(2, math.ceil(b / s)), Aprov=Ap, user=bool(s_use),
                ok=Ap >= A - 1e-6 and 7.5 - 1e-6 <= s <= smax + 1e-6)


def design(cols, dims, p, mat):
    t0, head = float(p.get("t", 0.20)), p.get("head", "drop")
    dt0 = float(p.get("drop_t", 0.10)) if head == "drop" else 0.0
    best = None
    step = 8 if head == "drop" else 1          # no drop panel → only the slab can thicken, so thicken every round
    for it in range(80):
        t = t0 + 0.025 * (it // step) if p.get("auto", True) else t0
        dt = (dt0 + 0.025 * (it % 8) if head == "drop" else 0.0) if p.get("auto", True) else dt0
        r = _design(cols, dims, dict(p, t=t, drop_t=dt), mat)
        best = r
        if r["ok"] or not p.get("auto", True) or t >= 0.35 - 1e-9: break
    best["iter"] = it
    ng = [c for c, v in best.get("cols", {}).items() if not v.get("ok", True)]
    if ng and head != "drop":
        best["notes"] = best["notes"] + ["เฉือนทะลุไม่ผ่านที่เสา %s แม้หนา %.3f ม. — แนะนำเลือกหัวเสา “แป้นหัวเสา (drop panel)” หรือ “หัวเสาบาน (capital)” หรือขยายเสา" % (", ".join(ng), best["t"])]
    return best


def _design(cols, dims, p, mat):
    t, head, dt = p["t"], p.get("head", "drop"), p.get("drop_t", 0.0)
    dk = max(float(p.get("drop_k", 1 / 3.0)), 1 / 3.0); cap = float(p.get("cap", 0.60))
    LL, SDL = float(p["LL"]), float(p["SDL"]); g = mat["gamma"]; kD, kL = mat["kD"], mat["kL"]
    wD = t * g + SDL; wL = LL; wu = kD * wD + kL * wL
    pan, notes, res, pc = _panels(cols), [], [], {}
    UB = p.get("bars") or {}; method = p.get("method", "ddm")
    if not pan:
        return dict(ok=False, panels=[], ddm=[], cols={}, col_P={}, col_M={}, notes=["ไม่พบแผงพื้นที่มีเสาครบ 4 มุม — เลือกเสาอย่างน้อย 2×2 ต้น"], method=p.get("method", "ddm"), fem=None, ddm_checks=[], t=t, drop_t=dt, head=head, drop_k=dk, cap=cap,
                    LL=LL, SDL=SDL, qto=dict(area=0.0, per=0.0, conc=0.0, form=0.0, steel=0.0, vdrop=0.0, steel_by={}), wD=wD, wL=wL, wu=wu, tmin=0.0, ln_max=0.0, t_ok=True)
    cdim = lambda cid, ax: (cap if head == "cap" else dims[cid][0 if ax == "x" else 1] / 100.0)
    E = 0.03
    ov = lambda a0, a1, b0, b1: min(a1, b1) - max(a0, b0)
    def nb(P, side):          # neighbour panel across one edge (shares the edge over ≥ half its length)
        for Q in pan:
            if Q is P: continue
            if side == "W" and abs(Q["x"][1] - P["x"][0]) < E and ov(*P["y"], *Q["y"]) > 0.5 * (P["y"][1] - P["y"][0]): return Q
            if side == "E" and abs(Q["x"][0] - P["x"][1]) < E and ov(*P["y"], *Q["y"]) > 0.5 * (P["y"][1] - P["y"][0]): return Q
            if side == "S" and abs(Q["y"][1] - P["y"][0]) < E and ov(*P["x"], *Q["x"]) > 0.5 * (P["x"][1] - P["x"][0]): return Q
            if side == "N" and abs(Q["y"][0] - P["y"][1]) < E and ov(*P["x"], *Q["x"]) > 0.5 * (P["x"][1] - P["x"][0]): return Q
        return None
    # ---------------- drop-panel size per column (ACI 8.2.4: ≥ l/6 each side → drop_k·span)
    def drop_dims(cid):
        x, y = cols[cid]; adj = [P for P in pan if cid in P["c"]]
        W_ = [P["x"][1] - P["x"][0] for P in adj if abs(P["x"][1] - x) < E]; E_ = [P["x"][1] - P["x"][0] for P in adj if abs(P["x"][0] - x) < E]
        S_ = [P["y"][1] - P["y"][0] for P in adj if abs(P["y"][1] - y) < E]; N_ = [P["y"][1] - P["y"][0] for P in adj if abs(P["y"][0] - y) < E]
        lw, le, ls, lnn = max(W_ or [0]), max(E_ or [0]), max(S_ or [0]), max(N_ or [0]); b1c, b2c = cdim(cid, "x"), cdim(cid, "y")
        return ((dk / 2 * lw if lw else b1c / 2) + (dk / 2 * le if le else b1c / 2), (dk / 2 * ls if ls else b2c / 2) + (dk / 2 * lnn if lnn else b2c / 2)), (lw, le, ls, lnn)
    used = {c for P in pan for c in P["c"]}
    DROPS = {c: drop_dims(c)[0] for c in used} if head == "drop" else {}
    # ---------------- moments per panel and direction: DDM coefficients, or FEM (whole slab as one plate)
    ln_max = tmin = 0.0; mom = []
    for P in pan:
        for ax in ("x", "y"):
            if ax == "x": l1, l2 = P["x"][1] - P["x"][0], P["y"][1] - P["y"][0]; prev, nxt = nb(P, "W") is not None, nb(P, "E") is not None; ca, cb = P["c"][0], P["c"][1]
            else: l1, l2 = P["y"][1] - P["y"][0], P["x"][1] - P["x"][0]; prev, nxt = nb(P, "S") is not None, nb(P, "N") is not None; ca, cb = P["c"][0], P["c"][2]
            c1 = max(cdim(ca, ax), cdim(cb, ax)); ln = max(l1 - c1, 0.65 * l1); ln_max = max(ln_max, ln)
            M0 = wu * l2 * ln ** 2 / 8.0
            if prev and nxt: ka, kp, kb, ea, eb = 0.65, 0.35, 0.65, False, False
            elif prev and not nxt: ka, kp, kb, ea, eb = 0.70, 0.52, 0.26, False, True
            elif nxt and not prev: ka, kp, kb, ea, eb = 0.26, 0.52, 0.70, True, False
            else: ka, kp, kb, ea, eb = 0.26, 0.74, 0.26, True, True
            ext = not (prev and nxt)
            tmin = max(tmin, ln / ((33.0 if ext else 36.0) if head == "drop" else (30.0 if ext else 33.0)))
            wcs = min(l1, l2) / 2.0; wms = l2 - wcs
            rows = []
            for nm, k, extn, neg in (("−M ต้นช่วง", ka, ea, True), ("+M กลางช่วง", kp, False, False), ("−M ปลายช่วง", kb, eb, True)):
                Mt = k * M0; fcs = (1.0 if extn else 0.75) if neg else 0.60
                rows.append(dict(loc=nm, k=k, neg=neg, Mcs=Mt * fcs, Mms=Mt * (1 - fcs)))
            mom.append(dict(P=P, panel=P["id"], ax=ax, l1=l1, l2=l2, ln=ln, c1=c1, ca=ca, cb=cb, M0=M0, wcs=wcs, wms=wms, coef=(ka, kp, kb), rows=rows))
    fem = None
    if method == "fem":
        import flatfem as _FE
        fem = _FE.solve(pan, cols, cdim, DROPS, t, dt, head, wD, wL, mat, h=float(p.get("mesh", 0.30)))
        for m_ in mom:
            P, ax = m_["P"], m_["ax"]
            a0, a1 = (P["y"] if ax == "x" else P["x"]); b0_, b1_ = (P["x"] if ax == "x" else P["y"])
            hcs = min(m_["wcs"] / 2.0, (a1 - a0) / 2.0); bands = {"cs": [(a0, a0 + hcs), (a1 - hcs, a1)], "ms": [(a0 + hcs, a1 - hcs)]}
            fa, fb = cdim(m_["ca"], ax) / 2.0, cdim(m_["cb"], ax) / 2.0
            for k_, row in enumerate(m_["rows"]):
                for st in ("cs", "ms"):
                    tot = 0.0
                    for (s0, s1) in bands[st]:
                        if s1 - s0 < 1e-6: continue
                        if k_ == 0: tot += -fem["strip"](ax, b0_ + fa, s0, s1, +1, -1)
                        elif k_ == 2: tot += -fem["strip"](ax, b1_ - fb, s0, s1, -1, -1)
                        else: tot += fem["max_pos"](ax, b0_ + fa, b1_ - fb, s0, s1)
                    row["M" + st] = tot
                row["k"] = None
    # ---------------- shared edges: the top bars over a column line carry the larger moment of the two panels (per metre of strip)
    idx = {(m_["panel"], m_["ax"]): m_ for m_ in mom}
    for m_ in mom:
        Q = nb(m_["P"], "E" if m_["ax"] == "x" else "N")
        if Q is None: continue
        n_ = idx[(Q["id"], m_["ax"])]; ra, rb = m_["rows"][2], n_["rows"][0]
        for st, wa, wb in (("cs", m_["wcs"], n_["wcs"]), ("ms", m_["wms"], n_["wms"])):
            q = max(ra["M" + st] / max(wa, 1e-6), rb["M" + st] / max(wb, 1e-6))
            if ra["M" + st] < q * wa - 1e-6: ra["M" + st] = q * wa; ra["env"] = True
            if rb["M" + st] < q * wb - 1e-6: rb["M" + st] = q * wb; rb["env"] = True
    # ---------------- bars (12 per panel ; user sizes / spacings are checked, not changed)
    for m_ in mom:
        P, ax, wcs, wms = m_["P"], m_["ax"], m_["wcs"], m_["wms"]
        dfn = lambda db: t * 100 - mat["cover"] - db / 20.0 - (0 if ax == "x" else DB / 10.0)   # x bars outer layer
        rows = []
        for i_, r0 in enumerate(m_["rows"]):
            neg, Mcs, Mms = r0["neg"], r0["Mcs"], r0["Mms"]
            uc, um = UB.get("%s|%s|%d|cs" % (P["id"], ax, i_)) or {}, UB.get("%s|%s|%d|ms" % (P["id"], ax, i_)) or {}
            dbc, dbm = int(uc.get("db") or DB), int(um.get("db") or DB)
            dcs = dfn(dbc) + (dt * 100 if (neg and head == "drop") else 0.0); dms = dfn(dbm)
            bc = _bars(_as_req(Mcs, wcs * 100, dcs, mat), wcs * 100, t * 100, dbc, uc.get("s"))
            bm = _bars(_as_req(Mms, max(wms, 0.01) * 100, dms, mat), max(wms, 0.01) * 100, t * 100, dbm, um.get("s"))
            Mt = Mcs + Mms
            rows.append(dict(loc=r0["loc"], k=r0["k"], M=-Mt if neg else Mt, Mcs=Mcs, Mms=Mms, d_cs=dcs, d_ms=dms, cs=bc, ms=bm, top=neg, env=bool(r0.get("env")), ok=bc["ok"] and bm["ok"]))
        res.append(dict(panel=P["id"], ax=ax, l1=m_["l1"], l2=m_["l2"], ln=m_["ln"], c1=m_["c1"], M0=m_["M0"], wcs=wcs, wms=wms, coef=m_["coef"], rows=rows, ok=all(r_["ok"] for r_ in rows)))
    # ---------------- DDM limitations (ACI 318-19 8.10.2)
    dchk = []
    for ax, (pv, nx_) in (("x", ("W", "E")), ("y", ("S", "N"))):
        runs = []
        for P in pan:
            if nb(P, pv) is not None: continue
            n_, Q = 1, P
            while nb(Q, nx_) is not None: Q = nb(Q, nx_); n_ += 1
            runs.append(n_)
        mn = min(runs) if runs else 0
        dchk.append(dict(code="8.10.2.1", ok=mn >= 3, t="ช่วงต่อเนื่องทิศ %s อย่างน้อย 3 ช่วง (น้อยสุด %d ช่วง)" % (ax.upper(), mn)))
    rat = max(max(P["x"][1] - P["x"][0], P["y"][1] - P["y"][0]) / max(min(P["x"][1] - P["x"][0], P["y"][1] - P["y"][0]), 1e-6) for P in pan)
    dchk.append(dict(code="8.10.2.2", ok=rat <= 2.0 + 1e-6, t="สัดส่วนแผง ด้านยาว/ด้านสั้น ≤ 2 (มากสุด %.2f)" % rat))
    dif = 0.0
    for P in pan:
        for sd, a in (("E", "x"), ("N", "y")):
            Q = nb(P, sd)
            if Q is None: continue
            l_a, l_b = P[a][1] - P[a][0], Q[a][1] - Q[a][0]; dif = max(dif, abs(l_a - l_b) / max(l_a, l_b))
    dchk.append(dict(code="8.10.2.3", ok=dif <= 1 / 3.0 + 1e-6, t="ช่วงติดกันยาวต่างกัน ≤ 1/3 ของช่วงยาว (มากสุด %.0f%%)" % (dif * 100)))
    dchk.append(dict(code="8.10.2.4", ok=True, t="เสาเยื้องแนว ≤ 10%% ของช่วง (แผงสร้างจากเสาแนวเดียวกัน ±%.0f มม.)" % (E * 1000)))
    dchk.append(dict(code="8.10.2.6", ok=wL <= 2 * wD + 1e-6, t="LL ≤ 2·DL (%.0f ≤ %.0f กก./ตร.ม.)" % (wL, 2 * wD)))
    if method != "fem" and not all(c_["ok"] for c_ in dchk):
        notes.append("เงื่อนไขการใช้ DDM ไม่ครบ (ACI 8.10.2: %s) — ผลเป็นค่าประมาณ แนะนำเลือกวิธี FEM" % ", ".join(sorted(set(c_["code"] for c_ in dchk if not c_["ok"]))))
    # ---------------- columns: tributary area, drop panel, punching, transferred moment
    fc = mat["fc"]; sq = math.sqrt(fc); phv = mat["phi_v"]; qD, qL = kD * wD, kL * wL
    def section(c1, c2, d, kd):
        """critical section c1 (moment direction) × c2 cm ; returns b0, Jc, c, γv, αs, area cm2"""
        if kd == "interior":
            a, b = c1 + d, c2 + d; b0 = 2 * (a + b); Jc = d * a ** 3 / 6 + a * d ** 3 / 6 + d * b * a ** 2 / 2; cab = a / 2; als = 40
        elif kd == "edge":
            a, b = c1 + d / 2, c2 + d; Ac = (2 * a + b) * d; xb = a * a * d / Ac; b0 = 2 * a + b
            Jc = 2 * (d * a ** 3 / 12 + a * d ** 3 / 12 + a * d * (a / 2 - xb) ** 2) + b * d * xb ** 2; cab = max(xb, a - xb); als = 30
        else:
            a, b = c1 + d / 2, c2 + d / 2; Ac = (a + b) * d; xb = a * a * d / (2 * Ac); b0 = a + b
            Jc = d * a ** 3 / 12 + a * d ** 3 / 12 + a * d * (a / 2 - xb) ** 2 + b * d * xb ** 2; cab = max(xb, a - xb); als = 20
        return b0, Jc, cab, 1 - 1 / (1 + 2 / 3.0 * math.sqrt(a / b)), als, a * b
    vc = lambda b0, d, beta, als: min(0.53 * (1 + 2.0 / beta), 0.27 * (als * d / b0 + 2), 1.06) * sq
    for cid, (x, y) in cols.items():
        adj = [P for P in pan if cid in P["c"]]
        if not adj: continue
        A = sum((P["x"][1] - P["x"][0]) * (P["y"][1] - P["y"][0]) / 4.0 for P in adj)
        W_ = [P["x"][1] - P["x"][0] for P in adj if abs(P["x"][1] - x) < E]; E_ = [P["x"][1] - P["x"][0] for P in adj if abs(P["x"][0] - x) < E]
        S_ = [P["y"][1] - P["y"][0] for P in adj if abs(P["y"][1] - y) < E]; N_ = [P["y"][1] - P["y"][0] for P in adj if abs(P["y"][0] - y) < E]
        lw, le, ls, lnn = max(W_ or [0]), max(E_ or [0]), max(S_ or [0]), max(N_ or [0])
        kind = "interior" if len(adj) >= 3 else ("edge" if len(adj) == 2 else "corner")
        b1c, b2c = cdim(cid, "x"), cdim(cid, "y")
        (Dx, Dy), _l = drop_dims(cid)
        Wdrop = Dx * Dy * dt * g if head == "drop" else 0.0
        PD = wD * A + Wdrop; PL = wL * A
        FR = fem["reac"].get(cid) if fem else None
        if FR: PD, PL = FR["RD"], FR["RL"]
        dS = t * 100 - mat["cover"] - DB / 10.0; dD = dS + dt * 100                         # average of the two layers
        d1 = dD if head == "drop" else dS
        Mx = My = 0.0
        for ax in ("x", "y"):
            la, lb, l2 = (lw, le, (ls + lnn) / 2) if ax == "x" else (ls, lnn, (lw + le) / 2)
            c1 = b1c if ax == "x" else b2c
            if kind == "interior":
                lna, lnb = max(la - c1, 0.65 * la), max(lb - c1, 0.65 * lb)
                m = 0.07 * abs((qD + 0.5 * qL) * l2 * max(lna, lnb) ** 2 - qD * l2 * min(lna, lnb) ** 2)
            else:
                one = (la > 0) != (lb > 0); sp_ = max(la, lb); ln_ = max(sp_ - c1, 0.65 * sp_)
                m = 0.26 * (qD + qL) * (l2 if kind == "edge" else l2) * ln_ ** 2 / 8.0 if one else 0.0
            if ax == "x": Mx = m
            else: My = m
        if FR: Mx, My = FR["Mx"], FR["My"]
        chk = []
        for ax, Mu_ in (("x", Mx), ("y", My)):
            c1, c2 = (b1c, b2c) if ax == "x" else (b2c, b1c)
            b0, Jc, cab, gv, als, Acr = section(c1 * 100, c2 * 100, d1, kind)
            Vu = (FR["Ru"] if FR else (qD + qL) * A + kD * Wdrop) - (qD + qL) * Acr / 1e4
            v = Vu / (b0 * d1) + gv * Mu_ * 100 * cab / Jc
            beta = max(c1, c2) / max(min(c1, c2), 1e-6); pvc = phv * vc(b0, d1, beta, als)
            chk.append(dict(where="ขอบเสา" + (" (หัวเสาบาน %.2f ม.)" % cap if head == "cap" else ""), ax=ax, b0=b0, d=d1, Vu=Vu, Mu=Mu_, gv=gv, v=v, phivc=pvc, ok=v <= pvc + 1e-9))
        if head == "drop":
            b0, Jc, cab, gv, als, Acr = section(Dx * 100, Dy * 100, dS, kind)
            Vu = (FR["Ru"] - kD * Wdrop if FR else (qD + qL) * A) - (qD + qL) * Acr / 1e4
            v = Vu / (b0 * dS); beta = max(Dx, Dy) / min(Dx, Dy); pvc = phv * vc(b0, dS, beta, als)
            chk.append(dict(where="ขอบแป้นหัวเสา (drop panel)", ax="-", b0=b0, d=dS, Vu=Vu, Mu=0.0, gv=0.0, v=v, phivc=pvc, ok=v <= pvc + 1e-9))
        pc[cid] = dict(kind=kind, A=A, PD=PD, PL=PL, Wdrop=Wdrop, drop=(Dx, Dy) if head == "drop" else None, Mx=Mx, My=My, checks=chk,
                       ratio=max(c_["v"] / c_["phivc"] for c_ in chk), ok=all(c_["ok"] for c_ in chk), x=x, y=y)
    t_ok = t + 1e-9 >= max(tmin, 0.10 if head == "drop" else 0.125)
    if not t_ok: notes.append("ความหนาน้อยกว่าค่าต่ำสุดตาม ACI ตาราง 8.3.1.1 (ln/%.0f = %.3f ม.)" % (ln_max / max(tmin, 1e-9), tmin))
    # ---------------- quantities (concrete / formwork / DB12)
    area = sum((P["x"][1] - P["x"][0]) * (P["y"][1] - P["y"][0]) for P in pan)
    per = 0.0
    for P in pan:
        for sd in ("W", "E"):
            if nb(P, sd) is None: per += P["y"][1] - P["y"][0]
        for sd in ("S", "N"):
            if nb(P, sd) is None: per += P["x"][1] - P["x"][0]
    e = 0.15                                                                          # slab edge beyond the outer column lines
    area_g = area + per * e + 4 * e * e
    vdrop = sum(c["drop"][0] * c["drop"][1] * dt for c in pc.values() if c["drop"])
    conc = area_g * t + vdrop
    form = area_g + per * t + sum(2 * (c["drop"][0] + c["drop"][1]) * dt for c in pc.values() if c["drop"])
    wbar = 0.0; wby = {}
    for r_ in res:
        l1, ln = r_["l1"], r_["ln"]
        for k_, row in enumerate(r_["rows"]):
            for strip, w_ in (("cs", r_["wcs"]), ("ms", r_["wms"])):
                n = math.ceil(w_ / row[strip]["s"]) if w_ > 0 else 0
                L = (l1 + 0.30) if k_ == 1 else (0.30 * ln + (0.15 if row["k"] == 0.26 else 0.30 * ln / 2))     # bottom full span ; top 0.30 ln from the support (shared halves)
                kg = n * L * BAR_W(row[strip]["db"]); wbar += kg; wby[row[strip]["db"]] = wby.get(row[strip]["db"], 0.0) + kg
    qto = dict(area=area_g, per=per, conc=conc, form=form, steel=wbar, vdrop=vdrop, steel_by={int(k): v for k, v in sorted(wby.items())})
    ok = all(r_["ok"] for r_ in res) and all(c["ok"] for c in pc.values()) and t_ok
    femo = None
    if fem:
        lim = ln_max / 240.0; wlt = fem["wmax"] * 3.0                     # long-term ≈ immediate × (1 + λΔ = 2), gross section
        femo = dict(n_el=fem["n_el"], n_node=fem["n_node"], h=fem["h"], patterns=fem["patterns"], wmax=fem["wmax"], wD=fem["wD"], wlt=wlt, lim=lim, defl_ok=wlt <= lim + 1e-9, mesh=fem["mesh"])
        if wlt > lim: notes.append("การแอ่นตัวระยะยาวโดยประมาณ %.1f มม. > ln/240 = %.1f มม. (FEM, หน้าตัดเต็ม × 3) — ควรเพิ่มความหนาหรือใส่แป้นหัวเสา" % (wlt * 1000, lim * 1000))
    return dict(ok=ok, method=method, fem=femo, ddm_checks=dchk, t=t, drop_t=dt, head=head, drop_k=dk, cap=cap, LL=LL, SDL=SDL, wD=wD, wL=wL, wu=wu,                 panels=[dict(id=P["id"], x=P["x"], y=P["y"], cols=P["c"]) for P in pan], ddm=res, cols=pc, col_P={c: (v["PD"], v["PL"]) for c, v in pc.items()},
                col_M={c: (v["Mx"], v["My"]) for c, v in pc.items()}, tmin=tmin, ln_max=ln_max, t_ok=t_ok, notes=notes, qto=qto)


def _panels(cols):
    """rectangles of 4 columns: from each column the nearest column to the right on the same row (±0.03) and above on the same line,
    with a column at the far corner and no column strictly inside → panels (no overlaps)"""
    E = 0.03; it = list(cols.items()); out = []
    for cid, (x, y) in it:
        rx = [(x2, c2) for c2, (x2, y2) in it if abs(y2 - y) <= E and x2 > x + E]
        uy = [(y2, c2) for c2, (x2, y2) in it if abs(x2 - x) <= E and y2 > y + E]
        if not rx or not uy: continue
        x1, cr = min(rx); y1, cu = min(uy)
        cc = [c2 for c2, (x2, y2) in it if abs(x2 - x1) <= E and abs(y2 - y1) <= E]
        if not cc: continue
        if any(x + E < x2 < x1 - E and y + E < y2 < y1 - E for c2, (x2, y2) in it): continue
        out.append(dict(id="FP%d" % (len(out) + 1), x=(x, x1), y=(y, y1), c=[cid, cr, cu, cc[0]]))
    return out
