import json as _jj; _CFG = _jj.load(open('pcfg.json'))
import json, math, collections
L0 = json.load(open('lines.json')); C0 = json.load(open('cols.json')); P0 = json.load(open('panels_raw.json')); MK = json.load(open('marks.json'))
DX, DY = 0.0, 0.0                         # origin already at the right-most / top-most column (pcfg.json)
# extra edge lines the extractor missed (single-drawn outer edges)
L0 += [dict(o=e['orient'], f=e['fixed'], a=e['a'], b=e['b'], w=0.2) for e in (json.load(open('extra_lines.json')) if __import__('os').path.exists('extra_lines.json') else [])]   # outer edges drawn as single lines: add by hand after viewing overlay.png
vals = []
def coord(v): return round(v, 2)
cols = [(coord(x + DX), coord(y + DY)) for x, y in C0]
lines = [dict(o=l['o'], f=coord(l['f'] + (DY if l['o'] == 'x' else DX)), a=coord(l['a'] + (DX if l['o'] == 'x' else DY)), b=coord(l['b'] + (DX if l['o'] == 'x' else DY))) for l in L0]
panels = [dict(p, x=coord(p['x'] + DX), y=coord(p['y'] + DY)) for p in P0]
marks = [dict(m, x=coord(m['x'] + DX), y=coord(m['y'] + DY)) for m in MK]
# cluster all coordinates (x values and y values separately) within 0.04 m
def cluster(vs):
    vs = sorted(set(vs)); groups = []
    for v in vs:
        if groups and v - groups[-1][-1] <= 0.04: groups[-1].append(v)
        else: groups.append([v])
    m = {}
    for g in groups:
        c = round(sum(g) / len(g), 2)
        for v in g: m[v] = c
    return m
xs = [c[0] for c in cols] + [l['f'] for l in lines if l['o'] == 'y'] + [v for l in lines if l['o'] == 'x' for v in (l['a'], l['b'])]
ys = [c[1] for c in cols] + [l['f'] for l in lines if l['o'] == 'x'] + [v for l in lines if l['o'] == 'y' for v in (l['a'], l['b'])]
# snap a line onto a column row/column within 0.20 m when the column sits inside the line's range
for l in lines:
    best = None
    for c in cols:
        f, sv = (c[1], c[0]) if l['o'] == 'x' else (c[0], c[1])
        if abs(f - l['f']) <= 0.10 and l['a'] - 0.3 <= sv <= l['b'] + 0.3 and (best is None or abs(f - l['f']) < abs(best - l['f'])): best = f
    if best is not None: l['f'] = best
xs = [c[0] for c in cols] + [l['f'] for l in lines if l['o'] == 'y'] + [v for l in lines if l['o'] == 'x' for v in (l['a'], l['b'])]
ys = [c[1] for c in cols] + [l['f'] for l in lines if l['o'] == 'x'] + [v for l in lines if l['o'] == 'y' for v in (l['a'], l['b'])]
MX, MY = cluster(xs), cluster(ys)
cols = [(MX[x], MY[y]) for x, y in cols]
# duplicate column symbols (two hits ≤ 0.35 m apart — e.g. a rectangular column read as two squares, or the same column on an overlay):
#   one column, the one more beam lines run through / end at
def _nl(c): return sum(1 for l in lines if (abs((MY if l['o'] == 'x' else MX)[l['f']] - (c[1] if l['o'] == 'x' else c[0])) <= 0.12 and
                                            (MX if l['o'] == 'x' else MY)[l['a']] - 0.15 <= (c[0] if l['o'] == 'x' else c[1]) <= (MX if l['o'] == 'x' else MY)[l['b']] + 0.15))
_keep = []
for c in sorted(set(cols), key=lambda c: -_nl(c)):
    if any(abs(c[0] - k[0]) <= 0.35 and abs(c[1] - k[1]) <= 0.35 for k in _keep): print("duplicate column dropped:", c, "(kept the nearby one on more beam lines)"); continue
    _keep.append(c)
cols = [c for c in cols if c in _keep]
for l in lines:
    if l['o'] == 'x': l['f'] = MY[l['f']]; l['a'] = MX[l['a']]; l['b'] = MX[l['b']]
    else: l['f'] = MX[l['f']]; l['a'] = MY[l['a']]; l['b'] = MY[l['b']]
