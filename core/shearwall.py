# -*- coding: utf-8 -*-
"""RC structural walls (shear walls) and lift cores — ACI 318-19 chapter 11 (ordinary walls) / 18.10 (special structural walls), units kg, cm, ksc.
Walls are lateral-force elements only: they take their stiffness share of the storey shears (engine.lat_share) and their own weight (+ a load at the top) ;
the gravity beams stay on the columns. A lift core is cut into rectangular legs (the door side split in two), each leg designed in its own plane.
JS twins in viewer_tpl.html: swLegsJ (legs), swIeqJ (stiffness)."""
import math

BA = {9: 0.636, 10: 0.785, 12: 1.131, 16: 2.011, 20: 3.142, 25: 4.909}
SPACINGS = (30.0, 25.0, 20.0, 15.0, 12.5, 10.0)


def legs_of(w):
    """wall record → legs [dict(id, wall, x1, y1, x2, y2, t, orient, lw)] (plan m, t cm) ; legs run along x or y.
    kind "wall": p1 → p2 (snapped to the nearer axis) ; kind "core": inner clear size Lx × Ly (m) about (cx, cy), wall t (cm),
    door on side N / S / E / W (+y / −y / +x / −x) of width door (m), "" = closed box"""
    t = float(w.get("t", 20)); tm = t / 100.0; out = []
    if w.get("kind") == "core":
        cx, cy, Lx, Ly = float(w["cx"]), float(w["cy"]), float(w["Lx"]), float(w["Ly"]); dr = (w.get("door") or "").upper(); dw = float(w.get("door_w", 0) or 0)
        yN, yS, xE, xW = cy + Ly / 2 + tm / 2, cy - Ly / 2 - tm / 2, cx + Lx / 2 + tm / 2, cx - Lx / 2 - tm / 2
        sides = {"N": ("x", yN, xW - tm / 2, xE + tm / 2), "S": ("x", yS, xW - tm / 2, xE + tm / 2),     # flanges full length (corners), webs between them
                 "E": ("y", xE, yS + tm / 2, yN - tm / 2), "W": ("y", xW, yS + tm / 2, yN - tm / 2)}
        for sd, (o, f, a, b) in sides.items():
            segs = [(a, b)]
            if sd == dr and dw > 0:
                m_ = (a + b) / 2; segs = [(a, m_ - dw / 2), (m_ + dw / 2, b)]
            for k, (p, q) in enumerate(segs):
                if q - p < 0.15: continue
                lid = "%s-%s%s" % (w["id"], sd, ("" if len(segs) == 1 else str(k + 1)))
                out.append(dict(id=lid, wall=w["id"], orient=o, x1=p if o == "x" else f, y1=f if o == "x" else p, x2=q if o == "x" else f, y2=f if o == "x" else q, t=t, lw=q - p, **_hgt(w)))
        return out
    (x1, y1), (x2, y2) = w["p1"], w["p2"]
    o = "x" if abs(x2 - x1) >= abs(y2 - y1) else "y"
    if o == "x": y2 = y1 = (y1 + y2) / 2; x1, x2 = sorted((x1, x2))
    else: x2 = x1 = (x1 + x2) / 2; y1, y2 = sorted((y1, y2))
    lw = (x2 - x1) if o == "x" else (y2 - y1)
    return [dict(id=w["id"], wall=w["id"], orient=o, x1=x1, y1=y1, x2=x2, y2=y2, t=t, lw=lw, **_hgt(w))] if lw >= 0.15 else []


def _hgt(w):
    """height of a wall / core: top = the level it stops at (None = the top of the building), ext = m above that level (lift overrun) ;
    rb = the user's bars for the wall (model page: curt, dbh, sh, dbv, sv, nb, dbb — any subset, the rest designed)"""
    try: top = int(w["top"]) if w.get("top") not in (None, "", 0) else None
    except (TypeError, ValueError): top = None
    rb = {k: v for k, v in (w.get("rb") or {}).items() if v not in (None, "", 0)}
    return dict(top=top, ext=max(0.0, float(w.get("ext") or 0.0)), rb=rb)


def lift_roof(w):
    """lift-roof slab of a core (w["roof"] = {on, t cm}) : plan box over the shaft + walls (m) and thickness (m), else None"""
    r = w.get("roof") or {}
    if w.get("kind") != "core" or not r.get("on"): return None
    tm = float(w.get("t", 20)) / 100.0; cx, cy, Lx, Ly = float(w["cx"]), float(w["cy"]), float(w["Lx"]), float(w["Ly"])
    fx = {k: float(r[k]) for k in ("db", "s", "tdb", "ts") if r.get(k) not in (None, "", 0)}       # the user's bars (model page) — checked, not changed
    return dict(x=[cx - Lx / 2 - tm, cx + Lx / 2 + tm], y=[cy - Ly / 2 - tm, cy + Ly / 2 + tm], t=float(r.get("t", 15)) / 100.0, LL=float(r.get("LL", 100)),
                P=float(r.get("P") or 0.0), fix=fx, user_t=bool(r.get("t")), Lx=Lx, Ly=Ly)


def roof_design(r, fc, fy, gamma=2400.0, finish=50.0, cover=2.5, tw=0.20):
    """lift-roof slab: two-way slab on the 4 core walls (clear spans Lx ≤ Ly) — bottom mesh: Rankine-Grashof strips simply supported
    (wx = w·Ly⁴/(Lx⁴+Ly⁴), M = w·L²/8) + the lifting hook P at mid-span spread over b_e = Lx/2 + 0.30 m ; top bars at the walls (monolithic edges):
    M = w·L²/24, ≥ 0.0018bt, run L/4 from the wall face ; t ≥ ACI 8.3.1.2 (stiff edge beams) ln(0.8 + fy/14000)/(36 + 9β) ≥ 9 cm ; shear at the wall face"""
    fx = r.get("fix") or {}; t = r["t"]; Lx, Ly = sorted((r.get("Lx") or 1.5, r.get("Ly") or 1.5)); beta = Ly / max(Lx, 1e-6)
    fy_psi = fy * 14.223; tmin = max(0.09, Ly * (0.8 + fy_psi / 200000.0) / (36 + 9 * beta))       # ln·(0.8 + fy/200,000 psi)/(36 + 9β)
    wD = t * gamma + finish; wL = r.get("LL", 100.0); wu = 1.4 * wD + 1.7 * wL; Pu = 1.7 * float(r.get("P") or 0.0)
    kx = Ly ** 4 / (Lx ** 4 + Ly ** 4); ky = 1 - kx; be = Lx / 2 + 0.30
    Mx = kx * wu * Lx ** 2 / 8 + Pu * Lx / 4 / be * kx * 2 / (1 + kx); My = ky * wu * Ly ** 2 / 8 + Pu * Ly / 4 / max(Ly / 2 + 0.30, 0.3) * ky * 2 / (1 + ky)
    Mt = max(kx * wu * Lx ** 2, ky * wu * Ly ** 2) / 24.0
    d = t * 100 - cover - 0.6; Asmin = 0.0018 * 100 * t * 100; smax = min(2 * t * 100, 45.0)      # two-way slab: s ≤ 2h (ACI 8.7.2.2)
    def As_of(M):
        Rn = M * 100 / (0.9 * 100 * d * d); rho = 0.85 * fc / fy * (1 - math.sqrt(max(0.0, 1 - 2 * Rn / (0.85 * fc)))); return max(rho * 100 * d, Asmin)
    def bars(As, dbk, sk, dflt):
        db = int(fx.get(dbk) or dflt); s = fx.get(sk)
        if not s:
            for s_ in (30, 25, 20, 15, 12.5, 10):
                if s_ <= smax + 1e-9 and BA[db] * 100 / s_ >= As - 1e-9: s = s_; break
            else: s = 10.0
        return db, float(s), BA[db] * 100 / float(s)
    Asb = As_of(max(Mx, My)); db, s, Asb_p = bars(Asb, "db", "s", 12 if t <= 0.15 else 12)
    Ast = As_of(Mt); tdb, ts, Ast_p = bars(Ast, "tdb", "ts", 12)
    Vu = wu * Lx / 2 + Pu / 2; phiVc = 0.85 * 0.53 * math.sqrt(fc) * 100 * d
    chk = [("ความหนา t = %.0f ≥ %.1f ซม. (ACI 8.3.1.2 — ขอบเป็นผนัง)" % (t * 100, tmin * 100), t >= tmin - 1e-6),
           ("เหล็กล่าง DB%d @%.1f = %.2f ≥ As %.2f ตร.ซม./ม. (Mu %.0f กก.-ม./ม.)" % (db, s, Asb_p, Asb, max(Mx, My)), Asb_p >= Asb - 1e-6),
           ("ระยะเหล็กล่าง %.1f ≤ %.1f ซม." % (s, smax), s <= smax + 1e-6),
           ("เหล็กบนที่ขอบผนัง DB%d @%.1f = %.2f ≥ As %.2f ตร.ซม./ม. (Mu− %.0f)" % (tdb, ts, Ast_p, Ast, Mt), Ast_p >= Ast - 1e-6),
           ("ระยะเหล็กบน %.1f ≤ %.1f ซม." % (ts, smax), ts <= smax + 1e-6),
           ("แรงเฉือนที่ขอบผนัง Vu %.0f ≤ φVc %.0f กก./ม." % (Vu, phiVc), Vu <= phiVc + 1e-6)]
    return dict(tmin=tmin, wu=wu, Pu=Pu, Mx=Mx, My=My, Mt=Mt, d=d, db=db, s=s, As_b=Asb, As_b_prov=Asb_p, tdb=tdb, ts=ts, As_t=Ast, As_t_prov=Ast_p, Ltop=Lx / 4,
                Vu=Vu, phiVc=phiVc, chk=chk, ok=all(c[1] for c in chk), user=bool(fx),
                warn=None if Pu > 0 else "ยังไม่ได้ระบุน้ำหนักห่วงยก (hook) ใต้พื้นหลังคาลิฟต์ — ขอค่าจากผู้ผลิตลิฟต์ (ลิฟต์โดยสารทั่วไปราว 2,000–3,000 กก.) แล้วใส่ในหน้าต่างหลังคาลิฟต์")


