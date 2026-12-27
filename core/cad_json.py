# -*- coding: utf-8 -*-
import os as _os_pd; P_DIR = _os_pd.environ.get("RC_PROJ_DIR") or _os_pd.path.dirname(_os_pd.path.abspath(__file__))   # project folder: env RC_PROJ_DIR or this script's folder
import json, math
import ezdxf
from ezdxf.enums import TextEntityAlignment
from engine import *
from pile_catalog import PILE_CAT
import shearwall as _SWr
from qto import QTO, SUM, STEEL_W, ROOF_AREA, ROOF_AREA_SLOPE
ZR_ = GEO["z_roof"]

from roofgeom import ROOF_GEOM, ROOF_GEOM_3D, MEM, FACES, TRIS, ZE, Z0, zpt, LEN_BY_KIND, CNT_BY_KIND

# =========================================================== JSON
def r3(v): return round(float(v), 3)
nodes = []
for c in COLUMNS:
    for lvl, z in (("FTG", GEO["ftg_base"] + GEO["ftg_t"]), ("F1", LEVZ[PLANT_BASE[c["id"]]] if (EXPL and c["id"] in PLANT_BASE) else GEO["floor_top"]), ("RF", (LEVZ[COLTOP(c["id"])] if EXPL else GEO["floor_top"] + COLH.get(c["id"], GEO["col_h"])))):
        if lvl == "RF" and not c["upper"]: continue
        if lvl == "FTG" and c.get("planted"): continue
        nodes.append(dict(id="%s-%s" % (c["id"], lvl), x=c["x"], y=c["y"], z=r3(z)))
elements = []
# 6D explicit levels: floor lines of level k ≥ 2 are exported to the page as "mid" beams at their own height (z) with their level number (lev)
_UPL = lambda l: l["level"] == F and l.get("lev", 1) > 1
_xlv = lambda l: "mid" if _UPL(l) else l["level"]
for s in BEAM_SPANS:
    l = LN[s["line"]]
    p1 = (s["x1"], l["fixed"]) if l["orient"] == "x" else (l["fixed"], s["x1"])
    p2 = (s["x2"], l["fixed"]) if l["orient"] == "x" else (l["fixed"], s["x2"])
    z = (l["z"] if _UPL(l) else GEO["floor_top"]) if l["level"] == F else (l["z"] if l["level"] == MID else GEO["z_roof"])
    elements.append(dict(id="%s-%d" % (s["line"], s["span_no"]), type="beam", level=_xlv(l), lev=l.get("lev", 1), section=s["group"], original_mark=s["orig"], mark0=(l["marks"][s["span_no"] - 1] if s["span_no"] - 1 < len(l["marks"]) else s["orig"]),
                         start=[r3(p1[0]), r3(p1[1]), r3(z)], end=[r3(p2[0]), r3(p2[1]), r3(z)], supports=[s["sup1"], s["sup2"]],
                         length=r3(s["L"]), bh=[s["b"], s["h"]]))          # the span's own b × h (cm): the mark schedule shows its governing span, which may be another (edited) section
    if s.get("mod"):
        elements[-1]["rebar_override"] = dict(b=s["b"], h=s["h"], top=list(s["top"]), bot=list(s["bot"]), top2=list(s["top2"]), bot2=list(s["bot2"]),
                                              sd=EDITS["sec"]["%s-%d" % (s["line"], s["span_no"])]["sd"], nl=int(s.get("nl", 2)), s=s["stir"]["s"] / 100, **({"s2": s["stir"]["s2"] / 100} if s["stir"].get("s2") else {}), tor=list(s.get("tor", (0, 12))), cut=EDITS["sec"]["%s-%d" % (s["line"], s["span_no"])].get("cut"),
                                              note="แก้ไขจากหน้าโมเดล 3D: เหล็กบนชั้น 2 ยาว L/%d ที่ริมคาน," % s.get("cut", 4) + " เหล็กล่างชั้น 2 ยาว 3L/4 กลางคาน")
for x in STEEL_LINES:                       # steel roof beams per span (kept as 'beam' with steel flag for the viewer)
    l = LN[x["line"]]; sec_ = STEEL_SEC[x["mark"]]; zt = ZR_ + sec_[1] / 100
    sx_ = [p[1] for p in l["sups"]]
    for k in [x["span"] - 1]:
        a_, b_ = x["a"], x["b"]
        p1 = (a_, l["fixed"]) if l["orient"] == "x" else (l["fixed"], a_); p2 = (b_, l["fixed"]) if l["orient"] == "x" else (l["fixed"], b_)
        elements.append(dict(id="%s-%d" % (l["id"], k + 1), type="beam", level=l["level"], steel=True, section=x["mark"], original_mark=x["mark"],
                             start=[r3(p1[0]), r3(p1[1]), r3(zt)], end=[r3(p2[0]), r3(p2[1]), r3(zt)], supports=[l["sups"][k][0], l["sups"][k + 1][0]],
                             length=r3(b_ - a_)))
for c in COLUMNS:
    if not c["upper"]:
        elements.append(dict(id="PED-" + c["id"], type="pedestal", section=c["ptype"], start_node=c["id"] + "-FTG", end_node=c["id"] + "-F1", length=r3(ped_h)))
        continue
    elements.append(dict(id="COL-" + c["id"], type="column", section=c["type"], start_node=c["id"] + "-F1", end_node=c["id"] + "-RF", length=round(LEVZ[COLTOP(c["id"])] - (LEVZ[PLANT_BASE[c["id"]]] if c["id"] in PLANT_BASE else GEO["floor_top"]), 3) if EXPL else COLH.get(c["id"], GEO["col_h"])))
    if not c.get("planted"): elements.append(dict(id="PED-" + c["id"], type="pedestal", section=c["ptype"], start_node=c["id"] + "-FTG", end_node=c["id"] + "-F1", length=r3(ped_h)))
for f in FOOT:
    c = [x for x in COLUMNS if x["id"] == f["id"]][0]
    _o = f.get("off") or (0.0, 0.0)              # strap footing: centre set back from the column (towards the interior column)
    elements.append(dict(id="FTG-" + f["id"], type="footing", section=f["type"], center=[r3(c["x"] + _o[0]), r3(c["y"] + _o[1]), r3(GEO["ftg_base"] + GEO["ftg_t"] - f["t"])], size=[f["B"], f.get("L", f["B"]), f["t"]],
                         piles=[[r3(p_[0]), r3(p_[1])] for p_ in f.get("piles", [])], shape=f.get("shape", "rect"), outline=[[r3(p_[0]), r3(p_[1])] for p_ in f.get("outline", [])]))
for S_ in STRAPS:                               # strap beams: bottom at the edge footing's bottom, top = bottom + h
    c1_ = [x for x in COLUMNS if x["id"] == S_["frm"]][0]; c2_ = [x for x in COLUMNS if x["id"] == S_["to"]][0]; f1_ = [x for x in FOOT if x["id"] == S_["frm"]][0]
    zb_ = GEO["ftg_base"] + GEO["ftg_t"] - f1_["t"]
    elements.append(dict(id="SB-" + S_["frm"], type="strap", p1=[r3(c1_["x"]), r3(c1_["y"])], p2=[r3(c2_["x"]), r3(c2_["y"])], b=r3(S_["b"]), h=r3(S_["h"]), zb=r3(zb_),
                         ax=S_["ax"], top="%d-DB%d" % (S_["n_top"], S_["db_top"]), bot="%d-DB%d" % (S_["n_bot"], S_["db_bot"]), st="RB%d@%.2f" % (S_["st_db"], S_["s_st"] / 100),
                         to=S_["to"], frm=S_["frm"], e=r3(S_["e"]), R1=r3(S_["R1s"]), Mu=r3(S_["Mneg"]), ok=bool(S_["ok"])))
for z in SLABS:
    elements.append(dict(id=z["id"], type="slab", mark=z["mark"], kind=z["kind"], x=list(z["x"]), y=list(z["y"]), **({"pool": z["pool"], "t": z["t"]} if z.get("pool") else {}),
                         z=(LEVZ[z["lev"]] if z.get("lev", 1) > 1 else (0.05 if z["kind"] == "ground" else GEO["floor_top"])), lev=z.get("lev", 1), room=z["room"], **({"open": [r3(v) for v in z["open"]]} if z.get("open") else {}),
                         **({"qfix": [k_[1] for k_ in ("qD", "qL") if z.get(k_) is not None]} if (z.get("qD") is not None or z.get("qL") is not None) else {})))      # loads given by the import: not scaled by SDL / LL settings
for cs in CSLABS:
    elements.append(dict(id=cs["id"], type="slab", mark="CC" if cs.get("kind") == "corner" else "CS", kind="cant", x=list(cs["x"]), y=list(cs["y"]), t=cs["t"],
                         z=GEO["floor_top"] if cs["level"] == F else GEO["z_roof"], room=cs["room"], line=cs["line"]))
for q in QTO["steel"]:
    elements.append(dict(id="QTO-" + q["id"], type="steel_roof_qto", member=q["member"], section=q["sec"], length=r3(q["L"]), n=q["n"]))
sections = {}
for g, gi in GROUP_INFO.items():
    sections[g] = dict(type="rc_beam", b_cm=gi["b"], h_cm=gi["h"], top=bars_t if (bars_t := "%d-DB%d" % gi["top"]) else "", bottom="%d-DB%d" % gi["bot"],
                       stirrup="RB%d@%.3f" % (gi.get("sd", 6), gi["s"] / 100) + ({3: " (3 ขา)", 4: " (2 ปลอก 4 ขา)"}.get(gi.get("nl", 2), "")), nl=gi.get("nl", 2), **({"s2": gi["s2"] / 100} if gi.get("s2") else {}), original_marks=gi["origs"], tor=list(gi.get("tor", (0, 12))))
for mk, sec_ in STEEL_SEC.items():
    p_ = sprops(sec_)
    sections[mk] = dict(type="steel_box", name=secname(sec_), b_cm=sec_[0], h_cm=sec_[1], t_cm=sec_[2], A_cm2=r3(p_["A"]), Ix_cm4=r3(p_["Ix"]), Sx_cm3=r3(p_["Sx"]),
                        Aw_cm2=r3(p_["Aw"]), w_kg_m=r3(p_["w"]), Fy=MAT["steel_Fy"], top="", bottom="", stirrup="", spec=(sec_.spec if isinstance(sec_, Sec) else None))
for t, sec in COL_TYPES.items():
    sections[t] = dict(type="rc_column", b_cm=sec["b"], h_cm=sec["h"], main="%d-DB%d" % (sec["n"], sec["db"]), tie=[c_ for c_ in COLUMNS if c_["type"] == t][0]["tie_str"])
for c_ in COLUMNS:                                   # pedestal types edited separately from the column (P1, P2 …)
    if c_["ped_edited"] and c_["ptype"] not in sections:
        ps_ = c_["psec"]; sections[c_["ptype"]] = dict(type="rc_column", b_cm=ps_["b"], h_cm=ps_["h"], main="%d-DB%d" % (ps_["n"], ps_["db"]), tie=c_["ptie_str"], pedestal=True)
for ft in FTYPES:
    f = [x for x in FOOT if x["type"] == ft][0]; dbf = f.get("db", 12)
    sections[ft] = dict(type="pile_cap" if f.get("kind", "pile") == "pile" else "spread_footing", B_m=f["B"], L_m=f.get("L", f["B"]), t_m=f["t"],
                        rebar="X %d-DB%d@%.3f, Y %d-DB%d@%.3f" % (f["n"], dbf, f["s"] / 100, f.get("ny", f["n"]), dbf, f.get("sy", f["s"]) / 100),
                        rebar_x="%d-DB%d" % (f["n"], dbf), rebar_y="%d-DB%d" % (f.get("ny", f["n"]), dbf), piles=f["npile"], pile_xy=[[r3(p_[0]), r3(p_[1])] for p_ in f.get("piles", [])],
                        pile=f.get("pile") or None, pile_L_m=f.get("pL") or None, pile_Pa_kg=f.get("Pa") if f.get("kind") == "pile" else None, qnet_kg_m2=r3(f["qnet"]) if f.get("kind") == "spread" else None)
sections.update({"PS": dict(type="precast_plank", plank_cm=5, topping_cm=5, mesh="Ø4@0.15", required_safe_load_kg_m2=SLAB_RES["PS"]["wsup"]),
                 "S1": dict(type="two_way_slab", t_cm=round(SLAB_SEC["S1"]["t"] * 100, 1), s_m=SLAB_SEC["S1"]["s"], rebar="RB9@%.2f both ways + top RB9@%.2f at edges L/4" % (SLAB_SEC["S1"]["s"], SLAB_SEC["S1"]["s"])),
                 "GS": dict(type="slab_on_grade", t_cm=round(SLAB_SEC["GS"]["t"] * 100, 1), s_m=SLAB_SEC["GS"]["s"], rebar="RB9@%.2f both ways" % SLAB_SEC["GS"]["s"], sand_cm=5)})
for k, v in STEEL.items():
    sections["ROOF-" + k] = dict(type="steel_box_member", name=v["name"], dims_cm=list(v["sec"]), ok=bool(v["ok"]), fb_ksc=r3(v["fb"]), deflection_cm=r3(v["dl"]))
loads = dict(wall=[dict(line=w[0], start=w[1], end=w[2], w_kg_m=w[3], thickness_cm=int(w[4]), desc=w[5]) for w in WALLS],
             slab_to_beam=[dict(slab=s[0], beam=s[1], start=r3(s[2]), end=r3(s[3]), wD=r3(s[4]), wL=r3(s[5])) for s in SLAB_TO_BEAM],
             roof=[dict(beam=a[0], start=a[1], end=a[2], wD=r3(a[3]), wL=r3(a[4]), src=a[5]) for a in ROOF_LOADS],
             roof_points=[dict(beam=a[0], pos=a[1], PD=r3(a[2]), PL=r3(a[3]), src=a[4], desc=a[5]) for a in ROOF_PTS],
             combination="U = %gDL + %gLL (%s)" % (KD, KL, CODE["name"]))
analysis = dict(beams=[dict(id="%s-%d" % (s["line"], s["span_no"]), group=s["group"], Mu_pos_kgm=r3(s["Mpos"]), Mu_neg_kgm=r3(min(s["Mneg1"], s["Mneg2"])),
                            Vu_kg=r3(s["Vu"]), As_req_pos_cm2=r3(s["As_pos"]), As_req_neg_cm2=r3(s["As_neg"])) for s in BEAM_SPANS],
                columns=[dict(id=c["id"], type=c["type"], Pu_col=r3(c["Pu_c"]), Mc_col=r3(c["sl_c"]["Mc"]), ratio_col=r3(c["ratio_c"]),
                              Pu_ped=r3(c["Pu_p"]), Mc_ped=r3(c["sl_p"]["Mc"]), ratio_ped=r3(c["ratio_p"])) for c in COLUMNS],
                footings=[dict(id=f["id"], type=f["type"], P_service=r3(f["Ps"]), Pu=r3(f["Pu"]), q_actual=r3(f["q_act"]), q_net=r3(f["qnet"]), piles=f["npile"], P_pile=r3(f["Ppile"]), Pa=r3(f["Pa"]), Mbx=r3(f.get("Mbx", 0.0)), Mby=r3(f.get("Mby", 0.0))) for f in FOOT],
                steel={k: dict(fb=r3(v["fb"]), Fb=v["Fb"], defl=r3(v["dl"]), allow=r3(v["dall"]), ok=bool(v["ok"])) for k, v in STEEL.items()},
                steel_beams=[dict(line=x["line"], span=x["span"], mark=x["mark"], M_kgm=r3(x["M"] / 100), fb=r3(x["fb"]), V=r3(x["V"]), fv=r3(x["fv"]), defl_mm=r3(x["d"]), allow_mm=r3(x["dall"]), ok=bool(x["ok"])) for x in STEEL_LINES])