# merge collinear overlapping after clustering
lines.sort(key=lambda l: (l['o'], l['f'], l['a'])); M = []
for l in lines:
    if M and M[-1]['o'] == l['o'] and M[-1]['f'] == l['f'] and l['a'] <= M[-1]['b'] + 0.40: M[-1]['b'] = max(M[-1]['b'], l['b'])
    else: M.append(dict(l))
lines = M
# extend free ends outward to the nearest column / perpendicular line within 0.70 m
def hits(l):
    H = [m['f'] for m in lines if m['o'] != l['o'] and m['a'] - 0.06 <= l['f'] <= m['b'] + 0.06]
    H += [(c[0] if l['o'] == 'x' else c[1]) for c in cols if abs((c[1] if l['o'] == 'x' else c[0]) - l['f']) <= 0.12]
    return H
for _ in range(3):
    for l in lines:
        H = hits(l)
        if not any(abs(h - l['a']) < 0.06 for h in H):
            c = [h for h in H if l['a'] - 0.70 <= h < l['a']]
            if c: l['a'] = max(c)
        if not any(abs(h - l['b']) < 0.06 for h in H):
            c = [h for h in H if l['b'] < h <= l['b'] + 0.70]
            if c: l['b'] = min(c)
# column names: C1.. sorted by y then x
cols = sorted(set(cols), key=lambda c: (c[1], c[0]))
CN = {c: "C%d" % (i + 1) for i, c in enumerate(cols)}
for i, l in enumerate(lines): l['id'] = "F-%s%d" % ('X' if l['o'] == 'x' else 'Y', i + 1)
def at(l, s): return (s, l['f']) if l['o'] == 'x' else (l['f'], s)
def onl(l, p, tol=0.12):
    f, s = (p[1], p[0]) if l['o'] == 'x' else (p[0], p[1])
    return abs(f - l['f']) <= tol and l['a'] - 0.06 <= s <= l['b'] + 0.06, s
for l in lines:
    l['cols'] = []
    for c in cols:
        ok, s = onl(l, c)
        if ok: l['cols'].append((CN[c], s))
    l['len'] = l['b'] - l['a']
rank = {l['id']: (2 if len(l['cols']) >= 2 else (1 if l['cols'] else 0), l['len'], l['id']) for l in lines}
LID = {l['id']: l for l in lines}
for l in lines:
    sups = [(n, s) for n, s in l['cols']]
    for m in lines:
        if m['o'] == l['o']: continue
        if not (m['a'] - 0.06 <= l['f'] <= m['b'] + 0.06 and l['a'] - 0.06 <= m['f'] <= l['b'] + 0.06): continue
        s = m['f']
        if any(abs(s - t) < 0.15 for _, t in sups): continue        # a column already there
        l_end = min(abs(s - l['a']), abs(s - l['b'])) < 0.06
        m_end = min(abs(l['f'] - m['a']), abs(l['f'] - m['b'])) < 0.06
        rests = (l_end and not m_end) or (l_end == m_end and rank[l['id']] < rank[m['id']])
        if rests: sups.append((m['id'], s))
    l['sups'] = sorted(sups, key=lambda t: t[1])
def rests_on(i): return [s for s, _ in LID[i]['sups'] if s in LID]
def reach(a, b):          # does a (transitively) rest on b?
    st, seen_ = [a], set()
    while st:
        x = st.pop()
        if x == b: return True
        if x in seen_: continue
        seen_.add(x); st += rests_on(x)
    return False
for _ in range(4):
    for l in lines:
        if len(l['sups']) >= 2: continue
        for m in lines:
            if m['o'] == l['o'] or not (m['a'] - 0.06 <= l['f'] <= m['b'] + 0.06 and l['a'] - 0.06 <= m['f'] <= l['b'] + 0.06): continue
            if any(abs(m['f'] - t) < 0.15 for _, t in l['sups']): continue
            if any(s == l['id'] for s, _ in m['sups']):          # m rests on l here: flip if m keeps >= 2 supports
                if len(m['sups']) <= 2: continue
                m['sups'] = [t for t in m['sups'] if t[0] != l['id']]
            if reach(m['id'], l['id']): continue
            l['sups'] = sorted(l['sups'] + [(m['id'], m['f'])], key=lambda t: t[1])
            if len(l['sups']) >= 2: break
