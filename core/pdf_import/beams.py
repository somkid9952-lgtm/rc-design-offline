import json as _j; _C = _j.load(open('pcfg.json')); S = _C['S']; X0 = _C.get('X0', 0.0); Y0 = _C.get('Y0', 0.0)
import json, collections
V = json.load(open('vec.json')); SEG = V['segs']
def ext(orient):
    segs = []
    for x0,y0,x1,y1,w,*_ in SEG:
        if orient == 'h' and abs(y0-y1) < 0.05 and abs(x1-x0) > 0.42 * S: segs.append((y0, min(x0,x1), max(x0,x1)))
        if orient == 'v' and abs(x0-x1) < 0.05 and abs(y1-y0) > 0.42 * S: segs.append((x0, min(y0,y1), max(y0,y1)))
    # merge collinear touching
    segs.sort(key=lambda t: (round(t[0], 1), t[1])); M = []      # collinear first (a coordinate that differs in the 4th decimal must not reorder by start)
    for c,a,b in segs:
        if M and abs(M[-1][0]-c) < 0.05 and a <= M[-1][2] + 0.026 * S: M[-1][1] = min(M[-1][1], a); M[-1][2] = max(M[-1][2], b)
        else: M.append([c,a,b])
    M.sort()
    out = []
    for i,(c1,a1,b1) in enumerate(M):
        for c2,a2,b2 in M[i+1:]:
            d = c2 - c1
            if d > 0.228 * S: break
            if d < 0.127 * S: continue
            a, b = max(a1,a2), min(b1,b2)
            if b - a > 0.42 * S: out.append(((c1+c2)/2, a, b, d))
    return out
H = ext('h'); Vv = ext('v')
# beams drawn as filled/outlined rectangles (short side 0.12–0.26 m, long side > 0.42 m) -> centre line
for x0, y0, x1, y1, *_ in V['rects']:
    w, h = x1 - x0, y1 - y0
    if 0.12 * S <= h <= 0.26 * S and w > 0.42 * S: H.append(((y0 + y1) / 2, x0, x1, h))
    elif 0.12 * S <= w <= 0.26 * S and h > 0.42 * S: Vv.append(((x0 + x1) / 2, y0, y1, w))
beams = []
for c,a,b,d in H:   # page horizontal -> model along x (x = (px-X0)/S), fixed y
    beams.append(dict(o='x', f=round((c-Y0)/S,3), a=round((a-X0)/S,3), b=round((b-X0)/S,3), w=round(d/S,3)))
for c,a,b,d in Vv:
    beams.append(dict(o='y', f=round((c-X0)/S,3), a=round((a-Y0)/S,3), b=round((b-Y0)/S,3), w=round(d/S,3)))
print(len(beams))
json.dump(beams, open('beams_raw.json','w'))
# debug render
from PIL import Image, ImageDraw
im = Image.open('pg-1.png').convert('RGB'); dr = ImageDraw.Draw(im); k = 110/72
for B in beams:
    if B['o']=='x': py = (B['f']*S+Y0)*k; dr.line([((X0+B['a']*S)*k, py), ((X0+B['b']*S)*k, py)], fill=(255,0,0), width=3)
    else: px = (X0+B['f']*S)*k; dr.line([(px,(B['a']*S+Y0)*k), (px,(B['b']*S+Y0)*k)], fill=(0,0,255), width=3)
im.save('dbg_beams.png')
