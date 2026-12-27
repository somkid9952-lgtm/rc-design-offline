# -*- coding: utf-8 -*-
"""Automatic RC stairs (item 9) — pure module.
A stair is defined on the 3D page by its bottom point (start of the first flight) and top point (end of the last flight),
bottom / top levels, clear width and type:
  straight : one flight (บันไดช่วงเดียว)
  L        : two flights at 90° with a square landing at mid height (บันไดหักฉาก)
  U        : two parallel flights with a full-width landing (บันไดกลับทาง)
Riser ≤ 0.18 m and tread 0.25 m (≥ 0.22 m, กฎกระทรวงฯ บ้านพักอาศัย: ลูกตั้ง ≤ 0.20 ม. ลูกนอน ≥ 0.22 ม. กว้าง ≥ 0.80 ม.).
Structure: waist slab spanning along the walking line between the bottom support and the top beam (straight) or
between the end support and a landing beam (L/U: landing beam on two landing posts down to the ground beams).
Design per metre width (USD): wu L²/8, ρ, main bars DB12, top bars at the supports (wu L²/24), distribution RB9 ≥ 0.0020bt, nosing bars,
crossing bars at the landing kinks (≥ max(ld, L/4) each side), shear check — see the detailing note in design()."""
import math

def _axis(dx, dy):
    return ((1.0 if dx >= 0 else -1.0), 0.0) if abs(dx) >= abs(dy) else (0.0, (1.0 if dy >= 0 else -1.0))

def _n1(st, n, dflt):
    """risers of flight 1 (landing level): st["n1"] when the page set it (from the landing level, rounded to whole risers), else dflt"""
    try: v = int(st.get("n1") or 0)
    except (TypeError, ValueError): v = 0
    return max(1, min(n - 2, v)) if v else dflt

