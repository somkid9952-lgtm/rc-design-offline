# -*- coding: utf-8 -*-
"""After levels_import.py (6D): masonry walls from the architectural plans, and the drawing underlays for the 2D plan review.
usage: python3 levels_walls.py <drawing.dwg|.dxf> <workdir>      (workdir = the levels_import work folder with project.json and lv_<i>/)
  1. every architectural plan whose title names a level (GROUND / MEZZANINE / SECOND … / ชั้น n) is matched to that structural level ;
  2. the two plans are aligned by the grid labels they share (drawing units), then put on the level's model coordinates
     (same transform as the structural plan: dxf_import.py → cols.py origin → levels_import offset) ;
  3. walls = pairs of parallel lines 7–26 cm apart overlapping ≥ 0.5 m (10 cm / 20 cm by the gap), merged along their line ;
  4. a wall lying on a beam line of its level (same direction, within 15 cm of the beam axis) loads that beam over the overlap ;
     walls not on a beam are reported (they load the slab — the skill does not add them) ;
  5. project.json: walls [[line, a, b, "auto", "10"|"20", desc]] (weight = unit weight × the wall height that fits the storey, engine WALL_H),
     walls_src = "arch", underlays {k: {struct:{x0, y0, w, h, ppm, png}, arch:{…}}} ; import_report gets the wall summary."""
import sys, os, re, json, math, base64, io, statistics, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import cad_import as CI
from levels_import import NAME_RX, level_name

PPM = 30                                    # underlay pixels per metre


_ORD = {1: "ชั้นล่าง", 2: "ชั้น 2", 3: "ชั้น 3", 4: "ชั้น 4", 5: "ชั้น 5"}
def _to_roof(kinds, name, kk):
    """the top level is a roof: the file has an architectural roof plan and no architectural floor plan of that level"""
    return any(kind == "roof" for kind, _t, _l in kinds) and not _arch_cand(kinds, name, kk) and not name.startswith(("ชั้น", "ดาดฟ้า"))


def _arch_cand(kinds, name, kk):
    """architectural plans of a level: same storey name ; an untitled structural plan ("ระดับ k") takes the k-th storey name (ชั้นล่าง, ชั้น 2 …)"""
    c = [j for j, (kind, title, _l) in enumerate(kinds) if kind == "architecture" and title and level_name(title, 0) == name]
    if not c and name.startswith("ระดับ ") and kk in _ORD:
        c = [j for j, (kind, title, _l) in enumerate(kinds) if kind == "architecture" and title and level_name(title, 0) == _ORD[kk]]
    return c


def _xf(bbox, k, pc, dxy):
    """drawing (X, Y) of a structural plan → base model coordinates (x right, y down the sheet) — as dxf_import.py / cols.py / levels_import"""
    bx0, by0, bx1, by1 = bbox; S = pc.get("S", 100.0); X0, Y0 = pc.get("X0", 0.0), pc.get("Y0", 0.0); dx, dy = dxy
    return lambda X, Y: ((X - bx0) * k - X0 / S + dx, (by1 - Y) * k - Y0 / S + dy)