def k_inplane(lw_cm, t_cm, H_cm, Ec):
    """lateral stiffness (kg/cm) of a cantilever wall at its top: flexure 0.70Ig + shear (G = Ec/2.4, A·5/6)"""
    I = 0.70 * t_cm * lw_cm ** 3 / 12.0; A = t_cm * lw_cm
    return 1.0 / (H_cm ** 3 / (3 * Ec * I) + 1.2 * H_cm / (Ec / 2.4 * A))


def I_eq(lw_cm, t_cm, H_cm, nst, h_cm, Ec):
    """the wall as a column in engine.lat_share (stiffness index = b·h³ with storey springs 12·Ec·0.7·I/h³, N storeys in series):
    N·k_wall = 12·Ec·0.7·(I_eq/12)/h³ → I_eq = N·k_wall·h³/(0.7·Ec)"""
    return nst * k_inplane(lw_cm, t_cm, H_cm, Ec) * h_cm ** 3 / (0.7 * Ec)


def beta1(fc):
    return max(0.65, min(0.85, 0.85 - 0.05 * (fc - 280.0) / 70.0))


def bars_of(lw, t, cover, curt, dbv, sv, nb, dbb):
    """vertical bars [(x from the left end cm, area cm2)] : nb boundary bars at each end (rows of 2 at 10 cm, first at cover + 1.6), web bars at sv"""
    out = []; x0 = cover + 1.6 + dbb / 20.0; rows = max(1, nb // 2) if curt == 2 or nb >= 2 else 1; per = nb / rows
    ends = [x0 + 10.0 * i for i in range(rows)]
    for x in ends: out += [(x, per * BA[dbb]), (lw - x, per * BA[dbb])]
    a, b = ends[-1] + sv, lw - ends[-1] - sv * 0.5
    x = a
    while x < b + 1e-6:
        out.append((x, curt * BA[dbv])); x += sv
    return out


def pm_curve(lw, t, bars, fc, fy, Es=2.04e6):
    """φPn–φMn points (kg, kg-m) of a rectangular wall section lw × t (cm) about its centre, c from 0.02lw to 1.5lw ;
    φ 0.65–0.90 by the extreme tension strain (ACI 21.2.2) ; φPn ≤ 0.80φP0"""
    b1 = beta1(fc); ey = fy / Es; Ag = lw * t; As = sum(a for _, a in bars)
    P0 = 0.85 * fc * (Ag - As) + fy * As; Pmax = 0.80 * 0.65 * P0
    pts = []
    for i in range(1, 161):
        c = lw * (0.01 + 1.6 * i / 160.0); a = min(b1 * c, lw)
        Cc = 0.85 * fc * a * t; Mc = Cc * (lw / 2 - a / 2)
        P, M = Cc, Mc; et = 0.0
        for (x, A) in bars:
            es = 0.003 * (c - x) / c; fs = max(-fy, min(fy, Es * es))
            if x < a: fs -= 0.85 * fc                       # displaced concrete
            P += fs * A; M += fs * A * (lw / 2 - x)
            et = max(et, -es)
        phi = 0.65 if et <= ey else (0.90 if et >= ey + 0.003 else 0.65 + 0.25 * (et - ey) / 0.003)
        pts.append((c, min(phi * P, Pmax), phi * M / 100.0, phi))
    # pure tension end
    pts.append((0.0, -0.9 * fy * As, 0.0, 0.9))
    return sorted(pts, key=lambda p: p[1]), Pmax


def phiMn_at(curve, Pu):
    """φMn (kg-m) and c (cm) of the curve at φPn = Pu (linear between points) ; (0, None) when Pu is outside"""
    best = (0.0, None)
    for (c1, p1, m1, _f1), (c2, p2, m2, _f2) in zip(curve[:-1], curve[1:]):
        if (p1 - Pu) * (p2 - Pu) <= 0 and abs(p2 - p1) > 1e-9:
            r = (Pu - p1) / (p2 - p1); m = m1 + r * (m2 - m1)
            if m > best[0]: best = (m, c1 + r * (c2 - c1))
    return best


def design_leg(leg, F, mat, special, nst, hw_m, Pd_top=0.0, Pl_top=0.0, combos=()):
    """leg: legs_of item ; F: dict(VE (kg, in-plane base shear, service-level seismic), ME (kg-m), VW, MW) ;
    mat: fc, fy, fyt, cover, gamma ; combos: [(aD, aL, aE or aW, name, kind 'E' / 'W')] ; returns the design (bars, checks, ok)"""
    fc, fy, fyt, cov = mat["fc"], mat["fy"], mat["fyt"], mat["cover"]
    lw, t = leg["lw"] * 100.0, float(leg["t"]); Acv = lw * t; hw = hw_m * 100.0; r_ = hw / lw
    PD = t / 100.0 * leg["lw"] * hw_m * mat["gamma"] + Pd_top; PL = Pl_top
    ac = 0.80 if r_ <= 1.5 else (0.53 if r_ >= 2.0 else 0.80 + (r_ - 1.5) / 0.5 * (0.53 - 0.80))
    cases = []
    for (aD, aL, aX, nm, kd) in combos:
        V, M = (F["VE"], F["ME"]) if kd == "E" else (F["VW"], F["MW"])
        N = float(F.get("NE" if kd == "E" else "NW", 0.0) or 0.0)          # axial of the leg from the lateral load (3D frame: core flange action / overturning)
        if V <= 0 and M <= 0: continue
        for sN in ((1, -1) if N > 0 else (0,)):
            cases.append(dict(nm=nm + ("" if not sN else (" (N+)" if sN > 0 else " (N−)")), kind=kd, Pu=aD * PD + aL * PL + sN * aX * N, Vu=aX * V, Mu=aX * M))
    if not cases: cases = [dict(nm="1.4D", kind="-", Pu=1.4 * PD, Vu=0.0, Mu=0.0)]
    Vu = max(c["Vu"] for c in cases); VuE = max([c["Vu"] for c in cases if c["kind"] == "E"] or [0.0])
    # special walls (18.10.3.3): Ve = Ωv·ωv·VuE ≤ 3VuE, Ωv = 1.5 (hw/lw > 1.5), ωv = 0.9 + ns/10 (hw/lw ≥ 2, ns ≤ 6)
    Om = (1.5 if r_ > 1.5 else 1.0) if special else 1.0
    om = (0.9 + min(nst, 6) / 10.0) if (special and r_ >= 2.0) else 1.0
    Ve = max(Vu, min(Om * om * VuE, 3.0 * VuE)) if special else Vu
    rb = leg.get("rb") or {}                                       # user bars (model page) — fixed, then checked (NG reported, not changed)
    curt = 2 if (t >= 25 or (special and (Ve > 0.53 * math.sqrt(fc) * Acv or r_ >= 2.0))) else 1
    if rb.get("curt") in (1, 2, "1", "2"): curt = int(rb["curt"])
    low = Ve <= 0.5 * 0.75 * ac * math.sqrt(fc) * Acv
    rt_min = 0.0025 if (special or not low) else 0.0020
    rl_min = 0.0025 if special else (0.0012 if low else max(0.0025, 0.0025 + 0.5 * (2.5 - r_) * (rt_min - 0.0025)))
    smax = min(3 * t, 45.0) if not special else 45.0
    Vmax = 2.65 * math.sqrt(fc) * Acv
    # horizontal bars: smallest weight meeting ρt,min and φVn ≥ Ve
    hor = None; _uh = bool(rb.get("dbh")) or bool(rb.get("sh"))
    for dbh in ((int(rb["dbh"]),) if rb.get("dbh") else (9, 12, 16)):
        for s in ((float(rb["sh"]),) if rb.get("sh") else SPACINGS):
            if s > smax + 1e-9 and not rb.get("sh"): continue
            rt = curt * BA[dbh] / (t * s)
            if rt < rt_min - 1e-12 and not _uh: continue
            phiVn = 0.75 * min(Acv * (ac * math.sqrt(fc) + rt * (fyt if dbh == 9 else fy)), Vmax)
            if phiVn >= Ve - 1e-6:
                w_ = curt * BA[dbh] / s
                if hor is None or w_ < hor["w"] - 1e-12: hor = dict(db=dbh, s=s, rt=rt, phiVn=phiVn, w=w_)
    if hor is None and _uh:                                       # the user's set does not carry Ve: kept as given, the check reports it
        dbh = int(rb.get("dbh") or 12); s = float(rb.get("sh") or 20.0); rt = curt * BA[dbh] / (t * s)
        hor = dict(db=dbh, s=s, rt=rt, phiVn=0.75 * min(Acv * (ac * math.sqrt(fc) + rt * (fyt if dbh == 9 else fy)), Vmax), w=curt * BA[dbh] / s)
    if hor is None:
        s = max(x for x in SPACINGS if x <= smax); rt = curt * BA[16] / (t * s)
        hor = dict(db=16, s=10.0, rt=curt * BA[16] / (t * 10.0), phiVn=0.75 * min(Acv * (ac * math.sqrt(fc) + curt * BA[16] / (t * 10.0) * fy), Vmax), w=0)
    # vertical web bars + boundary bars: lightest set with φMn(Pu) ≥ Mu for every case and Pu ≤ φPn,max
    ver = None; bopts = [(2, 12), (2, 16), (4, 16), (4, 20), (6, 20), (8, 20), (6, 25), (8, 25), (10, 25), (12, 25)]
    _uv = any(rb.get(k) for k in ("dbv", "sv", "nb", "dbb"))
    if rb.get("nb") and rb.get("dbb"): bopts = [(int(rb["nb"]), int(rb["dbb"]))]
    elif rb.get("nb"): bopts = [(int(rb["nb"]), d_) for d_ in (12, 16, 20, 25)]
    elif rb.get("dbb"): bopts = [(n_, int(rb["dbb"])) for n_ in (2, 4, 6, 8, 10, 12)]
    for dbv in ((int(rb["dbv"]),) if rb.get("dbv") else (12, 16)):
        for s in ((float(rb["sv"]),) if rb.get("sv") else SPACINGS):
            if s > smax + 1e-9 and not rb.get("sv"): continue
            rl = curt * BA[dbv] / (t * s)
            if rl < rl_min - 1e-12 and not _uv: continue
            for nb, dbb in bopts:
                if curt == 1 and nb > 2 and nb % 2: continue
                if nb * BA[dbb] < float(leg.get("Ab_min", 0) or 0) - 1e-9: continue     # end replacing an absorbed column: bars ≥ the column's
                bars = bars_of(lw, t, cov, curt, dbv, s, nb, dbb); cur, Pmax = pm_curve(lw, t, bars, fc, fy)
                res = [(c, phiMn_at(cur, c["Pu"])) for c in cases]
                if all(c["Pu"] <= Pmax and m >= c["Mu"] - 1e-6 for c, (m, _cc) in res):
                    w_ = sum(a for _, a in bars)
                    if ver is None or w_ < ver["As"] - 1e-9: ver = dict(db=dbv, s=s, rl=rl, nb=nb, dbb=dbb, bars=bars, curve=cur, Pmax=Pmax, res=res, As=w_)
                    break
    ok_pm = ver is not None
    if ver is None and _uv:             # the user's set: kept as given (lightest boundary option if only the web bars were given), the checks report it
        dbv, s = int(rb.get("dbv") or 12), float(rb.get("sv") or 20.0); nb, dbb = (int(rb.get("nb") or bopts[0][0]), int(rb.get("dbb") or bopts[0][1]))
        bars = bars_of(lw, t, cov, curt, dbv, s, nb, dbb); cur, Pmax = pm_curve(lw, t, bars, fc, fy)
        ver = dict(db=dbv, s=s, rl=curt * BA[dbv] / (t * s), nb=nb, dbb=dbb, bars=bars, curve=cur, Pmax=Pmax, res=[(c, phiMn_at(cur, c["Pu"])) for c in cases], As=sum(a for _, a in bars))
    if ver is None:                     # none found: report the heaviest set
        dbv, s, nb, dbb = 16, 10.0, 12, 25; bars = bars_of(lw, t, cov, curt, dbv, s, nb, dbb); cur, Pmax = pm_curve(lw, t, bars, fc, fy)
        ver = dict(db=dbv, s=s, rl=curt * BA[dbv] / (t * s), nb=nb, dbb=dbb, bars=bars, curve=cur, Pmax=Pmax, res=[(c, phiMn_at(cur, c["Pu"])) for c in cases], As=sum(a for _, a in bars))
    if _uv: ok_pm = all(c["Pu"] <= ver["Pmax"] and m >= c["Mu"] - 1e-6 for c, (m, _cc) in ver["res"])
    gov = max(ver["res"], key=lambda q: q[0]["Mu"] / max(q[1][0], 1e-6))
    ratio_pm = max(q[0]["Mu"] / max(q[1][0], 1e-6) for q in ver["res"]) if any(q[0]["Mu"] > 0 for q in ver["res"]) else max(q[0]["Pu"] / ver["Pmax"] for q in ver["res"])
    # boundary elements (special walls, 18.10.6.3 stress method): σ = Pu/Ag + Mu/S > 0.2f'c → confined boundary, length ≥ max(c − 0.1lw, c/2)
    sig = max(c["Pu"] / Acv + c["Mu"] * 100.0 / (t * lw ** 2 / 6.0) for c in cases)
    cgov = gov[1][1] or 0.0
    be = None
    if special and sig > 0.2 * fc:
        Lbe = max(cgov - 0.1 * lw, cgov / 2.0, 30.0); hd = 12 if ver["dbb"] >= 20 else 9
        s_be = min(t / 3.0, 6 * ver["dbb"] / 10.0, 15.0); s_be = max(5.0, math.floor(s_be / 2.5) * 2.5); bc = t - 2 * cov
        Ash_req = 0.09 * s_be * bc * fc / fyt; legs = max(2, math.ceil(Ash_req / BA[hd] - 1e-9))
        be = dict(L=Lbe, db=hd, s=s_be, legs=legs, Ash=legs * BA[hd], Ash_req=Ash_req, sig=sig)
    chk = [("ความหนา t ≥ 15 ซม.%s" % (" (ผนังพิเศษแนะนำ ≥ 20)" if special else ""), t >= (20 if special else 15) - 1e-9, "t %.0f ซม." % t),
           ("เหล็กนอน ρt ≥ %.4f, s ≤ %.0f ซม." % (rt_min, smax), hor["rt"] >= rt_min - 1e-12 and hor["s"] <= smax + 1e-9, "%s%d @%.1f ซม. %s ρt %.4f" % ("RB" if hor["db"] == 9 else "DB", hor["db"], hor["s"], "2 แผง" if curt == 2 else "1 แผง", hor["rt"])),
           ("เหล็กตั้ง ρl ≥ %.4f" % rl_min, ver["rl"] >= rl_min - 1e-12, "DB%d @%.1f ซม. ρl %.4f + ขอบผนัง %d-DB%d ต่อปลาย" % (ver["db"], ver["s"], ver["rl"], ver["nb"], ver["dbb"])),
           ("แรงเฉือน φVn = 0.75·Acv(αc√f'c + ρt·fy) ≥ %s" % ("Ve = Ωv·ωv·Vu" if special else "Vu"), hor["phiVn"] >= Ve - 1e-6, "Ve %.0f ≤ φVn %.0f กก. (αc %.2f, hw/lw %.2f)" % (Ve, hor["phiVn"], ac, r_)),
           ("แรงอัด + ดัด (P-M ในระนาบผนัง)", ok_pm, "%s: Pu %.0f กก., Mu %.0f ≤ φMn %.0f กก.-ม." % (gov[0]["nm"], gov[0]["Pu"], gov[0]["Mu"], gov[1][0]))]
    if leg.get("Ab_min"): chk.append(("ขอบผนังแทนเสา %s: เหล็กขอบ ≥ เหล็กเสาเดิม" % ", ".join(leg.get("abs_cols") or []), ver["nb"] * BA[ver["dbb"]] >= leg["Ab_min"] - 1e-9,
                                      "%d-DB%d = %.2f ≥ %.2f ตร.ซม. (ρ 1%% ของหน้าตัดเสาเดิม)" % (ver["nb"], ver["dbb"], ver["nb"] * BA[ver["dbb"]], leg["Ab_min"])))
    if special: chk.append(("ขอบผนังพิเศษ (18.10.6.3: σ > 0.2f'c)", True, ("ต้องมี: ยาว %.0f ซม. ปลอก %s%d %d ขา @%.1f ซม. (Ash %.2f ≥ %.2f ตร.ซม.)" % (be["L"], "RB" if be["db"] == 9 else "DB", be["db"], be["legs"], be["s"], be["Ash"], be["Ash_req"])) if be else "ไม่ต้อง (σ %.1f ≤ 0.2f'c = %.1f ksc) — ใช้ปลอกขอบตาม 18.10.6.5" % (sig, 0.2 * fc)))
    return dict(leg=leg, lw=lw, t=t, hw=hw, PD=PD, PL=PL, cases=cases, Vu=Vu, Ve=Ve, Om=Om, om=om, ac=ac, curt=curt, special=special, low=low, rt_min=rt_min, rl_min=rl_min, smax=smax,
                hor=hor, ver={k: v for k, v in ver.items() if k not in ("curve",)}, curve=[(p[1], p[2]) for p in ver["curve"]], gov=dict(case=gov[0], phiMn=gov[1][0], c=gov[1][1]),
                ratio=max(ratio_pm, Ve / max(hor["phiVn"], 1e-6)), sig=sig, be=be, checks=chk, ok=all(c[1] for c in chk), user=bool(rb))


# ---------------------------------------------------------------- lift core / walls of one record acting as ONE section (box, or C with a door side)
#   par.core_box = true : the core's vertical bars are designed for the core's total overturning moment about each axis (the webs parallel
#   to the force + the flanges across it, ACI 318-19 18.10.5.2 / R11.2.4 — the legs of a monolithic core work together) ; the shear stays
#   with the webs parallel to the force (leg by leg, design_leg). The 3D frame already joins the legs at the corners (rigid arms), so the
#   stiffness / force distribution does not change — only the strength design of the vertical bars.
def core_fibres(legs, bars_by_leg, du=2.0):
    """concrete strips [(x, y, A cm2)] and bars [(x, y, A)] of the legs (plan m → cm) ; bars_by_leg {leg id: bars_of list (x from the leg's start)}"""
    conc, bars = [], []
    for g in legs:
        t = float(g["t"]); lw = g["lw"] * 100.0; n = max(1, int(math.ceil(lw / du))); d = lw / n
        x0, y0 = g["x1"] * 100.0, g["y1"] * 100.0; ux, uy = (1.0, 0.0) if g["orient"] == "x" else (0.0, 1.0)
        if g["orient"] == "x": x0 = min(g["x1"], g["x2"]) * 100.0
        else: y0 = min(g["y1"], g["y2"]) * 100.0
        nt = max(1, int(math.ceil(t / du))); dt = t / nt; vx, vy = -uy, ux          # across the thickness too (a flange bends about its own weak axis inside the core)
        for i in range(n):
            for j in range(nt):
                s_ = (i + 0.5) * d; w_ = -t / 2 + (j + 0.5) * dt
                conc.append((x0 + ux * s_ + vx * w_, y0 + uy * s_ + vy * w_, d * dt))
        for (s_, A) in bars_by_leg.get(g["id"], []):
            bars.append((x0 + ux * s_, y0 + uy * s_, A))
    return conc, bars


def core_pm(conc, bars, axis, fc, fy, Es=2.04e6, n=140):
    """φPn–φMn curve (kg, kg-m) of the core section bending with the force along `axis` ("x": strain varies with x, moment about the
    y axis through the gross centroid) for compression on the + side (sense +1) and on the − side (sense −1) ; returns {+1: curve, −1: curve}, Pmax"""
    b1 = beta1(fc); ey = fy / Es; k = 0 if axis == "x" else 1
    Ag = sum(a for *_, a in conc); As = sum(a for *_, a in bars); u0 = sum(p[k] * p[2] for p in conc) / max(Ag, 1e-9)
    P0 = 0.85 * fc * (Ag - As) + fy * As; Pmax = 0.80 * 0.65 * P0
    lo = min(p[k] for p in conc); hi = max(p[k] for p in conc); D = hi - lo
    out = {}
    for sg in (1, -1):
        top = hi if sg > 0 else lo; pts = []
        for i in range(1, n + 1):
            c = D * (0.01 + 1.6 * i / n); a = b1 * c; P = M = 0.0; et = 0.0
            for (x, y, A) in conc:
                dep = (top - (x, y)[k]) * sg
                if dep <= a: P += 0.85 * fc * A; M += 0.85 * fc * A * ((x, y)[k] - u0) * sg
            for (x, y, A) in bars:
                dep = (top - (x, y)[k]) * sg; es = 0.003 * (c - dep) / c; fs = max(-fy, min(fy, Es * es))
                if dep <= a: fs -= 0.85 * fc
                P += fs * A; M += fs * A * ((x, y)[k] - u0) * sg; et = max(et, -es)
            phi = 0.65 if et <= ey else (0.90 if et >= ey + 0.003 else 0.65 + 0.25 * (et - ey) / 0.003)
            pts.append((c, min(phi * P, Pmax), phi * M / 100.0, phi))
        pts.append((0.0, -0.9 * fy * As, 0.0, 0.9))
        out[sg] = sorted(pts, key=lambda p: p[1])
    return out, Pmax, u0


def core_contour(conc, bars, Pu, fc, fy, Es=2.04e6, ndir=24, n=60):
    """moment contour of the section at axial load Pu: for strain gradients at angles θ (0..360°), the capacity vector (φMx, φMy) kg-m
    (φMx = Σ F·(x − xg) — the moment of a force along x ; φMy = Σ F·(y − yg)) ; returns [(θ of the capacity vector, |φM|)] sorted by angle"""
    b1 = beta1(fc); ey = fy / Es
    Ag = sum(a for *_, a in conc); xg = sum(p[0] * p[2] for p in conc) / Ag; yg = sum(p[1] * p[2] for p in conc) / Ag
    As = sum(a for *_, a in bars); Pmax = 0.80 * 0.65 * (0.85 * fc * (Ag - As) + fy * As)
    if Pu > Pmax: return []
    out = []
    for k in range(ndir):
        th = 2 * math.pi * k / ndir; ux, uy = math.cos(th), math.sin(th)
        us = [p[0] * ux + p[1] * uy for p in conc]; top = max(us); D = top - min(us); prev = None
        for i in range(1, n + 1):
            c = D * (0.01 + 1.6 * i / n); a = b1 * c; P = Mx = My = 0.0; et = 0.0
            for (x, y, A), u in zip(conc, us):
                if top - u <= a: P += 0.85 * fc * A; Mx += 0.85 * fc * A * (x - xg); My += 0.85 * fc * A * (y - yg)
            for (x, y, A) in bars:
                dep = top - (x * ux + y * uy); es = 0.003 * (c - dep) / c; fs = max(-fy, min(fy, Es * es))
                if dep <= a: fs -= 0.85 * fc
                P += fs * A; Mx += fs * A * (x - xg); My += fs * A * (y - yg); et = max(et, -es)
            phi = 0.65 if et <= ey else (0.90 if et >= ey + 0.003 else 0.65 + 0.25 * (et - ey) / 0.003)
            cur = (phi * P, phi * Mx / 100.0, phi * My / 100.0)
            if prev is not None and (prev[0] - Pu) * (cur[0] - Pu) <= 0 and cur[0] != prev[0]:
                f = (Pu - prev[0]) / (cur[0] - prev[0]); mx = prev[1] + f * (cur[1] - prev[1]); my = prev[2] + f * (cur[2] - prev[2])
                out.append((math.atan2(my, mx), math.hypot(mx, my))); break
            prev = cur
    return sorted(out)


def contour_ok(cont, Mx, My):
    """demand (Mx, My) inside the moment contour (polar interpolation of the capacity radius at the demand's angle) → (ok, ratio)"""
    if not cont: return False, 9.99
    r = math.hypot(Mx, My)
    if r <= 1e-9: return True, 0.0
    a = math.atan2(My, Mx); pts = cont + [(cont[0][0] + 2 * math.pi, cont[0][1])]; pts = [(cont[-1][0] - 2 * math.pi, cont[-1][1])] + pts
    for (a1, r1), (a2, r2) in zip(pts, pts[1:]):
        if a1 <= a <= a2:
            R = r1 + (r2 - r1) * (a - a1) / max(a2 - a1, 1e-12); return r <= R + 1e-6, r / max(R, 1e-6)
    return False, 9.99


def core_design(legds, mat, combos, rb=None):
    """legds: design_leg results of one core / wall record (each with F, PD, PL) → vertical bars of the whole section and its P-M checks.
    Total base moment for a force along d: Σ in-plane M of the legs along d + Σ |N| × lever of the legs across d (flange action, 3D frame)"""
    fc, fy, cov = mat["fc"], mat["fy"], mat["cover"]; legs = [q["leg"] for q in legds]
    A_ = {q["leg"]["id"]: q["leg"]["lw"] * q["t"] for q in legds}; At = sum(A_.values()) or 1.0
    xc = sum(((q["leg"]["x1"] + q["leg"]["x2"]) / 2) * A_[q["leg"]["id"]] for q in legds) / At; yc = sum(((q["leg"]["y1"] + q["leg"]["y2"]) / 2) * A_[q["leg"]["id"]] for q in legds) / At
    PD = sum(q["PD"] for q in legds); PL = sum(q["PL"] for q in legds)
    dirs = {}
    for d in ("x", "y"):
        par_ = [q for q in legds if q["leg"]["orient"] == d]; per_ = [q for q in legds if q["leg"]["orient"] != d]
        lev = lambda q: abs(((q["leg"]["x1"] + q["leg"]["x2"]) / 2 - xc) if d == "x" else ((q["leg"]["y1"] + q["leg"]["y2"]) / 2 - yc))
        dirs[d] = dict(ME=sum(q["F"]["ME"] for q in par_) + sum(abs(float(q["F"].get("NE", 0) or 0)) * lev(q) for q in per_),
                       MW=sum(q["F"]["MW"] for q in par_) + sum(abs(float(q["F"].get("NW", 0) or 0)) * lev(q) for q in per_),
                       VE=sum(q["F"]["VE"] for q in par_), VW=sum(q["F"]["VW"] for q in par_))
    cases = []
    for d in ("x", "y"):
        for (aD, aL, aX, nm, kd) in combos:
            M = dirs[d]["ME" if kd == "E" else "MW"]
            if M <= 0: continue
            cases.append(dict(nm=nm, kind=kd, d=d, Pu=aD * PD + aL * PL, Mu=aX * M))
    if not cases: cases = [dict(nm="1.4D", kind="-", d="x", Pu=1.4 * PD, Mu=0.0)]
    bix = []                    # seismic in two directions at once (ASCE 7 12.5.3: 100 % + 30 % of the other direction)
    for (aD, aL, aX, nm, kd) in combos:
        if kd != "E" or aX <= 0: continue
        Mx_, My_ = aX * dirs["x"]["ME"], aX * dirs["y"]["ME"]
        if Mx_ <= 0 and My_ <= 0: continue
        for fx_, fy_ in ((1.0, 0.3), (0.3, 1.0)): bix.append(dict(nm="%s (%.0f%%X + %.0f%%Y)" % (nm, 100 * fx_, 100 * fy_), Pu=aD * PD + aL * PL, Mx=fx_ * Mx_, My=fy_ * My_))
    curt = max(q["curt"] for q in legds); t = max(q["t"] for q in legds); smax = min(q["smax"] for q in legds); rl_min = max(q["rl_min"] for q in legds)
    abmin = {q["leg"]["id"]: float(q["leg"].get("Ab_min", 0) or 0) for q in legds}
    rb = {k: v for k, v in (rb or {}).items() if v not in (None, "", 0)}
    _uv = any(rb.get(k) for k in ("dbv", "sv", "nb", "dbb"))
    bopts = [(2, 12), (2, 16), (4, 16), (4, 20), (6, 20), (8, 20), (6, 25), (8, 25), (10, 25), (12, 25)]
    if rb.get("nb") and rb.get("dbb"): bopts = [(int(rb["nb"]), int(rb["dbb"]))]
    elif rb.get("nb"): bopts = [(int(rb["nb"]), d_) for d_ in (12, 16, 20, 25)]
    elif rb.get("dbb"): bopts = [(n_, int(rb["dbb"])) for n_ in (2, 4, 6, 8, 10, 12)]
    def trial(dbv, s, nb, dbb):
        bb = {q["leg"]["id"]: bars_of(q["lw"], q["t"], cov, q["curt"], dbv, s, nb, dbb) for q in legds}
        conc, bars = core_fibres(legs, bb)
        res = []
        for d in ("x", "y"):
            cur, Pmax, _u0 = core_pm(conc, bars, d, fc, fy)
            for c in [c for c in cases if c["d"] == d]:
                m = min(phiMn_at(cur[1], c["Pu"])[0], phiMn_at(cur[-1], c["Pu"])[0])
                res.append((c, m, Pmax))
        return bb, res, sum(a for _x, _y, a in bars)
    def biax(bb):
        conc, bars = core_fibres(legs, bb); out = []; cache = {}
        for c in bix:
            k = round(c["Pu"])
            if k not in cache: cache[k] = core_contour(conc, bars, c["Pu"], fc, fy)
            ok_, r_ = contour_ok(cache[k], c["Mx"], c["My"]); out.append(dict(c, ok=bool(ok_), ratio=r_))
        return out
    best = None
    for dbv in ((int(rb["dbv"]),) if rb.get("dbv") else (12, 16)):
        for s in ((float(rb["sv"]),) if rb.get("sv") else SPACINGS):
            if s > smax + 1e-9 and not rb.get("sv"): continue
            if curt * BA[dbv] / (t * s) < rl_min - 1e-12 and not _uv: continue
            for nb, dbb in bopts:
                if curt == 1 and nb > 2 and nb % 2: continue
                if any(nb * BA[dbb] < v_ - 1e-9 for v_ in abmin.values()): continue
                bb, res, As = trial(dbv, s, nb, dbb)
                if all(c["Pu"] <= Pm and m >= c["Mu"] - 1e-6 for c, m, Pm in res):
                    if best is not None and As >= best["As"] - 1e-9: break
                    bx_ = biax(bb)
                    if all(q["ok"] for q in bx_): best = dict(db=dbv, s=s, nb=nb, dbb=dbb, bb=bb, res=res, As=As, bix=bx_); break
            if _uv: break
    ok = best is not None
    if best is None:                    # the user's set (kept, reported) or the heaviest set
        dbv, s = (int(rb.get("dbv") or 12), float(rb.get("sv") or 20.0)) if _uv else (16, 10.0)
        nb, dbb = (int(rb.get("nb") or bopts[0][0]), int(rb.get("dbb") or bopts[0][1])) if _uv else (12, 25)
        bb, res, As = trial(dbv, s, nb, dbb); best = dict(db=dbv, s=s, nb=nb, dbb=dbb, bb=bb, res=res, As=As, bix=biax(bb))
        ok = all(c["Pu"] <= Pm and m >= c["Mu"] - 1e-6 for c, m, Pm in res) and all(q["ok"] for q in best["bix"])
    gov = max(best["res"], key=lambda q: (q[0]["Mu"] / max(q[1], 1e-6)) if q[0]["Mu"] > 0 else q[0]["Pu"] / max(q[2], 1e-6))
    ratio = max(((c["Mu"] / max(m, 1e-6)) if c["Mu"] > 0 else c["Pu"] / max(Pm, 1e-6)) for c, m, Pm in best["res"])
    ratio = max([ratio] + [q["ratio"] for q in best["bix"]])
    # curve of the governing direction / sense (report) and the extreme-fibre stress σ = Pu/Ag + Mu·c/I of the gross section (18.10.6.3)
    conc, bars = core_fibres(legs, best["bb"]); Ag = sum(a for *_, a in conc)
    gd = gov[0]["d"]; cv, _Pm, _u0 = core_pm(conc, bars, gd, fc, fy); sgv = 1 if phiMn_at(cv[1], gov[0]["Pu"])[0] <= phiMn_at(cv[-1], gov[0]["Pu"])[0] else -1
    sig = {}
    for d in ("x", "y"):
        k = 0 if d == "x" else 1; ug = sum(p[k] * p[2] for p in conc) / Ag; I = sum(p[2] * (p[k] - ug) ** 2 for p in conc); cm = max(abs(p[k] - ug) for p in conc)
        sig[d] = max([c["Pu"] / Ag + c["Mu"] * 100.0 * cm / I for c in cases if c["d"] == d] or [0.0])
    sep_As = sum(q["ver"]["As"] for q in legds); sep_ratio = max(((q["gov"]["case"]["Mu"] / max(q["gov"]["phiMn"], 1e-6)) if q["gov"]["case"]["Mu"] > 0 else 0.0) for q in legds)
    return dict(xc=xc, yc=yc, PD=PD, PL=PL, dirs=dirs, cases=cases, curt=curt, rl=curt * BA[best["db"]] / (t * best["s"]), rl_min=rl_min,
                ver=dict(db=best["db"], s=best["s"], nb=best["nb"], dbb=best["dbb"], As=best["As"]), bars=best["bb"],
                res=[dict(nm=c["nm"], d=c["d"], Pu=c["Pu"], Mu=c["Mu"], phiMn=m, ok=bool(c["Pu"] <= Pm and m >= c["Mu"] - 1e-6)) for c, m, Pm in best["res"]],
                gov=dict(nm=gov[0]["nm"], d=gov[0]["d"], Pu=gov[0]["Pu"], Mu=gov[0]["Mu"], phiMn=gov[1], sense=sgv), ratio=ratio, ok=bool(ok), user=_uv,
                curve=[(p[1], p[2]) for p in sorted(cv[sgv], key=lambda q: q[0])], bix=best["bix"], sig=sig, sig_lim=0.2 * fc,      # curve in order of the neutral-axis depth (a clean line to draw)
                sep=dict(As=sep_As, ratio=sep_ratio))


def rebar_plan(legs, t, curt, dbv, sv, nb, dbb, cover=4.0, beL=0.0):
    """plan of the bars of a core / wall record (twin of the page's swRebarPlan) in plan m :
    conc [x0, y0, x1, y1] per leg ; axes [(x0, y0, x1, y1)] ; squares (corner / T: the shared t × t square) with 4 boundary bars and a square hoop ;
    bars [(x, y, 'b' boundary | 'v' web)] ; hoops [x0, y0, x1, y1] (free ends: closed around the end rows ; corners: over be.L from the square) ;
    hlines [(x0, y0, x1, y1)] horizontal bars along the faces (2 curtains) or the centre line"""
    tm = t / 100.0; cb = (cover + dbb / 20.0) / 100.0; cvb = (cover + dbv / 20.0) / 100.0; hc = cover / 100.0 - 0.008
    def R(g, e0=0.0, e1=0.0):
        return ([min(g["x1"], g["x2"]) - e0, g["y1"] - tm / 2, max(g["x1"], g["x2"]) + e1, g["y1"] + tm / 2] if g["orient"] == "x"
                else [g["x1"] - tm / 2, min(g["y1"], g["y2"]) - e0, g["x1"] + tm / 2, max(g["y1"], g["y2"]) + e1])
    inR = lambda r, x, y: r[0] - 0.01 <= x <= r[2] + 0.01 and r[1] - 0.01 <= y <= r[3] + 0.01
    out = dict(conc=[R(g) for g in legs], axes=[], squares=[], bars=[], hoops=[], hlines=[])
    xs = [v for g in legs for v in (g["x1"], g["x2"])]; ys = [v for g in legs for v in (g["y1"], g["y2"])]
    x0, x1, y0, y1 = min(xs) - tm / 2, max(xs) + tm / 2, min(ys) - tm / 2, max(ys) + tm / 2; seen = set()
    for g in legs:
        k = (g["orient"], round(g["y1"] if g["orient"] == "x" else g["x1"], 3))
        if k in seen: continue
        seen.add(k); out["axes"].append((x0 - 0.35, g["y1"], x1 + 0.35, g["y1"]) if g["orient"] == "x" else (g["x1"], y0 - 0.35, g["x1"], y1 + 0.35))
    SQ = []
    for g in legs:
        ends = ([(min(g["x1"], g["x2"]), g["y1"], -1), (max(g["x1"], g["x2"]), g["y1"], 1)] if g["orient"] == "x" else [(g["x1"], min(g["y1"], g["y2"]), -1), (g["x1"], max(g["y1"], g["y2"]), 1)])
        for ex, ey, sg in ends:
            px, py = (ex + sg * 0.02, ey) if g["orient"] == "x" else (ex, ey + sg * 0.02)
            q = next((q for q in legs if q is not g and q["orient"] != g["orient"] and inR(R(q), px, py)), None)
            if not q: continue
            cx, cy = (q["x1"], g["y1"]) if g["orient"] == "x" else (g["x1"], q["y1"])
            if not any(abs(z[0] - cx) < 0.02 and abs(z[1] - cy) < 0.02 for z in SQ): SQ.append((cx, cy))
    along = lambda g: (min(g["x1"], g["x2"]), max(g["x1"], g["x2"]), g["y1"]) if g["orient"] == "x" else (min(g["y1"], g["y2"]), max(g["y1"], g["y2"]), g["x1"])
    def sqOn(g):
        a, b, f = along(g)
        return [(z[0] if g["orient"] == "x" else z[1]) for z in SQ if abs((z[1] if g["orient"] == "x" else z[0]) - f) < 0.02 and a - tm <= (z[0] if g["orient"] == "x" else z[1]) <= b + tm]
    PT = lambda g, u, off: (u, g["y1"] + off) if g["orient"] == "x" else (g["x1"] + off, u)
    fV = [-(tm / 2 - cvb), tm / 2 - cvb] if curt == 2 else [0.0]; fB = [-(tm / 2 - cb), tm / 2 - cb]; rows = max(1, nb // 2)
    for g in legs:
        a, b, _f = along(g); sq = sqOn(g); sa_ = any(abs(u - a) < tm for u in sq); sb_ = any(abs(u - b) < tm for u in sq)
        lo, hi = (a if sa_ else a + hc), (b if sb_ else b - hc)
        for f in ([-(tm / 2 - hc), tm / 2 - hc] if curt == 2 else [0.0]):
            p, q = PT(g, lo, f), PT(g, hi, f); out["hlines"].append((p[0], p[1], q[0], q[1]))
    for (cx, cy) in SQ:
        h = tm / 2 - cb; out["squares"].append((cx, cy))
        for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)): out["bars"].append((cx + dx * h, cy + dy * h, "b"))
        out["hoops"].append([cx - tm / 2 + hc, cy - tm / 2 + hc, cx + tm / 2 - hc, cy + tm / 2 - hc])
    for g in legs:
        a, b, _f = along(g); sq = sqOn(g); lw = (b - a) * 100.0
        sa = next((u for u in sq if abs(u - a) < tm), None); sb = next((u for u in sq if abs(u - b) < tm), None)
        e0 = cover + 1.6 + dbb / 20.0; endsA, endsB = [], []
        ua = ((sa - a) * 100.0 + tm * 50.0) if sa is not None else e0; ub = ((sb - a) * 100.0 - tm * 50.0) if sb is not None else lw - e0
        extra = max(0, rows - 1) if (sa is not None or sb is not None) else 0
        if sa is None: endsA = [e0 + 10.0 * k for k in range(rows)]
        else: endsA = [ua + 10.0 * k - 5.0 for k in range(1, extra + 1)]
        if sb is None: endsB = [lw - e0 - 10.0 * k for k in range(rows)]
        else: endsB = [ub - 10.0 * k + 5.0 for k in range(1, extra + 1)]
        for u in endsA + endsB:
            for f in fB: x, y = PT(g, a + u / 100.0, f); out["bars"].append((x, y, "b"))
        s0 = max(endsA) if endsA else ua; s1 = min(endsB) if endsB else ub
        n = max(0, int(math.ceil((s1 - s0) / sv - 1e-6)) - 1); st = (s1 - s0) / (n + 1)
        for k in range(1, n + 1):
            for f in fV: x, y = PT(g, a + (s0 + st * k) / 100.0, f); out["bars"].append((x, y, "v"))
        Lb = float(beL or 0.0)
        def hoop(u0, u1):
            p, q = PT(g, a + u0 / 100.0, -(tm / 2 - hc)), PT(g, a + u1 / 100.0, tm / 2 - hc); out["hoops"].append([min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])])
        if sa is None: hoop(cover - 0.8, max(Lb, max(endsA) + dbb / 20.0 + 2.5))
        elif Lb > tm * 100 or extra: hoop(ua - tm * 100 + cover - 0.8, ua + max(Lb, (max(endsA) - ua + 5.0) if extra else 0.0))
        if sb is None: hoop(lw - max(Lb, lw - min(endsB) + dbb / 20.0 + 2.5), lw - (cover - 0.8))
        elif Lb > tm * 100 or extra: hoop(ub - max(Lb, (ub - min(endsB) + 5.0) if extra else 0.0), ub + tm * 100 - cover + 0.8)
    out["box"] = (x0, y0, x1, y1); out["nB"] = sum(1 for b_ in out["bars"] if b_[2] == "b"); out["nV"] = sum(1 for b_ in out["bars"] if b_[2] == "v")
    return out


