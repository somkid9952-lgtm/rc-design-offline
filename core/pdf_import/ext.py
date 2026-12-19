import json as _j; _C = _j.load(open('pcfg.json')); S = _C['S']; X0 = _C.get('X0', 0.0); Y0 = _C.get('Y0', 0.0)
import pymupdf as fitz, json, collections
d = fitz.open(_C['pdf']); p = d[0]
segs = []; rects = []
for dr in p.get_drawings():
    for it in dr['items']:
        if it[0] == 'l':
            a, b = it[1], it[2]; segs.append((round(a.x,2), round(a.y,2), round(b.x,2), round(b.y,2), dr.get('width'), dr.get('dashes'), dr.get('color'), dr.get('fill')))
        elif it[0] == 're':
            r = it[1]; rects.append((round(r.x0,2), round(r.y0,2), round(r.x1,2), round(r.y1,2), dr.get('fill'), dr.get('color')))
        elif it[0] == 'qu':
            q = it[1]; rects.append((round(q.rect.x0,2), round(q.rect.y0,2), round(q.rect.x1,2), round(q.rect.y1,2), dr.get('fill'), dr.get('color')))
print(len(segs), len(rects))
print(collections.Counter(s[5] for s in segs).most_common(8))
print(collections.Counter(s[4] for s in segs).most_common(8))
json.dump(dict(segs=segs, rects=rects), open('vec.json','w'))
