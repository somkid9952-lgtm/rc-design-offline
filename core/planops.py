# -*- coding: utf-8 -*-
"""2D plan review edits (edits.json "plan") applied to the project geometry before the engine builds anything.
plan = {"levels": {k: z}, "ops": [op, …]} — the ops are applied in order, every Run, on the project.json as imported (so they can be undone
by removing them, and an op may refer to members added by an earlier op).
  {"op": "col+",  "id", "x", "y", "top"}         column from the foundation to level top (inserted in the beam lines it stands on, levels ≤ top)
  {"op": "col-",  "id"}                          column removed from every line (lines left with < 2 supports are dropped, reported)
  {"op": "coltop", "id", "top"}                  column stops at level top (supports above removed)
  {"op": "beam+", "id", "lev", "o", "f", "a", "b", "mark", "free"?}   beam line at level lev (supports: columns on it, perpendicular beams under its
                                                 ends ; free = "a" | "b": that end is a cantilever tip)
  {"op": "bext", "id", "to", "end"?}            beam line extended past its end support to a cantilever tip at "to"
  {"op": "beam-", "id"}                          beam line removed (lines resting on it lose that support)
  {"op": "slab+", "id", "lev", "x", "y", "kind"} / {"op": "slab-", "id"}
  {"op": "wall+", "line", "a", "b", "t"} / {"op": "wall-", "line", "a", "b"}     masonry wall on a beam line (height from the storey, engine WALL_H)
  {"op": "merge", "id", "ids", "a", "b"}       Member Assignment: collinear beam lines → one continuous line (id kept) spanning a..b ; its supports are
                                                 found again (columns on it, perpendicular beams under its ends) and beams ending on it rest on it ;
                                                 references to the merged ids (supports, walls) move to the kept line
  {"op": "mv", "kind": "col"|"beam"|"slab", "id", "dx", "dy"}   member moved in plan (3D page ย้าย): a column takes its supports with it (beams along
                                                 the move stretch / shorten to it, beams it leaves lose it) ; a beam line shifts (beams framing into it
                                                 stretch to its new position, its own supports are found again) ; a slab shifts
apply(P, plan) changes P in place and returns the log lines (Thai) for the report."""
import math

TOL = 0.05


def _lines(P, k):
    if int(k) == 1: return P["lines"]
    u = P.setdefault("upper", {}).setdefault(str(k), {"lines": [], "slabs": [], "order": [], "cols": {}, "new_cols": []})
    return u.setdefault("lines", [])


def _slabs(P, k):
    if int(k) == 1: return P["slabs"]
    return P.setdefault("upper", {}).setdefault(str(k), {"lines": [], "slabs": [], "order": []}).setdefault("slabs", [])


def _order(P, k):
    if int(k) == 1: return P.setdefault("order", [])
    return P["upper"][str(k)].setdefault("order", [])


def _levels(P):
    return sorted(int(q["k"]) for q in (P.get("plan_levels") or [{"k": 1}]))


def _top(P, c):
    return int((P.get("col_top") or {}).get(c, max(_levels(P))))


def _on(l, x, y):
    """position along line l of the point (x, y) if it lies on the line (± TOL), else None"""
    f, p = (y, x) if l["orient"] == "x" else (x, y)
    return p if abs(f - l["fixed"]) <= TOL and l["a"] - TOL <= p <= l["b"] + TOL else None


def _resup(P, l, k):
    """supports of a line: columns on it reaching level k + perpendicular lines of the level under its ends (or crossing where it has no column)"""
    out = {}
    for c, (x, y) in P["cols"].items():
        if _top(P, c) < k: continue
        p = _on(l, x, y)
        if p is not None: out[round(p, 3)] = [c, round(p, 3)]
    for m in _lines(P, k):
        if m["id"] == l["id"] or m["orient"] == l["orient"]: continue
        x, y = (m["fixed"], l["fixed"]) if l["orient"] == "x" else (l["fixed"], m["fixed"])
        p = _on(l, x, y)
        if p is None or not (m["a"] - TOL <= (x if m["orient"] == "x" else y) <= m["b"] + TOL): continue
        if any(abs(p - q) <= TOL for q in out): continue
        if abs(p - l["a"]) <= TOL or abs(p - l["b"]) <= TOL: out[round(p, 3)] = [m["id"], round(p, 3)]     # its end rests on that beam
    s = [out[q] for q in sorted(out)]
    l["sups"] = s
    return s


