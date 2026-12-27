# -*- coding: utf-8 -*-
"""text model (.mgt) reader + re-analysis with the skill's 3D frame solver (frame3d.py).

  python3 mgt_model.py model.mgt [Beam_Force.xls] [outdir]

Reads *NODE, *ELEMENT (BEAM / PLATE), *MATERIAL, *SECTION (SB rectangle, B box by name HxBxt), *THICKNESS,
*CONSTRAINT, *FRAME-RLS, *STLDCASE, *SELFWEIGHT, *BEAMLOAD (UNILOAD), *PRESSURE (plates), *FLOADTYPE / *FLOORLOAD,
*LOADCOMB.  Units: the file's *UNIT (kgf, m expected).

Analysis = frame3d with every BEAM element (gross Ig, as an FE program without stiffness modifiers) ; plates are NOT stiffness
elements here: their self weight and pressure are passed to the beams around them —
  flat plates: the plate's own load goes to the panel of beams around it (two-way, 45°) ;
  sloped plates (stairs): each flight's load goes half / half to the beams at its two ends ;
floor loads (*FLOORLOAD) one-way / two-way to the polygon edges as FE programs do.  Element loads are applied on 8
sub-elements per beam, so trapezoids / triangles are followed.

Output (outdir): compare.json + compare.csv — per .mgt beam element and end (I / J): My of the source program and of the skill for
Self, DL, LL and 1.4D + 1.7L, the difference, and notes (plate slab / stair / steel)."""
import sys, os, json, math, re, collections
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frame3d


