# -*- coding: utf-8 -*-
"""Wind load for low-rise buildings — มยผ. 1311-50 (DPT standard for wind loading), simplified procedure (chapter 2 / appendix B).
  p = Iw · q · Ce · CpCg ;  q = ½ ρ V² (ρ = 1.25 kg/m³) → q (kg/m²) = 0.5 × 1.25 × V² / 9.806
  V = V50 (serviceability) or TF·V50 (strength) — reference wind speed groups, table ก-1 / figure ก.1
  Ce (low-rise, h = mid-roof height ≥ 6 m): terrain A (open) (h/10)^0.2 ≥ 0.9 ; terrain B (suburban / urban) 0.7(h/12)^0.3 ≥ 0.7
  CpCg (external peak, main structure, load case A wind ⟂ ridge, figure ข.1 — same form as NBCC low-rise figure) interpolated by roof slope.
Province groups below = table ก-1 of the printed standard (checked 16 Dec 2026) ; Tak, Nakhon Si Thammarat and Surat Thani are split by district.
TF (typhoon factor) is required for importance 'สูงมาก' ; for other buildings it is at the designer's discretion (note under table ก-1).
Terrain: V = TF·V50 ≤ 25 m/s (group 1) → terrain A only (clause 2.4.1 exception)."""
GROUPS = {"1": (25.0, 1.0), "2": (27.0, 1.0), "3": (29.0, 1.0), "4A": (25.0, 1.2), "4B": (25.0, 1.08)}
PROV = {      # มยผ. 1311-50 ตาราง ก-1 (ทวนกับฉบับพิมพ์ 16 ธ.ค. 2569 — ครบ 76 จังหวัด + อำเภอที่แบ่งกลุ่ม)
    # north
    "กำแพงเพชร": "1", "เชียงใหม่": "3", "เชียงราย": "3", "ตาก (อ.อุ้มผาง)": "1", "ตาก (บริเวณอื่น)": "2", "นครสวรรค์": "1", "น่าน": "2",
    "พะเยา": "3", "พิจิตร": "1", "พิษณุโลก": "1", "เพชรบูรณ์": "1", "แพร่": "2", "แม่ฮ่องสอน": "3", "ลำปาง": "2", "ลำพูน": "2", "สุโขทัย": "1",
    "อุตรดิตถ์": "1", "อุทัยธานี": "1",
    # central
    "กรุงเทพมหานคร": "1", "กาญจนบุรี": "1", "ฉะเชิงเทรา": "1", "ชัยนาท": "1", "นครนายก": "1", "นครปฐม": "1", "นนทบุรี": "1", "ปราจีนบุรี": "1",
    "ปทุมธานี": "1", "ประจวบคีรีขันธ์": "4A", "เพชรบุรี": "4B", "ราชบุรี": "1", "ลพบุรี": "1", "สระบุรี": "1", "สิงห์บุรี": "1", "สุพรรณบุรี": "1",
    "สมุทรปราการ": "1", "สมุทรสงคราม": "1", "สมุทรสาคร": "1", "สระแก้ว": "1", "พระนครศรีอยุธยา": "1", "อ่างทอง": "1",
    # east
    "จันทบุรี": "1", "ชลบุรี": "1", "ตราด": "1", "ระยอง": "1",
    # northeast
    "กาฬสินธุ์": "1", "ขอนแก่น": "1", "ชัยภูมิ": "1", "นครพนม": "2", "นครราชสีมา": "1", "บุรีรัมย์": "1", "มหาสารคาม": "1", "มุกดาหาร": "2",
    "ยโสธร": "2", "ร้อยเอ็ด": "1", "เลย": "1", "ศรีสะเกษ": "1", "สกลนคร": "1", "สุรินทร์": "1", "หนองคาย": "2", "หนองบัวลำภู": "1", "อุดรธานี": "1",
    "อำนาจเจริญ": "2", "อุบลราชธานี": "2",
    "บึงกาฬ (เดิมเป็นส่วนของหนองคาย — ไม่มีในตาราง ก-1)": "2",
    # south
    "กระบี่": "4B", "ชุมพร": "4A", "ตรัง": "4B",
    "นครศรีธรรมราช (อ.เมือง ขนอม สิชล ท่าศาลา พิปูน พรหมคีรี ลานสกา ร่อนพิบูลย์ ปากพนัง เชียรใหญ่ หัวไทร ชะอวด)": "4A",
    "นครศรีธรรมราช (อำเภออื่น)": "4B",
    "นราธิวาส": "4A", "ปัตตานี": "4A", "พังงา": "4B", "พัทลุง": "4A", "ภูเก็ต": "4B", "ยะลา": "4A", "ระนอง": "4B", "สงขลา": "4A", "สตูล": "4B",
    "สุราษฎร์ธานี (อ.เมือง ท่าชนะ ไชยา ท่าฉาง คีรีรัฐนิคม พุนพิน กาญจนดิษฐ์ ดอนสัก บ้านนาเดิม บ้านนาสาร เกาะสมุย เกาะพะงัน)": "4A",
    "สุราษฎร์ธานี (อำเภออื่น)": "4B",
}
IW = {"ต่ำ": 0.8, "ปกติ": 1.0, "สูง": 1.15, "สูงมาก": 1.15}
# CpCg load case A: zones 1 / 1E windward wall, 4 / 4E leeward wall, 2 / 2E windward roof, 3 / 3E leeward roof ; slope (deg) -> values
_TAB = [(0, dict(c1=0.75, c1E=1.15, c4=-0.55, c4E=-0.8, c2=-1.3, c2E=-2.0, c3=-0.7, c3E=-1.0)),
        (5, dict(c1=0.75, c1E=1.15, c4=-0.55, c4E=-0.8, c2=-1.3, c2E=-2.0, c3=-0.7, c3E=-1.0)),
        (20, dict(c1=1.0, c1E=1.5, c4=-0.8, c4E=-1.2, c2=-1.3, c2E=-2.0, c3=-0.9, c3E=-1.3)),
        (30, dict(c1=1.05, c1E=1.3, c4=-0.7, c4E=-0.9, c2=0.4, c2E=0.5, c3=-0.8, c3E=-1.0)),
        (45, dict(c1=1.05, c1E=1.3, c4=-0.7, c4E=-0.9, c2=0.4, c2E=0.5, c3=-0.8, c3E=-1.0))]
