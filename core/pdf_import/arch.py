# -*- coding: utf-8 -*-
"""Architectural floor plan (vector PDF page) -> structural layout for assemble.py  (import option 2: "แบบสถาปัตย์ — สกิลวาดคาน/เสาเอง")
reads pcfg.json {pdf, S (pt per metre)} ; writes cols.json, lines.json, panels_raw.json, marks.json ([]), arch.json (walls, generated columns, rooms) ;
sets X0 / Y0 in pcfg.json (origin = left-most / top-most column, x = page right, y = page down — same as the structural importer)
  walls   : pairs of parallel axis-aligned lines 7–32 cm apart, overlapping ≥ 0.25 m, not part of a repeated hatch (window glazing lines inside a wall are kept: a beam runs under windows) ;
            collinear pieces joined across openings ≤ OPEN m (doors / windows: the beam runs under them), pieces < 0.6 m dropped
  columns : filled squares / rectangles 14–45 cm (poché) ; plus generated ones: free wall ends, wall corners / T-junctions on the outside wall
            when the drawing shows no columns, and spans > SPAN m on a wall line (at the crossing wall nearest the middle, else the middle)
  rooms   : cells between the beam lines, outside cells found by flooding from the border, the rest joined into rectangles ;
            wet rooms (ห้องน้ำ / WC / TOILET / BATH / ซัก) → S1 cast slab, others → PS precast planks
usage: python3 arch.py [OPEN=3.0] [SPAN=5.0]"""
import json, sys, math, re, collections
import pymupdf as fitz
C = json.load(open('pcfg.json')); S = C['S']
OPEN = float(sys.argv[1]) if len(sys.argv) > 1 else 3.0
SPAN = float(sys.argv[2]) if len(sys.argv) > 2 else 5.0
import os
if C.get('dxf'):                       # DWG / DXF: drawing read with cad_import (blocks exploded), architecture plan picked by its title / grid system
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    import cad_import as CI
    D_ = CI.read(CI.to_dxf(C['dxf'], os.getcwd())); plans_ = CI.plans_of(D_)
    spans_ = [b - a for pl in plans_ for ax in "xy" for a, b in zip(*(lambda vs: (vs[:-1], vs[1:]))(sorted(v["v"] for v in pl["grids"].values() if v["axis"] == ax)))]
    k_ = CI._scale(D_["units"], spans_); S = C['S'] = 100.0
    bb_ = None
    for pl in plans_:
        if CI.classify(D_, pl)[0] == "architecture": bb_ = pl["bbox"]; break
    allp = [q for l in D_["L"] for q in (l["a"], l["b"])] + [q for p_ in D_["P"] for q in p_["pts"]]
    if bb_ is None: bb_ = [min(q[0] for q in allp), min(q[1] for q in allp), max(q[0] for q in allp), max(q[1] for q in allp)]
    inb_ = lambda x, y: bb_[0] <= x <= bb_[2] and bb_[1] <= y <= bb_[3]
    T_ = lambda x, y: fitz.Point((x - bb_[0]) * k_ * S, (bb_[3] - y) * k_ * S)
    class _R:                          # minimal stand-in for a PyMuPDF drawing
        def __init__(s_, items, fill=None):
            s_.d = dict(items=items, fill=fill, type='f' if fill else 's', dashes=None)
            xs = [q.x for it in items for q in it[1:]]; ys = [q.y for it in items for q in it[1:]]; s_.d['rect'] = fitz.Rect(min(xs), min(ys), max(xs), max(ys))
    DR = []
    for l in D_["L"]:
        if inb_(*l["a"]) or inb_(*l["b"]): DR.append(_R([('l', T_(*l["a"]), T_(*l["b"]))]).d)
    for p_ in D_["P"]:
        pts = p_["pts"]
        if not any(inb_(*q) for q in pts): continue
        DR.append(_R([('l', T_(*pts[i]), T_(*pts[(i + 1) % len(pts)])) for i in range(len(pts) - 1 + (1 if p_["closed"] else 0))]).d)
        if p_["closed"] and len(pts) in (4, 5): DR.append(_R([('l', T_(*q), T_(*q)) for q in pts[:4]], fill=(0, 0, 0)).d)       # closed small outline: column candidate
    for h in D_["H"]:
        if inb_((h["x0"] + h["x1"]) / 2, (h["y0"] + h["y1"]) / 2): DR.append(_R([('l', T_(h["x0"], h["y1"]), T_(h["x1"], h["y0"]))], fill=(0, 0, 0)).d)
    WORDS_ = [(T_(t["x"], t["y"]).x, T_(t["x"], t["y"]).y, T_(t["x"], t["y"]).x, T_(t["x"], t["y"]).y, t["t"]) for t in D_["T"] if inb_(t["x"], t["y"])]
    page = None
