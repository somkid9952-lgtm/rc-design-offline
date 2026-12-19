# -*- coding: utf-8 -*-
"""after assemble.py (import option 2): mark the project for the 2D plan review, record what was generated, apply levels, attach the underlay"""
import json, os, sys, base64
P = json.load(open('project.json')); A = json.load(open('arch.json')); U = json.load(open('underlay.json'))
L = json.load(open('levels.json')) if os.path.exists('levels.json') else {}
C = json.load(open('pcfg.json'))
P['import_mode'] = 'arch'; P['plan_review'] = True
gen = [tuple(c) for c in A.get('gen_cols', [])]
P['arch'] = dict(gen_cols=[k for k, v in P['cols'].items() if any(abs(v[0] - g[0]) < 0.06 and abs(v[1] - g[1]) < 0.06 for g in gen)],
                 links=A.get('links', []), walls=len(A.get('walls', [])), open=A.get('open'), span=A.get('span'), slabmax=A.get('slabmax'))
from PIL import Image
_im = Image.open('underlay.png'); P['underlay'] = dict(U, w=_im.width, h=_im.height, png=base64.b64encode(open('underlay.png', 'rb').read()).decode())
if L.get('floor_top'):
    for s in P['slabs']: s['top'] = L['floor_top']; s['room'] = s['room'].split(' (')[0] + ' (TOF+%.2f)' % L['floor_top']
if L.get('col_h'): P['levels'] = dict(col_h=L['col_h'], floor_top=L.get('floor_top'), src='รูปด้าน/รูปตัด')
src = os.path.basename(sys.argv[1]) if len(sys.argv) > 1 else ''
P['meta'] = dict(source='%s (แปลนสถาปัตย์ — คาน เสา พื้น วาดโดยสกิลจากแนวผนังและตำแหน่งเสา)' % src, project='', owner='', engineer='', license='', location='')
P['notes'] = ('นำเข้าแบบสถาปัตย์ (ตัวเลือก 2): คานคอดินตามแนวผนัง %d เส้น, เสาตามแบบ %d ต้น + เสาที่สกิลเพิ่ม %d ต้น (%s), พื้น %d แผง ; ต้องตรวจทานในหน้าต่างแปลนคาน 2D ก่อนสร้างโมเดล' % (
    len(P['lines']), len(P['cols']) - len(P['arch']['gen_cols']), len(P['arch']['gen_cols']), ', '.join(P['arch']['gen_cols']) or '-', len(P['slabs'])))
P.setdefault('scope', {})['roof'] = True
if A.get('openings'): P['openings'] = A['openings']                 # gaps in the wall lines (doors / windows, default door 2.0 m) — checked on the model page
json.dump(P, open('project.json', 'w'), ensure_ascii=False, indent=1)
print(P['notes'])