def read_mgt(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8", "cp874", "latin-1"):
        try: txt = raw.decode(enc); break
        except UnicodeDecodeError: continue
    B = collections.defaultdict(list); cur = None; stld = None
    for l in txt.splitlines():
        if l.startswith("*"):
            key = l.split(";")[0].strip()
            if key.upper().startswith("*USE-STLD"): stld = key.split(",", 1)[1].strip(); cur = None; continue
            cur = (key.split()[0].upper(), stld if key.split()[0].upper() in ("*BEAMLOAD", "*PRESSURE", "*SELFWEIGHT", "*CONLOAD", "*WIND") else None)
            B[cur].append([]); continue
        if cur is None or not l.strip() or l.lstrip().startswith(";"): continue
        B[cur][-1].append(l)
    return B


def rows(B, name, lc=None):
    out = []
    for blk in B.get((name, lc), []): out += blk
    return out


def parse(path):
    B = read_mgt(path)
    S = lambda r: [x.strip() for x in r.split(",")]
    nodes = {int(S(r)[0]): tuple(float(v) for v in S(r)[1:4]) for r in rows(B, "*NODE")}
    els = {}
    for r in rows(B, "*ELEMENT"):
        f = S(r); i = int(f[0]); t = f[1].upper()
        if t == "BEAM": els[i] = dict(t="BEAM", mat=int(f[2]), pro=int(f[3]), n=[int(f[4]), int(f[5])], ang=float(f[6] or 0))
        elif t == "PLATE": els[i] = dict(t="PLATE", mat=int(f[2]), pro=int(f[3]), n=[int(v) for v in f[4:8] if v and int(v) > 0])
    mats = {}
    for r in rows(B, "*MATERIAL"):
        f = S(r); E = float(f[-1]) if f[-1] else 0.0
        mats[int(f[0])] = dict(type=f[1].upper(), name=f[2], E=E, nu=0.3 if f[1].upper() == "STEEL" else 0.2,
                               den=7850.0 if f[1].upper() == "STEEL" else 2400.0)
    secs = {}
    for r in rows(B, "*SECTION"):
        f = S(r)
        try: i = int(f[0])
        except ValueError: continue
        shape = f[12].upper() if len(f) > 12 else ""; nm = f[2]
        d = dict(name=nm, shape=shape)
        if shape == "SB" and f[13] == "2":
            h, b = float(f[14]), float(f[15]); d.update(h=h, b=b)
        elif shape == "B":
            m = re.search(r"(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)", (f[15] if f[13] == "1" and len(f) > 15 else nm))
            if f[13] == "2": H, Bw, tw, tf = float(f[14]), float(f[15]), float(f[16]), float(f[17])
            elif m: H, Bw, tw = float(m.group(1)) / 1000, float(m.group(2)) / 1000, float(m.group(3)) / 1000; tf = tw
            else: continue
            d.update(box=(H, Bw, tw, tf))
        elif shape == "SR" and f[13] == "2":
            d.update(dia=float(f[14]))
        secs[i] = d
    thk = {}
    for r in rows(B, "*THICKNESS"):
        f = S(r)
        try: thk[int(f[0])] = float(f[4])
        except (ValueError, IndexError): pass
    sup = {}
    for r in rows(B, "*CONSTRAINT"):
        f = S(r)
        for part in f[0].split():
            m = re.match(r"(\d+)to(\d+)(?:by(\d+))?", part)
            ids = range(int(m.group(1)), int(m.group(2)) + 1, int(m.group(3) or 1)) if m else [int(part)]
            for n in ids: sup[n] = [c == "1" for c in f[1]]
    rls = {}; rr = rows(B, "*FRAME-RLS")
    for k in range(0, len(rr) - 1, 2):
        f1, f2 = S(rr[k]), S(rr[k + 1])
        idx = [i for i, c in enumerate(f1[2]) if c == "1"] + [6 + i for i, c in enumerate(f2[0]) if c == "1"]
        for e in f1[0].split(): rls[int(e)] = idx
    cases = [S(r)[0] for r in rows(B, "*STLDCASE")]
    sw = {lc: True for lc in cases if rows(B, "*SELFWEIGHT", lc)}
    bload = collections.defaultdict(list)
    for lc in cases:
        for r in rows(B, "*BEAMLOAD", lc):
            f = S(r)
            if f[2].upper() != "UNILOAD": continue
            vals = [float(x or 0) for x in f[10:18]]
            for e in f[0].split():
                bload[lc].append((int(e), f[3].upper(), vals))
    press = collections.defaultdict(list)
    for lc in cases:
        for r in rows(B, "*PRESSURE", lc):
            f = S(r)
            if f[2].upper() != "PLATE" or f[3].upper() != "FACE": continue
            for e in f[0].split(): press[lc].append((int(e), f[4].upper(), float(f[9] or 0)))
    ftype = {}; fr = rows(B, "*FLOADTYPE")
    for k in range(0, len(fr) - 1, 2):
        nm = S(fr[k])[0]; f = S(fr[k + 1]); ld = []
        for j in range(0, len(f) - 1, 3):
            if f[j]: ld.append((f[j], float(f[j + 1])))
        ftype[nm] = ld
    floads = []
    for r in rows(B, "*FLOORLOAD"):
        f = S(r)
        floads.append(dict(type=f[0], dist=int(f[1]), ang=float(f[2] or 0), nodes=[int(x) for x in f[12:] if x]))
    combs = []
    for r in rows(B, "*LOADCOMB"):
        f = S(r)
        if f[0].upper().startswith("NAME="): combs.append(dict(name=f[0].split("=", 1)[1], terms=[])); continue
        if combs: combs[-1]["terms"] += [(f[j + 1], float(f[j + 2])) for j in range(0, len(f) - 2, 3) if f[j] in ("ST", "CB")]
    story = []
    for r in rows(B, "*STORY"):
        f = S(r); story.append((f[0].split("=")[1], float(f[1])))
    return dict(nodes=nodes, els=els, mats=mats, secs=secs, thk=thk, sup=sup, rls=rls, cases=cases, sw=sw, bload=bload,
                press=press, ftype=ftype, floads=floads, combs=combs, story=story)


def sec_props(s, mat):
    E = mat["E"]; G = E / (2 * (1 + mat["nu"]))
    if "h" in s:
        b, h = s["b"], s["h"]; A = b * h; a, c = max(b, h), min(b, h)
        J = a * c ** 3 * (1 / 3 - 0.21 * c / a * (1 - c ** 4 / (12 * a ** 4)))
        return dict(E=E, G=G, A=A, Iy=b * h ** 3 / 12, Iz=h * b ** 3 / 12, J=J)
    if "box" in s:
        H, Bw, tw, tf = s["box"]; A = H * Bw - (H - 2 * tf) * (Bw - 2 * tw)
        Iy = (Bw * H ** 3 - (Bw - 2 * tw) * (H - 2 * tf) ** 3) / 12; Iz = (H * Bw ** 3 - (H - 2 * tf) * (Bw - 2 * tw) ** 3) / 12
        J = 2 * tw * tf * (H - tf) ** 2 * (Bw - tw) ** 2 / (H * tw + Bw * tf - tw ** 2 - tf ** 2)
        return dict(E=E, G=G, A=A, Iy=Iy, Iz=Iz, J=J)
    if "dia" in s:
        d = s["dia"]; A = math.pi * d * d / 4; I = math.pi * d ** 4 / 64
        return dict(E=E, G=G, A=A, Iy=I, Iz=I, J=2 * I)
    return None


def analyse(M, nsub=8):
    P = M["nodes"]; E_ = M["els"]
    beams = {i: e for i, e in E_.items() if e["t"] == "BEAM"}
    plates = {i: e for i, e in E_.items() if e["t"] == "PLATE"}
    used = sorted({n for e in beams.values() for n in e["n"]})
    nid = {n: k for k, n in enumerate(used)}; nodes = [P[n] for n in used]
    elems, emap, horiz = [], {}, {}
    for i, e in sorted(beams.items()):
        s = M["secs"].get(e["pro"]); mat = M["mats"][e["mat"]]; pr = sec_props(s, mat) if s else None
        if pr is None: continue
        a, b = P[e["n"][0]], P[e["n"][1]]
        hz = abs(a[2] - b[2]) < 1e-6; horiz[i] = hz
        rel = M["rls"].get(i, [])
        k = nsub if hz else 1
        chain = [nid[e["n"][0]]]
        for j in range(1, k):
            t = j / k; nodes.append(tuple(a[q] + (b[q] - a[q]) * t for q in range(3))); chain.append(len(nodes) - 1)
        chain.append(nid[e["n"][1]])
        first = len(elems)
        for j in range(k):
            r_ = [q for q in rel if q < 6] if j == 0 else []
            r_ += [q for q in rel if q >= 6] if j == k - 1 else []
            elems.append(dict(n1=chain[j], n2=chain[j + 1], rel=r_, **pr))
        emap[i] = (first, len(elems) - 1, k, s, mat)
    # ---- loads per case: line loads on .mgt elements as functions of t in [0, 1] (global wz kg/m)
    LD = collections.defaultdict(lambda: collections.defaultdict(list))   # case -> elem -> [(t0, t1, w0, w1, dir)]
    nodal = collections.defaultdict(lambda: collections.defaultdict(lambda: np.zeros(6)))
    for lc in M["cases"]:
        if M["sw"].get(lc):
            for i, (f0, f1, k, s, mat) in emap.items():
                A = elems[f0]["A"]; LD[lc][i].append((0.0, 1.0, -A * mat["den"], -A * mat["den"], "GZ"))
        for (i, d, v) in M["bload"].get(lc, []):
            if i in emap: LD[lc][i].append((v[0], v[2], v[1], v[3], d))
    notes = collections.defaultdict(set)
    # beam elements lying on a segment p-q (both nodes on it)
    bseg = [(i, P[e["n"][0]], P[e["n"][1]]) for i, e in beams.items() if i in emap and horiz.get(i)]
    def on_seg(p, q, r, tol=1e-3):
        pq = np.subtract(q, p); L2 = float(pq @ pq)
        if L2 < 1e-12: return None
        t = float(np.subtract(r, p) @ pq) / L2
        return t if -tol <= t <= 1 + tol and np.linalg.norm(np.subtract(p, r) + t * pq) < 0.01 else None
    def edge_load(lc, p, q, prof):
        """prof(s) = kg/m along the edge p→q at s (m from p) ; applied to every beam element lying on the edge"""
        L = math.dist(p, q); hit = False
        for i, a, b in bseg:
            ta, tb = on_seg(p, q, a), on_seg(p, q, b)
            if ta is None or tb is None or abs(ta - tb) < 1e-6: continue
            hit = True; f0, f1, k, _, _ = emap[i]
            for j in range(k):
                t0, t1 = j / k, (j + 1) / k
                sa, sb = (ta + (tb - ta) * t0) * L, (ta + (tb - ta) * t1) * L
                LD[lc][i].append((t0, t1, -prof(sa), -prof(sb), "GZ"))
        return hit
    def panel_two_way(lc, poly, q, tag):
        """rectangle (axis-aligned) poly with uniform q (kg/m², down +) → trapezoids (45°) to its 4 edges"""
        xs = [p[0] for p in poly]; ys = [p[1] for p in poly]; z = poly[0][2]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys); Lx, Ly = x1 - x0, y1 - y0; h = min(Lx, Ly) / 2
        def tri(L):
            return lambda s: q * min(s, L - s, h)
        ok = True
        ok &= edge_load(lc, (x0, y0, z), (x1, y0, z), tri(Lx)); ok &= edge_load(lc, (x0, y1, z), (x1, y1, z), tri(Lx))
        ok &= edge_load(lc, (x0, y0, z), (x0, y1, z), tri(Ly)); ok &= edge_load(lc, (x1, y0, z), (x1, y1, z), tri(Ly))
        return ok
    def panel_one_way(lc, poly, q, ang):
        p = poly; d = np.subtract(p[1], p[0]); d /= np.linalg.norm(d)
        if abs(ang) > 1e-6:
            c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang)); d = np.array([c * d[0] - s * d[1], s * d[0] + c * d[1], 0.0])
        n = len(p); ok = True
        span = abs(float(np.subtract(p[2], p[1]) @ d)) if n == 4 else 0.0
        for j in range(n):
            a, b = p[j], p[(j + 1) % n]; ev = np.subtract(b, a); ev /= np.linalg.norm(ev)
            if abs(float(ev @ d)) < 0.2:                         # edge across the load direction: receives half the span
                sp = max(abs(float(np.subtract(p[k_], a) @ d)) for k_ in range(n))
                ok &= edge_load(lc, a, b, lambda s, w=q * sp / 2: w)
        return ok
    # floor loads
    for fl in M["floads"]:
        poly = [P[n] for n in fl["nodes"]]
        for lc, v in M["ftype"].get(fl["type"], []):
            q = -v
            ok = panel_two_way(lc, poly, q, fl["type"]) if fl["dist"] == 2 else panel_one_way(lc, poly, q, fl["ang"])
    # plates: self weight (cases with SELFWEIGHT) + pressures → panels of beams around them
    def plate_geo(e):
        pts = [P[n] for n in e["n"]]; zs = [p[2] for p in pts]
        a = 0.0
        for j in range(len(pts)):
            x1, y1 = pts[j][0], pts[j][1]; x2, y2 = pts[(j + 1) % len(pts)][0], pts[(j + 1) % len(pts)][1]; a += x1 * y2 - x2 * y1
        flat = max(zs) - min(zs) < 1e-6
        area = abs(a) / 2 if flat else 0.0
        if not flat:                                            # true area of a sloped quad
            v = np.cross(np.subtract(pts[2], pts[0]), np.subtract(pts[3 % len(pts)], pts[1])); area = float(np.linalg.norm(v)) / 2
        return pts, flat, area
    pq = collections.defaultdict(lambda: collections.defaultdict(float))   # case -> plate -> load (kg/m², down +)
    for lc in M["cases"]:
        if M["sw"].get(lc):
            for i, e in plates.items(): pq[lc][i] += M["thk"].get(e["pro"], 0.0) * M["mats"][e["mat"]]["den"]
        for (i, d, v) in M["press"].get(lc, []):
            if i in plates and d == "GZ": pq[lc][i] += -v
    # flat plates → panel (rectangle of beams around the plate's centre at its level)
    xb = [(a, b) for i, a, b in bseg if abs(a[1] - b[1]) < 1e-6]; yb = [(a, b) for i, a, b in bseg if abs(a[0] - b[0]) < 1e-6]
    def panel_of(c):
        x, y, z = c
        dn = [a[1] for a, b in xb if abs(a[2] - z) < 1e-3 and min(a[0], b[0]) - 1e-6 <= x <= max(a[0], b[0]) + 1e-6 and a[1] <= y + 1e-6]
        up = [a[1] for a, b in xb if abs(a[2] - z) < 1e-3 and min(a[0], b[0]) - 1e-6 <= x <= max(a[0], b[0]) + 1e-6 and a[1] >= y - 1e-6]
        lf = [a[0] for a, b in yb if abs(a[2] - z) < 1e-3 and min(a[1], b[1]) - 1e-6 <= y <= max(a[1], b[1]) + 1e-6 and a[0] <= x + 1e-6]
        rt = [a[0] for a, b in yb if abs(a[2] - z) < 1e-3 and min(a[1], b[1]) - 1e-6 <= y <= max(a[1], b[1]) + 1e-6 and a[0] >= x - 1e-6]
        if not (dn and up and lf and rt): return None
        return (max(lf), min(rt), max(dn), min(up), z)
    def cant_load(lc, pts, W):
        """flat plate outside any beam panel (cantilever slab / canopy): its load as a line load on the nearest parallel beam
        over the plate's width (the torsion it brings is not modelled)"""
        x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts); y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts); z = pts[0][2]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; best = None
        for a, b in xb:
            if abs(a[2] - z) < 1e-3 and min(a[0], b[0]) - 1e-6 <= cx <= max(a[0], b[0]) + 1e-6:
                d = abs(a[1] - cy)
                if best is None or d < best[0]: best = (d, (x0, a[1], z), (x1, a[1], z), x1 - x0)
        for a, b in yb:
            if abs(a[2] - z) < 1e-3 and min(a[1], b[1]) - 1e-6 <= cy <= max(a[1], b[1]) + 1e-6:
                d = abs(a[0] - cx)
                if best is None or d < best[0]: best = (d, (a[0], y0, z), (a[0], y1, z), y1 - y0)
        if not best or best[0] > 2.5 or best[3] < 1e-6: return False
        return edge_load(lc, best[1], best[2], lambda s_, w=W / best[3]: w)
    panels = collections.defaultdict(lambda: collections.defaultdict(float)); lost = collections.defaultdict(float)
    flights = collections.defaultdict(list)
    for i, e in plates.items():
        pts, flat, area = plate_geo(e)
        c = tuple(np.mean(pts, axis=0))
        if flat:
            pn = panel_of(c)
            for lc in M["cases"]:
                if pq[lc].get(i):
                    if pn: panels[lc][pn] += pq[lc][i] * area
                    elif not cant_load(lc, pts, pq[lc][i] * area): lost[lc] += pq[lc][i] * area
        else:
            flights[round(c[0], 1) if abs(pts[0][1] - pts[1][1]) > abs(pts[0][0] - pts[1][0]) else round(c[1], 1)].append((i, pts, area))
    for lc, pd in panels.items():
        for pn, W in pd.items():
            x0, x1, y0, y1, z = pn; A = (x1 - x0) * (y1 - y0)
            if A > 1e-6: panel_two_way(lc, [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], W / A, "plate")
    # stair flights: each sloped plate's load half to the lowest, half to the highest beam it can reach along its edges
    for key, fl in flights.items():
        for lc in M["cases"]:
            W = sum(pq[lc].get(i, 0.0) * a for i, pts, a in fl)
            if W <= 0: continue
            allp = [p for _, pts, _ in fl for p in pts]; zlo, zhi = min(p[2] for p in allp), max(p[2] for p in allp)
            for zz in (zlo, zhi):
                ends = [p for p in allp if abs(p[2] - zz) < 1e-6]
                if len(ends) < 2: lost[lc] += W / 2; continue
                p, q = min(ends), max(ends); L = max(math.dist(p, q), 1e-6)
                if not edge_load(lc, p, q, lambda s, w=W / 2 / L: w):     # no beam there (ground / landing edge): to the nearest nodes
                    lost[lc] += W / 2
    # ---- solve
    cases = {}
    for lc in M["cases"]:
        el = {}
        for i, lst in LD[lc].items():
            f0, f1, k, _, _ = emap[i]
            for j in range(k):
                t0, t1 = j / k, (j + 1) / k; tm = (t0 + t1) / 2; w = 0.0
                for (a, b, w0, w1, d) in lst:
                    if a - 1e-9 <= tm <= b + 1e-9 and d == "GZ":
                        w += w0 + (w1 - w0) * ((tm - a) / (b - a) if b > a else 0.0)
                if w: el[f0 + j] = el.get(f0 + j, np.zeros(3)) + np.array([0.0, 0.0, w])
        cases[lc] = dict(elem=el)
    sup = {nid[n]: v for n, v in M["sup"].items() if n in nid}
    R = frame3d.solve(nodes, elems, sup, cases)
    out = {}
    for lc in M["cases"]:
        out[lc] = {i: dict(MI=R[lc]["el"][f0]["M0"], MJ=R[lc]["el"][f1]["M1"], VI=R[lc]["el"][f0]["V0"]) for i, (f0, f1, k, s, mat) in emap.items()}
    return out, emap, horiz, dict(lost=dict(lost), nsub=nsub)


