# -*- coding: utf-8 -*-
"""IMPORT OPTION 3 — "หน้าเปล่า": a plan the user drew on the model page (2D window, sketch mode) -> project.json through assemble.py
usage: python3 sketch_import.py <sketch.json | 'sketch=' message text file> <workdir>
sketch = {cols:[[x,y]...], beams:[{o:'x'|'y', f, a, b}...], slabs:[{x:[x0,x1], y:[y0,y1], k:'plank'|'twoway'|'ground'}...], grid:{X:[...], Y:[...]}} (metres, x right, y down)"""
import json, sys, os, subprocess, re
src, W = os.path.abspath(sys.argv[1]), (sys.argv[2] if len(sys.argv) > 2 else '/home/claude/sketchwork')
H = os.path.dirname(os.path.abspath(__file__))
t = open(src, encoding='utf-8').read(); m = re.search(r'sketch=(\{.*\})\s*$', t, re.S)
SK = json.loads(m.group(1) if m else t)
os.makedirs(W, exist_ok=True); os.chdir(W)
for f in ('pg-1.png', 'hr-1.png', 'vec.json', 'grids.json'):
    if os.path.exists(f): os.remove(f)
xs = [c[0] for c in SK['cols']] + [v for b in SK['beams'] for v in ((b['a'], b['b']) if b['o'] == 'x' else (b['f'],))]
ys = [c[1] for c in SK['cols']] + [v for b in SK['beams'] for v in ((b['a'], b['b']) if b['o'] == 'y' else (b['f'],))]
X0, Y0 = min(xs), min(ys)                       # origin at the left-most / top-most member (as the other importers)
sh = lambda x, y: (round(x - X0, 3), round(y - Y0, 3))
json.dump(dict(pdf=None, S=1.0, X0=0.0, Y0=0.0, tof=[], sketch=True), open('pcfg.json', 'w'))
json.dump(sorted([list(sh(*c)) for c in SK['cols']], key=lambda p: (p[1], p[0])), open('cols.json', 'w'))
json.dump([dict(o=b['o'], f=round(b['f'] - (Y0 if b['o'] == 'x' else X0), 3), a=round(b['a'] - (X0 if b['o'] == 'x' else Y0), 3), b=round(b['b'] - (X0 if b['o'] == 'x' else Y0), 3), w=0.2) for b in SK['beams']], open('lines.json', 'w'))
K = dict(plank='PS', twoway='S1', ground='GS')
json.dump([dict(k=K.get(z['k'], 'PS'), x=round((z['x'][0] + z['x'][1]) / 2 - X0, 3), y=round((z['y'][0] + z['y'][1]) / 2 - Y0, 3), span=None) for z in SK['slabs']], open('panels_raw.json', 'w'))
json.dump([], open('marks.json', 'w'))
G = SK.get('grid') or {}
gx = sorted(set(round(v - X0, 3) for v in G.get('X', []))); gy = sorted(set(round(v - Y0, 3) for v in G.get('Y', [])))
json.dump({'X': {str(i + 1): v for i, v in enumerate(gx)}, 'Y': {chr(65 + i): v for i, v in enumerate(gy)}, 'auto': not (gx and gy)}, open('grids.json', 'w'))
json.dump([], open('sheets.json', 'w'))
subprocess.run([sys.executable, os.path.join(H, 'assemble.py')], check=True)
P = json.load(open('project.json'))
P.update(import_mode='blank', plan_review=False, meta=dict(source='วาดเองในหน้าเปล่า (หน้าต่างแปลนคาน 2D)', project='', owner='', engineer='', license='', location=''),
         notes='ผู้ใช้วาดเสา %d ต้น คานคอดิน %d เส้น พื้น %d แผงเองในหน้าเปล่า ; คานหลังคา/หลังคาสร้างอัตโนมัติจากเสา (ตั้งค่าในหน้าโมเดล)' % (len(SK['cols']), len(SK['beams']), len(SK['slabs'])))
P.setdefault('scope', {})['roof'] = True
json.dump(P, open('project.json', 'w'), ensure_ascii=False, indent=1)
print(P['notes'], '->', os.path.join(W, 'project.json'))
