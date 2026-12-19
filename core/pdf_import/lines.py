import json as _j; _C = _j.load(open('pcfg.json')); S = _C['S']; X0 = _C.get('X0', 0.0); Y0 = _C.get('Y0', 0.0)
import json, collections
B = json.load(open('beams_raw.json')); COLS = json.load(open('cols.json'))
def rnd(v): return round(v / 0.01) * 0.01
L = []
for o in 'xy':
    bs = sorted([b for b in B if b['o'] == o], key=lambda b: b['f'])
    groups = []
    for b in bs:
        if groups and abs(groups[-1][-1]['f'] - b['f']) < 0.06: groups[-1].append(b)
        else: groups.append([b])
    for g in groups:
        f = sum(b['f'] for b in g) / len(g); w = max(b['w'] for b in g)
        iv = sorted((b['a'], b['b']) for b in g); M = []
        for a, b in iv:
            if M and a <= M[-1][1] + 0.40: M[-1][1] = max(M[-1][1], b)
            else: M.append([a, b])
        for a, b in M:
            if b - a > 0.6: L.append(dict(o=o, f=f, a=a, b=b, w=w))
# snap fixed coordinate to column coordinates
cx = sorted(set(round(c[0], 2) for c in COLS)); cy = sorted(set(round(c[1], 2) for c in COLS))
for l in L:
    ref = cy if l['o'] == 'x' else cx
    near = min(ref, key=lambda v: abs(v - l['f']))
    if abs(near - l['f']) < 0.10: l['f'] = near
    l['f'] = round(l['f'], 2)
# extend ends to perpendicular lines / columns within 0.35 m
def perp_hits(l):
    hits = []
    for m in L:
        if m['o'] == l['o']: continue
        if m['a'] - 0.35 <= l['f'] <= m['b'] + 0.35: hits.append(m['f'])
    for c in COLS:
        cf, cs = (c[1], c[0]) if l['o'] == 'x' else (c[0], c[1])
        if abs(cf - l['f']) < 0.15: hits.append(cs)
    return hits
for it in range(2):
    for l in L:
        H = perp_hits(l)
        for end in ('a', 'b'):
            near = [h for h in H if abs(h - l[end]) < 0.35]
            if near: l[end] = round(min(near, key=lambda h: abs(h - l[end])), 2)
# remove duplicates/contained
L.sort(key=lambda l: (l['o'], l['f'], l['a']))
out = []
for l in L:
    if out and out[-1]['o'] == l['o'] and abs(out[-1]['f'] - l['f']) < 0.03 and l['a'] <= out[-1]['b'] + 0.01: out[-1]['b'] = max(out[-1]['b'], l['b']); continue
    out.append(l)
print(len(out))
for l in out: print(l['o'], l['f'], round(l['a'],2), round(l['b'],2), round(l['w'],2))
json.dump(out, open('lines.json', 'w'))