def pit_wall(h, t, curt, db, s, fc, fy, q=1000.0, gs=1800.0, gw=True, cover=4.0):
    """lift-pit wall below the ground floor (pit floor → ground floor, height h m): soil at rest K0 = 0.5 on (γ'·z + q) plus water to the ground
    surface when gw (Thai sites: high water table) ; the wall spans from the pit floor (fixed) to the ground-floor slab — taken simply supported
    with the base pressure all over (M = p·h²/8, conservative) ; the vertical bars of the core wall (per face ; one central layer → d = t/2) carry it"""
    gam = (gs - 1000.0) if gw else gs; p = 0.5 * (gam * h + q) + (1000.0 * h if gw else 0.0); Mu = 1.7 * p * h * h / 8.0      # kg-m per m
    d = t / 2.0 if curt == 1 else t - cover - db / 20.0; As_p = BA[db] * 100 / s
    Rn = Mu * 100 / (0.9 * 100 * d * d); rho = 0.85 * fc / fy * (1 - math.sqrt(max(0.0, 1 - 2 * Rn / (0.85 * fc)))) if Rn < 0.85 * fc / 2 else 1.0
    As = rho * 100 * d; Vu = 1.7 * p * h / 2.0; phVc = 0.85 * 0.53 * math.sqrt(fc) * 100 * d
    ok = As_p >= As - 1e-6 and Vu <= phVc
    return (("ผนังบ่อลิฟต์ (สูง %.2f ม. ใต้พื้นชั้นล่าง) รับแรงดันดิน%s" % (h, "+น้ำ" if gw else ""), bool(ok),
             "p %.0f กก./ตร.ม. Mu %.0f กก.-ม./ม. → As %.2f ≤ เหล็กตั้ง DB%d @%.0f = %.2f ตร.ซม./ม. ; Vu %.0f ≤ φVc %.0f" % (p, Mu, As, db, s, As_p, Vu, phVc)))