DROPPED_ALL = []
for _it in range(6):
    # fallback: a line still on < 2 supports gets its free end(s) onto the nearest column (<= 0.8 m) or a perpendicular line extended to reach it
    def endpt(l, s): return (s, l['f']) if l['o'] == 'x' else (l['f'], s)
    for l in lines:
        if len(l['sups']) >= 2: continue
        for end in (l['a'], l['b']):
            if any(abs(t - end) < 0.15 for _, t in l['sups']): continue
            p = endpt(l, end)
            cc = [(math.dist(p, c), c) for c in cols if math.dist(p, c) <= 0.8]
            if cc:
                c = min(cc)[1]; sv = c[0] if l['o'] == 'x' else c[1]
                if l['o'] == 'x': l['f'] = l['f']
                l['sups'] = sorted(l['sups'] + [(CN[c], sv)], key=lambda t: t[1])
                if sv < l['a']: l['a'] = sv
                if sv > l['b']: l['b'] = sv
                continue
            best = None
            for m in lines:
                if m['o'] == l['o'] or abs(m['f'] - end) > 0.8: continue
                gap = 0 if m['a'] <= l['f'] <= m['b'] else min(abs(l['f'] - m['a']), abs(l['f'] - m['b']))
                if gap <= 0.8 and len(m['sups']) >= 2 and not reach(m['id'], l['id']):
                    d_ = abs(m['f'] - end) + gap
                    if best is None or d_ < best[0]: best = (d_, m)
            if best:
                m = best[1]; m['a'] = min(m['a'], l['f']); m['b'] = max(m['b'], l['f'])
                l['sups'] = sorted(l['sups'] + [(m['id'], m['f'])], key=lambda t: t[1])
                if m['f'] < l['a']: l['a'] = m['f']
                if m['f'] > l['b']: l['b'] = m['f']
    DROPPED = [l for l in lines if len(l['sups']) < 1]; DROPPED_ALL += DROPPED      # one support is enough: it becomes a cantilever below
    lines = [l for l in lines if len(l['sups']) >= 1]; LID = {l['id']: l for l in lines}
    for l in lines: l['sups'] = [t for t in l['sups'] if t[0] in LID or t[0] in CN.values()]
    if not DROPPED and not [l for l in lines if len(l['sups']) < 2 and _it == 0]: break
DROPPED = DROPPED_ALL
bad = [l['id'] for l in lines if len(l['sups']) < 2]
print("dropped", [(l['id'], l['o'], l['f'], l['a'], l['b']) for l in DROPPED])
print("lines", len(lines), "cols", len(cols), "lines with <2 sups:", [(i, LID[i]['o'], LID[i]['f'], LID[i]['a'], LID[i]['b'], LID[i]['sups']) for i in bad])
# order: a line is solved before the lines it rests on
def fix_overhangs():
    # long overhangs: extend to a column on the axis within 0.8 m past the end
    for l in lines:
        ps_ = [t for _, t in l['sups']]
        if not ps_: continue
        for end, side in ((l['a'], -1), (l['b'], 1)):
            if abs(end - (min(ps_) if side < 0 else max(ps_))) <= 0.6: continue
            cc = [c for c in cols if abs((c[1] if l['o'] == 'x' else c[0]) - l['f']) <= 0.12 and 0 < ((c[0] if l['o'] == 'x' else c[1]) - end) * side <= 0.8]
            if cc:
                c = min(cc, key=lambda c: abs((c[0] if l['o'] == 'x' else c[1]) - end)); sv = c[0] if l['o'] == 'x' else c[1]
                l['sups'] = sorted(l['sups'] + [(CN[c], sv)], key=lambda u: u[1])
                if side < 0: l['a'] = sv
                else: l['b'] = sv
    # long overhangs: a line running > 0.6 m past its last support rests on the perpendicular lines it crosses there
    for _ in range(2):
        for l in lines:
            ps_ = [t for _, t in l['sups']]
            if not ps_: continue
            for m in lines:
                if m['o'] == l['o'] or not (m['a'] - 0.06 <= l['f'] <= m['b'] + 0.06): continue
                t = m['f']
                if not (l['a'] - 0.06 <= t <= l['b'] + 0.06) or any(abs(t - u) < 0.15 for u in ps_): continue
                if not (t < min(ps_) - 0.6 or t > max(ps_) + 0.6): continue
                if any(u[0] == l['id'] for u in m['sups']):
                    if len(m['sups']) <= 2: continue
                    m['sups'] = [u for u in m['sups'] if u[0] != l['id']]
                if len(m['sups']) < 2 or reach(m['id'], l['id']): continue
                l['sups'] = sorted(l['sups'] + [(m['id'], t)], key=lambda u: u[1]); ps_.append(t)
