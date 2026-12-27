# -*- coding: utf-8 -*-
"""CAD import (item 1): read structural / architectural plans from DXF (DWG is converted to DXF with LibreDWG's
dwg2dxf first) and take off what the skill needs to set up a project:
  * plans on the sheet(s): each plan = one grid system (grid bubbles: circle + 1–3 char label) + its title text
    -> kind: foundation / structure floor N / roof structure / architecture floor N
  * grids (label, axis, coordinate in metres, measured from the first grid of the plan)
  * columns (small closed outlines / filled hatches / blocks), their grid name (A1 …), size and mark text (C1, C2 …)
  * footings (larger outlines in foundation plans) with marks (F1 …) and piles (small circles inside)
  * beam marks (B1, RB2, GB1 …) and their positions, slab marks (S1, PS, GS …)
  * walls in architectural plans: parallel line pairs 0.08–0.25 m apart -> thickness class 10 / 20 cm and length
  * COLUMN CONTINUITY: each column position is followed from the foundation plan up through the floor / roof plans;
    the column stops at the highest plan where it still appears (and a filled vs hollow symbol is reported).
Units: $INSUNITS (4 = mm, 6 = m) or guessed from the grid spacing.  Output: cad_takeoff.json + one preview PNG per plan.
Usage: python3 cad_import.py out_dir file1.dxf [file2.dwg ...]"""
import sys, os, re, json, math, subprocess, shutil, collections
import ezdxf
from ezdxf import bbox as _bbox

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import rcenv
DWG2DXF = rcenv.tool("dwg2dxf") or "/home/claude/build/inst/bin/dwg2dxf"
KIND_RX = [("foundation", r"ฐานราก|FOUNDATION|FOOTING|PILE"),
           ("roof", r"หลังคา|ROOF"),
           ("structure", r"โครงสร้าง|STRUCTUR|FRAMING|คาน|BEAM"),
           ("architecture", r"สถาปัตย|ผังพื้น|แปลนพื้น|FLOOR\s*PLAN|ARCH|แปลนชั้น")]
LEVEL_RX = r"ชั้น\s*(\d+)|(\d+)\s*(?:ST|ND|RD|TH)\s*FLOOR|FLOOR\s*(\d+)|LEVEL\s*(\d+)"

def to_dxf(path, work):
    if path.lower().endswith(".dxf"): return path
    if not os.path.exists(DWG2DXF): raise RuntimeError("ไม่มีตัวแปลง DWG (LibreDWG) ในเครื่องทำงาน — ให้บันทึกเป็น DXF จาก AutoCAD แล้วส่งใหม่")
    out = os.path.join(work, os.path.splitext(os.path.basename(path))[0] + ".dxf")
    env = dict(os.environ, LD_LIBRARY_PATH=os.path.join(os.path.dirname(os.path.dirname(DWG2DXF)), "lib") + ":" + os.environ.get("LD_LIBRARY_PATH", ""))
    r = subprocess.run([DWG2DXF, "-y", "-o", out, path], capture_output=True, text=True, timeout=300, env=env)
    if not os.path.exists(out): raise RuntimeError("แปลง DWG ไม่สำเร็จ: " + (r.stderr or r.stdout)[-300:])
    _fix_dxf_pairs(out)
    return out

def _fix_dxf_pairs(path):
    """dwg2dxf may wrap a long (Thai) text value onto the next line, even inside a UTF-8 character: a line where a group code is expected
    that is not an integer belongs to the previous value — join it back (bytes, no separator) so the code/value pairs line up again"""
    raw = open(path, "rb").read(); nl = b"\r\n" if raw.count(b"\r\n") * 2 > raw.count(b"\n") else b"\n"
    L = raw.split(nl); out = []; i = 0; fixed = 0
    while i < len(L):
        code = L[i]
        if not code.strip().lstrip(b"-").isdigit() and out:
            out[-1] += code; fixed += 1; i += 1; continue
        out.append(code)
        if i + 1 < len(L): out.append(L[i + 1])
        i += 2
    if fixed: open(path, "wb").write(nl.join(out))
    return fixed

def _txt(e):
    t = e.dxf.text if e.dxftype() == "TEXT" else e.plain_text()
    return re.sub(r"\s+", " ", t or "").strip()

