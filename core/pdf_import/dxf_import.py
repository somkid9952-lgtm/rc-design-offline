# -*- coding: utf-8 -*-
"""DWG/DXF structural floor plan -> the same intermediate files the PDF importer makes (vec.json, circ_all.json,
marks_page.json, pcfg.json, pg-1.png), so cols/beams/panels/lines/assemble build project.json the same way
(including automatic cantilevers).
usage: python3 dxf_import.py <file.dxf|file.dwg> [plan index | auto]   (run inside the work directory)
Plan choice (auto): first plan classified 'structure' floor 1, else the plan with the most column outlines."""
import sys, os, re, json, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import cad_import as CI
from PIL import Image, ImageDraw

src = os.path.abspath(sys.argv[1]); pick = sys.argv[2] if len(sys.argv) > 2 else "auto"
path = CI.to_dxf(src, os.getcwd())
D = CI.read(path); plans = CI.plans_of(D)
spans = []
for pl in plans:
    for ax in "xy":
        vs = sorted(v["v"] for v in pl["grids"].values() if v["axis"] == ax)
        spans += [b - a for a, b in zip(vs[:-1], vs[1:]) if b - a > 1e-6]
k = CI._scale(D["units"], spans)                     # metres per drawing unit
info = []
for i, pl in enumerate(plans):
    kind, title, lvl = CI.classify(D, pl)
    x0, y0, x1, y1 = pl["bbox"]
    ncol = sum(1 for p in D["P"] if p["closed"] and len(p["pts"]) in (4, 5) and x0 <= p["pts"][0][0] <= x1 and y0 <= p["pts"][0][1] <= y1
               and 0.12 <= (max(q[0] for q in p["pts"]) - min(q[0] for q in p["pts"])) * k <= 0.6)
    info.append((i, kind, lvl, title, ncol)); print("plan", i, kind, lvl, title, "columns~", ncol)
import collections
if not plans:   # no grid bubbles readable (labels in attributes / blocks): plan = extent of the beam-mark texts + 3 m ; units from column outline sizes
    bm = [t for t in D["T"] if re.fullmatch(r"(B\d+|BC|GB\d*)", t["t"].replace(" ", "").upper())]
    if not bm: raise SystemExit("ไม่พบแปลน (กริด) หรือเบอร์คานในไฟล์")
    sz = collections.Counter(round(max(max(q[0] for q in p["pts"]) - min(q[0] for q in p["pts"]), 1e-9), 3) for p in D["P"] if p["closed"] and len(p["pts"]) in (4, 5))
    common = [v for v, _ in sz.most_common(8)]
    k = next((f for f in (0.001, 0.01, 1.0) if any(0.12 <= v * f <= 0.45 for v in common)), k)
    m = 3.0 / k
    plans = [dict(grids={}, bbox=[min(t["x"] for t in bm) - m, min(t["y"] for t in bm) - m, max(t["x"] for t in bm) + m, max(t["y"] for t in bm) + m], r=0)]
    info = [(0, "structure", 1, "(beam-mark extent)", 0)]; print("no grid bubbles: using beam-mark extent, units->m", k)
def _marks_in(pl):                                  # beam marks (B1, GB2, RB1 …) and ground-slab tags inside a plan
    x0_, y0_, x1_, y1_ = pl["bbox"]; tx = [t["t"].replace(" ", "").upper() for t in D["T"] if x0_ <= t["x"] <= x1_ and y0_ <= t["y"] <= y1_]
    return sum(1 for s in tx if re.fullmatch(r"(G?B\d+[A-Z]?|BC|RB\d*|SB\d*)", s)), sum(1 for s in tx if re.fullmatch(r"GS\d*|GB\d*", s))
if pick == "auto":
    st = [t for t in info if t[1] == "structure" and t[2] == 1]
    if not st:                                       # untitled plans: the one with beam marks (a ground-slab / ground-beam tag first), not an architectural plan
        cand = [(t, _marks_in(plans[t[0]])) for t in info if t[1] not in ("architecture", "roof", "foundation")]
        cand = [c for c in cand if c[1][0] >= 3]
        if cand: st = [max(cand, key=lambda c: (c[1][1] > 0, c[1][0]))[0]]; print("ไม่มีชื่อแปลนโครงสร้าง: เลือกแปลนที่มีเบอร์คาน", st[0][0])
    pi = (st[0] if st else max(info, key=lambda t: t[4]))[0]
else: pi = int(pick)
x0, y0, x1, y1 = plans[pi]["bbox"]; print("using plan", pi, info[pi][3])
json.dump(dict(bbox=[float(v) for v in plans[pi]["bbox"]], k=k, title=info[pi][3]), open("dxf_plan.json", "w"), ensure_ascii=False)      # drawing → model transform (levels_walls.py underlays / walls)
S = 100.0                                            # pseudo page units per metre
T = lambda x, y: ((x - x0) * k * S, (y1 - y) * k * S)  # page: x right, y down
inb = lambda x, y: x0 <= x <= x1 and y0 <= y <= y1
segs, rects = [], []
def addseg(a, b):
    if not (inb(*a) or inb(*b)): return
    p, q = T(*a), T(*b); segs.append((round(p[0], 3), round(p[1], 3), round(q[0], 3), round(q[1], 3), 0.375, None, None, None))
for l in D["L"]: addseg(l["a"], l["b"])
for p in D["P"]:
    pts = p["pts"]
    if p["closed"] and len(pts) in (4, 5):
        xs = [q[0] for q in pts[:4]]; ys = [q[1] for q in pts[:4]]
        axis_al = all(abs(pts[i][0] - pts[(i + 1) % 4][0]) < 1e-6 or abs(pts[i][1] - pts[(i + 1) % 4][1]) < 1e-6 for i in range(4))
        if axis_al and inb(sum(xs) / 4, sum(ys) / 4):
            a, b = T(min(xs), max(ys)), T(max(xs), min(ys)); rects.append((a[0], a[1], b[0], b[1], None, None)); continue
    for i in range(len(pts) - 1 + (1 if p["closed"] else 0)): addseg(pts[i], pts[(i + 1) % len(pts)])
