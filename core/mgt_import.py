# -*- coding: utf-8 -*-
"""text model (.mgt) → skill project (project.json + edits.json) for engine.py (6D explicit levels).

  python3 mgt_import.py model.mgt <workdir>

What is taken from the model
  levels      z of the horizontal RC beam groups (≥ 10 elements) ; level 1 = the lowest (ground beams), the top level = roof beams
  columns     vertical RC elements grouped by plan point ; col_top = highest level reached ; size of the storey-1 piece (col_dims)
  beams       horizontal RC elements merged into straight lines per level and axis ; supports = columns that come from below,
              else the crossing / abutting beam (the beam with the shorter column bay at the joint carries the other) ;
              free ends = cantilevers ; *FRAME-RLS My/Mz at a support = pin ; section names → marks + sec {mark: [b, h]}
  slabs       *FLOORLOAD polygons (one-way PS → plank with the .mgt distribution direction, two-way → twoway), qD / qL from *FLOADTYPE ;
              flat plates in a beam panel → twoway slab (qD = t·2400 + pressure DL, qL = pressure LL) ; flat plates outside every panel →
              cantilever slab (edits.cs) on the nearest parallel beam
  stairs      sloped plates + their landing → one automatic stair (straight / L / U) in the plates' box ; mid-height beams (landing beams)
              are left to the skill's stair design
  walls       *BEAMLOAD UNILOAD on RC beams of 630 / 1260 kg/m (180 kg/m² × 3.5 m, ×2) → walls 10 / 20 cm with that weight ;
              any other value → user line load (DL / LL)
  steel roof  every steel member above the top RC level is solved alone (frame3d, fixed at the RC nodes) for Self + DL and LL ;
              its reactions → user point loads (D / L) on the top-level beams
  setup       edits.par: frame_ig = gross (FE-program default, no stiffness modifiers), fc from the concrete E (Ec = 15100√fc), SDL / LL of the floors
Writes import_report.md with everything that was assumed or left out."""
import sys, os, json, math, collections
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mgt_model as MG
import frame3d

EPS = 1e-3


def _r(v, n=3): return round(float(v), n)