def _fix_marks(l):
    n = max(len(l["sups"]) - 1, 1); mk = (l.get("marks") or ["B1"])
    l["marks"] = (mk + [mk[-1]] * n)[:n]


def _rescue(P, l, k, walls, log):
    """a line left with < 2 supports, before it is dropped: (1) a crossing with a supported perpendicular beam (no column there) becomes a support —
    the weaker beam rests on the other, e.g. a drawn beam that overshoots its girder by a few cm ; (2) an end at (≤ 0.15 m from) a shear wall / lift
    core counts as held (wallcut turns it into a wall support later).  True when the line may stay."""
    added = []
    for m in _lines(P, k):
        if m["id"] == l["id"] or m["orient"] == l["orient"] or len(m["sups"]) < 2: continue
        x, y = (m["fixed"], l["fixed"]) if l["orient"] == "x" else (l["fixed"], m["fixed"])
        p = _on(l, x, y)
        if p is None or not (m["a"] - TOL <= (x if m["orient"] == "x" else y) <= m["b"] + TOL): continue
        if any(abs(p - s[1]) <= TOL for s in l["sups"]): continue
        l["sups"] = sorted(l["sups"] + [[m["id"], round(p, 3)]], key=lambda s: s[1]); added.append(m["id"])
    if added: _fix_marks(l); log.append("คาน %s: จุดรองรับไม่พอ → วางบนคานที่ตัดผ่าน %s" % (l["id"], ", ".join(added)))
    if len(l["sups"]) >= 2: return True
    if walls:
        try:
            import wallcut as _WC
            R, S = _WC._rects([w for w in walls if not w.get("deleted")])
            ends = [(e, l["fixed"]) if l["orient"] == "x" else (l["fixed"], e) for e in (l["a"], l["b"])]
            hit = [wid for wid, r, *_g in list(R) + list(S) for (x, y) in ends if _WC._in(r, x, y, 0.15)]
            if hit and l["sups"]:
                log.append("คาน %s: ปลายคานชนผนัง %s — ใช้ผนังเป็นจุดรองรับ" % (l["id"], hit[0])); return True
        except Exception: pass
    return False


def _drop_weak(P, log, walls=None):
    """lines with fewer than 2 supports are dropped (and removed as a support from the lines resting on them) until none is left"""
    for _ in range(20):
        gone = []
        for k in _levels(P):
            L = _lines(P, k)
            for l in list(L):
                if len(l["sups"]) < 2 and not (l.get("rel") or {}).get("free") and not _rescue(P, l, k, walls, log):
                    L.remove(l); gone.append(l["id"])
                    if l["id"] in _order(P, k): _order(P, k).remove(l["id"])
        if not gone: return
        log.append("ตัดคาน %s (เหลือจุดรองรับน้อยกว่า 2)" % ", ".join(gone))
        for k in _levels(P):
            for l in _lines(P, k):
                n0 = len(l["sups"]); l["sups"] = [s for s in l["sups"] if s[0] not in gone]
                if len(l["sups"]) != n0: _fix_marks(l)


def _walls_materialize(P):
    """the first wall edit on a project with assumed walls (no architectural plan): the assumed half-brick walls become explicit"""
    if P.get("walls_src") in ("arch", "plan"): return
    W = list(P.get("walls") or [])
    for l in P["lines"]:
        cs = [s for s in l["sups"] if s[0] in P["cols"]]
        if len(cs) >= 2: W.append([l["id"], cs[0][1], cs[-1][1], "auto", "10", "ผนังก่ออิฐครึ่งแผ่น (สมมติ) แนว %s" % l["id"]])
    P["walls"] = W; P["walls_src"] = "plan"