def _explode(msp, depth=3):
    """model-space entities with block references exploded (keeps the INSERT name on children)"""
    out = []
    def walk(ents, d, blk):
        for e in ents:
            if e.dxftype() == "INSERT":
                for a_ in getattr(e, "attribs", []) or []:        # block attributes (grid bubble labels, marks) as plain texts
                    out.append((a_, e.dxf.name))
            if e.dxftype() == "INSERT" and d > 0:
                try: walk(e.virtual_entities(), d - 1, e.dxf.name)
                except Exception: pass
            else: out.append((e, blk))
    walk(msp, depth, None)
    return out

def read(path):
    try: doc = ezdxf.readfile(path)
    except Exception:                                  # DXF from dwg2dxf with broken Thai text bytes: tolerant reader
        from ezdxf import recover as _rc
        doc, _aud = _rc.readfile(path)
    msp = doc.modelspace()
    ents = _explode(msp)
    units = doc.header.get("$INSUNITS", 0)
    T, C, L, P, H = [], [], [], [], []
    for e, blk in ents:
        k = e.dxftype()
        try:
            if k in ("TEXT", "MTEXT", "ATTRIB"):
                p = e.dxf.insert; s = _txt(e) if k != "ATTRIB" else re.sub(r"\s+", " ", e.dxf.text or "").strip()
                if s: T.append(dict(t=s, x=p.x, y=p.y, h=getattr(e.dxf, "height", 0) or getattr(e.dxf, "char_height", 0) or 0, layer=e.dxf.layer, blk=blk))
            elif k == "CIRCLE":
                C.append(dict(x=e.dxf.center.x, y=e.dxf.center.y, r=e.dxf.radius, layer=e.dxf.layer))
            elif k == "LINE":
                a, b = e.dxf.start, e.dxf.end; L.append(dict(a=(a.x, a.y), b=(b.x, b.y), layer=e.dxf.layer, lt=e.dxf.get("linetype", ""), blk=blk))
            elif k in ("LWPOLYLINE", "POLYLINE"):
                pts = [(v[0], v[1]) for v in (e.get_points("xy") if k == "LWPOLYLINE" else [(v.dxf.location.x, v.dxf.location.y) for v in e.vertices])]
                closed = e.closed if k == "LWPOLYLINE" else e.is_closed
                if len(pts) >= 2: P.append(dict(pts=pts, closed=closed or (len(pts) > 3 and math.dist(pts[0], pts[-1]) < 1e-6), layer=e.dxf.layer, blk=blk))
                if not closed:                         # open polylines also count as lines (grid lines drawn as 2-point polylines)
                    for p_, q_ in zip(pts[:-1], pts[1:]): L.append(dict(a=p_, b=q_, layer=e.dxf.layer, lt=e.dxf.get("linetype", ""), poly=True, blk=blk))
            elif k == "HATCH":
                bb = _bbox.extents([e]);
                if bb.has_data: H.append(dict(x0=bb.extmin.x, y0=bb.extmin.y, x1=bb.extmax.x, y1=bb.extmax.y, layer=e.dxf.layer, solid=bool(e.dxf.solid_fill)))
        except Exception:
            continue
    return dict(units=units, T=T, C=C, L=L, P=P, H=H, layers=sorted(set(l.dxf.name for l in doc.layers)))

