# -*- coding: utf-8 -*-
"""Lift shafts read from a structural plan (DXF / DWG) → lift cores (engine "swalls" kind "core").
detect(D, bbox, k, xf) → [dict(cx, cy, Lx, Ly, t, door, door_w, how, notes)] in model coordinates (m ; t in cm ; Lx × Ly = clear shaft size)
  1. lift geometry: lines / polylines on a layer or in a block whose name says lift (LIFT, ELEV, ลิฟต์, ลิฟท์ …) ; else, around a text that says
     lift, the lines of any (non grid / dimension / text) layer within 2.5 m ;
  2. the pieces are grouped (touching within 0.15 m) ; a group whose outline is 1.0–4.5 m on both sides is a shaft ;
  3. wall thickness = the gap between the outer face and the next parallel line inside it (8–40 cm), the median of the four sides
     (none found → 20 cm, reported) ; clear size = outline − 2 t ;
  4. door: a side whose outer face line leaves a gap ≥ 0.6 m → that side (N / S / E / W in the model = +y / −y / +x / −x), width = the gap ;
     no gap → closed box (reported: set the door side on the model page)."""
import re, math, statistics

NAME_RX = re.compile(r"LIFT|ELEV|ELV\b|ลิฟ", re.I)            # layer / block names
TEXT_RX = re.compile(r"^\s*(LIFT|ELEVATOR|ELEV\.?|ลิฟ)(?![A-Za-z])", re.I)        # Thai: ลิฟต์ / ลิฟท์ / ลิฟ (no \b: the tone mark is not a word letter)
SKIP_RX = re.compile(r"GRID|DIM|TEXT|AXIS|HATCH|BUB|TITLE|ANNO", re.I)


def _segs(D, bbox, k, pick):
    """axis-aligned segments (drawing units) inside bbox from lines / polylines that pick(layer, blk) accepts"""
    x0, y0, x1, y1 = bbox; out = []; tol = 0.01 / k
    def add(p, q):
        if not (x0 <= p[0] <= x1 and y0 <= p[1] <= y1 and x0 <= q[0] <= x1 and y0 <= q[1] <= y1): return
        if abs(p[0] - q[0]) < tol and abs(p[1] - q[1]) > tol: out.append(("v", (p[0] + q[0]) / 2, min(p[1], q[1]), max(p[1], q[1])))
        elif abs(p[1] - q[1]) < tol and abs(p[0] - q[0]) > tol: out.append(("h", (p[1] + q[1]) / 2, min(p[0], q[0]), max(p[0], q[0])))
    for l in D["L"]:
        if not l.get("poly") and pick(l.get("layer") or "", l.get("blk") or ""): add(l["a"], l["b"])
    for p in D["P"]:
        if not pick(p.get("layer") or "", p.get("blk") or ""): continue
        pts = list(p["pts"]) + ([p["pts"][0]] if p.get("closed") else [])
        for a, b in zip(pts[:-1], pts[1:]): add(a, b)
    return list(set(out))


def _bb(s):
    return (s[1], s[2], s[1], s[3]) if s[0] == "v" else (s[2], s[1], s[3], s[1])


