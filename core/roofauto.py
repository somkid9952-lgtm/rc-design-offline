# -*- coding: utf-8 -*-
"""Automatic steel roof generator (item 5) — pure module, no engine import.
Footprint = union of the cells enclosed by RC roof beams -> orthogonal outline -> offset by the eave overhang.
Roof surface z = ZE + tan(slope) * D(p) where D is an L-infinity "straight skeleton" distance to the eave edges:
  hip       : all edges                      (works for any orthogonal outline: L, T, U ...)
  gable     : only the edges parallel to the ridge direction (rectangle footprint)
  hipgable  : gable + small hips at the top of each gable end (jerkinhead, ปั้นหยาผสมจั่ว)
  shed      : one plane rising from the low edge (เพิงหมาแหงน)
Members: rafters normal to each eave @sp_r, purlins parallel to each eave @sp_p (on slope), ridges / hips / valleys
from the face boundaries, CS posts on the RC roof beams (no trusses: where no beam is under a crease point the post
stands on a steel tie beam "TB" spanning the two nearest parallel RC beams).
Footprint (fp) = union of rectangles (default_fp: the beam outline grown to the columns that reach the roof) ; an
eave with no RC beam under it gets a steel eave beam "EV" spanning between the columns / beams on that edge.
Loads: every rafter is supported by the roof beams / plates it crosses and by the crease at its top (valley jack
rafters also by the valley at their foot) ; crease members by the beams they cross and posts at their high ends.
check(): completeness list (every member supported, cantilevers, valleys).
The JS twin of this module lives in viewer_tpl.html (roofAutoJ) for the live preview."""
import math

EPS = 1e-9
TYPES = {"none": "ไม่มีหลังคาเหล็ก", "hip": "ปั้นหยา", "gable": "จั่ว", "hipgable": "ปั้นหยาผสมจั่ว (จั่วปลายตัด)", "shed": "เพิงหมาแหงน"}


# ------------------------------------------------------------------ footprint
def footprint(lines):
    xs = sorted(set([round(l["fixed"], 4) for l in lines if l["orient"] == "y"] + [round(v, 4) for l in lines if l["orient"] == "x" for v in (l["a"], l["b"])]))
    ys = sorted(set([round(l["fixed"], 4) for l in lines if l["orient"] == "x"] + [round(v, 4) for l in lines if l["orient"] == "y" for v in (l["a"], l["b"])]))
    def hit(px, py, d):
        for l in lines:
            if d in "LR" and l["orient"] == "y" and l["a"] - EPS <= py <= l["b"] + EPS:
                if (d == "L" and l["fixed"] < px) or (d == "R" and l["fixed"] > px): return True
            if d in "DU" and l["orient"] == "x" and l["a"] - EPS <= px <= l["b"] + EPS:
                if (d == "D" and l["fixed"] < py) or (d == "U" and l["fixed"] > py): return True
        return False
    cells = set()
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if all(hit(cx, cy, d) for d in "LRDU"): cells.add((i, j))
    return _trace(xs, ys, cells)

def _trace(xs, ys, cells):
    """outline (CCW, collinear points merged) of a set of grid cells"""
    # boundary: directed CCW cell edges, cancel shared ones
    E = {}
    for (i, j) in cells:
        for e in [((i, j), (i + 1, j)), ((i + 1, j), (i + 1, j + 1)), ((i + 1, j + 1), (i, j + 1)), ((i, j + 1), (i, j))]:
            if (e[1], e[0]) in E: del E[(e[1], e[0])]
            else: E[e] = 1
    if not E: return []
    nxt = {}
    for a, b in E: nxt.setdefault(a, []).append(b)
    start = min(nxt); poly = [start]; cur = start; prev_dir = None
    for _ in range(len(E) + 2):
        cands = nxt[cur]
        b = cands[0] if len(cands) == 1 else min(cands, key=lambda q: _turn(prev_dir, (q[0] - cur[0], q[1] - cur[1])))
        prev_dir = (b[0] - cur[0], b[1] - cur[1]); cur = b
        if cur == start: break
        poly.append(cur)
    P = [(xs[i], ys[j]) for i, j in poly]
    # merge collinear
    out = []
    n = len(P)
    for k in range(n):
        a, b, c = P[k - 1], P[k], P[(k + 1) % n]
        if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) > EPS: out.append(b)
    return out

def _turn(d0, d1):
    if d0 is None: return 0
    return -(d0[0] * d1[1] - d0[1] * d1[0])     # prefer left turns (keeps the outline of touching cells separate)

def area(poly):
    return abs(sum(poly[i - 1][0] * poly[i][1] - poly[i][0] * poly[i - 1][1] for i in range(len(poly)))) / 2

def _rect(r):
    """(x0, y0, x1, y1) from {x:[..], y:[..]} or a 4-sequence"""
    if isinstance(r, dict): x0, x1 = sorted(map(float, r["x"])); y0, y1 = sorted(map(float, r["y"])); return (x0, y0, x1, y1)
    x0, y0, x1, y1 = map(float, r); return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))

def rect_union(rects):
    """orthogonal outline of a union of rectangles (roof footprint edited on the 3D page)"""
    R = [_rect(r) for r in rects or ()]
    R = [r for r in R if r[2] - r[0] > 0.05 and r[3] - r[1] > 0.05]
    if not R: return []
    xs = sorted(set(round(v, 4) for r in R for v in (r[0], r[2]))); ys = sorted(set(round(v, 4) for r in R for v in (r[1], r[3])))
    cells = set()
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if any(r[0] - 1e-6 <= cx <= r[2] + 1e-6 and r[1] - 1e-6 <= cy <= r[3] + 1e-6 for r in R): cells.add((i, j))
    return _trace(xs, ys, cells)

def _seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; L2 = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2)) if L2 > 0 else 0.0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)

def _decompose(xs, ys, C):
    """cells -> non-overlapping rectangles (largest first)"""
    left = set(C); out = []
    while left:
        M = _max_rects(len(xs) - 1, len(ys) - 1, left)
        r = max(M, key=lambda r: (round((xs[r[2] + 1] - xs[r[0]]) * (ys[r[3] + 1] - ys[r[1]]), 4), -r[0], -r[1]))
        out.append([xs[r[0]], ys[r[1]], xs[r[2] + 1], ys[r[3] + 1]])
        left -= set((i, j) for i in range(r[0], r[2] + 1) for j in range(r[1], r[3] + 1))
    return out