def top_mesh(tf, fc, fy, fix=None, Mup=0.0, cover_top=5.0):
    """top mesh of a wall / lift-core footing (lift pit floor): practice for pit / mat slabs is a mesh in both faces (T + B) with the wall starters hooked
    round the bottom mesh ; per face ≥ 0.0009·b·h (half of the 0.0018 shrinkage steel of ACI 24.4) and ≥ the uplift moment Mup (kg-cm per m, factored)
    when piles pull out ; DB12 (t < 0.80 m) / DB16, spacing 30 → 10 cm ; the user's tdb / ts are checked, not changed"""
    fix = fix or {}; d = tf * 100 - cover_top - 1.6
    As_min = 0.0009 * 100 * tf * 100; As_m = 0.0
    if Mup > 0:
        Rn = Mup / (0.9 * 100 * d * d); rho = 0.85 * fc / fy * (1 - math.sqrt(max(0.0, 1 - 2 * Rn / (0.85 * fc)))); As_m = rho * 100 * d
    As = max(As_min, As_m); db = int(fix.get("tdb") or (12 if tf < 0.8 else 16)); s = None
    if fix.get("ts"): s = float(fix["ts"])
    else:
        for s_ in (30, 25, 20, 15, 12.5, 10):
            if BA[db] * 100 / s_ >= As - 1e-9: s = s_; break
        else: s = 10.0
    return dict(tdb=db, ts=s, As_t=As, As_t_prov=BA[db] * 100 / s, Mup=Mup, at_ok=bool(BA[db] * 100 / s >= As - 1e-9))