def apply(P, plan, walls=None):
    log = []
    if not plan: return log
    for k, z in (plan.get("levels") or {}).items():
        for q in P.get("plan_levels") or []:
            if int(q["k"]) == int(k) and abs(float(q["z"]) - float(z)) > 1e-6: log.append("ระดับ %s %s: +%.2f → +%.2f" % (k, q.get("name", ""), q["z"], float(z))); q["z"] = float(z)
    lev_of = {}
    for k in _levels(P):
        for l in _lines(P, k): lev_of[l["id"]] = k
    for o in plan.get("ops") or []:
        t = o.get("op")
        try:
            if t == "col+":
                c = o["id"]; P["cols"][c] = [float(o["x"]), float(o["y"])]; top = int(o.get("top") or max(_levels(P))); base = int(o.get("base") or 1)
                if base >= top: raise ValueError("เสาบนคานระดับ %d ต้องสูงถึงระดับที่สูงกว่า" % base)
                P.setdefault("col_top", {})[c] = top
                if base > 1:                            # column standing on the beams of level "base" (Cx on an upper floor): no footing, the beams there carry it
                    P.setdefault("planted_cols", []); P["planted_cols"] = [q for q in P["planted_cols"] if q != c] + [c]; P.setdefault("col_base", {})[c] = base
                for k in _levels(P):
                    if k > top or k <= (base if base > 1 else 0): continue
                    for l in _lines(P, k):
                        p = _on(l, o["x"], o["y"])
                        if p is not None and not any(abs(s[1] - p) <= TOL and s[0] == c for s in l["sups"]):
                            l["sups"] = sorted([s for s in l["sups"] if abs(s[1] - p) > TOL] + [[c, round(p, 3)]], key=lambda s: s[1]); _fix_marks(l)
                log.append("เพิ่มเสา %s ที่ (%.2f, %.2f) %s ถึงระดับ %d" % (c, o["x"], o["y"], ("ตั้งบนคานระดับ %d" % base) if base > 1 else "จากฐานราก", top))
            elif t == "col-":
                c = o["id"]; P["cols"].pop(c, None); (P.get("col_top") or {}).pop(c, None)
                if c in (P.get("planted_cols") or []): P["planted_cols"].remove(c)
                for k in _levels(P):
                    for l in _lines(P, k):
                        n0 = len(l["sups"]); l["sups"] = [s for s in l["sups"] if s[0] != c]
                        if len(l["sups"]) != n0: _fix_marks(l)
                log.append("ลบเสา %s" % c)
            elif t == "coltop":
                c = o["id"]; top = int(o["top"]); old = int((P.get("col_top") or {}).get(c, max(_levels(P)))); P.setdefault("col_top", {})[c] = top
                if top > old and c in P["cols"]:        # raised (column continued up on the old one): it now supports the beams it meets on the levels added
                    x_, y_ = P["cols"][c]
                    for k in _levels(P):
                        if not (old < k <= top): continue
                        for l in _lines(P, k):
                            p = _on(l, x_, y_)
                            if p is not None and not any(abs(s[1] - p) <= TOL and s[0] == c for s in l["sups"]):
                                l["sups"] = sorted([s for s in l["sups"] if abs(s[1] - p) > TOL] + [[c, round(p, 3)]], key=lambda s: s[1]); _fix_marks(l)
                for k in _levels(P):
                    if k <= top: continue
                    for l in _lines(P, k):
                        n0 = len(l["sups"]); l["sups"] = [s for s in l["sups"] if s[0] != c]
                        if len(l["sups"]) != n0: _fix_marks(l)
                log.append(("ต่อเสา %s ขึ้นถึงระดับ %d" % (c, top)) if top > old else ("เสา %s สิ้นสุดที่ระดับ %d" % (c, top)))
            elif t == "beam+":
                k = int(o.get("lev") or 1); l = dict(id=o["id"], orient=o["o"], fixed=float(o["f"]), a=float(o["a"]), b=float(o["b"]), sups=[], marks=[o.get("mark") or "B1"], rel={"pin": [], "free": []})
                if k > 1: l["lev"] = k
                _lines(P, k).append(l); _order(P, k).insert(0, l["id"]); lev_of[l["id"]] = k
                _resup(P, l, k)
                if o.get("free") in ("a", "b"):            # cantilever end (ตรวจองค์รวม: slab corner with no column) — a "FREE" tip at that end
                    e_ = l["a"] if o["free"] == "a" else l["b"]; l["sups"] = [s_ for s_ in l["sups"] if abs(s_[1] - e_) > TOL]
                    l["sups"] = sorted(l["sups"] + [["FREE", round(e_, 3)]], key=lambda s_: s_[1])
                _fix_marks(l)
                for m in _lines(P, k):                     # beams whose end lies on the new one rest on it
                    if m["id"] == l["id"] or m["orient"] == l["orient"]: continue
                    for e in (m["a"], m["b"]):
                        x, y = (e, m["fixed"]) if m["orient"] == "x" else (m["fixed"], e)
                        if _on(l, x, y) is not None and not any(abs(s[1] - e) <= TOL for s in m["sups"]):
                            m["sups"] = sorted(m["sups"] + [[l["id"], round(e, 3)]], key=lambda s: s[1]); _fix_marks(m)
                log.append("เพิ่มคาน %s ระดับ %d ยาว %.2f ม. (รองรับ %s)" % (l["id"], k, l["b"] - l["a"], ", ".join(s[0] for s in l["sups"]) or "-"))
            elif t == "bext":                              # existing beam line extended past its end support to a cantilever tip (ตรวจองค์รวม)
                lid = o["id"]; k = lev_of.get(lid, 1); l = next((z for z in _lines(P, k) if z["id"] == lid), None)
                if not l: raise ValueError("ไม่พบคาน %s" % lid)
                to = float(o["to"]); end = o.get("end") or ("a" if to < l["a"] else "b")
                if end == "a": l["a"] = round(to, 3); l["sups"] = [["FREE", round(to, 3)]] + [s_ for s_ in l["sups"] if s_[0] != "FREE" or s_[1] > to + TOL]; l["marks"] = [l["marks"][0]] + list(l["marks"])
                else: l["b"] = round(to, 3); l["sups"] = [s_ for s_ in l["sups"] if s_[0] != "FREE" or s_[1] < to - TOL] + [["FREE", round(to, 3)]]; l["marks"] = list(l["marks"]) + [l["marks"][-1]]
                _fix_marks(l)
                log.append("ต่อคาน %s เป็นคานยื่นถึง %.2f ม." % (lid, to))
            elif t == "beam-":
                lid = o["id"]; k = lev_of.get(lid, 1); L = _lines(P, k)
                for l in [l for l in L if l["id"] == lid]: L.remove(l)
                if lid in _order(P, k): _order(P, k).remove(lid)
                for m in L:
                    n0 = len(m["sups"]); m["sups"] = [s for s in m["sups"] if s[0] != lid]
                    if len(m["sups"]) != n0: _fix_marks(m)
                P["walls"] = [w for w in (P.get("walls") or []) if w[0] != lid]
                log.append("ลบคาน %s" % lid)
            elif t == "slab+":
                k = int(o.get("lev") or 1); z = dict(id=o["id"], mark={"plank": "PS", "twoway": "S1", "ground": "GS"}.get(o.get("kind"), "S1"), kind=o.get("kind") or "twoway",
                                                     x=[float(v) for v in o["x"]], y=[float(v) for v in o["y"]], span="x" if (o["x"][1] - o["x"][0]) <= (o["y"][1] - o["y"][0]) else "y", room="พื้น (แปลน 2 มิติ)")
                if k > 1: z["lev"] = k
                _t = [q["top"] for q in _slabs(P, k) if "top" in q]
                if _t: z["top"] = max(set(_t), key=_t.count)          # the level's usual slab top (engine needs it on level 1)
                # a slab drawn over an older one of the same level replaces it (the page hides slabs the last Run could not load, so the user may draw
                # over one without seeing it — two slabs on one area would load the beams twice)
                S_ = _slabs(P, k); ov_ = [q for q in S_ if min(q["x"][1], z["x"][1]) - max(q["x"][0], z["x"][0]) > 0.05 and min(q["y"][1], z["y"][1]) - max(q["y"][0], z["y"][0]) > 0.05]
                for q in ov_: S_.remove(q)
                S_.append(z); log.append("เพิ่มพื้น %s ระดับ %d" % (z["id"], k) + (" — แทนพื้นเดิมที่ซ้อนอยู่ %s" % ", ".join(q["id"] for q in ov_) if ov_ else ""))
            elif t == "slab-":
                for k in _levels(P):
                    S = _slabs(P, k); n0 = len(S); S[:] = [z for z in S if z["id"] != o["id"]]
                    if len(S) != n0: log.append("ลบพื้น %s" % o["id"])
            elif t == "mv":
                log.append(_move(P, o, lev_of))
            elif t == "merge":
                log.append(_merge(P, o, lev_of))
            elif t == "wall+":
                _walls_materialize(P); P.setdefault("walls", []).append([o["line"], float(o["a"]), float(o["b"]), "auto", str(o.get("t") or 10), "ผนังหนา %s ซม. (แปลน 2 มิติ)" % (o.get("t") or 10)])
                log.append("เพิ่มผนัง %s ซม. บนคาน %s ช่วง %.2f–%.2f" % (o.get("t") or 10, o["line"], o["a"], o["b"]))
            elif t == "wall-":
                _walls_materialize(P); a, b = float(o["a"]), float(o["b"]); W = []
                for w in P.get("walls") or []:
                    if w[0] != o["line"] or w[2] <= a or w[1] >= b: W.append(w); continue
                    if w[1] < a - 0.05: W.append([w[0], w[1], a] + list(w[3:]))
                    if w[2] > b + 0.05: W.append([w[0], b, w[2]] + list(w[3:]))
                P["walls"] = W; log.append("ลบผนังบนคาน %s ช่วง %.2f–%.2f" % (o["line"], a, b))
        except Exception as e:                             # a stale op (member already gone): skipped, reported
            log.append("ข้ามรายการแก้ไข %s (%s)" % (t, e))
    _drop_weak(P, log, walls)
    if plan and plan.get("ops"): _snap_slab_edges(P, log)
    return log


