"""After assemble.py (structural PDF plan): the drawing under the 2D plan review, and the roof sheet laid on it.
   python3 struct_post.py <source pdf> <plan page>   (in the work folder: pcfg.json, project.json, sheets.json)
   project.json gets underlay {x0, y0, w, h, ppm, png} (grey, 50 px/m), underlay_roof (the roof sheet, same frame) and plan_review = True"""
import base64, json, os, sys
import numpy as np
import pymupdf as fitz
from PIL import Image
PPM = 50.0
src, page = sys.argv[1], int(sys.argv[2])
C = json.load(open("pcfg.json")); S, X0, Y0 = C["S"], C.get("X0", 0.0), C.get("Y0", 0.0)
P = json.load(open("project.json"))
# a column symbol in the legend / notes is read as a column: drop columns far outside the grids that no beam stands on
G = P.get("grids") or {}; gx = list((G.get("X") or {}).values()); gy = list((G.get("Y") or {}).values())
if gx and gy:
    used = {s_[0] for L in P["lines"] for s_ in L.get("sups", [])}
    far = [c for c, (x, y) in P["cols"].items() if c not in used and (x < min(gx) - 1.5 or x > max(gx) + 1.5 or y < min(gy) - 1.5 or y > max(gy) + 1.5)]
    for c in far:
        x, y = P["cols"].pop(c); (P.get("col_grid") or {}).pop(c, None)
        P.setdefault("import_notes", []).append(dict(kind="fix", t="ตัดเสา %s ที่ (%.2f, %.2f) — อยู่นอกแนวกริดและไม่มีคานวางบน (น่าจะเป็นสัญลักษณ์ในหมายเหตุของแบบ)" % (c, x, y)))
        print("dropped column", c, x, y)
xs = [c[0] for c in P["cols"].values()] + [v for L in P["lines"] for v in ((L["a"], L["b"]) if L["orient"] == "x" else (L["fixed"],))]
ys = [c[1] for c in P["cols"].values()] + [v for L in P["lines"] for v in ((L["a"], L["b"]) if L["orient"] == "y" else (L["fixed"],))]
ux0, ux1, uy0, uy1 = min(xs) - 2.0, max(xs) + 2.0, min(ys) - 2.0, max(ys) + 2.0
D = fitz.open(src)

def grab(pg, dx=0.0, dy=0.0, name="ul.png"):
    """the sheet around the building (page points shifted by dx, dy) → grey image, model frame"""
    r = fitz.Rect(X0 + ux0 * S + dx, Y0 + uy0 * S + dy, X0 + ux1 * S + dx, Y0 + uy1 * S + dy)
    pm = D[pg - 1].get_pixmap(clip=r, matrix=fitz.Matrix(PPM / S, PPM / S), colorspace=fitz.csGRAY); pm.save(name)
    return name

def pack(f):
    im = Image.open(f); return dict(x0=round(ux0, 3), y0=round(uy0, 3), w=im.width, h=im.height, ppm=PPM, png=base64.b64encode(open(f, "rb").read()).decode())

P["underlay"] = pack(grab(page, name="underlay.png"))
# roof sheet: same sheet template → same place on the page ; refine by phase correlation of the two drawings (grid bubbles and lines line up)
try:
    sh = json.load(open("sheets.json")) if os.path.exists("sheets.json") else []
    rp = [s_["page"] for s_ in sh if s_.get("kind") == "roof" and s_["page"] != page]
    if rp:
        a = 255.0 - np.asarray(Image.open(grab(page, name="ul_a.png")), float); b = 255.0 - np.asarray(Image.open(grab(rp[0], name="ul_b.png")), float)
        h, w = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1]); a, b = a[:h, :w], b[:h, :w]
        F = np.fft.fft2(a) * np.conj(np.fft.fft2(b)); R = np.fft.ifft2(F / (np.abs(F) + 1e-9)).real
        iy, ix = np.unravel_index(np.argmax(R), R.shape); peak = R[iy, ix] / (np.abs(R).mean() * R.size ** 0.5 + 1e-12)
        sy, sx = (iy if iy <= h // 2 else iy - h), (ix if ix <= w // 2 else ix - w)          # b shifted by (sx, sy) px lies on a
        if abs(sx) > w * 0.3 or abs(sy) > h * 0.3 or R[iy, ix] < 0.02: sx = sy = 0
        P["underlay_roof"] = pack(grab(rp[0], -sx / PPM * S, -sy / PPM * S, name="underlay_roof.png"))
        print("roof sheet page %d on the plan: shift %+d, %+d px (peak %.3f)" % (rp[0], sx, sy, R[iy, ix]))
except Exception as e: print("roof underlay:", e)
P["plan_review"] = True
json.dump(P, open("project.json", "w"), ensure_ascii=False)
print("underlay %dx%d px" % (P["underlay"]["w"], P["underlay"]["h"]))
