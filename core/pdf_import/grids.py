# Grid lines from a vector PDF plan: grid bubbles (circles 0.36–1.0 m at plan scale) outside the column extent, on the axis of a long
# dashed line, aligned with columns / beam lines ; label read by OCR inside the bubble (orientation chosen by vote) -> grids.json
import json, subprocess, collections, pymupdf as fitz
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
import os, sys
C = json.load(open('pcfg.json')); S, X0, Y0 = C['S'], C['X0'], C['Y0']
cols = json.load(open('cols.json'))
def auto_grids():
    # no grid bubbles: grid lines = column lines that hold >= 2 columns ; X numbered 1.., Y lettered A.. (marked auto)
    import collections as _c
    G = {'X': {}, 'Y': {}}
    for ax, i in (('X', 0), ('Y', 1)):
        cnt = _c.Counter(round(c[i], 2) for c in cols)
        vs = sorted(v for v, n in cnt.items() if n >= 2)
        for j, v in enumerate(vs): G[ax][str(j + 1) if ax == 'X' else (chr(65 + j) if j < 26 else 'A' + chr(65 + j - 26))] = v
    G['auto'] = True
    return G
if not C.get('pdf'):                                   # DWG / DXF: grids come from the CAD grid bubbles (grids_raw.json, page units)
    raw = json.load(open('grids_raw.json')) if os.path.exists('grids_raw.json') else []
    G = {'X': {}, 'Y': {}}
    for g in raw:
        v = round((g['p'] - (X0 if g['axis'] == 'X' else Y0)) / S, 3)
        ref = [c[0 if g['axis'] == 'X' else 1] for c in cols]
        near = min(ref, key=lambda r: abs(r - v)) if ref else v
        G[g['axis']][g['lab']] = near if abs(near - v) <= 0.05 else v
    if not (G['X'] and G['Y']): G = auto_grids()
    json.dump(G, open('grids.json', 'w'), ensure_ascii=False); print('grids', G); sys.exit()
p = fitz.open(C['pdf'])[0]
bub = []
for dr in p.get_drawings():
    its = dr['items']
    if len(its) < 4 or not all(i[0] in ('l', 'c') for i in its): continue
    pts = [q for i in its for q in i[1:] if hasattr(q, 'x')]
    xs = [q.x for q in pts]; ys = [q.y for q in pts]; w, h = max(xs) - min(xs), max(ys) - min(ys)
    if abs(w - h) < 0.05 * w and 0.36 * S < w < 1.0 * S:
        cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
        if not any(abs(cx - b[0]) < 1 and abs(cy - b[1]) < 1 for b in bub): bub.append((cx, cy, w))
cxs = [c[0] for c in cols]; cys = [c[1] for c in cols]
xmin, xmax, ymin, ymax = min(cxs), max(cxs), min(cys), max(cys)
# long dashed axis-aligned segments (total length per axis position)
SEG = json.load(open('vec.json'))['segs']
HL, VL = collections.defaultdict(float), collections.defaultdict(float)
for x0, y0, x1, y1, *_ in SEG:
    if abs(y0 - y1) < 0.05: HL[round((y0 - Y0) / S, 2)] += abs(x1 - x0) / S
    elif abs(x0 - x1) < 0.05: VL[round((x0 - X0) / S, 2)] += abs(y1 - y0) / S
def dashed(axis, v):
    D = VL if axis == 'X' else HL
    return sum(L for k, L in D.items() if abs(k - v) < 0.03)
cand = []
for cx, cy, w in bub:
    x, y = (cx - X0) / S, (cy - Y0) / S
    if (y < ymin - 0.5 or y > ymax + 0.5) and xmin - 0.6 <= x <= xmax + 0.6: axis, v = 'X', x
    elif (x < xmin - 0.5 or x > xmax + 0.5) and ymin - 0.6 <= y <= ymax + 0.6: axis, v = 'Y', y
    else: continue
    ref = cxs if axis == 'X' else cys
    near = min(ref, key=lambda r: abs(r - v))
    if abs(near - v) <= 0.15: v = near
    elif dashed(axis, v) < 3.0: continue                       # not on a column line and no long dashed line: title block / symbol
    cand.append(dict(axis=axis, v=round(v, 3), cx=cx, cy=cy, r=w / 2))
# OCR the label inside each bubble ; pick the page rotation that reads the most valid labels
im = Image.open('hr-1.png').convert('L'); k = 600 / 72
WL = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'"
def ocr(b, rot):
    r = b['r'] * k * 0.72
    base = im.crop((int(b['cx'] * k - r), int(b['cy'] * k - r), int(b['cx'] * k + r), int(b['cy'] * k + r))).rotate(rot, expand=True, fillcolor=255)
    votes = collections.Counter()
    for sc in (2, 3):
        for thr in (None, 160):
            c = base.resize((base.width * sc, base.height * sc))
            if thr: c = c.point(lambda v: 255 if v > thr else 0)
            _f = os.path.join(__import__('tempfile').gettempdir(), '_bub.png'); c.save(_f)
            t = __import__('ptools').ocr(_f, '--psm', '10', '-c', 'tessedit_char_whitelist=' + WL).strip()
            if 1 <= len(t) <= 3: votes[t] += 2 if len(t) == 1 or t.endswith("'") else 1
    if not votes: return ''
    t = votes.most_common(1)[0][0]
    return t if len(t) == 1 or t.endswith("'") else (max((c for c in t), key=lambda ch: sum(v for kk, v in votes.items() if ch in kk)))
best = None
for rot in (0, 90, 270):
    labs = [ocr(b, rot) for b in cand]
    nx = sum(1 for b, t in zip(cand, labs) if t and b['axis'] == 'X' and t[0].isdigit()); ny = sum(1 for b, t in zip(cand, labs) if t and b['axis'] == 'Y' and t[0].isalpha())
    nx2 = sum(1 for b, t in zip(cand, labs) if t and b['axis'] == 'X' and t[0].isalpha()); ny2 = sum(1 for b, t in zip(cand, labs) if t and b['axis'] == 'Y' and t[0].isdigit())
    score = max(nx + ny, nx2 + ny2) + 0.3 * sum(1 for t in labs if t)       # one axis letters, the other numbers
    if best is None or score > best[0]: best = (score, rot, labs)
G = {'X': {}, 'Y': {}}
for b, t in zip(cand, best[2]):
    t = t or ('?%d' % (len(G[b['axis']]) + 1))
    if any(abs(v - b['v']) < 0.05 for v in G[b['axis']].values()): continue
    while t in G[b['axis']]: t += "'"
    G[b['axis']][t] = b['v']
if len(G['X']) < 2 or len(G['Y']) < 2: G = auto_grids()
json.dump(G, open('grids.json', 'w'), ensure_ascii=False)
print('grids X', G['X'], 'Y', G['Y'])