else:
    page = fitz.open(C['pdf'])[0]
    DR = page.get_drawings(); WORDS_ = None
# ---------------------------------------------------------------- columns: dark filled squares / rectangles 14–45 cm
colp = []
for d in DR:
    f = d.get('fill')
    if f is None or sum(f) / 3 > 0.45: continue
    r = d['rect']; w, h = r.width / S, r.height / S
    if 0.14 <= w <= 0.45 and 0.14 <= h <= 0.45 and max(w, h) / min(w, h) <= 2.5:
        cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
        if not any(abs(cx - a) < 0.05 * S and abs(cy - b) < 0.05 * S for a, b, *_ in colp): colp.append((cx, cy, w, h))
# ---------------------------------------------------------------- axis-aligned solid stroke segments (page units)
H, V = [], []
for d in DR:
    if d.get('fill') is not None and d['type'] == 'f': continue
    da = d.get('dashes') or ''
    if da and not re.fullmatch(r"\[\s*\]\s*0?", da.strip()): continue
    for it in d['items']:
        segs = []
        if it[0] == 'l': segs = [(it[1], it[2])]
        elif it[0] in ('re', 'qu'):
            r = it[1] if it[0] == 're' else it[1].rect; segs = [(fitz.Point(r.x0, r.y0), fitz.Point(r.x1, r.y0)), (fitz.Point(r.x1, r.y0), fitz.Point(r.x1, r.y1)), (fitz.Point(r.x1, r.y1), fitz.Point(r.x0, r.y1)), (fitz.Point(r.x0, r.y1), fitz.Point(r.x0, r.y0))]
        for a, b in segs:
            if abs(a.y - b.y) < 0.3 and abs(a.x - b.x) >= 0.25 * S: H.append((a.y, min(a.x, b.x), max(a.x, b.x)))
            elif abs(a.x - b.x) < 0.3 and abs(a.y - b.y) >= 0.25 * S: V.append((a.x, min(a.y, b.y), max(a.y, b.y)))
def walls_of(L):
    """wall strips from parallel segments: (centre, lo, hi, thickness) in page units"""
    L = sorted(set((round(f, 2), round(a, 2), round(b, 2)) for f, a, b in L)); out = []
    for i, (f1, a1, b1) in enumerate(L):
        for j in range(i + 1, len(L)):
            f2, a2, b2 = L[j]; g = f2 - f1
            if g > 0.32 * S: break
            if g < 0.07 * S: continue
            lo, hi = max(a1, a2), min(b1, b2)
            if hi - lo < 0.25 * S: continue
            rep = [k for k in range(len(L)) if k not in (i, j) and min(L[k][2], hi) - max(L[k][1], lo) > 0.5 * (hi - lo)
                   and (abs((L[k][0] - f2) - g) < 0.03 * S or abs((f1 - L[k][0]) - g) < 0.03 * S)]
            if len(rep) >= 1: continue                       # repeated spacing: hatch / deck boards / stair treads
            out.append(((f1 + f2) / 2, lo, hi, g))
    return out
