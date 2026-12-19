# -*- coding: utf-8 -*-
"""Classify every page of a drawing PDF (titles are often vector glyphs -> OCR tha+eng at 200 dpi, page as-is and rotated 90°)
usage: python3 sheets.py <drawing.pdf> [structural-plan page used for the model]   -> sheets.json
kinds: struct_f1 (แปลนโครงสร้างชั้น 1 / ฐานราก+คานคอดิน), foundation, roof (แปลนอเส/โครงหลังคา), struct_upper (ชั้น 2+),
       arch (แปลนพื้น/สถาปัตย์), elevation, section, detail, other"""
import sys, os, re, json, subprocess, tempfile
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
pdf = os.path.abspath(sys.argv[1]); used = int(sys.argv[2]) if len(sys.argv) > 2 else 1
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import ptools
n = ptools.npages(pdf)
RULES = [  # (kind, regex) checked in order ; Thai OCR drops spaces / tone marks -> loose patterns
    ("roof", r"(อเส|โครง\s*หลังคา|แปลน\s*หลังคา|ROOF\s*(FRAM|PLAN|STRUC)|TRUSS|จันทัน|แป\s*@)"),
    ("struct_upper", r"(โครงสร้าง\s*ชั้น\s*[2-9]|พื้น\s*ชั้น\s*[2-9]|(2ND|SECOND|UPPER)\s*FLOOR)"),
    ("foundation", r"(แปลน\s*ฐานราก|FOUNDATION\s*PLAN|ผัง\s*เสาเข็ม|PILE\s*(LAYOUT|PLAN))"),
    ("struct_f1", r"(โครงสร้าง\s*ชั้น\s*1|โครงสร้าง\s*ชั้น\s*ล่าง|คาน\s*คอดิน|GROUND\s*(BEAM|FLOOR\s*FRAM)|(1ST|FIRST)\s*FLOOR\s*(FRAM|STRUC))"),
    ("elevation", r"(รูป\s*ด้าน|ELEVATION)"),
    ("section", r"(รูป\s*ตัด|SECTION)"),
    ("arch", r"(แปลน\s*พื้น|แปลน\s*สถาปัตย|ผัง\s*พื้น|FLOOR\s*PLAN|แปลน\s*ชั้น)"),
    ("detail", r"(รายละเอียด|DETAIL|ตาราง)"),
]
NAME = dict(struct_f1="แปลนโครงสร้างชั้น 1", foundation="แปลนฐานราก", roof="แปลนอเส/โครงหลังคา", struct_upper="แปลนโครงสร้างชั้นบน",
            arch="แปลนสถาปัตย์", elevation="รูปด้าน", section="รูปตัด", detail="รายละเอียด/ตาราง", other="ไม่ทราบประเภท")
out = []
with tempfile.TemporaryDirectory() as td:
    for p in range(1, n + 1):
        txt = ptools.text(pdf, p)
        png = os.path.basename(ptools.png(pdf, p, 200, td, "s")); im = Image.open(os.path.join(td, png)).convert("L")
        for rot in (0, 90):
            f = os.path.join(td, "r%d.png" % rot); (im.rotate(rot, expand=True) if rot else im).save(f)
            txt += "\n" + ptools.ocr(f, "-l", "tha+eng", "--psm", "11")
        os.remove(os.path.join(td, png))
        flat = re.sub(r"[ \t]+", " ", txt)
        code = re.findall(r"\b(?:ST|S|A|AR|E|SN|\$T)\s?-?\d{1,2}(?:\.\d{1,2})?\b", flat)
        kinds = [k for k, rx in RULES if re.search(rx, flat, re.I)]
        kind = kinds[0] if kinds else "other"
        if kind == "other" and any(c.upper().replace("$", "S").startswith("ST") for c in code): kind = "detail"
        code = [c for c in code if not re.fullmatch(r"A[0-4]", c)]                       # paper size, not a sheet code
        guess = False
        if kind == "other" and any(re.match(r"A", c) for c in code): kind = "arch"
        if kind == "other" and len(re.findall(r"\b\d{3,5}\b", flat)) > 40: kind, guess = "arch", True   # dimension chains, no title read: probably architectural
        title = next((m.group(0).strip() for k, rx in RULES if k == kind for m in [re.search(r".{0,20}" + rx + r".{0,25}", flat, re.I)] if m), "")
        out.append(dict(page=p, kind=kind, name=NAME[kind] + (" (คาดว่า)" if guess else ""), guess=guess, also=kinds[1:], code=(code[0].replace("$", "S") if code else ""), title=title[:60], used=(p == used)))
        print(p, kind, kinds, code[:2], title[:50])
# the page used for the model is the ground structural plan whatever the OCR said
for s in out:
    if s["used"] and s["kind"] not in ("struct_f1", "foundation"): s["also"] = [s["kind"]] + s["also"]; s["kind"] = "struct_f1"; s["name"] = NAME["struct_f1"]
json.dump(out, open("sheets.json", "w"), ensure_ascii=False, indent=1)
