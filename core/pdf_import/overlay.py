import json, sys
from PIL import Image, ImageDraw
P = json.load(open('project.json')); bad = set(sys.argv[1].split(',')) if len(sys.argv) > 1 else set()
im = Image.open('pg-1.png').convert('RGB'); d = ImageDraw.Draw(im); k = 110/72; _C = json.load(open('pcfg.json')); S = _C['S']; X0 = _C['X0']; Y0 = _C['Y0']
T = lambda x, y: ((X0 + x * S) * k, (Y0 + y * S) * k)
for l in P['lines']:
    a, b = (T(l['a'], l['fixed']), T(l['b'], l['fixed'])) if l['orient'] == 'x' else (T(l['fixed'], l['a']), T(l['fixed'], l['b']))
    d.line([a, b], fill=(255, 0, 0) if l['id'] in bad else (0, 120, 255), width=5 if l['id'] in bad else 2)
    if l['id'] in bad: d.text(((a[0]+b[0])/2+4, (a[1]+b[1])/2), l['id'][2:], fill=(200,0,0))
for c, (x, y) in P['cols'].items(): p = T(x, y); d.rectangle([p[0]-4, p[1]-4, p[0]+4, p[1]+4], outline=(0,160,0), width=2)
for s in P['slabs']:
    a = T(s['x'][0], s['y'][0]); b = T(s['x'][1], s['y'][1]); d.rectangle([min(a[0],b[0])+3, min(a[1],b[1])+3, max(a[0],b[0])-3, max(a[1],b[1])-3], outline=(255,150,0) if s['mark']=='S1' else (0,180,80), width=1)
im.save('overlay.png')