WH, WV = walls_of(H), walls_of(V)
# ---------------------------------------------------------------- page units -> metres ; origin
allx = [c[0] for c in colp] + [a for _, a, _, _ in WH] + [f for f, *_ in WV]
ally = [c[1] for c in colp] + [f for f, *_ in WH] + [a for _, a, _, _ in WV]
X0 = min(c[0] for c in colp) if len(colp) >= 2 else min(allx); Y0 = min(c[1] for c in colp) if len(colp) >= 2 else min(ally)
mx = lambda v: (v - X0) / S; my = lambda v: (v - Y0) / S
cols = [(round(mx(c[0]), 3), round(my(c[1]), 3)) for c in colp]
walls = [dict(o='x', f=my(f), a=mx(a), b=mx(b), t=g / S) for f, a, b, g in WH] + [dict(o='y', f=mx(f), a=my(a), b=my(b), t=g / S) for f, a, b, g in WV]
# ---------------------------------------------------------------- merge walls into beam lines
def merge(ws, gap):
    out = []
    for o in 'xy':
        ws_ = sorted([w for w in ws if w['o'] == o], key=lambda w: w['f']); grp = []
        for w in ws_:
            if grp and abs(grp[-1][-1]['f'] - w['f']) <= 0.06: grp[-1].append(w)
            else: grp.append([w])
        for g in grp:
            f = sum(w['f'] * max(w['b'] - w['a'], 1e-6) for w in g) / sum(max(w['b'] - w['a'], 1e-6) for w in g); t = max(w['t'] for w in g)
            iv = sorted((w['a'], w['b']) for w in g); M = []
            for a, b in iv:
                if M and a <= M[-1][1] + gap: M[-1][1] = max(M[-1][1], b)
                else: M.append([a, b])
            out += [dict(o=o, f=f, a=a, b=b, t=t) for a, b in M]
    return out
W1 = [w for w in merge(walls, 0.05) if w['b'] - w['a'] >= 0.35]     # same wall drawn in pieces
# snap wall centre lines onto column rows (wall flush with a column face: centre within 0.12 m)
for w in W1:
    ref = [c[1] for c in cols] if w['o'] == 'x' else [c[0] for c in cols]
    near = [r for r in ref if abs(r - w['f']) <= 0.12]
    if near: w['f'] = min(near, key=lambda r: abs(r - w['f']))
W2 = merge(W1, OPEN)                                                  # across door / window openings
# the gaps bridged above are doors / windows: 0.5 m ≤ gap ≤ OPEN between pieces of one wall line → openings (door 2.0 m high by default — to be checked)
OPENS = []
for w in W2:
    pcs = sorted((p['a'], p['b']) for p in W1 if p['o'] == w['o'] and abs(p['f'] - w['f']) <= 0.06 and p['a'] >= w['a'] - 1e-6 and p['b'] <= w['b'] + 1e-6)
    for (a1, b1), (a2, b2) in zip(pcs[:-1], pcs[1:]):
        g0, g1 = b1, a2
        if 0.5 <= g1 - g0 <= OPEN + 1e-6:
            OPENS.append(dict(xy=[[round(g0, 3), round(w['f'], 3)], [round(g1, 3), round(w['f'], 3)]] if w['o'] == 'x' else [[round(w['f'], 3), round(g0, 3)], [round(w['f'], 3), round(g1, 3)]],
                              kind='door', h=2.0, sill=0.0, src='arch'))
# column to column along a wall line: a line that has wall pieces is carried on between the adjacent columns on it (wide glass doors / openings)
for w in list(W2):
    on = sorted((c[0] if w['o'] == 'x' else c[1]) for c in cols if abs((c[1] if w['o'] == 'x' else c[0]) - w['f']) <= 0.06)
    for s0, s1 in zip(on[:-1], on[1:]):
        if s1 - s0 > 8.0: continue
        if any(m['o'] == w['o'] and abs(m['f'] - w['f']) <= 0.06 and min(m['b'], s1 + 0.3) - max(m['a'], s0 - 0.3) > 0.2 for m in W2):
            W2.append(dict(o=w['o'], f=w['f'], a=s0, b=s1, t=w['t']))
