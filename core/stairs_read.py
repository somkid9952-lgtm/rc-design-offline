# -*- coding: utf-8 -*-
"""Stairs read from CAD plans (6D): treads → flights → straight / L / U stair for the automatic stair design (stairs.py),
and the stair outline lines that the beam reader took for beams.
  treads  = closed thin rectangles (0.6–2.6 m × 0.18–0.40 m) or parallel lines 0.6–2.6 m long, equally spaced 0.18–0.40 m ;
  flight  = ≥ 4 treads with the same ends, steady spacing ; the arrow text UP / ขึ้น (or DN / ลง) marks the bottom (top) end ;
  stair   = one flight (straight), two parallel flights side by side (U, landing at the far end of flight 1), two perpendicular flights (L).
detect(D, bbox, k, xf) → [dict(type, x1, y1, x2, y2, w, flights, box, up_known)] in model coordinates (xf: drawing → model)."""
import math, re

UP_RX = re.compile(r"^\s*(UP|ขึ้น)\s*$", re.I); DN_RX = re.compile(r"^\s*(DN|DOWN|ลง)\s*$", re.I)


def _treads(D, bbox, k):
    x0, y0, x1, y1 = bbox; inb = lambda p: x0 <= p[0] <= x1 and y0 <= p[1] <= y1; out = []
    for p in D["P"]:
        if not p["closed"] or len(p["pts"]) not in (4, 5) or not inb(p["pts"][0]): continue
        xs = [q[0] for q in p["pts"][:4]]; ys = [q[1] for q in p["pts"][:4]]; w, h = (max(xs) - min(xs)) * k, (max(ys) - min(ys)) * k
        if 0.6 <= w <= 2.6 and 0.18 <= h <= 0.40:            # tread rectangle: one edge each side
            out += [("x", min(ys), min(xs), max(xs)), ("x", max(ys), min(xs), max(xs))]
        elif 0.6 <= h <= 2.6 and 0.18 <= w <= 0.40:
            out += [("y", min(xs), min(ys), max(ys)), ("y", max(xs), min(ys), max(ys))]
    for l in D["L"]:
        if not (inb(l["a"]) and inb(l["b"])): continue
        (ax, ay), (bx, by) = l["a"], l["b"]
        if abs(ay - by) * k < 0.01 and 0.6 <= abs(ax - bx) * k <= 2.6: out.append(("x", (ay + by) / 2, min(ax, bx), max(ax, bx)))
        elif abs(ax - bx) * k < 0.01 and 0.6 <= abs(ay - by) * k <= 2.6: out.append(("y", (ax + bx) / 2, min(ay, by), max(ay, by)))
    seen, uniq = set(), []
    for t in out:
        key = (t[0], round(t[1] * k, 2), round(t[2] * k, 1), round(t[3] * k, 1))
        if key not in seen: seen.add(key); uniq.append(t)
    return uniq


def _flights(T, k):
    """runs of tread edges with the same ends and a steady spacing"""
    fl = []; used = set()
    for o in "xy":
        ts = sorted([t for t in T if t[0] == o], key=lambda t: t[1])
        for i, t in enumerate(ts):
            if i in used: continue
            run = [i]
            for j in range(i + 1, len(ts)):
                if j in used: continue
                u = ts[j]; last = ts[run[-1]]; gap = (u[1] - last[1]) * k
                step = (last[1] - ts[run[-2]][1]) * k if len(run) >= 2 else None
                m_ = round(gap / step) if step else 1                     # treads hidden by a break line / label: gap = 2–4 steps
                if gap > 1.50: break
                if abs(u[2] - t[2]) * k > 0.10 or abs(u[3] - t[3]) * k > 0.10 or gap < 0.17: continue       # other lines in between do not stop the run
                if gap > 0.42 and not (step and 2 <= m_ <= 4 and abs(gap - m_ * step) <= 0.05): break
                if step and abs(gap - m_ * step) > 0.05: continue
                run.append(j)
            if len(run) >= 5:                              # ≥ 5 edges = ≥ 4 treads
                used.update(run); r = [ts[q] for q in run]
                st_ = min((r[i_ + 1][1] - r[i_][1]) for i_ in range(len(r) - 1))
                fl.append(dict(o=o, c0=r[0][1], c1=r[-1][1], a=min(q[2] for q in r), b=max(q[3] for q in r), n=int(round((r[-1][1] - r[0][1]) / st_)) + 1, step=st_))
    return fl


