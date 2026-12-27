# -*- coding: utf-8 -*-
"""Structural drawings in the user's office style (layers, text / dim styles, symbol blocks copied from their sample DWG → style_ref.dxf).
build(G) is called from cad_json.py with its globals ; writes out/Structural_Drawings.dxf (drawing unit = metre, plans plotted 1:100,
details drawn full size with small text, plotted 1:25, as in the sample).
Sheets (left → right, like the sample): แปลนฐานราก · แปลนโครงสร้างชั้นที่ 1..N · แปลนอะเสหลังคา · แปลนโครงหลังคา · then the detail strip
(ฐานราก F-types, ตารางเสา, ตารางคาน, TYPICAL BEAM) ; layer / style names are those of the sample (see STY)."""
import os, math
import ezdxf
from ezdxf.enums import TextEntityAlignment as TA

HERE = os.path.dirname(os.path.abspath(__file__))
STY = dict(                                   # element → (layer, text style, height) as measured in the sample
    grid=("SANI-DETL", "CENTER2", 0.2), grid_tick="SYM-GRID", bubble=("FURN", "column bubble2"), dim=("PEN05", "100CC"),
    col=("Column", "HATC", "beam", "STEES SECTION", "TA-DIM GRID1"), beam="4-BEAM", beam_mark=("A-Beam", "CORDIA THIN", 0.176, 0.85),
    col_mark=("text col", "CORDIA THIN", 0.10, 0.85), tof=("text col", "CORDIA THIN", 0.10, 0.85), slab_circle=("RC SLAB", 0.165),
    title=("k TEXT 01", "ITP-N", 0.293), scale=("0", "ANGSANA", 0.18), ftg="4-BEAM", leader="KZA-7-100-D",
    det_line="KZA-7-100-L", det_text=("KZA-7-100-L", "Text50"), det_dim=("DIM", "DIM-A-25"), rebar=("KZA-2-SME-C", "KZA-7-252-H"),
    det_conc="KZA-2-SME-V", det_hatch="KZA-7-252-H", note=("0", "ANGSANA", 0.045))
K = 1.0                                        # details drawn full size like the sample (text 0.04–0.06 m → plotted 1:25 from a layout viewport)
U = 4.0                                        # layout spacing factor of the detail strip