W2 = [w for w in merge(W2, 0.05) if w['b'] - w['a'] >= 0.6]
# extend ends to a perpendicular wall line / column within 0.6 m (walls stop at column faces and wall faces)
def hits(w):
    h = [m['f'] for m in W2 if m['o'] != w['o'] and m['a'] - 0.35 <= w['f'] <= m['b'] + 0.35]
    h += [(c[0] if w['o'] == 'x' else c[1]) for c in cols if abs((c[1] if w['o'] == 'x' else c[0]) - w['f']) <= 0.15]
    return h
for _ in range(2):
    for w in W2:
        h = hits(w)
        for e, sg in (('a', -1), ('b', 1)):
            near = [v for v in h if abs(v - w[e]) <= 0.6]
            if near: w[e] = min(near, key=lambda v: abs(v - w[e]))
W2 = merge(W2, 0.05)
for w in W2:
    for k in ('f', 'a', 'b'): w[k] = round(w[k], 3)
# keep the building: the connected group of wall lines (touching / crossing within 0.15 m, or sharing a column) with the largest total length ;
# stray strips (furniture, title block, north arrow) and columns away from it are dropped
def touch(u, v):
    if u['o'] == v['o']: return abs(u['f'] - v['f']) <= 0.06 and min(u['b'], v['b']) - max(u['a'], v['a']) > -0.15
    return u['a'] - 0.15 <= v['f'] <= u['b'] + 0.15 and v['a'] - 0.15 <= u['f'] <= v['b'] + 0.15
comp = list(range(len(W2)))
def root(i):
    while comp[i] != i: comp[i] = comp[comp[i]]; i = comp[i]
    return i
for i in range(len(W2)):
    for j in range(i + 1, len(W2)):
        if touch(W2[i], W2[j]): comp[root(i)] = root(j)
tot = collections.Counter()
for i, w in enumerate(W2): tot[root(i)] += w['b'] - w['a']
main = tot.most_common(1)[0][0] if tot else None
W2 = [w for i, w in enumerate(W2) if root(i) == main]
def on_wall(x, y, tol=0.35): return any((abs(w['f'] - y) <= tol and w['a'] - tol <= x <= w['b'] + tol) if w['o'] == 'x' else (abs(w['f'] - x) <= tol and w['a'] - tol <= y <= w['b'] + tol) for w in W2)
cols = [c for c in cols if on_wall(*c)]
# short stubs (< 1.5 m) touching the rest at one end only and carrying nothing: furniture / built-in edges -> dropped
def ends_free(w):
    n = 0
    for e in (w['a'], w['b']):
        P_ = (e, w['f']) if w['o'] == 'x' else (w['f'], e)
        if not any(m is not w and m['o'] != w['o'] and m['a'] - 0.15 <= w['f'] <= m['b'] + 0.15 and abs(m['f'] - e) <= 0.15 for m in W2) and not any(math.hypot(c[0] - P_[0], c[1] - P_[1]) <= 0.3 for c in cols): n += 1
    return n
W2 = [w for w in W2 if not (w['b'] - w['a'] < 1.5 and ends_free(w) >= 1)]
# ---------------------------------------------------------------- generated columns
GEN = []
def has_col(x, y, tol=0.35): return any(math.hypot(c[0] - x, c[1] - y) <= tol for c in cols + GEN)
def pt(w, s): return (s, w['f']) if w['o'] == 'x' else (w['f'], s)
def crosses(w):          # positions along w where another wall line meets / crosses it
    out = []
    for m in W2:
        if m['o'] == w['o']: continue
        if m['a'] - 0.06 <= w['f'] <= m['b'] + 0.06 and w['a'] - 0.06 <= m['f'] <= w['b'] + 0.06: out.append(m['f'])
    return sorted(out)