fix_overhangs()
# break support cycles (pinwheel framing): the strongest line in the cycle stops resting on the next one
def find_cycle():
    col = {}
    def dfs(i, path):
        col[i] = 1
        for j in rests_on(i):
            if col.get(j) == 1: return path[path.index(j):] + [j] if j in path else [i, j]
            if not col.get(j):
                r = dfs(j, path + [j])
                if r: return r
        col[i] = 2; return None
    for l in lines:
        if not col.get(l['id']):
            r = dfs(l['id'], [l['id']])
            if r: return r
    return None
while True:
    cyc = find_cycle()
    if not cyc: break
    edges = list(zip(cyc[:-1], cyc[1:]))
    edges = [e for e in edges if len(LID[e[0]]['sups']) > 1] or edges
    a, b = max(edges, key=lambda e: (len(LID[e[0]]['sups']) > 2, rank[e[0]]))
    LID[a]['sups'] = [t for t in LID[a]['sups'] if t[0] != b]
    print("cycle broken:", a, "no longer rests on", b)
fix_overhangs()
while True:
    cyc = find_cycle()
    if not cyc: break
    edges = list(zip(cyc[:-1], cyc[1:]))
    edges = [e for e in edges if len(LID[e[0]]['sups']) > 1] or edges
    a, b = max(edges, key=lambda e: (len(LID[e[0]]['sups']) > 2, rank[e[0]]))
    LID[a]['sups'] = [t for t in LID[a]['sups'] if t[0] != b]
    print("cycle broken (2):", a, "no longer rests on", b)
ASSUMED = []          # no assumed columns: free ends become cantilevers (see CANT below)
# a girder with a long span (> 5.5 m) carrying a crossing line: swap so the long one rests on the crossing line when that gives shorter spans
for l in lines:
    for _ in range(3):
        ps_ = [t for _, t in l['sups']]; done = False
        for k in range(len(ps_) - 1):
            Lk = ps_[k + 1] - ps_[k]
            if Lk <= 5.5: continue
            for m in lines:
                if m['o'] == l['o'] or not (ps_[k] + 0.5 < m['f'] < ps_[k + 1] - 0.5): continue
                own = [u for u in m['sups'] if u[0] == l['id']]
                if not own or len(m['sups']) <= 2: continue
                mp = [t for n, t in m['sups'] if n != l['id']]
                lo = max([t for t in mp if t < l['f']], default=None); hi = min([t for t in mp if t > l['f']], default=None)
                if lo is None or hi is None or hi - lo >= Lk: continue
                m['sups'] = [u for u in m['sups'] if u[0] != l['id']]
                if reach(m['id'], l['id']): m['sups'] = sorted(m['sups'] + own, key=lambda u: u[1]); continue
                l['sups'] = sorted(l['sups'] + [(m['id'], m['f'])], key=lambda u: u[1]); done = True; print("swap:", l['id'], "now rests on", m['id']); break
            if done: break
        if not done: break