def build(G, out_path=None):
    COLUMNS, BEAM_SPANS, LN, X, Y = G["COLUMNS"], G["BEAM_SPANS"], G["LN"], G["X"], G["Y"]
    SLABS, CSLABS, FOOT, FTYPES, GEO, MAT, META = G["SLABS"], G["CSLABS"], G["FOOT"], G["FTYPES"], G["GEO"], G["MAT"], G["META"]
    GROUP_INFO, COL_TYPES, LEVZ, NSTORY, EXPL = G["GROUP_INFO"], G["COL_TYPES"], G["LEVZ"], G["NSTORY"], G["EXPL"]
    LEVNAME = G.get("LEVNAME") or {}
    F, Rf, LEV, COLTOP = G["F"], G["Rf"], G["LEV"], G["COLTOP"]
    STEEL_LINES, col_bars = G.get("STEEL_LINES") or [], G["col_bars"]
    doc = ezdxf.readfile(os.path.join(HERE, "style_ref.dxf"))
    msp = doc.modelspace()
    for e in list(msp): msp.delete_entity(e)
    doc.units = ezdxf.units.M

    # ------------------------------------------------------------------ primitives
    def txt(x, y, s, sty, al=TA.MIDDLE_CENTER, rot=0.0, h=None):
        lay, st, hh = sty[0], sty[1], sty[2]; wf = sty[3] if len(sty) > 3 else 1.0
        t = msp.add_text(str(s), height=h or hh, rotation=rot, dxfattribs={"layer": lay, "style": st, "width": wf})
        t.set_placement((x, y), align=al); return t
    def pl(pts, lay, close=False, **kw):
        return msp.add_lwpolyline(pts, close=close, dxfattribs=dict({"layer": lay}, **kw))
    def ln(a, b, lay, **kw): return msp.add_line(a, b, dxfattribs=dict({"layer": lay}, **kw))
    def rect(x0, y0, x1, y1, lay, **kw): return pl([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], lay, True, **kw)
    def dim(p1, p2, base, ang, k=1.0, lay=None, ds=None):
        d = msp.add_linear_dim(base=base, p1=p1, p2=p2, angle=ang, dimstyle=ds or STY["dim"][1], dxfattribs={"layer": lay or STY["dim"][0]},
                               override={"dimlfac": k, "dimdec": 2, "dimzin": 0, "dimrnd": 0.001})      # dimrnd 0 makes ezdxf round to whole units
        d.render()
    def bubble(x, y, lab):
        r = msp.add_blockref(STY["bubble"][1], (x, y), dxfattribs={"layer": STY["bubble"][0]})
        r.add_auto_attribs({"1": str(lab)})
    def dot(x, y, r):                              # rebar dot: circle + solid fill
        msp.add_circle((x, y), r, dxfattribs={"layer": STY["rebar"][0]})
        h = msp.add_hatch(dxfattribs={"layer": STY["rebar"][1]}); h.set_solid_fill(); h.paths.add_edge_path().add_arc((x, y), r, 0, 360)
    _bc = {}
    def place(name, x, y, sc=1.0, rot=0.0, lay="0"):
        """insert a sample block so that the centre of its drawing lands on (x, y) — the sample's blocks keep their original world coordinates"""
        if name not in _bc:
            from ezdxf import bbox as _bb
            e_ = _bb.extents(doc.blocks.get(name)); bp = doc.blocks.get(name).base_point
            _bc[name] = ((e_.extmin.x + e_.extmax.x) / 2 - bp[0], (e_.extmin.y + e_.extmax.y) / 2 - bp[1])
        cx, cy = _bc[name]; a_ = math.radians(rot)
        dx, dy = (cx * math.cos(a_) - cy * math.sin(a_)) * sc, (cx * math.sin(a_) + cy * math.cos(a_)) * sc
        return msp.add_blockref(name, (x - dx, y - dy), dxfattribs={"layer": lay, "xscale": sc, "yscale": sc, "rotation": rot})
    def mtitle(x, y, s, h=None):
        msp.add_mtext("\\A1;{\\Fcordia2|c222;%s}" % s, dxfattribs={"layer": STY["title"][0], "style": STY["title"][1], "char_height": h or STY["title"][2], "insert": (x, y), "attachment_point": 1})
    def scale_bar(x, y, sc="1:100", w=4.75, h=0.18):
        ln((x, y), (x + w, y), "0", color=252)
        for s_, xx, ap in (("SCALE", x - 0.03, 1), (sc, x + w - 0.02, 3)):
            msp.add_mtext(s_, dxfattribs={"layer": "0", "style": "ANGSANA", "char_height": h, "insert": (xx, y - h * 0.95), "attachment_point": ap, "color": 2})

    xs_ = sorted(X.values()); ys_ = sorted(Y.values())
    allx = xs_ + [c["x"] for c in COLUMNS]; ally = ys_ + [c["y"] for c in COLUMNS]
    X0, X1, Y0, Y1 = min(allx), max(allx), min(ally), max(ally)
    W, H = X1 - X0, Y1 - Y0
    SW = max(46.5, W + 21.0)                         # sheet pitch (the sample: 46.5 m)
    TOPG = H + 5.2                                   # bubbles above the plan
    def Q(ox, x, y): return (ox + 6.5 + (x - X0), 12.4 + (Y1 - y))          # plan origin: grid G (largest y) at y = 12.4, like the sample

    def grid(ox):
        yb, yt = Q(ox, 0, Y1)[1] - 0.55, Q(ox, 0, Y0)[1] + 1.1
        xl, xr = Q(ox, X0, 0)[0] - 1.75, Q(ox, X1, 0)[0] + 1.75
        for k, v in X.items():
            x = Q(ox, v, 0)[0]; ln((x, yb), (x, yt), STY["grid"][0], linetype=STY["grid"][1], ltscale=STY["grid"][2], color=8)
            bubble(x, yt + 1.85, k)
        for k, v in Y.items():
            y = Q(ox, 0, v)[1]; ln((xl, y), (xr, y), STY["grid"][0], linetype=STY["grid"][1], ltscale=STY["grid"][2], color=8)
            ln((xl - 1.76, y), (xl - 1.46, y), STY["grid_tick"]); bubble(xl - 1.76, y, k)
        gx = [Q(ox, v, 0)[0] for v in xs_]; gy = [Q(ox, 0, v)[1] for v in ys_]
        for a, b in zip(gx[:-1], gx[1:]): dim((a, yt + 0.25), (b, yt + 0.25), (a, yt + 0.25), 0)
        if len(gx) > 2: dim((gx[0], yt + 0.25), (gx[-1], yt + 0.25), (gx[0], yt + 0.95), 0)
        for a, b in zip(gy[:-1], gy[1:]): dim((xl, a), (xl, b), (xl, a), 90)
        if len(gy) > 2: dim((xl, gy[0]), (xl, gy[-1]), (xl - 0.75, gy[0]), 90)
        # third chain (as the sample): every beam line / column position between the grids, when it adds points
        def thin(v_):                              # points closer than 0.15 m merge (no unreadable 0.07 dimensions)
            out = []
            for q in sorted(v_):
                if not out or q - out[-1] >= 0.15: out.append(q)
            return out
        px = sorted({round(v, 2) for v in [c["x"] for c in COLUMNS] + [l["fixed"] for l in LN.values() if l["orient"] == "y" and l["level"] == F] if X0 - 1e-6 <= v <= X1 + 1e-6})
        py = sorted({round(v, 2) for v in [c["y"] for c in COLUMNS] + [l["fixed"] for l in LN.values() if l["orient"] == "x" and l["level"] == F] if Y0 - 1e-6 <= v <= Y1 + 1e-6})
        px, py = thin(px), thin(py)
        if len(px) > len(xs_):
            qx = [Q(ox, v, 0)[0] for v in px]
            for a, b in zip(qx[:-1], qx[1:]):
                if b - a > 0.05: dim((a, yt - 0.45), (b, yt - 0.45), (a, yt - 0.45), 0)
        if len(py) > len(ys_):
            qy = [Q(ox, 0, v)[1] for v in py]
            for a, b in zip(qy[:-1], qy[1:]):
                if abs(b - a) > 0.05: dim((xl + 0.6, a), (xl + 0.6, b), (xl + 0.6, a), 90)

    def column(cx, cy, b, h, lab, ped=False):
        hb, hh = b / 2, h / 2
        rect(cx - hb, cy - hh, cx + hb, cy + hh, STY["col"][0], color=4)
        ht = msp.add_hatch(dxfattribs={"layer": STY["col"][1]}); ht.set_pattern_fill("AR-CONC", scale=0.015, angle=90)
        ht.paths.add_polyline_path([(cx - hb, cy - hh), (cx + hb, cy - hh), (cx + hb, cy + hh), (cx - hb, cy + hh)], is_closed=True)
        rect(cx - hb + 0.012, cy - hh + 0.012, cx + hb - 0.012, cy + hh - 0.012, STY["col"][2], color=8)
        ln((cx, cy - 0.036), (cx, cy + 0.036), STY["col"][3]); ln((cx - 0.036, cy), (cx + 0.036, cy), STY["col"][3])
        if lab: txt(cx - hb - 0.03, cy - hh - 0.06, lab, STY["col_mark"], TA.TOP_RIGHT)

    SWL = G.get("SW_LEGS") or []; SWD = G.get("SWALL") or {}
    if SWL and "S-SWALL" not in doc.layers: doc.layers.add("S-SWALL", color=5)

    def swalls_plan(ox, z_lo=None, foundation=False):
        """shear walls / lift core legs: solid outline + concrete hatch + mark (every floor the wall reaches) ; foundation plan: the wall footings (hidden) + mark"""
        for g_ in SWL:
            if z_lo is not None and g_.get("ztop") is not None and float(g_["ztop"]) < z_lo - 1e-6: continue
            h_ = g_["t"] / 200.0
            x0_, y0_, x1_, y1_ = (g_["x1"], g_["y1"] - h_, g_["x2"], g_["y1"] + h_) if g_["orient"] == "x" else (g_["x1"] - h_, g_["y1"], g_["x1"] + h_, g_["y2"])
            P_ = [Q(ox, x0_, y0_), Q(ox, x1_, y0_), Q(ox, x1_, y1_), Q(ox, x0_, y1_)]
            pl(P_, "S-SWALL", True, color=5)
            ht = msp.add_hatch(dxfattribs={"layer": STY["col"][1]}); ht.set_pattern_fill("AR-CONC", scale=0.015, angle=90); ht.paths.add_polyline_path(P_, is_closed=True)
            mx_, my_ = Q(ox, (x0_ + x1_) / 2, (y0_ + y1_) / 2)
            txt(mx_ + (0.0 if g_["orient"] == "x" else 0.12), my_ + (0.12 if g_["orient"] == "x" else 0.0), g_["id"], STY["col_mark"], TA.MIDDLE_CENTER, rot=(0.0 if g_["orient"] == "x" else 90.0))
        if foundation:
            for w_ in (SWD.get("walls") or []):
                f_ = w_.get("ftg") or {}
                if not f_.get("X"): continue
                P_ = [Q(ox, f_["X"][0], f_["Y"][0]), Q(ox, f_["X"][1], f_["Y"][0]), Q(ox, f_["X"][1], f_["Y"][1]), Q(ox, f_["X"][0], f_["Y"][1])]
                pl(P_, STY["ftg"], True, linetype="HIDDEN" if "HIDDEN" in doc.linetypes else "CONTINUOUS")
                for (px_, py_) in (f_.get("piles") or []): pile_sym(Q(ox, px_, py_), dict(npile=f_.get("npile", 0)))
                txt(min(q[0] for q in P_), min(q[1] for q in P_) - 0.05, "SWF-%s" % w_["id"], STY["beam_mark"], TA.TOP_LEFT)

    PLS = G.get("POOLS") or []
    if PLS and "S-POOL" not in doc.layers: doc.layers.add("S-POOL", color=4)
    def pools_plan(ox, k):
        """swimming pools of level k: wall outline (outer + water face) with concrete hatch, water dashed, mark and depth"""
        for p_ in PLS:
            if int(p_.get("lev") or 1) != int(k): continue
            (xa, xb), (ya, yb) = p_["x"], p_["y"]; h_ = p_["tw"] / 2
            Po = [Q(ox, xa - h_, ya - h_), Q(ox, xb + h_, ya - h_), Q(ox, xb + h_, yb + h_), Q(ox, xa - h_, yb + h_)]
            Pi = [Q(ox, xa + h_, ya + h_), Q(ox, xb - h_, ya + h_), Q(ox, xb - h_, yb - h_), Q(ox, xa + h_, yb - h_)]
            pl(Po, "S-POOL", True, color=4); pl(Pi, "S-POOL", True, color=4)
            ht = msp.add_hatch(dxfattribs={"layer": "S-POOL"}); ht.set_pattern_fill("AR-CONC", scale=0.015)
            ht.paths.add_polyline_path(Po, is_closed=True, flags=1); ht.paths.add_polyline_path(Pi, is_closed=True, flags=16)
            cx_, cy_ = Q(ox, (xa + xb) / 2, (ya + yb) / 2)
            txt(cx_, cy_ + 0.10, "สระว่ายน้ำ %s" % p_["id"], STY["col_mark"], TA.MIDDLE_CENTER)
            txt(cx_, cy_ - 0.10, "น้ำลึก %.2f ม. ผนัง %.2f พื้น %.2f%s" % (p_["Hw"], p_["tw"], p_["tb"], " (สระจม)" if p_.get("sunk") else ""), STY["beam_mark"], TA.MIDDLE_CENTER)
            for lid_ in (p_.get("low_lines") or []):         # sunk pool: its own beams under the base / walls (below this floor) — hidden lines + mark
                l_ = LN.get(lid_)
                if not l_: continue
                hb_ = l_["b_"] / 2; lt_ = {"linetype": "HIDDEN"} if "HIDDEN" in doc.linetypes else {}
                P_ = ([Q(ox, l_["a"], l_["fixed"] - hb_), Q(ox, l_["b"], l_["fixed"] - hb_), Q(ox, l_["b"], l_["fixed"] + hb_), Q(ox, l_["a"], l_["fixed"] + hb_)] if l_["orient"] == "x" else
                      [Q(ox, l_["fixed"] - hb_, l_["a"]), Q(ox, l_["fixed"] + hb_, l_["a"]), Q(ox, l_["fixed"] + hb_, l_["b"]), Q(ox, l_["fixed"] - hb_, l_["b"])])
                pl(P_, STY["beam"], True, **lt_)
                xm_, ym_ = Q(ox, (l_["a"] + l_["b"]) / 2, l_["fixed"]) if l_["orient"] == "x" else Q(ox, l_["fixed"], (l_["a"] + l_["b"]) / 2)
                txt(xm_, ym_ + (0.14 if l_["orient"] == "x" else 0.0), "PB %dx%d +%.2f" % (round(l_["b_"] * 100), round(l_["h_"] * 100), l_["z"]), STY["beam_mark"], TA.MIDDLE_CENTER, rot=(0.0 if l_["orient"] == "x" else 90.0), h=0.10)

    def colsec(c, ped):
        s = c["psec"] if ped else c["sec"]; return s["b"] / 100.0, s["h"] / 100.0

    def beams(ox, level, lev):
        """beam outlines of one floor drawn as ONE merged outline (union of every span rectangle, minus the columns) so that at T/L/+
        junctions and at the column faces line meets line — no inner overlapping edges ; marks per span as before"""
        try:
            from shapely.geometry import box as _box
            from shapely.ops import unary_union as _uu
        except Exception:
            _box = None
        R, CR = [], []
        for s in BEAM_SPANS:
            l = LN[s["line"]]
            if l["level"] != level or (lev and EXPL and LEV(l) != lev): continue
            hb = s["b"] / 200.0; a, b = s["x1"], s["x2"]
            if l["orient"] == "x": R.append((a, l["fixed"] - hb, b, l["fixed"] + hb))
            else: R.append((l["fixed"] - hb, a, l["fixed"] + hb, b))
        for c in COLUMNS:                                    # only the columns drawn on this sheet cut the beams
            if level == F:
                if (lev or 1) == 1 and c.get("planted"): continue
                if EXPL and lev and COLTOP(c["id"]) < lev: continue
            elif not c.get("upper"): continue
            bb, hh = colsec(c, level == F and (lev or 1) == 1)
            CR.append((c["x"] - bb / 2, c["y"] - hh / 2, c["x"] + bb / 2, c["y"] + hh / 2))
        if _box is not None and R:
            U = _uu([_box(*r) for r in R]).buffer(0)
            if CR: U = U.difference(_uu([_box(*r) for r in CR]))
            U = U.buffer(1e-4, join_style=2).buffer(-1e-4, join_style=2).simplify(1e-4)
            for g_ in getattr(U, "geoms", [U]):
                if g_.is_empty or g_.area < 1e-4: continue
                for ring in [g_.exterior] + list(g_.interiors):
                    pl([Q(ox, x_, y_) for x_, y_ in list(ring.coords)[:-1]], STY["beam"], True)
        for s in BEAM_SPANS:
            l = LN[s["line"]]
            if l["level"] != level or (lev and EXPL and LEV(l) != lev): continue
            hb = s["b"] / 200.0; a, b = s["x1"], s["x2"]
            for side, sid in ((0, s.get("sup1")), (1, s.get("sup2"))):          # beam ends at the column faces
                c = next((q for q in COLUMNS if q["id"] == sid), None)
                if c:
                    d = (colsec(c, level == F)[0 if l["orient"] == "x" else 1]) / 2
                    if side == 0: a += d
                    else: b -= d
            if b - a < 0.02: continue
            if l["orient"] == "x":
                p = [Q(ox, a, l["fixed"] - hb), Q(ox, b, l["fixed"] - hb), Q(ox, b, l["fixed"] + hb), Q(ox, a, l["fixed"] + hb)]
                if _box is None: pl(p, STY["beam"], True)
                xm, ym = Q(ox, (s["x1"] + s["x2"]) / 2, l["fixed"]); txt(xm, ym + hb + 0.04, s["group"], STY["beam_mark"], TA.BOTTOM_CENTER)
            else:
                p = [Q(ox, l["fixed"] - hb, a), Q(ox, l["fixed"] + hb, a), Q(ox, l["fixed"] + hb, b), Q(ox, l["fixed"] - hb, b)]
                if _box is None: pl(p, STY["beam"], True)
                xm, ym = Q(ox, l["fixed"], (s["x1"] + s["x2"]) / 2); txt(xm - hb - 0.06, ym, s["group"], STY["beam_mark"], TA.MIDDLE_RIGHT)
        for x_ in [q for q in STEEL_LINES if q["level"] == level]:
            l = LN[x_["line"]]; hb = 0.05
            if l["orient"] == "x":
                pl([Q(ox, x_["a"], l["fixed"] - hb), Q(ox, x_["b"], l["fixed"] - hb), Q(ox, x_["b"], l["fixed"] + hb), Q(ox, x_["a"], l["fixed"] + hb)], STY["beam"], True)
                xm, ym = Q(ox, (x_["a"] + x_["b"]) / 2, l["fixed"]); txt(xm, ym + 0.1, "%s %s" % (x_["mark"], x_["name"]), STY["beam_mark"], TA.BOTTOM_CENTER, h=0.12)
            else:
                pl([Q(ox, l["fixed"] - hb, x_["a"]), Q(ox, l["fixed"] + hb, x_["a"]), Q(ox, l["fixed"] + hb, x_["b"]), Q(ox, l["fixed"] - hb, x_["b"])], STY["beam"], True)
                xm, ym = Q(ox, l["fixed"], (x_["a"] + x_["b"]) / 2); txt(xm - 0.1, ym, "%s %s" % (x_["mark"], x_["name"]), STY["beam_mark"], TA.MIDDLE_RIGHT, h=0.12)

    def slabs(ox, lev):
        for z in SLABS:
            if int(z.get("lev", 1)) != lev: continue
            xm, ym = Q(ox, (z["x"][0] + z["x"][1]) / 2, (z["y"][0] + z["y"][1]) / 2)
            tof = "(TOF+%.2f)" % float(z.get("top", GEO["floor_top"]))
            if z["kind"] == "plank" and "PSX" in doc.blocks:
                rot = 0.0 if z.get("span", "x") == "x" else 270.0
                place("PSX", xm, ym, 0.8, rot, "คาน01")
                if rot: txt(xm + 0.28, ym, tof, STY["tof"], TA.MIDDLE_CENTER, rot=270)
                else: txt(xm, ym - 0.28, tof, STY["tof"], TA.TOP_CENTER)
            else:
                msp.add_circle((xm, ym), STY["slab_circle"][1], dxfattribs={"layer": STY["slab_circle"][0]})
                txt(xm, ym, z["mark"], STY["beam_mark"], TA.MIDDLE_CENTER)
                txt(xm, ym - 0.24, tof, STY["tof"], TA.TOP_CENTER)
        for cs in CSLABS:
            if int(cs.get("lev", 1)) != lev or cs.get("level") != F: continue
            p = [Q(ox, cs["x"][0], cs["y"][0]), Q(ox, cs["x"][1], cs["y"][0]), Q(ox, cs["x"][1], cs["y"][1]), Q(ox, cs["x"][0], cs["y"][1])]
            pl(p, STY["beam"], True, linetype="HIDDEN") if "HIDDEN" in doc.linetypes else pl(p, STY["beam"], True)
            xm, ym = Q(ox, (cs["x"][0] + cs["x"][1]) / 2, (cs["y"][0] + cs["y"][1]) / 2)
            msp.add_circle((xm, ym), STY["slab_circle"][1], dxfattribs={"layer": STY["slab_circle"][0]})
            txt(xm, ym, "CC" if cs.get("kind") == "corner" else "CS", STY["beam_mark"]); txt(xm, ym - 0.24, "(TOF+%.2f)" % GEO["floor_top"], STY["tof"], TA.TOP_CENTER)

    STAIR_DES = G.get("STAIR_DES") or []
    def stairs_plan(ox, z_lo, z_hi):
        """stair flights (tread lines, walking line with arrow and "UP"), landings ; flights whose start lies on this storey"""
        for d in STAIR_DES:
            g = d["g"]
            for k_, f in enumerate(g["flights"]):
                if not (z_lo - 0.05 <= f["z0"] < z_hi - 0.05): continue
                (ax, ay), (bx, by), (dx, dy), w = f["a"], f["b"], f["d"], f["w"]; nx, ny = -dy, dx; nt = max(int(round(f["run"] / max(g["tread"], 0.05))), 1)
                for i in range(nt + 1):
                    t_ = f["run"] * i / nt; cx_, cy_ = ax + dx * t_, ay + dy * t_
                    ln(Q(ox, cx_ - nx * w / 2, cy_ - ny * w / 2), Q(ox, cx_ + nx * w / 2, cy_ + ny * w / 2), STY["beam"], color=8)
                for sgn in (-1, 1): ln(Q(ox, ax + sgn * nx * w / 2, ay + sgn * ny * w / 2), Q(ox, bx + sgn * nx * w / 2, by + sgn * ny * w / 2), STY["beam"])
                pa, pb = Q(ox, ax, ay), Q(ox, bx - dx * 0.15, by - dy * 0.15)
                ln(pa, pb, STY["leader"]); hd = Q(ox, bx, by); e1 = Q(ox, bx - dx * 0.15 - nx * 0.06, by - dy * 0.15 - ny * 0.06); e2 = Q(ox, bx - dx * 0.15 + nx * 0.06, by - dy * 0.15 + ny * 0.06)
                pl([e1, hd, e2], STY["leader"], True)
                if k_ == 0: txt(pa[0], pa[1] - 0.08, "UP", STY["col_mark"], TA.TOP_CENTER)
            for L_ in g["landings"]:
                if not (z_lo - 0.05 <= L_["z"] < z_hi - 0.05): continue
                (cx_, cy_), hx, hy = L_["c"], L_["sx"] / 2, L_["sy"] / 2
                pl([Q(ox, cx_ - hx, cy_ - hy), Q(ox, cx_ + hx, cy_ - hy), Q(ox, cx_ + hx, cy_ + hy), Q(ox, cx_ - hx, cy_ + hy)], STY["beam"], True)
                xm_, ym_ = Q(ox, cx_, cy_); txt(xm_, ym_, "ชานพัก +%.2f" % L_["z"], STY["tof"])
            b_ = g.get("box")
            if b_ and z_lo - 0.05 <= g["zb"] < z_hi - 0.05:
                xm_, ym_ = Q(ox, (b_[0] + b_[2]) / 2, b_[3]); txt(xm_, ym_ - 0.1, d["id"], STY["beam_mark"], TA.TOP_CENTER)

    def sheet_title(ox, s):
        mtitle(ox + 6.5 + W / 2 - 2.4, 9.66, s); scale_bar(ox + 6.5 + W / 2 - 2.4, 9.03)

    def pile_shape(f):
        try:
            from pile_catalog import PILE_CAT as _PC
            pc_ = _PC.get(f.get("pile") or "") or {}
            if pc_.get("kind") == "I": return "I"
            return pc_.get("shape") or ("circle" if str(f.get("pile", "")).startswith(("B-", "D-")) else "square")
        except Exception:
            return "circle"
    def pile_sym(pc, f):
        """pile symbol drawn to the designed size: square / I-section (outline D×D with the I web) → square ; bored → circle ; + centre mark"""
        D = float(f.get("pD", 0.30)); h = D / 2; x, y = pc; sh = pile_shape(f)
        if sh == "circle":
            if "P35" in doc.blocks: place("P35", x, y, D / 0.35, 0.0, STY["ftg"])          # dashed circle + centre mark of the sample
            else: msp.add_circle(pc, h, dxfattribs={"layer": STY["ftg"]})
            return
        pl([(x - h, y - h), (x + h, y - h), (x + h, y + h), (x - h, y + h)], STY["ftg"], True)
        if sh == "I":                                                                   # I-section: flanges top/bottom, web between
            fl_, tw = D * 0.18, D * 0.22
            pl([(x - h, y + h - fl_), (x - tw / 2, y + h - fl_), (x - tw / 2, y - h + fl_), (x - h, y - h + fl_)], STY["ftg"], False)
            pl([(x + h, y + h - fl_), (x + tw / 2, y + h - fl_), (x + tw / 2, y - h + fl_), (x + h, y - h + fl_)], STY["ftg"], False)
        e = h * 0.6
        ln((x - e, y), (x + e, y), STY["ftg"]); ln((x, y - e), (x, y + e), STY["ftg"])

    RF_KN = {"plate": "คานรับจันทัน", "rafter": "จันทัน", "ridge": "อกไก่", "hip": "ตะเฆ่สัน", "valley": "ตะเฆ่ราง", "purlin": "แป", "brace": "ค้ำยัน", "post": "ดั้ง"}
    RF_ORDER = ["plate", "rafter", "ridge", "hip", "valley", "purlin", "brace"]                 # SB1, SB2 … (the sample: SB1 คานรับจันทัน, SB2 จันทัน, SB4 แป)
    RF_COLOR = {"ridge": 2, "hip": 2, "valley": 2, "purlin": 6, "rafter": 4, "plate": 256, "brace": 3}
    def steel_th(sec):
        """'□100x50x3.2' → 'เหล็กกล่อง ขนาด 100x50x3.2 mm.' (the office's wording)"""
        sec = (sec or "").strip()
        for pre, th in (("□", "เหล็กกล่อง"), ("C", "เหล็กตัวซี"), ("[", "เหล็กรางน้ำ"), ("H", "เหล็กรูปพรรณ H"), ("I", "เหล็กรูปพรรณ I"), ("L", "เหล็กฉาก"), ("Ø", "ท่อเหล็กกลม"), ("○", "ท่อเหล็กกลม")):
            if sec.startswith(pre): return "%s ขนาด %s mm." % (th, sec[len(pre):].lstrip("-"))
        return sec
    def roof_framing(ox, MEM):
        """steel roof members drawn to their designed plan width (double lines, flange width w), line meets line:
        ridge / hip / valley run through, rafters run through in one piece and stop at them, roof plates (อะเส) underneath ; purlins dashed, full length, on top (not trimmed) ;
        labels 'SBn-ชื่อ เหล็ก… ขนาด … mm.' (+ '@s m.' for purlins / rafters) left of the roof with leaders to the members"""
        import re as _re
        try:
            from shapely.geometry import LineString as _L, Point as _P, box as _bx
            from shapely.ops import unary_union as _uu
        except Exception:
            _L = None
        items = []
        for m_ in MEM:
            kd = m_.get("kind")
            if kd == "post": continue                                         # vertical: hidden under the hips / plates on plan
            try: (xa, ya), (xb, yb) = m_["a"][:2], m_["b"][:2]
            except Exception: continue
            if abs(xa - xb) + abs(ya - yb) < 1e-3: continue
            items.append((kd, m_, (xa, ya), (xb, yb), max(float(m_.get("w") or 0.05), 0.03)))
        if not items: return
        if _L is None:                                                     # no shapely: single lines as before
            for kd, m_, a, b, w in items: ln(Q(ox, *a), Q(ox, *b), STY["beam"], color=RF_COLOR.get(kd, 256))
        else:
            PRI = {"ridge": 0, "hip": 0, "valley": 0, "rafter": 1, "plate": 3, "brace": 4}      # rafters run through in one piece (eave → hip/ridge) ; purlins: separate, dashed on top
            lvl = {}
            purl = []
            for kd, m_, a, b, w in items:
                if kd == "purlin": purl.append(_L([a, b])); continue
                lvl.setdefault(PRI.get(kd, 4), {}).setdefault("ridge" if PRI.get(kd, 4) == 0 else kd, []).append(_L([a, b]).buffer(w / 2, cap_style=2, join_style=2))
            # ridge / hip / valley junctions: fill the wedge between the flat ends with the hull of the member ends
            top = [(a, b, w) for kd, m_, a, b, w in items if PRI.get(kd, 4) == 0]
            ends = {}
            for a, b, w in top:
                for p_, q_ in ((a, b), (b, a)):
                    ends.setdefault((round(p_[0], 3), round(p_[1], 3)), []).append((p_, q_, w))
            for key, lst in ends.items():
                if len(lst) < 2: continue
                parts = []
                for p_, q_, w in lst:
                    L_ = math.hypot(q_[0] - p_[0], q_[1] - p_[1]); t_ = min(1.0, 0.8 * w / max(L_, 1e-9))
                    parts.append(_L([p_, (p_[0] + (q_[0] - p_[0]) * t_, p_[1] + (q_[1] - p_[1]) * t_)]).buffer(w / 2, cap_style=2, join_style=2))
                lvl[0].setdefault("ridge", []).append(_uu(parts).convex_hull)
            above = None
            for pr in sorted(lvl):
                for kd, geoms in lvl[pr].items():
                    U = _uu(geoms)
                    if above is not None: U = U.difference(above)
                    U = U.buffer(1e-5, join_style=2).buffer(-1e-5, join_style=2).simplify(1e-5)
                    for g_ in getattr(U, "geoms", [U]):
                        if g_.is_empty or g_.area < 1e-6 or not hasattr(g_, "exterior"): continue
                        for ring in [g_.exterior] + list(g_.interiors):
                            pl([Q(ox, x_, y_) for x_, y_ in list(ring.coords)[:-1]], STY["beam"], True, color=RF_COLOR.get(kd, 256))
                cur = _uu([_uu(g) for g in lvl[pr].values()])
                above = cur if above is None else above.union(cur)
            # purlins (user, sample line): ONE dashed line on the purlin axis, full length (collinear pieces merged), drawn over everything
            if purl:
                from shapely.ops import linemerge as _lm
                lt_ = "HIDDEN" if "HIDDEN" in doc.linetypes else None
                M_ = _lm(_uu(purl))
                for g_ in getattr(M_, "geoms", [M_]):
                    if g_.is_empty or g_.length < 1e-3: continue
                    kw = dict(color=RF_COLOR["purlin"])
                    if lt_: kw.update(linetype=lt_, ltscale=0.5)
                    e_ = pl([Q(ox, x_, y_) for x_, y_ in g_.coords], STY["beam"], False, **kw)
                    e_.dxf.flags = e_.dxf.flags | 128                         # PLINEGEN: dash pattern runs on through the vertices
        # ---- labels: one per (kind, section), left of the roof, stacked without overlap ; leaders (DT100 arrow) to the member(s)
        grp = {}
        for kd, m_, a, b, w in items: grp.setdefault((kd, m_.get("section") or ""), []).append((m_, a, b))
        keys = sorted(grp, key=lambda k: (RF_ORDER.index(k[0]) if k[0] in RF_ORDER else 9, k[1]))
        xmax = max(max(a[0], b[0]) for _, _, a, b, _ in items)
        xr = Q(ox, xmax, 0)[0] + 1.2                                         # left end of the label column (right of the roof: the grid chains are on the left)
        lab = []
        for n_, k in enumerate(keys):
            kd, sec = k; ms = grp[k]
            # representative member: the one reaching furthest right (shortest leader)
            ms.sort(key=lambda t: -max(t[1][0], t[2][0]) + 0.01 * abs(t[1][1] - t[2][1]))
            m_, a, b = ms[0]
            tips = [Q(ox, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2)]
            if kd in ("purlin", "rafter"):                                    # typical: arrows to the next members of the same row
                hor = abs(a[1] - b[1]) < abs(a[0] - b[0])
                def _mid(t): return ((t[1][0] + t[2][0]) / 2, (t[1][1] + t[2][1]) / 2)
                def _hor(t): return abs(t[1][1] - t[2][1]) < abs(t[1][0] - t[2][0])
                x0_, x1_ = min(a[0], b[0]), max(a[0], b[0]); y0_, y1_ = min(a[1], b[1]), max(a[1], b[1])
                xe_ = x1_ - 0.3
                if hor: nb = [t for t in ms[1:] if _hor(t) and min(t[1][0], t[2][0]) <= xe_ and max(t[1][0], t[2][0]) >= xe_]
                else: nb = [t for t in ms[1:] if not _hor(t) and min(t[1][1], t[2][1]) <= (y0_ + y1_) / 2 <= max(t[1][1], t[2][1])]
                c0 = _mid((m_, a, b))
                nb.sort(key=lambda t: abs(_mid(t)[1] - c0[1]) if hor else abs(_mid(t)[0] - c0[0]))
                for t in nb[:2]:
                    tips.append(Q(ox, xe_, _mid(t)[1]) if hor else Q(ox, _mid(t)[0], (y0_ + y1_) / 2))
                if hor: tips[0] = Q(ox, xe_, c0[1])
            sp = _re.search(r"@\s*([0-9.]+)", m_.get("member") or "")
            l1 = "SB%d-%s %s" % (n_ + 1, RF_KN.get(kd, kd), steel_th(sec))
            l2 = ("@%.2f m." % float(sp.group(1))) if sp and kd in ("purlin", "rafter") else ""
            lab.append([tips[0][1], tips, l1, l2])
        lab.sort(key=lambda r: -r[0])
        prev = None
        for r in lab:                                                       # stack top → bottom, ≥ 0.75 apart
            if prev is not None and r[0] > prev - 0.75: r[0] = prev - 0.75
            prev = r[0]
        for ty, tips, l1, l2 in lab:
            txt(xr, ty + (0.02 if not l2 else 0.17), l1, STY["beam_mark"], TA.MIDDLE_LEFT)
            if l2: txt(xr, ty - 0.17, l2, STY["beam_mark"], TA.MIDDLE_LEFT)
            for tp in tips:
                vt = [tp, (tp[0], ty), (xr - 0.15, ty)] if abs(tp[1] - ty) > 0.02 else [tp, (xr - 0.15, ty)]
                msp.add_leader(vt, dimstyle="DT100" if "DT100" in doc.dimstyles else "Standard", dxfattribs={"layer": STY["leader"]})

    sheets = []
    # ---------------- 1 foundation plan
    ox = 0.0; grid(ox); FL = []
    for f in FOOT:
        c = next((q for q in COLUMNS if q["id"] == f["id"]), None)
        if not c: continue
        cx, cy = c["x"] + f.get("ex", 0.0), c["y"] + f.get("ey", 0.0)
        ol = f.get("outline") or [(-f["B"] / 2, -f.get("L", f["B"]) / 2), (f["B"] / 2, -f.get("L", f["B"]) / 2), (f["B"] / 2, f.get("L", f["B"]) / 2), (-f["B"] / 2, f.get("L", f["B"]) / 2)]
        pl([Q(ox, cx + p[0], cy + p[1]) for p in ol], STY["ftg"], True)
        for (px, py) in f.get("piles") or []:
            pile_sym(Q(ox, cx + px, cy + py), f)
        FL.append((f, c, [Q(ox, cx + p[0], cy + p[1]) for p in ol]))
    for c in COLUMNS:
        if c.get("planted"): continue
        b, h = colsec(c, True); column(*Q(ox, c["x"], c["y"]), b, h, "")
    boxes = [(min(q[0] for q in P_), min(q[1] for q in P_), max(q[0] for q in P_), max(q[1] for q in P_)) for _, _, P_ in FL]
    for i, (f, c, P_) in enumerate(FL):           # "F1,C1" (footing type, column type) under the footing, left aligned — above it when another footing sits right below
        x0_, y0_, x1_, y1_ = boxes[i]
        below = any(j != i and bx[1] < y0_ and bx[3] > y0_ - 0.45 and bx[0] < x1_ and bx[2] > x0_ for j, bx in enumerate(boxes))
        lab = "%s,%s" % (f["type"], (c["ptype"] if c.get("ped_edited") else c["type"]) if c else "")
        if below: txt(x0_, y1_ + 0.05, lab, STY["beam_mark"], TA.BOTTOM_LEFT)
        else: txt(x0_, y0_ - 0.05, lab, STY["beam_mark"], TA.TOP_LEFT)
    if SWL: swalls_plan(ox, foundation=True)
    sheet_title(ox, "แปลนฐานราก"); sheets.append("แปลนฐานราก")
    # ---------------- 2 floor plans
    _KMAX = NSTORY + (1 if (EXPL and any(LEV(l) == NSTORY + 1 for l in LN.values() if l["level"] == F)) else 0)    # 6D: the RC roof deck level too
    for k in range(1, _KMAX + 1):
        ox = SW * len(sheets); grid(ox)
        for c in COLUMNS:
            if EXPL and COLTOP(c["id"]) < k: continue
            if k == 1 and c.get("planted"): continue
            b, h = colsec(c, k == 1); column(*Q(ox, c["x"], c["y"]), b, h, c["type"])
        beams(ox, F, k if EXPL else None) if (k == 1 or not EXPL) else beams(ox, F, k)
        slabs(ox, k if EXPL else 1) if k == 1 or EXPL else slabs(ox, 1)
        stairs_plan(ox, LEVZ.get(k, GEO["floor_top"]), LEVZ.get(k + 1, GEO["z_roof"]))
        if SWL: swalls_plan(ox, LEVZ.get(k, GEO["floor_top"]) if EXPL else None)
        if PLS: pools_plan(ox, k)
        nm = ("แปลนโครงสร้าง%s" % LEVNAME.get(k, "") if k > NSTORY else "แปลนโครงสร้างชั้นที่ %d" % k) if NSTORY > 1 else "แปลนโครงสร้างชั้นที่ 1"
        sheet_title(ox, nm + ("" if k == 1 else " (+%.2f)" % LEVZ[k])); sheets.append(nm)
    # ---------------- 3 roof beam plan (อะเส)
    if any(l["level"] == Rf for l in LN.values()) or any(q["level"] == Rf for q in STEEL_LINES):
        ox = SW * len(sheets); grid(ox)
        for c in COLUMNS:
            if not c["upper"]: continue
            b, h = colsec(c, False); column(*Q(ox, c["x"], c["y"]), b, h, c["type"])
        beams(ox, Rf, None)
        sheet_title(ox, "แปลนอะเสหลังคา"); sheets.append("แปลนอะเสหลังคา")
    # ---------------- 4 roof framing (steel members projected on plan)
    MEM = G.get("MEM") or []
    if MEM:
        ox = SW * len(sheets); grid(ox)
        roof_framing(ox, MEM)
        sheet_title(ox, "แปลนโครงหลังคา"); sheets.append("แปลนโครงหลังคา")

    # ================================================================== DETAIL STRIP (1/4 size)
    DX0 = SW * len(sheets) + 4.0; DY = 33.5           # top of the detail strip (the sample's details sit at y 28–34)
    ctx = dict(msp=msp, doc=doc, txt=txt, pl=pl, ln=ln, rect=rect, dim=dim, dot=dot, mtitle=mtitle, scale_bar=scale_bar, place=place)
    x = DX0
    DETAIL_ALL = bool(G.get("DXF_DETAIL_ALL"))        # user: details = columns + beams only for now ; the other detail drawers stay in code
    if DETAIL_ALL: x = ftg_details(ctx, G, x, DY) + 1.5
    x = col_schedule(ctx, G, x, DY) + 1.5
    x = beam_schedule(ctx, G, x, DY) + 1.5
    if G.get("SWALL", {}).get("on") and G["SWALL"].get("legs"): x = wall_schedule(ctx, G, x, DY) + 1.5
    if G.get("POOLS"): x = pool_schedule(ctx, G, x, DY) + 1.5
    if "TYP_BEAM" in doc.blocks:
        msp.add_blockref("TYP_BEAM", (x, DY - 6.0)); x += 10.5
    if DETAIL_ALL:
        x = slab_details(ctx, G, x, DY) + 1.5
        if STAIR_DES: x = stair_details(ctx, G, x, DY) + 1.5
        if G.get("STEEL"): x = roof_schedule(ctx, G, x, DY) + 1.5
        notes(ctx, G, DX0, DY - 10.0)
    out_path = out_path or os.path.join(G["P_DIR"], "out", "Structural_Drawings.dxf")
    doc.saveas(out_path)
    return out_path, sheets


