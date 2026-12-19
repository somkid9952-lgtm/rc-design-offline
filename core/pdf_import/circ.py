import json as _j; _C = _j.load(open('pcfg.json')); S = _C['S']; X0 = _C.get('X0', 0.0); Y0 = _C.get('Y0', 0.0)
import pymupdf as fitz, json, collections
p = fitz.open(_C['pdf'])[0]
C = []
for dr in p.get_drawings():
    it = [i for i in dr['items'] if i[0]=='l']
    if len(it) >= 12 and len(it) == len(dr['items']):
        xs = [q.x for i in it for q in i[1:]]; ys = [q.y for i in it for q in i[1:]]
        w, h = max(xs)-min(xs), max(ys)-min(ys)
        closed = abs(it[0][1].x - it[-1][2].x) < 0.3 and abs(it[0][1].y - it[-1][2].y) < 0.3
        if closed and abs(w-h) < 0.6: C.append(((max(xs)+min(xs))/2, (max(ys)+min(ys))/2, round(w,1), dr.get('width')))
print(collections.Counter((c[2], c[3]) for c in C).most_common(12))
json.dump(C, open('circ_all.json','w'))