# spans > 6 m with a column standing <= 0.8 m off the line (bay-window edges): take the column as a support (eccentric, flagged)
ECC = []
for l in lines:
    while True:
        ps_ = [t for _, t in l['sups']]; added = False
        for k in range(len(ps_) - 1):
            if ps_[k + 1] - ps_[k] <= 6.0: continue
            cc = [c for c in cols if 0.12 < abs((c[1] if l['o'] == 'x' else c[0]) - l['f']) <= 0.8 and ps_[k] + 1.0 < (c[0] if l['o'] == 'x' else c[1]) < ps_[k + 1] - 1.0]
            if cc:
                mid = (ps_[k] + ps_[k + 1]) / 2
                c = min(cc, key=lambda c: abs((c[0] if l['o'] == 'x' else c[1]) - mid)); sv = c[0] if l['o'] == 'x' else c[1]
                l['sups'] = sorted(l['sups'] + [(CN[c], sv)], key=lambda u: u[1]); ECC.append((l['id'], CN[c])); added = True; break
        if not added: break
print("eccentric column supports:", ECC)
# cantilevers: every end running > 0.30 m past its last real support gets a free tip ("FREE", end) released in rel.free ;
# a line on one support only is a cantilever (both ends free if the support is inside) — root fixed at a column, or torsion into the carrying beam
CANT = []
for l in lines:
    ps_ = [t for _, t in l['sups']]; l['free'] = []
    if l['a'] < min(ps_) - 0.30: l['sups'] = [("FREE", l['a'])] + l['sups']
    if l['b'] > max(ps_) + 0.30: l['sups'] = l['sups'] + [("FREE", l['b'])]
    n = len(l['sups'])
    l['free'] = [i for i in (0, n - 1) if l['sups'][i][0] == "FREE"]
    if l['free']: CANT.append((l['id'], round(max((min(ps_) - l['a']) if 0 in l['free'] else 0, (l['b'] - max(ps_)) if (n - 1) in l['free'] else 0), 2), l['sups'][1][0] if 0 in l['free'] else l['sups'][-2][0]))
for l in [l for l in lines if len(l['sups']) - len(l['free']) < 1 or len(l['sups']) < 2]: DROPPED.append(l)
lines = [l for l in lines if len(l['sups']) >= 2 and len(l['sups']) - len(l['free']) >= 1]; LID = {l['id']: l for l in lines}
print("cantilevers (line, length, root):", CANT)
bad = [l['id'] for l in lines if len(l['sups']) - len(l['free']) < 1]
print("after cycles, <2 sups:", bad)
order = []; seen = set()
def visit(i, stack=()):
    if i in seen: return
    if i in stack: raise SystemExit("cycle %s" % (stack + (i,),))
    for j in [l['id'] for l in lines if any(s == i for s, _ in l['sups'])]: visit(j, stack + (i,))
    seen.add(i); order.append(i)
for l in lines: visit(l['id'])
# post-order already lists every line before the lines it rests on (secondary first, then the girders carrying it) — do not reverse
for l in lines:                      # same support twice (column found by two rules) -> keep one
    _u = []
    for t in l['sups']:
        if not any(t[0] == u[0] and abs(t[1] - u[1]) < 0.05 for u in _u): _u.append(t)
    l['sups'] = _u; l['free'] = [i for i in (0, len(_u) - 1) if _u[i][0] == 'FREE']
# marks per span: nearest OCR label within 0.5 m of the span (perp <= 0.45 m)
for l in lines:
    pos = [s for _, s in l['sups']]; mk = []
    for k in range(len(pos) - 1):
        s0, s1 = pos[k], pos[k + 1]; best = None
        for m in marks:
            f, s = (m['y'], m['x']) if l['o'] == 'x' else (m['x'], m['y'])
            if abs(f - l['f']) <= 0.45 and s0 - 0.1 <= s <= s1 + 0.1:
                d = abs(f - l['f']) + abs(s - (s0 + s1) / 2) * 0.1
                if not best or d < best[0]: best = (d, m['t'])
        mk.append(best[1] if best else None)
    known = [m for m in mk if m]; dflt = collections.Counter(known).most_common(1)[0][0] if known else ("B5" if len(l['cols']) >= 2 else "B2")
    l['marks'] = [m or dflt for m in mk]; l['labelled'] = bool(known)