# ---------------------------------------------------------------------- details
def _dtx(ctx, x, y, s, h=0.05, al=TA.MIDDLE_LEFT, rot=0.0, lay=None):
    t = ctx["msp"].add_text(str(s), height=h, rotation=rot, dxfattribs={"layer": lay or STY["det_text"][0], "style": STY["det_text"][1]})
    t.set_placement((x, y), align=al); return t

def _hoop(ctx, x0, y0, x1, y1, r, lay="steel"):
    """closed stirrup / tie with rounded corners (bulge 0.4142 = 90° arc), as in the sample sections"""
    r = max(0.0, min(r, (x1 - x0) / 3, (y1 - y0) / 3)); b = math.tan(math.radians(22.5))
    pts = [(x0 + r, y0, 0, 0, 0), (x1 - r, y0, 0, 0, b), (x1, y0 + r, 0, 0, 0), (x1, y1 - r, 0, 0, b), (x1 - r, y1, 0, 0, 0), (x0 + r, y1, 0, 0, b), (x0, y1 - r, 0, 0, 0), (x0, y0 + r, 0, 0, b)]
    ctx["msp"].add_lwpolyline(pts, format="xyseb", close=True, dxfattribs={"layer": lay})

def _ddim(ctx, p1, p2, base, ang):
    ctx["dim"](p1, p2, base, ang, k=1.0 / K, lay=STY["det_dim"][0], ds=STY["det_dim"][1])