def default_fp(lines, cols=(), tol=0.30):
    """default roof footprint (list of [x0, y0, x1, y1]): the outline enclosed by the roof beams, grown over every notch of the
    columns' bounding box that holds a column standing clear of that outline (an eave with columns but no RC beam -> the roof
    still covers it ; a steel eave beam is added there).  No beam outline at all -> the columns' bounding box."""
    B = footprint(lines) if lines else []
    P = [(float(c[-2]), float(c[-1])) for c in cols or ()]
    if len(B) < 4 and len(P) < 3: return []
    xs = sorted(set([round(p[0], 4) for p in B] + [round(c[0], 4) for c in P]))
    ys = sorted(set([round(p[1], 4) for p in B] + [round(c[1], 4) for c in P]))
    nx, ny = len(xs) - 1, len(ys) - 1
    if nx < 1 or ny < 1: return []
    ctr = lambda i, j: ((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2)
    inB = set((i, j) for i in range(nx) for j in range(ny) if len(B) >= 4 and inside(ctr(i, j), B))
    cand = set((i, j) for i in range(nx) for j in range(ny)) - inB
    fill = set()
    while cand:
        st = [cand.pop()]; comp = set(st)
        while st:
            i, j = st.pop()
            for q in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if q in cand: cand.discard(q); comp.add(q); st.append(q)
        def holds(c):
            if not any(xs[i] - 1e-6 <= c[0] <= xs[i + 1] + 1e-6 and ys[j] - 1e-6 <= c[1] <= ys[j + 1] + 1e-6 for i, j in comp): return False
            if len(B) < 4: return True
            return min(_seg_dist(c, B[k - 1], B[k]) for k in range(len(B))) > tol and not inside(c, B)
        if any(holds(c) for c in P): fill |= comp
    C = inB | fill
    return _decompose(xs, ys, C) if C else []

def eave_lines(base, lines, cols=(), tol=0.06):
    """steel eave beams (EV-n) along the footprint edges with no RC roof beam under them ; esup = what holds each support point:
    ("L", line id, position on that line) for a roof beam reaching the edge, ("C", column id, None) for a column with no beam"""
    out = []; n = len(base)
    for k in range(n):
        p, q = base[k], base[(k + 1) % n]; hz = abs(q[1] - p[1]) < 1e-6
        orient = "x" if hz else "y"; fixed = p[1] if hz else p[0]
        a, b = sorted((p[0], q[0]) if hz else (p[1], q[1]))
        gaps = [(a, b)]
        for l in lines:
            if l["orient"] == orient and abs(l["fixed"] - fixed) <= tol:
                gaps = [g for (g0, g1) in gaps for g in ((g0, min(g1, l["a"])), (max(g0, l["b"]), g1)) if g[1] - g[0] > 0.05]
        for g0, g1 in gaps:
            S = []
            for l in lines:
                if l.get("ev"): continue
                if l["orient"] != orient and l["a"] - tol <= fixed <= l["b"] + tol and g0 - tol <= l["fixed"] <= g1 + tol:
                    S.append((min(max(l["fixed"], g0), g1), ("L", l["id"], min(max(fixed, l["a"]), l["b"]))))
                if l["orient"] == orient and abs(l["fixed"] - fixed) <= tol:
                    for e_ in (l["a"], l["b"]):
                        if abs(e_ - g0) < 1e-3 or abs(e_ - g1) < 1e-3: S.append((e_, ("L", l["id"], e_)))
            for c in cols or ():
                cid, cx, cy = str(c[0]), float(c[-2]), float(c[-1])
                perp, s_ = (abs(cy - fixed), cx) if hz else (abs(cx - fixed), cy)
                if perp <= 0.15 and g0 - 0.15 <= s_ <= g1 + 0.15:
                    s_ = min(max(s_, g0), g1)
                    if not any(abs(v - s_) < 0.05 and t[0] == "L" for v, t in S): S.append((s_, ("C", cid, None)))
            S.sort(key=lambda z: z[0])
            out.append(dict(id="EV-%d" % (len(out) + 1), orient=orient, fixed=fixed, a=g0, b=g1, sups=sorted(set(round(v, 4) for v, _ in S)), ev=True, esup=S))
    return out

def offset(poly, ov):
    """orthogonal CCW polygon offset outward by ov"""
    n = len(poly); out = []
    for k in range(n):
        a, b, c = poly[k - 1], poly[k], poly[(k + 1) % n]
        def on(p, q):                      # outward normal of CCW edge p->q
            dx, dy = q[0] - p[0], q[1] - p[1]; L = math.hypot(dx, dy); return (dy / L, -dx / L)
        n1, n2 = on(a, b), on(b, c)
        out.append((b[0] + ov * (n1[0] + n2[0]), b[1] + ov * (n1[1] + n2[1])))
    return out

def inside(pt, poly):
    x, y = pt; c = False; n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c


# ------------------------------------------------------------------ building form (wings) — used for gable / hip-gable on L / T / U plans
def _cells(base):
    xs = sorted(set(round(p[0], 6) for p in base)); ys = sorted(set(round(p[1], 6) for p in base))
    C = set((i, j) for i in range(len(xs) - 1) for j in range(len(ys) - 1) if inside(((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2), base))
    return xs, ys, C

def _max_rects(nx, ny, C):
    R = []
    for i0 in range(nx):
        for j0 in range(ny):
            if (i0, j0) not in C: continue
            for i1 in range(i0, nx):
                if (i1, j0) not in C: break
                for j1 in range(j0, ny):
                    if all((i, j1) in C for i in range(i0, i1 + 1)): R.append((i0, j0, i1, j1))
                    else: break
    return [r for r in R if not any(o != r and o[0] <= r[0] and o[1] <= r[1] and o[2] >= r[2] and o[3] >= r[3] for o in R)]

def wings(base, rdir=None):
    """main block = widest maximal rectangle (largest short side, then area) ; the rest = wings attached to it (or to an
    earlier wing). A wing's ridge runs along the direction it sticks out and its roof is extended through its parent so the
    roofs meet at valleys (cross gable). Main ridge: perpendicular to the largest wing (classic L / T house) unless rdir is given."""
    xs, ys, C = _cells(base)
    R_ = lambda r: (xs[r[0]], ys[r[1]], xs[r[2] + 1], ys[r[3] + 1])
    ar = lambda q: (q[2] - q[0]) * (q[3] - q[1])
    M = _max_rects(len(xs) - 1, len(ys) - 1, C)
    main = max(M, key=lambda r: (round(min(R_(r)[2] - R_(r)[0], R_(r)[3] - R_(r)[1]), 3), round(ar(R_(r)), 3), -r[0], -r[1]))
    W = [dict(rect=R_(main), main=True, parent=None, dir=None, cells=main)]
    left = set(c for c in C if not (main[0] <= c[0] <= main[2] and main[1] <= c[1] <= main[3]))
    while left:
        Mr = _max_rects(len(xs) - 1, len(ys) - 1, left)
        r = max(Mr, key=lambda r: (round(ar(R_(r)), 3), -r[0], -r[1]))
        W.append(dict(rect=R_(r), main=False, parent=None, dir=None, cells=r))
        left -= set((i, j) for i in range(r[0], r[2] + 1) for j in range(r[1], r[3] + 1))
    for w in W[1:]:
        x0, y0, x1, y1 = w["rect"]
        for pw in W:
            if pw is w or (pw["dir"] is None and not pw["main"]): continue
            a0, b0, a1, b1 = pw["rect"]
            ox = min(x1, a1) - max(x0, a0) > 1e-6; oy = min(y1, b1) - max(y0, b0) > 1e-6
            d = "+y" if ox and abs(y0 - b1) < 1e-6 else "-y" if ox and abs(y1 - b0) < 1e-6 else "+x" if oy and abs(x0 - a1) < 1e-6 else "-x" if oy and abs(x1 - a0) < 1e-6 else None
            if d: w["dir"], w["parent"] = d, pw; break
        if w["dir"] is None: w["dir"], w["parent"] = "+y", W[0]
        a0, b0, a1, b1 = w["parent"]["rect"]
        cx, cy = (a0 + a1) / 2, (b0 + b1) / 2                  # wing roof runs into its parent up to the parent's centre line
        w["ext"] = {"+y": (x0, cy, x1, y1), "-y": (x0, y0, x1, cy), "+x": (cx, y0, x1, y1), "-x": (x0, y0, cx, y1)}[w["dir"]]
        w["axis"] = w["dir"][1]
    if len(W) > 1:
        big = max(W[1:], key=lambda w: ar(w["rect"]))
        W[0]["axis"] = rdir if rdir in ("x", "y") else ("x" if big["axis"] == "y" else "y")
    else:
        x0, y0, x1, y1 = W[0]["rect"]; W[0]["axis"] = rdir if rdir in ("x", "y") else ("x" if x1 - x0 >= y1 - y0 else "y")
    W[0]["ext"] = W[0]["rect"]
    for w in W: w.pop("cells", None)
    return W

def overview(lines):
    """building form summary for the roof dialog / report"""
    base = footprint(lines)
    if len(base) < 4: return None
    W = wings(base); xs = [p[0] for p in base]; ys = [p[1] for p in base]
    n = len(base); shape = {4: "สี่เหลี่ยมผืนผ้า", 6: "รูปตัว L", 8: "รูปตัว T / U / Z"}.get(n, "หลายเหลี่ยม (%d มุม)" % n)
    return dict(base=base, shape=shape, n=n, W=max(xs) - min(xs), H=max(ys) - min(ys), area=area(base), wings=W)


# ------------------------------------------------------------------ surface
class Roof:
    def __init__(self, outline, typ="hip", rdir="x", slope=25.0, ze=0.0, shed_low="y-", wings=None, ov=0.0):
        self.P = outline; self.typ = typ; self.TAN = math.tan(math.radians(slope)); self.ze = ze; self.W = None
        n = len(outline); E = []
        for k in range(n):
            p, q = outline[k], outline[(k + 1) % n]
            dx, dy = q[0] - p[0], q[1] - p[1]; L = math.hypot(dx, dy)
            t = (dx / L, dy / L); nin = (-t[1], t[0])          # CCW -> inward = left normal
            E.append(dict(k=k, p=p, q=q, t=t, n=nin, L=L, horiz=abs(dy) < EPS, prev=(k - 1) % n, next=(k + 1) % n, use=True, c=0.0))
        self.E = E
        xs = [p[0] for p in outline]; ys = [p[1] for p in outline]
        self.bb = (min(xs), min(ys), max(xs), max(ys))
        if wings and typ in ("gable", "hipgable"):            # one gable roof per wing, union = highest surface (valleys where they meet)
            E = []; self.W = []
            for wi, w in enumerate(wings):
                x0, y0, x1, y1 = w["ext"]; x0 -= ov; y0 -= ov; x1 += ov; y1 += ov
                pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]; ks = []
                for k in range(4):
                    p, q = pts[k], pts[(k + 1) % 4]; dx, dy = q[0] - p[0], q[1] - p[1]; L = math.hypot(dx, dy); t = (dx / L, dy / L)
                    hz = abs(dy) < EPS; par = hz if w["axis"] == "x" else not hz; K = len(E); ks.append(K)
                    span = (y1 - y0) if w["axis"] == "x" else (x1 - x0)
                    inner = (not w.get("main")) and k == {"+y": 0, "-y": 2, "+x": 3, "-x": 1}.get(w.get("dir"), -1)   # wing end inside its parent: no gablet there
                    E.append(dict(k=K, p=p, q=q, t=t, n=(-t[1], t[0]), L=L, horiz=hz, prev=K - 1 if k else K + 3, next=K + 1 if k < 3 else K - 3,
                                  use=par or (typ == "hipgable" and not inner), c=0.0 if par else 0.25 * span, wing=wi))
                self.W.append(dict(rect=(x0, y0, x1, y1), ks=ks))
            self.E = E
        elif typ in ("gable", "hipgable"):
            for e in E:
                par = e["horiz"] if rdir == "x" else not e["horiz"]
                if not par:
                    if typ == "gable": e["use"] = False
                    else:
                        W = (self.bb[3] - self.bb[1]) if rdir == "x" else (self.bb[2] - self.bb[0])
                        e["c"] = 0.25 * W                       # gablet: lower half vertical gable, upper half hipped
        if typ == "shed":
            for e in E:
                e["use"] = False
            ax, sg = shed_low[0], shed_low[1]
            cand = [e for e in E if (e["horiz"] if ax == "y" else not e["horiz"])]
            key = (lambda e: e["p"][1]) if ax == "y" else (lambda e: e["p"][0])
            low = (min if sg == "-" else max)(cand, key=key)
            low["use"] = True; low["plane"] = True
            for e in E:                                        # every eave facing the same way carries rafters of the one plane
                if e is not low and e["n"] == low["n"] and (e["horiz"] == low["horiz"]):
                    e["use"] = True; e["plane"] = True; e["fid"] = low["k"]; e["purlin"] = False; e["ref"] = low["p"]
            self.low = low
        self.faces_used = [e["k"] for e in E if e["use"]]

    def dist(self, p):
        """(D, face) ; face = edge index whose plane gives the surface at p"""
        if self.W:
            top = None
            for w in self.W:
                x0, y0, x1, y1 = w["rect"]
                if not (x0 - 1e-6 <= p[0] <= x1 + 1e-6 and y0 - 1e-6 <= p[1] <= y1 + 1e-6): continue
                best = (1e18, -1, 0)
                for k in w["ks"]:
                    e = self.E[k]
                    if not e["use"]: continue
                    perp = (p[0] - e["p"][0]) * e["n"][0] + (p[1] - e["p"][1]) * e["n"][1]
                    v = (perp + e["c"], e["k"], 0)
                    if v[0] < best[0] - 1e-9: best = v
                if best[1] >= 0 and (top is None or best[0] > top[0] + 1e-9): top = best
            return (top[0], top[1]) if top else (0.0, -1)
        best = (1e18, -1, 0)
        for e in self.E:
            if not e["use"] or e.get("fid") is not None: continue
            dxp, dyp = p[0] - e["p"][0], p[1] - e["p"][1]
            perp = dxp * e["n"][0] + dyp * e["n"][1]
            if e.get("plane"):
                v = (perp, e["k"], 0)
            elif perp < -1e-6: continue                         # behind this eave (past a re-entrant corner): its face never reaches here
            else:
                s = dxp * e["t"][0] + dyp * e["t"][1]
                along = -s if s < 0 else (s - e["L"] if s > e["L"] else 0.0)
                if self.typ == "hip" or along <= EPS:
                    if abs(perp) + EPS >= along: v = (max(abs(perp), along) + e["c"], e["k"], 0)
                    else: v = (along + e["c"], e["prev"] if s < 0 else e["next"], 1)
                else:
                    continue
            if v[0] < best[0] - 1e-9 or (abs(v[0] - best[0]) <= 1e-9 and v[2] < best[2]): best = v
        return best[0], best[1]

    def z(self, p): return self.ze + self.TAN * max(0.0, self.dist(p)[0])
    def face(self, p): return self.dist(p)[1]


# ------------------------------------------------------------------ helpers
def _seg_cross(a, b, l):
    """parameter t on a->b where it crosses beam line l (None if not)"""
    if l["orient"] == "x":
        if abs(b[1] - a[1]) < EPS: return None
        t = (l["fixed"] - a[1]) / (b[1] - a[1]); x = a[0] + t * (b[0] - a[0])
        return t if -EPS <= t <= 1 + EPS and l["a"] - 1e-6 <= x <= l["b"] + 1e-6 else None
    if abs(b[0] - a[0]) < EPS: return None
    t = (l["fixed"] - a[0]) / (b[0] - a[0]); y = a[1] + t * (b[1] - a[1])
    return t if -EPS <= t <= 1 + EPS and l["a"] - 1e-6 <= y <= l["b"] + 1e-6 else None

def _pos_on(l, p): return p[0] if l["orient"] == "x" else p[1]

def _snap(lines, p, tol=0.30):
    best = None
    for l in lines:
        perp = abs((p[1] if l["orient"] == "x" else p[0]) - l["fixed"]); s = _pos_on(l, p)
        if perp <= tol and l["a"] - 1e-6 <= s <= l["b"] + 1e-6 and (best is None or perp < best[0]): best = (perp, l, s)
    return best


# ------------------------------------------------------------------ generator
def generate(lines, typ="hip", rdir="x", slope=25.0, ov=0.60, sp_r=1.0, sp_p=1.0, z_seat=3.45, qD=60.0, qL=50.0,
             shed_low="y-", post_w=6.0, step=0.02, mrdir="auto", skip=(), nopost=(), user=(), h_raf=0.10, fp=None, cols=(), bare=False):
    lines = [l for l in lines]
    base = rect_union(fp) if fp else footprint(lines)
    if len(base) < 4 and typ != "none": raise ValueError("หาขอบเขตหลังคาจากคานหลังคาไม่ได้")
    outline = offset(base, ov) if len(base) >= 4 else []                   # no roof beams (model limited to floor 1 + foundation)
    TAN = math.tan(math.radians(slope)); COS = math.cos(math.radians(slope)); SIN = math.sin(math.radians(slope))
    # rafter axis at the wall line: its underside rests on the roof-beam top (z_seat) -> axis = seat + h/2 measured plumb
    Z0 = z_seat + h_raf / (2.0 * COS); ZE = Z0 - ov * TAN
    rect = len(base) == 4
    if typ == "none":                                    # roof removed on the 3D page
        R0 = Roof(outline, "hip", rdir, slope, ZE) if outline else None
        st = dict(type="none", type_th="ไม่มีหลังคาเหล็ก", rdir=rdir, shed_low=shed_low, slope=slope, ov=ov, sp_r=sp_r, sp_p=sp_p, mrdir=mrdir, area=0.0, base_area=area(base) if len(base) >= 3 else 0.0, rect=rect,
                  run_max=0.5, crease_span_max=0.0, crease_w_max=0.0, crease_M_max=0.0, crease_M_span=0.5, post_L_max=0.0, post_P_max=0.0, n_rafter=0, n_post=0, n_truss=0, **{"del": sorted(set(skip or ()))})
        st.update(n_tie=0, n_ev=0, check=[], bare=False, fp=[list(_rect(r)) for r in fp] if fp else None)
        return dict(roof=R0, base=base, outline=outline, ZE=ZE, Z0=Z0, MEM=[], TRIS=[], LOADS=[], PTS=[], posts=[], trusses=[], ties=[], ev=[], CPTS={},
                    geom=dict(ridges=[], hips=[], valleys=[], outline=outline, hips_all=[]), stats=st, creases=[])
    EVL = eave_lines(base, lines, cols)                                           # eaves with no RC beam under them -> steel eave beams
    nown = {ev["id"]: len(set(v for v, _ in ev["esup"])) for ev in EVL}
    for ev in EVL:                                  # an eave beam held at fewer than two points rests on the eave beam it meets at the corner
        if nown[ev["id"]] >= 2: continue
        for end in (ev["a"], ev["b"]):
            pe = (end, ev["fixed"]) if ev["orient"] == "x" else (ev["fixed"], end)
            if any(abs(v - end) < 1e-3 for v, _ in ev["esup"]): continue
            for o_ in EVL:
                if o_ is ev or o_["orient"] == ev["orient"] or nown[o_["id"]] < 1 or any(t[0] == "E" and t[1] == ev["id"] for _v, t in o_["esup"]): continue
                po = _pos_on(o_, pe)
                if abs((pe[1] if o_["orient"] == "x" else pe[0]) - o_["fixed"]) < 1e-3 and o_["a"] - 1e-3 <= po <= o_["b"] + 1e-3:
                    ev["esup"].append((end, ("E", o_["id"], po))); ev["sups"] = sorted(set(ev["sups"] + [round(end, 4)]))
        ev["esup"].sort(key=lambda z: z[0])
    lines = lines + EVL
    WG = wings(base, None if mrdir in (None, "", "auto") else mrdir) if (not rect and typ in ("gable", "hipgable")) else None
    R = Roof(outline, typ, rdir, slope, ZE, shed_low, wings=WG, ov=ov)
    skip = set(skip or ())
    NOP = [tuple(map(float, q[:2])) for q in (nopost or ())]                       # deleted posts (plan positions) -> load goes to the next support
    isnop = lambda p: any(math.dist(p, q) < 0.15 for q in NOP)
    UM = [dict(u, id=str(u.get("id") or "U-%d" % (i + 1)), a=tuple(map(float, u["a"][:2])), b=tuple(map(float, (u.get("b") or u["a"])[:2]))) for i, u in enumerate(user or ()) if u.get("a")]
    UPOST = [u for u in UM if u.get("kind") == "post"]; UCONS = set()             # user-drawn posts ; consumed = acting as a crease / plate support
    def upost_at(p):
        for u in UPOST:
            if math.dist(u["a"], p) < 0.15: return u
        return None
    MEM = []
    def mem(id_, member, kind, a, b, sec=None, up=None):
        L = math.dist(a, b)
        if L < 0.05 or id_ in skip: return
        d = dict(id=id_, member=member, kind=kind, sec=sec, a=[round(v, 3) for v in a], b=[round(v, 3) for v in b], length=round(L, 3))
        if up: d["up"] = [round(v, 4) for v in up]
        MEM.append(d)
    def nrm3(e): return (-SIN * e["n"][0], -SIN * e["n"][1], COS)          # roof-surface normal of the face rising from eave e
    def P3(p): return (p[0], p[1], R.z(p))
    # ---- creases by sampling faces on a grid
    x0, y0, x1, y1 = R.bb; g = 0.05
    nx, ny = int((x1 - x0) / g) + 1, int((y1 - y0) / g) + 1
    F = {}
    for i in range(nx + 1):
        for j in range(ny + 1):
            p = (x0 + i * g, y0 + j * g)
            if inside(p, outline): F[(i, j)] = R.face(p)
    pts = {}
    for (i, j), f in F.items():
        for di, dj in ((1, 0), (0, 1)):
            f2 = F.get((i + di, j + dj))
            if f2 is not None and f2 != f:
                key = tuple(sorted((f, f2)))
                pts.setdefault(key, []).append((x0 + (i + di / 2) * g, y0 + (j + dj / 2) * g))
    creases = []
    for (f1, f2), P in pts.items():
        if len(P) < 4: continue
        e1, e2 = R.E[f1], R.E[f2]
        par = abs(e1["t"][0] * e2["t"][1] - e1["t"][1] * e2["t"][0]) < 1e-6
        if par: d = e1["t"]
        else:                                   # orthogonal outline, equal slopes -> hips / valleys run at 45 deg
            mx = sum(p[0] for p in P) / len(P); my = sum(p[1] for p in P) / len(P)
            sxy = sum((p[0] - mx) * (p[1] - my) for p in P)
            d = (math.sqrt(0.5), math.sqrt(0.5)) if sxy >= 0 else (math.sqrt(0.5), -math.sqrt(0.5))
        mx = sum(p[0] for p in P) / len(P); my = sum(p[1] for p in P) / len(P)
        proj = sorted(((p[0] - mx) * d[0] + (p[1] - my) * d[1], p) for p in P)
        # split into clusters along the axis
        groups = [[proj[0]]]
        for u in proj[1:]:
            if u[0] - groups[-1][-1][0] > 0.25: groups.append([u])
            else: groups[-1].append(u)
        for gr in groups:
            if gr[-1][0] - gr[0][0] < 0.15: continue
            pa, pb = gr[0][1], gr[-1][1]
            # snap endpoints onto the exact line through the cloud
            cx = sum(u[1][0] for u in gr) / len(gr); cy = sum(u[1][1] for u in gr) / len(gr)
            if par:                                   # exact: midway between the two parallel eaves
                if e1["horiz"]: cy = (e1["p"][1] + e2["p"][1]) / 2
                else: cx = (e1["p"][0] + e2["p"][0]) / 2
            else:                                     # exact: through the outline corner it starts from
                nrm = (-d[1], d[0])
                near_ = [o for o in outline if min(math.dist(o, pa), math.dist(o, pb)) < 0.6] or [(1e9, 1e9)]   # only the corner the crease starts from
                v = min(near_, key=lambda o: abs((o[0] - cx) * nrm[0] + (o[1] - cy) * nrm[1]))
                if abs((v[0] - cx) * nrm[0] + (v[1] - cy) * nrm[1]) < 0.45:
                    off_ = (v[0] - cx) * nrm[0] + (v[1] - cy) * nrm[1]; cx += off_ * nrm[0]; cy += off_ * nrm[1]
            def onl(u): return (cx + u * d[0], cy + u * d[1])
            ua = (pa[0] - cx) * d[0] + (pa[1] - cy) * d[1] - g / 2; ub = (pb[0] - cx) * d[0] + (pb[1] - cy) * d[1] + g / 2
            A, B = onl(ua), onl(ub)
            if par: kind = "ridge"
            else:
                m = onl((ua + ub) / 2); nrm = (-d[1], d[0]); h = 0.15
                zm = R.z(m); za = (R.z((m[0] + nrm[0] * h, m[1] + nrm[1] * h)) + R.z((m[0] - nrm[0] * h, m[1] - nrm[1] * h))) / 2
                kind = "hip" if zm > za + 1e-4 else "valley"
            if R.z(A) > R.z(B): A, B = B, A                       # A = low end
            creases.append(dict(kind=kind, a=A, b=B, faces=(f1, f2)))
    # clip crease ends to the outline
    for c in creases:
        for key in ("a", "b"):
            p = c[key]
            if not inside(p, outline):
                q = c["b" if key == "a" else "a"]
                for _ in range(30):
                    m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
                    if inside(m, outline): q = m
                    else: p = m
                c[key] = q
        # snap low ends of hips / valleys onto the outline vertex nearby
        for key in ("a", "b"):
            p = c[key]; v = min(outline, key=lambda o: math.dist(o, p))
            if math.dist(v, p) < 0.12: c[key] = v
    # merge crease junctions (ridge ends / hip tops / valley tops) into single points
    ends = [(c, k) for c in creases for k in "ab" if min(math.dist(c[k], o) for o in outline) > 0.05]
    used = set()
    for i, (c, k) in enumerate(ends):
        if i in used: continue
        grp = [(c, k)]; used.add(i)
        for j in range(i + 1, len(ends)):
            if j not in used and math.dist(ends[j][0][ends[j][1]], c[k]) < 0.15: grp.append(ends[j]); used.add(j)
        if len(grp) > 1:
            rid = [g_ for g_ in grp if g_[0]["kind"] == "ridge"]
            oth = [g_ for g_ in grp if g_[0]["kind"] != "ridge"]
            if rid and oth:                      # exact junction = ridge line ∩ 45° hip/valley line (both exact)
                rc, rk = rid[0]; oc, ok_ = oth[0]
                p1, p2 = rc["a"], rc["b"]; q1, q2 = oc["a"], oc["b"]
                d1 = (p2[0] - p1[0], p2[1] - p1[1]); d2 = (q2[0] - q1[0], q2[1] - q1[1]); den = d1[0] * d2[1] - d1[1] * d2[0]
                if abs(den) > 1e-9:
                    t = ((q1[0] - p1[0]) * d2[1] - (q1[1] - p1[1]) * d2[0]) / den; q = (p1[0] + t * d1[0], p1[1] + t * d1[1])
                else: q = rc[rk]
            elif rid:
                rc, rk = rid[0]; q = rc[rk]
            else: q = (sum(g_[0][g_[1]][0] for g_ in grp) / len(grp), sum(g_[0][g_[1]][1] for g_ in grp) / len(grp))
            for g_ in grp: g_[0][g_[1]] = q
    nR = nH = nV = 0
    for c in creases:
        if c["kind"] == "ridge": nR += 1; c["id"] = "RG-%d" % nR; nm = "อกไก่ (Ridge)"
        elif c["kind"] == "hip": nH += 1; c["id"] = "HP-%d" % nH; nm = "ตะเข้สัน (Hip)"
        else: nV += 1; c["id"] = "VL-%d" % nV; nm = "ตะเข้ราง (Valley)"
        mem(c["id"], nm, c["kind"], P3(c["a"]), P3(c["b"]))
    creases = [c for c in creases if c["id"] not in skip]          # deleted on the 3D page: rafters there rest on the beams only
    # ---- rafters
    rafters = []; nr = 0
    for e in R.E:
        if not e["use"] or bare: continue
        Le = e["L"]; s = (Le % sp_r) / 2 if Le % sp_r > 0.15 else sp_r / 2
        while s < Le - 0.05:
            A = (e["p"][0] + e["t"][0] * s + e["n"][0] * 1e-4, e["p"][1] + e["t"][1] * s + e["n"][1] * 1e-4)
            # first run of points where this edge governs
            u = 0.0; u0 = None; u1 = None; Lmax = math.hypot(x1 - x0, y1 - y0)
            while u < Lmax:
                p = (A[0] + e["n"][0] * u, A[1] + e["n"][1] * u)
                if not inside(p, outline): break
                own = R.face(p) == e.get("fid", e["k"])
                if own and u0 is None: u0 = u
                if not own and u0 is not None: break
                u1 = u if own else u1
                u += step
            if u0 is not None and u1 is not None and u1 - u0 > 0.05:
                lo, hi = u1, u1 + step                       # refine the end by bisection
                for _ in range(12):
                    m = (lo + hi) / 2; pm = (A[0] + e["n"][0] * m, A[1] + e["n"][1] * m)
                    if inside(pm, outline) and R.face(pm) == e.get("fid", e["k"]): lo = m
                    else: hi = m
                a = (A[0] + e["n"][0] * u0, A[1] + e["n"][1] * u0); b = (A[0] + e["n"][0] * lo, A[1] + e["n"][1] * lo)
                nr += 1; rid = "RF-%d" % nr
                mem(rid, "จันทัน @%.2f" % sp_r, "rafter", P3(a), P3(b), up=nrm3(e))
                if rid not in skip: rafters.append(dict(id=rid, a=a, b=b, edge=e["k"], s=s))
            s += sp_r
    for u in UM:                                     # user-drawn rafters carry the roof like the automatic ones (tributary = rafter spacing)
        if u.get("kind") != "rafter" or math.dist(u["a"], u["b"]) < 0.2: continue
        a, b = (u["a"], u["b"]) if R.z(u["a"]) <= R.z(u["b"]) else (u["b"], u["a"])
        fe = R.E[R.face(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))] if R.face(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)) >= 0 else None
        mem(u["id"], "จันทัน (ผู้ใช้วาด)", "rafter", P3(a), P3(b), up=nrm3(fe) if fe else None)
        rafters.append(dict(id=u["id"], a=a, b=b, edge=fe["k"] if fe else -1, s=0.0, user=True))
    # ---- purlins
    npu = 0; spp = sp_p * COS
    for e in R.E:
        if not e["use"] or e.get("purlin") is False or bare: continue
        k = 0
        while True:
            off = 0.10 + k * spp; k += 1
            if off > max(x1 - x0, y1 - y0): break
            A = (e["p"][0] + e["n"][0] * off, e["p"][1] + e["n"][1] * off)
            Lx = math.hypot(x1 - x0, y1 - y0) * 2
            st = (A[0] - e["t"][0] * Lx / 2, A[1] - e["t"][1] * Lx / 2)
            run = None; segs = []; u = 0.0; anyown = False
            while u <= Lx:
                p = (st[0] + e["t"][0] * u, st[1] + e["t"][1] * u)
                own = inside(p, outline) and R.face(p) == e.get("fid", e["k"])
                anyown |= own
                if own and run is None: run = u
                if not own and run is not None: segs.append((run, u - step)); run = None
                u += step
            if not anyown: break
            for (ua, ub) in segs:
                if ub - ua < 0.10: continue
                npu += 1
                pa = (st[0] + e["t"][0] * ua, st[1] + e["t"][1] * ua); pb = (st[0] + e["t"][0] * ub, st[1] + e["t"][1] * ub)
                mem("PU-%d" % npu, "แป @%.2f" % sp_p, "purlin", P3(pa), P3(pb), up=nrm3(e))
    # ---- load path
    BL = {}                 # beam line -> list of (pos, PD, PL, src) point reactions
    def bl_add(l, pos, PD, PL, src): BL.setdefault(l["id"], []).append((pos, PD, PL, src))
    UL = {}                 # beam line -> list of (a, b, wD, wL)
    crease_pts = {c["id"]: [] for c in creases}
    def nearest_crease(p, kind=None):
        best = None
        for c in creases:
            if kind and c["kind"] != kind: continue
            a, b = c["a"], c["b"]; dx, dy = b[0] - a[0], b[1] - a[1]; L2 = dx * dx + dy * dy
            t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2)) if L2 > 0 else 0
            q = (a[0] + t * dx, a[1] + t * dy); d = math.dist(p, q)
            if best is None or d < best[0]: best = (d, c, t)
        return best
    # ---- rafter supports: every roof beam the rafter crosses.  Close under the roof (≤ 0.25 m) the rafter sits on the RC beam
    #      (อเส) ; higher up a steel "คานรับจันทัน" runs along the beam at the rafter underside, carried by "เสาดั้ง" posts on the beam
    #      (at the columns, the run ends and ≤ 2.0 m apart).  The crease at the top end is a support too ; loads by tributary length.
    H_SEAT = 0.25; PSP = 2.0
    XR = {}; XSKIP = set()                          # line id -> [(pos on line, rafter id, u along rafter)] ; crossings ignored (just under the crease)
    def _onb(p): return min(_seg_dist(p, base[k - 1], base[k]) for k in range(len(base))) < 0.06
    LX = {}; EXS = {}                               # plate line past the beam ends: on to the next cross beams (posts there) and out under the eave overhang
    for l in lines:
        ab_ = {}; EXS[l["id"]] = []
        for side_, end_, sg_ in (("a", l["a"], -1), ("b", l["b"], 1)):
            pt_ = (lambda sv: (sv, l["fixed"])) if l["orient"] == "x" else (lambda sv: (l["fixed"], sv))
            if _onb(pt_(end_)): ab_[side_] = end_ + sg_ * (ov + 0.05); continue
            bnd_ = end_
            while abs(bnd_ - end_) < 60 and (inside(pt_(bnd_ + sg_ * 0.02), base) or _onb(pt_(bnd_ + sg_ * 0.02))): bnd_ += sg_ * 0.02
            for o_ in lines:                                                       # stop where the next collinear beam starts
                if o_ is not l and o_["orient"] == l["orient"] and abs(o_["fixed"] - l["fixed"]) < 0.06:
                    if sg_ > 0 and o_["a"] >= end_ - 1e-6: bnd_ = min(bnd_, o_["a"])
                    if sg_ < 0 and o_["b"] <= end_ + 1e-6: bnd_ = max(bnd_, o_["b"])
            cr_ = sorted(((o_["fixed"], o_) for o_ in lines if o_["orient"] != l["orient"] and o_["a"] - 0.06 <= l["fixed"] <= o_["b"] + 0.06
                          and 0.05 < (o_["fixed"] - end_) * sg_ <= (bnd_ - end_) * sg_ + 0.03), key=lambda z: (z[0] - end_) * sg_)
            if cr_:
                far_ = cr_[-1][0]; ab_[side_] = far_ + (sg_ * (ov + 0.05) if _onb(pt_(far_)) else 0.0)
                EXS[l["id"]] += [(round(v_, 4), o_) for v_, o_ in cr_]
            else: ab_[side_] = end_ + sg_ * min(1.0, abs(bnd_ - end_))
        LX[l["id"]] = dict(l, a=ab_["a"], b=ab_["b"])
    for r in rafters:
        Lr = math.dist(r["a"], r["b"]); tc = nearest_crease(r["b"]); top_cr_ = tc is not None and tc[0] < 0.08
        for l in lines:
            t = _seg_cross(r["a"], r["b"], l); ext_ = False
            if t is None:
                t = _seg_cross(r["a"], r["b"], LX[l["id"]]); ext_ = True
                if t is None: continue
                pe_ = (r["a"][0] + (r["b"][0] - r["a"][0]) * t, r["a"][1] + (r["b"][1] - r["a"][1]) * t)
                if R.z(pe_) - Z0 <= H_SEAT: continue                                    # low past the beam end: nothing under it
            p = (r["a"][0] + (r["b"][0] - r["a"][0]) * t, r["a"][1] + (r["b"][1] - r["a"][1]) * t)
            if R.z(p) - Z0 > H_SEAT:
                if top_cr_ and (1 - t) * Lr < 0.6: XSKIP.add((r["id"], l["id"])); continue           # the crease 0.6 m above already holds it: no plate here
                XR.setdefault(l["id"], []).append((_pos_on(l, p), r["id"], t * Lr))
    plates = []; plate_of = {}; npl = 0
    def plate_posts(l, s0, s1):
        e0, e1 = s0, s1; s0, s1 = max(s0, l["a"]), min(s1, l["b"])                 # posts on the beam @ ≤ 2 m ; past it only where a cross beam is under the plate
        ps_ = []
        if s1 >= s0 - 1e-9:
            sp_ = sorted(set([round(s0, 4), round(max(s1, s0), 4)] + [round(v, 4) for v in l.get("sups", []) if s0 + 0.05 < v < s1 - 0.05]))
            ps_ = [sp_[0]]
            for v in sp_[1:]:
                prev = ps_[-1]; n_ = max(1, math.ceil((v - prev) / PSP - 1e-9))
                for k in range(1, n_ + 1): ps_.append(round(prev + (v - prev) * k / n_, 4))
        ps_ += [v for v, _o in EXS.get(l["id"], []) if e0 - 0.05 <= v <= e1 + 0.05 and all(abs(v - w) > 0.05 for w in ps_)]
        xy = (lambda sv: (sv, l["fixed"])) if l["orient"] == "x" else (lambda sv: (l["fixed"], sv))
        ps_ = [v for v in ps_ if not isnop(xy(v))]
        for u in UPOST:                                                            # user posts under this plate
            perp = abs((u["a"][1] if l["orient"] == "x" else u["a"][0]) - l["fixed"]); v = _pos_on(l, u["a"])
            if perp < 0.15 and s0 - 0.05 <= v <= s1 + 0.05 and all(abs(v - w) > 0.15 for w in ps_): ps_.append(round(v, 4))
        return sorted(set(ps_)), xy
    def post_tgt(l, pos):                                                          # (line, position on it) a plate post at pos stands on
        if l["a"] - 1e-6 <= pos <= l["b"] + 1e-6: return l, pos
        o_ = next((o_ for v, o_ in EXS.get(l["id"], []) if abs(v - pos) < 0.06), None)
        return (o_, min(max(l["fixed"], o_["a"]), o_["b"])) if o_ else (l, min(max(pos, l["a"]), l["b"]))
    for l in sorted(lines, key=lambda q: q["id"]):
        pts = sorted(XR.get(l["id"], []))
        if not pts: continue
        runs = [[pts[0]]]
        for q in pts[1:]:
            if q[0] - runs[-1][-1][0] > 1.6 * sp_r: runs.append([q])
            else: runs[-1].append(q)
        for run in runs:
            s0 = max(LX[l["id"]]["a"], run[0][0] - 0.10); s1 = min(LX[l["id"]]["b"], run[-1][0] + 0.10)
            if s1 - s0 < 0.05: s0, s1 = run[0][0] - 0.05, run[0][0] + 0.05
            npl += 1; pid = "PL-%d" % npl
            if pid in skip or bare: continue                                               # deleted plate: these rafters lose that support
            ps_, xy = plate_posts(l, s0, s1)
            pl = dict(id=pid, line=l, s0=s0, s1=s1, posts=ps_, loads=[], xy=xy)
            plates.append(pl)
            for q in run: plate_of[(q[1], l["id"])] = pl
            mem(pid, "คานรับจันทัน (อเส) บนเสาดั้ง แนว %s" % l["id"], "plate", P3(xy(s0)), P3(xy(s1)))
    UOTHER = []
    for u in UM:
        if u.get("kind") in ("post", "rafter"): continue
        s_a, s_b = _snap(lines, u["a"], 0.15), _snap(lines, u["b"], 0.15)
        if u.get("kind") == "plate" and s_a and s_b and s_a[1] is s_b[1] and abs(s_b[2] - s_a[2]) > 0.05:
            l = s_a[1]; s0, s1 = sorted((s_a[2], s_b[2])); ps_, xy = plate_posts(l, s0, s1)
            pl = dict(id=u["id"], line=l, s0=s0, s1=s1, posts=ps_, loads=[], xy=xy, user=True); plates.append(pl)
            for pos, rid, _u in XR.get(l["id"], []):
                if s0 - 0.05 <= pos <= s1 + 0.05: plate_of[(rid, l["id"])] = pl
            mem(u["id"], "คานรับจันทัน (ผู้ใช้วาด) แนว %s" % l["id"], "plate", P3(xy(s0)), P3(xy(s1)))
        else: UOTHER.append(u)
    XRSET = {(rid, lid) for lid, lst in XR.items() for _p, rid, _u in lst}; LONE = []
    run_max = 0.0
    for r in rafters:
        a, b = r["a"], r["b"]; Lr = math.dist(a, b)
        S = []                                     # (u along rafter, target)
        for l in lines:
            t = _seg_cross(a, b, l)
            if t is None and (r["id"], l["id"]) in plate_of: t = _seg_cross(a, b, LX[l["id"]])       # on the plate's cantilever past the beam end
            if t is None: continue
            pl = plate_of.get((r["id"], l["id"]))
            if (r["id"], l["id"]) in XSKIP: continue
            if pl is None and (r["id"], l["id"]) in XRSET: continue               # high above the beam and its plate was deleted
            S.append((t * Lr, ("plate", pl, _pos_on(l, (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))) if pl else ("beam", l)))
        top_cr = nearest_crease(b)
        if top_cr is not None and top_cr[0] < 0.08 and not any(abs(u - Lr) < 0.15 for u, _ in S): S.append((Lr, ("crease", top_cr[1], top_cr[2])))
        low_cr = nearest_crease(a, "valley")             # valley jack rafter: its foot rests on the valley
        if low_cr is not None and low_cr[0] < 0.08 and not any(u < 0.15 for u, _ in S): S.append((0.0, ("crease", low_cr[1], low_cr[2])))
        S.sort(key=lambda z: z[0])
        if inside(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), base) and (len(S) < 2 or S[-1][0] < Lr - max(0.6, 0.45 * Lr)): LONE.append(r["id"])
        if not S: continue
        wD, wL = qD * sp_r, qL * sp_r
        us = [u for u, _ in S]; mids = [0.0] + [(us[k] + us[k + 1]) / 2 for k in range(len(us) - 1)] + [Lr]
        for k in range(len(us) - 1): run_max = max(run_max, us[k + 1] - us[k])
        if len(us) == 1: run_max = max(run_max, max(us[0], Lr - us[0]))
        for k, (u, tgt) in enumerate(S):
            f = (mids[k + 1] - mids[k]) / Lr; PD, PL = wD * Lr * f, wL * Lr * f
            if tgt[0] == "beam":
                l = tgt[1]; p = (a[0] + (b[0] - a[0]) * u / Lr, a[1] + (b[1] - a[1]) * u / Lr); pos = _pos_on(l, p)
                UL.setdefault(l["id"], []).append((pos - sp_r / 2, pos + sp_r / 2, PD / sp_r, PL / sp_r))
            elif tgt[0] == "plate": tgt[1]["loads"].append((tgt[2], PD, PL))
            else: crease_pts[tgt[1]["id"]].append((tgt[2], PD, PL))
    # crease supports
    posts = []; trusses = []; ties = []; CHK = []
    def support_at(p, z_top, P_D, P_L, desc, line=None):
        u = upost_at(p)
        if u is not None:                                                          # a user-drawn post stands here: it is the support
            s = _snap(lines, u["a"]) or ((0.0, line, _pos_on(line, u["a"])) if line is not None else None)
            if s:
                UCONS.add(u["id"]); zt = R.z(u["a"])
                bl_add(s[1], s[2], P_D + post_w * (zt - z_seat), P_L, "CS")
                posts.append(dict(p=u["a"], top=u["a"], z=zt, PD=P_D, PL=P_L, line=s[1]["id"], desc=desc + " — ผู้ใช้วาด", uid=u["id"])); return
        if bare:                                                                   # frame drawn by hand: no automatic post -> flagged, load to the nearest beam
            l = line or min(lines, key=lambda l: abs((p[1] if l["orient"] == "x" else p[0]) - l["fixed"]) + max(0.0, l["a"] - _pos_on(l, p), _pos_on(l, p) - l["b"]))
            bl_add(l, min(max(_pos_on(l, p), l["a"]), l["b"]), P_D, P_L, "CS")
            CHK.append(("ng", "จุด (%.2f, %.2f) %s ไม่มีเสาดั้งรับ — วาดเสาดั้งตรงจุดนี้" % (p[0], p[1], desc))); return
        s = (0.0, line, _pos_on(line, p)) if line is not None else _snap(lines, p)
        if s:
            bl_add(s[1], s[2], P_D + post_w * (z_top - z_seat), P_L, "CS")
            posts.append(dict(p=(s[1]["fixed"], s[2]) if s[1]["orient"] == "y" else (s[2], s[1]["fixed"]), top=p, z=z_top, PD=P_D, PL=P_L, line=s[1]["id"], desc=desc))
            return
        # no RC beam under the point: steel tie beam "TB" across the two nearest parallel beams (shorter span ; RC beams before eave beams), post on it
        best = None
        for pref in (False, True):
            for orient, coord, along in (("y", p[0], p[1]), ("x", p[1], p[0])):
                cand = [l for l in lines if l["orient"] == orient and (pref or not l.get("ev")) and l["a"] - 1e-6 <= along <= l["b"] + 1e-6]
                lo = [l for l in cand if l["fixed"] < coord]; hi = [l for l in cand if l["fixed"] > coord]
                if lo and hi:
                    la = max(lo, key=lambda l: l["fixed"]); lb = min(hi, key=lambda l: l["fixed"]); span = lb["fixed"] - la["fixed"]
                    if best is None or span < best[0]: best = (span, orient, la, lb, coord, along)
            if best: break
        if best is None:
            l = min(lines, key=lambda l: abs((p[1] if l["orient"] == "x" else p[0]) - l["fixed"]))
            bl_add(l, min(max(_pos_on(l, p), l["a"]), l["b"]), P_D, P_L, "CS")
            CHK.append(("ng", "จุด (%.2f, %.2f) %s ไม่มีคานรองรับทั้งสองข้าง — เพิ่มคาน/เสาใต้จุดนี้" % (p[0], p[1], desc))); return
        span, orient, la, lb, coord, along = best
        fa = (lb["fixed"] - coord) / span; tid = "TB-%d" % (len(ties) + 1)
        Wt = post_w * span + post_w * max(z_top - z_seat, 0.0)                    # tie + post self-weight
        for l, f in ((la, fa), (lb, 1 - fa)): bl_add(l, along, (P_D + Wt) * f, P_L * f, "CS")
        pa, pb = ((la["fixed"], along), (lb["fixed"], along)) if orient == "y" else ((along, la["fixed"]), (along, lb["fixed"]))
        ties.append(dict(id=tid, pa=pa, pb=pb, pc=p, span=span, a=span * (1 - fa), PD=P_D, PL=P_L, la=la["id"], lb=lb["id"]))
        posts.append(dict(p=p, top=p, z=z_top, PD=P_D, PL=P_L, line=tid, desc=desc + " บนคานเหล็กรับเสาดั้ง " + tid, tie=tid))
    crease_span_max = 0.0; crease_w_max = 0.0; REQ = []; crease_M_max = 0.0; crease_M_span = 0.0
    for c in creases:
        a, b = c["a"], c["b"]; Lc = math.dist(a, b)
        sup = []
        for l in lines:
            t = _seg_cross(a, b, l)
            if t is not None and all(abs(t - u) > 0.02 for u, _ in sup): sup.append((t, ("beam", l)))
        near_end = lambda tt: any(abs(t - tt) * Lc < 0.30 for t, _ in sup)
        for tt, pp in ((0.0, a), (1.0, b)):          # crease ends over the building (not in the eave overhang) need a post
            if not near_end(tt) and inside(pp, base) and R.z(pp) > ZE + 0.05: sup.append((tt, ("post", pp)))
        at_ = lambda t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        sup = [z for z in sup if not ((z[1][0] == "post" or R.z(at_(z[0])) - z_seat > 0.25) and isnop(at_(z[0])) and upost_at(at_(z[0])) is None)]
        for u in UPOST:                                                            # user posts drawn under the crease
            L2 = Lc * Lc
            if L2 <= 0: continue
            t = max(0.0, min(1.0, ((u["a"][0] - a[0]) * (b[0] - a[0]) + (u["a"][1] - a[1]) * (b[1] - a[1])) / L2))
            if math.dist(at_(t), u["a"]) < 0.15 and all(abs(t - z[0]) * Lc > 0.15 for z in sup): sup.append((t, ("post", at_(t))))
        sup.sort(key=lambda z: z[0])
        loads = list(crease_pts[c["id"]])
        totD = sum(v[1] for v in loads); totL = sum(v[2] for v in loads)
        if Lc > 0: crease_w_max = max(crease_w_max, (totD + totL) / Lc)
        for i in range(len(sup) - 1): crease_span_max = max(crease_span_max, (sup[i + 1][0] - sup[i][0]) * Lc)
        if not sup: continue
        for i in range(len(sup) - 1):                 # simple-span moment of each crease segment (service D+L)
            t1, t2 = sup[i][0], sup[i + 1][0]; Ls = (t2 - t1) * Lc
            if Ls < 0.05: continue
            pl = [((t - t1) * Lc, PD + PL) for t, PD, PL in loads if t1 < t < t2]
            Rb = sum(P * u for u, P in pl) / Ls; Ra = sum(P for _, P in pl) - Rb
            Mx = 0.0
            for u, _ in pl: Mx = max(Mx, Ra * u - sum(P * (u - v) for v, P in pl if v < u))
            if Mx > crease_M_max: crease_M_max, crease_M_span = Mx, Ls
        acc = [[0.0, 0.0] for _ in sup]
        ts = [s_[0] for s_ in sup]
        for t0, side in ((ts[0], -1), (ts[-1], 1)):          # crease cantilevering past its end support (a post deleted): M = ΣP·d -> equivalent span 2·d
            ov_ = [(abs(t - t0) * Lc, PD + PL) for t, PD, PL in loads if (t - t0) * side > 1e-9]
            Mc = sum(d * P for d, P in ov_)
            if Mc > crease_M_max: crease_M_max, crease_M_span = Mc, 2 * max(d for d, _ in ov_)
            if ov_: crease_span_max = max(crease_span_max, 2 * max(d for d, _ in ov_))
        for t, PD, PL in loads:
            if t <= ts[0]: acc[0][0] += PD; acc[0][1] += PL; continue
            if t >= ts[-1]: acc[-1][0] += PD; acc[-1][1] += PL; continue
            for i in range(len(ts) - 1):
                if ts[i] <= t <= ts[i + 1]:
                    f = (t - ts[i]) / max(ts[i + 1] - ts[i], 1e-9)
                    acc[i][0] += PD * (1 - f); acc[i][1] += PL * (1 - f); acc[i + 1][0] += PD * f; acc[i + 1][1] += PL * f; break
        for (t, tgt), (PD, PL) in zip(sup, acc):
            p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            if tgt[0] == "beam":
                zt = R.z(p)
                if zt - z_seat > 0.25:                    # crease passes above the beam -> CS post on the beam
                    for rq in REQ:
                        if math.dist(rq[0], p) < 0.15: rq[1] += PD; rq[2] += PL; rq[3].append(c["id"]); break
                    else: REQ.append([p, PD, PL, [c["id"]], tgt[1]])
                else: bl_add(tgt[1], _pos_on(tgt[1], p), PD, PL, c["id"])
            else:
                for rq in REQ:
                    if math.dist(rq[0], p) < 0.15: rq[1] += PD; rq[2] += PL; rq[3].append(c["id"]); break
                else: REQ.append([p, PD, PL, [c["id"]]])
    for rq in REQ:
        p, PD, PL, ids = rq[:4]
        support_at(p, R.z(p), PD, PL, "รับ " + ", ".join(ids), rq[4] if len(rq) > 4 else None)
    plate_M_max = 0.0; plate_span = 0.0; nposts_c = len(posts); plate_nopost = []
    for pl in plates:
        l = pl["line"]; ps_ = pl["posts"]; acc = [[0.0, 0.0] for _ in ps_]
        for pos, PD, PL in (pl["loads"] if ps_ else ()):
            if pos <= ps_[0]: acc[0][0] += PD; acc[0][1] += PL; continue
            if pos >= ps_[-1]: acc[-1][0] += PD; acc[-1][1] += PL; continue
            for k in range(len(ps_) - 1):
                if ps_[k] <= pos <= ps_[k + 1]:
                    f = (pos - ps_[k]) / max(ps_[k + 1] - ps_[k], 1e-9); acc[k][0] += PD * (1 - f); acc[k][1] += PL * (1 - f); acc[k + 1][0] += PD * f; acc[k + 1][1] += PL * f; break
        for k in range(len(ps_) - 1):
            Ls = ps_[k + 1] - ps_[k]; pl_ = [(pos - ps_[k], PD + PL) for pos, PD, PL in pl["loads"] if ps_[k] < pos < ps_[k + 1]]
            if Ls < 0.05: continue
            Rb = sum(P * u for u, P in pl_) / Ls; Ra = sum(P for _, P in pl_) - Rb; Mx = 0.0
            for u, _ in pl_: Mx = max(Mx, Ra * u - sum(P * (u - v) for v, P in pl_ if v < u))
            if Mx > plate_M_max: plate_M_max, plate_span = Mx, Ls
        if ps_:
            for p0, side in ((ps_[0], -1), (ps_[-1], 1)):      # plate cantilevering past its end post (a post deleted)
                ov_ = [(abs(pos - p0), PD + PL) for pos, PD, PL in pl["loads"] if (pos - p0) * side > 1e-9]
                Mc = sum(d * P for d, P in ov_)
                if Mc > plate_M_max: plate_M_max, plate_span = Mc, 2 * max(d for d, _ in ov_)
        if not ps_:                                                                # every post deleted: the plate rests on the beam
            for pos, PD, PL in pl["loads"]: bl_add(l, min(max(pos, l["a"]), l["b"]), PD, PL, "CS")
            plate_nopost.append(pl["id"]); continue
        for pos, (PD, PL) in zip(ps_, acc):
            xy = pl["xy"](pos); zt = R.z(xy)
            if any(math.dist(q["p"], xy) < 0.15 for q in posts[:nposts_c]):          # a crease post is already there: it carries the plate too
                q = [q for q in posts[:nposts_c] if math.dist(q["p"], xy) < 0.15][0]; q["PD"] += PD; q["PL"] += PL; bl_add(*post_tgt(l, pos), PD, PL, "CS"); continue
            u = upost_at(xy); uid = None
            if u is not None: UCONS.add(u["id"]); xy = u["a"]; zt = R.z(xy); uid = u["id"]
            bl_add(*post_tgt(l, pos), PD + post_w * max(zt - z_seat, 0.0), PL, "CS")
            posts.append(dict(p=xy, top=xy, z=zt, PD=PD, PL=PL, line=post_tgt(l, pos)[0]["id"], desc="รับคานรับจันทัน %s" % pl["id"] + (" — ผู้ใช้วาด" if uid else ""), plate=True, uid=uid))
    USW = []                                                                       # self-weight of user members that carry nothing (after the area scaling)
    for u in UPOST:
        if u["id"] in UCONS: continue
        zt = R.z(u["a"]); s = _snap(lines, u["a"])
        if s: USW.append((s[1], s[2], post_w * max(zt - z_seat, 0.0)))
        posts.append(dict(p=u["a"], top=u["a"], z=zt, PD=0.0, PL=0.0, line=s[1]["id"] if s else "-", desc="ผู้ใช้วาด ไม่ได้รับชิ้นใด", uid=u["id"]))
    for u in UOTHER:
        k = u.get("kind") if u.get("kind") in ("rafter", "purlin", "plate", "truss") else "truss"
        A3 = (u["a"][0], u["a"][1], z_seat) if k == "truss" else P3(u["a"]); B3 = P3(u["b"])
        mem(u["id"], {"rafter": "จันทัน", "purlin": "แป", "plate": "คานรับจันทัน", "truss": "ค้ำยัน"}[k] + " (ผู้ใช้วาด)", k, A3, B3)
        Wt = post_w * math.dist(A3, B3)
        for p in (u["a"], u["b"]):
            s = _snap(lines, p, 1e9)
            if s: USW.append((s[1], min(max(s[2], s[1]["a"]), s[1]["b"]), Wt / 2))
    ncs = 0
    for ps in posts:
        if ps.get("uid"): pid_ = ps["uid"]
        else: ncs += 1; pid_ = "CS-%d" % ncs
        ps["id"] = pid_
        z_b = z_seat + 0.15 if ps.get("tie") else z_seat
        mem(pid_, ("เสาดั้ง (%s)" if ps.get("plate") else "ดั้ง CS (%s)") % ps["desc"], "post", (ps["p"][0], ps["p"][1], z_b), (ps["p"][0], ps["p"][1], ps["z"]))
    tie_M = 0.0; tie_L = 0.0
    for t_ in ties:                                                                # steel tie beams under posts with no RC beam below
        pa, pb = t_["pa"], t_["pb"]
        mem(t_["id"], "คานเหล็กรับเสาดั้ง (ไม่มีคาน ค.ส.ล. ใต้) %s–%s" % (t_["la"], t_["lb"]), "plate", (pa[0], pa[1], z_seat + 0.075), (pb[0], pb[1], z_seat + 0.075))
        a_ = t_["a"]; b_ = t_["span"] - a_; Mt = (t_["PD"] + t_["PL"]) * a_ * b_ / max(t_["span"], 1e-6)
        if Mt > tie_M: tie_M, tie_L = Mt, t_["span"]
    # ---- steel eave beams (EV): their loads go to the supports on the edge (roof beam reaching the edge / column with no beam / the eave beam at the corner)
    CPTS = {}; ev_M = 0.0; ev_L = 0.0; EVD = {ev["id"]: ev for ev in EVL}
    order_ = []; left_ = list(EVL)                                                  # an eave beam goes before the eave beams it rests on
    while left_:
        nxt_ = [e_ for e_ in left_ if not any(t[0] == "E" and t[1] == e_["id"] for o_ in left_ for _v, t in o_["esup"])] or left_[:1]
        for e_ in nxt_: order_.append(e_); left_.remove(e_)
    for ev in order_:
        pts_ = [(pos, PD, PL) for pos, PD, PL, _s in BL.pop(ev["id"], [])]
        for u_, v_, wD_, wL_ in UL.pop(ev["id"], []):
            u_, v_ = max(u_, ev["a"]), min(v_, ev["b"]); n_ = max(1, int(math.ceil((v_ - u_) / 0.10)))
            for i_ in range(n_):
                if v_ <= u_: break
                d_ = (v_ - u_) / n_; pts_.append((u_ + (i_ + 0.5) * d_, wD_ * d_, wL_ * d_))
        S_ = sorted(set(round(v, 4) for v, _ in ev["esup"]))
        used_ = any(_seg_cross(r["a"], r["b"], ev) is not None for r in rafters) or any(_seg_cross(c["a"], c["b"], ev) is not None for c in creases) or \
            any(ps.get("line") == ev["id"] for ps in posts) or any(pl["line"] is ev for pl in plates)
        if not used_ and not pts_: continue
        mem(ev["id"], "คานเหล็กขอบหลังคา (ไม่มีคาน ค.ส.ล.) %s = %.2f ม. ช่วง %.2f–%.2f" % ("Y" if ev["orient"] == "x" else "X", ev["fixed"], ev["a"], ev["b"]), "plate",
            P3(((ev["a"], ev["fixed"]) if ev["orient"] == "x" else (ev["fixed"], ev["a"])))[:2] + (z_seat - 0.075,), P3(((ev["b"], ev["fixed"]) if ev["orient"] == "x" else (ev["fixed"], ev["b"])))[:2] + (z_seat - 0.075,))
        if not S_:
            CHK.append(("ng", "คานเหล็กขอบหลังคา %s (%s = %.2f, %.2f–%.2f) ไม่มีเสา/คานรับ — เพิ่มเสาหรือปรับขอบเขตหลังคา" % (ev["id"], "Y" if ev["orient"] == "x" else "X", ev["fixed"], ev["a"], ev["b"])))
            real_ = [l for l in lines if not l.get("ev")]                         # keep the load: the nearest roof beam takes it (flagged NG above)
            if real_:
                pm = ((ev["a"] + ev["b"]) / 2, ev["fixed"]) if ev["orient"] == "x" else (ev["fixed"], (ev["a"] + ev["b"]) / 2)
                l = min(real_, key=lambda l: abs((pm[1] if l["orient"] == "x" else pm[0]) - l["fixed"]) + max(0.0, l["a"] - _pos_on(l, pm), _pos_on(l, pm) - l["b"]))
                BL.setdefault(l["id"], []).append((min(max(_pos_on(l, pm), l["a"]), l["b"]), sum(q[1] for q in pts_), sum(q[2] for q in pts_), "CS"))
            continue
        acc = {v: [0.0, 0.0] for v in S_}
        for pos, PD, PL in pts_:
            if pos <= S_[0]: acc[S_[0]][0] += PD; acc[S_[0]][1] += PL; continue
            if pos >= S_[-1]: acc[S_[-1]][0] += PD; acc[S_[-1]][1] += PL; continue
            for k in range(len(S_) - 1):
                if S_[k] <= pos <= S_[k + 1]:
                    f = (pos - S_[k]) / max(S_[k + 1] - S_[k], 1e-9)
                    acc[S_[k]][0] += PD * (1 - f); acc[S_[k]][1] += PL * (1 - f); acc[S_[k + 1]][0] += PD * f; acc[S_[k + 1]][1] += PL * f; break
        for k in range(len(S_) - 1):                                                 # simple-span moments + cantilevers past the end supports
            Ls = S_[k + 1] - S_[k]; pl_ = [(pos - S_[k], PD + PL) for pos, PD, PL in pts_ if S_[k] < pos < S_[k + 1]]
            if Ls < 0.05: continue
            Rb = sum(P * u for u, P in pl_) / Ls; Ra = sum(P for _, P in pl_) - Rb; Mx = 0.0
            for u, _ in pl_: Mx = max(Mx, Ra * u - sum(P * (u - v) for v, P in pl_ if v < u))
            if Mx > ev_M: ev_M, ev_L = Mx, Ls
        for p0, side, end in ((S_[0], -1, ev["a"]), (S_[-1], 1, ev["b"])):
            ov_ = [(abs(pos - p0), PD + PL) for pos, PD, PL in pts_ if (pos - p0) * side > 1e-9]
            Mc = sum(d * P for d, P in ov_)
            if Mc > ev_M: ev_M, ev_L = Mc, 2 * max(d for d, _ in ov_)
            if abs(end - p0) > 1.0:
                pe = (end, ev["fixed"]) if ev["orient"] == "x" else (ev["fixed"], end)
                CHK.append(("warn", "คานเหล็กขอบหลังคา %s ยื่นจากจุดรองรับ %.2f ม. ถึงมุม (%.2f, %.2f) — แนะนำเพิ่มเสาที่มุม หรือหดขอบเขตหลังคา" % (ev["id"], abs(end - p0), pe[0], pe[1])))
        for v in S_:
            PD, PL = acc[v]
            if PD + PL < 1e-9: continue
            hold = [t for vv, t in ev["esup"] if abs(vv - v) < 1e-3]
            t = next((t for t in hold if t[0] == "L"), None) or next((t for t in hold if t[0] == "E"), None) or hold[0]
            if t[0] == "L": BL.setdefault(t[1], []).append((t[2], PD, PL, "CS"))
            elif t[0] == "E": BL.setdefault(t[1], []).append((t[2], PD, PL, "CS"))
            else: c_ = CPTS.setdefault(t[1], [0.0, 0.0]); c_[0] += PD; c_[1] += PL
    # ---- merge uniform loads per line into steps
    LOADS = []
    for lid, segs in UL.items():
        l = [x for x in lines if x["id"] == lid][0]
        br = sorted(set([max(l["a"], min(l["b"], v)) for s_ in segs for v in s_[:2]]))
        for u, v in zip(br[:-1], br[1:]):
            if v - u < 1e-6: continue
            m = (u + v) / 2
            wD = sum(s_[2] for s_ in segs if s_[0] - EPS <= m <= s_[1] + EPS); wL = sum(s_[3] for s_ in segs if s_[0] - EPS <= m <= s_[1] + EPS)
            if wD + wL < 1e-6: continue
            if LOADS and LOADS[-1][0] == lid and abs(LOADS[-1][2] - u) < 1e-6 and abs(LOADS[-1][3] - wD) < 0.5 and abs(LOADS[-1][4] - wL) < 0.5:
                LOADS[-1][2] = v
            else: LOADS.append([lid, u, v, wD, wL, "ROOF"])
    totD = sum((r[2] - r[1]) * r[3] for r in LOADS) + sum(p[1] for lst in BL.values() for p in lst) + sum(v[0] for v in CPTS.values())
    k_ = area(outline) * qD / totD if totD > 0 else 1.0      # rafter tributaries miss small corner areas -> scale to the full roof area
    LOADS = [(r[0], r[1], r[2], r[3] * k_, r[4] * k_, r[5]) for r in LOADS]
    BL = {lid: [(pos, PD * k_, PL * k_, src) for pos, PD, PL, src in lst] for lid, lst in BL.items()}
    for ps in posts: ps["PD"] *= k_; ps["PL"] *= k_
    CPTS = {c: (v[0] * k_, v[1] * k_) for c, v in CPTS.items()}
    for l, pos, W_ in USW: BL.setdefault(l["id"], []).append((pos, W_, 0.0, "US"))
    PTS = []
    for lid, lst in BL.items():
        for pos, PD, PL, src in lst:
            if PD + PL < 1e-6: continue
            PTS.append((lid, round(pos, 3), PD, PL, "CS" if src in ("CS", "US") else ("TR" if src == "TR" else "RG"),
                        {"CS": "ดั้ง CS (หลังคาอัตโนมัติ)", "TR": "โครงขื่อ-ดั้ง (หลังคาอัตโนมัติ)", "US": "น้ำหนักชิ้นหลังคาที่ผู้ใช้วาด"}.get(src, "%s วางบนคาน" % src)))
    # ---- display faces: non-uniform grid
    gx = sorted(set([round(p[0], 4) for p in outline] + [round(c[k][0], 4) for c in creases for k in "ab"] +
                    [round(x0 + i * 0.5, 4) for i in range(int((x1 - x0) / 0.5) + 1)]))
    gy = sorted(set([round(p[1], 4) for p in outline] + [round(c[k][1], 4) for c in creases for k in "ab"] +
                    [round(y0 + i * 0.5, 4) for i in range(int((y1 - y0) / 0.5) + 1)]))
    TRIS = []
    for i in range(len(gx) - 1):
        for j in range(len(gy) - 1):
            xa_, xb_, ya_, yb_ = gx[i], gx[i + 1], gy[j], gy[j + 1]
            if xb_ - xa_ < 1e-4 or yb_ - ya_ < 1e-4 or not inside(((xa_ + xb_) / 2, (ya_ + yb_) / 2), outline): continue
            c00, c10, c11, c01 = [(x_, y_, round(R.z((x_, y_)), 4)) for x_, y_ in ((xa_, ya_), (xb_, ya_), (xb_, yb_), (xa_, yb_))]
            zc = R.z(((xa_ + xb_) / 2, (ya_ + yb_) / 2))
            if abs((c00[2] + c11[2]) / 2 - zc) <= abs((c10[2] + c01[2]) / 2 - zc):
                TRIS += [[list(c00), list(c10), list(c11)], [list(c00), list(c11), list(c01)]]
            else:
                TRIS += [[list(c00), list(c10), list(c01)], [list(c10), list(c11), list(c01)]]
    plate_M_max = max(plate_M_max, tie_M, ev_M); plate_span = plate_span if plate_M_max > max(tie_M, ev_M) else (tie_L if tie_M >= ev_M else ev_L)
    # ---- completeness check: every member supported
    if LONE: CHK.append(("ng", "จันทัน %d ตัวมีจุดรองรับไม่พอ (%s) — ปลายลอย ตรวจคาน/คานรับจันทัน/อกไก่ใต้จันทัน" % (len(LONE), ", ".join(LONE[:8]) + (" …" if len(LONE) > 8 else ""))))
    for c in creases:
        a, b = c["a"], c["b"]; Lc = math.dist(a, b)
        if Lc < 0.05: continue
        hold = []
        for l in lines:
            t = _seg_cross(a, b, l)
            if t is not None: hold.append(t)
        for ps in posts:
            if _seg_dist(ps["top"] if ps.get("top") else ps["p"], a, b) < 0.20: hold.append(max(0.0, min(1.0, ((ps["p"][0] - a[0]) * (b[0] - a[0]) + (ps["p"][1] - a[1]) * (b[1] - a[1])) / (Lc * Lc))))
        for tt, pp in ((0.0, a), (1.0, b)):
            if inside(pp, base) and R.z(pp) > ZE + 0.05 and not any(abs(h - tt) * Lc < 0.35 for h in hold):
                CHK.append(("ng", "%s %s ปลาย (%.2f, %.2f) ไม่มีเสาดั้ง/คานรับ" % ({"ridge": "อกไก่", "hip": "ตะเข้สัน", "valley": "ตะเข้ราง"}[c["kind"]], c["id"], pp[0], pp[1])))
        if c["kind"] == "valley":                                                  # valley: foot at the inner corner must sit on a beam / column
            if not any(h * Lc < 0.35 for h in hold) and inside(a, base):
                CHK.append(("ng", "ตะเข้ราง %s ปลายล่าง (%.2f, %.2f) ไม่มีคาน/เสารับที่มุมใน" % (c["id"], a[0], a[1])))
            hs = sorted(set([0.0, 1.0] + [h for h in hold]))
            gap = max((hs[i + 1] - hs[i]) * Lc for i in range(len(hs) - 1))
            if gap > 4.0: CHK.append(("warn", "ตะเข้ราง %s ช่วงระหว่างจุดรองรับ %.2f ม. (> 4 ม.) — เพิ่มเสาดั้งกลางช่วง" % (c["id"], gap)))
    for pl in plates:
        if not pl["posts"]: CHK.append(("ng", "คานรับจันทัน %s ไม่มีเสาดั้ง" % pl["id"]))
    if ties: CHK.append(("info", "คานเหล็กรับเสาดั้ง %d ตัว (%s) — จุดใต้อกไก่/ตะเข้ที่ไม่มีคาน ค.ส.ล. รองรับ ; ถ้าต้องการวางเสาดั้งบนคาน ค.ส.ล. ให้เพิ่มคานหลังคาแนวนั้น" % (len(ties), ", ".join(t["id"] for t in ties))))
    if EVL: CHK.append(("info", "คานเหล็กขอบหลังคา %d ตัว (%s) ตามขอบที่ไม่มีคาน ค.ส.ล." % (len(EVL), ", ".join(e["id"] for e in EVL))))
    if CPTS: CHK.append(("info", "น้ำหนักหลังคาลงหัวเสาโดยตรง: " + ", ".join("%s %.0f/%.0f กก." % (c, v[0], v[1]) for c, v in CPTS.items())))
    post_L_max = max([ps["z"] - z_seat for ps in posts] + [0.0])
    post_P_max = max([ps["PD"] + ps["PL"] for ps in posts] + [0.0])
    stats = dict(mrdir=mrdir, wings=[dict(rect=w["rect"], ext=w["ext"], axis=w["axis"], dir=w["dir"]) for w in WG] if WG else None, type=typ, type_th=TYPES.get(typ, typ), rdir=rdir, shed_low=shed_low, slope=slope, ov=ov, sp_r=sp_r, sp_p=sp_p,
                 area=area(outline), base_area=area(base) if len(base) >= 3 else 0.0, rect=rect, run_max=run_max, crease_span_max=crease_span_max,
                 crease_w_max=crease_w_max, crease_M_max=crease_M_max * k_, crease_M_span=crease_M_span, post_L_max=post_L_max, post_P_max=post_P_max, n_rafter=len(rafters), n_post=len(posts), n_truss=0, n_tie=len(ties), n_ev=len(EVL), check=[list(c) for c in CHK], bare=bool(bare), fp=[list(_rect(r)) for r in fp] if fp else None, n_plate=len(plates), plate_M_max=plate_M_max * k_, plate_span=plate_span, n_user=len(UM), user=[dict(id=u["id"], kind=u.get("kind"), a=list(u["a"]), b=list(u["b"])) for u in UM], nopost=[list(q) for q in NOP], plate_nopost=plate_nopost, **{"del": sorted(skip)})
    geom = dict(ridges=[(c["a"], c["b"]) for c in creases if c["kind"] == "ridge"], hips=[(c["a"], c["b"]) for c in creases if c["kind"] == "hip"],
                valleys=[(c["a"], c["b"]) for c in creases if c["kind"] == "valley"], outline=outline)
    geom["hips_all"] = geom["hips"] + geom["valleys"]
    return dict(roof=R, base=base, outline=outline, ZE=ZE, Z0=Z0, MEM=MEM, TRIS=TRIS, LOADS=LOADS, PTS=PTS, posts=posts,
                trusses=trusses, ties=ties, ev=EVL, CPTS=CPTS, geom=geom, stats=stats, creases=creases)