def fkey(f):
    """a flight's identity in model coordinates (to tell a flight already used by the stair of the level below)"""
    return (f["d"], round(f["lo"], 1), round(f["hi"], 1), round(f["s0"], 1), round(f["s1"], 1))


def mflights(D, bbox, k, xf):
    """the flights of one plan in model coordinates (see detect)"""
    T = _treads(D, bbox, k); F = _flights(T, k)
    MF = []
    for f in F:
        if f["o"] == "x": p, q = xf(f["a"], f["c0"]), xf(f["b"], f["c1"])
        else: p, q = xf(f["c0"], f["a"]), xf(f["c1"], f["b"])
        lo_x, hi_x, lo_y, hi_y = min(p[0], q[0]), max(p[0], q[0]), min(p[1], q[1]), max(p[1], q[1]); run_y = f["o"] == "x"
        MF.append(dict(d="y" if run_y else "x", lo=float(lo_x if run_y else lo_y), hi=float(hi_x if run_y else hi_y), s0=float(lo_y if run_y else lo_x), s1=float(hi_y if run_y else hi_x), n=f["n"], F=f))
    return [f for f in MF if f["hi"] - f["lo"] >= 0.6]


def detect(D, bbox, k, xf, mates=None, skip=None):
    """mates: flights of the plan of the level above (mflights) — a flight of this plan with no partner of its own is paired with one of them
    (the plan of a storey often draws only the lower flight in full and the upper one cut by a break line ; the plan above draws the upper flight) ;
    the flights so used are returned in rec["used"] (fkey) so the level above does not take them for a stair of its own.  skip: fkeys to leave out."""
    T = _treads(D, bbox, k); F = _flights(T, k)
    if not F: return []
    x0, y0, x1, y1 = bbox
    txt = [(t["t"].strip(), xf(t["x"], t["y"])) for t in D["T"] if x0 <= t["x"] <= x1 and y0 <= t["y"] <= y1 and (UP_RX.match(t["t"]) or DN_RX.match(t["t"]))]
    # flights in model coordinates: run axis d ('x' or 'y' in the model), across = [lo, hi], along = [s0, s1]
    MF = []
    for f in F:
        if f["o"] == "x":   # tread edges horizontal in the drawing → flight runs along the drawing y
            p, q = xf(f["a"], f["c0"]), xf(f["b"], f["c1"])
        else:
            p, q = xf(f["c0"], f["a"]), xf(f["c1"], f["b"])
        lo_x, hi_x, lo_y, hi_y = min(p[0], q[0]), max(p[0], q[0]), min(p[1], q[1]), max(p[1], q[1])
        run_y = abs((lo_y - hi_y)) > abs(hi_x - lo_x) if f["o"] == "x" else False
        run_y = f["o"] == "x"                               # drawing y ↔ model y (flipped), drawing x ↔ model x
        MF.append(dict(d="y" if run_y else "x", lo=lo_x if run_y else lo_y, hi=hi_x if run_y else hi_y, s0=lo_y if run_y else lo_x, s1=hi_y if run_y else hi_x, n=f["n"], F=f))
    MF = [f for f in MF if f["hi"] - f["lo"] >= 0.6 and not (skip and fkey(f) in skip)]
    res = []; left = list(range(len(MF))); used_up = set()
    def ends(f):                                            # the two end points on the walking line
        m = (f["lo"] + f["hi"]) / 2
        return ((m, f["s0"]), (m, f["s1"])) if f["d"] == "y" else ((f["s0"], m), (f["s1"], m))
    def near_txt(pt, rx):
        best = None
        for t, q in txt:
            if rx.match(t):
                dd = math.hypot(q[0] - pt[0], q[1] - pt[1])
                if dd < 2.5 and (best is None or dd < best): best = dd
        return best
    while left:
        i = left.pop(0); f = MF[i]; mate = None
        for j in left:
            g = MF[j]
            if g["d"] == f["d"] and min(f["s1"], g["s1"]) - max(f["s0"], g["s0"]) > 0.3 and (0 <= g["lo"] - f["hi"] <= 0.8 or 0 <= f["lo"] - g["hi"] <= 0.8): mate = (j, "U"); break
            if g["d"] != f["d"]:
                ef, eg = ends(f), ends(g)
                if min(math.hypot(a[0] - b[0], a[1] - b[1]) for a in ef for b in eg) <= max(f["hi"] - f["lo"], g["hi"] - g["lo"]) + 0.6: mate = (j, "L"); break
        upm = None
        if mate is None and mates:                           # partner drawn in the plan of the level above
            for g in mates:
                if fkey(g) in used_up: continue
                if g["d"] == f["d"] and min(f["s1"], g["s1"]) - max(f["s0"], g["s0"]) > 0.3 and (0 <= g["lo"] - f["hi"] <= 0.8 or 0 <= f["lo"] - g["hi"] <= 0.8): upm = (g, "U"); break
                if g["d"] != f["d"]:
                    ef, eg = ends(f), ends(g)
                    if min(math.hypot(a[0] - b[0], a[1] - b[1]) for a in ef for b in eg) <= max(f["hi"] - f["lo"], g["hi"] - g["lo"]) + 0.6: upm = (g, "L"); break
        fs = [f] + ([MF[mate[0]]] if mate else []) + ([upm[0]] if upm else [])
        if mate: left.remove(mate[0])
        if upm: used_up.add(fkey(upm[0])); mate = (None, upm[1])
        # bottom end: the flight end nearest to an UP text (else farthest from a DN text) ; flight 1 = the flight owning it
        cand = [(fi, e) for fi, ff in enumerate(fs) for e in ends(ff)]
        sc = []
        for fi, e in cand:
            u = near_txt(e, UP_RX); dn = near_txt(e, DN_RX)
            sc.append(((u if u is not None else 9.0) - (0 if dn is None else 0) , fi, e))
        up_known = any(near_txt(e, UP_RX) is not None or near_txt(e, DN_RX) is not None for _, e in cand)
        sc.sort(key=lambda t: t[0]); _, fi, start = sc[0]
        if upm:                                              # lower flight from this plan = flight 1 ; it starts at its end away from the upper flight
            fi = 0; eg = ends(fs[1]); start = max(ends(fs[0]), key=lambda e: min(math.hypot(e[0] - b[0], e[1] - b[1]) for b in eg))
        f1 = fs[fi]; f2 = fs[1 - fi] if len(fs) > 1 else None
        e1 = ends(f1); top1 = e1[1] if e1[0] == start else e1[0]
        w = min(ff["hi"] - ff["lo"] for ff in fs)
        if f2 is None: typ, end = "straight", top1
        elif mate[1] == "U":
            typ = "U"; e2 = ends(f2); end = max(e2, key=lambda e: math.hypot(e[0] - start[0], e[1] - start[1]))     # stairs.py U: top point beyond the start along the run (flight 2 on its side)
        else:
            typ = "L"; e2 = ends(f2); end = max(e2, key=lambda e: math.hypot(e[0] - top1[0], e[1] - top1[1]))
        xs = [v for ff in fs for v in ((ff["lo"], ff["hi"]) if ff["d"] == "y" else (ff["s0"], ff["s1"]))]
        ys = [v for ff in fs for v in ((ff["s0"], ff["s1"]) if ff["d"] == "y" else (ff["lo"], ff["hi"]))]
        box = [min(xs), min(ys), max(xs), max(ys)]
        if typ == "U":                                       # the landing beyond the top of flight 1 (an L's flights already enclose its corner landing)
            dv = (top1[0] - start[0], top1[1] - start[1]); L_ = math.hypot(*dv) or 1.0; ext = (dv[0] / L_ * w, dv[1] / L_ * w)
            box = [min(box[0], box[0] + ext[0]), min(box[1], box[1] + ext[1]), max(box[2], box[2] + ext[0]), max(box[3], box[3] + ext[1])]
        rec = dict(type=typ, x1=round(start[0], 3), y1=round(start[1], 3), x2=round(end[0], 3), y2=round(end[1], 3), w=round(w, 2),
                   flights=len(fs), treads=sum(ff["n"] - 1 for ff in fs), risers=sum(ff["n"] for ff in fs), box=[round(v, 3) for v in box], up_known=up_known or bool(upm),
                   used=[fkey(upm[0])] if upm else [], upper=bool(upm),
                   rects=[[round(v, 3) for v in ((ff["lo"], ff["s0"], ff["hi"], ff["s1"]) if ff["d"] == "y" else (ff["s0"], ff["lo"], ff["s1"], ff["hi"]))] for ff in fs])
        if typ == "U":
            try: rec.update(_u_box(D, bbox, k, xf, fs, fi if not up_known else None, up_known, start))
            except Exception: pass
        elif typ == "L":                                     # the stair well for stairs.geometry_box: flights + landing ; flight 1 on the "side" of the box across its run
            d1 = f1["d"]; dv = (top1[0] - start[0], top1[1] - start[1]); s1_ = 1 if (dv[0] if d1 == "x" else dv[1]) > 0 else -1
            gx = [v for ff in fs for v in ((ff["lo"], ff["hi"]) if ff["d"] == "y" else (ff["s0"], ff["s1"]))]; gy = [v for ff in fs for v in ((ff["s0"], ff["s1"]) if ff["d"] == "y" else (ff["lo"], ff["hi"]))]
            gb = [min(gx), min(gy), max(gx), max(gy)]
            alo = gb[1] if d1 == "x" else gb[0]
            e2 = ends(f2); far2 = max(e2, key=lambda e: math.hypot(e[0] - top1[0], e[1] - top1[1])); near2 = min(e2, key=lambda e: math.hypot(e[0] - top1[0], e[1] - top1[1]))
            d2 = f2["d"]; s2_ = 1 if ((far2[0] - near2[0]) if d2 == "x" else (far2[1] - near2[1])) > 0 else -1
            rec.update(geom_box=[round(v, 3) for v in gb], up=d1 + ("+" if s1_ > 0 else "-"), up2=d2 + ("+" if s2_ > 0 else "-"), side="lo" if abs(f1["lo"] - alo) < 0.05 else "hi", n1=int(f1["n"]),
                       **({"w2": round(f2["hi"] - f2["lo"], 2)} if abs((f2["hi"] - f2["lo"]) - (f1["hi"] - f1["lo"])) > 0.05 else {}))
        elif typ == "straight":
            f_ = fs[0]; e_ = ends(f_); far_ = e_[1] if e_[0] == start else e_[0]
            rec.update(geom_box=[round(v, 3) for v in ((f_["lo"], f_["s0"] - (f_["F"].get("step", 0.25) * k if False else 0), f_["hi"], f_["s1"]) if f_["d"] == "y" else (f_["s0"], f_["lo"], f_["s1"], f_["hi"]))],
                       up=f_["d"] + ("+" if (far_[0] - start[0] + far_[1] - start[1]) > 0 else "-"))
        res.append(rec)
    return res


