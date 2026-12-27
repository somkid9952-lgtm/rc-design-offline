# -*- coding: utf-8 -*-
"""Structural model, analysis and USD design for 1-storey RC house + steel hip roof.
Project: บ้านพักอาศัย ค.ส.ล. 1 ชั้น (แบบ เทส.pdf : แปลนโครงสร้างชั้น 1, แปลนโครงหลังคา, แปลนพื้นชั้น 1 +0.50)
Units: kg, m (design in kg-cm, ksc).  X = grid A..D (0..6.85) ; Y = grid 1..5 (0..12.00)"""
import os as _os_pd; P_DIR = _os_pd.environ.get("RC_PROJ_DIR") or _os_pd.path.dirname(_os_pd.path.abspath(__file__))   # project folder: env RC_PROJ_DIR or this script's folder
import math, json, pickle, itertools, os, re
from pile_catalog import PILE_CAT, PILE_DEFAULT, KIND_TH
import numpy as np

# ---------------------------------------------------------------- INPUTS
META = dict(project="", owner="", engineer="", license="", location="",
            doc="รายการคำนวณออกแบบโครงสร้าง", date="11 ธันวาคม 2569",
            source="1.pdf (แปลนโครงสร้างพื้นชั้น 1 มาตราส่วน 1:150)")
MAT = dict(fc=240.0, fy=4000.0, fys=2400.0, Es=2.04e6, gamma_c=2400.0,
           cover_ftg=5.0, cover=3.0, cover_slab=2.0, steel_Fy=2400.0, steel_E=2.04e6)
MAT["Ec"] = 15100 * math.sqrt(MAT["fc"])
LOAD = dict(wall_unit=180.0, wall_h=3.0, SDL=50.0, LL=200.0, LL_stair=300.0,
            roof_DL=50.0, roof_LL=50.0, qa=10.0, pile_Pa=30000.0, pile_b=0.26,
            stair_DL=400.0, slope_deg=25.0, overhang=0.60)
LOAD["wall10"] = LOAD["wall_unit"] * LOAD["wall_h"]          # 540 kg/m
LOAD["wall20"] = 2 * LOAD["wall10"]                          # 1080 kg/m
GEO = dict(col_h=3.0, floor_top=0.35, ftg_base=-1.00, ftg_t=0.50, soil_gamma=1800.0)
# ---------------------------------------------------------------- DESIGN PARAMETERS & CODE (set from the 3D page: edits.json "par")
_EF = P_DIR + "/edits.json"
PAR = (json.load(open(_EF)).get("par") or {}) if os.path.exists(_EF) else {}
for _k in ("fc", "fy", "fys", "cover", "cover_slab", "cover_ftg"):
    if _k in PAR: MAT[_k] = float(PAR[_k])
# project setup window on the 3D page: report header + column height
for _k, _v in (PAR.get("meta") or {}).items():
    if _k in ("project", "owner", "engineer", "license", "location") and isinstance(_v, str): META[_k] = _v.strip()
META["rpt_font"] = "std" if str(PAR.get("rpt_font") or "") == "std" else "mono"          # default: typewriter (Courier)
META["rpt_logo"] = "none" if str(PAR.get("rpt_logo") or "") == "none" else "stabix"           # header logo of the calculation report (fonts/stabix_logo_hdr.png)        # calculation report font: std (Arial + Noto Sans Thai) / mono (Courier, text-report look)
if "col_h" in PAR: GEO["col_h"] = float(PAR["col_h"])
if "ftg_base" in PAR: GEO["ftg_base"] = min(float(PAR["ftg_base"]), -0.6)       # footing base level (m, below floor 0.00) — e.g. from an imported .mgt model (column bases)
MAT["Ec"] = 15100 * math.sqrt(MAT["fc"])
LOAD.update(mu=0.40, pile_Ha=1000.0, pile_Ta=0.0)        # footings under lateral load: friction soil–base, lateral load / pile, tension (pull-out) / pile — defaults, unconfirmed
for _k in ("SDL", "LL", "roof_DL", "roof_LL", "wall_unit", "wall_h", "qa", "pile_Pa", "LL_stair", "mu", "pile_Ha", "pile_Ta"):
    if _k in PAR: LOAD[_k] = float(PAR[_k])
# wall groups (3D page "กลุ่มคานรับผนัง"): half-brick 10 cm and full-brick 20 cm walls each with own unit weight / height
LOAD["wall20_unit"] = float(PAR.get("wall20_unit", 2 * LOAD["wall_unit"])); LOAD["wall20_h"] = float(PAR.get("wall20_h", LOAD["wall_h"]))
LOAD["wall10"] = LOAD["wall_unit"] * LOAD["wall_h"]; LOAD["wall20"] = LOAD["wall20_unit"] * LOAD["wall20_h"]
LOAD["pile"] = PAR.get("pile", PILE_DEFAULT) if PAR.get("pile", PILE_DEFAULT) in PILE_CAT else PILE_DEFAULT      # project default pile (catalogue key)
LOAD["pile_L"] = float(PAR.get("pile_L", 12.0)); LOAD["pile_b"] = PILE_CAT[LOAD["pile"]]["D"]
ROOF_EDIT = (json.load(open(_EF)).get("roof") or {}) if os.path.exists(_EF) else {}
# model scope (project.json "scope", made by the importer from the sheets found; the model page can extend it: edits.scope)
_PJ0 = json.load(open(P_DIR + "/project.json"))
SCOPE = dict(_PJ0.get("scope") or {}); SCOPE.update((json.load(open(_EF)).get("scope") or {}) if os.path.exists(_EF) else {})
SCOPE_ROOF = bool(SCOPE.get("roof", True))         # False: drawing set has the floor-1 plan only -> foundation + ground beams + slabs + columns, no roof
_MULTI_LV = len(_PJ0.get("plan_levels") or []) > 1
if not SCOPE_ROOF and ROOF_EDIT.get("type") != "flat" and not (_MULTI_LV and ROOF_EDIT.get("regions")): ROOF_EDIT = {"type": "none"}   # a flat slab, or roof areas framed on the page (multi-level), are explicit decisions
if _MULTI_LV and ROOF_EDIT.get("regions") and ROOF_EDIT.get("type") not in ("none", "flat"): SCOPE_ROOF = True      # the steel roof over the framed areas is then designed like any steel roof
if _MULTI_LV and (ROOF_EDIT.get("type", "asdrawn") == "asdrawn" or not ROOF_EDIT.get("regions")) and ROOF_EDIT.get("type") != "flat":     # multi-level plans: the top level read from the plans is the roof (its beams / deck) ;
    ROOF_EDIT = {"type": "none"}                                    # no steel roof is generated over it (scope "roof" only says the roof is in the model)
ROOF_EDIT = dict({"type": "hip", "rdir": "x", "slope": 25, "ov": 0.6, "sp_r": 1, "sp_p": 1, "mrdir": "auto"}, **ROOF_EDIT) if ROOF_EDIT.get("type", "asdrawn") == "asdrawn" else ROOF_EDIT   # no roof plan: auto roof
ROOF_AUTO = ROOF_EDIT.get("type", "asdrawn") != "asdrawn"
FLAT_ON = ROOF_EDIT.get("type") == "flat"            # flat-slab roof (RC slab on the columns, no roof beams / steel roof)
FLAT_COLS = set(ROOF_EDIT.get("cols") or [])
ROOFING_TH = {"metal": "เมทัลชีท", "double": "กระเบื้องลอนคู่", "cpac": "กระเบื้องคอนกรีต (CPAC)", "flat": "กระเบื้องแผ่นเรียบ / ชิงเกิ้ล"}
if ROOF_AUTO:
    LOAD["slope_deg"] = float(ROOF_EDIT.get("slope", LOAD["slope_deg"])); LOAD["overhang"] = float(ROOF_EDIT.get("ov", LOAD["overhang"]))
CODES = {
    "EIT": dict(name="วสท. 011008 วิธีกำลัง (USD)", kD=1.4, kL=1.7, D_only=None, phi_b=0.90, phi_v=0.85, phi_c=0.70, phi_strain=False,
                E_combos=[(0.75 * 1.4, 0.75 * 1.7, 1.0, "0.75(1.4D + 1.7L) + 1.0E"), (0.9, 0.0, 1.0, "0.9D + 1.0E")],     # มยผ. 1301/1302-61 ข้อ 2.5.2 (ก) สมการ 2.5-1, 2.5-2 (E ระดับกำลัง)
                W_combos=[(0.75 * 1.4, 0.75 * 1.7, 0.75 * 1.7, "0.75(1.4D + 1.7L + 1.7W)"), (0.9, 0.0, 1.3, "0.9D + 1.3W")]),
    "ACI": dict(name="ACI 318-19 (SI → ksc)", kD=1.2, kL=1.6, D_only=1.4, phi_b=0.90, phi_v=0.75, phi_c=0.65, phi_strain=True,
                E_combos=[(1.2, 1.0, 1.0, "1.2D + 1.0L + 1.0E"), (0.9, 0.0, 1.0, "0.9D + 1.0E")],
                W_combos=[(1.2, 1.0, 1.0, "1.2D + 1.0L + 1.0W"), (0.9, 0.0, 1.0, "0.9D + 1.0W")]),
}
STD = PAR.get("std", "EIT") if PAR.get("std", "EIT") in CODES else "EIT"
CODE = CODES[STD]; KD, KL, D14 = CODE["kD"], CODE["kL"], CODE["D_only"]
PHI_B, PHI_V, PHI_C = CODE["phi_b"], CODE["phi_v"], CODE["phi_c"]
def fu(D, L):          # factored gravity combination (with 1.4D alone for ACI)
    v = KD * D + KL * L
    return max(v, D14 * D) if D14 else v
SEIS = dict(on=False, SDS=0.0, SD1=0.0, R=3.0, Ie=1.0); SEIS.update(PAR.get("seis") or {})
SMF_ON = bool(SEIS.get("on")) and round(float(SEIS.get("R", 3)) * 2) / 2 == 8.0      # special moment frame: ductile detailing (smf.py) + minimum flexural steel in the beam design
SEIS["on"] = bool(SEIS.get("on"))
import seis_th as _SZ                       # มยผ. 1301/1302-61 tables (district Ss/S1, Bangkok basin zones, design category, table 2.3-1)
SEIS["basin"] = False
if SEIS.get("mode") == "loc":               # from the building location: table 1.4-1 + site class, or the basin zone (table 1.4-5, 5 % damping)
    _k, _v = _SZ.site(SEIS.get("prov", ""), SEIS.get("amp", ""))
    if _k == "basin": SEIS["SDS"], SEIS["SD1"] = _SZ.BASIN_SA[_v]; SEIS["zone"] = _v; SEIS["basin"] = True
    elif _k == "table": SEIS["Ss"], SEIS["S1"] = _v; SEIS["SDS"], SEIS["SD1"] = _SZ.sd_from(_v[0], _v[1], SEIS.get("site", "D"))
elif SEIS.get("mode", "auto") == "auto" and float(SEIS.get("Ss") or 0) > 0:
    SEIS["SDS"], SEIS["SD1"] = _SZ.sd_from(float(SEIS["Ss"]), float(SEIS.get("S1") or 0), SEIS.get("site", "D"))
WIND = dict(on=False, prov="", group="1", V50=25.0, TF=1.0, useTF=True, Iw=1.0, terrain="B"); WIND.update(PAR.get("wind") or {}); WIND["on"] = bool(WIND.get("on"))
BLD_NAMES = dict(house="บ้านพักอาศัย", shophouse="ห้องแถว / ตึกแถว", apartment="อาคารชุด / หอพัก / โรงแรม", office="สำนักงาน / ธนาคาร", retail="อาคารพาณิชย์ / ตลาด / ห้างสรรพสินค้า",
                 school="สถานศึกษา", hospital="สถานพยาบาล", assembly="อาคารชุมนุมคน", factory="โรงงาน / คลังสินค้า", parking="อาคารจอดรถ")
BLD = PAR.get("bld", "house"); BLD_NAME = BLD_NAMES.get(BLD, BLD); IMPORTANCE = PAR.get("imp", "ปกติ")
DIAPH = bool(PAR.get("diaph", True))             # rigid story diaphragm (roof level): lateral load shared by stiffness + torsion about the centre of rigidity
def beta1(fc_): return 0.85 if fc_ <= 280 else max(0.65, 0.85 - 0.05 * (fc_ - 280) / 70.0)
# concrete shear strength of members WITHOUT minimum stirrups (slabs, footings, pile caps) — twins vc1J / vc2J in viewer_tpl.html
#   วสท./ACI 318-99 : one-way 0.53√fc' ; two-way min[1.06, 0.53(1 + 2/β), 0.27(αs·d/bo + 2)]√fc'
#   ACI 318-19      : one-way 22.5.5.1(c) 0.66·λs·ρw^⅓·√fc' (MPa) = 2.108·λs·ρw^⅓·√fc' (ksc) ≤ 0.42√fc' (MPa) = 1.341√fc' ; two-way × λs (22.6.5.2) ;
#                     λs = √(2/(1 + 0.004d)) ≤ 1, d in mm (22.5.5.1.3)
def lam_s(d_cm): return min(1.0, math.sqrt(2.0 / (1.0 + 0.04 * d_cm))) if STD == "ACI" else 1.0
def vc1(d_cm, rho): return min(2.108 * lam_s(d_cm) * max(rho, 1e-6) ** (1.0 / 3.0), 1.341) if STD == "ACI" else 0.53
def vc2(bo, d_cm, bc, hc, als=40.0):
    be = max(bc, hc) / max(min(bc, hc), 1e-9)
    return min(1.06, 0.53 * (1 + 2.0 / be), 0.27 * (als * d_cm / max(bo, 1e-9) + 2)) * lam_s(d_cm)

# ---------------------------------------------------------------- PROJECT GEOMETRY (project.json, made from the imported drawing)
PROJ = json.load(open(P_DIR + "/project.json"))
import planops as _PO                                  # 2D plan review edits (edits.json "plan"): levels, members, walls — applied to the imported geometry every Run
_EJ0 = json.load(open(_EF)) if os.path.exists(_EF) else {}
PLAN_LOG = _PO.apply(PROJ, _EJ0.get("plan"), walls=_EJ0.get("swalls"))     # walls: a beam end on a shear wall / lift core is a support (wallcut makes it one)
import wallcut as _WC                                  # shear walls / lift cores over columns, beams and slabs: cut / merged, beams bear on the walls
_swl_ = {w_["id"]: w_ for w_ in (PROJ.get("swalls") or [])}
for w_ in ((json.load(open(_EF)).get("swalls") if os.path.exists(_EF) else None) or []): _swl_[w_["id"]] = w_
PLAN_LOG += ["ผนังรับแรงเฉือน/แกนลิฟต์: " + t_ for t_ in _WC.apply(PROJ, list(_swl_.values()))]
WALL_SUPS = PROJ.get("wall_sups") or {}; SW_STV = {}       # wall legs: storey shear per lateral kind (E / W) — 3D page "แรงด้านข้าง"               # "WS:<wall>:<n>" → [x, y, wall] : beam supports on a wall
SW_GRAV = {}                                          # wall → [D, L] (kg) from the beams / slab edges bearing on it
GEO["floor_top"] = max([s_.get("top", GEO["floor_top"]) for s_ in PROJ.get("slabs", [])] or [GEO["floor_top"]])   # top of ground beams = highest slab top on the sheet
if (PROJ.get("levels") or {}).get("col_h") and "col_h" not in PAR: GEO["col_h"] = float(PROJ["levels"]["col_h"])     # option 2 import: column height read from the elevations / sections
# ---------------------------------------------------------------- STOREYS (6A: 1–4 storeys, upper floors = the ground-floor plan "typical floor")
#   storey 1: ground beams (F) → first suspended floor (or the roof when NSTORY = 1), height col_h ; storeys 2..N: story_h[i] ;
#   suspended floors 2..N carry the same beams / slabs / walls as the ground-beam level (their reactions = the F-line reactions) ; roof on storey N
NSTORY = max(1, min(4, int(PAR.get("nstory") or PROJ.get("nstory") or 1)))
_sh = PAR.get("story_h") or PROJ.get("story_h") or []
STORY_H = [GEO["col_h"]] + [float(_sh[i]) if i < len(_sh) and _sh[i] else 3.0 for i in range(NSTORY - 1)]
NSUSP = NSTORY - 1                                  # suspended (typical) floors above the ground-beam level
H_ABOVE1 = sum(STORY_H[1:])                         # column height above storey 1
# ---------------------------------------------------------------- EXPLICIT LEVELS (6D: one structural plan per floor, levels_import.py) — overrides 6A typical floors
#   PROJ "plan_levels" [{k, name, z}] (k = 1 ground beams … N + 1 top = RC roof deck), "upper" {k: {lines, slabs, cols}}, "col_top" {col: highest level it reaches}
PLEV = sorted(PROJ.get("plan_levels") or [], key=lambda q_: q_["k"])
EXPL = len(PLEV) >= 2 and bool(PROJ.get("upper"))
COL_TOP = {}
if EXPL:
    NSTORY = len(PLEV) - 1
    STORY_H = [round(PLEV[i + 1]["z"] - PLEV[i]["z"], 3) for i in range(NSTORY)]
    GEO["floor_top"] = float(PLEV[0]["z"]); GEO["col_h"] = STORY_H[0]; NSUSP = NSTORY - 1; H_ABOVE1 = sum(STORY_H[1:])
    COL_TOP = {c_: int(t_) for c_, t_ in (PROJ.get("col_top") or {}).items()}
LEVZ = {k_ + 1: GEO["floor_top"] + sum(STORY_H[:k_]) for k_ in range(NSTORY + 1)}       # level k → top of that floor (k = 1 ground beams)
LEVNAME = {q_["k"]: q_.get("name", "ระดับ %d" % q_["k"]) for q_ in PLEV}
def COLTOP(c): return COL_TOP.get(c, NSTORY + 1) if EXPL else NSTORY + 1
def HAB(c):                               # column height above storey 1 (to the highest level it reaches)
    return sum(STORY_H[1:max(1, COLTOP(c) - 1)]) if EXPL else H_ABOVE1
def LEV(l): return l.get("lev", 1)
def LVTXT(l, roof="คานหลังคา"):
    """beam level label for the report: ground beam / named level (6D) / mid-height / roof"""
    if l.get("level") == "floor":
        k_ = LEV(l)
        return ("คาน%s +%.2f" % (LEVNAME.get(k_, "ระดับ %d" % k_), LEVZ.get(k_, 0.0))) if (EXPL and k_ > 1) else "คานคอดิน"
    return ("คาน ค.ส.ล. ระดับ +%.2f" % l.get("z", 0)) if l.get("level") == "mid" else roof
GEO["z_roof"] = GEO["floor_top"] + sum(STORY_H)     # roof-beam seat (top of the last storey) — every roof / steel / wind height uses this
for _k, _v in (PROJ.get("meta") or {}).items():
    if _v and not (PAR.get("meta") or {}).get(_k): META[_k] = _v
_li = (PROJ.get("meta") or {}).get("levels_import") or {}
if _li.get("src") and not (PROJ.get("meta") or {}).get("source"):        # drawing imported from CAD levels → name it in the report
    _tt = [p_["title"] for p_ in _li.get("plans", []) if p_.get("used")]
    META["source"] = _li["src"] + (" (" + ", ".join(_tt) + ")" if _tt else "")
if not (PROJ.get("meta") or {}).get("date") and not (PAR.get("meta") or {}).get("date"):   # no date set → run date (Thai B.E.)
    import datetime as _dt_; _d_ = _dt_.date.today()
    META["date"] = "%d %s %d" % (_d_.day, ["มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน", "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม"][_d_.month - 1], _d_.year + 543)
X = {k: float(v) for k, v in ((PROJ.get("grids") or {}).get("X") or {}).items()}; Y = {k: float(v) for k, v in ((PROJ.get("grids") or {}).get("Y") or {}).items()}   # grid lines read from the drawing
GRID_AUTO = bool((PROJ.get("grids") or {}).get("auto")); COL_GRID = dict(PROJ.get("col_grid") or {}); SHEETS = list(PROJ.get("sheets") or [])
EXTRA_COLS = {c: tuple(v) for c, v in PROJ["cols"].items()}
NO_UPPER = set(PROJ.get("no_upper") or [])
if EXPL: NO_UPPER |= {c_ for c_ in PROJ["cols"] if COLTOP(c_) <= 1}              # reaches no level above the ground beams: pedestal only
COLS = list(PROJ["cols"])
def cxy(c):
    if c in EXTRA_COLS: return EXTRA_COLS[c]
    return X[c[0]], Y[c[1]]
XBC = XST = YST = 0.0
_xs = sorted(set(round(v[0], 2) for v in EXTRA_COLS.values())); _ys = sorted(set(round(v[1], 2) for v in EXTRA_COLS.values()))
COLD_GRID = {"x": _xs, "y": _ys}
BX = (min(min(l["a"], l["fixed"]) for l in PROJ["lines"]), max(max(l["b"], l["fixed"]) for l in PROJ["lines"]))
xa, xb, xc, xd = BX[0], BX[0], BX[1], BX[1]
_ys_all = [l["fixed"] for l in PROJ["lines"] if l["orient"] == "x"] + [v for l in PROJ["lines"] if l["orient"] == "y" for v in (l["a"], l["b"])]
y1, y2, y3, y4, y5 = min(_ys_all), min(_ys_all), max(_ys_all), max(_ys_all), max(_ys_all)

# ---------------------------------------------------------------- SLAB PANELS
t_plank = 0.10
SLAB_DL = 0.10 * 2400  # plank 5 cm + topping 5 cm, or cast slab 10 cm
_QDL = lambda s_: {k_: float(s_[k_]) for k_ in ("qD", "qL") if s_.get(k_) is not None}      # slab loads given by the import (.mgt floor loads): kg/m2, DL incl. self weight
_TOP1 = (lambda t_: max(set(t_), key=t_.count) if t_ else 0.0)([s_["top"] for s_ in PROJ["slabs"] if "top" in s_])      # a slab with no top (drawn on the plan page) = the level's usual slab top
SLABS = [dict(id=s_["id"], mark=s_["mark"], kind=s_["kind"], x=tuple(s_["x"]), y=tuple(s_["y"]), span=s_["span"], room=s_["room"], top=s_.get("top", _TOP1), **({"open": s_["open"]} if s_.get("open") else {}), **({"lift_roof": s_["lift_roof"]} if s_.get("lift_roof") else {}), **_QDL(s_)) for s_ in PROJ["slabs"]]

# ---------------------------------------------------------------- BEAM LINES
def L_(id_, lvl, orient, fixed, a, b, sups, marks, sec, mat="rc"):
    return dict(id=id_, level=lvl, orient=orient, fixed=fixed, a=a, b=b,
                sups=sups, marks=marks, b_=sec[0], h_=sec[1], mat=mat,
                D=[], L=[], PD=[], PL=[], wall=[], slabD=[], slabL=[])
LINES = []
F = "floor"; Rf = "roof"
SEC = {"B1": (0.20, 0.30), "B2": (0.20, 0.40), "B3": (0.20, 0.40), "B4": (0.20, 0.40),
       "B5": (0.20, 0.40), "B6": (0.20, 0.40), "BC": (0.15, 0.30)}
SEC.update({k: tuple(v) for k, v in (PROJ.get("sec") or {}).items()})
_AUTOF = P_DIR + "/auto_sec.json"           # depths raised automatically when the drawing gives no section schedule
AUTO_SEC = json.load(open(_AUTOF)) if os.path.exists(_AUTOF) else {}
# torsion found by the 3D frame (compatibility torsion at beam–beam / curved-beam joints) fed back into the beam design: span id -> |T| (kg-m) ;
#   written after the 3D frame check when it changes (RERUN), designed for Tu = min(T3D, φTcr) with Tcr = 4·Tth (ACI 318-19 22.7.3.2, redistribution)
_T3F = P_DIR + "/tor3d.json"
# multi-storey: beam end / span moments and shear of the 3D frame (gravity + lateral envelope over every storey) fed back into the beam design (RERUN until stable)
_M3F = P_DIR + "/mom3d.json"
# feedback files carry a signature of the inputs that produced them (storeys, storey heights, seismic set-up) and are ignored when it changes
# 3D frame member stiffness (setup › มาตรฐานการออกแบบ): "cracked" = ACI 318-19 6.6.3.1.1 (beams 0.35Ig, columns / walls 0.70Ig) ; "gross" = Ig (as an FE program without stiffness modifiers)
FRAME_IG = "gross" if str(PAR.get("frame_ig", "cracked")) == "gross" else "cracked"
KI_B, KI_C = (1.0, 1.0) if FRAME_IG == "gross" else (0.35, 0.70)
# analysis method (setup › มาตรฐานการออกแบบ › วิธีวิเคราะห์): "frame" = 3D frame + slab coefficients, slab loads to the beams by tributary areas (default) ;
#   "fem" = cast-in-place two-way slabs as plate elements (Kirchhoff ACM) in the 3D frame with the beams — slab loads go to the beams through the
#   plates' stiffness, beams designed from the 3D frame alone, slabs from the plate moments (Wood–Armer) ; 1-storey or explicit-level (6D) buildings
ANALYSIS = "fem" if str(PAR.get("analysis", "frame")) == "fem" else "frame"
FEM_ON = ANALYSIS == "fem"          # 1-storey, explicit levels (6D) and typical repeated floors (plates on every storey of the floor plan)
FB_SIG = json.dumps([NSTORY, STORY_H, PAR.get("seis") or {}, FRAME_IG] + ([ANALYSIS] if ANALYSIS != "frame" else []), sort_keys=True, ensure_ascii=False)
def _fb_load(f_):
    d_ = json.load(open(f_)) if os.path.exists(f_) else {}
    return (d_.get("data") or {}) if isinstance(d_, dict) and d_.get("sig") == FB_SIG else {}
MOM3D = _fb_load(_M3F)
_SFF = P_DIR + "/slabfem.json"; SLAB_FEM = _fb_load(_SFF) if ANALYSIS == "fem" else {}
_SWFF = P_DIR + "/swfem.json"; SW_FEM = _fb_load(_SWFF) if ANALYSIS == "fem" else {}            # FEM: slab load on each shear wall / lift core {wall: [D, L]} (plate reactions, all storeys)       # FEM slab design moments of the last frame run {slab: {Mps, Mns, Mpl, Mnl, …}}
# col_min: beam stubs past exterior columns (stub.json {line: {a|b: m}} = length past the column's outer face, written after the hook check → RERUN) —
#   a detailing item only: the hooked top bars run through the column into the stub ; not a beam span of the model (analysis / 3D page unchanged),
#   counted in the BOQ (QTO beam items "…-หัวคาน") and drawn on the CAD plans
COLMIN = bool(PAR.get("col_min"))
STUB = _fb_load(P_DIR + "/stub.json") if COLMIN else {}
STUB_INFO = []                     # every building (1-storey too): beam end moments of the 3D frame → beam design
TOR3D = json.load(open(_T3F)) if os.path.exists(_T3F) else {}
for _k, _v in AUTO_SEC.items():
    if _k not in (PROJ.get("sec") or {}): SEC[_k] = tuple(_v)
RSEC = (0.20, 0.40)                               # roof beams (no roof plan) -> regrouped RB1, RB2, ...
MIXED_MARKS = []
for l_ in PROJ["lines"]:
    _mk = list(l_["marks"])
    if len({tuple(SEC.get(m_, (0.20, 0.40))) for m_ in _mk}) > 1:      # one section per line (solver uses one EI): the deepest mark of the line for every span
        _g = max(_mk, key=lambda m_: (SEC.get(m_, (0.2, 0.4))[1], SEC.get(m_, (0.2, 0.4))[0])); MIXED_MARKS.append((l_["id"], "/".join(_mk), _g)); _mk = [_g] * len(_mk)
    LINES.append(L_(l_["id"], F, l_["orient"], l_["fixed"], l_["a"], l_["b"], [tuple(t) for t in l_["sups"]], _mk, SEC.get(_mk[0], (0.20, 0.40))))
if EXPL:                                   # floors 2 … N + 1 with their own plans: floor-type lines tagged with their level (lev) and height (z)
    for _k, _u in sorted((PROJ.get("upper") or {}).items(), key=lambda kv: int(kv[0])):
        for l_ in _u["lines"]:
            _mk = list(l_["marks"])
            if len({tuple(SEC.get(m_, (0.20, 0.40))) for m_ in _mk}) > 1:
                _g = max(_mk, key=lambda m_: (SEC.get(m_, (0.2, 0.4))[1], SEC.get(m_, (0.2, 0.4))[0])); MIXED_MARKS.append((l_["id"], "/".join(_mk), _g)); _mk = [_g] * len(_mk)
            _l = L_(l_["id"], F, l_["orient"], l_["fixed"], l_["a"], l_["b"], [tuple(t) for t in l_["sups"]], _mk, SEC.get(_mk[0], (0.20, 0.40)))
            _l["lev"] = int(_k); _l["z"] = LEVZ[int(_k)]; LINES.append(_l)
        for s_ in _u["slabs"]:
            SLABS.append(dict(id=s_["id"], mark=s_["mark"], kind=s_["kind"], x=tuple(s_["x"]), y=tuple(s_["y"]), span=s_["span"], room=s_["room"], top=s_.get("top", LEVZ[int(_k)]), lev=int(_k),
                              **({"qL": max(LOAD["roof_LL"], 100.0)} if int(_k) == NSTORY + 1 else {}), **({"open": s_["open"]} if s_.get("open") else {}), **({"lift_roof": s_["lift_roof"]} if s_.get("lift_roof") else {}), **_QDL(s_)))      # RC roof deck: LL ≥ 100 kg/m2 (กฎกระทรวง หลังคา ค.ส.ล.)
# roof beams on the column tops along every floor line carrying >= 2 columns (no roof framing plan supplied)
ROOF_LINE_OF = {}
_E0 = json.load(open(_EF)) if os.path.exists(_EF) else {}
_XCOL = set(_E0.get("delCols") or []) | set(_E0.get("delColTop") or [])      # deleted columns / columns cut at the floor: no roof beam on them
for l_ in PROJ["lines"]:
    cs_ = [tuple(t) for t in l_["sups"] if t[0] in EXTRA_COLS]          # roof beams on every column top ; a deleted column only removes the support (drop_support), never the beam
    if len(cs_) < 2 or (not SCOPE_ROOF and not FLAT_ON) or EXPL: continue
    if FLAT_ON and (not FLAT_COLS or all(t_[0] in FLAT_COLS for t_ in cs_)): continue          # under the flat slab: no roof beam
    rid = "R-" + l_["id"][2:]; ROOF_LINE_OF[l_["id"]] = rid
    LINES.append(L_(rid, Rf, l_["orient"], l_["fixed"], cs_[0][1], cs_[-1][1], cs_, ["RB"] * (len(cs_) - 1), RSEC))
ST = "steel"
LN = {l["id"]: l for l in LINES}
# ---------------------------------------------------------------- EDITS FROM 3D MODEL PAGE: members added by the user (optional)
EDITS = json.load(open(P_DIR + "/edits.json")) if os.path.exists(P_DIR + "/edits.json") else {"sec": {}, "del": {}, "user": []}
# แยกเบอร์ on the 3D page: span id → its own mark (the span keeps the line's section ; its reinforcement is designed / scheduled as that mark)
BMARK = {str(k_): str(v_) for k_, v_ in (EDITS.get("bmark") or {}).items() if v_}
ADD = EDITS.get("add") or {"cols": [], "beams": []}
ADD_LOG = ["แปลน 2 มิติ: " + t_ for t_ in PLAN_LOG]
if STUB: ADD_LOG.append("ออกแบบเสาให้เล็กที่สุด: ยื่นหัวคานเลยเสาด้านนอกเพื่อฝังขอเหล็กบน — " + ", ".join("%s %s %.2f ม." % (k_, "ต้นแนว" if e_ == "a" else "ปลายแนว", v_) for k_, d_ in sorted(STUB.items()) for e_, v_ in sorted(d_.items())))
for c in ADD.get("cols", []):
    EXTRA_COLS[c["id"]] = (float(c["x"]), float(c["y"])); COLS.append(c["id"])
    if not c.get("upper", True): NO_UPPER.add(c["id"])
    ADD_LOG.append("เพิ่มเสา %s ที่ X = %.2f, Y = %.2f ม.%s (หน้าตัดและฐานรากออกแบบใหม่อัตโนมัติ)" % (c["id"], c["x"], c["y"], "" if c.get("upper", True) else " (ตอม่อเท่านั้น)"))
ADDED_LINES = []
MID = "mid"                                       # beams at any other height on the columns (tie / lintel beams, beams on a column top of its own height): level "mid", top at z
for b in ADD.get("beams", []):
    roof = b["level"] == "roof"; mid_ = b["level"] == MID
    sec_ = ((b["bcm"] / 100, b["hcm"] / 100) if b.get("bcm") else RSEC) if roof else ((b["bcm"] / 100, b["hcm"] / 100) if b.get("bcm") else SEC.get(b["mark"], (0.20, 0.40)))
    if not roof and b["mark"] not in SEC: SEC[b["mark"]] = sec_
    sups_ = [(s_[0], float(s_[1])) for s_ in b["sups"]]
    l_ = L_(b["id"], Rf if roof else (MID if mid_ else F), b["orient"], float(b["fixed"]), float(b["a"]), float(b["b"]), sups_, [("RB" if roof else b["mark"])] * (len(sups_) - 1), sec_, "rc")
    if mid_: l_["z"] = float(b["z"])
    l_["added"] = True; LINES.append(l_); LN[b["id"]] = l_; ADDED_LINES.append(b["id"])
    ADD_LOG.append("เพิ่มคาน %s เบอร์ %s แนว %s = %.2f ม. ช่วง %.2f–%.2f ม. วางบน %s" % (b["id"], b["mark"], "Y" if b["orient"] == "x" else "X", b["fixed"], b["a"], b["b"], ", ".join(s_[0] for s_ in sups_)))
# existing beams passing over an added column are re-supported on it (span split) when the user asks for it
if EDITS.get("split_existing") or any(c.get("split") for c in ADD.get("cols", [])):      # global answer, or a column placed on a beam (Quick Action Cx)
    for c in ADD.get("cols", []):
        if not (EDITS.get("split_existing") or c.get("split")): continue
        cx_, cy_ = float(c["x"]), float(c["y"])
        for l_ in LINES:
            if l_.get("added") or (l_["level"] == Rf and not c.get("upper", True)) or (c.get("planted") and l_["level"] != Rf): continue   # a column on a beam: the beam carries it
            pos_, off_ = (cx_, cy_) if l_["orient"] == "x" else (cy_, cx_)
            if abs(off_ - l_["fixed"]) > 0.02 or not (l_["a"] + 0.05 < pos_ < l_["b"] - 0.05): continue
            if any(abs(p_ - pos_) < 0.05 for _n, p_ in l_["sups"]): continue
            i_ = sum(1 for _n, p_ in l_["sups"] if p_ < pos_)
            if i_ == 0 or i_ == len(l_["sups"]): continue           # only between existing supports
            l_["sups"].insert(i_, (c["id"], pos_)); l_["marks"].insert(i_ - 1, l_["marks"][i_ - 1])
            for k_ in [k_ for k_ in (EDITS.get("sec") or {}) if k_.rsplit("-", 1)[0] == l_["id"]]: EDITS["sec"].pop(k_)     # span ids change
            _r0 = next((x_ for x_ in PROJ["lines"] if x_["id"] == l_["id"]), None)
            if _r0 and (_r0.get("rel") or {}).get("pin"): _r0["rel"]["pin"] = [p_ + (1 if p_ >= i_ else 0) for p_ in _r0["rel"]["pin"]]
            ADD_LOG.append("คาน %s (%s) วางบนเสา %s ที่ %.2f ม. → แบ่งช่วงเดิมเป็น 2 ช่วง" % (l_["id"], l_["marks"][i_ - 1], c["id"], pos_))
# beam-type / deleted lines / deleted & added slabs from the 3D model page
BTYPE = {k: v for k, v in (EDITS.get("btype") or {}).items()}
DEL_LINES = [x for x in (EDITS.get("delLines") or []) if x in LN]
for lid in DEL_LINES:
    LINES.remove(LN[lid]); del LN[lid]
    ADD_LOG.append("ลบคานแนว %s ทั้งแนว (จากหน้าโมเดล 3D)" % lid)
for lid, t in BTYPE.items():
    if lid in LN: ADD_LOG.append("คาน %s กำหนดเป็น%s" % (lid, "คานรอง (ฝากบนคาน) — ปลายทุกช่วงเป็นจุดหมุน M = 0" if t == "secondary" else "คานหลัก (ต่อเนื่อง)"))
# Beam End Release (My only) + cantilever: REL[lid] = {"pin": support indices with moment released, "free": end support removed}
#   pin at an interior support -> hinge (M = 0) ; pin at a line end -> no end moment to the column
#   "secondary" beam = both line ends released, continuous over interior supports (no hinge there)
REL_IN = {l_["id"]: l_["rel"] for l_ in PROJ["lines"] + [m_ for u_ in (PROJ.get("upper") or {}).values() for m_ in u_["lines"]] if (l_.get("rel") or {}).get("free") or (l_.get("rel") or {}).get("pin")}   # cantilevers from the drawing
REL_IN.update(EDITS.get("rel") or {})
def rel_of(lid):
    l = LN[lid]; n = len(l["sups"]); r = REL_IN.get(lid) or {}
    pin = set(int(i) for i in r.get("pin", []) if 0 <= int(i) < n)
    if BTYPE.get(lid) == "secondary": pin |= {0, n - 1}
    free = set(int(i) for i in r.get("free", []) if int(i) in (0, n - 1)) | {i for i in (0, n - 1) if l["sups"][i][0] == "FREE"}   # a "FREE" support is always a cantilever tip
    return pin, free
for lid, r in REL_IN.items():
    if lid in LN:
        n = len(LN[lid]["sups"]); pin, free = rel_of(lid)
        if r.get("pin"): ADD_LOG.append("คาน %s ปลดโมเมนต์ (Beam End Release) ที่จุดรองรับ %s" % (lid, ", ".join(LN[lid]["sups"][i][0] for i in sorted(pin))))
        if free: ADD_LOG.append("คาน %s เป็นคานยื่น — ตัดจุดรองรับ %s ออก (ปลายอิสระ)" % (lid, ", ".join(LN[lid]["sups"][i][0] for i in sorted(free))))
# columns deleted on the 3D page: the beams continue over the removed support (spans merged) ; an end support -> overhang (cantilever end)
def drop_support(l_, c):
    """remove support c from line l_: interior → spans merged (deeper mark) ; end of ≥ 3 supports → overhang ;
    end of 2 supports → the end becomes a cantilever tip ("FREE") on the other support ; returns False when nothing real would remain"""
    ids = [s_[0] for s_ in l_["sups"]]; i_ = ids.index(c); n_ = len(ids)
    if n_ == 2:
        o_ = l_["sups"][1 - i_][0]
        if o_ == "FREE": return False
        l_["sups"][i_] = ("FREE", l_["sups"][i_][1]); REL_IN.pop(l_["id"], None); return True
    if 0 < i_ < n_ - 1:          # merged span keeps the deeper of the two marks
        m1, m2 = l_["marks"][i_ - 1], l_["marks"][i_]
        l_["marks"][i_ - 1] = m1 if SEC.get(m1, (0, 0))[1] >= SEC.get(m2, (0, 0))[1] else m2; l_["marks"].pop(i_)
    else:
        if [s_[0] for j_, s_ in enumerate(l_["sups"]) if j_ != i_ and s_[0] != "FREE"] == []: return False
        l_["marks"].pop(0 if i_ == 0 else -1)
    l_["sups"].pop(i_); REL_IN.pop(l_["id"], None)
    for k_ in [k_ for k_ in (EDITS.get("sec") or {}) if k_.rsplit("-", 1)[0] == l_["id"]]: EDITS["sec"].pop(k_)     # span ids change
    return True
def can_drop(l_, c):
    ids = [s_[0] for s_ in l_["sups"]]; i_ = ids.index(c)
    return any(s_[0] != "FREE" for j_, s_ in enumerate(l_["sups"]) if j_ != i_)
DEL_COLS = []; DEL_TOP = []; PLANTED = set()
PLANTED |= {c_ for c_ in (PROJ.get("planted_cols") or []) if c_ in PROJ["cols"]}      # 6D import: stub columns standing on a ground beam
PLANT_BASE = {c_: int(k_) for c_, k_ in (PROJ.get("col_base") or {}).items() if c_ in PROJ["cols"]}      # column standing on the beams of an upper level (Cx, plan op col+ base)
for kind_, lst_ in (("all", EDITS.get("delCols") or []), ("top", EDITS.get("delColTop") or []), ("base", EDITS.get("delColBase") or [])):
    for c in lst_:
        if c not in COLS: continue
        if kind_ == "base" and c in NO_UPPER: kind_ = "all"                       # pedestal-only column: removing the base removes it all
        users = [l_ for l_ in LINES if any(s_[0] == c for s_ in l_["sups"]) and (kind_ == "all" or (l_["level"] == (Rf if kind_ == "top" else F)))]
        bad = [l_["id"] for l_ in users if not can_drop(l_, c)]
        if bad: ADD_LOG.append("ลบ%s %s ไม่ได้: คาน %s ไม่มีจุดรองรับอื่นเหลือ — ลบคานนั้นก่อน" % ({"all": "เสา", "top": "เสาชั้น 1 ของ", "base": "ตอม่อ/ฐานรากของ"}[kind_], c, ", ".join(bad))); continue
        tips = []
        for l_ in users:
            n0_ = len(l_["sups"]); drop_support(l_, c)
            if len(l_["sups"]) == n0_: tips.append(l_["id"])
        if kind_ == "all": COLS.remove(c); NO_UPPER.discard(c); DEL_COLS.append(c)
        elif kind_ == "top": NO_UPPER.add(c); DEL_TOP.append(c)
        else: PLANTED.add(c)
        ADD_LOG.append({"all": "ลบเสา %s (เสา ตอม่อ และฐานราก)", "top": "ลบเสาชั้น 1 ของ %s (เหลือตอม่อ + ฐานราก รับคานคอดิน)", "base": "ลบตอม่อและฐานรากของ %s — เสาชั้น 1 ตั้งบนคานคอดิน (น้ำหนักลงคานเป็นแรงจุด)"}[kind_] % c
                       + (" — คาน %s วิ่งผ่านตำแหน่งเดิม" % ", ".join(l_["id"] for l_ in users) if users else "") + (" ; %s เป็นคานยื่น" % ", ".join(tips) if tips else ""))
for c in ADD.get("cols", []):                     # columns placed on a beam (Quick Action Cx): no pedestal / footing, the ground beam carries them
    if c.get("planted") and c["id"] in COLS: PLANTED.add(c["id"]); ADD_LOG.append("เสา %s ตั้งบนคานคอดิน (ไม่มีตอม่อ/ฐานราก) — น้ำหนักเสาลงคานเป็นแรงจุด" % c["id"])
# column height per column (Quick Action "ความสูงเสา" → edits.colh {col: h}) ; a column carrying RC/steel roof beams keeps the roof-beam level
COLH = {}
for _c, _h in (EDITS.get("colh") or {}).items():
    if _c not in COLS or _c in NO_UPPER: continue
    _rl = [l_["id"] for l_ in LINES if l_["level"] == Rf and any(s_[0] == _c for s_ in l_["sups"])]
    if _rl and abs(float(_h) - GEO["col_h"]) > 1e-6: ADD_LOG.append("ความสูงเสา %s ไม่เปลี่ยน: มีคานหลังคา %s วางบนเสา (ใช้ ‘ทุกต้น’ เพื่อย้ายระดับคานหลังคา)" % (_c, ", ".join(_rl))); continue
    COLH[_c] = float(_h); ADD_LOG.append("เสา %s สูง %.2f ม. (กำหนดรายต้น ; ความสูงเสาทั่วไป %.2f ม.)" % (_c, COLH[_c], GEO["col_h"]))
if EXPL:                                          # a column standing on an upper-level beam (Cx): its own height = its base level → its top level
    for _c, _k in PLANT_BASE.items():
        if _c in COLS and _c not in COLH: COLH[_c] = round(LEVZ[COLTOP(_c)] - LEVZ[_k], 3); ADD_LOG.append("เสา %s ตั้งบนคานระดับ %d (+%.2f) ถึงระดับ %d — สูง %.2f ม. ไม่มีตอม่อ/ฐานราก ; น้ำหนักเสาและที่เสารับลงคานระดับ %d" % (_c, _k, LEVZ[_k], COLTOP(_c), COLH[_c], _k))
DEL_SLABS = set(EDITS.get("delSlabs") or [])
if DEL_SLABS:
    SLABS[:] = [z for z in SLABS if z["id"] not in DEL_SLABS]
    ADD_LOG.append("ลบพื้น %s (จากหน้าโมเดล 3D)" % ", ".join(sorted(DEL_SLABS)))
for z in (ADD.get("slabs") or []):
    SLABS.append(dict(id=z["id"], mark={"plank": "PS", "twoway": "S1", "ground": "GS"}[z["kind"]], kind=z["kind"], x=tuple(z["x"]), y=tuple(z["y"]),
                      span=z.get("span", "x") if z["kind"] == "plank" else ("2" if z["kind"] == "twoway" else "-"), room=z.get("room") or "พื้นที่เพิ่ม",
                      top=0.05 if z["kind"] == "ground" else GEO["floor_top"], qD=float(z["DL"]), qL=float(z["LL"]), added=True))
    ADD_LOG.append("เพิ่มพื้น %s (%s) X %.2f–%.2f, Y %.2f–%.2f ม. DL %.0f / LL %.0f กก./ตร.ม." % (z["id"], z["kind"], z["x"][0], z["x"][1], z["y"][0], z["y"][1], z["DL"], z["LL"]))
# slab section overrides from the 3D page (edits.json "slab" = {S1|GS: {t (m), s (m)}}) ; bars stay RB9 (SR24)
SLAB_SEC = {"S1": dict(t=0.10, db=9, s=0.20), "GS": dict(t=0.10, db=9, s=0.20)}
for _mk, _v in (EDITS.get("slab") or {}).items():
    if _mk in SLAB_SEC:
        SLAB_SEC[_mk].update({k: float(_v[k]) for k in ("t", "s") if k in _v})
        ADD_LOG.append("พื้น %s: หนา %.2f ม. เหล็ก RB9@%.3f ม. (แก้จากหน้าโมเดล 3D)" % (_mk, SLAB_SEC[_mk]["t"], SLAB_SEC[_mk]["s"]))
for z in SLABS:
    if z["kind"] == "twoway" and "qD" not in z and abs(SLAB_SEC["S1"]["t"] - 0.10) > 1e-9: z["qD"] = SLAB_SEC["S1"]["t"] * 2400 + LOAD["SDL"]
def slab_rebar_txt(mk):
    v = SLAB_SEC[mk]
    return ("RB9@%.2f ม. ทั้งสองทาง (ล่าง) + RB9@%.2f ม. เสริมบนขอบ L/4" % (v["s"], v["s"])) if mk == "S1" else ("RB9@%.2f ม. ทั้งสองทาง" % v["s"])
STEEL_SEC = {}                # no steel roof beams in this project (RC roof beams RB)

def find_line(level, orient, fixed, lo, hi, lev=1, z=None):
    for l in LINES:
        if l["level"] == level and LEV(l) == lev and l["orient"] == orient and abs(l["fixed"] - fixed) < 1e-6 \
                and l["a"] - 1e-6 <= lo and hi <= l["b"] + 1e-6 and (z is None or abs(l.get("z", 0.0) - z) < 1e-3):
            return l
    raise ValueError((level, orient, fixed, lo, hi))

# ---------------------------------------------------------------- FIRE RESISTANCE (par.fire_h hours, 0 = none) → minimum covers (fire.py, ACI 216.1-14)
import fire as _FIRE
FIRE_H = float(PAR.get("fire_h", 0) or 0)
FIRE = _FIRE.req(FIRE_H, [l_["b_"] * 100 for l_ in LINES if l_["mat"] != "steel"])
COVER_USER = dict(cover=MAT["cover"], cover_slab=MAT["cover_slab"])
if FIRE.get("on"):
    MAT["cover"] = max(MAT["cover"], round(FIRE["cover"], 2)); MAT["cover_slab"] = max(MAT["cover_slab"], round(FIRE["slab"], 2))
    ADD_LOG.append("อัตราทนไฟ %g ชม. (ACI 216.1-14): ระยะหุ้มคาน/เสา %.1f ซม., พื้น %.1f ซม., เสาด้านแคบ ≥ %.1f ซม." % (FIRE["h"], MAT["cover"], MAT["cover_slab"], FIRE["col_min"]))
# ---------------------------------------------------------------- LOADS
def box(B, H, t):
    A = B * H - (B - 2 * t) * (H - 2 * t)
    Ix = (B * H ** 3 - (B - 2 * t) * (H - 2 * t) ** 3) / 12
    Iy = (H * B ** 3 - (H - 2 * t) * (B - 2 * t) ** 3) / 12
    return dict(A=A, Ix=Ix, Iy=Iy, Sx=Ix / (H / 2), Sy=Iy / (B / 2), w=A * 0.785, rx=math.sqrt(Ix / A), ry=math.sqrt(Iy / A), Aw=2 * t * H,
                rmin=min(math.sqrt(Ix / A), math.sqrt(Iy / A)))

# ---- steel sections set on the 3D page (edits.json "steel" = {kind: {type, H, B, C, t, tf (mm), orient, rot, flip}})
#      box □ (STKR), C = lipped channel (C-purlin), H = H/I beam, L = angle, pipe = round tube ; properties from thin rectangles
class Sec(tuple):
    """(B, H, t) in cm like the box tuples (so old code keeps working) + .spec (mm)"""
    def __new__(cls, spec):
        sp = dict(spec); o = tuple.__new__(cls, (float(sp.get("B", sp.get("H", 50))) / 10, float(sp.get("H", 50)) / 10, float(sp.get("t", 2.3)) / 10)); o.spec = sp; return o
    def __reduce__(self): return (tuple, (tuple(self),))       # data.pkl readers see a plain (B, H, t) tuple
def _rects(sp):
    H, B, t = float(sp.get("H", 100)) / 10, float(sp.get("B", 50)) / 10, float(sp.get("t", 2.3)) / 10
    C = float(sp.get("C", 20)) / 10; tf = float(sp.get("tf", sp.get("t", 2.3))) / 10; ty = sp.get("type", "box")
    if ty == "C": return [(0, 0, t, H), (t, H - t, B - t, t), (t, 0, B - t, t), (B - t, H - C, t, C - t), (B - t, t, t, C - t)]
    if ty in ("H", "I"): return [(0, 0, B, tf), (0, H - tf, B, tf), ((B - t) / 2, tf, t, H - 2 * tf)]
    if ty == "U": return [(0, 0, t, H), (t, 0, B - t, tf), (t, H - tf, B - t, tf)]          # hot-rolled channel [
    if ty == "L": return [(0, 0, B, t), (0, t, t, H - t)]
    return [(0, 0, B, t), (0, H - t, B, t), (0, t, t, H - 2 * t), (B - t, t, t, H - 2 * t)]
def sprops(sec):
    if not isinstance(sec, Sec): return box(*sec)
    sp = sec.spec; ty = sp.get("type", "box")
    if ty == "pipe":
        D, t = float(sp.get("H", 60.5)) / 10, float(sp.get("t", 2.3)) / 10; d = D - 2 * t
        A = math.pi * (D ** 2 - d ** 2) / 4; I = math.pi * (D ** 4 - d ** 4) / 64; r = math.sqrt(I / A)
        return dict(A=A, Ix=I, Iy=I, Sx=I / (D / 2), Sy=I / (D / 2), w=A * 0.785, rx=r, ry=r, rmin=r, Aw=A / 2, H=D, B=D)
    R = _rects(sp); A = sum(w * h for x, y, w, h in R)
    xc = sum(w * h * (x + w / 2) for x, y, w, h in R) / A; yc = sum(w * h * (y + h / 2) for x, y, w, h in R) / A
    Ix = sum(w * h ** 3 / 12 + w * h * (y + h / 2 - yc) ** 2 for x, y, w, h in R)
    Iy = sum(h * w ** 3 / 12 + w * h * (x + w / 2 - xc) ** 2 for x, y, w, h in R)
    Ixy = sum(w * h * (x + w / 2 - xc) * (y + h / 2 - yc) for x, y, w, h in R)
    Imin = (Ix + Iy) / 2 - math.sqrt(((Ix - Iy) / 2) ** 2 + Ixy ** 2)
    H = float(sp.get("H", 100)) / 10; B = float(sp.get("B", 50)) / 10; t = float(sp.get("t", 2.3)) / 10
    Aw = {"box": 2 * t * H, "C": t * H, "H": t * H, "I": t * H, "U": t * H, "L": t * H}.get(sp.get("type", "box"), t * H)
    p = dict(A=A, Ix=Ix, Iy=Iy, Sx=Ix / max(yc, H - yc), Sy=Iy / max(xc, B - xc), w=A * 0.785, rx=math.sqrt(Ix / A), ry=math.sqrt(Iy / A),
             rmin=math.sqrt(max(Imin, 1e-9) / A), Aw=Aw, xc=xc, yc=yc, H=H, B=B)
    if int(sp.get("rot", 0)) == 90:                    # section turned 90°: bending about the weak axis
        p.update(Ix=p["Iy"], Iy=p["Ix"], Sx=p["Sy"], Sy=p["Sx"], rx=p["ry"], ry=p["rx"], Aw=Aw if sp.get("type") == "box" else 2 * t * B * (0.5 if sp.get("type") in ("C", "L") else 1))
    return p
STEEL_EDIT = (EDITS_ := (json.load(open(_EF)) if os.path.exists(_EF) else {})).get("steel") or {}
# roof beams chosen as structural steel on the 3D page (edits.json "rbmat" = {line: {mat: "steel"|"rc", spec}})
RBMAT = {}
for _lid, _v in (EDITS.get("rbmat") or {}).items():
    if _lid not in LN or (_v or {}).get("mat") != "steel": continue      # any level: roof (on the column tops), ground beam or custom level
    _sec = Sec(_v.get("spec") or dict(type="H", H=150, B=75, t=5, tf=7)); _key = json.dumps(_sec.spec, sort_keys=True)
    _mk = next((k for k, s_ in STEEL_SEC.items() if json.dumps(s_.spec, sort_keys=True) == _key), None) or "SB%d" % (len(STEEL_SEC) + 1)
    STEEL_SEC[_mk] = _sec; _l = LN[_lid]; _l["mat"] = ST; _l["marks"] = [_mk] * (len(_l["sups"]) - 1); _l["b_"], _l["h_"] = _sec[0] / 100, _sec[1] / 100
    for _k, _sp in ((_v.get("spans") or {}).items()):          # per-span steel section (3D page: เฉพาะช่วงนี้)
        _ki = int(_k) - 1
        if not (0 <= _ki < len(_l["marks"])): continue
        _s2 = Sec(_sp); _k2 = json.dumps(_s2.spec, sort_keys=True)
        _m2 = next((k for k, s_ in STEEL_SEC.items() if json.dumps(s_.spec, sort_keys=True) == _k2), None) or "SB%d" % (len(STEEL_SEC) + 1)
        STEEL_SEC[_m2] = _s2; _l["marks"][_ki] = _m2; ADD_LOG.append("คานหลังคา %s-%d ใช้หน้าตัดเหล็ก %s (%s) เฉพาะช่วงนี้" % (_lid, _ki + 1, _m2, secname(_s2) if "secname" in globals() else _s2.spec.get("type", "")))
    RBMAT[_lid] = _mk; ADD_LOG.append(("คานหลังคา %s เปลี่ยนเป็นเหล็กรูปพรรณ %s (%s) วางบนหัวเสา" if _l["level"] == Rf else "คาน %s เป็นเหล็กรูปพรรณ %s (%s) ยึดข้างเสา หลังคานที่ระดับคาน") % (_lid, _mk, _sec.spec.get("type", "H")))
def span_ext(l, k):
    """extent of span k (0-based) of line l ; the end spans take the overhangs"""
    sx = [s_[1] for s_ in l["sups"]]; a_, b_ = sx[k], sx[k + 1]
    if k == 0: a_ = min(a_, l["a"])
    if k == len(sx) - 2: b_ = max(b_, l["b"])
    return a_, b_
for l in LINES:
    sw = (sprops(STEEL_SEC[l["marks"][0]])["w"]) if l["mat"] == ST else l["b_"] * l["h_"] * MAT["gamma_c"]
    l["sw"] = sw
    if l["mat"] == ST and len(set(l["marks"])) > 1:                 # steel spans of different sections: own self-weight per span
        for k_ in range(len(l["marks"])): l["D"].append(span_ext(l, k_) + (sprops(STEEL_SEC[l["marks"][k_]])["w"], "SW"))
    else: l["D"].append((l["a"], l["b"], sw, "SW"))
def span_EIrel(l, x):
    """flexural stiffness of the span at x relative to the line reference (RC 0.5·Ig of the line section / steel Ix of the first span) —
    spans edited on the 3D page (b×h, steel section) keep their own stiffness, as in the page's solver"""
    sx = [s_[1] for s_ in l["sups"]]; k = 0
    while k < len(sx) - 2 and x > sx[k + 1]: k += 1
    if l["mat"] == ST: return sprops(STEEL_SEC[l["marks"][k]])["Ix"] / sprops(STEEL_SEC[l["marks"][0]])["Ix"]
    v = (EDITS.get("sec") or {}).get("%s-%d" % (l["id"], k + 1))
    if not v: return 1.0
    return (float(v["b"]) * float(v["h"]) ** 3) / ((l["b_"] * 100) * (l["h_"] * 100) ** 3)

# walls (from the architectural plan, brick 10 cm 180 kg/m2, h = 3.0 m) ; no 20 cm wall found on the plan
W10, W20 = LOAD["wall10"], LOAD["wall20"]
WALLS = []        # no architectural plan: half-brick walls assumed on every ground girder between its end columns (perimeter + party walls)
for l_ in PROJ["lines"]:
    cs_ = [t for t in l_["sups"] if t[0] in EXTRA_COLS]
    if len(cs_) >= 2: WALLS.append((l_["id"], cs_[0][1], cs_[-1][1], W10, "10", "ผนังก่ออิฐครึ่งแผ่น (สมมติ) แนว %s" % l_["id"]))
def WALL_CAP(lid):
    """6D: highest wall that fits on a beam line = storey height above its level − beam depth (roof deck: 1.0 m parapet) ; other projects: no cap"""
    if not EXPL or lid not in LN or LN[lid]["level"] != F: return 1e9
    k_ = LEV(LN[lid])
    return round(max((STORY_H[k_ - 1] - LN[lid]["h_"]) if k_ <= NSTORY else 1.0, 0.3), 3)
def WALL_H(lid, t): return min(LOAD["wall20_h"] if str(t) == "20" else LOAD["wall_h"], WALL_CAP(lid))
if PROJ.get("walls_src") in ("arch", "plan"): WALLS = []          # walls read from the architectural plans (or set in the 2D plan review): no assumed walls
for w_ in (PROJ.get("walls") or []):
    w_ = list(w_)
    if w_[0] in LN and w_[3] in (None, "auto"): w_[3] = (LOAD["wall20_unit"] if str(w_[4]) == "20" else LOAD["wall_unit"]) * WALL_H(w_[0], w_[4])     # weight from the wall height that fits
    WALLS.append(tuple(w_))
WALLS = [w_ for w_ in WALLS if w_[0] in LN]
for lid, a, b, w, t, desc in WALLS:
    LN[lid]["D"].append((a, b, w, "WALL" + t))
    LN[lid]["wall"].append((a, b, w, t))

# ---------------------------------------------------------------- SWIMMING POOLS on a floor (pool.py, ACI 350 / 350.3)
#   PROJ / edits "pools": [{id, lev, x [x1, x2], y [y1, y2] (wall centrelines, snapped to the beams ≤ 0.60 m), Hw, fb, tw, tb, sunk, fc, joint, bars, tw_fix, tb_fix}]
#   slabs of the footprint → pool-base cells (between the beams that cross it ; qD = base + finishes + water, designed by pool.py, not as S1) ;
#   wall weight → line loads on the beams under the walls ; the water mass reaches the seismic weight of that level through the slab loads
import pool as _PL
_plin = {}
for p_ in (PROJ.get("pools") or []) + (EDITS.get("pools") or []): _plin[p_["id"]] = dict(_plin.get(p_["id"], {}), **p_)
POOLS_IN = [p_ for p_ in _plin.values() if not p_.get("deleted")]
POOLS = []
def _pl_beams(lev_, o_, f_, lo_, hi_, tol=0.60):
    """beam lines of level lev_ along o_ near the axis f_ that cover lo_..hi_ : (snapped axis, [(line, a, b)], covered fraction)"""
    best = None
    for l in LINES:
        if l["level"] != F or LEV(l) != lev_ or l["orient"] != o_ or abs(l["fixed"] - f_) > tol or l["mat"] == ST: continue
        ov = min(hi_, l["b"]) - max(lo_, l["a"])
        if ov <= 1e-6: continue
        if best is None or abs(l["fixed"] - f_) < abs(best - f_) - 1e-6: best = l["fixed"]
    if best is None: return None, [], 0.0
    P_ = [(l, max(lo_, l["a"]), min(hi_, l["b"])) for l in LINES if l["level"] == F and LEV(l) == lev_ and l["orient"] == o_ and abs(l["fixed"] - best) < 1e-6 and l["mat"] != ST
          and min(hi_, l["b"]) - max(lo_, l["a"]) > 1e-6]
    return best, P_, sum(b_ - a_ for _l, a_, b_ in P_) / max(hi_ - lo_, 1e-9)
_ZTOP_ = (LEVZ[NSTORY + 1] if EXPL else GEO["z_roof"]) - GEO["floor_top"]
_POOL_TQ = []                      # (line, a, b, torque kg-m/m, src): wall base moment of a sunk pool on its PB beams → TORQ (below)
for p_ in POOLS_IN:
    lev_ = int(p_.get("lev") or 1) if EXPL else 1
    x1_, x2_ = sorted(float(v_) for v_ in p_["x"]); y1_, y2_ = sorted(float(v_) for v_ in p_["y"])
    note_ = []; ok_ = True
    ax_l, Pl_, cl_ = _pl_beams(lev_, "y", x1_, y1_, y2_); ax_r, Pr_, cr_ = _pl_beams(lev_, "y", x2_, y1_, y2_)
    ax_b, Pb_, cb_ = _pl_beams(lev_, "x", y1_, x1_, x2_); ax_t, Pt_, ct_ = _pl_beams(lev_, "x", y2_, x1_, x2_)
    _rimL = {sd_: [q_[0]["id"] for q_ in P__] for sd_, ax__, P__, c__, f__ in (("W", ax_l, Pl_, cl_, x1_), ("E", ax_r, Pr_, cr_, x2_), ("S", ax_b, Pb_, cb_, y1_), ("N", ax_t, Pt_, ct_, y2_))
             if p_.get("sunk") and str(p_.get("top") or "auto") != "free" and P__ and c__ >= 0.98
             and not (sd_ in (p_.get("rim_del") or []) and str(p_.get("mid") or "") == "auto")}       # a rim beam removed over the wall (rim_del) no longer holds the top      # sunk pool: rim = floor level ; a floor beam along the whole wall holds its top edge
    _auto = bool(p_.get("sunk")) and str(p_.get("mid") or "") == "auto"       # sunk pool on its own beams: the walls stand on the PB beams, a floor beam on the rim is not needed
    if _auto and None in (ax_l, ax_r, ax_b, ax_t):
        for nm_, a_ in (("ซ้าย", ax_l), ("ขวา", ax_r), ("ล่าง", ax_b), ("บน", ax_t)):
            if a_ is None: note_.append("ผนังสระด้าน%s ไม่มีคานระดับพื้น — ผนังวางบนคานรับสระ" % nm_)
        ax_l, ax_r, ax_b, ax_t = (x1_ if ax_l is None else ax_l), (x2_ if ax_r is None else ax_r), (y1_ if ax_b is None else ax_b), (y2_ if ax_t is None else ax_t)
        cl_, cr_, cb_, ct_ = (1.0 if not Pl_ else cl_), (1.0 if not Pr_ else cr_), (1.0 if not Pb_ else cb_), (1.0 if not Pt_ else ct_)
    if None in (ax_l, ax_r, ax_b, ax_t):
        ok_ = False; note_.append("ขอบสระไม่มีคานรองรับ (ต้องวางผนังสระบนคานทั้ง 4 ด้าน)")
    else:
        if (ax_l, ax_r, ax_b, ax_t) != (x1_, x2_, y1_, y2_): note_.append("ปรับแนวผนังสระให้ตรงคาน X %.2f–%.2f, Y %.2f–%.2f ม." % (ax_l, ax_r, ax_b, ax_t))
        x1_, x2_, y1_, y2_ = ax_l, ax_r, ax_b, ax_t
        for nm_, c_ in (("ซ้าย", cl_), ("ขวา", cr_), ("ล่าง", cb_), ("บน", ct_)):
            if c_ < 0.98 and not _auto: ok_ = False; note_.append("ผนังสระด้าน%s มีคานรองรับ %.0f%% ของความยาว" % (nm_, c_ * 100))
    fc_p = float(p_.get("fc") or max(MAT["fc"], 280.0)); Ec_p = 15100 * math.sqrt(fc_p)
    zl_ = ((LEVZ[lev_] if EXPL else GEO["floor_top"]) - GEO["floor_top"]) / max(_ZTOP_, 1e-9)
    spec_ = dict(p_, rim={k_: True for k_ in _rimL}, Lx=x2_ - x1_, Ly=y2_ - y1_, Hw=float(p_.get("Hw", 1.4)), fb=float(p_.get("fb", 0.30)), tw=float(p_.get("tw", 0.25)), tb=float(p_.get("tb", 0.25)))
    r_ = _PL.design(spec_, fc_p, MAT["fy"], Ec_p, seis=(dict(SDS=SEIS["SDS"], SD1=SEIS["SD1"], Ie=SEIS["Ie"]) if SEIS.get("on") else None), z_rel=zl_, cover=5.0, auto=True)
    r_.update(lev=lev_, x=(x1_, x2_), y=(y1_, y2_), fc=fc_p, z=(LEVZ[lev_] if EXPL else GEO["floor_top"]), notes=note_, placed=ok_, cells=[], replaced=[], rim_lines=_rimL, top=str(p_.get("top") or "auto"))
    for k_ in ("x", "y"):
        if r_["W"][k_]["top"] == "ss": note_.append("ผนัง %s: ขอบบนยึดกับคาน %s (ขอบบนเป็นจุดหมุน) — โมเมนต์โคนผนังลดลง" % (k_.upper(), ", ".join(sorted({i_ for q_ in (("S", "N") if k_ == "x" else ("W", "E")) for i_ in _rimL.get(q_, [])}))))
        for q_, R__ in r_["W"][k_].get("Rt_side", {}).items(): note_.append("ขอบบนผนังด้าน %s: แรงดันน้ำส่วนบน %.0f กก./ม. (ใช้งาน) เป็นแรงราบเข้าคาน %s" % (q_, R__, ", ".join(_rimL.get(q_, []))))
    if not ok_:
        r_["ok"] = False; r_["checks"] = [("วางสระบนคาน: " + " ; ".join(note_), False)] + r_["checks"]
    else:
        # beams across the pool (they split the base into cells) ; sunk pool: such a beam would sit in the water → "drop" (lowered under the base,
        #   still splits the base) or "cut" (its spans inside the pool deleted → one base panel) ; columns inside the footprint ; clear height below
        _mid = [l for l in LINES if l["level"] == F and LEV(l) == lev_ and l["mat"] != ST and (
                (l["orient"] == "y" and x1_ + 0.05 < l["fixed"] < x2_ - 0.05 and l["a"] <= y1_ + 1e-6 and l["b"] >= y2_ - 1e-6) or
                (l["orient"] == "x" and y1_ + 0.05 < l["fixed"] < y2_ - 0.05 and l["a"] <= x1_ + 1e-6 and l["b"] >= x2_ - 1e-6))]
        mode_ = str(p_.get("mid") or "drop") if r_["sunk"] else "keep"
        r_.update(mid=mode_, mid_spans=[], drop_h=0.0, cols_in=[], low_lines=[])
        if r_["sunk"] and _mid and mode_ != "auto":
            for l in _mid:
                lo_, hi_ = (y1_, y2_) if l["orient"] == "y" else (x1_, x2_)
                for k_ in range(len(l["sups"]) - 1):
                    a_, b_ = l["sups"][k_][1], l["sups"][k_ + 1][1]
                    if a_ >= lo_ - 0.05 and b_ <= hi_ + 0.05: r_["mid_spans"].append("%s-%d" % (l["id"], k_ + 1))
            if mode_ in ("cut", "auto"):
                EDITS.setdefault("delSpans", []); EDITS["delSpans"] = list(EDITS["delSpans"]) + [q_ for q_ in r_["mid_spans"] if q_ not in EDITS["delSpans"]]
                note_.append(("สระจม: ตัดคาน %s ที่พาดกลางสระออก — พื้นสระเป็นแผ่นเดียว" if mode_ == "cut" else "สระจม (คานรับสระอัตโนมัติ): ตัดคาน %s ที่พาดกลางสระระดับพื้นออก") % ", ".join(r_["mid_spans"]))
                for l in _mid:                      # a span across the water whose support is outside the pool cannot be cut
                    lo_, hi_ = (y1_, y2_) if l["orient"] == "y" else (x1_, x2_)
                    for k_ in range(len(l["sups"]) - 1):
                        a_, b_ = l["sups"][k_][1], l["sups"][k_ + 1][1]
                        if min(b_, hi_) - max(a_, lo_) > 0.10 and "%s-%d" % (l["id"], k_ + 1) not in r_["mid_spans"]:
                            ok_ = False; note_.append("คาน %s-%d พาดผ่านสระแต่จุดรองรับอยู่นอกสระ — ตัดอัตโนมัติไม่ได้ (เพิ่มเสา/ย้ายสระ)" % (l["id"], k_ + 1))
                if mode_ == "cut": _mid = []
            else:
                r_["drop_h"] = max(l["h_"] for l in _mid)
                note_.append("สระจม: คาน %s ลดระดับลงใต้พื้นสระ (หลังคาน +%.2f, ลึก %.2f ม.) — ยังรับพื้นสระเป็นช่อง" % (", ".join(r_["mid_spans"]), r_["z"] - r_["H"] - r_["tb"], r_["drop_h"]))
        if r_["sunk"] and mode_ == "auto":
            # sunk pool, beams made for it (rim = floor level):
            #  1. floor-level beam spans inside the footprint (axis strictly inside the walls) are cut ; a span reaching past the wall line = NG
            #  2. pool beams PB on the column lines that cross the footprint, column to column (an end stops on a perpendicular PB that stands on
            #     columns when it reaches the wall line there, else runs on to the next column) ; wall lines with no column line get a PB resting on
            #     the crossing PBs ; extra lines from the page (pb_extra [["x"|"y", position]] = PB at x = … / y = …) rest on the crossing PBs
            #  3. the base cells are cut by the PB lines inside the footprint and load them ; the walls load the PB under them
            _zl = r_["z"] - r_["H"]; _bh = (max(0.25, round(r_["tw"] + 0.0001, 2)), 0.60)
            SEC.setdefault("PB", _bh); _bh = SEC["PB"]
            for l in LINES:
                if l["level"] != F or LEV(l) != lev_ or l["mat"] == ST: continue
                if l["orient"] == "y": ins_, lo_, hi_ = x1_ + 0.05 < l["fixed"] < x2_ - 0.05, y1_, y2_
                else: ins_, lo_, hi_ = y1_ + 0.05 < l["fixed"] < y2_ - 0.05, x1_, x2_
                if not ins_: continue
                sx_ = [q_ for _s, q_ in l["sups"]]
                for e_ in (1, 0):                    # an end overhang (cantilever) reaching into the pool is cut at the wall line / its last support
                    t0_, t1_ = (sx_[-1], l["b"]) if e_ else (l["a"], sx_[0])
                    if t1_ - t0_ > 0.05 and min(t1_, hi_) - max(t0_, lo_) > 0.05:
                        nb_ = max(t0_, lo_) if e_ else min(t1_, hi_)
                        for key_ in ("D", "L"):
                            l[key_] = [(max(it_[0], l["a"] if e_ else nb_), min(it_[1], nb_ if e_ else l["b"])) + tuple(it_[2:]) for it_ in l[key_]
                                       if (min(it_[1], nb_) - it_[0] if e_ else it_[1] - max(it_[0], nb_)) > 1e-6]
                        note_.append("สระจม (คานรับสระอัตโนมัติ): ตัดปลายยื่นคาน %s ที่ยื่นเข้าไปในสระ (%.2f–%.2f)" % ((l["id"],) + ((nb_, t1_) if e_ else (t0_, nb_))))
                        if e_: l["b"] = nb_
                        else: l["a"] = nb_
                for k_ in range(len(sx_) - 1):
                    a_ = min(l["a"], sx_[0]) if k_ == 0 else sx_[k_]; b_ = max(l["b"], sx_[k_ + 1]) if k_ == len(sx_) - 2 else sx_[k_ + 1]
                    if min(b_, hi_) - max(a_, lo_) <= 0.05: continue
                    sid_ = "%s-%d" % (l["id"], k_ + 1)
                    if a_ >= lo_ - 0.05 and b_ <= hi_ + 0.05: r_["mid_spans"].append(sid_)
                    else: ok_ = False; note_.append("คาน %s อยู่ในสระแต่ยาวเลยแนวผนังสระ — ตัดอัตโนมัติไม่ได้ (เพิ่มเสา/ย้ายสระ)" % sid_)
            if r_["mid_spans"]:
                EDITS.setdefault("delSpans", []); EDITS["delSpans"] = list(EDITS["delSpans"]) + [q_ for q_ in r_["mid_spans"] if q_ not in EDITS["delSpans"]]
                note_.append("สระจม (คานรับสระอัตโนมัติ): ตัดคานระดับพื้นในสระ %s" % ", ".join(r_["mid_spans"]))
            _colat = lambda c_: c_ not in DEL_COLS and (PLANT_BASE.get(c_, 1) if c_ in PLANTED else PLANT_BASE.get(c_, 0)) < lev_
            _CP = [(c_, cxy(c_)) for c_ in COLS if _colat(c_)]
            def _onl(o_, f_):                        # columns on a line : [(id, position along it)]
                return sorted(((c_, xy_[0] if o_ == "x" else xy_[1]) for c_, xy_ in _CP if abs((xy_[1] if o_ == "x" else xy_[0]) - f_) < 0.06), key=lambda t_: t_[1])
            def _grp(vals):
                out_ = []
                for v_ in sorted(vals):
                    if not out_ or v_ - out_[-1] > 0.06: out_.append(v_)          # columns ≤ 6 cm off one line = one column line
                return out_
            _rng = {"x": (x1_, x2_), "y": (y1_, y2_)}           # extent of a line of orientation o inside the pool
            _AX = {"x": {}, "y": {}}                             # o → {position: kind}  kind: col | wall | extra
            for v_ in _grp([xy_[1] for _c, xy_ in _CP if y1_ - 0.02 <= xy_[1] <= y2_ + 0.02]): _AX["x"][v_] = "col"
            for v_ in _grp([xy_[0] for _c, xy_ in _CP if x1_ - 0.02 <= xy_[0] <= x2_ + 0.02]): _AX["y"][v_] = "col"
            for o_, v_ in (("x", y1_), ("x", y2_), ("y", x1_), ("y", x2_)):
                if not any(abs(v_ - w_) < 0.02 for w_ in _AX[o_]): _AX[o_][v_] = "wall"
            for e_ in (p_.get("pb_extra") or []):
                try:
                    o_ = "y" if str(e_[0]).lower() == "x" else "x"; v_ = float(e_[1])          # "x", 4.5 → a beam at x = 4.50 (runs along y)
                    lo_, hi_ = _rng["y" if o_ == "x" else "x"]
                    if lo_ + 0.05 < v_ < hi_ - 0.05 and not any(abs(v_ - w_) < 0.10 for w_ in _AX[o_]): _AX[o_][v_] = "extra"
                except (TypeError, ValueError, IndexError): note_.append("แนวคานรับสระเพิ่ม %r อ่านไม่ได้" % (e_,))
            def _stands(o_, f_):                     # a column-line PB that can run column to column over the pool
                lo_, hi_ = _rng[o_]; cs_ = _onl(o_, f_)
                return any(q_ <= lo_ + 0.05 for _c, q_ in cs_) and any(q_ >= hi_ - 0.05 for _c, q_ in cs_)
            _pid = lambda o_, f_: "PB-%s-%s%d" % (p_["id"], "Y" if o_ == "x" else "X", round(f_ * 100))       # PB-P1-Y850 = along X at y = 8.50
            _made = {}
            for o_ in ("x", "y"):                   # pass 1: column lines (column to column)
                for f_, kd_ in sorted(_AX[o_].items()):
                    if kd_ != "col": continue
                    lo_, hi_ = _rng[o_]; cs_ = _onl(o_, f_); po_ = "y" if o_ == "x" else "x"; st_ = _stands(o_, f_)       # a standing line ends on columns only (no loops)
                    ends_ = []
                    for side_, bnd_ in ((0, lo_), (1, hi_)):
                        at_ = [t_ for t_ in cs_ if abs(t_[1] - bnd_) <= 0.05]
                        if at_: ends_.append(at_[0]); continue
                        if not st_ and any(abs(w_ - bnd_) < 0.02 for w_ in _AX[po_]) and _stands(po_, bnd_): ends_.append((_pid(po_, bnd_), bnd_)); continue
                        bey_ = [t_ for t_ in cs_ if (t_[1] < bnd_ if side_ == 0 else t_[1] > bnd_)]
                        if bey_: ends_.append(bey_[-1] if side_ == 0 else bey_[0])
                        else: ends_.append((_pid(po_, bnd_), bnd_) if (any(abs(w_ - bnd_) < 0.02 for w_ in _AX[po_]) and _stands(po_, bnd_)) else None)
                    if None in ends_: continue
                    a_, b_ = ends_[0][1], ends_[1][1]
                    sups_ = [ends_[0]] + [t_ for t_ in cs_ if a_ + 0.05 < t_[1] < b_ - 0.05] + [ends_[1]]
                    _made[(o_, f_)] = (a_, b_, sups_)
            for o_ in ("x", "y"):                   # pass 2: wall lines without columns and extra lines → on the crossing PBs (lines that stand)
                for f_, kd_ in sorted(_AX[o_].items()):
                    if (o_, f_) in _made: continue
                    lo_, hi_ = _rng[o_]; po_ = "y" if o_ == "x" else "x"
                    cr_ = sorted((g_, _pid(po_, g_)) for (oo_, g_), (ga_, gb_, gs_) in _made.items() if oo_ == po_ and lo_ - 0.05 <= g_ <= hi_ + 0.05 and ga_ - 0.05 <= f_ <= gb_ + 0.05
                                 and all(not str(s0_).startswith("PB-") for s0_, _q in gs_))
                    cs_ = [t_ for t_ in _onl(o_, f_) if lo_ - 0.05 <= t_[1] <= hi_ + 0.05]
                    sups_ = sorted(cs_ + [(i_, g_) for g_, i_ in cr_ if not any(abs(g_ - q_) < 0.05 for _c, q_ in cs_)], key=lambda t_: t_[1])
                    if len(sups_) < 2 or sups_[0][1] > lo_ + 0.05 or sups_[-1][1] < hi_ - 0.05:
                        if kd_ == "wall": ok_ = False; note_.append("ผนังสระแนว %s = %.2f ไม่มีคานรับ (ไม่มีเสาหรือคานรับสระที่ปลาย) — เพิ่มเสา/ย้ายสระ" % ("Y" if o_ == "x" else "X", f_))
                        else: note_.append("คานรับสระเพิ่มแนว %s = %.2f ไม่มีที่รองรับที่ปลาย — ไม่ได้สร้าง" % ("Y" if o_ == "x" else "X", f_))
                        continue
                    _made[(o_, f_)] = (sups_[0][1], sups_[-1][1], sups_)
            for (o_, f_), (a_, b_, sups_) in sorted(_made.items(), key=lambda kv: (kv[0][0], kv[0][1])):
                l_ = L_(_pid(o_, f_), MID, o_, f_, a_, b_, [(s0_, float(q_)) for s0_, q_ in sups_], ["PB"] * (len(sups_) - 1), _bh, "rc")
                l_["z"] = _zl; l_["pool"] = p_["id"]; l_["sw"] = _bh[0] * _bh[1] * MAT["gamma_c"]; l_["D"].append((l_["a"], l_["b"], l_["sw"], "SW"))
                if EXPL and lev_ > 1: l_["lev"] = lev_
                LINES.append(l_); LN[l_["id"]] = l_; r_["low_lines"].append(l_["id"])
            _need = [(o_, f_) for o_ in ("x", "y") for f_ in _AX[o_] if (_AX[o_][f_] != "extra" or (o_, f_) in _made)
                     and (_rng["y" if o_ == "x" else "x"][0] - 0.02 <= f_ <= _rng["y" if o_ == "x" else "x"][1] + 0.02)]
            if any(k_ not in _made for k_ in _need):    # a cell edge without a PB: the base cannot bear on beams → back to the rim beams (reported)
                for lid_ in r_["low_lines"]: LINES.remove(LN[lid_]); del LN[lid_]
                r_["low_lines"] = []; ok_ = False
                note_.append("สระจม: สร้างคานรับสระไม่ครบทุกแนว — พื้นสระคิดลงคานขอบสระระดับพื้นแทน (ตรวจตำแหน่งสระ/เสา)")
            else:
                r_["pb_ax"] = {o_: sorted(f_ for f_ in _AX[o_] if (o_, f_) in _made) for o_ in ("x", "y")}
                r_["rim_del"] = []
                for sd_ in [q_ for q_ in (p_.get("rim_del") or []) if q_ in ("S", "N", "W", "E")]:    # rim beam over this wall removed: the wall top carries what rested on it (→ PB under the wall)
                    o_ = "x" if sd_ in ("S", "N") else "y"; f_ = {"S": y1_, "N": y2_, "W": x1_, "E": x2_}[sd_]; lo_, hi_ = _rng[o_]
                    e0_, e1_ = ("W", "E") if o_ == "x" else ("S", "N"); gone_ = []
                    for l in [l for l in LINES if l["level"] == F and LEV(l) == lev_ and l["orient"] == o_ and abs(l["fixed"] - f_) < 0.02 and l["mat"] != ST and min(hi_, l["b"]) - max(lo_, l["a"]) > 0.05]:
                        for bnd_, ws_ in ((lo_, e0_), (hi_, e1_)):        # a span reaching past the pool corner: a new support on the end wall's top
                            sx_ = [s_[1] for s_ in l["sups"]]; i_ = sum(1 for q_ in sx_ if q_ < bnd_)
                            if any(abs(q_ - bnd_) < 0.05 for q_ in sx_) or i_ == 0 or i_ == len(sx_): continue
                            l["sups"].insert(i_, ("PW:%s:%s" % (p_["id"], ws_), bnd_)); l["marks"].insert(i_ - 1, l["marks"][i_ - 1])
                            for k__ in [k__ for k__ in list((EDITS.get("sec") or {})) if k__.rsplit("-", 1)[0] == l["id"]]: EDITS["sec"].pop(k__)
                            def _sh(q__, i__=i_, lid__=l["id"]):     # span ids of this line after the split (the split span → both halves)
                                n__ = int(q__.rsplit("-", 1)[1]); return ["%s-%d" % (lid__, n__)] if n__ < i__ else (["%s-%d" % (lid__, n__), "%s-%d" % (lid__, n__ + 1)] if n__ == i__ else ["%s-%d" % (lid__, n__ + 1)])
                            EDITS["delSpans"] = [y__ for q__ in (EDITS.get("delSpans") or []) for y__ in (_sh(q__) if q__.rsplit("-", 1)[0] == l["id"] else [q__])]
                            if l["id"] in REL_IN:
                                rr__ = REL_IN[l["id"]]; rr__["pin"] = [int(v__) + (1 if int(v__) >= i_ else 0) for v__ in rr__.get("pin", [])]; rr__["free"] = [int(v__) + (1 if int(v__) >= i_ else 0) for v__ in rr__.get("free", [])]
                            note_.append("คาน %s: เพิ่มจุดรองรับบนหัวผนังสระด้าน %s ที่ %.2f ม. (ปลายช่วงที่เหลือนอกสระ)" % (l["id"], ws_, bnd_))
                        sx_ = [s_[1] for s_ in l["sups"]]
                        for k_ in range(len(sx_) - 1):
                            a_ = min(l["a"], sx_[0]) if k_ == 0 else sx_[k_]; b_ = max(l["b"], sx_[k_ + 1]) if k_ == len(sx_) - 2 else sx_[k_ + 1]
                            if a_ >= lo_ - 0.05 and b_ <= hi_ + 0.05: gone_.append(("%s-%d" % (l["id"], k_ + 1), l["id"], a_, b_))
                    if not gone_: note_.append("ลบคานขอบด้าน %s: ไม่มีช่วงคานบนผนังด้านนี้" % sd_); continue
                    EDITS["delSpans"] = list(EDITS.get("delSpans") or []) + [g_[0] for g_ in gone_ if g_[0] not in (EDITS.get("delSpans") or [])]
                    gl_ = {g_[1] for g_ in gone_}
                    def _act(l__, pos__):                   # still on a span of l that stays
                        sx__ = [s_[1] for s_ in l__["sups"]]
                        for k__ in range(len(sx__) - 1):
                            a__ = min(l__["a"], sx__[0]) if k__ == 0 else sx__[k__]; b__ = max(l__["b"], sx__[k__ + 1]) if k__ == len(sx__) - 2 else sx__[k__ + 1]
                            if a__ - 0.02 <= pos__ <= b__ + 0.02 and "%s-%d" % (l__["id"], k__ + 1) not in EDITS["delSpans"]: return True
                        return False
                    moved_ = []
                    for g in LINES:                         # beams resting on a removed span → on the wall top
                        for j_, (s0_, q_) in enumerate(g["sups"]):
                            if s0_ in gl_ and not _act(LN[s0_], g["fixed"]): g["sups"][j_] = ("PW:%s:%s" % (p_["id"], sd_), q_); moved_.append(g["id"])
                    r_["rim_del"].append(dict(side=sd_, spans=[g_[0] for g_ in gone_], seg=[(g_[1], g_[2], g_[3]) for g_ in gone_], beams=moved_))
                    note_.append("ลบคานขอบบนผนังสระด้าน %s: %s — ผนังรับแทน%s ; น้ำหนักพื้น/ผนังบนช่วงนั้นลงคาน PB ใต้ผนัง" % (sd_, ", ".join(g_[0] for g_ in gone_), (" ; คาน %s ย้ายไปฝากบนผนัง" % ", ".join(moved_)) if moved_ else ""))
                r_["drop_h"] = max(0.0, _bh[1] - r_["tb"]); r_["pb"] = _bh
                note_.append("สระจม (คานรับสระอัตโนมัติ): คาน PB %d แนว (%s) หลังคาน +%.2f ม. %dx%d ซม. ตามแนวเสา เสาถึงเสา%s" % (
                    len(r_["low_lines"]), ", ".join(r_["low_lines"]), _zl, round(_bh[0] * 100), round(_bh[1] * 100), " ; คานขอบสระระดับพื้นคงไว้รับพื้นรอบสระ" if not r_.get("rim_del") else ""))
            _mid = []
        for c_ in COLS:
            if c_ in DEL_COLS: continue
            cx_, cy_ = cxy(c_)
            if x1_ + r_["tw"] / 2 + 0.05 < cx_ < x2_ - r_["tw"] / 2 - 0.05 and y1_ + r_["tw"] / 2 + 0.05 < cy_ < y2_ - r_["tw"] / 2 - 0.05:
                top_ = (COLTOP(c_) if EXPL else (1 if c_ in NO_UPPER else NSTORY + 1))
                if top_ > lev_: r_["cols_in"].append(c_); ok_ = False; note_.append("เสา %s ทะลุสระขึ้นไปชั้นบน — ย้ายสระหรือย้ายเสา" % c_)
                elif r_["sunk"] and top_ == lev_: r_["cols_in"].append(c_); note_.append("สระจม: เสา %s ต้องหยุดที่ท้องพื้นสระ (+%.2f)" % (c_, r_["z"] - r_["H"] - r_["tb"]))
        if r_["sunk"]:
            zb_ = r_["z"] - r_["H"] - r_["tb"] - r_["drop_h"]                    # lowest point under the pool (base or dropped beam soffit)
            zlo_ = LEVZ[lev_ - 1] if (EXPL and lev_ > 1) else None                   # sunk into the ground-beam level: below is soil
            cmin_ = float(p_["clear_min"]) if p_.get("clear_min") is not None else 2.10      # 0 = no clear-height check (only reported)
            if zlo_ is not None and cmin_ <= 0:
                r_["clear"] = zb_ - zlo_; r_["clear_min"] = 0.0
                note_.append("สระจม: ระยะจากใต้%s (+%.2f) ถึงพื้นชั้นล่าง (+%.2f) = %.2f ม. (ไม่ได้ตรวจ — ระยะใต้สระขั้นต่ำ = 0)" % ("คานรับสระ" if (mode_ == "auto" and r_["drop_h"]) else "พื้นสระ", zb_, zlo_, zb_ - zlo_))
            elif zlo_ is not None:
                r_["clear"] = zb_ - zlo_; r_["clear_min"] = cmin_
                r_["checks"].append(("สระจม: ระยะจากใต้%s (+%.2f) ถึงพื้นชั้นล่าง (+%.2f) = %.2f ≥ %.2f ม." % (("คานรับสระ" if mode_ == "auto" else "คานที่ลดระดับ") if r_["drop_h"] else "พื้นสระ", zb_, zlo_, r_["clear"], cmin_), r_["clear"] >= cmin_ - 1e-6))
                if r_["clear"] < cmin_ - 1e-6: r_["ok"] = False
            else: note_.append("สระจมที่ระดับคานคอดิน: ตัวสระอยู่ในดิน — ตรวจแรงดันดิน/น้ำใต้ดินเพิ่มเติม")
        if not ok_: r_["ok"] = False; r_["checks"] = [("วางสระ: " + " ; ".join(n_ for n_ in note_ if "ทะลุ" in n_), False)] + r_["checks"]; r_["placed"] = True
        xs_ = sorted({x1_, x2_} | {l["fixed"] for l in _mid if l["orient"] == "y"} | {v_ for v_ in (r_.get("pb_ax") or {}).get("y", []) if x1_ + 0.02 < v_ < x2_ - 0.02})
        ys_ = sorted({y1_, y2_} | {l["fixed"] for l in _mid if l["orient"] == "x"} | {v_ for v_ in (r_.get("pb_ax") or {}).get("x", []) if y1_ + 0.02 < v_ < y2_ - 0.02})
        keep_ = []
        for z in SLABS:
            if int(z.get("lev") or 1) != lev_: keep_.append(z); continue
            ov_ = max(0.0, min(z["x"][1], x2_) - max(z["x"][0], x1_)) * max(0.0, min(z["y"][1], y2_) - max(z["y"][0], y1_))
            ar_ = (z["x"][1] - z["x"][0]) * (z["y"][1] - z["y"][0])
            if ov_ >= 0.5 * ar_: r_["replaced"].append(z["id"]); continue
            if ov_ > 1e-6: note_.append("พื้น %s ทับขอบสระบางส่วน — ตรวจแนวสระ" % z["id"])
            keep_.append(z)
        SLABS[:] = keep_
        k_ = 0
        for i_ in range(len(xs_) - 1):
            for j_ in range(len(ys_) - 1):
                k_ += 1; cid_ = "%s-%d" % (p_["id"], k_)
                SLABS.append(dict(id=cid_, mark="PL", kind="twoway", x=(xs_[i_], xs_[i_ + 1]), y=(ys_[j_], ys_[j_ + 1]), span="2", room="สระว่ายน้ำ %s" % p_["id"],
                                  top=r_["z"], qD=r_["qD"], qL=0.0, t=r_["tb"], pool=p_["id"], **({"lev": lev_} if (EXPL and lev_ > 1) else {}),
                                  **({"elv": MID, "ez": r_["z"] - r_["H"]} if r_["low_lines"] else {})))
                r_["cells"].append(cid_)
        if r_["low_lines"]:                     # walls stand on the pool beams of the 4 sides
            for lid_ in r_["low_lines"]:
                l_ = LN[lid_]
                for o_, fs_, (lo_, hi_) in (("x", (y1_, y2_), (x1_, x2_)), ("y", (x1_, x2_), (y1_, y2_))):      # water pressure: the wall base moment (service, the largest along the wall) twists the PB under it
                    if l_["orient"] == o_ and min(abs(l_["fixed"] - fs_[0]), abs(l_["fixed"] - fs_[1])) < 0.02:
                        tq_ = float((r_.get("W") or {}).get(o_, {}).get("Mv_in", 0.0))
                        if tq_ > 0:
                            _POOL_TQ.append((lid_, max(l_["a"], lo_), min(l_["b"], hi_), tq_, "POOL-" + p_["id"]))
                            note_.append("คาน %s รับแรงบิดจากแรงดันน้ำที่โคนผนัง %.0f กก.-ม./ม. (ค่ามากสุดของผนัง ใช้ตลอดความยาวสระ)" % (lid_, tq_))
                if l_["orient"] == "x" and min(abs(l_["fixed"] - y1_), abs(l_["fixed"] - y2_)) < 0.02: l_["D"].append((max(l_["a"], x1_), min(l_["b"], x2_), r_["wall_w"], "POOL-" + p_["id"]))
                if l_["orient"] == "y" and min(abs(l_["fixed"] - x1_), abs(l_["fixed"] - x2_)) < 0.02: l_["D"].append((max(l_["a"], y1_), min(l_["b"], y2_), r_["wall_w"], "POOL-" + p_["id"]))
        else:
            for P_ in (Pl_, Pr_, Pb_, Pt_):
                for l_, a_, b_ in P_: l_["D"].append((a_, b_, r_["wall_w"], "POOL-" + p_["id"]))
        ADD_LOG.append("สระว่ายน้ำ %s ระดับ +%.2f X %.2f–%.2f, Y %.2f–%.2f ม. น้ำลึก %.2f ม. ผนัง %.2f / พื้น %.2f ม.%s ; แทนพื้น %s" % (
            p_["id"], r_["z"], x1_, x2_, y1_, y2_, r_["Hw"], r_["tw"], r_["tb"], " (สระจมลดระดับพื้น)" if r_["sunk"] else "", ", ".join(r_["replaced"]) or "-"))
    POOLS.append(r_)
POOL_CELLS = {z["id"]: z["pool"] for z in SLABS if z.get("pool")}

# stair (no detail drawing): flight between line 2 and beam y = 4.19, run 1.19 m -> half to each beam
STAIRS = []
STAIRS = [s_ for s_ in STAIRS if s_[0] in LN]
if EDITS.get("delStair"):
    STAIRS = []; ADD_LOG.append("ตัดน้ำหนักบันได (ช่อง X 3.60–6.85, Y 3.00–4.19 เปลี่ยนเป็นพื้น PS-N1 ตามหน้าโมเดล 3D)")
for lid, a, b, run, desc in STAIRS:
    LN[lid]["D"].append((a, b, LOAD["stair_DL"] * run / 2, "STAIR"))
    LN[lid]["L"].append((a, b, LOAD["LL_stair"] * run / 2, "STAIR"))
# automatic stairs from the 3D page (edits.json "stairs") — designed after the material/code parameters are known (see STAIR_DES below)
_STB = {x_["id"]: dict(x_) for x_ in (PROJ.get("stairs") or [])}          # stairs read from the drawing (stairs_read.py) …
for x_ in (EDITS.get("stairs") or []): _STB[x_["id"]] = x_                 # … changed / deleted / added on the 3D page
STAIR_EDIT = [x for x in _STB.values() if not x.get("deleted")]

# slab loads
qD_slab = qD0 = SLAB_DL + LOAD["SDL"]     # 340
qL_slab = qL0 = LOAD["LL"]                # 200
SLAB_TO_BEAM = []
NSTEP = 10
def slab_steps(lo, hi, cap, n=NSTEP):
    """two-way slab edge load by the 45° lines: tributary depth g(x) = min(x − lo, hi − x, cap) (cap = S/2) → triangle on the short edge,
    trapezoid on the long edge ; returned as n equal steps [(a, b, mean g)] with the exact area of each step (twin: slabStepsJ)"""
    L_ = hi - lo; c_ = min(cap, L_ / 2.0)
    def F(x):            # ∫_lo^x g
        u = min(max(x - lo, 0.0), L_)
        if u <= c_: return u * u / 2.0
        if u <= L_ - c_: return c_ * c_ / 2.0 + c_ * (u - c_)
        v = L_ - u; return c_ * c_ / 2.0 + c_ * (L_ - 2 * c_) + (c_ * c_ - v * v) / 2.0
    out = []
    for i in range(n):
        a_, b_ = lo + L_ * i / n, lo + L_ * (i + 1) / n; out.append((a_, b_, (F(b_) - F(a_)) / (b_ - a_)))
    return out
_SWLG = [(w_["id"], g_) for w_ in _swl_.values() if not w_.get("deleted") for g_ in __import__("shearwall").legs_of(w_)]
def _EL(s): return (s.get("elv", F), s.get("ez"))      # beam level of a slab's edges: floor ; pool base on its own beams (sunk pool, auto beams) → mid lines at z
def _edge_parts(o_, f_, lo_, hi_, lv_=1, lvl_=F, ez_=None):
    """slab edge → [(line | ("W", wall), a, b)] : the beam line under it, else beam pieces + shear-wall legs that together cover it (wallcut)"""
    try: return [(find_line(lvl_, o_, f_, lo_, hi_, lv_, ez_), lo_, hi_)]
    except ValueError:
        if not _SWLG or lvl_ != F: raise
    P_ = []
    for l in LINES:
        _lint = all(str(s_).startswith("WS:") for s_, _p in l["sups"])           # lintel over a lift door / wall opening: on the wall axis, ≤ half a wall + 0.15 m off the slab edge
        if l["level"] == F and LEV(l) == lv_ and l["orient"] == o_ and (abs(l["fixed"] - f_) < 1e-6 or (_lint and abs(l["fixed"] - f_) <= 0.25)) and min(hi_, l["b"]) - max(lo_, l["a"]) > 1e-6:
            P_.append((l, max(lo_, l["a"]), min(hi_, l["b"])))
    for wid_, g_ in _SWLG:
        h_ = g_["t"] / 200.0; ax_ = g_["y1"] if g_["orient"] == "x" else g_["x1"]
        a_, b_ = (min(g_["x1"], g_["x2"]) - h_, max(g_["x1"], g_["x2"]) + h_) if g_["orient"] == "x" else (min(g_["y1"], g_["y2"]) - h_, max(g_["y1"], g_["y2"]) + h_)
        if g_["orient"] != o_ or abs(ax_ - f_) > h_ + 0.15: continue
        for (c0, c1) in [(max(lo_, a_), min(hi_, b_))]:              # only where no beam is under the edge
            gaps = [(c0, c1)]
            for (_l, u0, u1) in [p_ for p_ in P_ if not isinstance(p_[0], tuple)]:
                gaps = [q for (g0, g1) in gaps for q in ((g0, min(g1, u0)), (max(g0, u1), g1)) if q[1] - q[0] > 1e-6]
            P_ += [(("W", wid_), g0, g1) for g0, g1 in gaps]
    iv = sorted((a_, b_) for _t, a_, b_ in P_); cur = lo_; tg_ = 0.12 if _SWLG else 0.05       # a beam stopping on a wall axis leaves ½ wall (≈ 0.10 m) to the slab corner
    for a_, b_ in iv:
        if a_ > cur + tg_: break
        cur = max(cur, b_)
    if cur < hi_ - tg_: raise ValueError((F, o_, f_, lo_, hi_))
    return P_
SW_GSRC = {}                     # wall → {slab: [D, L]} : the slab-edge share of SW_GRAV (FEM: replaced by the plate reactions on the wall)
def _edge_put(parts, steps, qD, qL, sid, m=1):
    """uniform-stepped edge load [(a, b, g)] (g = tributary width) on the parts of an edge: beams get the load items, walls the resultant
    (m = storeys: a slab of the typical plan bears on the wall on every floor)"""
    for (t_, a0, b0) in parts:
        for (a_, b_, g_) in steps:
            u0, u1 = max(a_, a0), min(b_, b0)
            if u1 - u0 <= 1e-9: continue
            if isinstance(t_, tuple):
                w_ = SW_GRAV.setdefault(t_[1], [0.0, 0.0]); w_[0] += qD * g_ * (u1 - u0) * m; w_[1] += qL * g_ * (u1 - u0) * m
                v_ = SW_GSRC.setdefault(t_[1], {}).setdefault(sid, [0.0, 0.0]); v_[0] += qD * g_ * (u1 - u0) * m; v_[1] += qL * g_ * (u1 - u0) * m
            else: t_["D"].append((u0, u1, qD * g_, sid)); t_["L"].append((u0, u1, qL * g_, sid))
def _slab_ok(s):                 # upper-level slabs (6D): every edge the load goes to must be a beam of that level, else the slab is dropped (reported)
    x1, x2 = s["x"]; y1_, y2_ = s["y"]; Sx, Sy = x2 - x1, y2_ - y1_; lv_ = s.get("lev", 1)
    if s["kind"] == "plank": E_ = [("y", x1, y1_, y2_), ("y", x2, y1_, y2_)] if s["span"] == "x" else [("x", y1_, x1, x2), ("x", y2_, x1, x2)]
    elif s["kind"] == "twoway":
        m_ = min(Sx, Sy) / max(Sx, Sy); E_ = [("y", x1, y1_, y2_), ("y", x2, y1_, y2_), ("x", y1_, x1, x2), ("x", y2_, x1, x2)]
        if m_ < 0.5: E_ = [e_ for e_ in E_ if (e_[3] - e_[2]) >= max(Sx, Sy) - 1e-9]
    else: return True
    try:
        for o_, f_, lo_, hi_ in E_: _edge_parts(o_, f_, lo_, hi_, lv_, *_EL(s))
        return True
    except ValueError: return False
if EXPL or PLAN_LOG or _SWLG:                             # also level-1 slabs once the 2D plan review removed beams / walls cut them
    _bad = [s_["id"] for s_ in SLABS if (s_.get("lev", 1) > 1 or PLAN_LOG or _SWLG) and not _slab_ok(s_)]
    if _bad: ADD_LOG.append("พื้น %s: ขอบพื้นไม่อยู่บนคานของชั้นนั้น — ไม่ได้คิดน้ำหนักลงคาน (ตรวจแบบ)" % ", ".join(_bad))
    SLAB_DROP = [dict(id=s_["id"], x=list(s_["x"]), y=list(s_["y"]), lev=int(s_.get("lev", 1)), kind=s_.get("kind"), span=s_.get("span")) for s_ in SLABS if s_["id"] in _bad]
    SLABS = [s_ for s_ in SLABS if s_["id"] not in _bad]
SLAB_DROP = globals().get("SLAB_DROP") or []           # slabs left out (edges not on beams): page ตรวจองค์รวม offers the beams
SLAB_OVL = []                                             # slabs of one level drawn over each other: the beams would carry that area twice
for _i, _a in enumerate(SLABS):
    for _b in SLABS[_i + 1:]:
        if _a.get("lev", 1) == _b.get("lev", 1) and min(_a["x"][1], _b["x"][1]) - max(_a["x"][0], _b["x"][0]) > 0.05 and min(_a["y"][1], _b["y"][1]) - max(_a["y"][0], _b["y"][0]) > 0.05:
            SLAB_OVL.append((_a["id"], _b["id"]))
if SLAB_OVL: ADD_LOG.append("พื้นซ้อนกัน (คิดน้ำหนักซ้ำ): " + ", ".join("%s × %s" % p_ for p_ in SLAB_OVL) + " — ลบแผ่นใดแผ่นหนึ่ง")
_drop_ = []
for s in SLABS:                                              # one-way slab whose bearing edges have no beam (import slivers, e.g. inside a stair box) → left out, noted
    if s["kind"] != "plank": continue
    try:
        for e_ in ((("y", s["x"][0], *s["y"]), ("y", s["x"][1], *s["y"])) if s["span"] == "x" else (("x", s["y"][0], *s["x"]), ("x", s["y"][1], *s["x"]))):
            _edge_parts(e_[0], e_[1], e_[2], e_[3], s.get("lev", 1), *_EL(s))
    except ValueError: _drop_.append(s["id"])
if _drop_:
    SLABS[:] = [z for z in SLABS if z["id"] not in _drop_]
    ADD_LOG.append("พื้นทางเดียวที่ขอบรับน้ำหนักไม่มีคาน (ตัดออก): " + ", ".join(_drop_) + " — ตรวจแบบ/เพิ่มคาน")
for s in SLABS:
    x1, x2 = s["x"]; y1_, y2_ = s["y"]
    qD_slab, qL_slab = s.get("qD", qD0), s.get("qL", qL0)
    _msw = (1 + NSUSP) if (not EXPL and NSTORY > 1 and int(s.get("lev", 1) or 1) == 1) else 1
    if s.get("open"):                                        # lift-shaft opening in the panel (wallcut): its area carries no load
        _o = s["open"]; _fo = max(0.0, 1.0 - (_o[2] - _o[0]) * (_o[3] - _o[1]) / max((x2 - x1) * (y2_ - y1_), 1e-9)); qD_slab, qL_slab = qD_slab * _fo, qL_slab * _fo
    if s["kind"] == "plank":
        if s["span"] == "x":
            span = x2 - x1
            for xx in (x1, x2):
                _pp = _edge_parts("y", xx, y1_, y2_, s.get("lev", 1), *_EL(s)); l = next((t_ for t_, _a, _b in _pp if not isinstance(t_, tuple)), None)
                wD, wL = qD_slab * span / 2, qL_slab * span / 2
                _edge_put(_pp, [(y1_, y2_, span / 2)], qD_slab, qL_slab, s["id"], _msw)
                SLAB_TO_BEAM.append((s["id"], l["id"] if l else "ผนัง", y1_, y2_, wD, wL))
        else:
            span = y2_ - y1_
            for yy in (y1_, y2_):
                _pp = _edge_parts("x", yy, x1, x2, s.get("lev", 1), *_EL(s)); l = next((t_ for t_, _a, _b in _pp if not isinstance(t_, tuple)), None)
                wD, wL = qD_slab * span / 2, qL_slab * span / 2
                _edge_put(_pp, [(x1, x2, span / 2)], qD_slab, qL_slab, s["id"], _msw)
                SLAB_TO_BEAM.append((s["id"], l["id"] if l else "ผนัง", x1, x2, wD, wL))
    elif s["kind"] == "twoway":
        Sx, Sy = x2 - x1, y2_ - y1_
        S, Lg = min(Sx, Sy), max(Sx, Sy)
        m = S / Lg
        # m < 0.5: one-way action, uniform qS/2 to the long edges ; m ≥ 0.5: 45° lines — real triangle (short edge) / trapezoid (long edge)
        # as stepped loads: moments ≈ the equivalent uniform loads qS/3, qS/3·(3−m²)/2 and reactions exact (total = q·Sx·Sy)
        for (o_, f_, lo_, hi_, E_) in [("y", xx, y1_, y2_, Sy) for xx in (x1, x2)] + [("x", yy, x1, x2, Sx) for yy in (y1_, y2_)]:
            if m < 0.5:
                if E_ < Lg - 1e-9 or (abs(Sx - Sy) < 1e-9 and o_ == "x"): continue
                steps = [(lo_, hi_, S / 2.0)]
            else: steps = slab_steps(lo_, hi_, S / 2.0)
            _pp = _edge_parts(o_, f_, lo_, hi_, s.get("lev", 1), *_EL(s)); l = next((t_ for t_, _a, _b in _pp if not isinstance(t_, tuple)), None) or dict(id="ผนัง")
            _edge_put(_pp, steps, qD_slab, qL_slab, s["id"], _msw)
            gm = sum((b_ - a_) * g_ for a_, b_, g_ in steps) / (hi_ - lo_)          # mean intensity of the edge (report table)
            SLAB_TO_BEAM.append((s["id"], l["id"], lo_, hi_, qD_slab * gm, qL_slab * gm))

# ---------------------------------------------------------------- UPPER FLOORS OVER A SLAB ON GRADE (multi-storey): a ground slab GS of storey 1 is a suspended
#   cast-in-place two-way slab S1 on floors 2..N (same panel, S1 thickness) — its edge loads exist on the upper floors only (UPPER_ITEMS ; floor_items adds them)
UPPER_ITEMS = {}                 # line id -> [(a, b, wD, wL, slab id)]
UPPER_GS = []
if NSTORY > 1 and not EXPL:
    _qDu = SLAB_SEC["S1"]["t"] * MAT["gamma_c"] + LOAD["SDL"]
    for s in SLABS:
        if s["kind"] != "ground": continue
        x1, x2 = s["x"]; y1_, y2_ = s["y"]; _qLu = s.get("qL", qL0)
        Sx, Sy = x2 - x1, y2_ - y1_; S, Lg = min(Sx, Sy), max(Sx, Sy); m = S / Lg
        _it = []
        try:
            for (o_, f_, lo_, hi_, E_) in [("y", xx, y1_, y2_, Sy) for xx in (x1, x2)] + [("x", yy, x1, x2, Sx) for yy in (y1_, y2_)]:
                if m < 0.5:
                    if E_ < Lg - 1e-9 or (abs(Sx - Sy) < 1e-9 and o_ == "x"): continue
                    steps = [(lo_, hi_, S / 2.0)]
                else: steps = slab_steps(lo_, hi_, S / 2.0)
                l = find_line(F, o_, f_, lo_, hi_)
                for (a_, b_, g_) in steps: _it.append((l["id"], a_, b_, _qDu * g_, _qLu * g_, s["id"]))
        except ValueError:
            ADD_LOG.append("พื้น %s (พื้นวางบนดินชั้น 1): ไม่มีคานรอบแผ่นครบ — ชั้นบนไม่ได้สร้างพื้นแขวนแทน" % s["id"]); continue
        for (lid_, a_, b_, wD_, wL_, src_) in _it: UPPER_ITEMS.setdefault(lid_, []).append((a_, b_, wD_, wL_, src_))
        UPPER_GS.append(s["id"])
    if UPPER_GS: ADD_LOG.append("ชั้น 2–%d: พื้นวางบนดินชั้น 1 (%s) เป็นพื้นแขวนหล่อในที่ S1 หนา %.2f ม. รับน้ำหนักลงคานทุกด้าน" % (NSTORY, ", ".join(UPPER_GS), SLAB_SEC["S1"]["t"]))
_FEMSIDS = {z_["id"] for z_ in SLABS if z_["kind"] == "twoway" and not z_.get("open") and z_["id"] not in UPPER_GS}       # slabs that become plates under FEM

# ---------------------------------------------------------------- CANTILEVER SLABS CS (cast in place, from the 3D page: edits.json "cs")
# mode "balanced" (ก): root moment balanced by a continuous cast-in-place slab on the other side of the beam -> no torsion on the beam
# mode "torsion"  (ข): no back-span -> root moment = torsion on the supporting beam (equilibrium torsion, designed per ACI 318 / EIT)
CSLABS = []
TORQ = {}                       # line id -> [(a, b, tD, tL, src)]  torque per metre along the beam (kg-m/m), service DL / LL
for _lid, _a, _b, _t, _src in _POOL_TQ: TORQ.setdefault(_lid, []).append((_a, _b, _t, 0.0, _src))       # sunk pool walls: water pressure moment at the wall base (as DL, like the water weight)
CORNER_TCOL = []                # (column id, level, axis, TD, TL) from corner panels (torque goes straight into the corner column)
def _col_at(px, py):
    for c_ in COLS:
        cx_, cy_ = cxy(c_)
        if abs(cx_ - px) < 0.03 and abs(cy_ - py) < 0.03: return c_
    return None
for _id, _c in sorted((EDITS.get("cs") or {}).items()):
    if _c.get("deleted"): continue
    if _c.get("kind") == "corner":           # corner panel CC: cantilevers both ways from the two edge beams meeting at the corner (px, py)
        if _c.get("l1") not in LN or _c.get("l2") not in LN: continue
        l1, l2 = LN[_c["l1"]], LN[_c["l2"]]          # l1 runs along X (fixed y = py), l2 runs along Y (fixed x = px)
        sx, sy = (1 if _c["sx"] >= 0 else -1), (1 if _c["sy"] >= 0 else -1); px, py = float(_c["px"]), float(_c["py"])
        Lc1, Lc2 = float(_c["Lc1"]), float(_c["Lc2"]); bw1, bw2 = l1["b_"], l2["b_"]; _t = float(_c.get("t", 0.12))
        X_ = tuple(sorted((px, px + sx * (bw2 / 2 + Lc2)))); Y_ = tuple(sorted((py, py + sy * (bw1 / 2 + Lc1))))
        Ax, Ay = X_[1] - X_[0], Y_[1] - Y_[0]; A_ = Ax * Ay
        _qD = _t * 2400 + LOAD["SDL"]; _qL = float(_c.get("LL", LOAD["LL"] if l1["level"] == F else 100.0)); _P = float(_c.get("Ptip", 0.0))
        WD, WL = _qD * A_ + _P * (Ax + Ay), _qL * A_
        for l_, pos_ in ((l1, px), (l2, py)):          # half of the panel to each beam end (at the corner support)
            l_["PD"].append((pos_, WD / 2, _id)); l_["PL"].append((pos_, WL / 2, _id))
        cs = dict(id=_id, kind="corner", mark="CC", line=_c["l1"], l2=_c["l2"], level=l1["level"], orient="x", side=sy, a=X_[0], b=X_[1], Lc=max(Lc1, Lc2), Lc1=Lc1, Lc2=Lc2,
                  t=_t, db=int(_c.get("db", 12)), s=float(_c.get("s", 0.20)), Ptip=_P, qD=_qD, qL=_qL, mode="torsion", bw=max(bw1, bw2), x=X_, y=Y_, px=px, py=py, sx=sx, sy=sy,
                  z=None, room=_c.get("room", "พื้นยื่นมุม"), wD=WD, wL=WL, tD=WD / 2 * Ay / 2, tL=WL / 2 * Ay / 2, tD2=WD / 2 * Ax / 2, tL2=WL / 2 * Ax / 2)
        col_ = _col_at(px, py)
        if col_: CORNER_TCOL += [(col_, l1["level"], "y", cs["tD"], cs["tL"]), (col_, l1["level"], "x", cs["tD2"], cs["tL2"])]
        CSLABS.append(cs)
        ADD_LOG.append("พื้นยื่นมุม %s ที่ (%.2f, %.2f) ยื่น %.2f × %.2f ม. จากคาน %s และ %s" % (_id, px, py, Lc2, Lc1, _c["l1"], _c["l2"]))
        continue
    if _c.get("line") not in LN: continue
    _l = LN[_c["line"]]; _bw = _l["b_"]; _sd = 1 if float(_c.get("side", 1)) >= 0 else -1
    _a, _b = sorted((float(_c["a"]), float(_c["b"]))); _Lc = float(_c["Lc"]); _t = float(_c.get("t", 0.12))
    _qD = _t * 2400 + LOAD["SDL"]; _qL = float(_c.get("LL", LOAD["LL"] if _l["level"] == F else 100.0)); _P = float(_c.get("Ptip", 0.0))
    _f0 = _l["fixed"] + _sd * _bw / 2; _f1 = _f0 + _sd * _Lc
    _x, _y = ((_a, _b), tuple(sorted((_f0, _f1)))) if _l["orient"] == "x" else (tuple(sorted((_f0, _f1))), (_a, _b))
    cs = dict(id=_id, mark="CS", kind="cant", line=_c["line"], level=_l["level"], orient=_l["orient"], side=_sd, a=_a, b=_b, Lc=_Lc, t=_t,
              db=int(_c.get("db", 12)), s=float(_c.get("s", 0.20)), Ptip=_P, qD=_qD, qL=_qL, mode=_c.get("mode", "torsion"), bw=_bw, x=_x, y=_y,
              z=(GEO["floor_top"] if _l["level"] == F else None), room=_c.get("room", "พื้นยื่น"))
    wD, wL = _qD * _Lc + _P, _qL * _Lc
    _l["D"].append((_a, _b, wD, _id)); _l["L"].append((_a, _b, wL, _id))
    SLAB_TO_BEAM.append((_id, _l["id"], _a, _b, wD, wL))
    cs["wD"], cs["wL"] = wD, wL
    cs["tD"] = _qD * _Lc * (_bw / 2 + _Lc / 2) + _P * (_bw / 2 + _Lc); cs["tL"] = _qL * _Lc * (_bw / 2 + _Lc / 2)
    if cs["mode"] == "torsion": TORQ.setdefault(_l["id"], []).append((_a, _b, cs["tD"], cs["tL"], _id))
    CSLABS.append(cs)
    ADD_LOG.append("พื้นยื่น %s บนคาน %s ยื่น %.2f ม. ช่วง %.2f–%.2f ม. หนา %.2f ม. (%s)" % (_id, _l["id"], _Lc, _a, _b, _t, "แบบ (ก) มีพื้นด้านในรับโมเมนต์" if cs["mode"] == "balanced" else "แบบ (ข) คานรับแรงบิด"))

# ---------------------------------------------------------------- AUTOMATIC STAIRS (item 9)
STAIR_DES = []
if STAIR_EDIT:
    import stairs as _SA
    _zl = lambda lv: (LEVZ[int(lv[1:])] if isinstance(lv, str) and lv[:1] == "L" and lv[1:].isdigit() else GEO["floor_top"] + (GEO["col_h"] if lv == Rf else 0.0))
    _ll = [dict(id=l["id"], orient=l["orient"], fixed=l["fixed"], a=l["a"], b=l["b"], level=("L%d" % LEV(l)) if (EXPL and l["level"] == F and LEV(l) > 1) else l["level"]) for l in LN.values()]
    _SLB_WHY = []
    def _slb_clash(fls_, o_, fl_, a_, b_, zl_, bh_=0.40, bw_=0.20, head_=1.90):
        # architecture check of a landing beam against the flights (twin of the page's sdBeamClash): the beam strip (fl ± bw/2, a..b) over a flight whose
        #   walking line is below the beam with headroom < head, or under a flight whose slab would hit it ; the junction with the landing (|zw − zl| < 0.30) is skipped
        for f_ in fls_:
            W_ = f_.get("w") or 1.0; d_ = f_["d"]; run_ = max(f_["run"], 1e-6); n_ = max(2, int(round(run_ / 0.05)))
            for i_ in range(n_ + 1):
                s_ = run_ * i_ / n_; zw_ = f_["z0"] + (f_["z1"] - f_["z0"]) * s_ / run_
                if abs(zw_ - zl_) < 0.30: continue
                px_, py_ = f_["a"][0] + d_[0] * s_, f_["a"][1] + d_[1] * s_
                al_, per_ = (px_, py_) if o_ == "x" else (py_, px_)
                par_ = (d_[0] != 0) == (o_ == "x")                             # flight parallel to the beam: its width is across the beam ; else along it
                wa_, wp_ = (0.0, W_ / 2) if par_ else (W_ / 2, 0.0)
                if not (a_ - 1e-6 <= al_ + wa_ and al_ - wa_ <= b_ + 1e-6 and abs(per_ - fl_) < bw_ / 2 + wp_ - 0.02): continue
                if (zw_ < zl_ and zl_ - bh_ - zw_ < head_) or (zw_ > zl_ and zw_ - 0.30 < zl_): return True
        return False
    def _slb_sups(o_, f_, a_, b_, z_, reach=4.0, tol=0.30, fls_=()):   # a landing beam: put on the nearest COLUMN LINE (≤ tol off the landing edge, so it frames into the column centres),
        on_ = []                                              #   from the nearest column each way (≤ reach past the landing edge), through the columns on its way
        for c_ in COLS:
            if c_ in DEL_COLS or c_ in NO_UPPER: continue
            if EXPL and LEVZ.get(COLTOP(c_), 1e9) < z_ - 1e-6: continue          # the column must reach the landing level
            x_, y_ = cxy(c_); off_, at_ = (y_, x_) if o_ == "x" else (x_, y_)
            if abs(off_ - f_) <= tol: on_.append((c_, at_, off_))
        for fl_ in sorted({round(q_[2], 3) for q_ in on_}, key=lambda v_: abs(v_ - f_)):
            ln_ = [(c_, at_) for c_, at_, off_ in on_ if abs(off_ - fl_) <= 0.06]
            lo_ = [q_ for q_ in ln_ if a_ - reach - 1e-6 <= q_[1] <= a_ + 0.05]; hi_ = [q_ for q_ in ln_ if b_ - 0.05 <= q_[1] <= b_ + reach + 1e-6]
            if not lo_ or not hi_: continue
            c1_ = max(lo_, key=lambda q_: q_[1]); c2_ = min(hi_, key=lambda q_: q_[1])
            if c2_[1] - c1_[1] <= 0.30: continue
            if fls_ and _slb_clash(fls_, o_, fl_, c1_[1], c2_[1], z_): _SLB_WHY.append((o_, fl_, c1_[0], c2_[0])); continue      # this column line runs over / under a flight: not here
            mid_ = sorted((q_ for q_ in ln_ if c1_[1] + 0.05 < q_[1] < c2_[1] - 0.05), key=lambda q_: q_[1])      # columns the beam passes on its way: supports too
            return [c1_] + mid_ + [c2_], fl_
        return None
    for _st in STAIR_EDIT:
        try:
            _g0 = _SA.geometry(_st) if _st.get("type") in ("L", "U") else None
            if not [q_ for q_ in (_st.get("lbeams") or []) if q_ in ("x-", "x+", "y-", "y+")] and _g0 and _g0["landings"]:      # no side chosen: the side across from flight 1 (as stairs.design) — onto a column line too when one is there
                _d0 = _g0["flights"][0]["d"]; _st = dict(_st, lbeams=[("x+" if _d0[0] > 0 else "x-") if _d0[0] != 0 else ("y+" if _d0[1] > 0 else "y-")])
            if _st.get("lbeams"):                               # landing sides chosen on the page: which of them reach columns (frame beams) — the rest go on landing posts
                _g0 = _g0 or _SA.geometry(_st); _ls = {}
                if _g0["landings"]:
                    _L0 = _g0["landings"][0]; _c, _hx, _hy = _L0["c"], _L0["sx"] / 2, _L0["sy"] / 2
                    _SG = {"x-": ("y", _c[0] - _hx, _c[1] - _hy, _c[1] + _hy), "x+": ("y", _c[0] + _hx, _c[1] - _hy, _c[1] + _hy), "y-": ("x", _c[1] - _hy, _c[0] - _hx, _c[0] + _hx), "y+": ("x", _c[1] + _hy, _c[0] - _hx, _c[0] + _hx)}
                    for _q in _st["lbeams"]:
                        if _q in _SG:
                            del _SLB_WHY[:]; _ls[_q] = _slb_sups(*_SG[_q], _L0["z"], fls_=_g0["flights"])
                            for _o, _f, _c1, _c2 in _SLB_WHY:
                                ADD_LOG.append("บันได %s: คานชานพักด้าน %s ไม่วางบนแนวเสา %s–%s (แนว%s = %.2f) เพราะคานจะพาดผ่านช่วงบันได (ระยะหัวไม่พอ/ชนท้องบันได) — ใช้คานชานพักบนเสาตอม่อแทน" % (_st.get("id", "?"), _q, _c1, _c2, "Y" if _o == "x" else "X", _f))
                _st = dict(_st, _lsup={k_: bool(v_) for k_, v_ in _ls.items()}, _lsc=_ls)
            _d = _SA.design(_st, _ll, _zl, MAT, LOAD, KD, KL, PHI_B, PHI_V, {6: 0.283, 9: 0.636, 10: 0.785, 12: 1.131, 16: 2.011, 20: 3.142}, fu, vc1, fem=(ANALYSIS == "fem"))
        except Exception as _e:
            ADD_LOG.append("บันได %s: %s" % (_st.get("id", "?"), _e)); continue
        for _q in _d.get("land_lines") or []:                  # landing beam of the frame: column to column at the landing level, carries its share of the landing
            _cq = (_st.get("_lsc") or {}).get(_q["side"])
            if not _cq: continue
            _cc, _fl = _cq; _q = dict(_q, f=_fl, shift=round(_fl - _q["f"], 3))
            _lid = "SLB-%s-%s" % (_d["id"], _q["side"].replace("+", "P").replace("-", "M")); SEC.setdefault("SLB", (0.20, 0.40))
            _l = L_(_lid, MID, _q["o"], _q["f"], _cc[0][1], _cc[-1][1], [(c_, p_) for c_, p_ in _cc], ["SLB"] * (len(_cc) - 1), SEC["SLB"], "rc")
            _l["z"] = round(_q["z"], 3); _l["stair"] = _d["id"]; _l["sw"] = SEC["SLB"][0] * SEC["SLB"][1] * MAT["gamma_c"]; _l["D"].append((_l["a"], _l["b"], _l["sw"], "SW"))
            if EXPL: _l["lev"] = max([k_ for k_, z_ in LEVZ.items() if z_ <= _q["z"] + 1e-6] or [1])
            _l["D"].append((max(_l["a"], _q["a"]), min(_l["b"], _q["b"]), _q["wD"], "STAIR")); _l["L"].append((max(_l["a"], _q["a"]), min(_l["b"], _q["b"]), _q["wL"], "STAIR"))
            LINES.append(_l); LN[_lid] = _l
            _tx = "คานชานพักด้าน %s = คาน %s ระดับ +%.2f แนว%s = %.2f ผ่านศูนย์กลางเสา %s%s" % (_q["side"], _lid, _q["z"], "Y" if _q["o"] == "x" else "X", _fl, "–".join(c_ for c_, _p in _cc),
                   (" (เลื่อนจากขอบชานพัก %.2f ม. ให้เข้าแนวเสา — พื้นชานพักวางบนคาน)" % abs(_q["shift"])) if abs(_q["shift"]) > 0.005 else "")
            ADD_LOG.append("บันได %s: %s" % (_d["id"], _tx)); _d["notes"].append(_tx)
        STAIR_DES.append(_d)
        for lid, a, b, wD, wL, src in _d["loads"]:
            LN[lid]["D"].append((a, b, wD, src)); LN[lid]["L"].append((a, b, wL, src))
        for lid, pos, PD, PL, src, desc in _d["pts"]:
            LN[lid]["PD"].append((pos, PD, "STAIR")); LN[lid]["PL"].append((pos, PL, "STAIR"))
        ADD_LOG.append("บันได %s %s: %d ลูกตั้ง × %.3f ม., ลูกนอน %.2f ม., กว้าง %.2f ม., ท้องบันได %.2f ม. — %s" % (
            _d["id"], _SA.TYPES[_d["g"]["type"]], _d["g"]["n"], _d["g"]["riser"], _d["g"]["tread"], _d["g"]["w"], _d["t"], "ผ่าน" if _d["ok"] else "ไม่ผ่าน"))
# roof loads: L-shaped hip roof 25 deg, eave overhang 0.60 m ; members per roof plan:
# rafters □100x50x2.3 @1.00 m (≤1.20 m), purlins □50x50x2.3 @1.00 m, ridge/hip/valley □100x50x3.2
COS = math.cos(math.radians(LOAD["slope_deg"])); TAN = math.tan(math.radians(LOAD["slope_deg"]))
SIN = math.sin(math.radians(LOAD["slope_deg"]))
SEC_RAFTER, SEC_PURLIN, SEC_RIDGE, SEC_POST, SEC_TRUSS = (5.0, 10.0, 0.23), (5.0, 5.0, 0.23), (5.0, 10.0, 0.32), (10.0, 10.0, 0.32), (5.0, 10.0, 0.32)
if STEEL_EDIT.get("rafter"): SEC_RAFTER = Sec(STEEL_EDIT["rafter"])
if STEEL_EDIT.get("purlin"): SEC_PURLIN = Sec(STEEL_EDIT["purlin"])
if STEEL_EDIT.get("ridge"): SEC_RIDGE = Sec(STEEL_EDIT["ridge"])
if STEEL_EDIT.get("post"): SEC_POST = Sec(STEEL_EDIT["post"])
if STEEL_EDIT.get("truss"): SEC_TRUSS = Sec(STEEL_EDIT["truss"])
for _k, _v in STEEL_EDIT.items():
    if _v: ADD_LOG.append("หน้าตัดเหล็ก %s: %s (กำหนดเองจากหน้าโมเดล 3D)" % ({"rafter": "จันทัน", "purlin": "แป", "ridge": "อกไก่/ตะเข้", "post": "ดั้ง", "truss": "โครงขื่อ"}.get(_k, _k), _v.get("type", "box")))
RAFTER_W = sprops(SEC_RAFTER)["w"]; PURLIN_W = sprops(SEC_PURLIN)["w"]
SP_RAFTER, SP_PURLIN = (float(ROOF_EDIT.get("sp_r", 1.0)), float(ROOF_EDIT.get("sp_p", 1.0))) if ROOF_AUTO else (1.00, 1.00)
ROOF_STEEL_SW = RAFTER_W / SP_RAFTER / COS + PURLIN_W / (SP_PURLIN * COS) + 2.0   # per plan m2 (+ hips/valley/connections)
ROOF_D = LOAD["roof_DL"] / COS + ROOF_STEEL_SW    # kg/m2 (plan)
ROOF_L = LOAD["roof_LL"]
CANOPY_D = CANOPY_L = 0.0
OV = LOAD["overhang"]
def rafter_split(run):
    """rafter on eave beam (x=0) and ridge (x=run) with overhang OV: returns (eave trib, ridge trib) per side (m)."""
    Rr = (run ** 2 / 2 - OV ** 2 / 2) / run
    return run + OV - Rr, Rr
# straight skeleton of the L-shaped plan (orthogonal -> L-infinity distance):
#   main body A-D x 1-4 : ridge x = 3.425 (y 3.425 - 5.075) ; wing B-D x 4-5 : ridge x = 4.35 (y 6.00 - 9.50)
RUN1, RUN2 = 3.425, 2.50                    # horizontal run eave beam -> ridge: main body / garage wing
XR1, XR2 = xd / 2, (xb + xd) / 2            # ridge lines x = 3.425 and 4.35
YR1a, YR1b = RUN1, y4 - RUN1                # main ridge ends y = 3.425 / 5.075
YR2b = y5 - RUN2                            # wing hip apex y = 9.50
YR2a = y4 + OV - (XR2 - xb + OV)            # valley from the inner corner meets ridge 2 at y = 6.00
E1, R1 = rafter_split(RUN1); E2, R2 = rafter_split(RUN2)
RIDGE1, RIDGE2 = 2 * R1, 2 * R2             # ridge load width (both slopes)
# roof over the columns chosen on the 3D page (box selection: ROOF_EDIT["cols"]) — a roof line belongs when all its column supports are chosen
#   (a line resting only on other roof lines belongs when those lines belong) ; no selection = the whole roof-beam level
def roof_sel_lines(cols):
    """{line id: (a, b, [support positions])} ; a chosen line is clipped to its first..last chosen column (≥ 2 chosen columns on it)"""
    rl = [l for l in LN.values() if l["level"] == Rf]
    if not cols: return {l["id"]: (l["a"], l["b"], [s_[1] for s_ in l["sups"]]) for l in rl}
    cs = set(cols); inc = {}
    for l in rl:
        pp = [s_[1] for s_ in l["sups"] if s_[0] in cs]
        if len(pp) >= 2: a_, b_ = min(pp), max(pp); inc[l["id"]] = (a_, b_, [s_[1] for s_ in l["sups"] if a_ - 1e-6 <= s_[1] <= b_ + 1e-6])
    for _ in range(3):
        for l in rl:
            if l["id"] in inc or any(s_[0] in EXTRA_COLS for s_ in l["sups"]): continue
            bs = [s_[0] for s_ in l["sups"] if s_[0] in LN]
            if bs and all(b_ in inc for b_ in bs): inc[l["id"]] = (l["a"], l["b"], [s_[1] for s_ in l["sups"]])
    return inc
ROOF_SEL_LINES = roof_sel_lines(ROOF_EDIT.get("cols"))
if ROOF_EDIT.get("cols"): ADD_LOG.append("หลังคาเฉพาะเสาที่เลือก %d ต้น (%s) → คานหลังคา %d แนว" % (len(ROOF_EDIT["cols"]), ", ".join(ROOF_EDIT["cols"][:30]), len(ROOF_SEL_LINES)))
if ROOF_EDIT.get("roofing"): ADD_LOG.append("วัสดุมุง: %s — ระยะแป %.2f ม., น้ำหนักวัสดุมุง %.0f กก./ตร.ม. (ตามลาด), LL หลังคา %.0f กก./ตร.ม." % (ROOFING_TH.get(ROOF_EDIT["roofing"], ROOF_EDIT["roofing"]), float(ROOF_EDIT.get("sp_p", 1.0)), LOAD["roof_DL"], LOAD["roof_LL"]))
ROOF_AUTO_RES = None
if ROOF_AUTO:
    import roofauto as _RA
    _rl = [dict(id=l["id"], orient=l["orient"], fixed=l["fixed"], a=ROOF_SEL_LINES[l["id"]][0], b=ROOF_SEL_LINES[l["id"]][1], sups=ROOF_SEL_LINES[l["id"]][2]) for l in LN.values() if l["level"] == Rf and l["id"] in ROOF_SEL_LINES]
    ROOF_NOTE = ""
    _RREG = [r_ for r_ in (ROOF_EDIT.get("regions") or []) if r_.get("x") and r_.get("y")] if EXPL else []
    _RFP = [r_ for r_ in (ROOF_EDIT.get("fp") or []) if r_] if EXPL else []
    if len(_RFP) > 1:                     # areas framed a few cm apart (snapped to different lines, e.g. 1.847 / 1.85): close the gap so the outline is one piece
        _vx = sorted({round(float(v_), 3) for r_ in _RFP for v_ in (r_[0], r_[2])}); _vy = sorted({round(float(v_), 3) for r_ in _RFP for v_ in (r_[1], r_[3])})
        def _snapv(v_, vs_):
            v_ = float(v_); m_ = [u_ for u_ in vs_ if abs(u_ - v_) <= 0.06]; return max(m_) if m_ else v_
        _RFP = [[_snapv(r_[0], _vx), _snapv(r_[1], _vy), _snapv(r_[2], _vx), _snapv(r_[3], _vy)] for r_ in _RFP]
    if _RFP:
        # multi-level building, one continuous roof over an L / T / U outline (edits.roof.fp = rectangles joined): hips, ridges and valleys of one
        # roof surface, seated dz above the top-level beams, which carry it directly (same generator as the single-storey roof)
        _ktop = NSTORY + 1; _dz = float(ROOF_EDIT.get("dz", 0.10)); _zs = LEVZ[_ktop] + _dz
        _rlt = [dict(id=l["id"], orient=l["orient"], fixed=l["fixed"], a=l["a"], b=l["b"], sups=[q_[1] for q_ in l["sups"]]) for l in LN.values()
                if l["level"] == F and LEV(l) == _ktop and l["mat"] != ST]
        _rg0 = _RREG[0] if _RREG else {}
        try:
            ROOF_AUTO_RES = _RA.generate(_rlt, typ=_rg0.get("type") or ROOF_EDIT.get("type", "hip"), rdir=_rg0.get("rdir") or ROOF_EDIT.get("rdir", "x"), slope=LOAD["slope_deg"], ov=OV,
                                         sp_r=SP_RAFTER, sp_p=SP_PURLIN, z_seat=_zs, qD=ROOF_D, qL=ROOF_L, shed_low=_rg0.get("shed_low") or ROOF_EDIT.get("shed_low", "y-"),
                                         post_w=sprops(SEC_POST)["w"], mrdir=ROOF_EDIT.get("mrdir", "auto"), skip=ROOF_EDIT.get("del") or (), nopost=ROOF_EDIT.get("nopost") or (),
                                         user=ROOF_EDIT.get("user") or (), h_raf=SEC_RAFTER[1] / 100.0, fp=_RFP)
            ADD_LOG.append("หลังคาเหล็กผืนเดียวตามขอบเขต %s บนคานระดับบนสุด สูงกว่าหลังคาน %.2f ม. (+%.2f)" % (
                " + ".join("X %.2f–%.2f × Y %.2f–%.2f" % tuple(_RA._rect(r_)[i] for i in (0, 2, 1, 3)) for r_ in _RFP), _dz, _zs))
        except ValueError as e_:
            ADD_LOG.append("หลังคาผืนเดียวตามขอบเขตที่กำหนด: สร้างไม่ได้ — %s" % e_)
            ROOF_AUTO_RES = _RA.generate(_rlt, typ="none", z_seat=_zs, fp=_RFP)
        GEO["z_roof_seat"] = _zs
    elif _RREG:
        # multi-level building: steel roof(s) over the areas the user framed on the top level, seated ROOF dz (≈ 0.10 m) above the top beams
        # (short posts on the beams) ; each area = its own roof from the top-level beams inside it (clipped), the results are merged
        _ktop = NSTORY + 1; _dz = float(ROOF_EDIT.get("dz", 0.10)); _zs = LEVZ[_ktop] + _dz; _parts = []
        for _ri, _rg in enumerate(_RREG):
            _x0, _x1 = sorted(map(float, _rg["x"])); _y0, _y1 = sorted(map(float, _rg["y"])); _t = 0.06; _pf = "" if _ri == 0 else "G%d-" % (_ri + 1)
            # the roof footprint is the area itself: four edge lines (pseudo "RE…") + the top-level beams inside it (posts / trusses rest on them) ;
            # the loads the roof puts on an edge go back to the real beams along that edge (or the lift-core / shear wall where a beam is cut)
            _edg = {"RE%dS" % _ri: ("x", _y0, _x0, _x1), "RE%dN" % _ri: ("x", _y1, _x0, _x1), "RE%dW" % _ri: ("y", _x0, _y0, _y1), "RE%dE" % _ri: ("y", _x1, _y0, _y1)}
            _rlr = [dict(id=k_, orient=o_, fixed=f_, a=a_, b=b_, sups=[a_, b_]) for k_, (o_, f_, a_, b_) in _edg.items()]
            for l in LN.values():
                if not (l["level"] == F and LEV(l) == _ktop and l["mat"] != ST): continue
                if any(l["orient"] == o_ and abs(l["fixed"] - f_) <= _t for o_, f_, _a, _b in _edg.values()): continue        # on an edge: the edge line stands for it
                f_, (lo_, hi_) = l["fixed"], ((_x0, _x1) if l["orient"] == "x" else (_y0, _y1))
                if not (((_y0 if l["orient"] == "x" else _x0) - _t) <= f_ <= ((_y1 if l["orient"] == "x" else _x1) + _t)): continue
                a_, b_ = max(l["a"], lo_), min(l["b"], hi_)
                if b_ - a_ < 0.30: continue
                _rlr.append(dict(id=l["id"], orient=l["orient"], fixed=f_, a=a_, b=b_, sups=[q_[1] for q_ in l["sups"] if a_ - 1e-6 <= q_[1] <= b_ + 1e-6] or [a_, b_]))
            _sk = {d_[len(_pf):] for d_ in (ROOF_EDIT.get("del") or ()) if (d_.startswith(_pf) if _pf else not re.match(r"G\d+-", d_))}
            _us = [u_ for u_ in (ROOF_EDIT.get("user") or ()) if _x0 - 0.7 <= float(u_["a"][0]) <= _x1 + 0.7 and _y0 - 0.7 <= float(u_["a"][1]) <= _y1 + 0.7]
            try:
                _r = _RA.generate(_rlr, typ=_rg.get("type") or ROOF_EDIT.get("type", "hip"), rdir=_rg.get("rdir") or ROOF_EDIT.get("rdir", "x"), slope=LOAD["slope_deg"], ov=OV,
                                  sp_r=SP_RAFTER, sp_p=SP_PURLIN, z_seat=_zs, qD=ROOF_D, qL=ROOF_L, shed_low=_rg.get("shed_low") or ROOF_EDIT.get("shed_low", "y-"),
                                  post_w=sprops(SEC_POST)["w"], mrdir=ROOF_EDIT.get("mrdir", "auto"), skip=_sk, nopost=ROOF_EDIT.get("nopost") or (), user=_us, h_raf=SEC_RAFTER[1] / 100.0)
            except ValueError as e_:
                ADD_LOG.append("หลังคาพื้นที่ %d (X %.2f–%.2f, Y %.2f–%.2f): สร้างไม่ได้ — %s (ต้องมีคานระดับบนสุดล้อมพื้นที่)" % (_ri + 1, _x0, _x1, _y0, _y1, e_)); continue
            def _real(k_, a_, b_):              # [(line id | ("W", wall), u, v)] along edge k_ between a_ and b_
                o_, f_, _a, _b = _edg[k_]; out_ = []
                for l in LN.values():
                    if l["level"] == F and LEV(l) == _ktop and l["mat"] != ST and l["orient"] == o_ and abs(l["fixed"] - f_) <= _t:
                        u_, v_ = max(a_, l["a"]), min(b_, l["b"])
                        if v_ - u_ > 1e-6: out_.append((l["id"], u_, v_))
                gaps_ = [(a_, b_)]
                for _l, u_, v_ in out_: gaps_ = [q_ for (g0, g1) in gaps_ for q_ in ((g0, min(g1, u_)), (max(g0, v_), g1)) if q_[1] - q_[0] > 1e-6]
                for g0, g1 in gaps_:
                    w_ = next((wid_ for wid_, g_ in _SWLG if g_["orient"] == o_ and abs((g_["y1"] if o_ == "x" else g_["x1"]) - f_) <= g_["t"] / 200.0 + 0.25), None)
                    out_.append((("W", w_) if w_ else None, g0, g1))
                return out_
            _L2 = []
            for lid_, u_, v_, wD_, wL_, src_ in _r["LOADS"]:
                if lid_ not in _edg: _L2.append([lid_, u_, v_, wD_, wL_, src_]); continue
                for t_, p0, p1 in _real(lid_, min(u_, v_), max(u_, v_)):
                    if t_ is None: ADD_LOG.append("หลังคาพื้นที่ %d: ขอบ %s ช่วง %.2f–%.2f ไม่มีคาน/ผนังรับ — น้ำหนักหลังคาส่วนนั้นไม่ได้ลงโครงสร้าง (เพิ่มคานขอบ)" % (_ri + 1, lid_[-1], p0, p1)); continue
                    if isinstance(t_, tuple): g_ = SW_GRAV.setdefault(t_[1], [0.0, 0.0]); g_[0] += wD_ * (p1 - p0); g_[1] += wL_ * (p1 - p0); continue
                    _L2.append([t_, p0, p1, wD_, wL_, src_])
            _r["LOADS"] = _L2
            _P2 = []
            for q_ in _r["PTS"]:
                lid_, pos_ = q_[0], q_[1]
                if lid_ not in _edg: _P2.append(q_); continue
                hit_ = [t_ for t_, p0, p1 in _real(lid_, pos_ - 0.05, pos_ + 0.05) if t_ is not None]
                if not hit_: ADD_LOG.append("หลังคาพื้นที่ %d: จุดรับ %s ที่ %.2f ไม่มีคาน/ผนังรับ" % (_ri + 1, lid_[-1], pos_)); continue
                if isinstance(hit_[0], tuple): g_ = SW_GRAV.setdefault(hit_[0][1], [0.0, 0.0]); g_[0] += q_[2]; g_[1] += q_[3]; continue
                _P2.append((hit_[0],) + tuple(q_[1:]))
            _r["PTS"] = _P2
            for t_ in _r["trusses"]:
                for k2 in ("la", "lb"):
                    if t_.get(k2) in _edg:
                        hit_ = [h_ for h_, p0, p1 in _real(t_[k2], t_["pa"][1] - 0.05, t_["pa"][1] + 0.05) if isinstance(h_, str)]
                        t_[k2] = hit_[0] if hit_ else t_[k2]
            if _pf:
                for m_ in _r["MEM"]: m_["id"] = _pf + m_["id"]
                for t_ in _r["trusses"]: t_["id"] = _pf + t_["id"]
            _parts.append((_rg, _r))
            ADD_LOG.append("หลังคาเหล็กพื้นที่ %d: %s X %.2f–%.2f × Y %.2f–%.2f บนคาน%s สูงกว่าหลังคาน %.2f ม. (+%.2f) ; คานรับ %s" % (
                _ri + 1, _r["stats"].get("type_th", ""), _x0, _x1, _y0, _y1, LEVNAME.get(_ktop, "ระดับ %d" % _ktop) if isinstance(LEVNAME, dict) else "ระดับบนสุด", _dz, _zs, ", ".join(sorted({q_[0] for q_ in _r["LOADS"]} | {q_[0] for q_ in _r["PTS"]}))))
        if not _parts:
            ROOF_AUTO_RES = _RA.generate([], typ="none", z_seat=_zs)
        else:
            _R0 = _parts[0][1]; ROOF_AUTO_RES = dict(_R0)
            for k_ in ("MEM", "TRIS", "LOADS", "PTS", "posts", "trusses", "creases"): ROOF_AUTO_RES[k_] = [x_ for _g, r_ in _parts for x_ in r_.get(k_, [])]
            ROOF_AUTO_RES["geom"] = dict(_R0["geom"]); [ROOF_AUTO_RES["geom"].__setitem__(k_, [x_ for _g, r_ in _parts for x_ in r_["geom"].get(k_, [])]) for k_ in ("ridges", "hips", "valleys", "hips_all")]
            ROOF_AUTO_RES["outlines"] = [r_["outline"] for _g, r_ in _parts]; ROOF_AUTO_RES["bases"] = [r_["base"] for _g, r_ in _parts]
            _st = dict(_R0["stats"])
            for k_ in ("run_max", "crease_span_max", "crease_w_max", "crease_M_max", "crease_M_span", "post_L_max", "post_P_max", "plate_M_max", "plate_span"):
                if k_ in _st: _st[k_] = max(float(r_["stats"].get(k_) or 0.0) for _g, r_ in _parts)
            for k_ in ("area", "base_area", "n_rafter", "n_post", "n_truss", "n_plate", "n_user"):
                if k_ in _st: _st[k_] = sum(r_["stats"].get(k_) or 0 for _g, r_ in _parts)
            _st["rect"] = all(r_["stats"].get("rect") for _g, r_ in _parts); _st["regions"] = len(_parts)
            ROOF_AUTO_RES["stats"] = _st
            class _MultiRoof:                     # z of the roof surface at a plan point: the area whose outline holds it
                def __init__(self, parts): self.parts = parts
                def z(self, p):
                    for _g, r_ in self.parts:
                        if r_["roof"] is not None and _RA.inside(p, r_["outline"]): return r_["roof"].z(p)
                    return min(self.parts, key=lambda q_: min(math.hypot(p[0] - v_[0], p[1] - v_[1]) for v_ in q_[1]["outline"]))[1]["roof"].z(p)
            ROOF_AUTO_RES["roof"] = _MultiRoof(_parts)
        GEO["z_roof_seat"] = _zs
    else:
        _ra_kw = dict(rdir=ROOF_EDIT.get("rdir", "x"), slope=LOAD["slope_deg"], ov=OV,
                                 sp_r=SP_RAFTER, sp_p=SP_PURLIN, z_seat=GEO["z_roof"], qD=ROOF_D, qL=ROOF_L,
                                 shed_low=ROOF_EDIT.get("shed_low", "y-"), post_w=sprops(SEC_POST)["w"], mrdir=ROOF_EDIT.get("mrdir", "auto"),
                                 skip=ROOF_EDIT.get("del") or (), nopost=ROOF_EDIT.get("nopost") or (), user=ROOF_EDIT.get("user") or (), h_raf=SEC_RAFTER[1] / 100.0)
        _ra_typ = "none" if FLAT_ON else ROOF_EDIT.get("type", "hip")
        # columns that reach the roof (not cut at the floor / pedestal only / deleted ; only the chosen ones when the roof is limited to some columns)
        _xc0 = set(_E0.get("delCols") or []) | set(_E0.get("delColTop") or []) | set(NO_UPPER)
        ROOF_COLS = [(c_, EXTRA_COLS[c_][0], EXTRA_COLS[c_][1]) for c_ in COLS if c_ in EXTRA_COLS and c_ not in _xc0 and (not ROOF_EDIT.get("cols") or c_ in ROOF_EDIT["cols"])]
        ROOF_FP0 = _RA.default_fp(_rl, ROOF_COLS) if _rl or ROOF_COLS else []
        _fp = [r_ for r_ in (ROOF_EDIT.get("fp") or []) if r_] or ROOF_FP0
        _ra_kw.update(fp=_fp or None, cols=ROOF_COLS, bare=bool(ROOF_EDIT.get("bare")))
        if ROOF_EDIT.get("fp"): ADD_LOG.append("ขอบเขตหลังคา (กำหนดเอง): " + " + ".join("X %.2f–%.2f × Y %.2f–%.2f" % tuple(_RA._rect(r_)[i] for i in (0, 2, 1, 3)) for r_ in _fp))
        if ROOF_EDIT.get("bare"): ADD_LOG.append("หลังคาโหมดวาดเอง: สร้างเฉพาะผิวหลังคา อกไก่/ตะเข้ และคานเหล็กขอบ — จันทัน แป คานรับจันทัน เสาดั้ง ใช้ชิ้นที่ผู้ใช้วาด")
        try: ROOF_AUTO_RES = _RA.generate(_rl, typ=_ra_typ, **_ra_kw)
        except ValueError as _e:                  # no closed roof outline from the roof beams (e.g. a misread plan) → no auto roof instead of stopping the whole run
            if _ra_typ == "none": raise
            _ra_kw["fp"] = None
            ADD_LOG.append("หลังคาอัตโนมัติ: %s — ไม่สร้างโครงหลังคา (ตรวจมาตราส่วน/คานหลังคาจากแบบ แล้วเลือกรูปแบบหลังคาในหน้าโมเดลอีกครั้ง)" % _e)
            ROOF_AUTO_RES = _RA.generate(_rl, typ="none", **_ra_kw)
    ROOF_AUTO_RES.setdefault("fp0", globals().get("ROOF_FP0") or []); ROOF_AUTO_RES.setdefault("rcols", [list(c_) for c_ in (globals().get("ROOF_COLS") or [])])
    for _lv, _m in (ROOF_AUTO_RES["stats"].get("check") or []):
        if _lv in ("ng", "warn"): ADD_LOG.append("ตรวจความครบของโครงหลังคา: %s%s" % ("✗ " if _lv == "ng" else "⚠ ", _m))
    if ROOF_EDIT.get("nopost"): ADD_LOG.append("ลบเสาดั้ง %d ต้น (น้ำหนักถ่ายไปจุดรองรับข้างเคียง)" % len(ROOF_EDIT["nopost"]))
    if ROOF_EDIT.get("user"): ADD_LOG.append("ชิ้นส่วนหลังคาที่ผู้ใช้วาด %d ชิ้น: %s" % (len(ROOF_EDIT["user"]), ", ".join("%s(%s)" % (u.get("id"), u.get("kind")) for u in ROOF_EDIT["user"][:20])))
    if ROOF_EDIT.get("del"): ADD_LOG.append("ลบชิ้นส่วนหลังคา %d ชิ้น: %s" % (len(ROOF_EDIT["del"]), ", ".join(ROOF_EDIT["del"][:20])))
    if ROOF_EDIT.get("type") == "none": ADD_LOG.append("ลบโครงหลังคาเหล็กทั้งหมด (ไม่มีน้ำหนักหลังคาลงคานหลังคา)")
    ROOF_TRIB = {}; ROOF_LOADS = list(ROOF_AUTO_RES["LOADS"])
    for lid, a, b, wD, wL, src in ROOF_LOADS:
        LN[lid]["D"].append((a, b, wD, src)); LN[lid]["L"].append((a, b, wL, src))
        ROOF_TRIB.setdefault(lid, []).append((a, b, wD, wL, src))
    CS_W = sprops(SEC_POST)["w"]
    ROOF_PTS = list(ROOF_AUTO_RES["PTS"])
    TRUSSES = [dict(id=t["id"], y=t["pa"][1], xa=t["pa"][0], xb=t["pb"][0], xc=t["pc"][0], pa=t["pa"], pb=t["pb"], pc=t["pc"], zc=t["zc"],
                    la=t["la"], lb=t["lb"], PD=t["PD"], PL=t["PL"], span=t["span"]) for t in ROOF_AUTO_RES["trusses"]]
    TRUSS_X = []
    _st = ROOF_AUTO_RES["stats"]
    RUN1 = RUN2 = max(_st["run_max"], 0.5); L1 = L2max_auto = max(_st["crease_M_span"], 0.5)
    RIDGE1 = RIDGE2 = 8 * _st["crease_M_max"] / L1 ** 2 / max(ROOF_D + ROOF_L, 1e-6)      # equivalent load width giving the governing segment moment
    E1, R1 = rafter_split(RUN1); E2, R2 = E1, R1
    XR1 = XR2 = YR1a = YR1b = YR2a = YR2b = 0.0
else:
    ROOF_TRIB = {}
    ROOF_LOADS = [  # (line, a, b, wD, wL, src)
        ("R-A", y1, y4, ROOF_D * E1, ROOF_L * E1, "ROOF"),
        ("R-1", xa, xd, ROOF_D * E1, ROOF_L * E1, "ROOF"),
        ("R-D", y1, YR2a, ROOF_D * E1, ROOF_L * E1, "ROOF"), ("R-D", YR2a, y5, ROOF_D * E2, ROOF_L * E2, "ROOF"),
        ("R-4", xa, xb, ROOF_D * E1, ROOF_L * E1, "ROOF"),
        ("R-B", y4, y5, ROOF_D * E2, ROOF_L * E2, "ROOF"),
        ("R-5", xb, xd, ROOF_D * E2, ROOF_L * E2, "ROOF"),
    ]
    ROOF_LOADS = [r_ for r_ in ROOF_LOADS if r_[0] in LN]
    for lid, a, b, wD, wL, src in ROOF_LOADS:
        LN[lid]["D"].append((a, b, wD, src)); LN[lid]["L"].append((a, b, wL, src))
        ROOF_TRIB.setdefault(lid, []).append((a, b, wD, wL, src))
    CS_W = sprops(SEC_POST)["w"]
    def ridge_P(width, trib, extra=0.0, sw=0.0):
        return ROOF_D * (width * trib + extra) + sw, ROOF_L * (width * trib + extra)
    ROOF_PTS = []   # (line, pos, PD, PL, src, desc)
    L1 = YR1b - YR1a
    for lid, pos, width, trib, extra, desc in [
            ("R-C", YR1a, RIDGE1, L1 / 2, R1 ** 2, "ดั้ง CS ยอดปั้นหยาแนว 1 (ปลายอกไก่ x = 3.425)"),
            ("R-C", YR1b, RIDGE1, L1 / 2, R1 ** 2, "ดั้ง CS ปลายอกไก่/จุดต่อตะเข้สัน (y = 5.075)"),
            ("R-4", XR2, RIDGE2, (YR2b - YR2a) / 2 + 0.0, 0.0, "ดั้ง CS รับอกไก่ปีกโรงจอดรถ (x = 4.35)")]:
        PD, PL = ridge_P(width, trib, extra, CS_W * 1.5)
        ROOF_PTS.append((lid, pos, PD, PL, "CS", desc))
    # assumed king-post trusses (not shown on the roof plan): support ridge 2 ends (valley junction y = 6.00, hip apex y = 9.50)
    TRUSSES = [dict(id="TR1", y=YR2a, xa=xa, xb=xd, xc=XR2, la="R-A", lb="R-D", trib=(y4 - YR2a) / 2, extra=R2 ** 2 + R1 ** 2 / 2),
               dict(id="TR2", y=YR2b, xa=xb, xb=xd, xc=XR2, la="R-B", lb="R-D", trib=(YR2b - y4) / 2, extra=R2 ** 2)]
    TRUSS_X = [(t["y"], t["trib"]) for t in TRUSSES]
    for t in TRUSSES:
        PD, PL = ridge_P(RIDGE2, t["trib"], t["extra"], 45.0)
        t["PD"], t["PL"] = PD, PL
        fa = (t["xb"] - t["xc"]) / (t["xb"] - t["xa"])
        for lid, f in ((t["la"], fa), (t["lb"], 1 - fa)):
            ROOF_PTS.append((lid, t["y"], PD * f, PL * f, "TR", "โครงขื่อ-ดั้ง %s (สมมติ) ที่ y = %.2f" % (t["id"], t["y"])))
    for t in TRUSSES: t.update(pa=(t["xa"], t["y"]), pb=(t["xb"], t["y"]), pc=(t["xc"], t["y"]), span=t["xb"] - t["xa"])
ROOF_PTS = [r_ for r_ in ROOF_PTS if r_[0] in LN]
for lid, pos, PD, PL, src, desc in ROOF_PTS:
    LN[lid]["PD"].append((pos, PD, src)); LN[lid]["PL"].append((pos, PL, src))
# ---------------------------------------------------------------- EDITS FROM 3D MODEL PAGE (optional)
import os
for _lid, _was, _g in MIXED_MARKS: ADD_LOG.append("แนว %s มีหลายเบอร์ในแบบ (%s) — ใช้ %s ทั้งแนว" % (_lid, _was, _g))
EDIT_LOG = list(ADD_LOG)
def _span_range(span_id):
    lid, k = span_id.rsplit("-", 1); l = LN[lid]; k = int(k) - 1
    return lid, l["sups"][k][1], l["sups"][k + 1][1]
def _span_ok(span_id):
    try:
        lid, k = span_id.rsplit("-", 1); return lid in LN and 0 <= int(k) - 1 < len(LN[lid]["sups"]) - 1
    except (ValueError, TypeError): return False
for _key in ("sec",):                                   # edits of a span whose beam line is gone (deleted on the plan page / re-split) are dropped, reported
    _gone = [q_ for q_ in (EDITS.get(_key) or {}) if not _span_ok(q_)]
    for q_ in _gone: EDITS[_key].pop(q_); EDIT_LOG.append("หน้าตัดที่แก้ไว้ของคาน %s ไม่ใช้แล้ว — ไม่มีช่วงคานนี้ในโมเดล (ถูกลบ/แบ่งใหม่)" % q_)
_gone = [q_ for q_ in (EDITS.get("del") or {}) if q_.rsplit("-", 1)[0] not in LN]
for q_ in _gone: EDITS["del"].pop(q_); EDIT_LOG.append("การลบน้ำหนัก %s ไม่ใช้แล้ว — ไม่มีคานนี้ในโมเดล" % q_)
for sid_, v in EDITS.get("sec", {}).items():          # self-weight correction when b/h changed
    lid, x1, x2 = _span_range(sid_); l = LN[lid]
    dsw = v["b"] / 100 * v["h"] / 100 * MAT["gamma_c"] - l["sw"]
    if abs(dsw) > 1e-6: l["D"].append((x1, x2, dsw, "SW")); EDIT_LOG.append("%s: หน้าตัด %dx%d ซม. (ปรับน้ำหนักคาน %+.0f กก./ม.)" % (sid_, v["b"], v["h"], dsw))
for item_id, ranges in EDITS.get("del", {}).items():   # removed parts of base loads
    lid, ck = item_id.rsplit("-", 1); case, k = ck[0], int(ck[1:]); l = LN[lid]
    lst = l["D"] if case == "D" else l["L"]
    it = lst[k]; pieces = [(it[0], it[1])]
    for a, b in ranges:
        new = []
        for p, q in pieces:
            if a > p + 1e-6: new.append((p, min(a, q)))
            if b < q - 1e-6: new.append((max(b, p), q))
        pieces = [(p, q) for p, q in new if q - p > 1e-6]
    rest = tuple(it[2:])
    lst[k] = (pieces[0][0], pieces[0][1]) + rest if pieces else (it[0], it[0], 0.0) + rest[1:]
    for p, q in pieces[1:]: lst.append((p, q) + rest)
    EDIT_LOG.append("%s: ลบน้ำหนัก %s ช่วง %s" % (lid, it[3] if len(it) > 3 else case, ", ".join("%.2f–%.2f" % tuple(r) for r in ranges)))
for u in EDITS.get("user", []):                       # user loads
    l = LN[u["line"]]
    if u["kind"] == "u":
        (l["D"] if u["case"] == "D" else l["L"]).append((u["s1"], u["s2"], u["w"], "USER"))
        EDIT_LOG.append("%s: เพิ่ม %s uniform %.0f กก./ม. ช่วง %.2f–%.2f ม." % (u["line"], "DL" if u["case"] == "D" else "LL", u["w"], u["s1"], u["s2"]))
    else:
        src = "USER-" + u["id"]
        l["PD"].append((u["pos"], u["P"] if u["case"] == "D" else 0.0, src)); l["PL"].append((u["pos"], u["P"] if u["case"] == "L" else 0.0, src))
        EDIT_LOG.append("%s: เพิ่ม %s point load %.0f กก. ที่ %.2f ม." % (u["line"], "DL" if u["case"] == "D" else "LL", u["P"], u["pos"]))

# ---------------------------------------------------------------- BEAM SOLVER
DEL_SPANS = set(EDITS.get("delSpans") or [])          # single spans deleted on the 3D page: the rest of the line stays, split at the span's supports
_XGAP = set()                                          # spans removed on one upper floor only (6C, set while that floor is solved)
def line_gaps(l):
    sx = [s_[1] for s_ in l["sups"]]; out = []
    for k in range(len(sx) - 1):
        if "%s-%d" % (l["id"], k + 1) in DEL_SPANS or "%s-%d" % (l["id"], k + 1) in _XGAP:
            out.append((min(l["a"], sx[0]) if k == 0 else sx[k], max(l["b"], sx[k + 1]) if k == len(sx) - 2 else sx[k + 1]))
    return out

def solve_line(l, Dseg, Lseg, PD, PL, pins=(), free=()):
    """Continuous beam with pinned supports. Returns dict with x, V, M for D and each L-span.
    Deleted spans (line_gaps): their elements carry no stiffness and no load, their inner nodes are restrained — same rule as the page."""
    sx = [s[1] for s in l["sups"]]
    GAP = line_gaps(l); in_gap = lambda x: any(g[0] + 1e-6 < x < g[1] - 1e-6 for g in GAP)
    PD = [p for p in PD if not in_gap(p[0])]; PL = [p for p in PL if not in_gap(p[0])]
    a, b = l["a"], l["b"]
    pts = set(np.round(np.linspace(a, b, int((b - a) / 0.025) + 1), 4))
    for s in sx: pts.add(round(s, 4))
    for seg in Dseg + Lseg: pts.add(round(seg[0], 4)); pts.add(round(seg[1], 4))
    for p in PD + PL: pts.add(round(p[0], 4))
    spec = {round(v, 4) for v in [a, b] + list(sx) + [g[0] for g in Dseg + Lseg] + [g[1] for g in Dseg + Lseg] + [p[0] for p in PD + PL]}
    specA = np.array(sorted(spec))
    # drop grid nodes closer than 5 mm to a support / load point (very short elements make the stiffness matrix ill-conditioned) — same mesh rule as the page
    xs = np.array(sorted(p for p in pts if a - 1e-9 <= p <= b + 1e-9 and (p in spec or np.min(np.abs(specA - p)) >= 0.005))); n = len(xs)
    ndof = 2 * n
    K = np.zeros((ndof, ndof))
    sup_nodes = [int(np.argmin(abs(xs - s))) for s in sx]
    ns = len(sx); act = [i for i in range(ns) if i not in set(free)]
    hn = set(sup_nodes[i] for i in pins if 0 < i < ns - 1 and i not in set(free))   # released interior supports -> hinge (M = 0)
    root_fix = []                                                                  # cantilever on a single remaining support -> fixed root
    if free and len(act) == 1: root_fix = [sup_nodes[act[0]]]; hn.discard(sup_nodes[act[0]])
    actE = [not in_gap((xs[i] + xs[i + 1]) / 2) for i in range(n - 1)]
    if GAP:                                                                        # a part cut off by a deleted span that keeps one support (a cantilever left beside the gap) → fixed root there
        sn_ = [sup_nodes[i] for i in act]; i_ = 0
        while i_ < n - 1:
            if not actE[i_]: i_ += 1; continue
            j_ = i_
            while j_ < n - 1 and actE[j_]: j_ += 1
            on_ = sorted({q_ for q_ in sn_ if i_ <= q_ <= j_})
            if len(on_) == 1 and on_[0] not in root_fix: root_fix.append(on_[0]); hn.discard(on_[0])
            i_ = j_
    rel = [2 if (i + 1) in hn else (1 if i in hn else 0) for i in range(n - 1)]
    eir = [span_EIrel(l, (xs[i] + xs[i + 1]) / 2) if actE[i] else 0.0 for i in range(n - 1)]       # relative EI per element (edited spans ; 0 in a deleted span)
    for i in range(n - 1):
        h = xs[i + 1] - xs[i]
        if rel[i] == 2: k = np.array([[3, 3 * h, -3, 0], [3 * h, 3 * h * h, -3 * h, 0], [-3, -3 * h, 3, 0], [0, 0, 0, 0]]) / h ** 3
        elif rel[i] == 1: k = np.array([[3, 0, -3, 3 * h], [0, 0, 0, 0], [-3, 0, 3, -3 * h], [3 * h, 0, -3 * h, 3 * h * h]]) / h ** 3
        else: k = np.array([[12, 6 * h, -12, 6 * h], [6 * h, 4 * h * h, -6 * h, 2 * h * h],
                            [-12, -6 * h, 12, -6 * h], [6 * h, 2 * h * h, -6 * h, 4 * h * h]]) / h ** 3
        idx = [2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 3]
        K[np.ix_(idx, idx)] += k * eir[i]
    fixed = [2 * sup_nodes[i] for i in act] + [2 * j + 1 for j in sorted(hn)] + [2 * j + 1 for j in root_fix]
    for j in range(n):                                                             # nodes with no active element (deleted span) are restrained
        if not ((j > 0 and actE[j - 1]) or (j < n - 1 and actE[j])): fixed += [2 * j, 2 * j + 1]
    fixed = sorted(set(fixed))
    free = [d for d in range(ndof) if d not in fixed]
    Kff = K[np.ix_(free, free)]
    _cb = None
    try:                                  # banded Cholesky once per line (bandwidth ≤ 3 dof), reused by every load case — same answer as the dense solve
        import scipy.linalg as _sla
        _bw = 3; _ab = np.zeros((_bw + 1, Kff.shape[0]))
        for k_ in range(_bw + 1): _ab[_bw - k_, k_:] = np.diag(Kff, k_)
        if np.abs(np.triu(Kff, _bw + 1)).max(initial=0.0) == 0.0: _cb = _sla.cholesky_banded(_ab)
    except Exception: _cb = None

    def case(segs, pls):
        wmid = np.zeros(n - 1)
        xm = (xs[:-1] + xs[1:]) / 2
        for (s1, s2, w, *_r) in segs:
            wmid += np.where((xm >= s1) & (xm <= s2), w, 0.0)
        wmid = np.where(np.array(actE), wmid, 0.0)
        Fv = np.zeros(ndof)
        for i in range(n - 1):
            h = xs[i + 1] - xs[i]; w = wmid[i]
            if rel[i] == 2: fe = [5 * w * h / 8, w * h * h / 8, 3 * w * h / 8, 0.0]
            elif rel[i] == 1: fe = [3 * w * h / 8, 0.0, 5 * w * h / 8, -w * h * h / 8]
            else: fe = [w * h / 2, w * h * h / 12, w * h / 2, -w * h * h / 12]
            Fv[[2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 3]] += -np.array(fe)
        P = np.zeros(n)
        for (xp, Pv, *_r) in pls:
            j = int(np.argmin(abs(xs - xp))); P[j] += Pv; Fv[2 * j] -= Pv
        u = np.zeros(ndof)
        u[free] = _sla.cho_solve_banded((_cb, False), Fv[free]) if _cb is not None else np.linalg.solve(Kff, Fv[free])
        R = np.array([(K @ u - Fv)[2 * j] if i in act else 0.0 for i, j in enumerate(sup_nodes)])
        Rn = np.zeros(n)
        for j, r in zip(sup_nodes, R): Rn[j] += r
        Mroot = {j: (K @ u - Fv)[2 * j + 1] for j in root_fix}
        # statics
        Vr = np.zeros(n); Vl = np.zeros(n); M = np.zeros(n)
        V = 0.0; Mc = 0.0
        for i in range(n):
            Vl[i] = V
            V = V + Rn[i] - P[i]
            Vr[i] = V
            if i in Mroot:                       # fixed root: moment jumps here -> keep the side with the larger hogging (root at either end)
                Mb_ = Mc; Mc = Mc - Mroot[i]; M[i] = Mb_ if abs(Mb_) > abs(Mc) else Mc
            else: M[i] = Mc
            if i < n - 1:
                h = xs[i + 1] - xs[i]; w = wmid[i]
                Mc = Mc + V * h - w * h * h / 2
                V = V - w * h
        return dict(V_l=Vl, V_r=Vr, M=M, R=R, v=u[0::2].copy())

    out = dict(x=xs, sups=sx, sup_nodes=sup_nodes)
    out["D"] = case(Dseg, PD)
    # live load span cases (pattern loading)
    bounds = [a] + sx[1:-1] + [b] if len(sx) >= 2 else [a, b]
    # span boundaries: between consecutive supports; cantilever parts join end spans
    edges = [a] + list(sx[1:-1]) + [b]
    Lcases = []
    for k in range(len(edges) - 1):
        e1, e2 = edges[k], edges[k + 1]
        segs = []
        for (s1, s2, w, *r) in Lseg:
            o1, o2 = max(s1, e1), min(s2, e2)
            if o2 > o1 + 1e-9: segs.append((o1, o2, w))
        pls = [p for p in PL if (e1 - 1e-9 <= p[0] < e2 - 1e-9) or (k == len(edges) - 2 and abs(p[0] - e2) < 1e-9)]
        Lcases.append(case(segs, pls))
    out["Lc"] = Lcases
    out["Lfull"] = case(Lseg, PL)
    MD = out["D"]["M"]; ML = np.array([c["M"] for c in Lcases])
    out["Mu_max"] = KD * MD + KL * np.clip(ML, 0, None).sum(0)
    out["Mu_min"] = KD * MD + KL * np.clip(ML, None, 0).sum(0)
    if D14: out["Mu_max"] = np.maximum(out["Mu_max"], D14 * MD); out["Mu_min"] = np.minimum(out["Mu_min"], D14 * MD)
    for side in ("V_l", "V_r"):
        VD = out["D"][side]; VL = np.array([c[side] for c in Lcases])
        out["Vu_max_" + side] = KD * VD + KL * np.clip(VL, 0, None).sum(0)
        out["Vu_min_" + side] = KD * VD + KL * np.clip(VL, None, 0).sum(0)
        if D14: out["Vu_max_" + side] = np.maximum(out["Vu_max_" + side], D14 * VD); out["Vu_min_" + side] = np.minimum(out["Vu_min_" + side], D14 * VD)
    out["Ms"] = MD + out["Lfull"]["M"]
    out["Mu_full"] = KD * MD + KL * out["Lfull"]["M"]
    out["Vs_r"] = out["D"]["V_r"] + out["Lfull"]["V_r"]
    out["RD"] = out["D"]["R"]; out["RL"] = out["Lfull"]["R"]
    # pattern envelope of reactions
    RLc = np.array([c["R"] for c in Lcases])
    out["RLmax"] = np.clip(RLc, 0, None).sum(0)
    return out

def _pw_tgt(sid):                  # "PW:<pool>:<side S|N|W|E>" = a beam end resting on the top of a pool wall → the beam PB under that wall
    if not str(sid).startswith("PW:"): return None
    q_ = str(sid).split(":"); r_ = next((p_ for p_ in POOLS if p_["id"] == q_[1]), None) if len(q_) >= 3 else None
    if not r_ or q_[2] not in ("S", "N", "W", "E"): return None
    o_, f_ = ("x", r_["y"][0 if q_[2] == "S" else 1]) if q_[2] in ("S", "N") else ("y", r_["x"][0 if q_[2] == "W" else 1])
    return next((i_ for i_ in (r_.get("low_lines") or []) if i_ in LN and LN[i_]["orient"] == o_ and abs(LN[i_]["fixed"] - f_) < 0.02), None)
PW_HITS = []
def _solve_order(ids):              # a line is solved before every line it rests on (its reactions become point loads there)
    out, seen = [], set()
    def visit(i, stack=()):
        if i in seen or i in stack: return
        for j in [m["id"] for m in LINES if m["id"] in ids and any(s_[0] == i or _pw_tgt(s_[0]) == i for s_ in m["sups"])]: visit(j, stack + (i,))
        seen.add(i); out.append(i)
    for i in ids: visit(i)
    return out
for p_ in POOLS:                 # removed rim spans (rim_del): their slab / wall / user loads go down the wall onto the PB under it
    for rd_ in (p_.get("rim_del") or []):
        t_ = _pw_tgt("PW:%s:%s" % (p_["id"], rd_["side"]))
        if not t_: p_["checks"].append(("ลบคานขอบด้าน %s: ไม่พบคาน PB ใต้ผนัง" % rd_["side"], False)); p_["ok"] = False; continue
        T_ = LN[t_]; srcs_ = set()
        for lid_, a_, b_ in rd_["seg"]:
            l = LN.get(lid_)
            if not l: continue
            for key_ in ("D", "L"):
                keep_ = []
                for it_ in l[key_]:
                    u0_, u1_ = max(it_[0], a_), min(it_[1], b_)
                    if it_[3] == "SW" or u1_ - u0_ <= 1e-6: keep_.append(it_); continue
                    T_[key_].append((u0_, u1_) + tuple(it_[2:])); srcs_.add(str(it_[3]))
                    if it_[0] < u0_ - 1e-6: keep_.append((it_[0], u0_) + tuple(it_[2:]))
                    if it_[1] > u1_ + 1e-6: keep_.append((u1_, it_[1]) + tuple(it_[2:]))
                l[key_] = keep_
            for key_ in ("PD", "PL"):
                mv_ = [q_ for q_ in l[key_] if a_ + 1e-6 < q_[0] < b_ - 1e-6]
                T_[key_] += mv_; l[key_] = [q_ for q_ in l[key_] if q_ not in mv_]; srcs_ |= {str(q_[2]) for q_ in mv_}
        rd_["to"] = t_; rd_["loads"] = sorted(srcs_)
        if srcs_: p_["notes"].append("ด้าน %s: น้ำหนัก %s ย้ายจากคานขอบลงคาน %s" % (rd_["side"], ", ".join(sorted(srcs_)), t_))
_PBI = {i_ for p_ in POOLS for i_ in (p_.get("low_lines") or [])}     # pool beams last: beams drawn onto a pool wall rest on them
ORDER = _solve_order([l["id"] for l in LINES if l["level"] == Rf]) + _solve_order([l["id"] for l in LINES if l["level"] == MID and l["id"] not in _PBI]) + \
        [x_ for k_ in sorted({LEV(l) for l in LINES if l["level"] == F and LEV(l) > 1}, reverse=True) for x_ in _solve_order([l["id"] for l in LINES if l["level"] == F and LEV(l) == k_])] + \
        _solve_order([l["id"] for l in LINES if l["level"] == F and LEV(l) == 1]) + _solve_order([l["id"] for l in LINES if l["id"] in _PBI])   # roof first: a column standing on a ground beam passes its load down
# user-added beams (ADDED_LINES) are in LINES already and ordered by their supports above
ORDER = [x for x in ORDER if x in LN]
assert sorted(ORDER) == sorted(LN), set(LN) ^ set(ORDER)
RES = {}
COL_LOAD = {c: dict(roofD=0.0, roofL=0.0, floorD=0.0, floorL=0.0, beams=[], lv={}) for c in COLS}     # lv {level k ≥ 2: [D, L]} (6D explicit levels)
# columns standing on ground beams (pedestal + footing removed): column load → point load on the floor beam(s) through the point, shared equally
_PLC = json.load(open(P_DIR + "/planted.json")) if os.path.exists(P_DIR + "/planted.json") else {}
PLANT_T = {}; PLANT_SEC = {}
for c in PLANTED:
    x_, y_ = cxy(c)
    PLANT_T[c] = [l["id"] for l in LINES if l["level"] == F and LEV(l) == PLANT_BASE.get(c, 1) and l["mat"] != ST and abs((y_ if l["orient"] == "x" else x_) - l["fixed"]) <= 0.02 and l["a"] - 0.02 <= (x_ if l["orient"] == "x" else y_) <= l["b"] + 0.02]
    if not PLANT_T[c]: ADD_LOG.append("เสา %s ไม่มีคานคอดินรองรับใต้เสา — น้ำหนักเสาไม่ถูกถ่ายลง (เพิ่มคานหรือคืนตอม่อ)" % c)
    _ce = (EDITS.get("col") or {}).get(c); bh_ = (_ce["b"], _ce["h"]) if _ce else tuple(_PLC.get(c, (20, 20))); PLANT_SEC[c] = bh_
    sw_ = bh_[0] * bh_[1] / 1e4 * MAT["gamma_c"] * (COLH.get(c) or ((LEVZ[COLTOP(c)] - LEVZ[PLANT_BASE[c]]) if (EXPL and c in PLANT_BASE) else GEO["col_h"]))
    for lid in PLANT_T[c]:
        l = LN[lid]; l["PD"].append((x_ if l["orient"] == "x" else y_, sw_ / len(PLANT_T[c]), "COL-" + c))
# ---------------------------------------------------------------- CURVED BEAMS (3D page "curves"; curvebeam.py) — analysis + loads to the supports
import curvebeam as CBM
CBEAMS = []
for _cb in (EDITS.get("curves") or []):
    if _cb.get("deleted"): continue
    try:
        _lv = _cb.get("level", F); _g = CBM.geom(tuple(_cb["p1"]), tuple(_cb["p2"]), float(_cb["x"]), int(_cb.get("side", 1)))
        _ends = []
        for _p in (_cb["p1"], _cb["p2"]):
            _c = next((c for c in COLS if c not in DEL_COLS and math.hypot(cxy(c)[0] - _p[0], cxy(c)[1] - _p[1]) <= 0.25 and (_lv == F or c not in NO_UPPER)), None)
            if _c: _ends.append(("col", _c, None)); continue
            _l = next((l for l in LINES if l["id"] in LN and l["level"] == _lv and (_lv != MID or abs(l.get("z", 0) - float(_cb.get("z", 0))) < 0.03)
                       and abs((_p[1] if l["orient"] == "x" else _p[0]) - l["fixed"]) <= 0.05 and l["a"] - 0.02 <= (_p[0] if l["orient"] == "x" else _p[1]) <= l["b"] + 0.02), None)
            if _l: _ends.append(("beam", _l["id"], _p[0] if _l["orient"] == "x" else _p[1])); continue
            raise ValueError("ปลายคานที่ (%.2f, %.2f) ไม่อยู่บนเสาหรือคาน" % tuple(_p))
        b_, h_ = float(_cb.get("b", 20)), float(_cb.get("h", 40))
        EI_, GJ_ = CBM.props(b_, h_, MAT["Ec"]); _r = CBM.solve(_g["pts"], EI_, GJ_, ("fix", "fix"))     # monolithic ends: bending + torsion fixed
        sw_ = b_ * h_ / 1e4 * MAT["gamma_c"]; wall_ = float(_cb.get("wall", 0) or 0)
        _sl = _cb.get("slab") or {}; _son = bool(_sl.get("on")); _sk = _sl.get("kind", "twoway") if _son else None
        _t = float(_sl.get("t", 0.10)); _qD = float(_sl.get("DL", _t * MAT["gamma_c"] + LOAD["SDL"])); _qL = float(_sl.get("LL", LOAD["LL"] if _lv != Rf else LOAD["roof_LL"]))
        # slab between the chord and the arc: half to the arc beam, half to a straight beam on the chord (when there is one) ; slab on grade: none
        _chord = None
        if _son and _sk != "ground":
            (x1_, y1_), (x2_, y2_) = _cb["p1"], _cb["p2"]
            for l in LINES:
                if l["id"] not in LN or l["level"] != _lv: continue
                if l["orient"] == "x" and abs(y1_ - y2_) < 0.02 and abs(l["fixed"] - y1_) < 0.05 and l["a"] <= min(x1_, x2_) + 0.05 and l["b"] >= max(x1_, x2_) - 0.05: _chord = (l["id"], min(x1_, x2_), max(x1_, x2_))
                if l["orient"] == "y" and abs(x1_ - x2_) < 0.02 and abs(l["fixed"] - x1_) < 0.05 and l["a"] <= min(y1_, y2_) + 0.05 and l["b"] >= max(y1_, y2_) - 0.05: _chord = (l["id"], min(y1_, y2_), max(y1_, y2_))
            _pdir = _sl.get("dir") or ("perp" if _chord else "par")
            if _sk == "plank" and _pdir == "par": _chord = None        # planks parallel to the chord span arc → arc: all the load on the curved beam
            _share = 0.5 if _chord else 1.0
            sD_, sL_ = _qD * _g["area"] * _share / _g["L"], _qL * _g["area"] * _share / _g["L"]
            if _chord:
                _cl = LN[_chord[0]]; _wcD, _wcL = _qD * _g["area"] * 0.5 / _g["chord"], _qL * _g["area"] * 0.5 / _g["chord"]
                _cl["D"].append((_chord[1], _chord[2], _wcD, _cb["id"])); _cl["L"].append((_chord[1], _chord[2], _wcL, _cb["id"]))
        else: sD_ = sL_ = 0.0; _pdir = None
        wD_, wL_ = sw_ + wall_ + sD_, sL_
        _k = F if _lv == F else Rf
        for (kind_, sid_, pos_), R_, Mv_ in zip(_ends, (_r["R1"], _r["R2"]), (_r["Mv1"], _r["Mv2"])):
            if kind_ == "col":
                COL_LOAD[sid_][("floor" if _k == F else "roof") + "D"] += wD_ * R_; COL_LOAD[sid_][("floor" if _k == F else "roof") + "L"] += wL_ * R_
                COL_LOAD[sid_]["beams"].append((_cb["id"], wD_ * R_, wL_ * R_))
            else:
                g_ = LN[sid_]; g_["PD"].append((pos_, wD_ * R_, _cb["id"])); g_["PL"].append((pos_, wL_ * R_, _cb["id"]))
                _ax = (1.0, 0.0) if g_["orient"] == "x" else (0.0, 1.0); _Tm = abs(Mv_[0] * _ax[0] + Mv_[1] * _ax[1])     # end moment along that beam = torsion in it
                TORQ.setdefault(sid_, []).append((max(g_["a"], pos_ - 0.10), min(g_["b"], pos_ + 0.10), wD_ * _Tm / 0.20, wL_ * _Tm / 0.20, _cb["id"]))
        CBEAMS.append(dict(id=_cb["id"], level=_lv, z=float(_cb.get("z", 0) or 0), p1=tuple(_cb["p1"]), p2=tuple(_cb["p2"]), x=float(_cb["x"]), side=int(_cb.get("side", 1)),
                           b=b_, h=h_, g=_g, r=_r, ends=_ends, sw=sw_, wall=wall_, wD=wD_, wL=wL_, slab=dict(on=_son, kind=_sk, t=_t, qD=_qD, qL=_qL, chord=_chord, dir=_pdir if _sk == "plank" else None), EI=EI_, GJ=GJ_))
        ADD_LOG.append("คานโค้ง %s: R %.2f ม. ยาว %.2f ม. บน %s ; w = %.0f (DL) + %.0f (LL) กก./ม.%s" % (_cb["id"], _g["R"], _g["L"], " – ".join(e_[1] for e_ in _ends), wD_, wL_,
                       (" ; พื้นโค้ง%s %.2f ตร.ม. (%s)" % (" สำเร็จรูป" if _sk == "plank" else "", _g["area"], "พื้นบนดิน" if _sk == "ground" else "ครึ่งหนึ่งลงคาน " + _chord[0] if _chord else ("ไม่มีคานแนวตรงรองรับแผ่นพื้นสำเร็จรูป!" if _sk == "plank" else "ลงคานโค้งทั้งหมด"))) if _son else ""))
    except Exception as _e:
        ADD_LOG.append("คานโค้ง %s: %s — ไม่ได้สร้าง" % (_cb.get("id", "?"), _e))
for lid in ORDER:
    l = LN[lid]
    r = solve_line(l, l["D"], l["L"], l["PD"], l["PL"], *rel_of(lid))
    RES[lid] = r
    for (sid, xpos), RD, RL in zip(l["sups"], r["RD"], r["RL"]):
        if sid in COL_LOAD:
            k = "floor" if l["level"] == F else "roof"       # roof and mid-height beams load the column (and everything below it)
            if l["level"] in (F, MID) and LEV(l) > 1:       # 6D: a floor of its own level (a mid beam of that storey, e.g. under a sunk pool: same — page colLoads)
                a_ = COL_LOAD[sid]["lv"].setdefault(LEV(l), [0.0, 0.0]); a_[0] += RD; a_[1] += RL
            else: COL_LOAD[sid][k + "D"] += RD; COL_LOAD[sid][k + "L"] += RL
            COL_LOAD[sid]["beams"].append((lid, RD, RL))
            if sid in PLANTED and (l["level"] != F or LEV(l) > PLANT_BASE.get(sid, 1)):
                x_, y_ = cxy(sid)
                for gid in PLANT_T[sid]:
                    g = LN[gid]; pp_ = x_ if g["orient"] == "x" else y_
                    g["PD"].append((pp_, RD / len(PLANT_T[sid]), "COL-" + sid)); g["PL"].append((pp_, RL / len(PLANT_T[sid]), "COL-" + sid))
        elif sid in WALL_SUPS:                              # beam end on a shear wall / lift core: the wall carries it (typical floors × storeys)
            g_ = SW_GRAV.setdefault(WALL_SUPS[sid][2], [0.0, 0.0]); m_ = (1 + NSUSP) if (l["level"] == F and not EXPL and LEV(l) == 1 and NSTORY > 1) else 1
            g_[0] += RD * m_; g_[1] += RL * m_
        elif str(sid).startswith("PW:"):                    # beam end on the top of a pool wall: the wall carries it down to the beam PB under it
            t_ = _pw_tgt(sid); PW_HITS.append((sid, lid, l["fixed"], RD, RL, t_))
            if t_: LN[t_]["PD"].append((l["fixed"], RD, lid)); LN[t_]["PL"].append((l["fixed"], RL, lid))
        elif sid not in LN: continue                        # "FREE" = cantilever tip (released support, no reaction)
        else:   # supported on another beam -> point load
            g = LN[sid]
            # position of this support on girder
            pos = l["fixed"]
            g["PD"].append((pos, RD, lid)); g["PL"].append((pos, RL, lid))
    _pin_, _free_ = rel_of(lid); _act_ = [i for i in range(len(l["sups"])) if i not in _free_]
    if _free_ and len(_act_) == 1 and l["sups"][_act_[0]][0] in LN:   # cantilever rooted on a beam: root moment = torsion on that beam (±0.10 m)
        _i = int(np.argmin(abs(r["x"] - l["sups"][_act_[0]][1]))); _MD, _ML = abs(r["D"]["M"][_i]), abs(r["Lfull"]["M"][_i])
        _g = LN[l["sups"][_act_[0]][0]]; _p = l["fixed"]
        TORQ.setdefault(_g["id"], []).append((max(_g["a"], _p - 0.10), min(_g["b"], _p + 0.10), _MD / 0.20, _ML / 0.20, lid))
        ADD_LOG.append("คานยื่น %s วางบนคาน %s — โมเมนต์โคน DL %.0f / LL %.0f กก.-ม. เป็นแรงบิดในคาน %s" % (lid, _g["id"], _MD, _ML, _g["id"]))
for sid_, lid_, pos_, RD_, RL_, t_ in PW_HITS:          # pool wall as the support of a beam end: bearing under the beam end, load path to the PB beam
    r_ = next((p_ for p_ in POOLS if p_["id"] == sid_.split(":")[1]), None)
    if not r_: continue
    Ru_ = KD * RD_ + KL * RL_; bb_ = LN[lid_]["b_"] * 100; tw_ = r_["tw"] * 100; A1_ = min(bb_, tw_) * min(bb_, tw_)
    phB_ = PHI_C * 0.85 * r_["fc"] * A1_
    r_.setdefault("on_wall", []).append(dict(beam=lid_, side=sid_.split(":")[2], pos=round(pos_, 3), RD=round(RD_, 1), RL=round(RL_, 1), Ru=round(Ru_, 1), to=t_, phiB=round(phB_, 1)))
    if not t_: r_["checks"].append(("คาน %s ฝากบนผนังสระด้าน %s: ไม่พบคานรับสระ PB ใต้ผนัง (ใช้ได้กับสระจม + คานรับสระอัตโนมัติ)" % (lid_, sid_.split(":")[2]), False)); r_["ok"] = False; continue
    r_["checks"].append(("คาน %s ฝากบนผนังสระด้าน %s: แรงกดใต้หัวคาน Ru %s ≤ φ·0.85f'c·A1 %s กก. (A1 = %.0f×%.0f ซม.)" % (lid_, sid_.split(":")[2], "{:,.0f}".format(Ru_), "{:,.0f}".format(phB_), min(bb_, tw_), min(bb_, tw_)), Ru_ <= phB_))
    if bb_ > tw_ + 1e-6: r_["checks"].append(("คาน %s กว้าง %.0f > ผนังสระ %.0f ซม. — ขยายผนังหรือทำหัวเสาเอ็นรับคาน" % (lid_, bb_, tw_), False))
    r_["notes"].append("คาน %s วางบนขอบบนผนังสระด้าน %s ที่ %.2f ม.: R = %.0f (DL) + %.0f (LL) กก. → ผ่านผนังลงคาน %s" % (lid_, sid_.split(":")[2], pos_, RD_, RL_, t_))
    if not all(o_ for _t, o_ in r_["checks"]): r_["ok"] = False
# roof loads straight onto column tops (steel eave beam resting on a column with no RC roof beam)
for c, (D_, L_v) in ((ROOF_AUTO_RES or {}).get("CPTS") or {}).items():
    if c not in COL_LOAD: continue
    COL_LOAD[c]["roofD"] += D_; COL_LOAD[c]["roofL"] += L_v
    ADD_LOG.append("น้ำหนักหลังคาลงหัวเสา %s โดยตรง (คานเหล็กขอบหลังคา): DL %s / LL %s กก." % (c, "{:,.0f}".format(D_), "{:,.0f}".format(L_v)))
# point loads on column tops (3D page "cpl" = {col: {D, L}} kg) ; a pedestal-only column takes it at the floor level
CPL = {}
for c, v in (EDITS.get("cpl") or {}).items():
    if c not in COL_LOAD: continue
    D_, L_v = float(v.get("D", 0) or 0), float(v.get("L", 0) or 0)
    if D_ == 0 and L_v == 0: continue
    k = "floor" if c in NO_UPPER else "roof"
    COL_LOAD[c][k + "D"] += D_; COL_LOAD[c][k + "L"] += L_v; CPL[c] = (D_, L_v)
    ADD_LOG.append("น้ำหนักจุดบนหัวเสา %s: DL %s / LL %s กก." % (c, "{:,.0f}".format(D_), "{:,.0f}".format(L_v)))

# ---------------------------------------------------------------- PER-FLOOR PLANS (6C): floors 2..N may differ from the typical floor (edits.floors {"m": {...}})
#   del_spans (beam spans absent on that floor), del_slabs (slabs absent: voids / double height), LL / SDL (kg/m2, replace the slab values on that floor),
#   wall (factor on the wall loads of that floor). Every floor-level line is solved again with that floor's loads ; the column load of floor m =
#   floor-level load of the typical floor + (line reactions of floor m − line reactions of the unchanged floor) (twin: floorSolveJ in viewer_tpl.html)
FLOORS_IN = {str(k_): v_ for k_, v_ in (EDITS.get("floors") or {}).items()}
FSQL = {s_["id"]: float(s_.get("qL", qL0)) for s_ in SLABS}
FSQL.update({c_["id"]: float(c_["qL"]) for c_ in CSLABS if c_["level"] == F and c_.get("kind") != "corner"})
def _fnum(x_, d_=None):
    try: return d_ if x_ in (None, "") else float(x_)
    except (TypeError, ValueError): return d_
def floor_var(m_):
    v_ = FLOORS_IN.get(str(m_)) or {}
    return dict(del_spans=sorted(set(v_.get("del_spans") or [])), del_slabs=sorted(set(v_.get("del_slabs") or [])),
                LL=_fnum(v_.get("LL")), SDL=_fnum(v_.get("SDL")), wall=max(0.0, _fnum(v_.get("wall"), 1.0)))
FVAR0 = dict(del_spans=[], del_slabs=[], LL=None, SDL=None, wall=1.0)
def floor_cascade(dsp_):
    """spans of floor-level beams resting on a beam span that is absent on that floor are absent too (no support) — repeated until stable (twin: floorCascadeJ)"""
    dsp_ = set(dsp_); gone_ = lambda sid_, p_: any(g_[0] + 1e-6 < p_ < g_[1] - 1e-6 for g_ in _gaps_of(LN[sid_], dsp_))
    while True:
        add_ = set()
        for lid in ORDER:
            l = LN[lid]
            if l["level"] != F: continue
            for i_, (sid_, p_) in enumerate(l["sups"]):
                if sid_ in LN and LN[sid_]["level"] == F and gone_(sid_, l["fixed"]):
                    for k_ in (i_ - 1, i_):
                        if 0 <= k_ < len(l["sups"]) - 1: add_.add("%s-%d" % (lid, k_ + 1))
        add_ -= dsp_
        if not add_: return sorted(dsp_)
        dsp_ |= add_
def _gaps_of(l, dsp_):
    sx = [s_[1] for s_ in l["sups"]]; out = []
    for k in range(len(sx) - 1):
        if "%s-%d" % (l["id"], k + 1) in DEL_SPANS or "%s-%d" % (l["id"], k + 1) in dsp_:
            out.append((min(l["a"], sx[0]) if k == 0 else sx[k], max(l["b"], sx[k + 1]) if k == len(sx) - 2 else sx[k + 1]))
    return out
FVAR = {m_: dict(floor_var(m_), upper=True) for m_ in range(2, NSTORY + 1)} if not EXPL else {}
def floor_slab_cascade(dsp_):
    """slabs that put load on a beam span absent on that floor are absent too (twin: floorSlabCascadeJ)"""
    out_ = set(); dsp_ = set(dsp_)
    for lid in ORDER:
        l = LN[lid]
        if l["level"] != F: continue
        sx = [q_ for _s, q_ in l["sups"]]
        g_ = [(min(l["a"], sx[0]) if k == 0 else sx[k], max(l["b"], sx[k + 1]) if k == len(sx) - 2 else sx[k + 1]) for k in range(len(sx) - 1) if "%s-%d" % (lid, k + 1) in dsp_]
        if not g_: continue
        for (a_, b_, w_, src, *_r) in list(l["D"]) + [(a2_, b2_, w2_, s2_) for (a2_, b2_, w2_, _l2, s2_) in UPPER_ITEMS.get(lid, [])]:
            if src in FSQL and any(min(b_, g1) - max(a_, g0) > 0.05 for g0, g1 in g_): out_.add(src)
    return out_
for _v in FVAR.values():
    _v["user_spans"] = list(_v["del_spans"]); _v["del_spans"] = floor_cascade(_v["del_spans"]) if _v["del_spans"] else []
    _v["user_slabs"] = list(_v["del_slabs"]); _v["del_slabs"] = sorted(set(_v["del_slabs"]) | floor_slab_cascade(_v["del_spans"]))
fvar_on = lambda v_: bool(v_["del_spans"] or v_["del_slabs"] or v_["LL"] is not None or v_["SDL"] is not None or abs(v_["wall"] - 1.0) > 1e-9 or (v_.get("upper") and UPPER_ITEMS))
def floor_items(l, v_):
    """loads of floor-level line l on an upper floor with variant v_: (D, L, PD, PL) ; reactions of other beams (src = line id) are left out — they are re-applied in order"""
    ds_ = set(v_["del_slabs"]); D_, L_ = [], []
    for (a_, b_, w_, src, *_r) in l["D"]:
        if src in ds_: continue
        D_.append((a_, b_, w_ * (v_["wall"] if str(src).startswith("WALL") else 1.0), src))
    for (a_, b_, w_, src, *_r) in l["L"]:
        if src in ds_: continue
        q_ = FSQL.get(src)
        if q_ and q_ > 0:
            tr_ = w_ / q_
            L_.append((a_, b_, tr_ * v_["LL"] if v_["LL"] is not None else w_, src))
            if v_["SDL"] is not None and abs(v_["SDL"] - LOAD["SDL"]) > 1e-9: D_.append((a_, b_, tr_ * (v_["SDL"] - LOAD["SDL"]), src + "~SDL"))
        else: L_.append((a_, b_, w_, src))
    if v_.get("upper"):                            # suspended slabs replacing the slab on grade (floors 2..N), then the same LL / SDL rules
        for (a_, b_, wD_, wL_, src) in UPPER_ITEMS.get(l["id"], []):
            if src in ds_: continue
            q_ = FSQL.get(src) or qL0; tr_ = wL_ / q_ if q_ > 0 else 0.0
            D_.append((a_, b_, wD_, src)); L_.append((a_, b_, tr_ * v_["LL"] if v_["LL"] is not None else wL_, src))
            if v_["SDL"] is not None and abs(v_["SDL"] - LOAD["SDL"]) > 1e-9: D_.append((a_, b_, tr_ * (v_["SDL"] - LOAD["SDL"]), src + "~SDL"))
    PD_ = [p_ for p_ in l["PD"] if p_[2] not in LN and p_[2] not in ds_]; PL_ = [p_ for p_ in l["PL"] if p_[2] not in LN and p_[2] not in ds_]
    return D_, L_, PD_, PL_
def floor_solve(v_):
    """solve every floor-level line for variant v_ → (results {lid: r}, column reactions {col: [D, L]})"""
    global _XGAP
    _XGAP = set(v_["del_spans"]); out_, cl_ = {}, {}
    extra = {}
    try:
        for lid in ORDER:
            l = LN[lid]
            if l["level"] != F or l["mat"] == ST: continue
            nsp_ = len(l["sups"]) - 1
            if all("%s-%d" % (lid, k_ + 1) in DEL_SPANS or "%s-%d" % (lid, k_ + 1) in _XGAP for k_ in range(nsp_)): continue
            D_, L_, PD_, PL_ = floor_items(l, v_)
            for (p_, PDv, PLv, src) in extra.get(lid, []): PD_.append((p_, PDv, src)); PL_.append((p_, PLv, src))
            r_ = solve_line(l, D_, L_, PD_, PL_, *rel_of(lid)); out_[lid] = r_
            for (sid, xpos), RD, RL in zip(l["sups"], r_["RD"], r_["RL"]):
                if sid in COL_LOAD: a_ = cl_.setdefault(sid, [0.0, 0.0]); a_[0] += RD; a_[1] += RL
                elif sid in LN and LN[sid]["level"] == F: extra.setdefault(sid, []).append((l["fixed"], RD, RL, lid))
    finally:
        _XGAP = set()
    return out_, cl_
FLOOR_RES, FLOOR_COL, FLOOR_INFO = {}, {}, []
if NSTORY > 1 and any(fvar_on(v_) for v_ in FVAR.values()):
    _FR0, _FC0 = floor_solve(FVAR0)
    for m_, v_ in FVAR.items():
        if not fvar_on(v_): continue
        _FR, _FC = floor_solve(v_); FLOOR_RES[m_] = _FR
        FLOOR_COL[m_] = {c: (max(0.0, COL_LOAD[c]["floorD"] + _FC.get(c, [0, 0])[0] - _FC0.get(c, [0, 0])[0]), max(0.0, COL_LOAD[c]["floorL"] + _FC.get(c, [0, 0])[1] - _FC0.get(c, [0, 0])[1])) for c in COLS}
        # columns with no floor beam left on this floor (and none on the floors above): free-standing — flagged (6C)
        _dang = [c for c in COLS if c not in NO_UPPER and not any(l_["level"] == F and l_["mat"] != ST and any(sid_ == c for sid_, _p in l_["sups"]) and
                 any("%s-%d" % (l_["id"], k_ + 1) not in v_["del_spans"] and "%s-%d" % (l_["id"], k_ + 1) not in DEL_SPANS for k_ in range(len(l_["sups"]) - 1)
                     if l_["sups"][k_][0] == c or l_["sups"][k_ + 1][0] == c) for l_ in LN.values())]
        _miss = sorted({s_ for s_ in v_["del_spans"] if s_.rsplit("-", 1)[0] not in LN})
        FLOOR_INFO.append(dict(m=m_, v=v_, D=sum(d_ for d_, _l in FLOOR_COL[m_].values()), L=sum(l_ for _d, l_ in FLOOR_COL[m_].values()), missing=_miss, dangling=_dang))
        EDIT_LOG.append("ผังชั้น %d ต่างจากชั้นทั่วไป: ตัดคาน %d ช่วง, ตัดพื้น %d แผ่น%s%s%s" % (m_, len(v_["del_spans"]), len(v_["del_slabs"]),
                        (" ; LL %.0f" % v_["LL"]) if v_["LL"] is not None else "", (" ; SDL %.0f" % v_["SDL"]) if v_["SDL"] is not None else "",
                        (" ; ผนัง × %.2f" % v_["wall"]) if abs(v_["wall"] - 1) > 1e-9 else ""))
def floor_load(c, m_):
    """(D, L) floor-level load of column c from floor m (2..N ; 6D explicit: its own level, N + 1 = roof deck)"""
    if EXPL: return tuple(COL_LOAD[c]["lv"].get(m_, (0.0, 0.0)))
    if m_ in FLOOR_COL: return FLOOR_COL[m_][c]
    return (COL_LOAD[c]["floorD"], COL_LOAD[c]["floorL"])
def floors_above(c, k_):
    """Σ (D, L) of the suspended floors carried by storey k_ (0-based) of column c: floors k_ + 2 .. N"""
    D_ = L_ = 0.0
    for m_ in range(k_ + 2, NSTORY + (2 if EXPL else 1)): d_, l_ = floor_load(c, m_); D_ += d_; L_ += l_
    return D_, L_

# ---------------------------------------------------------------- RC DESIGN HELPERS
fc, fy, fys = MAT["fc"], MAT["fy"], MAT["fys"]
b1 = beta1(fc)
rho_b = 0.85 * b1 * fc / fy * 6120 / (6120 + fy)
rho_max = 0.75 * rho_b
BAR_A = {6: 0.283, 9: 0.636, 12: 1.131, 16: 2.011, 20: 3.142, 25: 4.909}
BAR_W = {6: 0.222, 9: 0.499, 12: 0.888, 16: 1.578, 20: 2.466, 25: 3.853}

def As_req(Mu_kgm, b, d):
    Mu = abs(Mu_kgm) * 100.0
    if Mu < 1: return 0.0, 0.0
    Rn = Mu / (PHI_B * b * d * d)
    tmp = 1 - 2 * Rn / (0.85 * fc)
    if tmp <= 0: return 999.0, 999.0
    rho = 0.85 * fc / fy * (1 - math.sqrt(tmp))
    return rho * b * d, rho

BAR_OPTS = [(2, 12), (3, 12), (2, 16), (3, 16), (2, 20), (4, 16), (3, 20), (2, 25), (4, 20), (3, 25), (4, 25)]
def bar_fits(n, db, b, sd=6):
    if n <= 1: return True
    clr = (b - 2 * MAT["cover"] - 2 * sd / 10.0 - n * db / 10.0) / (n - 1)
    return clr >= max(2.5, db / 10.0) - 1e-9
def pick_bars(As, b, d, sd=6):
    Amin = 14.0 / fy * b * d
    need = max(As, min(Amin, 4.0 / 3.0 * As))
    for n, db in sorted(BAR_OPTS, key=lambda t: t[0] * BAR_A[t[1]]):         # smallest area that is enough and fits in one row
        if n * BAR_A[db] >= need - 1e-9 and bar_fits(n, db, b, sd):
            return n, db
    big = [(n, 25) for n in (5, 6, 7, 8)]                 # more DB25 in one row when the beam is wide enough
    for n, db in big:
        if n * BAR_A[db] >= need - 1e-9 and bar_fits(n, db, b, sd): return n, db
    fit = [o for o in BAR_OPTS + big if bar_fits(*o, b, sd)]    # nothing enough fits in one row: the most steel that fits (flexure reported NG → wider / deeper beam)
    return max(fit, key=lambda o: o[0] * BAR_A[o[1]]) if fit else (2, 12)

def phiMn(n, db, b, d):
    As = n * BAR_A[db]
    a = As * fy / (0.85 * fc * b)
    return PHI_B * As * fy * (d - a / 2) / 100.0  # kg-m

LEGS_TXT = {2: "", 3: " 3 ขา (ปลอก + เหล็กรัดกลาง)", 4: " 4 ขา (2 ปลอกซ้อน)"}
def nleg_ok(nl, top, bot):
    """legs of a beam stirrup set: 2 = one closed hoop ; 3 = hoop + one crosstie (needs ≥ 3 bars top and bottom) ; 4 = outer hoop + inner hoop (≥ 4 bars)"""
    return nl == 2 or (nl in (3, 4) and min(top[0], bot[0]) >= nl)
def stirrup(Vu, b, d, Lspan, sd=6, nl=2):
    vc = 0.53 * math.sqrt(fc) * b * d
    phiVc = PHI_V * vc
    Av = nl * BAR_A[sd]
    smax = min(d / 2, Av * fys / (3.5 * b))
    if Vu > phiVc:
        Vs = (Vu - phiVc) / PHI_V
        s = Av * fys * d / Vs
        if Vs > 1.06 * math.sqrt(fc) * b * d: smax = min(smax, d / 4)
        s = min(s, smax)
    else:
        s = smax
    s_use = max(7.5, math.floor(s / 2.5) * 2.5)
    s_use = min(s_use, 15.0) if s_use >= 15 else s_use
    return dict(vc=vc, phiVc=phiVc, Av=Av, s_calc=s, s=s_use, smax=smax, sd=sd, nl=nl)

# ---------------------------------------------------------------- SERVICEABILITY & DETAILING (ACI 318-19 / วสท. 011008) — JS twins in viewer_tpl.html (*J), tests/test_serv_parity.py
def dev_ld(db, fyb, top=False):
    """straight development length ld (cm), ACI 25.4.2.3 simplified (clear cover ≥ db, clear spacing ≥ 2db with stirrups), ψe = 1, λ = 1 ;
    MPa form fy·ψt/(2.1√f'c)·db (db ≤ 19 mm) and fy·ψt/(1.7√f'c)·db (db ≥ 22 mm) written in ksc: ÷6.70 / ÷5.43 ; ψt = 1.3 for top bars ; ≥ 30 cm"""
    k = 6.70 if db <= 19 else 5.43
    return max(30.0, fyb * (1.3 if top else 1.0) / (k * math.sqrt(fc)) * db / 10.0)
def dev_ldh(db, fyb, ratio=1.0):
    """90° standard hook ldh (cm) = 0.075·fy/√f'c·db × (As,req/As,prov) ≥ max(8db, 15 cm)  (ACI 318-14 25.4.3 / 25.4.10, ψ = 1)"""
    return max(0.075 * fyb / math.sqrt(fc) * db / 10.0 * max(min(ratio, 1.0), 0.0), 8 * db / 10.0, 15.0)
def crack_smax(fyb, cc):
    """ACI 24.3.2 maximum spacing of flexural tension bars (cm): fs = 2/3·fy ; s ≤ 380(280/fs) − 2.5cc and ≤ 300(280/fs) [mm, MPa]"""
    fs = 2.0 / 3.0 * fyb * 0.0980665
    return min(380 * 280 / fs - 2.5 * cc * 10, 300 * 280 / fs) / 10.0
def beam_det(b, h, cover, sd, top, bot, top2, L, d, ends, xip, cutk=4):
    """detailing of one RC beam span (cm, kg-m): ends = [{disc, w (support width along the beam, cm), Mneg (kg-m ≤ 0)}] left / right ;
    xip = distance (m) from each support to the point of inflection of the negative-moment envelope (L when none) ;
    checks: hooked top bars at discontinuous ends (ldh × As,req/As,prov ≤ support width − 4), top layer-2 cut-off at L/4 (≥ inflection + max(d, 12db, L/16) and ≥ ld),
    crack-control spacing of top and bottom bars ; lap lengths (class B 1.3ld) for the drawings"""
    sdc = sd / 10.0; top_ = h - cover - sdc - top[1] / 10.0 > 30.0 + 1e-9; d = h - cover - sdc - top[1] / 20.0        # depth of the top bars (same in the JS twin)
    ldt = dev_ld(top[1], fy, top_); ldb = dev_ld(bot[1], fy, False)
    AsT = top[0] * BAR_A[top[1]] + (top2[0] * BAR_A[top2[1]] if top2[0] > 0 else 0.0)
    out = dict(ld_t=ldt, ld_b=ldb, lap_t=1.3 * ldt, lap_b=1.3 * ldb, top_cast=top_, ends=[], cut=None, chk=[])
    for j, e in enumerate(ends):
        if not e["disc"]: out["ends"].append(None); continue
        Me = max(-e["Mneg"], e.get("kM", 0.0) * e.get("Mpos", 0.0))          # ≥ ACI 6.5.2 end restraint: wu·ln²/16 (column) or /24 (girder) ≈ (14/16 or 14/24)·M+
        AsR = As_req(-Me, b, d)[0] if Me > 1e-9 else 0.0
        r = AsR / AsT if AsT > 0 else 1.0; need = dev_ldh(top[1], fy, r); av = e["w"] - 4.0
        E = dict(r=r, need=need, av=av, ok=need <= av + 1e-6); out["ends"].append(E)
        out["chk"].append(("hook%d" % j, E["ok"], "ปลาย%sไม่ต่อเนื่อง: เหล็กบน DB%d งอฉากในที่รองรับ ldh = %.1f ≤ ความกว้างที่รองรับ − 4 = %.1f ซม. (As,req/As,prov %.2f ; M ปลาย ≥ ACI 6.5.2)" % (
            "ซ้าย" if j == 0 else "ขวา", top[1], need, av, r)))
    if top2[0] > 0:
        need = max(max(xip) * 100 + max(d, 12 * top2[1] / 10.0, L * 100 / 16.0), dev_ld(top2[1], fy, top_)); have = L * 100 / float(cutk)
        out["cut"] = dict(need=need, have=have, ok=have >= need - 1e-6)
        out["chk"].append(("cut2", out["cut"]["ok"], "เหล็กบนชั้น 2 ยาว L/%d = %.1f ≥ จุดดัดกลับ + max(d, 12db, L/16) และ ≥ ld = %.1f ซม." % (cutk, have, need)))
    cc = cover + sdc; sm = crack_smax(fy, cc); sp = []
    for nm, br in (("บน", top), ("ล่าง", bot)):
        s_ = (b - 2 * cc - br[1] / 10.0) / (br[0] - 1) if br[0] > 1 else 0.0; sp.append(s_)
        out["chk"].append(("crack_" + nm, s_ <= sm + 1e-6, "ควบคุมรอยร้าว: ระยะเหล็ก%s %.1f ≤ s,max %.1f ซม. (fs = 2/3fy, cc %.1f ซม.)" % (nm, s_, sm, cc)))
    out.update(smax=sm, s_t=sp[0], s_b=sp[1], cc=cc, ok=all(o for _k, o, _t in out["chk"]))
    return out
def slab_serv(S, Lg, t, kind, cs_edges, Cp, Cs, fyb, s_bar, db, qD, qL, cover):
    """cast two-way / one-way slab S1 (strip 1 m, cm-kg) : ACI 8.3.1.2 (with beams, αfm > 2) h = ln(0.8 + fy/1400)/(36 + 9β) ≥ 9 cm,
    one-way ACI 7.3.1.1 (l/20, l/24, l/28 by continuity) × (0.4 + fy/700) ; immediate deflection of the short strip
    δ = 5S²/(48EcIe)·[Mm − 0.1(Ma + Mb)] with the method-2 moments (Branson Ie, Ma = Mm service), long-term λ = 2 :
    λδD + δL ≤ S/240, δL ≤ S/360 ; the slab passes when t ≥ h,min OR both deflection limits are met"""
    fyM = fyb * 0.0980665; ncont = sum(1 for v in cs_edges if v)
    if kind == "one-way": hmin = S * 100 / (20.0, 24.0, 28.0)[ncont] * (0.4 + fyM / 700.0)
    else: beta = Lg / S; hmin = max(Lg * 100 * (0.8 + fyM / 1400.0) / (36 + 9 * beta), 9.0)
    dd = t - cover - db / 20.0; As = BAR_A[db] * 100 / s_bar; Ec = MAT["Ec"]; n = 2.04e6 / Ec
    Ig = 100 * t ** 3 / 12; Mcr = 2.0 * math.sqrt(fc) * Ig / (t / 2) / 100; nA = n * As; x = (-nA + math.sqrt(nA * nA + 2 * 100 * nA * dd)) / 100; Icr = 100 * x ** 3 / 3 + nA * (dd - x) ** 2
    q = qD + qL; Mm = Cp * q * S * S; Ma_ = [c_ * q * S * S if e_ else 0.0 for c_, e_ in zip(Cs, cs_edges)]
    Ie = Ig if Mm <= Mcr else min(Ig, (Mcr / Mm) ** 3 * Ig + (1 - (Mcr / Mm) ** 3) * Icr)
    Sc = S * 100; f = 5 * Sc * Sc / (48 * Ec * Ie) * 100 * 10            # (kg-m → kg-cm) · cm → mm
    dTot = f * max(Mm - 0.1 * sum(Ma_), 0.0); dD = dTot * qD / q; dL = dTot * qL / q; dLT = 2.0 * dD + dL
    limLT, limL = Sc * 10 / 240.0, Sc * 10 / 360.0; defl_ok = dLT <= limLT + 1e-6 and dL <= limL + 1e-6
    return dict(hmin=hmin, t_ok=t >= hmin - 1e-6, Ig=Ig, Icr=Icr, Ie=Ie, Mcr=Mcr, Mm=Mm, dD=dD, dL=dL, dLT=dLT, limLT=limLT, limL=limL, defl_ok=defl_ok,
                ok=(t >= hmin - 1e-6) or defl_ok)
CD_OF_R = {3.0: 2.5, 3.5: 3.0, 4.0: 3.5, 4.5: 4.0, 5.0: 4.5, 6.0: 5.0, 7.0: 5.5, 8.0: 5.5}
def drift_chk(Vi, sec_, H, kind, Cd=1.0, Ie=1.0):
    """story drift of the roof (one storey, columns fixed–fixed over H as in lat_share, cracked 0.70Ig) : δi = Vi / (12·Ec·0.7I/H³) ;
    wind (service): δ ≤ H/500 ; seismic: Δ = Cd·δe/Ie ≤ 0.020H / 0.015H / 0.010H for Ie 1.0 / 1.25 / 1.5 (ตาราง 2.11-1)"""
    Hc = H * 100; Ec = MAT["Ec"]; best = dict(x=(0.0, ""), y=(0.0, ""))
    for c, v in Vi.items():
        b_, h_ = sec_[c]; kx = 12 * Ec * KI_C * (h_ * b_ ** 3 / 12) / Hc ** 3; ky = 12 * Ec * KI_C * (b_ * h_ ** 3 / 12) / Hc ** 3
        for ax_, d_ in (("x", v["x"] / kx), ("y", v["y"] / ky)):
            d_ = d_ * (Cd / Ie if kind == "E" else 1.0) * 10           # mm
            if d_ > best[ax_][0]: best[ax_] = (d_, c)
    lim = Hc * 10 / 500.0 if kind == "W" else Hc * 10 * (0.010 if Ie >= 1.4 else (0.015 if Ie >= 1.2 else 0.020))     # มยผ. 1301/1302-61 ตาราง 2.11-1 (โครงสร้างอื่น ๆ): Ie 1.0 / 1.25 / 1.5
    return dict(kind=kind, H=H, dx=float(best["x"][0]), cx=best["x"][1], dy=float(best["y"][0]), cy=best["y"][1], lim=lim, Cd=Cd, Ie=Ie, ok=bool(max(best["x"][0], best["y"][0]) <= lim + 1e-6))

# ---------------------------------------------------------------- TORSION (ACI 318 in kg-cm: Tth = 0.27√f'c·Acp²/pcp, section limit 2.12√f'c, Al,min = 1.33√f'c·Acp/fy)
def span_torque(lid, k):
    """factored end torques (kg-m) of span k from distributed torques on the line ; ends torsionally fixed, cantilever span -> all to the root"""
    l = LN[lid]; x1, x2 = l["sups"][k][1], l["sups"][k + 1][1]; L_ = x2 - x1
    _pin, _free = rel_of(lid); T1 = T2 = 0.0
    for a_, b_, tD, tL, src in TORQ.get(lid, []):
        tu = fu(tD, tL); a2, b2 = max(a_, x1), min(b_, x2)
        if b2 <= a2: continue
        if k in _free: T2 += tu * (b2 - a2)
        elif (k + 1) in _free: T1 += tu * (b2 - a2)
        else:
            T1 += tu * ((x2 - a2) ** 2 - (x2 - b2) ** 2) / (2 * L_); T2 += tu * ((b2 - x1) ** 2 - (a2 - x1) ** 2) / (2 * L_)
    # overhang parts beyond the end supports (cantilevered line ends) go to the nearest support
    if k == 0: T1 += sum(fu(tD, tL) * max(0.0, min(b_, x1) - a_) for a_, b_, tD, tL, _s in TORQ.get(lid, []))
    if k == len(l["sups"]) - 2: T2 += sum(fu(tD, tL) * max(0.0, b_ - max(a_, x2)) for a_, b_, tD, tL, _s in TORQ.get(lid, []))
    return T1, T2
def torsion_design(Tu, Vu, b, h, d, sd=6, s_cm=None, nl=2):
    """returns dict: need, phiTth, ok_sec, At_s, Av_s, req (Av+2At)/s cm2/cm, s_req, smax, Al, (prov check if s_cm)"""
    c = MAT["cover"]; ds = sd / 10.0; Acp = b * h; pcp = 2 * (b + h)
    Tth = 0.27 * math.sqrt(fc) * Acp ** 2 / pcp / 100.0; phiTth = PHI_V * Tth
    out = dict(Tu=Tu, Tth=Tth, phiTth=phiTth, need=Tu > phiTth + 1e-9, Acp=Acp, pcp=pcp)
    if not out["need"]: return out
    x1, y1 = b - 2 * c - ds, h - 2 * c - ds; Aoh = x1 * y1; Ao = 0.85 * Aoh; ph = 2 * (x1 + y1)
    Vc = 0.53 * math.sqrt(fc) * b * d
    lhs = math.sqrt((Vu / (b * d)) ** 2 + (Tu * 100 * ph / (1.7 * Aoh ** 2)) ** 2); rhs = PHI_V * (Vc / (b * d) + 2.12 * math.sqrt(fc))
    At_s = Tu * 100 / (PHI_V * 2 * Ao * fys); Av_s = max(0.0, Vu / PHI_V - Vc) / (fys * d)
    req = max(Av_s + 2 * At_s, 0.2 * math.sqrt(fc) * b / fys, 3.5 * b / fys)
    Ab = BAR_A[sd]; s_req = min(nl * Ab / req, Ab / At_s if At_s > 0 else 1e9); smax = min(ph / 8.0, 30.0, d / 2)     # inner legs (crosstie / inner hoop) count for shear only: the outer hoop alone ≥ At/s
    Al = At_s * ph * fys / fy; Al_min = 1.33 * math.sqrt(fc) * Acp / fy - max(At_s, 1.75 * b / fys) * ph * fys / fy
    Al = max(Al, Al_min, 0.0)
    out.update(x1=x1, y1=y1, Aoh=Aoh, Ao=Ao, ph=ph, Vc=Vc, lhs=lhs, rhs=rhs, ok_sec=lhs <= rhs + 1e-9, At_s=At_s, Av_s=Av_s, req=req, s_req=s_req, smax=smax, Al=Al,
               side_needed=y1 > 30.0)
    if s_cm: out.update(prov=nl * Ab / s_cm, ok_s=nl * Ab / s_cm >= req - 1e-9 and Ab / s_cm >= At_s - 1e-9 and s_cm <= smax + 1e-9)
    return out
def tor_split(Al, side_needed):
    """share of Al: (top, bottom, both side faces)"""
    return (Al / 4, Al / 4, Al / 2) if side_needed else (Al / 2, Al / 2, 0.0)
TCOL = {}                     # (column id, level) -> {"x": T, "y": T} factored end torques becoming column moments

def split2(l2):
    """layer rule for extra bars (top L/4 at supports, bottom 3L/4 mid-span): odd count -> 1 bar in the main (layer-1) row
    at the centre, the rest in layer 2 ; even count -> all in layer 2.  e.g. 1 -> 1+0, 2 -> 0+2, 3 -> 1+2, 4 -> 0+4, 5 -> 1+4"""
    n = l2[0] if l2 else 0
    r1 = n % 2; return r1, n - r1
def face_d(h, l1, l2, same=None, c=MAT["cover"], ds=0.6):
    r1, r2 = split2(l2); d2 = l2[1] if l2 else 12
    A1 = l1[0] * BAR_A[l1[1]] + r1 * BAR_A[d2]; A2 = r2 * BAR_A[d2]
    y1 = c + ds + max(l1[1], d2 if r1 else 0) / 20.0; sv = max(2.5, l1[1] / 10.0, d2 / 10.0)
    y2 = c + ds + l1[1] / 10.0 + sv + d2 / 20.0
    return A1 + A2, h - (A1 * y1 + A2 * y2) / (A1 + A2), h - y1
# ---------------------------------------------------------------- EXTERIOR END MOMENT (ACI 318-19 6.5.2, floor of the frame value)
# discontinuous end of an end span cast with its support: −wu·Ln²/16 on a column, −wu·Ln²/24 on a spandrel / girder beam ;
# not at a released end, a cantilever end or an end with an overhang beyond it ; wu = factored load / span (from the line shears), Ln = span c/c (conservative)
EXTM = {}
for lid in ORDER:
    l = LN[lid]
    if l["mat"] == ST or lid not in RES: continue
    r = RES[lid]; xs = r["x"]; sx = [s_[1] for s_ in l["sups"]]; ids = [s_[0] for s_ in l["sups"]]
    if len(sx) < 2: continue
    _pin, _free = rel_of(lid)
    for k, i_end, x_end, over in ((0, 0, sx[0], sx[0] - l["a"] > 0.05), (len(sx) - 2, len(sx) - 1, sx[-1], l["b"] - sx[-1] > 0.05)):
        sid = "%s-%d" % (lid, k + 1)
        if sid in DEL_SPANS or over or i_end in _pin or i_end in _free or k in _free or (k + 1) in _free: continue
        sup = ids[i_end]
        kind = "col" if sup in COLS else ("beam" if sup in LN else None)
        if kind is None: continue
        x1, x2 = sx[k], sx[k + 1]; Ln = x2 - x1
        if Ln < 0.3: continue
        j1, j2 = int(np.argmin(abs(xs - x1))), int(np.argmin(abs(xs - x2)))
        wD = (abs(r["D"]["V_r"][j1]) + abs(r["D"]["V_l"][j2])) / Ln; wL = (abs(r["Lfull"]["V_r"][j1]) + abs(r["Lfull"]["V_l"][j2])) / Ln
        Me = -fu(wD, wL) * Ln ** 2 / (16.0 if kind == "col" else 24.0)
        e_ = EXTM.setdefault(sid, [0.0, 0.0]); e_[0 if i_end == k else 1] = round(min(e_[0 if i_end == k else 1], Me), 1)
def design_Mmin(lid, Mmin=None):
    """design (−) envelope of a line for the drawings: line envelope Mu_min + per span a straight line between the end moments that the design uses
    (3D frame mom3d, ACI exterior floor EXTM) — statically admissible (end moments superposed on the span) ; same rule as the page (dgEndMom)"""
    l = LN[lid]; r = RES[lid]; xs = r["x"]; M = np.array(r["Mu_min"] if Mmin is None else Mmin, dtype=float).copy(); sx = [s_[1] for s_ in l["sups"]]
    for k in range(len(sx) - 1):
        sid = "%s-%d" % (lid, k + 1)
        if sid in DEL_SPANS: continue
        m3 = MOM3D.get(sid) if l["mat"] != ST else None; me = EXTM.get(sid) if l["mat"] != ST else None
        if not m3 and not me: continue
        x1, x2 = sx[k], sx[k + 1]; i1, i2 = int(np.argmin(abs(xs - x1))), int(np.argmin(abs(xs - x2)))
        E1 = min(0.0, M[i1], m3[1] if m3 else 0.0, me[0] if me else 0.0); E2 = min(0.0, M[i2], m3[2] if m3 else 0.0, me[1] if me else 0.0)
        d1, d2 = E1 - min(0.0, M[i1]), E2 - min(0.0, M[i2])
        if d1 > -1e-6 and d2 > -1e-6: continue
        for i in range(i1, i2 + 1):
            t = (xs[i] - x1) / (x2 - x1) if x2 > x1 else 0.0; M[i] = M[i] + d1 * (1 - t) + d2 * t
    return M
# ---------------------------------------------------------------- BEAM DESIGN
BEAM_SPANS = []
AUTO_NEED = set()
for lid in ORDER:
    l = LN[lid]; r = RES[lid]; xs = r["x"]
    if l["mat"] == ST: continue
    sx = [s[1] for s in l["sups"]]
    cover = MAT["cover"]
    b0_cm, h0_cm = l["b_"] * 100, l["h_"] * 100
    for k in range(len(sx) - 1):
        if "%s-%d" % (l["id"], k + 1) in DEL_SPANS: continue          # span deleted on the 3D page
        _vb = (EDITS.get("sec") or {}).get("%s-%d" % (l["id"], k + 1))
        b_cm, h_cm = (float(_vb["b"]), float(_vb["h"])) if (_vb and _vb.get("bmk")) else (b0_cm, h0_cm)      # size taken with a beam mark (page เบอร์คาน): designed at that size, bars by the mark
        d = h_cm - cover - 0.6 - 0.6       # DB12 / RB6
        x1, x2 = sx[k], sx[k + 1]
        m = (xs >= x1 - 1e-6) & (xs <= x2 + 1e-6)
        Mpos = max(0.0, r["Mu_max"][m].max())
        i1 = int(np.argmin(abs(xs - x1))); i2 = int(np.argmin(abs(xs - x2)))
        Mneg1 = min(0.0, r["Mu_min"][i1]); Mneg2 = min(0.0, r["Mu_min"][i2])
        Vu1 = max(abs(r["Vu_max_V_r"][i1]), abs(r["Vu_min_V_r"][i1]))
        Vu2 = max(abs(r["Vu_max_V_l"][i2]), abs(r["Vu_min_V_l"][i2]))
        Vu = max(Vu1, Vu2); _Vu0 = Vu
        _ia = int(np.argmin(abs(xs - (x1 + (x2 - x1) / 4)))); _ib = int(np.argmin(abs(xs - (x2 - (x2 - x1) / 4))))      # middle half of the span (stirrup zone 2 of the page, twin of the viewer loop)
        _Vmid = max((max(abs(r["Vu_max_V_r"][i_]), abs(r["Vu_min_V_r"][i_]), abs(r["Vu_max_V_l"][i_]), abs(r["Vu_min_V_l"][i_])) for i_ in range(min(_ia, _ib), max(_ia, _ib) + 1)), default=0.0)
        for m_, FR_ in FLOOR_RES.items():          # upper floors with their own plan (6C): envelope of the spans that exist on that floor
            r2_ = FR_.get(lid)
            if r2_ is None or "%s-%d" % (lid, k + 1) in FVAR[m_]["del_spans"]: continue
            x2s_ = r2_["x"]; m2_ = (x2s_ >= x1 - 1e-6) & (x2s_ <= x2 + 1e-6); j1_ = int(np.argmin(abs(x2s_ - x1))); j2_ = int(np.argmin(abs(x2s_ - x2)))
            Mpos = max(Mpos, float(r2_["Mu_max"][m2_].max())); Mneg1 = min(Mneg1, float(r2_["Mu_min"][j1_])); Mneg2 = min(Mneg2, float(r2_["Mu_min"][j2_]))
            Vu = max(Vu, abs(r2_["Vu_max_V_r"][j1_]), abs(r2_["Vu_min_V_r"][j1_]), abs(r2_["Vu_max_V_l"][j2_]), abs(r2_["Vu_min_V_l"][j2_]))
        M3_ = MOM3D.get("%s-%d" % (lid, k + 1))
        Mnin_ = 0.0; _ml1, _ml2 = Mneg1, Mneg2                # line-method end moments (before the 3D frame / ACI floor) for the report
        if M3_ and FEM_ON:                        # analysis FEM: the 3D frame with the slab plates alone (no tributary line analysis, no ACI end floor)
            Mpos = max(0.0, M3_[0]); Mneg1 = min(0.0, M3_[1]); Mneg2 = min(0.0, M3_[2]); Vu = M3_[3]; Mnin_ = M3_[4] if len(M3_) > 4 else 0.0
        elif M3_:                                 # 3D frame (every storey, lateral included): end moments from the joint stiffness
            Mpos = max(Mpos, M3_[0]); Mneg1 = min(Mneg1, M3_[1]); Mneg2 = min(Mneg2, M3_[2]); Vu = max(Vu, M3_[3]); Mnin_ = M3_[4] if len(M3_) > 4 else 0.0
        _me = EXTM.get("%s-%d" % (lid, k + 1)) if not (M3_ and FEM_ON) else None
        if _me: Mneg1 = min(Mneg1, _me[0]); Mneg2 = min(Mneg2, _me[1])      # ACI 6.5.2 floor at a discontinuous end
        Ms_pos = r["Ms"][m].max()
        Asp, rp = As_req(Mpos, b_cm, d); Asn1, _ = As_req(Mneg1, b_cm, d); Asn2, _ = As_req(Mneg2, b_cm, d)
        T1_, T2_ = span_torque(lid, k); Tu_ = max(T1_, T2_)
        T3_ = float(TOR3D.get("%s-%d" % (lid, k + 1), 0.0)); T3c_ = 0.0
        if T3_ > 0:
            T3c_ = min(T3_, 4.0 * torsion_design(0.0, Vu, b_cm, h_cm, d)["phiTth"]); Tu_ = max(Tu_, T3c_)
        TD = torsion_design(Tu_, Vu, b_cm, h_cm, d)
        Alt, Alb, Als = tor_split(TD["Al"], TD["side_needed"]) if TD["need"] else (0.0, 0.0, 0.0)
        bot = pick_bars(Asp + Alb, b_cm, d)
        top = pick_bars(max(Asn1, Asn2, As_req(Mnin_, b_cm, d)[0] if Mnin_ < 0 else 0.0) + Alt, b_cm, d)
        if SMF_ON and not ((k in rel_of(lid)[1]) or ((k + 1) in rel_of(lid)[1])):
            # SMF (ACI 18.6.3): top and bottom ≥ max(0.8√f'c, 14)/fy·bd over the whole span ; M+ at the joint face ≥ ½ M− → bottom area ≥ ½ top area
            _ams = max(0.8 * math.sqrt(fc), 14.0) / fy * b_cm * d
            top = pick_bars(max(max(Asn1, Asn2, As_req(Mnin_, b_cm, d)[0] if Mnin_ < 0 else 0.0) + Alt, _ams), b_cm, d)
            bot = pick_bars(max(Asp + Alb, _ams, 0.5 * top[0] * BAR_A[top[1]]), b_cm, d)
        _rn = max(As_req(min(Mneg1, Mnin_), b_cm, d)[1], As_req(min(Mneg2, Mnin_), b_cm, d)[1])
        if l["level"] == F and not (PROJ.get("sec") or {}).get(l["marks"][0]) and (max(rp, _rn) > 0.95 * rho_max or max(bot[0] * BAR_A[bot[1]], top[0] * BAR_A[top[1]]) / (b_cm * d) > rho_max or not bar_fits(*bot, b_cm) or not bar_fits(*top, b_cm)
                 or phiMn(*bot, b_cm, h_cm - cover - 0.6 - bot[1] / 20) < 1.02 * Mpos or phiMn(*top, b_cm, h_cm - cover - 0.6 - top[1] / 20) < 1.02 * abs(min(Mneg1, Mneg2, Mnin_))
                 or Vu > PHI_V * (0.53 * math.sqrt(fc) * b_cm * d + max(n_ * BAR_A[9] for n_ in (2, 3, 4) if nleg_ok(n_, top, bot)) * fys * d / 7.5) * 0.98):
            AUTO_NEED.add(l["marks"][0])
        STC_ = [(sd0_, n_) for sd0_, n_ in ((6, 2), (9, 2), (9, 3), (9, 4)) if nleg_ok(n_, top, bot)]      # RB6 → RB9 → 3 legs → 4 legs before the section grows
        TD0_, dv_ = TD, d
        for _pass in (0, 1):                 # pass 2: shear / torsion stirrups again at the depth of the bars actually chosen (= the page check d = min(dB, dT))
            TD = TD0_
            for sd_, nl_ in STC_:
                st = stirrup(Vu, b_cm, dv_, x2 - x1, sd_, nl_)
                if st["s_calc"] >= 7.5 - 1e-9: break
            if TD["need"]:
                for sd_, nl_ in STC_[STC_.index((sd_, nl_)):]:     # closed stirrups for torsion: from the shear choice on, the first with s ≥ 7.5 cm
                    TDs = torsion_design(Tu_, Vu, b_cm, h_cm, dv_, sd_, nl=nl_)
                    s_t = math.floor(min(TDs["s_req"], TDs["smax"]) / 2.5) * 2.5
                    if s_t >= 7.5: break
                st = dict(stirrup(Vu, b_cm, dv_, x2 - x1, sd_, nl_), s=st["s"]) if (st.get("sd"), st.get("nl")) != (sd_, nl_) else st
                _sto = s_t >= 7.5 - 1e-9; s_t = max(7.5, s_t); TD = TDs; st = dict(st, s=min(st["s"], s_t), s_tor=s_t, s_tor_ok=_sto)
            _da = min(face_d(h_cm, bot, None, ds=sd_ / 10.0)[1], face_d(h_cm, top, None, ds=sd_ / 10.0)[1])
            if _pass or _da >= dv_ - 1e-6: break
            dv_ = _da
            if sd_ != 6 and not (bar_fits(*bot, b_cm, sd_) and bar_fits(*top, b_cm, sd_)):       # larger closed stirrup: main bars re-picked to fit one row
                bot = pick_bars(bot[0] * BAR_A[bot[1]] - 1e-6, b_cm, d, sd_); top = pick_bars(top[0] * BAR_A[top[1]] - 1e-6, b_cm, d, sd_)      # RB9 @ < 7.5 cm needed: reported NG (= page check torS)
        tor = (max(1, math.ceil(Als / 2 / BAR_A[12] - 1e-9)), 12) if Als > 0 else (0, 12)
        for (cid_, T_) in ((l["sups"][k][0], T1_), (l["sups"][k + 1][0], T2_)):
            if T_ > 0 and cid_ not in LN:
                dct = TCOL.setdefault((cid_, l["level"]), {"x": 0.0, "y": 0.0}); key_ = "y" if l["orient"] == "x" else "x"; dct[key_] = max(dct[key_], T_)
        _pin, _free = rel_of(lid)
        cont1 = k > 0 and k not in _pin; cont2 = k < len(sx) - 2 and (k + 1) not in _pin
        cant = (k in _free) or ((k + 1) in _free)
        # min depth (one end / both ends continuous / simple)
        Lspan = x2 - x1
        div = 21 if (cont1 ^ cont2) else (18.5 if not (cont1 or cont2) else 21)
        if cont1 and cont2: div = 21
        hmin = Lspan * 100 / div if (cont1 or cont2) else Lspan * 100 / 16
        hmin = Lspan * 100 / (8 if cant else (18.5 if (cont1 or cont2) else 16))
        BEAM_SPANS.append(dict(line=lid, level=l["level"], span_no=k + 1, orig=(BMARK.get("%s-%d" % (lid, k + 1)) if l["level"] in (F, MID) else None) or l["marks"][k],
                               x1=x1, x2=x2, L=Lspan, b=b_cm, h=h_cm, d=dv_,
                               sup1=l["sups"][k][0], sup2=l["sups"][k + 1][0],
                               Mpos=Mpos, Mneg1=Mneg1, Mneg2=Mneg2, Vu=Vu, Ms=Ms_pos, Vq=(float(_Vmid) * Vu / _Vu0 if _Vu0 > 1e-9 else Vu),
                               Mend_src=dict(line=[_ml1, _ml2], f3d=[M3_[1], M3_[2]] if M3_ else None, aci=_me or None),
                               As_pos=Asp, As_neg=max(Asn1, Asn2), rho_pos=rp,
                               bot=bot, top=top, stir=st, cont=(cont1, cont2), hmin=hmin, cant=cant, Tu=Tu_, T1=T1_, T2=T2_, T3d=T3_, T3c=T3c_, M3d=M3_, TD=TD, tor=tor, sd=sd_, nl=nl_,
                               phiMn_bot=phiMn(*bot, b_cm, d), phiMn_top=phiMn(*top, b_cm, d)))

for (cid_, lv_, ax_, tD_, tL_) in CORNER_TCOL:          # corner panels add their torque to the corner column (on top of the beam end torques)
    dct_ = TCOL.setdefault((cid_, lv_), {"x": 0.0, "y": 0.0}); dct_[ax_] += fu(tD_, tL_)
# floor beams: use the beam marks from the structural drawing (PDF); each mark gets the envelope of its spans
AREA = lambda t: t[0] * BAR_A[t[1]]
for s in BEAM_SPANS:
    s["top_req"], s["bot_req"], s["s_req"] = s["top"], s["bot"], s["stir"]["s"]; s["_avreq"] = s.get("nl", 2) * BAR_A[s.get("sd", 6)]      # spacing required with this Av
for mk in sorted(set(s["orig"] for s in BEAM_SPANS if s["level"] in (F, MID))):
    sp = [s for s in BEAM_SPANS if s["level"] in (F, MID) and s["orig"] == mk]
    top = max((s["top"] for s in sp), key=AREA); bot = max((s["bot"] for s in sp), key=AREA)
    st = min((s["stir"] for s in sp), key=lambda d: d["s"])
    tor_g = max((s["tor"] for s in sp), key=AREA); sd_g = max(s["sd"] for s in sp); nl_g = max(s.get("nl", 2) for s in sp)
    _bg = min(s["b"] for s in sp); _dg = min(s["d"] for s in sp)
    if not bar_fits(*top, _bg, sd_g): top = pick_bars(AREA(top) - 1e-6, _bg, _dg, sd_g)        # the group's bars must fit one row with its stirrup
    if not bar_fits(*bot, _bg, sd_g): bot = pick_bars(AREA(bot) - 1e-6, _bg, _dg, sd_g)
    # stirrups over the middle half (ends L/4 at s): the wider spacing the shear there (Vq) allows — not with torsion stirrups (ductile end zones stay in qto.seis_zone)
    _s2 = []
    for s in sp:
        if s["stir"].get("s_tor") or s.get("Vq") is None: _s2 = None; break
        _Av = nl_g * BAR_A[sd_g]; _vc = 0.53 * math.sqrt(fc) * s["b"] * s["d"]; _sm = min(s["d"] / 2, _Av * fys / (3.5 * s["b"])); _need = 1.03 * s["Vq"] / PHI_V - _vc      # 3 % margin: the page's Vq comes from its own analysis
        if _need > 1.06 * math.sqrt(fc) * s["b"] * s["d"]: _sm = min(_sm, s["d"] / 4)
        _sc = min(_sm, _Av * fys * s["d"] / _need) if _need > 0 else _sm; _s2.append(min(20.0, math.floor(_sc / 2.5) * 2.5))      # middle half: ≤ d/2 (ACI) and ≤ 20 cm (practice)
    s2_g = min(_s2) if _s2 else None
    for s in sp:
        s["top"], s["bot"] = top, bot; s["tor"] = tor_g; s["sd"] = sd_g; s["nl"] = nl_g if nleg_ok(nl_g, top, bot) else 2
        s["stir"] = dict(s["stir"], s=st["s"]); s["stir"].pop("s2", None)
        if s2_g and s2_g >= st["s"] + 2.5 - 1e-9 and s["nl"] == nl_g: s["stir"]["s2"] = s2_g
        s["phiMn_bot"] = phiMn(*bot, s["b"], s["d"]); s["phiMn_top"] = phiMn(*top, s["b"], s["d"])
# apply section / reinforcement overrides from the 3D model page (per span)
def centre_fits(b, l1, l2, sd, c=MAT["cover"]):
    """clear gap check when one extra bar sits in the main row"""
    r1, _ = split2(l2)
    if not r1: return True
    n = l1[0] + 1; clr = (b - 2 * c - 2 * sd / 10.0 - (l1[0] * l1[1] + l2[1]) / 10.0) / max(1, n - 1)
    return clr >= max(2.5, l1[1] / 10.0, l2[1] / 10.0) - 1e-9
def lay_txt(l2):
    r1, r2 = split2(l2)
    return " + ".join(t for t in (("1 เส้นกลางระดับเหล็กหลัก" if r1 else ""), ("%d เส้น layer 2" % r2 if r2 else "")) if t)
def one_row(b, l1, l2, sd, c=MAT["cover"]):        # kept for drawings: True when ALL extra bars sit in the main row (1 bar)
    r1, r2 = split2(l2); return r1 == 1 and r2 == 0
def cap_As(As, b, d): a = As * fy / (0.85 * fc * b); return PHI_B * As * fy * (d - a / 2) / 100.0
# extra top bars (layer 2) run L/4 (default) or L/3 from each support: all beams (par.top2cut) or per span (sec.cut) — viewer CUTK
CUT_ALL = 3 if int(float(PAR.get("top2cut", 4) or 4)) == 3 else 4
def cut_k(v): return 3 if int(float((v or {}).get("cut") or CUT_ALL)) == 3 else 4
for s in BEAM_SPANS:
    s["top2"], s["bot2"], s["mod"], s["cut"] = (0, 12), (0, 12), False, CUT_ALL
def _stir2_checks(s, v, Vc, Av, dd):
    """stirrups at s2 over the middle half of the span (ends L/4 at s): Vu there (Vq) ≤ φVn, s2 ≤ s,max — twin of the viewer checkSpan"""
    s2 = s["stir"]["s2"]; Vq = s.get("Vq", s["Vu"]); phiVn2 = PHI_V * (Vc + Av * fys * dd / s2)
    smax2 = min(dd / 2, Av * fys / (3.5 * s["b"]))
    if (Vq / PHI_V - Vc) > 1.06 * math.sqrt(fc) * s["b"] * dd: smax2 = min(smax2, dd / 4)
    return [("ปลอกกลางคาน (ช่วงกลาง L/2): Vu %s ≤ φVn %s กก. (RB%d@%.3f)" % ("{:,.0f}".format(Vq), "{:,.0f}".format(phiVn2), v["sd"], s2 / 100), Vq <= phiVn2 + 1e-6),
            ("ระยะปลอกกลางคาน %.1f ≤ s,max %.1f ซม." % (s2, smax2), s2 <= smax2 + 1e-6)]
for sid_, v in EDITS.get("sec", {}).items():
    s = [x for x in BEAM_SPANS if "%s-%d" % (x["line"], x["span_no"]) == sid_][0]
    if v.get("bmk"): continue      # size taken with a beam mark (page เบอร์คาน): already designed at that size above, the bars come from the mark's design
    s.update(b=v["b"], h=v["h"], top=tuple(v["top"]), bot=tuple(v["bot"]), top2=tuple(v.get("top2", [0, 12])), bot2=tuple(v.get("bot2", [0, 12])), tor=tuple(v.get("tor", [0, 12])), sd=int(v["sd"]), nl=int(v.get("nl") or 2), mod=True, cut=cut_k(v))
    ds = v["sd"] / 10.0; NL_ = s["nl"]
    s["stir"] = dict(stirrup(s["Vu"], s["b"], s["h"] - MAT["cover"] - ds - 0.6, s["L"], int(v["sd"]), NL_), s=v["s"] * 100)
    if v.get("s2") and float(v["s2"]) > float(v["s"]) + 1e-9: s["stir"]["s2"] = float(v["s2"]) * 100      # page: a wider spacing over the middle half (ends L/4 at s)
    sameB = split2(s["bot2"]); sameT = split2(s["top2"])
    s["splitB"], s["splitT"] = sameB, sameT
    AsB, dB, _ = face_d(s["h"], s["bot"], s["bot2"], ds=ds); AsT, dT, _ = face_d(s["h"], s["top"], s["top2"], ds=ds)
    As1B, d1B, _ = face_d(s["h"], s["bot"], None, False, ds=ds); As1T, d1T, _ = face_d(s["h"], s["top"], None, False, ds=ds)
    s["d"] = min(dB, dT); s["dB"], s["dT"] = dB, dT
    s["phiMn_bot"], s["phiMn_top"] = cap_As(AsB, s["b"], dB), cap_As(AsT, s["b"], dT)
    r = RES[s["line"]]; xs = r["x"]; L_ = s["L"]
    at = lambda x: int(np.argmin(abs(xs - x)))
    Mcut_neg = min(0.0, r["Mu_min"][at(s["x1"] + L_ / s["cut"])], r["Mu_min"][at(s["x2"] - L_ / s["cut"])])
    Mcut_pos = max(r["Mu_max"][at(s["x1"] + L_ / 8)], r["Mu_max"][at(s["x2"] - L_ / 8)])
    Av = NL_ * BAR_A[v["sd"]]; dd = s["d"]; Vc = 0.53 * math.sqrt(fc) * s["b"] * dd
    phiVn = PHI_V * (Vc + Av * fys * dd / s["stir"]["s"])
    smax = min(dd / 2, Av * fys / (3.5 * s["b"]))
    s["checks"] = [
        ("Mu+ %s ≤ φMn เหล็กล่างรวม %s กก.-ม. (As %.2f ตร.ซม., d %.1f ซม.)" % ("{:,.0f}".format(s["Mpos"]), "{:,.0f}".format(s["phiMn_bot"]), AsB, dB), s["Mpos"] <= s["phiMn_bot"]),
        ("|Mu−| %s ≤ φMn เหล็กบนรวม %s กก.-ม. (As %.2f ตร.ซม., d %.1f ซม.)" % ("{:,.0f}".format(abs(min(s["Mneg1"], s["Mneg2"]))), "{:,.0f}".format(s["phiMn_top"]), AsT, dT), abs(min(s["Mneg1"], s["Mneg2"])) <= s["phiMn_top"]),
        ("จุดตัดเหล็กบนชั้น 2 ที่ L/%d: |Mu| %s ≤ φMn ชั้น 1 %s กก.-ม." % (s["cut"], "{:,.0f}".format(abs(Mcut_neg)), "{:,.0f}".format(cap_As(As1T, s["b"], d1T))), abs(Mcut_neg) <= cap_As(As1T, s["b"], d1T)) if s["top2"][0] > 0 else None,
        ("จุดตัดเหล็กล่างเสริมที่ L/8 (ยาว 3L/4): Mu %s ≤ φMn ชั้น 1 %s กก.-ม." % ("{:,.0f}".format(Mcut_pos), "{:,.0f}".format(cap_As(As1B, s["b"], d1B))), Mcut_pos <= cap_As(As1B, s["b"], d1B)) if s["bot2"][0] > 0 else None,
        ("Vu %s ≤ φVn %s กก. (RB%d@%.3f%s)" % ("{:,.0f}".format(s["Vu"]), "{:,.0f}".format(phiVn), v["sd"], v["s"], LEGS_TXT.get(NL_, "")), s["Vu"] <= phiVn),
        ("ปลอก %d ขา: เหล็กหลักบน/ล่างอย่างน้อย %d เส้นให้ขาปลอกยึด" % (NL_, NL_), nleg_ok(NL_, s["top"], s["bot"])) if NL_ > 2 else None,
        ("ระยะปลอก %.1f ≤ s,max %.1f ซม." % (v["s"] * 100, smax), v["s"] * 100 <= smax + 1e-6),
        *(_stir2_checks(s, v, Vc, Av, dd) if s["stir"].get("s2") else []),
        ("เหล็กบนเสริม 1 เส้นกลางแถวเหล็กหลัก: ระยะช่องว่างพอ", centre_fits(s["b"], s["top"], s["top2"], v["sd"])) if split2(s["top2"])[0] else None,
        ("เหล็กล่างเสริม 1 เส้นกลางแถวเหล็กหลัก: ระยะช่องว่างพอ", centre_fits(s["b"], s["bot"], s["bot2"], v["sd"])) if split2(s["bot2"])[0] else None,
        ("จำนวนเหล็กเสริมใน layer 2 (บน %d / ล่าง %d) ≤ เหล็กหลัก" % (split2(s["top2"])[1], split2(s["bot2"])[1]), split2(s["top2"])[1] <= s["top"][0] and split2(s["bot2"])[1] <= s["bot"][0])]
    if s.get("T3d"):              # 3D-frame torque capped at φTcr of the edited section
        s["T3c"] = min(s["T3d"], 4.0 * torsion_design(0.0, s["Vu"], s["b"], s["h"], s["d"])["phiTth"]); s["Tu"] = max(s["T1"], s["T2"], s["T3c"])
    s["TD"] = torsion_design(s["Tu"], s["Vu"], s["b"], s["h"], s["d"], v["sd"], v["s"] * 100, nl=NL_)
    if s["TD"]["need"]:
        TDv = s["TD"]; Alt, Alb, Als = tor_split(TDv["Al"], TDv["side_needed"])
        AsTreq = As_req(min(s["Mneg1"], s["Mneg2"]), s["b"], dT)[0]; AsBreq = As_req(s["Mpos"], s["b"], dB)[0]
        sur = max(0.0, AsT - AsTreq) + max(0.0, AsB - AsBreq) + 2 * s["tor"][0] * BAR_A[s["tor"][1]]
        s["checks"] += [("แรงบิด Tu %s > φTth %s กก.-ม. → ต้องออกแบบรับแรงบิด" % ("{:,.0f}".format(s["Tu"]), "{:,.0f}".format(TDv["phiTth"])), True),
                        ("หน้าตัดพอรับแรงเฉือน+แรงบิด: %.1f ≤ %.1f ksc" % (TDv["lhs"], TDv["rhs"]), TDv["ok_sec"]),
                        ("ปลอก (Av+2At)/s ใช้ %.4f ≥ ต้องการ %.4f ตร.ซม./ซม.%s และ s ≤ %.1f ซม." % (TDv["prov"], TDv["req"], (" ; ปลอกนอก At/s %.4f ≥ %.4f" % (BAR_A[v["sd"]] / (v["s"] * 100), TDv["At_s"])) if NL_ > 2 else "", TDv["smax"]), TDv["ok_s"]),
                        ("เหล็กตามยาวรับแรงบิด Al %.2f ≤ ส่วนเกินเหล็กบน/ล่าง + เหล็กข้าง %.2f ตร.ซม." % (TDv["Al"], sur), sur >= TDv["Al"] - 1e-6),
                        ("เหล็กข้างรับแรงบิด: ต้องมีเมื่อความลึกปลอก y1 %.1f > 30 ซม." % TDv["y1"], s["tor"][0] > 0) if TDv["side_needed"] else None]
    s["checks"] = [c for c in s["checks"] if c]
    EDIT_LOG.append("%s (%s): เหล็กบน %d-DB%d%s / เหล็กล่าง %d-DB%d%s, ปลอก RB%d@%.3f" % (
        sid_, s["orig"], s["top"][0], s["top"][1], (" + %d-DB%d ยาว L/%d ที่ริมคาน (%s)" % (s["top2"][0], s["top2"][1], s["cut"], lay_txt(s["top2"]))) if s["top2"][0] else "",
        s["bot"][0], s["bot"][1], (" + %d-DB%d กลางคาน 3L/4 (%s)" % (s["bot2"][0], s["bot2"][1], lay_txt(s["bot2"]))) if s["bot2"][0] else "", v["sd"], v["s"]) + LEGS_TXT.get(NL_, ""))

for r_ in POOLS:                 # rim beams holding the top of a pool wall: the water thrust at the rim bends them sideways (weak axis), over the pool length
    for k_ in ("x", "y"):
        for q_, R__ in (r_.get("W") or {}).get(k_, {}).get("Rt_side", {}).items():
            lo_, hi_ = (r_["x"] if q_ in ("S", "N") else r_["y"])
            for s in [s for s in BEAM_SPANS if s["line"] in r_.get("rim_lines", {}).get(q_, []) and min(s["x2"], hi_) - max(s["x1"], lo_) > 0.05]:
                Mu_ = r_["Sd"] * r_["LF"] * R__ * s["L"] ** 2 / 8.0          # simple span, the thrust taken over the whole span (conservative ; the floor slab beside it is ignored)
                dbs_ = min(s["top"][1], s["bot"][1]); As_ = BAR_A[s["top"][1]] + BAR_A[s["bot"][1]]; d_ = s["b"] - MAT["cover"] - 0.9 - dbs_ / 20.0
                a_ = As_ * fy / (0.85 * fc * s["h"]); phM_ = PHI_B * As_ * fy * (d_ - a_ / 2) / 100.0
                ok__ = phM_ >= Mu_
                r_["checks"].append(("คาน %s-%d รับแรงราบจากขอบบนผนังด้าน %s (%.0f กก./ม.): Mu %s ≤ φMn แกนอ่อน %s กก.-ม. (เหล็กมุม DB%d + DB%d)" % (s["line"], s["span_no"], q_, R__, "{:,.0f}".format(Mu_), "{:,.0f}".format(phM_), s["top"][1], s["bot"][1]), ok__))
                if not ok__: r_["ok"] = False
for s in BEAM_SPANS:            # torsion status of every span (auto-designed spans: section adequacy only ; edited spans: full check above)
    TDs = s.get("TD") or {}
    s["tor_ok"] = (not TDs.get("need")) or (TDs.get("ok_sec", True) and (s.get("stir") or {}).get("s_tor_ok", True) and all(o for _t, o in (s.get("checks") or []) if "แรงบิด" in _t or "Al" in _t or "(Av+2At)" in _t))
# regroup (roof beams only; not marked in the drawing)
if AUTO_NEED:
    _new = dict(AUTO_SEC)
    for _m in AUTO_NEED:
        b_, h_ = SEC.get(_m, (0.20, 0.40))
        if h_ < 0.60 - 1e-9: _new[_m] = [b_, round(h_ + 0.10, 2)]          # deepen to 60 cm, then widen to 30 cm, then deepen to 80 cm
        elif b_ < 0.30 - 1e-9: _new[_m] = [round(b_ + 0.05, 2), h_]
        elif h_ < 0.80 - 1e-9: _new[_m] = [b_, round(h_ + 0.10, 2)]
    if _new != AUTO_SEC:
        json.dump(_new, open(_AUTOF, "w")); print("RERUN auto section depth:", {k: _new[k] for k in AUTO_NEED if k in _new})
    else: print("auto section: limit reached for", sorted(AUTO_NEED))
GROUPS = {}
def gkey(s):
    return (s["level"], s["b"], s["h"], s["top"], s["bot"], s["stir"]["s"], tuple(s.get("tor", (0, 12))), s.get("sd", 6), s.get("nl", 2), s["stir"].get("s2"))
keys = []
for s in BEAM_SPANS:
    k = gkey(s)
    if k not in keys: keys.append(k)
# order: floor first by demand
fk = sorted([k for k in keys if k[0] == F], key=lambda k: (k[1] * k[2], k[3][0] * BAR_A[k[3][1]] + k[4][0] * BAR_A[k[4][1]], -k[5]))
rk = sorted([k for k in keys if k[0] == Rf], key=lambda k: (k[1] * k[2], k[3][0] * BAR_A[k[3][1]] + k[4][0] * BAR_A[k[4][1]], -k[5]))
GMAP = {}
for i, k in enumerate(rk): GMAP[k] = "RB%d" % (i + 1)
for s in BEAM_SPANS:
    s["group"] = s["orig"] if s["level"] in (F, MID) else GMAP[gkey(s)]
    GROUPS.setdefault(s["group"], []).append(s)
GROUP_INFO = {}
for g, sp in GROUPS.items():
    gov = max([s for s in sp if not s.get("mod")] or sp, key=lambda s: (abs(s["Mpos"]) + abs(min(s["Mneg1"], s["Mneg2"]))))      # mark = its unedited spans (an edited span keeps its own override)
    _spu = [s for s in sp if not s.get("mod")] or sp
    GROUP_INFO[g] = dict(spans=sp, gov=gov, b=gov["b"], h=gov["h"], top=gov["top"], bot=gov["bot"], s=gov["stir"]["s"], s2=gov["stir"].get("s2"), tor=max((tuple(x.get("tor", (0, 12))) for x in _spu), key=lambda t: t[0] * BAR_A[t[1]]), sd=max(x.get("sd", 6) for x in _spu), nl=max(x.get("nl", 2) for x in _spu),
                         total_len=sum(s["L"] for s in sp), origs=sorted(set(s["orig"] for s in sp)))

GROUP_INFO = dict(sorted(GROUP_INFO.items(), key=lambda kv: (kv[0].startswith('RB'), kv[0])))

# planter-box cantilever beams B1 (from structural plan) - nominal, design for min
B1_ITEMS = []

# ---------------------------------------------------------------- LONG-TERM DEFLECTION of RC beams (ACI 318-19 24.2): Branson Ie, λΔ = ξ/(1+50ρ'), ξ = 2.0 ;
# immediate δ from the line analysis (0.5Ig) rescaled by 0.5Ig/Ie ; δ = λΔ·δD + δL ≤ L/480 when the span carries masonry walls (damage-prone), else L/240
def lt_defl(b, h, d, Asb, Ast, Ma, dD, dL, L, cant, wall):
    """b, h, d (cm) ; Asb / Ast bottom / top steel (cm²) ; Ma service moment (kg-m, ≥ 0) ; dD / dL immediate δ at 0.5Ig (mm, signed) ; L (m)"""
    Ec = MAT["Ec"]; n = 2.04e6 / Ec; Ig = b * h ** 3 / 12; fr = 2.0 * math.sqrt(MAT["fc"]); Mcr = fr * Ig / (h / 2) / 100
    nA = n * max(Asb, 1e-6); x = (-nA + math.sqrt(nA * nA + 2 * b * nA * d)) / b; Icr = b * x ** 3 / 3 + nA * (d - x) ** 2
    Ie = Ig if Ma <= Mcr else min(Ig, (Mcr / Ma) ** 3 * Ig + (1 - (Mcr / Ma) ** 3) * Icr)
    k = 0.5 * Ig / Ie; rho_c = Ast / (b * d); lam = 2.0 / (1 + 50 * rho_c)
    dlt = lam * dD * k + dL * k; Le = 2 * L if cant else L; lim = Le * 1000 / (480 if wall else 240)
    return dict(Ig=Ig, Icr=Icr, Ie=Ie, Mcr=Mcr, Ma=Ma, k=k, lam=lam, dD=dD * k, dL=dL * k, d=dlt, lim=lim, wall=wall, ok=abs(dlt) <= lim + 1e-6)
for s_ in BEAM_SPANS:
    l_ = LN[s_["line"]]
    if l_["mat"] == ST or s_["line"] not in RES: continue
    r_ = RES[s_["line"]]; xs_ = np.asarray(r_["x"]); m_ = (xs_ >= s_["x1"] - 1e-6) & (xs_ <= s_["x2"] + 1e-6)
    if not m_.any(): continue
    EIr = MAT["Ec"] * 1e4 * 0.5 * l_["b_"] * l_["h_"] ** 3 / 12
    vD = -np.asarray(r_["D"]["v"])[m_] / EIr * 1000; vL = -np.asarray(r_["Lfull"]["v"])[m_] / EIr * 1000; vT = vD + vL
    iT = int(np.argmax(np.abs(vT))); iL = int(np.argmax(np.abs(vL)))
    dT_, dL_ = float(vT[iT]), float(vL[iL])
    Ma_ = max(0.0, float(np.max((np.asarray(r_["D"]["M"]) + np.asarray(r_["Lfull"]["M"]))[m_]))) if s_.get("cant") is False else float(np.max(np.abs((np.asarray(r_["D"]["M"]) + np.asarray(r_["Lfull"]["M"]))[m_])))
    wall_ = any(str(src).startswith("WALL") and min(b_, s_["x2"]) - max(a_, s_["x1"]) > 0.05 for (a_, b_, w_, src, *_r) in l_["D"])
    Asb = s_["bot"][0] * BAR_A[s_["bot"][1]] + s_["bot2"][0] * BAR_A[s_["bot2"][1]]; Ast = s_["top"][0] * BAR_A[s_["top"][1]]
    d_lt = min(face_d(s_["h"], s_["bot"], s_["bot2"], ds=s_["sd"] / 10.0)[1], face_d(s_["h"], s_["top"], s_["top2"], ds=s_["sd"] / 10.0)[1])   # = page chk.d (bar centroid)
    s_["lt"] = lt_defl(s_["b"], s_["h"], d_lt, Asb, Ast, Ma_, dT_ - dL_, dL_, s_["x2"] - s_["x1"], s_.get("cant"), wall_)
def _sup_w(sid, orient, level, lev=1, at=None):  # support width along the beam (cm): girder width, pedestal (ground floor) or column (upper floors / roof / mid) dimension
    if sid in LN:                         # girder: the span under the beam end (a span widened on the 3D page / by auto-pass counts)
        g_ = LN[sid]; w0_ = g_["b_"] * 100
        if at is None: return w0_
        sx_ = [p_ for _s, p_ in g_["sups"]]; ws_ = []
        for k_ in range(len(sx_) - 1):
            if sx_[k_] - 0.05 <= at <= sx_[k_ + 1] + 0.05:
                v_ = (EDITS.get("sec") or {}).get("%s-%d" % (sid, k_ + 1)); ws_.append(float(v_["b"]) if v_ and v_.get("b") else w0_)
        return max(ws_) if ws_ else w0_
    c_ = [x for x in COLUMNS if x["id"] == sid] if "COLUMNS" in globals() else []
    return None if not c_ else (c_[0]["psec"] if (level == F and lev <= 1) else c_[0]["sec"])["b" if orient == "x" else "h"]
def _wall_anchor(l_, kk_, nsp_, w_):
    """a discontinuous ground-beam end that sits in a lift-core / structural wall: the top bars anchor in the wall — along the wall when the
    beam is in line with it (straight bars into the wall length), across its thickness when it meets the wall square (twin of the page's wallAnchor)"""
    p_ = float(l_["sups"][kk_][1]); P_ = (p_, l_["fixed"]) if l_["orient"] == "x" else (l_["fixed"], p_); sg_ = -1.0 if kk_ == 0 else 1.0; best_ = w_
    for g_ in (globals().get("SW_LEGS") or []):
        h_ = float(g_["t"]) / 200.0 + 0.02
        if g_["orient"] == "x": inside_ = min(g_["x1"], g_["x2"]) - 0.02 <= P_[0] <= max(g_["x1"], g_["x2"]) + 0.02 and abs(P_[1] - g_["y1"]) <= h_
        else: inside_ = min(g_["y1"], g_["y2"]) - 0.02 <= P_[1] <= max(g_["y1"], g_["y2"]) + 0.02 and abs(P_[0] - g_["x1"]) <= h_
        if not inside_: continue
        if g_["orient"] == l_["orient"]:
            lo_, hi_ = (min(g_["x1"], g_["x2"]), max(g_["x1"], g_["x2"])) if g_["orient"] == "x" else (min(g_["y1"], g_["y2"]), max(g_["y1"], g_["y2"]))
            av_ = 100.0 * max(0.0, (hi_ - p_) if sg_ > 0 else (p_ - lo_))
        else: av_ = float(g_["t"])
        best_ = max(best_ or 0.0, av_)
    return best_
BEAM_DET_PENDING = True                # filled after the columns are designed (support widths) — see below
_ltng = [("%s-%d" % (s_["line"], s_["span_no"])) for s_ in BEAM_SPANS if s_.get("lt") and not s_["lt"]["ok"]]
if _ltng: EDIT_LOG.append("การแอ่นตัวระยะยาวเกินเกณฑ์: " + ", ".join(_ltng))
# ---------------------------------------------------------------- COLUMNS
# ---- column tie patterns (ACI 318-19 25.7.2.3 / วสท.: every corner bar and alternate bar held by a tie corner or crosstie hook ;
#      no unsupported bar farther than 15 cm clear from a supported bar). Legs per direction count for shear (diamond legs × cos 45°).
#   S = outer hoop ; X = crossties at every middle bar ; D = hoop + diamond (3 bars a face) ; H = an inner hoop round the middle bars of each face pair
#   with 2+ middle bars (a crosstie where there is one) ; old keys X1 / X2 → X, H3 → H
TIE_PAT = {"S": "ปลอกเดี่ยว", "X": "ปลอก + เหล็กรัดทุกเส้นกลางด้าน", "D": "ปลอก + ปลอกข้าวหลามตัด", "H": "ปลอกนอก + ปลอกใน"}
TIE_ALIAS = {"X1": "X", "X2": "X", "H3": "H"}
def tie_faces(sec_): return col_faces(sec_["b"], sec_["h"], sec_["n"])
def tie_clear(sec_, td):
    """largest clear gap (cm) between neighbouring bars on a column face (layout col_faces)"""
    nb, nh = tie_faces(sec_); c0 = MAT["cover"] + td / 10.0; db = sec_["db"] / 10.0
    return max((sec_["b"] - 2 * c0 - nb * db) / (nb - 1), (sec_["h"] - 2 * c0 - nh * db) / (nh - 1))
def tie_legs(tp, sec_):
    """tie legs per direction for shear (the smaller of the two directions) ; diamond legs × cos 45°"""
    nb, nh = tie_faces(sec_); tp = TIE_ALIAS.get(tp, tp)
    if tp == "X": return float(min(nb, nh))
    if tp == "D": return 2.0 + 2 ** 0.5
    if tp == "H": return float(min(2 + (2 if nb - 2 >= 2 else nb - 2), 2 + (2 if nh - 2 >= 2 else nh - 2)))
    return 2.0
def tie_auto(sec_, td):
    nb, nh = tie_faces(sec_)
    if max(nb, nh) <= 2: return "S"
    if max(nb, nh) <= 3 and tie_clear(sec_, td) <= 15.0 + 1e-9: return "S"     # one middle bar a face, ≤ 15 cm clear from the corners
    return "X"
def tie_res(tp, sec_, td): tp = TIE_ALIAS.get(tp, tp); return tp if tp in TIE_PAT else tie_auto(sec_, td)
def tie_ok(tp, sec_, td):
    nb, nh = tie_faces(sec_); tp = TIE_ALIAS.get(tp, tp)
    if tp == "S": return max(nb, nh) <= 2 or (max(nb, nh) <= 3 and tie_clear(sec_, td) <= 15.0 + 1e-9)
    if tp == "X": return max(nb, nh) >= 3
    if tp == "D": return nb == 3 and nh == 3
    if tp == "H": return max(nb, nh) >= 4
    return False
def tie_txt(td, ts, tp): return "RB%d@%.2f" % (td, ts) + ("" if tp == "S" else " " + TIE_PAT[tp])
def tie_coef(tp, sec_):
    """extra bar length of one tie set beyond the outer hoop = A·b' + B·h' + K·hook + Dg·4√((b'/2)² + (h'/2)²)  (b' = b − 2·cover)"""
    nb, nh = tie_faces(sec_); tp = TIE_ALIAS.get(tp, tp); A = B = K = Dg = 0.0
    if tp == "X": A, B, K = nh - 2, nb - 2, 2 * (nb - 2 + nh - 2)
    elif tp == "D": Dg, K = 1.0, 2.0
    elif tp == "H":
        if nb - 2 >= 2: A += 2.0 * (nb - 3) / (nb - 1); B += 2; K += 2
        elif nb - 2 == 1: B += 1; K += 2
        if nh - 2 >= 2: B += 2.0 * (nh - 3) / (nh - 1); A += 2; K += 2
        elif nh - 2 == 1: A += 1; K += 2
    return A, B, K, Dg
def col_k(b, h, n):
    """bars per b-face (the two faces along x, corners included) ; the rest go up the h-faces. The (k−1)+(m+1) bar gaps are shared in proportion to
    the side lengths (ties → the b-faces): square 4 → 2/2, 6 → 3/2, 8 → 3/3, 10 → 4/3, 12 → 4/4, 14 → 5/4, 16 → 5/5 (per face) ; a long side gets more bars"""
    n = int(n)
    if n <= 4: return 2
    sp = (n + 4) // 2 - 2
    sb = int(math.floor(sp * b / float(b + h) + 0.5 + 1e-9))
    return max(1, min(sp - 1, sb)) + 1
def col_faces(b, h, n):
    """(bars per b-face, bars per h-face), corners in both"""
    k = col_k(b, h, n); return k, (int(n) - 2 * k) // 2 + 2
def col_layers(b, h, n, db, td=0.6, cover=2.5):
    """bar layers across the depth h (distance from the top face, area) from the real layout col_bars"""
    L = {}
    for _x, y in col_bars(b, h, n, db, td, cover): k_ = round(h / 2 - y, 6); L[k_] = L.get(k_, 0.0) + BAR_A[db]
    return sorted(L.items())
def col_section_capacity(b, h, nbar, db, cover=2.5, tie=0.6):
    """P-M curve (phi applied) about the depth h, bar layers from the real layout (col_layers)."""
    As_t = nbar * BAR_A[db]
    dprime = cover + tie + db / 20.0
    layers = col_layers(b, h, nbar, db, tie, cover)
    Ag = b * h
    P0 = 0.85 * fc * (Ag - As_t) + fy * As_t
    phiPnmax = 0.80 * PHI_C * P0
    pts = []
    dt = h - dprime
    for c in list(np.linspace(0.5, 3 * h, 300)) + [1e6]:
        a = min(b1 * c, h)
        Cc = 0.85 * fc * a * b
        Fs = 0; Ms = 0
        for (yy, As) in layers:
            es = 0.003 * (c - yy) / c
            fs = max(-fy, min(fy, es * MAT["Es"]))
            if yy < a: fs = fs - 0.85 * fc if fs > 0 else fs
            Fs += fs * As; Ms += fs * As * (h / 2 - yy)
        Pn = Cc + Fs
        Mn = Cc * (h / 2 - a / 2) + Ms
        if CODE["phi_strain"]:      # ACI 318-19: phi from net tensile strain of the extreme tension bar
            et = 0.003 * (dt - c) / c; ety = fy / MAT["Es"]
            phi = min(0.90, max(PHI_C, PHI_C + (0.90 - PHI_C) * (et - ety) / 0.003))
        elif Pn >= 0.1 * fc * Ag: phi = PHI_C      # วสท./ACI 318-99: 0.7 -> 0.9 for low axial
        else: phi = 0.9 - (0.9 - PHI_C) * max(Pn, 0) / (0.1 * fc * Ag)
        pts.append((phi * Mn / 100.0, min(phi * Pn, phiPnmax)))   # kg-m , kg
    # pure tension
    pts.append((0.0, -0.9 * fy * As_t))
    pts = sorted(pts, key=lambda p: -p[1])
    return dict(pts=pts, phiPnmax=phiPnmax, P0=P0, As=As_t, rho=As_t / Ag)

# ---- exact biaxial bending + axial load (strain compatibility, rotated neutral axis) — twin of viewer colBiaxJ ; same grid / iterations / φ rule
COL_NF = 24
def col_bars(b, h, n, db, td=0.6, cover=2.5):
    """bar centres (cm, origin at the section centre ; x across b, y across h): k bars on each y-face, the rest up the x-faces
    (col_k: bar gaps shared by side length — square 4 → corners, 6 → 3+3, 8 → 3/2/3, 12 → 4/2/2/4 ; a long side gets more bars)"""
    dp = cover + td + db / 20.0; k = col_k(b, h, n); m = (n - 2 * k) // 2
    x0, x1, y0, y1 = -b / 2 + dp, b / 2 - dp, -h / 2 + dp, h / 2 - dp; pts = []
    for i in range(k):
        x = x0 + (x1 - x0) * i / (k - 1) if k > 1 else 0.0; pts += [(x, y0), (x, y1)]
    for j in range(1, m + 1):
        y = y0 + (y1 - y0) * j / (m + 1); pts += [(x0, y), (x1, y)]
    return pts
_CBF = P_DIR + "/.colbiax_cache.pkl"            # exact P-M results of earlier passes / runs (same inputs → same answer) ; the RERUN passes reuse them
try: _CBC = pickle.load(open(_CBF, "rb")) if os.path.exists(_CBF) else {}
except Exception: _CBC = {}
_CBN = len(_CBC)
def col_biax(b, h, n, db, td, Pu, Mx, My, cover=2.5):
    k_ = (b, h, n, db, td, round(float(Pu), 6), round(abs(float(Mx)), 6), round(abs(float(My)), 6), cover, fc, fy, MAT["Es"], bool(CODE["phi_strain"]), COL_NF, PHI_C, b1)
    r_ = _CBC.get(k_)
    if r_ is None: r_ = _CBC[k_] = _col_biax(b, h, n, db, td, Pu, Mx, My, cover)
    return dict(r_)
def _col_biax(b, h, n, db, td, Pu, Mx, My, cover=2.5):
    """capacity of the moment vector at axial load Pu (kg) ; Mx = moment with lever along x (depth b, from beams along x), My = lever along y (depth h), kg-m.
    Returns dict(cap = φMn along the demand direction (kg-m), ratio = |M| / cap, ok_P = Pu ≤ φPn,max)"""
    Es = MAT["Es"]; A = BAR_A[db]; bars = col_bars(b, h, n, db, td / 10.0 if td > 2 else td, cover); nb = len(bars)
    bx = np.array([p[0] for p in bars]); by = np.array([p[1] for p in bars])
    xs = (np.arange(COL_NF) + 0.5) / COL_NF * b - b / 2; ys = (np.arange(COL_NF) + 0.5) / COL_NF * h - h / 2
    FX, FY = np.meshgrid(xs, ys); FX = FX.ravel(); FY = FY.ravel(); dA = b * h / COL_NF ** 2
    Ag = b * h; Ast = nb * A; P0 = 0.85 * fc * (Ag - Ast) + fy * Ast; pmax = 0.80 * PHI_C * P0; ety = fy / Es
    _cache = {}; k85 = 0.85 * fc * dA; bl = list(zip(bx.tolist(), by.tolist())); rel = CODE["phi_strain"]
    def _prep(th):
        ux, uy = math.cos(th), math.sin(th); smax = (b / 2) * abs(ux) + (h / 2) * abs(uy)
        sf = FX * ux + FY * uy; o = np.argsort(sf, kind="stable"); s_ = sf[o]
        cx = np.concatenate([np.cumsum(FX[o][::-1])[::-1], [0.0]]); cy = np.concatenate([np.cumsum(FY[o][::-1])[::-1], [0.0]])
        sb = [x_ * ux + y_ * uy for x_, y_ in bl]; r_ = (ux, uy, smax, s_, cx, cy, sb, min(sb)); _cache[th] = r_; return r_
    def nominal(th, c):            # = fibre sum (suffix sums over the fibres sorted along the neutral-axis normal)
        ux, uy, smax, s_, cx, cy, sb, sbmin = _cache.get(th) or _prep(th)
        thr = smax - b1 * c; i0 = int(np.searchsorted(s_, thr, "left")); nblk = len(s_) - i0
        P = k85 * nblk; Mlx = k85 * float(cx[i0]); Mly = k85 * float(cy[i0])
        for (x_, y_), sbi in zip(bl, sb):
            fs = 0.003 * (sbi - (smax - c)) / c * Es; fs = -fy if fs < -fy else (fy if fs > fy else fs)
            if sbi >= thr and fs > 0: fs -= 0.85 * fc
            P += fs * A; Mlx += fs * A * x_; Mly += fs * A * y_
        if rel:
            et = 0.003 * ((smax - sbmin) - c) / c; phi = min(0.90, max(PHI_C, PHI_C + (0.90 - PHI_C) * (et - ety) / 0.003))
        elif P >= 0.1 * fc * Ag: phi = PHI_C
        else: phi = 0.9 - (0.9 - PHI_C) * max(P, 0.0) / (0.1 * fc * Ag)
        return min(phi * P, pmax), phi * Mlx / 100.0, phi * Mly / 100.0
    Mx, My = abs(Mx), abs(My); Mr = math.hypot(Mx, My)
    if Pu > pmax: return dict(cap=0.0, Pcap=pmax, ratio=Pu / pmax, ok_P=False, pmax=pmax)
    if not (math.isfinite(Mr) and math.isfinite(Pu)): return dict(cap=0.0, Pcap=pmax, ratio=99.0, ok_P=False, pmax=pmax, bad=True)   # = colBiaxJ
    if Mr < 1e-9: return dict(cap=0.0, Pcap=pmax, ratio=max(Pu, 0.0) / pmax, ok_P=True, pmax=pmax)
    radial = Pu > 1.0; e = Mr / Pu if radial else 0.0          # radial (as in FE programs): capacity on the ray through (Mu, Pu) ; Pu ≤ 0 → moment at constant P
    def at(th):
        g = (lambda q: q[0] * e - math.hypot(q[1], q[2])) if radial else (lambda q: q[0] - Pu)
        lo, hi = 0.1, 20.0 * max(b, h)
        if g(nominal(th, hi)) < 0: return None
        if g(nominal(th, lo)) >= 0: return nominal(th, lo)
        for _ in range(34):
            mid = (lo + hi) / 2
            if g(nominal(th, mid)) >= 0: hi = mid
            else: lo = mid
        return nominal(th, hi)
    psi = math.atan2(My, Mx); T = [-0.4 + (math.pi / 2 + 0.8) * i / 24 for i in range(25)]
    pts = [at(t) for t in T]; ang = [math.atan2(p[2], p[1]) if p else None for p in pts]
    best = None
    for i in range(24):
        if ang[i] is None or ang[i + 1] is None: continue
        if (ang[i] - psi) * (ang[i + 1] - psi) <= 0: best = i; break
    if best is None:
        cand_ = [p for p in pts if p]
        if not cand_: return dict(cap=0.0, Pcap=pmax, ratio=99.0, ok_P=False, pmax=pmax, radial=radial, bad=True)      # = colBiaxJ
        q = min(cand_, key=lambda p: abs(math.atan2(p[2], p[1]) - psi))
    else:
        lo, hi, flo = T[best], T[best + 1], ang[best] - psi
        for _ in range(14):
            mid = (lo + hi) / 2; q = at(mid); fm = math.atan2(q[2], q[1]) - psi
            if fm * flo <= 0: hi = mid
            else: lo, flo = mid, fm
        q = at((lo + hi) / 2)
    cap = math.hypot(q[1], q[2])
    return dict(cap=cap, Pcap=q[0], ratio=Mr / cap if cap > 0 else 99.0, ok_P=True, pmax=pmax, radial=radial)
def col_check(sec_, Pu, Mx, My, Lu, kc=None, td=None):
    """slenderness per axis (x: depth b, y: depth h) + exact biaxial P-M ; returns (sl dict with resultant Mc, cap, ratio)"""
    td_ = td if td is not None else sec_.get("td", 6)
    sn_ = kc[2] if (kc and len(kc) > 2) else None
    if sn_:                                                              # col_min: per-axis K (alignment chart with this section), lu, Cm
        Kx_, Ky_ = sln_K(sn_, sec_)
        sx = slender(Pu, Mx, sn_["lu"]["x"], sec_["h"], sec_["b"], (Kx_, kc[1]), sn_["cm"]["x"], sn_["r12"]["x"])
        sy = slender(Pu, My, sn_["lu"]["y"], sec_["b"], sec_["h"], (Ky_, kc[1]), sn_["cm"]["y"], sn_["r12"]["y"])
    else:
        sx = slender(Pu, Mx, Lu, sec_["h"], sec_["b"], kc); sy = slender(Pu, My, Lu, sec_["b"], sec_["h"], kc)
    r_ = col_biax(sec_["b"], sec_["h"], sec_["n"], sec_["db"], td_, Pu, sx["Mc"], sy["Mc"])
    g_ = sx if sx["klr"] >= sy["klr"] else sy
    sl = dict(g_, Mc=math.hypot(sx["Mc"], sy["Mc"]), M2=math.hypot(sx["M2"], sy["M2"]), delta=max(sx["delta"], sy["delta"]),
              kind="long" if "long" in (sx["kind"], sy["kind"]) else "short", warn=sx["warn"] or sy["warn"], Mcx=sx["Mc"], Mcy=sy["Mc"], dx=sx["delta"], dy=sy["delta"], biax=True)
    return sl, r_["cap"], r_["ratio"]

def phiMn_at(curve, Pu):
    pts = curve["pts"]
    # pts sorted by P descending; find M at P=Pu on the curve (max M for that P)
    best = 0.0
    for (m1, p1), (m2, p2) in zip(pts[:-1], pts[1:]):
        if (p1 - Pu) * (p2 - Pu) <= 0 and p1 != p2:
            t = (Pu - p1) / (p2 - p1)
            best = max(best, m1 + t * (m2 - m1))
    return best

COL_SEC = dict(b=20, h=20, n=4, db=12)
PED_SEC = dict(b=20, h=20, n=4, db=12)
COL_CURVE = col_section_capacity(COL_SEC["b"], COL_SEC["h"], COL_SEC["n"], COL_SEC["db"])
PED_CURVE = COL_CURVE

def beam_wu_on(col, level):
    """End moments transmitted to column (ACI coefficient approach)."""
    res = {"x": 0.0, "y": 0.0}
    for lid in ORDER:
        l = LN[lid]
        if l["level"] != level or l["mat"] == ST: continue      # steel roof beams: no end moment to columns
        ids = [s[0] for s in l["sups"]]
        if col not in ids: continue
        i = ids.index(col)
        _pin, _free = rel_of(lid)
        if i in _pin or i in _free: continue                     # released end / hinge / removed support: no moment to the column
        r = RES[lid]; xs = r["x"]
        spans = []; Mc_ = 0.0
        for k in (i - 1, i):
            if 0 <= k < len(l["sups"]) - 1 and (k in _free or (k + 1) in _free):     # cantilever span: root moment goes to the column
                Mc_ = max(Mc_, abs(r["Mu_min"][int(np.argmin(abs(xs - l["sups"][i][1])))])); continue
            if 0 <= k < len(l["sups"]) - 1:
                x1, x2 = l["sups"][k][1], l["sups"][k + 1][1]
                m = (xs > x1) & (xs < x2)
                wD = (abs(r["D"]["V_r"][int(np.argmin(abs(xs - x1)))]) + abs(r["D"]["V_l"][int(np.argmin(abs(xs - x2)))])) / (x2 - x1)
                wL = (abs(r["Lfull"]["V_r"][int(np.argmin(abs(xs - x1)))]) + abs(r["Lfull"]["V_l"][int(np.argmin(abs(xs - x2)))])) / (x2 - x1)
                spans.append((x2 - x1, fu(wD, wL), KD * wD))
        if not spans:
            M = Mc_
        elif len(spans) == 1:
            Ln, wu, _ = spans[0]
            M = max(wu * Ln ** 2 / 16.0, Mc_)
        else:
            (L1, w1, d1), (L2, w2, d2) = spans
            M = max(abs(w1 * L1 ** 2 - d2 * L2 ** 2), abs(w2 * L2 ** 2 - d1 * L1 ** 2)) / 12.0
        # beam along x produces moment about column y-axis -> call it 'x' direction
        res[l["orient"]] = max(res[l["orient"]], M)
    tc = TCOL.get((col, level))                                  # beam end torque (cantilever slab, mode ข) bends the column in the other plane
    if tc: res["x"] += tc["x"]; res["y"] += tc["y"]
    return res

COLKE = EDITS.get("colk", {}) or {}         # per-column effective length factor / design type (3D page: Design Reinforcement เสา)
def COLK(c):
    """(K, mode) of a column: per-column edit, else the design settings (par.col_K, par.col_mode) ; mode auto | short | long"""
    e = COLKE.get(c) or {}
    K = float(e.get("K") or PAR.get("col_K") or 1.0); mode = e.get("mode") or PAR.get("col_mode") or "auto"
    mode = mode if mode in ("auto", "short", "long") else "auto"
    if COLMIN and not e.get("K") and c in SLN: return (1.0, mode, SLN[c])
    return (max(0.5, min(K, 3.0)), mode)

SLN = {}                     # col_min: per column {lu, cm, r12, sbt, sbb (Σ 0.35·Ib/lb of the beams at the top / bottom joint per axis, m³), lc, lc2, ph, ps}
def sln_K(sn, sec):
    """braced-frame effective length factor per axis from the alignment chart (ACI R6.2.5, Ψ = Σ 0.70·Ic/lc ÷ Σ 0.35·Ib/lb ; far ends as built) —
    closed form K = (3ΨAΨB + 1.4(ΨA+ΨB) + 0.64) / (3ΨAΨB + 2(ΨA+ΨB) + 1.28), 0.5 ≤ K ≤ 1.0 ; twin: slnKJ"""
    out = []
    for ax, (dep, wid) in (("x", (sec["b"], sec["h"])), ("y", (sec["h"], sec["b"]))):
        Ic = wid * dep ** 3 / 12.0 / 1e8
        pd_ = sn.get("ps")                                               # pedestal [b, h] cm when it differs from the column
        Ip = ((pd_[1] * pd_[0] ** 3) if ax == "x" else (pd_[0] * pd_[1] ** 3)) / 12.0 / 1e8 if pd_ else Ic
        cA = 0.7 * Ic / sn["lc"] + (0.7 * Ic / sn["lc2"] if sn.get("lc2") else 0.0)
        cB = 0.7 * Ic / sn["lc"] + (0.7 * Ip / sn["ph"] if sn.get("ph") else 0.0)
        bA, bB = sn["sbt"][ax], sn["sbb"][ax]
        pA = cA / bA if bA > 1e-12 else 10.0; pB = cB / bB if bB > 1e-12 else 10.0
        K = (3 * pA * pB + 1.4 * (pA + pB) + 0.64) / (3 * pA * pB + 2 * (pA + pB) + 1.28)
        out.append(max(0.5, min(K, 1.0)))
    return out[0], out[1]

def slender(Pu, M2, Lu, b, h, kc=None, Cm=1.0, r12=None):
    """ACI 318 6.6.4 moment magnification ; kc = (K, mode): K effective length factor ; limit kLu/r 34 (braced, K ≤ 1) or 22 (sway, K > 1) ;
    mode auto → long column when kLu/r > limit ; short → δ = 1 (warning when kLu/r > limit) ; long → always magnified ;
    col_min: Cm = 0.6 − 0.4·M1/M2 (6.6.4.5.3, M1/M2 = r12 > 0 double curvature) and limit min(34 + 12·r12, 40) (6.2.5.1) ; Cm = 1 when M2,min governs"""
    K, mode = (kc[0], kc[1]) if kc else (1.0, "auto")
    Ig = b * h ** 3 / 12.0
    EI = 0.4 * MAT["Ec"] * Ig / (1 + 0.6)
    Pc = math.pi ** 2 * EI / (K * Lu * 100) ** 2
    r = 0.3 * h
    klr = K * Lu * 100 / r; lim = 22.0 if K > 1.0 + 1e-9 else (min(34.0 + 12.0 * r12, 40.0) if r12 is not None else 34.0)
    emin = 1.5 + 0.03 * h
    if Pu * emin / 100.0 > M2: Cm = 1.0
    M2 = max(M2, Pu * emin / 100.0)
    long_ = mode == "long" or (mode == "auto" and klr > lim)
    base = dict(klr=klr, lim=lim, K=K, mode=mode, kind="long" if long_ else "short", warn=(mode == "short" and klr > lim) or klr > 100, Pc=Pc, M2=M2, emin=emin)
    if not long_:
        return dict(base, delta=1.0, Mc=M2)
    delta = max(1.0, Cm / (1 - Pu / (0.75 * Pc))) if Pu < 0.75 * Pc else 99.0
    return dict(base, delta=delta, Mc=delta * M2, Cm=Cm)

COL_CANDS = [dict(b=20, h=20, n=4, db=12), dict(b=20, h=20, n=4, db=16), dict(b=25, h=25, n=4, db=16), dict(b=25, h=25, n=8, db=16),
             dict(b=30, h=30, n=8, db=16), dict(b=30, h=30, n=8, db=20), dict(b=35, h=35, n=8, db=20), dict(b=40, h=40, n=12, db=20), dict(b=50, h=50, n=12, db=25)]
# par.col_shape = "rect": rectangular sections join the automatic list (sorted by area, then steel) ; long side placed along the larger moment in the design loop
# par.col_min (setup "เสาเล็กที่สุด"): ACI 6.2.5 / 6.6.4 refinements (K from the alignment chart of the braced frame, Cm from the column end moments,
#   lu = clear height under the beams, kLu/r limit 34 + 12 M1/M2 ≤ 40), rectangular sizes grown one side at a time, beam stubs past exterior columns
#   for the hooked top bars (stub.json) before any column widening, column widening only in the direction of the beam that needs it
COLMIN = bool(PAR.get("col_min"))
COL_SHAPE = "rect" if (str(PAR.get("col_shape", "square")) == "rect" or COLMIN) else "square"
COL_RECT = [dict(b=30, h=20, n=6, db=12), dict(b=30, h=20, n=6, db=16), dict(b=40, h=20, n=6, db=16), dict(b=40, h=25, n=8, db=16), dict(b=50, h=25, n=8, db=16),
            dict(b=50, h=30, n=10, db=16), dict(b=60, h=30, n=10, db=20), dict(b=60, h=40, n=12, db=20)]
if COL_SHAPE == "rect": COL_CANDS = sorted(COL_CANDS + COL_RECT, key=lambda s_: (s_["b"] * s_["h"], s_["n"] * BAR_A[s_["db"]]))
CURVES = {i: col_section_capacity(c["b"], c["h"], c["n"], c["db"]) for i, c in enumerate(COL_CANDS)}
# drift control: smallest column candidate for every column not fixed by the user (col_min.json, raised after the drift check → RERUN)
_CMF = P_DIR + "/col_min.json"
COL_K0 = min(int(_fb_load(_CMF).get("k", 0)), len(COL_CANDS) - 1)
COL0 = COL_CANDS[COL_K0]
COLEDIT = EDITS.get("col", {}) or {}        # column sections fixed by the user on the 3D model page
# column sizes read from the drawing (PROJ col_dims {col: [b, h] cm}, rectangles only): the size is kept, bars sized (ρ 1–4 %, clear gaps ok), then +5 cm steps
COL_DIMS = {c_: (int(v_[0]), int(v_[1])) for c_, v_ in (PROJ.get("col_dims") or {}).items() if v_ and len(v_) >= 2}
def _dim_cands(b0, h0):
    out = []
    grow = [(g_, g_) for g_ in range(0, 25, 5)]
    if COLMIN: grow = sorted(((gb, gh) for gb in range(0, 25, 5) for gh in range(0, 25, 5)), key=lambda t: ((b0 + t[0]) * (h0 + t[1]), abs(t[0] - t[1])))   # one side at a time, smallest area first
    for gb_, gh_ in grow:
        b_, h_ = b0 + gb_, h0 + gh_; L_ = []
        for n_ in (4, 6, 8, 10, 12, 14, 16):
            for db_ in (12, 16, 20, 25):
                rho_ = n_ * BAR_A[db_] / (b_ * h_)
                if not (0.01 - 1e-9 <= rho_ <= 0.04): continue
                nb_, nh_ = col_faces(b_, h_, n_); c0_ = 2 * (2.5 + 0.6)
                if min((b_ - c0_ - nb_ * db_ / 10) / (nb_ - 1), (h_ - c0_ - nh_ * db_ / 10) / (nh_ - 1)) < max(4.0, 1.5 * db_ / 10): continue
                L_.append(dict(b=b_, h=h_, n=n_, db=db_))
        out += sorted(L_, key=lambda s_: (s_["n"] * BAR_A[s_["db"]], s_["n"]))
    return out or [dict(b=b0, h=h0, n=4, db=12)]
DIMC = {c_: _dim_cands(*v_) for c_, v_ in COL_DIMS.items()}
def CANDS_OF(c_): return DIMC.get(c_) or COL_CANDS
# ---------------------------------------------------------------- FLAT-SLAB ROOF (flatslab.py: DDM + punching shear) — loads straight to the columns
FLAT = None
if FLAT_ON:
    import flatslab as _FS
    _fc = [c for c in COLS if c not in NO_UPPER and (not FLAT_COLS or c in FLAT_COLS)]
    _fp = ROOF_EDIT.get("flat") or {}
    FLAT = _FS.design({c: cxy(c) for c in _fc}, {c: (COLEDIT[c]["b"], COLEDIT[c]["h"]) if c in COLEDIT else (COL0["b"], COL0["h"]) for c in _fc},
                      dict(t=float(_fp.get("t", 0.20)), head=_fp.get("head", "drop"), drop_t=float(_fp.get("drop_t", 0.10)), drop_k=float(_fp.get("drop_k", 1 / 3.0)),
                           cap=float(_fp.get("cap", 0.60)), LL=float(_fp.get("LL", 100.0)), SDL=float(_fp.get("SDL", 100.0)), auto=bool(_fp.get("auto", True)),
                           bars=EDITS.get("fsbar") or {}, method=PAR.get("flat_method") or _fp.get("method", "ddm")),
                      dict(fc=MAT["fc"], fy=MAT["fy"], kD=KD, kL=KL, phi_b=PHI_B, phi_v=PHI_V, cover=MAT["cover_slab"], gamma=MAT["gamma_c"], Hc=GEO["col_h"]))
    FLAT["z_top"] = GEO["z_roof"]
    for _c, (_PD, _PLf) in FLAT["col_P"].items(): COL_LOAD[_c]["roofD"] += _PD; COL_LOAD[_c]["roofL"] += _PLf      # (_PL is the pool module)
    EDIT_LOG.append("หลังคาพื้น Flat Slab (" + ("FEM" if FLAT.get("method") == "fem" else "DDM") + "): %d แผง หนา %.3f ม.%s ; DL %.0f (รวม SDL %.0f) LL %.0f กก./ตร.ม. ; เฉือนทะลุผ่าน %d/%d ต้น%s" % (
        len(FLAT["panels"]), FLAT["t"], (" + แป้นหัวเสา (drop panel) หนา %.3f ม." % FLAT["drop_t"]) if FLAT["head"] == "drop" else (" + หัวเสาบาน %.2f ม." % FLAT["cap"] if FLAT["head"] == "cap" else ""),
        FLAT["wD"], FLAT["SDL"], FLAT["LL"], sum(1 for v in FLAT["cols"].values() if v["ok"]), len(FLAT["cols"]),
        (" ; ปรับความหนาอัตโนมัติ %d รอบ" % FLAT["iter"]) if FLAT.get("iter") else ""))
    for _n in FLAT["notes"]: EDIT_LOG.append("Flat Slab: " + _n)
# ---------------------------------------------------------------- SEISMIC (มยผ. 1301/1302-61, equivalent static force, 1 storey)
#   W = roof dead load on columns + ½ wall weight + ½ column self-weight ; Ta = 0.02 H ; Cs = SDS/(R/Ie) ≤ SD1/(Ta R/Ie), ≥ max(0.01, 0.044 SDS Ie)
#   V shared by the columns that reach the roof in proportion to their flexural stiffness ; column end moment ME = Vi·Hc/2 (fixed–fixed portal)
SEISR = dict(on=False); E_FAC = 1.0
COL_K0_NEED = {}
def _drift_need(kind, drs):
    """drift NG with auto columns → the smallest candidate whose I (weak axis) brings the worst storey drift within the limit ; written at the end (RERUN)"""
    if not drs or not [c for c in COLS if c not in COLEDIT and c not in NO_UPPER]: return
    need = max(max(d_["dx"], d_["dy"]) / max(d_["lim"], 1e-9) for d_ in drs)
    if need <= 1.0 + 1e-6: return
    I0 = min(COL0["b"] * COL0["h"] ** 3, COL0["h"] * COL0["b"] ** 3)
    k_ = next((i for i in range(COL_K0, len(COL_CANDS)) if min(COL_CANDS[i]["b"] * COL_CANDS[i]["h"] ** 3, COL_CANDS[i]["h"] * COL_CANDS[i]["b"] ** 3) >= need * I0 * 1.02), len(COL_CANDS) - 1)
    COL_K0_NEED[kind] = k_
# ---------------------------------------------------------------- RC STRUCTURAL WALLS / LIFT CORES (shearwall.py) — lateral elements beside the columns
#   PROJ / edits "swalls": [{id, kind "wall", p1, p2, t} | {id, kind "core", cx, cy, Lx, Ly, t, door, door_w}, + Pd / Pl (kg) at the top] ;
#   each leg is a cantilever from the ground-beam level to the roof, in lat_share as a column with the equivalent stiffness index (shearwall.I_eq)
import shearwall as _SW
_swin = {}
for w_ in (PROJ.get("swalls") or []) + (EDITS.get("swalls") or []): _swin[w_["id"]] = w_
SWALLS_IN = [w_ for w_ in _swin.values() if not w_.get("deleted")]
SW_LEGS = [g_ for w_ in SWALLS_IN for g_ in _SW.legs_of(w_)]
_ZTOPB = LEVZ[NSTORY + 1] if EXPL else GEO["z_roof"]
def SW_ZL(g_):
    """level top of a wall leg (the last floor it reaches, m) — walls stop at their "top" level, default the building top"""
    t_ = g_.get("top")
    return LEVZ[max(2, min(int(t_), NSTORY + 1))] if (t_ and EXPL) else _ZTOPB
SW_ZT = lambda g_: SW_ZL(g_) + float(g_.get("ext") or 0.0)        # top of the wall (+ lift overrun above its top level)
SW_ROOF = {w_["id"]: _SW.lift_roof(w_) for w_ in SWALLS_IN if _SW.lift_roof(w_)}      # lift-roof slabs on cores: weight + LL to the core, in the BOQ
SW_HL = (GEO["z_roof"] - GEO["floor_top"]) * 100.0                # lateral lever of the walls (cm) — same base as the column springs
SW_LAT = []
for g_ in SW_LEGS:
    _Ie = _SW.I_eq(g_["lw"] * 100.0, g_["t"], SW_HL, NSTORY, GEO["col_h"] * 100.0, MAT["Ec"]); _oo = 0.0        # in-plane only (a thin wall bending out of plane is not a lateral element)
    SW_LAT.append(dict(id=g_["id"], x=(g_["x1"] + g_["x2"]) / 2, y=(g_["y1"] + g_["y2"]) / 2, kx=_Ie if g_["orient"] == "x" else _oo, ky=_Ie if g_["orient"] == "y" else _oo, orient=g_["orient"]))
# lateral model: "frame" = rigid floor diaphragms (master node at the floor centre of mass) in the 3D frame, wall legs as members, story
#   forces at the CM (+ accidental torsion ±5 % for seismic, wind at the plan centre) — the frame shares the load ; "share" = the older hand share (lat_share)
#   put at the column tops ; "auto" → frame for 2+ storeys or a building with walls
LAT_MODEL = str(PAR.get("lat_model", "auto"))
D3 = DIAPH and LAT_MODEL != "share" and (LAT_MODEL == "frame" or NSTORY > 1 or bool(SW_LEGS))
SW_FULL = bool(PAR.get("sw_full", not D3))   # walls designed for 100 % of the storey shear in their direction (building-frame system) ; columns keep their stiffness share ≥ 25 %
_C3F = P_DIR + "/col3d.json"; _S3F = P_DIR + "/sw3d.json"          # frame lateral forces of the last pass → column / wall design (RERUN until stable)
COL3D = _fb_load(_C3F) if D3 else {}; SW3D = _fb_load(_S3F) if D3 else {}
# roof level diaphragm (D3): "auto" = flexible when the top level has no slab (steel / sheet roof on RC roof beams), "rigid", "flexible"
_RD = str(PAR.get("roof_diaph", "auto"))
_ROOF_FLEX = _RD == "flexible" or (_RD == "auto" and not FLAT_ON and not (EXPL and any(int(z_.get("lev", 1)) == NSTORY + 1 for z_ in SLABS)))
_CM3F = P_DIR + "/colmin3d.json"; COLMIN3D = {k_: int(v_) for k_, v_ in _fb_load(_CM3F).items()} if D3 else {}
_HWF = P_DIR + ("/hookw_min.json" if COLMIN else "/hookw.json"); HOOKW = {k_: (int(v_) if not isinstance(v_, dict) else {a_: int(w_) for a_, w_ in v_.items()}) for k_, v_ in _fb_load(_HWF).items()}      # column width (cm) the hooked top bars of its beams need (col_min: per beam direction {x, y})
_STF = P_DIR + "/stub.json"
def _hook_fits(c, sec):
    w_ = HOOKW.get(c, 0)
    if isinstance(w_, dict): return sec["b"] >= w_.get("x", 0) and sec["h"] >= w_.get("y", 0)       # beam along x needs the column side along x (b)
    return min(sec["b"], sec["h"]) >= w_
_AX3F = P_DIR + "/ax3d.json"; AX3D = _fb_load(_AX3F) if D3 else {}         # torsional amplification Ax per level (มยผ. 1301/1302-61 eq. 3.5-2) of the last pass
TORS3D = []                                   # torsional irregularity check per storey / direction
SW_WPM = sum(g_["t"] / 100.0 * g_["lw"] * MAT["gamma_c"] for g_ in SW_LEGS)       # wall weight per metre of height (kg/m)
if SW_LEGS: ADD_LOG.append("ผนังรับแรงเฉือน/แกนลิฟต์ %d ชุด (%d ผืน): %s" % (len(SWALLS_IN), len(SW_LEGS), ", ".join("%s %.2f×%.0f ซม." % (g_["id"], g_["lw"], g_["t"]) for g_ in SW_LEGS)))
def lat_share(Vx, Vy, upper, sec_):
    """story shear of the roof diaphragm to the columns: rigid diaphragm -> direct (by stiffness) + torsion (CM - CR eccentricity) ; else by stiffness only ;
    structural walls (SW_LAT) take their stiffness share too (dg["walls"]) and the columns keep ≥ 25 % of the shear in each direction (dual system)"""
    kx = {c: sec_[c][1] * sec_[c][0] ** 3 for c in upper}; ky = {c: sec_[c][0] * sec_[c][1] ** 3 for c in upper}
    P = {c: cxy(c) for c in upper}
    for w_ in SW_LAT: kx[w_["id"]] = w_["kx"]; ky[w_["id"]] = w_["ky"]; P[w_["id"]] = (w_["x"], w_["y"])
    allk = list(upper) + [w_["id"] for w_ in SW_LAT]
    sx, sy = sum(kx.values()), sum(ky.values())
    wm = {c: max(COL_LOAD[c]["roofD"] + sum(v_[0] for v_ in COL_LOAD[c]["lv"].values()), 1.0) for c in upper}; Wt = sum(wm.values())
    xm = sum(wm[c] * P[c][0] for c in upper) / Wt; ym = sum(wm[c] * P[c][1] for c in upper) / Wt
    xr = sum(ky[c] * P[c][0] for c in allk) / sy; yr = sum(kx[c] * P[c][1] for c in allk) / sx
    J = sum(kx[c] * (P[c][1] - yr) ** 2 + ky[c] * (P[c][0] - xr) ** 2 for c in allk)
    Vi = {}; Vw = {}
    for c in allk:
        vx = Vx * kx[c] / sx; vy = Vy * ky[c] / sy; x0_, y0_ = vx, vy
        if DIAPH and J > 0:
            vx += abs(Vx * (ym - yr)) * kx[c] * abs(P[c][1] - yr) / J; vy += abs(Vy * (xm - xr)) * ky[c] * abs(P[c][0] - xr) / J
        if c in sec_: Vi[c] = dict(x=vx, y=vy, Mx=vx * GEO["col_h"] / 2, My=vy * GEO["col_h"] / 2, kx=kx[c], ky=ky[c], x0=x0_, y0=y0_, tx=vx - x0_, ty=vy - y0_)
        else: Vw[c] = dict(x=vx, y=vy, kx=kx[c], ky=ky[c], x0=x0_, y0=y0_)
    dual = {}
    if SW_LAT and upper:
        for ax_, V_ in (("x", Vx), ("y", Vy)):
            sc_ = sum(v_[ax_] for v_ in Vi.values()); f_ = (0.25 * V_ / sc_) if sc_ > 1e-9 and sc_ < 0.25 * V_ else 1.0
            dual[ax_] = f_
            if f_ > 1.0:
                for v_ in Vi.values():
                    v_[ax_] *= f_; v_["M" + ax_] = v_[ax_] * GEO["col_h"] / 2
    dg_ = {k: (float(v) if not isinstance(v, bool) else v) for k, v in dict(xm=xm, ym=ym, xr=xr, yr=yr, ex=xm - xr, ey=ym - yr, J=J, rigid=DIAPH).items()}
    if SW_LAT:                           # walls alone (building-frame system: the walls designed for the whole storey shear in a direction where they exist)
        wk_ = [w_["id"] for w_ in SW_LAT]; swx, swy = sum(kx[c] for c in wk_), sum(ky[c] for c in wk_)
        xr2 = sum(ky[c] * P[c][0] for c in wk_) / swy if swy > 0 else xr; yr2 = sum(kx[c] * P[c][1] for c in wk_) / swx if swx > 0 else yr
        J2 = sum(kx[c] * (P[c][1] - yr2) ** 2 + ky[c] * (P[c][0] - xr2) ** 2 for c in wk_); Wf_ = {}
        for c in wk_:
            vx = Vx * kx[c] / swx if swx > 0 else 0.0; vy = Vy * ky[c] / swy if swy > 0 else 0.0
            if DIAPH and J2 > 0: vx += abs(Vx * (ym - yr2)) * kx[c] * abs(P[c][1] - yr2) / J2; vy += abs(Vy * (xm - xr2)) * ky[c] * abs(P[c][0] - xr2) / J2
            Wf_[c] = dict(x=vx, y=vy)
        dg_["walls_full"] = Wf_
    if SW_LAT: dg_["walls"] = Vw; dg_["dual"] = dual; dg_["wall_frac"] = dict(x=sum(v_["x0"] for v_ in Vw.values()) / max(Vx, 1e-9), y=sum(v_["y0"] for v_ in Vw.values()) / max(Vy, 1e-9))     # direct (stiffness) part, without torsion
    return Vi, dg_
DIAPHR = None
if SEIS["on"]:
    _H = GEO["floor_top"] + sum(STORY_H); _Ta = 0.02 * _H
    _walls = sum((b - a) * w for l in LN.values() if l["level"] == F for (a, b, w, src, *_r) in l["D"] if str(src).startswith("WALL"))
    _upper = [c for c in COLS if c not in NO_UPPER]
    _sec = {c: (COLEDIT[c]["b"], COLEDIT[c]["h"]) if c in COLEDIT else (COL0["b"], COL0["h"]) for c in _upper}
    _cw = lambda h_: sum(_sec[c][0] * _sec[c][1] / 1e4 * MAT["gamma_c"] * h_ for c in _upper) + SW_WPM * h_      # column (+ structural wall) self-weight over a height h_
    # seismic weights by level: suspended floor j (top of storey j) = its reactions (slab, beams, walls on it) + columns ½ below + ½ above ; roof = roof + ½ top-storey walls + ½ top columns
    _LVW = [sum(floor_load(c, j + 2)[0] for c in COLS) + _cw(0.5 * (STORY_H[j] + STORY_H[j + 1])) for j in range(NSUSP)]
    _WR = sum(COL_LOAD[c]["roofD"] for c in COLS) + 0.5 * _walls + _cw(0.5 * STORY_H[-1])
    if EXPL: _WR = sum(COL_LOAD[c]["roofD"] + floor_load(c, NSTORY + 1)[0] for c in COLS) + _cw(0.5 * STORY_H[-1])      # 6D: walls are in each level's beam loads
    _W = _WR + sum(_LVW)
    R_DES = 7.0 if (SW_LEGS and float(SEIS["R"]) >= 7.5) else float(SEIS["R"])      # walls + special moment frame = dual system: R = 7 (Cd 5.5) for the forces ; the frame keeps its special detailing (R set = 8)
    if R_DES != float(SEIS["R"]): EDIT_LOG.append("มีผนังรับแรงเฉือน/แกนลิฟต์ร่วมกับโครงต้านแรงดัดพิเศษ (R = %g) → ระบบโครงสร้างคู่: ใช้ R = 7, Cd = 5.5 คำนวณแรงแผ่นดินไหวอัตโนมัติ (มยผ. 1301/1302-61 ตาราง 2.2-1) ; โครงยังคงรายละเอียดความเหนียวพิเศษ" % float(SEIS["R"]))
    _Ri = R_DES / SEIS["Ie"]
    _Cs = SEIS["SDS"] / _Ri
    if SEIS["SD1"] > 0: _Cs = min(_Cs, SEIS["SD1"] / (_Ta * _Ri))
    _Cs = max(_Cs, 0.01, 0.044 * SEIS["SDS"] * SEIS["Ie"])
    _V = _Cs * _W
    _kx = {c: _sec[c][1] * _sec[c][0] ** 3 for c in _upper}; _ky = {c: _sec[c][0] * _sec[c][1] ** 3 for c in _upper}
    _Vi, DIAPHR = lat_share(_V, _V, _upper, _sec)
    _Cd = float(SEIS.get("Cd") or CD_OF_R.get(round(R_DES * 2) / 2, 0.8 * R_DES))
    _SDC = _SZ.sdc(SEIS["SDS"], SEIS["SD1"], SEIS["Ie"], _Ta, SEIS["basin"])
    _sys_ok, E_FAC, _sys_note = _SZ.system_ok(R_DES, _SDC["cat"], _H)
    if E_FAC != 1.0:                                    # ประเภท ง + โครงความเหนียวปานกลาง: แรงแผ่นดินไหวสำหรับออกแบบกำลัง × 1.4 (ข้อ 2.3.1.2) — not for drift
        CODE = dict(CODE, E_combos=[(aD, aL, aE * E_FAC, nm.replace("1.0E", "1.4E")) for aD, aL, aE, nm in CODE["E_combos"]])
    SEISR = dict(on=True, sdc=_SDC, sys_ok=_sys_ok, E_fac=E_FAC, sys_note=_sys_note, basin=SEIS["basin"], zone=SEIS.get("zone"), loc=(SEIS.get("prov", ""), SEIS.get("amp", "")),
                 Ss=SEIS.get("Ss"), S1=SEIS.get("S1"), site=SEIS.get("site", "D"), imf=round(float(SEIS["R"]) * 2) / 2 == 5.0, H=_H, Ta=_Ta, W=_W, walls=_walls, Cs=_Cs, V=_V, R=R_DES, R_set=float(SEIS["R"]), Ie=SEIS["Ie"], SDS=SEIS["SDS"], SD1=SEIS["SD1"], Vi=_Vi, diaph=DIAPHR,
                 drift=drift_chk(_Vi, _sec, GEO["col_h"], "E", _Cd, SEIS["Ie"]))
    # vertical distribution (equivalent static): Fx = Cvx·V, Cvx = wx·hx^k / Σ wi·hi^k, k = 1 (T ≤ 0.5 s) … 2 (T ≥ 2.5 s) ; storey shear Vs = Σ F above
    _kexp = 1.0 if _Ta <= 0.5 else (2.0 if _Ta >= 2.5 else 1.0 + (_Ta - 0.5) / 2.0)
    _hx = [sum(STORY_H[:j + 1]) for j in range(NSTORY)]; _wx = _LVW + [_WR]
    _den = sum(w_ * h_ ** _kexp for w_, h_ in zip(_wx, _hx)); _Fx = [_V * w_ * h_ ** _kexp / _den for w_, h_ in zip(_wx, _hx)]
    _st = []
    for j in range(NSTORY):
        Vs_ = sum(_Fx[j:]); _upj = [c for c in _upper if COLTOP(c) > j + 1]           # 6D: the columns of this storey only
        Vis_, _d_ = lat_share(Vs_, Vs_, _upj, _sec) if Vs_ > 0 else ({}, None)
        dr_ = drift_chk(Vis_, _sec, STORY_H[j], "E", _Cd, SEIS["Ie"]) if Vis_ else None
        Px_ = _WR + sum(_LVW[j:]) + sum(COL_LOAD[c]["roofL"] + floors_above(c, j)[1] for c in COLS)
        _st.append(dict(st=j + 1, h=STORY_H[j], hx=_hx[j], w=_wx[j], F=_Fx[j], V=Vs_, drift=dr_, Px=Px_))
    SEISR.update(nstory=NSTORY, kexp=_kexp, stories=_st)
    _drift_need("E", [s_["drift"] for s_ in _st if s_["drift"]])
    # P-Δ (stability coefficient, ASCE 7-16 12.8.7 as used by มยผ. 1301/1302-61): θ = Px·Δ·Ie / (Vx·hsx·Cd) ≤ 0.10 → P-Δ may be neglected ;
    #   θmax = 0.5/(β·Cd) ≤ 0.25 with β = 1 (conservative) ; 0.10 < θ ≤ θmax → drifts and member forces × 1/(1 − θ) ; Px = unfactored D + L above the storey
    _Px = sum(COL_LOAD[c]["roofD"] + COL_LOAD[c]["roofL"] for c in COLS) + 0.5 * _walls + sum(0.5 * _sec[c][0] * _sec[c][1] / 1e4 * MAT["gamma_c"] * GEO["col_h"] for c in _upper)
    _dr = SEISR["drift"]; _hs = GEO["col_h"] * 1000.0; _thmax = min(0.5 / max(_Cd, 1e-9), 0.25)
    _pd = {}
    for d_ in ("x", "y"):
        _D = float(_dr["d" + d_]); th_ = _Px * _D * SEIS["Ie"] / max(_V * _hs * _Cd, 1e-9)
        _pd[d_] = dict(Delta=_D, theta=th_, amp=(1.0 / (1.0 - th_)) if 0.10 < th_ < 1.0 else 1.0, need=th_ > 0.10, ok=th_ <= _thmax + 1e-9)
    if NSTORY > 1: _Px = _st[0]["Px"]                    # storey 1 (largest P) ; every storey below
    SEISR["pdelta"] = dict(Px=_Px, V=_V, hsx=GEO["col_h"], Cd=_Cd, Ie=SEIS["Ie"], thmax=_thmax, dirs=_pd, ok=all(v_["ok"] for v_ in _pd.values()))
    for s_ in _st:
        s_["theta"] = {d_: (s_["Px"] * float(s_["drift"]["d" + d_]) * SEIS["Ie"] / max(s_["V"] * s_["h"] * 1000.0 * _Cd, 1e-9)) if s_["drift"] else 0.0 for d_ in ("x", "y")}
        s_["pd_ok"] = max(s_["theta"].values()) <= _thmax + 1e-9
    if NSTORY > 1:                                        # storey 1 row of the 1-storey table from the storey loop
        for d_ in ("x", "y"):
            th_ = _st[0]["theta"][d_]; SEISR["pdelta"]["dirs"][d_].update(theta=th_, Delta=float(_st[0]["drift"]["d" + d_]) if _st[0]["drift"] else 0.0,
                                                                          amp=(1.0 / (1.0 - th_)) if 0.10 < th_ < 1.0 else 1.0, need=th_ > 0.10, ok=th_ <= _thmax + 1e-9)
        SEISR["pdelta"]["ok"] = all(s_["pd_ok"] for s_ in _st)
        SEISR["drift_st_ok"] = all((s_["drift"] or {}).get("ok", True) for s_ in _st)
    # overstrength Ω0 (ASCE 7-16 table 12.2-1 / 12.3.3.3, used where มยผ. 1301/1302 asks for Ω0): moment frames Ω0 = 3 ; elements supporting
    #   discontinuous vertical members (beams under planted columns) are checked with Ω0·E in the 3D frame below
    SEISR["Omega0"] = float(SEIS.get("Omega0") or 3.0)
    EDIT_LOG.append("ประเภทการออกแบบต้านทานแผ่นดินไหว %s (ตาราง %s, ความสำคัญ %s) ; ระบบ R = %g %s" % (_SDC["cat"], _SDC["by"], _SDC["occ"], SEIS["R"], "ใช้ได้" if _sys_ok else "— " + _sys_note))
    EDIT_LOG.append("แรงแผ่นดินไหว (มยผ. 1301/1302): W = %s กก., Ta = %.3f วินาที, Cs = %.4f, V = %s กก. ต่อทิศ" % ("{:,.0f}".format(_W), _Ta, _Cs, "{:,.0f}".format(_V)))
# roof rise above the wall plate and ridge direction (for the wind on the roof)
if ROOF_AUTO and ROOF_AUTO_RES and ROOF_AUTO_RES["TRIS"]:
    ROOF_RISE = max(0.0, max(v[2] for t_ in ROOF_AUTO_RES["TRIS"] for v in t_) - ROOF_AUTO_RES["Z0"])
    ROOF_AXIS = ROOF_EDIT.get("rdir", "x") if ROOF_EDIT.get("type") == "gable" and ROOF_AUTO_RES["stats"].get("rect") else None
elif ROOF_AUTO: ROOF_RISE, ROOF_AXIS = 0.0, None
else: ROOF_RISE, ROOF_AXIS = RUN1 * TAN, None
# ---------------------------------------------------------------- WIND (มยผ. 1311-50, low-rise simplified procedure) — see wind_th.py
WINDR = dict(on=False)
if WIND["on"]:
    import wind_th as _WT
    _upper = [c for c in COLS if c not in NO_UPPER]
    _sec = {c: (COLEDIT[c]["b"], COLEDIT[c]["h"]) if c in COLEDIT else (COL0["b"], COL0["h"]) for c in _upper}
    _xs = [cxy(c)[0] for c in COLS]; _ys = [cxy(c)[1] for c in COLS]; _Bx, _By = max(_xs) - min(_xs), max(_ys) - min(_ys)
    _heave = GEO["floor_top"] + sum(STORY_H) + 0.20
    _rise = ROOF_RISE if "ROOF_RISE" in globals() else 0.0
    _ax = ROOF_AXIS if "ROOF_AXIS" in globals() else None
    _w = _WT.compute(WIND, _heave + _rise / 2, _heave, _rise, _Bx, _By, LOAD["slope_deg"], _ax, sum(STORY_H))
    _Vi, _dw = lat_share(_w["dir"]["x"]["F"], _w["dir"]["y"]["F"], _upper, _sec)
    DIAPHR = DIAPHR or _dw
    WINDR = dict(on=True, Vi=_Vi, diaph=_dw, Bx=_Bx, By=_By, drift=drift_chk(_Vi, _sec, GEO["col_h"], "W"), **_w, prov=WIND.get("prov", ""), group=WIND.get("group", "1"))
    if NSTORY > 1:                                      # storey shears: wall pressure taken as uniform over the height → V(storey s) = F·(H − h below s)/H ; drift per storey
        _Ht = sum(STORY_H); _wst = []
        for j in range(NSTORY):
            fr_ = (_Ht - sum(STORY_H[:j])) / _Ht; Vj_, _ = lat_share(_w["dir"]["x"]["F"] * fr_, _w["dir"]["y"]["F"] * fr_, _upper, _sec)
            _wst.append(dict(st=j + 1, h=STORY_H[j], frac=fr_, Vx=_w["dir"]["x"]["F"] * fr_, Vy=_w["dir"]["y"]["F"] * fr_, drift=drift_chk(Vj_, _sec, STORY_H[j], "W")))
        WINDR["stories"] = _wst
        _drift_need("W", [s_["drift"] for s_ in _wst if s_["drift"]])     # terrain: from wind_th.compute (A forced when V ≤ 25 m/s)
    EDIT_LOG.append("แรงลม (มยผ. 1311-50): %s กลุ่ม %s V = %.1f ม./วินาที, q = %.1f กก./ตร.ม., Ce = %.2f → แรงเฉือนชั้น X %s / Y %s กก." % (
        WIND.get("prov") or "-", WIND.get("group"), _w["V"], _w["q"], _w["Ce"], "{:,.0f}".format(_w["dir"]["x"]["F"]), "{:,.0f}".format(_w["dir"]["y"]["F"])))
# ---------------------------------------------------------------- STRUCTURAL WALL DESIGN (after the seismic / wind storey shears)
#   in-plane base shear of a leg = its lat_share part of the storey-1 shear ; base moment = Σ storey shears × storey heights + storey-1 shear × pedestal height ;
#   gravity on the leg = own weight from the footing top + the wall record's Pd / Pl ; special walls (18.10) when the seismic R ≥ 5
SWALL = dict(on=False)
if SW_LEGS:
    _ped_h = GEO["floor_top"] - (GEO["ftg_base"] + GEO["ftg_t"]); _hw = GEO["z_roof"] - (GEO["ftg_base"] + GEO["ftg_t"])
    _upS = [c for c in COLS if c not in NO_UPPER]
    _secS = {c: (COLEDIT[c]["b"], COLEDIT[c]["h"]) if c in COLEDIT else (COL0["b"], COL0["h"]) for c in _upS}
    def _wall_forces(stv, rec=None):    # stv: [(Vx, Vy, h)] storey 1..N → {leg: (V base, M base, M base of the direct part)} in-plane ; rec: {leg: [storey V]} filled
        out_ = {g_["id"]: [0.0, 0.0, 0.0] for g_ in SW_LEGS}
        if rec is not None:
            for g_ in SW_LEGS: rec[g_["id"]] = [[0.0, 0.0] for _ in stv]
        for j_, (Vx_, Vy_, h_) in enumerate(stv):
            if Vx_ <= 0 and Vy_ <= 0: continue
            _v, _d = lat_share(Vx_, Vy_, _upS, _secS)
            for g_ in SW_LEGS:
                v_ = _d["walls"][g_["id"]][g_["orient"]]; vs_ = v_
                if SW_FULL:                 # walls designed for the whole shear in their direction (walls only share it) — never less than the stiffness share
                    v_ = max(v_, _d["walls_full"][g_["id"]][g_["orient"]])
                if rec is not None: rec[g_["id"]][j_] = [vs_, v_]        # [stiffness share (+ torsion), design shear]
                v0_ = _d["walls"][g_["id"]][g_["orient"] + "0"]       # translation share only: the torsion couple of a core cancels in its own footing
                if j_ == 0: out_[g_["id"]][0] = v_; out_[g_["id"]][1] += v_ * _ped_h; out_[g_["id"]][2] += v0_ * _ped_h
                out_[g_["id"]][1] += v_ * h_; out_[g_["id"]][2] += v0_ * h_
        return out_
    _FE = _wall_forces([(s_["V"], s_["V"], s_["h"]) for s_ in SEISR["stories"]], SW_STV.setdefault("E", {})) if SEISR.get("on") else {}
    if WINDR.get("on"):
        _FW = _wall_forces([(s_["Vx"], s_["Vy"], s_["h"]) for s_ in WINDR["stories"]] if WINDR.get("stories") else [(WINDR["dir"]["x"]["F"], WINDR["dir"]["y"]["F"], GEO["col_h"])], SW_STV.setdefault("W", {}))
    else: _FW = {}
    if D3 and SW3D:                          # D3: the wall forces of the 3D frame (diaphragm share, accidental torsion) of the last pass
        for _g, _o in SW3D.items():
            if "E" in _o and SEISR.get("on"): _FE[_g] = tuple(_o["E"]); SW_STV.setdefault("E", {})[_g] = [[v_, v_] for v_ in _o.get("stE", [])]
            if "W" in _o and WINDR.get("on"): _FW[_g] = tuple(_o["W"]); SW_STV.setdefault("W", {})[_g] = [[v_, v_] for v_ in _o.get("stW", [])]
    _special = bool(SEISR.get("on")) and float(SEIS.get("R", 3)) >= 5.0
    _cmb = [(aD, aL, aE, nm, "E") for aD, aL, aE, nm in CODE["E_combos"]] if SEISR.get("on") else []
    _cmb += [(aD, aL, aW, nm, "W") for aD, aL, aW, nm in CODE["W_combos"]] if WINDR.get("on") else []
    _mat = dict(fc=MAT["fc"], fy=MAT["fy"], fyt=MAT["fys"], cover=MAT["cover"], gamma=MAT["gamma_c"])
    _legd = []
    _ABS = PROJ.get("absorbed_cols") or {}
    for g_ in SW_LEGS:
        _ab = [c for c, (x_, y_, w_id) in _ABS.items() if w_id == g_["wall"] and min(g_["x1"], g_["x2"]) - 0.35 <= x_ <= max(g_["x1"], g_["x2"]) + 0.35
               and min(g_["y1"], g_["y2"]) - 0.35 <= y_ <= max(g_["y1"], g_["y2"]) + 0.35]
        if _ab:                                             # absorbed column → wall-end boundary bars ≥ the column's (ρ 1 % of its section, or the user's bars)
            def _As_c(c):
                e_ = COLEDIT.get(c) or {}; b_, h_ = float(e_.get("b", COL0["b"])), float(e_.get("h", COL0["h"]))
                n_, d_ = e_.get("n"), e_.get("db")
                return max(0.01 * b_ * h_, (int(n_) * 3.14159265 * float(d_) ** 2 / 400.0) if n_ and d_ else 0.0)
            g_["Ab_min"] = max(_As_c(c) for c in _ab); g_["abs_cols"] = _ab
        w_ = _swin[g_["wall"]]; nl_ = sum(1 for q_ in SW_LEGS if q_["wall"] == g_["wall"]); Ltot = sum(q_["lw"] for q_ in SW_LEGS if q_["wall"] == g_["wall"])
        fr_ = g_["lw"] / max(Ltot, 1e-9)                    # the wall record's top load shared by leg length
        F_ = dict(VE=_FE.get(g_["id"], (0, 0, 0))[0], ME=_FE.get(g_["id"], (0, 0, 0))[1], VW=_FW.get(g_["id"], (0, 0, 0))[0], MW=_FW.get(g_["id"], (0, 0, 0))[1],
                  NE=float((SW3D.get(g_["id"]) or {}).get("NE", 0.0)) if D3 else 0.0, NW=float((SW3D.get(g_["id"]) or {}).get("NW", 0.0)) if D3 else 0.0,
                  ME0=_FE.get(g_["id"], (0, 0, 0))[2], MW0=_FW.get(g_["id"], (0, 0, 0))[2])
        _gv = list(SW_GRAV.get(g_["wall"], [0.0, 0.0]))     # + the beams / slab edges bearing on the wall (wallcut)
        if FEM_ON:                                          # FEM slabs: their tributary share out, the plate reactions on the wall in
            for sid_, v_ in (SW_GSRC.get(g_["wall"]) or {}).items():
                if sid_ in _FEMSIDS: _gv[0] -= v_[0]; _gv[1] -= v_[1]
            _gv[0] += float((SW_FEM.get(g_["wall"]) or [0.0, 0.0])[0]); _gv[1] += float((SW_FEM.get(g_["wall"]) or [0.0, 0.0])[1])
        _lr = SW_ROOF.get(g_["wall"])
        if _lr:                                             # lift-roof slab: self weight + 50 kg/m² finish, LL (maintenance) on the core
            _A = (_lr["x"][1] - _lr["x"][0]) * (_lr["y"][1] - _lr["y"][0]); _gv[0] += _A * (_lr["t"] * MAT["gamma_c"] + 50.0) + _lr.get("P", 0.0); _gv[1] += _A * _lr["LL"]
        _hwl = SW_ZT(g_) - (GEO["ftg_base"] + GEO["ftg_t"])   # this leg's height (its top level / overrun)
        d_ = _SW.design_leg(g_, F_, _mat, _special, NSTORY, _hwl, (float(w_.get("Pd", 0) or 0) + _gv[0]) * fr_, (float(w_.get("Pl", 0) or 0) + _gv[1]) * fr_, _cmb)
        d_["F"] = F_; d_["hw"] = _hwl; _legd.append(d_)
    # par.core_box: a core / wall record of 2+ legs designed as ONE section for its vertical bars (box / C, flange action) — the legs keep their own
    #   shear (horizontal bars, Ve, boundary check) ; their vertical bars, ρl and P-M check come from the section design (shearwall.core_design)
    CORE_BOX = bool(PAR.get("core_box", False)); _cores = {}
    if CORE_BOX:
        for w_ in SWALLS_IN:
            lg_ = [q_ for q_ in _legd if q_["leg"]["wall"] == w_["id"]]
            if len(lg_) < 2 or len({q_["leg"]["orient"] for q_ in lg_}) < 2: continue          # one straight wall: nothing to join
            cd_ = _SW.core_design(lg_, _mat, _cmb, rb=w_.get("rb")); _cores[w_["id"]] = cd_
            V_ = cd_["ver"]
            for q_ in lg_:
                bb_ = cd_["bars"][q_["leg"]["id"]]
                q_["ver"] = dict(q_["ver"], db=V_["db"], s=V_["s"], nb=V_["nb"], dbb=V_["dbb"], rl=q_["curt"] * _SW.BA[V_["db"]] / (q_["t"] * V_["s"]), bars=bb_, As=sum(a__ for _x, a__ in bb_))
                q_["sep"] = dict(gov=q_["gov"], ratio=q_["ratio"])          # leg-by-leg result kept for the comparison in the report
                q_["box_gov"] = dict(cd_["gov"])          # the leg's own gov (in-plane Pu / Mu / Vu) stays for the boundary-element height and the leg table
                ck_ = []
                for c_ in q_["checks"]:
                    if c_[0].startswith("เหล็กตั้ง"):
                        c_ = (c_[0], q_["ver"]["rl"] >= q_["rl_min"] - 1e-12, "DB%d @%.1f ซม. ρl %.4f + ขอบผนัง %d-DB%d ต่อปลาย (ทั้งแกน)" % (V_["db"], V_["s"], q_["ver"]["rl"], V_["nb"], V_["dbb"]))
                    elif c_[0].startswith("แรงอัด + ดัด"):
                        c_ = ("แรงอัด + ดัด (P-M หน้าตัด%sทั้งแกน %s)" % ("กล่อง" if not (_swin[w_["id"]].get("door") or "") else "ตัว C", w_["id"]), cd_["ok"],
                              "%s แนว %s: Pu %.0f กก., Mu %.0f ≤ φMn %.0f กก.-ม. (แยกผืน: อัตราส่วน %.2f)" % (cd_["gov"]["nm"], cd_["gov"]["d"].upper(), cd_["gov"]["Pu"], cd_["gov"]["Mu"], cd_["gov"]["phiMn"], q_["sep"]["ratio"]))
                    elif c_[0].startswith("ขอบผนังแทนเสา"):
                        c_ = (c_[0], V_["nb"] * _SW.BA[V_["dbb"]] >= float(q_["leg"].get("Ab_min", 0) or 0) - 1e-9, "%d-DB%d = %.2f ≥ %.2f ตร.ซม." % (V_["nb"], V_["dbb"], V_["nb"] * _SW.BA[V_["dbb"]], float(q_["leg"].get("Ab_min", 0) or 0)))
                    ck_.append(c_)
                if q_["special"]:          # boundary elements from the stress of the whole section (18.10.6.3): σ = Pu/Ag + Mu·c/I of the core
                    over_ = [d__ for d__, v__ in cd_["sig"].items() if v__ > cd_["sig_lim"]]
                    if not over_: q_["be"] = None
                    elif not q_["be"] and any(q_["leg"]["orient"] != d__ for d__ in over_):        # a flange across a direction over the limit: confined over its length
                        _hd = 12 if V_["dbb"] >= 20 else 9; _sb = max(5.0, math.floor(min(q_["t"] / 3.0, 6 * V_["dbb"] / 10.0, 15.0) / 2.5) * 2.5); _bc = q_["t"] - 2 * _mat["cover"]
                        _ar = 0.09 * _sb * _bc * _mat["fc"] / _mat.get("fyt", _mat["fy"]); _lg = max(2, math.ceil(_ar / _SW.BA[_hd] - 1e-9))
                        q_["be"] = dict(L=q_["lw"], db=_hd, s=_sb, legs=_lg, Ash=_lg * _SW.BA[_hd], Ash_req=_ar, sig=max(cd_["sig"].values()))
                    _bt_ = ("ต้องมี (σ ทั้งแกน %.1f > 0.2f'c = %.1f ksc): ยาว %.0f ซม. ปลอก %s%d %d ขา @%.1f ซม. (Ash %.2f ≥ %.2f ตร.ซม.)" % (
                                max(cd_["sig"].values()), cd_["sig_lim"], q_["be"]["L"], "RB" if q_["be"]["db"] == 9 else "DB", q_["be"]["db"], q_["be"]["legs"], q_["be"]["s"], q_["be"]["Ash"], q_["be"]["Ash_req"])
                            if q_["be"] else "ไม่ต้อง (σ ทั้งแกน %.1f ≤ 0.2f'c = %.1f ksc)" % (max(cd_["sig"].values()), cd_["sig_lim"]))
                    ck_ = [((c_[0], True, _bt_) if c_[0].startswith("ขอบผนังพิเศษ") else c_) for c_ in ck_]
                if cd_.get("bix"):
                    _bg = max(cd_["bix"], key=lambda b__: b__["ratio"])
                    ck_.append(("แรงแผ่นดินไหวสองทิศพร้อมกัน (100%% + 30%%) ทั้งแกน", all(b__["ok"] for b__ in cd_["bix"]), "%s: Pu %.0f กก., Mx %.0f, My %.0f กก.-ม. → อัตราส่วน %.2f" % (_bg["nm"], _bg["Pu"], _bg["Mx"], _bg["My"], _bg["ratio"])))
                q_["checks"] = ck_; q_["ok"] = all(c_[1] for c_ in ck_)
                q_["ratio"] = max(cd_["ratio"], q_["Ve"] / max(q_["hor"]["phiVn"], 1e-6)); q_["box"] = w_["id"]
            EDIT_LOG.append("แกน %s ทำงานเป็นหน้าตัดเดียว: เหล็กตั้ง DB%d @%.0f + ขอบ %d-DB%d ทุกผืน ; อัตราส่วน P-M %.2f (แยกผืน %.2f) ; เหล็กตั้งรวม %.1f ตร.ซม. (แยกผืน %.1f)" % (
                w_["id"], V_["db"], V_["s"], V_["nb"], V_["dbb"], cd_["ratio"], cd_["sep"]["ratio"], cd_["ver"]["As"], cd_["sep"]["As"]))
    _wd = []
    for w_ in SWALLS_IN:
        lg_ = [q_ for q_ in _legd if q_["leg"]["wall"] == w_["id"]]
        if not lg_: continue
        PDw = sum(q_["PD"] for q_ in lg_); PLw = sum(q_["PL"] for q_ in lg_)
        # service lateral moments on the footing: seismic 0.7E, wind 1.0W ; x-direction legs → moment about y (My), y-legs → Mx
        #   (direct / translation part: the torsion shares of a core's legs are an internal couple — the legs are designed for them, the footing is not overturned by them)
        _My = max(0.7 * sum(q_["F"]["ME0"] for q_ in lg_ if q_["leg"]["orient"] == "x"), sum(q_["F"]["MW0"] for q_ in lg_ if q_["leg"]["orient"] == "x"))
        _Mx = max(0.7 * sum(q_["F"]["ME0"] for q_ in lg_ if q_["leg"]["orient"] == "y"), sum(q_["F"]["MW0"] for q_ in lg_ if q_["leg"]["orient"] == "y"))
        _pit = float(w_.get("pit", 1.2 if w_.get("kind") == "core" else 0.0) or 0.0)      # lift pit: the core's pile cap is the pit floor
        _frb = {k_: v_ for k_, v_ in (w_.get("ftg_rb") or {}).items() if k_ != "sump"} or None; _sump = (w_.get("ftg_rb") or {}).get("sump")
        if PAR.get("ftg_kind", "pile") == "pile":        # pile caps (project default): the wall / core stands on its own pile group
            _pc = PILE_CAT[LOAD["pile"]]; _PaW = min(LOAD["pile_Pa"], _pc["Pst"])
            ft_ = _SW.footing_pile([q_["leg"] for q_ in lg_], PDw, PLw, _Mx, _My, _PaW, 0.25 * _PaW, _pc["D"], MAT["fc"], MAT["fy"], MAT["cover_ftg"], MAT["gamma_c"], fix=_frb)
        else:
            ft_ = _SW.footing([q_["leg"] for q_ in lg_], PDw, PLw, _Mx, _My, LOAD["qa"] * 1000.0, MAT["fc"], MAT["fy"], MAT["cover_ftg"], MAT["gamma_c"], fix=_frb)
            ft_["kind"] = "spread"
        if _sump and float(_sump.get("L") or 0) > 0 and float(_sump.get("B") or 0) > 0:      # sump pit in the pit floor: bars cut by it put back beside it (as many as cut, half each side), ld past the opening
            _sL, _sB, _sD = float(_sump["L"]), float(_sump["B"]), float(_sump.get("D") or 0.3); _sp = ft_["s"] / 100.0; _ld = 40 * ft_["db"] / 1000.0
            _nx = max(1, math.ceil(_sB / _sp)); _ny = max(1, math.ceil(_sL / _sp))
            ft_["sump"] = dict(L=_sL, B=_sB, D=_sD, nx=_nx, ny=_ny, ex=math.ceil(_nx / 2), ey=math.ceil(_ny / 2), db=int(ft_["db"]), Lx=_sL + 2 * _ld, Ly=_sB + 2 * _ld,
                               ok=bool(_sD <= ft_["t"] - 0.20), txt="บ่อพักน้ำ %.2f×%.2f ลึก %.2f ม.: เสริมรอบช่อง ข้างละ %d-DB%d (แนว X ยาว %.2f) และ %d-DB%d (แนว Y ยาว %.2f) ; พื้นใต้บ่อพักหนา %.2f ม." % (
                                   _sL, _sB, _sD, math.ceil(_nx / 2), int(ft_["db"]), _sL + 2 * _ld, math.ceil(_ny / 2), int(ft_["db"]), _sB + 2 * _ld, ft_["t"] - _sD))
            if not ft_["sump"]["ok"]: ft_["ok"] = False; ft_["sump_ng"] = "บ่อพักน้ำลึก %.2f ม. — พื้นใต้บ่อเหลือ %.2f < 0.20 ม." % (_sD, ft_["t"] - _sD)
        ft_["pit"] = _pit; ft_["ztop"] = round(min(GEO["ftg_base"] + GEO["ftg_t"], GEO["floor_top"] - _pit - 0.15) if _pit > 0 else GEO["ftg_base"] + GEO["ftg_t"], 3)
        _wd.append(dict(id=w_["id"], kind=w_.get("kind", "wall"), rec=w_, legs=[q_["leg"]["id"] for q_ in lg_], PD=PDw, PL=PLw, Mx=_Mx, My=_My, ftg=ft_,
                        ok=all(q_["ok"] for q_ in lg_) and ft_["ok"]))
    _s1 = SEISR.get("stories", [{}])[0] if SEISR.get("on") else None
    _wf = lat_share(1000.0, 1000.0, _upS, _secS)[1] if _upS else {}
    for wid_, r_ in SW_ROOF.items():
        EDIT_LOG.append("พื้นหลังคาลิฟต์ %s: %.2f × %.2f ม. หนา %.0f ซม. ที่ระดับ +%.2f (น้ำหนักลงผนังแกนลิฟต์)" % (wid_, r_["x"][1] - r_["x"][0], r_["y"][1] - r_["y"][0], 100 * r_["t"],
                        max(SW_ZT(g_) for g_ in SW_LEGS if g_["wall"] == wid_)))
    for q_ in _legd:                      # lift-pit walls: the core walls below the ground floor hold the soil (and water) back
        w0_ = next((w_ for w_ in _wd if w_["id"] == q_["leg"]["wall"]), None); _hp = float((w0_ or {}).get("ftg", {}).get("pit") or 0.0)
        if not w0_ or _hp <= 0 or not q_.get("ver"): continue
        _hpw = round(GEO["floor_top"] - float(w0_["ftg"].get("ztop", GEO["floor_top"] - _hp - 0.15)), 3)
        _ck = _SW.pit_wall(_hpw, q_["t"], q_.get("curt", 1), int(q_["ver"]["db"]), float(q_["ver"]["s"]), MAT["fc"], MAT["fy"])
        q_["checks"] = list(q_["checks"]) + [_ck]; q_["ok"] = bool(q_["ok"] and _ck[1])
    SWALL = dict(on=True, box=CORE_BOX, cores={k_: {kk_: v_ for kk_, v_ in c_.items() if kk_ != "bars"} for k_, c_ in _cores.items()}, full=SW_FULL, roofs={k_: dict(v_, z=max(SW_ZT(g_) for g_ in SW_LEGS if g_["wall"] == k_), **_SW.roof_design(v_, MAT["fc"], MAT["fy"], MAT["gamma_c"])) for k_, v_ in SW_ROOF.items()}, special=_special, legs=_legd, walls=_wd, hw=_hw, ped_h=_ped_h, frac=_wf.get("wall_frac"), dual=_wf.get("dual"),
                 ok=all(q_["ok"] for q_ in _legd) and all(w_["ok"] for w_ in _wd))
    for k_, r_ in SWALL["roofs"].items():
        if r_.get("warn"): EDIT_LOG.append("⚠ หลังคาลิฟต์ %s: %s" % (k_, r_["warn"]))
    EDIT_LOG.append("ผนังรับแรงเฉือน: รับแรงด้านข้าง X %.0f %% / Y %.0f %% ของแรงเฉือนชั้น ; %s ; %d/%d ผืนผ่าน" % (
        100 * (SWALL["frac"] or {}).get("x", 0), 100 * (SWALL["frac"] or {}).get("y", 0), "ผนังพิเศษ (ACI 18.10)" if _special else "ผนังทั่วไป (ACI บทที่ 11)", sum(1 for q_ in _legd if q_["ok"]), len(_legd)))
def seis_col(c, Pg_c, Pg_p, colD, colL, pedD, pedL, Mcol, Mped, bb_, hh_, cur, pdim=None, pcur=None):
    """lateral (seismic E / wind W) combinations for a column / pedestal; returns (ratio_col, ratio_ped, detail)"""
    out = []; rcm = rpm = 0.0
    for R_, combos in ((SEISR, CODE["E_combos"]), (WINDR, CODE["W_combos"])):
      if not R_.get("on") or c not in R_["Vi"]: continue
      v = R_["Vi"][c]; ME = max(v["Mx"], v["My"])
      for aD, aL, aE, nm in combos:
        Pc = aD * colD + aL * colL; Pp = aD * pedD + aL * pedL; g = aD / KD
        Mc_ = g * Mcol + aE * ME; Mp_ = g * Mped + aE * ME
        scE = slender(max(Pc, 1.0), Mc_, HC(c), bb_, hh_, COLK(c)); spE = slender(max(Pp, 1.0), Mp_, ped_h, *(pdim or (bb_, hh_)))
        cc_ = phiMn_at(cur, Pc); cp_ = phiMn_at(pcur or cur, Pp)
        rc_ = scE["Mc"] / cc_ if cc_ > 0 else 9; rp_ = spE["Mc"] / cp_ if cp_ > 0 else 9
        rcm = max(rcm, rc_); rpm = max(rpm, rp_); out.append(dict(combo=nm, Pc=Pc, Mc=scE["Mc"], rc=rc_, Pp=Pp, Mp=spE["Mc"], rp=rp_, lat="W" if R_ is WINDR else "E"))
    return rcm, rpm, out
def col_check_t(sec_, P, Mx, My, Lu, kc, td):
    """col_check, and for net tension (P < 0, wind uplift of the roof): Tu/φTn + M/φMn(P = 0) ≤ 1, φTn = 0.90·As·fy — twin colCheckTJ"""
    if P >= 1.0: return col_check(sec_, P, Mx, My, Lu, kc, td)
    sl_, cap_, r0 = col_check(sec_, 1.0, Mx, My, Lu, kc, td)
    return sl_, cap_, max(-P, 0.0) / (0.90 * sec_["n"] * BAR_A[sec_["db"]] * fy) + r0
def roof_up(c):
    """wind uplift of the steel roof on column c (service, kg) — ROOF_UPC"""
    return (ROOF_UPC or {}).get("col", {}).get(c, 0.0) if c not in NO_UPPER else 0.0
def seis_col_b(c, Pg_c, Pg_p, colD, colL, pedD, pedL, Mx, My, Mpx, Mpy, sec_, psec_, td_c, td_p):
    """lateral (seismic E / wind W) combinations, each lateral direction separately, exact biaxial check ; returns (ratio_col, ratio_ped, detail)
    wind combinations carry the roof uplift on the column (aW·U) ; with the lateral wind off, the uplift alone with the low-gravity wind combination"""
    out = []; rcm = rpm = 0.0; U_ = roof_up(c)
    sets = [(SEISR, CODE["E_combos"], "E", ("x", "y")), (WINDR, CODE["W_combos"], "W", ("x", "y"))]
    if not WINDR.get("on") and U_ > 0: sets.append((dict(on=True, Vi={c: dict(Mx=0.0, My=0.0)}), [x for x in CODE["W_combos"] if x[1] == 0], "W", ("u",)))
    f3_ = COL3D.get(c) if D3 else None              # D3: lateral N, M of the column / pedestal from the 3D frame (diaphragm, ±5 % torsion) of the last pass
    for R_, combos, lat, dirs in sets:
      if not R_.get("on") or (c not in R_["Vi"] and not (f3_ and lat in f3_)): continue
      v = R_["Vi"].get(c) or dict(Mx=0.0, My=0.0)
      for aD, aL, aE, nm in combos:
        up = aE * U_ if lat == "W" else 0.0
        Pc0 = aD * colD + aL * colL - up; Pp0 = aD * pedD + aL * pedL - up; g = aD / KD
        for d_ in dirs:
          vr_ = ((f3_ or {}).get(lat) or {}).get(d_) if d_ in ("x", "y") else None
          for q_ in ([(sN, w_) for w_ in vr_ for sN in (1, -1)] if vr_ else [(0, None)]):
            sN, w_ = q_
            if w_: Pc = Pc0 + sN * aE * w_[0]; Pp = Pp0 + sN * aE * w_[3]; ex, ey, epx, epy = aE * w_[1], aE * w_[2], aE * w_[4], aE * w_[5]
            else:
                Pc, Pp = Pc0, Pp0; ex, ey = (aE * v["Mx"], 0.0) if d_ == "x" else ((0.0, aE * v["My"]) if d_ == "y" else (0.0, 0.0)); epx, epy = ex, ey
            scE, cc_, rc_ = col_check_t(sec_, Pc, g * Mx + ex, g * My + ey, HC(c), COLK(c), td_c)
            spE, cp_, rp_ = col_check_t(psec_, Pp, g * Mpx + epx, g * Mpy + epy, ped_h, None, td_p)
            rcm = max(rcm, rc_); rpm = max(rpm, rp_)
            out.append(dict(combo=nm + (" (%s)" % d_.upper() if d_ != "u" else " (แรงยกหลังคา)") + (" + แรงยก %.0f" % up if up > 0 and d_ != "u" else "") + ((" [โครง 3 มิติ N%s]" % ("+" if sN > 0 else "−")) if w_ else ""), Pc=Pc, Mc=scE["Mc"], rc=rc_, Pp=Pp, Mp=spE["Mc"], rp=rp_, lat=lat))
    return rcm, rpm, out
COLUMNS = []
ped_h = GEO["floor_top"] - (GEO["ftg_base"] + GEO["ftg_t"])
def HC(c): return COLH.get(c, GEO["col_h"])   # top of footing -> top floor beam
import frame3d as F3D
DIA3D = []                                   # rigid diaphragms of the last frame run (level, CM, weight) — report / page
def frame_model(colsec, with_lat=True):
    """build + solve the 3D space frame (frame3d.py) with column / pedestal sections colsec = {col: {"sec":…, "psec":…}} ;
    with_lat: add the lateral W / E story-force cases (needs SEISR / WINDR). Returns the model and the results."""
    import frame3d as F3D
    _Ec = MAT["Ec"] * 1e4; _Gc = _Ec / 2.4; _Es = MAT["steel_E"] * 1e4
    _nodes, _nkey = [], {}
    def _nd(x, y, z, tag=""):
        k = (round(x, 3), round(y, 3), round(z, 3), tag)
        if k not in _nkey: _nkey[k] = len(_nodes); _nodes.append((x, y, z))
        return _nkey[k]
    _lz = lambda l: (l.get("z") if l["level"] == MID else ((LEVZ[LEV(l)] if LEV(l) > 1 else GEO["floor_top"]) if l["level"] == F else GEO["z_roof"]))
    _cv_ids = {cv["id"] for cv in CBEAMS}
    _cols = [c for c in COLS if c not in DEL_COLS]
    _ZS = [GEO["floor_top"] + sum(STORY_H[:j]) for j in range(1, NSTORY)] if not EXPL else []       # suspended (typical) floors 2..N ; 6D: every level has its own lines
    _colz = {c: {GEO["floor_top"]} | ({GEO["floor_top"] + HC(c) + (H_ABOVE1 if NSTORY > 1 else 0.0)} | set(_ZS) if c not in NO_UPPER else set()) for c in _cols}
    if EXPL: _colz = {c: {GEO["floor_top"]} | ({LEVZ[COLTOP(c)]} if c not in NO_UPPER else set()) for c in _cols}
    _pos = {lid: set() for lid in LN}
    for lid, l in LN.items():
        _pos[lid] |= {l["a"], l["b"]} | {p_ for _s, p_ in l["sups"]} | {p_[0] for p_ in l["PD"]} | {p_[0] for p_ in l["PL"]}
        for sid, p_ in l["sups"]:
            if sid in _colz:
                _colz[sid].add(_lz(l))
                if l["level"] == F and sid not in NO_UPPER: _colz[sid] |= set(_ZS)
            elif sid in LN: _pos[sid].add(l["fixed"])
    # analysis FEM: mesh of every cast-in-place two-way slab (≥ 8 divisions a side, ≤ 0.5 m) ; its edge points become nodes of the edge beams
    _fem = []; _FEMTRIB = dict(D=0.0, L=0.0)
    if FEM_ON:
        for z in SLABS:
            if z["kind"] != "twoway" or z.get("open") or z["id"] in UPPER_GS or z.get("elv"): continue      # pool base on its own lower beams: tributary method
            lv_ = int(z.get("lev") or 1); zz_ = (LEVZ[lv_] if (EXPL and lv_ > 1) else GEO["floor_top"])
            (x0_, x1_), (y0_, y1_) = z["x"], z["y"]
            nx_ = max(8, int(math.ceil((x1_ - x0_) / 0.5 - 1e-9))); ny_ = max(8, int(math.ceil((y1_ - y0_) / 0.5 - 1e-9)))
            gx_ = [x0_ + (x1_ - x0_) * i / nx_ for i in range(nx_ + 1)]; gy_ = [y0_ + (y1_ - y0_) * j / ny_ for j in range(ny_ + 1)]
            t_ = float(z.get("t") or SLAB_SEC["S1"]["t"])
            qD_ = float(z["qD"]) if z.get("qD") is not None else (SLAB_SEC["S1"]["t"] * 2400 + LOAD["SDL"])
            qL_ = float(z["qL"]) if z.get("qL") is not None else LOAD["LL"]
            _fem.append(dict(id=z["id"], z=zz_, lev=lv_, gx=gx_, gy=gy_, t=t_, qD=qD_, qL=qL_, x=z["x"], y=z["y"], stk=1))
            if not EXPL and lv_ == 1:            # typical floors 2..N: the same slab on every storey of the plan (its own LL / SDL / deleted slabs per floor)
                for j_, zs_ in enumerate(_ZS):
                    fv_ = FVAR.get(j_ + 2)
                    if fv_ and fvar_on(fv_) and z["id"] in set(fv_["del_slabs"]): continue
                    qL2_ = (float(fv_["LL"]) if (fv_ and fvar_on(fv_) and fv_["LL"] is not None) else qL_)
                    qD2_ = qD_ + ((float(fv_["SDL"]) - LOAD["SDL"]) if (fv_ and fvar_on(fv_) and fv_["SDL"] is not None) else 0.0)
                    _fem.append(dict(id=z["id"], z=zs_, lev=lv_, gx=gx_, gy=gy_, t=t_, qD=qD2_, qL=qL2_, x=z["x"], y=z["y"], stk=j_ + 2))
            for lid, l in LN.items():
                if l["level"] != F or LEV(l) != lv_ or l["mat"] == ST: continue
                if l["orient"] == "x" and min(abs(l["fixed"] - y0_), abs(l["fixed"] - y1_)) < 1e-3:
                    _pos[lid] |= {v_ for v_ in gx_ if l["a"] - 1e-6 <= v_ <= l["b"] + 1e-6}
                if l["orient"] == "y" and min(abs(l["fixed"] - x0_), abs(l["fixed"] - x1_)) < 1e-3:
                    _pos[lid] |= {v_ for v_ in gy_ if l["a"] - 1e-6 <= v_ <= l["b"] + 1e-6}
    _femids = {f_["id"] for f_ in _fem}
    for cv in CBEAMS:
        for kind_, sid_, pos_ in cv["ends"]:
            if kind_ == "beam": _pos[sid_].add(pos_)
            else: _colz[sid_].add(cv["z"] if cv["level"] == MID else (GEO["floor_top"] if cv["level"] == F else GEO["z_roof"]))
    _els, _eload = [], {"D": {}, "L": {}}
    _supp = {}; _colseg = {c: [] for c in _cols}
    def _rc(b, h, kI):
        b, h = b / 100.0, h / 100.0; a_, c_ = min(b, h), max(b, h); J = (1 / 3.0 - 0.21 * a_ / c_ * (1 - (a_ / c_) ** 4 / 12)) * a_ ** 3 * c_
        return dict(E=_Ec, G=_Gc, A=b * h, Iy=kI * b * h ** 3 / 12, Iz=kI * h * b ** 3 / 12, J=0.15 * J)
    for c in _cols:                                          # columns: base (footing top) → floor → (line levels) → top
        x_, y_ = cxy(c); zb = GEO["ftg_base"] + GEO["ftg_t"]; cs_ = colsec[c]
        zs = sorted({round(z_, 3) for z_ in _colz[c] if z_ > zb + 1e-6})          # rounded like the node keys: 9.549999… and 9.55 are one level, not a zero-length segment
        if c in PLANTED: zb = LEVZ[PLANT_BASE[c]] if (EXPL and c in PLANT_BASE) else GEO["floor_top"]; zs = [z_ for z_ in zs if z_ > zb + 1e-6]
        nb = _nd(x_, y_, zb)
        if c not in PLANTED: _supp[nb] = [True] * 6
        prev = nb; zp = zb
        for z_ in zs:
            n_ = _nd(x_, y_, z_); sec_ = cs_["psec"] if z_ <= GEO["floor_top"] + 1e-6 else cs_["sec"]
            pr_ = _rc(sec_["b"], sec_["h"], KI_C); e_ = dict(n1=prev, n2=n_, rel=[], kind="col", col=c, ped=z_ <= GEO["floor_top"] + 1e-6, **pr_)
            _eload["D"][len(_els)] = (0.0, 0.0, -sec_["b"] * sec_["h"] / 1e4 * MAT["gamma_c"]); _colseg[c].append(len(_els)); _els.append(e_); prev = n_; zp = z_
    # lateral levels (story tops) ; wall legs as vertical members (D3): gross section × 0.70, shear deformation (5/6 A), fixed at the wall footing top
    _LZ = [LEVZ[k_] for k_ in range(2, NSTORY + 2)] if EXPL else ([GEO["floor_top"] + sum(STORY_H[:j]) for j in range(1, NSTORY)] + [GEO["z_roof"]])
    _wallseg = {}
    if D3 and SW_LEGS:
        _wz0 = {w_["id"]: w_["ftg"].get("ztop", GEO["ftg_base"] + GEO["ftg_t"]) for w_ in (SWALL.get("walls") or [])} if isinstance(globals().get("SWALL"), dict) else {}
        for g_ in SW_LEGS:
            xw, yw = (g_["x1"] + g_["x2"]) / 2, (g_["y1"] + g_["y2"]) / 2; t_, lw_ = g_["t"] / 100.0, g_["lw"]
            bx, by = (lw_, t_) if g_["orient"] == "x" else (t_, lw_)          # plan size along x / y
            pr_ = dict(E=_Ec, G=_Gc, A=bx * by, Iz=KI_C * by * bx ** 3 / 12, Iy=KI_C * bx * by ** 3 / 12, J=0.15 * (1 / 3.0) * min(bx, by) ** 3 * max(bx, by), Asy=5 / 6.0 * bx * by, Asz=5 / 6.0 * bx * by)
            z0_ = _wz0.get(g_["wall"], GEO["ftg_base"] + GEO["ftg_t"]); nb = _nd(xw, yw, z0_, "W"); _supp[nb] = [True] * 6; prev = nb; _wallseg[g_["id"]] = []
            _zw = [z_ for z_ in _LZ if z0_ + 1e-6 < z_ <= SW_ZL(g_) + 1e-6]
            if float(g_.get("ext") or 0.0) > 0.05: _zw.append(SW_ZT(g_))           # lift overrun: a free top segment above the last diaphragm
            for z_ in _zw:
                n_ = _nd(xw, yw, z_, "W"); _wallseg[g_["id"]].append(len(_els))
                _els.append(dict(n1=prev, n2=n_, rel=[], kind="wall", leg=g_["id"], **pr_)); prev = n_
        # lift core / walls meeting at a corner act together (flange action): at every level a rigid arm from each leg's centre to the
        # corner point (crossing of the two leg axes), shared by both legs — the vertical shear at the corner passes between them
        _corner = {}
        for g1 in SW_LEGS:
            for g2 in SW_LEGS:
                if g1["wall"] != g2["wall"] or g1["orient"] != "x" or g2["orient"] != "y": continue
                cx_, cy_ = g2["x1"], g1["y1"]; e1_, e2_ = g2["t"] / 100.0, g1["t"] / 100.0
                if min(g1["x1"], g1["x2"]) - e1_ <= cx_ <= max(g1["x1"], g1["x2"]) + e1_ and min(g2["y1"], g2["y2"]) - e2_ <= cy_ <= max(g2["y1"], g2["y2"]) + e2_:
                    _corner.setdefault(g1["id"], []).append((cx_, cy_)); _corner.setdefault(g2["id"], []).append((cx_, cy_))
        for g_ in SW_LEGS:
            xw, yw = (g_["x1"] + g_["x2"]) / 2, (g_["y1"] + g_["y2"]) / 2; t_, lw_ = g_["t"] / 100.0, g_["lw"]
            Ir_ = 10.0 * t_ * lw_ ** 3 / 12
            for (cx_, cy_) in _corner.get(g_["id"], []):
                for ei_ in _wallseg.get(g_["id"], []):
                    zt_ = _nodes[_els[ei_]["n2"]][2]
                    _els.append(dict(n1=_els[ei_]["n2"], n2=_nd(cx_, cy_, zt_, "WC"), rel=[], kind="wall_arm", leg=g_["id"], E=_Ec * 10, G=_Gc * 10, A=10 * t_ * lw_, Iy=Ir_, Iz=Ir_, J=Ir_))
    _lineel = {}
    _lvls = lambda l: [(_lz(l), lid_key) for lid_key in [None]] + ([(z_, j_ + 2) for j_, z_ in enumerate(_ZS)] if l["level"] == F else [])
    for lid, z_, stk in [(lid, z_, k_) for lid in ORDER for z_, k_ in _lvls(LN[lid])]:   # beams (every storey): nodes at supports / loads / other beams, ≤ 0.5 m
        l = LN[lid]; ax = l["orient"] == "x"; _pin, _free = rel_of(lid)
        pts = sorted(_pos[lid]); fine = []
        for a_, b_ in zip(pts[:-1], pts[1:]):
            n_ = max(1, int(math.ceil((b_ - a_) / 0.5))); fine += [a_ + (b_ - a_) * i / n_ for i in range(n_)]
        fine.append(pts[-1])
        supi = {round(p_, 4): (i, sid) for i, (sid, p_) in enumerate(l["sups"])}
        def nid(p_):
            x_, y_ = (p_, l["fixed"]) if ax else (l["fixed"], p_); s_ = supi.get(round(p_, 4))
            # a support released as free over a column: own node (the beam does not touch the column) ; a plain cantilever tip ("FREE", no column)
            # stays a shared node so a beam resting on the tip (e.g. an edge beam on two cantilevers) is connected — else it floats (singular K)
            return _nd(x_, y_, z_, "free:" + lid if (s_ and s_[0] in _free and s_[1] in _colz) else "")
        steel = l["mat"] == ST
        LK = lid if stk is None else (lid, stk)
        _lineel[LK] = []
        _fv = FVAR.get(stk) if (stk and l["level"] == F) else None          # upper floor with its own plan (6C): its loads, its absent spans
        _fon = bool(_fv) and fvar_on(_fv)
        _sxl = [q_ for _s, q_ in l["sups"]]
        _fg = [(min(l["a"], _sxl[0]) if k2 == 0 else _sxl[k2], max(l["b"], _sxl[k2 + 1]) if k2 == len(_sxl) - 2 else _sxl[k2 + 1])
               for k2 in range(len(_sxl) - 1) if _fon and "%s-%d" % (lid, k2 + 1) in _fv["del_spans"]]
        _fDL = dict(zip(("D", "L"), floor_items(l, _fv)[:2])) if _fon else dict(D=l["D"], L=l["L"])
        if _femids: _fDL = {k_: [it_ for it_ in v_ if it_[3] not in _femids] for k_, v_ in _fDL.items()}      # FEM slabs load the beams through the plates
        if _femids:                     # slab load the tributary method gave this beam (check: plates q·A − this = load on slab edges without a beam)
            _fD0 = dict(zip(("D", "L"), floor_items(l, _fv)[:2])) if _fon else dict(D=l["D"], L=l["L"])
            for k_ in ("D", "L"): _FEMTRIB[k_] += sum((it_[1] - it_[0]) * it_[2] for it_ in _fD0[k_] if it_[3] in _femids)
        for p0, p1 in zip(fine[:-1], fine[1:]):
            if p1 - p0 < 1e-4: continue
            pm = (p0 + p1) / 2; k_ = max(0, min(len(l["sups"]) - 2, sum(1 for _s, q in l["sups"] if q < pm) - 1))
            if _fg and any(g_[0] + 1e-6 < pm < g_[1] - 1e-6 for g_ in _fg): continue
            if steel: pr_ = sprops(STEEL_SEC[l["marks"][k_]]); props = dict(E=_Es, G=_Es / 2.6, A=pr_["A"] * 1e-4, Iy=pr_["Ix"] * 1e-8, Iz=pr_["Iy"] * 1e-8, J=1e-9)
            else:
                bs = next((s_ for s_ in BEAM_SPANS if s_["line"] == lid and s_["x1"] - 1e-6 <= pm <= s_["x2"] + 1e-6), None)
                props = _rc(bs["b"], bs["h"], KI_B) if bs else _rc(l["b_"] * 100, l["h_"] * 100, KI_B)
            rel = []
            s0, s1 = supi.get(round(p0, 4)), supi.get(round(p1, 4))
            if s0 and s0[0] in _pin: rel.append(4)
            if s1 and s1[0] in _pin: rel.append(10)
            ei = len(_els); _els.append(dict(n1=nid(p0), n2=nid(p1), rel=rel, kind="beam", line=lid, p0=p0, p1=p1, storey=stk or 1, **props)); _lineel[LK].append(ei)
            for case, key in (("D", "D"), ("L", "L")):
                w_ = sum(w * max(0.0, min(b_, p1) - max(a_, p0)) for (a_, b_, w, src, *_r) in _fDL[key]) / (p1 - p0)
                if w_: _eload[case][ei] = (0.0, 0.0, -w_)
            if steel:                                         # steel beams: no moment into the columns they sit on
                for s_, end in ((s0, "n1"), (s1, "n2")):
                    if s_ and s_[1] in _colseg and _colseg[s_[1]]:
                        ce_ = _els[_colseg[s_[1]][-1]]
                        if _nodes[ce_["n2"]][2] <= z_ + 1e-6 and 9 not in ce_["rel"]: ce_["rel"] += [10, 11]
        # eccentric column support (beam line passes beside the column centre, e.g. a roof beam on the column face): rigid link column node → beam node,
        # as the line solver assumes ; without it the beam floats in the frame and the stiffness matrix is singular
        for i_s, (sid, p_) in enumerate(l["sups"]):
            if sid not in _colz or i_s in _free: continue
            bx_, by_ = (p_, l["fixed"]) if ax else (l["fixed"], p_); cx_, cy_ = cxy(sid)
            if math.hypot(bx_ - cx_, by_ - cy_) < 1e-3: continue
            nb_ = _nkey.get((round(bx_, 3), round(by_, 3), round(z_, 3), "")); nc_ = _nkey.get((round(cx_, 3), round(cy_, 3), round(z_, 3), ""))
            if nb_ is not None and nc_ is not None and nb_ != nc_:
                _els.append(dict(n1=nc_, n2=nb_, rel=[], kind="link", col=sid, line=lid, E=_Ec, G=_Gc, A=1.0, Iy=1.0, Iz=1.0, J=1.0))
    _armed = set()
    for lid, z_, _k in [(lid, z_, _k) for lid in ORDER for z_, _k in _lvls(LN[lid])]:      # beam ends on a shear wall / lift core: the wall is a rigid support
        l = LN[lid]
        for sid, p_ in l["sups"]:
            if sid not in WALL_SUPS: continue
            n_ = _nkey.get((round(p_ if l["orient"] == "x" else l["fixed"], 3), round(l["fixed"] if l["orient"] == "x" else p_, 3), round(z_, 3), ""))
            # vertical + rotations held by the wall ; floor translation left free (the wall's lateral share is taken out by lat_share and designed apart —
            # a fixed horizontal support would pull the columns' share into the wall again) ; a beam resting on walls only (lintel) stays fully held
            only_w_ = all(s_ in WALL_SUPS or s_ == "FREE" for s_, _p in l["sups"])
            if n_ is not None and D3 and any(abs(z_ - zl_) < 1e-3 for zl_ in _LZ):
                # beam end on a wall member of the model: a rigid arm to that wall leg's node at this level (frame action with the wall, coupling of
                # the lift-door lintel) ; no wall leg found → held vertically and moves with the floor diaphragm
                xw_, yw_ = _nodes[n_][0], _nodes[n_][1]; gw_ = None
                for g_ in SW_LEGS:
                    if g_["wall"] != WALL_SUPS[sid][2] or not _wallseg.get(g_["id"]): continue
                    h_ = g_["t"] / 200.0 + 0.15
                    if min(g_["x1"], g_["x2"]) - h_ <= xw_ <= max(g_["x1"], g_["x2"]) + h_ and min(g_["y1"], g_["y2"]) - h_ <= yw_ <= max(g_["y1"], g_["y2"]) + h_: gw_ = g_; break
                nw_ = _nkey.get((round((gw_["x1"] + gw_["x2"]) / 2, 3), round((gw_["y1"] + gw_["y2"]) / 2, 3), round(z_, 3), "W")) if gw_ else None
                if nw_ is not None and nw_ != n_ and n_ not in _armed:
                    t_, lw_ = gw_["t"] / 100.0, gw_["lw"]; Ir_ = 10.0 * t_ * lw_ ** 3 / 12; _armed.add(n_); _supp.pop(n_, None)
                    _els.append(dict(n1=nw_, n2=n_, rel=[], kind="wall_arm", leg=gw_["id"], E=_Ec * 10, G=_Gc * 10, A=10 * t_ * lw_, Iy=Ir_, Iz=Ir_, J=Ir_))
                elif n_ not in _armed: _supp[n_] = [False, False, True, True, True, False]     # moves with the floor diaphragm
            elif n_ is not None and _supp.get(n_) != [True] * 6: _supp[n_] = [True] * 6 if only_w_ else [False, False, True, True, True, True]
    _nodal = {"D": {}, "L": {}}
    def _addn(case, n_, v):
        a_ = _nodal[case].setdefault(n_, [0.0] * 6)
        for i in range(6): a_[i] += v[i]
    for lid, z_, _k in [(lid, z_, _k) for lid in ORDER for z_, _k in _lvls(LN[lid])]:
        l = LN[lid]; ax = l["orient"] == "x"
        _fv = FVAR.get(_k) if (_k and l["level"] == F) else None
        _fP = dict(zip(("PD", "PL"), floor_items(l, _fv)[2:])) if (_fv and fvar_on(_fv)) else dict(PD=l["PD"], PL=l["PL"])
        for case, key in (("D", "PD"), ("L", "PL")):
            for (p_, P_, src, *_r) in _fP[key]:
                if src in _cv_ids or src in LN or (src in PLANTED): continue   # reactions of curved beams / beams on beams / planted columns: those members are in the frame
                n_ = _nkey.get((round(p_ if ax else l["fixed"], 3), round(l["fixed"] if ax else p_, 3), round(z_, 3), ""))
                if n_ is not None: _addn(case, n_, [0, 0, -P_, 0, 0, 0])
    for cv in CBEAMS:                                        # curved beams as straight sub-elements along the arc
        z_ = cv["z"] if cv["level"] == MID else (GEO["floor_top"] if cv["level"] == F else GEO["z_roof"]); pts = cv["g"]["pts"]
        for (xa, ya), (xb, yb) in zip(pts[:-1], pts[1:]):
            ei = len(_els); _els.append(dict(n1=_nd(xa, ya, z_), n2=_nd(xb, yb, z_), rel=[], kind="curve", cv=cv["id"], **_rc(cv["b"], cv["h"], KI_B)))
            _eload["D"][ei] = (0.0, 0.0, -cv["wD"]); _eload["L"][ei] = (0.0, 0.0, -cv["wL"])
    for c, (D_, L_) in CPL.items():
        if c in _colseg and _colseg[c]: n_ = _els[_colseg[c][-1]]["n2"]; _addn("D", n_, [0, 0, -D_, 0, 0, 0]); _addn("L", n_, [0, 0, -L_, 0, 0, 0])
    _plates, _plq = [], {"D": {}, "L": {}}; _Ks_ = 1.0 if FRAME_IG == "gross" else 0.25          # slabs cracked: 0.25 Ig (ACI 318-19 6.6.3.1.1)
    for f_ in _fem:
        f_["p0"] = len(_plates); gx_, gy_ = f_["gx"], f_["gy"]
        for i in range(len(gx_) - 1):
            for j in range(len(gy_) - 1):
                ns_ = [_nd(gx_[i], gy_[j], f_["z"]), _nd(gx_[i + 1], gy_[j], f_["z"]), _nd(gx_[i + 1], gy_[j + 1], f_["z"]), _nd(gx_[i], gy_[j + 1], f_["z"])]
                pi_ = len(_plates); _plates.append(dict(n=ns_, a=gx_[i + 1] - gx_[i], b=gy_[j + 1] - gy_[j], D=_Ks_ * _Ec * f_["t"] ** 3 / (12 * (1 - 0.04)), slab=f_["id"], i=i, j=j))
                _plq["D"][pi_] = f_["qD"]; _plq["L"][pi_] = f_["qL"]
        f_["p1"] = len(_plates)
    # FEM: a plate edge over a shear wall / lift core (no beam there) bears on the wall — held vertically (its reaction = slab load on the wall, SW_FEM)
    _plw = {}
    if _fem and _SWLG:
        _bn = {n_ for e_ in _els for n_ in (e_["n1"], e_["n2"])}
        for f_ in _fem:
            (x0_, x1_), (y0_, y1_) = f_["x"], f_["y"]
            for gxv in f_["gx"]:
                for gyv in f_["gy"]:
                    if not (abs(gxv - x0_) < 1e-6 or abs(gxv - x1_) < 1e-6 or abs(gyv - y0_) < 1e-6 or abs(gyv - y1_) < 1e-6): continue
                    n_ = _nkey.get((round(gxv, 3), round(gyv, 3), round(f_["z"], 3), ""))
                    if n_ is None or n_ in _bn or n_ in _supp or n_ in _plw: continue
                    for wid_, g_ in _SWLG:
                        h_ = g_["t"] / 200.0; ax_ = g_["y1"] if g_["orient"] == "x" else g_["x1"]
                        lo_, hi_ = (min(g_["x1"], g_["x2"]) - h_, max(g_["x1"], g_["x2"]) + h_) if g_["orient"] == "x" else (min(g_["y1"], g_["y2"]) - h_, max(g_["y1"], g_["y2"]) + h_)
                        on_, al_ = (gyv, gxv) if g_["orient"] == "x" else (gxv, gyv)
                        if abs(on_ - ax_) <= h_ + 0.15 and lo_ - 1e-6 <= al_ <= hi_ + 1e-6 and f_["z"] <= SW_ZT(g_) + 1e-6:
                            _supp[n_] = [False, False, True, False, False, False]; _plw[n_] = wid_; break
    cases = {"D": dict(nodal=_nodal["D"], elem=_eload["D"], plate=_plq["D"]), "L": dict(nodal=_nodal["L"], elem=_eload["L"], plate=_plq["L"])}
    _lat = []
    if with_lat and ROOF_UPC:                                  # wind uplift of the steel roof on the column tops (main structure, figure ข.1)
        nod = {}
        for c, U_ in ROOF_UPC["col"].items():
            if c in _colseg and _colseg[c] and c not in NO_UPPER: nod[_els[_colseg[c][-1]]["n2"]] = [0, 0, U_, 0, 0, 0]
        cases["Wu"] = dict(nodal=nod)
    _dia = []; _flex = []
    if D3 and with_lat and (SEISR.get("on") or WINDR.get("on")):
        # rigid diaphragm per lateral level: master at the floor centre of mass ; slaves = every node of that level (not held horizontally)
        xs_ = [cxy(c)[0] for c in _cols]; ys_ = [cxy(c)[1] for c in _cols]
        Bx_, By_ = (max(xs_) - min(xs_)) if xs_ else 0.0, (max(ys_) - min(ys_)) if ys_ else 0.0
        xc_, yc_ = ((max(xs_) + min(xs_)) / 2, (max(ys_) + min(ys_)) / 2) if xs_ else (0.0, 0.0)
        for j, zl in enumerate(_LZ):
            k_ = j + 2; wm_ = []
            for c in _cols:
                if c in NO_UPPER or (EXPL and COLTOP(c) < k_): continue
                lv_ = COL_LOAD[c]["lv"]; w_ = (lv_.get(k_, (0.0, 0.0))[0] if EXPL else lv_.get(1, (0.0, 0.0))[0]) if j + 1 < NSTORY or EXPL else 0.0
                if j + 1 == NSTORY: w_ += COL_LOAD[c]["roofD"] + (0.0 if EXPL else 0.0)
                wm_.append((w_, cxy(c)[0], cxy(c)[1]))
            hs_ = STORY_H[j] if j < len(STORY_H) else GEO["col_h"]
            for g_ in SW_LEGS:
                if zl > SW_ZL(g_) + 1e-6: continue
                hx_ = hs_ + (float(g_.get("ext") or 0.0) if abs(zl - SW_ZL(g_)) < 1e-6 else 0.0)       # the overrun above the wall's top level lumps there
                wm_.append((g_["t"] / 100.0 * g_["lw"] * hx_ * MAT["gamma_c"], (g_["x1"] + g_["x2"]) / 2, (g_["y1"] + g_["y2"]) / 2))
            for wid_, r_ in SW_ROOF.items():                                     # lift-roof slab at the core's top level
                g0_ = next((g_ for g_ in SW_LEGS if g_["wall"] == wid_), None)
                if g0_ and abs(zl - SW_ZL(g0_)) < 1e-6: wm_.append(((r_["x"][1] - r_["x"][0]) * (r_["y"][1] - r_["y"][0]) * r_["t"] * MAT["gamma_c"], sum(r_["x"]) / 2, sum(r_["y"]) / 2))
            Wt_ = sum(w_ for w_, _x, _y in wm_)
            xm_, ym_ = (sum(w_ * x_ for w_, x_, _y in wm_) / Wt_, sum(w_ * y_ for w_, _x, y_ in wm_) / Wt_) if Wt_ > 0 else (xc_, yc_)
            if j + 1 == NSTORY and _ROOF_FLEX:          # steel / sheet roof without a slab: flexible diaphragm — the level force goes to the column tops / walls by their mass share
                nw_ = []
                for c in _cols:
                    if c in NO_UPPER or (EXPL and COLTOP(c) < k_): continue
                    nn_ = _nkey.get((round(cxy(c)[0], 3), round(cxy(c)[1], 3), round(zl, 3), ""))
                    lv_ = COL_LOAD[c]["lv"]; w_ = COL_LOAD[c]["roofD"] + ((lv_.get(k_, (0.0, 0.0))[0]) if EXPL else 0.0)
                    if nn_ is not None: nw_.append((max(w_, 1.0), nn_))
                for g_ in SW_LEGS:
                    nn_ = _nkey.get((round((g_["x1"] + g_["x2"]) / 2, 3), round((g_["y1"] + g_["y2"]) / 2, 3), round(zl, 3), "W"))
                    if nn_ is not None: nw_.append((g_["t"] / 100.0 * g_["lw"] * hs_ / 2 * MAT["gamma_c"], nn_))
                if nw_: _flex.append(dict(z=zl, k=k_, nw=nw_, W=sum(w_ for w_, _n in nw_)))
                continue
            sl_ = [n_ for n_, (x_, y_, z2_) in enumerate(_nodes) if abs(z2_ - zl) < 1e-3 and not ((_supp.get(n_) or [False] * 6)[0] or (_supp.get(n_) or [False] * 6)[1])]
            if len(sl_) < 2: continue
            m_ = _nd(xm_, ym_, zl, "M"); _dia.append(dict(m=m_, s=sl_, z=zl, k=k_, xm=xm_, ym=ym_, W=Wt_))
        DIA3D[:] = [dict(z=d_["z"], k=d_["k"], xm=d_["xm"], ym=d_["ym"], W=d_["W"], n=len(d_["s"]), Bx=Bx_, By=By_, xc=xc_, yc=yc_) for d_ in _dia] + \
                   [dict(z=f_["z"], k=f_["k"], xm=None, ym=None, W=f_["W"], n=len(f_["nw"]), Bx=Bx_, By=By_, xc=xc_, yc=yc_, flex=True) for f_ in _flex]
        for R_, nm_ in ((SEISR, "E"), (WINDR, "W")):
            if not R_.get("on"): continue
            for d_ in ("x", "y"):
                nod, ndt = {}, {}
                for j, dm_ in [(j, next((q_ for q_ in _dia + _flex if abs(q_["z"] - zl) < 1e-3), None)) for j, zl in enumerate(_LZ)]:
                    if dm_ is None: continue
                    st_ = (R_.get("stories") or [None] * NSTORY)[j] if R_.get("stories") else None
                    if nm_ == "E": Fl = st_["F"] if st_ else R_["V"]
                    else:
                        S_ = R_.get("stories")
                        if S_: V0 = S_[j]["Vx" if d_ == "x" else "Vy"]; V1 = S_[j + 1]["Vx" if d_ == "x" else "Vy"] if j + 1 < len(S_) else 0.0; Fl = V0 - V1
                        else: Fl = R_["dir"][d_]["F"]
                    if "nw" in dm_:                       # flexible roof: shared to the top nodes, no torsion
                        Wn_ = sum(w_ for w_, _n in dm_["nw"])
                        for w_, nn_ in dm_["nw"]:
                            a_ = nod.setdefault(nn_, [0.0] * 6); a_[0 if d_ == "x" else 1] += Fl * w_ / Wn_
                        continue
                    if d_ == "x": v_ = [Fl, 0, 0, 0, 0, -Fl * ((yc_ - dm_["ym"]) if nm_ == "W" else 0.0)]; vt_ = [0, 0, 0, 0, 0, Fl * 0.05 * By_]
                    else: v_ = [0, Fl, 0, 0, 0, Fl * ((xc_ - dm_["xm"]) if nm_ == "W" else 0.0)]; vt_ = [0, 0, 0, 0, 0, Fl * 0.05 * Bx_]
                    nod[dm_["m"]] = v_; ndt[dm_["m"]] = vt_
                cases[nm_ + d_] = dict(nodal=nod); _lat.append((nm_, d_))
                if nm_ == "E":          # accidental torsion: CM moved ±5 % of the plan size ⟂ the load (unit +, combined ±) × Ax of the level ; "…0" = Ax 1 (irregularity check)
                    ax_ = AX3D.get(d_) or {}; zm_ = {q_["m"]: "%.3f" % q_["z"] for q_ in _dia}
                    cases["Et" + d_] = dict(nodal={n_: [v2_ * float(ax_.get(zm_.get(n_, ""), 1.0)) for v2_ in vv_] for n_, vv_ in ndt.items()})
                    cases["Et" + d_ + "0"] = dict(nodal=ndt)
    for R_, nm_ in (((SEISR, "E"), (WINDR, "W")) if (with_lat and not _dia and not _flex) else ()):
        if not R_.get("on"): continue
        if NSTORY > 1 and R_.get("stories"):              # level forces: F at each floor / roof shared by the columns of that level (lat_share), at the column nodes
            _up = [c for c in _cols if c not in NO_UPPER]; _sc = {c: (colsec[c]["sec"]["b"], colsec[c]["sec"]["h"]) for c in _up if c in colsec}
            for d_ in ("x", "y"):
                nod = {}
                for j, st_ in enumerate(R_["stories"]):
                    if nm_ == "E": Fl = st_["F"]
                    else:
                        V0 = st_["Vx" if d_ == "x" else "Vy"]; V1 = R_["stories"][j + 1]["Vx" if d_ == "x" else "Vy"] if j + 1 < len(R_["stories"]) else 0.0; Fl = V0 - V1
                    zl = GEO["floor_top"] + sum(STORY_H[:j + 1]) if j + 1 < NSTORY else None
                    _scl = _sc
                    if EXPL: zl = LEVZ[j + 2]; _scl = {c: v for c, v in _sc.items() if COLTOP(c) >= j + 2}      # 6D: the columns that reach this level
                    Vi_, _ = lat_share(Fl, Fl, list(_scl), _scl) if _scl else ({}, None)
                    for c, v in Vi_.items():
                        if c not in _colseg or not _colseg[c]: continue
                        n_ = _els[_colseg[c][-1]]["n2"] if zl is None else _nkey.get((round(cxy(c)[0], 3), round(cxy(c)[1], 3), round(zl, 3), ""))
                        if n_ is None: continue
                        a_ = nod.setdefault(n_, [0.0] * 6); a_[0 if d_ == "x" else 1] += v[d_]
                cases[nm_ + d_] = dict(nodal=nod); _lat.append((nm_, d_))
            continue
        for d_ in ("x", "y"):
            nod = {}
            for c, v in R_["Vi"].items():
                if c in _colseg and _colseg[c]: nod[_els[_colseg[c][-1]]["n2"]] = [v[d_] if d_ == "x" else 0.0, v[d_] if d_ == "y" else 0.0, 0, 0, 0, 0]
            cases[nm_ + d_] = dict(nodal=nod); _lat.append((nm_, d_))
    _t0 = __import__("time").time(); RF3 = F3D.solve(_nodes, _els, _supp, cases, diaph=_dia or None, plates=_plates or None); _t1 = __import__("time").time()
    return dict(fem=_fem, femtrib=_FEMTRIB, plw=_plw, plates=_plates, RF3=RF3, els=_els, colseg=_colseg, nodes=_nodes, lat=_lat, lineel=_lineel, supp=_supp, t0=_t0, t1=_t1, cases=cases, wallseg=_wallseg, dia=_dia, LZ=_LZ if (_dia or _flex) else [])
def roof_uplift_cols():
    """steel roof: net wind suction on the whole roof p = Iw·q·Ce·(|CpCg 2E/3E| + CpiCgi) (figure ข.1) × roof plan area shared by the columns
    in proportion to their roof dead load ; returns None for a flat / no roof (checked whether or not the lateral wind is on, as UPLIFT)"""
    if not (SCOPE_ROOF and ROOF_EDIT.get("type") not in ("flat", "none")): return None
    import wind_th as _WTc
    xs_ = [cxy(c)[0] for c in COLS]; ys_ = [cxy(c)[1] for c in COLS]
    hv = GEO["z_roof"] + 0.20; rs = ROOF_RISE if "ROOF_RISE" in globals() else 0.0
    wu = _WTc.compute(WIND, hv + rs / 2, hv, rs, max(xs_) - min(xs_), max(ys_) - min(ys_), LOAD["slope_deg"], None, GEO["col_h"])
    cp = _WTc.cpcg(LOAD["slope_deg"]); cpe = min(cp["c2E"], cp["c2"], cp["c3E"], cp["c3"])
    p = wu["Iw"] * wu["q"] * wu["Ce"] * (abs(min(cpe, 0.0)) + 0.30 * 2.0)
    A = (ROOF_AUTO_RES or {}).get("stats", {}).get("area") or LOAD.get("roof_area", 0.0) or (max(xs_) - min(xs_) + 2 * OV) * (max(ys_) - min(ys_) + 2 * OV)
    rd = {c: COL_LOAD[c]["roofD"] for c in COLS if COL_LOAD[c]["roofD"] > 0}; tot = sum(rd.values())
    if tot <= 0: return None
    return dict(p=p, A=A, col={c: p * A * v / tot for c, v in rd.items()})
ROOF_UPC = None
PEDEDIT = EDITS.get("ped", {}) or {}        # pedestal section separate from the column above (3D page: แก้เฉพาะตอม่อ)
def frame_col_moments(colsec):
    """factored gravity envelope (KD·D + KL·L and D14·D) of column / pedestal end moments from the 3D frame ; x = lever along x (f5/f11), y = lever along y (f4/f10) ;
    base = pedestal bottom (footing top) moments"""
    global FTG_LATR
    fm = frame_model(colsec, True); R = fm["RF3"]; els = fm["els"]
    combos = [{"D": KD, "L": KL}] + ([{"D": D14}] if D14 else []); out = {}
    # footing-top reactions of the lateral cases (unfactored): [P (compression +), Vx, Vy, M lever x (about Y), M lever y (about X)] ; E × E_FAC
    FTG_LATR = {}
    for c, segs in fm["colseg"].items():
        if not segs or c in PLANTED: continue
        r_ = {}
        for k_ in [k for k in R if k not in ("D", "L") and not (k.startswith("Et") and k.endswith("0"))]:
            f = R[k_]["el"][segs[0]]["f"]; fe = E_FAC if k_.startswith("E") else 1.0
            r_[k_] = [float(f[0]) * fe, float(f[1]) * fe, float(f[2]) * fe, float(f[5]) * fe, float(f[4]) * fe]
        if r_: FTG_LATR[c] = r_
    for c, segs in fm["colseg"].items():
        o = {"col": {"x": 0.0, "y": 0.0}, "ped": {"x": 0.0, "y": 0.0}, "base": {"x": 0.0, "y": 0.0}}
        for j, ei in enumerate(segs):
            k = "ped" if els[ei]["ped"] else "col"
            for cf in combos:
                f = [sum(fac * R[case]["el"][ei]["f"][i] for case, fac in cf.items()) for i in range(12)]
                o[k]["x"] = max(o[k]["x"], abs(f[5]), abs(f[11])); o[k]["y"] = max(o[k]["y"], abs(f[4]), abs(f[10]))
                if j == 0 and c not in PLANTED: o["base"]["x"] = max(o["base"]["x"], abs(f[5])); o["base"]["y"] = max(o["base"]["y"], abs(f[4]))
        out[c] = o
        # col_min: storey-1 column end moments (KD·D + KL·L) → M1/M2 per axis (+ double curvature, − single) ; x: Mz (f5/f11), y: My (f4/f10)
        z_lo = GEO["floor_top"]; z_hi = LEVZ[2] if (EXPL and 2 in LEVZ) else (GEO["floor_top"] + HC(c))
        st1 = [ei for ei in segs if not els[ei]["ped"] and fm["nodes"][els[ei]["n1"]][2] >= z_lo - 1e-6 and fm["nodes"][els[ei]["n2"]][2] <= z_hi + 1e-6]
        if st1:
            fb_ = [sum(fac * R[case]["el"][st1[0]]["f"][i] for case, fac in combos[0].items()) for i in range(12)]
            ft_ = [sum(fac * R[case]["el"][st1[-1]]["f"][i] for case, fac in combos[0].items()) for i in range(12)]
            r_ = {}
            for ax, (m0, m1) in (("x", (-fb_[5], ft_[11])), ("y", (fb_[4], -ft_[10]))):
                a0, a1 = abs(m0), abs(m1); big, sml = max(a0, a1), min(a0, a1)
                r_[ax] = 0.0 if big < 1e-6 else (sml / big if m0 * m1 < 0 else -sml / big)
            CM3D[c] = r_
    return out
CM3D = {}
COL_MOM = "coef" if str(PAR.get("col_moment", "frame")) == "coef" else "frame"
FRAME_COLM = {}; FTG_LATR = {}
try: ROOF_UPC = roof_uplift_cols()
except Exception: import traceback; traceback.print_exc(); ROOF_UPC = None
if COL_MOM == "frame":
    try:
        _ini = {}
        for c in COLS:
            if c in DEL_COLS: continue
            ce_, pe_ = COLEDIT.get(c), PEDEDIT.get(c); s_ = dict(b=int(ce_["b"]), h=int(ce_["h"])) if ce_ else (dict(DIMC[c][0]) if c in DIMC else dict(COL0))
            _ini[c] = dict(sec=s_, psec=dict(b=int(pe_["b"]), h=int(pe_["h"])) if pe_ else s_)
        FRAME_COLM = frame_col_moments(_ini)
    except Exception as _e:
        import traceback; traceback.print_exc(); FRAME_COLM = {}
# col_min data per column (always built: the 3D page uses it when the setup switches col_min on) — twin of the page's slnKJ / colKJ
def _jt_lines(c, top):
    if top:
        if EXPL: return [l for l in LINES if l["level"] == F and LEV(l) == 2]
        return [l for l in LINES if l["level"] == (F if NSTORY > 1 else Rf)]
    return [l for l in LINES if l["level"] == F and LEV(l) == 1]
for c in COLS:
    sb_ = {}; hb_ = {"x": 0.0, "y": 0.0}
    for nm_, top_ in (("sbt", True), ("sbb", False)):
        acc = {"x": 0.0, "y": 0.0}
        for l in _jt_lines(c, top_):
            ix = [j for j, t_ in enumerate(l["sups"]) if t_[0] == c]
            if not ix or l["mat"] == ST: continue
            j = ix[0]; I_ = l["b_"] * l["h_"] ** 3 / 12.0
            for k_ in (j - 1, j + 1):
                if 0 <= k_ < len(l["sups"]) and l["sups"][k_][0] != "FREE":
                    Ls_ = abs(l["sups"][k_][1] - l["sups"][j][1])
                    if Ls_ > 1e-6: acc[l["orient"]] += 0.35 * I_ / Ls_
            if top_: hb_[l["orient"]] = max(hb_[l["orient"]], l["h_"])
        sb_[nm_] = acc
    lc_ = HC(c); r12_ = CM3D.get(c) or {"x": -1.0, "y": -1.0}
    lc2_ = (STORY_H[1] if NSTORY > 1 and ((COLTOP(c) > 2) if EXPL else (c not in NO_UPPER)) else 0.0)
    pe_ = PEDEDIT.get(c)
    SLN[c] = dict(lc=round(lc_, 3), lc2=round(lc2_, 3), ph=(0.0 if c in PLANTED else round(ped_h, 3)), ps=[int(pe_["b"]), int(pe_["h"])] if pe_ else None,
                  sbt={k_: round(v_, 8) for k_, v_ in sb_["sbt"].items()}, sbb={k_: round(v_, 8) for k_, v_ in sb_["sbb"].items()},
                  lu={k_: round(max(lc_ - hb_[k_], 0.5 * lc_), 3) for k_ in ("x", "y")}, r12={k_: round(r12_[k_], 4) for k_ in ("x", "y")},
                  cm={k_: round(max(0.4, 0.6 - 0.4 * r12_[k_]), 4) for k_ in ("x", "y")})
_START, _prev, _LOG0 = dict(COLMIN3D), None, len(EDIT_LOG)       # D3: columns the 3D frame check found short start one size up (colmin3d.json)
for _pass in range(4):                           # column sizes ↔ frame moments (stiffer column → more moment): iterate, sizes only grow
    COLUMNS = []; del EDIT_LOG[_LOG0:]
    for c in COLS:
        cl = COL_LOAD[c]
        Mr = beam_wu_on(c, Rf); Mf = beam_wu_on(c, F)
        if FLAT and c in FLAT["col_M"]:              # flat-slab roof: unbalanced moment transferred to the column (factored, kg-m)
            Mr = {"x": Mr["x"] + FLAT["col_M"][c][0], "y": Mr["y"] + FLAT["col_M"][c][1]}
        MxC, MyC, MxP, MyP = max(Mr["x"], Mf["x"] / 2), max(Mr["y"], Mf["y"] / 2), Mf["x"] / 2, Mf["y"] / 2      # coefficient method (ACI wL²/16, unbalanced)
        MBX, MBY = 0.5 * MxP, 0.5 * MyP
        if COL_MOM == "frame" and c in FRAME_COLM:   # 3D frame (stiffness-based) column / pedestal end moments, factored gravity envelope
            fm_ = FRAME_COLM[c]; tR = TCOL.get((c, Rf)) or {"x": 0.0, "y": 0.0}; tF = TCOL.get((c, F)) or {"x": 0.0, "y": 0.0}
            fl_ = FLAT["col_M"][c] if (FLAT and c in FLAT["col_M"]) else (0.0, 0.0)
            MxC, MyC = fm_["col"]["x"] + tR["x"] + fl_[0], fm_["col"]["y"] + tR["y"] + fl_[1]
            MxP, MyP = fm_["ped"]["x"] + tF["x"], fm_["ped"]["y"] + tF["y"]; MBX, MBY = fm_["base"]["x"], fm_["base"]["y"]
        ce = COLEDIT.get(c); pe = PEDEDIT.get(c)
        if pe:
            psec = dict(b=int(pe["b"]), h=int(pe["h"]), n=int(pe["n"]), db=int(pe["db"])); pbb, phh = max(psec["b"], psec["h"]), min(psec["b"], psec["h"])
            pcur = col_section_capacity(pbb, phh, psec["n"], psec["db"], tie=pe.get("td", 6) / 10.0)
        cands = [dict(b=int(ce["b"]), h=int(ce["h"]), n=int(ce["n"]), db=int(ce["db"]))] if ce else CANDS_OF(c)
        _rot = (not ce) and c not in DIMC and max(MyC, MyP) > max(MxC, MxP)          # rectangular auto section: long side (b) along the larger moment
        for ci, sec in ((i_, cands[i_]) for i_ in range(0 if ce else (_START.get(c, 0) if c in DIMC else max(_START.get(c, 0), COL_K0)), len(cands))):
            if _rot and sec["b"] != sec["h"]: sec = dict(sec, b=sec["h"], h=sec["b"])
            if not ce and not _hook_fits(c, sec) and ci < len(cands) - 1: continue     # beam hooks need a wider support
            sw_col = sec["b"] * sec["h"] / 1e4 * MAT["gamma_c"]
            hcol = 0.0 if c in NO_UPPER else HC(c)
            # storey-1 column: roof + NSUSP typical suspended floors (each = the ground-beam reactions) + its own weight over every storey
            _fa0 = floors_above(c, 0) if NSTORY > 1 else (0.0, 0.0)          # floors 2..N (each its own plan, 6C)
            colD = cl["roofD"] + _fa0[0] + sw_col * (hcol + (HAB(c) if hcol > 0 else 0.0)); colL = cl["roofL"] + _fa0[1]
            Pu_c = fu(colD, colL)
            Mx, My = MxC, MyC
            bb_, hh_ = max(sec["b"], sec["h"]), min(sec["b"], sec["h"])
            cur = col_section_capacity(bb_, hh_, sec["n"], sec["db"], tie=ce.get("td", 6) / 10.0) if ce else (col_section_capacity(bb_, hh_, sec["n"], sec["db"]) if c in DIMC else CURVES[ci])     # uniaxial curve (report P-M figure)
            sw_ped = 0.0 if c in PLANTED else (psec["b"] * psec["h"] / 1e4 * MAT["gamma_c"] if pe else sw_col)
            pedD = colD + cl["floorD"] + sw_ped * ped_h; pedL = colL + cl["floorL"]
            Pu_p = fu(pedD, pedL)
            # exact biaxial P-M (strain compatibility, radial ratio as in FE programs) with slenderness per axis (x: depth b, y: depth h)
            td_c = int(ce.get("td", 6)) if ce else 6; td_p = int(pe.get("td", 6)) if pe else td_c; psec_ = psec if pe else sec
            Mpx, Mpy = MxP, MyP; Mcol, Mped = math.hypot(Mx, My), math.hypot(Mpx, Mpy)
            sc, capM, rc = col_check(sec, Pu_c, Mx, My, HC(c), COLK(c), td_c)
            sp, capMp, rp = col_check(psec_, Pu_p, Mpx, Mpy, ped_h, None, td_p)
            capU_c, capU_p = phiMn_at(cur, Pu_c), phiMn_at(pcur if pe else cur, Pu_p)
            rcE, rpE, seisd = seis_col_b(c, Pu_c, Pu_p, colD, colL, pedD, pedL, Mx, My, Mpx, Mpy, sec, psec_, td_c, td_p)
            if c in PLANTED: rp = rpE = 0.0                 # no pedestal
            rc_g, rp_g = rc, rp; rc = max(rc, rcE); rp = max(rp, rpE)
            ST_ROWS = []
            if NSTORY > 1 and c not in NO_UPPER and COLTOP(c) > 2:     # every storey with the same section: axial drops going up, the top storey has the least P (P-M)
                for k_ in range(min(NSTORY, COLTOP(c) - 1)):          # 6D: only the storeys the column runs through
                    _fak = floors_above(c, k_); Dk = cl["roofD"] + _fak[0] + sw_col * sum(STORY_H[k_:COLTOP(c) - 1]); Lk = cl["roofL"] + _fak[1]; Puk = fu(Dk, Lk)
                    _sk, _ck, rk = (sc, capM, rc_g) if k_ == 0 else col_check(sec, Puk, Mx, My, STORY_H[k_], None, td_c)
                    ST_ROWS.append(dict(st=k_ + 1, h=STORY_H[k_], D=Dk, L=Lk, Pu=Puk, ratio=max(rk, rcE if k_ == 0 else 0.0)))
                rc = max([rc] + [r_["ratio"] for r_ in ST_ROWS])
            if c in NO_UPPER: rc = 0.0
            # pedestal set by the user (pe): the column is sized on its own check only — the pedestal is reported OK / NG as given
            # (growing the column only to pull moment off a fixed pedestal made 1-storey corner columns 50x50 at 28 % use)
            if ce or ((rc <= 1.0 and Pu_c <= cur["phiPnmax"]) if pe else (max(rc, rp) <= 1.0 and Pu_p <= cur["phiPnmax"])):
                break
        COLUMNS.append(dict(id=c, x=cxy(c)[0], y=cxy(c)[1], roofD=cl["roofD"], roofL=cl["roofL"], Ptop=CPL.get(c), capU_c=capU_c, capU_p=capU_p, Mpx=Mpx, Mpy=Mpy, Mbx=MBX, Mby=MBY, mom_src=("frame" if (COL_MOM == "frame" and c in FRAME_COLM) else "coef"),
                            floorD=cl["floorD"], floorL=cl["floorL"], sec=sec, cand=ci, curve=cur,
                            colD=colD, colL=colL, Pu_c=Pu_c, Mx=Mx, My=My, Mcol=Mcol, sl_c=sc, capM_c=capM, ratio_c=rc,
                            Mfx=Mf["x"], Mfy=Mf["y"], Mrx=Mr["x"], Mry=Mr["y"],
                            pedD=pedD, pedL=pedL, Pu_p=Pu_p, Mped=Mped, sl_p=sp, capM_p=capMp, ratio_p=rp,
                            Pratio_c=Pu_c / cur["phiPnmax"], Pratio_p=Pu_p / (pcur if pe else cur)["phiPnmax"], beams=cl["beams"],
                            psec=dict(psec) if pe else dict(sec), pcurve=pcur if pe else cur, ped_edited=bool(pe),
                            ratio_c_grav=rc_g, ratio_p_grav=rp_g, seis=seisd, storeys=ST_ROWS,
                            upper=c not in NO_UPPER, planted=c in PLANTED, tie=(int(ce.get("td", 6)), float(ce.get("ts", 0.15))) if ce else (6, 0.15), edited=bool(ce)))
        COLUMNS[-1]["ptie"] = (int(pe.get("td", 6)), float(pe.get("ts", 0.15))) if pe else COLUMNS[-1]["tie"]
        COLUMNS[-1]["tp_in"] = (ce or {}).get("tp", "auto"); COLUMNS[-1]["ptp_in"] = (pe or ce or {}).get("tp", "auto")
        if pe: EDIT_LOG.append("ตอม่อ %s: หน้าตัดแยกจากเสาชั้น 1 — %dx%d ซม. %d-DB%d ปลอก RB%d@%.3f ม." % (c, psec["b"], psec["h"], psec["n"], psec["db"], COLUMNS[-1]["ptie"][0], COLUMNS[-1]["ptie"][1]))
        if ce: EDIT_LOG.append("เสา %s: กำหนดหน้าตัดเอง %dx%d ซม. %d-DB%d ปลอก RB%d@%.3f ม." % (c, sec["b"], sec["h"], sec["n"], sec["db"], COLUMNS[-1]["tie"][0], COLUMNS[-1]["tie"][1]))
    if COL_MOM != "frame" or not FRAME_COLM: break
    _new = {c_["id"]: c_["cand"] for c_ in COLUMNS if not c_["edited"]}
    if _new == _prev: break
    _prev = _new
    for cid_, ci_ in _new.items(): _START[cid_] = max(_START.get(cid_, 0), ci_)
    try: FRAME_COLM = frame_col_moments({c_["id"]: c_ for c_ in COLUMNS})
    except Exception as _e: import traceback; traceback.print_exc(); break
if not FTG_LATR and (SEISR.get("on") or WINDR.get("on") or ROOF_UPC):          # coefficient method for the columns: the frame still gives the footing reactions
    try: frame_col_moments({c_["id"]: c_ for c_ in COLUMNS})
    except Exception: import traceback; traceback.print_exc()
EDIT_LOG.append("โมเมนต์เสา: %s" % ("จากโครงข้อแข็ง 3 มิติ (ตามความแข็งจริงของคาน-เสา, %d รอบ)" % (_pass + 1) if COL_MOM == "frame" and FRAME_COLM else "วิธีสัมประสิทธิ์ ACI (wL²/16 และผลต่างสองช่วง)"))
for c in COLUMNS:                     # tie pattern: chosen on the page or automatic (ACI 25.7.2.3)
    c["tp"] = tie_res(c.get("tp_in", "auto"), c["sec"], c["tie"][0]); c["ptp"] = tie_res(c.get("ptp_in", "auto"), c["psec"], c["ptie"][0])
    c["tp_ok"] = tie_ok(c["tp"], c["sec"], c["tie"][0]); c["ptp_ok"] = tie_ok(c["ptp"], c["psec"], c["ptie"][0])
    c["tie_clear"] = tie_clear(c["sec"], c["tie"][0]); c["tp_legs"] = tie_legs(c["tp"], c["sec"])
skey = lambda c: (c["sec"]["b"] * c["sec"]["h"], c["sec"]["b"], c["sec"]["h"], c["sec"]["n"] * BAR_A[c["sec"]["db"]], c["sec"]["n"], c["sec"]["db"], c["tie"], c["tp"])
ctypes = sorted(set(skey(c) for c in COLUMNS))
CTYPE = {k: "C%d" % (i + 1) for i, k in enumerate(ctypes)}
for c in COLUMNS:
    c["type"] = CTYPE[skey(c)]
    c["tie_str"] = tie_txt(c["tie"][0], c["tie"][1], c["tp"])
_PLN = {c["id"]: [c["sec"]["b"], c["sec"]["h"]] for c in COLUMNS if c["planted"]}
if any(tuple(v) != tuple(PLANT_SEC.get(k, ())) for k, v in _PLN.items()):
    json.dump(_PLN, open(P_DIR + "/planted.json", "w")); print("RERUN planted column self-weight on the ground beam")
_pk = lambda c: (c["psec"]["b"], c["psec"]["h"], c["psec"]["n"], c["psec"]["db"], c["ptie"], c["ptp"])
_ptypes = sorted(set(_pk(c) for c in COLUMNS if c["ped_edited"]))
# columns / pedestals set on the 3D page that fail: a section that passes is SUGGESTED (report, model check) — the user's input is not changed
def _col_suggest(c, ped):
    sec0 = c["psec"] if ped else c["sec"]; P_ = c["Pu_p"] if ped else c["Pu_c"]; Mx_, My_ = (c["Mpx"], c["Mpy"]) if ped else (c["Mx"], c["My"])
    td_ = c["ptie"][0] if ped else c["tie"][0]
    bars = sorted(((n_, d_) for n_ in (4, 6, 8) for d_ in (12, 16, 20, 25)), key=lambda t: (t[0] * BAR_A[t[1]], t[1]))
    for grow in range(0, 31, 5):
        b_, h_ = (sec0["b"], sec0["h"] + grow) if sec0["h"] <= sec0["b"] else (sec0["b"] + grow, sec0["h"])
        for n_, d_ in bars:
            rho = n_ * BAR_A[d_] / (b_ * h_)
            if rho < 0.01 - 1e-9 or rho > 0.04 + 1e-9 or (grow == 0 and n_ * BAR_A[d_] <= sec0["n"] * BAR_A[sec0["db"]] - 1e-9): continue
            sq = dict(b=b_, h=h_, n=n_, db=d_)
            try:
                if ped: _sl, _cm, r_ = col_check(sq, P_, Mx_, My_, ped_h, None, td_); r_ = max(r_, seis_col_b(c["id"], c["Pu_c"], P_, c["colD"], c["colL"], c["pedD"], c["pedL"], c["Mx"], c["My"], Mx_, My_, c["sec"], sq, c["tie"][0], td_)[1])
                else: _sl, _cm, r_ = col_check(sq, P_, Mx_, My_, HC(c["id"]), COLK(c["id"]), td_); r_ = max(r_, seis_col_b(c["id"], P_, c["Pu_p"], c["colD"], c["colL"], c["pedD"], c["pedL"], Mx_, My_, c["Mpx"], c["Mpy"], sq, c["psec"], td_, c["ptie"][0])[0])
            except Exception: continue
            if r_ <= 1.0: return dict(sq, r=r_, grow=grow)
    return None
SUGGEST = {}
for c in COLUMNS:
    for ped, flag, rk in ((True, c["ped_edited"], "ratio_p"), (False, c["edited"], "ratio_c")):
        if flag and c[rk] > 1.0 + 1e-9:
            sg = _col_suggest(c, ped)
            if sg:
                SUGGEST.setdefault(c["id"], {})["ped" if ped else "col"] = sg
                EDIT_LOG.append("%s %s ที่กำหนดเองไม่ผ่าน (อัตราส่วน %.2f) — แนะนำ %dx%d ซม. %d-DB%d (อัตราส่วน %.2f) ; ไม่ได้เปลี่ยนค่าที่กำหนด" % (
                    "ตอม่อ" if ped else "เสา", c["id"], c[rk], sg["b"], sg["h"], sg["n"], sg["db"], sg["r"]))
for c in COLUMNS:                                  # pedestal type: same as the column unless edited separately (P1, P2 …)
    c["ptype"] = "P%d" % (_ptypes.index(_pk(c)) + 1) if c["ped_edited"] else c["type"]; c["ptie_str"] = tie_txt(c["ptie"][0], c["ptie"][1], c["ptp"])
COL_TYPES = {}
for c in COLUMNS: COL_TYPES[c["type"]] = c["sec"]
# ---------------------------------------------------------------- BEAM DETAILING (needs the column sizes): hooks at discontinuous ends, layer-2 cut-off, crack spacing, laps
for s_ in BEAM_SPANS:
    l_ = LN[s_["line"]]
    if l_["mat"] == ST or s_["line"] not in RES: continue
    r_ = RES[s_["line"]]; xs_ = np.asarray(r_["x"]); mn_ = np.asarray(r_["Mu_min"]); k_ = s_["span_no"] - 1; nsp_ = len(l_["sups"]) - 1
    _pin, _free = rel_of(s_["line"])
    i1_ = int(np.argmin(abs(xs_ - s_["x1"]))); i2_ = int(np.argmin(abs(xs_ - s_["x2"])))
    def _xip(rng, x0):
        for i in rng:
            if mn_[i] >= -1e-6: return abs(xs_[i] - x0)
        return s_["L"]
    xip_ = [_xip(range(i1_, i2_ + 1), s_["x1"]) if mn_[i1_] < -1e-6 else 0.0, _xip(range(i2_, i1_ - 1, -1), s_["x2"]) if mn_[i2_] < -1e-6 else 0.0]
    ends_ = []
    for j_, (sid_, kk_, M_) in enumerate(((s_["sup1"], k_, s_["Mneg1"]), (s_["sup2"], k_ + 1, s_["Mneg2"]))):
        disc_ = (kk_ == 0 or kk_ == nsp_) and kk_ not in _free; w_ = _sup_w(sid_, l_["orient"], s_["level"], LEV(l_), l_["fixed"])
        if disc_ and (w_ is not None or str(sid_).startswith("WS:")) and s_["level"] == F and LEV(l_) <= 1: w_ = _wall_anchor(l_, kk_, nsp_, w_)      # an end on the wall itself: the wall is the support (hook across / along it)
        _se = "a" if (j_ == 0 and kk_ == 0) else ("b" if (j_ == 1 and kk_ == nsp_) else None)
        _sl = (STUB.get(s_["line"]) or {}).get(_se, 0.0) if (_se and sid_ in COLS and w_) else 0.0
        if _sl:                                          # col_min stub past the column: the hook has the column plus the stub
            STUB_INFO.append(dict(line=s_["line"], span=s_["span_no"], end=_se, col=sid_, L=_sl, w=w_, b=s_["b"] / 100.0, h=s_["h"] / 100.0, level=s_["level"], lev=LEV(l_),
                                  orient=l_["orient"], fixed=l_["fixed"], pos=l_["sups"][0 if _se == "a" else -1][1]))
            w_ = w_ + _sl * 100.0
        ends_.append(dict(disc=bool(disc_ and w_ is not None), w=w_ or 0.0, Mneg=M_, Mpos=s_["Mpos"], kM=(14.0 / 24.0 if sid_ in LN else 14.0 / 16.0)))
    s_["det"] = beam_det(s_["b"], s_["h"], MAT["cover"], s_.get("sd", 6), s_["top"], s_["bot"], s_.get("top2", (0, 12)), s_["L"], s_["d"], ends_, xip_, s_.get("cut", 4))
    s_["_ends"], s_["_xip"] = ends_, xip_
# hooked top bars that do not fit the support (ldh > support width − 4): smaller bars with at least the same area, one row ; whole group, same old bars ;
# spans set on the 3D page (mod) and spans with a second top layer are left as they are (reported NG). Pages take the bars from the model → same result.
def _hook_ng(d_): return any(k_.startswith("hook") and not o_ for k_, o_, _t in d_["chk"])
HOOK_FIX = []
for g_, sp_ in GROUPS.items():
    bad_ = [x for x in sp_ if x.get("det") and _hook_ng(x["det"])]
    if not bad_ or any(x.get("mod") for x in sp_) or any((x.get("top2") or (0, 12))[0] > 0 for x in bad_): continue
    for old_ in sorted(set(tuple(x["top"]) for x in bad_)):
        tgt_ = [x for x in sp_ if tuple(x["top"]) == old_]
        A0 = old_[0] * BAR_A[old_[1]]
        cands = sorted(((n_, d_) for d_ in (12, 16, 20, 25) if d_ <= old_[1] for n_ in range(2, 9) if n_ * BAR_A[d_] >= A0 - 1e-9 and (n_, d_) != old_),
                       key=lambda t: (t[0] * BAR_A[t[1]], t[1]))
        for n_, d_ in cands:
            if not all(bar_fits(n_, d_, x["b"], x.get("sd", 6)) for x in tgt_): continue
            trial = [beam_det(x["b"], x["h"], MAT["cover"], x.get("sd", 6), (n_, d_), x["bot"], x.get("top2", (0, 12)), x["L"], x["d"], x["_ends"], x["_xip"], x.get("cut", 4)) for x in tgt_]
            if any(_hook_ng(t_) for t_ in trial): continue
            if any(not t_["ok"] and x["det"]["ok"] for t_, x in zip(trial, tgt_)): continue          # must not break another detailing check
            for x, t_ in zip(tgt_, trial):
                x["top"] = (n_, d_); x["det"] = t_; x["phiMn_top"] = phiMn(n_, d_, x["b"], x["d"]); x["hook_fix"] = old_
            HOOK_FIX.append((g_, old_, (n_, d_), ["%s-%d" % (x["line"], x["span_no"]) for x in tgt_]))
            if GROUP_INFO.get(g_) and tuple(GROUP_INFO[g_]["top"]) == old_: GROUP_INFO[g_]["top"] = (n_, d_)
            break
# hooked top bars still not fitting a column / pedestal support → that column (and its pedestal) starts at the width the hook needs (next pass)
_hw = {}; _stn = {k_: dict(v_) for k_, v_ in STUB.items()}
def _stub_free(l, end, L):
    """room for a stub of L (m) past the end of line l: no other beam of the same level on that axis there, no column inside it"""
    p0 = l["a"] if end == "a" else l["b"]; lo, hi = (p0 - L, p0) if end == "a" else (p0, p0 + L)
    for o in LINES:
        if o is l or o["level"] != l["level"] or LEV(o) != LEV(l) or o["orient"] != l["orient"] or abs(o["fixed"] - l["fixed"]) > 1e-6: continue
        if min(hi, o["b"]) - max(lo, o["a"]) > -0.05: return False
    for c_ in COLS:
        x_, y_ = cxy(c_); a_, f_ = (x_, y_) if l["orient"] == "x" else (y_, x_)
        if abs(f_ - l["fixed"]) < 0.05 and lo + 0.05 < a_ < hi - 0.05: return False
    return True
for s_ in BEAM_SPANS:
    d_ = s_.get("det")
    if not d_ or s_.get("mod"): continue
    l_ = LN[s_["line"]]
    for j_, E_ in enumerate(d_.get("ends") or []):
        if not E_ or E_["ok"]: continue
        sid_ = s_["sup1"] if j_ == 0 else s_["sup2"]
        if sid_ not in COLS: continue
        if COLMIN:                                       # 1st choice: a beam stub past the column carries the hook (only at the line ends)
            end_ = "a" if (j_ == 0 and s_["span_no"] == 1) else ("b" if (j_ == 1 and s_["span_no"] == len(l_["sups"]) - 1) else None)
            if end_:
                L_ = max(0.20, math.ceil((E_["need"] - E_["av"]) / 5.0 - 1e-9) * 0.05 + (STUB.get(l_["id"]) or {}).get(end_, 0.0))
                if L_ <= 0.60 + 1e-9 and _stub_free(l_, end_, L_):
                    _stn.setdefault(l_["id"], {})[end_] = round(max(L_, (_stn.get(l_["id"]) or {}).get(end_, 0.0)), 2); continue
            if sid_ in COLEDIT: continue
            w_ = int(math.ceil((E_["need"] + 4.0) / 5.0 - 1e-9) * 5); o_ = _hw.setdefault(sid_, {}); o_[l_["orient"]] = max(o_.get(l_["orient"], 0), w_)
            continue
        if sid_ not in COLEDIT: _hw[sid_] = max(_hw.get(sid_, 0), int(math.ceil((E_["need"] + 4.0) / 5.0 - 1e-9) * 5))
def _hwmax(a_, b_):
    if isinstance(a_, dict) or isinstance(b_, dict):
        a_ = a_ if isinstance(a_, dict) else ({"x": a_, "y": a_} if a_ else {}); b_ = b_ if isinstance(b_, dict) else ({"x": b_, "y": b_} if b_ else {})
        return {k_: max(a_.get(k_, 0), b_.get(k_, 0)) for k_ in set(a_) | set(b_)}
    return max(a_, b_)
_hw = {k_: _hwmax(v_, HOOKW.get(k_, 0)) for k_, v_ in _hw.items()}; _hw.update({k_: v_ for k_, v_ in HOOKW.items() if k_ not in _hw})
if _hw != HOOKW:
    json.dump(dict(sig=FB_SIG, data=_hw), open(_HWF, "w")); print("RERUN columns widened for hooked beam bars:", {k_: v_ for k_, v_ in _hw.items() if HOOKW.get(k_) != v_})
if COLMIN and _stn != STUB:
    json.dump(dict(sig=FB_SIG, data=_stn), open(_STF, "w")); print("RERUN beam stubs past exterior columns for the hooked top bars:", {k_: v_ for k_, v_ in _stn.items() if STUB.get(k_) != v_})
for g_, o_, n_, ids_ in HOOK_FIX:
    EDIT_LOG.append("คาน %s: เหล็กบน %d-DB%d → %d-DB%d ให้ระยะฝังปลายงอ ldh ลงในที่รองรับได้ (%s)" % (g_, o_[0], o_[1], n_[0], n_[1], ", ".join(ids_)))
# lintels over lift-door / wall openings (both ends on wall supports): coupling beams — special walls: ACI 318-19 18.10.7 (diagonal bars when
# ln/h < 2 and Vu > 0.33√f'c·Acw [1.06√f'c ksc], Vn ≤ 0.83√f'c·Acw [2.65√f'c ksc]) ; other walls: deep beam when ln < 4h (9.9: Vu ≤ φ0.83√f'c·bw·d, web bars ≥ 0.0025 both ways)
LINTELS = []
_spec_w = bool(SEISR.get("on")) and float(SEIS.get("R", 3)) >= 5.0
for s_ in BEAM_SPANS:
    if not (s_.get("sup1") in WALL_SUPS and s_.get("sup2") in WALL_SUPS) or LN[s_["line"]]["mat"] == ST: continue
    b_, h_, ln_ = s_["b"], s_["h"], s_["L"] * 100.0; d_ = s_["d"]; Vu_ = float(s_["Vu"]); Acw_ = b_ * h_; r_ = ln_ / h_; sq_ = math.sqrt(fc)
    o_ = dict(id="%s-%d" % (s_["line"], s_["span_no"]), wall=WALL_SUPS[s_["sup1"]][2], b=b_, h=h_, ln=ln_, ratio_lh=r_, Vu=Vu_, special=_spec_w, chk=[])
    if _spec_w:
        diag_ = r_ < 2.0 and Vu_ > 1.06 * sq_ * Acw_
        o_["Vmax"] = 0.75 * 2.65 * sq_ * Acw_; o_["chk"].append(("Vu ≤ φ·2.65√f'c·Acw (18.10.7.4)", Vu_ <= o_["Vmax"] + 1e-6, "%.0f ≤ %.0f กก." % (Vu_, o_["Vmax"])))
        if diag_:
            al_ = math.atan2(max(h_ - 2 * (MAT["cover"] + 5.0), 10.0), ln_); Avd_ = Vu_ / (2 * 0.85 * fy * math.sin(al_))
            nb_ = 4; dbd_ = next((d2_ for d2_ in (16, 20, 25, 28) if nb_ * BAR_A.get(d2_, 0) >= Avd_), 28)
            o_["diag"] = dict(alpha=math.degrees(al_), Avd=Avd_, bars="%d-DB%d ต่อแนวทแยง" % (nb_, dbd_), ok=nb_ * BAR_A.get(dbd_, 0) >= Avd_)
            o_["chk"].append(("เหล็กทแยง Avd = Vu / (2φ·fy·sinα) (18.10.7.4)", o_["diag"]["ok"], "%.2f ตร.ซม. → %s (α %.0f°) + ปลอกโอบรอบกลุ่มเหล็กทแยง" % (Avd_, o_["diag"]["bars"], o_["diag"]["alpha"])))
        else: o_["chk"].append(("ln/h ≥ 2 หรือ Vu ≤ 1.06√f'c·Acw → ออกแบบแบบคาน (18.6) + เหล็กแนวยาว", True, "ln/h %.2f" % r_))
    else:
        deep_ = ln_ < 4 * h_
        o_["Vmax"] = PHI_V * 2.65 * sq_ * b_ * d_
        o_["chk"].append(("คานลึก ln < 4h (9.9)" if deep_ else "คานทั่วไป ln ≥ 4h", True, "ln/h %.2f" % r_))
        o_["chk"].append(("Vu ≤ φ·2.65√f'c·bw·d (9.9.2.1)", Vu_ <= o_["Vmax"] + 1e-6, "%.0f ≤ %.0f กก." % (Vu_, o_["Vmax"])))
        if deep_:
            sv_ = min(math.floor(2 * BAR_A[12] / (0.0025 * b_) / 2.5) * 2.5, d_ / 5.0, 30.0)
            o_["web"] = "DB12 @%.1f ซม. สองข้าง ทั้งแนวนอนและแนวตั้ง (ρ ≥ 0.0025)" % sv_
            o_["chk"].append(("เหล็กเอวคานลึก ρ ≥ 0.0025 ทั้งสองทิศ (9.9.3)", True, o_["web"]))
    o_["ok"] = all(c_[1] for c_ in o_["chk"]); s_["lintel"] = o_; LINTELS.append(o_)
if LINTELS: EDIT_LOG.append("คานทับหลังช่องผนัง/ประตูลิฟต์ (%s): %s" % ("คานเชื่อมผนัง 18.10.7" if _spec_w else "คานลึก 9.9", ", ".join("%s ln/h %.2f Vu %.0f %s" % (o_["id"], o_["ratio_lh"], o_["Vu"], "ผ่าน" if o_["ok"] else "ไม่ผ่าน") for o_ in LINTELS)))
_dng = ["%s-%d" % (s_["line"], s_["span_no"]) for s_ in BEAM_SPANS if s_.get("det") and not s_["det"]["ok"]]
if _dng: EDIT_LOG.append("รายละเอียดเหล็กคานไม่ผ่าน (ระยะฝังปลายงอ/จุดตัดเหล็ก/ระยะควบคุมรอยร้าว): " + ", ".join(_dng))

# ---------------------------------------------------------------- FOOTINGS (pile caps on precast piles 0.26x0.26 m, Pa = 30 t/pile)
qa = LOAD["qa"] * 1000.0
Pa = LOAD["pile_Pa"]; BP = LOAD["pile_b"]
Df = -GEO["ftg_base"]
FOOT = []
for col in COLUMNS:
    if col["id"] in PLANTED: continue                 # column on a ground beam: no pedestal / footing
    Ps = col["pedD"] + col["pedL"]
    FOOT.append(dict(id=col["id"], Ps=Ps, PD=col["pedD"], PL=col["pedL"], Pu=col["Pu_p"]))
def As_req_fy(Mu_kgm, b, d, fyy):
    Mu = abs(Mu_kgm) * 100.0
    if Mu < 1: return 0.0
    Rn = Mu / (PHI_B * b * d * d); tmp = 1 - 2 * Rn / (0.85 * fc)
    if tmp <= 0: return 999.0
    return 0.85 * fc / fyy * (1 - math.sqrt(tmp)) * b * d
DTOP = -(GEO["ftg_base"] + GEO["ftg_t"])        # soil cover above every footing (footing top fixed at -0.50, thicker footings go deeper)
FTG_EDIT = EDITS.get("ftg") or {}            # per-footing overrides from the 3D page: kind, np, s, e, B, L, t, db
DP = LOAD["pile_b"]           # project default pile width / diameter (each footing may use another catalogue pile)
def pile_layout(np_, s_):
    """pile centre offsets (m) about the column for 1–8 piles (standard layouts F1–F8), spacing s_ ≥ 3D between neighbouring piles"""
    h = s_ / 2.0; r3 = math.sqrt(3)
    return {1: [(0, 0)], 2: [(-h, 0), (h, 0)], 3: [(-h, -s_ / (2 * r3)), (h, -s_ / (2 * r3)), (0, s_ / r3)],
            4: [(-h, -h), (h, -h), (-h, h), (h, h)], 5: [(-s_ * 0.7071, -s_ * 0.7071), (s_ * 0.7071, -s_ * 0.7071), (0, 0), (-s_ * 0.7071, s_ * 0.7071), (s_ * 0.7071, s_ * 0.7071)],
            6: [(-s_, -h), (0, -h), (s_, -h), (-s_, h), (0, h), (s_, h)],
            7: [(0, 0)] + [(round(s_ * math.cos(math.radians(60 * k)), 6), round(s_ * math.sin(math.radians(60 * k)), 6)) for k in range(6)],
            8: [(x, y) for y in (-h, h) for x in (-1.5 * s_, -0.5 * s_, 0.5 * s_, 1.5 * s_)]}[np_]
NPILE_MAX = 8
def rup(v, st=0.05): return round(math.ceil(v / st - 1e-9) * st, 3)
def ftg_std(kind, np_, D=None):
    """standard spacing / edge distance (F1–F8 chart): s = 3D centre to centre (0.80 m for I-0.26), edge = 1.5D from pile centre to cap edge (0.40 m)"""
    D = D or DP
    s_ = rup(max(3 * D, 0.75)); e_ = rup(max(1.5 * D, 0.25))
    return s_, e_
def _hull(pts):
    p = sorted(set((round(x, 6), round(y, 6)) for x, y in pts))
    if len(p) < 3: return p
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for q in p:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], q) <= 0: lo.pop()
        lo.append(q)
    for q in reversed(p):
        while len(up) >= 2 and cr(up[-2], up[-1], q) <= 0: up.pop()
        up.append(q)
    return lo[:-1] + up[:-1]                                   # counter-clockwise
def cap_outline(np_, piles, e_, B=None, L=None):
    """cap outline (m, about the column centre, CCW). 3 piles = chamfered triangle, 7 piles = chamfered hexagon (F3/F7 chart) ; others rectangle"""
    if np_ in (3, 7) and B is None:
        # sides offset e (= 1.5D) from the pile centres ; each corner cut square to its bisector at e from the corner pile (F3/F7 chart detail)
        hv = _hull(piles); n = len(hv); out = []
        for i in range(n):
            a, v, b = hv[i - 1], hv[i], hv[(i + 1) % n]
            d1 = ((v[0] - a[0]), (v[1] - a[1])); l1 = math.hypot(*d1); d1 = (d1[0] / l1, d1[1] / l1); n1 = (d1[1], -d1[0])     # outward normal (CCW polygon)
            d2 = ((b[0] - v[0]), (b[1] - v[1])); l2 = math.hypot(*d2); d2 = (d2[0] / l2, d2[1] / l2); n2 = (d2[1], -d2[0])
            bx, by = n1[0] + n2[0], n1[1] + n2[1]; lb = math.hypot(bx, by); bis = (bx / lb, by / lb)
            for nn, dd in ((n1, d1), (n2, d2)):
                t = e_ * (1 - (bis[0] * nn[0] + bis[1] * nn[1])) / (bis[0] * dd[0] + bis[1] * dd[1])
                out.append((round(v[0] + e_ * nn[0] + t * dd[0], 4), round(v[1] + e_ * nn[1] + t * dd[1], 4)))
        return "poly", out
    if B is None:
        xs = [p[0] for p in piles]; ys = [p[1] for p in piles]
        B, L = rup(max(xs) - min(xs) + 2 * e_), rup(max(ys) - min(ys) + 2 * e_)
    return "rect", [(-B / 2, -L / 2), (B / 2, -L / 2), (B / 2, L / 2), (-B / 2, L / 2)]
def tri_bars(ol, piles, nb, cf_cm):
    """3-pile cap (F3): bottom bars in 3 FANS (แผ่เป็นรูปพัด), one per pile — nb bars start close together over the chamfer next to the pile
    and spread out to the opposite long side (Thai F3 detail "เหล็กเสริม 3 ทาง ทางละ n-DBd") ; cover kept from both edges. Twin: viewer triBarsJ.
    Returns [dict(pile=(x, y), segs=[((x1, y1), (x2, y2))…], n, L)] (m)"""
    n_ = len(ol); ar = sum(ol[i - 1][0] * ol[i][1] - ol[i][0] * ol[i - 1][1] for i in range(n_)); sg = 1 if ar > 0 else -1; c = cf_cm / 100.0
    ln = lambda i: math.hypot(ol[(i + 1) % n_][0] - ol[i][0], ol[(i + 1) % n_][1] - ol[i][1])
    order = sorted(range(n_), key=lambda i: (-ln(i), i)); longs, shorts = sorted(order[:3]), sorted(order[3:])
    mid = lambda i: ((ol[i][0] + ol[(i + 1) % n_][0]) / 2, (ol[i][1] + ol[(i + 1) % n_][1]) / 2)
    def pts(i, m, rev):                                  # m points along edge i, cover from both ends and moved inward by the cover
        a, b = ol[i], ol[(i + 1) % n_]; l_ = ln(i); e = ((b[0] - a[0]) / l_, (b[1] - a[1]) / l_); nin = (-sg * e[1], sg * e[0])
        u = [c + (l_ - 2 * c) * (k / (m - 1) if m > 1 else 0.5) for k in range(m)]
        if rev: u = u[::-1]
        return [(a[0] + e[0] * t + nin[0] * c, a[1] + e[1] * t + nin[1] * c) for t in u], e
    fams = []
    for p in piles:
        si = min(shorts, key=lambda i: math.hypot(mid(i)[0] - p[0], mid(i)[1] - p[1])) if shorts else min(longs, key=lambda i: math.hypot(mid(i)[0] - p[0], mid(i)[1] - p[1]))
        li = max(longs, key=lambda i: math.hypot(mid(i)[0] - p[0], mid(i)[1] - p[1]))
        P1, e1 = pts(si, nb, False); P2, _ = pts(li, nb, True)       # both edges run counter-clockwise: pair u ↔ 1 − u so the bars of one fan never cross
        segs = [((round(a[0], 4), round(a[1], 4)), (round(b[0], 4), round(b[1], 4))) for a, b in zip(P1, P2)]
        fams.append(dict(pile=(round(p[0], 4), round(p[1], 4)), segs=segs, n=len(segs), L=sum(math.hypot(q[1][0] - q[0][0], q[1][1] - q[0][1]) for q in segs)))
    return fams
def poly_props(o):
    A = 0.5 * abs(sum(o[i - 1][0] * o[i][1] - o[i][0] * o[i - 1][1] for i in range(len(o))))
    P_ = sum(math.hypot(o[i][0] - o[i - 1][0], o[i][1] - o[i - 1][1]) for i in range(len(o)))
    xs = [p[0] for p in o]; ys = [p[1] for p in o]
    return A, P_, round(max(xs) - min(xs), 3), round(max(ys) - min(ys), 3)
def _frac(xi, xc, D=None):  # share of a pile (width / diameter D) lying beyond a critical section at xc (> 0)
    D = D or DP
    return min(1.0, max(0.0, (abs(xi) - (xc - D / 2)) / D))
def ftg_bars(Asx, Asy, Bx, Ly, t, db, cf):
    """footing mat (ACI 318-19 13.3.3 / วสท.): Asx = bars along X spread over Ly, Asy = bars along Y spread over Bx ;
    rectangular footing: short-direction steel × 2β/(β+1) and spaced uniformly (accepted alternative to the central band γs = 2/(β+1)) ;
    spacing ≤ min(3t, 45 cm) ; at least 4 bars"""
    if Bx > Ly * 1.001: be = Bx / Ly; Asy *= 2 * be / (be + 1)
    elif Ly > Bx * 1.001: be = Ly / Bx; Asx *= 2 * be / (be + 1)
    smax = min(3 * t * 100, 45.0)
    nx = max(4, math.ceil(Asx / BAR_A[db] - 1e-9), math.ceil((Ly * 100 - 2 * cf) / smax - 1e-9) + 1)
    ny = max(4, math.ceil(Asy / BAR_A[db] - 1e-9), math.ceil((Bx * 100 - 2 * cf) / smax - 1e-9) + 1)
    sx_ = math.floor((Ly * 100 - 2 * cf) / (nx - 1) / 0.5) * 0.5; sy_ = math.floor((Bx * 100 - 2 * cf) / (ny - 1) / 0.5) * 0.5
    return Asx, Asy, nx, ny, sx_, sy_

def ftg_lat_cases(c, PD, PL, msx=0.0, msy=0.0):
    """service (allowable-stress) combinations for soil / piles with the lateral loads — ASCE 7-16 2.4.1 form, W service level (มยผ. 1311-50),
    E strength level (มยผ. 1301/1302 → ×0.7) : D + 0.75L + 0.75W, 0.6D + W (+ roof uplift), D + 0.75L + 0.525E, 0.6D + 0.7E ; each direction ±.
    Reactions of the lateral cases from the 3D frame (FTG_LATR) ; gravity P from the line method ; gravity service moments added in full. Twin: ftgLatCasesJ"""
    R = FTG_LATR.get(c) or {}; out = []; G = max(PD + PL, 1000.0)      # ≥ 1 t: a column with ~0 / uplift gravity reaction must not blow up the gravity-moment share
    def mk(nm, aD, aL, parts):
        v = [sum(f * R[k][i] for k, f in parts) for i in range(5)]; g = aD * PD + aL * PL
        out.append(dict(n=nm, aD=aD, P=g + v[0], Vx=v[1], Vy=v[2], Mx=abs(v[3]) + msx * g / G, My=abs(v[4]) + msy * g / G))
    wu = [("Wu", 1.0)] if "Wu" in R else []
    for d in "xy":
        if "W" + d in R:
            for sg in (1, -1):
                t_ = "%s%s" % ("+" if sg > 0 else "−", d.upper())
                mk("D + 0.75L + 0.75W (%s)" % t_, 1.0, 0.75, [("W" + d, 0.75 * sg)])
                mk("0.6D + W (%s)%s" % (t_, " + แรงยกหลังคา" if wu else ""), 0.6, 0.0, [("W" + d, sg)] + wu)
    if wu and "Wx" not in R: mk("0.6D + แรงยกหลังคา", 0.6, 0.0, wu)
    for d in "xy":
        if "E" + d in R:
            for sg in (1, -1):
                for se in ((1, -1) if ("Et" + d) in R else (0,)):           # accidental torsion ±5 % (D3)
                    t_ = "%s%s%s" % ("+" if sg > 0 else "−", d.upper(), "" if not se else (" e+" if se > 0 else " e−")); et_ = [("Et" + d, sg * se)] if se else []
                    mk("D + 0.75L + 0.525E (%s)" % t_, 1.0, 0.75, [("E" + d, 0.525 * sg)] + [(k_, 0.525 * f_) for k_, f_ in et_]); mk("0.6D + 0.7E (%s)" % t_, 0.6, 0.0, [("E" + d, 0.7 * sg)] + [(k_, 0.7 * f_) for k_, f_ in et_])
    return out
def ftg_lat_rows(kind, lat, B=0.0, L=0.0, t=0.0, piles=None, Wcap=0.0, Pmax_=0.0):
    """checks of a footing under the lateral service cases ; moments taken to the footing base (M + V·t) — twin ftgLatRowsJ
    spread: N = P + W(footing + soil) > 0 ; q,max (eccentric ; partial contact when e > B/6: 2N/(3L(B/2 − e))) ≤ qa ; overturning N·B/2 / M ≥ 1.5 ; sliding μN / V ≥ 1.5
    pile cap: pile load N/n ± M·x/Σx² ≤ Pa and ≥ −Ta (pull-out) ; lateral load per pile V/n ≤ Ha ; one pile: moments to the ground beams (as the gravity design)"""
    rows = []
    for k in lat or []:
        Mxb = k["Mx"] + abs(k["Vx"]) * t; Myb = k["My"] + abs(k["Vy"]) * t; H = math.hypot(k["Vx"], k["Vy"])
        if kind == "spread":
            Wf = B * L * (t * MAT["gamma_c"] + DTOP * GEO["soil_gamma"]); N = k["P"] + k.get("aD", 1.0) * Wf          # footing + soil are dead load: 0.6 in the 0.6D cases
            if N <= 0: rows.append(dict(n=k["n"], N=N, q=0.0, FSo=0.0, FSs=0.0, H=H, ok=False, why="ฐานถูกยก")); continue
            ex, ey = Mxb / N, Myb / N
            if ex <= B / 6 + 1e-9 and ey <= L / 6 + 1e-9: q = N / (B * L) * (1 + 6 * ex / B + 6 * ey / L)
            elif ex / B >= ey / L: q = 2 * N / (3 * L * (B / 2 - ex)) * (1 + 6 * ey / L) if ex < B / 2 else 1e12
            else: q = 2 * N / (3 * B * (L / 2 - ey)) * (1 + 6 * ex / B) if ey < L / 2 else 1e12
            FSo = min(N * B / 2 / Mxb if Mxb > 1e-6 else 99.0, N * L / 2 / Myb if Myb > 1e-6 else 99.0); FSs = LOAD["mu"] * N / H if H > 1e-6 else 99.0
            ok = q <= qa + 1e-6 and FSo >= 1.5 - 1e-9 and FSs >= 1.5 - 1e-9
            rows.append(dict(n=k["n"], N=N, q=q, FSo=FSo, FSs=FSs, H=H, ok=ok, why="" if ok else ("แรงแบกทาน" if q > qa else ("พลิกคว่ำ" if FSo < 1.5 else "เลื่อนไถล"))))
        else:
            n_ = len(piles); N = k["P"] + k.get("aD", 1.0) * Wcap; sx2 = sum(x * x for x, y in piles); sy2 = sum(y * y for x, y in piles)
            dm = ((Mxb * max(abs(x) for x, y in piles) / sx2) if sx2 > 1e-9 else 0.0) + ((Myb * max(abs(y) for x, y in piles) / sy2) if sy2 > 1e-9 else 0.0)
            pmx, pmn, hp = N / n_ + dm, N / n_ - dm, H / n_
            ok = pmx <= Pmax_ + 1e-6 and pmn >= -LOAD["pile_Ta"] - 1e-6 and hp <= LOAD["pile_Ha"] + 1e-6
            rows.append(dict(n=k["n"], N=N, pmax=pmx, pmin=pmn, H=hp, ok=ok, why="" if ok else ("เข็มรับแรงอัดเกิน" if pmx > Pmax_ else ("เข็มถูกถอน" if pmn < -LOAD["pile_Ta"] else "แรงด้านข้างต่อต้น"))))
    return rows
def design_footing(P_s, Pu, bc=0.20, hc=0.20, ov=None, Mx=0.0, My=0.0, lat=None):
    """design (_design_footing) + bar counts set on the 3D page (ov nx / ny) — twin of viewer designFtgJ / ftgBarOvJ ; lat = ftg_lat_cases(...)"""
    return ftg_bar_ov(_design_footing(P_s, Pu, bc, hc, ov, Mx, My, lat), ov or {})
def ftg_bar_ov(d, ov):
    """bars set by the user: n (along X, spaced across Le) / ny (along Y, spaced across Be) → spacing, As provided ≥ As required, s ≤ min(3t, 45), clear ≥ max(db, 2.5 cm)"""
    d["bar_user"] = bool(ov.get("nx") or ov.get("ny")); d["bar_chk"] = []
    if not d["bar_user"]: return d
    cf = MAT["cover_ftg"]; A = BAR_A[d["db"]]; db_ = d["db"] / 10.0; smax = min(3 * d["t"] * 100, 45.0)
    for key, skey, nk, W, Areq, nm in (("n", "s", "nx", d.get("Le", d.get("L", d["B"])), d.get("Asx", 0.0), "X"), ("ny", "sy", "ny", d.get("Be", d["B"]), d.get("Asy", 0.0), "Y")):
        if ov.get(nk): n_ = max(2, int(ov[nk])); d[key] = n_; d[skey] = math.floor((W * 100 - 2 * cf) / (n_ - 1) / 2.5 + 1e-9) * 2.5
        n_, s_ = d[key], d[skey]
        d["bar_chk"] += [("เหล็กแนว %s %d-DB%d: As %.2f ≥ As,req %.2f ตร.ซม." % (nm, n_, d["db"], n_ * A, Areq), n_ * A >= Areq - 1e-6),
                         ("ระยะเหล็กแนว %s @%.1f ≤ %.1f ซม. และช่องว่าง %.1f ≥ %.1f ซม." % (nm, s_, smax, s_ - db_, max(db_, 2.5)), s_ <= smax + 1e-6 and s_ - db_ >= max(db_, 2.5) - 1e-6)]
    d["ok"] = d["ok"] and all(c[1] for c in d["bar_chk"])
    return d
def _design_footing(P_s, Pu, bc=0.20, hc=0.20, ov=None, Mx=0.0, My=0.0, lat=None):
    """generic footing: pile cap with 1–8 piles (standard layouts F1–F8), or spread footing on soil ; ov = user override dict
    Mx, My = factored column base moments (kg-m ; Mx lever along x = B, My along y = L) ; service moments = M·Ps/Pu
    spread: q = Ps/A ± 6Msx/(L·B²) ± 6Msy/(B·L²) ≤ qnet (the footing grows until it passes), one-way shear and bending with the factored q,max
    pile cap: P_pile = (Ps + W)/n + Ms·x/Σx² (largest pile) ≤ Pa ; factored pile reaction Ru taken at the largest pile for every pile"""
    ov = dict(ov or {}); kind = ov.get("kind", "pile"); cf = MAT["cover_ftg"]
    ks = P_s / Pu if Pu > 0 else 1.0; mux, muy = abs(Mx), abs(My); msx, msy = mux * ks, muy * ks
    if kind == "spread":
        t = float(ov.get("t", 0.30)); qnet = qa - t * MAT["gamma_c"] - DTOP * GEO["soil_gamma"]
        qs_max = lambda B_, L_: P_s / (B_ * L_) + 6 * msx / (L_ * B_ * B_) + 6 * msy / (B_ * L_ * L_)
        autoB = ov.get("auto", not ("B" in ov))
        if autoB:
            B = L = max(0.80, rup(math.sqrt(P_s / max(qnet, 1))))
            while (qs_max(B, L) > qnet or not all(r["ok"] for r in ftg_lat_rows("spread", lat, B, L, t))) and B < 4.0: B = L = round(B + 0.05, 2)
        else: B, L = float(ov.get("B", 1.0)), float(ov.get("L", ov.get("B", 1.0)))
        db = int(ov.get("db", 12))
        def chk(t_):
            d_ = t_ * 100 - cf - db / 10.0; qa_ = Pu / (B * L); qu = qa_ + 6 * mux / (L * B * B) + 6 * muy / (B * L * L)
            bo = 2 * ((bc * 100 + d_) + (hc * 100 + d_)); Vp = Pu - qa_ * (bc + d_ / 100) * (hc + d_ / 100)
            phiVcp = PHI_V * vc2(bo, d_, bc, hc) * math.sqrt(fc) * bo * d_
            V1x = qu * L * max((B - bc) / 2 - d_ / 100, 0); V1y = qu * B * max((L - hc) / 2 - d_ / 100, 0)
            Mux = qu * L * ((B - bc) / 2) ** 2 / 2; Muy = qu * B * ((L - hc) / 2) ** 2 / 2
            rx = max(As_req_fy(Mux, L * 100, d_, fy), 0.0018 * L * 100 * t_ * 100) / (L * 100 * d_); ry = max(As_req_fy(Muy, B * 100, d_, fy), 0.0018 * B * 100 * t_ * 100) / (B * 100 * d_)
            phV1x = PHI_V * vc1(d_, rx) * math.sqrt(fc) * L * 100 * d_; phV1y = PHI_V * vc1(d_, ry) * math.sqrt(fc) * B * 100 * d_
            return dict(d=d_, qu=qu, bo=bo, Vp=Vp, phiVcp=phiVcp, V1=max(V1x, V1y), phiVc1=min(phV1x, phV1y), V1x=V1x, V1y=V1y, phV1x=phV1x, phV1y=phV1y, Mux=Mux, Muy=Muy)
        if ov.get("auto", not ("t" in ov)):
            t = 0.30
            while t < 1.2:
                r_ = chk(t)
                if r_["Vp"] <= r_["phiVcp"] and r_["V1x"] <= r_["phV1x"] and r_["V1y"] <= r_["phV1y"]: break
                t = round(t + 0.05, 2)
            qnet = qa - t * MAT["gamma_c"] - DTOP * GEO["soil_gamma"]
            if autoB:                       # the final thickness lowers qnet: grow the footing if the bearing (with moments) no longer passes
                while (qs_max(B, L) > qnet or not all(r["ok"] for r in ftg_lat_rows("spread", lat, B, L, t))) and B < 4.0: B = L = round(B + 0.05, 2)
        r_ = chk(t)
        Asx = max(As_req_fy(r_["Mux"], L * 100, r_["d"], fy), 0.0018 * L * 100 * t * 100); Asy = max(As_req_fy(r_["Muy"], B * 100, r_["d"], fy), 0.0018 * B * 100 * t * 100)
        Asx, Asy, nx, ny, sx_, sy_ = ftg_bars(Asx, Asy, B, L, t, db, cf)
        q_act = qs_max(B, L); lr_ = ftg_lat_rows("spread", lat, B, L, t)
        return dict(lat=lr_, lat_ok=all(r["ok"] for r in lr_), kind="spread", Mbx=mux, Mby=muy, shape="rect", outline=[(-B / 2, -L / 2), (B / 2, -L / 2), (B / 2, L / 2), (-B / 2, L / 2)], A=B * L, per=2 * (B + L), Be=B, Le=L,
                    B=B, L=L, t=t, d=r_["d"], qnet=qnet, q_act=q_act, npile=0, Ppile=0.0, Pa=0.0, Wcap=B * L * t * MAT["gamma_c"] + B * L * DTOP * GEO["soil_gamma"], piles=[],
                    qu=r_["qu"], bo=r_["bo"], Vp=r_["Vp"], phiVcp=r_["phiVcp"], V1=r_["V1"], phiVc1=r_["phiVc1"], V1x=r_["V1x"], V1y=r_["V1y"], phV1x=r_["phV1x"], phV1y=r_["phV1y"],
                    Mu=max(r_["Mux"], r_["Muy"]), Mux=r_["Mux"], Muy=r_["Muy"], As=max(Asx, Asy), Asx=Asx, Asy=Asy, Asmin=0.0018 * min(B, L) * 100 * t * 100,
                    n=nx, ny=ny, s=sx_, sy=sy_, db=db, A_req=P_s / max(qnet, 1), ok=all(r["ok"] for r in lr_) and q_act <= qnet and r_["Vp"] <= r_["phiVcp"] and r_["V1x"] <= r_["phV1x"] and r_["V1y"] <= r_["phV1y"])
    # ---- pile cap
    pk = ov.get("pile") if ov.get("pile") in PILE_CAT else LOAD["pile"]; PC = PILE_CAT[pk]; D = PC["D"]
    Pa_f = float(ov.get("Pa", Pa)); Lp = float(ov.get("pL", LOAD["pile_L"])); Pmax_ = min(Pa_f, PC["Pst"]); emb = PC["embed"] * 100
    s_std, e_std = ftg_std("pile", 1, D)
    s_ = float(ov.get("s", s_std)); e_ = float(ov.get("e", e_std)); db = int(ov.get("db", 12))
    auto = ov.get("auto", not ("B" in ov))
    np_ = int(ov.get("np", 0)) or None
    def pmax_of(pl, p0, mx_, my_):
        """largest pile load: p0 + Mx·x/Σx² + My·y/Σy² (x along B)"""
        sx2 = sum(x * x for x, y in pl); sy2 = sum(y * y for x, y in pl)
        return p0 + (mx_ * max(abs(x) for x, y in pl) / sx2 if sx2 > 1e-9 else 0.0) + (my_ * max(abs(y) for x, y in pl) / sy2 if sy2 > 1e-9 else 0.0)
    def dims(n_):
        """(B, L, shape, outline, area, perimeter) of the standard cap for n_ piles"""
        pl = pile_layout(n_, s_); shp, ol = cap_outline(n_, pl, e_)
        A_, P_, B_, L_ = poly_props(ol)
        return B_, L_, shp, ol, A_, P_
    t_user = float(ov["t"]) if "t" in ov else None
    for n_try in ([np_] if np_ else range(1, NPILE_MAX + 1)):
        dd = dims(n_try)
        if auto or n_try in (3, 7): B, L, shp, outline, Acap, Pcap = dd
        else:
            B, L = float(ov.get("B", dd[0])), float(ov.get("L", ov.get("B", dd[1]))); shp, outline = cap_outline(n_try, None, e_, B, L); Acap, Pcap = B * L, 2 * (B + L)
        t = t_user or GEO["ftg_t"]
        Wcap = Acap * t * MAT["gamma_c"] + Acap * DTOP * GEO["soil_gamma"]
        if (pmax_of(pile_layout(n_try, s_), (P_s + Wcap) / n_try, msx, msy) <= Pmax_ and all(r["ok"] for r in ftg_lat_rows("pile", lat, t=t, piles=pile_layout(n_try, s_), Wcap=Wcap, Pmax_=Pmax_))) or np_: break
    np_ = n_try; piles = pile_layout(np_, s_)
    Be, Le = Acap / L, Acap / B          # effective (average) widths: = B, L for a rectangle ; used for one-way shear and the mesh of a chamfered cap
    if "emb" in ov: emb = float(ov["emb"])            # pile head embedment set on the page (cm)
    elif np_ == 1 and ov.get("bk", "auto") == "basket": emb = max(emb, D * 100)
    if np_ == 1:                         # single pile with the basket (ตะกร้อครอบ): pile head embedded ≥ D ; depth above the bars ≥ 30 cm (ACI 13.4.2.1) → t grows in 5 cm steps
        if t_user is None: t = max(t, round(math.ceil((cf + db / 10.0 + emb + 30.0) / 5.0 - 1e-9) * 0.05, 2))
    def chk(t_):
        Wc = Acap * t_ * MAT["gamma_c"] + Acap * DTOP * GEO["soil_gamma"]
        d_ = t_ * 100 - cf - db / 10.0 - emb
        Ru = pmax_of(piles, (Pu + KD * Wc) / np_, mux, muy)
        bo = 2 * ((bc * 100 + d_) + (hc * 100 + d_))
        Vp = sum(Ru * max(_frac(x, (bc + d_ / 100) / 2, D), _frac(y, (hc + d_ / 100) / 2, D)) for x, y in piles) if np_ > 1 else 0.0
        phiVcp = PHI_V * vc2(bo, d_, bc, hc) * math.sqrt(fc) * bo * d_
        V1x = max(sum(Ru * _frac(x, bc / 2 + d_ / 100, D) for x, y in piles if sx * x > 0) for sx in (-1, 1)) if np_ > 1 else 0.0
        V1y = max(sum(Ru * _frac(y, hc / 2 + d_ / 100, D) for x, y in piles if sy * y > 0) for sy in (-1, 1)) if np_ > 1 else 0.0
        Mux = max(sum(Ru * max(sx * x - bc / 2, 0) for x, y in piles) for sx in (-1, 1)) if np_ > 1 else 0.0
        Muy = max(sum(Ru * max(sy * y - hc / 2, 0) for x, y in piles) for sy in (-1, 1)) if np_ > 1 else 0.0
        rx = max(As_req_fy(Mux, Le * 100, d_, fy), 0.0018 * Le * 100 * t_ * 100) / (Le * 100 * d_); ry = max(As_req_fy(Muy, Be * 100, d_, fy), 0.0018 * Be * 100 * t_ * 100) / (Be * 100 * d_)
        phV1x = PHI_V * vc1(d_, rx) * math.sqrt(fc) * Le * 100 * d_; phV1y = PHI_V * vc1(d_, ry) * math.sqrt(fc) * Be * 100 * d_
        return dict(Wcap=Wc, d=d_, Ru=Ru, bo=bo, Vp=Vp, phiVcp=phiVcp, V1x=V1x, V1y=V1y, phV1x=phV1x, phV1y=phV1y, Mux=Mux, Muy=Muy)
    if t_user is None and np_ > 1:
        t = 0.50
        while t < 1.5:
            r_ = chk(t)
            if r_["Vp"] <= r_["phiVcp"] and r_["V1x"] <= r_["phV1x"] and r_["V1y"] <= r_["phV1y"]: break
            t = round(t + 0.05, 2)
    if t_user is None and lat:                  # piles pulled out under the lateral cases: a thicker (heavier) cap, ≤ 1.20 m
        while t < 1.2 - 1e-9 and not all(r["ok"] for r in ftg_lat_rows("pile", lat, t=t, piles=piles, Wcap=chk(t)["Wcap"], Pmax_=Pmax_)) \
                and all(r["ok"] or r["why"] == "เข็มถูกถอน" for r in ftg_lat_rows("pile", lat, t=t, piles=piles, Wcap=chk(t)["Wcap"], Pmax_=Pmax_)):
            t = round(t + 0.05, 2)
    r_ = chk(t); Wcap = r_["Wcap"]; d = r_["d"]
    Ppile = pmax_of(piles, (P_s + Wcap) / np_, msx, msy)
    Asx = max(As_req_fy(r_["Mux"], Le * 100, d, fy), 0.0018 * Le * 100 * t * 100); Asy = max(As_req_fy(r_["Muy"], Be * 100, d, fy), 0.0018 * Be * 100 * t * 100)
    Asx, Asy, nx, ny, sx_, sy_ = ftg_bars(Asx, Asy, Be, Le, t, db, cf)
    qu = KD * Wcap / Acap + Pu / Acap
    lr_ = ftg_lat_rows("pile", lat, t=t, piles=piles, Wcap=Wcap, Pmax_=Pmax_)
    ok = all(r["ok"] for r in lr_) and Ppile <= Pmax_ and r_["Vp"] <= r_["phiVcp"] and r_["V1x"] <= r_["phV1x"] and r_["V1y"] <= r_["phV1y"]
    return dict(lat=lr_, lat_ok=all(r["ok"] for r in lr_), kind="pile", Mbx=mux, Mby=muy, B=B, L=L, t=t, d=d, qnet=Pa_f, A_req=np_, pile=pk, pD=D, pL=Lp, Pst=PC["Pst"], pile_label=PC["label"], emb=emb, qu=qu, bo=r_["bo"], Vp=r_["Vp"], phiVcp=r_["phiVcp"], V1=max(r_["V1x"], r_["V1y"]), phiVc1=min(r_["phV1x"], r_["phV1y"]),
                V1x=r_["V1x"], V1y=r_["V1y"], phV1x=r_["phV1x"], phV1y=r_["phV1y"], Mu=max(r_["Mux"], r_["Muy"]), Mux=r_["Mux"], Muy=r_["Muy"],
                As=max(Asx, Asy), Asx=Asx, Asy=Asy, Asmin=0.0018 * min(B, L) * 100 * t * 100, n=nx, ny=ny, s=sx_, sy=sy_, db=db,
                q_act=Ppile, npile=np_, Ppile=Ppile, Pa=Pa_f, Wcap=Wcap, Ru=r_["Ru"], piles=[(round(x, 4), round(y, 4)) for x, y in piles], ps=s_, pe=e_, ok=ok,
                shape=shp, outline=[(round(x, 4), round(y, 4)) for x, y in outline], A=Acap, per=Pcap, Be=Be, Le=Le)
# ======================================================================= STRAP FOOTINGS (ฐานคานเชื่อม — เสาริมติดแนวเขต)
def _bar_fit(As, b_cm, cover=4.0, st=1.0, dbs=(16, 20, 25, 28)):
    """smallest bar giving As in ONE layer with clear spacing ≥ max(db, 2.5 cm) ; else the largest bar"""
    for d_ in dbs:
        n_ = max(2, math.ceil(As / BAR_A.get(d_, d_ * d_ * 0.00785) - 1e-9))
        if n_ == 1 or (b_cm - 2 * (cover + st) - n_ * d_ / 10) / max(n_ - 1, 1) >= max(d_ / 10, 2.5): return n_, d_
    d_ = dbs[-1]; return max(2, math.ceil(As / BAR_A.get(d_, d_ * d_ * 0.00785) - 1e-9)), d_

def design_strap(f1, c1, c2, sp, ov1):
    """rigid strap (คานเชื่อมแข็ง) between an edge column c1 (footing kept inside the property line) and an interior column c2 :
    e = distance from c1 to the centre of its footing / pile group ; R1 = P1·l/(l − e) (+ ½ strap weight), ΔR = R1 − P1 is taken off c2's footing ;
    spread: footing L1 (along the strap) × B1 sized for R1 ≤ qnet·A, one-way shear / bending of the cantilevers either side of the strap, punching (3 sides at the line) ;
    pile cap: standard cap designed for R1, its centre (pile group) set back e from the column ;
    strap beam: M(x), V(x) from statics (factored), top bars for the hogging moment, stirrups for V at d from the column face, ρ ≤ 0.5ρb (stiff strap)"""
    ov1 = dict(ov1 or {}); kind = ov1.get("kind", "pile"); cf = MAT["cover_ftg"]
    dx_, dy_ = c2["x"] - c1["x"], c2["y"] - c1["y"]; ax_ = "x" if abs(dx_) >= abs(dy_) else "y"; sg = 1.0 if (dx_ if ax_ == "x" else dy_) > 0 else -1.0
    l = abs(dx_ if ax_ == "x" else dy_); skew = abs(dy_ if ax_ == "x" else dx_)
    ps1 = c1["psec"]; bpar = (ps1["b"] if ax_ == "x" else ps1["h"]) / 100; bper = (ps1["h"] if ax_ == "x" else ps1["b"]) / 100
    ps2 = c2["psec"]; bpar2 = (ps2["b"] if ax_ == "x" else ps2["h"]) / 100
    cdist = bpar / 2 + float(sp.get("edge", 0.0))                  # column centre → property line (m)
    bs = float(sp.get("b") or max(0.30, rup(bper)))                 # strap width
    P1s, P1u = f1["Ps"], f1["Pu"]; db = int(ov1.get("db", 12)); g_c = MAT["gamma_c"]
    hs0 = float(sp["h"]) if sp.get("h") else None
    def reac(e_, Ws_):                          # moments about c2: R1 (l − e) = P1 l + W_strap l / 2
        R1s = (P1s + Ws_ / 2) * l / (l - e_); R1u = (P1u + KD * Ws_ / 2) * l / (l - e_)
        return R1s, R1u
    hsg = hs0 or float(sp.get("_hsg") or max(0.60, rup(l / 8))); Ws = bs * hsg * g_c * l
    if kind == "spread":
        t = float(ov1["t"]) if "t" in ov1 else 0.40
        for _it in range(40):
            qnet = qa - t * g_c - DTOP * GEO["soil_gamma"]
            L1 = max(rup(2 * cdist + 0.10), 0.80)
            while True:
                e = L1 / 2 - cdist; R1s, R1u = reac(e, Ws)
                B1 = rup(max(R1s / max(qnet, 1) / L1, L1))
                if B1 <= 1.6 * L1 or L1 >= 4.0: break
                L1 = round(L1 + 0.05, 2)
            if "B" in ov1 and "L" in ov1:                          # user size: B = along X, L = along Y
                L1, B1 = (float(ov1["B"]), float(ov1["L"])) if ax_ == "x" else (float(ov1["L"]), float(ov1["B"]))
                e = L1 / 2 - cdist; R1s, R1u = reac(e, Ws)
            qu1 = R1u / (B1 * L1); q1 = R1s / (B1 * L1) + t * g_c + DTOP * GEO["soil_gamma"]
            d = t * 100 - cf - db / 10.0; a = (B1 - bs) / 2
            V1 = qu1 * L1 * max(a - d / 100, 0); r1_ = max(As_req_fy(qu1 * L1 * a * a / 2, L1 * 100, d, fy), 0.0018 * L1 * 100 * t * 100) / (L1 * 100 * d)
            phV1 = PHI_V * vc1(d, r1_) * math.sqrt(fc) * L1 * 100 * d
            x_a = max(0.0, cdist - bpar / 2 - d / 200); x_b = cdist + bpar / 2 + d / 200; lpar = x_b - x_a; lper = bper + d / 100
            bo = (2 * lpar + lper) * 100 if x_a <= 1e-9 else (2 * lpar + 2 * lper) * 100
            Vp = P1u - qu1 * lpar * lper; phVp = PHI_V * vc2(bo, d, bpar, bper, 40.0 if x_a > 1e-9 else 30.0) * math.sqrt(fc) * bo * d
            if ("t" in ov1) or (V1 <= phV1 and Vp <= phVp) or t >= 1.2: break
            t = round(t + 0.05, 2)
        Mu_f = qu1 * L1 * a * a / 2
        As_main = max(As_req_fy(Mu_f, L1 * 100, d, fy), 0.0018 * L1 * 100 * t * 100)        # bars perpendicular to the strap, spread over L1
        As_dist = 0.0018 * B1 * 100 * t * 100                                                # bars parallel to the strap
        smax = min(3 * t * 100, 45.0)
        n_main = max(4, math.ceil(As_main / BAR_A[db] - 1e-9), math.ceil((L1 * 100 - 2 * cf) / smax - 1e-9) + 1)
        n_dist = max(4, math.ceil(As_dist / BAR_A[db] - 1e-9), math.ceil((B1 * 100 - 2 * cf) / smax - 1e-9) + 1)
        s_main = math.floor((L1 * 100 - 2 * cf) / (n_main - 1) / 0.5) * 0.5; s_dist = math.floor((B1 * 100 - 2 * cf) / (n_dist - 1) / 0.5) * 0.5
        Bx, Ly = (L1, B1) if ax_ == "x" else (B1, L1)
        # engine convention: n = bars along X (spread over L), ny = bars along Y (spread over B)
        nx, ny, sx_, sy_, Asx, Asy, Mux, Muy = ((n_dist, n_main, s_dist, s_main, As_dist, As_main, 0.0, Mu_f) if ax_ == "x" else (n_main, n_dist, s_main, s_dist, As_main, As_dist, Mu_f, 0.0))
        ok = q1 <= qa and V1 <= phV1 and Vp <= phVp
        fd = dict(kind="spread", Mbx=0.0, Mby=0.0, shape="rect", outline=[(-Bx / 2, -Ly / 2), (Bx / 2, -Ly / 2), (Bx / 2, Ly / 2), (-Bx / 2, Ly / 2)], A=Bx * Ly, per=2 * (Bx + Ly), Be=Bx, Le=Ly,
                  B=Bx, L=Ly, t=t, d=d, qnet=qnet, q_act=q1 - t * g_c - DTOP * GEO["soil_gamma"], npile=0, Ppile=0.0, Pa=0.0, Wcap=Bx * Ly * t * g_c + Bx * Ly * DTOP * GEO["soil_gamma"], piles=[],
                  qu=qu1, bo=bo, Vp=Vp, phiVcp=phVp, V1=V1, phiVc1=phV1, V1x=V1 if ax_ == "y" else 0.0, V1y=V1 if ax_ == "x" else 0.0, phV1x=phV1, phV1y=phV1,
                  Mu=Mu_f, Mux=Mux, Muy=Muy, As=As_main, Asx=Asx, Asy=Asy, Asmin=0.0018 * min(Bx, Ly) * 100 * t * 100, n=nx, ny=ny, s=sx_, sy=sy_, db=db, A_req=R1s / max(qnet, 1), ok=ok)
        Lc = L1; w_u = qu1 * B1
    else:
        R1s, R1u, e = P1s, P1u, 0.0
        for _it in range(8):
            fd = design_footing(R1s, R1u, bc=bpar if ax_ == "x" else bper, hc=bper if ax_ == "x" else bpar, ov=ov1, Mx=0.0, My=0.0)
            Lc = fd["B"] if ax_ == "x" else fd["L"]
            e_n = max(Lc / 2 - cdist, 0.0); R1s_n, R1u_n = reac(e_n, Ws)
            if abs(R1s_n - R1s) < 1.0 and abs(e_n - e) < 1e-6: e = e_n; break
            R1s, R1u, e = R1s_n, R1u_n, e_n
        fd = design_footing(R1s, R1u, bc=bpar if ax_ == "x" else bper, hc=bper if ax_ == "x" else bpar, ov=ov1, Mx=0.0, My=0.0)
        Lc = fd["B"] if ax_ == "x" else fd["L"]; e = max(Lc / 2 - cdist, 0.0); w_u = None; qu1 = None
        B1, L1, t = (fd["L"] if ax_ == "x" else fd["B"]), Lc, fd["t"]
    # ------------------------------------------------ strap beam (x measured from the property line along the strap)
    xs = np.linspace(0.0, cdist + l, 241); wsu = KD * Ws / l            # factored strap self-weight along c1 → c2
    def MV(x_):
        ls_ = max(x_ - cdist, 0.0)
        if w_u is not None:
            lw = min(x_, Lc); V_ = w_u * lw - (P1u if x_ >= cdist else 0.0) - wsu * ls_; M_ = w_u * lw * (x_ - lw / 2) - P1u * ls_ - wsu * ls_ * ls_ / 2
        else:
            xr = Lc / 2; V_ = (R1u if x_ >= xr else 0.0) - (P1u if x_ >= cdist else 0.0) - wsu * ls_; M_ = R1u * max(x_ - xr, 0.0) - P1u * ls_ - wsu * ls_ * ls_ / 2
        return M_, V_
    MVs = np.array([MV(x_) for x_ in xs]); Ms, Vs = MVs[:, 0], MVs[:, 1]
    Mneg = float(max(-Ms.min(), 0.0)); x_m = float(xs[int(np.argmin(Ms))]); Mpos = float(max(Ms.max(), 0.0))
    cov_b, st_b = 4.0, 0.9; ft_ = 4000.0
    hs = hs0 or max(0.50, rup(l / 8), rup(t + 0.10))
    rho_b = 0.85 * b1 * fc / fy * 6120 / (6120 + fy)
    while True:
        d_s = hs * 100 - cov_b - st_b - 1.25
        As_top = max(As_req_fy(Mneg, bs * 100, d_s, fy), 14.0 / fy * bs * 100 * d_s)
        xv = cdist + bpar / 2 + d_s / 100
        Vu_s = float(max(abs(MV(x_)[1]) for x_ in np.linspace(xv, cdist + l - bpar2 / 2 - d_s / 100, 60))) if cdist + l - bpar2 / 2 - d_s / 100 > xv else float(abs(MV(xv)[1]))
        phVc_s = PHI_V * 0.53 * math.sqrt(fc) * bs * 100 * d_s; Vs_max = 2.1 * math.sqrt(fc) * bs * 100 * d_s
        if hs0 or (As_top / (bs * 100 * d_s) <= 0.5 * rho_b and Vu_s <= PHI_V * (phVc_s / PHI_V + Vs_max)) or hs >= 2.0: break
        hs = round(hs + 0.05, 2)
    n_top, db_top = _bar_fit(As_top, bs * 100, cov_b, st_b)
    As_bmin = max(As_req_fy(Mpos, bs * 100, d_s, fy), 0.0)
    n_bot, db_bot = _bar_fit(max(As_bmin, 2 * BAR_A[16]), bs * 100, cov_b, st_b, dbs=(16, 20, 25))
    Av = 2 * BAR_A[9]; Vs_req = max(Vu_s / PHI_V - phVc_s / PHI_V, 0.0)
    s_req = Av * fys * d_s / Vs_req if Vs_req > 0 else 999.0; s_min_r = Av * fys / (3.5 * bs * 100)
    s_st = math.floor(min(s_req, s_min_r, d_s / 2, 30.0) / 2.5) * 2.5
    ldh_t = max(0.075 * fy / math.sqrt(fc) * db_top / 10, 8 * db_top / 10, 15.0); l_anc = (x_m) * 100 - cf
    if not hs0 and abs(hs - hsg) > 1e-6 and int(sp.get("_it", 0)) < 3:          # strap weight from the final depth → redo once
        return design_strap(f1, c1, c2, dict(sp, _hsg=hs, _it=int(sp.get("_it", 0)) + 1), ov1)
    S = dict(to=c2["id"], ax=ax_, sg=sg, l=l, skew=skew, cdist=cdist, edge=float(sp.get("edge", 0.0)), e=e, R1s=R1s, R1u=R1u, dRs=R1s - P1s, dRu=R1u - P1u, P1s=P1s, P1u=P1u,
             kind=kind, L1=L1, B1=B1, qu1=qu1, b=bs, h=hs, d=d_s, Mneg=Mneg, x_m=x_m, Mpos=Mpos, Vu=Vu_s, phVc=phVc_s, Vs_max=Vs_max, As_top=As_top, n_top=n_top, db_top=db_top,
             n_bot=n_bot, db_bot=db_bot, st_db=9, s_st=s_st, s_req=s_req, ldh=ldh_t, l_anc=l_anc, Ws=Ws, rho=As_top / (bs * 100 * d_s), rho_b=rho_b,
             xs=[round(float(v), 4) for v in xs], M=[round(float(v), 1) for v in Ms], V=[round(float(v), 1) for v in Vs], Lc=Lc,
             ok=Vu_s <= PHI_V * (phVc_s / PHI_V + Vs_max) and As_top / (bs * 100 * d_s) <= 0.75 * rho_b and l_anc >= ldh_t - 1e-6 and skew <= 0.30)
    off = (sg * e, 0.0) if ax_ == "x" else (0.0, sg * e)
    return fd, S, off

STRAPS = []; STRAP_DR = {}
for f in FOOT:
    sp_ = (FTG_EDIT.get(f["id"]) or {}).get("strap")
    if not sp_ or not sp_.get("to"): continue
    c1_ = [c for c in COLUMNS if c["id"] == f["id"]][0]; c2_ = [c for c in COLUMNS if c["id"] == sp_["to"]]
    if not c2_: EDIT_LOG.append("ฐานคานเชื่อม %s: ไม่พบเสา %s" % (f["id"], sp_["to"])); continue
    fd_, S_, off_ = design_strap(f, c1_, c2_[0], sp_, FTG_EDIT.get(f["id"]))
    f["_strap"] = (fd_, S_, off_)
    d0 = STRAP_DR.setdefault(sp_["to"], [0.0, 0.0]); d0[0] += S_["dRs"]; d0[1] += S_["dRu"]
    EDIT_LOG.append("ฐานคานเชื่อม %s → %s: e = %.2f ม., R1 = %.0f กก. (ΔR = %.0f ลดที่ %s), คาน %dx%d ซม." % (f["id"], sp_["to"], S_["e"], S_["R1s"], S_["dRs"], sp_["to"], S_["b"] * 100, S_["h"] * 100))
for f in FOOT:
    cc = [c for c in COLUMNS if c["id"] == f["id"]][0]
    ov = FTG_EDIT.get(f["id"])
    if f["id"] in STRAP_DR:                          # interior footing of a strap: relieved by ΔR = R1 − P1
        f["Ps0"], f["Pu0"] = f["Ps"], f["Pu"]; f["Ps"] = max(f["Ps"] - STRAP_DR[f["id"]][0], 0.0); f["Pu"] = max(f["Pu"] - STRAP_DR[f["id"]][1], 0.0); f["strap_in"] = STRAP_DR[f["id"]]
    if f.get("_strap"):
        fd_, S_, off_ = f.pop("_strap"); f.update(fd_); f["strap"] = S_; f["off"] = off_; f["edited"] = True; STRAPS.append(dict(S_, frm=f["id"])); continue
    _mbx, _mby = cc.get("Mbx", 0.5 * cc.get("Mpx", 0.0)), cc.get("Mby", 0.5 * cc.get("Mpy", 0.0)); _ks = f["Ps"] / f["Pu"] if f["Pu"] > 0 else 1.0
    _lat = ftg_lat_cases(f["id"], f["PD"], f["PL"], abs(_mbx) * _ks, abs(_mby) * _ks) if f["id"] not in STRAP_DR else []
    f.update(design_footing(f["Ps"], f["Pu"], bc=cc["psec"]["b"] / 100.0, hc=cc["psec"]["h"] / 100.0, ov=ov, Mx=_mbx, My=_mby, lat=_lat))   # footing-top moment: 3D frame base, or ½ pedestal top (carry-over)
    f["edited"] = bool(ov)
    if ov: EDIT_LOG.append("ฐานราก %s: %s %s %.2fx%.2fx%.2f ม. (%s)" % (f["id"], "ฐานแผ่" if f["kind"] == "spread" else "ฐานเข็ม", ("" if f["kind"] == "spread" else "%d ต้น" % f["npile"]), f["B"], f["L"], f["t"], "ปรับอัตโนมัติตามมาตรฐาน" if ov.get("auto") else "กำหนดขนาดเอง"))
def ftg_detail(f, c, ov=None):
    """standard footing detailing (ACI 318-19 / วสท. 011008 practice) — reported and quantified, does not change the footing size :
    dowels  : As ≥ 0.005·Ag of the pedestal and ≥ 4 bars (ACI 16.3.4.1) ; compression development ldc = max(0.075·fy/√fc', 0.0043·fy)·db (ACI 25.4.9.2, ksc),
              × (As,req / As,prov) (25.4.10) ≥ 20 cm, must fit h − cover − pile embed − 2·db,mat − db,dowel ; 90° hook 0.30 m on the mat (support only)
    bottom  : every bar ends in a 90° hook 12db ; hooked development ldh = max(0.075·fy/√fc'·db, 8db, 15 cm) ≤ length from the pedestal face to the bar end
    pile cap: depth above the bottom bars d ≥ 30 cm (ACI 13.4.2.1) ; top mat both ways As ≥ 0.0009·b·h (half the shrinkage steel), s ≤ 30 cm ;
              side (around) bars RB9 (t ≤ 0.60 m) / DB12, one ring per ≤ 30 cm of side height, lap 40db
    spread  : top mat only where the service pressure has uplift (q,min < 0)
    ov (page dialog, = EDITS["ftg"][col]): top / ring = "auto" | "on" | "off", tdb (top bar), rdb (ring bar 9 | 12), bk = "auto" (closed loops #) | "basket" | "off" (mats), bkts (basket tie spacing, m)
    Rev.1 practice (Thai pile-cap details): mat bars end in a 90° leg bent up to H − 15 cm (≥ 12db) ; pile caps: DB12 ring at the top (one per ≤ 30 cm of side height),
    no top mat unless asked / uplift ; single pile: closed loops both ways (n-DBd#) + DB12 ring at the bottom round the pile head ; pile spacing ≥ 3D and centre to edge ≥ D are checked"""
    ov = ov or {}; o_ring, o_bk = ov.get("ring", "auto"), ov.get("bk", "auto")
    o_top = ov.get("top") or (("on" if PAR.get("ftg_top") == "on" else "auto") if (f.get("kind", "pile") == "pile" and f.get("npile", 1) > 1) else "auto")   # par.ftg_top: crack-control top mesh for all pile caps F2–F8
    if o_top == "off": o_top = "auto"                 # "off" never removes top steel the calculation needs
    cf = MAT["cover_ftg"]; db = f.get("db", 12); t = f["t"] * 100; ps = c["psec"]; bc, hc, dbd, npd = ps["b"], ps["h"], ps["db"], ps["n"]; sfc = math.sqrt(fc)
    pile = f.get("kind", "pile") == "pile"; emb = f.get("emb", 0.0) if pile else 0.0
    Ag = bc * hc; As_dw = npd * BAR_A[dbd]; As_req = 0.005 * Ag
    ldc0 = max(0.075 * fy / sfc, 0.0043 * fy) * dbd / 10; ldc = max(ldc0 * min(1.0, As_req / As_dw), 20.0)
    avail = t - cf - emb - 2 * db / 10 - dbd / 10
    ldh0 = 0.075 * fy / sfc * db / 10
    lax = (f["B"] * 100 - bc) / 2 - cf; lay = (f.get("L", f["B"]) * 100 - hc) / 2 - cf
    rx = min(1.0, As_req_fy(f.get("Mux", 0.0), f.get("Le", f.get("L", f["B"])) * 100, f["d"], fy) / (f["n"] * BAR_A[db]))           # ACI 25.4.10.1: × As,req/As,prov
    ry = min(1.0, As_req_fy(f.get("Muy", 0.0), f.get("Be", f["B"]) * 100, f["d"], fy) / (f.get("ny", f["n"]) * BAR_A[db]))
    ldhx = max(ldh0 * rx, 8 * db / 10, 15.0); ldhy = max(ldh0 * ry, 8 * db / 10, 15.0)
    la, ldh = min((lax, ldhx), (lay, ldhy), key=lambda p_: p_[0] - p_[1])
    ks = f["Ps"] / f["Pu"] if f["Pu"] > 0 else 1.0; B_, L_ = f["B"], f.get("L", f["B"])
    qmin = f["Ps"] / (B_ * L_) - 6 * f.get("Mbx", 0) * ks / (L_ * B_ * B_) - 6 * f.get("Mby", 0) * ks / (B_ * L_ * L_)
    hk = max(12 * db / 10, t - 15.0)                     # bent-up leg of every mat bar (cm)
    pl_ = f.get("piles") or []; Dp = f.get("pD", 0.30) * 100
    smin = min([math.hypot(a[0] - b[0], a[1] - b[1]) * 100 for i_, a in enumerate(pl_) for b in pl_[i_ + 1:]] or [0.0])
    emin = min([min(B_ / 2 - abs(x), L_ / 2 - abs(y)) * 100 for x, y in pl_] or [0.0])
    D = dict(dw_n=npd, dw_db=dbd, dw_As=As_dw, dw_Asmin=As_req, dw_ok=As_dw >= As_req and npd >= 4, ldc0=ldc0, ldc=ldc, ldc_av=avail, ldc_ok=avail >= ldc - 1e-6,
             hook=hk, smin=smin, s_ok=(smin >= 3 * Dp - 0.5) if len(pl_) > 1 else True, emin=emin, e_ok=(emin >= Dp - 0.5) if pile else True, Dp=Dp, ldh0=ldh0, ldh=ldh, la=la, lax=lax, lay=lay, ldhx=ldhx, ldhy=ldhy, ldh_ok=lax >= ldhx - 1e-6 and lay >= ldhy - 1e-6, qmin=qmin, dmin_ok=(f["d"] >= 30.0) if pile else True, top=None, ring=None, basket=None, loop=None)
    # top mat — "on": crack-control mesh (0.0009·b·h each way, s ≤ 30 cm) ; "auto"/"off": none, unless the calculation needs top steel (always added):
    #   spread: service pressure with uplift (q,min < 0) ; pile cap (≥ 2 piles): a pile in tension under factored load (Ru,min < 0) → hogging M = T × lever to the pedestal face
    D["Ru_min"] = None; Mtx = Mty = 0.0
    if pile and len(pl_) > 1:
        sx2 = sum(x * x for x, y in pl_); sy2 = sum(y * y for x, y in pl_); Ru0 = (f["Pu"] + KD * f.get("Wcap", 0.0)) / len(pl_)
        Rmin = Ru0 - (abs(f.get("Mbx", 0.0)) * max(abs(x) for x, y in pl_) / sx2 if sx2 > 1e-9 else 0.0) - (abs(f.get("Mby", 0.0)) * max(abs(y) for x, y in pl_) / sy2 if sy2 > 1e-9 else 0.0)
        D["Ru_min"] = Rmin
        if Rmin < 0:
            T_ = -Rmin; Mtx = T_ * max(max(abs(x) for x, y in pl_) - bc / 200.0, 0.0); Mty = T_ * max(max(abs(y) for x, y in pl_) - hc / 200.0, 0.0)
    need_top = (qmin < 0 and not pile) or (Mtx > 0 or Mty > 0)
    D["top_req"] = need_top
    if (o_top == "on") or need_top:          # pile caps: base moments go to the pile group, top steel only for tension piles (or on request)
        Bw, Lw = f.get("Be", B_), f.get("Le", L_); dbt = int(ov.get("tdb") or (12 if db <= 12 else db))
        dtop = t - cf - dbt / 10.0
        Ax = max(0.0009 * Lw * 100 * t, As_req_fy(Mtx, Lw * 100, dtop, fy) if Mtx > 0 else 0.0); Ay = max(0.0009 * Bw * 100 * t, As_req_fy(Mty, Bw * 100, dtop, fy) if Mty > 0 else 0.0)
        ntx = max(3, math.ceil(Ax / BAR_A[dbt] - 1e-9), math.ceil((Lw * 100 - 2 * cf) / 30.0 - 1e-9) + 1)
        nty = max(3, math.ceil(Ay / BAR_A[dbt] - 1e-9), math.ceil((Bw * 100 - 2 * cf) / 30.0 - 1e-9) + 1)
        D["top"] = dict(db=dbt, nx=ntx, ny=nty, sx=math.floor((Lw * 100 - 2 * cf) / (ntx - 1) / 0.5) * 0.5, sy=math.floor((Bw * 100 - 2 * cf) / (nty - 1) / 0.5) * 0.5,
                        why=("เข็มรับแรงดึง Ru,min = %.0f กก. → M− %.0f / %.0f กก.-ม." % (D["Ru_min"], Mtx, Mty)) if (Mtx > 0 or Mty > 0) else
                            ("แรงดันดินมีค่าลบ (q,min = %.0f กก./ตร.ม.)" % qmin) if (qmin < 0 and not pile) else "ตะแกรงกันร้าว (กำหนดในหน้าโมเดล)", req=need_top, Ax=Ax, Ay=Ay)
    if (o_ring == "on") or (o_ring == "auto" and pile):
        hin = t - cf - emb - cf - 2 * db / 10
        nr = max(1, math.ceil(hin / 30.0 - 1e-9) - 1); dbr = int(ov.get("rdb") or 12)
        D["ring"] = dict(n=nr, db=dbr, L=f.get("per", 2 * (B_ + L_)) - 8 * cf / 100 + 40 * dbr / 1000, pos="bottom" if (f.get("npile", 1) == 1 and o_bk == "auto") else "top")
    if pile and f.get("npile", 1) == 1 and o_bk == "auto":
        # single pile (Rev.1 standard): closed rectangular loops both ways n-DBd# (count = the mat it replaces, As ≥ 0.0018bt), from the bars' level over the pile head to the top cover,
        # closed with 2 × 12db ; DB12 ring(s) at the bottom round the pile head (set above)
        bw_, lw_ = B_ * 100 - 2 * cf, L_ * 100 - 2 * cf; hl = t - 2 * cf - emb
        D["loop"] = dict(db=db, nx=f["n"], ny=f.get("ny", f["n"]), Lx=(2 * bw_ + 2 * hl + 2 * 12 * db / 10) / 100, Ly=(2 * lw_ + 2 * hl + 2 * 12 * db / 10) / 100, h=hl)
    if pile and f.get("npile", 1) == 1 and o_bk == "basket":
        # single-pile cap: inverted basket (ตะกร้อครอบ / ตะกร้อคว่ำ) set over the pile head instead of mats —
        # vertical bars as inverted U (across the top face, legs down every face to the bottom cover, 90° hook 12db inward),
        # two orthogonal U sets (count = the mat it replaces) ; ties 2 sets (outer rectangle + diamond through the mid-face legs) RB9 @0.10
        bw_, lw_ = B_ * 100 - 2 * cf, L_ * 100 - 2 * cf; hv = t - 2 * cf; dbb = max(db, 12)
        # two orthogonal sets of inverted U-bars : as many per direction as the mat it replaces (As ≥ 0.0018·b·t, s ≤ min(3t, 45 cm)), never fewer than one leg per 0.30 m of face
        nUx = int(ov["nx"]) if ov.get("nx") else max(f["n"], math.ceil(lw_ / 30.0 - 1e-9) + 1); nUy = int(ov["ny"]) if ov.get("ny") else max(f.get("ny", f["n"]), math.ceil(bw_ / 30.0 - 1e-9) + 1)     # counts set on the page are used as given
        mx_, my_ = nUy, nUx; nlegs = 2 * (nUx + nUy)
        LUx = (bw_ + 2 * hv + 2 * 12 * dbb / 10) / 100; LUy = (lw_ + 2 * hv + 2 * 12 * dbb / 10) / 100
        tsb = float(ov.get("bkts") or 0.10); nt = math.floor(hv / (tsb * 100) + 1e-9) + 1
        Lt1 = (2 * (bw_ + lw_) + 2 * 7.5) / 100; Lt2 = (2 * math.sqrt(bw_ ** 2 + lw_ ** 2) + 2 * 7.5) / 100
        D["basket"] = dict(db=dbb, nlegs=nlegs, mx=mx_, my=my_, nUx=nUx, nUy=nUy, LUx=LUx, LUy=LUy, hook=12 * dbb / 10, td=9, ts=tsb, nt=nt, Lt1=Lt1, Lt2=Lt2)
        D["top"] = None; D["ring"] = None; D["ldh_ok"] = True
    if pile and f.get("npile", 1) == 3 and ov.get("lay3", "tri") != "xy" and f.get("outline"):     # 3-pile cap: bars in 3 families ⟂ the long sides (F3 chart detail)
        AsF = max(f.get("Asx", 0.0), f.get("Asy", 0.0))        # each fan carries the larger direction's As
        o_ = f["outline"]; ls_ = sorted(math.hypot(o_[(i + 1) % len(o_)][0] - o_[i][0], o_[(i + 1) % len(o_)][1] - o_[i][1]) for i in range(len(o_)))[0]       # chamfer (shortest side)
        clr_of = lambda n_, d_: ((ls_ * 100 - 2 * cf) / (n_ - 1) - d_ / 10.0) if n_ > 1 else 99.0
        if ov.get("nb"): dbf_ = db; nb_ = int(ov["nb"])
        else:                                    # auto: fewest bars of the mat size or larger that keep clear spacing ≥ max(db, 2.5 cm) where the fan is tightest (the chamfer)
            for dbf_ in [x for x in (12, 16, 20, 25) if x >= db] or [db]:
                nb_ = max(3, math.ceil(AsF / BAR_A[dbf_] - 1e-9))
                if clr_of(nb_, dbf_) >= max(dbf_ / 10.0, 2.5) - 1e-6: break
        fams = tri_bars(f["outline"], f.get("piles") or [], nb_, cf); clr = clr_of(nb_, dbf_); db_t = dbf_
        D["tri"] = dict(db=db_t, nb=nb_, user=bool(ov.get("nb")), fams=fams, n=sum(q["n"] for q in fams), L=sum(q["L"] for q in fams), As=nb_ * BAR_A[db_t], As_req=AsF, clr=clr,
                        As_ok=nb_ * BAR_A[db_t] >= AsF - 1e-6, clr_ok=clr >= max(db_t / 10.0, 2.5) - 1e-6)
    D["ok"] = D["dw_ok"] and D["ldc_ok"] and D["ldh_ok"] and D["dmin_ok"] and D["s_ok"] and D["e_ok"] and (D["tri"]["As_ok"] and D["tri"]["clr_ok"] if D.get("tri") else True)
    return D
for f in FOOT:
    f["det"] = ftg_detail(f, [c for c in COLUMNS if c["id"] == f["id"]][0], FTG_EDIT.get(f["id"]))
fkey = lambda f: (f["kind"], f["npile"], f["B"], f["L"], f["t"], f["n"], f["ny"], f["db"], f.get("pile", ""), f.get("pL", 0), bool(f.get("strap")),
                  json.dumps([f["det"].get("basket") and (f["det"]["basket"]["nUx"], f["det"]["basket"]["ts"]), f["det"].get("top") and (f["det"]["top"]["db"], f["det"]["top"]["nx"]),
                              f["det"].get("ring") and (f["det"]["ring"]["n"], f["det"]["ring"]["db"]), f["det"].get("tri") and (f["det"]["tri"]["nb"], f["det"]["tri"]["db"])]))           # detailing variants (page overrides) get their own type
sizes = sorted(set(fkey(f) for f in FOOT), key=lambda k: (k[0] != "pile", k[1], k[2] * k[3], k[4]))
FTYPE_KEY = {}
_has_pile = any(k[0] == "pile" for k in sizes)
for np_ in range(1, NPILE_MAX + 1):                      # pile caps named by pile count as in the F1–F8 chart ; variants of one count get a, b, …
    ks = [k for k in sizes if k[0] == "pile" and k[1] == np_]
    for j, k in enumerate(ks): FTYPE_KEY["F%d%s" % (np_, "" if len(ks) == 1 else "abcdefgh"[j])] = k
for i, k in enumerate([k for k in sizes if k[0] == "spread"]): FTYPE_KEY[("FS%d" if _has_pile else "F%d") % (i + 1)] = k
FTYPES = {k: (v[2], v[4], v[5]) for k, v in FTYPE_KEY.items()}        # (B, t, n) kept for older consumers
for f in FOOT:
    for k, v in FTYPE_KEY.items():
        if fkey(f) == v: f["type"] = k

# ---------------------------------------------------------------- SLAB DESIGN
# ACI 318-63 / วสท. method 2 two-way slab coefficients C (M = C·wu·S²): case = 1 + number of discontinuous edges ;
# short span (m = S/L = 1.0 … 0.5): (negative at continuous edge, negative at discontinuous edge, positive) ; long span: one value set for all m
M2_M = [1.0, 0.9, 0.8, 0.7, 0.6, 0.5]
M2_TAB = {1: dict(nc=[.033, .040, .048, .055, .063, .083], nd=None, p=[.025, .030, .036, .041, .047, .062], L=(.033, None, .025)),
          2: dict(nc=[.041, .048, .055, .062, .069, .085], nd=[.021, .024, .027, .031, .035, .042], p=[.031, .036, .041, .047, .052, .064], L=(.041, .021, .031)),
          3: dict(nc=[.049, .057, .064, .071, .078, .090], nd=[.025, .028, .032, .036, .039, .045], p=[.037, .043, .048, .054, .059, .068], L=(.049, .025, .037)),
          4: dict(nc=[.058, .066, .074, .082, .090, .098], nd=[.029, .033, .037, .041, .045, .049], p=[.044, .050, .056, .062, .068, .074], L=(.058, .029, .044)),
          5: dict(nc=None, nd=[.033, .038, .043, .047, .053, .055], p=[.050, .057, .064, .072, .080, .083], L=(None, .033, .050))}
def m2_interp(m, ys): return float(np.interp(m, M2_M[::-1], ys[::-1]))
def slab_edges(z, slabs):
    """continuity of the 4 edges (x0, x1, y0, y1) of a cast two-way panel: True when another cast two-way panel lies on the other side over ≥ 50 % of the edge"""
    out = {}
    for side in ("x0", "x1", "y0", "y1"):
        ax = side[0]; o = "y" if ax == "x" else "x"; v = z[ax][0 if side[1] == "0" else 1]; L = z[o][1] - z[o][0]; ov = 0.0
        for w in slabs:
            if w is z or w["kind"] != "twoway": continue
            if abs(w[ax][1 if side[1] == "0" else 0] - v) < 0.02: ov += max(0.0, min(w[o][1], z[o][1]) - max(w[o][0], z[o][0]))
        out[side] = ov >= 0.5 * L - 1e-9
    return out
def slab_coefs(z, slabs):
    """method-2 coefficients of one panel: short-span edges (negative), mid (positive) ; long-span edges, mid ; case number"""
    Sx = z["x"][1] - z["x"][0]; Sy = z["y"][1] - z["y"][0]; S, Lg = min(Sx, Sy), max(Sx, Sy); m = S / Lg
    e = slab_edges(z, slabs); sh = ("x0", "x1") if Sx <= Sy else ("y0", "y1"); lo = ("y0", "y1") if Sx <= Sy else ("x0", "x1")
    nd = sum(1 for k in e if not e[k]); case = 1 + nd
    if m < 0.5:
        return dict(m=m, S=S, Lg=Lg, case=case, kind="one-way", edges=e, Cs=[(1 / 24.0) for _ in sh], Cp=1 / 8.0, Cl=[0.0, 0.0], Cpl=0.0, sh=sh, lo=lo)
    T = M2_TAB[case]; cs = [m2_interp(m, T["nc"]) if e[k] else m2_interp(m, T["nd"]) for k in sh]; cl = [T["L"][0] if e[k] else T["L"][1] for k in lo]
    return dict(m=m, S=S, Lg=Lg, case=case, kind="two-way", edges=e, Cs=cs, Cp=m2_interp(m, T["p"]), Cl=cl, Cpl=T["L"][2], sh=sh, lo=lo)
def slab_design():
    out = {}
    LOAD = dict(globals()["LOAD"])          # slabs repeated on the upper floors: designed for the largest LL / SDL of any floor (6C overrides)
    LOAD["LL"] = max([LOAD["LL"]] + [v_["LL"] for v_ in FVAR.values() if v_["LL"] is not None]); LOAD["SDL"] = max([LOAD["SDL"]] + [v_["SDL"] for v_ in FVAR.values() if v_["SDL"] is not None])
    wu = fu(SLAB_DL + LOAD["SDL"], LOAD["LL"]); wu_s1 = fu(SLAB_SEC["S1"]["t"] * 2400 + LOAD["SDL"], LOAD["LL"])
    S1s = SLAB_SEC["S1"]; t = S1s["t"] * 100; d = t - MAT["cover_slab"] - 0.45; sp_ = S1s["s"] * 100
    As_prov = BAR_A[9] * 100 / sp_
    a_ = As_prov * fys / (0.85 * fc * 100); phiMn_prov = PHI_B * As_prov * fys * (d - a_ / 2) / 100.0
    Asmin = 0.0025 * 100 * t
    panels = []
    for z in SLABS:
        if z["kind"] != "twoway" and z["id"] not in UPPER_GS: continue          # + slabs on grade, suspended on floors 2..N
        if z.get("pool"): continue                                              # pool base: designed by pool.py
        k_ = slab_coefs(z, SLABS); S, Lg, m = k_["S"], k_["Lg"], k_["m"]
        sv = slab_serv(S, Lg, t, k_["kind"], [k_["edges"][e_] for e_ in k_["sh"]], k_["Cp"], k_["Cs"], fys, sp_, 9, S1s["t"] * 2400 + LOAD["SDL"], LOAD["LL"], MAT["cover_slab"])
        tmin = sv["hmin"]
        q = wu_s1 * S * S; Mps, Mns, Mpl, Mnl = k_["Cp"] * q, max(k_["Cs"]) * q, k_["Cpl"] * q, max(k_["Cl"]) * q
        _sf = SLAB_FEM.get(z["id"]) if FEM_ON else None
        if _sf: Mps, Mns, Mpl, Mnl = (max(0.0, float(_sf[k2_])) for k2_ in ("Mps", "Mns", "Mpl", "Mnl"))          # plate FEM (Wood–Armer)
        panels.append(dict(id=z["id"], room=z["room"], Sx=z["x"][1] - z["x"][0], Sy=z["y"][1] - z["y"][0], S=S, Lg=Lg, m=m, kind=k_["kind"], case=k_["case"], edges=k_["edges"],
                           Cp=k_["Cp"], Cn=max(k_["Cs"]), Cpl=k_["Cpl"], Cnl=max(k_["Cl"]), Cs=k_["Cs"], Cl=k_["Cl"],
                           Mps=Mps, Mns=Mns, Mpl=Mpl, Mnl=Mnl, tmin=tmin, serv=sv, ok=max(Mps, Mns, Mpl, Mnl) <= phiMn_prov and sv["ok"], fem=bool(_sf),
                           **({"fem_w": _sf.get("w"), "fem_edges": _sf.get("edges")} if _sf else {})))
    out["S1"] = None                                   # no cast-in-place two-way slab in the model (e.g. option 2 import before the wet rooms are marked)
    if panels:
      g = max(panels, key=lambda p: max(p["Mps"], p["Mns"]))
      env = {k: max(p_[k] for p_ in panels) for k in ("Mps", "Mns", "Mpl", "Mnl")}
      rows = []
      for nm, M in (("ด้านสั้น +M", env["Mps"]), ("ด้านสั้น -M", env["Mns"]), ("ด้านยาว +M", env["Mpl"]), ("ด้านยาว -M", env["Mnl"])):
          As = As_req_fy(M, 100, d, fys); Ad = max(As, Asmin)
          s_ = min(math.floor(BAR_A[9] * 100 / Ad / 2.5) * 2.5, 3 * t, 30)
          rows.append((nm, M, As, Ad, 9, s_))
      vu = wu_s1 * g["S"] / 2; phiVc = PHI_V * vc1(d, As_prov / (100 * d)) * math.sqrt(fc) * 100 * d
      out["S1"] = dict(g, wu=wu_s1, t=t, d=d, s=S1s["s"], Asmin=Asmin, rows=rows, Vu=vu, phiVc=phiVc, As_prov=As_prov, phiMn_prov=phiMn_prov,
                       panels=panels, gov=g["id"], rebar=slab_rebar_txt("S1"), env=env)
    rows = []
    for z in SLABS:
        if z["kind"] != "plank": continue
        Ls = (z["x"][1] - z["x"][0]) if z["span"] == "x" else (z["y"][1] - z["y"][0])
        Lw = (z["y"][1] - z["y"][0]) if z["span"] == "x" else (z["x"][1] - z["x"][0])
        Mu = wu * Ls ** 2 / 8; Ms = (SLAB_DL + LOAD["SDL"] + LOAD["LL"]) * Ls ** 2 / 8
        rows.append(dict(id=z["id"], room=z["room"], Ls=Ls, Lw=Lw, area=Ls * Lw, Mu=Mu, Ms=Ms,
                         wsup=LOAD["SDL"] + LOAD["LL"] + 0.05 * 2400))
    Astemp = 0.0018 * 4000 / 5000 * 100 * 5.0
    out["PS"] = dict(rows=rows, wu=wu, Astemp=Astemp, mesh="Wire mesh Ø4 มม. @0.15x0.15 ม. (fy ≥ 5,000 ksc)",
                     mesh_As=0.1257 * 100 / 15, Lmax=max([r["Ls"] for r in rows] or [0.0]),
                     wsup=LOAD["SDL"] + LOAD["LL"] + 0.05 * 2400)
    out["GS"] = None
    return out
SLAB_RES = slab_design()
# S1 bars not set on the page: closer RB9 spacing until φMn covers the governing panel moments (≥ 10 cm ; thickness / service stay as they are)
if SLAB_RES.get("S1") and not SLAB_RES["S1"].get("ok", True) and "s" not in ((EDITS.get("slab") or {}).get("S1") or {}):
    _s0 = SLAB_SEC["S1"]["s"]; _sr = min(r_[5] for r_ in SLAB_RES["S1"]["rows"]) / 100.0
    if 0.10 - 1e-9 <= _sr < _s0 - 1e-9:
        SLAB_SEC["S1"]["s"] = round(_sr, 3); SLAB_RES = slab_design()
        ADD_LOG.append("พื้น S1: ระยะเหล็ก RB9 @%.3f → @%.3f ม. ให้รับโมเมนต์แผง %s (อัตโนมัติ)" % (_s0, SLAB_SEC["S1"]["s"], SLAB_RES["S1"]["gov"]))

def cs_design(c):
    """cantilever slab strip 1.00 m: top main bars (RB9 fys or DB12 fy) ; Mu = wu·Lc²/2 + Pu·Lc at the beam face"""
    t = c["t"] * 100; db = c["db"]; fyb = fys if db == 9 else fy; Lc = c["Lc"]
    wu = fu(c["qD"], c["qL"]); Pu = KD * c["Ptip"]
    Mu = wu * Lc ** 2 / 2 + Pu * Lc; Vu = wu * Lc + Pu          # corner panel: governing direction (Lc = max(Lc1, Lc2)), same top bars both ways
    d = t - MAT["cover_slab"] - db / 20.0
    As = As_req_fy(Mu, 100, d, fyb); Asmin = (0.0025 if db == 9 else 0.0018) * 100 * t
    Ause = BAR_A[db] * 100 / (c["s"] * 100); smax = min(3 * t, 30.0) / 100
    s_req = min(math.floor(BAR_A[db] * 100 / max(As, Asmin) / 2.5) * 2.5 / 100, smax)
    phiVc = PHI_V * vc1(d, Ause / (100 * d)) * math.sqrt(fc) * 100 * d
    tmin = Lc * 100 / 10 * (0.4 + fyb / 7000.0)
    Ec = MAT["Ec"]; Ie = 0.5 * 100 * t ** 3 / 12; qs = (c["qD"] + c["qL"]) / 100.0; Lcm = (math.hypot(c["Lc1"], c["Lc2"]) if c.get("kind") == "corner" else Lc) * 100
    defl = (qs * Lcm ** 4 / (8 * Ec * Ie) + c["Ptip"] * Lcm ** 3 / (3 * Ec * Ie)) * 10        # mm
    dlim = 2 * Lcm * 10 / 240
    temp = 0.0025 * 100 * t; sd_ = min(math.floor(BAR_A[9] * 100 / temp / 2.5) * 2.5 / 100, smax)
    anch = (Lc + c["bw"] + max(Lc, 0.60)) if c["mode"] == "balanced" else (Lc + c["bw"] - MAT["cover"] / 100 + 12 * db / 1000)
    if c.get("kind") == "corner": anch = Lc + 0.60
    chk = [("Mu %s ≤ φMn: As ใช้ %.2f ≥ As ต้องการ %.2f ตร.ซม./ม." % ("{:,.0f}".format(Mu), Ause, max(As, Asmin)), Ause >= max(As, Asmin) - 1e-6),
           ("ระยะเหล็ก %.3f ≤ s,max %.3f ม." % (c["s"], smax), c["s"] <= smax + 1e-9),
           ("แรงเฉือน Vu %s ≤ φVc %s กก./ม." % ("{:,.0f}".format(Vu), "{:,.0f}".format(phiVc)), Vu <= phiVc),
           ("ความหนา %.0f ≥ t,min L/10·(0.4+fy/7000) = %.1f ซม." % (t, tmin), t >= tmin - 1e-6),
           ("การแอ่นตัวปลาย %.2f ≤ 2L/240 = %.1f มม. (Ie = 0.5Ig)" % (defl, dlim), defl <= dlim)]
    inner = None
    if c.get("kind") == "corner":
        chk.append(("แผ่นมุม: เหล็กบนทั้งสองทิศ %s@%.2f ต่อเข้าพื้นยื่นข้างเคียง ≥ 0.60 ม. + เหล็กบนแนวทแยงที่มุม ; น้ำหนักลงปลายคาน %s / %s ข้างละครึ่ง ; แรงบิดเข้าเสามุม" % (
            ("RB%d" if db == 9 else "DB%d") % db, c["s"], c["line"], c["l2"]), True))
    elif c["mode"] == "balanced":                     # needs a cast-in-place slab on the other side of the beam over the same length
        l = LN[c["line"]]; fx = l["fixed"]; cov = 0.0
        for z in SLABS:
            if z["kind"] != "twoway": continue
            if l["orient"] == "x": edge_ok = abs((z["y"][0] if c["side"] < 0 else z["y"][1]) - fx) < 0.02; lo, hi = z["x"]
            else: edge_ok = abs((z["x"][0] if c["side"] < 0 else z["x"][1]) - fx) < 0.02; lo, hi = z["y"]
            if edge_ok: cov += max(0.0, min(hi, c["b"]) - max(lo, c["a"])); inner = z["id"] if edge_ok and min(hi, c["b"]) > max(lo, c["a"]) else inner
        okin = cov >= 0.9 * (c["b"] - c["a"])
        chk.append(("แบบ (ก): มีพื้นหล่อในที่ด้านในต่อเนื่องรับโมเมนต์ %s (ครอบคลุม %.0f%% ของความยาว)" % (inner or "-", 100 * cov / (c["b"] - c["a"])), okin))
        chk.append(("เหล็กบนพื้นยื่นยื่นเข้าพื้นด้านใน ≥ max(Lc, 0.60) = %.2f ม." % max(Lc, 0.60), True))
    else:
        chk.append(("แบบ (ข): ยึดเหล็กบนเข้าคาน ปลายงอฉาก 12db ; โมเมนต์ที่โคนเป็นแรงบิดในคาน %s (ตรวจในรายการคาน)" % c["line"], True))
    return dict(wu=wu, Pu=Pu, Mu=Mu, Vu=Vu, d=d, As=As, Asmin=Asmin, Ause=Ause, smax=smax, s_req=s_req, phiVc=phiVc, tmin=tmin, defl=defl, dlim=dlim,
                s_dist=sd_, anch=anch, inner=inner, checks=chk, ok=all(o for _t, o in chk), fyb=fyb)
for c in CSLABS: c.update(cs_design(c))

def curve_design(cv):
    """curved beam: Mu± / Vu / Tu = wu × unit-load results (one member, one load pattern) ; flexure, shear + torsion (ACI), deflection L/240 ;
    the segment slab as a one-way strip spanning x (chord beam → arc beam), simply supported"""
    r = cv["r"]; b, h = cv["b"], cv["h"]; wu = fu(cv["wD"], cv["wL"]); d = h - MAT["cover"] - 0.6 - 0.6
    Mp, Mn, Vu, Tu = wu * r["Mpos"], -wu * r["Mneg"], wu * r["Vmax"], wu * r["Tmax"]
    tor = torsion_design(Tu, Vu, b, h, d)
    Alt = tor_split(tor["Al"], tor.get("side_needed", False)) if tor["need"] else (0.0, 0.0, 0.0)
    Asp, _ = As_req(Mp, b, d); Asn, _ = As_req(Mn, b, d)
    bot = pick_bars(Asp + Alt[1], b, d); top = pick_bars(Asn + Alt[0], b, d)
    nside = 0
    if Alt[2] > 0: nside = max(1, math.ceil(Alt[2] / 2 / BAR_A[12]))
    st = stirrup(Vu, b, d, r["Larc"]); s_ = st["s"]
    if tor["need"]: s_ = min(s_, max(7.5, math.floor(min(tor["s_req"], tor["smax"]) / 2.5) * 2.5))
    sd = 9 if tor["need"] else 6
    if tor["need"]: tor = torsion_design(Tu, Vu, b, h, d, sd, s_)
    defl = (cv["wD"] + cv["wL"]) * r["wmax"] * 1000; dlim = r["Larc"] * 1000 / 240
    chk = [("Mu+ %s ≤ φMn %s กก.-ม. (ล่าง %d-DB%d)" % ("{:,.0f}".format(Mp), "{:,.0f}".format(phiMn(bot[0], bot[1], b, d)), bot[0], bot[1]), phiMn(bot[0], bot[1], b, d) >= Mp - 1e-6),
           ("Mu− %s ≤ φMn %s กก.-ม. (บน %d-DB%d)" % ("{:,.0f}".format(Mn), "{:,.0f}".format(phiMn(top[0], top[1], b, d)), top[0], top[1]), phiMn(top[0], top[1], b, d) >= Mn - 1e-6),
           ("แรงเฉือน + แรงบิด: หน้าตัดพอ (ACI 22.7.7)" if tor["need"] else "Tu %s ≤ φTth %s กก.-ม. ไม่ต้องออกแบบรับแรงบิด" % ("{:,.0f}".format(Tu), "{:,.0f}".format(tor["phiTth"])), tor.get("ok_sec", True)),
           ("ปลอก RB%d@%.3f ม.%s" % (sd, s_ / 100, (" ≥ (Av+2At)/s ต้องการ" if tor["need"] else "")), tor.get("ok_s", True) if tor["need"] else True),
           ("การแอ่นตัว %.2f ≤ L/240 = %.1f มม. (Ie = 0.5Ig, ยาวตามส่วนโค้ง)" % (defl, dlim), defl <= dlim)]
    out = dict(wu=wu, d=d, Mp=Mp, Mn=Mn, Vu=Vu, Tu=Tu, tor=tor, top=top, bot=bot, nside=nside, sd=sd, s=s_, defl=defl, dlim=dlim, checks=chk)
    sl = cv["slab"]
    if sl["on"]:
        xs = cv["x"]
        if sl["kind"] == "ground":
            out["slab"] = dict(t=0.10, s=0.20, db=9, checks=[("พื้นวางบนดิน หนา 0.10 ม. RB9@0.20 ม. สองทาง (ไม่ถ่ายน้ำหนักลงคาน)", True)], ok=True)
        elif sl["kind"] == "plank":               # precast planks laid from the chord beam to the arc beam, cut to the arc ; topping 5 cm + wire mesh
            par = sl.get("dir") == "par"; Lp = cv["g"]["chord"] if par else xs
            wus = fu(sl["qD"], sl["qL"]); Mus = wus * Lp ** 2 / 8; wsup = sl["qD"] - 0.05 * 2400 + sl["qL"]
            out["slab"] = dict(t=0.10, s=0.15, db=4, wu=wus, Mu=Mus, Lmax=Lp, wsup=wsup, dir="par" if par else "perp", mesh="Wire mesh Ø4 มม. @0.15x0.15 ม.",
                               checks=[(("แผ่นพื้นสำเร็จรูปวางขนานแนวจุดรองรับ พาดจากคานโค้งถึงคานโค้ง ตัดปลายทั้งสองข้างตามส่วนโค้ง" if par else
                                         "แผ่นพื้นสำเร็จรูปวางตั้งฉากแนวจุดรองรับ พาดจากคาน %s ถึงคานโค้ง ตัดปลายตามส่วนโค้ง" % (sl["chord"][0] if sl["chord"] else "-")), par or bool(sl["chord"])),
                                       (("แผ่นยาวสุด (ที่แนวจุดรองรับ) = c = %.2f ≤ 4.00 ม." if par else "แผ่นยาวสุด (กลางส่วนโค้ง) = x = %.2f ≤ 4.00 ม.") % Lp, Lp <= 4.0 + 1e-9),
                                       ("Mu = wu·L²/8 = %s กก.-ม./ม. ; น้ำหนักบรรทุกเพิ่มที่ผู้ผลิตต้องรับรอง (ทับหน้า 5 ซม. + SDL + LL) %s กก./ตร.ม." % ("{:,.0f}".format(Mus), "{:,.0f}".format(wsup)), True),
                                       ("ทับหน้าหนา 0.05 ม. + Wire mesh Ø4 มม. @0.15 ม.", True)])
            out["slab"]["ok"] = all(o for _t, o in out["slab"]["checks"])
        else:
            t = sl["t"] * 100; wus = fu(sl["qD"], sl["qL"]); Mus = wus * xs ** 2 / 8; ds = t - MAT["cover_slab"] - 0.45
            Ass = As_req_fy(Mus, 100, ds, fys); Asmin = 0.0025 * 100 * t; smax = min(3 * t, 30.0) / 100
            s9 = min(math.floor(BAR_A[9] * 100 / max(Ass, Asmin) / 2.5) * 2.5 / 100, smax, 0.20); tmin = xs * 100 / 20 * (0.4 + fys / 7000.0)
            out["slab"] = dict(t=sl["t"], s=s9, db=9, wu=wus, Mu=Mus, As=Ass, Asmin=Asmin, tmin=tmin,
                               checks=[("Mu = wu·x²/8 = %s กก.-ม./ม. → RB9@%.3f ม. (As %.2f ≥ %.2f ตร.ซม./ม.)" % ("{:,.0f}".format(Mus), s9, BAR_A[9] * 100 / (s9 * 100), max(Ass, Asmin)), True),
                                       ("ความหนา %.0f ≥ x/20·(0.4+fy/7000) = %.1f ซม." % (t, tmin), t >= tmin - 1e-6)])
            out["slab"]["ok"] = all(o for _t, o in out["slab"]["checks"])
    out["ok"] = all(o for _t, o in chk) and (out.get("slab") or {}).get("ok", True)
    return out
for cv in CBEAMS: cv.update(des=curve_design(cv))

# ---------------------------------------------------------------- STEEL ROOF (ASD, SS400 / STKR400, Fy 2,400 ksc)
STEEL = {}
# steel design method (ตั้งค่าการออกแบบ › มาตรฐานเหล็กรูปพรรณ): ASD — service loads vs allowable stresses ;
# LRFD (AISC 360-16) — factored loads SKD·D + SKL·L vs φ·nominal strength, written as "stresses" so both methods share the checks:
#   flexure Mu/Sx ≤ φb·Fy (φb 0.90, Mn = Fy·Sx — first yield, covers non-compact cold-formed tubes) ; shear Vu/Aw ≤ φv·0.6Fy (φv 0.90) ;
#   compression Pu/A ≤ φc·Fcr (φc 0.90, AISC E3) ; tension Pu/A ≤ φt·Fy (φt 0.90) ; deflection always at service D + L
STEEL_METHOD = "LRFD" if str(PAR.get("steel_method", "ASD")).upper() == "LRFD" else "ASD"
Fy_s = MAT["steel_Fy"]; Es = MAT["steel_E"]
Cc = math.sqrt(2 * math.pi ** 2 * Es / Fy_s)
if STEEL_METHOD == "LRFD":
    Fb = 0.90 * Fy_s; Fv = 0.90 * 0.60 * Fy_s; Ft_s = 0.90 * Fy_s; SKD, SKL = 1.2, 1.6
    def Fa_allow(klr):
        Fe = math.pi ** 2 * Es / max(klr, 1e-6) ** 2
        Fcr = (0.658 ** (Fy_s / Fe)) * Fy_s if klr <= 4.71 * math.sqrt(Es / Fy_s) else 0.877 * Fe
        return 0.90 * Fcr
else:
    Fb = 0.60 * Fy_s; Fv = 0.40 * Fy_s; Ft_s = 0.60 * Fy_s; SKD, SKL = 1.0, 1.0
    def Fa_allow(klr):
        if klr <= Cc:
            fs = 5 / 3 + 3 * klr / (8 * Cc) - klr ** 3 / (8 * Cc ** 3)
            return (1 - klr ** 2 / (2 * Cc ** 2)) * Fy_s / fs
        return 12 * math.pi ** 2 * Es / (23 * klr ** 2)
KROOF = (SKD * ROOF_D + SKL * ROOF_L) / max(ROOF_D + ROOF_L, 1e-9)        # strength / service factor for combined roof loads
def secname(sec):
    if isinstance(sec, Sec):
        sp = sec.spec; ty = sp.get("type", "box"); g = lambda k, d=0: float(sp.get(k, d))
        return {"C": "C%gx%gx%gx%g" % (g("H"), g("B"), g("C", 20), g("t")), "H": "H%gx%gx%gx%g" % (g("H"), g("B"), g("t"), g("tf", g("t"))),
                "I": "I%gx%gx%gx%g" % (g("H"), g("B"), g("t"), g("tf", g("t"))), "U": "[%gx%gx%gx%g" % (g("H"), g("B"), g("t"), g("tf", g("t"))),
                "L": "L%gx%gx%g" % (g("H"), g("B"), g("t")), "pipe": "Ø%gx%g" % (g("H"), g("t"))}.get(ty, "□%gx%gx%g" % (g("H"), g("B"), g("t")))
    return "□%gx%gx%g" % (sec[1] * 10, sec[0] * 10, sec[2] * 10)

STEEL_LINES = []          # steel roof beams (rbmat edits), one entry per span — ASD: service D + pattern L, δ(D+L) ≤ L/240
for _lid in RBMAT:
    _l = LN[_lid]; _r = RES[_lid]; _x = _r["x"]; _EI0 = MAT["steel_E"] * sprops(STEEL_SEC[_l["marks"][0]])["Ix"] / 1e4
    _MD = _r["D"]["M"]; _ML = np.array([c_["M"] for c_ in _r["Lc"]])
    _Me = np.maximum(np.abs(SKD * _MD + SKL * np.clip(_ML, 0, None).sum(0)), np.abs(SKD * _MD + SKL * np.clip(_ML, None, 0).sum(0)))
    _Ve = np.zeros(len(_x))
    for _sd in ("V_l", "V_r"):
        _VD = _r["D"][_sd]; _VL = np.array([c_[_sd] for c_ in _r["Lc"]])
        _Ve = np.maximum(_Ve, np.maximum(np.abs(SKD * _VD + SKL * np.clip(_VL, 0, None).sum(0)), np.abs(SKD * _VD + SKL * np.clip(_VL, None, 0).sum(0))))
    _dv = np.abs(_r["D"]["v"] + _r["Lfull"]["v"]) / _EI0 * 1000
    _sx = [s_[1] for s_ in _l["sups"]]
    for _k in range(len(_sx) - 1):
        if "%s-%d" % (_lid, _k + 1) in DEL_SPANS: continue
        _a, _b = span_ext(_l, _k); _m = (_x >= _a - 1e-6) & (_x <= _b + 1e-6); _mk = _l["marks"][_k]; _p = sprops(STEEL_SEC[_mk])
        _M = float(_Me[_m].max()); _V = float(_Ve[_m].max()); _d = float(_dv[_m].max()); _Ls = _sx[_k + 1] - _sx[_k]
        _cant = (_k == 0 and _a < _sx[0] - 1e-6) or (_k == len(_sx) - 2 and _b > _sx[-1] + 1e-6)
        _dall = max(_Ls, 2 * max(_sx[0] - _a, _b - _sx[-1]) if _cant else 0) * 1000 / 240
        _fb = _M * 100 / _p["Sx"]; _fv = _V / _p["Aw"]
        STEEL_LINES.append(dict(level=_l["level"], line=_lid, span=_k + 1, a=_a, b=_b, mark=_mk, name=secname(STEEL_SEC[_mk]), M=_M * 100, fb=_fb, V=_V, fv=_fv, d=_d, dall=_dall, w=_p["w"],
                                ok=_fb <= Fb and _fv <= Fv and _d <= _dall))

# steel beams set on the 3D page that fail: the lightest section of the same family that passes with the same forces is SUGGESTED (not applied)
#   (self-weight change ignored — confirmed on the next Run) ; JIS hot-rolled H shapes / the cold-formed box list
H_CAT = [(100, 50, 5, 7), (125, 60, 6, 8), (150, 75, 5, 7), (175, 90, 5, 8), (198, 99, 4.5, 7), (200, 100, 5.5, 8), (248, 124, 5, 8), (250, 125, 6, 9),
         (298, 149, 5.5, 8), (300, 150, 6.5, 9), (346, 174, 6, 9), (350, 175, 7, 11), (396, 199, 7, 11), (400, 200, 8, 13), (446, 199, 8, 12), (450, 200, 9, 14)]
SUGGEST_S = {}
for _e in STEEL_LINES:
    if _e["ok"]: continue
    _s0 = STEEL_SEC[_e["mark"]]; _ty = _s0.spec.get("type", "box") if isinstance(_s0, Sec) else "box"; _p0 = sprops(_s0)
    _Ix0 = sprops(STEEL_SEC[LN[_e["line"]]["marks"][0]])["Ix"]
    _cands = ([Sec(dict(type="H", H=h, B=b, t=t, tf=tf)) for h, b, t, tf in H_CAT] if _ty in ("H", "I") else []) + \
             ([Sec(dict(type="box", B=b * 10, H=h * 10, t=t * 10)) for b, h, t in [(5.0, 10.0, 0.45), (7.5, 12.5, 0.32), (10.0, 15.0, 0.32), (10.0, 15.0, 0.45), (10.0, 20.0, 0.32),
                                                                                    (10.0, 20.0, 0.45), (15.0, 20.0, 0.45), (10.0, 20.0, 0.60), (15.0, 25.0, 0.60), (20.0, 20.0, 0.60)]] if _ty not in ("H", "I") else [])
    for _c in sorted(_cands, key=lambda q: sprops(q)["w"]):
        _q = sprops(_c)
        if _q["w"] <= _p0["w"] + 1e-9: continue
        _fb, _fv, _d = _e["M"] / _q["Sx"], _e["V"] / _q["Aw"], _e["d"] * _Ix0 / _q["Ix"]
        if _fb <= Fb and _fv <= Fv and _d <= _e["dall"]:
            SUGGEST_S["%s-%d" % (_e["line"], _e["span"])] = dict(name=secname(_c), spec=_c.spec, w=_q["w"], fb=_fb, fv=_fv, d=_d, dall=_e["dall"], old=_e["name"]); break
for _k, _g in SUGGEST_S.items():
    EDIT_LOG.append("คานเหล็ก %s %s ไม่ผ่าน — แนะนำ %s (fb %.0f ≤ %.0f, δ %.1f ≤ %.1f มม.) ; ไม่ได้เปลี่ยนค่าที่กำหนด" % (_k, _g["old"], _g["name"], _g["fb"], Fb, _g["d"], _g["dall"]))

def flex_member(key, name, sec, Lh, w_h, a_ov=0.0, slope=True, note="", wu_h=None):
    """sloped or level member, service load w_h per horizontal m (kg/m) for deflection, strength load wu_h (ASD: = w_h ; LRFD: factored);
    optional overhang a_ov (horizontal)."""
    p = sprops(sec); ws_ = w_h; w_h = ws_ if wu_h is None else wu_h
    Ls = Lh / (COS if slope else 1.0)
    xs = np.linspace(-a_ov, Lh, 400)
    R2 = w_h * ((Lh ** 2 - a_ov ** 2) / 2) / Lh; R1 = w_h * (Lh + a_ov) - R2
    M = np.where(xs < 0, -w_h * (xs + a_ov) ** 2 / 2, -w_h * (xs + a_ov) ** 2 / 2 + R1 * xs)
    Mmax = np.abs(M).max() * 100; V = max(R1, R2, w_h * a_ov)
    wn = ws_ * (COS ** 2 if slope else 1.0) / 100.0       # kg/cm normal to member per sloped length (service, deflection)
    Lcm = Ls * 100
    dl = 5 * wn * Lcm ** 4 / (384 * Es * p["Ix"]); dall = Lcm / 240
    fb = Mmax / p["Sx"]; fv = V / p["Aw"]
    STEEL[key] = dict(name=name + " " + secname(sec), sec=sec, prop=p, L=Ls, w=w_h, M=Mmax, V=V, fb=fb, Fb=Fb, fv=fv, Fv=Fv,
                      dl=dl, dall=dall, ok=fb <= Fb and fv <= Fv and dl <= dall, note=note)
    return STEEL[key]

wrD = (LOAD["roof_DL"] / COS + RAFTER_W / COS) * SP_RAFTER + PURLIN_W / COS * SP_RAFTER; wrL = LOAD["roof_LL"] * SP_RAFTER; wr = wrD + wrL
flex_member("rafter", "จันทัน (Rafter) @%.2f ม." % SP_RAFTER, SEC_RAFTER, RUN1, wr, a_ov=OV, wu_h=SKD * wrD + SKL * wrL,
            note="พาดจากคานหลังคา ค.ส.ล. (RB) ถึงอกไก่ ระยะราบ %.3f ม. + ชายคายื่น %.2f ม. ลาดเอียง %d° (ตัวหลัก A-D วิกฤต) ; แบบกำหนด @ ≤ 1.20 ม. ใช้ @1.00 ม." % (RUN1, OV, LOAD["slope_deg"]))
ps = SEC_PURLIN; pp = sprops(ps); Lp = SP_RAFTER; sp = SP_PURLIN
wslope = LOAD["roof_DL"] * sp + pp["w"] + LOAD["roof_LL"] * COS * sp
wslu = SKD * (LOAD["roof_DL"] * sp + pp["w"]) + SKL * LOAD["roof_LL"] * COS * sp           # strength load (= wslope for ASD)
wn, wt = wslope * COS, wslope * SIN
Mx, My = wslu * COS * Lp ** 2 / 8 * 100, wslu * SIN * Lp ** 2 / 8 * 100
fbp = Mx / pp["Sx"] + My / pp["Sy"]; dlp = 5 * (wn / 100) * (Lp * 100) ** 4 / (384 * Es * pp["Ix"])
STEEL["purlin"] = dict(name="แป (Purlin) @%.2f ม. " % SP_PURLIN + secname(ps), sec=ps, prop=pp, L=Lp, w=wslope, M=math.hypot(Mx, My), V=wslu * Lp / 2,
                       fb=fbp, Fb=Fb, fv=wslu * Lp / 2 / pp["Aw"], Fv=Fv, dl=dlp, dall=Lp * 100 / 240,
                       ok=fbp <= Fb and dlp <= Lp * 100 / 240, note="แปวางบนจันทันระยะ %.2f ม. ตรวจดัดสองแกน fb = Mx/Sx + My/Sy" % SP_RAFTER)
L2max = L2max_auto if ROOF_AUTO else max(y4 - YR2a, YR2b - y4)
for sec in ([SEC_RIDGE] if isinstance(SEC_RIDGE, Sec) else [SEC_RIDGE, (5.0, 10.0, 0.45), (10.0, 10.0, 0.32), (10.0, 15.0, 0.32), (10.0, 15.0, 0.45), (10.0, 20.0, 0.45)]):
    pr = sprops(sec)
    c1 = flex_member("ridge", "อกไก่ (Ridge)", sec, L1, (ROOF_D * RIDGE1 + pr["w"]) + ROOF_L * RIDGE1, slope=False, wu_h=SKD * (ROOF_D * RIDGE1 + pr["w"]) + SKL * ROOF_L * RIDGE1)
    st1 = dict(c1)
    c2 = flex_member("ridge", "อกไก่ (Ridge)", sec, L2max, (ROOF_D * RIDGE2 + pr["w"]) + ROOF_L * RIDGE2, slope=False, wu_h=SKD * (ROOF_D * RIDGE2 + pr["w"]) + SKL * ROOF_L * RIDGE2)
    if c1["ok"] and c2["ok"]: break
SEC_RIDGE = sec
STEEL["ridge"] = max((st1, c2), key=lambda c: max(c["fb"] / c["Fb"], c["dl"] / c["dall"]))
STEEL["ridge"]["note"] = "ตัวหลัก A-D: ช่วง %.2f ม. กว้างรับน้ำหนัก %.2f ม. ; ปีกโรงจอดรถ: ช่วง %.2f ม. กว้างรับ %.2f ม. (ใช้ค่าวิกฤต) ; ตะเข้สัน/ตะเข้รางใช้หน้าตัดเดียวกัน" % (L1, RIDGE1, L2max, RIDGE2)
# คานรับจันทัน (อเส) on เสาดั้ง where rafters pass high above a roof beam (roofauto plates)
SEC_PLATE = Sec(STEEL_EDIT["plate"]) if STEEL_EDIT.get("plate") else (5.0, 10.0, 0.32)
_pst = (ROOF_AUTO_RES or {}).get("stats") or {}
_Lp = max(_pst.get("plate_span", 0.0), 0.5); _Mp = _pst.get("plate_M_max", 0.0); _wp = 8 * _Mp / _Lp ** 2
for sec in ([SEC_PLATE] if isinstance(SEC_PLATE, Sec) else [SEC_PLATE, (10.0, 10.0, 0.32), (7.5, 12.5, 0.32), (10.0, 15.0, 0.32), (10.0, 15.0, 0.45), (10.0, 20.0, 0.45)]):
    cp_ = flex_member("plate", "คานรับจันทัน (อเส) บนเสาดั้ง", sec, _Lp, _wp + sprops(sec)["w"], slope=False, wu_h=KROOF * _wp + SKD * sprops(sec)["w"])
    if cp_["ok"]: break
SEC_PLATE = sec
STEEL["plate"]["note"] = ("%d แนว ; ช่วงระหว่างเสาดั้งวิกฤต %.2f ม. (เสาดั้งทุก ≤ 2.00 ม. และที่ตำแหน่งเสา) โมเมนต์จากแรงปลายจันทัน %.0f กก.-ม. → น้ำหนักแผ่เทียบเท่า %.0f กก./ม." % (_pst.get("n_plate", 0), _Lp, _Mp, _wp)) if _pst.get("n_plate") else "ไม่มี — จันทันทุกตัววางบนคานหลังคา/อกไก่โดยตรง"
if _pst.get("n_tie") or _pst.get("n_ev"): STEEL["plate"]["note"] += " ; หน้าตัดเดียวกันใช้กับคานเหล็กรับเสาดั้ง %d ตัว และคานเหล็กขอบหลังคา %d ตัว (ใช้โมเมนต์วิกฤตรวมกัน %.0f กก.-ม.)" % (_pst.get("n_tie", 0), _pst.get("n_ev", 0), _Mp)
cs = SEC_POST; pc_ = sprops(cs)
Pcs = max([SKD * PD + SKL * PL for (lid, pos, PD, PL, src, d) in ROOF_PTS if src == "CS"] + [1.0])
Lcs = max(ROOF_AUTO_RES["stats"]["post_L_max"], 0.3) if ROOF_AUTO else RUN1 * TAN + 0.20
klr = 1.0 * Lcs * 100 / pc_["rmin"]; Fa = Fa_allow(klr); fa = Pcs / pc_["A"]
STEEL["post"] = dict(name="ดั้ง CS " + secname(cs), sec=cs, prop=pc_, L=Lcs, P=Pcs, klr=klr, fa=fa, Fa=Fa, fb=0, Fb=Fb, fv=0, Fv=Fv,
                     dl=0, dall=1, ok=fa <= Fa, axial=True, note="รับอกไก่ ถ่ายแรงลงคานหลังคา ค.ส.ล. ; KL = %.2f ม." % Lcs)
tp = SEC_TRUSS; ptp = sprops(tp)
gt = max(TRUSSES, key=lambda t: t["PD"] + t["PL"]) if TRUSSES else dict(PD=0.0, PL=0.0, pa=(0, 0), pb=(1, 0), pc=(0.5, 0), y=0.0); Ptr = max(SKD * gt["PD"] + SKL * gt["PL"], 1.0)
Cr = Ptr / 2 / SIN; T = Ptr / 2 / TAN
Lpr = max(math.dist(gt["pc"], gt["pa"]), math.dist(gt["pb"], gt["pc"])) / COS
klr_t = max(1.0 * Lpr * 100 / ptp["rx"], 1.0 * 100 / ptp["ry"]); Fa_t = Fa_allow(klr_t)
STEEL["truss"] = dict(name="โครงขื่อ-ดั้ง (สมมติ) ขาจันทันเอก/ขื่อ " + secname(tp), sec=tp, prop=ptp, L=Lpr, P=Ptr, C=Cr, T=T,
                      klr=klr_t, fa=Cr / ptp["A"], Fa=Fa_t, ft=T / ptp["A"], Ft=Ft_s, fb=0, Fb=Fb, fv=0, Fv=Fv, dl=0, dall=1,
                      ok=Cr / ptp["A"] <= Fa_t and T / ptp["A"] <= Ft_s, axial=True,
                      note="แปลนโครงหลังคาไม่แสดงจุดรองรับอกไก่ปีกโรงจอดรถ จึงกำหนดโครงขื่อ-ดั้ง TR1 (y = %.2f) และ TR2 (y = %.2f) พาดคานหลังคาสองข้าง" % (YR2a, YR2b))
if ROOF_AUTO:
    STEEL["truss"]["note"] = ("โครงขื่อ-ดั้งรองรับปลายอกไก่/ตะเข้ที่ไม่มีคานอยู่ใต้ %d ชุด (%s) พาดคานหลังคาสองข้างทิศที่สั้นกว่า" % (len(TRUSSES), ", ".join("%s ช่วง %.2f ม." % (t["id"], t["span"]) for t in TRUSSES))) if TRUSSES else "ไม่มี — ทุกจุดรองรับอกไก่/ตะเข้มีคานหลังคาอยู่ใต้ (ใช้ดั้ง CS)"
    STEEL["ridge"]["note"] = "อกไก่/ตะเข้สัน/ตะเข้ราง: ช่วงวิกฤต %.2f ม. (โมเมนต์จากแรงปลายจันทันสูงสุด %.0f กก.-ม. service → น้ำหนักแผ่เทียบเท่า %.0f กก./ม.) ; ใช้หน้าตัดเดียวกันทุกเส้น" % (L1, ROOF_AUTO_RES["stats"]["crease_M_max"], 8 * ROOF_AUTO_RES["stats"]["crease_M_max"] / L1 ** 2)
    STEEL["rafter"]["note"] = "หลังคาอัตโนมัติ %s ลาด %g° ชายคา %.2f ม. ; จันทัน @%.2f ม. ช่วงราบระหว่างคานริมกับอกไก่/ตะเข้ยาวสุด %.2f ม." % (ROOF_AUTO_RES["stats"]["type_th"], LOAD["slope_deg"], OV, SP_RAFTER, RUN1)

# ---------------------------------------------------------------- steel members set to "auto" on the 3D page (edits steelauto = {rafter: true, …}):
# the lightest section of the catalogue — not lighter than the current one — that passes every check (strength by ASD/LRFD, deflection at service)
STEEL_AUTO = {k for k, v in (EDITS.get("steelauto") or {}).items() if v}
STEEL_CAT = sorted([(5.0, 5.0, 0.23), (5.0, 5.0, 0.32), (5.0, 10.0, 0.23), (7.5, 7.5, 0.23), (5.0, 10.0, 0.32), (7.5, 7.5, 0.32), (10.0, 10.0, 0.23),
                    (5.0, 10.0, 0.45), (10.0, 10.0, 0.32), (7.5, 12.5, 0.32), (10.0, 15.0, 0.32), (10.0, 10.0, 0.45), (15.0, 15.0, 0.32), (10.0, 15.0, 0.45),
                    (10.0, 20.0, 0.32), (10.0, 20.0, 0.45), (15.0, 15.0, 0.45), (15.0, 20.0, 0.45), (10.0, 20.0, 0.60), (15.0, 25.0, 0.60), (20.0, 20.0, 0.60)],
                   key=lambda t_: sprops(t_)["w"])
def _steel_eval(key, sec):
    """re-check one roof-steel member with section `sec` (same loads and spans as above) ; returns the STEEL entry"""
    pr_ = sprops(sec); nt = STEEL[key].get("note", "")
    if key == "rafter":
        wD_ = (LOAD["roof_DL"] / COS + pr_["w"] / COS) * SP_RAFTER + PURLIN_W / COS * SP_RAFTER; wL_ = LOAD["roof_LL"] * SP_RAFTER
        r_ = flex_member("rafter", "จันทัน (Rafter) @%.2f ม." % SP_RAFTER, sec, RUN1, wD_ + wL_, a_ov=OV, wu_h=SKD * wD_ + SKL * wL_, note=nt)
    elif key == "ridge":
        a_ = flex_member("ridge", "อกไก่ (Ridge)", sec, L1, (ROOF_D * RIDGE1 + pr_["w"]) + ROOF_L * RIDGE1, slope=False, wu_h=SKD * (ROOF_D * RIDGE1 + pr_["w"]) + SKL * ROOF_L * RIDGE1)
        b_ = flex_member("ridge", "อกไก่ (Ridge)", sec, L2max, (ROOF_D * RIDGE2 + pr_["w"]) + ROOF_L * RIDGE2, slope=False, wu_h=SKD * (ROOF_D * RIDGE2 + pr_["w"]) + SKL * ROOF_L * RIDGE2)
        r_ = dict(max((a_, b_), key=lambda c: max(c["fb"] / c["Fb"], c["dl"] / c["dall"]))); r_["ok"] = bool(a_["ok"] and b_["ok"])
    elif key == "plate":
        r_ = flex_member("plate", "คานรับจันทัน (อเส) บนเสาดั้ง", sec, _Lp, _wp + pr_["w"], slope=False, wu_h=KROOF * _wp + SKD * pr_["w"])
    elif key == "purlin":
        wsl = LOAD["roof_DL"] * sp + pr_["w"] + LOAD["roof_LL"] * COS * sp; wsu = SKD * (LOAD["roof_DL"] * sp + pr_["w"]) + SKL * LOAD["roof_LL"] * COS * sp
        Mx_, My_ = wsu * COS * Lp ** 2 / 8 * 100, wsu * SIN * Lp ** 2 / 8 * 100; fb_ = Mx_ / pr_["Sx"] + My_ / pr_["Sy"]
        dl_ = 5 * (wsl * COS / 100) * (Lp * 100) ** 4 / (384 * Es * pr_["Ix"])
        r_ = dict(STEEL["purlin"], name="แป (Purlin) @%.2f ม. " % SP_PURLIN + secname(sec), sec=sec, prop=pr_, w=wsl, M=math.hypot(Mx_, My_), V=wsu * Lp / 2,
                  fb=fb_, fv=wsu * Lp / 2 / pr_["Aw"], dl=dl_, ok=fb_ <= Fb and dl_ <= Lp * 100 / 240)
    elif key == "post":
        k_ = 1.0 * Lcs * 100 / pr_["rmin"]; Fa_ = Fa_allow(k_); fa_ = Pcs / pr_["A"]
        r_ = dict(STEEL["post"], name="ดั้ง CS " + secname(sec), sec=sec, prop=pr_, klr=k_, fa=fa_, Fa=Fa_, ok=fa_ <= Fa_)
    elif key == "truss":
        k_ = max(1.0 * Lpr * 100 / pr_["rx"], 1.0 * 100 / pr_["ry"]); Fa_ = Fa_allow(k_)
        r_ = dict(STEEL["truss"], name="โครงขื่อ-ดั้ง (สมมติ) ขาจันทันเอก/ขื่อ " + secname(sec), sec=sec, prop=pr_, klr=k_, fa=Cr / pr_["A"], Fa=Fa_, ft=T / pr_["A"],
                  ok=Cr / pr_["A"] <= Fa_ and T / pr_["A"] <= Ft_s)
    else:
        return None
    r_["note"] = nt
    return r_
# roof steel not set by the user on the 3D page (STEEL_EDIT) whose default section fails is sized automatically too (as the RC members)
_AUTO_NG = {k for k in ("purlin", "rafter", "ridge", "plate", "post", "truss") if k in STEEL and not STEEL[k].get("ok", True) and k not in STEEL_EDIT and k not in STEEL_AUTO}
STEEL_AUTO = STEEL_AUTO | _AUTO_NG
for _k in [k for k in ("purlin", "rafter", "ridge", "plate", "post", "truss") if k in STEEL_AUTO and k in STEEL]:
    _w0 = sprops(STEEL[_k]["sec"])["w"]; _old = secname(STEEL[_k]["sec"]); _best = None
    for _c in STEEL_CAT:
        if sprops(_c)["w"] < _w0 - 1e-9 and not False: continue
        _r = _steel_eval(_k, _c)
        if _r and _r["ok"]: _best = _r; break
    if _best is None: _best = _steel_eval(_k, STEEL_CAT[-1])
    STEEL[_k] = _best
    if _k == "purlin": PURLIN_W = sprops(_best["sec"])["w"]
    EDIT_LOG.append("เลือกหน้าตัดเหล็ก%s อัตโนมัติ: %s → %s%s" % ({"rafter": "จันทัน", "purlin": "แป", "ridge": "อกไก่/ตะเข้", "plate": "อเส", "post": "ดั้ง", "truss": "โครงขื่อ"}[_k],
                   _old, secname(_best["sec"]), ("" if _best["ok"] else " (ยังไม่ผ่านแม้หน้าตัดใหญ่สุดในรายการ)") + (" — หน้าตัดตั้งต้นไม่ผ่าน" if _k in _AUTO_NG else "")))

# ---------------------------------------------------------------- WIND UPLIFT on the steel roof (always checked, even when lateral wind is off)
# มยผ. 1311-50 low-rise: net suction p = Iw·q·Ce·(|CpCg| edge zone 2E + internal pressure 0.30) normal to the roof ; ASD 0.6D + W / LRFD 0.9D + 1.6W
# reversal: the bottom flange is in compression and braced only at sag rods (purlins) / fly braces (rafters) → lateral-torsional buckling of open sections
# (AISI / AISC: Fe = Cb·π²·E·d·Iyc / (Sx·Lb²) ; closed box / pipe sections do not buckle laterally) ; anchors at the rafter seats in tension
UPLIFT = dict(on=False)
def _ltb_fb(sec, Lb_cm, Cb=1.0):
    """allowable (ASD) or design (LRFD) bending stress for the compression flange unbraced over Lb (ksc)"""
    ty = sec.spec.get("type", "box") if isinstance(sec, Sec) else "box"
    if ty in ("box", "pipe") or Lb_cm <= 0: return Fb, "หน้าตัดปิด ไม่โก่งเดาะด้านข้าง" if ty in ("box", "pipe") else "ค้ำยันต่อเนื่อง"
    p_ = sprops(sec); d_ = p_["H"]; Fe = Cb * math.pi ** 2 * Es * d_ * (p_["Iy"] / 2) / (p_["Sx"] * Lb_cm ** 2)
    Fc = Fy_s if Fe >= 2.78 * Fy_s else (10 / 9.0 * Fy_s * (1 - 10 * Fy_s / (36 * Fe)) if Fe > 0.56 * Fy_s else Fe)
    f_ = min(Fb, Fc * (0.90 if STEEL_METHOD == "LRFD" else 1 / 1.67))
    return f_, "Fe %s → Fc %s ksc" % ("{:,.0f}".format(Fe), "{:,.0f}".format(Fc))
if SCOPE_ROOF and ROOF_EDIT.get("type") not in ("flat", "none") and "rafter" in STEEL:
    import wind_th as _WTU
    _xs_ = [cxy(c)[0] for c in COLS]; _ys_ = [cxy(c)[1] for c in COLS]
    _hv = GEO["z_roof"] + 0.20; _rs = ROOF_RISE if "ROOF_RISE" in globals() else 0.0
    _wu = _WTU.compute(WIND, _hv + _rs / 2, _hv, _rs, max(_xs_) - min(_xs_), max(_ys_) - min(_ys_), LOAD["slope_deg"], None, GEO["col_h"])
    CPI = 0.30 * 2.0     # Cpi·Cgi : มยผ. 1311-50 ข้อ 2.6.2 กรณีที่ 2 (อาคารขนาดเล็กทั่วไป) Cpi = +0.3, ข้อ 2.5.2 Cgi = 2.0
    # secondary members (purlins, rafters, their anchors) — components & cladding coefficients, figures ข.3 / ข.5, by roof zone and tributary area
    _zw = _WTU.cc_z(max(_xs_) - min(_xs_), max(_ys_) - min(_ys_), _hv + _rs / 2)
    _qe = _wu["Iw"] * _wu["q"] * _wu["Ce"]
    def p_zone(A, zone): return _qe * (abs(min(_WTU.cc_roof(LOAD["slope_deg"], A, zone), 0.0)) + CPI)
    def p_ovh(A, zone): return _qe * abs(min(_WTU.cc_overhang(LOAD["slope_deg"], A, zone), 0.0))
    _cp = _WTU.cpcg(LOAD["slope_deg"]); _cpe = min(_cp["c2E"], _cp["c2"], _cp["c3E"], _cp["c3"])
    p_up = _qe * (abs(min(_cpe, 0.0)) + CPI)               # main structure (figure ข.1) — roof-as-a-whole figure / report
    kD, kW = (0.9, 1.6) if STEEL_METHOD == "LRFD" else (0.6, 1.0)
    UPLIFT = dict(on=True, q=_wu["q"], V=_wu["V"], Ce=_wu["Ce"], Iw=_wu["Iw"], cpe=_cpe, cpi=CPI, p=p_up, kD=kD, kW=kW, wind_on=bool(WIND["on"]), members=[],
                  z=_zw, band=_WTU.cc_band(LOAD["slope_deg"]), zones={}, cc=True)
    def _beam_pw(L, cant, segs, wD):
        """simple span 0..L + overhang -cant..0 ; segs = [(x0, x1, w_up kg/m)] ; returns (max |M| kg·m, max reaction kg, peak w_net)"""
        n = 400; xs = [-cant + (L + cant) * i / n for i in range(n + 1)]
        def w(x): return next((w_ for x0, x1, w_ in segs if x0 - 1e-9 <= x <= x1 + 1e-9), 0.0) - wD
        dx = (L + cant) / n; F = []; 
        for i in range(n): xm = xs[i] + dx / 2; F.append((xm, w(xm) * dx))
        Fs = sum(f for _, f in F); Mo = sum(f * x for x, f in F); RL = Mo / L; R0 = Fs - RL   # reactions (up-load ⇒ hold-down +)
        Mmax = 0.0
        for xi in xs:
            M_ = sum(f * (xi - x) for x, f in F if x < xi) - (R0 * (xi - 0.0) if xi > 0 else 0.0)
            Mmax = max(Mmax, abs(M_))
        return Mmax, max(R0, RL, 0.0), max(w_ for _, _, w_ in segs) - wD
    def _up_case(key, nm, sec, L, sp, gD, cant, brace_opts, brace_nm, zmid, zend, zov, A_):
        """zmid over the span, zend over z at each end (none: uniform), zov on the overhang (net)"""
        pr_ = sprops(sec); wD_n = (gD * sp + pr_["w"]) * COS
        pm, pe, po = p_zone(A_, zmid), (p_zone(A_, zend) if zend else None), (p_ovh(A_, zov) if cant > 0 else 0.0)
        e_ = min(_zw / COS, L / 2) if zend else 0.0
        segs = [(-cant, 0.0, kW * po * sp)] if cant > 0 else []
        segs += ([(0.0, e_, kW * pe * sp), (L - e_, L, kW * pe * sp)] if zend else []) + [(e_, L - e_, kW * pm * sp)]
        Mk, Rk, wpk = _beam_pw(L, cant, segs, kD * wD_n)
        zl = _WTU.ZONE_NM[zmid] + (" + ปลาย %s" % zend if zend else "") + (" ; ชายยื่น o%s" % zov if cant > 0 else "")
        base = dict(key=key, name=nm, sec=secname(sec), L=L, zone=zmid, zend=zend, zlab=zl, A=A_, p=max(pm, pe or 0), pm=pm, pe=pe, po=po,
                    cpcg=_WTU.cc_roof(LOAD["slope_deg"], A_, zmid), brace=brace_nm, w_net=wpk)
        if Mk < 1e-6 or wpk <= 0:
            return dict(base, M=0.0, nb=0, Lb=L, fb=0.0, Fbl=Fb, note="น้ำหนักตายมากกว่าแรงยก — ไม่กลับทิศ", ok=True, R=Rk)
        M = Mk * 100; fb = M / pr_["Sx"]; best = None
        for nb in brace_opts:
            Lb = L / (nb + 1) * 100; Fbl, nt = _ltb_fb(sec, Lb)
            best = dict(base, M=M, nb=nb, Lb=Lb / 100, fb=fb, Fbl=Fbl, note=nt, ok=fb <= Fbl, R=Rk)
            if best["ok"]: break
        return best
    def _up_member(key, nm, sec, L, sp, gD, cant=0.0, brace_opts=(0,), brace_nm="ค้ำ", cases=(("r", None, "s"), ("s", None, "s"), ("c", None, "c"))):
        """every zone case with the same section → common (max) bracing rows ; governing case reported"""
        A_ = _WTU.cc_area(L + cant, sp)
        res_ = [_up_case(key, nm, sec, L, sp, gD, cant, brace_opts, brace_nm, zm, ze, zo, A_) for zm, ze, zo in cases]
        nb_ = max(r_["nb"] for r_ in res_)
        for r_ in res_:
            if r_["M"] > 0 and r_["nb"] < nb_:
                Lb = r_["L"] / (nb_ + 1) * 100; Fbl, nt = _ltb_fb(sec, Lb); r_.update(nb=nb_, Lb=Lb / 100, Fbl=Fbl, note=nt, ok=r_["fb"] <= Fbl)
        gov = max(res_, key=lambda r_: (not r_["ok"], r_["fb"] / max(r_["Fbl"], 1e-9), r_["R"]))
        UPLIFT["zones"][key] = res_
        UPLIFT["members"].append(dict(gov, name=nm + " — " + gov["zlab"], ok=all(r_["ok"] for r_ in res_), R=max(r_["R"] for r_ in res_)))
    _up_member("purlin", "แป (Purlin) @%.2f ม." % SP_PURLIN, STEEL["purlin"]["sec"], SP_RAFTER, SP_PURLIN, LOAD["roof_DL"], brace_opts=(0, 1, 2), brace_nm="เหล็กยึดแป (sag rod)")
    _up_member("rafter", "จันทัน (Rafter) @%.2f ม." % SP_RAFTER, STEEL["rafter"]["sec"], RUN1 / COS, SP_RAFTER, LOAD["roof_DL"] + PURLIN_W / max(SP_PURLIN, 0.3), cant=OV / COS,
               brace_opts=(0, 1, 2, 3, 4), brace_nm="ค้ำปีกล่าง (fly brace)", cases=(("r", "s", "s"), ("s", "c", "c")))   # interior rafter / gable-end rafter
    # anchors at the rafter seats on the RC roof beams: tension per rafter, bolts M12 grade 4.6 (Ft = 0.75·Fu·0.75 / Ω) — 2 bolts minimum
    _rr = next((m_ for m_ in UPLIFT["members"] if m_["key"] == "rafter"), None); Tseat = (_rr["R"] if _rr else 0.0)
    _Tb = (0.75 * 0.75 * 4080 * 0.843) * (0.75 if STEEL_METHOD == "LRFD" else 1 / 2.0)          # one M12 (As 0.843 cm², Fu 4,080 ksc)
    _nb = max(2, math.ceil(Tseat / _Tb)) if Tseat > 0 else 2
    UPLIFT["anchor"] = dict(T=Tseat, Tb=_Tb, n=_nb, ok=_nb * _Tb >= Tseat, emb=max(10.0, 12 * 1.2))
    # whole roof: total uplift vs total dead weight of roof + roof beams (overall)
    _A = (ROOF_AUTO_RES or {}).get("stats", {}).get("area") or LOAD.get("roof_area", 0.0) or 0.0
    UPLIFT["A"] = _A
    UPLIFT["ok"] = all(m_["ok"] for m_ in UPLIFT["members"]) and UPLIFT["anchor"]["ok"]
    EDIT_LOG.append("แรงยกจากลม (หลังคาเหล็ก): q %.1f กก./ตร.ม., แรงดูดสุทธิ %.1f กก./ตร.ม. (CpCg %.2f + CpiCgi %.2f) ; %s ; %s" % (_wu["q"], p_up, _cpe, CPI,
                    " ; ".join("%s %s" % (m_["name"].split(" (")[0], ("ไม่กลับทิศ" if m_["w_net"] <= 0 else ("ผ่าน" if m_["ok"] else "ไม่ผ่าน") + (" (%s %d แถว)" % (m_["brace"], m_["nb"]) if m_["nb"] else ""))) for m_ in UPLIFT["members"]),
                    "สลักยึดจันทัน %d-M12 (แรงถอน %.0f กก.)" % (_nb, Tseat)))

# ---------------------------------------------------------------- ROOF-PLANE BRACING (steel gable / shed roofs) — wind parallel to the ridge
#   the gable triangle above the wall plate F = Iw·q·Ce·(CpCg 1E − 4E)·A,gable (รูป ข.1, wind ∥ ridge) goes through the purlins into X-braced end bays
#   (one per slope, each gable end) that cantilever down the slope to the wall plate: shear V per slope (gable: F/2, shed: F), diagonal T = kW·V·dg/w,
#   eave purlin = strut kW·V (P/A ≤ Fa, KL = rafter spacing), rafter chord kW·V·Ls/(2w) (P/A ≤ Fa, KL = purlin spacing).
#   Rods SR24 (Fy 2,400 / Fu 3,900 ksc): ASD min(0.6Fy·Ag, 0.75·0.75Fu·Ag/2.0), LRFD min(0.9Fy·Ag, 0.75·0.75·0.75Fu·Ag) ; RB12 minimum ; hip roofs: hips brace the planes.
ROOF_BRACE = dict(on=False)
try:
    if SCOPE_ROOF and ROOF_EDIT.get("type") in ("gable", "shed") and "rafter" in STEEL and ROOF_AUTO_RES:
        import wind_th as _WTB
        _bs = ROOF_AUTO_RES["base"]; _bx = [p_[0] for p_ in _bs]; _by = [p_[1] for p_ in _bs]; _X0, _X1, _Y0, _Y1 = min(_bx), max(_bx), min(_by), max(_by)
        _Z0 = ROOF_AUTO_RES["Z0"]; _tn = math.tan(math.radians(LOAD["slope_deg"]))
        _shed = ROOF_EDIT.get("type") == "shed"
        _rd = (ROOF_EDIT.get("rdir", "x") if not _shed else ("x" if str(ROOF_EDIT.get("shed_low", "y-")).startswith("y") else "y"))   # ridge (high edge) direction
        _Lr = (_X1 - _X0) if _rd == "x" else (_Y1 - _Y0); _W = (_Y1 - _Y0) if _rd == "x" else (_X1 - _X0)
        _run = _W if _shed else _W / 2; _rise = _run * _tn; _Ls = _run / COS
        _hv = GEO["z_roof"] + 0.20
        _wb = _WTB.compute(WIND, _hv + _rise / 2, _hv, _rise, _X1 - _X0, _Y1 - _Y0, LOAD["slope_deg"], _rd, GEO["col_h"])
        _cp = _wb["dir"][_rd]["cp"]; _dcp = _cp["c1E"] - _cp["c4E"]; _Ag = (_W * _rise / 2) if not _shed else (_W * _rise / 2)
        _F = _wb["Iw"] * _wb["q"] * _wb["Ce"] * _dcp * _Ag
        _V = _F if _shed else _F / 2; _kW = 1.6 if STEEL_METHOD == "LRFD" else 1.0
        _nr = max(1, math.ceil(2.0 / SP_RAFTER - 1e-9)); _w = _nr * SP_RAFTER
        _np = max(1, int(round(_Ls / _w))); _seg = _Ls / _np; _dg = math.hypot(_w, _seg)
        _T = _kW * _V * _dg / _w
        def _rodcap(db):
            Ag = BAR_A[db]
            return min(0.6 * 2400 * Ag, 0.75 * 0.75 * 3900 * Ag / 2.0) if STEEL_METHOD == "ASD" else min(0.9 * 2400 * Ag, 0.75 * 0.75 * 0.75 * 3900 * Ag)
        _db = next((d_ for d_ in (12, 16, 20, 25) if _rodcap(d_) >= _T), 25)
        _pp = sprops(STEEL["purlin"]["sec"]); _pr = sprops(STEEL["rafter"]["sec"])
        _Ps = _kW * _V; _fas = Fa_allow(1.0 * SP_RAFTER * 100 / _pp["rmin"]); _fs = _Ps / _pp["A"]
        _Pc = _kW * _V * _Ls / (2 * _w); _far = Fa_allow(1.0 * SP_PURLIN * 100 / _pr["rmin"]); _fr = _Pc / _pr["A"]
        # the end rafter carries its own roof bending at the same time: H1 interaction fa/Fa + (8/9)·fb/Fb (fa/Fa ≥ 0.2) or fa/(2Fa) + fb/Fb
        #   fb from the rafter design (D + L, ASD / factored LRFD) — conservative, the wind combination carries 0.75L (ASD) / L (LRFD) or less
        _fbr = float(STEEL["rafter"].get("fb", 0.0)); _Fbr = float(STEEL["rafter"].get("Fb", Fb)); _ra = _fr / _far
        _H1 = _ra + 8.0 / 9.0 * _fbr / _Fbr if _ra >= 0.2 else _ra / 2 + _fbr / _Fbr
        _ends = 2; _sides = 1 if _shed else 2; _nd = _ends * _sides * _np * 2                # X: two rods per panel
        # geometry (3D page / drawings): rods of the end bays, plan → slope z
        _segs = []
        def _pt(u, v):                                 # u along the ridge from its start, v down-slope distance (plan) from the ridge (high edge) on side sgn
            return u, v
        for _e in (0, 1):
            u0, u1 = ((0.0, _w) if _e == 0 else (_Lr - _w, _Lr))
            for _sd in ((1,) if _shed else (1, -1)):
                for _k in range(_np):
                    v0, v1 = _k * _run / _np, (_k + 1) * _run / _np
                    for (ua, va, ub, vb) in ((u0, v0, u1, v1), (u0, v1, u1, v0)):
                        def _xyz(u, v):
                            if _shed: n_ = v; z_ = _Z0 + (_run - v) * _tn
                            else: n_ = _sd * v; z_ = _Z0 + (_run - v) * _tn
                            if _rd == "x": return (round(_X0 + u, 3), round((_Y1 if _shed else (_Y0 + _Y1) / 2) - (n_ if _shed else -n_), 3), round(z_, 3))
                            return (round((_X1 if _shed else (_X0 + _X1) / 2) - (n_ if _shed else -n_), 3), round(_Y0 + u, 3), round(z_, 3))
                        _segs.append((_xyz(ua, va), _xyz(ub, vb)))
        _Ltot = _nd * _dg
        ROOF_BRACE = dict(on=True, F=_F, V=_V, kW=_kW, dcp=_dcp, Ag=_Ag, q=_wb["q"], Ce=_wb["Ce"], Iw=_wb["Iw"], w=_w, nr=_nr, Ls=_Ls, np=_np, dg=_dg, T=_T, db=_db, cap=_rodcap(_db),
                          strut=dict(P=_Ps, f=_fs, Fa=_fas, ok=_fs <= _fas), chord=dict(P=_Pc, f=_fr, Fa=_far, fb=_fbr, Fb=_Fbr, H1=_H1, ok=_H1 <= 1.0 + 1e-9), nd=_nd, L=_Ltot, wt=_Ltot * BAR_W[_db] * 1.05,
                          segs=_segs, ridge=_rd, shed=_shed, Mr=float(STEEL["rafter"].get("M", 0.0)), Z0=_Z0, ok=_rodcap(_db) >= _T and _fs <= _fas and _H1 <= 1.0 + 1e-9)
        EDIT_LOG.append("ค้ำยันในระนาบหลังคา: F = %.0f กก. (ลมขนานสัน, หน้าจั่ว %.1f ตร.ม.) ; ช่วงริม %d ช่วงจันทัน (%.2f ม.) × %d แผง ; เหล็กกลม RB%d %d เส้น ยาวรวม %.1f ม.%s" % (
            _F, _Ag, _nr, _w, _np, _db, _nd, _Ltot, "" if ROOF_BRACE["ok"] else " — ไม่ผ่าน"))
    elif SCOPE_ROOF and ROOF_EDIT.get("type") == "hip" and "rafter" in STEEL:
        ROOF_BRACE = dict(on=False, hip=True, Mr=float(STEEL["rafter"].get("M", 0.0)))
except Exception as _e:
    import traceback; traceback.print_exc(); ROOF_BRACE = dict(on=False, err=str(_e))

# ---------------------------------------------------------------- MASONRY WALLS UNDER WIND (out of plane) — tie columns (เสาเอ็น) and lintels (ทับหลัง)
#   p = Iw·q·Ce·CpCg,net (figure ข.2, zones e / w, A = panel area) on exterior walls ; unreinforced brick panel supported on 4 sides
#   (ground beam / lintel / roof beam, columns / tie columns) — strip method: share to the vertical span αv = s⁴/(h⁴ + s⁴), M = α·p·L²/8 per m,
#   f = 6M/t² ≤ allowable flexural tension (TMS 402-16 Table 8.2.4.2, clay solid units, mortar type N: normal to bed joints 40 psi, parallel 80 psi) ;
#   spacing also ≤ the practice limit (เสาเอ็น/ทับหลังทุกระยะไม่เกิน 3.00 ม.) ; interior walls: practice limit only
WALLW = dict(on=False)
# wall openings (doors / windows): edits.openings (full list from the 3D page) or project.json "openings" (arch import: gaps in the wall lines) ;
#   {line, a, w} along a ground-beam line, or {xy: [[x1, y1], [x2, y2]]} mapped to the collinear ground-beam line ; h, sill, kind (door / window)
def _open_resolve():
    src = EDITS["openings"] if "openings" in EDITS else (PROJ.get("openings") or []); out = []
    for i_, o in enumerate(src):
        lid, a_ = o.get("line"), None
        if lid in LN: a_ = float(o.get("a", 0.0)); w_ = float(o.get("w", 0.9))
        elif o.get("xy"):
            (x1, y1), (x2, y2) = o["xy"]; ox = abs(y1 - y2) < 0.05; fx = (y1 + y2) / 2 if ox else (x1 + x2) / 2
            p1, p2 = (min(x1, x2), max(x1, x2)) if ox else (min(y1, y2), max(y1, y2))
            cand = [l for l in LN.values() if l["level"] == F and LEV(l) == int(o.get("lev", 1)) and l["orient"] == ("x" if ox else "y") and abs(l["fixed"] - fx) <= 0.12 and l["a"] - 1e-6 <= p1 and p2 <= l["b"] + 1e-6]
            if not cand: continue
            lid = min(cand, key=lambda l: abs(l["fixed"] - fx))["id"]; a_ = p1; w_ = p2 - p1
        if lid is None or a_ is None or w_ < 0.3: continue
        kind = o.get("kind") or ("door" if float(o.get("sill", 0.0)) < 0.05 else "window")
        h_ = float(o.get("h", 2.0 if kind == "door" else 1.1)); sill = float(o.get("sill", 0.0 if kind == "door" else 0.9))
        out.append(dict(id=o.get("id") or "O%d" % (i_ + 1), line=lid, a=round(a_, 3), b=round(a_ + w_, 3), w=round(w_, 3), h=h_, sill=sill, kind=kind, src=o.get("src", "page" if "openings" in EDITS else "project")))
    return out
OPENINGS = []
try:
    OPENINGS = _open_resolve()
except Exception: import traceback; traceback.print_exc()
def lintel_design(w_open, H_above, unit, t_cm):
    """RC lintel over an opening: span w + 2 × 0.15 bearing ; load = masonry above (full height, no arching — conservative) + self weight ;
    t × hl with hl 0.10–0.30 and 2-RB9 / 2-DB12 / 2-DB16 → the first that passes φMn ≥ Mu, φVc ≥ Vu (KD·D)"""
    Ll = w_open + 0.30
    for hl in (0.10, 0.15, 0.20, 0.25, 0.30):
        for nb, db, fyb in ((2, 9, fys), (2, 12, fy), (2, 16, fy)):
            wD = unit * H_above + t_cm / 100.0 * hl * MAT["gamma_c"]; wu = KD * wD; Mu = wu * Ll ** 2 / 8; Vu = wu * Ll / 2
            d = hl * 100 - 2.5 - 0.6 - db / 20.0; As = nb * BAR_A[db]; aa = As * fyb / (0.85 * fc * t_cm)
            phiMn = PHI_B * As * fyb * (d - aa / 2) / 100.0; phiVc = PHI_V * 0.53 * math.sqrt(fc) * t_cm * d
            if phiMn >= Mu and phiVc >= Vu:
                return dict(L=Ll, hl=hl, nb=nb, db=db, wD=wD, Mu=Mu, Vu=Vu, phiMn=phiMn, phiVc=phiVc, ok=True)
    return dict(L=Ll, hl=0.30, nb=2, db=16, wD=wD, Mu=Mu, Vu=Vu, phiMn=phiMn, phiVc=phiVc, ok=False)
try:
    import wind_th as _WTW
    _ftn, _ftp = float(PAR.get("wall_ftn", 2.8)), float(PAR.get("wall_ftp", 5.6)); _smax = float(PAR.get("wall_smax", 3.0))
    _xs_ = [cxy(c)[0] for c in COLS]; _ys_ = [cxy(c)[1] for c in COLS]; _Bx_, _By_ = max(_xs_) - min(_xs_), max(_ys_) - min(_ys_)
    _hv_ = GEO["floor_top"] + sum(STORY_H) + 0.20; _rs_ = ROOF_RISE if "ROOF_RISE" in globals() else 0.0
    _ww = _WTW.compute(WIND, _hv_ + _rs_ / 2, _hv_, _rs_, _Bx_, _By_, LOAD["slope_deg"], None, sum(STORY_H))
    _qe_w = _ww["Iw"] * _ww["q"] * _ww["Ce"]; _zw_ = _WTW.cc_z(_Bx_, _By_, _hv_ + _rs_ / 2)
    _base = (ROOF_AUTO_RES or {}).get("base") or [(min(_xs_), min(_ys_)), (max(_xs_), min(_ys_)), (max(_xs_), max(_ys_)), (min(_xs_), max(_ys_))]
    def _inpoly(x, y, P):
        n_ = len(P); ins = False
        for i in range(n_):
            (x1, y1), (x2, y2) = P[i], P[(i + 1) % n_]
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: ins = not ins
        return ins
    def _lxy(l, p_): return (p_, l["fixed"]) if l["orient"] == "x" else (l["fixed"], p_)
    def _corner_d(x, y): return min(math.hypot(x - vx, y - vy) for vx, vy in _base)
    WALLW = dict(on=True, q=_ww["q"], V=_ww["V"], Ce=_ww["Ce"], Iw=_ww["Iw"], z=_zw_, ftn=_ftn, ftp=_ftp, smax=_smax, walls=[], wind_on=bool(WIND["on"]),
                 base=[[round(x_, 4), round(y_, 4)] for x_, y_ in _base], Bx=_Bx_, By=_By_, hv=_hv_, rise=_rs_)
    _seen = set()
    for lid, l in LN.items():
        if l["level"] != F or l["orient"] not in ("x", "y"): continue
        for (a, b, w, src, *_r) in l["D"]:
            if not str(src).startswith("WALL") or b - a < 0.3: continue
            key = (lid, round(a, 3), round(b, 3), src)
            if key in _seen: continue
            _seen.add(key)
            th = 20.0 if src == "WALL20" else 10.0; H = WALL_H(lid, "20" if src == "WALL20" else "10")      # 6D: capped by the storey height
            xm, ym = _lxy(l, (a + b) / 2); off = 0.30
            pa = _lxy(l, (a + b) / 2); dn = (0, off) if l["orient"] == "x" else (off, 0)
            ext = not (_inpoly(pa[0] + dn[0], pa[1] + dn[1], _base) and _inpoly(pa[0] - dn[0], pa[1] - dn[1], _base))
            cps = sorted([p_ for sid, p_ in l["sups"] if sid in COLS and a - 1e-6 <= p_ <= b + 1e-6])
            ops_ = [o for o in OPENINGS if o["line"] == lid and o["b"] > a + 0.05 and o["a"] < b - 0.05]
            jmb = sorted({round(min(max(x_, a), b), 3) for o in ops_ for x_ in (o["a"], o["b"])})
            jtc = [x_ for x_ in jmb if all(abs(x_ - p_) > 0.15 for p_ in cps) and a + 0.15 < x_ < b - 0.15]     # jamb tie columns (not at a column / wall end)
            edges = sorted(set([a] + cps + jmb + [b])); bays = [(edges[i], edges[i + 1]) for i in range(len(edges) - 1) if edges[i + 1] - edges[i] > 0.05]
            obay = lambda u, v: any(o["a"] - 1e-6 <= (u + v) / 2 <= o["b"] + 1e-6 for o in ops_)
            best = None
            for nL in (0, 1, 2, 3):
                hp = H / (nL + 1)
                if hp > _smax + 1e-6: continue
                for s_try in (3.0, 2.5, 2.0, 1.5, 1.2, 1.0):
                    if s_try > _smax + 1e-6: continue
                    rows = []; ntc = 0; okall = True
                    for (u, v) in bays:
                        if obay(u, v): rows.append(dict(u=u, v=v, sp=v - u, ok=True, opening=True)); continue
                        Lb = v - u; nseg = max(1, math.ceil(Lb / s_try - 1e-9)); sp = Lb / nseg; ntc += nseg - 1
                        if ext:
                            Ae = max(sp, hp) * max(min(sp, hp), max(sp, hp) / 3.0)      # effective area: span × width ≥ span/3
                            x1, y1 = _lxy(l, u); x2, y2 = _lxy(l, v)
                            zone = "e" if min(_corner_d(x1, y1), _corner_d(x2, y2)) <= _zw_ + sp + 1e-6 else "w"
                            cnet = _WTW.cc_wall(Ae, zone); pw = _qe_w * cnet
                            av = sp ** 4 / (hp ** 4 + sp ** 4); Mv = av * pw * hp ** 2 / 8; Mh = (1 - av) * pw * sp ** 2 / 8
                            fv, fh = 6 * Mv / th ** 2, 6 * Mh / th ** 2; ok_ = fv <= _ftn + 1e-9 and fh <= _ftp + 1e-9
                            rows.append(dict(u=u, v=v, sp=sp, A=Ae, zone=zone, c=cnet, p=pw, fv=fv, fh=fh, ok=ok_)); okall = okall and ok_
                        else: rows.append(dict(u=u, v=v, sp=sp, ok=True))
                    if okall:
                        cost = ntc * H + nL * (b - a)
                        if best is None or cost < best["cost"] - 1e-9: best = dict(nL=nL, hp=hp, s=s_try, ntc=ntc, rows=rows, cost=cost)
                        break                                   # larger spacing first: the first passing s is the best for this nL
            if best is None:                                    # nothing passes within the practice limits: closest layout, reported NG
                hp = H / 4; s_try = 1.0; rows = []; ntc = 0
                for (u, v) in bays:
                    if obay(u, v): rows.append(dict(u=u, v=v, sp=v - u, ok=True, opening=True)); continue
                    Lb = v - u; nseg = max(1, math.ceil(Lb / s_try - 1e-9)); sp = Lb / nseg; ntc += nseg - 1
                    rows.append(dict(u=u, v=v, sp=sp, ok=False))
                best = dict(nL=3, hp=hp, s=s_try, ntc=ntc, rows=rows, cost=0)
            g = max([r_ for r_ in best["rows"] if "fv" in r_], key=lambda r_: max(r_["fv"] / _ftn, r_["fh"] / _ftp), default=None)
            _tcp = sorted(set([round(r_["u"] + k_ * r_["sp"], 3) for r_ in best["rows"] if not r_.get("opening") for k_ in range(1, int(round((r_["v"] - r_["u"]) / r_["sp"])))] + jtc))
            best["ntc"] = len(_tcp)
            unit_ = LOAD["wall20_unit"] if src == "WALL20" else LOAD["wall_unit"]
            for o in ops_:                                      # lintel over each opening ; the opening top at the roof beam needs none
                Hab = H - o["sill"] - o["h"]
                o.update(H_above=Hab, t=th, jamb=[x_ for x_ in (o["a"], o["b"]) if round(x_, 3) in _tcp], xy=_lxy(l, (o["a"] + o["b"]) / 2), orient=l["orient"],
                         lintel=(lintel_design(o["w"], Hab, unit_, th) if Hab >= 0.15 else None))
            WALLW["walls"].append(dict(src=src, ops=[o["id"] for o in ops_], tcp=_tcp, xy=[_lxy(l, p_) for p_ in _tcp], orient=l["orient"], line=lid, a=a, b=b, t=th, H=H, ext=ext, nL=best["nL"], hp=best["hp"], s=max(r_["sp"] for r_ in best["rows"]), ntc=best["ntc"],
                                       Ltc=best["ntc"] * H, Lln=best["nL"] * (b - a), gov=g, ok=all(r_["ok"] for r_ in best["rows"])))
    WALLW["openings"] = [o for o in OPENINGS if "lintel" in o]
    WALLW["open_skip"] = [o["id"] for o in OPENINGS if "lintel" not in o]          # resolved to a beam line but not on a wall segment of it
    WALLW["ok"] = all(w_["ok"] for w_ in WALLW["walls"]) and all((o["lintel"] or {}).get("ok", True) for o in WALLW["openings"])
    WALLW["Ltc"] = sum(w_["Ltc"] for w_ in WALLW["walls"]); WALLW["Lln"] = sum(w_["Lln"] for w_ in WALLW["walls"])
    WALLW["Lop"] = sum(o["lintel"]["L"] for o in WALLW["openings"] if o["lintel"])
    EDIT_LOG.append("ผนังก่อรับลมตั้งฉากผนัง: %d ช่วงผนัง (ภายนอก %d) ; เสาเอ็นรวม %.1f ม., ทับหลังรวม %.1f ม.%s" % (len(WALLW["walls"]), sum(1 for w_ in WALLW["walls"] if w_["ext"]),
                    WALLW["Ltc"], WALLW["Lln"], "" if WALLW["ok"] else " — มีช่วงที่ไม่ผ่าน"))
except Exception as _e:
    import traceback; traceback.print_exc(); WALLW = dict(on=False, err=str(_e))

# ---------------------------------------------------------------- 3D FRAME CHECK (frame3d.py) — the whole building as one space frame
# beams (RC 0.35Ig, steel Ix), columns + pedestals (0.70Ig), curved beams, fixed at the footing tops ; loads = the same beam-line loads (D, L)
# + column self-weight + point loads on column tops ; lateral W / E story forces at the column tops (same share as the line method).
# Used as a CHECK: frame moments vs the capacity of the members designed by the line method (no live-load patterning in the frame).
FRAME3D = dict(on=False); LATF = {}; FRES = {}; FRAME_LAT = {}
try:
    import frame3d as F3D
    _CS = {c["id"]: c for c in COLUMNS}
    _FM = frame_model(_CS, True); RF3, _els, _colseg, _nodes, _lat, _lineel, _supp, _t0, _t1, cases = (_FM[k] for k in ("RF3", "els", "colseg", "nodes", "lat", "lineel", "supp", "t0", "t1", "cases"))
    _FM_LZ = list(_FM.get("LZ") or [])
    _cnk = {}
    for c_, sg_ in _colseg.items():
        for ei_ in sg_:
            for n_ in (_els[ei_]["n1"], _els[ei_]["n2"]): _cnk[(c_, round(float(_nodes[n_][2]), 3))] = n_
    _nkey_get = lambda c_, z_: _cnk.get((c_, round(float(z_), 3)))
    _cols = [c for c in COLS if c not in DEL_COLS]
    combos = [("%gD + %gL" % (KD, KL), {"D": KD, "L": KL})] + ([("%gD" % D14, {"D": D14})] if D14 else [])
    # ---- FEM slabs: Wood–Armer design moments per panel (KD·D + KL·L) ; −M = mean over the middle half of each edge (nodal values), +M = largest at the element centres
    _sfn = {}
    for f_ in (_FM.get("fem") or []):
        P_ = _FM["plates"]; (x0_, x1_), (y0_, y1_) = f_["x"], f_["y"]; Sx_, Sy_ = x1_ - x0_, y1_ - y0_
        mp_x = mp_y = 0.0; ex_, ey_ = {"x0": [], "x1": [], "y0": [], "y1": []}, None; wmax_ = 0.0; _dg = []
        for pi_ in range(f_["p0"], f_["p1"]):
            pl_ = P_[pi_]; m_ = KD * RF3["D"]["pl"][pi_] + KL * RF3["L"]["pl"][pi_]; sv_ = RF3["D"]["pl"][pi_] + RF3["L"]["pl"][pi_]
            xs_ = (_nodes[pl_["n"][0]][0], _nodes[pl_["n"][1]][0], _nodes[pl_["n"][2]][0], _nodes[pl_["n"][3]][0], (_nodes[pl_["n"][0]][0] + _nodes[pl_["n"][1]][0]) / 2)
            ys_ = (_nodes[pl_["n"][0]][1], _nodes[pl_["n"][1]][1], _nodes[pl_["n"][2]][1], _nodes[pl_["n"][3]][1], (_nodes[pl_["n"][0]][1] + _nodes[pl_["n"][3]][1]) / 2)
            for k_ in range(5):
                mx_, my_, mxy_ = (float(v_) for v_ in m_[k_]); xq, yq = xs_[k_], ys_[k_]
                onx = abs(xq - x0_) < 1e-4 or abs(xq - x1_) < 1e-4; ony = abs(yq - y0_) < 1e-4 or abs(yq - y1_) < 1e-4
                if k_ == 4 and not onx and not ony: mp_x = max(mp_x, mx_ + abs(mxy_)); mp_y = max(mp_y, my_ + abs(mxy_)); _dg.append((mx_, my_, mxy_, xq, yq))
                if onx and not ony and abs(yq - (y0_ + y1_) / 2) <= Sy_ / 4 + 1e-6: ex_["x0" if abs(xq - x0_) < 1e-4 else "x1"].append(mx_ - abs(mxy_))
                if ony and not onx and abs(xq - (x0_ + x1_) / 2) <= Sx_ / 4 + 1e-6: ex_["y0" if abs(yq - y0_) < 1e-4 else "y1"].append(my_ - abs(mxy_))
            for n_ in pl_["n"]: wmax_ = max(wmax_, -float(RF3["D"]["U"][6 * n_ + 2] + RF3["L"]["U"][6 * n_ + 2]))
        me_ = {k_: (sum(v_) / len(v_) if v_ else 0.0) for k_, v_ in ex_.items()}
        mn_x = -min(0.0, me_["x0"], me_["x1"]); mn_y = -min(0.0, me_["y0"], me_["y1"])
        if Sx_ <= Sy_: o_ = dict(Mps=mp_x, Mns=mn_x, Mpl=mp_y, Mnl=mn_y)
        else: o_ = dict(Mps=mp_y, Mns=mn_y, Mpl=mp_x, Mnl=mn_x)
        o_.update(edges={k_: round(-v_, 1) for k_, v_ in me_.items()}, w=round(wmax_ * 1000, 2), n=f_["p1"] - f_["p0"])
        o_["raw"] = dict(mx=round(max(d_[0] for d_ in _dg), 1), my=round(max(d_[1] for d_ in _dg), 1), mxy=round(max(abs(d_[2]) for d_ in _dg), 1),
                         at=[round(v_, 2) for v_ in max(_dg, key=lambda d_: d_[1])[3:]]) if _dg else {}
        o_ = {k_: (round(v_, 1) if isinstance(v_, float) else v_) for k_, v_ in o_.items()}; o_["stk"] = f_.get("stk", 1)
        p_ = _sfn.get(f_["id"])            # typical floors: the panel's envelope over the storeys (each moment / edge / deflection its largest)
        if p_:
            for q_ in ("Mps", "Mns", "Mpl", "Mnl", "w"): p_[q_] = max(p_[q_], o_[q_])
            p_["edges"] = {k_: max(p_["edges"][k_], o_["edges"][k_]) for k_ in p_["edges"]}; p_["nst"] = p_.get("nst", 1) + 1
        else: _sfn[f_["id"]] = o_
    if FEM_ON:
        _swf = {}
        for n_, wid_ in (_FM.get("plw") or {}).items():
            v_ = _swf.setdefault(wid_, [0.0, 0.0]); v_[0] += float(RF3["D"]["R"].get(n_, [0.0] * 6)[2]); v_[1] += float(RF3["L"]["R"].get(n_, [0.0] * 6)[2])
        _swf = {k_: [round(v_[0], 1), round(v_[1], 1)] for k_, v_ in _swf.items()}
        if set(_swf) != set(SW_FEM) or any(abs(_swf[k_][q_] - float(SW_FEM[k_][q_])) > 0.02 * max(abs(_swf[k_][q_]), 100.0) for k_ in _swf for q_ in (0, 1)):
            json.dump(dict(sig=FB_SIG, data=_swf), open(_SWFF, "w"), ensure_ascii=False); print("RERUN FEM slab loads on the walls into the wall design %s" % _swf)
        _ch_ = set(_sfn) != set(SLAB_FEM) or any(abs(_sfn[k_][q_] - SLAB_FEM[k_].get(q_, 0.0)) > 0.02 * max(_sfn[k_][q_], 20.0) for k_ in _sfn for q_ in ("Mps", "Mns", "Mpl", "Mnl"))
        if _ch_:
            json.dump(dict(sig=FB_SIG, data=_sfn), open(_SFF, "w"), ensure_ascii=False); print("RERUN FEM slab moments into the slab design (%d panels)" % len(_sfn))
    for nm_, d_ in _lat:
        for aD, aL, aE, cn in CODE[nm_ + "_combos"]:
            for sg in (1, -1):
                for se in ((1, -1) if ("Et" + d_) in cases and nm_ == "E" else (0,)):        # accidental torsion ±5 % (seismic, D3)
                    combos.append(("%s (%s%s%s)" % (cn, "+" if sg > 0 else "−", d_.upper(), "" if not se else (" e+" if se > 0 else " e−")),
                                   dict({"D": aD, "L": aL, nm_ + d_: aE * sg}, **({"Et" + d_: aE * sg * se} if se else {}), **({"Wu": aE} if nm_ == "W" and "Wu" in cases else {}))))
    def _comb(ei, key, cf):
        return sum(f_ * RF3[k_]["el"][ei][key] for k_, f_ in cf.items())
    # beams: envelope per design span ; ratio = frame moment / φMn of the bars chosen by the line method
    FB = []; _m3n = {}
    for bs, stk in [(bs, k_) for bs in BEAM_SPANS for k_ in ([None] + (list(range(2, NSTORY + 1)) if (LN[bs["line"]]["level"] == F and not EXPL) else []))]:
        eis = [ei for ei in _lineel.get(bs["line"] if stk is None else (bs["line"], stk), []) if _els[ei]["p0"] >= bs["x1"] - 1e-6 and _els[ei]["p1"] <= bs["x2"] + 1e-6]
        if not eis: continue
        if LN[bs["line"]]["mat"] != ST:          # envelope for the design (every building: 1-storey too): span +M, end −M at both supports, end shear
            eis_s = sorted(eis, key=lambda e_: _els[e_]["p0"])
            m3 = [max(max(_comb(ei, k, cf) for k in ("M0", "Mm", "M1")) for ei in eis for _n, cf in combos),
                  min(min(_comb(eis_s[0], "M0", cf) for _n, cf in combos), 0.0), min(min(_comb(eis_s[-1], "M1", cf) for _n, cf in combos), 0.0),
                  max(max(abs(_comb(eis_s[0], "V0", cf)), abs(_comb(eis_s[-1], "V0", cf))) for _n, cf in combos),
                  min(min(min(_comb(ei, k, cf) for k in ("M0", "Mm", "M1")) for ei in eis for _n, cf in combos), 0.0)]      # hogging anywhere in the span (e.g. propped by a stiff cantilever)
            sid_ = "%s-%d" % (bs["line"], bs["span_no"]); o_ = _m3n.get(sid_)
            _m3n[sid_] = m3 if not o_ else [max(o_[0], m3[0]), min(o_[1], m3[1]), min(o_[2], m3[2]), max(o_[3], m3[3]), min(o_[4] if len(o_) > 4 else 0.0, m3[4])]
        Mp_ = max(max(_comb(ei, k, cf) for k in ("M0", "Mm", "M1")) for ei in eis for _n, cf in combos)
        Mn_ = min(min(_comb(ei, k, cf) for k in ("M0", "Mm", "M1")) for ei in eis for _n, cf in combos)
        Tm_ = max(abs(_comb(ei, "T", cf)) for ei in eis for _n, cf in combos)
        rb = max(Mp_, 0) / bs["phiMn_bot"] if bs.get("phiMn_bot") else 0.0; rt = -min(Mn_, 0) / bs["phiMn_top"] if bs.get("phiMn_top") else 0.0
        FB.append(dict(line=bs["line"], span=bs["span_no"], storey=stk or ((LEV(LN[bs["line"]]) if EXPL else 1) if LN[bs["line"]]["level"] == F else NSTORY), mark=bs.get("group", bs.get("orig", "")), Mpos=Mp_, Mneg=Mn_, T=Tm_, Mpos_l=float(bs["Mpos"]), Mneg_l=float(min(bs["Mneg1"], bs["Mneg2"])),
                       phit=bs.get("phiMn_top", 0.0), phib=bs.get("phiMn_bot", 0.0), r=max(rb, rt), ok=max(rb, rt) <= 1.0 + 1e-6))
    # columns / pedestals: P and biaxial end moments ; same check as the line method (slenderness per axis, exact biaxial P-M)
    FC = []
    for c in _cols:
        if c not in _CS: continue
        cs_ = _CS[c]; segs = _colseg[c]
        for ped in (True, False):
            eis = [ei for ei in segs if _els[ei]["ped"] == ped]
            if not eis or (not ped and c in NO_UPPER) or (ped and c in PLANTED): continue
            best = None
            for cn, cf in combos:
                P_ = max(_comb(ei, "N", cf) for ei in eis)
                Mx_ = max(max(abs(sum(f_ * RF3[k_]["el"][ei]["f"][i] for k_, f_ in cf.items())) for i in (4, 10)) for ei in eis)
                My_ = max(max(abs(sum(f_ * RF3[k_]["el"][ei]["f"][i] for k_, f_ in cf.items())) for i in (5, 11)) for ei in eis)
                sec_ = cs_["psec"] if ped else cs_["sec"]; cur_ = cs_["pcurve"] if ped else cs_["curve"]; Lu = ped_h if ped else HC(c)
                tdx = (cs_["ptie"] if ped else cs_["tie"])[0]
                sl_, cap, rbx = col_check(sec_, max(P_, 1.0), My_, Mx_, Lu, None if ped else COLK(c), tdx)      # Mx_ (f4/f10) has its lever along y
                r_ = max(rbx, P_ / cur_["phiPnmax"])
                if best is None or r_ > best["r"]: best = dict(col=c, ped=ped, combo=cn, P=P_, Mx=Mx_, My=My_, Mc=sl_["Mc"], cap=cap, r=r_)
            best["r_line"] = cs_["ratio_p"] if ped else cs_["ratio_c"]; best["P_line"] = cs_["Pu_p"] if ped else cs_["Pu_c"]; best["M_line"] = cs_["Mped"] if ped else cs_["Mcol"]
            best["ok"] = best["r"] <= 1.0 + 1e-6; FC.append(best)
    # lateral cases alone (unfactored): per column segment the nodal force put in at its top, shear, end moments, axial ; per beam span end moments / shear
    for k_ in [n_ + d_ for n_, d_ in _lat]:
        fe_ = 1.0; dx_ = k_.endswith("x"); nod_ = (cases.get(k_) or {}).get("nodal") or {}      # raw case (E_FAC is in the combination factor, model lateral_forces.gamma)
        cl_ = {}
        for c in _cols:
            rows_ = []; sg_ = _colseg.get(c) or []
            for ii_, ei in enumerate(sg_):
                e_ = _els[ei]; f = RF3[k_]["el"][ei]["f"]; n2 = e_["n2"]; ap_ = nod_.get(n2)
                if D3:                   # diaphragm: the force the floor puts into the column at the top node = end forces of the segments below + above
                    iy_ = 1 if dx_ else 2; fa_ = RF3[k_]["el"][sg_[ii_ + 1]]["f"][iy_] if ii_ + 1 < len(sg_) else 0.0
                    ap_ = [0.0] * 6; ap_[0 if dx_ else 1] = float(f[6 + iy_]) + float(fa_)
                z0_, z1_ = float(_nodes[e_["n1"]][2]), float(_nodes[n2][2])
                V_ = float(f[1] if dx_ else f[2]); Mb_ = float(f[5] if dx_ else f[4]); Mt_ = float(f[11] if dx_ else f[10])
                rows_.append([round(z0_, 3), round(z1_, 3), round(float(ap_[0 if dx_ else 1]) * fe_, 1) if ap_ else 0.0, round(abs(V_) * fe_, 1), round(abs(Mb_) * fe_, 1), round(abs(Mt_) * fe_, 1), round(float(f[0]) * fe_, 1), bool(e_.get("ped"))])
            if rows_: cl_[c] = rows_
        bl_ = {}
        for (ln_, *stk_), eis in [((k2_ if isinstance(k2_, tuple) else (k2_,)), v2_) for k2_, v2_ in _lineel.items()]:
            if not eis: continue
            eis_s = sorted(eis, key=lambda e2_: _els[e2_]["p0"]); key_ = ln_ + ("@%d" % stk_[0] if stk_ else "")
            sp_ = sorted(p_ for _s, p_ in LN[ln_]["sups"]) if ln_ in LN else []; rw_ = []
            for x1_, x2_ in zip(sp_[:-1], sp_[1:]):           # per span: end moments (sign as solved, + sagging) and the largest shear
                es_ = [e2_ for e2_ in eis_s if _els[e2_]["p0"] >= x1_ - 1e-6 and _els[e2_]["p1"] <= x2_ + 1e-6]
                if not es_: continue
                rw_.append([round(x1_, 3), round(x2_, 3), round(float(RF3[k_]["el"][es_[0]]["M0"]) * fe_, 1), round(float(RF3[k_]["el"][es_[-1]]["M1"]) * fe_, 1),
                            round(max(abs(float(RF3[k_]["el"][e2_]["V0"])) for e2_ in es_) * fe_, 1)])
            if rw_: bl_[key_] = rw_
        LATF[k_] = dict(cols=cl_, beams=bl_)
    # ---- 3D frame results for the 3D page "ผลการวิเคราะห์" (Results): every load case, raw signs ; combinations rebuilt in the page
    _cn = [k_ for k_ in RF3 if not (k_.startswith("Et") and k_.endswith("0"))]; _rd = lambda v: round(float(v), 1)
    _fc = {}
    for c in _cols:
        sg_ = []
        for ei in _colseg.get(c) or []:
            e_ = _els[ei]
            sg_.append(dict(z0=round(float(_nodes[e_["n1"]][2]), 3), z1=round(float(_nodes[e_["n2"]][2]), 3), ped=bool(e_.get("ped")), n1=e_["n1"], n2=e_["n2"],
                            r={k_: [_rd(RF3[k_]["el"][ei]["f"][i]) for i in (0, 1, 2, 3, 4, 5, 10, 11)] for k_ in _cn}))      # N(+comp), Vx, Vy, T, Mx_b, My_b, Mx_t, My_t (Mx lever y = f4/f10)
        if sg_: _fc[c] = dict(x=round(cxy(c)[0], 3), y=round(cxy(c)[1], 3), s=sg_)
    _fb = {}
    for LK_, eis in _lineel.items():
        if not eis: continue
        ln_ = LK_[0] if isinstance(LK_, tuple) else LK_; l_ = LN.get(ln_)
        if not l_: continue
        eis_s = sorted(eis, key=lambda e2_: _els[e2_]["p0"]); sp_ = sorted(p_ for _s, p_ in l_["sups"]); spans_ = []
        z_ = float(_nodes[_els[eis_s[0]]["n1"]][2])
        for no_, (x1_, x2_) in enumerate(zip(sp_[:-1], sp_[1:]), 1):
            es_ = [e2_ for e2_ in eis_s if _els[e2_]["p0"] >= x1_ - 1e-6 and _els[e2_]["p1"] <= x2_ + 1e-6]
            if not es_: continue
            xs_ = [round(_els[e2_]["p0"] - x1_, 3) for e2_ in es_] + [round(x2_ - x1_, 3)]
            spans_.append(dict(no=no_, x1=round(x1_, 3), x2=round(x2_, 3), xs=xs_, r={k_: dict(M=[_rd(RF3[k_]["el"][e2_]["M0"]) for e2_ in es_] + [_rd(RF3[k_]["el"][es_[-1]]["M1"])],
                                                                                         Mm=[_rd(RF3[k_]["el"][e2_]["Mm"]) for e2_ in es_],
                                                                                         V=[_rd(RF3[k_]["el"][e2_]["V0"]) for e2_ in es_], T=[_rd(RF3[k_]["el"][e2_]["T"]) for e2_ in es_],
                                                                                         N=[_rd(RF3[k_]["el"][e2_]["N"]) for e2_ in es_]) for k_ in _cn}))
        if spans_: _fb[ln_ + ("@%d" % LK_[1] if isinstance(LK_, tuple) else "")] = dict(line=ln_, o=l_["orient"], f=round(l_["fixed"], 3), z=round(z_, 3), steel=l_["mat"] == ST, sp=spans_)
    _nmap = {}
    for c, d_ in _fc.items():
        if d_["s"] and c not in PLANTED: _nmap[d_["s"][0]["n1"]] = c
    for wsid_, (wx_, wy_, wl_) in WALL_SUPS.items():
        for n_, (x_, y_, z2_) in enumerate(_nodes):
            if abs(x_ - wx_) < 1e-3 and abs(y_ - wy_) < 1e-3 and n_ in _supp: _nmap.setdefault(n_, wsid_ + "@%.2f" % z2_)
    _fr = {}
    for n_ in sorted(set(n2_ for k_ in _cn for n2_ in RF3[k_].get("R", {}))):
        x_, y_, z2_ = _nodes[n_]
        _fr[str(n_)] = dict(id=_nmap.get(n_, "N%d" % n_), x=round(float(x_), 3), y=round(float(y_), 3), z=round(float(z2_), 3), r={k_: [_rd(v_) for v_ in RF3[k_]["R"].get(n_, [0] * 6)] for k_ in _cn})
    _fd = {}
    for c, d_ in _fc.items():
        ns_ = [d_["s"][0]["n1"]] + [q_["n2"] for q_ in d_["s"]]
        _fd[c] = [[round(float(_nodes[n_][2]), 3)] + [[round(float(RF3[k_]["U"][6 * n_ + i]) * 1000.0, 2) for i in (0, 1, 2)] for k_ in _cn] for n_ in ns_]     # mm
    for d_ in _fc.values():
        for q_ in d_["s"]: q_.pop("n1", None); q_.pop("n2", None)
    FRES = dict(cases=_cn, combos=[dict(n=n_, f={k2_: round(float(v2_), 4) for k2_, v2_ in cf.items()}) for n_, cf in combos], cols=_fc, beams=_fb, react=_fr, disp=_fd,
                names={str(k_): v_ for k_, v_ in LEVNAME.items()} if EXPL else {})
    # ---- D3: frame lateral forces back into the column and wall design (next pass, RERUN when they change > 2 %)
    if D3:
        _wseg = _FM.get("wallseg") or {}
        def _cc(ei, k_, se=0):
            f_ = RF3[k_]["el"][ei]["f"]
            if se and ("Et" + k_[1]) in RF3: f_ = f_ + se * RF3["Et" + k_[1]]["el"][ei]["f"]
            return f_
        c3_ = {}
        for c in _cols:
            segs_ = _colseg.get(c) or []; cs_ = [ei for ei in segs_ if not _els[ei].get("ped")]; ps_ = [ei for ei in segs_ if _els[ei].get("ped")]
            o_ = {}
            for nm_, d_ in _lat:
                vs_ = []
                for se in ((1, -1) if nm_ == "E" and ("Et" + d_) in RF3 else (0,)):
                    fc_ = [_cc(ei, nm_ + d_, se) for ei in cs_]; fp_ = [_cc(ei, nm_ + d_, se) for ei in ps_]
                    vs_.append([round(abs(float(fc_[0][0])) if fc_ else 0.0, 1), round(max([max(abs(f_[5]), abs(f_[11])) for f_ in fc_] or [0.0]), 1), round(max([max(abs(f_[4]), abs(f_[10])) for f_ in fc_] or [0.0]), 1),
                                round(abs(float(fp_[0][0])) if fp_ else 0.0, 1), round(max([max(abs(f_[5]), abs(f_[11])) for f_ in fp_] or [0.0]), 1), round(max([max(abs(f_[4]), abs(f_[10])) for f_ in fp_] or [0.0]), 1)])
                o_.setdefault(nm_, {})[d_] = vs_
            if o_: c3_[c] = o_
        s3_ = {}
        for g_ in SW_LEGS:
            eis_ = _wseg.get(g_["id"]) or []
            if not eis_: continue
            ip_ = 1 if g_["orient"] == "x" else 2; im_ = (5, 11) if g_["orient"] == "x" else (4, 10)      # in-plane shear / moment of the leg
            o_ = {}
            for nm_ in ("E", "W"):
                ks_ = [nm_ + d_ for n2_, d_ in _lat if n2_ == nm_]
                if not ks_: continue
                best_ = None
                for k_ in ks_:
                    for se in ((1, -1) if nm_ == "E" and ("Et" + k_[1]) in RF3 else (0,)):
                        fs_ = [_cc(ei, k_, se) for ei in eis_]
                        st_ = [abs(float(f_[ip_])) for f_ in fs_]; Mb_ = abs(float(fs_[0][im_[0]]))
                        f0_ = [RF3[k_]["el"][ei]["f"] for ei in eis_]; M0_ = abs(float(f0_[0][im_[0]]))
                        Nb_ = abs(float(fs_[0][0]))                   # axial from the lateral load (flange action of a core, overturning)
                        if best_ is None or st_[0] > best_[0]: best_ = [st_[0], Mb_, M0_, st_, 0.0]
                        best_[4] = max(best_[4], Nb_)
                o_[nm_] = [round(best_[0], 1), round(best_[1], 1), round(best_[2], 1)]; o_["st" + nm_] = [round(v_, 1) for v_ in best_[3]]; o_["N" + nm_] = round(best_[4], 1)
            s3_[g_["id"]] = o_
        def _chg(a_, b_):
            if set(a_) != set(b_): return True
            fa_ = json.dumps(a_, sort_keys=True); fb_ = json.dumps(b_, sort_keys=True)
            if fa_ == fb_: return False
            va_ = [float(x_) for x_ in re.findall(r"-?\d+\.?\d*", fa_)]; vb_ = [float(x_) for x_ in re.findall(r"-?\d+\.?\d*", fb_)]
            if len(va_) != len(vb_): return True
            mx_ = max([abs(x_) for x_ in va_ + vb_] or [1.0])
            return any(abs(x_ - y_) > 0.02 * max(abs(x_), abs(y_), 0.05 * mx_) for x_, y_ in zip(va_, vb_))
        if _chg(c3_, COL3D):
            json.dump(dict(sig=FB_SIG, data=c3_), open(_C3F, "w")); print("RERUN 3D frame lateral forces into the column design (%d columns)" % len(c3_))
        if s3_ and _chg(s3_, SW3D):
            json.dump(dict(sig=FB_SIG, data=s3_), open(_S3F, "w")); print("RERUN 3D frame forces into the wall design (%d legs)" % len(s3_))
        FRAME_LAT = dict(cols=c3_, walls=s3_)
        # torsional irregularity (มยผ. 1301/1302-61 ตาราง 1ก/1ข): storey drift at the plan edges with accidental torsion (Ax = 1) ;
        # δmax > 1.2 δavg → irregular, Ax = (δmax / 1.2δavg)² (eq. 3.5-2), 1 ≤ Ax ≤ 3 (ASCE 7 12.8.4.3) on the accidental torsion of that level
        TORS3D[:] = []; ax_new = {}
        # Ax applies in design categories ค / ง (as ASCE 7-16 12.8.4.3: SDC C–F) ; par.ax_all = true applies it in every category
        _ax_on = bool(PAR.get("ax_all")) or str(((SEISR.get("sdc") or {}).get("cat")) or "") in ("ค", "ง")
        if SEISR.get("on"):
            zl_ = [GEO["floor_top"]] + list(_FM_LZ)
            for d_ in ("x", "y"):
                k_, kt_ = "E" + d_, "Et" + d_ + "0"
                if k_ not in RF3 or kt_ not in RF3: continue
                i_ = 0 if d_ == "x" else 1
                _dzs = {round(q_["z"], 3) for q_ in (_FM.get("dia") or [])}
                for j_ in range(len(zl_) - 1):
                    z0_, z1_ = zl_[j_], zl_[j_ + 1]; worst_ = None
                    if round(z1_, 3) not in _dzs: continue          # flexible diaphragm: no torsional-irregularity rule
                    for se in (1, -1):
                        u_ = lambda n_: RF3[k_]["U"][6 * n_ + i_] + se * RF3[kt_]["U"][6 * n_ + i_]
                        dr_ = []; dl_ = []
                        for c in _cols:
                            n0_ = _nkey_get(c, z0_); n1_ = _nkey_get(c, z1_)
                            if n1_ is None: continue
                            dl_.append(abs(u_(n1_)))
                            if n0_ is not None: dr_.append(abs(u_(n1_) - u_(n0_)))
                        if len(dr_) < 2: continue
                        dmax_, dmin_ = max(dr_), min(dr_); davg_ = (dmax_ + dmin_) / 2.0
                        Lmax_, Lmin_ = max(dl_), min(dl_); Lavg_ = (Lmax_ + Lmin_) / 2.0
                        r_ = dmax_ / davg_ if davg_ > 1e-12 else 1.0
                        if worst_ is None or r_ > worst_["ratio"]:
                            worst_ = dict(dir=d_, st=j_ + 1, z=z1_, dmax=dmax_ * 1000, davg=davg_ * 1000, ratio=r_, e="e+" if se > 0 else "e−",
                                          Ax=min(3.0, max(1.0, (Lmax_ / (1.2 * Lavg_)) ** 2)) if (r_ > 1.2 + 1e-9 and Lavg_ > 1e-12) else 1.0)
                    if worst_:
                        worst_["type"] = "1ข (รุนแรง)" if worst_["ratio"] > 1.4 + 1e-9 else ("1ก" if worst_["ratio"] > 1.2 + 1e-9 else "-")
                        TORS3D.append(worst_)
                        worst_["applied"] = _ax_on
                        if _ax_on and worst_["Ax"] > 1.0 + 1e-6: ax_new.setdefault(d_, {})["%.3f" % z1_] = round(worst_["Ax"], 3)
            if ax_new != AX3D:
                json.dump(dict(sig=FB_SIG, data=ax_new), open(_AX3F, "w")); print("RERUN torsional amplification Ax on the accidental torsion:", ax_new)
            _irr = [t_ for t_ in TORS3D if t_["ratio"] > 1.2 + 1e-9]
            if _irr:
                _w = max(_irr, key=lambda t_: t_["ratio"])
                EDIT_LOG.append("ความไม่สม่ำเสมอเชิงบิด %s: Δmax/Δavg สูงสุด %.2f (ชั้น %d แรงแนว %s) ; Ax %s" % (_w["type"], _w["ratio"], _w["st"], _w["dir"].upper(),
                    ("ใช้กับแรงบิดโดยบังเอิญแล้ว (สูงสุด %.2f)" % max(t_["Ax"] for t_ in _irr)) if _ax_on else "= 1.0 (ประเภทการออกแบบ %s — ตั้ง par.ax_all เพื่อใช้ Ax)" % ((SEISR.get("sdc") or {}).get("cat") or "-")))
        # storey drift from the frame (column nodes, every storey, e± for seismic) — replaces the column-only estimate of drift_chk (D3)
        for R_, nm_ in ((SEISR, "E"), (WINDR, "W")):
            if not R_.get("on") or not R_.get("drift"): continue
            Cd_, Ie_ = (R_["drift"].get("Cd", 1.0), R_["drift"].get("Ie", 1.0)) if nm_ == "E" else (1.0, 1.0)
            zl_ = [GEO["floor_top"]] + list(_FM_LZ)
            rows_ = []
            for j_ in range(len(zl_) - 1):
                z0_, z1_ = zl_[j_], zl_[j_ + 1]; H_ = z1_ - z0_; best_ = dict(x=(0.0, ""), y=(0.0, ""))
                for c in _cols:
                    n0_ = _nkey_get(c, z0_); n1_ = _nkey_get(c, z1_)
                    if n0_ is None or n1_ is None: continue
                    for d_ in ("x", "y"):
                        k_ = nm_ + d_
                        if k_ not in RF3: continue
                        i_ = 0 if d_ == "x" else 1
                        for se in ((1, -1) if nm_ == "E" and ("Et" + d_) in RF3 else (0,)):
                            u_ = lambda n_: RF3[k_]["U"][6 * n_ + i_] + (se * RF3["Et" + d_]["U"][6 * n_ + i_] if se else 0.0)
                            dd_ = abs(u_(n1_) - u_(n0_)) * 1000.0 * Cd_ / Ie_
                            if dd_ > best_[d_][0]: best_[d_] = (dd_, c)
                lim_ = H_ * 1000 / 500.0 if nm_ == "W" else H_ * 1000 * (0.010 if Ie_ >= 1.4 else (0.015 if Ie_ >= 1.2 else 0.020))
                rows_.append(dict(kind=nm_, H=H_, dx=float(best_["x"][0]), cx=best_["x"][1], dy=float(best_["y"][0]), cy=best_["y"][1], lim=lim_, Cd=Cd_, Ie=Ie_,
                                  ok=bool(max(best_["x"][0], best_["y"][0]) <= lim_ + 1e-6), src="frame3d"))
            if rows_:
                R_["drift"] = rows_[0]; R_["drift_frame"] = rows_
                for j_, s2_ in enumerate(R_.get("stories") or []):
                    if j_ < len(rows_): s2_["drift"] = rows_[j_]
                if nm_ == "E": R_["drift_st_ok"] = all(r_["ok"] for r_ in rows_)
        # columns / pedestals over capacity in the frame check (same forces the design now uses, exact biaxial) → next candidate size (auto columns only)
        cm_ = dict(COLMIN3D)
        for b_ in FC:
            if b_["ok"] or b_["col"] in COLEDIT or b_["col"] not in _CS: continue
            ci_ = int(_CS[b_["col"]].get("cand", 0)) + 1
            if ci_ < len(CANDS_OF(b_["col"])) and cm_.get(b_["col"], 0) < ci_: cm_[b_["col"]] = ci_
        if cm_ != COLMIN3D:
            json.dump(dict(sig=FB_SIG, data=cm_), open(_CM3F, "w")); print("RERUN columns up-sized by the 3D frame check:", {k_: v_ for k_, v_ in cm_.items() if COLMIN3D.get(k_) != v_})
    _du = max(abs(RF3["D"]["U"][2::6]).max(), 0.0)
    # Ω0·E for the beams that support planted (discontinuous) columns — seismic only
    FOM = []
    if SEISR.get("on") and PLANTED and any(k_.startswith("E") for k_ in cases):
        _om = SEISR["Omega0"]; _cbo = []
        for aD, aL, aE, cn in CODE["E_combos"]:
            for d_ in "xy":
                for sg in (1, -1): _cbo.append(("%s Ω0 (%s%s)" % (cn.replace("1.0E", "Ω0E").replace("1.4E", "1.4Ω0E"), "+" if sg > 0 else "−", d_.upper()), {"D": aD, "L": aL, "E" + d_: aE * _om * sg}))
        for bs in BEAM_SPANS:
            l_ = LN[bs["line"]]
            if l_["level"] != F: continue
            pc_ = [c_ for c_ in PLANTED if c_ in COLS and abs((cxy(c_)[1] if l_["orient"] == "x" else cxy(c_)[0]) - l_["fixed"]) < 0.02
                   and bs["x1"] - 1e-6 <= (cxy(c_)[0] if l_["orient"] == "x" else cxy(c_)[1]) <= bs["x2"] + 1e-6]       # planted column standing on this span
            if not pc_: continue
            eis = [ei for ei in _lineel.get(bs["line"], []) if _els[ei]["p0"] >= bs["x1"] - 1e-6 and _els[ei]["p1"] <= bs["x2"] + 1e-6]
            if not eis: continue
            Mp_ = max(max(_comb(ei, k, cf) for k in ("M0", "Mm", "M1")) for ei in eis for _n, cf in _cbo)
            Mn_ = min(min(_comb(ei, k, cf) for k in ("M0", "Mm", "M1")) for ei in eis for _n, cf in _cbo)
            Vm_ = max(abs(_comb(ei, "V0", cf)) for ei in eis for _n, cf in _cbo)
            rb = max(Mp_, 0) / bs["phiMn_bot"] if bs.get("phiMn_bot") else 0.0; rt = -min(Mn_, 0) / bs["phiMn_top"] if bs.get("phiMn_top") else 0.0
            FOM.append(dict(line=bs["line"], span=bs["span_no"], cols=pc_, Mpos=Mp_, Mneg=Mn_, V=Vm_, phib=bs.get("phiMn_bot", 0.0), phit=bs.get("phiMn_top", 0.0), r=max(rb, rt), ok=max(rb, rt) <= 1.0 + 1e-6))
    # compatibility torsion back to the beam design: spans whose 3D torque exceeds φTth (rerun until the map is stable)
    _bsx = {"%s-%d" % (b_["line"], b_["span_no"]): b_ for b_ in BEAM_SPANS}
    _t3n = {}
    for f_ in FB:
        sid_ = "%s-%s" % (f_["line"], f_["span"]); b_ = _bsx.get(sid_)
        if b_ and (b_.get("TD") or {}).get("phiTth") and f_["T"] > b_["TD"]["phiTth"] + 1e-6: _t3n[sid_] = max(_t3n.get(sid_, 0.0), round(f_["T"], 1))
        f_["T_th"] = (b_.get("TD") or {}).get("phiTth", 0.0) if b_ else 0.0; f_["T_des"] = b_.get("Tu", 0.0) if b_ else 0.0
    if set(_t3n) != set(TOR3D) or any(abs(_t3n[k_] - float(TOR3D[k_])) > 0.02 * max(_t3n[k_], 1.0) for k_ in _t3n):
        json.dump(_t3n, open(_T3F, "w")); print("RERUN 3D torsion into the beam design:", _t3n)
    if True:
        _m3r = {k_: [round(v_, 1) for v_ in vv] for k_, vv in _m3n.items()}
        if set(_m3r) != set(MOM3D) or any(max(abs(a_ - b_) for a_, b_ in zip(_m3r[k_], MOM3D[k_])) > 0.02 * max(max(abs(v_) for v_ in _m3r[k_]), 50.0) for k_ in _m3r):
            json.dump(dict(sig=FB_SIG, data=_m3r), open(_M3F, "w"), ensure_ascii=False); print("RERUN 3D frame beam moments into the beam design (%d spans)" % len(_m3r))
    print("FRAME3D ΣRz D=%.1f L=%.1f kg (%s, plates %d)" % (sum(v_[2] for v_ in RF3["D"]["R"].values()), sum(v_[2] for v_ in RF3["L"]["R"].values()), ANALYSIS, len(_FM.get("plates") or [])))
    if _FM.get("fem"):                  # plates carry q·A of each panel ; the tributary method misses the share of a slab edge with no beam under it
        _qa = {k_: sum((f_["x"][1] - f_["x"][0]) * (f_["y"][1] - f_["y"][0]) * f_["q" + k_] for f_ in _FM["fem"]) for k_ in ("D", "L")}
        print("FEM plates q·A − tributary: D=%.1f L=%.1f kg" % (_qa["D"] - _FM["femtrib"]["D"], _qa["L"] - _FM["femtrib"]["L"]))
    FRAME3D = dict(on=True, nn=len(_nodes), ne=len(_els), t=_t1 - _t0, analysis=("fem" if FEM_ON else "frame"), plates=len(_FM.get("plates") or []), combos=[c_[0] for c_ in combos], beams=FB, cols=FC, tor3d=_t3n, omega=FOM, mom3d=MOM3D,
                   ok=all(b_["ok"] for b_ in FB) and all(c_["ok"] for c_ in FC) and all(o_["ok"] for o_ in FOM), dz_D=_du, lateral=[n_ + d_ for n_, d_ in _lat])
    EDIT_LOG.append("โครงข้อแข็ง 3 มิติ (ตรวจสอบ): %d จุดต่อ %d ชิ้นส่วน ; คาน %d ช่วง (ไม่ผ่าน %d), เสา/ตอม่อ %d (ไม่ผ่าน %d)" % (
        len(_nodes), len(_els), len(FB), sum(1 for b_ in FB if not b_["ok"]), len(FC), sum(1 for c_ in FC if not c_["ok"])))
except Exception as _e:
    import traceback; traceback.print_exc(); FRAME3D = dict(on=False, err=str(_e))

# ---------------------------------------------------------------- SEISMIC DETAILING (มยผ. 1301/1302-61 ข้อ 5.2.6–5.2.7) — twins imfBeamJ / imfColJ in viewer_tpl.html
#   R = 5 (โครงต้านแรงดัดความเหนียวปานกลาง): beams 5.2.7.3, columns 5.2.7.4, design shear 5.2.7.2.1 (from the nominal moment strengths)
#   R = 3 (ธรรมดา) in category ข: ≥ 2 bars top and bottom (5.2.6 ก — always met: min 2 bars) ; short columns (clear height / long side ≤ 5) → shear per 5.2.7.2 (5.2.6 ข)
def _mn(As, b, d): a = As * fy / (0.85 * fc * b); return As * fy * (d - a / 2) / 100.0           # nominal moment (kg-m)
def _sv(Ve, Vc, Av, d, smax):
    """stirrup / tie spacing for the design shear Ve (≥ 5 cm, multiple of 2.5 cm) and whether the section can carry it (Vs ≤ 2.1√fc'·b·d is checked by the caller)"""
    need = Ve / PHI_V - Vc
    sv = Av * fys * d / need if need > 1e-9 else 1e9
    return max(5.0, math.floor(min(smax, sv) / 2.5 + 1e-9) * 2.5), sv, need
def imf_beam(s):
    sd = s["sd"] / 10.0; bars = [s["top"], s["bot"]] + [x for x in (s["top2"], s["bot2"]) if x[0] > 0]; dbmin = min(x[1] for x in bars) / 10.0
    AsT, dT, _ = face_d(s["h"], s["top"], s["top2"], ds=sd); AsB, dB, _ = face_d(s["h"], s["bot"], s["bot2"], ds=sd)
    AsT1, dT1, _ = face_d(s["h"], s["top"], None, False, ds=sd); AsB1, dB1, _ = face_d(s["h"], s["bot"], None, False, ds=sd)
    d = min(dB, dT); req = min(d / 4.0, 8 * dbmin, 24 * sd, 30.0)
    s_mid = s["stir"].get("s2") or s["stir"]["s"]; MnT, MnB1, MnT1 = _mn(AsT, s["b"], dT), _mn(AsB1, s["b"], dB1), _mn(AsT1, s["b"], dT1)
    Ln = max(s["L"] - 0.20, 0.5); gfac = max(max(aD / KD, (aL / KL) if KL else 0.0) for aD, aL, aE, nm in CODES[STD]["E_combos"])
    Ve = (MnT + MnB1) / Ln + gfac * s["Vu"]; Av = s.get("nl", 2) * BAR_A[s["sd"]]; Vc = 0.53 * math.sqrt(fc) * s["b"] * d
    s_end, sv, need = _sv(Ve, Vc, Av, d, req); phVn = PHI_V * (Vc + Av * fys * d / s_end)
    ck = [("s_end", s_end <= req + 1e-6 and Ve <= phVn + 1e-6 and need <= 2.1 * math.sqrt(fc) * s["b"] * d + 1e-6,
           "ปลอกช่วงปลายคาน 2h = %.0f ซม. @%.1f ซม. (≤ min(d/4, 8db, 24ds, 30) = %.1f ; รับ Ve = (Mn− + Mn+)/Ln + wuLn/2 = %s ≤ φVn %s กก.) ปลอกแรก ≤ 5 ซม. (5.2.7.2.1, 5.2.7.3.2)" % (
               2 * s["h"], s_end, req, "{:,.0f}".format(Ve), "{:,.0f}".format(phVn))),
          ("s_mid", s_mid <= d / 2.0 + 1e-6, "ปลอกช่วงกลาง @%.1f ≤ d/2 = %.1f ซม. (5.2.7.3.3)" % (s_mid, d / 2.0)),
          ("m_face", MnB1 >= MnT / 3.0 - 1e-6, "Mn+ ที่ผิวเสา %s ≥ Mn−/3 = %s กก.-ม. (5.2.7.3.1)" % ("{:,.0f}".format(MnB1), "{:,.0f}".format(MnT / 3.0))),
          ("m_any", min(MnT1, MnB1) >= max(MnT, MnB1) / 5.0 - 1e-6, "Mn ทุกหน้าตัด (เหล็กต่อเนื่อง) %s ≥ Mn,max/5 = %s กก.-ม. (5.2.7.3.1)" % ("{:,.0f}".format(min(MnT1, MnB1)), "{:,.0f}".format(max(MnT, MnB1) / 5.0)))]
    ck = [(k_, bool(o_), t_) for k_, o_, t_ in ck]
    return dict(s_end=s_end, s_req=req, l_end=2 * s["h"], Ve=Ve, phVn=phVn, checks=ck, ok=all(c_[1] for c_ in ck))
def col_mn(b, h, n, db, Pu, td=6):
    """nominal moment strength Mn (φ = 1, kg-m) of a column at axial load Pu (kg) — layers as col_section_capacity ; bisection on the neutral axis (twin colMnJ)"""
    As_t = n * BAR_A[db]; dp = 2.5 + td / 10.0 + db / 20.0
    lay = col_layers(b, h, n, db, td / 10.0, 2.5)
    def PM(c):
        a = min(b1 * c, h); Cc = 0.85 * fc * a * b; P = Cc; M = Cc * (h / 2 - a / 2)
        for y, A in lay:
            fs = max(-fy, min(fy, 0.003 * (c - y) / c * MAT["Es"])); fs = fs - 0.85 * fc if (y < a and fs > 0) else fs; P += fs * A; M += fs * A * (h / 2 - y)
        return P, M
    lo, hi = 0.05, 5.0 * h
    if PM(hi)[0] < Pu: return 0.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if PM(mid)[0] < Pu: lo = mid
        else: hi = mid
    return max(PM((lo + hi) / 2)[1], 0.0) / 100.0
def imf_col(sec_, td, ts_cm, Hc, capU, Pu, ped=False, imf=True, V2E=None, tp="S"):
    b, h, n, db = sec_["b"], sec_["h"], sec_["n"], sec_["db"]; dt = td / 10.0
    req = min(8 * db / 10.0, 24 * dt, min(b, h) / 2.0, 30.0) if imf else ts_cm
    l0 = max(Hc * 100 / 6.0, max(b, h), 50.0)
    rho = n * BAR_A[db] / (b * h) * 100; Mn = col_mn(max(b, h), min(b, h), n, db, Pu, td); Vcap = 2 * Mn / max(Hc, 0.3)
    Ve = min(Vcap, V2E) if V2E is not None else Vcap;         # 5.2.7.2: ไม่น้อยกว่า 5.2.7.2.1 (จากกำลังโมเมนต์) หรือ 5.2.7.2.2 (แรงแผ่นดินไหว × 2) ข้อใดข้อหนึ่ง → ใช้ค่าที่น้อยกว่า
    dd = 0.8 * max(b, h); bw = min(b, h)
    Vc = 0.53 * math.sqrt(fc) * bw * dd; Av = tie_legs(tp, sec_) * BAR_A[td]
    s0, sv, need = _sv(Ve, Vc, Av, dd, req); phVn = PHI_V * (Vc + Av * fys * dd / s0)
    vok = Ve <= phVn + 1e-6 and need <= 2.1 * math.sqrt(fc) * bw * dd + 1e-6
    zone = ("ช่วง l0 = %.0f ซม. จากผิวข้อต่อ" % l0) if (imf and not (ped and l0 >= Hc * 100 / 2.0)) else "ตลอดความสูง"
    ck = [("s0", s0 <= req + 1e-6 and vok, "ปลอก%s %s @%.1f ซม. (%sรับ Ve = min(2Mn/Hc %s, แรงจากชุดรวมที่ E × 2 %s) = %s ≤ φVn %s กก.) (%s)" % (
               "ตอม่อ" if ped else "เสา", zone, s0, ("≤ min(8db, 24dt, b/2, 30) = %.1f ; " % req) if imf else "", "{:,.0f}".format(Vcap), "-" if V2E is None else "{:,.0f}".format(V2E), "{:,.0f}".format(Ve), "{:,.0f}".format(phVn), "5.2.7.2.1, 5.2.7.4.1–2" if imf else "5.2.6 ข, 5.2.7.2.1"))]
    if imf: ck += [("s_mid", ts_cm <= 2 * s0 + 1e-6 or zone == "ตลอดความสูง", "ปลอกช่วงกลาง @%.1f ≤ 2s0 = %.1f ซม. (5.2.7.4.5)" % (ts_cm, 2 * s0)),
                   ("rho", 1.0 - 1e-6 <= rho <= 6.0 + 1e-6, "ρ = %.2f%% อยู่ในช่วง 1–6%% (5.2.7.4.6)" % rho)]
    ck = [(k_, bool(o_), t_) for k_, o_, t_ in ck]
    return dict(s0=s0, s_req=req, l0=l0, zone=zone, rho=rho, Ve=Ve, Vcap=Vcap, V2E=V2E, phVn=phVn, checks=ck, ok=all(c_[1] for c_ in ck), ped=ped)
SEIS_DET = dict(on=False)
if SEISR.get("on") and SEISR["sdc"]["cat"] != "ก":
    _imf = SEISR.get("imf"); _cat = SEISR["sdc"]["cat"]; SEIS_DET = dict(on=True, imf=_imf, cat=_cat, beams={}, cols={}, peds={})
    for s_ in BEAM_SPANS:
        if _imf and s_["level"] in (F, Rf, MID) and not s_.get("cant"): s_["imf"] = imf_beam(s_); SEIS_DET["beams"]["%s-%d" % (s_["line"], s_["span_no"])] = s_["imf"]
    def _v2e(c_, Mg, H_):            # 5.2.7.2.2: shear from the E combinations with E doubled = gravity end-moment shear + 2·aE·Vi (story shear share of the column)
        v_ = SEISR["Vi"].get(c_["id"]); vi = max(v_["x"], v_["y"]) if v_ else 0.0
        return max((aD / KD) * 2 * Mg / max(H_, 0.3) + 2 * aE * vi for aD, aL, aE, nm in CODE["E_combos"])
    for c_ in COLUMNS:
        if _imf and c_["upper"]: c_["imf"] = imf_col(c_["sec"], c_["tie"][0], c_["tie"][1] * 100, HC(c_["id"]), c_["capU_c"], c_["Pu_c"], V2E=_v2e(c_, max(c_["Mx"], c_["My"]), HC(c_["id"])), tp=c_["tp"]); SEIS_DET["cols"][c_["id"]] = c_["imf"]
        _ps = c_["psec"]
        if not c_["planted"] and (_imf or ped_h * 100 / max(_ps["b"], _ps["h"]) <= 5.0):      # pedestal = short column (5.2.6 ข) or IMF column
            c_["imf_p"] = imf_col(_ps, c_["ptie"][0], c_["ptie"][1] * 100, ped_h, c_["capU_p"], c_["Pu_p"], ped=True, imf=_imf, V2E=_v2e(c_, max(c_["Mpx"], c_["Mpy"]), ped_h), tp=c_["ptp"])
            SEIS_DET["peds"][c_["id"]] = c_["imf_p"]
    # column / pedestal that cannot carry the capacity-design shear even at the closest ties → one size wider next pass (auto columns only)
    _bw = {}
    for c_ in COLUMNS:
        if c_["id"] in COLEDIT or c_.get("ped_edited"): continue
        for k_ in ("imf", "imf_p"):
            q_ = c_.get(k_)
            if q_ and not q_.get("ok", True) and q_.get("Ve", 0) > q_.get("phVn", 1e18):
                _bw[c_["id"]] = max(_bw.get(c_["id"], 0), min(c_["sec"]["b"], c_["sec"]["h"]) + 5)
    if _bw:
        _hw2 = dict(_fb_load(_HWF)); _ch = {k_: v_ for k_, v_ in _bw.items() if v_ > int(_hw2.get(k_, 0))}
        if _ch:
            _hw2.update(_ch); json.dump(dict(sig=FB_SIG, data=_hw2), open(_HWF, "w")); print("RERUN columns widened for the capacity-design shear:", _ch)
    SEIS_DET["ok"] = all(v["ok"] for g in ("beams", "cols", "peds") for v in SEIS_DET[g].values())
    EDIT_LOG.append("รายละเอียดต้านแผ่นดินไหว (ประเภท %s, %s): คาน %d ช่วง, เสา %d, ตอม่อ %d — ไม่ผ่าน %d" % (_cat, "ความเหนียวปานกลาง ข้อ 5.2.7" if _imf else "โครงธรรมดา ข้อ 5.2.6",
        len(SEIS_DET["beams"]), len(SEIS_DET["cols"]), len(SEIS_DET["peds"]), sum(1 for g in ("beams", "cols", "peds") for v in SEIS_DET[g].values() if not v["ok"])))
# ---------------------------------------------------------------- STEEL CONNECTIONS (steelconn.py): rafter seats, post bases, steel beams on column tops / into column sides, purlin cleats
CONNS = []
try:
    import steelconn as SCN
    _C = SCN.Conn(STEEL_METHOD, MAT["fc"]); _CO = {k: (v or {}) for k, v in (EDITS.get("conn") or {}).items()}      # user values per connection type (3D page)
    _dims = lambda sec: (sprops(sec)["B"], sprops(sec)["H"]) if isinstance(sec, Sec) else (float(sec[0]), float(sec[1]))
    if SCOPE_ROOF and ROOF_EDIT.get("type") not in ("flat", "none") and "rafter" in STEEL:
        _rl = [l for l in LN.values() if l["level"] == Rf]; _rc_rl = [l for l in _rl if l["mat"] != ST]
        _bw = min((l["b_"] * 100 for l in _rc_rl), default=None) or min((_dims(STEEL_SEC[l["marks"][0]])[0] for l in _rl if l["mat"] == ST), default=10.0)
        _T = next((m_["R"] for m_ in UPLIFT.get("members", []) if m_["key"] == "rafter"), 0.0)
        _cs = SCN.seat(_C, "ฐานจันทันบนคานหลังคา" + (" ค.ส.ล." if _rc_rl else "เหล็ก (เชื่อมกับปีกบน)"), STEEL["rafter"]["V"], _T, _bw, *_dims(STEEL["rafter"]["sec"]), ov=_CO.get("rafter_seat"), weld_only=not _rc_rl)
        CONNS.append(dict(_cs, key="rafter_seat"))
        if "post" in STEEL and STEEL["post"].get("P", 0) > 1:
            CONNS.append(dict(SCN.seat(_C, "ฐานดั้ง (CS) บนคาน", STEEL["post"]["P"], 0.0, _bw, *_dims(STEEL["post"]["sec"]), ov=_CO.get("post_base")), key="post_base"))
        if "purlin" in STEEL: CONNS.append(dict(SCN.cleat(_C, "แปยึดจันทัน (ฉากยึด)", STEEL["purlin"]["V"], _dims(STEEL["purlin"]["sec"])[1], ov=_CO.get("purlin_cleat")), key="purlin_cleat"))
        if UPLIFT.get("on") and UPLIFT.get("anchor"):        # keep the uplift anchor summary consistent with the seat design
            a_ = CONNS[0].get("anchor")
            if a_: UPLIFT["anchor"].update(n=a_["n"], Tb=a_["Tb"] / a_["n"], d=a_["d"], ok=CONNS[0]["ok"], emb=a_["hef"])
    _top = [x for x in STEEL_LINES if x.get("level") == Rf]
    if _top:                                                # steel beams resting on column tops: bearing plate + anchors (no moment)
        Vm = max(x["V"] for x in _top); _cb = min(c["sec"]["b"] for c in COLUMNS if c["upper"]) if COLUMNS else 20
        mk_ = max(_top, key=lambda x: x["V"]); B_, H_ = _dims(STEEL_SEC[mk_["mark"]])
        _kD, _kW = UPLIFT.get("kD", 0.6), UPLIFT.get("kW", 1.0)
        _tcs = {sid for x in _top if x.get("line") in LN for sid, _p in LN[x["line"]]["sups"] if sid in COLS}
        _Tst = max([_kW * roof_up(c_) - _kD * COL_LOAD[c_]["roofD"] for c_ in _tcs] + [0.0])        # net uplift at the column top (ASD service / LRFD factored, as the rafter seat)
        CONNS.append(dict(SCN.seat(_C, "คานเหล็ก %s บนหัวเสา (แผ่นรองรับ)" % mk_["mark"], 2 * Vm, _Tst, _cb, B_, H_, anchors=(16, 20), ov=_CO.get("beam_on_col")), key="beam_on_col"))
    _side = [x for x in STEEL_LINES if x.get("level") != Rf]
    if _side:
        mk_ = max(_side, key=lambda x: x["V"]); _cb = min(c["sec"]["b"] for c in COLUMNS) if COLUMNS else 20
        CONNS.append(dict(SCN.shear_tab(_C, "คานเหล็ก %s ยึดข้างเสา (แผ่นฝัง + shear tab)" % mk_["mark"], mk_["V"], _dims(STEEL_SEC[mk_["mark"]])[1], _cb, ov=_CO.get("beam_to_col")), key="beam_to_col"))
    for c_ in CONNS: c_["user"] = bool(c_.get("ov")); c_["method"] = STEEL_METHOD; c_["fc"] = MAT["fc"]
    if CONNS: EDIT_LOG.append("จุดต่อเหล็ก: " + " ; ".join("%s — %s%s" % (c_["name"], c_["spec"], "" if c_["ok"] else " (ไม่ผ่าน)") for c_ in CONNS))
except Exception as _e:
    import traceback; traceback.print_exc(); CONNS = []

# ---------------------------------------------------------------- SAVE
# ---------------------------------------------------------------- ALL NG (every check of every member type) — report summary page, model check, run_fast
#   (cat, id, name, why, report section) ; the page computes beams / columns / footings live and adds the run-only categories from model["ng_all"]
# ---------------------------------------------------------------- SPECIAL MOMENT FRAME (R = 8): ACI 318-19 ch. 18 detailing (smf.py)
SMF = dict(on=False)
if SEISR.get("on") and round(float(SEIS.get("R", 3)) * 2) / 2 == 8.0:
    import smf as _SMF
    _fyt = MAT["fys"]; _cov = MAT["cover"]
    _sb = []
    for s_ in BEAM_SPANS:
        l_ = LN[s_["line"]]
        if l_["mat"] == ST or s_.get("cant"): continue
        L_ = max(s_["x2"] - s_["x1"], 1e-6)
        wD = sum(w * max(0.0, min(b_, s_["x2"]) - max(a_, s_["x1"])) for (a_, b_, w, *_r) in l_["D"]) / L_
        wL = sum(w * max(0.0, min(b_, s_["x2"]) - max(a_, s_["x1"])) for (a_, b_, w, *_r) in l_["L"]) / L_
        _sb.append(_SMF.beam(s_, MAT["fc"], MAT["fy"], _fyt, _cov, 1.2 * wD + 1.0 * wL))
    _bx = {(b_["line"], b_["span"]): b_ for b_ in _sb}; BEAM_SPANS_IDX = {(s_["line"], s_["span_no"]): s_ for s_ in BEAM_SPANS}
    _sc = []; _sj = []
    for c_ in COLUMNS:
        if not c_["upper"]: continue
        Lu_ = max(min(STORY_H) - max([LN[l_]["h_"] for l_ in LN if any(q_[0] == c_["id"] for q_ in LN[l_]["sups"])] or [0.0]), 0.5)
        _sc.append(_SMF.column(c_, MAT["fc"], _fyt, _cov, Lu_))
        # joints at the ground-beam level and every typical floor (the roof joint is exempt from strong-column / weak-beam)
        Mnc = c_["capM_c"] / 0.65; Mnp = (c_["capM_p"] / 0.65) if not c_.get("planted") else 0.0
        for d_ in ("x", "y"):
            adj = []; adjl = {}                              # 6D: beams framing in, per level (explicit levels keep each floor's own beams)
            for lid_, l_ in LN.items():
                if l_["level"] != F or l_["orient"] != d_ or l_["mat"] == ST: continue
                for k_, (sid_, p_) in enumerate(l_["sups"]):
                    if sid_ != c_["id"]: continue
                    for kk_, side_ in ((k_, "L"), (k_ + 1, "R")):
                        b_ = _bx.get((lid_, kk_))
                        if b_: adj.append((side_, b_)); adjl.setdefault(LEV(l_), []).append((side_, b_))
            if not adj: continue
            adj_all = adj
            Mnb = max(sum(b_["Mn_t"] if sd_ == "L" else b_["Mn_b"] for sd_, b_ in adj), sum(b_["Mn_b"] if sd_ == "L" else b_["Mn_t"] for sd_, b_ in adj))
            for st_ in range(1, (min(NSTORY, COLTOP(c_["id"]) - 1) if EXPL else NSTORY) + 1):   # storey st_ joint = floor at the top of storey st_-1 (st_ = 1: ground beam)
                adj = adjl.get(st_, []) if EXPL else adj_all
                if not adj: continue
                below = Mnp if st_ == 1 else Mnc; sw_ = _SMF.scwb(Mnc, below, [Mnb])
                bb_ = max(b_["b"] for _sd, b_ in adj); S_ = c_["sec"]; hc_ = S_["h"] if d_ == "x" else S_["b"]; bj_ = min(S_["b"] if d_ == "x" else S_["h"], bb_ + hc_)
                bars = [BEAM_SPANS_IDX[(b_["line"], b_["span"])] for _sd, b_ in adj]
                Ast_ = max(q_["top"][0] * BAR_A[q_["top"][1]] for q_ in bars); Asb_ = max(q_["bot"][0] * BAR_A[q_["bot"][1]] for q_ in bars)
                tr_ = any(LN[l2]["level"] == F and (not EXPL or LEV(LN[l2]) == st_) and LN[l2]["orient"] != d_ and LN[l2]["mat"] != ST and any(q_[0] == c_["id"] for q_ in LN[l2]["sups"]) for l2 in LN)
                faces_ = (2 if len(adj) >= 2 else 1) + (2 if tr_ else 0)
                # beams on both sides: top bars of one + bottom bars of the other yield together ; one side: its top bars (Vcol = 0, conservative)
                jt_ = _SMF.joint(MAT["fc"], bj_, hc_, Ast_, Asb_ if len(adj) >= 2 else 0.0, MAT["fy"], 0.0, faces_)
                _sj.append(dict(col=c_["id"], dir=d_, storey=st_, scwb=sw_, joint=jt_, ok=sw_["ok"] and jt_["ok"]))
    SMF = dict(on=True, beams=_sb, cols=_sc, joints=_sj, ok=all(x["ok"] for x in _sb + _sc + _sj))
    _auto = {c_["id"] for c_ in COLUMNS if not c_["edited"]}
    if any(not (c_["b"] >= 30 and min(c_["b"], c_["h"]) / max(c_["b"], c_["h"]) >= 0.4) for c_ in _sc if c_["id"] in _auto):          # auto columns: start at 30x30
        COL_K0_NEED["SMF"] = max(COL_K0_NEED.get("SMF", 0), next(i for i, q in enumerate(COL_CANDS) if min(q["b"], q["h"]) >= 30))
    _rw = max([j_["scwb"]["r"] for j_ in _sj if j_["col"] in _auto and not j_["scwb"]["ok"]] or [0.0])
    if _rw > 1.0:                                 # strong column / weak beam: Mn of a column grows ~ with b·h² → next candidate with enough Σ (auto columns)
        # one candidate size up per run (the axial-load-dependent Mn makes a one-shot estimate overshoot) ; the next run re-checks
        z0 = COL0["b"] * COL0["h"] ** 2
        COL_K0_NEED["SCWB"] = next((i for i in range(COL_K0 + 1, len(COL_CANDS)) if COL_CANDS[i]["b"] * COL_CANDS[i]["h"] ** 2 > z0 * 1.001), len(COL_CANDS) - 1)

NG_ALL = []
def _ng(cat, id_, nm, why, sec): NG_ALL.append(dict(cat=cat, id=str(id_), nm=nm, why=why, sec=sec))
for s_ in BEAM_SPANS:
    if LN.get(s_["line"], {}).get("mat") == ST: continue
    sid = "%s-%d" % (s_["line"], s_["span_no"]); w = []
    rb = s_["Mpos"] / s_["phiMn_bot"] if s_.get("phiMn_bot") else 0.0; rt = -min(s_["Mneg1"], s_["Mneg2"]) / s_["phiMn_top"] if s_.get("phiMn_top") else 0.0
    if max(rb, rt) > 1.0 + 1e-6: w.append("ดัด %.2f" % max(rb, rt))
    if s_.get("stir") and s_.get("s_req") and s_["stir"]["s"] > s_["s_req"] * (s_.get("nl", 2) * BAR_A[s_.get("sd", 6)]) / max(s_.get("_avreq", 2 * BAR_A[6]), 1e-9) + 1e-6: w.append("แรงเฉือน (ปลอก @%.1f > %.1f ซม.)" % (s_["stir"]["s"], s_["s_req"]))
    if not s_.get("tor_ok", True): w.append("แรงบิด")
    _sdn = s_.get("sd", 6)                               # main bars in one row with the chosen stirrup (= page check "fit")
    if not bar_fits(*s_["bot"], s_["b"], _sdn) or not bar_fits(*s_["top"], s_["b"], _sdn): w.append("เหล็กแถวเดียวระยะช่องว่างไม่พอ (ขยาย b)")
    if s_.get("lt") and not s_["lt"].get("ok", True): w.append("แอ่นตัวระยะยาว")
    if s_.get("det") and not s_["det"].get("ok", True): w.append("รายละเอียดเหล็ก: " + ", ".join(t_.split(":")[0] for k_, o_, t_ in s_["det"]["chk"] if not o_))
    if s_.get("imf") and not s_["imf"].get("ok", True): w.append("รายละเอียดเหนียว (แผ่นดินไหว)")
    if w: _ng("beam", sid, "คาน %s %s" % (s_.get("group", ""), sid), " ; ".join(w), "5")
for x in STEEL_LINES:
    if not x["ok"]: _ng("beam", "%s-%d" % (x["line"], x["span"]), "คานเหล็ก %s-%d %s" % (x["line"], x["span"], x["name"]), "fb/fv/การแอ่นตัว" + (" — แนะนำ %s" % SUGGEST_S["%s-%d" % (x["line"], x["span"])]["name"] if "%s-%d" % (x["line"], x["span"]) in SUGGEST_S else ""), "7.3")
for c in COLUMNS:
    w = []
    if c["upper"] and c["ratio_c"] > 1.0 + 1e-6: w.append("เสา P-M %.2f" % c["ratio_c"])
    if not c["planted"] and c["ratio_p"] > 1.0 + 1e-6: w.append("ตอม่อ P-M %.2f" % c["ratio_p"])
    if max(c.get("Pratio_c", 0), c.get("Pratio_p", 0)) > 1.0 + 1e-6: w.append("แรงอัดเกิน φPn,max")
    if c["upper"] and not c.get("tp_ok", True): w.append("ปลอกเสา %s ไม่ยึดเหล็กยืนตาม ACI 25.7.2.3 (ระยะช่องว่าง %.1f ซม.)" % (TIE_PAT[c["tp"]], c.get("tie_clear", 0)))
    if not c["planted"] and not c.get("ptp_ok", True): w.append("ปลอกตอม่อ %s ไม่ยึดเหล็กยืนตาม ACI 25.7.2.3" % TIE_PAT[c["ptp"]])
    if c.get("imf") and not c["imf"].get("ok", True): w.append("รายละเอียดเหนียวเสา")
    if c.get("imf_p") and not c["imf_p"].get("ok", True): w.append("รายละเอียดเหนียวตอม่อ")
    if (NSTORY > 1 or SMF_ON) and c["upper"] and c.get("psec") and c["id"] not in PLANTED and (c["psec"]["b"] < c["sec"]["b"] or c["psec"]["h"] < c["sec"]["h"]):
        w.append("ตอม่อ %dx%d เล็กกว่าเสา %dx%d — เหล็กเสาต่อลงฐานไม่ได้ (ใช้ตอม่อ ≥ หน้าตัดเสา)" % (c["psec"]["b"], c["psec"]["h"], c["sec"]["b"], c["sec"]["h"]))
    if FIRE.get("on") and c["upper"] and min(c["sec"]["b"], c["sec"]["h"]) < FIRE["col_min"] - 1e-6: w.append("ทนไฟ %g ชม.: ด้านแคบ %d < %.1f ซม." % (FIRE["h"], min(c["sec"]["b"], c["sec"]["h"]), FIRE["col_min"]))
    sg = SUGGEST.get(c["id"])
    if w: _ng("col", c["id"], "เสา %s" % c["id"], " ; ".join(w) + ("".join(" — แนะนำ%s %dx%d %d-DB%d" % ("ตอม่อ" if k_ == "ped" else "เสา", q_["b"], q_["h"], q_["n"], q_["db"]) for k_, q_ in sg.items()) if sg else ""), "6")
for f in FOOT:
    w = []
    if not f.get("ok", True): w.append("กำลังฐานราก" + ("" if f.get("lat_ok", True) else " (แรงด้านข้าง: %s)" % next((r["why"] for r in f.get("lat", []) if not r["ok"]), "")))
    if f.get("det") and not f["det"].get("ok", True): w.append("รายละเอียดเหล็กฐานราก")
    if w: _ng("ftg", f["id"], "ฐานราก %s" % f["id"], " ; ".join(w), "9" if f.get("lat_ok", True) else "9L")
for S_ in STRAPS:
    if not S_.get("ok", True): _ng("strap", S_["frm"], "คานเชื่อมฐานราก SB-%s" % S_["frm"], "คาน/ฐานขอบ", "9A")
for k_, r_ in STEEL.items():
    if isinstance(r_, dict) and not r_.get("ok", True): _ng("rsteel", k_, r_.get("name", k_), "หน่วยแรง/การแอ่นตัว" + (" (หน้าตัดที่ผู้ใช้กำหนด)" if k_ in STEEL_EDIT else ""), "7")
if UPLIFT.get("on"):
    for m_ in UPLIFT["members"]:
        if not m_["ok"]: _ng("upl", m_["key"], m_["name"].split(" — ")[0], "แรงยกจากลม", "7.4")
    if not UPLIFT["anchor"]["ok"]: _ng("upl", "anchor", "สลักยึดจันทัน", "แรงถอน", "7.4")
if ROOF_BRACE.get("on") and not ROOF_BRACE["ok"]: _ng("brace", "brace", "ค้ำยันในระนาบหลังคา", "เหล็กทแยง/ค้ำอัด/จันทันคอร์ด", "7.4B")
for c_ in CONNS:
    if not c_.get("ok", True): _ng("conn", c_.get("key", ""), c_["name"], c_.get("spec", ""), "7.5")
if WALLW.get("on"):
    for w_ in WALLW["walls"]:
        if not w_["ok"]: _ng("wall", w_["line"], "ผนัง %s" % w_["line"], "แรงลมตั้งฉากผนัง", "9W")
    for o_ in WALLW.get("openings", []):
        if o_["lintel"] and not o_["lintel"]["ok"]: _ng("wall", o_["id"], "ทับหลังช่องเปิด %s (%s)" % (o_["id"], o_["line"]), "ดัด/เฉือน (ช่อง %.2f ม.)" % o_["w"], "9W")
if FRAME3D.get("on"):
    for b_ in FRAME3D["beams"]:
        if not b_["ok"]: _ng("f3d", "%s-%s" % (b_["line"], b_["span"]), "คาน %s-%s (โครง 3 มิติ)" % (b_["line"], b_["span"]), "r = %.2f" % b_["r"], "3.1")
    for o_ in FRAME3D.get("omega", []):
        if not o_["ok"]: _ng("f3d", "%s-%s-O" % (o_["line"], o_["span"]), "คาน %s-%s รับเสาลอย %s (Ω0·E)" % (o_["line"], o_["span"], ",".join(o_["cols"])), "r = %.2f" % o_["r"], "3.1")
    for c_ in FRAME3D["cols"]:
        if not c_["ok"]: _ng("f3d", c_["col"], "%s %s (โครง 3 มิติ)" % ("ตอม่อ" if c_["ped"] else "เสา", c_["col"]), "r = %.2f" % c_["r"], "3.1")
for c_ in CSLABS:
    if not c_.get("ok", True): _ng("cs", c_.get("id", ""), "พื้นยื่น %s" % c_.get("id", ""), ", ".join(t_.split(":")[0] for t_, o_ in c_.get("checks", []) if not o_), "4")
for d_ in STAIR_DES:
    if not d_.get("ok", True): _ng("stair", d_.get("id", ""), "บันได %s" % d_.get("id", ""), ", ".join([t_.split(":")[0].split(" @")[0] for t_, o_ in (d_.get("det") or {}).get("chk", []) if not o_] + (["ดัด/เฉือน"] if not (d_["phiMn"] >= d_["Mu"] and d_["Vu"] <= d_["phiVc"]) else [])), "4")
if (SLAB_RES or {}).get("S1") and not SLAB_RES["S1"].get("ok", True): _ng("slab", "S1", "พื้น S1", "ดัด/เฉือน/ความหนา", "4")
for _pr in POOLS:
    if not _pr["ok"]: _ng("pool", _pr["id"], "สระว่ายน้ำ %s" % _pr["id"], "; ".join(t_ for t_, o_ in _pr["checks"] if not o_)[:160], "4")
if FLAT and FLAT.get("panels"):
    for cid_, v_ in (FLAT.get("cols") or {}).items():
        if not v_.get("ok", True): _ng("flat", cid_, "Flat slab ที่เสา %s" % cid_, "เฉือนทะลุ/เหล็ก", "7A")
    if FLAT.get("ok") is False and not any(n_["cat"] == "flat" for n_ in NG_ALL): _ng("flat", "flat", "พื้นหลังคา Flat slab", "ไม่ผ่าน", "7A")
if SEISR.get("on"):
    if not SEISR.get("sys_ok", True): _ng("seis", "sys", "ระบบโครงสร้าง R = %g" % SEISR["R"], SEISR.get("sys_note", ""), "6.2")
    if any(t_["ratio"] > 1.4 + 1e-9 for t_ in TORS3D) and str((SEISR.get("sdc") or {}).get("cat") or "") == "ง":
        _ng("seis", "torsion1b", "ความไม่สม่ำเสมอเชิงบิดรุนแรง (1ข) ในประเภทการออกแบบ ง", "วิธีแรงสถิตเทียบเท่าไม่เพียงพอ — ต้องวิเคราะห์เชิงพลศาสตร์ (สเปกตรัม) หรือปรับผังให้สมมาตร (ย้าย/เพิ่มผนัง)", "3")
    pass
for o_ in LINTELS:
    if not o_["ok"]: _ng("swall", o_["id"], "คานทับหลัง %s" % o_["id"], "; ".join(c_[0] for c_ in o_["chk"] if not c_[1]), "9C")
# ---- collectors + diaphragm shear (buildings with shear walls / lift cores, seismic) — ACI 318-19 12.5.4 / 18.12.7.6 (Ω0) / 12.5.3.3:
#   per storey level and direction, the walls parallel to it take frac[d] of the storey force F_k, shared among their axis lines by Σlw³ ;
#   the diaphragm delivers it along the full building length B on that line → unit shear v = V_line / B ; collector force at a wall end
#   Fc = v · (length of building beyond that end) ; Ω0 × E_fac on collectors ; beam on the wall axis = collector (φTn = 0.9 fy As, all longitudinal bars),
#   no beam → collector bars in the slab along the wall axis (As = Ω0·Fc / φfy, ≥ 2-DB12) ; slab in-plane shear φvn = 0.75(0.53√f'c + ρt fy)·t
COLLECT, DIAPH_SH = [], []
if SWALL.get("on") and SEISR.get("on") and SEISR.get("stories") and SW_LEGS:
    _xs = [cxy(c)[0] for c in COLS]; _ys = [cxy(c)[1] for c in COLS]; _om = float(SEISR.get("Omega0") or 2.5) * float(SEISR.get("E_fac") or 1.0)
    _ts = SLAB_SEC["S1"]["t"] * 100; _rt = BAR_A[9] / (20.0 * _ts); _phv = 0.75 * (0.53 * math.sqrt(MAT["fc"]) + _rt * MAT["fy"]) * _ts * 100      # kg/m, RB9@0.20 slab
    for d_ in ("x", "y"):
        fr_ = float((SWALL.get("frac") or {}).get(d_) or 0.0)
        if fr_ <= 0: continue
        Lg_ = [g_ for g_ in SW_LEGS if g_["orient"] == d_]; ax_ = {}
        for g_ in Lg_: ax_.setdefault(round(g_["y1"] if d_ == "x" else g_["x1"], 2), []).append(g_)
        I_ = {k_: sum(g_["lw"] ** 3 for g_ in v_) for k_, v_ in ax_.items()}; It_ = sum(I_.values()) or 1.0
        E0_, E1_ = (min(_xs), max(_xs)) if d_ == "x" else (min(_ys), max(_ys)); B_ = max(E1_ - E0_, 1e-3)
        for s_ in SEISR["stories"]:
            k_ = int(s_["st"]); zl_ = (LEVZ.get(k_ + 1) if EXPL else (GEO["floor_top"] + sum(STORY_H[:k_]))) or 0.0
            for f_, legs_ in ax_.items():
                if all(SW_ZT(g_) < zl_ - 0.05 for g_ in legs_): continue          # the wall stops below this level
                V_ = float(s_["F"]) * fr_ * I_[f_] / It_; v_ = V_ / B_
                a0_ = min(min(g_["x1"], g_["x2"]) if d_ == "x" else min(g_["y1"], g_["y2"]) for g_ in legs_); a1_ = max(max(g_["x1"], g_["x2"]) if d_ == "x" else max(g_["y1"], g_["y2"]) for g_ in legs_)
                ok_d = v_ <= _phv
                DIAPH_SH.append(dict(level=k_, dir=d_, line=f_, V=V_, v=v_, phiv=_phv, ok=ok_d))
                if not ok_d: _ng("swall", "diaph-%s-%d-%s" % (d_, k_, f_), "แรงเฉือนในระนาบพื้นชั้น %d แนว %s %.2f" % (k_ + 1, d_.upper(), f_), "v %.0f > φvn %.0f กก./ม." % (v_, _phv), "9C")
                for side_, (e0_, e1_) in (("ต้น", (E0_, a0_)), ("ปลาย", (a1_, E1_))):
                    Lc_ = e1_ - e0_
                    if Lc_ < 0.30: continue
                    Fc_ = v_ * Lc_; Fu_ = _om * Fc_
                    cand_ = [sp_ for sp_ in BEAM_SPANS if sp_.get("line") in LN and LN[sp_["line"]]["orient"] == d_ and abs(LN[sp_["line"]]["fixed"] - f_) <= 0.30
                             and (LEV(LN[sp_["line"]]) == k_ + 1 if EXPL else (LN[sp_["line"]]["level"] == (Rf if k_ == NSTORY else F)))
                             and min(sp_["x2"], e1_) - max(sp_["x1"], e0_) > 0.05]
                    if cand_:
                        sp_ = min(cand_, key=lambda q_: AREA(q_["top"]) + AREA(q_["bot"]) + AREA(q_.get("top2") or (0, 12)) + AREA(q_.get("bot2") or (0, 12)))
                        As_ = AREA(sp_["top"]) + AREA(sp_["bot"]) + AREA(sp_.get("top2") or (0, 12)) + AREA(sp_.get("bot2") or (0, 12)); phT_ = 0.9 * MAT["fy"] * As_
                        ok_ = phT_ >= Fu_; add_ = 0 if ok_ else max(2, math.ceil((Fu_ - phT_) / (0.9 * MAT["fy"] * BAR_A[12])))
                        COLLECT.append(dict(level=k_, dir=d_, line=f_, side=side_, L=Lc_, Fc=Fc_, Fu=Fu_, Om=_om, beam=sp_["line"], As=As_, phiT=phT_, ok=ok_, add=add_))
                        if not ok_: _ng("swall", "coll-%s-%d-%s-%s" % (d_, k_, f_, side_), "คานรวมแรง (collector) %s ชั้น %d" % (sp_["line"], k_ + 1),
                                        "Ω0·Fc %.0f > φTn %.0f กก. — เพิ่ม %d-DB12 ตลอดความยาวรวมแรง %.2f ม." % (Fu_, phT_, add_, Lc_), "9C")
                    else:
                        n_ = max(2, math.ceil(Fu_ / (0.9 * MAT["fy"] * BAR_A[12])))
                        COLLECT.append(dict(level=k_, dir=d_, line=f_, side=side_, L=Lc_, Fc=Fc_, Fu=Fu_, Om=_om, beam=None, As=n_ * BAR_A[12], phiT=0.9 * MAT["fy"] * n_ * BAR_A[12], ok=True, add=n_))
if SEISR.get("on"):
    if SEISR.get("drift") and not SEISR["drift"]["ok"]: _ng("seis", "drift", "การเคลื่อนตัวสัมพัทธ์ (แผ่นดินไหว)", "%.1f > %.1f มม." % (max(SEISR["drift"]["dx"], SEISR["drift"]["dy"]), SEISR["drift"]["lim"]), "6.2")
for s_ in (SEISR.get("stories") or [])[1:]:
    if s_["drift"] and not s_["drift"]["ok"]: _ng("seis", "drift%d" % s_["st"], "การเคลื่อนตัวสัมพัทธ์ชั้น %d (แผ่นดินไหว)" % s_["st"], "Δ %.1f / %.1f > %.1f มม." % (s_["drift"]["dx"], s_["drift"]["dy"], s_["drift"]["lim"]), "6.2")
if SEISR.get("on") and SEISR.get("pdelta") and not SEISR["pdelta"]["ok"]: _ng("seis", "pdelta", "เสถียรภาพ P-Δ (แผ่นดินไหว)", "θ %.3f > θmax %.3f" % (max(v_["theta"] for v_ in SEISR["pdelta"]["dirs"].values()), SEISR["pdelta"]["thmax"]), "6.2")
if WINDR.get("on") and WINDR.get("drift") and not WINDR["drift"]["ok"]: _ng("seis", "driftW", "การเคลื่อนตัวสัมพัทธ์ (ลม)", "%.1f > %.1f มม." % (max(WINDR["drift"]["dx"], WINDR["drift"]["dy"]), WINDR["drift"]["lim"]), "6.3")
NG_CAT = dict(pool="สระว่ายน้ำ", beam="คาน", col="เสา/ตอม่อ", ftg="ฐานราก", strap="คานเชื่อมฐานราก", rsteel="โครงหลังคาเหล็ก", upl="แรงยกหลังคา", brace="ค้ำยันหลังคา", conn="จุดต่อเหล็ก",
              wall="ผนังรับลม", f3d="โครง 3 มิติ", cs="พื้นยื่น", stair="บันได", slab="พื้น", flat="Flat slab", smf="รายละเอียดเหนียวพิเศษ (R = 8)", swall="ผนังรับแรงเฉือน/แกนลิฟต์", flr="ผังรายชั้น", seis="แผ่นดินไหว/ลม")
print("NG ALL (%d): %s" % (len(NG_ALL), "; ".join("%s %s" % (n_["nm"], n_["why"]) for n_ in NG_ALL) or "none"))
if SMF.get("on"):
    for b_ in SMF["beams"]:
        if not b_["ok"]: _ng("smf", "%s-%s-smf" % (b_["line"], b_["span"]), "คาน %s-%s (SMF)" % (b_["line"], b_["span"]), " ; ".join(c[0] + ": " + c[2] for c in b_["checks"] if not c[1]), "9S")
    for c_ in SMF["cols"]:
        if not c_["ok"]: _ng("smf", c_["id"] + "-smf", "เสา %s (SMF)" % c_["id"], " ; ".join(c[0] + ": " + c[2] for c in c_["checks"] if not c[1]), "9S")
    pass
for f_ in FLOOR_INFO:
    for c_ in f_.get("dangling") or []: _ng("flr", "%s-F%d" % (c_, f_["m"]), "เสา %s ชั้น %d" % (c_, f_["m"]), "ไม่มีคานยึดที่ระดับพื้นชั้น %d (เสาลอย) — คืนคานในผังรายชั้น หรือหยุดเสาที่ชั้นล่าง" % f_["m"], "3.1")
for _a_, _b_ in SLAB_OVL: _ng("slab", "ovl-%s-%s" % (_a_, _b_), "พื้น %s" % _a_, "ซ้อนกับพื้น %s (น้ำหนักลงคานซ้ำ) — ลบแผ่นใดแผ่นหนึ่ง" % _b_, "4")
if SWALL.get("on"):                     # clashes: wall vs columns, slabs across a lift shaft, wall footing vs column footings
    _rect = lambda g_: ((g_["x1"], g_["x2"]), (g_["y1"] - g_["t"] / 200.0, g_["y1"] + g_["t"] / 200.0)) if g_["orient"] == "x" else ((g_["x1"] - g_["t"] / 200.0, g_["x1"] + g_["t"] / 200.0), (g_["y1"], g_["y2"]))
    _ov = lambda a_, b_: min(a_[0][1], b_[0][1]) - max(a_[0][0], b_[0][0]) > 0.01 and min(a_[1][1], b_[1][1]) - max(a_[1][0], b_[1][0]) > 0.01
    for c_ in COLUMNS:
        cr_ = ((c_["x"] - c_["sec"]["b"] / 200.0, c_["x"] + c_["sec"]["b"] / 200.0), (c_["y"] - c_["sec"]["h"] / 200.0, c_["y"] + c_["sec"]["h"] / 200.0))
        for g_ in SW_LEGS:
            if _ov(_rect(g_), cr_): _ng("swall", "%s-%s-clash" % (g_["id"], c_["id"]), "ผนัง %s" % g_["id"], "ทับเสา %s — ย้ายผนังให้ชนข้างเสา หรือใช้เสาเป็นขอบผนัง" % c_["id"], "9C")
    for w_ in SWALLS_IN:
        if w_.get("kind") != "core": continue
        sh_ = ((float(w_["cx"]) - float(w_["Lx"]) / 2, float(w_["cx"]) + float(w_["Lx"]) / 2), (float(w_["cy"]) - float(w_["Ly"]) / 2, float(w_["cy"]) + float(w_["Ly"]) / 2))
        for z_ in SLABS:
            if _ov((tuple(z_["x"]), tuple(z_["y"])), sh_) and not z_.get("open") and not z_.get("lift_roof"): _ng("swall", "%s-%s-shaft" % (w_["id"], z_["id"]), "พื้น %s" % z_["id"], "ทับช่องลิฟต์ %s — ตัดพื้นออก (ผังรายชั้น / ลบพื้น)" % w_["id"], "9C")
    for w_ in SWALL["walls"]:
        f_ = w_["ftg"]; fr_ = (tuple(f_["X"]), tuple(f_["Y"]))
        hit_ = [c_["id"] for c_ in COLUMNS if f_["X"][0] - 0.2 < c_["x"] < f_["X"][1] + 0.2 and f_["Y"][0] - 0.2 < c_["y"] < f_["Y"][1] + 0.2]
        if hit_: _ng("swall", w_["id"] + "-ftgclash", "ฐานรากผนัง %s" % w_["id"], "ซ้อนฐานรากเสา %s — ใช้ฐานรากร่วม/แพ หรือเสาเข็มใต้ผนัง (ปริมาณขุดดินซ้ำ)" % ", ".join(hit_), "9C")
for q_ in (SWALL.get("legs") or []):
    if not q_["ok"]: _ng("swall", q_["leg"]["id"], "ผนัง %s" % q_["leg"]["id"], " ; ".join(c_[0] + ": " + c_[2] for c_ in q_["checks"] if not c_[1]), "9C")
for wid_, r_ in ((SWALL.get("roofs") or {}) if isinstance(SWALL, dict) else {}).items():
    if r_.get("chk") and not r_.get("ok", True): _ng("swall", wid_ + "-roof", "พื้นหลังคาลิฟต์ %s" % wid_, " ; ".join(c_[0] for c_ in r_["chk"] if not c_[1]), "9C")
for w_ in (SWALL.get("walls") or []):
    if not w_["ftg"]["ok"]:
        _f = w_["ftg"]; _why = []
        if not _f.get("v_ok", True): _why.append("เฉือนทางเดียวไม่พอ — เพิ่มความหนาฐาน (%.2f ม.)" % _f["t"])
        if not _f.get("as_ok", True): _why.append("เหล็กล่าง DB%d @%.1f = %.2f < As %.2f ตร.ซม./ม." % (_f["db"], _f["s"], _f.get("As_prov", 0), _f["As"]))
        if _f.get("sump_ng"): _why.append(_f["sump_ng"])
        if not _f.get("at_ok", True): _why.append("เหล็กบน DB%d @%.1f = %.2f < As %.2f ตร.ซม./ม." % (_f["tdb"], _f["ts"], _f.get("As_t_prov", 0), _f["As_t"]))
        if not _f["otm_ok"]: _why.append("ต้านการพลิกคว่ำ/แรงถอนไม่พอ")
        if _f["qmax"] > 1.33 * _f["qa"] + 1e-6 or _f.get("q_g", 0) > _f["qa"] + 1e-6: _why.append("%s %.0f > %.0f — ขยายฐาน/ใช้เข็ม" % ("แรงต่อเข็ม" if _f.get("kind") == "pile" else "qmax", _f["qmax"], 1.33 * _f["qa"]))
        _ng("swall", w_["id"] + "-ftg", "ฐานรากผนัง %s" % w_["id"], " ; ".join(_why) or "ไม่ผ่าน", "9C")
if SMF.get("on"):
    for c_ in SMF["cols"]:
        q_ = next((x_ for x_ in COLUMNS if x_["id"] == c_["id"]), None)
        if q_ and "SMF" not in q_["tie_str"]: q_["tie_str"] += " + ช่วง lo %.0f ซม.: %s%d %d ขา @%.1f (SMF)" % (c_["lo"], "RB" if c_["hoop"]["db"] == 9 else "DB", c_["hoop"]["db"], c_["hoop"]["legs"], c_["hoop"]["s"])
    for j_ in SMF["joints"]:
        if not j_["ok"]: _ng("smf", "%s-%s-%d-j" % (j_["col"], j_["dir"], j_["storey"]), "จุดต่อเสา %s ชั้น %d ทิศ %s (SMF)" % (j_["col"], j_["storey"], j_["dir"].upper()),
                             ("เสาแข็งแรงกว่าคาน ΣMnc %.0f < 1.2ΣMnb %.0f" % (j_["scwb"]["Mnc"], 1.2 * j_["scwb"]["Mnb"]) if not j_["scwb"]["ok"] else "") +
                             (" ; แรงเฉือนจุดต่อ Vj %.0f > φVn %.0f" % (j_["joint"]["Vj"], j_["joint"]["cap"]) if not j_["joint"]["ok"] else ""), "9S")
if COL_K0_NEED and max(COL_K0_NEED.values()) > COL_K0:
    json.dump(dict(sig=FB_SIG, data=dict(k=max(COL_K0_NEED.values()), why=COL_K0_NEED)), open(_CMF, "w"), ensure_ascii=False); print("RERUN column minimum (%s): auto columns start at %dx%d" % ("/".join(k_ for k_, v_ in COL_K0_NEED.items() if v_ > COL_K0), COL_CANDS[max(COL_K0_NEED.values())]["b"], COL_CANDS[max(COL_K0_NEED.values())]["h"]))
def lat_story_levels(kind):
    """[(storey no., level name, z, Fx, Fy, Vx, Vy)] — force put in at each floor/roof level and the storey shear below it (kg, unfactored) ;
    the same numbers as the 3D page panel “แรงเข้าแต่ละชั้น” (cad_json lateral_forces.stories)"""
    R = SEISR if kind == "E" else WINDR
    if not R.get("on"): return []
    if kind == "E":
        st = R.get("stories") or [dict(st=1, F=R["V"], V=R["V"])]
        rows = [(s_["st"], s_["F"], s_["F"], s_["V"], s_["V"]) for s_ in st]
    else:
        st = R.get("stories") or [dict(st=1, Vx=R["dir"]["x"]["F"], Vy=R["dir"]["y"]["F"])]
        rows = [(s_["st"], s_["Vx"] - (st[i + 1]["Vx"] if i + 1 < len(st) else 0.0), s_["Vy"] - (st[i + 1]["Vy"] if i + 1 < len(st) else 0.0), s_["Vx"], s_["Vy"]) for i, s_ in enumerate(st)]
    out = []
    for j, (n_, Fx, Fy, Vx, Vy) in enumerate(rows):
        k_ = j + 2; z_ = LEVZ.get(k_, GEO["z_roof"]) if NSTORY > 1 else GEO["z_roof"]
        nm_ = LEVNAME.get(k_) if EXPL else None
        nm_ = nm_ or ("หลังคา" if k_ == NSTORY + 1 else "พื้นชั้น %d" % k_)
        out.append((n_, nm_, z_, Fx, Fy, Vx, Vy))
    return out
DATA = dict(SLAB_DROP=SLAB_DROP, PLANTED=sorted(PLANTED), PLANT_BASE=PLANT_BASE, DEL_TOP=DEL_TOP, FLAT=FLAT, COLH=COLH, SCOPE=SCOPE, SCOPE_ROOF=SCOPE_ROOF, SHEETS=PROJ.get("sheets") or [], GRID_AUTO=GRID_AUTO, COL_GRID=COL_GRID, ROOF_AUTO=ROOF_AUTO, ROOF_EDIT=ROOF_EDIT, ROOF_AUTO_STATS=(ROOF_AUTO_RES or {}).get("stats"), TRUSSES=TRUSSES, META=META, MAT=MAT, LOAD=LOAD, GEO=GEO, X=X, Y=Y, COLS=COLS, SLABS=SLABS, LINES=LINES,
            WALLS=WALLS, SLAB_TO_BEAM=SLAB_TO_BEAM, RES=RES, COL_LOAD=COL_LOAD, BEAM_SPANS=BEAM_SPANS,
            GROUP_INFO=GROUP_INFO, POOLS=POOLS, POOL_CELLS=POOL_CELLS, COLUMNS=COLUMNS, FOOT=FOOT, FTYPES=FTYPES, SLAB_RES=SLAB_RES,
            STEEL=STEEL, COL_TYPES=COL_TYPES, ped_h=ped_h,
            ROOF_D=ROOF_D, ROOF_L=ROOF_L, ROOF_TRIB=ROOF_TRIB, B1_ITEMS=B1_ITEMS, qD_slab=qD_slab, qL_slab=qL_slab, SLAB_DL=SLAB_DL, qD0=qD0, qL0=qL0, STRAPS=STRAPS,
            XBC=XBC, XST=XST, YST=YST, ROOF_LOADS=ROOF_LOADS, ROOF_PTS=ROOF_PTS, STEEL_SEC=STEEL_SEC, STEEL_EDIT=STEEL_EDIT, RBMAT=RBMAT,
            STEEL_LINES=STEEL_LINES, CBEAMS=CBEAMS, FIRE=FIRE, COVER_USER=COVER_USER, EXPL=EXPL, PLEV=PLEV, LEVZ=LEVZ, LEVNAME=LEVNAME, COL_TOP=COL_TOP, SWALL=SWALL, COLLECT=COLLECT, DIAPH_SH=DIAPH_SH, SW_GRAV=SW_GRAV, WALL_SUPS=WALL_SUPS, LATF=LATF, FRES=FRES, SW_STV=SW_STV, D3=D3, DIA3D=DIA3D, TORS3D=TORS3D, AX3D=AX3D, LINTELS=LINTELS, COL3D=COL3D, SW3D=SW3D, FRAME_LAT=FRAME_LAT, SWALLS_IN=SWALLS_IN, SW_LEGS=SW_LEGS, SW_LAT=SW_LAT, NSTORY=NSTORY, STORY_H=STORY_H, NSUSP=NSUSP, UPPER_ITEMS=UPPER_ITEMS, UPPER_GS=UPPER_GS, FVAR=FVAR, FLOOR_INFO=FLOOR_INFO, FSQL=FSQL, COL_K0=COL_K0, COL0=COL0, SMF=SMF, UPLIFT=UPLIFT, SEIS_DET=SEIS_DET, WALLW=WALLW, OPENINGS=OPENINGS, NG_ALL=NG_ALL, NG_CAT=NG_CAT, SUGGEST=SUGGEST, SUGGEST_S=SUGGEST_S, ROOF_BRACE=ROOF_BRACE, HOOK_FIX=HOOK_FIX, FTG_LATR=FTG_LATR, ROOF_UPC=ROOF_UPC, FRAME3D=FRAME3D, CONNS=CONNS, STEEL_METHOD=STEEL_METHOD, SKD=SKD, SKL=SKL, Ft_s=Ft_s, CPL=CPL, DEL_COLS=DEL_COLS, BTYPE=BTYPE, REL_IN=REL_IN, DTOP=DTOP, FTYPE_KEY=FTYPE_KEY, FTG_EDIT=FTG_EDIT, PAR=PAR, STD=STD, CODE=CODE, SEISR=SEISR, WINDR=WINDR, DIAPHR=DIAPHR, WIND=WIND, DIAPH=DIAPH, KD=KD, KL=KL, DEL_LINES=DEL_LINES, STAIRS=STAIRS, STAIR_DES=STAIR_DES, EXTRA_COLS=EXTRA_COLS, NO_UPPER=NO_UPPER, CANOPY_D=CANOPY_D, CANOPY_L=CANOPY_L,
            ROOF_STEEL_SW=ROOF_STEEL_SW, E1=E1, E2=E2, RIDGE1=RIDGE1, RIDGE2=RIDGE2, ORDER=ORDER, EDITS=EDITS, EDIT_LOG=EDIT_LOG, BAR_W=BAR_W, BAR_A=BAR_A, rho_max=rho_max)
if __name__ == "__main__":
    pickle.dump(DATA, open(P_DIR + "/data.pkl", "wb"))
    if len(_CBC) != _CBN:
        try:
            if len(_CBC) > 300000: _CBC = dict(list(_CBC.items())[-200000:])
            pickle.dump(_CBC, open(_CBF, "wb"))
        except Exception: pass
    print("rho_max", rho_max)
    for s in BEAM_SPANS:
        print(f'{s["line"]:5s} sp{s["span_no"]} {s["orig"]:3s} L={s["L"]:.2f} M+={s["Mpos"]:7.0f} M-={min(s["Mneg1"],s["Mneg2"]):7.0f} '
              f'Vu={s["Vu"]:6.0f} top={s["top"]} bot={s["bot"]} s={s["stir"]["s"]} {s["group"]}')
    for c in COLUMNS:
        print(c["id"], c["type"], c["sec"], "Pu_c %.0f Mc %.0f cap %.0f r %.2f | Pu_p %.0f Mp %.0f cap %.0f r %.2f klr %.0f d %.2f" %
              (c["Pu_c"], c["sl_c"]["Mc"], c["capM_c"], c["ratio_c"], c["Pu_p"], c["sl_p"]["Mc"], c["capM_p"], c["ratio_p"], c["sl_c"]["klr"], c["sl_c"]["delta"]))
    for f in FOOT:
        print(f["id"], "Ps %.0f B %.2f t %.2f n %d s %.1f type %s q %.0f" % (f["Ps"], f["B"], f["t"], f["n"], f["s"], f["type"], f["q_act"]))
    for k, v in STEEL.items():
        print(k, "fb %.0f/%.0f d %.2f/%.2f ok %s" % (v["fb"], v["Fb"], v["dl"], v["dall"], v["ok"]))
    if SLAB_RES["S1"]: print(SLAB_RES["S1"]["rows"], SLAB_RES["S1"]["gov"])
    for x in STEEL_LINES: print(x["line"], "fb %.0f fv %.0f d %.1f/%.1f ok %s" % (x["fb"], x["fv"], x["d"], x["dall"], x["ok"]))
    # equilibrium check
    tot = sum(c["pedD"] + c["pedL"] for c in COLUMNS)
    print("total service load on footings", tot)