def read_beam_force(path):
    import xlrd
    sh = xlrd.open_workbook(path).sheet_by_index(0)
    hdr = None; F = collections.defaultdict(dict)
    for r in range(sh.nrows):
        v = sh.row_values(r)
        if "Elem" in v and "Load" in v: hdr = {str(h).split("\n")[0].strip(): j for j, h in enumerate(v)}; continue
        if hdr is None or not v[hdr["Elem"]]: continue
        try: el = int(v[hdr["Elem"]])
        except ValueError: continue
        part = str(v[hdr["Part"]]); end = "I" if part.startswith("I") else ("J" if part.startswith("J") else part)
        F[(el, end)][str(v[hdr["Load"]]).strip()] = dict(My=float(v[hdr["Moment-y"]]), Fz=float(v[hdr["Shear-z"]]), N=float(v[hdr["Axial"]]))
    return F


if __name__ == "__main__":
    mgt = sys.argv[1]; bf = sys.argv[2] if len(sys.argv) > 2 else None; od = sys.argv[3] if len(sys.argv) > 3 else os.path.dirname(os.path.abspath(mgt))
    M = parse(mgt); res, emap, horiz, info = analyse(M)
    print("nodes", len(M["nodes"]), "elements", len(M["els"]), "cases", M["cases"], "lost load (no beam found)", {k: round(v) for k, v in info["lost"].items()})
    json.dump(dict(cases=M["cases"], combs=M["combs"], story=M["story"], res={lc: {str(i): v for i, v in d.items()} for lc, d in res.items()}, info=info),
              open(os.path.join(od, "skill_frame_results.json"), "w"), indent=1)