def _u_box(D, bbox, k, xf, fs, fi_text, up_known, start_text):
    """U stair read as a stair well: the landing end = where the walking line crosses from one flight to the other (a short line across
    both flight centres beyond the treads) ; landing depth = to the next line spanning both flights (beam / wall), else the flight width ;
    flight 1 = the flight cut by the break line (diagonal), else the one nearest the UP text.  → geom_box (model), up, side"""
    x0, y0, x1, y1 = bbox; F = [f["F"] for f in fs]; o = F[0]["o"]
    if any(f["o"] != o for f in F): return {}
    # drawing coords: run along drawing y when o == 'x' (tread edges horizontal)
    A0 = min(f["a"] for f in F); B0 = max(f["b"] for f in F); C0 = min(f["c0"] for f in F); C1 = max(f["c1"] for f in F)
    cen = sorted(((f["a"] + f["b"]) / 2) for f in F)
    H = [l for l in D["L"] if x0 <= l["a"][0] <= x1 and y0 <= l["a"][1] <= y1]
    def across(l):          # a line across the flights (parallel to the treads): its across-range and its position along the run
        (ax, ay), (bx, by) = l["a"], l["b"]
        if o == "x" and abs(ay - by) * k < 0.01: return min(ax, bx), max(ax, bx), (ay + by) / 2
        if o == "y" and abs(ax - bx) * k < 0.01: return min(ay, by), max(ay, by), (ax + bx) / 2
        return None
    walk = {"lo": None, "hi": None}; span = {"lo": [], "hi": []}
    for l in H:
        q = across(l)
        if not q: continue
        u0, u1, v = q
        for end, inside in (("hi", C1 + 0.05 / k < v <= C1 + 2.0 / k), ("lo", C0 - 2.0 / k <= v < C0 - 0.05 / k)):
            if not inside: continue
            if u0 >= cen[0] - 0.45 / k and u1 <= cen[-1] + 0.45 / k and (u1 - u0) >= 0.6 * (cen[-1] - cen[0]): walk[end] = v
            if u0 <= A0 + 0.15 / k and u1 >= B0 - 0.15 / k: span[end].append(abs(v - (C1 if end == "hi" else C0)))
    land = "hi" if walk["hi"] is not None and walk["lo"] is None else "lo" if walk["lo"] is not None and walk["hi"] is None else None
    if land is None: return {}
    wdr = min((f["b"] - f["a"]) for f in F) * k
    dep = [d_ * k for d_ in span[land] if 0.6 <= d_ * k <= 2.2]; Ld = min(dep) if dep else wdr
    # flight 1: cut by a diagonal (break line)
    def cut(f):
        for l in H:
            (ax, ay), (bx, by) = l["a"], l["b"]
            if abs(ax - bx) * k < 0.05 or abs(ay - by) * k < 0.05: continue
            mx, my = (ax + bx) / 2, (ay + by) / 2
            if o == "x" and f["a"] - 0.1 / k <= mx <= f["b"] + 0.1 / k and f["c0"] <= my <= f["c1"]: return True
            if o == "y" and f["a"] - 0.1 / k <= my <= f["b"] + 0.1 / k and f["c0"] <= mx <= f["c1"]: return True
        return False
    cutf = [i for i, f in enumerate(F) if cut(f)]
    i1 = cutf[0] if len(cutf) == 1 else (fi_text if fi_text is not None else 0)
    # drawing box → model box
    lo_run, hi_run = (C0, C1 + Ld / k) if land == "hi" else (C0 - Ld / k, C1)
    if o == "x": p, q = xf(A0, lo_run), xf(B0, hi_run); s_ = xf(F[i1]["a"], (C0 if land == "hi" else C1)); e_ = xf(F[i1]["a"], (C1 if land == "hi" else C0))
    else: p, q = xf(lo_run, A0), xf(hi_run, B0); s_ = xf((C0 if land == "hi" else C1), F[i1]["a"]); e_ = xf((C1 if land == "hi" else C0), F[i1]["a"])
    gb = [min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])]
    run_axis = "y" if abs(e_[1] - s_[1]) > abs(e_[0] - s_[0]) else "x"
    up = run_axis + ("+" if (e_[1] - s_[1] if run_axis == "y" else e_[0] - s_[0]) > 0 else "-")
    c1m = xf((F[i1]["a"] + F[i1]["b"]) / 2, (C0 + C1) / 2) if o == "x" else xf((C0 + C1) / 2, (F[i1]["a"] + F[i1]["b"]) / 2)
    cmid = (gb[0] + gb[2]) / 2 if run_axis == "y" else (gb[1] + gb[3]) / 2
    side = "lo" if (c1m[0] if run_axis == "y" else c1m[1]) < cmid else "hi"
    gap = max(0.0, ((max(f["a"] for f in F) - min(f["b"] for f in F)) * k)) if len(F) == 2 else 0.10
    return dict(geom_box=[round(v, 3) for v in gb], up=up, side=side, gap=round(min(gap, 0.6), 3), land_depth=round(Ld, 3))