print(collections.Counter(m for l in lines for m in l['marks']))
# slab panels: bounded by nearest beams around the label point
def bound(p):
    x, y = p['x'], p['y']
    L = [l['f'] for l in lines if l['o'] == 'y' and l['f'] < x and l['a'] - 0.05 <= y <= l['b'] + 0.05]
    R = [l['f'] for l in lines if l['o'] == 'y' and l['f'] > x and l['a'] - 0.05 <= y <= l['b'] + 0.05]
    T = [l['f'] for l in lines if l['o'] == 'x' and l['f'] < y and l['a'] - 0.05 <= x <= l['b'] + 0.05]
    B = [l['f'] for l in lines if l['o'] == 'x' and l['f'] > y and l['a'] - 0.05 <= x <= l['b'] + 0.05]
    if not (L and R and T and B): return None
    return (max(L), min(R)), (max(T), min(B))
# slab top levels from the "(TOF+x.xx)" notes on the sheet: most common = PS, lowest = S1 (wet rooms)
import re, subprocess
_tv = list(_CFG.get("tof") or []) if not _CFG.get("pdf") else [float(v) for v in re.findall(r"TOF\s*\+\s*([0-9.]+)", __import__("ptools").text(_CFG["pdf"]))]
TOF_PS = collections.Counter(_tv).most_common(1)[0][0] if _tv else 0.35
_vals = sorted(set(_tv)); _hasGS = any(p['k'] == 'GS' for p in panels)
TOF_GS = _vals[0] if _vals else 0.05
TOF_S1 = (min([v for v in _vals if v > TOF_GS] or [TOF_GS]) if _hasGS else (_vals[0] if _vals else 0.30))
print("slab tops: PS", TOF_PS, "S1", TOF_S1)
slabs = []; nps = ns1 = 0
for p in sorted(panels, key=lambda p: (p['y'], p['x'])):
    bb = bound(p)
    if not bb: print("panel w/o bounds", p); continue
    (xa, xb), (ya, yb) = bb
    if p['k'] == 'GS':
        slabs.append(dict(id="GS-%d" % (sum(1 for s_ in slabs if s_['mark'] == 'GS') + 1), mark="GS", kind="ground", x=[xa, xb], y=[ya, yb], span="-", room="พื้นวางบนดิน GS (TOF+%.2f)" % TOF_GS, top=TOF_GS)); continue
    if p['k'] == 'S1':
        ns1 += 1; slabs.append(dict(id="S1-%d" % ns1, mark="S1", kind="twoway", x=[xa, xb], y=[ya, yb], span="2", room="พื้น S1 (TOF+%.2f)" % TOF_S1, top=TOF_S1))
    else:
        nps += 1; sp = p['span'] or ('x' if xb - xa < yb - ya else 'y')
        slabs.append(dict(id="PS-%d" % nps, mark="PS", kind="plank", x=[xa, xb], y=[ya, yb], span=sp, room="พื้น PS (TOF+%.2f)" % TOF_PS, top=TOF_PS))
# overlapping panels: a label whose nearest beams leave a gap (a partial beam) gives a panel that runs on over the next labelled panel ;
# when the smaller panel spans the larger one's full width (or depth), the larger is cut at the smaller one's edge — the part holding its own label is kept
_lp = {id(s_): p_ for s_, p_ in zip(slabs, sorted([p_ for p_ in panels if bound(p_)], key=lambda p: (p['y'], p['x'])))}
def _cov(o, f, lo, hi): return any(l['o'] == o and abs(l['f'] - f) < 1e-6 and l['a'] - 1e-6 <= lo and hi <= l['b'] + 1e-6 for l in lines)
def _held(s_):
    (x1, x2), (y1, y2) = s_['x'], s_['y']; okx = _cov('y', x1, y1, y2) and _cov('y', x2, y1, y2); oky = _cov('x', y1, x1, x2) and _cov('x', y2, x1, x2)
    return okx or oky