bx0 = min(min(w['a'] for w in W2 if w['o'] == 'x'), min(w['f'] for w in W2 if w['o'] == 'y')); bx1 = max(max(w['b'] for w in W2 if w['o'] == 'x'), max(w['f'] for w in W2 if w['o'] == 'y'))
by0 = min(min(w['a'] for w in W2 if w['o'] == 'y'), min(w['f'] for w in W2 if w['o'] == 'x')); by1 = max(max(w['b'] for w in W2 if w['o'] == 'y'), max(w['f'] for w in W2 if w['o'] == 'x'))
def outer(w):            # wall on the building outline: nothing beyond it on one side (sampled at 3 points)
    for s in (w['a'] + 0.25 * (w['b'] - w['a']), (w['a'] + w['b']) / 2, w['a'] + 0.75 * (w['b'] - w['a'])):
        beyond_lo = [m for m in W2 if m['o'] == w['o'] and m['f'] < w['f'] - 0.3 and m['a'] - 0.05 <= s <= m['b'] + 0.05]
        beyond_hi = [m for m in W2 if m['o'] == w['o'] and m['f'] > w['f'] + 0.3 and m['a'] - 0.05 <= s <= m['b'] + 0.05]
        if not beyond_lo or not beyond_hi: return True
    return False
few = len(cols) < 4
for w in W2:
    X = crosses(w)
    for e in (w['a'], w['b']):                       # free end (no crossing wall, no column): a column
        if not any(abs(e - x) < 0.1 for x in X) and not has_col(*pt(w, e)) and w['b'] - w['a'] >= 1.0: GEN.append(pt(w, e))
    if few and outer(w):                             # no columns drawn: corners and T-junctions of the outside walls
        for x in X + [w['a'], w['b']]:
            if not has_col(*pt(w, x)): GEN.append(pt(w, x))
GEN = [(round(x, 3), round(y, 3)) for x, y in GEN]
# long spans along a wall line between supports (columns / crossing walls carried by columns): a column at the crossing nearest the middle, else the middle
for _ in range(3):
    added = False
    for w in W2:
        sup = sorted(set([s for s in [(c[0] if w['o'] == 'x' else c[1]) for c in cols + GEN if abs((c[1] if w['o'] == 'x' else c[0]) - w['f']) <= 0.15] if w['a'] - 0.1 <= s <= w['b'] + 0.1]))
        if len(sup) < 2: continue
        X = crosses(w)
        for s0, s1 in zip(sup[:-1], sup[1:]):
            if s1 - s0 <= SPAN: continue
            mid = (s0 + s1) / 2; cand = [x for x in X if s0 + 1.2 < x < s1 - 1.2]
            s = min(cand, key=lambda x: abs(x - mid)) if cand else round(mid, 2)
            if not has_col(*pt(w, s), tol=0.5): GEN.append(tuple(round(v, 3) for v in pt(w, s))); added = True
    if not added: break
