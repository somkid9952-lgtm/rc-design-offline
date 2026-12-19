# -*- coding: utf-8 -*-
"""Shear walls / lift cores drawn over columns, beams and slabs (applied to the project geometry before the engine builds anything,
right after planops):
  columns  inside a wall (or a core shaft) → merged into the wall: the column is removed (no column / footing design), every beam that
           sat on it bears on the wall at the same point (support "WS:<wall>:<n>"), its reactions go to the wall (gravity Pd / Pl) ;
  beams    along a wall leg → the part over the wall is cut (the wall carries it) ; a beam end inside a wall or inside the shaft is trimmed
           to the wall face and bears on the wall there ; a beam running across a wall gets a wall support at the wall axis (stays continuous) ;
  slabs    inside a core shaft (≥ 50 % of the panel) → removed ; slab edges on a wall → the engine sends that edge load to the wall.
apply(P, swalls) changes P in place: P["wall_sups"] = {id: [x, y, wall]} ; returns the log lines (Thai)."""
import shearwall as SW

TOL = 0.02


def _rects(walls):
    """(wall, leg footprint [x0, y0, x1, y1], leg) for every leg ; (wall, shaft rect) for every core"""
    R, S = [], []
    for w in walls:
        for g in SW.legs_of(w):
            h = g["t"] / 200.0
            R.append((w["id"], [min(g["x1"], g["x2"]) - h, min(g["y1"], g["y2"]) - h, max(g["x1"], g["x2"]) + h, max(g["y1"], g["y2"]) + h], g))
        if w.get("kind") == "core":
            cx, cy, Lx, Ly = float(w["cx"]), float(w["cy"]), float(w["Lx"]), float(w["Ly"])
            S.append((w["id"], [cx - Lx / 2, cy - Ly / 2, cx + Lx / 2, cy + Ly / 2], float(w.get("t", 20)) / 100.0))
    return R, S


def _in(r, x, y, e=0.0):
    return r[0] - e <= x <= r[2] + e and r[1] - e <= y <= r[3] + e


def _merge(iv):
    out = []
    for a, b, w in sorted(iv):
        if out and a <= out[-1][1] + TOL: out[-1][1] = max(out[-1][1], b)
        else: out.append([a, b, w])
    return out