def walls_of(D, bbox, k):
    """wall centre lines in drawing units: (orient, centre, a, b, t_cm)"""
    x0, y0, x1, y1 = bbox; inb = lambda p: x0 <= p[0] <= x1 and y0 <= p[1] <= y1
    segs = [l for l in D["L"] if inb(l["a"]) and inb(l["b"])]
    hz = [(min(l["a"][0], l["b"][0]), max(l["a"][0], l["b"][0]), (l["a"][1] + l["b"][1]) / 2) for l in segs if abs(l["a"][1] - l["b"][1]) * k < 0.005 and abs(l["a"][0] - l["b"][0]) * k > 0.5]
    vt = [(min(l["a"][1], l["b"][1]), max(l["a"][1], l["b"][1]), (l["a"][0] + l["b"][0]) / 2) for l in segs if abs(l["a"][0] - l["b"][0]) * k < 0.005 and abs(l["a"][1] - l["b"][1]) * k > 0.5]
    out = []
    for arr, o in ((hz, "x"), (vt, "y")):
        arr = sorted(arr, key=lambda s: s[2]); used = set()
        for i, (a1, b1, c1) in enumerate(arr):
            for j in range(i + 1, len(arr)):
                a2, b2, c2 = arr[j]; gap = (c2 - c1) * k
                if gap > 0.26: break
                if gap < 0.07 or j in used: continue
                ov0, ov1 = max(a1, a2), min(b1, b2)
                if (ov1 - ov0) * k > 0.5: out.append((o, (c1 + c2) / 2, ov0, ov1, 10 if gap < 0.15 else 20)); used.add(j); break
    # walls drawn as thin closed rectangles (polyline outlines or hatches) 7–26 cm × ≥ 0.5 m
    rects = [(min(q[0] for q in p["pts"][:4]), min(q[1] for q in p["pts"][:4]), max(q[0] for q in p["pts"][:4]), max(q[1] for q in p["pts"][:4]))
             for p in D["P"] if p["closed"] and len(p["pts"]) in (4, 5) and inb(p["pts"][0])]
    rects += [(h["x0"], h["y0"], h["x1"], h["y1"]) for h in D["H"] if inb((h["x0"], h["y0"]))]
    seen = set()
    for rx0, ry0, rx1, ry1 in rects:
        w, h = (rx1 - rx0) * k, (ry1 - ry0) * k; key = (round(rx0, 2), round(ry0, 2), round(rx1, 2), round(ry1, 2))
        if key in seen: continue
        seen.add(key)
        if 0.07 <= h <= 0.26 and w >= 0.5: out.append(("x", (ry0 + ry1) / 2, rx0, rx1, 10 if h < 0.15 else 20))
        elif 0.07 <= w <= 0.26 and h >= 0.5: out.append(("y", (rx0 + rx1) / 2, ry0, ry1, 10 if w < 0.15 else 20))
    return out


def _underlay(D, bbox, xf, path):
    """grey line drawing of a plan in model coordinates → dict(x0, y0, w, h, ppm, png)"""
    from PIL import Image, ImageDraw
    x0, y0, x1, y1 = bbox; inb = lambda p: x0 <= p[0] <= x1 and y0 <= p[1] <= y1
    pts = [xf(*p) for p in ((x0, y0), (x1, y0), (x0, y1), (x1, y1))]
    mx0, my0 = min(p[0] for p in pts), min(p[1] for p in pts); mx1, my1 = max(p[0] for p in pts), max(p[1] for p in pts)
    W, Hh = int((mx1 - mx0) * PPM) + 1, int((my1 - my0) * PPM) + 1
    if W * Hh > 9e6: return None
    im = Image.new("L", (W, Hh), 255); dr = ImageDraw.Draw(im); P = lambda q: ((q[0] - mx0) * PPM, (q[1] - my0) * PPM)
    for l in D["L"]:
        if inb(l["a"]) or inb(l["b"]): dr.line([P(xf(*l["a"])), P(xf(*l["b"]))], fill=110, width=1)
    for c in D["C"]:
        if inb((c["x"], c["y"])):
            q = P(xf(c["x"], c["y"])); r = c["r"] * PPM * abs(xf(c["x"] + 1, c["y"])[0] - xf(c["x"], c["y"])[0])
            dr.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], outline=110)
    im.save(path, optimize=False)
    return dict(x0=round(mx0, 3), y0=round(my0, 3), w=W, h=Hh, ppm=PPM, png=base64.b64encode(open(path, "rb").read()).decode())


def _shift(pa, pb):
    """drawing-unit offset putting plan pb on plan pa by the grid labels they share (None if fewer than one per axis)"""
    gx = [pa["grids"][g]["v"] - v["v"] for g, v in pb["grids"].items() if g in pa["grids"] and v["axis"] == "x" and pa["grids"][g]["axis"] == "x"]
    gy = [pa["grids"][g]["v"] - v["v"] for g, v in pb["grids"].items() if g in pa["grids"] and v["axis"] == "y" and pa["grids"][g]["axis"] == "y"]
    return (statistics.median(gx), statistics.median(gy)) if gx and gy else None