cols_all = cols + GEN
# ---------------------------------------------------------------- rooms -> slab panels (+ beams column to column across rooms whose short span > SLABMAX)
SLABMAX = float(sys.argv[3]) if len(sys.argv) > 3 else 4.0
LINKS = []
def build_rooms():
  global XS, YS, nx, ny, ext, rooms, wet_pts
  XS = sorted(set(round(w['f'], 3) for w in W2 if w['o'] == 'y')); YS = sorted(set(round(w['f'], 3) for w in W2 if w['o'] == 'x'))
  def cov(o, f, lo, hi): return any(w['o'] == o and abs(w['f'] - f) < 1e-3 and w['a'] - 0.05 <= lo and hi <= w['b'] + 0.05 for w in W2)
  nx, ny = len(XS) - 1, len(YS) - 1
  ext = [[False] * ny for _ in range(nx)]
  st = [(i, j) for i in range(nx) for j in range(ny) if i in (0, nx - 1) or j in (0, ny - 1)]
  seen = set()
  def open_to_out(i, j):   # border cell side not closed by a wall
      return (i == 0 and not cov('y', XS[0], YS[j], YS[j + 1])) or (i == nx - 1 and not cov('y', XS[-1], YS[j], YS[j + 1])) or \
             (j == 0 and not cov('x', YS[0], XS[i], XS[i + 1])) or (j == ny - 1 and not cov('x', YS[-1], XS[i], XS[i + 1]))
  st = [c for c in st if open_to_out(*c)]
  while st:
      i, j = st.pop()
      if (i, j) in seen: continue
      seen.add((i, j)); ext[i][j] = True
      for di, dj, o, f, lo, hi in ((1, 0, 'y', XS[i + 1] if i + 1 <= nx else None, YS[j], YS[j + 1]), (-1, 0, 'y', XS[i], YS[j], YS[j + 1]), (0, 1, 'x', YS[j + 1] if j + 1 <= ny else None, XS[i], XS[i + 1]), (0, -1, 'x', YS[j], XS[i], XS[i + 1])):
          a, b = i + di, j + dj
          if 0 <= a < nx and 0 <= b < ny and (a, b) not in seen and not cov(o, f, lo, hi): st.append((a, b))
  words = WORDS_ if WORDS_ is not None else page.get_text('words')
  WET = re.compile(r"(ห้องน้ำ|น้ำ|WC|W\.C|TOILET|BATH|ซัก|LAUNDRY)", re.I)
  wet_pts = [(mx((w_[0] + w_[2]) / 2), my((w_[1] + w_[3]) / 2)) for w_ in words if WET.search(w_[4])]
  used = [[False] * ny for _ in range(nx)]; rooms = []
  def sep(i, j, di, dj):   # wall between cell (i,j) and its neighbour
      if di: return cov('y', XS[i + 1], YS[j], YS[j + 1])
      return cov('x', YS[j + 1], XS[i], XS[i + 1])
  for j in range(ny):
      for i in range(nx):
          if used[i][j] or ext[i][j]: continue
          i1 = i
          while i1 + 1 < nx and not used[i1 + 1][j] and not ext[i1 + 1][j] and not sep(i1, j, 1, 0): i1 += 1
          j1 = j
          while j1 + 1 < ny and all(not used[k][j1 + 1] and not ext[k][j1 + 1] and not sep(k, j1, 0, 1) for k in range(i, i1 + 1)) and \
                all(not sep(k, j1 + 1, 1, 0) for k in range(i, i1)): j1 += 1
          for a in range(i, i1 + 1):
              for b in range(j, j1 + 1): used[a][b] = True
          x0, x1, y0, y1 = XS[i], XS[i1 + 1], YS[j], YS[j1 + 1]
          if (x1 - x0) < 0.5 or (y1 - y0) < 0.5: continue
          wet = any(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 for p in wet_pts)
          rooms.append(dict(x=[x0, x1], y=[y0, y1], k='S1' if wet else 'PS'))
  return rooms
for _it in range(6):
    rooms = build_rooms(); added = False
    allc = cols + GEN
    for r in rooms:
        (x0, x1), (y0, y1) = r['x'], r['y']; sx_, sy_ = x1 - x0, y1 - y0
        if min(sx_, sy_) <= SLABMAX: continue
        # link an aligned column pair on opposite edges (either direction) giving the smallest resulting short span ; else a secondary beam parallel to the long side
        best = None
        def sub_span(o, f):
            if o == 'x': return max(min(sx_, f - y0), min(sx_, y1 - f))
            return max(min(sy_, f - x0), min(sy_, x1 - f))
        for c in allc:
            for d_ in allc:
                if abs(c[1] - d_[1]) <= 0.06 and abs(c[0] - x0) <= 0.3 and abs(d_[0] - x1) <= 0.3 and y0 + 1.0 < c[1] < y1 - 1.0:
                    sc = (sub_span('x', c[1]), abs(c[1] - (y0 + y1) / 2))
                    if best is None or sc < best[0]: best = (sc, dict(o='x', f=c[1], a=x0, b=x1, t=0.0))
                if abs(c[0] - d_[0]) <= 0.06 and abs(c[1] - y0) <= 0.3 and abs(d_[1] - y1) <= 0.3 and x0 + 1.0 < c[0] < x1 - 1.0:
                    sc = (sub_span('y', c[0]), abs(c[0] - (x0 + x1) / 2))
                    if best is None or sc < best[0]: best = (sc, dict(o='y', f=c[0], a=y0, b=y1, t=0.0))
        if best is None:
            best = (0, dict(o='y', f=round((x0 + x1) / 2, 2), a=y0, b=y1, t=0.0) if sx_ <= sy_ else dict(o='x', f=round((y0 + y1) / 2, 2), a=x0, b=x1, t=0.0))
        W2.append(best[1]); LINKS.append(best[1]); added = True
    if not added: break
