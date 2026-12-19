import json as _j; _C = _j.load(open('pcfg.json')); S = _C['S']; X0 = _C.get('X0', 0.0); Y0 = _C.get('Y0', 0.0)
import json
C = json.load(open('circ_all.json')); SEG = json.load(open('vec.json'))['segs']
P = []
for cx, cy, d, w in C:
    if abs(d - 0.328 * S) > 0.016 * S: continue      # slab label circle ~0.33 m
    best = None
    for x0,y0,x1,y1,*_ in SEG:
        L = abs(x1-x0) + abs(y1-y0)
        if L < 0.32 * S or L > 2.1 * S: continue
        if abs(y0-y1) < 0.05 and abs(y0-cy) < 0.03 * S and min(x0,x1)-0.05 * S < cx < max(x0,x1)+0.05 * S: o = 'h'
        elif abs(x0-x1) < 0.05 and abs(x0-cx) < 0.03 * S and min(y0,y1)-0.05 * S < cy < max(y0,y1)+0.05 * S: o = 'v'
        else: continue
        if not best or L > best[1]: best = (o, L)
    kind = 'GS' if w is not None and w < 0.2 else ('S1' if w > 0.5 else 'PS')      # dxf_import marks GS circles with width 0.1
    # page h -> model x ; page v -> model y
    span = None if not best else ('x' if best[0]=='h' else 'y')
    P.append(dict(k=kind, x=round((cx-X0)/S,3), y=round((cy-Y0)/S,3), span=span))
print(len(P), sum(p['k']=='S1' for p in P), [p for p in P if p['span'] is None][:5])
json.dump(P, open('panels_raw.json','w'))