def apply(P, swalls):
    log = []
    walls = [w for w in (swalls or []) if not w.get("deleted")]
    if not walls: return log
    R, S = _rects(walls)
    WS = P.setdefault("wall_sups", {}); n = [0]
    def ws(x, y, wid):
        for k, v in WS.items():
            if abs(v[0] - x) < 0.05 and abs(v[1] - y) < 0.05: return k
        n[0] += 1; k = "WS:%s:%d" % (wid, n[0]); WS[k] = [round(x, 3), round(y, 3), wid]; return k
    levels = sorted(int(q["k"]) for q in (P.get("plan_levels") or [{"k": 1}]))
    def lines_of(k): return P["lines"] if k == 1 else (P.get("upper") or {}).get(str(k), {}).get("lines", [])
    def slabs_of(k): return P["slabs"] if k == 1 else (P.get("upper") or {}).get(str(k), {}).get("slabs", [])
    def order_of(k): return P.setdefault("order", []) if k == 1 else (P.get("upper") or {}).get(str(k), {}).setdefault("order", [])
    # 1) columns inside a wall / shaft → wall supports
    absorbed = {}; P_xy = {c: list(v) for c, v in P["cols"].items()}
    for c, (x, y) in list(P["cols"].items()):
        hit = next((wid for wid, r, g in R if _in(r, x, y, 0.09)), None)        # column section (≥ 20 cm) overlapping the wall or next((wid for wid, r in S if _in(r, x, y)), None)
        if hit: absorbed[c] = ws(x, y, hit); del P["cols"][c]; (P.get("col_top") or {}).pop(c, None)
    if absorbed:
        P["absorbed_cols"] = {c: [P_xy[c][0], P_xy[c][1], absorbed[c].split(":")[1]] for c in absorbed}
        if P.get("planted_cols"): P["planted_cols"] = [c for c in P["planted_cols"] if c not in absorbed]
        log.append("เสา %s อยู่ในผนังรับแรงเฉือน/แกนลิฟต์ → รวมเป็นส่วนขอบผนัง (ไม่ออกแบบเสา/ฐานราก ; คานที่วางบนเสาถ่ายแรงลงผนัง)" % ", ".join(sorted(absorbed)))
    # 2) beams, level by level (walls are full height)
    renamed = {}
    roof = [l for l in P.get("lines", []) if l.get("level") == "roof"]
    R_all, S_all = R, S
    _open_top = lambda wid: next((not float(w.get("ext") or 0) > 0.05 and not (w.get("roof") or {}).get("on") for w in walls if w["id"] == wid), True)   # shaft not continued / no roof of its own
    _top = lambda wid: next((int(w["top"]) for w in walls if w["id"] == wid and w.get("top") not in (None, "", 0)), levels[-1])
    for k in levels:
        R = [r for r in R_all if _top(r[0]) >= k]; S = [r for r in S_all if _top(r[0]) >= k]        # a wall / core stopping at a lower level does not cut this one
        L = lines_of(k); newL = []
        for l in L:
            if l.get("mat") == "steel": newL.append(l); continue
            o, f = l["orient"], l["fixed"]
            l["sups"] = [[absorbed.get(s, s), p] for s, p in l["sups"]]
            cut, cross = [], []; axis, half = {}, {}
            for wid, r, g in R:
                lo_p, hi_p = (r[0], r[2]) if o == "x" else (r[1], r[3])          # along the line
                lo_f, hi_f = (r[1], r[3]) if o == "x" else (r[0], r[2])          # across
                if not (lo_f - 0.05 <= f <= hi_f + 0.05) or hi_p < l["a"] - TOL or lo_p > l["b"] + TOL: continue
                if g["orient"] == o: cut.append((lo_p, hi_p, wid)); axis[wid] = g["y1"] if o == "x" else g["x1"]; half[wid] = g["t"] / 200.0   # beam along the wall: cut over it
                else: cross.append(((lo_p + hi_p) / 2, wid, lo_p, hi_p))       # beam across the wall: support at the wall axis
            for wid, r, _t in S:
                lo_p, hi_p = (r[0], r[2]) if o == "x" else (r[1], r[3]); lo_f, hi_f = (r[1], r[3]) if o == "x" else (r[0], r[2])
                if lo_f + TOL < f < hi_f - TOL and hi_p > l["a"] and lo_p < l["b"]: cut.append((lo_p, hi_p, wid))
            # a beam end inside a crossing wall: trim to the wall axis (the support)
            for pc, wid, lo_p, hi_p in cross:
                if lo_p - TOL <= l["a"] <= hi_p + TOL: l["a"] = pc
                if lo_p - TOL <= l["b"] <= hi_p + TOL: l["b"] = pc
            C = _merge(cut)
            pieces = [[l["a"], l["b"], None, None]]
            for a, b, wid in C:
                nxt = []
                for p0, p1, w0, w1 in pieces:
                    if b <= p0 + TOL or a >= p1 - TOL: nxt.append([p0, p1, w0, w1]); continue
                    if a > p0 + TOL: nxt.append([p0, a, w0, wid])
                    if b < p1 - TOL: nxt.append([b, p1, wid, w1])
                pieces = nxt
            pieces = [p for p in pieces if p[1] - p[0] >= 0.30]
            if not C and not cross: newL.append(l); continue
            spans = list(zip(l["sups"][:-1], l["sups"][1:])); marks = l.get("marks") or ["B1"]
            def mark_at(x):
                for i, ((_, p0), (_, p1)) in enumerate(spans):
                    if p0 - TOL <= x <= p1 + TOL: return marks[min(i, len(marks) - 1)]
                return marks[0]
            out_ids = []
            for i, (p0, p1, w0, w1) in enumerate(pieces):
                for pc, wid, lo_p, hi_p in cross:                  # a piece ending at the shaft face of a crossing wall bears on that wall's axis
                    if w0 and abs(p0 - pc) <= 0.35: p0 = pc
                    if w1 and abs(p1 - pc) <= 0.35: p1 = pc
                f0 = f
                if w0 and w0 == w1 and w0 in axis and not any(p0 - TOL <= p <= p1 + TOL for s, p in l["sups"] if not str(s).startswith("WS:")):
                    # piece between two parts of the same wall (lift door / opening): a lintel on the wall axis, bearing into the wall ends
                    f = axis[w0]; p0 -= half[w0]; p1 += half[w0]
                    log.append("คาน %s: ช่วงเหนือช่องประตู/ช่องเปิดของผนัง %s → คานทับหลังบนแนวแกนผนัง (ยาว %.2f ม. วางบนปลายผนังสองข้าง)" % (l["id"], w0, p1 - p0))
                sp = {round(p, 3): [s, p] for s, p in l["sups"] if p0 - TOL <= p <= p1 + TOL}
                for pc, wid, lo_p, hi_p in cross:
                    if p0 - TOL <= pc <= p1 + TOL and not any(abs(q - pc) < 0.10 for q in sp):
                        x, y = (pc, f) if o == "x" else (f, pc); sp[round(pc, 3)] = [ws(x, y, wid), pc]
                for end, wid in ((p0, w0), (p1, w1)):
                    if wid and not any(abs(q - end) < 0.05 for q in sp):
                        x, y = (end, f) if o == "x" else (f, end); sp[round(end, 3)] = [ws(x, y, wid), end]
                sups = [sp[q] for q in sorted(sp)]
                nid = l["id"] if i == 0 else "%s-%d" % (l["id"], i + 1)
                m = dict(l, id=nid, a=round(p0, 3), b=round(p1, 3), sups=sups, rel={"pin": [], "free": []}, fixed=round(f, 4)); f = f0
                m["marks"] = [mark_at((sups[j][1] + sups[j + 1][1]) / 2) for j in range(max(len(sups) - 1, 1))]
                newL.append(m); out_ids.append(nid)
            if out_ids != [l["id"]] or C: renamed[l["id"]] = [(m["id"], m["a"], m["b"]) for m in newL if m["id"] in out_ids]
            if C: log.append("คาน %s: ตัดช่วงที่ทับผนัง %s → %s" % (l["id"], ", ".join("%.2f–%.2f" % (a, b) for a, b, _w in C), ", ".join(out_ids) or "ไม่เหลือ"))
            elif cross: log.append("คาน %s: วางบนผนัง %s" % (l["id"], ", ".join(sorted({c[1] for c in cross}))))
        # order list and beams resting on renamed / removed girders of this level
        O = order_of(k); O2 = []
        for x in O:
            O2 += [i for i, _a, _b in renamed.get(x, [(x, 0, 0)])] if x in renamed else [x]
        ids = {m["id"] for m in newL}
        O[:] = [x for x in O2 if x in ids] + [m["id"] for m in newL if m["id"] not in O2]
        for m in newL:
            fix = []
            for s, p in m["sups"]:
                if s in renamed:
                    x, y = (p, m["fixed"]) if m["orient"] == "x" else (m["fixed"], p)
                    tgt = next((i for i, a, b in renamed[s] if a - TOL <= (m["fixed"]) <= b + TOL), None)
                    if tgt: fix.append([tgt, p])
                    else:                                          # the girder there was cut away: the wall carries this beam
                        wid = next((w for w, r, g in R if _in(r, x, y, 0.15)), None) or next((w for w, r, _t in S if _in(r, x, y, 0.15)), None)
                        fix.append([ws(x, y, wid), p] if wid else [s, p])
                else: fix.append([s, p])
            m["sups"] = fix
        L[:] = newL
        # masonry walls on cut beams follow the pieces (the part over the RC wall is dropped)
        W = []
        for w in P.get("walls") or []:
            if w[0] not in renamed: W.append(w); continue
            for i, a, b in renamed[w[0]]:
                lo, hi = max(w[1], a), min(w[2], b)
                if hi - lo > 0.10: W.append([i, lo, hi] + list(w[3:]))
        if P.get("walls") is not None: P["walls"] = W
        # 3) slabs inside a shaft
        Sl = slabs_of(k); keep = []
        for z in Sl:
            A = (z["x"][1] - z["x"][0]) * (z["y"][1] - z["y"][0]); gone = None
            for wid, r, _t in S:
                ov = max(0.0, min(z["x"][1], r[2]) - max(z["x"][0], r[0])) * max(0.0, min(z["y"][1], r[3]) - max(z["y"][0], r[1]))
                if A > 0 and ov >= 0.5 * A: gone = wid
            if gone and k == _top(gone) and _open_top(gone):                               # top level: the slab over the shaft is the lift roof (machine-room / overrun slab) on the core walls
                z.pop("open", None); z["lift_roof"] = gone; keep.append(z)
                log.append("พื้น %s คลุมช่องลิฟต์ %s ที่ระดับบนสุด → พื้นหลังคาลิฟต์ วางบนผนังแกนลิฟต์" % (z["id"], gone)); continue
            if gone: log.append("พื้น %s อยู่ในช่องลิฟต์ %s → ตัดออก" % (z["id"], gone)); continue
            for wid, r, _t in [q for q in S if not (k == _top(q[0]) and _open_top(q[0]))]:          # smaller part over the shaft (top level: a roof over the shaft, no hole) (+ its walls): an opening (its load left out)
                ox0, ox1, oy0, oy1 = max(z["x"][0], r[0] - _t), min(z["x"][1], r[2] + _t), max(z["y"][0], r[1] - _t), min(z["y"][1], r[3] + _t)
                if ox1 - ox0 > 0.05 and oy1 - oy0 > 0.05 and min(z["x"][1], r[2]) - max(z["x"][0], r[0]) > 0.05 and min(z["y"][1], r[3]) - max(z["y"][0], r[1]) > 0.05:
                    z["open"] = [round(ox0, 3), round(oy0, 3), round(ox1, 3), round(oy1, 3)]
                    log.append("พื้น %s: ส่วนที่ทับช่องลิฟต์ %s เป็นช่องเปิด %.2f × %.2f ม. (ไม่คิดน้ำหนักส่วนนั้น ; เสริมเหล็กรอบช่องเปิด)" % (z["id"], wid, ox1 - ox0, oy1 - oy0))
            keep.append(z)
        Sl[:] = keep
    # lines left with < 2 supports (fully over a wall, or resting only on removed girders)
    import planops
    planops._drop_weak(P, log)
    return log