def notes(ctx, G, x, y):
    MAT = G["MAT"]
    s = ("หมายเหตุ\\P - กำลังอัดคอนกรีตทรงกระบอกมาตรฐาน fc' = %g ksc. ที่อายุ 28 วัน\\P - เหล็กเสริมกลม SR24 fy = %s ksc.\\P - เหล็กเสริมข้ออ้อย %s fy = %s ksc.\\P"
         " - ระยะหุ้มคอนกรีต: เสา-คาน %.1f ซม., พื้น %.1f ซม., ฐานราก %.1f ซม." % (MAT["fc"], "{:,.0f}".format(MAT["fys"]), "SD40" if MAT["fy"] >= 3900 else "SD30",
                                                                         "{:,.0f}".format(MAT["fy"]), MAT["cover"], MAT["cover_slab"], MAT["cover_ftg"]))
    ctx["msp"].add_mtext(s, dxfattribs={"layer": STY["note"][0], "style": STY["note"][1], "char_height": 0.1, "insert": (x, y), "attachment_point": 1, "width": 9.0})

def ftg_details(ctx, G, x0, ytop):
    FOOT, FTYPES, COLUMNS, MAT, GEO = G["FOOT"], G["FTYPES"], G["COLUMNS"], G["MAT"], G["GEO"]
    msp, pl, ln = ctx["msp"], ctx["pl"], ctx["ln"]
    x = x0
    for ft in FTYPES:
        f = next(q for q in FOOT if q["type"] == ft); c = next((q for q in COLUMNS if q["id"] == f["id"]), None)
        B, L, t = f["B"], f.get("L", f["B"]), f["t"]
        ol = f.get("outline") or [(-B / 2, -L / 2), (B / 2, -L / 2), (B / 2, L / 2), (-B / 2, L / 2)]
        w = (max(p[0] for p in ol) - min(p[0] for p in ol)) * K; hh = (max(p[1] for p in ol) - min(p[1] for p in ol)) * K
        cx = x + 0.35 * U + w / 2; cy = ytop - 0.55 * U - hh / 2                       # plan
        pl([(cx + p[0] * K, cy - p[1] * K) for p in ol], STY["det_conc"], True)
        for (px, py) in f.get("piles") or []:
            msp.add_circle((cx + px * K, cy - py * K), f.get("pD", 0.2) / 2 * K, dxfattribs={"layer": STY["det_line"], "linetype": "HIDDEN" if "HIDDEN" in ctx["doc"].linetypes else "BYLAYER"})
        xs = sorted({round(p[0], 3) for p in ol}); ys = sorted({round(p[1], 3) for p in ol})
        _ddim(ctx, (cx + xs[0] * K, cy + ys[-1] * K), (cx + xs[-1] * K, cy + ys[-1] * K), (cx, cy + hh / 2 + 0.12 * U), 0)
        _ddim(ctx, (cx + xs[0] * K, cy - ys[-1] * K), (cx + xs[0] * K, cy - ys[0] * K), (cx - w / 2 - 0.12 * U, cy), 90)
        _dtx(ctx, cx, cy - hh / 2 - 0.1 * U, "PLAN", 0.06, TA.TOP_CENTER)
        # section
        sy = cy - hh / 2 - 0.45 * U - (GEO["floor_top"] - (GEO["ftg_base"] + t)) * K; ped_h = GEO["floor_top"] - (GEO["ftg_base"] + t)
        ps = (c["psec"]["b"] if c else 20) / 100.0
        pl([(cx - w / 2, sy - t * K), (cx + w / 2, sy - t * K), (cx + w / 2, sy), (cx + ps * K / 2, sy), (cx + ps * K / 2, sy + ped_h * K),
            (cx - ps * K / 2, sy + ped_h * K), (cx - ps * K / 2, sy), (cx - w / 2, sy)], STY["det_conc"], True)
        cv = MAT["cover_ftg"] / 100.0 * K; db = f.get("db", 12)
        ln((cx - w / 2 + cv, sy - t * K + cv), (cx + w / 2 - cv, sy - t * K + cv), STY["rebar"][0], lineweight=35)
        n = int(f["n"]); r = db / 2000.0 * K
        for i in range(n): ctx["dot"](cx - w / 2 + cv + (w - 2 * cv) * i / max(n - 1, 1), sy - t * K + cv + r * 1.4, r)
        for (px, py) in f.get("piles") or []:
            if abs(py) > 1e-6 and len(f.get("piles")) > 1 and any(abs(q[1]) < 1e-6 for q in f["piles"]): continue
            pr = f.get("pD", 0.2) / 2 * K
            pl([(cx + px * K - pr, sy - t * K), (cx + px * K - pr, sy - t * K - 0.35 * U), (cx + px * K + pr, sy - t * K - 0.35 * U), (cx + px * K + pr, sy - t * K)], STY["det_line"])
        lean = msp.add_hatch(dxfattribs={"layer": STY["det_hatch"]}); lean.set_pattern_fill("AR-SAND", scale=0.002)
        lean.paths.add_polyline_path([(cx - w / 2, sy - t * K), (cx + w / 2, sy - t * K), (cx + w / 2, sy - t * K - 0.05), (cx - w / 2, sy - t * K - 0.05)], is_closed=True)
        _ddim(ctx, (cx - w / 2, sy - t * K - 0.4 * U), (cx + w / 2, sy - t * K - 0.4 * U), (cx, sy - t * K - 0.48 * U), 0)
        _ddim(ctx, (cx - w / 2, sy - t * K), (cx - w / 2, sy), (cx - w / 2 - 0.1 * U, sy), 90)
        tx = cx + w / 2 + 0.08 * U
        _dtx(ctx, tx, sy + ped_h * K * 0.6, "ตอม่อ %dx%d ซม. %d-DB%d" % (c["psec"]["b"], c["psec"]["h"], c["psec"]["n"], c["psec"]["db"]) if c else "")
        _dtx(ctx, tx, sy + ped_h * K * 0.6 - 0.1, "ปลอก %s" % (c.get("ptie_str") or c.get("tie_str") or "") if c else "")
        _dtx(ctx, tx, sy - t * K * 0.3, "X %d-DB%d@%.3f  Y %d-DB%d@%.3f" % (f["n"], db, f["s"] / 100, f.get("ny", f["n"]), db, f.get("sy", f["s"]) / 100))
        _dtx(ctx, tx, sy - t * K - 0.08, "Lean Concrete 50mm.thk. / Compact sand 100mm.thk.")
        if f.get("kind") == "pile":
            _dtx(ctx, tx, sy - t * K - 0.2, "%d-%s" % (f["npile"], f.get("pile_label") or f.get("pile") or "เสาเข็ม"))
            _dtx(ctx, tx, sy - t * K - 0.3, "Allowable Load = %.0f T/P" % ((f.get("Pa") or 0) / 1000.0))
        else:
            _dtx(ctx, tx, sy - t * K - 0.2, "ฐานแผ่ q,net = %.1f T/sq.m." % ((f.get("qnet") or 0) / 1000.0))
        _dtx(ctx, cx, sy - t * K - 0.62 * U, ft, 0.2, TA.TOP_CENTER, lay="SYMBOLS")
        x = tx + 2.6
    ctx["scale_bar"](x - 2.0, ytop - 9.0, "1:25", 1.2, 0.05)
    return x