model = dict(metadata=dict(META, units=dict(length="m", force="kg", moment="kg-m", stress="ksc"), design_code="Thai USD (วสท./มยผ. 1103), กฎกระทรวง พ.ศ. 2566",
                           grids=dict(X=X, Y=Y), levels=dict(footing_base=GEO["ftg_base"], ground_beam=GEO["floor_top"], roof_beam_seat=GEO["z_roof"]),
                           plan_bounds=dict(xmin=min(v[0] for v in EXTRA_COLS.values()) - 1.3, xmax=max(v[0] for v in EXTRA_COLS.values()) + 1.3, ymin=min(v[1] for v in EXTRA_COLS.values()) - 1.3, ymax=max(v[1] for v in EXTRA_COLS.values()) + 1.3), extra_columns=EXTRA_COLS,
                           model_rev=__import__("time").strftime("%Y%m%d%H%M%S"), setup_done=bool(PAR.get("setup_done")), edits_applied=EDIT_LOG, slab_drop=SLAB_DROP, col_heights=COLH, roof_edit={k: ROOF_EDIT[k] for k in ("type", "cols", "roofing", "flat", "regions", "dz", "fp", "bare") if k in ROOF_EDIT}, scope=dict(SCOPE, roof=SCOPE_ROOF), sheets=SHEETS, grid_auto=GRID_AUTO, col_grid=COL_GRID,
                           import_mode=PROJ.get("import_mode", "struct"), plan_review=bool(PROJ.get("plan_review")) and not PAR.get("plan_ok"), arch=PROJ.get("arch"), underlay=PROJ.get("underlay"), underlay_roof=PROJ.get("underlay_roof"), underlays=PROJ.get("underlays"), import_notes=PROJ.get("import_notes"), walls_src=PROJ.get("walls_src")),
             materials=dict(concrete=dict(fc_ksc=MAT["fc"], Ec_ksc=r3(MAT["Ec"]), unit_weight=2400), rebar=dict(SR24=2400, SD40=4000),
                            cover_cm=dict(footing=MAT["cover_ftg"], other=MAT["cover"], slab=MAT["cover_slab"]), steel_box=dict(Fy=2400, E=2.04e6), pile=dict(size=LOAD["pile"], L_m=LOAD["pile_L"], Pa_t=LOAD["pile_Pa"] / 1000), pile_catalog=PILE_CAT),
             nodes=nodes, sections=sections, elements=elements, loads=loads, analysis_results=analysis,
             qto_boq_summary=dict(net_quantities=SUM, steel_unit_weights=STEEL_W, roof_area_plan_m2=ROOF_AREA, roof_area_slope_m2=ROOF_AREA_SLOPE,
                                  note="ราคาและยอดรวมดูที่ BOQ_and_QTO_Backup_Sheet.xlsx (O&P 12% + VAT 7%)"))