def spurious_lines(lines, box, cols, tol=0.15, rects=None):
    """beam lines the reader took from the stair outline: ≥ 80 % inside the stair box and not running column to column ;
    rects (an L stair: one per flight): the line must be ≥ 80 % inside one flight — the empty corner of an L's box keeps its beams"""
    if rects:
        out = []
        for r in rects:
            for q in spurious_lines(lines, r, cols, tol):
                if q not in out: out.append(q)
        return out
    bx0, by0, bx1, by1 = box[0] - tol, box[1] - tol, box[2] + tol, box[3] + tol; out = []
    for l in lines:
        if l["orient"] == "x":
            if not (by0 <= l["fixed"] <= by1): continue
            ins = max(0.0, min(l["b"], bx1) - max(l["a"], bx0))
        else:
            if not (bx0 <= l["fixed"] <= bx1): continue
            ins = max(0.0, min(l["b"], by1) - max(l["a"], by0))
        if ins < 0.8 * (l["b"] - l["a"]): continue
        ncol = sum(1 for s in l["sups"] if s[0] in cols)
        if ncol >= 2 and abs(l["sups"][0][1] - l["a"]) < 0.05 and abs(l["sups"][-1][1] - l["b"]) < 0.05 and (l["b"] - l["a"]) > 2.0: continue
        out.append(l["id"])
    return out