def punch_core(Wx, Wy, d, fc):
    """two-way (punching) shear capacity round a wall group / lift core acting as one column (ACI 22.6.5.2, kg-cm):
    critical perimeter at d/2 outside the outer faces Wx × Wy (cm) ; returns (bo, φVc)"""
    bo = 2 * ((Wx + d) + (Wy + d)); beta = max(Wx, Wy) / max(min(Wx, Wy), 1e-9)
    vc = min(0.53 * (1 + 2 / beta), 0.27 * (40 * d / bo + 2), 1.06) * math.sqrt(fc)
    return bo, 0.75 * vc * bo * d


def footing(legs, P_D, P_L, Mx, My, qa, fc, fy, cover, gamma=2400.0, ext0=0.5, t0=0.40, fix=None):
    """one rectangular footing under a wall / core (plan m) : service P (kg), overturning moments Mx (about the x axis, from forces along y) / My (kg-m, service lateral) ;
    bearing qmax ≤ 1.33qa (lateral) and ≤ qa (gravity), overturning 0.6D: Mr ≥ 1.5·M ; one-way shear and flexure at the wall face ; grows by 0.10 m"""
    xs = [v for g in legs for v in (g["x1"], g["x2"])]; ys = [v for g in legs for v in (g["y1"], g["y2"])]; tm = max(g["t"] for g in legs) / 100.0
    X0, X1, Y0, Y1 = min(xs) - tm / 2, max(xs) + tm / 2, min(ys) - tm / 2, max(ys) + tm / 2
    fix = {k: float(v) for k, v in (fix or {}).items() if v not in (None, "", 0)}       # the user's footing (model page): Bx, By, t (m), db (mm), s (cm) — checked, not changed
    ext = ext0; tf = fix.get("t", t0)
    for _ in range(80):
        Bx, By = X1 - X0 + 2 * ext, Y1 - Y0 + 2 * ext
        if fix.get("Bx"): Bx = max(fix["Bx"], X1 - X0)
        if fix.get("By"): By = max(fix["By"], Y1 - Y0)
        A = Bx * By; Wf = A * tf * gamma
        P = P_D + P_L + Wf; Pmin = 0.6 * (P_D + Wf)
        ex, ey = abs(My) / max(P, 1), abs(Mx) / max(P, 1)
        fx_ = (1 + 6 * ex / Bx) if ex <= Bx / 6 else (2.0 / (3 * (0.5 - ex / Bx)) if ex < 0.5 * Bx else 9e9)      # partial contact beyond the kern
        fy_ = (1 + 6 * ey / By) if ey <= By / 6 else (2.0 / (3 * (0.5 - ey / By)) if ey < 0.5 * By else 9e9)
        qmax = P / A * (fx_ * fy_ if (ex > Bx / 6 or ey > By / 6) else (1 + 6 * ex / Bx + 6 * ey / By))
        q_g = (P_D + P_L + Wf) / A
        otm_ok = Pmin * Bx / 2 >= 1.5 * abs(My) - 1e-6 and Pmin * By / 2 >= 1.5 * abs(Mx) - 1e-6
        if (qmax <= 1.33 * qa and q_g <= qa and otm_ok) or (fix.get("Bx") and fix.get("By")): break
        ext += 0.10
    if fix.get("Bx") or fix.get("By"): ext = max((Bx - (X1 - X0)) / 2, (By - (Y1 - Y0)) / 2, 0.0)
    _ex = ((Bx - (X1 - X0)) / 2, (By - (Y1 - Y0)) / 2)
    # thickness: one-way shear at d from the wall face with qu = 1.4·qmax over the projection ext
    qu = 1.4 * min(qmax, 1.33 * qa) / 1e4                # ksc
    if not fix.get("t"):
        for tf_ in [x / 100.0 for x in range(40, 151, 5)]:
            d = tf_ * 100 - cover - 1.6
            Vu = qu * max(ext * 100 - d, 0.0) * 100.0         # per metre width
            if Vu <= 0.75 * 0.53 * math.sqrt(fc) * 100 * d: tf = max(tf, tf_); break
    Wx_, Wy_ = (X1 - X0) * 100, (Y1 - Y0) * 100
    def _pv(tf_):                                    # punching round the whole wall group / core: qu over the cap outside the critical perimeter
        d_ = tf_ * 100 - cover - 1.6; bo_, ph_ = punch_core(Wx_, Wy_, d_, fc)
        return bo_, qu * max(Bx * By * 1e4 - (Wx_ + d_) * (Wy_ + d_), 0.0), ph_
    if not fix.get("t"):
        while _pv(tf)[1] > _pv(tf)[2] and tf < 1.5: tf = round(tf + 0.05, 2)
    d = tf * 100 - cover - 1.6
    v_ok = qu * max(ext * 100 - d, 0.0) * 100.0 <= 0.75 * 0.53 * math.sqrt(fc) * 100 * d + 1e-6
    bo_p, Vp_, phVp_ = _pv(tf); p_ok = Vp_ <= phVp_ + 1e-6
    Mu = qu * (ext * 100) ** 2 / 2 * 100.0       # kg-cm per m
    Rn = Mu / (0.9 * 100 * d * d); rho = 0.85 * fc / fy * (1 - math.sqrt(max(0.0, 1 - 2 * Rn / (0.85 * fc))))
    As = max(rho * 100 * d, 0.0018 * 100 * tf * 100)
    db = int(fix.get("db") or 16); s = 30.0
    if fix.get("s"): s = fix["s"]
    else:
        for s_ in (30, 25, 20, 15, 12.5, 10):
            if BA[db] * 100 / s_ >= As - 1e-9: s = s_; break
        else: s = 10.0
    as_ok = BA[db] * 100 / s >= As - 1e-9
    TM = top_mesh(tf, fc, fy, fix)
    calc = dict(W=(Wx_, Wy_), qu=qu, V1=qu * max(ext * 100 - d, 0.0) * 100.0, phV1=0.75 * 0.53 * math.sqrt(fc) * 100 * d, Mu=Mu, Rn=Rn, rho=rho, Asmin=0.0018 * 100 * tf * 100,
                bo=bo_p, Vp=Vp_, phVp=phVp_, P_D=P_D, P_L=P_L, Mx=Mx, My=My, fx=fx_, fy=fy_, Pmin0=Pmin)
    return dict(**TM, calc=calc, p_ok=bool(p_ok), Bx=Bx, By=By, t=tf, ext=ext, A=Bx * By, X=(X0 - _ex[0], X1 + _ex[0]), Y=(Y0 - _ex[1], Y1 + _ex[1]), P=P, Wf=Wf, qmax=qmax, q_g=q_g, qa=qa, ex=ex, ey=ey, otm_ok=otm_ok,
                d=d, As=As, As_prov=BA[db] * 100 / s, db=db, s=s, v_ok=bool(v_ok), as_ok=bool(as_ok), user=bool(fix),
                ok=bool(qmax <= 1.33 * qa + 1e-6 and q_g <= qa + 1e-6 and otm_ok and v_ok and p_ok and as_ok and TM["at_ok"]))


