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
Design per metre width (USD): wu L²/8, ρ, main bars DB12 and distribution RB9@0.20, shear check."""
import math

def _axis(dx, dy):
    return ((1.0 if dx >= 0 else -1.0), 0.0) if abs(dx) >= abs(dy) else (0.0, (1.0 if dy >= 0 else -1.0))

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
        g = float(st.get("gap", 0.10)); w = (Wb - g) / 2.0; Ld = min(w, 0.45 * Lb); Lr = Lb - Ld
        n1 = n // 2; n2 = n - n1; tr = Lr / max(n1, n2 - 1, 1)
        cA = c0 + w / 2 if side == "lo" else c1 - w / 2; cB = c1 - w / 2 if side == "lo" else c0 + w / 2
        edge = far - sg * Ld                                            # landing edge (flights end / start here)
        f1 = fl(P(edge - sg * n1 * tr, cA), d, n1, zb, w, tr)
        landings.append(dict(c=P(edge + sg * Ld / 2, (c0 + c1) / 2), sx=(Ld if A == "x" else Wb), sy=(Wb if A == "x" else Ld), z=f1["z1"]))
        f2 = fl(P(edge, cB), dn, n2 - 1, f1["z1"], w, tr); f2["n"] = n2; f2["z1"] = zt
        flights += [f1, f2]
    elif typ == "L":
        w = min(float(st.get("w") or 1.0), 0.6 * Lb, 0.6 * Wb); L1, L2 = Lb - w, Wb - w
        tr = (L1 + L2) / max(n - 1, 1); n1 = max(1, min(n - 2, round(L1 / tr))); n2 = n - n1
        cS = c0 + w / 2 if side == "lo" else c1 - w / 2; dc = 1.0 if side == "lo" else -1.0      # flight 2 runs across, away from flight 1's side
        tr1 = L1 / n1; tr2 = L2 / max(n2 - 1, 1); tr = (tr1 + tr2) / 2
        f1 = fl(P(far - sg * w - sg * n1 * tr1, cS), d, n1, zb, w, tr1)
        landings.append(dict(c=P(far - sg * w / 2, cS), sx=w, sy=w, z=f1["z1"]))
        d2 = (0.0, dc) if A == "x" else (dc, 0.0)
        f2 = fl(P(far - sg * w / 2, cS + dc * w / 2), d2, n2 - 1, f1["z1"], w, tr2); f2["n"] = n2; f2["z1"] = zt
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

def design(st, lines, z_of_level, MAT, LOAD, KD, KL, PHI_B, PHI_V, BAR_A, fu, vc1=None):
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
    t = max(0.12, math.ceil(Lmax / 25.0 * 100 - 1e-9) / 100.0)           # waist ≥ L/25 (simply supported), ≥ 12 cm
    wD = 2400 * (t / cos + g["riser"] / 2) + sdl                          # kg/m² plan
    wL = ll
    wu = fu(wD, wL)
    Mu = wu * Lmax ** 2 / 8                                               # kg-m per m width
    d = t * 100 - MAT["cover_slab"] - 0.6
    Rn = Mu * 100 / (PHI_B * 100 * d * d)
    rho = 0.85 * fc / fy * (1 - math.sqrt(max(0.0, 1 - 2 * Rn / (0.85 * fc))))
    As_req = max(rho * 100 * d, 0.0018 * 100 * t * 100)
    s_main = min(0.20, 3 * t, math.floor(BAR_A[12] / As_req * 100 / 2.5) * 2.5 / 100)
    s_main = max(s_main, 0.10)
    As = BAR_A[12] * 100 / (s_main * 100)
    a_ = As * fy / (0.85 * fc * 100); phiMn = PHI_B * As * fy * (d - a_ / 2) / 100
    Vu = wu * Lmax / 2; phiVc = PHI_V * (vc1(d, As / (100 * d)) if vc1 else 0.53) * math.sqrt(fc) * 100 * d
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
        sb = to_line(f["a"], f["d"], g["zb"], RD, RL, "ปลายล่างบันได")
        stp = to_line(f["b"], f["d"], g["zt"], RD, RL, "ปลายบนบันได")
        sup = [sb or "ดิน/ฐานบันได", stp or "-"]
    else:
        Ld = g["landings"][0]; A_l = Ld["sx"] * Ld["sy"]
        land_D = (2400 * t + sdl) * A_l; land_L = wL * A_l
        sup = []
        RlandD = land_D; RlandL = land_L
        for i, f in enumerate(fl):
            RD, RL = wD * f["run"] * W / 2, wL * f["run"] * W / 2
            if i == 0: sup.append(to_line(f["a"], f["d"], g["zb"], RD, RL, "ปลายล่างบันได") or "ดิน/ฐานบันได")
            else: sup.append(to_line(f["b"], f["d"], g["zt"], RD, RL, "ปลายบนบันได") or "-")
            RlandD += RD; RlandL += RL
        # landing beam on two landing posts (15x15) down to the ground beams
        c = Ld["c"]; hx, hy = Ld["sx"] / 2, Ld["sy"] / 2
        far = (c[0] + fl[0]["d"][0] * hx, c[1] + fl[0]["d"][1] * hy)
        if fl[0]["d"][0] != 0: p1, p2 = (far[0], c[1] - hy), (far[0], c[1] + hy)
        else: p1, p2 = (c[0] - hx, far[1]), (c[0] + hx, far[1])
        zb_ = float(st["zb"]); zbase = zb_ if zb_ > z_of_level("floor") + 0.35 else z_of_level("floor")      # upper-floor stairs: landing posts stand on that floor's beams
        hpost = Ld["z"] - zbase
        for p in (p1, p2):
            PD = RlandD / 2 + 2400 * 0.15 * 0.15 * max(hpost, 0) + 2400 * 0.15 * 0.30 * max(Ld["sx"], Ld["sy"]) / 2; PL = RlandL / 2
            l = None
            for ln in lines:
                if abs(z_of_level(ln["level"]) - zbase) > 0.35: continue
                perp = abs((p[1] if ln["orient"] == "x" else p[0]) - ln["fixed"]); s = p[0] if ln["orient"] == "x" else p[1]
                if perp <= 0.30 and ln["a"] - 1e-6 <= s <= ln["b"] + 1e-6: l = ln; break
            if l is not None: out_pts.append((l["id"], s, PD, PL, "STAIR", "เสาชานพักบันได %s" % st.get("id", "")))
            else: notes.append("เสาชานพัก (%.2f, %.2f) ไม่มีคานของระดับล่างบันไดรองรับ → ต้องมีคานรับ หรือฐานรากเดี่ยวเล็ก (ชั้นล่าง) (P = %.0f กก.)" % (p[0], p[1], PD + PL))
            posts.append(dict(p=p, h=hpost, P=PD + PL))
        sup.append("คานชานพัก 15×30 + เสาชานพัก 15×15 ×2")
    # quantities
    conc = sum(W * (f["run"] / cos * t + f["n"] * g["riser"] * g["tread"] / 2) for f in fl)
    form = sum(W * f["run"] / cos + 2 * f["n"] * g["riser"] * g["tread"] / 2 + f["n"] * g["riser"] * W for f in fl)
    if g["landings"]:
        Ld = g["landings"][0]; A_l = Ld["sx"] * Ld["sy"]; zb_ = float(st["zb"]); zbase = zb_ if zb_ > z_of_level("floor") + 0.35 else z_of_level("floor")
        conc += A_l * t + 0.15 * 0.30 * max(Ld["sx"], Ld["sy"]) + 2 * 0.15 * 0.15 * max(Ld["z"] - zbase, 0)
        form += A_l + 2 * 0.30 * max(Ld["sx"], Ld["sy"]) + 2 * 4 * 0.15 * max(Ld["z"] - zbase, 0)
    Lpath = sum(f["run"] / cos for f in fl) + (max(g["landings"][0]["sx"], g["landings"][0]["sy"]) if g["landings"] else 0)
    n12 = math.ceil(W / s_main) + 1; L12 = n12 * (Lpath + 0.60)
    n9 = math.ceil(Lpath / 0.20) + 1; L9 = n9 * (W + 0.10) + sum(f["n"] for f in fl) * (W + 0.10)
    q = dict(conc=conc, form=form, w12=L12 * 0.888, w9=L9 * 0.499, L12=L12, L9=L9)
    return dict(id=st.get("id", "ST1"), st=st, g=g, t=t, cos=cos, wD=wD, wL=wL, wu=wu, L=Lmax, Mu=Mu, d=d, Rn=Rn, rho=rho, As_req=As_req,
                s_main=s_main, As=As, phiMn=phiMn, Vu=Vu, phiVc=phiVc, ok=phiMn >= Mu and Vu <= phiVc, loads=out_loads, pts=out_pts,
                notes=notes, sup=sup, posts=posts, q=q)

TYPES = {"straight": "บันไดช่วงเดียว", "L": "บันไดหักฉาก (ชานพักกลาง)", "U": "บันไดกลับทาง (ชานพักเต็มกว้าง)"}