def geometry_box(st, riser_max=0.18):
    """stair laid out inside a plan box (the stair well drawn or read from the plans): box = [x0, y0, x1, y1], up = 'x+' | 'x-' | 'y+' | 'y-'
    (climbing direction of flight 1), side = 'lo' | 'hi' (half / strip of the box across the run that flight 1 takes, U and L), gap (U, between
    the flights, m), w (L: strip width, m).  The treads are sized to fill the box: straight = one flight over the box length ; U = two flights side
    by side + a full-width landing at the far end (depth = flight width) ; L = flight 1 along the run, square landing in the far corner, flight 2 across."""
    x0, y0, x1, y1 = (float(v) for v in st["box"]); x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1))
    zb, zt = float(st["zb"]), float(st["zt"]); H = zt - zb
    if H <= 0.15: raise ValueError("ระดับบน-ล่างของบันไดต้องต่างกันมากกว่า 0.15 ม.")
    up = st.get("up") or ("y+" if (y1 - y0) >= (x1 - x0) else "x+"); A = up[0]; sg = 1.0 if up.endswith("+") else -1.0
    a0, a1, c0, c1 = (x0, x1, y0, y1) if A == "x" else (y0, y1, x0, x1)
    d = (sg, 0.0) if A == "x" else (0.0, sg); dn = (-d[0], -d[1])
    P = (lambda a, c: (a, c)) if A == "x" else (lambda a, c: (c, a))
    start = a0 if sg > 0 else a1; far = a1 if sg > 0 else a0; Lb, Wb = a1 - a0, c1 - c0
    n = max(2, math.ceil(H / riser_max - 1e-9)); r = H / n; typ = st.get("type", "straight"); side = st.get("side", "lo")
    flights, landings = [], []
    def fl(pa, dd, nr, z0, wd, tr):
        run = nr * tr
        return dict(a=pa, b=(pa[0] + dd[0] * run, pa[1] + dd[1] * run), d=dd, n=nr, z0=z0, z1=z0 + nr * r, run=run, w=wd)
    if typ == "straight":
        tr = Lb / max(n - 1, 1); w = Wb
        f = fl(P(start, (c0 + c1) / 2), d, n - 1, zb, w, tr); f["n"] = n; f["z1"] = zt; flights.append(f)
    elif typ == "U":
        g = float(st.get("gap", 0.10)); w = (Wb - g) / 2.0; Ld = min(float(st["ld"]), 0.6 * Lb) if st.get("ld") else min(w, 0.45 * Lb); Lr = Lb - Ld      # ld = landing depth typed on the page (B)
        n1 = _n1(st, n, n // 2); n2 = n - n1; tr = Lr / max(n1, n2 - 1, 1)
        cA = c0 + w / 2 if side == "lo" else c1 - w / 2; cB = c1 - w / 2 if side == "lo" else c0 + w / 2
        edge = far - sg * Ld                                            # landing edge (flights end / start here)
        f1 = fl(P(edge - sg * n1 * tr, cA), d, n1, zb, w, tr)
        landings.append(dict(c=P(edge + sg * Ld / 2, (c0 + c1) / 2), sx=(Ld if A == "x" else Wb), sy=(Wb if A == "x" else Ld), z=f1["z1"]))
        f2 = fl(P(edge, cB), dn, n2 - 1, f1["z1"], w, tr); f2["n"] = n2; f2["z1"] = zt
        flights += [f1, f2]
    elif typ == "L":
        w = min(float(st.get("w") or 1.0), 0.6 * Lb, 0.6 * Wb); wa = min(float(st.get("w2") or w), 0.6 * Lb); L1, L2 = Lb - wa, Wb - w      # w = flight 1 width = landing width (C) ; w2 = landing depth = flight 2 width (B)
        tr = (L1 + L2) / max(n - 1, 1); n1 = _n1(st, n, max(1, min(n - 2, round(L1 / tr)))); n2 = n - n1
        cS = c0 + w / 2 if side == "lo" else c1 - w / 2; dc = 1.0 if side == "lo" else -1.0      # flight 2 runs across, away from flight 1's side
        tr1 = L1 / n1; tr2 = L2 / max(n2 - 1, 1); tr = (tr1 + tr2) / 2
        f1 = fl(P(far - sg * wa - sg * n1 * tr1, cS), d, n1, zb, w, tr1)
        landings.append(dict(c=P(far - sg * wa / 2, cS), sx=(wa if A == "x" else w), sy=(w if A == "x" else wa), z=f1["z1"]))
        d2 = (0.0, dc) if A == "x" else (dc, 0.0)
        f2 = fl(P(far - sg * wa / 2, cS + dc * w / 2), d2, n2 - 1, f1["z1"], wa, tr2); f2["n"] = n2; f2["z1"] = zt
        flights += [f1, f2]
    else:
        raise ValueError("ชนิดบันไดไม่รู้จัก: %s" % typ)
    trs = [f["run"] / max(f["n"] - (1 if f is flights[-1] else 0), 1) for f in flights]
    tread = min(trs); w = min(f["w"] for f in flights)
    warn = []
    if tread < 0.22: warn.append("ลูกนอน %.3f ม. < 0.22 — ช่องบันไดสั้นไป (ต้องยาวขึ้น หรือใช้บันไดกลับทาง/หักฉาก)" % tread)
    if tread > 0.35: warn.append("ลูกนอน %.3f ม. > 0.35 — ช่องบันไดยาวเกิน (ลดความยาวกรอบ)" % tread)
    if w < 0.80: warn.append("บันไดกว้าง %.2f ม. < 0.80 — ช่องบันไดแคบไป" % w)
    if r > 0.20: warn.append("ลูกตั้ง %.3f ม. > 0.20" % r)
    return dict(n=n, riser=r, tread=tread, H=H, flights=flights, landings=landings, w=w, type=typ, zb=zb, zt=zt, box=[x0, y0, x1, y1], warn=warn)


def geometry(st, riser_max=0.18, tread=0.25):
    if st.get("box"): return geometry_box(st, riser_max)
    x1, y1, x2, y2 = (float(st[k]) for k in ("x1", "y1", "x2", "y2"))
    zb, zt, w = float(st["zb"]), float(st["zt"]), float(st.get("w", 1.0))
    H = zt - zb
    if H <= 0.15: raise ValueError("ระดับบน-ล่างของบันไดต้องต่างกันมากกว่า 0.15 ม.")
    n = max(2, math.ceil(H / riser_max - 1e-9)); r = H / n
    typ = st.get("type", "straight")
    flights, landings = [], []
    def flight(p, d, nr, z0, wd=w, side=None):
        run = (nr - 1) * tread if nr > 1 else tread
        q = (p[0] + d[0] * run, p[1] + d[1] * run)
        return dict(a=p, b=q, d=d, n=nr, z0=z0, z1=z0 + nr * r, run=run, w=wd)
    if typ == "straight":
        d = _axis(x2 - x1, y2 - y1)
        flights.append(flight((x1, y1), d, n, zb))
    elif typ == "L":
        n1 = n // 2; n2 = n - n1
        dx, dy = x2 - x1, y2 - y1
        if abs(dx) >= abs(dy): d1, d2 = (math.copysign(1.0, dx), 0.0), (0.0, 1.0 if dy >= 0 else -1.0)
        else: d1, d2 = (0.0, math.copysign(1.0, dy)), (1.0 if dx >= 0 else -1.0, 0.0)
        # flight 1 ends at the landing ; landing w x w ; flight 2 starts from the landing side towards the top point
        f1 = flight((x1, y1), d1, n1 + 1, zb); f1["n"] = n1; f1["z1"] = zb + n1 * r
        L0 = f1["b"]
        lc = (L0[0] + d1[0] * w / 2, L0[1] + d1[1] * w / 2)                        # landing centre (on the walking line)
        landings.append(dict(c=lc, sx=w, sy=w, z=f1["z1"]))
        p2 = (lc[0] + d2[0] * w / 2, lc[1] + d2[1] * w / 2)
        flights += [f1, flight(p2, d2, n2, f1["z1"])]
    elif typ == "U":
        n1 = n // 2; n2 = n - n1
        dx, dy = x2 - x1, y2 - y1
        d1 = _axis(dx, dy)
        perp = (-d1[1], d1[0]); sg = 1.0 if (dx * perp[0] + dy * perp[1]) >= 0 else -1.0
        s = (perp[0] * sg, perp[1] * sg)                                       # second flight on the side of the top point
        gap = 0.10
        f1 = flight((x1, y1), d1, n1 + 1, zb); f1["n"] = n1; f1["z1"] = zb + n1 * r
        L0 = f1["b"]
        lw = 2 * w + gap
        lc = (L0[0] + d1[0] * w / 2 + s[0] * (w + gap) / 2, L0[1] + d1[1] * w / 2 + s[1] * (w + gap) / 2)
        landings.append(dict(c=lc, sx=(w if d1[1] == 0 else lw), sy=(lw if d1[1] == 0 else w), z=f1["z1"]))
        p2 = (L0[0] + s[0] * (w + gap), L0[1] + s[1] * (w + gap))
        flights += [f1, flight(p2, (-d1[0], -d1[1]), n2, f1["z1"])]
    else:
        raise ValueError("ชนิดบันไดไม่รู้จัก: %s" % typ)
    return dict(n=n, riser=r, tread=tread, H=H, flights=flights, landings=landings, w=w, type=typ, zb=zb, zt=zt)

def _near_line(lines, p, d, level_z, z_of_level, tol=0.45):
    """beam line perpendicular to direction d whose axis is within tol of point p (and at the right level)"""
    best = None
    for l in lines:
        if abs(z_of_level(l["level"]) - level_z) > 0.35: continue
        if d[0] != 0 and l["orient"] != "y": continue        # flight along x -> supported by a beam along y
        if d[1] != 0 and l["orient"] != "x": continue
        perp = abs((p[0] if l["orient"] == "y" else p[1]) - l["fixed"]); s = p[1] if l["orient"] == "y" else p[0]
        if perp <= tol and l["a"] - 0.3 <= s <= l["b"] + 0.3 and (best is None or perp < best[0]): best = (perp, l)
    return best[1] if best else None

def _lbeam(L, wD, wL, MAT, PHI_B, PHI_V, BAR_A, fu, vc1=None):
    """landing beam (simply supported between the two landing posts, USD): smallest of 15×30 → 15×40 → 20×40 → 20×50 with 2–3 bars DB12–DB20
    that passes ; stirrups RB6, s ≤ d/2 ; returns the design dict with its check lines"""
    fc, fy, fys = MAT["fc"], MAT["fy"], MAT["fys"]
    for b, h in ((15, 30), (15, 40), (20, 40), (20, 50)):
        wDs = wD + 2400 * b * h / 1e4; wu = fu(wDs, wL); Mu = wu * L ** 2 / 8; Vu = wu * L / 2; d = h - 3.0 - 0.6 - 0.8
        for n, db in ((2, 12), (3, 12), (2, 16), (3, 16), (2, 20), (3, 20)):
            As = n * BAR_A[db]
            if (b - 2 * 3.0 - 2 * 0.6 - n * db / 10) / max(n - 1, 1) < 2.5: continue          # one row, clear gap ≥ 2.5 cm
            a = As * fy / (0.85 * fc * b); phiMn = PHI_B * As * fy * (d - a / 2) / 100
            if phiMn < Mu: continue
            vc = (vc1(d, As / (b * d)) if vc1 else 0.53) * math.sqrt(fc) * b * d
            Av = 2 * BAR_A[6]; s_ = min(d / 2, 20.0)
            if Vu > PHI_V * vc: s_ = min(s_, Av * fys * d / max(Vu / PHI_V - vc, 1e-6))
            s_ = max(5.0, math.floor(s_ / 2.5) * 2.5); phiVn = PHI_V * (vc + Av * fys * d / s_)
            ok = phiMn >= Mu and Vu <= phiVn and Vu / PHI_V - vc <= 2.1 * math.sqrt(fc) * b * d
            chk = [("คานชานพัก %d×%d ซม. ล่าง %d-DB%d: φMn %.0f ≥ Mu %.0f กก.-ม. (wu·L²/8, L %.2f ม.)" % (b, h, n, db, phiMn, Mu, L), phiMn >= Mu),
                   ("คานชานพัก ปลอก RB6@%.3f ม.: φVn %.0f ≥ Vu %.0f กก." % (s_ / 100, phiVn, Vu), Vu <= phiVn)]
            if ok: return dict(b=b, h=h, L=L, wu=wu, Mu=Mu, Vu=Vu, n=n, db=db, top=(2, 12), s=s_ / 100, phiMn=phiMn, phiVn=phiVn, ok=True, chk=chk)
    return dict(b=b, h=h, L=L, wu=wu, Mu=Mu, Vu=Vu, n=n, db=db, top=(2, 12), s=0.10, phiMn=phiMn, phiVn=0.0, ok=False,
                chk=[("คานชานพัก: ช่วง %.2f ม. ยาวเกินขนาดที่ลอง (ถึง 20×50 ซม.) — Mu %.0f กก.-ม." % (L, Mu), False)])


def _lpost(H, PD, PL, MAT, fu):
    """landing post (axial + minimum eccentricity 1.5 + 0.03h cm, ACI 6.6.4.5.4 ; braced, k = 1, moment magnifier δ ; EI = 0.4EcIg/(1+βd)) :
    15×15 4-DB12 → 20×20 4-DB12 → 20×20 4-DB16 → 25×25 4-DB16 ; check Pu/φPn0 + Mc/φMn0 ≤ 1 (linear, conservative) ; ties RB6"""
    fc, fy = MAT["fc"], MAT["fy"]; Ec = 15100 * math.sqrt(fc)
    for b, n, db in ((15, 4, 12), (20, 4, 12), (20, 4, 16), (25, 4, 16), (25, 4, 20)):
        Ab = {12: 1.131, 16: 2.011, 20: 3.142}[db]; Ast = n * Ab; Ag = b * b
        PDs = PD + 2400 * (b / 100) ** 2 * max(H, 0); Pu = fu(PDs, PL); bd = 1.2 * PDs / max(Pu, 1e-6)
        phiP0 = 0.65 * 0.80 * (0.85 * fc * (Ag - Ast) + fy * Ast)
        r = 0.3 * b; lam = 100 * max(H, 0) / r; Ig = b ** 4 / 12; EI = 0.4 * Ec * Ig / (1 + bd); Pc = math.pi ** 2 * EI / (100 * max(H, 0.3)) ** 2
        dlt = 1.0 / (1.0 - Pu / (0.75 * Pc)) if Pu < 0.75 * Pc else 99.0
        Mc = max(dlt, 1.0) * Pu * (1.5 + 0.03 * b) / 100; d = b - 2.5 - 0.6 - db / 20; dp = b - d
        phiM0 = 0.9 * (n / 2) * Ab * fy * (d - dp) / 100
        ratio = Pu / phiP0 + Mc / max(phiM0, 1e-6)
        chk = [("เสาชานพัก %d×%d ซม. %d-DB%d สูง %.2f ม.: Pu/φPn0 + Mc/φMn0 = %.2f ≤ 1 (Pu %.0f กก., δ %.2f, kLu/r %.0f)" % (b, b, n, db, H, ratio, Pu, dlt, lam), ratio <= 1.0 and lam <= 100)]
        if ratio <= 1.0 and lam <= 100: return dict(b=b, n=n, db=db, H=H, Pu=Pu, Mc=Mc, dlt=dlt, lam=lam, ratio=ratio, ok=True, chk=chk)
    return dict(b=b, n=n, db=db, H=H, Pu=Pu, Mc=Mc, dlt=dlt, lam=lam, ratio=ratio, ok=False, chk=chk)


def design(st, lines, z_of_level, MAT, LOAD, KD, KL, PHI_B, PHI_V, BAR_A, fu, vc1=None, fem=False):
    g = geometry(st)
    fc, fy, fys = MAT["fc"], MAT["fy"], MAT["fys"]
    cos = g["tread"] / math.hypot(g["tread"], g["riser"])
    sdl, ll = LOAD["SDL"], LOAD["LL_stair"]
    # span of the governing flight (plan) incl. half of the landing it rests on
    spans = []
    for i, f in enumerate(g["flights"]):
        Lp = f["run"] + (g["w"] / 2 if g["landings"] else 0.0)
        spans.append(Lp)
    Lmax = max(spans)
    # waist: one-way slab, simply supported (ACI 318-19 table 7.3.1.1: h ≥ ℓ/20 × (0.4 + fy/7000) for fy ≠ 4200 ksc) ; ≥ 12 cm
    t_min = max(0.12, math.ceil(Lmax / 20.0 * (0.4 + fy / 7000.0) * 100 - 1e-9) / 100.0)
    # user values from the 3D page (stair window › เหล็กเสริม): t (m), db / s main bars, tdb / ts top bars, ds distribution RB9 spacing (m) ; None = auto
    def _uv(k, lo, hi):
        try:
            v = st.get(k)
            return None if v in (None, "", 0) else min(max(float(v), lo), hi)
        except Exception: return None
    u_t, u_db, u_s, u_tdb, u_ts, u_ds = _uv("t", 0.10, 0.40), _uv("db", 10, 20), _uv("s", 0.05, 0.45), _uv("tdb", 10, 20), _uv("ts", 0.05, 0.45), _uv("ds", 0.05, 0.45)
    t = u_t if u_t else t_min
    wD = 2400 * (t / cos + g["riser"] / 2) + sdl                          # kg/m² plan
    wL = ll
    wu = fu(wD, wL)
    Mu = wu * Lmax ** 2 / 8                                               # kg-m per m width
    FEM = None
    if fem:                    # analysis FEM: flights + landing as one folded plate of shell elements (stairfem) — its moments and support reactions
        import stairfem as _SF
        FEM = _SF.solve(g, t, wD, wL, 2400 * t + sdl, wL, MAT["Ec"] * 1e4)
        _rg = FEM["reg"]
        FEM["Mp"] = max(max(fu(q_["D"]["xp"], q_["L"]["xp"]) for q_ in _rg.values()), max((fu(q_["D"]["yp"], q_["L"]["yp"]) for k_, q_ in _rg.items() if k_ == "land"), default=0.0))
        FEM["Mn"] = max(max(fu(q_["D"]["xn"], q_["L"]["xn"]) for q_ in _rg.values()), max((fu(q_["D"]["yn"], q_["L"]["yn"]) for k_, q_ in _rg.items() if k_ == "land"), default=0.0))
        Mu = FEM["Mp"]
    d = t * 100 - MAT["cover_slab"] - 0.6
    Rn = Mu * 100 / (PHI_B * 100 * d * d)
    rho = 0.85 * fc / fy * (1 - math.sqrt(max(0.0, 1 - 2 * Rn / (0.85 * fc))))
    As_req = max(rho * 100 * d, 0.0018 * 100 * t * 100)
    As_kink = 0.0
    if FEM and g["landings"]:      # FEM hogging at the landing kinks is taken by the crossing bars (= the main bars run on into the other slab's top)
        _Rk = FEM["Mn"] * 100 / (PHI_B * 100 * d * d); As_kink = 0.85 * fc / fy * (1 - math.sqrt(max(0.0, 1 - 2 * _Rk / (0.85 * fc)))) * 100 * d
        As_req = max(As_req, As_kink)
    db_m = int(u_db) if u_db and int(u_db) in BAR_A else 12
    s_main = min(0.20, 3 * t, math.floor(BAR_A[db_m] / As_req * 100 / 2.5) * 2.5 / 100)
    s_main = max(s_main, 0.10)
    if u_s: s_main = u_s
    As = BAR_A[db_m] * 100 / (s_main * 100)
    a_ = As * fy / (0.85 * fc * 100); phiMn = PHI_B * As * fy * (d - a_ / 2) / 100
    Vu = wu * Lmax / 2
    if FEM: Vu = max(Vu, max(fu(*FEM["R"][k_]) for k_ in ("bot", "top")) / g["w"])
    phiVc = PHI_V * (vc1(d, As / (100 * d)) if vc1 else 0.53) * math.sqrt(fc) * 100 * d
    # ---- detailing (external references: ACI 318-19 7.6 / 24.4 / 25.4 ; stair practice — IStructE standard method, SP-34, limit-state texts):
    #   top bars at both supports for the partial fixity of a stair cast with its beams: Mu− = wu·L²/24 (ACI 6.5.2, end integral with support),
    #     As ≥ max(req, 0.0018bt), DB12, from the support face ≥ max(ld, L/4)
    #   distribution (transverse) RB9: As ≥ 0.0020bt (SR24, ACI 24.4.3.2), s ≤ min(5t, 45 cm) ; + 1-RB9 at every step nosing
    #   landing junctions (re-entrant kink): the tension bars must NOT follow the inside corner (they straighten and spall the cover) —
    #     flight bottom bars run on into the landing top, landing bottom bars run on into the flight top, the two sets CROSS and each runs
    #     ≥ max(ld, L/4) past the crossing point ; bottom bars at the lower support anchored into the beam (standard hook)
    ld = max(30.0, fy / (6.70 * math.sqrt(fc)) * db_m / 10.0)             # main bar, ACI 25.4.2.3 (ψt = 1, ψe = 1, cover/spacing ≥ db) cm
    Mneg = wu * Lmax ** 2 / 24
    if FEM: Mneg = max(Mneg, FEM["Mn"])                                  # FEM hogging (landing kinks, continuity) — never below wu·L²/24
    Rn_t = Mneg * 100 / (PHI_B * 100 * d * d); rho_t = 0.85 * fc / fy * (1 - math.sqrt(max(0.0, 1 - 2 * Rn_t / (0.85 * fc))))
    As_top = max(rho_t * 100 * d, 0.0018 * 100 * t * 100)
    db_t = int(u_tdb) if u_tdb and int(u_tdb) in BAR_A else 12
    s_top = max(0.10, min(0.30, 3 * t, math.floor(BAR_A[db_t] / As_top * 100 / 2.5) * 2.5 / 100))
    if u_ts: s_top = u_ts
    ld_t = max(30.0, fy / (6.70 * math.sqrt(fc)) * db_t / 10.0)
    L_top = max(ld_t / 100.0, Lmax / 4.0)
    As_d = 0.0020 * 100 * t * 100
    s_dist = max(0.10, min(0.25, 5 * t, math.floor(BAR_A[9] / As_d * 100 / 2.5) * 2.5 / 100))
    if u_ds: s_dist = u_ds
    L_cross = max(ld / 100.0, Lmax / 4.0)
    As_t_use = BAR_A[db_t] * 100 / (s_top * 100); As_d_use = BAR_A[9] * 100 / (s_dist * 100)
    smax_m, smax_d = min(3 * t, 0.45), min(5 * t, 0.45)
    user = {k: v for k, v in (("t", u_t), ("db", u_db), ("s", u_s), ("tdb", u_tdb), ("ts", u_ts), ("ds", u_ds)) if v}
    chk = [("ท้องบันได t = %.2f ≥ %.2f ม. (L/20·(0.4 + fy/7000), ≥ 0.12)" % (t, t_min), t >= t_min - 1e-6),
           ("เหล็กล่าง DB%d @%.3f: As %.2f ≥ As,req %.2f ตร.ซม./ม." % (db_m, s_main, As, As_req), As >= As_req - 1e-6),
           ("ระยะเหล็กล่าง %.3f ≤ min(3t, 0.45) = %.3f ม." % (s_main, smax_m), s_main <= smax_m + 1e-6),
           *([("เหล็กไขว้รอยต่อชานพัก DB%d @%.3f: As %.2f ≥ As,req %.2f ตร.ซม./ม. (Mu− FEM %.0f)" % (db_m, s_main, As, As_kink, FEM["Mn"]), As >= As_kink - 1e-6)] if As_kink > 0 else []),
           ("เหล็กบน DB%d @%.3f: As %.2f ≥ As,req %.2f ตร.ซม./ม." % (db_t, s_top, As_t_use, As_top), As_t_use >= As_top - 1e-6),
           ("ระยะเหล็กบน %.3f ≤ min(3t, 0.45) = %.3f ม." % (s_top, smax_m), s_top <= smax_m + 1e-6),
           ("เหล็กกระจาย RB9 @%.3f: As %.2f ≥ 0.0020bt %.2f ตร.ซม./ม." % (s_dist, As_d_use, As_d), As_d_use >= As_d - 1e-6),
           ("ระยะเหล็กกระจาย %.3f ≤ min(5t, 0.45) = %.3f ม." % (s_dist, smax_d), s_dist <= smax_d + 1e-6)]
    det = dict(fem=(dict(n=FEM["n"], Mp=FEM["Mp"], Mn=FEM["Mn"], w=FEM["w"], R=FEM["R"], reg=FEM["reg"]) if FEM else None), db=db_m, tdb=db_t, user=user, chk=chk, t_min=t_min, ld=ld, Mneg=Mneg, As_top=As_top, s_top=s_top, L_top=L_top, As_dist=As_d, s_dist=s_dist, L_cross=L_cross, nosing=9,
               txt=["เหล็กล่างหลัก DB%d @%.3f ม. ปลายล่างงอขอฉากฝังในคานรองรับ" % (db_m, s_main),
                    "เหล็กบนที่จุดรองรับทั้งสองปลาย DB%d @%.3f ม. ยาว %.2f ม. จากหน้าคาน (Mu− = %s = %.0f กก.-ม./ม.)" % (db_t, s_top, L_top, ("max(wu·L²/24, FEM)" if FEM else "wu·L²/24"), Mneg),
                    "เหล็กกระจาย RB9 @%.3f ม. (As ≥ 0.0020bt = %.2f ตร.ซม./ม.) + เหล็กจมูกบันได 1-RB9 ทุกขั้น" % (s_dist, As_d),
                    ("รอยต่อท้องบันได–ชานพัก: เหล็กไขว้กัน ห้ามดัดตามมุมหักเข้า — เหล็กล่างช่วงบันไดวิ่งต่อเป็นเหล็กบนชานพัก และเหล็กล่างชานพักวิ่งต่อเป็นเหล็กบนท้องบันได "
                     "ยาวเลยจุดตัดข้างละ ≥ %.2f ม. (max(ld = %.0f ซม., L/4))" % (L_cross, ld)) if g["landings"] else
                    "ปลายบนของท้องบันได: เหล็กล่างวิ่งเข้าพื้น/คานด้านบน ≥ ld = %.0f ซม. ห้ามดัดตามมุมหักเข้า" % ld])
    if FEM: det["txt"].insert(0, "วิเคราะห์ FEM: ท้องบันได + ชานพักเป็นแผ่นพับต่อเนื่อง (shell %d ชิ้น) — Mu+ = %.0f, Mu− = %.0f กก.-ม./ม. (Wood–Armer), แอ่นตัว D+L %.1f มม." % (FEM["n"], FEM["Mp"], FEM["Mn"], FEM["w"]))
    # supports and reactions (service, per stair)
    out_loads, out_pts, notes, posts = [], [], [], []
    W = g["w"]
    def to_line(p, dvec, z, RD, RL, what):
        l = _near_line(lines, p, dvec, z, z_of_level)
        if l is None:
            notes.append("%s ไม่มีคานรองรับใกล้ตำแหน่ง (%.2f, %.2f) ระดับ %+.2f → ถ่ายลงดิน/ฐานบันไดโดยตรง" % (what, p[0], p[1], z)); return None
        s0 = p[1] if l["orient"] == "y" else p[0]
        a, b = max(l["a"], s0 - W / 2), min(l["b"], s0 + W / 2)
        if b - a < 0.05: a, b = max(l["a"], s0 - 0.25), min(l["b"], s0 + 0.25)
        out_loads.append((l["id"], a, b, RD / (b - a), RL / (b - a), "STAIR")); return l["id"]
    fl = g["flights"]
    if not g["landings"]:
        f = fl[0]; RD, RL = wD * f["run"] * W / 2, wL * f["run"] * W / 2
        Rb, Rt = (FEM["R"]["bot"], FEM["R"]["top"]) if FEM else ((RD, RL), (RD, RL))
        sb = to_line(f["a"], f["d"], g["zb"], Rb[0], Rb[1], "ปลายล่างบันได")
        stp = to_line(f["b"], f["d"], g["zt"], Rt[0], Rt[1], "ปลายบนบันได")
        sup = [sb or "ดิน/ฐานบันได", stp or "-"]
    else:
        Ld = g["landings"][0]; A_l = Ld["sx"] * Ld["sy"]
        land_D = (2400 * t + sdl) * A_l; land_L = wL * A_l
        sup = []
        RlandD = land_D; RlandL = land_L
        for i, f in enumerate(fl):
            RD, RL = wD * f["run"] * W / 2, wL * f["run"] * W / 2
            if FEM: RD, RL = FEM["R"]["bot" if i == 0 else "top"]
            if i == 0: sup.append(to_line(f["a"], f["d"], g["zb"], RD, RL, "ปลายล่างบันได") or "ดิน/ฐานบันได")
            else: sup.append(to_line(f["b"], f["d"], g["zt"], RD, RL, "ปลายบนบันได") or "-")
            RlandD += RD; RlandL += RL
        if FEM: RlandD, RlandL = FEM["R"]["land"]                 # FEM: the landing edge reaction (flights' share included)
        # landing beams: legacy = one beam on the far edge, on two landing posts (15x15) down to the floor below ;
        #   st["lbeams"] = landing sides chosen on the page ("x-", "x+", "y-", "y+") — the landing reaction is shared by the chosen sides (by edge length) ;
        #   a side whose line finds columns both ways (st["_lsup"][side], set by the engine) becomes a beam of the frame (land_lines, made by the engine),
        #   the other sides get a landing beam on two posts at their ends (corner posts shared)
        c = Ld["c"]; hx, hy = Ld["sx"] / 2, Ld["sy"] / 2
        zb_ = float(st["zb"]); zbase = zb_ if zb_ > z_of_level("floor") + 0.35 else z_of_level("floor")      # upper-floor stairs: landing posts stand on that floor's beams
        hpost = Ld["z"] - zbase
        SEG = {"x-": ("y", c[0] - hx, c[1] - hy, c[1] + hy), "x+": ("y", c[0] + hx, c[1] - hy, c[1] + hy), "y-": ("x", c[1] - hy, c[0] - hx, c[0] + hx), "y+": ("x", c[1] + hy, c[0] - hx, c[0] + hx)}
        lsides = [q_ for q_ in (st.get("lbeams") or []) if q_ in SEG]
        if not lsides:
            far = (c[0] + fl[0]["d"][0] * hx, c[1] + fl[0]["d"][1] * hy)
            lsides = [("x+" if fl[0]["d"][0] > 0 else "x-") if fl[0]["d"][0] != 0 else ("y+" if fl[0]["d"][1] > 0 else "y-")]; _lsup = {}
        else: _lsup = st.get("_lsup") or {}
        Ltot = sum(SEG[q_][3] - SEG[q_][2] for q_ in lsides); land_lines, lands, PP = [], [], {}
        for q_ in lsides:
            o_, f_, a_, b_ = SEG[q_]; Lq = max(b_ - a_, 0.3); RDq, RLq = RlandD * Lq / Ltot, RlandL * Lq / Ltot
            if _lsup.get(q_):
                land_lines.append(dict(side=q_, o=o_, f=f_, a=a_, b=b_, wD=RDq / Lq, wL=RLq / Lq, z=Ld["z"])); continue
            LBq = _lbeam(Lq, RDq / Lq, RLq / Lq, MAT, PHI_B, PHI_V, BAR_A, fu, vc1)       # landing beam: its share of the landing reaction spread over its span
            p1, p2 = ((f_, a_), (f_, b_)) if o_ == "y" else ((a_, f_), (b_, f_))
            swb = 2400 * LBq["b"] * LBq["h"] / 1e4 * Lq / 2
            for p in (p1, p2):
                k_ = (round(p[0], 3), round(p[1], 3)); v_ = PP.setdefault(k_, [0.0, 0.0]); v_[0] += RDq / 2 + swb; v_[1] += RLq / 2
            lands.append(dict(side=q_, beam=LBq, p1=p1, p2=p2, L=Lq)); chk += LBq["chk"]
        LPOs = {}
        for k_, (PDk, PLk) in PP.items():
            LPO = _lpost(hpost, PDk, PLk, MAT, fu); LPOs[k_] = LPO; chk += [c_ for c_ in LPO["chk"] if c_ not in chk]
            p = k_; PD = PDk + 2400 * (LPO["b"] / 100) ** 2 * max(hpost, 0); PL = PLk
            l = None
            for ln in lines:
                if abs(z_of_level(ln["level"]) - zbase) > 0.35: continue
                perp = abs((p[1] if ln["orient"] == "x" else p[0]) - ln["fixed"]); s = p[0] if ln["orient"] == "x" else p[1]
                if perp <= 0.30 and ln["a"] - 1e-6 <= s <= ln["b"] + 1e-6: l = ln; break
            if l is not None: out_pts.append((l["id"], s, PD, PL, "STAIR", "เสาชานพักบันได %s" % st.get("id", "")))
            else: notes.append("เสาชานพัก (%.2f, %.2f) ไม่มีคานของระดับล่างบันไดรองรับ → ต้องมีคานรับ หรือฐานรากเดี่ยวเล็ก" % (p[0], p[1]))
            posts.append(dict(p=p, h=hpost, P=PD + PL))
        if lands:
            LBM = lands[0]["beam"]; LPO = next(iter(LPOs.values())); det["land"] = dict(beam=LBM, post=LPO)
        det["lands"] = [dict(side=L_["side"], b=L_["beam"]["b"], h=L_["beam"]["h"], n=L_["beam"]["n"], db=L_["beam"]["db"], s=L_["beam"]["s"], L=L_["L"], p1=list(L_["p1"]), p2=list(L_["p2"]), ok=L_["beam"]["ok"]) for L_ in lands]
        det["land_posts"] = [dict(p=list(k_), b=v_["b"], n=v_["n"], db=v_["db"], H=v_["H"], ok=v_["ok"]) for k_, v_ in LPOs.items()]
        det["land_lines"] = land_lines
        for L_ in lands: sup.append("คานชานพักด้าน %s %d×%d บนเสาชานพัก" % (L_["side"], L_["beam"]["b"], L_["beam"]["h"]))
        for L_ in land_lines: sup.append("คานชานพักด้าน %s (คานโครงสร้าง วิ่งถึงเสา)" % L_["side"])
        if LPOs: sup.append("เสาชานพัก %d ต้น" % len(LPOs))
    # quantities
    conc = sum(W * (f["run"] / cos * t + f["n"] * g["riser"] * g["tread"] / 2) for f in fl)
    form = sum(W * f["run"] / cos + 2 * f["n"] * g["riser"] * g["tread"] / 2 + f["n"] * g["riser"] * W for f in fl)
    if g["landings"]:
        Ld = g["landings"][0]; A_l = Ld["sx"] * Ld["sy"]; zb_ = float(st["zb"]); zbase = zb_ if zb_ > z_of_level("floor") + 0.35 else z_of_level("floor")
        conc += A_l * t; form += A_l
        for L_ in det.get("lands") or []: conc += L_["b"] / 100 * L_["h"] / 100 * L_["L"]; form += 2 * L_["h"] / 100 * L_["L"]
        for P_ in det.get("land_posts") or []: conc += (P_["b"] / 100) ** 2 * max(P_["H"], 0); form += 4 * P_["b"] / 100 * max(P_["H"], 0)
    Lpath = sum(f["run"] / cos for f in fl) + (max(g["landings"][0]["sx"], g["landings"][0]["sy"]) if g["landings"] else 0)
    LB = {10: 0.0, 12: 0.0, 16: 0.0, 20: 0.0}                                                         # bar length by DB (m)
    n12 = math.ceil(W / s_main) + 1; LB[db_m] += n12 * (Lpath + 0.60)
    nt12 = math.ceil(W / s_top) + 1; LB[db_t] += nt12 * 2 * (L_top + 0.30)                              # top bars at both supports
    if g["landings"]: LB[db_m] += 2 * n12 * len(g["landings"]) * 2 * L_cross                             # crossing bars at the landing kinks (both sets)
    n9 = math.ceil(Lpath / s_dist) + 1; L9 = n9 * (W + 0.10) + sum(f["n"] for f in fl) * (W + 0.10)
    L6 = 0.0
    if g["landings"]:                     # landing beams on posts (main + 2-DB12 top + RB6 stirrups) and the posts (bars + RB6 ties @0.15)
        for LB_ in det.get("lands") or []:
            Lb_ = LB_["L"] + 0.30; LB[LB_["db"]] = LB.get(LB_["db"], 0.0) + LB_["n"] * Lb_; LB[12] += 2 * Lb_
            L6 += (math.ceil(LB_["L"] / LB_["s"]) + 1) * 2 * (LB_["b"] + LB_["h"] - 8) / 100
        for LP_ in det.get("land_posts") or []:
            Hp = max(LP_["H"], 0) + 0.60; LB[LP_["db"]] = LB.get(LP_["db"], 0.0) + LP_["n"] * Hp
            L6 += (math.ceil(max(LP_["H"], 0) / 0.15) + 1) * 4 * (LP_["b"] - 5) / 100
    UW = {10: 0.617, 12: 0.888, 16: 1.578, 20: 2.466}
    q = dict(conc=conc, form=form, w12=LB[12] * 0.888, w16=LB[16] * 1.578, w10=LB[10] * 0.617, w20=LB[20] * 2.466, w9=L9 * 0.499,
             L12=LB[12], L16=LB[16], L10=LB[10], L20=LB[20], L9=L9, w6=L6 * 0.222, L6=L6)
    return dict(det=det, id=st.get("id", "ST1"), st=st, g=g, t=t, cos=cos, wD=wD, wL=wL, wu=wu, L=Lmax, Mu=Mu, d=d, Rn=Rn, rho=rho, As_req=As_req,
                s_main=s_main, As=As, phiMn=phiMn, Vu=Vu, phiVc=phiVc, ok=phiMn >= Mu and Vu <= phiVc and all(c_[1] for c_ in chk), loads=out_loads, pts=out_pts,
                notes=notes, sup=sup, posts=posts, q=q, land_lines=det.get("land_lines") or [])

TYPES = {"straight": "บันไดช่วงเดียว", "L": "บันไดหักฉาก (ชานพักกลาง)", "U": "บันไดกลับทาง (ชานพักเต็มกว้าง)"}