for _ in range(3):
    for A in sorted(slabs, key=lambda s_: -(s_['x'][1] - s_['x'][0]) * (s_['y'][1] - s_['y'][0])):
        if A.get('dup_of'): continue
        for B in slabs:
            if B is A or B.get('dup_of'): continue
            ox = min(A['x'][1], B['x'][1]) - max(A['x'][0], B['x'][0]); oy = min(A['y'][1], B['y'][1]) - max(A['y'][0], B['y'][0])
            if ox <= 0.05 or oy <= 0.05 or (B['x'][1] - B['x'][0]) * (B['y'][1] - B['y'][0]) >= (A['x'][1] - A['x'][0]) * (A['y'][1] - A['y'][0]): continue
            p_ = _lp.get(id(A)); px, py = (p_['x'], p_['y']) if p_ else ((A['x'][0] + A['x'][1]) / 2, (A['y'][0] + A['y'][1]) / 2)
            if B['x'][0] - 0.05 <= px <= B['x'][1] + 0.05 and B['y'][0] - 0.05 <= py <= B['y'][1] + 0.05 and B['kind'] == A['kind']:
                lose, keep = (B, A) if (_held(A) and not _held(B)) else (A, B)          # keep the panel whose edges sit on beams (the smaller one when both / neither do)
                lose['dup_of'] = keep['id']; print("overlap: panels %s / %s read in one cell -> %s kept" % (A['id'], B['id'], keep['id'])); break
            if abs(B['x'][0] - A['x'][0]) < 0.06 and abs(B['x'][1] - A['x'][1]) < 0.06:          # B full width of A: cut A in y
                if py <= B['y'][0] and B['y'][0] > A['y'][0] + 0.3: A['y'] = [A['y'][0], B['y'][0]]
                elif py >= B['y'][1] and B['y'][1] < A['y'][1] - 0.3: A['y'] = [B['y'][1], A['y'][1]]
                else: continue
            elif abs(B['y'][0] - A['y'][0]) < 0.06 and abs(B['y'][1] - A['y'][1]) < 0.06:        # B full depth of A: cut A in x
                if px <= B['x'][0] and B['x'][0] > A['x'][0] + 0.3: A['x'] = [A['x'][0], B['x'][0]]
                elif px >= B['x'][1] and B['x'][1] < A['x'][1] - 0.3: A['x'] = [B['x'][1], A['x'][1]]
                else: continue
            else: continue
            if A['kind'] == 'plank': A['span'] = 'x' if A['x'][1] - A['x'][0] <= A['y'][1] - A['y'][0] else 'y'
            print("overlap: panel %s cut at the edge of %s -> x %s y %s" % (A['id'], B['id'], A['x'], A['y']))
slabs = [s_ for s_ in slabs if not s_.get('dup_of')]
# duplicates (two labels in one cell)
seen_ = set(); SL = []
for s in slabs:
    key = (tuple(s['x']), tuple(s['y']))
    if key in seen_: print("dup panel", s['id']); continue
    seen_.add(key); SL.append(s)
def covered(o, f, lo, hi):
    return any(l['o'] == o and abs(l['f'] - f) < 1e-6 and l['a'] - 1e-6 <= lo and hi <= l['b'] + 1e-6 for l in lines)
SL2 = []; SLAB_DROP = []
for s_ in SL:
    (x1, x2), (y1, y2) = s_['x'], s_['y']
    okx = covered('y', x1, y1, y2) and covered('y', x2, y1, y2)      # bearing on the two y-lines (span along x)
    oky = covered('x', y1, x1, x2) and covered('x', y2, x1, x2)
    if s_['kind'] == 'twoway' and not (okx and oky):
        if okx or oky: s_['kind'] = 'plank'; s_['span'] = 'x' if okx else 'y'; s_['room'] += ' — คิดเป็นทางเดียว (ขอบไม่ครบ)'
    if s_['kind'] == 'plank':
        if s_['span'] == 'x' and not okx and oky: s_['span'] = 'y'
        if s_['span'] == 'y' and not oky and okx: s_['span'] = 'x'
        if not ((s_['span'] == 'x' and okx) or (s_['span'] == 'y' and oky)): SLAB_DROP.append(s_); continue
    SL2.append(s_)