def _merge(P, o, lev_of):
    keep = o["id"]; k = lev_of.get(keep, 1); L = _lines(P, k)
    ls = [l for l in L if l["id"] in (o.get("ids") or [keep])]
    kl = next((l for l in ls if l["id"] == keep), None)
    if kl is None or len(ls) < 1: raise ValueError("ไม่พบคาน %s" % keep)
    if any(l["orient"] != kl["orient"] or abs(l["fixed"] - kl["fixed"]) > TOL for l in ls): raise ValueError("คานไม่อยู่แนวเดียวกัน")
    gone = [l["id"] for l in ls if l["id"] != keep]
    marks = [m for l in sorted(ls, key=lambda q: q["a"]) for m in (l.get("marks") or [])]
    A = round(min([float(o.get("a", kl["a"]))] + [l["a"] for l in ls]), 3); B = round(max([float(o.get("b", kl["b"]))] + [l["b"] for l in ls]), 3)
    tmp = dict(kl, a=A, b=B); _resup(P, tmp, k)        # checked before anything changes
    if not tmp["sups"]: raise ValueError("คานที่รวม %s ไม่มีเสาหรือคานรองรับ" % keep)
    kl["a"], kl["b"] = A, B
    for l in ls:
        if l["id"] != keep: L.remove(l)
    for g in gone:
        if g in _order(P, k): _order(P, k).remove(g)
    for m in L:                                     # references to the merged pieces → the kept line ; pieces resting on each other: gone
        if m is kl: continue
        m["sups"] = [[keep if s_[0] in gone else s_[0], s_[1]] for s_ in m["sups"]]
    P["walls"] = [[keep] + list(w[1:]) if w[0] in gone else w for w in (P.get("walls") or [])]
    _resup(P, kl, k)                                # columns on it + beams under its ends only: an interior crossing beam does not hold it up
    if kl["sups"][0][1] > kl["a"] + TOL: kl["sups"].insert(0, ["FREE", kl["a"]])          # an end past the last support: cantilever tip
    if kl["sups"][-1][1] < kl["b"] - TOL: kl["sups"].append(["FREE", kl["b"]])
    if marks: kl["marks"] = marks
    kl["rel"] = {"pin": [], "free": [i for i, s_ in enumerate(kl["sups"]) if s_[0] == "FREE"]}
    _fix_marks(kl)
    for m in L:                                     # beams whose end lies on the member rest on it (a beam framing in at mid-span)
        if m is kl or m["orient"] == kl["orient"]: continue
        for e in (m["a"], m["b"]):
            x, y = (e, m["fixed"]) if m["orient"] == "x" else (m["fixed"], e)
            if _on(kl, x, y) is None: continue
            near = [s_ for s_ in m["sups"] if abs(s_[1] - e) <= TOL]
            if near and near[0][0] not in ("FREE",): continue
            m["sups"] = sorted([s_ for s_ in m["sups"] if abs(s_[1] - e) > TOL] + [[keep, round(e, 3)]], key=lambda s_: s_[1]); _fix_marks(m)
            if m.get("rel") and m["rel"].get("free"): m["rel"]["free"] = [i for i, s_ in enumerate(m["sups"]) if s_[0] == "FREE"]
    return "รวมคาน %s เป็นชิ้นเดียว %s ยาว %.2f ม. (รองรับ %s)" % (" + ".join([keep] + gone), keep, kl["b"] - kl["a"], ", ".join(s_[0] for s_ in kl["sups"]))


