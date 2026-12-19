import json as _j; _C = _j.load(open('pcfg.json')); S = _C['S']; X0 = _C.get('X0', 0.0); Y0 = _C.get('Y0', 0.0)
import csv, json
from PIL import Image; Image.MAX_IMAGE_PIXELS = None
W = Image.open('hr-1.png').size[0]; k = 72/600
M = []
for r in csv.DictReader(open('ocr2.tsv'), delimiter='\t', quoting=csv.QUOTE_NONE):
    t = (r.get('text') or '').strip()
    t = {'BS': 'B5'}.get(t, t)
    if t not in ('B1','B2','B3','B4','B5','B6','BC'): continue
    xr = int(r['left']) + int(r['width'])/2; yr = int(r['top']) + int(r['height'])/2
    ox, oy = W - 1 - yr, xr                 # original 600dpi pixel
    px, py = ox*k, oy*k
    M.append(dict(t=t, x=round((px-X0)/S,2), y=round((py-Y0)/S,2)))
print(len(M)); print(M[:8])
json.dump(M, open('marks.json','w'))
