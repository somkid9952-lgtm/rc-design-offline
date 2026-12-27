# -*- coding: utf-8 -*-
"""Complete hip-roof framing geometry (plan coords x = grid A..D, y = grid 1..5; z up).
Faces of the L-shaped hip roof (slope 25 deg, eave overhang 1.30 m), every rafter @1.00 m (common + jack rafters
cut at hips / valley / ridge), every purlin @1.00 m measured on the slope (cut at hips / valleys), ridges, hips,
valleys, CS ridge posts, assumed king-post trusses and the veranda canopy lattice."""
import math
import numpy as np
from engine import *

ZR_ = GEO["z_roof"]
if not ROOF_AUTO:
    o_ = OV; Z0 = ZR_ + 0.20; ZE = Z0 - OV * TAN
    XA_, XD_, XB_, Y4_, Y5_ = X["A"], X["D"], X["B"], Y["4"], Y["5"]
    P1, P2, P3, P4, P5, P6 = (XA_ - o_, -o_), (XD_ + o_, -o_), (XD_ + o_, Y5_ + o_), (XB_ - o_, Y5_ + o_), (XB_ - o_, Y4_ + o_), (XA_ - o_, Y4_ + o_)
    RA, RB, WA, WB = (XR1, YR1a), (XR1, YR1b), (XR2, YR2a), (XR2, YR2b)
    # face polygon, eave edge (a -> b) ; the face lies on the inward side of the eave
    FACES = {"S": [P1, P2, RA], "E": [P2, P3, WB, WA, RB, RA], "N": [P3, P4, WB], "W2": [P4, P5, WA, WB],
             "N1": [P5, P6, RB, WA], "W": [P6, P1, RA, RB]}
    EAVE = {k: (v[0], v[1]) for k, v in FACES.items()}
    FACE_NAME = {"S": "ผืนปลายปั้นหยาแนว 1", "E": "ผืนด้านแนว D", "N": "ผืนปลายปั้นหยาแนว 5", "W2": "ผืนด้านแนว B (ปีกโรงจอดรถ)",
                 "N1": "ผืนด้านแนว 4 (ช่วง A-B)", "W": "ผืนด้านแนว A"}
    def _frame(fk):
        a, b = (np.array(p, float) for p in EAVE[fk])
        t = (b - a) / np.linalg.norm(b - a); n = np.array([-t[1], t[0]])
        poly = np.array(FACES[fk], float); c = poly.mean(axis=0)
        if np.dot(c - a, n) < 0: n = -n                        # inward normal
        return a, b, t, n
    def hz(p, fk):
        a, b, t, n = _frame(fk)
        return round(ZE + max(0.0, float(np.dot(np.array(p, float) - a, n))) * TAN, 4)
    TRIS = []
    for fk, poly in FACES.items():
        piv = poly[0]
        for i in range(1, len(poly) - 1):
            TRIS.append([[piv[0], piv[1], hz(piv, fk)], [poly[i][0], poly[i][1], hz(poly[i], fk)], [poly[i + 1][0], poly[i + 1][1], hz(poly[i + 1], fk)]])
    ROOF_GEOM = dict(ridges=[(RA, RB), (WA, WB)], hips=[(P1, RA), (P2, RA), (P6, RB), (RB, WA), (P3, WB), (P4, WB)], valleys=[(P5, WA)],
                     outline=[P1, P2, P3, P4, P5, P6])
    ROOF_GEOM["hips_all"] = ROOF_GEOM["hips"] + ROOF_GEOM["valleys"]

    def zpt(p):   # roof surface height at a plan point: orthogonal straight skeleton = L-infinity distance to the outline
        x, y = p
        dN = max(max(0.0, x - P5[0]), max(0.0, P5[1] - y))      # notch quadrant x <= xb-o, y >= y4+o (inner corner P5)
        d = min(x - P1[0], P2[0] - x, y - P1[1], P3[1] - y, dN)
        return ZE + max(0.0, d) * TAN

    def _cross(u, v): return u[0] * v[1] - u[1] * v[0]
    def _hits(A, D, poly):
        """parameters t where the line A + tD crosses the polygon boundary"""
        ts = []
        n = len(poly)
        for i in range(n):
            p, q = np.array(poly[i], float), np.array(poly[(i + 1) % n], float); e = q - p
            den = _cross(D, e)
            if abs(den) < 1e-12: continue
            t = _cross(p - A, e) / den; s = _cross(p - A, D) / den
            if -1e-9 <= s <= 1 + 1e-9: ts.append(t)
        return sorted(set(round(t, 9) for t in ts))
    def _inside(pt, poly):
        x, y = pt; c = False; n = len(poly)
        for i in range(n):
            (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
        return c

    MEM = []
    def mem(id_, member, sec, a, b, kind):
        a = tuple(float(v) for v in a); b = tuple(float(v) for v in b)
        L = math.dist(a, b)
        if L < 0.05: return
        MEM.append(dict(id=id_, member=member, kind=kind, section=secname(sec), w=sec[0] / 100, h=sec[1] / 100,
                        a=[round(v, 3) for v in a], b=[round(v, 3) for v in b], length=round(L, 3)))
    def P3_(p, fk): return (p[0], p[1], hz(p, fk))

    # ridges / hips / valleys (top of rafters level)
    for i, (p, q) in enumerate(ROOF_GEOM["ridges"]):
        mem("RG-%d" % (i + 1), "อกไก่ (Ridge)", STEEL["ridge"]["sec"], (p[0], p[1], zpt(p)), (q[0], q[1], zpt(q)), "ridge")
    for i, (p, q) in enumerate(ROOF_GEOM["hips"]):
        mem("HP-%d" % (i + 1), "ตะเข้สัน (Hip)", STEEL["ridge"]["sec"], (p[0], p[1], zpt(p)), (q[0], q[1], zpt(q)), "hip")
    for i, (p, q) in enumerate(ROOF_GEOM["valleys"]):
        mem("VL-%d" % (i + 1), "ตะเข้ราง (Valley)", STEEL["ridge"]["sec"], (p[0], p[1], zpt(p)), (q[0], q[1], zpt(q)), "valley")

    SP_R = SP_RAFTER; SP_P = SP_PURLIN * COS        # purlins measured on the slope -> plan spacing s cos25
    nr = 0
    for fk, poly in FACES.items():
        a, b, t, n = _frame(fk); Le = float(np.linalg.norm(np.array(b) - np.array(a)))
        s0 = (Le % SP_R) / 2 if Le % SP_R > 0.15 else SP_R / 2
        s = s0
        while s < Le - 0.05:
            A = a + t * s + n * 1e-6
            ts = [u for u in _hits(A, n, poly) if u > 1e-4]
            if ts:
                B = A + n * ts[0]
                nr += 1
                mem("RF-%s%d" % (fk, nr), "จันทัน @%.2f (%s)" % (SP_R, FACE_NAME[fk]), STEEL["rafter"]["sec"], P3_(A, fk), P3_(B, fk), "rafter")
            s += SP_R
    npu = 0
    for fk, poly in FACES.items():
        a, b, t, n = _frame(fk)
        k = 1
        while True:
            off = 0.10 + (k - 1) * SP_P
            A = a + n * off - t * 50
            ts = _hits(A, t, poly)
            if len(ts) < 2: break
            segs = []
            for u1, u2 in zip(ts[:-1], ts[1:]):
                mid = A + t * (u1 + u2) / 2
                if u2 - u1 > 0.05 and _inside(tuple(mid), poly): segs.append((u1, u2))
            if not segs: break
            for (u1, u2) in segs:
                npu += 1
                mem("PU-%s%d" % (fk, npu), "แป @%.2f (%s)" % (SP_PURLIN, FACE_NAME[fk]), STEEL["purlin"]["sec"], P3_(A + t * (u1 + 0.02), fk), P3_(A + t * (u2 - 0.02), fk), "purlin")
            k += 1
    # CS ridge posts (seated on RC roof beams)
    for i, (lid, pos, PD, PL, src, d) in enumerate([p for p in ROOF_PTS if p[4] == "CS"]):
        l = LN[lid]; x, y = (pos, l["fixed"]) if l["orient"] == "x" else (l["fixed"], pos)
        mem("CS-%d" % (i + 1), "ดั้ง CS (" + d + ")", STEEL["post"]["sec"], (x, y, ZR_), (x, y, zpt((XR1 if lid == "R-C" else x, y))), "post")
    # assumed king-post trusses
    for t_ in TRUSSES:
        yy = t_["y"]; top = (t_["xc"], yy, zpt((t_["xc"], yy)))
        mem("%s-L" % t_["id"], "โครงขื่อ-ดั้ง %s (สมมติ) ขาจันทันเอก" % t_["id"], STEEL["truss"]["sec"], (t_["xa"], yy, Z0), top, "truss")
        mem("%s-R" % t_["id"], "โครงขื่อ-ดั้ง %s (สมมติ) ขาจันทันเอก" % t_["id"], STEEL["truss"]["sec"], top, (t_["xb"], yy, Z0), "truss")
        mem("%s-T" % t_["id"], "โครงขื่อ-ดั้ง %s (สมมติ) ขื่อ" % t_["id"], STEEL["truss"]["sec"], (t_["xa"], yy, Z0 - 0.05), (t_["xb"], yy, Z0 - 0.05), "truss")
        mem("%s-K" % t_["id"], "โครงขื่อ-ดั้ง %s (สมมติ) ดั้ง" % t_["id"], STEEL["post"]["sec"], (t_["xc"], yy, Z0 - 0.05), top, "trusspost")

    ROOF_GEOM_3D = dict(faces=TRIS, members=MEM, eave_z=round(ZE, 3), seat_z=round(ZR_, 3), slope_deg=LOAD["slope_deg"], overhang=OV)
    LEN_BY_KIND = {}
    for m in MEM: LEN_BY_KIND[m["kind"]] = LEN_BY_KIND.get(m["kind"], 0.0) + m["length"]
    CNT_BY_KIND = {}
    for m in MEM: CNT_BY_KIND[m["kind"]] = CNT_BY_KIND.get(m["kind"], 0) + 1

if __name__ == "__main__":
    for k in LEN_BY_KIND: print(k, CNT_BY_KIND[k], round(LEN_BY_KIND[k], 1))


# ------------------------------------------------------------------ automatic roof (edits.json "roof") overrides the drawn roof
if ROOF_AUTO:
    _R = ROOF_AUTO_RES
    ZE, Z0 = _R["ZE"], _R["Z0"]
    def zpt(p): return _R["roof"].z(p)
    _SEC = dict(rafter=STEEL["rafter"]["sec"], purlin=STEEL["purlin"]["sec"], ridge=STEEL["ridge"]["sec"], hip=STEEL["ridge"]["sec"],
                valley=STEEL["ridge"]["sec"], post=STEEL["post"]["sec"], truss=STEEL["truss"]["sec"], trusspost=STEEL["post"]["sec"], plate=STEEL["plate"]["sec"])
    MEM = []
    for m in _R["MEM"]:
        sec = _SEC[m["kind"]]
        MEM.append(dict(id=m["id"], member=m["member"], kind=m["kind"], section=secname(sec), w=sec[0] / 100, h=sec[1] / 100, a=m["a"], b=m["b"], length=m["length"], **({"up": m["up"]} if m.get("up") else {})))
    ROOF_GEOM = dict(_R["geom"]); TRIS = _R["TRIS"]; FACES = {}
    P1 = P2 = P3 = P4 = P5 = P6 = None
    ROOF_GEOM_3D = dict(faces=TRIS, members=MEM, eave_z=round(ZE, 3), seat_z=round(GEO.get("z_roof_seat", ZR_), 3), slope_deg=LOAD["slope_deg"], overhang=OV,
                        auto=_R["stats"], outline=[list(p) for p in _R["outline"]], fp0=[list(map(float, r_)) for r_ in (_R.get("fp0") or [])], rcols=_R.get("rcols") or [], **({"outlines": [[list(p) for p in o_] for o_ in _R["outlines"]]} if _R.get("outlines") else {}))
    LEN_BY_KIND = {k: 0.0 for k in ("rafter", "purlin", "ridge", "hip", "valley", "post", "truss", "trusspost", "plate")}
    CNT_BY_KIND = {k: 0 for k in LEN_BY_KIND}
    for m in MEM: LEN_BY_KIND[m["kind"]] += m["length"]; CNT_BY_KIND[m["kind"]] += 1
ROOF_OUTLINE = ROOF_GEOM["outline"]
ROOF_PLAN_AREA = abs(sum(ROOF_OUTLINE[i - 1][0] * ROOF_OUTLINE[i][1] - ROOF_OUTLINE[i][0] * ROOF_OUTLINE[i - 1][1] for i in range(len(ROOF_OUTLINE)))) / 2
if ROOF_AUTO and ROOF_AUTO_RES.get("outlines"):          # roofs over several areas (multi-level building): the sum of their plan areas
    ROOF_PLAN_AREA = sum(abs(sum(o_[i - 1][0] * o_[i][1] - o_[i][0] * o_[i - 1][1] for i in range(len(o_)))) / 2 for o_ in ROOF_AUTO_RES["outlines"])
if ROOF_AUTO and ROOF_EDIT.get("type") == "none": ROOF_PLAN_AREA = 0.0          # roof removed on the 3D page