def conv(o):
    if isinstance(o, dict): return {str(k): conv(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [conv(v) for v in o]
    if hasattr(o, "item"): return o.item()
    return o
json.dump(conv(model), open(P_DIR + "/out/Structural_Model_3D.json", "w"), ensure_ascii=False, indent=1)

# =========================================================== DXF (mm)
doc = ezdxf.new("R2010", setup=True); doc.units = ezdxf.units.MM
LAY = {"S-GRID": 8, "S-CONC": 7, "S-FTG": 6, "S-REBAR": 1, "S-STIRRUP": 5, "S-STEEL": 30, "S-DIM": 3, "S-TEXT": 2, "S-BORDER": 4}
for k, c in LAY.items(): doc.layers.add(k, color=c)
doc.layers.add("S-SWALL", color=5)
doc.layers.get("S-GRID").dxf.linetype = "CENTER"
msp = doc.modelspace()
M = 1000.0
def T(x, y, s, h=150, lay="S-TEXT", al=TextEntityAlignment.MIDDLE_CENTER):
    msp.add_text(s, height=h, dxfattribs={"layer": lay}).set_placement((x, y), align=al)
def rect(x, y, w, h, lay):
    msp.add_lwpolyline([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], close=True, dxfattribs={"layer": lay})
doc.styles.add("THAI", font="tahoma.ttf")
def TT(x, y, s, h=150, lay="S-TEXT"):
    msp.add_text(s, height=h, dxfattribs={"layer": lay, "style": "THAI"}).set_placement((x, y), align=TextEntityAlignment.MIDDLE_CENTER)
def border(x0, y0, w, h, ttl):
    rect(x0, y0, w, h, "S-BORDER"); rect(x0 + 300, y0 + 300, w - 600, h - 600, "S-BORDER")
    rect(x0 + w - 9300, y0 + 300, 9000, 1500, "S-BORDER")
    T(x0 + w - 4800, y0 + 1350, ttl, 240)
    TT(x0 + w - 4800, y0 + 900, "โครงการ: %s  |  เจ้าของ: %s" % (META["project"], META["owner"]), 150)
    TT(x0 + w - 4800, y0 + 550, "วิศวกร: %s (%s)  |  %s" % (META["engineer"], META["license"], META["date"]), 150)
def dim(p1, p2, off):
    d = msp.add_linear_dim(base=off, p1=p1, p2=p2, angle=0 if abs(p1[1] - p2[1]) < 1 else 90, dxfattribs={"layer": "S-DIM"},
                           override={"dimtxt": 150, "dimasz": 120, "dimexe": 80, "dimexo": 80, "dimlfac": 0.001, "dimdec": 2, "dimzin": 0})     # drawing in mm, dimension text in m (ezdxf default dimlfac = 100)
    d.render()

YT = round(max([v[1] for v in EXTRA_COLS.values()] + [l['b'] if l['orient'] == 'y' else l['fixed'] for l in LINES]) + 1.0, 1)                                   # plan drawn with grid 1 at the top (drawing rotated, no mirror), y_dxf = YT - y
XMAX = max(list(X.values()) + [v[0] for v in EXTRA_COLS.values()] + [l['b'] if l['orient'] == 'x' else l['fixed'] for l in LINES] + [8.3])
PLAN_W = max(14500.0, (XMAX + 1.6) * M + 3500 + 1500)                 # plan sheet sized to the building (wide plans no longer overlap the next sheet)
PLAN_H = max(21000.0, (YT + 4.2 + 0.45 * max(len(CONNS), 1)) * M + 4500 + 800)
LV_GB, LV_RB = GEO["floor_top"], GEO["z_roof"]
def plan(ox, oy, level, ttl, floor=None, lev=None):
    """framing plan ; floor = m (2..N): the floor-level plan of an upper floor with its own plan (6C) — no foundation, its absent spans / slabs left out
    lev = k (6D explicit levels): only that level's beams / slabs, the columns that reach it ; foundation on level 1 only"""
    _LV = (lev or 1) if (EXPL and level == F) else None
    if _LV and _LV > 1: floor = floor or -1
    Q = lambda x, y: (ox + x * M, oy + (YT - y) * M)
    _fv = FVAR.get(floor) if floor else None
    _dsp = set(_fv["del_spans"]) if _fv else set(); _dsl = set(_fv["del_slabs"]) if _fv else set()
    border(ox - 3500, oy - 4500, PLAN_W, PLAN_H, ttl)
    for k, v in X.items():
        msp.add_line(Q(v, YT + 1.5), Q(v, -1.0), dxfattribs={"layer": "S-GRID"})
        msp.add_circle(Q(v, YT + 1.9), 350, dxfattribs={"layer": "S-GRID"}); T(*Q(v, YT + 1.9), k, 300, "S-GRID")
    for k, v in Y.items():
        msp.add_line(Q(-1.5, v), Q(max([p[0] for p in EXTRA_COLS.values()] + [8.3]) + 1.0, v), dxfattribs={"layer": "S-GRID"})
        msp.add_circle(Q(-1.9, v), 350, dxfattribs={"layer": "S-GRID"}); T(*Q(-1.9, v), k, 300, "S-GRID")
    xs = sorted(X.values())
    for a, b in zip(xs[:-1], xs[1:]): dim(Q(a, YT + 1.0), Q(b, YT + 1.0), Q(0, YT + 1.0))
    ys = sorted(Y.values())
    for a, b in zip(ys[:-1], ys[1:]): dim(Q(-1.0, a), Q(-1.0, b), Q(-1.0, 0))
    for c in COLUMNS:
        if level == Rf and not c["upper"]: continue
        if _LV and COLTOP(c["id"]) < _LV: continue
        b = c["sec"]["b"] * 10; hc = c["sec"]["h"] * 10; cx, cy = Q(c["x"], c["y"])
        pts = [(cx - b / 2, cy - hc / 2), (cx + b / 2, cy - hc / 2), (cx + b / 2, cy + hc / 2), (cx - b / 2, cy + hc / 2)]
        msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": "S-CONC"})
        msp.add_hatch(color=7, dxfattribs={"layer": "S-CONC"}).paths.add_polyline_path(pts, is_closed=True)
        T(cx + 300, cy + 300, "%s(%s)" % (c["type"], c["id"]), 110)
    for g_ in SW_LEGS:                              # structural walls / lift cores: every plan (they run from the footing to the roof), solid hatch + mark
        h_ = g_["t"] / 200.0
        pp = [Q(g_["x1"], g_["y1"] - h_), Q(g_["x2"], g_["y1"] - h_), Q(g_["x2"], g_["y1"] + h_), Q(g_["x1"], g_["y1"] + h_)] if g_["orient"] == "x" else \
             [Q(g_["x1"] - h_, g_["y1"]), Q(g_["x1"] + h_, g_["y1"]), Q(g_["x1"] + h_, g_["y2"]), Q(g_["x1"] - h_, g_["y2"])]
        msp.add_lwpolyline(pp, close=True, dxfattribs={"layer": "S-SWALL"}); msp.add_hatch(color=5, dxfattribs={"layer": "S-SWALL"}).paths.add_polyline_path(pp, is_closed=True)
        T(*Q((g_["x1"] + g_["x2"]) / 2 + (0.0 if g_["orient"] == "x" else 0.45), (g_["y1"] + g_["y2"]) / 2 + (0.35 if g_["orient"] == "x" else 0.0)), g_["id"], 110, "S-SWALL")
    if level == F and not floor:
        for w_ in (SWALL.get("walls") or []):
            f_ = w_["ftg"]; X0_, X1_ = f_["X"]; Y0_, Y1_ = f_["Y"]
            msp.add_lwpolyline([Q(X0_, Y0_), Q(X1_, Y0_), Q(X1_, Y1_), Q(X0_, Y1_)], close=True, dxfattribs={"layer": "S-FTG", "linetype": "HIDDEN"})
            T(*Q(X0_ + 0.1, Y0_ - 0.25), "SWF-%s %.2fx%.2fx%.2f DB16@%d%s%s" % (w_["id"], f_["Bx"], f_["By"], f_["t"], f_["s"] * 10, (" %d PILES" % f_["npile"]) if f_.get("kind") == "pile" else "", (" LIFT PIT -%.2f" % f_["pit"]) if f_.get("pit") else ""), 110, "S-FTG", TextEntityAlignment.MIDDLE_LEFT)
            for px_, py_ in (f_.get("piles") or []):
                hp_ = PILE_CAT[LOAD["pile"]]["D"] / 2; msp.add_lwpolyline([Q(px_ - hp_, py_ - hp_), Q(px_ + hp_, py_ - hp_), Q(px_ + hp_, py_ + hp_), Q(px_ - hp_, py_ + hp_)], close=True, dxfattribs={"layer": "S-FTG"})
    if level == F and not floor:                    # foundation layout: footing / pile-cap outlines (hidden), piles and type at every column
        for f_ in FOOT:
            c_ = next((x_ for x_ in COLUMNS if x_["id"] == f_["id"]), None)
            if not c_: continue
            ox_, oy_ = c_["x"] + f_.get("ex", 0.0), c_["y"] + f_.get("ey", 0.0)
            ol_ = f_.get("outline") or [(-f_["B"] / 2, -f_.get("L", f_["B"]) / 2), (f_["B"] / 2, -f_.get("L", f_["B"]) / 2), (f_["B"] / 2, f_.get("L", f_["B"]) / 2), (-f_["B"] / 2, f_.get("L", f_["B"]) / 2)]
            msp.add_lwpolyline([Q(ox_ + p_[0], oy_ + p_[1]) for p_ in ol_], close=True, dxfattribs={"layer": "S-FTG", "linetype": "HIDDEN"})
            for (px_, py_) in f_.get("piles") or []:
                msp.add_circle(Q(ox_ + px_, oy_ + py_), f_.get("pD", 0.2) * M / 2, dxfattribs={"layer": "S-FTG"})
            T(*Q(ox_ - max(p_[0] for p_ in ol_) * 0.0 + 0.05, oy_ + min(p_[1] for p_ in ol_) - 0.18), f_["type"], 120, "S-FTG")
    if level == F and not floor:                    # strap beams below the ground beams (hidden line) with their schedule label
        for S_ in STRAPS:
            c1_ = [x for x in COLUMNS if x["id"] == S_["frm"]][0]; c2_ = [x for x in COLUMNS if x["id"] == S_["to"]][0]; hb_ = S_["b"] / 2
            if S_["ax"] == "x": xa_, xb_, ya_, yb_ = min(c1_["x"], c2_["x"]), max(c1_["x"], c2_["x"]), c1_["y"] - hb_, c1_["y"] + hb_
            else: xa_, xb_, ya_, yb_ = c1_["x"] - hb_, c1_["x"] + hb_, min(c1_["y"], c2_["y"]), max(c1_["y"], c2_["y"])
            msp.add_lwpolyline([Q(xa_, ya_), Q(xb_, ya_), Q(xb_, yb_), Q(xa_, yb_)], close=True, dxfattribs={"layer": "S-CONC", "linetype": "HIDDEN"})
            T(*Q((xa_ + xb_) / 2, (ya_ + yb_) / 2), "SB-%s %dx%d" % (S_["frm"], round(S_["b"] * 100), round(S_["h"] * 100)), 100)
    spans_ = BEAM_SPANS
    for s in spans_:
        l = LN[s["line"]]
        if l["level"] != level or "%s-%d" % (s["line"], s["span_no"]) in _dsp: continue
        if _LV and LEV(l) != _LV: continue
        hb = s["b"] * 5 / M
        if l["orient"] == "x":
            for d in (-hb, hb): msp.add_line(Q(s["x1"], l["fixed"] + d), Q(s["x2"], l["fixed"] + d), dxfattribs={"layer": "S-CONC", "linetype": "HIDDEN"})
            T(*Q((s["x1"] + s["x2"]) / 2, l["fixed"] - 0.25), s["group"], 150)
        else:
            for d in (-hb, hb): msp.add_line(Q(l["fixed"] + d, s["x1"]), Q(l["fixed"] + d, s["x2"]), dxfattribs={"layer": "S-CONC", "linetype": "HIDDEN"})
            msp.add_text(s["group"], height=150, rotation=90, dxfattribs={"layer": "S-TEXT"}).set_placement(Q(l["fixed"] - 0.25, (s["x1"] + s["x2"]) / 2), align=TextEntityAlignment.MIDDLE_CENTER)
    for x_ in [x for x in STEEL_LINES if x["level"] == level]:         # steel beams (e.g. roof beams SB1…) : both flange edges + mark and section
        l = LN[x_["line"]]; hb = 0.05
        if l["orient"] == "x":
            for d in (-hb, hb): msp.add_line(Q(x_["a"], l["fixed"] + d), Q(x_["b"], l["fixed"] + d), dxfattribs={"layer": "S-STEEL"})
            T(*Q((x_["a"] + x_["b"]) / 2, l["fixed"] - 0.30), "%s %s" % (x_["mark"], x_["name"]), 130, "S-STEEL")
        else:
            for d in (-hb, hb): msp.add_line(Q(l["fixed"] + d, x_["a"]), Q(l["fixed"] + d, x_["b"]), dxfattribs={"layer": "S-STEEL"})
            msp.add_text("%s %s" % (x_["mark"], x_["name"]), height=130, rotation=90, dxfattribs={"layer": "S-STEEL"}).set_placement(Q(l["fixed"] - 0.30, (x_["a"] + x_["b"]) / 2), align=TextEntityAlignment.MIDDLE_CENTER)
    for cv in [x for x in CBEAMS if x["level"] == level or (level == Rf and x["level"] == MID)]:     # curved beams: both faces (hidden) + mark ; segment slab outline
        _cx, _cy = cv["g"]["c"]; _hb = cv["b"] / 200
        for _d in (-_hb, _hb):
            _pp = [Q(_cx + (math.hypot(x_ - _cx, y_ - _cy) + _d) * (x_ - _cx) / math.hypot(x_ - _cx, y_ - _cy), _cy + (math.hypot(x_ - _cx, y_ - _cy) + _d) * (y_ - _cy) / math.hypot(x_ - _cx, y_ - _cy)) for x_, y_ in cv["g"]["pts"]]
            msp.add_lwpolyline(_pp, dxfattribs={"layer": "S-CONC", "linetype": "HIDDEN"})
        _m = cv["g"]["mid"]; T(*Q(_m[0], _m[1]), "%s %dx%d R=%.2f" % (cv["id"], cv["b"], cv["h"], cv["g"]["R"]), 150)
        if cv["slab"]["on"]:
            msp.add_lwpolyline([Q(x_, y_) for x_, y_ in cv["g"]["pts"]], close=True, dxfattribs={"layer": "S-TEXT"})
            _sc = ((_m[0] + (cv["p1"][0] + cv["p2"][0]) / 2) / 2, (_m[1] + (cv["p1"][1] + cv["p2"][1]) / 2) / 2)
            T(*Q(*_sc), ("GS" if cv["slab"]["kind"] == "ground" else ("PS-%s (PRECAST %s + TOPPING 50)" % (cv["id"], "// CHORD" if cv["slab"].get("dir") == "par" else "_|_ CHORD")) if cv["slab"]["kind"] == "plank" else "S-%s t=%d RB9@%d" % (cv["id"], cv["slab"]["t"] * 1000, (cv["des"].get("slab") or {}).get("s", 0.2) * 1000)), 120)
    for cs in [x for x in CSLABS if x["level"] == level and x["id"] not in _dsl and (not _LV or x.get("lev", 1) == _LV)]:          # cantilever slabs: outline + mark
        x0_, x1_ = cs["x"]; y0_, y1_ = cs["y"]
        msp.add_lwpolyline([Q(x0_, y0_), Q(x1_, y0_), Q(x1_, y1_), Q(x0_, y1_)], close=True, dxfattribs={"layer": "S-CONC"})
        cx, cy = (x0_ + x1_) / 2, (y0_ + y1_) / 2
        T(*Q(cx, cy), "%s (%s) t=%d %s@%d %s" % (cs["id"], "CC" if cs.get("kind") == "corner" else "CS", cs["t"] * 1000, ("RB%d" if cs["db"] == 9 else "DB%d") % cs["db"], cs["s"] * 1000, "CORNER 2-WAY" if cs.get("kind") == "corner" else ("TORSION" if cs["mode"] == "torsion" else "BALANCED")), 110)
    if level == F:
        for z in SLABS:
            if _LV and z.get("lev", 1) != _LV: continue
            cx, cy = (z["x"][0] + z["x"][1]) / 2, (z["y"][0] + z["y"][1]) / 2
            if z["id"] in _dsl:                     # absent on this floor: void — diagonal cross + label
                msp.add_line(Q(z["x"][0], z["y"][0]), Q(z["x"][1], z["y"][1]), dxfattribs={"layer": "S-TEXT"}); msp.add_line(Q(z["x"][0], z["y"][1]), Q(z["x"][1], z["y"][0]), dxfattribs={"layer": "S-TEXT"})
                T(*Q(cx, cy - 0.3), "OPEN (NO SLAB) " + z["id"], 120); continue
            msp.add_circle(Q(cx, cy), 330, dxfattribs={"layer": "S-TEXT"})
            T(*Q(cx, cy), "S1" if (floor and z["id"] in UPPER_GS) else z["mark"], 170); T(*Q(cx, cy - 0.5), z["id"] + (" (SUSPENDED, GS BELOW)" if (floor and z["id"] in UPPER_GS) else ""), 110)
            if z["kind"] == "plank":
                if z["span"] == "x": msp.add_line(Q(z["x"][0] + 0.15, cy + 0.5), Q(z["x"][1] - 0.15, cy + 0.5), dxfattribs={"layer": "S-TEXT"})
                else: msp.add_line(Q(cx + 0.5, z["y"][0] + 0.15), Q(cx + 0.5, z["y"][1] - 0.15), dxfattribs={"layer": "S-TEXT"})
    else:
        G = ROOF_GEOM
        for m in MEM:
            if m["kind"] in ("rafter", "purlin"):
                msp.add_line(Q(m["a"][0], m["a"][1]), Q(m["b"][0], m["b"][1]), dxfattribs={"layer": "S-STEEL", "color": 30 if m["kind"] == "rafter" else 3})
        for (p, q) in G["ridges"] + G["hips_all"]:
            msp.add_line(Q(*p), Q(*q), dxfattribs={"layer": "S-STEEL", "lineweight": 50})
        msp.add_lwpolyline([Q(*p) for p in G["outline"]], close=True, dxfattribs={"layer": "S-STEEL", "linetype": "DASHED"})
        for (lid_, pos_, PD_, PL_, src_, d_) in ROOF_PTS:
            if src_ != "CS": continue
            x_, y_ = (pos_, LN[lid_]["fixed"]) if LN[lid_]["orient"] == "x" else (LN[lid_]["fixed"], pos_)
            cx, cy = Q(x_, y_); rect(cx - 50, cy - 50, 100, 100, "S-STEEL"); T(cx + 350, cy + 200, "CS", 120, "S-STEEL")
        for t_ in TRUSSES:
            msp.add_line(Q(*t_["pa"]), Q(*t_["pb"]), dxfattribs={"layer": "S-STEEL"}); T(*Q(t_["pa"][0] * 0.8 + t_["pb"][0] * 0.2, t_["pa"][1] * 0.8 + t_["pb"][1] * 0.2 - 0.25), t_["id"], 120, "S-STEEL")
        _rbm = sorted({"RC" if LN[s_["line"]]["mat"] != ST else "STEEL" for s_ in BEAM_SPANS if LN[s_["line"]]["level"] == Rf} | ({"STEEL"} if any(x_["level"] == Rf for x_ in STEEL_LINES) else set()))
        _sbm = sorted({(x_["mark"], x_["name"]) for x_ in STEEL_LINES if x_["level"] == Rf})
        T(*Q(3.4, -2.6), "%s ROOF BEAMS (+%.2f)%s / CS %s / RAFTER %s @%.2f / PURLIN %s @%.2f / RIDGE-HIP-VALLEY %s" % (
            " + ".join(_rbm) or "NO", LV_RB, (" : " + ", ".join("%s %s" % m_ for m_ in _sbm)) if _sbm else "", secname(STEEL["post"]["sec"]), secname(STEEL["rafter"]["sec"]), SP_RAFTER,
            secname(STEEL["purlin"]["sec"]), SP_PURLIN, secname(STEEL["ridge"]["sec"])), 120, "S-STEEL")
        T(*Q(3.4, -3.1), "%s = KING-POST TRUSS %s (ASSUMED) / %s ROOF SLOPE %g DEG / EAVE OVERHANG %.2f m" % (
            "/".join(t_["id"] for t_ in TRUSSES) or "NO TRUSS", secname(STEEL["truss"]["sec"]),
            {"hip": "HIP", "gable": "GABLE", "hipgable": "JERKINHEAD", "shed": "SHED"}.get((ROOF_EDIT or {}).get("type", "hip"), "HIP") if ROOF_AUTO else "HIP",
            LOAD["slope_deg"], OV), 120, "S-STEEL")
        _ck = {"rafter_seat": "RAFTER SEAT", "post_base": "CS POST BASE", "purlin_cleat": "PURLIN CLEAT", "beam_on_col": "STEEL BEAM ON COLUMN", "beam_to_col": "STEEL BEAM TO COLUMN"}
        for i_, c_ in enumerate(CONNS):                    # connection schedule (steelconn.py)
            _sp = c_["spec"].replace("ฝัง", "EMB").replace("ซม.", "cm").replace("มม.", "mm").replace("เชื่อม", "WELD").replace("รอบ", "ALL ROUND").replace("กับปีกบนคานเหล็ก", "TO BEAM FLANGE").replace("แผ่นฝัง", "EMBED PL").replace("ฉาก", "ANGLE").replace("ยาว", "L")
            T(*Q(3.4, -3.6 - 0.45 * i_), "%s: %s" % (_ck.get(c_.get("key"), "CONN"), _sp), 110, "S-STEEL")
    T(ox + 3400, oy - 3900, ttl + "  SCALE 1:100", 250)

plan(0, 0, F, "GROUND BEAM FRAMING PLAN (+%.2f)" % LV_GB)
_rmat = sorted({"RC" if l["mat"] != ST else "STEEL" for l in LINES if l["level"] == Rf})
if EXPL:                                              # 6D explicit levels: one framing plan per structural level, right of the ground-beam plan
    for _i, _q in enumerate(PLEV[1:]):
        plan((PLAN_W + 1500) * (1 + _i), 0, F, "%s FRAMING PLAN (+%.2f)" % (("LEVEL %d" % _q["k"]) if _q["k"] < NSTORY + 1 else "ROOF DECK (LEVEL %d)" % _q["k"], LEVZ[_q["k"]]), lev=_q["k"])
if not EXPL or any(l["level"] == Rf for l in LINES): plan((PLAN_W + 1500) * (NSTORY + 1 if EXPL else 1), 0, Rf, "ROOF FRAMING PLAN (%s BEAMS +%.2f, STEEL ROOF)" % ("/".join(_rmat) or "NO", LV_RB))
for _i, _m in enumerate(m_ for m_ in range(2, NSTORY + 1) if m_ in FVAR and fvar_on(FVAR[m_])):      # upper floors with their own plan (6C): one sheet each, right of the roof plan
    _v = FVAR[_m]
    plan((PLAN_W + 1500) * (2 + _i), 0, F, "FLOOR %d FRAMING PLAN (+%.2f)%s" % (_m, GEO["floor_top"] + sum(STORY_H[:_m - 1]),
         "" if not (_v["LL"] is not None or _v["SDL"] is not None) else " LL %s / SDL %s kg/m2" % ("%.0f" % _v["LL"] if _v["LL"] is not None else "TYP", "%.0f" % _v["SDL"] if _v["SDL"] is not None else "TYP")), floor=_m)
doc.layers.add("S-WALLTIE", color=6)
if SWALL.get("on"):                                   # structural wall schedule sheet (below the details sheet): one row per leg + footings + typical notes
    oxw, oyw = 0, -66000
    border(oxw - 3000, oyw - 2500, 56000, 16000, "SHEAR WALL / LIFT CORE SCHEDULE")
    T(oxw, oyw + 12500, "STRUCTURAL WALLS (%s) - fc' %g ksc, fy %g ksc - WALL HEIGHT %.2f m (FOOTING TOP TO ROOF)" % ("ACI 318-19 18.10 SPECIAL" if SWALL["special"] else "ACI 318-19 CH.11", MAT["fc"], MAT["fy"], SWALL["hw"]), 220, "S-TEXT", TextEntityAlignment.MIDDLE_LEFT)
    hd_ = ["WALL", "lw x t", "VERTICAL", "BOUNDARY / END", "HORIZONTAL", "SPECIAL BOUNDARY", "RATIO"]; xs_ = [0, 3500, 7500, 14500, 21500, 27500, 38500]
    for x_, h_ in zip(xs_, hd_): T(oxw + x_, oyw + 11300, h_, 150, "S-TEXT", TextEntityAlignment.MIDDLE_LEFT)
    _bt2 = lambda db: ("RB%d" if db == 9 else "DB%d") % db
    for i_, q_ in enumerate(SWALL["legs"]):
        y_ = oyw + 10600 - 520 * i_
        row_ = [q_["leg"]["id"], "%.2f x %.2f" % (q_["leg"]["lw"], q_["t"] / 100), "%s @%d mm %s" % (_bt2(q_["ver"]["db"]), q_["ver"]["s"] * 10, "EF" if q_["curt"] == 2 else "CENTRE"),
                "%d-%s EACH END" % (q_["ver"]["nb"], _bt2(q_["ver"]["dbb"])), "%s @%d mm %s" % (_bt2(q_["hor"]["db"]), q_["hor"]["s"] * 10, "EF" if q_["curt"] == 2 else ""),
                ("L=%d mm %s %d LEGS @%d mm" % (q_["be"]["L"] * 10, _bt2(q_["be"]["db"]), q_["be"]["legs"], q_["be"]["s"] * 10)) if q_["be"] else "-", "%.2f %s" % (q_["ratio"], "OK" if q_["ok"] else "NG")]
        for x_, v_ in zip(xs_, row_): T(oxw + x_, y_, v_, 130, "S-SWALL", TextEntityAlignment.MIDDLE_LEFT)
    y_ = oyw + 10600 - 520 * (len(SWALL["legs"]) + 1)
    for w_ in SWALL["walls"]:
        f_ = w_["ftg"]; T(oxw, y_, "FOOTING SWF-%s: %.2f x %.2f x %.2f m, BOTTOM DB%d @%d mm + TOP DB%d @%d mm BOTH WAYS, %s%s %s" % (w_["id"], f_["Bx"], f_["By"], f_["t"], int(f_.get("db") or 16), f_["s"] * 10, int(f_.get("tdb") or 12), float(f_.get("ts") or 20) * 10, ("%d PILES, Pmax %.0f kg/pile" % (f_["npile"], f_["Pmax"])) if f_.get("kind") == "pile" else "qmax %.0f kg/m2" % f_["qmax"], (", LIFT PIT %.2f m" % f_["pit"]) if f_.get("pit") else "", "OK" if f_["ok"] else "NG"), 130, "S-SWALL", TextEntityAlignment.MIDDLE_LEFT); y_ -= 520
    # rebar plan of every core / multi-leg wall (1:25, shearwall.rebar_plan = the page's swRebarPlan) on the right of the schedule
    _px = oxw + 41000
    for w_ in SWALL["walls"]:
        lg_ = [q_ for q_ in SWALL["legs"] if q_["leg"]["wall"] == w_["id"]]
        if len(lg_) < 2: continue
        v_ = lg_[0]["ver"]; be_ = next((q_["be"] for q_ in lg_ if q_["be"]), None)
        rp_ = _SWr.rebar_plan([q_["leg"] for q_ in lg_], lg_[0]["t"], lg_[0]["curt"], v_["db"], v_["s"], v_["nb"], v_["dbb"], MAT["cover"], be_["L"] if be_ else 0.0)
        bx0, by0, bx1, by1 = rp_["box"]; K_ = 4000.0; ox_, oy_ = _px - bx0 * K_, oyw + 1500 - by0 * K_
        P_ = lambda x, y: (ox_ + x * K_, oy_ + y * K_)
        for r_ in rp_["conc"]: msp.add_lwpolyline([P_(r_[0], r_[1]), P_(r_[2], r_[1]), P_(r_[2], r_[3]), P_(r_[0], r_[3])], close=True, dxfattribs={"layer": "S-CONC"})
        for a_ in rp_["axes"]: msp.add_line(P_(a_[0], a_[1]), P_(a_[2], a_[3]), dxfattribs={"layer": "S-GRID"})
        for h_ in rp_["hlines"]: msp.add_line(P_(h_[0], h_[1]), P_(h_[2], h_[3]), dxfattribs={"layer": "S-STIRRUP"})
        for r_ in rp_["hoops"]: msp.add_lwpolyline([P_(r_[0], r_[1]), P_(r_[2], r_[1]), P_(r_[2], r_[3]), P_(r_[0], r_[3])], close=True, dxfattribs={"layer": "S-STIRRUP"})
        for (x_, y_, k_) in rp_["bars"]: msp.add_circle(P_(x_, y_), (v_["dbb"] if k_ == "b" else v_["db"]) / 2.0 * K_ / 1000.0, dxfattribs={"layer": "S-REBAR"})
        T(*P_((bx0 + bx1) / 2, by1 + 0.25), "%s %s REBAR PLAN 1:25 - %d-%s CORNER/END, %s @%d mm %s%s" % ("LIFT CORE" if w_["kind"] == "core" else "WALL", w_["id"], v_["nb"],
          _bt2(v_["dbb"]), _bt2(v_["db"]), v_["s"] * 10, "EF" if lg_[0]["curt"] == 2 else "CENTRE", (" - ONE SECTION (BOX/C)" if lg_[0].get("box") else "")), 130, "S-SWALL")
        _px += (bx1 - bx0) * K_ + 3000
    for n_ in ("NOTES: VERTICAL BARS ANCHORED 300 mm + STANDARD HOOK INTO THE FOOTING, LAP 40db AT EVERY FLOOR ; HORIZONTAL BARS HOOKED 90 DEG AROUND THE END BARS",
               ("LIFT CORE: DESIGNED AS ONE SECTION (BOX / C, FLANGE ACTION) ; DOOR LINTEL" if SWALL.get("box") else "LIFT CORE: LEGS DESIGNED SEPARATELY ; DOOR LINTEL") + " (COUPLING BEAM), PIT SLAB AND MACHINE ROOM SLAB BY SEPARATE DESIGN TO THE LIFT MAKER'S DATA",
               "BEAMS REST ON THE COLUMNS AS DESIGNED ; WALLS TIED TO EVERY FLOOR SLAB / BEAM WITH DOWELS DB12 @200 mm"):
        T(oxw, y_, n_, 120, "S-TEXT", TextEntityAlignment.MIDDLE_LEFT); y_ -= 450
if WALLW.get("on"):                                   # tie columns (เสาเอ็น) of the masonry walls on the ground beam plan ; lintel rows as a note per wall
    _Q = lambda x, y: (x * M, (YT - y) * M)
    for w_ in WALLW["walls"]:
        tw = w_["t"] * 10.0
        for (x_, y_) in w_["xy"]:
            cx, cy = _Q(x_, y_); dx, dy = (50.0, tw / 2) if w_["orient"] == "x" else (tw / 2, 50.0)
            msp.add_lwpolyline([(cx - dx, cy - dy), (cx + dx, cy - dy), (cx + dx, cy + dy), (cx - dx, cy + dy)], close=True, dxfattribs={"layer": "S-WALLTIE"})
        if w_["nL"]:
            mx_, my_ = (((w_["a"] + w_["b"]) / 2, None) if w_["orient"] == "x" else (None, (w_["a"] + w_["b"]) / 2))
            l_ = LN[w_["line"]]; px, py = (mx_, l_["fixed"]) if w_["orient"] == "x" else (l_["fixed"], my_)
            T(*_Q(px, py + (0.35 if w_["orient"] == "x" else 0)), "LINTEL x%d @%.2f m" % (w_["nL"], w_["hp"]), 80, "S-WALLTIE")
    for o_ in WALLW.get("openings", []):               # openings: jamb ticks across the wall, dashed span, size label ; lintel section
        l_ = LN[o_["line"]]; tw = o_["t"] * 10.0 + 120.0
        for x_ in (o_["a"], o_["b"]):
            cx, cy = _Q(x_, l_["fixed"]) if o_["orient"] == "x" else _Q(l_["fixed"], x_)
            msp.add_line((cx, cy - tw / 2), (cx, cy + tw / 2), dxfattribs={"layer": "S-WALLTIE"}) if o_["orient"] == "x" else msp.add_line((cx - tw / 2, cy), (cx + tw / 2, cy), dxfattribs={"layer": "S-WALLTIE"})
        p1 = _Q(o_["a"], l_["fixed"]) if o_["orient"] == "x" else _Q(l_["fixed"], o_["a"]); p2 = _Q(o_["b"], l_["fixed"]) if o_["orient"] == "x" else _Q(l_["fixed"], o_["b"])
        msp.add_line(p1, p2, dxfattribs={"layer": "S-WALLTIE", "linetype": "DASHED"})
        ln_ = o_.get("lintel")
        T((p1[0] + p2[0]) / 2 + (0 if o_["orient"] == "x" else 260), (p1[1] + p2[1]) / 2 + (220 if o_["orient"] == "x" else 0),
          "%s %s %.2fx%.2f%s%s" % (o_["id"], "D" if o_["kind"] == "door" else "W", o_["w"], o_["h"], (" SILL %.2f" % o_["sill"]) if o_["sill"] > 0 else "",
                                  (" LINTEL %dx%d %d-%s%d" % (o_["t"], ln_["hl"] * 100, ln_["nb"], "RB" if ln_["db"] == 9 else "DB", ln_["db"])) if ln_ else ""), 70, "S-WALLTIE")
    T(*_Q(0.0, -2.2), "TIE COLUMNS (SQUARES ON WALL LINES): RC t x 100 mm, 2-RB9, RB6@0.20 ; LINTELS SAME SECTION ; ADD TIE COLUMNS AT OPENINGS / FREE ENDS PER ARCH. DRAWINGS", 90, "S-WALLTIE", al=TextEntityAlignment.MIDDLE_LEFT)
if ROOF_BRACE.get("on"):                              # roof-plane X bracing on the roof framing plan
    _Q2 = lambda x, y: (16000 + x * M, (YT - y) * M)
    for (a_, b_) in ROOF_BRACE["segs"]: msp.add_line(_Q2(a_[0], a_[1]), _Q2(b_[0], b_[1]), dxfattribs={"layer": "S-STEEL"})
    T(*_Q2(0.0, -2.2), "ROOF BRACING: X-RB%d (SR24) WITH TURNBUCKLES IN THE END BAYS, %d RODS ; EAVE PURLIN = STRUT" % (ROOF_BRACE["db"], ROOF_BRACE["nd"]), 90, "S-STEEL", al=TextEntityAlignment.MIDDLE_LEFT)

# ---------------- beam sections (scale 1:10 -> 10x drawing, 1 cm = 100 mm drawn)
def sec_beam(x0, y0, b, h, top, bot, s, lab, S=10, top2=None, bot2=None, sd=6, side=0, nl=2):
    c = MAT["cover"] * 10 * S / 10
    B, Hh = b * 10 * S / 10, h * 10 * S / 10
    B, Hh = b * S * 10 / 10, h * S * 10 / 10
    B, Hh = b * 10.0, h * 10.0           # drawn at 1:1 in mm then scaled
    k = 5.0
    rect(x0, y0, B * k, Hh * k, "S-CONC")
    cc = MAT["cover"] * 10 * k
    rect(x0 + cc, y0 + cc, B * k - 2 * cc, Hh * k - 2 * cc, "S-STIRRUP")
    if nl in (3, 4):                   # inner legs: crosstie at the middle bar (3) or an inner hoop round the middle bars (4)
        nn = max(min(top[0], bot[0]), nl); r_ = max(top[1], bot[1]) / 2 * k; xs_ = [x0 + cc + 6 * k + r_ + i * ((B * k - 2 * cc - 12 * k - 2 * r_) / max(nn - 1, 1)) for i in range(nn)]
        if nl == 3: xm_ = xs_[nn // 2] if nn % 2 else (xs_[nn // 2 - 1] + xs_[nn // 2]) / 2; msp.add_line((xm_, y0 + cc), (xm_, y0 + Hh * k - cc), dxfattribs={"layer": "S-STIRRUP"})
        else: rect(xs_[1] - r_ - 3 * k, y0 + cc + 3 * k, xs_[-2] - xs_[1] + 2 * r_ + 6 * k, Hh * k - 2 * cc - 6 * k, "S-STIRRUP")
    def row(n, db, y):
        r = db / 2 * k
        for i in range(n):
            xx = x0 + cc + 6 * k + r + i * ((B * k - 2 * cc - 12 * k - 2 * r) / max(n - 1, 1)) if n > 1 else x0 + B * k / 2
            msp.add_circle((xx, y), r, dxfattribs={"layer": "S-REBAR"})
    def lay(l1, l2, yf, y2):           # odd extra -> 1 bar centred in the main row, rest in layer 2
        r1, r2 = split2(l2)
        if r1:
            n = l1[0] + 1; dm = max(l1[1], l2[1]); r = dm / 2 * k; mid = (n - 1) / 2.0
            ci = sorted(range(1, n - 1), key=lambda i: (abs(i - mid), i))[0] if n > 2 else n - 1
            for i in range(n):
                xx = x0 + cc + 6 * k + r + i * ((B * k - 2 * cc - 12 * k - 2 * r) / max(n - 1, 1)); d_ = l2[1] if i == ci else l1[1]
                msp.add_circle((xx, yf(d_)), d_ / 2 * k, dxfattribs={"layer": "S-REBAR"})
        else: row(l1[0], l1[1], yf(l1[1]))
        if r2: row(r2, l2[1], y2)
    t2 = top2 if top2 else (0, 12); b2 = bot2 if bot2 else (0, 12)
    lay(top, t2, lambda d: y0 + Hh * k - cc - 6 * k - d / 2 * k, y0 + Hh * k - cc - 6 * k - top[1] * k - max(25, top[1], t2[1]) * k - t2[1] / 2 * k)
    lay(bot, b2, lambda d: y0 + cc + 6 * k + d / 2 * k, y0 + cc + 6 * k + bot[1] * k + max(25, bot[1], b2[1]) * k + b2[1] / 2 * k)
    tt = "%d-DB%d" % tuple(top) + (" + %d-DB%d (L/4)" % tuple(top2) if top2 and top2[0] else ""); bt_ = "%d-DB%d" % tuple(bot) + (" + %d-DB%d (3L/4)" % tuple(bot2) if bot2 and bot2[0] else "")
    T(x0 + B * k / 2, y0 + Hh * k + 250, tt, 110, "S-REBAR"); T(x0 + B * k / 2, y0 - 250, bt_, 110, "S-REBAR")
    if side:                           # torsion side bars (per face), evenly between top and bottom rows
        for j in range(1, side + 1):
            yy = y0 + cc + 6 * k + (Hh * k - 2 * cc - 12 * k) * j / (side + 1)
            for xx in (x0 + cc + 6 * k + 6 * k, x0 + B * k - cc - 6 * k - 6 * k): msp.add_circle((xx, yy), 6 * k, dxfattribs={"layer": "S-REBAR"})
        T(x0 + B * k + 450, y0 + Hh * k / 2 - 220, "SIDE %d-DB12/FACE" % side, 90, "S-REBAR")
    T(x0 + B * k + 450, y0 + Hh * k / 2, "RB%d@%.3f" % (sd, s / 100) + {3: " (3 LEGS)", 4: " (2 HOOPS, 4 LEGS)"}.get(nl, ""), 100, "S-STIRRUP")
    T(x0 + B * k / 2, y0 - 550, lab, 120); T(x0 + B * k / 2, y0 - 750, "%dx%d cm" % (b, h), 100)
oxs, oys = 0, -26000
border(oxs - 3000, oys - 2500, 56000, 16000, "BEAM SCHEDULE & SECTIONS (1:20)")
col = 0
for g, gi in list(GROUP_INFO.items()):
    x = oxs + col * 7000
    T(x + 1700, oys + 11500, g + "  (orig: " + ",".join(gi["origs"]) + ")", 200)
    # top and bottom bars run the full length (report / BOQ) → one typical section ; closed stirrups and side bars when the group carries torsion
    _hk = gi["h"] * 10 * 5.0
    sec_beam(x + 600, oys + 11500 - 800 - _hk, int(gi["b"]), int(gi["h"]), gi["top"], gi["bot"], gi["s"], "TYPICAL (TOP & BOTTOM FULL LENGTH)", sd=gi.get("sd", 6), nl=gi.get("nl", 2), side=gi.get("tor", (0, 12))[0])
    _im = [s_["imf"] for s_ in gi["spans"] if s_.get("imf")]
    if _im:                                            # มยผ. 1301/1302-61 ข้อ 5.2.7: closer stirrups over 2h from both column faces
        T(x + 1700, oys + 11150, "SEISMIC: STIRRUP @%.3f OVER %.2f m (2h) FROM EACH COLUMN FACE, FIRST <= 50 mm ; MID @%.3f" % (min(m_["s_end"] for m_ in _im) / 100, max(m_["l_end"] for m_ in _im) / 100, gi["s"] / 100), 85, "S-STIRRUP")
    col += 1
for sm in [x for x in BEAM_SPANS if x.get("mod")]:          # spans edited on the 3D model page
    x = oxs + col * 7000; sid_ = "%s-%d" % (sm["line"], sm["span_no"])
    T(x + 1700, oys + 11500, "%s* (%s) EDITED" % (sm["orig"], sid_), 200)
    _hk = sm["h"] * 10 * 5.0; _y1 = oys + 11500 - 800 - _hk
    sec_beam(x + 600, _y1, int(sm["b"]), int(sm["h"]), sm["top"], sm["bot"], sm["stir"]["s"], "END (top layer2 L/%d)" % sm.get("cut", 4), top2=sm["top2"], sd=sm.get("sd", 6), nl=sm.get("nl", 2), side=sm.get("tor", (0, 12))[0])
    sec_beam(x + 600, _y1 - _hk - 1600, int(sm["b"]), int(sm["h"]), sm["top"], sm["bot"], sm["stir"].get("s2") or sm["stir"]["s"], "MID (bottom layer2 3L/4)", bot2=sm["bot2"], sd=sm.get("sd", 6), nl=sm.get("nl", 2), side=sm.get("tor", (0, 12))[0])
    col += 1
for cv in CBEAMS:                                  # curved beams: one section (same bars along the whole arc)
    d_ = cv["des"]; x = oxs + col * 7000
    T(x + 1700, oys + 11500, "%s CURVED BEAM R=%.2f m (BARS BENT TO THE ARC)" % (cv["id"], cv["g"]["R"]), 200)
    sec_beam(x + 600, oys + 11500 - 800 - cv["h"] * 50.0, int(cv["b"]), int(cv["h"]), tuple(d_["top"]), tuple(d_["bot"]), d_["s"], "TYPICAL (FULL LENGTH)", sd=d_["sd"], side=d_["nside"])
    col += 1
# ---------------- columns & footings
ox2, oy2 = 0, -46000
border(ox2 - 3000, oy2 - 2500, 56000, 16000, "COLUMN / PEDESTAL / FOOTING / SLAB / ROOF STEEL DETAILS")
for i, (t, sec) in enumerate(COL_TYPES.items()):
    x = ox2 + i * 2700; y = oy2 + 8000; k = 4.0; b = sec["b"] * 10 * k; hh_ = sec["h"] * 10 * k
    rect(x, y, b, hh_, "S-CONC"); cc = MAT["cover"] * 10 * k
    rect(x + cc, y + cc, b - 2 * cc, hh_ - 2 * cc, "S-STIRRUP")
    r = sec["db"] / 2 * k
    BR_ = col_bars(sec["b"], sec["h"], sec["n"], sec["db"], [c_ for c_ in COLUMNS if c_["type"] == t][0]["tie"][0] / 10.0, MAT["cover"])
    for (bx_, by_) in BR_: msp.add_circle((x + b / 2 + bx_ * 10 * k, y + hh_ / 2 + by_ * 10 * k), r, dxfattribs={"layer": "S-REBAR"})
    XS = sorted(set(round(b / 2 + p[0] * 10 * k, 3) for p in BR_)); YS = sorted(set(round(hh_ / 2 + p[1] * 10 * k, 3) for p in BR_)); xm_, ym_ = XS[1:-1], YS[1:-1]
    tp_ = TIE_ALIAS.get([c_ for c_ in COLUMNS if c_["type"] == t][0].get("tp", "S"), "S"); tp_ = TIE_ALIAS.get(tp_, tp_)
    L_ = lambda a_, b_: msp.add_line((x + a_[0], y + a_[1]), (x + b_[0], y + b_[1]), dxfattribs={"layer": "S-STIRRUP"})
    if tp_ == "X":                                # crossties at every middle bar
        for x_ in xm_: L_((x_, cc), (x_, hh_ - cc))
        for y_ in ym_: L_((cc, y_), (b - cc, y_))
    elif tp_ == "D":                              # diamond through the mid-face bars
        q_ = [(b / 2, cc + 3 * k), (b - cc - 3 * k, hh_ / 2), (b / 2, hh_ - cc - 3 * k), (cc + 3 * k, hh_ / 2)]
        for j in range(4): L_(q_[j], q_[(j + 1) % 4])
    elif tp_ == "H":                              # inner hoop round the middle bars of each face pair
        if len(xm_) >= 2: rect(x + xm_[0] - r - 3 * k, y + cc + 3 * k, xm_[-1] - xm_[0] + 2 * r + 6 * k, hh_ - 2 * cc - 6 * k, "S-STIRRUP")
        elif xm_: L_((xm_[0], cc), (xm_[0], hh_ - cc))
        if len(ym_) >= 2: rect(x + cc + 3 * k, y + ym_[0] - r - 3 * k, b - 2 * cc - 6 * k, ym_[-1] - ym_[0] + 2 * r + 6 * k, "S-STIRRUP")
        elif ym_: L_((cc, ym_[0]), (b - cc, ym_[0]))
    T(x + b / 2, y - 300, "%s %dx%d %d-DB%d %s" % (t, sec["b"], sec["h"], sec["n"], sec["db"], [c_ for c_ in COLUMNS if c_["type"] == t][0]["tie_str"]), 110)
    _ids = [c["id"] for c in COLUMNS if c["type"] == t]
    for j_ in range(0, len(_ids), 8): T(x + b / 2, y - 520 - 170 * (j_ // 8), ("COLUMNS: " if j_ == 0 else "") + ",".join(_ids[j_:j_ + 8]), 90)
    _ic = [c_["imf"] for c_ in COLUMNS if c_["type"] == t and c_.get("imf")]; _ip = [c_["imf_p"] for c_ in COLUMNS if c_["type"] == t and c_.get("imf_p")]
    if _ic: T(x + b / 2, y - 720, "SEISMIC: TIES @%.3f OVER l0 = %.2f m AT BOTH ENDS, MID <= %.3f" % (min(m_["s0"] for m_ in _ic) / 100, max(m_["l0"] for m_ in _ic) / 100, 2 * min(m_["s0"] for m_ in _ic) / 100), 75, "S-STIRRUP")
    if _ip: T(x + b / 2, y - 900, "PEDESTAL: TIES @%.3f %s" % (min(m_["s0"] for m_ in _ip) / 100, "FULL HEIGHT" if any(m_.get("zone") == "ตลอดความสูง" for m_ in _ip) else "OVER l0 = %.2f m" % (max(m_["l0"] for m_ in _ip) / 100)), 75, "S-STIRRUP")
_PT = sorted({c_["ptype"] for c_ in COLUMNS if c_.get("ped_edited") and not c_.get("planted")}, key=lambda x: (len(x), x))
for i, t in enumerate(_PT):                        # pedestal schedule (pedestals of their own section, P-types)
    cs_ = [c_ for c_ in COLUMNS if c_["ptype"] == t and c_.get("ped_edited")]; ps_ = cs_[0]["psec"]
    dx_ = min(2700.0, 19000.0 / max(len(_PT), 1)); k = min(4.0, 4.0 * dx_ / 2700.0)
    x = ox2 + i * dx_; y = oy2 + 5000; b = ps_["b"] * 10 * k; h = ps_["h"] * 10 * k
    if i == 0: T(ox2, oy2 + 5000 + 1700, "PEDESTAL SCHEDULE (PEDESTALS WITH THEIR OWN SECTION ; OTHERS = SAME AS COLUMN TYPE)", 110, al=TextEntityAlignment.MIDDLE_LEFT)
    rect(x, y, b, h, "S-CONC"); cc = MAT["cover"] * 10 * k; rect(x + cc, y + cc, b - 2 * cc, h - 2 * cc, "S-STIRRUP")
    r = ps_["db"] / 2 * k
    for (bx_, by_) in col_bars(ps_["b"], ps_["h"], ps_["n"], ps_["db"], cs_[0]["ptie"][0] / 10.0, MAT["cover"]): msp.add_circle((x + b / 2 + bx_ * 10 * k, y + h / 2 + by_ * 10 * k), r, dxfattribs={"layer": "S-REBAR"})
    T(x + b / 2, y - 300, "%s %dx%d %d-DB%d %s" % (t, ps_["b"], ps_["h"], ps_["n"], ps_["db"], cs_[0]["ptie_str"]), 110)
    _ids = [c_["id"] for c_ in cs_]
    for j_ in range(0, len(_ids), 6): T(x + b / 2, y - 520 - 150 * (j_ // 6), ("PEDESTALS: " if j_ == 0 else "") + ",".join(_ids[j_:j_ + 6]), 80)
for i, S_ in enumerate(STRAPS):                    # strap beam schedule (ฐานคานเชื่อม)
    x = ox2 + 19500; y = oy2 + 3800 - i * 420
    if i == 0: T(x, y + 420, "STRAP BEAM SCHEDULE (EDGE FOOTING SET BACK e TOWARDS THE INNER COLUMN ; STRAP BOTTOM = EDGE FOOTING BOTTOM)", 110, al=TextEntityAlignment.MIDDLE_LEFT)
    T(x, y, "SB-%s : %s -> %s  %dx%d  TOP %d-DB%d (HOOK 12db AT PROPERTY LINE)  BOT %d-DB%d  STIRRUP RB9@%.3f  e = %.2f m  R1 = %d kg" % (
        S_["frm"], S_["frm"], S_["to"], round(S_["b"] * 100), round(S_["h"] * 100), S_["n_top"], S_["db_top"], S_["n_bot"], S_["db_bot"], S_["s_st"] / 100, S_["e"], round(S_["R1s"])), 95, al=TextEntityAlignment.MIDDLE_LEFT)
for i, ft in enumerate(FTYPES):
    f = [x for x in FOOT if x["type"] == ft][0]; B, L, t = f["B"], f.get("L", f["B"]), f["t"]; nx_, ny_, dbf = f["n"], f.get("ny", f["n"]), f.get("db", 12)
    x = ox2 + 19500 + i * 4200; y = oy2 + 5500
    sc = 1000.0 / max(B, L, 1.0)                        # drawn so the larger side = 1000 units (about 1:10 on the sheet)
    BB, LL = B * 1000 * sc / 1000.0, L * 1000 * sc / 1000.0
    ol_ = f.get("outline") or [(-B / 2, -L / 2), (B / 2, -L / 2), (B / 2, L / 2), (-B / 2, L / 2)]
    ox_, oy_ = -min(p_[0] for p_ in ol_), -min(p_[1] for p_ in ol_)          # column centre inside the drawing box (chamfered 3/7-pile caps are not centred)
    msp.add_lwpolyline([(x + (p_[0] + ox_) * sc, y + (p_[1] + oy_) * sc) for p_ in ol_], close=True, dxfattribs={"layer": "S-CONC"})
    cf = MAT["cover_ftg"] * 10 * sc / 1000.0
    _pc = [(x + (p_[0] + ox_) * sc, y + (p_[1] + oy_) * sc) for p_ in ol_]
    def _bar(p1, p2):                    # clip a bar to the convex cap outline (Cyrus–Beck), then keep the cover at both ends
        t0, t1 = 0.0, 1.0; dx, dy = p2[0] - p1[0], p2[1] - p1[1]; n_ = len(_pc)
        ar = sum(_pc[i - 1][0] * _pc[i][1] - _pc[i][0] * _pc[i - 1][1] for i in range(n_)); sg = 1 if ar > 0 else -1
        for i in range(n_):
            a_, b_ = _pc[i], _pc[(i + 1) % n_]; nx_e, ny_e = sg * (b_[1] - a_[1]), -sg * (b_[0] - a_[0])       # outward normal
            num = nx_e * (p1[0] - a_[0]) + ny_e * (p1[1] - a_[1]); den = nx_e * dx + ny_e * dy
            if abs(den) < 1e-12:
                if num > 0: return
                continue
            tt = -num / den
            if den < 0: t0 = max(t0, tt)
            else: t1 = min(t1, tt)
        ln_ = math.hypot(dx, dy); tc = cf / ln_
        if t1 - t0 <= 2 * tc: return
        msp.add_line((p1[0] + dx * (t0 + tc), p1[1] + dy * (t0 + tc)), (p1[0] + dx * (t1 - tc), p1[1] + dy * (t1 - tc)), dxfattribs={"layer": "S-REBAR"})
    _tri = (f.get("det") or {}).get("tri")
    if _tri:                                             # 3-pile cap: three families ⟂ the long sides (engine.tri_bars)
        for _fm in _tri["fams"]:
            for (p1_, p2_) in _fm["segs"]: msp.add_line((x + (p1_[0] + ox_) * sc, y + (p1_[1] + oy_) * sc), (x + (p2_[0] + ox_) * sc, y + (p2_[1] + oy_) * sc), dxfattribs={"layer": "S-REBAR"})
    else:
      for j in range(nx_):                                 # bars along X, spaced across L (clipped to the cap outline less cover)
        p = cf + j * (LL - 2 * cf) / max(nx_ - 1, 1); _bar((x - 10, y + p), (x + BB + 10, y + p))
      for j in range(ny_):
        p = cf + j * (BB - 2 * cf) / max(ny_ - 1, 1); _bar((x + p, y - 10), (x + p, y + LL + 10))
    cc_ = [c_ for c_ in COLUMNS if c_["id"] == f["id"]][0]["psec"]; bc = cc_["b"] * 10 * sc / 1000.0; hc = cc_["h"] * 10 * sc / 1000.0
    rect(x + ox_ * sc - bc / 2, y + oy_ * sc - hc / 2, bc, hc, "S-CONC")
    bp = f.get("pD", LOAD["pile_b"]) * 1000 * sc / 1000.0
    for px, py in f.get("piles", []):
        if str(f.get("pile", "")).startswith("BP"): msp.add_circle((x + (px + ox_) * sc, y + (py + oy_) * sc), bp / 2, dxfattribs={"layer": "S-DIM"})
        else: rect(x + (px + ox_) * sc - bp / 2, y + (py + oy_) * sc - bp / 2, bp, bp, "S-DIM")
    kind_t = ("%d PILE%s %s L=%g m Pa %g t, s %.2f e %.2f" % (f["npile"], "S" if f["npile"] > 1 else "", f["pile"], f["pL"], f["Pa"] / 1000, f.get("ps", 0), f.get("pe", 0))) if f.get("kind", "pile") == "pile" else ("SPREAD FOOTING q,net %.1f t/m2" % (f["qnet"] / 1000))
    T(x + BB / 2, y - 250, "%s  %.2fx%.2fx%.2f m" % (ft, B, L, t), 120)
    T(x + BB / 2, y - 460, ("3 WAYS (FAN): %d-DB%d EACH WAY, COVER %d" % (_tri["nb"], _tri["db"], MAT["cover_ftg"] * 10)) if _tri else "X: %d-DB%d @%.3f  Y: %d-DB%d @%.3f, COVER %d" % (nx_, dbf, f["s"] / 100, ny_, dbf, f.get("sy", f["s"]) / 100, MAT["cover_ftg"] * 10), 90)
    T(x + BB / 2, y - 660, kind_t, 90)
    _fc = [x_["id"] for x_ in FOOT if x_["type"] == ft]
    for j_ in range(0, len(_fc), 10): T(x + BB / 2, y - 1060 - 150 * (j_ // 10), ("AT COLUMNS: " if j_ == 0 else "") + ",".join(_fc[j_:j_ + 10]), 85)
    _dt = f.get("det") or {}; _tp = _dt.get("top"); _rg = _dt.get("ring")
    _bk = _dt.get("basket")
    if _bk: T(x + BB / 2, y - 860, "SINGLE-PILE BASKET: INVERTED U DB%d %d+%d (%d LEGS), HOOK 12db ; TIES 2 SETS (OUTER + DIAMOND) RB%d @%.2f" % (_bk["db"], _bk["nUx"], _bk["nUy"], _bk["nlegs"], _bk["td"], _bk["ts"]), 80)
    elif _tp or _rg: T(x + BB / 2, y - 860, ("TOP X: %d-DB%d @%.3f  Y: %d-DB%d @%.3f" % (_tp["nx"], _tp["db"], _tp["sx"] / 100, _tp["ny"], _tp["db"], _tp["sy"] / 100) if _tp else "") + ("  RING %dx%s" % (_rg["n"], ("RB%d" if _rg["db"] == 9 else "DB%d") % _rg["db"]) if _rg else "") + "  HOOK 90deg 12db", 80)
    ys = y + LL + 700; tt = t * 1000 * sc / 1000.0
    rect(x, ys, BB, tt, "S-CONC"); rect(x, ys - 50 * sc / 1000.0, BB, 50 * sc / 1000.0, "S-CONC")
    rect(x + BB / 2 - bc / 2, ys + tt, bc, 900 * sc / 1000.0, "S-CONC")
    for px in sorted(set(round(p_[0], 3) for p_ in f.get("piles", []))):
        rect(x + BB / 2 + px * sc - bp / 2, ys - 1500 * sc / 1000.0, bp, 1500 * sc / 1000.0 + 75 * sc / 1000.0, "S-CONC")
    msp.add_line((x + cf, ys + cf), (x + BB - cf, ys + cf), dxfattribs={"layer": "S-REBAR"})
    T(x + BB / 2, ys + tt + 900 * sc / 1000.0 + 200, "SECTION " + ft, 110)
# cantilever slab sections (one per CS) : beam + slab + top main bar (hook into beam or extended into the inner slab)
for i_, cs in enumerate([z for z in CSLABS if z.get("kind") != "corner"]):
    x = ox2 + 8000 + i_ * 4200; y = oy2 + 2400; k_ = 1000.0
    bw, hb, t_, Lc = cs["bw"] * k_, 0.40 * k_, cs["t"] * k_, cs["Lc"] * k_
    rect(x, y - hb, bw, hb, "S-CONC"); rect(x + bw, y - t_, Lc, t_, "S-CONC")
    if cs["mode"] == "balanced": rect(x - 1200, y - t_, 1200, t_, "S-CONC")
    cv = MAT["cover_slab"] * 10; yb = y - cv - 6
    x_start = (x - max(cs["Lc"], 0.60) * k_) if cs["mode"] == "balanced" else (x + 40)
    msp.add_line((x_start, yb), (x + bw + Lc - 25, yb), dxfattribs={"layer": "S-REBAR"})
    if cs["mode"] == "torsion": msp.add_line((x + 40, yb), (x + 40, yb - 12 * cs["db"]), dxfattribs={"layer": "S-REBAR"})
    msp.add_line((x + bw + 25, y - t_ + cv + 5), (x + bw + Lc - 25, y - t_ + cv + 5), dxfattribs={"layer": "S-REBAR", "linetype": "DASHED"})
    T(x + bw + Lc / 2, y + 260, "%s: t=%d, TOP %s@%d (MAIN), RB9@%d DIST./BOTTOM" % (cs["id"], t_, ("RB%d" if cs["db"] == 9 else "DB%d") % cs["db"], cs["s"] * 1000, cs["s_dist"] * 1000), 90)
    T(x + bw + Lc / 2, y + 120, ("TOP BARS EXTEND %.2f m INTO INNER SLAB" % max(cs["Lc"], 0.60)) if cs["mode"] == "balanced" else "TOP BARS HOOKED 90 DEG INTO BEAM (TORSION IN BEAM %s)" % cs["line"], 80)
# slabs and steel
x, y = ox2, oy2 + 2000
T(x + 3000, y + 1600, "S1: t=%d, RB9@%d BOTH WAYS BOTTOM + RB9@%d TOP EDGE L/4" % (SLAB_SEC["S1"]["t"] * 1000, SLAB_SEC["S1"]["s"] * 1000, SLAB_SEC["S1"]["s"] * 1000), 130)
rect(x, y, 6800, 500, "S-CONC"); msp.add_line((x + 100, y + 150), (x + 6700, y + 150), dxfattribs={"layer": "S-REBAR"})
msp.add_line((x - 200, y + 380), (x + 1700, y + 380), dxfattribs={"layer": "S-REBAR"}); msp.add_line((x + 5100, y + 380), (x + 7000, y + 380), dxfattribs={"layer": "S-REBAR"})
y2 = y - 1600
T(x + 3000, y2 + 1100, "PS: PRECAST PLANK 50 + TOPPING 50 + WIRE MESH D4@150 (SAFE LOAD >= %d kg/m2, SPAN <= %.2f m)" % (SLAB_RES["PS"]["wsup"], SLAB_RES["PS"]["Lmax"]), 130)
for i in range(19): rect(x + i * 360, y2, 350, 250, "S-CONC")
rect(x, y2 + 250, 6840, 250, "S-CONC"); msp.add_line((x, y2 + 375), (x + 6840, y2 + 375), dxfattribs={"layer": "S-REBAR", "linetype": "DASHED"})
STL = [("RAFTER", STEEL["rafter"]["sec"]), ("PURLIN", STEEL["purlin"]["sec"]), ("RIDGE/HIP", STEEL["ridge"]["sec"]), ("CS POST", STEEL["post"]["sec"]), ("TRUSS", STEEL["truss"]["sec"])]
for i, (nm, sc_) in enumerate(STL):
    B, H, t = sc_[0] * 10, sc_[1] * 10, sc_[2] * 10
    nm = nm + " " + secname(sc_)
    xx = ox2 + 12000 + i * 2400; yy = oy2 - 1200; k = 7
    rect(xx, yy, B * k, H * k, "S-STEEL"); rect(xx + t * k, yy + t * k, (B - 2 * t) * k, (H - 2 * t) * k, "S-STEEL")
    T(xx + B * k / 2, yy - 300, nm, 120)
T(ox2 + 20000, oy2 + 400, "WELD E70 MIN 6 mm ; RAFTER SEAT EMBED PL 100x150x6 + DB12 L=0.30 ON RC ROOF BEAM ; CS BASE PL 150x150x6 + 4-M10", 120)
T(ox2 + 24000, oy2 + 12800, "NOTES: fc'=%g ksc ; SR24 fy=%g ; SD%d fy=%g ; COVER: FOOTING %d, COLUMN/BEAM %d, SLAB %d mm ; PILE %s L=%g m Pa=%g t/PILE (DEFAULT) ; CAP BASE %.2f ; CODE %s" % (MAT["fc"], MAT["fys"], MAT["fy"] / 100, MAT["fy"], MAT["cover_ftg"] * 10, MAT["cover"] * 10, MAT["cover_slab"] * 10, LOAD["pile"], LOAD["pile_L"], LOAD["pile_Pa"] / 1000, GEO["ftg_base"], "EIT USD" if STD == "EIT" else "ACI 318-19"), 150)
doc.saveas(P_DIR + "/out/Structural_Details.dxf")
print("ok")

# ---- per-line load profile for viewer / model (appended)
def line_profile(l):
    brk = sorted(set([l["a"], l["b"]] + [s[0] for s in l["D"] + l["L"]] + [s[1] for s in l["D"] + l["L"]]))
    segs = []
    for a, b in zip(brk[:-1], brk[1:]):
        if b - a < 1e-6: continue
        m = (a + b) / 2
        segs.append(dict(a=r3(a), b=r3(b),
                         wD=r3(sum(s[2] for s in l["D"] if s[0] <= m <= s[1])), wL=r3(sum(s[2] for s in l["L"] if s[0] <= m <= s[1])),
                         parts=[dict(src=s[3], w=r3(s[2]), case="D") for s in l["D"] if s[0] <= m <= s[1]] +
                               [dict(src=(s[3] if len(s) > 3 else "LL"), w=r3(s[2]), case="L") for s in l["L"] if s[0] <= m <= s[1]]))
    pts = {}
    for (x, P_, src) in l["PD"]:
        PL = [p[1] for p in l["PL"] if p[2] == src][0]
        k = r3(x); pts.setdefault(k, dict(pos=k, PD=0.0, PL=0.0, src=[]))
        pts[k]["PD"] += P_; pts[k]["PL"] += PL; pts[k]["src"].append(src)
    return dict(line=l["id"], level=_xlv(l), orient=l["orient"], fixed=r3(l["fixed"]), z=r3((l["z"] if _UPL(l) else GEO["floor_top"]) if l["level"] == F else (l["z"] if l["level"] == MID else ZR_)), segments=segs,
                points=[dict(v, PD=r3(v["PD"]), PL=r3(v["PL"])) for v in pts.values()])
model["loads"]["beam_lines"] = [line_profile(l) for l in LINES]
ST_LIST = []
for z in SLABS:
    x1, x2 = z["x"]; y1_, y2_ = z["y"]; Sx, Sy = x2 - x1, y2_ - y1_
    if z["kind"] == "plank":
        act, sdir = "one-way", z["span"]; S_, L_l = (Sx, Sy) if sdir == "x" else (Sy, Sx); m_ = None
        sym = "PS — ลูกศรสองหัวแนว %s ในแบบโครงสร้าง (แผ่นพื้นสำเร็จรูปพาดทางเดียว)" % sdir.upper()
    elif z["kind"] == "ground":
        act, sdir, S_, L_l, m_ = "on-grade", "-", min(Sx, Sy), max(Sx, Sy), None
        sym = "GS — พื้นวางบนดิน ถ่ายน้ำหนักลงดินโดยตรง (ไม่ลงคาน)"
    else:
        S_, L_l = min(Sx, Sy), max(Sx, Sy); m_ = S_ / L_l; sdir = "y" if Sy <= Sx else "x"
        act = "one-way" if m_ < 0.5 else "two-way"
        sym = "S1 — พื้นหล่อในที่ (ไม่มีลูกศรทิศทางในแบบ) → จำแนกจาก m = S/L = %.2f" % m_
    edges = []
    for (sid, lid, a_, b_, wD, wL) in SLAB_TO_BEAM:
        if sid != z["id"] or lid not in LN: continue       # an edge on a shear wall (wallcut) has no beam line
        l = LN[lid]
        side = ("x1" if abs(l["fixed"] - x1) < 1e-6 else "x2") if l["orient"] == "y" else ("y1" if abs(l["fixed"] - y1_) < 1e-6 else "y2")
        along_short = (side[0] == "x" and sdir == "y") or (side[0] == "y" and sdir == "x")   # edge length = S
        shape = "uniform" if act == "one-way" else ("triangle" if along_short else "trapezoid")
        edges.append(dict(beam=lid, side=side, start=r3(a_), end=r3(b_), wD=r3(wD), wL=r3(wL), shape=shape))
    ST_LIST.append(dict(id=z["id"], mark=z["mark"], room=z["room"], x=[x1, x2], y=[y1_, y2_], z=z.get("top", GEO["floor_top"]), action=act,
                        span_dir=sdir, S=r3(S_), L=r3(L_l), m=r3(m_) if m_ else None, symbol=sym, edges=edges,
                        note="พื้นวางบนดิน: ไม่ถ่ายน้ำหนักลงคาน" if act == "on-grade" else "ทางเดียว: น้ำหนักลงคาน 2 ด้านที่ตั้งฉากกับทิศช่วงพาด w = q·S/2" if act == "one-way" else
                             "สองทาง: ด้านสั้นรับน้ำหนักสามเหลี่ยม (เทียบเท่า q·S/3) ด้านยาวรับสี่เหลี่ยมคางหมู (เทียบเท่า q·S/3·(3−m²)/2)"))
model["loads"]["slab_transfer"] = ST_LIST
if FLAT and FLAT["panels"]:                          # flat-slab roof for the 3D page (design results; recomputed by Run)
    model["flat"] = dict(t=r3(FLAT["t"]), drop_t=r3(FLAT["drop_t"]), head=FLAT["head"], cap=r3(FLAT["cap"]), drop_k=r3(FLAT["drop_k"]), z_top=r3(FLAT["z_top"]),
                         LL=FLAT["LL"], SDL=FLAT["SDL"], wD=r3(FLAT["wD"]), wu=r3(FLAT["wu"]), ok=bool(FLAT["ok"]), t_ok=bool(FLAT["t_ok"]), tmin=r3(FLAT["tmin"]), notes=FLAT["notes"],
                         panels=[dict(id=P_["id"], x=[r3(P_["x"][0]), r3(P_["x"][1])], y=[r3(P_["y"][0]), r3(P_["y"][1])],
                                      bars={r_["ax"]: [dict(loc=w_["loc"], top=w_["top"], Mcs=r3(w_["Mcs"]), Mms=r3(w_["Mms"]), cs=r3(w_["cs"]["s"]), ms=r3(w_["ms"]["s"]), db_cs=w_["cs"]["db"], db_ms=w_["ms"]["db"],
                                                                     d_cs=r3(w_["d_cs"]), d_ms=r3(w_["d_ms"]), u_cs=w_["cs"]["user"], u_ms=w_["ms"]["user"], env=w_.get("env", False), ok=w_["ok"]) for w_ in r_["rows"]] for r_ in FLAT["ddm"] if r_["panel"] == P_["id"]},
                                      geo={r_["ax"]: dict(l1=r3(r_["l1"]), l2=r3(r_["l2"]), ln=r3(r_["ln"]), wcs=r3(r_["wcs"]), wms=r3(r_["wms"])) for r_ in FLAT["ddm"] if r_["panel"] == P_["id"]})
                                 for P_ in FLAT["panels"]],
                         cols={c_: dict(kind=v["kind"], A=r3(v["A"]), drop=[r3(v["drop"][0]), r3(v["drop"][1])] if v["drop"] else None, ratio=r3(v["ratio"]), ok=bool(v["ok"]),
                                        checks=[dict(where=ch["where"], ax=ch["ax"], Vu=r3(ch["Vu"]), Mu=r3(ch["Mu"]), v=r3(ch["v"]), phivc=r3(ch["phivc"]), ok=bool(ch["ok"])) for ch in v["checks"]]) for c_, v in FLAT["cols"].items()},
                         col_P={c_: [r3(v[0]), r3(v[1])] for c_, v in FLAT["col_P"].items()}, col_M={c_: [r3(v[0]), r3(v[1])] for c_, v in FLAT["col_M"].items()}, qto={k: (v if isinstance(v, dict) else r3(v)) for k, v in FLAT["qto"].items()}, auto=bool((ROOF_EDIT.get("flat") or {}).get("auto", True)), cover=MAT["cover_slab"],
                         method=FLAT.get("method", "ddm"), ddm_checks=FLAT.get("ddm_checks", []), fem=FLAT.get("fem"))
model["loads"]["slabs"] = [dict(id=z["id"], kind=z["kind"], DL=r3(z.get("qD", LOAD["SDL"] + SLAB_DL)), SDL_included=LOAD["SDL"], LL=r3(z.get("qL", LOAD["LL"]))) for z in SLABS]
model["loads"]["slabs"] += [dict(id=cs["id"], kind="cant", DL=r3(cs["qD"]), SDL_included=LOAD["SDL"], LL=r3(cs["qL"])) for cs in CSLABS]
model["loads"]["torsion"] = [dict(line=lid, a=r3(a_), b=r3(b_), tD=r3(tD), tL=r3(tL), src=src) for lid, lst in TORQ.items() for a_, b_, tD, tL, src in lst]
_CSK = ("id", "line", "side", "a", "b", "Lc", "t", "db", "s", "Ptip", "qD", "qL", "mode", "bw", "room", "level", "orient", "Mu", "Vu", "As", "Asmin", "Ause", "smax",
        "phiVc", "tmin", "defl", "dlim", "s_dist", "anch", "inner", "ok", "wD", "wL", "tD", "tL")
_CCK = ("kind", "l2", "Lc1", "Lc2", "px", "py", "sx", "sy")
model["cslabs"] = [dict({k: cs[k] for k in _CSK}, **{k: cs[k] for k in _CCK if k in cs}, x=list(cs["x"]), y=list(cs["y"]), checks=[[t_, bool(o_)] for t_, o_ in cs["checks"]],
                        **({"llfix": 1} if "LL" in ((EDITS.get("cs") or {}).get(cs["id"]) or {}) else {})) for cs in CSLABS]      # LL given for this panel: not rescaled with the LL setting
model["loads"]["roof_area_load"] = dict(DL=r3(ROOF_D), LL=ROOF_L)
json.dump(conv(model), open(P_DIR + "/out/Structural_Model_3D.json", "w"), ensure_ascii=False, indent=1)
print("json updated")

# ---- analysis diagrams for viewer (appended)
import numpy as np
diag = []
for l in LINES:
    r = RES[l["id"]]; xs = r["x"]
    Ig = l["b_"] * l["h_"] ** 3 / 12.0
    EIe = MAT["Ec"] * 1e4 * 0.5 * Ig          # kg-m2, Ie ~ 0.5 Ig (cracked)
    if l["mat"] == ST: EIe = MAT["steel_E"] * sprops(STEEL_SEC[l["marks"][0]])["Ix"] / 1e4
    dD = -r["D"]["v"] / EIe; dL = -r["Lfull"]["v"] / EIe     # downward positive (m)
    idx = [0]
    for i in range(1, len(xs)):
        if xs[i] - xs[idx[-1]] >= 0.099 or i == len(xs) - 1 or any(abs(xs[i] - s[1]) < 1e-6 for s in l["sups"]): idx.append(i)
    # include both sides of shear jumps at supports / point loads: use V_l and V_r
    diag.append(dict(line=l["id"], level=_xlv(l), orient=l["orient"], fixed=r3(l["fixed"]), z_top=(l["z"] if _UPL(l) else GEO["floor_top"]) if l["level"] == F else (l["z"] if l["level"] == MID else ZR_), steel=l["mat"] == ST,
                     h=l["h_"], supports=[r3(s[1]) for s in l["sups"]], EIe=r3(EIe),
                     x=[r3(xs[i]) for i in idx], Mmax=[r3(r["Mu_max"][i]) for i in idx], Mmin=[r3(r["Mu_min"][i]) for i in idx], Mmin_d=[r3(v_) for v_ in design_Mmin(l["id"])[idx]],
                     Ms=[r3(r["Ms"][i]) for i in idx],
                     Vl_max=[r3(r["Vu_max_V_l"][i]) for i in idx], Vl_min=[r3(r["Vu_min_V_l"][i]) for i in idx],
                     Vr_max=[r3(r["Vu_max_V_r"][i]) for i in idx], Vr_min=[r3(r["Vu_min_V_r"][i]) for i in idx],
                     dD_mm=[round(float(dD[i]) * 1000, 3) for i in idx], dL_mm=[round(float(dL[i]) * 1000, 3) for i in idx]))
model["analysis_results"]["diagrams"] = dict(note="Mu/Vu = envelope of %gDL+%gLL with" % (KD, KL) + " pattern live load; deflection = immediate service, RC: Ie = 0.5Ig, Ec = 15100*sqrt(fc); steel: E*Ix", lines=diag)
json.dump(conv(model), open(P_DIR + "/out/Structural_Model_3D.json", "w"), ensure_ascii=False, indent=1)
mx = max((max(d["dD_mm"][i] + d["dL_mm"][i] for i in range(len(d["x"]))), d["line"]) for d in diag)
print("diagrams added; max service deflection", mx)

# ---- editable base for in-browser re-analysis (appended)
eb_lines = []
# walls with their own weight in project.json (imported / plan review): the engine keeps that weight → the page does not rescale it with the wall settings
_WFIX = {(w_[0], round(float(w_[1]), 3), round(float(w_[2]), 3)) for w_ in (PROJ.get("walls") or []) if w_[3] not in (None, "auto")}
for l in LINES:
    items = []
    for k, (s1, s2, w, src) in enumerate(l["D"]):
        if src == "SW": continue
        items.append(dict(id="%s-D%d" % (l["id"], k), case="D", kind="u", s1=r3(s1), s2=r3(s2), w=r3(w), src=src,
                          **({"fix": 1} if str(src).startswith("WALL") and (l["id"], round(float(s1), 3), round(float(s2), 3)) in _WFIX else {})))
    for k, it in enumerate(l["L"]):
        s1, s2, w = it[:3]; src = it[3] if len(it) > 3 else "LL"
        items.append(dict(id="%s-L%d" % (l["id"], k), case="L", kind="u", s1=r3(s1), s2=r3(s2), w=r3(w), src=src))
    eb_lines.append(dict(**({"upf": True} if _UPL(l) else {}), wcap=(WALL_CAP(l["id"]) if WALL_CAP(l["id"]) < 1e8 else None), dels=[k_ + 1 for k_ in range(len(l["sups"]) - 1) if "%s-%d" % (l["id"], k_ + 1) in DEL_SPANS], z=(l["z"] if (l["level"] == MID or _UPL(l)) else None), lev=l.get("lev", 1), bw=r3(l["b_"]), btype=BTYPE.get(l["id"], "main"), rel=REL_IN.get(l["id"]) or {"pin": [], "free": []}, id=l["id"], level=_xlv(l), orient=l["orient"], fixed=r3(l["fixed"]), a=r3(l["a"]), b=r3(l["b"]), mat=l["mat"],
                         z_top=(l["z"] if _UPL(l) else GEO["floor_top"]) if l["level"] == F else (l["z"] if l["level"] == MID else ZR_),
                         points=[dict(pos=r3(p[0]), PD=r3(p[1]), PL=r3(q[1]), src=p[2]) for p, q in zip(l["PD"], l["PL"]) if p[2] in ("CS", "TR", "RG", "STAIR") or str(p[2]).startswith("USER-")],      # user point loads already applied by the engine (edits.user kind p) are part of the base
                         sups=[[s[0], r3(s[1])] for s in l["sups"]], marks=l["marks"], items=items))
eb_cols = []
for c in COLUMNS:
    f = ([x for x in FOOT if x["id"] == c["id"]] or [dict(FOOT[0], planted=True) if FOOT else None])[0]
    eb_cols.append(dict(sln=SLN.get(c["id"]), fl=(COL3D.get(c["id"]) if D3 else None), fm=[r3(c["Mx"]), r3(c["My"]), r3(c["Mpx"]), r3(c["Mpy"]), r3(c["Mbx"]), r3(c["Mby"])] if c.get("mom_src") == "frame" else None, ku=COLKE.get(c["id"]) or None, sl=dict(K=r3(c["sl_c"]["K"]), klr=r3(c["sl_c"]["klr"]), lim=c["sl_c"]["lim"], kind=c["sl_c"]["kind"], delta=r3(c["sl_c"]["delta"])),
                        sd=[COLEDIT[c["id"]]["b"], COLEDIT[c["id"]]["h"]] if c["id"] in COLEDIT else ([DIMC[c["id"]][0]["b"], DIMC[c["id"]][0]["h"]] if c["id"] in DIMC else [COL0["b"], COL0["h"]]), dim=list(COL_DIMS[c["id"]]) if c["id"] in COL_DIMS else None, id=c["id"], type=c["type"], upper=c["upper"], planted=bool(c.get("planted")), pbase=PLANT_BASE.get(c["id"]), x=c["x"], y=c["y"], b=c["sec"]["b"], h=c["sec"]["h"], n=c["sec"]["n"], db=c["sec"]["db"], td=c["tie"][0], ts=c["tie"][1], tp=c.get("tp_in", "auto"), tpr=c.get("tp", "S"),
                        curve=[[r3(m), r3(p)] for m, p in c["curve"]["pts"]], phiPnmax=r3(c["curve"]["phiPnmax"]),
                        pd=(dict(b=c["psec"]["b"], h=c["psec"]["h"], n=c["psec"]["n"], db=c["psec"]["db"], td=c["ptie"][0], ts=c["ptie"][1], tp=c.get("ptp_in", "auto"), type=c["ptype"],
                                 curve=[[r3(m), r3(p)] for m, p in c["pcurve"]["pts"]], phiPnmax=r3(c["pcurve"]["phiPnmax"])) if c["ped_edited"] else None),
                        ftg=dict(type=f["type"], kind=f.get("kind", "pile"), B=f["B"], L=f.get("L", f["B"]), t=f["t"], n=f["n"], ny=f.get("ny", f["n"]), db=f.get("db", 12),
                                 qnet=r3(f["qnet"]), npile=f["npile"], pile=f.get("kind", "pile") == "pile", piles=[[r3(p_[0]), r3(p_[1])] for p_ in f.get("piles", [])],
                                 s=f.get("ps", 0.8), e=f.get("pe", 0.35), edited=f.get("edited", False), pile_key=f.get("pile") or None, pL=f.get("pL") or None, Pa=f.get("Pa") if f.get("kind") == "pile" else None,
                                 dov={k_: v_ for k_, v_ in (FTG_EDIT.get(c["id"]) or {}).items() if k_ in ("top", "ring", "tdb", "rdb", "bk", "bkts", "emb", "strap", "nx", "ny", "nb", "lay3")},
                                 strap=(lambda S_: dict(to=S_["to"], edge=S_["edge"], e=r3(S_["e"]), b=r3(S_["b"]), h=r3(S_["h"]), R1=r3(S_["R1s"]), Mu=r3(S_["Mneg"]), ok=bool(S_["ok"]), kind=S_["kind"],
                                                        user=(FTG_EDIT.get(c["id"]) or {}).get("strap")))(f["strap"]) if f.get("strap") else None,
                                 strap_in=bool(f.get("strap_in")), off=[r3(v_) for v_ in (f.get("off") or (0.0, 0.0))])))
model["edit_base"] = dict(order=ORDER, lines=eb_lines, columns=eb_cols,
                          params=dict(fc=MAT["fc"], fy=MAT["fy"], fys=MAT["fys"], Ec=r3(MAT["Ec"]), cover=COVER_USER["cover"], cover_ftg=MAT["cover_ftg"], cover_slab=COVER_USER["cover_slab"], fire_h=FIRE_H, nstory=NSTORY, story_h=STORY_H[1:],
                                      std=STD, std_name=CODE["name"], kD=KD, kL=KL, D14=D14, phi_b=PHI_B, phi_v=PHI_V, phi_c=PHI_C, phi_strain=CODE["phi_strain"],
                                      E_combos=[list(c_) for c_ in CODE["E_combos"]], W_combos=[list(c_) for c_ in CODE["W_combos"]], seis=SEIS, wind=WIND, diaph=DIAPH, wind_prov=__import__("wind_th").PROV, seis_tab=dict(SS=__import__("seis_th").SS, BASIN=__import__("seis_th").BASIN, BASIN_SA={str(k): v for k, v in __import__("seis_th").BASIN_SA.items()}), wind_groups=__import__("wind_th").GROUPS, wind_res=({k: v for k, v in WINDR.items() if k != "Vi"} if WINDR.get("on") else None),
                                      wind_geo=dict(heave=round(GEO["floor_top"] + sum(STORY_H) + 0.20, 9), htot=round(sum(STORY_H), 9), rise=round(ROOF_RISE, 9), axis=ROOF_AXIS, slope=LOAD["slope_deg"]),
                                      meta=dict(project=META["project"], owner=META["owner"], engineer=META["engineer"], license=META["license"], location=META["location"]), par=PAR, qa=LOAD["qa"] * 1000, pile_Pa=LOAD["pile_Pa"], pile_b=LOAD["pile_b"], pile=LOAD["pile"], pile_L=LOAD["pile_L"], pile_cat=PILE_CAT,
                                      soil_gamma=GEO["soil_gamma"], mu=LOAD["mu"], pile_Ha=LOAD["pile_Ha"], pile_Ta=LOAD["pile_Ta"],
                                      ftg_latr={c_: {k_: [round(float(x_), 2) for x_ in v_] for k_, v_ in r_.items()} for c_, r_ in FTG_LATR.items()},
                                      roof_upc=(dict(p=round(ROOF_UPC["p"], 2), A=round(ROOF_UPC["A"], 2), col={k_: round(v_, 1) for k_, v_ in ROOF_UPC["col"].items() if k_ not in NO_UPPER}) if ROOF_UPC else None), loads=dict(SDL=LOAD["SDL"], LL=LOAD["LL"], roof_DL=LOAD["roof_DL"], roof_LL=LOAD["roof_LL"], wall_unit=LOAD["wall_unit"],
                                      wall_h=LOAD["wall_h"], wall20_unit=LOAD["wall20_unit"], wall20_h=LOAD["wall20_h"], set=dict(wall20_h="wall20_h" in PAR, wall20_unit="wall20_unit" in PAR), LL_stair=LOAD["LL_stair"], slab_DL=SLAB_DL, roof_D=ROOF_D, roof_steel=ROOF_STEEL_SW, cos=COS),
                                      col_h=GEO["col_h"], ped_h=r3(ped_h), ftg_t=GEO["ftg_t"], gamma=2400.0, Df=Df, Es=MAT["steel_E"], Fb=Fb, Fv=Fv, col_shape=COL_SHAPE, col_min=bool(COLMIN), core_box=bool(PAR.get("core_box", False)), stub=(STUB if COLMIN else {}), analysis=ANALYSIS, steel_method=STEEL_METHOD, skd=SKD, skl=SKL, col_K=float(PAR.get("col_K") or 1.0), col_mode=PAR.get("col_mode") or "auto", col_moment=COL_MOM,
                                      flat_method=(FLAT.get("method") if FLAT else (PAR.get("flat_method") or (ROOF_EDIT.get("flat") or {}).get("method") or "ddm"))))
model["cpl"] = {c: dict(D=v[0], L=v[1]) for c, v in CPL.items()}
model["roof_cpts"] = {c: [round(v[0], 2), round(v[1], 2)] for c, v in ((ROOF_AUTO_RES or {}).get("CPTS") or {}).items()} if ROOF_AUTO else {}
model["stairs"] = [dict(id=d["id"], type=d["g"]["type"], w=d["g"]["w"], riser=round(d["g"]["riser"], 4), tread=d["g"]["tread"], n=d["g"]["n"], t=d["t"],
                        zb=d["g"]["zb"], zt=d["g"]["zt"], ok=bool(d["ok"]), main="DB%d@%.3f" % (d["det"].get("db", 12), d["s_main"]), top="DB%d@%.3f L=%.2f" % (d["det"].get("tdb", 12), d["det"]["s_top"], d["det"]["L_top"]), t_min=d["det"].get("t_min"), user=d["det"].get("user") or {}, chk=[[t_, bool(o_)] for t_, o_ in d["det"].get("chk", [])], dist="RB9@%.3f" % d["det"]["s_dist"], cross=round(d["det"]["L_cross"], 2), detailing=d["det"]["txt"], sup=d["sup"], notes=d["notes"],
                        flights=[dict(a=list(f["a"]), b=list(f["b"]), d=list(f["d"]), n=f["n"], z0=round(f["z0"], 4), z1=round(f["z1"], 4), run=f["run"]) for f in d["g"]["flights"]],
                        landings=[dict(c=list(L["c"]), sx=L["sx"], sy=L["sy"], z=round(L["z"], 4)) for L in d["g"]["landings"]],
                        posts=[dict(p=list(p["p"]), h=round(p["h"], 3)) for p in d["posts"]], st=d["st"], Mu=round(float(d["Mu"]), 1), Mn=round(float(d["det"]["Mneg"]), 1), Vu=round(float(d["Vu"]), 1),
                        lands=[{k_: (round(v_, 3) if isinstance(v_, float) else v_) for k_, v_ in L_.items()} for L_ in (d["det"].get("lands") or [])], land_posts=d["det"].get("land_posts") or [],
                        land=({k_: {q_: (round(v_, 3) if isinstance(v_, float) else v_) for q_, v_ in d["det"]["land"][k_].items() if q_ != "chk"} for k_ in ("beam", "post")} if d["det"].get("land") else None),
                        fem=({k_: (round(v_, 1) if isinstance(v_, float) else v_) for k_, v_ in d["det"]["fem"].items() if k_ in ("n", "Mp", "Mn", "w")} if d["det"].get("fem") else None)) for d in STAIR_DES]
def _spec_of(sec):
    if isinstance(sec, Sec): return dict(sec.spec)
    return dict(type="box", H=round(sec[1] * 10, 1), B=round(sec[0] * 10, 1), t=round(sec[2] * 10, 2))
_ORI = dict(rafter="normal", purlin="normal", ridge="plumb", post="plumb", truss="plumb", plate="plumb")
ROOF_GEOM_3D["specs"] = {k: {**{"orient": _ORI[k], "rot": 0, "flip": False}, **_spec_of(STEEL[k]["sec"]), **{kk: vv for kk, vv in (STEEL_EDIT.get(k) or {}).items() if kk in ("orient", "rot", "flip")}}
                         for k in ("rafter", "purlin", "ridge", "post", "truss", "plate")}
model["roof_geom"] = ROOF_GEOM_3D
model["roof"] = ROOF_GEOM_3D
model["roof_points"] = [dict(beam=a[0], pos=r3(a[1]), PD=r3(a[2]), PL=r3(a[3]), src=a[4], desc=a[5]) for a in ROOF_PTS]
# curved beams (curvebeam.py): geometry, unit-load results (×wD / wL), design ; the 3D page re-solves new ones with the same JS solver
_ur = lambda r_: dict(Mpos=r_["Mpos"], Mneg=r_["Mneg"], Vmax=r_["Vmax"], Tmax=r_["Tmax"], R1=r_["R1"], R2=r_["R2"], wmax=r_["wmax"], Larc=r_["Larc"], Mv1=list(r_["Mv1"]), Mv2=list(r_["Mv2"]),
                  el=[[r3(o["s0"]), r3(o["s1"]), r3(o["M0"]), r3(o["Mm"]), r3(o["M1"]), r3(o["V0"]), r3(o["V1"]), r3(o["Ta"]), r3(o["Tb"])] for o in r_["el"]])
model["uplift"] = UPLIFT
model["wallw"] = WALLW
model["tor3d"] = TOR3D
model["mom3d"] = MOM3D
model["mext"] = EXTM                     # ACI 6.5.2 floor of the exterior end moments (span id -> [M left, M right], kg-m) — same rule on the page
model["metadata"]["frame_ig"] = FRAME_IG
model["metadata"]["fb_key"] = dict(seis=PAR.get("seis") or {}, frame_ig=FRAME_IG, analysis=ANALYSIS)
model["metadata"]["analysis"] = ANALYSIS; model["metadata"]["analysis_on"] = "fem" if FEM_ON else "frame"      # FEM only for 1-storey / explicit-level buildings
model["metadata"]["slab_fem"] = SLAB_FEM if FEM_ON else {}      # the page drops mom3d when these differ (engine FB_SIG)
model["floors"] = {str(m_): v_ for m_, v_ in FVAR.items()}           # per-floor plans (6C) as the engine used them (cascaded spans)
model["fsql"] = FSQL; model["floor_info"] = FLOOR_INFO; model["sdl0"] = LOAD["SDL"]
# structural walls / lift cores: input records, legs, design summary (page: drawing, model check, info) ; elements for the JSON / SketchUp
_bt = lambda db: ("RB%d" if db == 9 else "DB%d") % db
model["swalls_in"] = SWALLS_IN; model["pools_in"] = POOLS_IN; model["sw_full"] = bool(SWALL.get("full", True)) if SWALL.get("on") else True
def _pbar(r): return dict(db=r["db"], s=r["s"], txt="DB%d@%.3f" % (r["db"], r["s"]), As=round(r["As"], 2), Areq=round(r["Areq"], 2), fs=round(r["fs"]), fsmax=round(r["fsmax"]), ok=bool(r["ok"]))
model["pools"] = [dict(id=p_["id"], lev=p_["lev"], z=round(p_["z"], 3), x=list(p_["x"]), y=list(p_["y"]), Hw=p_["Hw"], H=round(p_["H"], 3), fb=round(p_["H"] - p_["Hw"], 3),
                       tw=p_["tw"], tb=p_["tb"], sunk=p_["sunk"], fc=p_["fc"], ok=bool(p_["ok"]), placed=bool(p_["placed"]), cells=p_["cells"], replaced=p_["replaced"], notes=p_["notes"], mid=p_.get("mid"), mid_spans=p_.get("mid_spans", []), low_lines=p_.get("low_lines", []), drop_h=p_.get("drop_h", 0.0), cols_in=p_.get("cols_in", []), clear=p_.get("clear"), clear_min=p_.get("clear_min"),
                       walls={k_: dict(v_in=_pbar(p_["WD"][k_]["v_in"]), v_out=_pbar(p_["WD"][k_]["v_out"]), h_in=_pbar(p_["WD"][k_]["h_in"]), h_out=_pbar(p_["WD"][k_]["h_out"]),
                                       Mv=round(p_["W"][k_]["Mv_in"]), Mh=round(p_["W"][k_]["Mh_in"]), top=p_["W"][k_].get("top", "free"), Rt={q_: round(v_) for q_, v_ in (p_["W"][k_].get("Rt_side") or {}).items()}, N=round(p_["W"][k_]["N"]), Vu=round(p_["WD"][k_]["Vu"]), phiVc=round(p_["WD"][k_]["phiVc"])) for k_ in ("x", "y")},
                       base={k_: _pbar(p_["BD"][k_]) for k_ in ("xn", "yn", "xp", "yp")}, rim_lines=p_.get("rim_lines") or {}, rim_del=[dict(side=d_["side"], spans=d_["spans"], beams=d_["beams"], to=d_.get("to"), loads=d_.get("loads", []), seg=[[g_[0], round(g_[1], 3), round(g_[2], 3)] for g_ in d_["seg"]]) for d_ in (p_.get("rim_del") or [])], top=p_.get("top", "auto"), on_wall=[{k_: (float(v_) if isinstance(v_, float) else v_) for k_, v_ in o_.items()} for o_ in (p_.get("on_wall") or [])], wall_w=round(p_["wall_w"]), qD=round(p_["qD"]),
                       seis=({k_: dict(Ci=round(v_["Ci"], 3), Cc=round(v_["Cc"], 3), Tc=round(v_["Tc"], 2), dmax=round(v_["dmax"], 3), Md=round(v_["Md"])) for k_, v_ in p_["S"].items()} if p_.get("S") else None),
                       checks=[[t_, bool(o_)] for t_, o_ in p_["checks"]], qty={k_: (round(v_, 3) if not isinstance(v_, dict) else {str(a_): round(b_, 2) for a_, b_ in v_.items()}) for k_, v_ in p_["qty"].items()})
                  for p_ in (POOLS or [])]
def _deep_r3(v_):
    if isinstance(v_, dict): return {k_: _deep_r3(x_) for k_, x_ in v_.items()}
    if isinstance(v_, (list, tuple)): return [_deep_r3(x_) for x_ in v_]
    if isinstance(v_, bool) or v_ is None or isinstance(v_, str): return v_
    try: return r3(float(v_))
    except (TypeError, ValueError): return v_
model["swall_res"] = dict(on=bool(SWALL.get("on")), special=SWALL.get("special"), frac=SWALL.get("frac"), dual=SWALL.get("dual"),
                          coll=[{k_: (round(float(v_), 2) if isinstance(v_, (int, float)) and not isinstance(v_, bool) else v_) for k_, v_ in c_.items()} for c_ in (globals().get("COLLECT") or [])],
                          diaph=[{k_: (round(float(v_), 2) if isinstance(v_, (int, float)) and not isinstance(v_, bool) else v_) for k_, v_ in c_.items()} for c_ in (globals().get("DIAPH_SH") or [])],
    legs=[dict(id=q_["leg"]["id"], wall=q_["leg"]["wall"], ok=bool(q_["ok"]), ratio=r3(q_["ratio"]), t=q_["t"], lw=r3(q_["lw"] / 100.0), Ve=r3(q_["Ve"]), phiVn=r3(q_["hor"]["phiVn"]),
               Mu=r3((q_.get("box_gov") or q_["gov"]["case"])["Mu"]), Pu=r3((q_.get("box_gov") or q_["gov"]["case"])["Pu"]), phiMn=r3((q_.get("box_gov") or {}).get("phiMn", q_["gov"]["phiMn"])), F={k_: r3(v_) for k_, v_ in q_["F"].items()},
               vert="%s @%.0f ซม. (%s)" % (_bt(q_["ver"]["db"]), q_["ver"]["s"], "2 แผง" if q_["curt"] == 2 else "1 แผง"), hor="%s @%.0f ซม." % (_bt(q_["hor"]["db"]), q_["hor"]["s"]),
               bnd="%d-%s ต่อปลาย" % (q_["ver"]["nb"], _bt(q_["ver"]["dbb"])), be=(dict(L=r3(q_["be"]["L"]), hoop="%s %d ขา @%.1f" % (_bt(q_["be"]["db"]), q_["be"]["legs"], q_["be"]["s"])) if q_["be"] else None),
               checks=[[c_[0], bool(c_[1]), c_[2]] for c_ in q_["checks"]], hw=r3(q_.get("hw") or SWALL.get("hw") or 0),
               rb=dict(curt=q_["curt"], dbh=q_["hor"]["db"], sh=q_["hor"]["s"], dbv=q_["ver"]["db"], sv=q_["ver"]["s"], nb=q_["ver"]["nb"], dbb=q_["ver"]["dbb"]), user=bool(q_.get("user")), box=q_.get("box"), sep_ratio=r3((q_.get("sep") or {}).get("ratio", q_["ratio"]))) for q_ in (SWALL.get("legs") or [])],
    roofs={k_: {kk_: (r3(vv_) if isinstance(vv_, float) else vv_) for kk_, vv_ in v_.items()} for k_, v_ in (SWALL.get("roofs") or {}).items()},
    box=bool(SWALL.get("box")), cores=_deep_r3(SWALL.get("cores") or {}),
    walls=[dict(id=w_["id"], ok=bool(w_["ok"]), ftg={k_: (r3(v_) if isinstance(v_, float) else v_) for k_, v_ in w_["ftg"].items() if k_ in ("Bx", "By", "t", "X", "Y", "qmax", "qa", "db", "s", "ok", "otm_ok", "kind", "piles", "npile", "Pmax", "Pmin", "Pa", "Pg", "Pt", "q_g", "d", "ext", "tdb", "ts", "As_t", "As_t_prov", "at_ok", "Mup", "sump", "sump_ng", "pit", "ztop", "s_pile", "As", "As_prov", "v_ok", "as_ok", "user", "nx", "ny")}) for w_ in (SWALL.get("walls") or [])])
_zb_sw = GEO["ftg_base"] + GEO["ftg_t"]
for g_ in SW_LEGS:
    q_ = next((x_ for x_ in (SWALL.get("legs") or []) if x_["leg"]["id"] == g_["id"]), None)
    elements.append(dict(id="SW-" + g_["id"], type="swall", wall=g_["wall"], orient=g_["orient"], start=[g_["x1"], g_["y1"], next((w_["ftg"].get("ztop", _zb_sw) for w_ in (SWALL.get("walls") or []) if w_["id"] == g_["wall"]), _zb_sw)], end=[g_["x2"], g_["y2"], GEO["z_roof"]], t_cm=g_["t"],
                         rebar=(None if not q_ else dict(vert=model["swall_res"]["legs"][[l_["id"] for l_ in model["swall_res"]["legs"]].index(g_["id"])]["vert"], hor=_bt(q_["hor"]["db"]) + " @%.0f" % q_["hor"]["s"]))))
for w_ in (SWALL.get("walls") or []):
    f_ = w_["ftg"]; elements.append(dict(id="SWF-" + w_["id"], type="swall_footing", wall=w_["id"], x=list(f_["X"]), y=list(f_["Y"]), z=[f_.get("ztop", _zb_sw) - f_["t"], f_.get("ztop", _zb_sw)], piles=f_.get("piles"), pit=f_.get("pit", 0), rebar="DB%d @%.1f ซม. 2 ทาง" % (f_["db"], f_["s"])))
model["storeys"] = dict(expl=EXPL, col_top=COL_TOP, levz={str(k_): r3(v_) for k_, v_ in LEVZ.items()}, names={str(k_): v_ for k_, v_ in LEVNAME.items()}, n=NSTORY, h=STORY_H, z=[GEO["floor_top"] + sum(STORY_H[:j]) for j in range(NSTORY)], z_roof=GEO["z_roof"], h_above1=H_ABOVE1, upper_gs=UPPER_GS, s1_t=SLAB_SEC["S1"]["t"])
# lateral loads per kind (3D page "แรงด้านข้าง"): storey forces, the share put into each column node (3D frame, cases Ex Ey Wx Wy, unfactored ; gamma = largest load factor of the kind, E_FAC included)
_lz_ = [(LEVZ[j_ + 2] if EXPL else GEO["floor_top"] + sum(STORY_H[:j_ + 1])) for j_ in range(NSTORY)]
_lst_ = {}
if SEISR.get("on"):
    _st_ = SEISR.get("stories") or [dict(st=1, h=GEO["col_h"], F=SEISR["V"], V=SEISR["V"])]
    _lst_["E"] = [dict(st=s_["st"], z=r3(_lz_[i_] if NSTORY > 1 else GEO["z_roof"]), Fx=r3(s_["F"]), Fy=r3(s_["F"]), Vx=r3(s_["V"]), Vy=r3(s_["V"])) for i_, s_ in enumerate(_st_)]
if WINDR.get("on"):
    _st_ = WINDR.get("stories") or [dict(st=1, Vx=WINDR["dir"]["x"]["F"], Vy=WINDR["dir"]["y"]["F"])]
    _lst_["W"] = [dict(st=s_["st"], z=r3(_lz_[i_] if NSTORY > 1 else GEO["z_roof"]), Fx=r3(s_["Vx"] - (_st_[i_ + 1]["Vx"] if i_ + 1 < len(_st_) else 0.0)), Fy=r3(s_["Vy"] - (_st_[i_ + 1]["Vy"] if i_ + 1 < len(_st_) else 0.0)),
                       Vx=r3(s_["Vx"]), Vy=r3(s_["Vy"])) for i_, s_ in enumerate(_st_)]
_gam_ = {"E": max([abs(c_[2]) for c_ in CODE.get("E_combos", [])] or [1.0]), "W": max([abs(c_[2]) for c_ in CODE.get("W_combos", [])] or [1.0])}
model["lateral_forces"] = dict(drift={k_: [{q_: (round(float(v2_), 3) if isinstance(v2_, (int, float)) and not isinstance(v2_, bool) else v2_) for q_, v2_ in r_.items()} for r_ in (R_.get("drift_frame") or [])]
                                      for k_, R_ in (("E", SEISR), ("W", WINDR)) if R_.get("on") and R_.get("drift_frame")}, d3=bool(D3), dia=[{k_: (round(float(v_), 3) if isinstance(v_, (int, float)) else v_) for k_, v_ in d_.items()} for d_ in DIA3D], stories=_lst_, cases=LATF, gamma=_gam_, sw_full=bool(SWALL.get("full", True)) if SWALL.get("on") else False,
    walls={k_: {g_: [r3(v_[0]) for v_ in vv_] for g_, vv_ in d_.items()} for k_, d_ in SW_STV.items()},
    walls_des={k_: {g_: [r3(v_[1]) for v_ in vv_] for g_, vv_ in d_.items()} for k_, d_ in SW_STV.items()},
    legs=[dict(id=g_["id"], wall=g_["wall"], orient=g_["orient"], x=r3((g_["x1"] + g_["x2"]) / 2), y=r3((g_["y1"] + g_["y2"]) / 2)) for g_ in SW_LEGS],
    names={str(j_ + 2): (LEVNAME.get(j_ + 2) if EXPL else ("ชั้น %d" % (j_ + 2) if j_ + 1 < NSTORY else "หลังคา")) for j_ in range(NSTORY)})
model["frame_res"] = FRES          # 3D frame results per load case (page: ผลการวิเคราะห์ — Forces / Deformations / Reactions)
model["upper_items"] = {k_: [[a_, b_, wD_, wL_, s_] for (a_, b_, wD_, wL_, s_) in v_] for k_, v_ in UPPER_ITEMS.items()}
model["openings"] = [{k_: o_[k_] for k_ in ("id", "line", "a", "w", "h", "sill", "kind", "src") if k_ in o_} for o_ in OPENINGS]
model["roof_brace"] = {k_: v_ for k_, v_ in ROOF_BRACE.items()}
model["suggest"] = SUGGEST
model["ng_all"] = NG_ALL; model["ng_cat"] = NG_CAT
model["suggest_s"] = {k_: dict(name=v_["name"], spec=v_["spec"], old=v_["old"]) for k_, v_ in SUGGEST_S.items()}
model["frame3d"] = {k: v for k, v in FRAME3D.items()}
model["conns"] = [{k: v for k, v in c.items()} for c in CONNS]
model["curves"] = [dict(id=c["id"], level=c["level"], z=c["z"], p1=list(c["p1"]), p2=list(c["p2"]), x=c["x"], side=c["side"], b=c["b"], h=c["h"], wall=c["wall"],
                        slab=dict(c["slab"], chord=list(c["slab"]["chord"]) if c["slab"]["chord"] else None), R=c["g"]["R"], L=c["g"]["L"], area=c["g"]["area"], chord=c["g"]["chord"],
                        pts=[[r3(x_), r3(y_)] for x_, y_ in c["g"]["pts"]], ends=[list(e_) for e_ in c["ends"]], sw=c["sw"], wD=c["wD"], wL=c["wL"], unit=_ur(c["r"]),
                        des=dict({k: c["des"][k] for k in ("wu", "Mp", "Mn", "Vu", "Tu", "top", "bot", "nside", "sd", "s", "defl", "dlim", "ok")}, checks=[[t_, bool(o_)] for t_, o_ in c["des"]["checks"]],
                                 slab=dict({k: v for k, v in c["des"]["slab"].items() if k != "checks"}, checks=[[t_, bool(o_)] for t_, o_ in c["des"]["slab"]["checks"]]) if c["des"].get("slab") else None))
                   for c in CBEAMS]
json.dump(conv(model), open(P_DIR + "/out/Structural_Model_3D.json", "w"), ensure_ascii=False, indent=1)
print("edit_base added")

# ---------------------------------------------------------------- drawings in the office style of the user's sample DWG (dxf_style/style_ref.dxf)
try:
    from dxf_style.writer import build as _build_styled
    _p, _sh = _build_styled(dict(globals(), P_DIR=P_DIR, MEM=MEM))
    print("styled drawings:", os.path.basename(_p), len(_sh), "plan sheets")
except Exception as _e:
    import traceback; traceback.print_exc(); print("styled drawings: skipped (%s)" % _e)
