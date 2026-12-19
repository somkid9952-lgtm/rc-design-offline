import json as _j; _C = _j.load(open('pcfg.json')); S = _C['S']; X0 = _C.get('X0', 0.0); Y0 = _C.get('Y0', 0.0)
import json
V = json.load(open('vec.json')); R = V['rects']
cs = []
for x0,y0,x1,y1,*_ in R:
    w, h = x1-x0, y1-y0
    if 0.14 * S < w < 0.45 * S and 0.14 * S < h < 0.45 * S:      # column 14–45 cm
        cx, cy = (x0+x1)/2, (y0+y1)/2
        if not any(abs(cx-a)<1 and abs(cy-b)<1 for a,b in cs): cs.append((cx,cy))
print('columns', len(cs))
X0 = min(c[0] for c in cs); Y0 = min(c[1] for c in cs); _C.update(X0=X0, Y0=Y0); _j.dump(_C, open('pcfg.json', 'w'))   # origin: left-most / top-most column ; x = page right, y = page down (same as the sheet in the 3D top view, no mirror)
pts = sorted(((round((cx-X0)/S,2), round((cy-Y0)/S,2)) for cx,cy in cs), key=lambda p:(p[1],p[0]))
for p in pts: print(p)
json.dump(pts, open('cols.json','w'))