def col_schedule(ctx, G, x0, ytop):
    COLUMNS, COL_TYPES, MAT, col_bars, NSTORY = G["COLUMNS"], G["COL_TYPES"], G["MAT"], G["col_bars"], G["NSTORY"]
    rect, ln, msp = ctx["rect"], ctx["ln"], ctx["msp"]
    types = list(COL_TYPES.items()); CW, LW = 0.89, 1.45; SH, RH = 0.95, 0.15
    rows = [("col", "เสาชั้น 1%s" % (("–%d" % NSTORY) if NSTORY > 1 else ""), MAT["cover"]), ("ped", "ตอม่อ", MAT["cover_ftg"] if MAT.get("cover_ftg") else 5.0)]
    Wt = LW + CW * len(types); Ht = 0.38 + len(rows) * (SH + 3 * RH)
    y = ytop; L_ = STY["det_line"]
    rect(x0, y - Ht, x0 + Wt, y, L_)
    ln((x0, y - 0.38), (x0 + Wt, y - 0.38), L_); ln((x0, y), (x0 + LW, y - 0.38), L_)
    _dtx(ctx, x0 + LW - 0.05, y - 0.14, "COLUMN NO.", 0.05, TA.MIDDLE_RIGHT); _dtx(ctx, x0 + 0.12, y - 0.28, "COLUMN TO SUPPORT", 0.05)
    for i, (t, sec) in enumerate(types):
        xc = x0 + LW + CW * i; ln((xc, y), (xc, y - Ht), L_); _dtx(ctx, xc + CW / 2, y - 0.19, t.replace("C", "C-", 1) if t.startswith("C") and "-" not in t else t, 0.1, TA.MIDDLE_CENTER)
    yr = y - 0.38
    for kind, nm, cov in rows:
        ln((x0, yr), (x0 + Wt, yr), L_)
        _dtx(ctx, x0 + 0.12, yr - (SH + 3 * RH) / 2, nm, 0.07, TA.MIDDLE_LEFT)
        for i, (t, sec) in enumerate(types):
            cs = [c for c in COLUMNS if c["type"] == t]; c = cs[0]
            s = c["psec"] if kind == "ped" else sec
            tie = ((c.get("ptie_str") if kind == "ped" else c.get("tie_str")) or "").split(" ")[0]          # the table cell takes the tie size/spacing ; the tie pattern shows in the section
            xc = x0 + LW + CW * i; b, h = s["b"] / 100.0 * K, s["h"] / 100.0 * K
            cx, cy = xc + CW / 2 + 0.05, yr - SH / 2 + 0.04
            rect(cx - b / 2, cy - h / 2, cx + b / 2, cy + h / 2, STY["det_conc"])
            cv = cov / 100.0 * K; _hoop(ctx, cx - b / 2 + cv, cy - h / 2 + cv, cx + b / 2 - cv, cy + h / 2 - cv, 0.012)
            for (bx, by) in col_bars(s["b"], s["h"], s["n"], s["db"], (c["tie"][0] if c.get("tie") else 6) / 10.0, cov):
                ctx["dot"](cx + bx / 100.0 * K, cy + by / 100.0 * K, max(0.006, s["db"] / 2000.0 * K))
            _ddim(ctx, (cx - b / 2, cy + h / 2), (cx + b / 2, cy + h / 2), (cx, cy + h / 2 + 0.08), 0)
            _ddim(ctx, (cx - b / 2, cy - h / 2), (cx - b / 2, cy + h / 2), (cx - b / 2 - 0.08, cy), 90)
            _dtx(ctx, xc + 0.03, yr - SH + 0.04, "COVERING %g cm." % cov, 0.035)
            for j, (k_, v_) in enumerate((("SECTION", "%.2fx%.2f" % (s["b"] / 100, s["h"] / 100)), ("REINF.BARS", "%d-DB%d" % (s["n"], s["db"])), ("STIRRUPS", "1-" + tie if tie and not tie[0].isdigit() else tie))):
                yy = yr - SH - RH * j
                ln((xc, yy), (xc + CW, yy), L_); ln((xc + CW * 0.48, yy), (xc + CW * 0.48, yy - RH), L_)
                _dtx(ctx, xc + 0.03, yy - RH / 2, k_, 0.04); _dtx(ctx, xc + CW * 0.48 + 0.03, yy - RH / 2, v_, 0.04)
        yr -= SH + 3 * RH
    _dtx(ctx, x0, y + 0.2, "ตารางเสา (COLUMN SCHEDULE)", 0.14, lay="SYMBOLS")
    return x0 + Wt