def _move(P, o, lev_of):
    kind, i_ = o.get("kind"), o["id"]; dx, dy = float(o.get("dx") or 0), float(o.get("dy") or 0)
    if kind == "slab":
        for k in _levels(P):
            for z in _slabs(P, k):
                if z["id"] == i_:
                    z["x"] = [round(v + dx, 3) for v in z["x"]]; z["y"] = [round(v + dy, 3) for v in z["y"]]
                    return "ย้ายพื้น %s ระยะ (%+.2f, %+.2f) ม." % (i_, dx, dy)
        raise ValueError("ไม่พบพื้น %s" % i_)
    if kind == "col":
        if i_ not in P["cols"]: raise ValueError("ไม่พบเสา %s" % i_)
        x0, y0 = P["cols"][i_]; x1, y1 = round(x0 + dx, 3), round(y0 + dy, 3); P["cols"][i_] = [x1, y1]
        top = _top(P, i_); base = int((P.get("col_base") or {}).get(i_, 1)) if i_ in (P.get("planted_cols") or []) else 1
        ext, off = [], []
        for k in _levels(P):
            if k > top or k <= (base if base > 1 else 0): continue
            for l in _lines(P, k):
                had = [s_ for s_ in l["sups"] if s_[0] == i_]
                f1, p1 = (y1, x1) if l["orient"] == "x" else (x1, y1)
                if had:
                    l["sups"] = [s_ for s_ in l["sups"] if s_[0] != i_]
                    t0 = had[0][1]
                    if abs(f1 - l["fixed"]) <= TOL:                        # still on the line's axis: a beam ending at it follows (stretches / shortens)
                        if abs(t0 - l["a"]) <= TOL and p1 < l["b"] - 0.3: l["a"] = round(p1, 3); ext.append(l["id"])
                        elif abs(t0 - l["b"]) <= TOL and p1 > l["a"] + 0.3: l["b"] = round(p1, 3); ext.append(l["id"])
                    else: off.append(l["id"])
                p = _on(l, x1, y1)
                if p is not None and not any(abs(s_[1] - p) <= TOL and s_[0] == i_ for s_ in l["sups"]):
                    l["sups"] = sorted([s_ for s_ in l["sups"] if abs(s_[1] - p) > TOL] + [[i_, round(p, 3)]], key=lambda s_: s_[1])
                _fix_marks(l)
        return "ย้ายเสา %s (%.2f, %.2f) → (%.2f, %.2f)" % (i_, x0, y0, x1, y1) + (" ; คานยืด/หดตาม: %s" % ", ".join(sorted(set(ext))) if ext else "") + \
               (" ; คานที่เสาย้ายออก (ไม่มีเสานี้รองรับแล้ว): %s" % ", ".join(sorted(set(off))) if off else "")
    if kind == "beam":
        k = lev_of.get(i_)
        L = [l for l in _lines(P, k or 1) if l["id"] == i_]
        if not L: raise ValueError("ไม่พบคาน %s" % i_)
        l = L[0]; da, df = (dx, dy) if l["orient"] == "x" else (dy, dx); f0 = l["fixed"]
        l["fixed"] = round(f0 + df, 3); l["a"] = round(l["a"] + da, 3); l["b"] = round(l["b"] + da, 3)
        fol = []
        for m in _lines(P, k):
            if m["id"] == i_: continue
            had = [s_ for s_ in m["sups"] if s_[0] == i_]
            if not had: continue
            m["sups"] = [s_ for s_ in m["sups"] if s_[0] != i_]
            if m["orient"] != l["orient"] and abs(df) > 1e-6:               # a beam framing into it: its end follows the moved line
                t0 = had[0][1]
                if abs(t0 - m["a"]) <= TOL and l["fixed"] < m["b"] - 0.3: m["a"] = l["fixed"]; fol.append(m["id"])
                elif abs(t0 - m["b"]) <= TOL and l["fixed"] > m["a"] + 0.3: m["b"] = l["fixed"]; fol.append(m["id"])
            _resup(P, m, k); _fix_marks(m)
        _resup(P, l, k); _fix_marks(l)
        for m in _lines(P, k):                     # beams whose end lies on the moved one rest on it
            if m["id"] == i_ or m["orient"] == l["orient"]: continue
            for e in (m["a"], m["b"]):
                x, y = (e, m["fixed"]) if m["orient"] == "x" else (m["fixed"], e)
                if _on(l, x, y) is not None and not any(abs(s_[1] - e) <= TOL for s_ in m["sups"]):
                    m["sups"] = sorted(m["sups"] + [[i_, round(e, 3)]], key=lambda s_: s_[1]); _fix_marks(m)
        W = []
        for w in P.get("walls") or []:
            if w[0] == i_: w = [w[0], round(w[1] + da, 3), round(w[2] + da, 3)] + list(w[3:])
            W.append(w)
        if P.get("walls"): P["walls"] = W
        return "ย้ายคาน %s ระยะ (%+.2f, %+.2f) ม. (รองรับ %s)" % (i_, dx, dy, ", ".join(s_[0] for s_ in l["sups"]) or "-") + (" ; คานที่ต่อเข้ามายืด/หดตาม: %s" % ", ".join(fol) if fol else "")
    raise ValueError("ชนิด %s ย้ายไม่ได้" % kind)