_TABB = dict(c1=0.75, c1E=1.15, c4=-0.55, c4E=-0.8, c2=-1.3, c2E=-2.0, c3=-0.7, c3E=-1.0)      # wind ∥ ridge (case B: walls 5/6, roof flat-like)

def cpcg(slope, parallel=False):
    if parallel: return dict(_TABB)
    s = max(0.0, min(45.0, slope))
    for (a, ta), (b, tb) in zip(_TAB[:-1], _TAB[1:]):
        if a <= s <= b:
            f = 0 if b == a else (s - a) / (b - a)
            return {k: ta[k] + f * (tb[k] - ta[k]) for k in ta}
    return dict(_TAB[-1][1])

def ce(h, terrain):
    h = max(h, 6.0)
    return max(0.9, (h / 10.0) ** 0.2) if terrain == "A" else max(0.7, 0.7 * (h / 12.0) ** 0.3)

def compute(o, h_mid, h_eave, rise, Bx, By, slope, ridge_axis, col_h):
    """o = {group, V50, TF, useTF, Iw, terrain} ; Bx / By = plan size along X / Y ; ridge_axis 'x' | 'y' | None (hip / shed: case A both ways)
    returns story forces at the roof diaphragm for wind along X and along Y (kg) with the working"""
    V50, TF = float(o.get("V50", 25.0)), float(o.get("TF", 1.0)); V = V50 * (TF if o.get("useTF", True) else 1.0)
    Iw = float(o.get("Iw", 1.0)); q = 0.5 * 1.25 * V ** 2 / 9.806
    ter = "A" if V <= 25.0 + 1e-9 else o.get("terrain", "B")       # ข้อ 2.4.1 ข้อยกเว้น: V = TF·V50 ≤ 25 ม./วินาที (สูงไม่เกิน 80 ม.) → ภูมิประเทศแบบ A เท่านั้น
    Ce = ce(h_mid, ter)
    out = dict(V=V, V50=V50, TF=TF, Iw=Iw, q=q, Ce=Ce, terrain=ter, terrain_forced=ter != o.get("terrain", "B"), h=max(h_mid, 6.0), h_eave=h_eave, rise=rise, slope=slope, dir={})
    for d, Bw, Bl in (("x", By, Bx), ("y", Bx, By)):          # wind along X loads the wall of width By (⟂ X)
        par = ridge_axis == d                                  # wind parallel to the ridge
        c = cpcg(slope, par); zl = max(min(0.1 * min(Bx, By), 0.4 * max(h_mid, 6.0)), 0.04 * min(Bx, By), 1.0); y = min(max(6.0, 2 * zl), Bw)
        wall = (c["c1"] - c["c4"]) * (Bw - y) + (c["c1E"] - c["c4E"]) * y          # per m height
        roof = 0.0 if par else ((c["c2"] - c["c3"]) * (Bw - y) + (c["c2E"] - c["c3E"]) * y)
        F = Iw * q * Ce * (wall * (col_h / 2 + max(h_eave - col_h, 0.0)) + roof * rise)
        out["dir"][d] = dict(cp=c, y=y, wall=wall, roof=roof, F=max(F, 0.0), par=par, Bw=Bw)
    c = cpcg(slope); out["uplift"] = Iw * q * Ce * min(c["c2E"], c["c2"], c["c3E"]) - Iw * q * 0.3 * 0   # worst roof suction (kg/m²) — internal pressure neglected
    return out