def _groups(S, gap):
    """segments that touch (bounding boxes within gap) → groups"""
    n = len(S); par = list(range(n)); B = [_bb(s) for s in S]
    def f(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    for i in range(n):
        for j in range(i + 1, n):
            a, b = B[i], B[j]
            if a[0] - gap <= b[2] and b[0] - gap <= a[2] and a[1] - gap <= b[3] and b[1] - gap <= a[3]: par[f(i)] = f(j)
    G = {}
    for i in range(n): G.setdefault(f(i), []).append(S[i])
    return list(G.values())


def _cover(segs, lo, hi):
    """largest uncovered interval of [lo, hi] by segments [(a, b)]"""
    iv = sorted((max(lo, a), min(hi, b)) for a, b in segs if min(hi, b) > max(lo, a)); best = (0.0, None); cur = lo
    for a, b in iv:
        if a - cur > best[0]: best = (a - cur, (cur, a))
        cur = max(cur, b)
    if hi - cur > best[0]: best = (hi - cur, (cur, hi))
    return best


def _shaft(G, k, xf):
    xs = [v for s in G for v in ((s[1], s[1]) if s[0] == "v" else (s[2], s[3]))]; ys = [v for s in G for v in ((s[2], s[3]) if s[0] == "v" else (s[1], s[1]))]
    X0, X1, Y0, Y1 = min(xs), max(xs), min(ys), max(ys); W, H = (X1 - X0) * k, (Y1 - Y0) * k
    if not (1.0 <= W <= 4.5 and 1.0 <= H <= 4.5) or len(G) < 4: return None
    V = [s for s in G if s[0] == "v"]; Hh = [s for s in G if s[0] == "h"]; tol = 0.02 / k; offs = []
    for face, arr, sgn in ((X0, V, 1), (X1, V, -1), (Y0, Hh, 1), (Y1, Hh, -1)):
        ins = sorted(sgn * (s[1] - face) * k for s in arr if 0.08 <= sgn * (s[1] - face) * k <= 0.40)
        if ins: offs.append(ins[0])
    notes = []
    if offs: t = round(statistics.median(offs) / 0.025) * 0.025
    else: t = 0.20; notes.append("ไม่พบเส้นผนังด้านใน — ใช้ผนังหนา 20 ซม.")
    door = ""; dw = 0.0; best = (0.0, None, None)
    for side, arr, face, lo, hi in (("W", V, X0, Y0, Y1), ("E", V, X1, Y0, Y1), ("S", Hh, Y0, X0, X1), ("N", Hh, Y1, X0, X1)):
        g, iv = _cover([(s[2], s[3]) for s in arr if abs(s[1] - face) < tol], lo, hi)
        if g * k >= 0.6 and g > best[0]: best = (g, side, iv)
    pa, pb = xf(X0, Y0), xf(X1, Y1); mx0, mx1 = sorted((pa[0], pb[0])); my0, my1 = sorted((pa[1], pb[1]))
    if best[1]:
        side, iv = best[1], best[2]; m_ = (iv[0] + iv[1]) / 2
        q = xf(X0, m_) if side == "W" else xf(X1, m_) if side == "E" else xf(m_, Y0) if side == "S" else xf(m_, Y1)
        dd = {"W": abs(q[0] - mx0), "E": abs(q[0] - mx1), "S": abs(q[1] - my0), "N": abs(q[1] - my1)}      # the drawing's sides → model sides (y flips)
        door = min(dd, key=dd.get); dw = round(best[0] * k, 2)
    else: notes.append("ไม่พบช่องประตูในแบบ — ตั้งเป็นกล่องปิด (กำหนดด้านประตูในหน้าโมเดล)")
    f_ = lambda v: round(float(v), 3)
    return dict(cx=f_((mx0 + mx1) / 2), cy=f_((my0 + my1) / 2), Lx=f_(mx1 - mx0 - 2 * t), Ly=f_(my1 - my0 - 2 * t),
                t=int(round(t * 100)), door=door, door_w=float(dw), outer=[f_(mx0), f_(my0), f_(mx1), f_(my1)], notes=notes)


def detect(D, bbox, k, xf):
    out = []
    S = _segs(D, bbox, k, lambda lay, blk: bool(NAME_RX.search(lay) or NAME_RX.search(blk)))
    for G in _groups(S, 0.45 / k):               # outer + inner faces of the walls (≤ 40 cm apart) = one shaft
        r = _shaft(G, k, xf)
        if r: r["how"] = "ชื่อเลเยอร์/บล็อกลิฟต์"; out.append(r)
    x0, y0, x1, y1 = bbox
    for t in D["T"]:                         # a text that says lift, with no shaft found around it from the names
        if not (x0 <= t["x"] <= x1 and y0 <= t["y"] <= y1 and TEXT_RX.match(t["t"])): continue
        mx, my = xf(t["x"], t["y"])
        if any(r["outer"][0] - 0.3 <= mx <= r["outer"][2] + 0.3 and r["outer"][1] - 0.3 <= my <= r["outer"][3] + 0.3 for r in out): continue
        R = 2.5 / k; box = [t["x"] - R, t["y"] - R, t["x"] + R, t["y"] + R]
        S2 = _segs(D, box, k, lambda lay, blk: not SKIP_RX.search(lay))
        G2 = [G for G in _groups(S2, 0.45 / k) if any(min(_bb(s)[0], _bb(s)[2]) <= t["x"] for s in G)]
        best = None
        for G in G2:
            xs = [v for s in G for v in ((s[1],) if s[0] == "v" else (s[2], s[3]))]; ys = [v for s in G for v in ((s[2], s[3]) if s[0] == "v" else (s[1],))]
            if min(xs) <= t["x"] <= max(xs) and min(ys) <= t["y"] <= max(ys):
                r = _shaft(G, k, xf)
                if r and (best is None or (r["Lx"] * r["Ly"]) < best["Lx"] * best["Ly"]): best = r
        if best: best["how"] = "ข้อความ \"%s\"" % t["t"]; out.append(best)
    return out


def add_single(wd):
    """single-plan import (pipeline import → pdf_import/dxf_import.py): lift cores of the plan read into <wd>/project.json "swalls" (src import)"""
    import os, glob, json
    import cad_import as CI
    pj = os.path.join(wd, "project.json"); dp = os.path.join(wd, "dxf_plan.json")
    if not (os.path.exists(pj) and os.path.exists(dp)): return []
    src = (glob.glob(os.path.join(wd, "*.dxf")) or [None])[0]
    if not src: return []
    pl = json.load(open(dp)); pc = json.load(open(os.path.join(wd, "pcfg.json"))) if os.path.exists(os.path.join(wd, "pcfg.json")) else {}
    bx0, by0, bx1, by1 = pl["bbox"]; k = float(pl["k"]); S = pc.get("S", 100.0); X0, Y0 = pc.get("X0", 0.0), pc.get("Y0", 0.0)
    xf = lambda X, Y: ((X - bx0) * k - X0 / S, (by1 - Y) * k - Y0 / S)          # as levels_walls._xf (dxf_import / cols.py origin)
    R = detect(CI.read(src), pl["bbox"], k, xf)
    J = json.load(open(pj)); sw = []; rep = []
    for n, r in enumerate(R, 1):
        sw.append(dict(id="LIFT%d" % n, kind="core", cx=r["cx"], cy=r["cy"], Lx=r["Lx"], Ly=r["Ly"], t=r["t"], door=r["door"], door_w=r["door_w"], src="import"))
        rep.append("ลิฟต์ LIFT%d ปล่องใน %.2f × %.2f ม. ผนัง %d ซม. ศูนย์กลาง (%.2f, %.2f) %s (อ่านจาก%s)%s" % (n, r["Lx"], r["Ly"], r["t"], r["cx"], r["cy"],
                   ("ประตูด้าน %s กว้าง %.2f ม." % (r["door"], r["door_w"])) if r["door"] else "ไม่มีช่องประตู", r["how"], (" ; " + " ; ".join(r["notes"])) if r["notes"] else ""))
    J["swalls"] = [w for w in (J.get("swalls") or []) if w.get("src") != "import"] + sw
    if rep: J["import_notes"] = [n_ for n_ in (J.get("import_notes") or []) if n_.get("kind") != "lift"] + [dict(kind="lift", t=t) for t in rep]
    json.dump(J, open(pj, "w"), ensure_ascii=False, indent=1)
    return rep