def _snap_slab_edges(P, log, tol=0.10):
    """a slab edge with no beam under it but a parallel beam ≤ tol away that covers it (a beam redrawn a few cm off the old line): the edge moves onto that beam"""
    for k in _levels(P):
        L = _lines(P, k)
        def on(o, f, lo, hi): return any(l["orient"] == o and abs(l["fixed"] - f) < 1e-6 and l["a"] - 1e-3 <= lo and hi <= l["b"] + 1e-3 for l in L)
        for z in _slabs(P, k):
            moved = []
            for ax, i, o in (("x", 0, "y"), ("x", 1, "y"), ("y", 0, "x"), ("y", 1, "x")):
                f = z[ax][i]; lo, hi = (z["y"] if ax == "x" else z["x"])
                if on(o, f, lo, hi): continue
                c = [l for l in L if l["orient"] == o and 1e-6 < abs(l["fixed"] - f) <= tol and l["a"] - 0.05 <= lo and hi <= l["b"] + 0.05]
                if not c: continue
                nf = min(c, key=lambda l: abs(l["fixed"] - f))["fixed"]; v = list(z[ax]); v[i] = round(nf, 3)
                if v[1] - v[0] < 0.3: continue
                z[ax] = v; moved.append("%s %.2f→%.2f" % ("X" if ax == "x" else "Y", f, nf))
            if moved: log.append("พื้น %s: ขอบพื้นย้ายไปวางบนคานที่ห่าง ≤ %.2f ม. (%s)" % (z["id"], tol, ", ".join(moved)))