def _scale(units, spans):
    """metres per drawing unit: $INSUNITS, unless the grid spacing it gives is not a building grid (median 0.8–25 m) — a drawing in metres saved
    with INSUNITS = mm (or the reverse) then follows the spacing guess"""
    big = sorted(spans)[len(spans) // 2] if spans else None
    guess = (0.001 if big > 200 else (0.01 if big > 20 else 1.0)) if big else 1.0
    k = {4: 0.001, 5: 0.01, 6: 1.0}.get(units)
    if k is None: return guess
    if big and not (0.8 <= big * k <= 25.0):
        print("หน่วยในไฟล์ (INSUNITS=%s) ให้ระยะกริด %.3f ม. — ไม่ใช่ระยะกริดอาคาร: ใช้หน่วยจากระยะกริดแทน (%g ม./หน่วย)" % (units, big * k, guess)); return guess
    return k

def bubbles(D):
    """grid bubbles = circle with a short label (A..Z, 1..99, A' , 1a) at its centre"""
    out = []
    circ = list(D["C"])
    for p in D["P"]:                                   # bubbles drawn as closed polygons (hexagon / many-sided circle / block outline)
        if not p["closed"] or not (6 <= len(p["pts"]) <= 72): continue
        xs = [q[0] for q in p["pts"]]; ys = [q[1] for q in p["pts"]]; w, h = max(xs) - min(xs), max(ys) - min(ys)
        if w > 0 and abs(w - h) <= 0.08 * w: circ.append(dict(x=(max(xs) + min(xs)) / 2, y=(max(ys) + min(ys)) / 2, r=(w + h) / 4, layer=p["layer"]))
    for c in circ:
        best = None
        for t in D["T"]:
            if len(t["t"]) <= 3 and re.fullmatch(r"[A-Za-z]{1,2}'?|\d{1,2}[a-z']?", t["t"]) and not re.fullmatch(r"GS|PS|RS|FS|BC|SB|RB|GB|CB|TB|S|P", t["t"], re.I):
                d = math.hypot(t["x"] - c["x"], t["y"] - c["y"])
                if d < c["r"] * 1.3 and (best is None or d < best[0]): best = (d, t)
        if best: out.append(dict(x=c["x"], y=c["y"], r=c["r"], label=best[1]["t"]))
    # keep the dominant bubble radius (drop rebar dots / piles that happen to hold text)
    if not out: return []
    rs = collections.Counter(round(b["r"], 2) for b in out).most_common(1)[0][0]       # 2 decimals: r 0.34 would round to 0.3 and fail its own 6 % band
    return [b for b in out if abs(b["r"] - rs) <= 0.06 * rs]

def plans_from_columns(D):
    """fallback when no grid bubble can be read: plans = clusters of column outlines (closed rectangles 0.12–0.80 m) ;
    grids = column lines holding ≥ 2 columns, X numbered 1.., Y lettered A.. (auto = True, reported to the user)"""
    rs = []
    for p in D["P"]:
        if not p["closed"] or len(p["pts"]) not in (4, 5): continue
        xs = [q[0] for q in p["pts"][:4]]; ys = [q[1] for q in p["pts"][:4]]; w, h = max(xs) - min(xs), max(ys) - min(ys)
        if w > 0 and h > 0 and max(w, h) / min(w, h) <= 3: rs.append(((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, w, h))
    if not rs: return []
    k = {4: 0.001, 5: 0.01, 6: 1.0}.get(D.get("units"))
    if k is None:                                      # unknown units: the scale that makes the most outlines column-sized
        k = max((0.001, 0.01, 1.0), key=lambda f: sum(1 for r_ in rs if 0.12 <= r_[2] * f <= 0.8 and 0.12 <= r_[3] * f <= 0.8))
    cs = []
    for r_ in rs:
        if 0.12 <= r_[2] * k <= 0.8 and 0.12 <= r_[3] * k <= 0.8 and not any(abs(r_[0] - q[0]) * k < 0.05 and abs(r_[1] - q[1]) * k < 0.05 for q in cs): cs.append(r_)
    if len(cs) < 4: return []
    lim = 8.5 / k; n = len(cs); par = list(range(n))
    def f(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    order = sorted(range(n), key=lambda i: cs[i][0])
    for a_ in range(n):                                # sweep along x: join columns within 8.5 m (one plan) ; plans on a sheet sit further apart
        i = order[a_]
        for b_ in range(a_ + 1, n):
            j = order[b_]
            if cs[j][0] - cs[i][0] > lim: break
            if abs(cs[j][1] - cs[i][1]) <= lim and math.hypot(cs[j][0] - cs[i][0], cs[j][1] - cs[i][1]) <= lim: par[f(i)] = f(j)
    comp = collections.defaultdict(list)
    for i in range(n): comp[f(i)].append(cs[i])
    out = []
    for g in comp.values():
        if len(g) < 4: continue
        grids = {}
        for ax, i_ in (("x", 0), ("y", 1)):
            vs = sorted(q[i_] for q in g); cl = []
            for v in vs:
                if cl and (v - cl[-1][-1]) * k <= 0.10: cl[-1].append(v)
                else: cl.append([v])
            cl = [sum(c_) / len(c_) for c_ in cl if len(c_) >= 2]
            for j, v in enumerate(cl): grids[str(j + 1) if ax == "x" else (chr(65 + j) if j < 26 else "A" + chr(65 + j - 26))] = dict(axis=ax, v=v)
        if not any(v["axis"] == "x" for v in grids.values()) or not any(v["axis"] == "y" for v in grids.values()): continue
        m = 2.5 / k; xs = [q[0] for q in g]; ys = [q[1] for q in g]
        out.append(dict(grids=grids, bbox=[min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m], r=0.5 / k, auto=True))
    out.sort(key=lambda p: (-p["bbox"][3], p["bbox"][0]))
    return out

def plans_of(D):
    """plans = connected groups of crossing grid lines ; a grid line is a long LINE that ends at a grid bubble
    (no readable bubble → plans_from_columns)"""
    if os.environ.get("RC_IMPORT_NOGRID"): return plans_from_columns(D)      # forced (regression test of the fallback / drawings with wrong bubbles)
    B = bubbles(D)
    if not B: return plans_from_columns(D)
    r = B[0]["r"]
    G = []                                  # (label, axis, coord, lo, hi)
    for bb in B:
        best = None
        for l in D["L"]:
            for p, q in ((l["a"], l["b"]), (l["b"], l["a"])):
                d = math.hypot(p[0] - bb["x"], p[1] - bb["y"])
                L_ = math.dist(p, q)
                if L_ <= 6 * r or d >= 10.0 * r: continue
                ux, uy = (p[0] - q[0]) / L_, (p[1] - q[1]) / L_; perp = abs((bb["x"] - p[0]) * uy - (bb["y"] - p[1]) * ux)
                if d >= 4.5 * r and (perp >= 0.3 * r or math.dist(q, (bb["x"], bb["y"])) <= d): continue      # far end: only a line on the bubble's axis, running away from it
                if (d < 1.8 * r or perp < 0.6 * r) and (best is None or d < best[0]): best = (d, p, q)      # grid lines may stop short of the bubble (gap, up to ~10 r)
        if best:
            _, p, q = best; vert = abs(q[0] - p[0]) < abs(q[1] - p[1])
            ax = "x" if vert else "y"; co = (p[0] + q[0]) / 2 if vert else (p[1] + q[1]) / 2
            lo, hi = sorted((p[1], q[1]) if vert else (p[0], q[0]))
        else:   # bubble without a drawn grid line: short virtual line towards the plan (decided later)
            continue
        hit = [g for g in G if g[0] == bb["label"] and g[1] == ax and abs(g[2] - co) < r and lo <= g[4] + 2 * r and hi >= g[3] - 2 * r]
        if hit: g = hit[0]; g[3] = min(g[3], lo); g[4] = max(g[4], hi)
        else: G.append([bb["label"], ax, co, lo, hi])
    if not G: return plans_from_columns(D)
    par = list(range(len(G)))
    def f(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    for i, gi in enumerate(G):
        for j, gj in enumerate(G):
            if j <= i or gi[1] == gj[1]: continue
            v, h = (gi, gj) if gi[1] == "x" else (gj, gi)
            if h[3] - 2 * r <= v[2] <= h[4] + 2 * r and v[3] - 2 * r <= h[2] <= v[4] + 2 * r: par[f(i)] = f(j)
    comp = collections.defaultdict(list)
    for i, g in enumerate(G): comp[f(i)].append(g)
    out = []
    for gs in comp.values():
        if len(gs) < 2: continue
        grids = {}
        for lab, ax, co, lo, hi in gs: grids[lab] = dict(axis=ax, v=co)
        xs = [g[2] for g in gs if g[1] == "x"] + [v for g in gs if g[1] == "y" for v in (g[3], g[4])]
        ys = [g[2] for g in gs if g[1] == "y"] + [v for g in gs if g[1] == "x" for v in (g[3], g[4])]
        out.append(dict(grids=grids, bbox=[min(xs) - 3 * r, min(ys) - 3 * r, max(xs) + 3 * r, max(ys) + 3 * r], r=r))
    out.sort(key=lambda p: (-p["bbox"][3], p["bbox"][0]))
    return out

def classify(D, pl):
    x0, y0, x1, y1 = pl["bbox"]; W = x1 - x0; Hh = y1 - y0
    cands = []
    for t in D["T"]:
        if not (x0 - 0.2 * W <= t["x"] <= x1 + 0.4 * W and y0 - 0.35 * Hh <= t["y"] <= y1 + 0.15 * Hh): continue      # titles may sit right of the plan's foot
        for kind, rx in KIND_RX:
            if re.search(rx, t["t"], re.I) and re.search(r"แปลน|ผัง|PLAN", t["t"], re.I):
                dist = 0 if y0 <= t["y"] <= y1 and x0 <= t["x"] <= x1 else min(abs(t["y"] - y0), abs(t["y"] - y1)) + max(0.0, t["x"] - x1, x0 - t["x"])
                cands.append((dist, -t["h"], kind, t["t"])); break
    if not cands and pl.get("auto"):                   # auto plan (columns only, tight box): the title sits further below / beside it
        for t in D["T"]:
            if not (x0 - 0.5 * W <= t["x"] <= x1 + 0.5 * W and y0 - 1.6 * Hh <= t["y"] <= y0): continue
            for kind, rx in KIND_RX:
                if re.search(rx, t["t"], re.I) and re.search(r"แปลน|ผัง|PLAN", t["t"], re.I): cands.append((y0 - t["y"], -t["h"], kind, t["t"])); break
    if not cands: return "unknown", "", 1
    cands.sort(); kind, title = cands[0][2], cands[0][3]
    m = re.search(LEVEL_RX, title, re.I); lvl = int(next(g for g in m.groups() if g)) if m else 1
    return kind, title, lvl

def grid_name(gx, gy, x, y, tol):
    nx = min(gx, key=lambda k: abs(gx[k] - x)) if gx else None; ny = min(gy, key=lambda k: abs(gy[k] - y)) if gy else None
    if nx is not None and ny is not None and abs(gx[nx] - x) <= tol and abs(gy[ny] - y) <= tol:
        a, b = (nx, ny) if not nx.isdigit() else (ny, nx)
        return "%s%s" % (a, b)
    return None

def takeoff(path, outdir, idx=0):
    D = read(path)
    plans = plans_of(D)
    spans = []
    for pl in plans:
        for ax in "xy":
            vs = sorted(v["v"] for v in pl["grids"].values() if v["axis"] == ax)
            spans += [b - a for a, b in zip(vs[:-1], vs[1:]) if b - a > 1e-6]
    k = _scale(D["units"], spans)
    res = []
    for n, pl in enumerate(plans):
        kind, title, lvl = classify(D, pl)
        x0, y0, x1, y1 = pl["bbox"]
        gx = {lab: v["v"] for lab, v in pl["grids"].items() if v["axis"] == "x"}
        gy = {lab: v["v"] for lab, v in pl["grids"].items() if v["axis"] == "y"}
        ox = min(gx.values()) if gx else x0; oy = min(gy.values()) if gy else y0
        inb = lambda x, y: x0 <= x <= x1 and y0 <= y <= y1
        # columns: closed 4-vertex outlines 0.12–0.80 m ; footings 0.5–4 m in foundation plans
        cols, ftgs = [], []
        for p in D["P"]:
            if not p["closed"] or len(p["pts"]) not in (4, 5): continue
            xs = [q[0] for q in p["pts"]]; ys = [q[1] for q in p["pts"]]
            w, h = (max(xs) - min(xs)) * k, (max(ys) - min(ys)) * k; cx, cy = sum(xs[:4]) / 4, sum(ys[:4]) / 4
            if not inb(cx, cy): continue
            if 0.12 <= w <= 0.80 and 0.12 <= h <= 0.80 and max(w, h) / min(w, h) <= 3: cols.append(dict(x=cx, y=cy, b=w, h=h, layer=p["layer"]))
            elif kind == "foundation" and 0.5 <= w <= 4.5 and 0.5 <= h <= 4.5: ftgs.append(dict(x=cx, y=cy, B=w, L=h, layer=p["layer"]))
        # de-duplicate (outline drawn twice, hatch boundary …)
        def dedup(lst, tol):
            out = []
            for c in lst:
                if not any(abs(c["x"] - q["x"]) < tol and abs(c["y"] - q["y"]) < tol for q in out): out.append(c)
            return out
        cols = dedup(cols, 0.05 / k); ftgs = dedup(ftgs, 0.10 / k)
        if ftgs:   # inside a footing the larger square is the footing, the smaller the pedestal
            cols = [c for c in cols if not any(abs(c["x"] - f["x"]) < f["B"] / 2 / k and abs(c["y"] - f["y"]) < f["L"] / 2 / k and abs(c["b"] - f["B"]) < 1e-6 for f in ftgs)]
        for c in cols:
            c["filled"] = any(hh["x0"] - 1e-6 <= c["x"] <= hh["x1"] + 1e-6 and hh["y0"] - 1e-6 <= c["y"] <= hh["y1"] + 1e-6 and (hh["x1"] - hh["x0"]) * k < 1.0 for hh in D["H"])
        tol = 0.35 / k
        texts = [t for t in D["T"] if inb(t["x"], t["y"])]
        def mark_near(x, y, rx, lim):
            best = None
            for t in texts:
                if re.fullmatch(rx, t["t"].split("(")[0].strip(), re.I):
                    d = math.hypot(t["x"] - x, t["y"] - y)
                    if d < lim and (best is None or d < best[0]): best = (d, t["t"].split("(")[0].strip())
            return best[1] if best else ""
        for c in cols:
            c["grid"] = grid_name(gx, gy, c["x"], c["y"], tol); c["mark"] = mark_near(c["x"], c["y"], r"(C|P|TC|SC)\d+[A-Z]?", 1.2 / k)
        for f in ftgs:
            f["grid"] = grid_name(gx, gy, f["x"], f["y"], tol); f["mark"] = mark_near(f["x"], f["y"], r"F\d+[A-Z]?", max(f["B"], f["L"]) / k * 1.2)
            f["piles"] = sum(1 for cc in D["C"] if abs(cc["x"] - f["x"]) < f["B"] / 2 / k and abs(cc["y"] - f["y"]) < f["L"] / 2 / k and 0.10 <= 2 * cc["r"] * k <= 0.60)
        beams = collections.Counter(t["t"] for t in texts if re.fullmatch(r"(B|RB|GB|SB|FB|CB)\d+[A-Z]?|BC\d*", t["t"], re.I))
        slabs = collections.Counter(t["t"] for t in texts if re.fullmatch(r"(S|PS|GS|FS|RS)\d*", t["t"], re.I))
        # walls: parallel line pairs 0.08–0.25 m apart, overlapping ≥ 0.5 m (architecture plans)
        walls = collections.Counter()
        if kind == "architecture":
            ongrid = lambda l: (abs(l["a"][0] - l["b"][0]) < 1e-6 and any(abs(l["a"][0] - v) < 0.005 / k for v in gx.values())) or \
                               (abs(l["a"][1] - l["b"][1]) < 1e-6 and any(abs(l["a"][1] - v) < 0.005 / k for v in gy.values()))
            segs = [l for l in D["L"] if inb(*l["a"]) and inb(*l["b"]) and not ongrid(l)]
            hz = [l for l in segs if abs(l["a"][1] - l["b"][1]) < 1e-6 and abs(l["a"][0] - l["b"][0]) * k > 0.5]
            vt = [l for l in segs if abs(l["a"][0] - l["b"][0]) < 1e-6 and abs(l["a"][1] - l["b"][1]) * k > 0.5]
            for arr, ci, ai in ((hz, 1, 0), (vt, 0, 1)):
                arr = sorted(arr, key=lambda l: l["a"][ci]); used = set()
                for i, l in enumerate(arr):
                    for j in range(i + 1, len(arr)):
                        m_ = arr[j]; gap = (m_["a"][ci] - l["a"][ci]) * k
                        if gap > 0.26: break
                        if gap < 0.07 or j in used: continue
                        a1, b1 = sorted((l["a"][ai], l["b"][ai])); a2, b2 = sorted((m_["a"][ai], m_["b"][ai]))
                        ov = (min(b1, b2) - max(a1, a2)) * k
                        if ov > 0.5: walls["%d" % (10 if gap < 0.15 else 20)] += ov; used.add(j); break
        G = {lab: round((v - (ox if lab in gx else oy)) * k, 3) for lab, v in list(gx.items()) + list(gy.items())}
        rec = dict(file=os.path.basename(path), plan=n + 1, kind=kind, level=lvl, title=title, scale_m_per_unit=k,
                   grids_x={lab: round((v - ox) * k, 3) for lab, v in sorted(gx.items(), key=lambda z: z[1])},
                   grids_y={lab: round((v - oy) * k, 3) for lab, v in sorted(gy.items(), key=lambda z: z[1])},
                   columns=[dict(grid=c["grid"], mark=c["mark"], x=round((c["x"] - ox) * k, 3), y=round((c["y"] - oy) * k, 3), b=round(c["b"], 3), h=round(c["h"], 3), filled=c["filled"]) for c in cols],
                   footings=[dict(grid=f["grid"], mark=f["mark"], x=round((f["x"] - ox) * k, 3), y=round((f["y"] - oy) * k, 3), B=round(f["B"], 3), L=round(f["L"], 3), piles=f["piles"]) for f in ftgs],
                   beam_marks=dict(beams), slab_marks=dict(slabs), walls_m={("ผนัง %s ซม." % t): round(v, 2) for t, v in walls.items()})
        rec["_draw"] = dict(bbox=[x0, y0, x1, y1], ox=ox, oy=oy, k=k)
        res.append(rec)
        _preview(D, rec, os.path.join(outdir, "cad_plan_%d_%d.png" % (idx, n + 1)))
    return res, D["layers"]

def _preview(D, rec, fname):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    x0, y0, x1, y1 = rec["_draw"]["bbox"]; k = rec["_draw"]["k"]; ox, oy = rec["_draw"]["ox"], rec["_draw"]["oy"]
    fig, ax = plt.subplots(figsize=(7, 7 * (y1 - y0) / max(x1 - x0, 1e-6) if (x1 - x0) > 0 else 7))
    inb = lambda x, y: x0 <= x <= x1 and y0 <= y <= y1
    for l in D["L"]:
        if inb(*l["a"]) and inb(*l["b"]): ax.plot([l["a"][0], l["b"][0]], [l["a"][1], l["b"][1]], color="#bbb", lw=0.4)
    for p in D["P"]:
        if all(inb(*q) for q in p["pts"]): xs = [q[0] for q in p["pts"]] + ([p["pts"][0][0]] if p["closed"] else []); ys = [q[1] for q in p["pts"]] + ([p["pts"][0][1]] if p["closed"] else []); ax.plot(xs, ys, color="#999", lw=0.4)
    for lab, v in rec["grids_x"].items(): ax.axvline(ox + v / k, color="#2b6cb0", lw=0.6, ls="--"); ax.text(ox + v / k, y1, lab, color="#2b6cb0", ha="center", fontsize=8, weight="bold")
    for lab, v in rec["grids_y"].items(): ax.axhline(oy + v / k, color="#2b6cb0", lw=0.6, ls="--"); ax.text(x0, oy + v / k, lab, color="#2b6cb0", va="center", fontsize=8, weight="bold")
    for c in rec["columns"]:
        cx, cy = ox + c["x"] / k, oy + c["y"] / k
        ax.add_patch(plt.Rectangle((cx - c["b"] / 2 / k, cy - c["h"] / 2 / k), c["b"] / k, c["h"] / k, fc="#d7191c" if c["filled"] else "none", ec="#d7191c", lw=1.2))
        ax.text(cx, cy - 0.45 / k, (c["grid"] or "?") + (" " + c["mark"] if c["mark"] else ""), color="#d7191c", fontsize=6, ha="center", va="top")
    for f in rec["footings"]:
        cx, cy = ox + f["x"] / k, oy + f["y"] / k
        ax.add_patch(plt.Rectangle((cx - f["B"] / 2 / k, cy - f["L"] / 2 / k), f["B"] / k, f["L"] / k, fc="none", ec="#2f855a", lw=1.2))
    ax.set_title("%s — %s (%d เสา%s)" % (rec["kind"], rec["title"] or "ไม่พบชื่อแปลน", len(rec["columns"]), ", %d ฐานราก" % len(rec["footings"]) if rec["footings"] else ""), fontsize=9)
    ax.set_aspect("equal"); ax.axis("off"); fig.tight_layout(); fig.savefig(fname, dpi=110); plt.close(fig)

ORDER = {"foundation": 0, "structure": 1, "architecture": 1, "roof": 9}

def continuity(plans):
    """follow every column position up through the structural plans -> top level"""
    st = [p for p in plans if p["kind"] in ("foundation", "structure", "roof")]
    st.sort(key=lambda p: (ORDER[p["kind"]], p["level"]))
    if not st: return []
    keyname = lambda p: "ฐานราก/ตอม่อ" if p["kind"] == "foundation" else ("หลังคา" if p["kind"] == "roof" else "ชั้น %d" % p["level"])
    pos = {}
    for p in st:
        for c in p["columns"] + [dict(grid=f["grid"], x=f["x"], y=f["y"], mark=f["mark"], filled=None) for f in p["footings"]]:
            key = c["grid"] or "(%.2f,%.2f)" % (c["x"], c["y"])
            hit = None
            for kk, v in pos.items():
                if (c["grid"] and kk == c["grid"]) or (abs(v["x"] - c["x"]) < 0.30 and abs(v["y"] - c["y"]) < 0.30): hit = kk; break
            kk = hit or key
            v = pos.setdefault(kk, dict(id=kk, x=c["x"], y=c["y"], levels=[], marks=[], filled=[]))
            if keyname(p) not in v["levels"]: v["levels"].append(keyname(p))
            if c.get("mark"): v["marks"].append(c["mark"])
            if c.get("filled") is not None: v["filled"].append((keyname(p), c["filled"]))
    names = [keyname(p) for p in st]
    out = []
    for v in pos.values():
        top = max(v["levels"], key=lambda s: names.index(s))
        out.append(dict(id=v["id"], x=v["x"], y=v["y"], levels=v["levels"], top=top, marks=sorted(set(v["marks"])),
                        symbol=["%s:%s" % (a, "ทึบ" if b else "โปร่ง") for a, b in v["filled"]],
                        note=("เริ่มที่ " + v["levels"][0]) if v["levels"][0] != names[0] else ""))
    out.sort(key=lambda z: (z["y"], z["x"]))
    return out, names

def main(outdir, files):
    os.makedirs(outdir, exist_ok=True)
    allp, layers, errs = [], {}, []
    for i, f in enumerate(files):
        try:
            p = to_dxf(f, outdir); r, lay = takeoff(p, outdir, i); allp += r; layers[os.path.basename(f)] = lay
        except Exception as e:
            errs.append("%s: %s" % (os.path.basename(f), e))
    cont = continuity(allp)
    rows, names = cont if cont else ([], [])
    for p in allp: p.pop("_draw", None)
    out = dict(plans=allp, column_continuity=rows, levels=names, layers=layers, errors=errs)
    open(os.path.join(outdir, "cad_takeoff.json"), "w", encoding="utf-8", errors="replace").write(json.dumps(out, ensure_ascii=False, indent=1))     # DWG text may carry broken Thai (lone surrogates)
    return out

if __name__ == "__main__":
    o = main(sys.argv[1], sys.argv[2:])
    for p in o["plans"]:
        print("แปลน %s/%d: %s ระดับ %s '%s' กริด X %s Y %s | เสา %d ฐานราก %d | คาน %s | พื้น %s | ผนัง %s" % (
            p["file"], p["plan"], p["kind"], p["level"], p["title"], list(p["grids_x"].items()), list(p["grids_y"].items()),
            len(p["columns"]), len(p["footings"]), p["beam_marks"], p["slab_marks"], p["walls_m"]))
    for r in o["column_continuity"]: print("  เสา %-6s ระดับ %-40s → สิ้นสุด %s %s %s" % (r["id"], ", ".join(r["levels"]), r["top"], r["marks"], r["note"]))
    print("errors", o["errors"])