# ---- components & cladding / secondary members (roof): figures ข.3 (α ≤ 7°) and ข.5 (7° < α ≤ 27° gable & hip ; 27° < α ≤ 45° gable)
#   CpCg vs design tributary area A (m², log-linear between the break points) ; zones r (interior), s (edge strips), c (corners) ;
#   upper-surface values (note 3) — read from the printed figures of มยผ. 1311-50 (16 Dec 2026)
_CC = {   # slope band → zone → [(A, CpCg suction)], positive (all zones)
    "le7": dict(r=[(1, -1.85), (10, -1.5)], s=[(1, -2.5), (100, -2.5)], c=[(1, -5.45), (10, -2.0)], pos=[(1, 0.5), (10, 0.3)]),
    "le27": dict(r=[(1, -2.5), (10, -2.0)], s=[(1, -4.1), (10, -2.6)], c=[(1, -5.0), (10, -4.0)], pos=[(1, 0.8), (10, 0.5)]),
    "le45": dict(r=[(1, -1.8), (10, -1.5)], s=[(1, -2.1), (10, -1.85)], c=[(1, -2.1), (10, -1.85)], pos=[(1, 1.6), (10, 1.45)]),
}
_CCO = {   # overhangs (net, upper + lower surface ; no internal pressure added)
    "le7": dict(r=[(1, -3.2), (10, -3.0), (50, -2.0)], s=[(1, -3.2), (10, -3.0), (50, -2.0)], c=[(1, -5.45), (10, -1.5)]),
    "le27": dict(r=[(1, -1.65), (10, -1.65)], s=[(1, -4.15), (10, -4.15)], c=[(1, -7.0), (10, -4.7)]),
    "le45": dict(r=[(1, -1.8), (10, -1.8)], s=[(1, -3.85), (10, -3.3)], c=[(1, -3.85), (10, -3.3)]),
}
def _logi(pts, A):
    import math as _m
    a = max(A, 1e-6)
    if a <= pts[0][0]: return pts[0][1]
    for (a1, v1), (a2, v2) in zip(pts, pts[1:]):
        if a <= a2: return v1 + (v2 - v1) * (_m.log10(a) - _m.log10(a1)) / (_m.log10(a2) - _m.log10(a1))
    return pts[-1][1]
def cc_overhang(slope, A, zone): return _logi(_CCO[cc_band(slope)][zone], A)
def cc_area(L, sp): return L * max(sp, L / 3.0)      # effective area: span × width, width ≥ span/3
ZONE_NM = dict(r="r (พื้นที่ภายใน)", s="s (แถบขอบ)", c="c (มุม)")
def cc_band(slope): return "le7" if slope <= 7.0 else ("le27" if slope <= 27.0 else "le45")
def cc_roof(slope, A, zone):
    """CpCg of a roof zone for a member of effective area A (m²) ; α ≤ 7°: s is never more severe than c (figure ข.3)"""
    v = _logi(_CC[cc_band(slope)][zone], A)
    if zone == "s" and cc_band(slope) == "le7": v = max(v, _logi(_CC["le7"]["c"], A))
    return v
def cc_z(Bx, By, H):
    """edge / corner zone width z: min(10 % least dimension, 40 % H) ≥ max(4 % least dimension, 1 m)"""
    d = min(Bx, By); return max(min(0.1 * d, 0.4 * H), 0.04 * d, 1.0)


# ---- walls, components & cladding (figure ข.2): zones e (within z of a corner) and w ; log-linear between A = 1 and 50 m² ; read from the printed figure
_CCW = dict(e=[(1, -2.05), (50, -1.5)], w=[(1, -1.8), (50, -1.5)], pos=[(1, 1.75), (50, 1.3)])
CPI_RANGE = (-0.45 * 2.0, 0.30 * 2.0)          # CpiCgi, ข้อ 2.6.2 กรณีที่ 2 (−0.45 … +0.3) × Cgi 2.0
def cc_wall(A, zone):
    """net CpCg − CpiCgi governing for a wall panel of effective area A: max(|suction| + 0.6, positive + 0.9)"""
    return max(abs(_logi(_CCW[zone], A)) + CPI_RANGE[1], _logi(_CCW["pos"], A) - CPI_RANGE[0])
