# -*- coding: utf-8 -*-
"""Levels from elevation / section sheets (import option 2): floor level (FFL / ±0.00 relative) and the column height.
reads sheets.json + the drawing (PDF: text layer, else OCR digits) ; writes levels.json {floor_top, col_h, src, found}
rules: values written "+x.xx" / "±0.00" / "x.xx" next to FFL / ระดับ ; floor_top = smallest value in 0.10–1.20 (top of the ground floor) ;
roof seat = the most frequent value in floor_top + 2.40 … + 4.50 (ใต้ฝ้า / ท้องคาน / หลังคาน) → col_h = seat − floor_top (rounded 0.05)"""
import sys, re, json, subprocess, collections, os, tempfile
src = sys.argv[1] if len(sys.argv) > 1 else None
SH = json.load(open('sheets.json')) if os.path.exists('sheets.json') else []
pages = [s['page'] for s in SH if s['kind'] in ('elevation', 'section') or any(k in ('elevation', 'section') for k in s.get('also', []))]
vals = []
if src and src.lower().endswith('.pdf'):
    for p in pages:
        t = __import__('ptools').text(src, p)
        if len(re.findall(r'[+±]\s*\d\.\d{2}', t)) < 2:          # vector text: OCR the page (digits, + and .)
            with tempfile.TemporaryDirectory() as td:
                f = os.path.basename(__import__('ptools').png(src, p, 200, td, 'e'))
                for rot in (0, 90):
                    g = os.path.join(td, 'r.png'); __import__('PIL.Image', fromlist=['Image']).open(os.path.join(td, f)).rotate(rot, expand=True).save(g)
                    t += '\n' + __import__('ptools').ocr(g, '--psm', '11', '-c', 'tessedit_char_whitelist=+-.0123456789')
        vals += [float(v.replace(' ', '')) for v in re.findall(r'(?<![\d.])[+±]\s*(\d{1,2}\.\d{2})(?![\d])', t)]
floor = min([v for v in vals if 0.10 <= v <= 1.20], default=None)
seat = None
if floor is not None:
    c = collections.Counter(round(v, 2) for v in vals if floor + 2.40 <= v <= floor + 4.50)
    if c: seat = c.most_common(1)[0][0]
out = dict(found=bool(vals), pages=pages, floor_top=floor, col_h=round(round((seat - floor) / 0.05) * 0.05, 2) if seat else None, values=sorted(set(vals))[:40])
json.dump(out, open('levels.json', 'w')); print('levels', out)