def bar_counts(lw, cover, curt, dbv, sv, nb, dbb, t=20.0):
    """(web vertical bars, boundary vertical bars) of one leg — same layout as bars_of"""
    bars = bars_of(lw, t, cover, curt, dbv, sv, nb, dbb); rows = max(1, nb // 2) if curt == 2 or nb >= 2 else 1
    return (len(bars) - 2 * rows) * curt, 2 * nb


def footing_pile(legs, P_D, P_L, Mx, My, Pa, Pt, D, fc, fy, cover, gamma=2400.0, s=None, e=None, t0=0.60, ext_max=3.0, fix=None):
    """pile cap (mat on piles) under a wall / lift core: the fewest piles on a rectangular grid (spacing ≥ 3D, edge ≥ 1.5D) ;
    service pile loads P/n ± My·x/Σx² ± Mx·y/Σy² : gravity ≤ Pa, with lateral ≤ 1.33·Pa, uplift (0.6D − lateral) ≥ −Pt ;
    the cap first spans the walls + edge, then grows by 0.25 m each side (≤ ext_max) ; thickness from one-way shear at the wall faces,
    bottom bars from the pile loads outside the wall faces (cantilever) or the panel inside the core (span between walls)"""
    smin = s or max(3 * D, 0.75); e = e or max(1.5 * D, 0.25)
    _fx = {k: int(float(v)) for k, v in (fix or {}).items() if k in ("nx", "ny") and v not in (None, "", 0)}     # the user's pile grid (model page): piles along X × along Y
    xs = [v for g in legs for v in (g["x1"], g["x2"])]; ys = [v for g in legs for v in (g["y1"], g["y2"])]; tm = max(g["t"] for g in legs) / 100.0
    W0, W1, H0, H1 = min(xs) - tm / 2, max(xs) + tm / 2, min(ys) - tm / 2, max(ys) + tm / 2
    best = None
    for k in range(0, int(ext_max / 0.25) + 1):
        g = k * 0.25; X0, X1, Y0, Y1 = W0 - g, W1 + g, H0 - g, H1 + g          # pile centre lines span (piles under the outer walls first)
        Bx, By = X1 - X0 + 2 * e, Y1 - Y0 + 2 * e; Wc = Bx * By * t0 * gamma
        nxm = max(2, int(math.floor((X1 - X0) / smin + 1e-9)) + 1); nym = max(2, int(math.floor((Y1 - Y0) / smin + 1e-9)) + 1)
        cand = sorted(((nx, ny) for nx in range(2, nxm + 1) for ny in range(2, nym + 1)), key=lambda t: (t[0] * t[1], abs(t[0] - t[1])))
        if _fx:                                 # fixed count: that grid only, the cap grows until the piles fit at ≥ 3D (then checked as it is)
            nx_, ny_ = _fx.get("nx"), _fx.get("ny")
            cand = [(nx, ny) for nx, ny in cand if (nx_ is None or nx == nx_) and (ny_ is None or ny == ny_)]
            if not cand: continue
        for nx, ny in cand:
            px = [X0 + i * (X1 - X0) / (nx - 1) for i in range(nx)]; py = [Y0 + j * (Y1 - Y0) / (ny - 1) for j in range(ny)]
            piles = [(x, y) for x in px for y in py]; n = len(piles); xc, yc = (X0 + X1) / 2, (Y0 + Y1) / 2
            Sx = sum((x - xc) ** 2 for x, _ in piles); Sy = sum((y - yc) ** 2 for _, y in piles)
            dx = max(abs(x - xc) for x, _ in piles); dy = max(abs(y - yc) for _, y in piles)
            Pg = (P_D + P_L + Wc) / n; dP = abs(My) * dx / max(Sx, 1e-9) + abs(Mx) * dy / max(Sy, 1e-9)
            Pmax = Pg + dP; Pmin = 0.6 * (P_D + Wc) / n - dP
            ok = Pg <= Pa + 1e-6 and Pmax <= 1.33 * Pa + 1e-6 and Pmin >= -Pt - 1e-6
            cur = dict(Bx=Bx, By=By, ext=g + e, X=(X0 - e, X1 + e), Y=(Y0 - e, Y1 + e), piles=[(round(x, 3), round(y, 3)) for x, y in piles], npile=n, nx=nx, ny=ny,
                       s_pile=round(min((X1 - X0) / (nx - 1), (Y1 - Y0) / (ny - 1)), 3), Pg=Pg, Pmax=Pmax, Pmin=Pmin, Pa=Pa, Pt=Pt, Wf=Wc, P=P_D + P_L + Wc, ok=ok)
            if best is None or (ok and not best["ok"]) or (not best["ok"] and not ok and Pmax - min(Pmin, 0) < best["Pmax"] - min(best["Pmin"], 0)): best = cur
            if ok: break
        if best is not None and (best["ok"] or (_fx and all(best[k_] == v_ for k_, v_ in _fx.items()))): break
    if best is None:                            # the user's grid never fits within ext_max: the widest cap with it at the minimum spacing
        nx = _fx.get("nx", 2); ny = _fx.get("ny", 2); X0, X1 = (W0 + W1) / 2 - (nx - 1) * smin / 2, (W0 + W1) / 2 + (nx - 1) * smin / 2; Y0, Y1 = (H0 + H1) / 2 - (ny - 1) * smin / 2, (H0 + H1) / 2 + (ny - 1) * smin / 2
        X0, X1, Y0, Y1 = min(X0, W0), max(X1, W1), min(Y0, H0), max(Y1, H1); Bx, By = X1 - X0 + 2 * e, Y1 - Y0 + 2 * e; Wc = Bx * By * t0 * gamma
        piles = [(X0 + i * (X1 - X0) / (nx - 1), Y0 + j * (Y1 - Y0) / (ny - 1)) for i in range(nx) for j in range(ny)]; n = len(piles); xc, yc = (X0 + X1) / 2, (Y0 + Y1) / 2
        Sx = sum((x - xc) ** 2 for x, _ in piles); Sy = sum((y - yc) ** 2 for _, y in piles); dP = abs(My) * max(abs(x - xc) for x, _ in piles) / max(Sx, 1e-9) + abs(Mx) * max(abs(y - yc) for _, y in piles) / max(Sy, 1e-9)
        Pg = (P_D + P_L + Wc) / n
        best = dict(Bx=Bx, By=By, ext=e, X=(X0 - e, X1 + e), Y=(Y0 - e, Y1 + e), piles=[(round(x, 3), round(y, 3)) for x, y in piles], npile=n, nx=nx, ny=ny, s_pile=round(smin, 3),
                    Pg=Pg, Pmax=Pg + dP, Pmin=0.6 * (P_D + Wc) / n - dP, Pa=Pa, Pt=Pt, Wf=Wc, P=P_D + P_L + Wc, ok=Pg <= Pa and Pg + dP <= 1.33 * Pa and 0.6 * (P_D + Wc) / n - dP >= -Pt)
    f = best; Pu = 1.4 * max(min(f["Pmax"], 1.33 * Pa), f["Pg"])
    def sides(dd):                      # factored pile load beyond d of each wall face, and its moment arm about the face, per metre of the cap side
        out = []
        for ax, lo, hi, side in ((0, W0, W1, f["By"]), (1, H0, H1, f["Bx"])):
            for sgn in (-1, 1):
                face = lo if sgn < 0 else hi
                pl = [p for p in f["piles"] if (p[ax] - face) * sgn > dd]
                out.append((Pu * len(pl) / side, sum(Pu * ((p[ax] - face) * sgn) for p in pl) / side))
        return out
    fix = {k: float(v) for k, v in (fix or {}).items() if v not in (None, "", 0)}       # the user's cap: t (m), db (mm), s (cm) — checked, not changed
    tf = t0
    if fix.get("t"): tf = fix["t"]
    else:
        for tf_ in [x / 100.0 for x in range(60, 201, 5)]:
            d = tf_ * 100 - cover - 1.6
            if max(v for v, _ in sides(d / 100.0)) <= 0.75 * 0.53 * math.sqrt(fc) * 100 * d: tf = tf_; break
        else: tf = 2.0
    Wx_, Wy_ = (W1 - W0) * 100, (H1 - H0) * 100; Dc = D * 100; cx0, cx1, cy0, cy1 = f["X"][0], f["X"][1], f["Y"][0], f["Y"][1]
    def _pv(tf_):                    # punching: (1) round the whole core / wall group (piles outside d/2 of the outer faces) ; (2) round the most loaded pile (edge / corner: perimeter to the cap edges)
        d_ = tf_ * 100 - cover - 1.6; bo_, ph_ = punch_core(Wx_, Wy_, d_, fc); h_ = d_ / 200.0
        nout = [p for p in f["piles"] if not (W0 - h_ < p[0] < W1 + h_ and H0 - h_ < p[1] < H1 + h_)]
        r_ = (Dc + d_) / 2.0; bp_ = math.pi * (Dc + d_)
        for (px, py) in f["piles"]:
            ex_, ey_ = min(px - cx0, cx1 - px) * 100, min(py - cy0, cy1 - py) * 100
            if ex_ < r_ and ey_ < r_: bp_ = min(bp_, ex_ + ey_ + math.pi * r_ / 2)                 # corner pile: quarter circle + the two edges
            elif ex_ < r_ or ey_ < r_: bp_ = min(bp_, 2 * min(ex_, ey_) + math.pi * r_)            # edge pile: half circle + the two edge legs
        php_ = 0.75 * 1.06 * math.sqrt(fc) * bp_ * d_
        return dict(bo=bo_, nout=len(nout), Vp=Pu * len(nout), phVp=ph_, bo1=bp_, Vp1=Pu, phVp1=php_, d=d_)
    if not fix.get("t"):
        while tf < 2.0 and (_pv(tf)["Vp"] > _pv(tf)["phVp"] or _pv(tf)["Vp1"] > _pv(tf)["phVp1"]): tf = round(tf + 0.05, 2)
    v_ok = max(v for v, _ in sides((tf * 100 - cover - 1.6) / 100.0)) <= 0.75 * 0.53 * math.sqrt(fc) * 100 * (tf * 100 - cover - 1.6) + 1e-6
    Mc = max(m for _, m in sides(0.0)) * 100.0                     # kg-cm per m (cantilever beyond the wall faces)
    inner = [p for p in f["piles"] if W0 < p[0] < W1 and H0 < p[1] < H1]
    Lin = max(W1 - W0, H1 - H0) * 100; Mi = (Pu * len(inner) / max((W1 - W0) * (H1 - H0), 1e-9) / 1e4) * Lin ** 2 / 8 * 100 if inner else 0.0   # panel between the core walls
    Mu = max(Mc, Mi); db = int(fix.get("db") or 16)
    while True:                                                    # DB16 bottom mesh (≥ @10 cm) ; thicker cap when it is not enough
        d = tf * 100 - cover - 1.6
        Rn = Mu / (0.9 * 100 * d * d); rho = 0.85 * fc / fy * (1 - math.sqrt(max(0.0, 1 - 2 * Rn / (0.85 * fc))))
        As = max(rho * 100 * d, 0.0018 * 100 * tf * 100); sb = None
        if fix.get("s"): sb = fix["s"]; break
        for s_ in (30, 25, 20, 15, 12.5, 10):
            if BA[db] * 100 / s_ >= As - 1e-9: sb = s_; break
        if sb or tf >= 2.0 or fix.get("t"): sb = sb or 10.0; break
        tf = round(tf + 0.05, 2)
    as_ok = BA[db] * 100 / sb >= As - 1e-9
    PV = _pv(tf); p_ok = PV["Vp"] <= PV["phVp"] + 1e-6 and PV["Vp1"] <= PV["phVp1"] + 1e-6
    _sd = sides(d / 100.0)
    f["calc"] = dict(W=(Wx_, Wy_), Pu=Pu, V1=max(v for v, _ in _sd), phV1=0.75 * 0.53 * math.sqrt(fc) * 100 * d, Mc=Mc, Mi=Mi, Mu=Mu, Rn=Rn, rho=rho, Asmin=0.0018 * 100 * tf * 100,
                     n_in=len(inner), Lin=Lin, P_D=P_D, P_L=P_L, Mx=Mx, My=My, smin=smin, e=e, D=D, **PV)
    f["p_ok"] = bool(p_ok)
    f.update(t=tf, d=d, As=As, As_prov=BA[db] * 100 / sb, db=db, s=sb, kind="pile", v_ok=bool(v_ok), as_ok=bool(as_ok), user=bool(fix), qmax=f["Pmax"], q_g=f["Pg"], qa=Pa, otm_ok=f["Pmin"] >= -Pt - 1e-6, A=f["Bx"] * f["By"], ex=0.0, ey=0.0)
    for k_ in ("Pmax", "Pmin", "qmax", "Pg", "q_g"): f[k_] = float(f[k_])
    _Mup = max(m for _, m in sides(0.0)) * 100.0 * (1.4 * -min(f["Pmin"], 0.0) / max(Pu, 1e-9)) if f["Pmin"] < 0 else 0.0     # piles pulling out: the cap hogs at the wall faces
    TM = top_mesh(tf, fc, fy, fix, _Mup); f.update(TM)
    f["ok"] = bool(f["ok"] and v_ok and p_ok and as_ok and TM["at_ok"]); f["otm_ok"] = bool(f["otm_ok"])
    return f