# a cantilever that carries nothing (no slab edge on it, no beam resting on it) is a drawing artefact (stair nosing, hatch) -> drop it
def carries(l):
    if any(any(t[0] == l['id'] for t in m['sups']) for m in lines): return True
    for s_ in SL2:
        (x1, x2), (y1, y2) = s_['x'], s_['y']
        if l['o'] == 'x' and (abs(l['f'] - y1) < 1e-6 or abs(l['f'] - y2) < 1e-6) and min(l['b'], x2) - max(l['a'], x1) > 0.2: return True
        if l['o'] == 'y' and (abs(l['f'] - x1) < 1e-6 or abs(l['f'] - x2) < 1e-6) and min(l['b'], y2) - max(l['a'], y1) > 0.2: return True
    return False
_art = [l for l in lines if l['free'] and len(l['sups']) - len(l['free']) == 1 and not carries(l) and not l.get('labelled')]   # a beam mark written on it = real beam
for l in _art: DROPPED.append(l); CANT[:] = [c for c in CANT if c[0] != l['id']]
lines = [l for l in lines if l not in _art]; order = [i for i in order if i not in {l['id'] for l in _art}]
print("cantilevers dropped (carry nothing):", [l['id'] for l in _art])
print("slabs dropped (edges not on beams):", [(s_['id'], s_['x'], s_['y']) for s_ in SLAB_DROP])
SL = SL2
print("slabs", len(SL), "PS", sum(s['mark'] == 'PS' for s in SL), "S1", sum(s['mark'] == 'S1' for s in SL))
proj = dict(cantilevers=CANT, eccentric=ECC, assumed_cols=ASSUMED, dropped=[dict(id=l['id'], orient=l['o'], fixed=l['f'], a=l['a'], b=l['b']) for l in DROPPED], cols={CN[c]: list(c) for c in cols}, lines=[dict(id=l['id'], orient=l['o'], fixed=l['f'], a=l['a'], b=l['b'], sups=l['sups'], marks=l['marks'], rel={'pin': [], 'free': l['free']}) for l in lines],
            order=order, slabs=SL)
# grid lines (grids.py), sheets in the drawing set (sheets.py / dxf_import.py) and the model scope
import os as _os
GR = json.load(open('grids.json')) if _os.path.exists('grids.json') else {'X': {}, 'Y': {}, 'auto': True}
SH = json.load(open('sheets.json')) if _os.path.exists('sheets.json') else []
def _gname(x, y):
    nx = [k for k, v in GR['X'].items() if abs(v - x) <= 0.05]; ny = [k for k, v in GR['Y'].items() if abs(v - y) <= 0.05]
    if len(nx) == 1 and len(ny) == 1:
        a, b = (ny[0], nx[0]) if nx[0][:1].isdigit() else (nx[0], ny[0])
        return a + b
    return None
proj['grids'] = GR
proj['col_grid'] = {CN[c]: g for c in cols for g in [_gname(*c)] if g}
proj['sheets'] = SH
_k = {s_['kind'] for s_ in SH}
proj['scope'] = dict(roof_sheet='roof' in _k, upper_sheet='struct_upper' in _k, foundation_sheet='foundation' in _k, arch_sheet='arch' in _k,
                     roof=('roof' in _k))          # roof framing built only when a roof / อเส plan is in the set ; otherwise asked in the model page
print("grids", GR, "\nsheets", [(s_['page'], s_['kind']) for s_ in SH], "scope", proj['scope'])
# drawn column sizes (cols.py → cols_dim.json): rectangles (sides differ by ≥ 5 cm) kept as the column size, rounded to 5 cm ; squares stay automatic
if _os.path.exists('cols_dim.json'):
    _r5 = lambda v: int(round(v * 100 / 5.0) * 5)
    _cd = {}
    for c in cols:
        d_ = min(json.load(open('cols_dim.json')), key=lambda q: math.hypot(q[0] + DX - c[0], q[1] + DY - c[1]), default=None)
        if d_ and math.hypot(d_[0] + DX - c[0], d_[1] + DY - c[1]) <= 0.10 and abs(_r5(d_[2]) - _r5(d_[3])) >= 5: _cd[CN[c]] = [max(20, _r5(d_[2])), max(20, _r5(d_[3]))]
    if _cd: proj['col_dims'] = _cd; print("rectangular columns from the drawing:", _cd)
json.dump(proj, open('project.json', 'w'), ensure_ascii=False, indent=1)