def wall_schedule(ctx, G, x0, ytop):
    """shear wall / lift core schedule: one row per leg (lw × t, vertical bars and curtains, end bars, horizontal bars, special boundary, ratio)
    + wall footings + typical notes"""
    SW, MAT = G["SWALL"], G["MAT"]; rect, ln = ctx["rect"], ctx["ln"]; L_ = STY["det_line"]
    bt = lambda db: ("RB%d" if db == 9 else "DB%d") % db
    hd = ["ผนัง", "lw × t (ม.)", "เหล็กตั้ง", "เหล็กขอบ/ปลาย", "เหล็กนอน", "ขอบพิเศษ", "อัตราส่วน"]; ws = [0.55, 0.62, 0.95, 0.80, 0.85, 1.05, 0.50]
    RH = 0.15; rows = []
    for q_ in SW["legs"]:
        two = q_.get("curt", 2) == 2
        rows.append([q_["leg"]["id"], "%.2f × %.2f" % (q_["leg"]["lw"], q_["t"] / 100), "%s@%.2f %s" % (bt(q_["ver"]["db"]), q_["ver"]["s"] / 100, "2 แผง" if two else "แผงกลาง"),
                     "%d-%s ต่อปลาย" % (q_["ver"]["nb"], bt(q_["ver"]["dbb"])), "%s@%.2f%s" % (bt(q_["hor"]["db"]), q_["hor"]["s"] / 100, " 2 แผง" if two else ""),
                     ("L %.2f %s %d ขา @%.2f" % (q_["be"]["L"] / 100, bt(q_["be"]["db"]), q_["be"]["legs"], q_["be"]["s"] / 100)) if q_.get("be") else "-",
                     "%.2f %s" % (q_["ratio"], "OK" if q_["ok"] else "NG")])
    Wt = sum(ws); Ht = RH * (len(rows) + 1); y = ytop
    rect(x0, y - Ht, x0 + Wt, y, L_)
    xs = [x0]; [xs.append(xs[-1] + w) for w in ws]
    for xx in xs[1:-1]: ln((xx, y), (xx, y - Ht), L_)
    for j, h in enumerate(hd): _dtx(ctx, xs[j] + 0.03, y - RH / 2, h, 0.045)
    for i, r in enumerate(rows):
        yy = y - RH * (i + 1); ln((x0, yy), (x0 + Wt, yy), L_)
        for j, v in enumerate(r): _dtx(ctx, xs[j] + 0.03, yy - RH / 2, v, 0.04)
    yy = y - Ht - 0.12
    for w_ in (SW.get("walls") or []):
        f_ = w_.get("ftg") or {}
        if not f_.get("Bx"): continue
        _dtx(ctx, x0, yy, "ฐานรากผนัง SWF-%s: %.2f × %.2f × %.2f ม., เหล็กล่าง DB16@%.2f สองทาง%s%s" % (w_["id"], f_["Bx"], f_["By"], f_["t"], f_["s"] / 100,
             (", เข็ม %d ต้น" % f_["npile"]) if f_.get("kind") == "pile" else "", (", บ่อลิฟต์ลึก %.2f ม." % f_["pit"]) if f_.get("pit") else ""), 0.04); yy -= 0.09
    for n_ in ("หมายเหตุ: เหล็กตั้งฝังในฐานราก 30 ซม. + งอฉาก, ต่อทาบ 40db ทุกชั้น ; เหล็กนอนงอ 90° รอบเหล็กปลาย",
               "แกนลิฟต์: ออกแบบเป็นผืนแยก ; คานทับหลังประตูลิฟต์ตามรายการคำนวณ ; พื้นบ่อลิฟต์/ห้องเครื่องตามข้อมูลผู้ผลิตลิฟต์",
               "ผนังยึดกับพื้น/คานทุกชั้นด้วยเหล็กเดือย DB12@0.20 ; ระยะหุ้ม %.0f ซม." % G["MAT"].get("cover", 3.0)):
        _dtx(ctx, x0, yy, n_, 0.04); yy -= 0.09
    _dtx(ctx, x0, y + 0.2, "ตารางผนังรับแรงเฉือน / แกนลิฟต์ (SHEAR WALL SCHEDULE)", 0.14, lay="SYMBOLS")
    return x0 + Wt


def pool_schedule(ctx, G, x0, ytop):
    """swimming pool schedule: one row per pool (size, walls water face / outer face, base top / bottom) + notes (ACI 350)"""
    rect, ln = ctx["rect"], ctx["ln"]; L_ = STY["det_line"]
    b_ = lambda r: "DB%d@%.2f" % (r["db"], r["s"])
    hd = ["สระ", "Lx × Ly × H (ม.)", "ผนัง t", "ผนังยืน น้ำ/นอก", "ผนังนอน น้ำ/นอก", "พื้น t", "พื้น บน/ล่าง", "f'c"]; ws = [0.4, 0.85, 0.35, 0.95, 0.95, 0.35, 0.95, 0.35]
    RH = 0.15; rows = []
    for p_ in G["POOLS"]:
        W = p_["WD"]["x"]; B = p_["BD"]
        rows.append([p_["id"], "%.2f × %.2f × %.2f" % (p_["Lx"], p_["Ly"], p_["H"]), "%.2f" % p_["tw"], "%s / %s" % (b_(W["v_in"]), b_(W["v_out"])),
                     "%s / %s" % (b_(W["h_in"]), b_(W["h_out"])), "%.2f" % p_["tb"], "%s / %s" % (b_(B["xn"] if B["xn"]["As"] >= B["yn"]["As"] else B["yn"]), b_(B["xp"] if B["xp"]["As"] >= B["yp"]["As"] else B["yp"])), "%.0f" % p_["fc"]])
    Wt = sum(ws); Ht = RH * (len(rows) + 1); y = ytop
    rect(x0, y - Ht, x0 + Wt, y, L_)
    xs = [x0]; [xs.append(xs[-1] + w) for w in ws]
    for xx in xs[1:-1]: ln((xx, y), (xx, y - Ht), L_)
    for j, h in enumerate(hd): _dtx(ctx, xs[j] + 0.03, y - RH / 2, h, 0.045)
    for i, r in enumerate(rows):
        yy = y - RH * (i + 1); ln((x0, yy), (x0 + Wt, yy), L_)
        for j, v in enumerate(r): _dtx(ctx, xs[j] + 0.03, yy - RH / 2, v, 0.04)
    yy = y - Ht - 0.12
    for n_ in ("หมายเหตุ: คอนกรีตกันซึม w/c ≤ 0.45 ; ระยะหุ้มผิวสัมผัสน้ำ 5 ซม. ; Water stop PVC 6\" ที่รอยต่อพื้น-ผนังและรอยต่อหยุดเท",
               "เหล็กมุมผนังเสริม L ทั้งสองผิวยาว ≥ ld ; เหล็กผนังยืนยึดเข้าพื้นสระ/คานรองรับ ; ทดสอบขังน้ำ 24–72 ชม. ก่อนปูกระเบื้อง",
               "ออกแบบตาม ACI 350-06 (Sd = 1.3, fs ใช้งาน ≤ fs,max) และ ACI 350.3-06 (แรงดันน้ำพลศาสตร์)"):
        _dtx(ctx, x0, yy, n_, 0.04); yy -= 0.09
    return x0 + Wt