panels = [dict(k=r['k'], x=round((r['x'][0] + r['x'][1]) / 2, 3), y=round((r['y'][0] + r['y'][1]) / 2, 3), span=None) for r in rooms]
# ---------------------------------------------------------------- outputs
C.update(X0=X0, Y0=Y0, arch=True); json.dump(C, open('pcfg.json', 'w'))
json.dump(sorted(cols_all, key=lambda p: (p[1], p[0])), open('cols.json', 'w'))
json.dump([dict(o=w['o'], f=w['f'], a=w['a'], b=w['b'], w=round(w['t'], 3)) for w in W2], open('lines.json', 'w'))
json.dump(panels, open('panels_raw.json', 'w')); json.dump([], open('marks.json', 'w'))
json.dump(dict(walls=[dict(o=w['o'], f=round(w['f'], 3), a=round(w['a'], 3), b=round(w['b'], 3), t=round(w['t'], 3)) for w in walls], drawn_cols=cols, gen_cols=GEN,
               rooms=rooms, wet=wet_pts, links=LINKS, open=OPEN, span=SPAN, slabmax=SLABMAX, openings=OPENS), open('arch.json', 'w'), ensure_ascii=False)
# underlay for the 2D plan review on the model page: the drawing around the building, 50 px per metre, grey
PPM = 50.0
ux0 = min([w['a'] if w['o'] == 'x' else w['f'] for w in W2] + [c[0] for c in cols_all]) - 1.5; ux1 = max([w['b'] if w['o'] == 'x' else w['f'] for w in W2] + [c[0] for c in cols_all]) + 1.5
uy0 = min([w['f'] if w['o'] == 'x' else w['a'] for w in W2] + [c[1] for c in cols_all]) - 1.5; uy1 = max([w['f'] if w['o'] == 'x' else w['b'] for w in W2] + [c[1] for c in cols_all]) + 1.5
from PIL import Image, ImageDraw
if page is not None:
    pm = page.get_pixmap(clip=fitz.Rect(X0 + ux0 * S, Y0 + uy0 * S, X0 + ux1 * S, Y0 + uy1 * S), matrix=fitz.Matrix(PPM / S, PPM / S), colorspace=fitz.csGRAY); pm.save('underlay.png')
    Image.open('underlay.png').save('pg-1.png') if not os.path.exists('pg-1.png') else None
else:
    im_ = Image.new('L', (int((ux1 - ux0) * PPM) + 1, int((uy1 - uy0) * PPM) + 1), 255); dr_ = ImageDraw.Draw(im_)
    for d in DR:
        for it in d['items']:
            a_, b_ = it[1], it[2]; dr_.line([((a_.x - X0) / S * PPM - ux0 * PPM, (a_.y - Y0) / S * PPM - uy0 * PPM), ((b_.x - X0) / S * PPM - ux0 * PPM, (b_.y - Y0) / S * PPM - uy0 * PPM)], fill=90)
    im_.save('underlay.png')
    kk_ = 110 / 72; W_, H_ = max(d['rect'].x1 for d in DR), max(d['rect'].y1 for d in DR); im2 = Image.new('RGB', (int(W_ * kk_) + 40, int(H_ * kk_) + 40), 'white'); d2 = ImageDraw.Draw(im2)
    for d in DR:
        for it in d['items']: d2.line([(it[1].x * kk_, it[1].y * kk_), (it[2].x * kk_, it[2].y * kk_)], fill=(90, 90, 90))
    im2.save('pg-1.png'); json.dump([dict(page=1, kind='arch', name='แปลนสถาปัตย์', code='', title='', used=True, guess=False, also=[])], open('sheets.json', 'w'), ensure_ascii=False)
json.dump(dict(x0=round(ux0, 3), y0=round(uy0, 3), ppm=PPM), open('underlay.json', 'w'))
print("walls %d strips -> %d beam lines ; columns drawn %d + generated %d ; rooms %d (S1 %d)" % (len(walls), len(W2), len(cols), len(GEN), len(rooms), sum(r['k'] == 'S1' for r in rooms)))