def main(src, work):
    PJ = json.load(open(os.path.join(work, "project.json"))); R = json.load(open(os.path.join(work, "import_report.json")))
    path = CI.to_dxf(src, work); D = CI.read(path); plans = CI.plans_of(D)
    spans = [b - a for pl in plans for ax in "xy" for a, b in zip(sorted(v["v"] for v in pl["grids"].values() if v["axis"] == ax)[:-1], sorted(v["v"] for v in pl["grids"].values() if v["axis"] == ax)[1:]) if b - a > 1e-6]
    k = CI._scale(D["units"], spans)
    kinds = [CI.classify(D, pl) for pl in plans]
    off = {r["k"]: (r.get("dx", 0.0), r.get("dy", 0.0)) for r in R["levels"]}
    U = {}; walls = []; rep = []; off_beam = collections.Counter()
    LV = {q["k"]: q for q in PJ["plan_levels"]}; top = max(LV)
    lines_of = lambda kk: PJ["lines"] if kk == 1 else (PJ["upper"].get(str(kk)) or PJ["upper"].get(kk) or {}).get("lines", [])
    # stairs first (6D): flights read from each structural plan (else its architectural plan) → stairs from this level to the next ;
    # the stair outline lines the beam reader took for beams are removed (planops beam-)
    import stairs_read as SR, planops
    stairs, s_ops, s_rep = [], [], []; s_used = set()
    def _xfk(kk_):
        i_ = LV[kk_]["plan"]; pd_ = os.path.join(work, "lv_%d" % i_); pc_ = json.load(open(os.path.join(pd_, "pcfg.json"))) if os.path.exists(os.path.join(pd_, "pcfg.json")) else {}
        return plans[i_]["bbox"], _xf(plans[i_]["bbox"], k, pc_, off.get(kk_, (0.0, 0.0)))
    def _snap(lns, o_, v_, tol=0.40):                      # a stair end onto the nearest beam line (o_ = the beam's orient) within tol
        c_ = [float(l["fixed"]) for l in lns if l.get("orient") == o_ and abs(float(l["fixed"]) - v_) <= tol]
        return min(c_, key=lambda f_: abs(f_ - v_)) if c_ else None
    for kk, q in sorted(LV.items()):
        i = q["plan"]
        if kk >= top or i >= len(plans): continue
        pdir = os.path.join(work, "lv_%d" % i); pc = json.load(open(os.path.join(pdir, "pcfg.json"))) if os.path.exists(os.path.join(pdir, "pcfg.json")) else {}
        xf = _xf(plans[i]["bbox"], k, pc, off.get(kk, (0.0, 0.0)))
        _up = [z for z in LV if z > kk]; mates = None
        if _up and LV[min(_up)]["plan"] < len(plans) and LV[min(_up)]["plan"] != i:          # the plan of the level above: the upper flight of this level's stair is often drawn there
            try: _bb, _xu = _xfk(min(_up)); mates = SR.mflights(D, _bb, k, _xu)
            except Exception: mates = None
        found = SR.detect(D, plans[i]["bbox"], k, xf, mates=mates, skip=s_used); src = "ผังโครงสร้าง"
        if not found:
            cand = _arch_cand(kinds, q["name"], kk)
            if cand:
                sh = _shift(plans[i], plans[cand[0]])
                if sh: found = SR.detect(D, plans[cand[0]]["bbox"], k, lambda X, Y, sh=sh, xf=xf: xf(X + sh[0], Y + sh[1])); src = "ผังสถาปัตย์"
        nxt = min(z for z in LV if z > kk)
        _bx = lambda st: (min(st["x1"], st["x2"]) - 0.05, max(st["x1"], st["x2"]) + 0.05, min(st["y1"], st["y2"]) - 0.05, max(st["y1"], st["y2"]) + 0.05)
        _in = lambda a_, b_: all(b_[0] <= v <= b_[1] for v in (a_["x1"], a_["x2"])) and all(b_[2] <= v <= b_[3] for v in (a_["y1"], a_["y2"]))
        _dup = [st for st in found if st["type"] == "straight" and any(o is not st and o["type"] in ("U", "L") and _in(st, _bx(o)) for o in found)]
        if _dup: s_rep.append("ผังระดับ %d: ตัดบันไดช่วงเดียว %d ชุดที่ซ้อนอยู่ในบันไดกลับทาง/หักฉาก (เป็นช่วงหนึ่งของบันไดเดียวกัน)" % (kk, len(_dup)))
        found = [st for st in found if st not in _dup]
        if found and nxt == top and _to_roof(kinds, LV[top]["name"], top):
            s_rep.append("ผังระดับ %d มีเส้นบันได %d ชุด แต่ระดับ %d เป็นหลังคา (มีแปลนหลังคา ไม่มีแปลนสถาปัตย์ของชั้นนี้) — ถือเป็นบันไดชั้นล่างที่เห็นในผัง ไม่สร้างบันไดขึ้นหลังคา (ตรวจทาน)" % (kk, len(found), top))
            continue
        for st in found:
            s_used.update(tuple(u) for u in st.get("used") or [])
            sid = "ST%d" % (len(stairs) + 1); sp = SR.spurious_lines(lines_of(kk), st["box"], PJ["cols"], rects=st.get("rects") if st["type"] == "L" else None)
            rec_ = dict(id=sid, type=st["type"], x1=float(st["x1"]), y1=float(st["y1"]), x2=float(st["x2"]), y2=float(st["y2"]), w=float(st["w"]),
                        zb=float(LV[kk]["z"]), zt=float(LV[nxt]["z"]), src="import", lev=kk)
            if st.get("geom_box"):            # the stair well read from the plan: the stair is laid out inside it (stairs.geometry_box)
                rec_.update(box=[float(v) for v in st["geom_box"]], up=st.get("up", "y+"), **({"side": st["side"]} if st.get("side") else {}), **({"gap": float(st["gap"])} if st.get("gap") is not None else {}),
                            **({"n1": int(st["n1"])} if st.get("n1") else {}), **({"w2": float(st["w2"])} if st.get("w2") else {}))
                # the ends onto the beams that carry them (≤ 0.40 m): bottom end on a beam of this level, top end on a beam of the level above
                bx_ = rec_["box"]; u1 = rec_["up"]; u2 = st.get("up2") or u1; snp = []
                ib = {"x+": 0, "x-": 2, "y+": 1, "y-": 3}; it = {"x+": 2, "x-": 0, "y+": 3, "y-": 1}
                f0 = _snap(lines_of(kk), "y" if u1[0] == "x" else "x", bx_[ib[u1]])
                if f0 is not None and abs(f0 - bx_[ib[u1]]) > 0.005: snp.append("ล่าง %.2f→%.2f" % (bx_[ib[u1]], f0)); bx_[ib[u1]] = round(f0, 3)
                f1_ = _snap(lines_of(nxt), "y" if u2[0] == "x" else "x", bx_[it[u2]])
                if f1_ is not None and abs(f1_ - bx_[it[u2]]) > 0.005: snp.append("บน %.2f→%.2f" % (bx_[it[u2]], f1_)); bx_[it[u2]] = round(f1_, 3)
                if snp: s_rep.append("บันได %s: ปลายบันไดวางบนคานรับ (%s)" % (sid, ", ".join(snp)))
            H_ = float(LV[nxt]["z"]) - float(LV[kk]["z"]); nmin = int(math.ceil(H_ / 0.20 - 1e-9)); nd = int(st.get("risers") or 0)
            if nd and nd < nmin:
                s_rep.append("⚠ บันได %s: แบบมี %d ลูกตั้ง แต่ความสูง %.2f ม. ต้องมีอย่างน้อย %d ลูกตั้ง (ลูกตั้ง ≤ 0.20 ม.) — แบบบันไดอาจเขียนไม่ครบ (ช่วงบนอาจอยู่ในผังชั้นบน) : ระบบจัดขั้นใหม่ให้ครบความสูง ตรวจทาน" % (sid, nd, H_, nmin))
            if st.get("upper"): s_rep.append("บันได %s: ช่วงที่ 2 อ่านจากผังชั้นบน (ผังชั้นนี้เขียนเฉพาะช่วงแรก + เส้นตัด)" % sid)
            stairs.append(rec_)
            s_ops += [dict(op="beam-", id=lid) for lid in sp]
            s_rep.append("บันได %s (%s) %s ระดับ %d → %d กว้าง %.2f ม. %d ลูกนอนในแบบ จาก%s%s ; ตัดเส้นขอบบันไดที่อ่านเป็นคาน %d แนว%s" % (
                sid, {"straight": "ช่วงเดียว", "U": "กลับทาง (U)", "L": "หักฉาก (L)"}[st["type"]], "(%.2f, %.2f)" % (st["x1"], st["y1"]), kk, nxt, st["w"], st["treads"], src,
                "" if st["up_known"] else " — ไม่พบคำ UP/DN: ตรวจทิศขึ้น", len(sp), (" (" + ", ".join(sp) + ")") if sp else ""))
    if s_ops: s_rep += ["หลังตัดเส้นบันได: " + t for t in planops.apply(PJ, {"ops": s_ops}) if not t.startswith("ลบคาน")]
    PJ["stairs"] = stairs
    # lift shafts (lifts_read): read on every structural plan, the same shaft (centre within 0.30 m) on several levels = one core ;
    # it runs from the foundation to the highest level whose plan shows it (the top plan → the building top) → PJ["swalls"] kind "core"
    import lifts_read as LR
    cores, l_rep = [], []
    for kk, q in sorted(LV.items()):
        i = q["plan"]
        if i >= len(plans): continue
        pdir = os.path.join(work, "lv_%d" % i); pc = json.load(open(os.path.join(pdir, "pcfg.json"))) if os.path.exists(os.path.join(pdir, "pcfg.json")) else {}
        try: found = LR.detect(D, plans[i]["bbox"], k, _xf(plans[i]["bbox"], k, pc, off.get(kk, (0.0, 0.0))))
        except Exception as e: l_rep.append("ผังระดับ %d: อ่านลิฟต์ไม่ได้ (%s)" % (kk, e)); found = []
        for r in found:
            hit = next((c for c in cores if math.hypot(c["cx"] - r["cx"], c["cy"] - r["cy"]) <= 0.30), None)
            if hit: hit["_lv"].append(kk); hit["notes"] = [t_ for t_ in hit["notes"] if t_ in r["notes"]]; continue
            cores.append(dict(r, _lv=[kk]))
    sw_ = []
    for n_, c in enumerate(cores, 1):
        tk_ = max(c["_lv"])
        sw_.append(dict(id="LIFT%d" % n_, kind="core", cx=c["cx"], cy=c["cy"], Lx=c["Lx"], Ly=c["Ly"], t=c["t"], door=c["door"], door_w=c["door_w"], src="import",
                        **({"top": tk_} if tk_ < top else {})))
        l_rep.append("ลิฟต์ LIFT%d ปล่องใน %.2f × %.2f ม. ผนัง %d ซม. ศูนย์กลาง (%.2f, %.2f) %s ; พบในผังระดับ %s → %s (อ่านจาก%s)%s" % (
            n_, c["Lx"], c["Ly"], c["t"], c["cx"], c["cy"], ("ประตูด้าน %s กว้าง %.2f ม." % (c["door"], c["door_w"])) if c["door"] else "ไม่มีช่องประตู",
            ", ".join(str(v) for v in sorted(set(c["_lv"]))), ("ถึงระดับ %d" % tk_) if tk_ < top else "ถึงหลังคา", c["how"], (" ; " + " ; ".join(c["notes"])) if c["notes"] else ""))
    PJ["swalls"] = [w for w in (PJ.get("swalls") or []) if w.get("src") != "import"] + sw_
    for kk, q in sorted(LV.items()):
        i = q["plan"]; pdir = os.path.join(work, "lv_%d" % i); pc = json.load(open(os.path.join(pdir, "pcfg.json"))) if os.path.exists(os.path.join(pdir, "pcfg.json")) else {}
        if i >= len(plans): continue
        xf = _xf(plans[i]["bbox"], k, pc, off.get(kk, (0.0, 0.0)))
        U[str(kk)] = {"struct": _underlay(D, plans[i]["bbox"], xf, os.path.join(work, "ul_s%d.png" % kk))}
        # the architectural plan of this level
        cand = _arch_cand(kinds, q["name"], kk)
        if not cand: rep.append(dict(k=kk, arch=None)); continue
        j = cand[0]; sh = _shift(plans[i], plans[j])
        if sh is None: rep.append(dict(k=kk, arch=kinds[j][1], err="ไม่มีชื่อกริดร่วมกับผังโครงสร้าง")); continue
        xa = lambda X, Y, sh=sh, xf=xf: xf(X + sh[0], Y + sh[1])
        U[str(kk)]["arch"] = _underlay(D, plans[j]["bbox"], xa, os.path.join(work, "ul_a%d.png" % kk))
        if kk == top: rep.append(dict(k=kk, arch=kinds[j][1], note="ระดับบนสุด: ไม่คิดผนัง (ผนังกันตกคิดแยก)")); continue
        Wd = walls_of(D, plans[j]["bbox"], k); nb = 0; L_on = collections.defaultdict(list); lost = 0.0
        for o, c, a, b, t in Wd:
            p1 = xa(a, c) if o == "x" else xa(c, a); p2 = xa(b, c) if o == "x" else xa(c, b)
            mo = "x" if abs(p1[1] - p2[1]) < abs(p1[0] - p2[0]) else "y"; f = (p1[1] + p2[1]) / 2 if mo == "x" else (p1[0] + p2[0]) / 2
            lo, hi = sorted((p1[0], p2[0]) if mo == "x" else (p1[1], p2[1]))
            hit = [l for l in lines_of(kk) if l["orient"] == mo and abs(l["fixed"] - f) <= 0.15 and min(hi, l["b"]) - max(lo, l["a"]) >= 0.3]
            if not hit: lost += hi - lo; off_beam[kk] += hi - lo; continue
            l = min(hit, key=lambda l: abs(l["fixed"] - f)); L_on[l["id"]].append((max(lo, l["a"]), min(hi, l["b"]), t))
        for lid, segs in L_on.items():                  # merge overlapping pieces of one line (20 cm wins where they overlap)
            for t in (20, 10):
                iv = sorted((a, b) for a, b, tt in segs if tt == t)
                if t == 10:                             # drop the parts already under a 20 cm wall
                    w20 = sorted((a, b) for a, b, tt in segs if tt == 20); cut = []
                    for a, b in iv:
                        cur = [(a, b)]
                        for c0, c1 in w20: cur = [p for (u, v) in cur for p in ((u, min(v, c0)), (max(u, c1), v)) if p[1] - p[0] > 0.05]
                        cut += cur
                    iv = sorted(cut)
                m = []
                for a, b in iv:
                    if m and a <= m[-1][1] + 0.12: m[-1][1] = max(m[-1][1], b)
                    else: m.append([a, b])
                for a, b in m:
                    if b - a >= 0.3: walls.append([lid, round(a, 3), round(b, 3), "auto", str(t), "ผนังหนา %d ซม. ตามแบบสถาปัตย์ %s" % (t, kinds[j][1])]); nb += 1
        rep.append(dict(k=kk, arch=kinds[j][1], walls=nb, m=float(round(sum(w[2] - w[1] for w in walls if (kk == 1 and not w[0].startswith("L")) or w[0].startswith("L%d-" % kk)), 1)), off_beam=float(round(lost, 1))))
    try:                                        # the roof plan, laid on the lowest structural plan by the grid labels they share (2D review › หลังคา)
        rr = [j for j, (kind, _t, _l) in enumerate(kinds) if kind == "roof"]; k1 = min(LV); i1 = LV[k1]["plan"]
        if rr and i1 < len(plans):
            pd1 = os.path.join(work, "lv_%d" % i1); pc1 = json.load(open(os.path.join(pd1, "pcfg.json"))) if os.path.exists(os.path.join(pd1, "pcfg.json")) else {}
            xf1 = _xf(plans[i1]["bbox"], k, pc1, off.get(k1, (0.0, 0.0))); sh = _shift(plans[i1], plans[rr[0]])
            if sh: U["roof"] = {"struct": _underlay(D, plans[rr[0]]["bbox"], lambda X, Y: xf1(X + sh[0], Y + sh[1]), os.path.join(work, "ul_roof.png"))}
    except Exception as e: print("roof underlay:", e)
    PJ["walls"] = walls; PJ["walls_src"] = "arch" if walls else PJ.get("walls_src"); PJ["underlays"] = U
    PJ["plan_review"] = True                    # the model page opens the 2D plan review first (checked levels → ⚡ Run)
    notes = [dict(kind="warn", t=w) for w in R.get("warnings") or []] + [dict(kind="fix", t=f) for f in R.get("fixes") or []]
    notes += [dict(kind="wall", k=r["k"], t=("ระดับ %d: ไม่พบแปลนสถาปัตย์ — ไม่มีผนัง" % r["k"]) if not r.get("arch") else (r.get("err") or r.get("note") or
              "ระดับ %d: ผนังจาก %s %d ช่วง (%.1f ม.) ; ไม่อยู่บนคาน %.1f ม." % (r["k"], r["arch"], r["walls"], r["m"], r["off_beam"]))) for r in rep]
    notes += [dict(kind="stair", t=t) for t in s_rep]
    notes += [dict(kind="lift", t=t) for t in l_rep]
    PJ["import_notes"] = notes
    json.dump(PJ, open(os.path.join(work, "project.json"), "w"), ensure_ascii=False, indent=1)
    R["stairs"] = s_rep; R["lifts"] = l_rep; R["walls"] = rep; json.dump(R, open(os.path.join(work, "import_report.json"), "w"), ensure_ascii=False, indent=1)
    md = open(os.path.join(work, "import_report.md")).read().split("\n## บันได")[0].split("\n## ลิฟต์")[0].split("\n## ผนัง")[0].rstrip("\n")
    md += "\n\n## บันได\n" + ("\n".join("- " + t for t in s_rep) if s_rep else "- ไม่พบบันไดในผัง (วาดเพิ่มได้ในหน้าโมเดล: บันไดอัตโนมัติ)")
    md += "\n\n## ลิฟต์\n" + ("\n".join("- " + t for t in l_rep) if l_rep else "- ไม่พบลิฟต์ในผัง (ใส่เองได้ในหน้าโมเดล › อาคาร ▾ › ผนัง / แกนลิฟต์)")
    md += "\n\n## ผนังจากแบบสถาปัตย์\n" + "\n".join("- ระดับ %d: %s" % (r["k"], ("ไม่พบแปลนสถาปัตย์ของระดับนี้ — ไม่มีผนัง (เพิ่มเองได้ในแปลน 2 มิติ)" if not r.get("arch") else
                     r.get("err") or r.get("note") or "%s → ผนังบนคาน %d ช่วง ยาว %.1f ม. ; ผนังที่ไม่อยู่บนคาน %.1f ม. (ลงพื้น — ไม่ได้คิด ตรวจในแปลน 2 มิติ)" % (r["arch"], r["walls"], r["m"], r["off_beam"]))) for r in rep) + "\n"
    open(os.path.join(work, "import_report.md"), "w").write(md)
    print("walls", len(walls), rep)
    return rep


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