for h in D["H"]:                                     # filled column symbols
    if inb((h["x0"] + h["x1"]) / 2, (h["y0"] + h["y1"]) / 2):
        a, b = T(h["x0"], h["y1"]), T(h["x1"], h["y0"]); rects.append((a[0], a[1], b[0], b[1], None, None))
if os.environ.get("RC_INJECT_COLS"):                # columns of another level put in by levels_import (plan drawn without column symbols): 0.25 m squares
    for cx_, cy_ in json.loads(os.environ["RC_INJECT_COLS"]):
        hw_ = 0.125 / k
        if inb(cx_, cy_): a, b = T(cx_ - hw_, cy_ + hw_), T(cx_ + hw_, cy_ - hw_); rects.append((a[0], a[1], b[0], b[1], None, None))
json.dump(dict(segs=segs, rects=rects), open("vec.json", "w"))
# slab label circles: a circle with PS / S1 / S2 / GS … text inside -> fixed 0.328 m "paper" size so panels.py accepts it
circ = []
for c in D["C"]:
    if not inb(c["x"], c["y"]): continue
    t = [t["t"] for t in D["T"] if math.hypot(t["x"] - c["x"], t["y"] - c["y"]) < c["r"] * 1.6 and re.fullmatch(r"(PS|S\d+|GS|CS|RS)\d*", t["t"].replace(" ", ""), re.I)]
    if t:
        px, py = T(c["x"], c["y"]); circ.append((px, py, round(0.328 * S, 1), 0.1 if t[0].upper().startswith("GS") else (0.72 if t[0].upper().startswith(("S", "RS")) else 0.375)))      # RS = cast-in-place roof deck slab
json.dump(circ, open("circ_all.json", "w"))
# beam marks straight from the drawing text (no OCR) ; TOF levels for slab tops
marks = []
tof = []
for t in D["T"]:
    if not inb(t["x"], t["y"]): continue
    s = t["t"].replace(" ", "").upper()
    if re.fullmatch(r"(B\d+|BC|GB\d*|RB\d*)", s): px, py = T(t["x"], t["y"]); marks.append(dict(t=s, px=px, py=py))
    m = re.search(r"TOF\s*\+\s*([0-9.]+)", t["t"], re.I)
    if m: tof.append(float(m.group(1)))
json.dump(marks, open("marks_page.json", "w"))
W = max([max(s[0], s[2]) for s in segs] + [1]) ; H = max([max(s[1], s[3]) for s in segs] + [1])
kk = 110 / 72
im = Image.new("RGB", (int(W * kk) + 40, int(H * kk) + 40), "white"); d = ImageDraw.Draw(im)
for s in segs: d.line([(s[0] * kk, s[1] * kk), (s[2] * kk, s[3] * kk)], fill=(90, 90, 90), width=1)
for r in rects: d.rectangle([r[0] * kk, r[1] * kk, r[2] * kk, r[3] * kk], outline=(0, 0, 0))
im.save("pg-1.png")
# grids of the chosen plan (page units ; grids.py turns them into model coordinates once cols.py has fixed the origin)
gr = []
for lab, g in plans[pi]["grids"].items():
    if g["axis"] == "x": gr.append(dict(axis="X", lab=lab, p=T(g["v"], y0)[0]))
    else: gr.append(dict(axis="Y", lab=lab, p=T(x0, g["v"])[1]))
if plans[pi].get("auto"): gr = []; print("no grid bubbles: grids = column lines (auto)")      # grids.py: auto_grids() from cols.json
json.dump(gr, open("grids_raw.json", "w"), ensure_ascii=False)
# sheets = every plan found in the file (+ plan titles anywhere: a roof plan drawn without grid bubbles still counts)
KMAP = dict(structure="struct_f1", foundation="foundation", roof="roof", architecture="arch", unknown="other")
NAME = dict(struct_f1="แปลนโครงสร้างชั้น 1", foundation="แปลนฐานราก", roof="แปลนอเส/โครงหลังคา", struct_upper="แปลนโครงสร้างชั้นบน", arch="แปลนสถาปัตย์", other="ไม่ทราบประเภท")
sh = []
for i, kind, lvl, title, ncol in info:
    kk = KMAP.get(kind, "other")
    if kk == "struct_f1" and lvl and lvl > 1: kk = "struct_upper"
    sh.append(dict(page=i + 1, kind=kk, name=NAME[kk], code="plan %d" % i, title=("" if title.startswith("(") else title[:60]), used=(i == pi), guess=False, also=[]))
if not any(s_["kind"] == "roof" for s_ in sh):
    for t in D["T"]:
        if re.search(r"หลังคา|อเส|ROOF", t["t"], re.I) and re.search(r"แปลน|ผัง|PLAN", t["t"], re.I):
            sh.append(dict(page=len(sh) + 1, kind="roof", name=NAME["roof"], code="text", title=t["t"][:60], used=False, guess=True, also=[])); break
json.dump(sh, open("sheets.json", "w"), ensure_ascii=False, indent=1)
json.dump(dict(pdf=None, S=S, tof=tof, source=os.path.basename(src), plan=info[pi][3]), open("pcfg.json", "w"), ensure_ascii=False)
print("segments", len(segs), "rects", len(rects), "slab circles", len(circ), "beam marks", len(marks), "units->m", k)