def suggest(lines):
    """roof type the building suits: rectangle -> gable along the long side when long (≥ 1.6), otherwise hip ; L/T/U -> hip"""
    base = footprint(lines)
    if len(base) != 4: return dict(type="hip", rdir="x", why="ผังอาคารไม่เป็นสี่เหลี่ยม (รูป L/T/U) → ปั้นหยาเหมาะที่สุด ไม่มีผนังจั่วรับแรงลม")
    xs = [p[0] for p in base]; ys = [p[1] for p in base]; W, Hh = max(xs) - min(xs), max(ys) - min(ys)
    if max(W, Hh) / max(min(W, Hh), 1e-6) >= 1.6:
        return dict(type="gable", rdir="x" if W >= Hh else "y", why="ผังสี่เหลี่ยมยาว %.2f×%.2f ม. → จั่วแนวสันตามด้านยาว โครงง่าย ประหยัด" % (W, Hh))
    return dict(type="hip", rdir="x" if W >= Hh else "y", why="ผังเกือบจัตุรัส %.2f×%.2f ม. → ปั้นหยา" % (W, Hh))


if __name__ == "__main__":
    import json, sys
    L = [dict(id="R-1", orient="x", fixed=0.0, a=0, b=6.85), dict(id="R-2", orient="x", fixed=3.0, a=0, b=6.85), dict(id="R-3", orient="x", fixed=5.5, a=0, b=6.85),
         dict(id="R-4", orient="x", fixed=8.5, a=0, b=6.85), dict(id="R-5", orient="x", fixed=12.0, a=1.85, b=6.85), dict(id="R-A", orient="y", fixed=0, a=0, b=8.5),
         dict(id="R-C", orient="y", fixed=3.6, a=0, b=8.5), dict(id="R-D", orient="y", fixed=6.85, a=0, b=12), dict(id="R-B", orient="y", fixed=1.85, a=8.5, b=12)]
    for typ in sys.argv[1:] or ["hip"]:
        r = generate(L, typ=typ)
        print(typ, r["outline"], r["stats"])
        kinds = {}
        for m in r["MEM"]: kinds[m["kind"]] = kinds.get(m["kind"], 0) + 1
        print(kinds); print(r["geom"]["ridges"], r["geom"]["hips"], r["geom"]["valleys"])
        print("posts", [(p["line"], p["p"]) for p in r["posts"]], "trusses", [(t["id"], t["pa"], t["pb"]) for t in r["trusses"]])
        print("sum D roof", round(sum((b - a) * wD for _, a, b, wD, wL, _s in r["LOADS"]) + sum(p[2] for p in r["PTS"])), "area*q", round(r["stats"]["area"] * 60))