def beam_schedule(ctx, G, x0, ytop):
    GROUP_INFO, BEAM_SPANS, MAT = G["GROUP_INFO"], G["BEAM_SPANS"], G["MAT"]
    rect, ln, msp = ctx["rect"], ctx["ln"], ctx["msp"]
    L_ = STY["det_line"]; CW, HH, SH, RH = 0.92, 0.45, 1.3, 0.2
    cells = []
    for g, gi in GROUP_INFO.items():               # continuous beam: 2 sections (ริมคาน = top + layer-2 top, กลางคาน = bottom + layer-2 bottom) ; single span: 1 section
        sp_ = gi.get("spans") or []
        cont_ = any(any(bool(c_) for c_ in (s_.get("cont") or ())) for s_ in sp_)
        t2_ = max([tuple(s_.get("top2") or (0, 12)) for s_ in sp_] or [(0, 12)], key=lambda t: t[0] * t[1] ** 2)
        b2_ = max([tuple(s_.get("bot2") or (0, 12)) for s_ in sp_] or [(0, 12)], key=lambda t: t[0] * t[1] ** 2)
        st_ = "%d-RB%d @%.3f" % (gi.get("nl", 2) // 2, gi.get("sd", 6), gi["s"] / 100)
        if cont_: cells.append((g, [("ริมคาน (SUPPORT)", gi["b"], gi["h"], gi["top"], t2_, gi["bot"], (0, 12), st_),
                                    ("กลางคาน (MIDDLE)", gi["b"], gi["h"], gi["top"], (0, 12), gi["bot"], b2_, st_)]))
        else: cells.append((g, [("ทั้งช่วง (ALL SPAN)", gi["b"], gi["h"], gi["top"], t2_, gi["bot"], b2_, st_)]))
    for sm in [s for s in BEAM_SPANS if s.get("mod")]:
        st = "%d-RB%d @%.3f" % (sm.get("nl", 2) // 2, sm.get("sd", 6), sm["stir"]["s"] / 100)
        if any(bool(c_) for c_ in (sm.get("cont") or ())):
            cells.append(("%s*" % sm["orig"], [("ริมคาน (SUPPORT)", sm["b"], sm["h"], sm["top"], sm["top2"], sm["bot"], (0, 12), st),
                                             ("กลางคาน (MIDDLE)", sm["b"], sm["h"], sm["top"], (0, 12), sm["bot"], sm["bot2"], st)]))
        else: cells.append(("%s*" % sm["orig"], [("ทั้งช่วง (ALL SPAN)", sm["b"], sm["h"], sm["top"], sm["top2"], sm["bot"], sm["bot2"], st)]))
    per_row = 8; LB = 1.85; x = x0 + LB; y = ytop; nrow = 0; col = 0; xmax = x
    _dtx(ctx, x0, y + 0.2, "ตารางคาน (SECTION REINFORCEMENT)", 0.14, lay="SYMBOLS")
    LBL = ("SECTION B x D (m.)", "TOP + EXTRA REINFORCEMENT", "BOTTOM + EXTRA REINFORCEMENT", "STIRRUP")
    def row_labels(yy):
        rect(x0, yy - (HH + SH + 4 * RH), x0 + LB, yy, L_)
        _dtx(ctx, x0 + LB / 2, yy - HH / 2, "SECTION REINFORCEMENT", 0.07, TA.MIDDLE_CENTER)
        for j, s in enumerate(LBL): _dtx(ctx, x0 + 0.05, yy - HH - SH - RH * j - RH / 2, s, 0.035)
    row_labels(y)
    bs = lambda t: ("%d-DB%d" % t) if t and t[0] else ""
    for g, parts in cells:
        w = CW * len(parts)
        if col + len(parts) > per_row:
            nrow += 1; col = 0; x = x0 + LB; y -= HH + SH + 4 * RH + 0.15; row_labels(y)
        rect(x, y - (HH + SH + 4 * RH), x + w, y, L_, lineweight=35)
        _dtx(ctx, x + w / 2, y - 0.11, g, 0.1, TA.MIDDLE_CENTER)
        for j, (nm, b, h, top, top2, bot, bot2, st) in enumerate(parts):
            xc = x + CW * j
            if j: ln((xc, y - 0.22), (xc, y - HH - SH - 4 * RH), L_)
            _dtx(ctx, xc + CW / 2, y - 0.31, nm, 0.045, TA.MIDDLE_CENTER)
            ln((xc, y - HH), (xc + CW, y - HH), L_)
            bb, hh = b / 100.0 * K, h / 100.0 * K; cx, top_y = xc + CW / 2 + 0.05, y - HH - 0.25
            rect(cx - bb / 2, top_y - hh, cx + bb / 2, top_y, STY["det_conc"])          # plain rectangle + rounded stirrup + bars (user's style, as the column sections)
            cv = MAT["cover"] / 100.0 * K; sd_ = 0.006 if "RB6" in st else 0.009
            _hoop(ctx, cx - bb / 2 + cv, top_y - hh + cv, cx + bb / 2 - cv, top_y - cv, 0.012)
            def row(n, db, yy):
                r = db / 2000.0
                for i in range(n): ctx["dot"](cx - bb / 2 + cv + sd_ + r + (bb - 2 * cv - 2 * sd_ - 2 * r) * i / max(n - 1, 1), yy(r), r)
            nt = top[0] + (top2[0] if top2 else 0); nb = bot[0] + (bot2[0] if bot2 else 0)
            row(nt, top[1], lambda r: top_y - cv - sd_ - r); row(nb, bot[1], lambda r: top_y - hh + cv + sd_ + r)
            _ddim(ctx, (cx - bb / 2, top_y), (cx + bb / 2, top_y), (cx, top_y + 0.1), 0)
            _ddim(ctx, (cx - bb / 2, top_y), (cx - bb / 2, top_y - hh), (cx - bb / 2 - 0.1, top_y), 90)
            vals = ("%.2fx%.2f" % (b / 100, h / 100), bs(top) + ("+" + bs(top2) if top2 and top2[0] else ""), bs(bot) + ("+" + bs(bot2) if bot2 and bot2[0] else ""), st)
            for k_, v_ in enumerate(vals):
                yy = y - HH - SH - RH * k_
                ln((xc, yy), (xc + CW, yy), L_); _dtx(ctx, xc + CW / 2, yy - RH / 2, v_, 0.06, TA.MIDDLE_CENTER)
        x += w; col += len(parts); xmax = max(xmax, x)
    return xmax


# ---------------------------------------------------------------------- slabs (S1 / GS / PS / cantilever) — drawn like the sample's slab sheet
def _leader(ctx, p_tip, p_txt, s, h=0.05, right=True):
    ctx["msp"].add_line(p_tip, (p_txt[0], p_txt[1]), dxfattribs={"layer": STY["leader"]})
    ctx["msp"].add_line(p_txt, (p_txt[0] + (0.25 if right else -0.25), p_txt[1]), dxfattribs={"layer": STY["leader"]})
    _dtx(ctx, p_txt[0] + (0.27 if right else -0.27), p_txt[1], s, h, TA.MIDDLE_LEFT if right else TA.MIDDLE_RIGHT)

def _bar(ctx, pts):
    ctx["msp"].add_lwpolyline(pts, dxfattribs={"layer": "steel"})

def _slab_strip(ctx, x0, y0, L, t, label, sub, top_s, bot_s, db=9, ends=True, cover=0.02, ground=False):
    """slab cross-section with a break in the middle, supporting beam stubs (0.20 × 0.35) at both ends, bottom bars with hooks,
    top bars over L/4 at the ends, distribution-bar dots, leaders and the L/4 marks"""
    msp, pl = ctx["msp"], ctx["pl"]; hb, bd = 0.20, 0.35; m = x0 + L / 2
    if ends:
        for xa in (x0, x0 + L - hb):
            pl([(xa, y0 - t), (xa, y0 - bd), (xa + hb, y0 - bd), (xa + hb, y0 - t)], STY["det_conc"])
    pl([(x0, y0), (m - 0.03, y0), (m - 0.01, y0 + 0.02), (m + 0.01, y0 - t - 0.02), (m + 0.03, y0 - t)], STY["det_conc"])   # break line
    pl([(m + 0.03, y0), (x0 + L, y0), (x0 + L, y0 - t), (m + 0.03, y0 - t)], STY["det_conc"]); pl([(m - 0.03, y0 - t), (x0, y0 - t), (x0, y0)], STY["det_conc"])
    if ground:
        h = msp.add_hatch(dxfattribs={"layer": STY["det_hatch"]}); h.set_pattern_fill("AR-SAND", scale=0.004)
        h.paths.add_polyline_path([(x0 + 0.05, y0 - t), (x0 + L - 0.05, y0 - t), (x0 + L - 0.15, y0 - t - 0.06), (x0 + 0.15, y0 - t - 0.06)], is_closed=True)
        _dtx(ctx, x0 + 0.3, y0 - t - 0.16, "100 THK. SAND COMPACTED", 0.045)
    c = cover; yb = y0 - t + c; yt_ = y0 - c; r = db / 2000.0
    _bar(ctx, [(x0 + 0.03, yb + 0.06), (x0 + 0.03, yb), (x0 + L - 0.03, yb), (x0 + L - 0.03, yb + 0.06)])
    n = max(int(L / 0.15), 4)
    for i in range(n + 1): ctx["dot"](x0 + 0.08 + (L - 0.16) * i / n, yb + 2 * r, r)
    if top_s:
        for xa, xb in ((x0 + 0.03, x0 + L / 4), (x0 + L - L / 4, x0 + L - 0.03)):
            _bar(ctx, [(xa, yt_ - 0.05) if xa < m else (xa, yt_), (xa, yt_), (xb, yt_), (xb, yt_ - 0.05) if xb > m else (xb, yt_)])
            k_ = max(int((xb - xa) / 0.15), 1)
            for i in range(k_ + 1): ctx["dot"](xa + 0.03 + (xb - xa - 0.06) * i / k_, yt_ - 2 * r, r)
        _ddim(ctx, (x0, y0 + 0.02), (x0 + L / 4, y0 + 0.02), (x0, y0 + 0.45), 0)
        _ddim(ctx, (x0 + L - L / 4, y0 + 0.02), (x0 + L, y0 + 0.02), (x0, y0 + 0.45), 0)
        _leader(ctx, (x0 + L * 0.12, yt_), (x0 + L * 0.12, y0 + 0.25), top_s, right=True)
        _leader(ctx, (x0 + L * 0.88, yt_), (x0 + L * 0.88, y0 + 0.25), top_s, right=False)
    _leader(ctx, (x0 + L * 0.3, yb), (x0 + L * 0.3, y0 - t - 0.25 - (0.12 if ground else 0)), bot_s, right=True)
    _ddim(ctx, (x0 + L, y0), (x0 + L, y0 - t), (x0 + L + 0.12, y0), 90)
    if ends: _ddim(ctx, (x0, y0 - bd - 0.05), (x0 + L, y0 - bd - 0.05), (x0, y0 - bd - 0.2), 0)
    if sub: _dtx(ctx, m, y0 - bd - 0.32, sub, 0.05, TA.TOP_CENTER)
    _dtx(ctx, m, y0 - bd - 0.42, label, 0.1, TA.TOP_CENTER, lay="SYMBOLS")

def slab_details(ctx, G, x0, ytop):
    SLABS, SR, MAT, LOAD = G["SLABS"], G.get("SLAB_RES") or {}, G["MAT"], G["LOAD"]
    SS = G.get("SLAB_SEC") or {}; kinds = {z["mark"]: z["kind"] for z in SLABS}
    x = x0; y = ytop - 0.5; col = 0
    _dtx(ctx, x0, ytop + 0.2, "รายละเอียดพื้น (SLAB DETAILS)", 0.14, lay="SYMBOLS")
    def nxt(w):
        nonlocal x, y, col
        col += 1
        if col % 2 == 0: x += w + 1.0; y = ytop - 0.5
        else: y -= 1.55
    for mk, kd in sorted(kinds.items()):
        if kd == "twoway" or mk.startswith("S"):
            sc = SS.get("S1") or dict(t=0.10, s=0.20, db=9); L = 2.8
            st_ = "RB%d @%.3f" % (sc.get("db", 9), sc["s"])
            _slab_strip(ctx, x, y, L, sc["t"], mk, "SHORT SPAN (L1)", st_, st_, sc.get("db", 9))
            nxt(L)
        elif kd == "ground":
            sc = SS.get("GS") or dict(t=0.10, s=0.20, db=9); L = 2.4; st_ = "RB%d @%.3f # (ทั้งสองทาง)" % (sc.get("db", 9), sc["s"])
            _slab_strip(ctx, x, y, L, sc["t"], mk, "SEE ARCH. DWG.", None, st_, sc.get("db", 9), ends=False, ground=True)
            nxt(L)
        elif kd == "plank":
            ps = SR.get("PS") or {}; L = 2.4; t = 0.10
            _slab_strip(ctx, x, y, L, t, mk, "PRECAST SLAB หนา 5 ซม. + TOPPING หนา 5 ซม.", None, (ps.get("mesh") or "WIREMESH 4 mm. @0.20#").split(" (")[0], 6)
            _dtx(ctx, x + L / 2, y - 0.95, "รับน้ำหนักบรรทุก LL = %s kg./sq.m., SDL = %s kg./sq.m. (ต้องการรับได้ %s kg./sq.m.)" % (
                "{:,.0f}".format(LOAD.get("LL", 200)), "{:,.0f}".format(LOAD.get("SDL", 0)), "{:,.0f}".format(ps.get("wsup", 0))), 0.045, TA.TOP_CENTER)
            _leader(ctx, (x + 0.1, y - 0.05), (x + 0.1, y + 0.3), "DOWEL BAR RB9 @0.20", right=True)
            nxt(L)
    for cs in (G.get("CSLABS") or [])[:6]:
        t = float(cs.get("t", 0.10)); Lc = max(abs(cs["x"][1] - cs["x"][0]) if cs.get("line", "").find("-Y") >= 0 else abs(cs["y"][1] - cs["y"][0]), 0.6)
        Lc = min(Lc, 2.0); msp, pl = ctx["msp"], ctx["pl"]
        pl([(x, y), (x + 0.2 + Lc, y), (x + 0.2 + Lc, y - t), (x + 0.2, y - t), (x + 0.2, y - 0.35), (x, y - 0.35), (x, y)], STY["det_conc"])
        des = cs.get("des") or {}; db = int(des.get("db", 9) if isinstance(des, dict) else 9); ss = float(des.get("s", 0.20) if isinstance(des, dict) else 0.20)
        _bar(ctx, [(x + 0.05, y - 0.30), (x + 0.05, y - 0.025), (x + 0.2 + Lc - 0.03, y - 0.025), (x + 0.2 + Lc - 0.03, y - t + 0.03)])
        for i in range(max(int(Lc / 0.15), 2) + 1): ctx["dot"](x + 0.25 + (Lc - 0.1) * i / max(int(Lc / 0.15), 2), y - 0.025 - db / 1000.0, db / 2000.0)
        _leader(ctx, (x + 0.2 + Lc * 0.5, y - 0.025), (x + 0.2 + Lc * 0.5, y + 0.3), "RB%d @%.3f" % (db, ss), right=True)
        _ddim(ctx, (x + 0.2, y - t - 0.05), (x + 0.2 + Lc, y - t - 0.05), (x + 0.2, y - 0.5), 0)
        _ddim(ctx, (x + 0.2 + Lc, y), (x + 0.2 + Lc, y - t), (x + 0.2 + Lc + 0.12, y), 90)
        _dtx(ctx, x + 0.2 + Lc / 2, y - 0.62, cs["id"], 0.1, TA.TOP_CENTER, lay="SYMBOLS")
        nxt(Lc + 0.2)
    return x + 3.2

# ---------------------------------------------------------------------- stairs: section along the walking line (flights unfolded)
def stair_details(ctx, G, x0, ytop):
    """one section per flight, as the sample's stair sheet: steps, waist slab t, landing / platform, supporting beam stubs,
    main bars DB12 along the waist (bent into the landing), distribution RB9 dots, riser / tread / height dimensions"""
    pl = ctx["pl"]; x = x0
    _dtx(ctx, x0, ytop + 0.2, "รายละเอียดบันได (STAIR DETAILS)", 0.14, lay="SYMBOLS")
    for d in G.get("STAIR_DES") or []:
        g = d["g"]; r, tr, t = g["riser"], g["tread"], d["t"]; sm = d["s_main"] / 100.0 if d["s_main"] > 1 else d["s_main"]
        cs = tr / math.hypot(tr, r); off = t / cs
        for k_, f in enumerate(g["flights"]):
            n = f["n"]; nt = max(n - 1, 1); h = n * r; run = nt * tr
            X0, Y0 = x + 0.5, ytop - 0.8 - h
            prof = [(X0 - 0.45, Y0)]
            for i in range(n):
                xx = X0 + i * tr; prof += [(xx, Y0 + i * r), (xx, Y0 + (i + 1) * r)]
                if i < n - 1: prof.append((xx + tr, Y0 + (i + 1) * r))
            top = X0 + (n - 1) * tr; plat = 0.9
            prof.append((top + plat, Y0 + h))
            pl(prof, STY["det_conc"])
            k = r / tr; tb = 0.12                                   # soffit: parallel to the step corners, offset t/cos ; meets the lower slab and the platform
            xa = X0 + (off - tb) * tr / r; xb = X0 + (h - t + off) * tr / r
            pl([(X0 - 0.45, Y0 - tb), (xa, Y0 - tb), (xb, Y0 + h - t), (top + plat, Y0 + h - t), (top + plat, Y0 + h)], STY["det_conc"])
            ctx["rect"](top + plat - 0.2, Y0 + h - 0.40, top + plat, Y0 + h - t, STY["det_conc"])            # landing / floor beam stub
            cv = 0.03; dc = cv / cs
            _bar(ctx, [(X0 - 0.35, Y0 - tb + cv), (xa + dc * tr / r * 0, Y0 - tb + cv), (xb, Y0 + h - t + cv), (top + plat - 0.05, Y0 + h - t + cv), (top + plat - 0.05, Y0 + h - t + 0.08)])
            for q in range(1, nt):
                xq = X0 + q * tr; ctx["dot"](xq, Y0 - off + (xq - X0) * k + cv + 0.016, 0.0045)
            mx_, my_ = X0 + run * 0.55, Y0 - off + run * 0.55 * r / tr + 0.03
            _leader(ctx, (mx_, my_), (mx_ + 0.5, my_ - 0.45), "DB12 @%.3f (เหล็กหลัก)" % sm, right=True)
            _leader(ctx, (mx_ - 0.3, my_ - 0.2), (mx_ + 0.5, my_ - 0.6), "RB9 @0.200 (เหล็กกระจาย)", right=True)
            _ddim(ctx, (top + plat + 0.05, Y0), (top + plat + 0.05, Y0 + h), (top + plat + 0.35, Y0), 90)
            _ddim(ctx, (X0, Y0 - 0.5), (top, Y0 - 0.5), (X0, Y0 - 0.62), 0)
            _dtx(ctx, (X0 + top) / 2, Y0 - 0.85, "%s ช่วงที่ %d : ลูกตั้ง %d × %.3f ม. ลูกนอน %.3f ม. ท้องบันไดหนา %.2f ม. (ระดับ +%.2f → +%.2f)" % (
                d["id"], k_ + 1, n, r, tr, t, f["z0"], f["z1"]), 0.055, TA.TOP_CENTER)
            _dtx(ctx, (X0 + top) / 2, Y0 - 1.0, "%s-%d" % (d["id"], k_ + 1), 0.14, TA.TOP_CENTER, lay="SYMBOLS")
            x = top + plat + 1.4
    return x

# ---------------------------------------------------------------------- roof steel members table
def roof_schedule(ctx, G, x0, ytop):
    ST = G.get("STEEL") or {}; rect, ln = ctx["rect"], ctx["ln"]; L_ = STY["det_line"]
    rows = [(v.get("name") or k, "□%gx%gx%g" % (v["sec"][1] * 10, v["sec"][0] * 10, v["sec"][2] * 10) if v.get("sec") else "", "ผ่าน" if v.get("ok") else "ไม่ผ่าน") for k, v in ST.items()]
    W = [3.2, 1.2, 0.6]; RH = 0.16; y = ytop
    _dtx(ctx, x0, ytop + 0.2, "ตารางเหล็กโครงหลังคา (ROOF STEEL)", 0.14, lay="SYMBOLS")
    rect(x0, y - RH * (len(rows) + 1), x0 + sum(W), y, L_)
    for j, hd in enumerate(("ชิ้นส่วน", "หน้าตัด (มม.)", "ตรวจสอบ")): _dtx(ctx, x0 + sum(W[:j]) + 0.05, y - RH / 2, hd, 0.06)
    for i, rw in enumerate(rows):
        yy = y - RH * (i + 1); ln((x0, yy), (x0 + sum(W), yy), L_)
        for j, v in enumerate(rw): _dtx(ctx, x0 + sum(W[:j]) + 0.05, yy - RH / 2, v, 0.05)
    for j in range(1, 3): ln((x0 + sum(W[:j]), y), (x0 + sum(W[:j]), y - RH * (len(rows) + 1)), L_)
    _dtx(ctx, x0, y - RH * (len(rows) + 1) - 0.12, "เหล็กรูปพรรณ Fy = %s ksc. ; รอยเชื่อมรอบรอยต่อ ; ทาสีกันสนิม 2 ชั้น" % "{:,.0f}".format(G["MAT"].get("steel_Fy", 2400)), 0.05)
    return x0 + sum(W)