def convert(mgt, wd):
    M = MG.parse(mgt); P = M["nodes"]; E = M["els"]; S = M["secs"]; rep = collections.defaultdict(list)
    os.makedirs(wd, exist_ok=True)
    is_steel = lambda e: M["mats"][e["mat"]]["type"] == "STEEL"
    beams = {i: e for i, e in E.items() if e["t"] == "BEAM" and S.get(e["pro"]) and ("h" in S[e["pro"]] or "box" in S[e["pro"]])}
    plates = {i: e for i, e in E.items() if e["t"] == "PLATE"}
    vert = lambda e: abs(P[e["n"][0]][0] - P[e["n"][1]][0]) < EPS and abs(P[e["n"][0]][1] - P[e["n"][1]][1]) < EPS
    horiz = lambda e: abs(P[e["n"][0]][2] - P[e["n"][1]][2]) < EPS
    rc_h = {i: e for i, e in beams.items() if not is_steel(e) and horiz(e)}
    rc_v = {i: e for i, e in beams.items() if not is_steel(e) and vert(e)}
    zc = collections.Counter(_r(P[e["n"][0]][2], 3) for e in rc_h.values())
    LV = sorted(z for z, n in zc.items() if n >= 10)
    for z, n in sorted(zc.items()):
        if z not in LV: rep["ละไว้"].append("คาน ค.ส.ล. %d ชิ้นที่ระดับ +%.2f ม. (ไม่ใช่ระดับพื้น — คานชานพัก/คานกลางความสูง ให้สกิลออกแบบบันไดเอง)" % (n, z))
    kz = {z: k + 1 for k, z in enumerate(LV)}
    # ---------------- columns
    cg = collections.defaultdict(list)
    for i, e in rc_v.items():
        a, b = P[e["n"][0]], P[e["n"][1]]; cg[(_r(a[0]), _r(a[1]))].append((min(a[2], b[2]), max(a[2], b[2]), i))
    keys = sorted(cg, key=lambda p: (p[1], p[0])); CID = {p: "C%d" % (k + 1) for k, p in enumerate(keys)}
    cols, col_top, col_dims, crange = {}, {}, {}, {}
    for p in keys:
        c = CID[p]; segs = cg[p]; z0, z1 = min(s[0] for s in segs), max(s[1] for s in segs); crange[c] = (z0, z1)
        cols[c] = [p[0], p[1]]
        col_top[c] = max([kz[z] for z in LV if z0 - EPS <= z <= z1 + EPS] or [1])
        st1 = [s for s in segs if s[0] >= LV[0] - EPS] or segs
        sc = S[E[min(st1)[2]]["pro"]]; col_dims[c] = [int(round(sc["b"] * 100)), int(round(sc["h"] * 100))]
        secs = sorted({S[E[s[2]]["pro"]]["name"] for s in segs})
        if len(secs) > 1: rep["เสา"].append("%s: หน้าตัดต่างกันตามความสูง %s → ใช้ %d×%d ซม. (ช่วงชั้น 1)" % (c, ", ".join(secs), col_dims[c][0], col_dims[c][1]))
    def col_at(x, y, z, below=True):
        c = CID.get((_r(x), _r(y)))
        if not c: return None
        z0, z1 = crange[c]
        return c if (z0 < z - EPS if below else z0 <= z + EPS) and z1 >= z - EPS else None
    # ---------------- beam lines per level
    LINES = {}; e2line = {}
    for z in LV:
        k = kz[z]; pre = "" if k == 1 else "L%d-" % k
        grp = collections.defaultdict(list)
        for i, e in rc_h.items():
            a, b = P[e["n"][0]], P[e["n"][1]]
            if abs(a[2] - z) > EPS: continue
            if abs(a[1] - b[1]) < EPS: grp[("x", _r(a[1]))].append((min(a[0], b[0]), max(a[0], b[0]), i))
            elif abs(a[0] - b[0]) < EPS: grp[("y", _r(a[0]))].append((min(a[1], b[1]), max(a[1], b[1]), i))
            else: rep["ละไว้"].append("คานเอียงในแปลน elem %d ที่ +%.2f (ไม่รองรับ)" % (i, z))
        cnt = {"x": 0, "y": 0}
        for (o, f) in sorted(grp, key=lambda t: (t[0], t[1])):
            segs = sorted(grp[(o, f)]); runs = [[segs[0]]]
            for s in segs[1:]:
                if s[0] <= runs[-1][-1][1] + EPS: runs[-1].append(s)
                else: runs.append([s])
            for run in runs:
                cnt[o] += 1; lid = "%sF-%s%d" % (pre, o.upper(), cnt[o])
                LINES[lid] = dict(id=lid, k=k, z=z, orient=o, fixed=f, a=_r(run[0][0]), b=_r(run[-1][1]), els=[s[2] for s in run],
                                  nodes=sorted({_r(s[0]) for s in run} | {_r(s[1]) for s in run}))
                for s in run: e2line[s[2]] = lid
    def xy(l, s): return (s, l["fixed"]) if l["orient"] == "x" else (l["fixed"], s)
    # supports: columns from below, then beam–beam joints
    for l in LINES.values():
        l["csup"] = {s: col_at(*xy(l, s), l["z"]) for s in l["nodes"]}
        l["csup"] = {s: c for s, c in l["csup"].items() if c}
        l["bsup"] = {}
    def bay(l, s):
        cs = sorted(l["csup"]); lo = [c for c in cs if c < s - EPS]; hi = [c for c in cs if c > s + EPS]
        return (hi[0] - lo[-1]) if lo and hi else None
    byk = collections.defaultdict(list)
    for l in LINES.values(): byk[l["k"]].append(l)
    corners = []; rls = M["rls"]
    def relat(l, s):           # a moment release of the .mgt model at this point of the line: the member is simply supported there → it sits on the other
        for i in l["els"]:
            for j_, q0 in ((0, 4), (1, 10)):
                nd = P[E[i]["n"][j_]]; ss = _r(nd[0] if l["orient"] == "x" else nd[1])
                if abs(ss - s) < EPS and any(q0 <= q < q0 + 2 for q in rls.get(i, [])): return True
        return False
    for k, ls in byk.items():
        for A in [l for l in ls if l["orient"] == "x"]:
            for B in [l for l in ls if l["orient"] == "y"]:
                px, py = B["fixed"], A["fixed"]
                if not (A["a"] - EPS <= px <= A["b"] + EPS and B["a"] - EPS <= py <= B["b"] + EPS): continue
                if px not in A["nodes"] or py not in B["nodes"]: continue
                if px in A["csup"] or py in B["csup"]: continue          # a column there: both lines sit on it
                endA = abs(px - A["a"]) < EPS or abs(px - A["b"]) < EPS; endB = abs(py - B["a"]) < EPS or abs(py - B["b"]) < EPS
                if endA and endB: corners.append((A, B, px, py)); continue
                if endA and not endB: (B["bsup"].__setitem__(py, A["id"]) if relat(B, py) and not relat(A, px) else A["bsup"].__setitem__(px, B["id"]))       # T: the ending line sits on the through line, unless the through line is hinged there
                elif endB and not endA: (A["bsup"].__setitem__(px, B["id"]) if relat(A, px) and not relat(B, py) else B["bsup"].__setitem__(py, A["id"]))
                else:
                    ba, bb = bay(A, px), bay(B, py)
                    if ba is not None and (bb is None or ba < bb - EPS): B["bsup"][py] = A["id"]
                    elif bb is not None and (ba is None or bb < ba - EPS): A["bsup"][px] = B["id"]
                    elif len(A["csup"]) >= len(B["csup"]): B["bsup"][py] = A["id"]
                    else: A["bsup"][px] = B["id"]
    # corners (both lines end there, no column): the line that is held elsewhere carries the other ; repeated until nothing changes
    def held(l, s): return any(abs(q - s) > EPS for q in list(l["csup"]) + list(l["bsup"]))
    while corners:
        left = []
        for A, B, px, py in corners:
            ha, hb = held(A, px), held(B, py)
            if hb and not ha: A["bsup"][px] = B["id"]
            elif ha and not hb: B["bsup"][py] = A["id"]
            else: left.append((A, B, px, py))
        if len(left) == len(corners):
            for A, B, px, py in left:
                na, nb = len(A["csup"]) + len(A["bsup"]), len(B["csup"]) + len(B["bsup"])
                ra, rb = relat(A, px), relat(B, py)
                if ra != rb: (A["bsup"].__setitem__(px, B["id"]) if ra else B["bsup"].__setitem__(py, A["id"]))
                elif na != nb: (A["bsup"].__setitem__(px, B["id"]) if na < nb else B["bsup"].__setitem__(py, A["id"]))
                elif len(A["csup"]) >= len(B["csup"]): B["bsup"][py] = A["id"]
                else: A["bsup"][px] = B["id"]
                rep["คาน"].append("มุม %s/%s ที่ (%.2f, %.2f) ไม่มีเสา — ให้ %s วางบน %s" % (A["id"], B["id"], px, py, *( (B["id"], A["id"]) if py in B["bsup"] else (A["id"], B["id"]))))
            break
        corners = left
    # order: a line sitting on another is solved first ; cycles broken by dropping the later support
    dep = {lid: set(l["bsup"].values()) for lid, l in LINES.items()}
    order, state = [], {}
    def visit(u, stack):
        state[u] = 1
        for v in sorted(dep[u]):
            if state.get(v) == 1:
                for s_, w_ in list(LINES[u]["bsup"].items()):
                    if w_ == v: del LINES[u]["bsup"][s_]
                rep["คาน"].append("%s กับ %s รองรับกันเป็นวง — ตัดจุดรองรับของ %s บน %s" % (u, v, u, v)); continue
            if not state.get(v): visit(v, stack)
        state[u] = 2; order.append(u)
    for lid in sorted(LINES):
        if not state.get(lid): visit(lid, [])
    order = list(reversed(order))          # supported lines (dependents) before their supports
    rls = M["rls"]
    out_lines = {}
    for lid, l in LINES.items():
        sp = sorted(set(l["csup"]) | set(l["bsup"]))
        sups = [[l["csup"][s] if s in l["csup"] else l["bsup"][s], s] for s in sp]
        free = []
        if not sups or sups[0][1] > l["a"] + EPS: sups.insert(0, ["FREE", l["a"]]); free.append(0)
        if sups[-1][1] < l["b"] - EPS or len(sups) == 1: sups.append(["FREE", l["b"]]); free.append(len(sups) - 1)
        if len(sups) < 2 or all(t[0] == "FREE" for t in sups):
            rep["ละไว้"].append("คาน %s (+%.2f) ไม่มีจุดรองรับ" % (lid, l["z"])); continue
        # marks per span (most frequent section name over the span)
        marks = []
        for j in range(len(sups) - 1):
            s0, s1 = sups[j][1], sups[j + 1][1]; cn = collections.Counter()
            for i in l["els"]:
                a, b = P[E[i]["n"][0]], P[E[i]["n"][1]]; aa, bb = sorted((a[0], b[0]) if l["orient"] == "x" else (a[1], b[1]))
                ov = min(bb, s1) - max(aa, s0)
                if ov > EPS: cn[S[E[i]["pro"]]["name"]] += ov
            marks.append(cn.most_common(1)[0][0] if cn else S[E[l["els"][0]]["pro"]]["name"])
        pin = []
        for i in l["els"]:
            for end, idx in (("I", (0, 6)), ("J", (6, 12))):
                if any(idx[0] + 4 <= q < idx[1] for q in rls.get(i, [])):
                    nd = P[E[i]["n"][0 if end == "I" else 1]]; s = _r(nd[0] if l["orient"] == "x" else nd[1])
                    for j, t in enumerate(sups):
                        if abs(t[1] - s) < EPS and t[0] != "FREE" and j not in pin: pin.append(j)
                    if not any(abs(t[1] - s) < EPS for t in sups): rep["คาน"].append("elem %d ปลาย %s ปลดโมเมนต์ที่จุดที่ไม่ใช่จุดรองรับของ %s — ละไว้" % (i, end, lid))
        for j in list(pin):            # a hinge at the root of a cantilever makes a mechanism: the source model releases only the member on the other side there
            if (j == 1 and 0 in free) or (j == len(sups) - 2 and len(sups) - 1 in free):
                pin.remove(j); rep["คาน"].append("%s: ปลดโมเมนต์ที่ %s@%.2f เป็นด้านเดียว ติดคานยื่น — สกิลให้ต่อเนื่อง (ไม่ปลด)" % (lid, sups[j][0], sups[j][1]))
        d = dict(id=lid, orient=l["orient"], fixed=l["fixed"], a=l["a"], b=l["b"], sups=sups, marks=marks, rel={"pin": sorted(pin), "free": free})
        if l["k"] > 1: d["lev"] = l["k"]
        out_lines[lid] = d
        if free: rep["คาน"].append("%s: ปลายอิสระ (คานยื่น) ที่ %s" % (lid, ", ".join("%.2f" % sups[j][1] for j in free)))
        if pin: rep["คาน"].append("%s: ปลดโมเมนต์ (FRAME-RLS) ที่จุดรองรับ %s" % (lid, ", ".join("%s@%.2f" % (sups[j][0], sups[j][1]) for j in pin)))
    sec = {}
    for i, e in rc_h.items():
        s = S[e["pro"]]; sec[s["name"]] = [s["b"], s["h"]]
    # ---------------- slabs
    slabs = collections.defaultdict(list); scount = collections.Counter()
    def add_slab(k, mark, kind, x, y, span, qD, qL, room):
        scount[(k, mark)] += 1; pre = "" if k == 1 else "L%d-" % k
        d = dict(id="%s%s-%d" % (pre, mark, scount[(k, mark)]), mark=mark, kind=kind, x=[_r(x[0]), _r(x[1])], y=[_r(y[0]), _r(y[1])], span=span,
                 room=room, top=_r(LV[k - 1]), qD=_r(qD, 1), qL=_r(qL, 1))
        if k > 1: d["lev"] = k
        for o in slabs[k]:
            if o["x"] == d["x"] and o["y"] == d["y"]:
                rep["พื้น"].append("พื้น %s ซ้ำกับ %s ที่ตำแหน่งเดียวกัน (X %.2f–%.2f, Y %.2f–%.2f) ในไฟล์ .mgt — ใช้แผ่นเดียว" % (d["id"], o["id"], d["x"][0], d["x"][1], d["y"][0], d["y"][1]))
                scount[(k, mark)] -= 1; return
        slabs[k].append(d)
    for fl in M["floads"]:
        pts = [P[n] for n in fl["nodes"]]; z = _r(pts[0][2])
        if z not in kz: rep["ละไว้"].append("FLOORLOAD %s ที่ +%.2f ไม่อยู่บนระดับพื้น" % (fl["type"], z)); continue
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        if len(pts) != 4 or len({_r(v) for v in xs}) != 2 or len({_r(v) for v in ys}) != 2:
            rep["ละไว้"].append("FLOORLOAD %s ที่ +%.2f ไม่ใช่สี่เหลี่ยมตามแนวแกน" % (fl["type"], z)); continue
        ld = M["ftype"].get(fl["type"], []); qD = -sum(v for c, v in ld if c in ("DL", "Self")); qL = -sum(v for c, v in ld if c == "LL")
        if fl["dist"] == 2: add_slab(kz[z], "S1", "twoway", (min(xs), max(xs)), (min(ys), max(ys)), "2", qD, qL, "พื้น %s (.mgt two-way)" % fl["type"])
        else:
            d = np.subtract(pts[1], pts[0]); ang = math.radians(fl["ang"])
            dx = d[0] * math.cos(ang) - d[1] * math.sin(ang); dy = d[0] * math.sin(ang) + d[1] * math.cos(ang)
            add_slab(kz[z], "PS", "plank", (min(xs), max(xs)), (min(ys), max(ys)), "x" if abs(dx) >= abs(dy) else "y", qD, qL, "พื้น %s (.mgt one-way)" % fl["type"])
    # plates
    pq = collections.defaultdict(lambda: [0.0, 0.0])
    for lc, lst in M["press"].items():
        for (i, d, v) in lst:
            if d == "GZ": pq[i][0 if lc in ("DL", "Self") else 1 if lc == "LL" else 2 if False else 0] += -v if lc in ("DL", "Self", "LL") else 0.0
    flatp = collections.defaultdict(list); slp = []
    for i, e in plates.items():
        pts = [P[n] for n in e["n"]]; zs = [p[2] for p in pts]; t = M["thk"].get(e["pro"], 0.0)
        if max(zs) - min(zs) < EPS and _r(zs[0]) in kz: flatp[kz[_r(zs[0])]].append((i, pts, t))
        else: slp.append((i, pts, t))
    cs_out = {}
    for k, lst in flatp.items():
        z = LV[k - 1]; xl = [l for l in out_lines.values() if l.get("lev", 1) == k and l["orient"] == "x"]; yl = [l for l in out_lines.values() if l.get("lev", 1) == k and l["orient"] == "y"]
        def panel(cx, cy):
            dn = [l["fixed"] for l in xl if l["a"] - EPS <= cx <= l["b"] + EPS and l["fixed"] <= cy]; up = [l["fixed"] for l in xl if l["a"] - EPS <= cx <= l["b"] + EPS and l["fixed"] >= cy]
            lf = [l["fixed"] for l in yl if l["a"] - EPS <= cy <= l["b"] + EPS and l["fixed"] <= cx]; rt = [l["fixed"] for l in yl if l["a"] - EPS <= cy <= l["b"] + EPS and l["fixed"] >= cx]
            return (max(lf), min(rt), max(dn), min(up)) if dn and up and lf and rt else None
        pg = collections.defaultdict(list); out = []
        for i, pts, t in lst:
            c = np.mean(pts, axis=0); pn = panel(c[0], c[1])
            (pg[pn] if pn else out).append((i, pts, t))
        for pn, g in pg.items():
            t = max(x[2] for x in g); qD = t * 2400 + np.mean([pq[x[0]][0] for x in g]); qL = np.mean([pq[x[0]][1] for x in g])
            if any(s["x"][0] <= pn[0] + EPS and s["x"][1] >= pn[1] - EPS and s["y"][0] <= pn[2] + EPS and s["y"][1] >= pn[3] - EPS for s in slabs[k]):
                rep["พื้น"].append("plate ใน panel X %.2f–%.2f Y %.2f–%.2f ซ้อนกับ FLOORLOAD — ใช้ FLOORLOAD" % pn); continue
            add_slab(k, "S1", "twoway", (pn[0], pn[1]), (pn[2], pn[3]), "2", qD, qL, "พื้นหล่อในที่ หนา %.2f ม. (.mgt plate)" % t)
            rep["พื้น"].append("plate %d แผ่น ใน panel X %.2f–%.2f Y %.2f–%.2f → พื้น two-way qD %.0f qL %.0f กก./ตร.ม. (หนา %.2f ม.)" % (len(g), pn[0], pn[1], pn[2], pn[3], qD, qL, t))
        if out:                                                    # cantilever slabs: group by the nearest parallel beam line and side
            cg2 = collections.defaultdict(list)
            for i, pts, t in out:
                x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts); y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts); cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                best = None
                for l in xl:
                    if l["a"] - EPS <= cx <= l["b"] + EPS:
                        dd = abs(l["fixed"] - cy); best = min(best, (dd, l["id"], 1 if cy > l["fixed"] else -1)) if best else (dd, l["id"], 1 if cy > l["fixed"] else -1)
                for l in yl:
                    if l["a"] - EPS <= cy <= l["b"] + EPS:
                        dd = abs(l["fixed"] - cx); c_ = (dd, l["id"], 1 if cx > l["fixed"] else -1); best = min(best, c_) if best else c_
                if best and best[0] < 2.5: cg2[(best[1], best[2])].append((i, pts, t))
                else: rep["ละไว้"].append("plate %d ที่ +%.2f ไม่อยู่ใน panel และไม่มีคานใกล้" % (i, z))
            for (lid, sd), g in cg2.items():
                l = out_lines[lid]; ax = 0 if l["orient"] == "x" else 1; cr = 1 - ax
                a = min(p[ax] for _, pts, _ in g for p in pts); b = max(p[ax] for _, pts, _ in g for p in pts)
                far = max(abs(p[cr] - l["fixed"]) for _, pts, _ in g for p in pts); bw = sec[l["marks"][0]][0]
                t = max(x[2] for x in g); qL = float(np.mean([pq[x[0]][1] for x in g])); qDs = float(np.mean([pq[x[0]][0] for x in g]))
                cid = "CS%d" % (len(cs_out) + 1)
                cs_out[cid] = dict(line=lid, side=sd, a=_r(max(a, l["a"])), b=_r(min(b, l["b"])), Lc=_r(far - bw / 2), t=_r(t), db=12, s=0.20, Ptip=0, LL=_r(qL, 1),
                                   mode="torsion", room="พื้นยื่น (.mgt plate หนา %.2f ม.)" % t)
                rep["พื้น"].append("%s: พื้นยื่นบน %s ยื่น %.2f ม. (จากศูนย์คาน %.2f) หนา %.2f ม., LL %.0f ; DL ในไฟล์ .mgt เพิ่ม %.0f กก./ตร.ม. — สกิลใช้ SDL ของโครงการ" % (cid, lid, far - bw / 2, far, t, qL, qDs))
    # ---------------- stairs (sloped plates + landings at mid height)
    stairs = []
    if slp:
        land = [x for x in slp if max(p[2] for p in x[1]) - min(p[2] for p in x[1]) < EPS]
        fls = [x for x in slp if x not in land]
        allp = [p for _, pts, _ in slp for p in pts]
        x0, x1 = min(p[0] for p in allp), max(p[0] for p in allp); y0, y1 = min(p[1] for p in allp), max(p[1] for p in allp)
        zb, zt = min(p[2] for p in allp), max(p[2] for p in allp)
        def grad(pts):
            A_ = np.array([[p[0], p[1], 1.0] for p in pts]); g_ = np.linalg.lstsq(A_, np.array([p[2] for p in pts]), rcond=None)[0]; d = (g_[0], g_[1])
            return ("x" if abs(d[0]) >= abs(d[1]) else "y") + ("+" if (d[0] if abs(d[0]) >= abs(d[1]) else d[1]) >= 0 else "-")
        fg = collections.defaultdict(list)
        for x in fls: fg[grad(x[1])].append(x)
        dirs = sorted(fg, key=lambda g_: min(p[2] for _, pts, _ in fg[g_] for p in pts))
        typ = "straight" if len(dirs) == 1 else ("U" if dirs[0][0] == dirs[1][0] else "L") if len(dirs) == 2 else None
        if typ:
            f1 = [p for _, pts, _ in fg[dirs[0]] for p in pts]; A = dirs[0][0]; cA = 1 if A == "x" else 0
            c_lo, c_hi = (y0, y1) if A == "x" else (x0, x1); f1c = (min(p[cA] for p in f1) + max(p[cA] for p in f1)) / 2
            w = max(p[cA] for p in f1) - min(p[cA] for p in f1)
            st = dict(id="ST1", type=typ, box=[_r(x0), _r(y0), _r(x1), _r(y1)], up=dirs[0], side="lo" if f1c < (c_lo + c_hi) / 2 else "hi", w=_r(w), zb=_r(zb), zt=_r(zt),
                      lev=kz.get(_r(zb), 1), src="mgt", gap=0.0, x1=_r(x0), y1=_r(y0), x2=_r(x1), y2=_r(y1))
            stairs.append(st)
            rep["บันได"].append("ST1 %s ในกรอบ X %.2f–%.2f Y %.2f–%.2f จาก +%.2f ถึง +%.2f ขึ้นทาง %s กว้าง %.2f ม. (plate หนา %.2f ม.) — สกิลออกแบบบันไดและคานชานพักเอง" % (
                typ, x0, x1, y0, y1, zb, zt, dirs[0], w, max(x[2] for x in slp)))
        else: rep["ละไว้"].append("plate เอียง %d แผ่น จัดเป็นบันไดไม่ได้ (ทิศ %s)" % (len(fls), dirs))
    # ---------------- line loads on RC beams: walls and user loads
    walls, user, cpl = [], [], {}
    runs = collections.defaultdict(list)
    for lc in M["cases"]:
        if lc not in ("DL", "LL"): continue
        for (i, d, v) in M["bload"].get(lc, []):
            if i not in e2line or d != "GZ": continue
            if abs(v[1] - v[3]) > 1e-6 or v[0] > 1e-6 or v[2] < 1 - 1e-6: rep["ละไว้"].append("BEAMLOAD elem %d ไม่ใช่แรงแผ่สม่ำเสมอเต็มชิ้น" % i); continue
            l = out_lines.get(e2line[i])
            if not l: continue
            a, b = P[E[i]["n"][0]], P[E[i]["n"][1]]; s0, s1 = sorted((a[0], b[0]) if l["orient"] == "x" else (a[1], b[1]))
            runs[(l["id"], lc, -v[1])].append((s0, s1))
    for (lid, lc, w), segs in sorted(runs.items()):
        segs.sort(); m = [list(segs[0])]
        for s in segs[1:]:
            if s[0] <= m[-1][1] + EPS: m[-1][1] = max(m[-1][1], s[1])
            else: m.append(list(s))
        for s0, s1 in m:
            if lc == "DL" and abs(w - 630) < 1 or lc == "DL" and abs(w - 1260) < 1:
                walls.append([lid, _r(s0), _r(s1), _r(w, 1), "10" if w < 1000 else "20", "ผนัง %d ซม. จากไฟล์ .mgt (%.0f กก./ม.)" % (10 if w < 1000 else 20, w)])
            else:
                user.append(dict(line=lid, kind="u", case="D" if lc == "DL" else "L", s1=_r(s0), s2=_r(s1), w=_r(w, 1)))
    # ---------------- steel roof → reactions on the top RC level
    zt_rc = LV[-1]
    st_el = {i: e for i, e in beams.items() if is_steel(e) and min(P[e["n"][0]][2], P[e["n"][1]][2]) >= zt_rc - EPS}
    if st_el:
        rc_nodes = {n for e in beams.values() if not is_steel(e) for n in e["n"]}
        used = sorted({n for e in st_el.values() for n in e["n"]}); nid = {n: j for j, n in enumerate(used)}
        el, ekey = [], []
        for i, e in sorted(st_el.items()):
            pr = MG.sec_props(S[e["pro"]], M["mats"][e["mat"]]); el.append(dict(n1=nid[e["n"][0]], n2=nid[e["n"][1]], rel=list(M["rls"].get(i, [])), **pr)); ekey.append(i)
        sup = {nid[n]: [True] * 6 for n in used if n in rc_nodes}
        cases = {}
        for lc in ("Self", "DL", "LL"):
            ed = {}
            for j, i in enumerate(ekey):
                w = 0.0
                if M["sw"].get(lc): w -= el[j]["A"] * M["mats"][E[i]["mat"]]["den"]
                for (ii, d, v) in M["bload"].get(lc, []):
                    if ii == i and d == "GZ": w += v[1]
                if w: ed[j] = np.array([0.0, 0.0, w])
            cases[lc] = dict(elem=ed)
        R = frame3d.solve([P[n] for n in used], el, sup, cases)
        tot = collections.defaultdict(float)
        for n in used:
            if n not in rc_nodes: continue
            x, y, z = P[n]
            rz = {lc: float(R[lc]["R"][nid[n]][2]) if "R" in R[lc] else None for lc in cases}
            if any(v is None for v in rz.values()): break
            D = rz["Self"] + rz["DL"]; L = rz["LL"]
            hit = [l for l in out_lines.values() if l.get("lev", 1) == kz[_r(zt_rc)] and (l["orient"] == "x" and abs(l["fixed"] - y) < EPS and l["a"] - EPS <= x <= l["b"] + EPS or l["orient"] == "y" and abs(l["fixed"] - x) < EPS and l["a"] - EPS <= y <= l["b"] + EPS)]
            if not hit: rep["หลังคา"].append("แรงจากหลังคาเหล็กที่ (%.2f, %.2f) ไม่มีคานรับ" % (x, y)); continue
            l = hit[0]; pos = _r(x if l["orient"] == "x" else y)
            cc = col_at(x, y, z)
            if cc:                                                 # on a column: straight into the column top (edits.cpl)
                q = cpl.setdefault(cc, {"D": 0.0, "L": 0.0}); q["D"] = _r(q["D"] + D, 1); q["L"] = _r(q["L"] + L, 1); tot["D"] += D; tot["L"] += L; continue
            for cs_, P_ in (("D", D), ("L", L)):
                if abs(P_) > 0.5:
                    user.append(dict(id="RF%d%s" % (n, cs_), line=l["id"], kind="p", case=cs_, pos=pos, P=_r(P_, 1))); tot[cs_] += P_
        rep["หลังคา"].append("โครงหลังคาเหล็ก %d ชิ้น (เหนือ +%.2f) คิดแยก ยึดแน่นที่จุดต่อ ค.ส.ล. → แรงลงคาน: DL+Self %.0f กก., LL %.0f กก. (point load)" % (len(st_el), zt_rc, tot["D"], tot["L"]))
    # ---------------- project.json
    xs = sorted({v[0] for v in cols.values()}); ys = sorted({v[1] for v in cols.values()})
    gx = {str(j + 1): x for j, x in enumerate(xs)}; gy = {chr(65 + j) if j < 26 else "A%d" % j: y for j, y in enumerate(ys)}
    col_grid = {c: [k for k, v in gy.items() if v == p[1]][0] + [k for k, v in gx.items() if v == p[0]][0] for c, p in cols.items()}
    lv_name = {1: "ชั้น 1 (คานคอดิน)", len(LV): "หลังคา ค.ส.ล."}
    plan_levels = [dict(k=kz[z], name=lv_name.get(kz[z], "ชั้น %d" % kz[z]), z=_r(z), plan=None, title=".mgt +%.2f" % z) for z in LV]
    L1 = [out_lines[i] for i in order if i in out_lines and "lev" not in out_lines[i]]
    upper = {}
    for z in LV[1:]:
        k = kz[z]
        upper[str(k)] = dict(lines=[out_lines[i] for i in order if i in out_lines and out_lines[i].get("lev") == k], slabs=slabs[k],
                             order=[i for i in order if i in out_lines and out_lines[i].get("lev") == k], cols=sorted(c for c in cols if col_top[c] >= k), new_cols=[])
    proj = dict(cantilevers=[], eccentric=[], assumed_cols=[], dropped=[], cols=cols, lines=L1, order=[i for i in order if i in out_lines and "lev" not in out_lines[i]],
                slabs=slabs[1], grids={"X": gx, "Y": gy, "auto": True}, col_grid=col_grid, sheets=[], col_dims=col_dims, sec=sec,
                scope=dict(roof_sheet=False, upper_sheet=True, foundation_sheet=False, arch_sheet=False, roof=False, levels=True),
                planted_cols=[], plan_levels=plan_levels, upper=upper, col_top=col_top, walls=walls, walls_src="plan", stairs=stairs,
                meta=dict(project=os.path.splitext(os.path.basename(mgt))[0].split("-", 1)[-1], source=os.path.basename(mgt) + " (.mgt)",
                          mgt_import=dict(levels=LV, n_nodes=len(P), n_elems=len(E))))
    cm = next((m for m in M["mats"].values() if m["type"] == "CONC"), None); fc = None
    if cm:
        import re as _re
        mm_ = _re.match(r"[Cc]\s*(\d{3})$", cm["name"].strip())
        fc = int(mm_.group(1)) if mm_ and 150 <= int(mm_.group(1)) <= 500 else round((cm["E"] / 1e4 / 15100) ** 2)
    fl_q = [s for k in slabs for s in slabs[k]]
    sdl = collections.Counter(int(round(s["qD"] - 240)) for s in fl_q if s["kind"] in ("plank", "twoway")).most_common(1)
    llc = collections.Counter(int(round(s["qL"])) for s in fl_q).most_common(1)
    par = dict(frame_ig="gross", plan_ok=True, **({"fc": float(fc)} if fc else {}), **({"SDL": float(sdl[0][0])} if sdl else {}), **({"LL": float(llc[0][0])} if llc else {}))
    if stairs:
        st_ll = [pq[x[0]][1] for x in slp]
        if st_ll: par["LL_stair"] = float(round(np.mean(st_ll)))
    zbase = min(v[0] for v in crange.values())
    if zbase < LV[0] - 0.55: par["ftg_base"] = _r(zbase - 0.5)                    # column bases of the .mgt model = footing tops (footing 0.50 m thick)
    colfix = {c: dict(b=d[0], h=d[1], n=4 if max(d) <= 25 else 8, db=12, td=6, ts=0.15) for c, d in col_dims.items()}      # keep the .mgt column sizes (same frame stiffness)
    rep["เสา"].append("ล็อกหน้าตัดเสาตามไฟล์ .mgt ทุกต้น (edits.col) เพื่อให้ความแข็งโครงเท่ากัน — ถ้าต้องการให้สกิลขยายเสาเอง ลบค่าในหน้าต่างเสาแล้ว Run ; ฐานเสาในไฟล์ .mgt +%.2f → ฐานรากล่าง %.2f ม." % (zbase, zbase - 0.5))
    pedfix = {}
    for p_ in keys:                                                                      # pedestal (below the ground beams) of its own size in the .mgt model
        c = CID[p_]; low = [s_ for s_ in cg[p_] if s_[1] <= LV[0] + EPS]
        if low:
            sc = S[E[low[0][2]]["pro"]]; bh = [int(round(sc["b"] * 100)), int(round(sc["h"] * 100))]
            if bh != col_dims[c]: pedfix[c] = dict(b=bh[0], h=bh[1], n=4 if max(bh) <= 25 else 8, db=12, td=6, ts=0.15)
    if pedfix: rep["เสา"].append("ตอม่อ (ใต้คานคอดิน) ตามไฟล์ .mgt: %s" % ", ".join("%s %d×%d" % (c, v["b"], v["h"]) for c, v in pedfix.items()))
    edits = dict(sec={}, delete={}, user=user, par=par, cs=cs_out, cpl=cpl, col=colfix, ped=pedfix)
    json.dump(proj, open(os.path.join(wd, "project.json"), "w"), ensure_ascii=False, indent=1)
    json.dump(edits, open(os.path.join(wd, "edits.json"), "w"), ensure_ascii=False, indent=1)
    # report
    md = ["# นำเข้าโมเดล .mgt: %s" % os.path.basename(mgt), "",
          "- ระดับ: %s" % ", ".join("%s +%.2f" % (q["name"], q["z"]) for q in plan_levels),
          "- เสา %d ต้น · คาน %d แนว · พื้น %d แผ่น · พื้นยื่น %d · บันได %d · ผนัง %d ช่วง · แรงผู้ใช้ %d รายการ" % (len(cols), len(out_lines), sum(len(v) for v in slabs.values()), len(cs_out), len(stairs), len(walls), len(user)),
          "- ตั้งค่า: %s" % json.dumps(par, ensure_ascii=False), ""]
    for k_, v_ in rep.items():
        md.append("## " + k_); md += ["- " + x for x in v_]; md.append("")
    open(os.path.join(wd, "import_report.md"), "w").write("\n".join(md))
    return proj, edits, rep


if __name__ == "__main__":
    p, e, r = convert(sys.argv[1], sys.argv[2])
    print(open(os.path.join(sys.argv[2], "import_report.md")).read())
