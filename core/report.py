# -*- coding: utf-8 -*-
import os as _os_pd; P_DIR = _os_pd.environ.get("RC_PROJ_DIR") or _os_pd.path.dirname(_os_pd.path.abspath(__file__))   # project folder: env RC_PROJ_DIR or this script's folder
import math, os, base64, re
import rfonts
import rcenv
from engine import *
from pile_catalog import PILE_CAT
from qto import QTO, SUM, STEEL_W, ROOF_AREA, ROOF_AREA_SLOPE
FCT2 = "%gDL+%gLL" % (KD, KL)
def okc(v): return "<span class='ok'>OK</span>" if v else "<span class='ng'>NG</span>"

FIG = P_DIR + "/fig"
def img(name, w="100%", h=None, maxh=None):
    """every figure centred on the page (block + auto margins) ; maxh caps tall drawings (footing details)"""
    C = "display:block; margin:2px auto;"
    if h: return '<img src="%s" style="%s height:%s; max-width:100%%">' % (rcenv.file_uri(os.path.join(FIG, name)), C, h)
    if maxh: return '<img src="%s" style="%s max-width:%s; max-height:%s; width:auto; height:auto">' % (rcenv.file_uri(os.path.join(FIG, name)), C, w, maxh)
    return '<img src="%s" style="%s width:%s">' % (rcenv.file_uri(os.path.join(FIG, name)), C, w)
def n0(v): return "{:,.0f}".format(v)
def n1(v): return "{:,.1f}".format(v)
def n2(v): return "{:,.2f}".format(v)
def n3(v): return "{:,.3f}".format(v)
def bars(t): return "%d-DB%d" % t
H = []
def P(s): H.append(s)
STEEL_ON = bool(SCOPE_ROOF) and ROOF_EDIT.get("type") not in ("flat", "none")      # steel roof designed (not chosen → its calculations are left out of the book)
FLAT_BOOK = bool(FLAT and FLAT.get("panels"))
def page(cls="page"): P('<div class="%s">' % cls)
def endp(): P("</div>")
def LAT_B(wrap=False): P("<!--LATBW-->" if wrap else "<!--LATB-->")        # wind / seismic pages, copied into Wind_Seismic_Calculation_Report.pdf
def LAT_E(): P("<!--LATE-->")
def story_block(kind, no):
    """storey forces drawn on the building + table by level (same numbers as the 3D page “แรงเข้าแต่ละชั้น”)"""
    L_ = lat_story_levels(kind)
    if not L_: return ""
    f_ = "lat3d_%s.png" % kind
    return ("<h3>%s %s</h3>" % (no, "แรงแผ่นดินไหวเข้าแต่ละชั้น" if kind == "E" else "แรงลมเข้าแต่ละชั้น")
            + (img(f_, "100%") if os.path.exists(os.path.join(FIG, f_)) else "")
            + "<table class='cs'><tr><th class='l'>ระดับ</th><th>z (ม.)</th><th>Fx (กก.)</th><th>Fy (กก.)</th><th>Vx ชั้น (กก.)</th><th>Vy ชั้น (กก.)</th></tr>"
            + "".join("<tr><td class='l'>%s</td><td>%.2f</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (nm_, z_, n0(Fx), n0(Fy), n0(Vx), n0(Vy)) for n_, nm_, z_, Fx, Fy, Vx, Vy in reversed(L_))
            + "<tr><th class='l' colspan='2'>รวม (แรงเฉือนที่ฐาน)</th><th>%s</th><th>%s</th><th>%s</th><th>%s</th></tr></table>" % (n0(sum(r[3] for r in L_)), n0(sum(r[4] for r in L_)), n0(L_[0][5]), n0(L_[0][6]))
            + "<p class='note'>F = แรงที่ใส่ที่ระดับนั้น (%s) ; V = แรงเฉือนในชั้นใต้ระดับนั้น = ผลรวม F ตั้งแต่ระดับนั้นขึ้นไป ; ไม่คูณ factor (ออกแบบใช้ %s)</p>" % (
                "Fx = Cvx·V, Cvx = wx·hx^k / Σwi·hi^k" if kind == "E" and len(L_) > 1 else ("แรงเฉือนชั้นทั้งหมดที่หลังคา" if kind == "E" else "แรงลมบนผนังและหลังคาแบ่งตามความสูง"),
                " ; ".join(cb[3] for cb in CODE["E_combos" if kind == "E" else "W_combos"])))
fc, fy, fys = MAT["fc"], MAT["fy"], MAT["fys"]
for _k in ("project", "owner", "engineer", "license", "location"):
    if not META[_k]: META[_k] = "................................"

CSS = """table.cs{border-collapse:collapse;width:100%;font-size:8.6pt;line-height:1.2;margin:1px 0 3px}table.cs td,table.cs th{border:none;border-bottom:0.4px solid #e2e2e2;padding:0.6px 4px;text-align:right}table.cs td.l,table.cs th.l{text-align:left}table.cs td.f{color:#1f4fd6}table.cs th{background:#f3f5f8}

@page { size: A4; margin: 30mm 15mm 26mm 18mm; }   /* bottom = the PDF footer margin (_BOT): body text never runs into the signature block */
body { font-family: Arial, 'Liberation Sans', 'Noto Sans Thai', sans-serif; font-size: 10.5pt; color:#111; line-height:1.45; }
.page { page-break-after: always; }
h1 { font-size: 15pt; color:#0b3c5d; border-bottom: 2px solid #0b3c5d; padding-bottom:3px; margin: 2px 0 8px 0;}
h2 { font-size: 12.5pt; color:#0b3c5d; margin: 10px 0 5px 0;}
h3 { font-size: 11pt; margin: 8px 0 4px 0; color:#333;}
table { border-collapse: collapse; width:100%; margin: 4px 0 8px 0; font-size: 9pt;}
th, td { border: 0.6px solid #888; padding: 2px 5px; text-align:center;}
th { background:#e8eef4; }
td.l { text-align:left; }
.ok { color:#1a7f37; font-weight:bold;} .ng { color:#c62828; font-weight:bold;}
table.calc { width:100%; border-collapse:collapse; margin:4px 0 6px 0; font-size:9pt; line-height:1.42; page-break-inside:auto; }
table.calc td { border:none; padding:0.8px 4px; text-align:left; vertical-align:top; background:none; }
table.calc td.ck { width:27mm; font-weight:bold; color:#0b3c5d; white-space:normal; padding-left:0; }
table.calc td.cv.ci { padding-left:14px; }
table.calc td.ch { font-weight:bold; color:#0b3c5d; padding:4px 0 1px 0; }
table.calc tr { page-break-inside:avoid; }
tr { page-break-inside:avoid; break-inside:avoid; }
.note { font-size: 8.8pt; color:#444;}
.cover { text-align:center; padding-top: 40px; }
.cover .t1 { font-size: 24pt; color:#0b3c5d; font-weight:bold; margin-top: 50px;}
.cover .t2 { font-size: 16pt; margin-top: 12px;}
.box { border:1px solid #0b3c5d; padding:14px; margin: 40px auto; width: 75%; text-align:left; font-size:12pt;}
.sign { margin: 50px auto 0 auto; width: 70%; text-align:center; font-size: 11pt;}
.two { display:flex; gap:10px; } .two > div { flex:1; }
"""

# ---------------------------------------------------------------- COVER
page("page cover")
P('<div class="t1">รายการคำนวณออกแบบโครงสร้าง</div>')
P('<div class="t2">อาคาร ค.ส.ล. ชั้นเดียว และโครงหลังคาเหล็กรูปพรรณ<br>(Engineering Calculation Report – Ultimate Strength Design)</div>')
P('<div class="box">')
P('<b>ชื่อโครงการ:</b> %s<br><b>เจ้าของโครงการ:</b> %s<br><b>วิศวกรผู้ออกแบบ:</b> %s<br><b>เลขทะเบียนใบอนุญาต:</b> %s<br><b>วันที่:</b> %s<br><b>แบบอ้างอิง:</b> %s' %
  (META["project"], META["owner"], META["engineer"], META["license"], META["date"], META["source"]))
P('</div>')
P('<div class="box" style="font-size:10.5pt">ไฟล์ประกอบรายการคำนวณ: BOQ_and_QTO_Backup_Sheet.xlsx, Structural_Model_3D.json, Structural_Details.dxf</div>')
P('<div class="sign">ลงชื่อ ......................................................... วิศวกรผู้ออกแบบ<br>(%s)<br>%s<br><br>วันที่ ........./........./.........</div>' % (META["engineer"], META["license"]))
endp()

# ---------------------------------------------------------------- CONTENTS
page()
P("<h1>สารบัญ</h1>@TOC@")                        # filled from the real <h1>/<h2> headings after assembly ; page numbers from the PDF (second pass)
# ---------------------------------------------------------------- CHECK SUMMARY (every NG of every member type — engine NG_ALL ; page numbers filled after the first PDF pass)
page()
P("<h1>สรุปผลการตรวจสอบ</h1>")
_CHK = ["คาน ค.ส.ล. (ดัด เฉือน บิด แอ่นตัว รายละเอียดเหล็ก%s)" % (" ความเหนียว" if SEIS_DET.get("on") else ""), "คานเหล็กรูปพรรณ", "เสาและตอม่อ (P-M สองแกน ความชะลูด กรณีแรงด้านข้าง/แรงยก)",
        "ฐานราก (กำลัง รายละเอียด แรงด้านข้าง)", ("โครงหลังคาเหล็ก แรงยก%s จุดต่อ" % (" ค้ำยัน" if ROOF_BRACE.get("on") else "")) if STEEL.get("rafter") else "", "ผนังรับลม" if WALLW.get("on") else "", "โครงข้อแข็ง 3 มิติ" if FRAME3D.get("on") else "",
        "พื้นยื่น" if CSLABS else "", "บันได" if STAIR_DES else "", "สระว่ายน้ำ (ACI 350)" if POOLS else "", "พื้น S1" if (SLAB_RES or {}).get("S1") else "", "Flat slab" if (FLAT and FLAT.get("panels")) else "",
        "ระบบโครงสร้างและการเคลื่อนตัว (แผ่นดินไหว/ลม)" if (SEISR.get("on") or WINDR.get("on")) else ""]
P("<p>รายการที่ตรวจ: " + " · ".join(x for x in _CHK if x) + "</p>")
if NG_ALL:
    P("<p class='ng'><b>ไม่ผ่าน %d รายการ</b> — แก้ในหน้าโมเดล 3D แล้วสั่ง ⚡ Run ; รายการที่ผู้ออกแบบกำหนดหน้าตัดเอง โปรแกรมไม่เปลี่ยนให้ (มีหน้าตัดที่แนะนำ)</p>" % len(NG_ALL))
    P("<table><tr><th>#</th><th>หมวด</th><th class='l'>ชิ้นส่วน</th><th class='l'>สาเหตุ</th><th>หัวข้อ</th><th>หน้า</th></tr>" + "".join(
        "<tr><td>%d</td><td>%s</td><td class='l'>%s</td><td class='l'><small>%s</small></td><td>%s</td><td class='ngpg' data-k='%d'>–</td></tr>" % (
            i_ + 1, NG_CAT.get(n_["cat"], n_["cat"]), n_["nm"], n_["why"], n_["sec"], i_) for i_, n_ in enumerate(NG_ALL)) + "</table>")
else:
    P("<p><span class='ok'><b>ผ่านทุกรายการ</b></span> — ไม่มีชิ้นส่วนที่ไม่ผ่านจากการตรวจทั้งหมดข้างต้น</p>")
P("<p class='note'>ค่าที่ยังเป็นค่าตั้งต้น (ดินและเสาเข็ม μ/Ha/Ta, กำลังดึงผนังอิฐ, ราคาต่อหน่วย) ต้องยืนยันก่อนใช้งานจริง</p>")
endp()
_SH = PROJ.get("sheets") or []
if _SH or PROJ.get("scope"):
    _built = "ฐานราก ตอม่อ คานคอดิน พื้นชั้น 1 และเสาชั้น 1" + ((" + พื้นหลังคา Flat Slab บนหัวเสา" if FLAT_BOOK else " + คานหลังคา ค.ส.ล. บนหัวเสาและโครงหลังคาเหล็ก") + (" (สร้างเพิ่มตามที่ผู้ใช้ยืนยัน — นอกเหนือแปลน)" if not (PROJ.get("scope") or {}).get("roof") else "") if SCOPE_ROOF else "")
    P("<h2>ขอบเขตแบบและโมเดล</h2><table><tr><th>หน้า</th><th>รหัสแผ่น</th><th>ประเภท (อ่านอัตโนมัติ)</th><th>ใช้สร้างโมเดล</th></tr>" +
      "".join("<tr><td>%s</td><td>%s</td><td class='l'>%s</td><td>%s</td></tr>" % (s_["page"], s_.get("code") or "-", s_["name"], "✓" if s_.get("used") else "-") for s_ in _SH) + "</table>"
      "<p class='note'>โมเดลที่สร้าง: " + _built + (" ; ไม่มีแปลนหลังคา/อเสในชุดแบบ จึงยังไม่สร้างส่วนหลังคา (ยืนยันได้ในหน้าโมเดล 3D › ขอบเขตแบบ/โมเดล)" if not SCOPE_ROOF else "") +
      (" ; เส้นกริดกำหนดอัตโนมัติจากแนวเสา (แบบไม่มีกริด)" if GRID_AUTO else " ; เส้นกริด %s / %s อ่านจากแบบ" % (", ".join(X), ", ".join(Y)) if X else "") + "</p>")
def _assume_li():
    """defaults, levels and section assumptions written from the project data (not from the first project's text)"""
    _pile = any(f_["kind"] == "pile" for f_ in FOOT); _spread = any(f_["kind"] != "pile" for f_ in FOOT)
    fnd = (("เสาเข็ม %s ยาว %g ม. (Pa %s กก./ต้น)" % (LOAD.get("pile", "-"), LOAD.get("pile_L", 0), n0(LOAD.get("pile_Pa", 0)))) if _pile else "") + (" / " if _pile and _spread else "") + \
          (("ฐานแผ่ q,a %g ตัน/ตร.ม." % LOAD["qa"]) if _spread else "")
    roof_ = ("Flat slab บนหัวเสา" if FLAT_BOOK else "หลังคาเหล็ก ลาด %g° ชายคา %.2f ม. (DL %g / LL %g กก./ตร.ม.)" % (LOAD["slope_deg"], LOAD["overhang"], LOAD["roof_DL"], LOAD["roof_LL"])) if SCOPE_ROOF else "ไม่มีส่วนหลังคาในโมเดล"
    li1 = ("<li>ค่าที่ใช้ (ปรับได้ที่ Design › ตั้งค่าการออกแบบ ในหน้าโมเดล 3D แล้วกด Run): f'c %s ksc, SR24/SD%d, เสาสูง %.2f ม., ผนังครึ่งแผ่น %g กก./ตร.ม. สูง %.2f ม. / เต็มแผ่น %g กก./ตร.ม. สูง %.2f ม., "
           "SDL %g / LL %g กก./ตร.ม., ฐานราก: %s, %s</li>") % (n0(MAT["fc"]), MAT["fy"] / 100, GEO["col_h"], LOAD["wall_unit"], LOAD["wall_h"], LOAD.get("wall20_unit", 2 * LOAD["wall_unit"]), LOAD.get("wall20_h", LOAD["wall_h"]),
                                                                LOAD["SDL"], LOAD["LL"], fnd or "-", roof_)
    tops = {}
    for z_ in SLABS: tops.setdefault(z_["mark"], set()).add(round(z_.get("top", GEO["floor_top"]), 2))
    _rm = sorted({"ค.ส.ล." if l_["mat"] != ST else "เหล็กรูปพรรณ" for l_ in LINES if l_["level"] == Rf})
    li2 = (("<li>อาคาร %d ชั้น — ความสูงชั้น %s ม. ; ผังชั้น 2 ขึ้นไปเหมือนชั้น 1 (ชั้นทั่วไป: คาน พื้น ผนัง ชุดเดียวกัน)%s ; หลังคาที่ระดับ +%.2f ม.</li>" % (
        NSTORY, " / ".join("%.2f" % h_ for h_ in STORY_H), ("" if not FLOOR_INFO else " ยกเว้นชั้น " + ", ".join(str(f_["m"]) for f_ in FLOOR_INFO) +
        " ที่มีผังของตัวเอง (ตัดคาน/พื้น หรือน้ำหนักต่างจากชั้นทั่วไป — ดูตารางผังรายชั้นในหัวข้อโครง 3 มิติ)") +
        ((" ; พื้นวางบนดินชั้น 1 (%s) เป็นพื้นแขวนหล่อในที่ S1 หนา %.2f ม. ในชั้น 2–%d (น้ำหนักลงคานทุกด้าน, ออกแบบรวมกับพื้น S1)" % (", ".join(UPPER_GS), SLAB_SEC["S1"]["t"], NSTORY)) if UPPER_GS else ""), GEO["z_roof"])) if NSTORY > 1 else "") + "<li>ระดับหลังพื้น %s ; หลังคานคอดิน +%.2f ม. ; ท้องฐานรากที่ระดับ %.2f ม. ตอม่อสูง %.2f ม. ; คานหลังคา %s ที่ระดับ +%.2f ม.</li>" % (
        " / ".join("%s %s" % (mk_, "/".join("%+.2f" % t_ for t_ in sorted(v_))) for mk_, v_ in sorted(tops.items())) or "-", GEO["floor_top"], GEO["ftg_base"], ped_h,
        " และ ".join(_rm) or "ไม่มี", GEO["z_roof"])
    marks_ = {}
    for g_, gi_ in GROUP_INFO.items(): marks_[g_] = "%dx%d" % (gi_["b"], gi_["h"])
    sl_ = sorted({(x_["mark"], x_["name"]) for x_ in STEEL_LINES})
    li3 = "<li>ขนาดคานที่ใช้: %s%s%s ; เสา/ตอม่อเริ่มที่ 20x20 ซม. แล้วตรวจกำลัง (ขยายได้ในหน้าโมเดล)</li>" % (
        ", ".join("%s %s" % kv for kv in marks_.items()) + " ซม.", (" ; คานเหล็ก " + ", ".join("%s %s" % m_ for m_ in sl_)) if sl_ else "",
        "" if (PROJ.get("sec") or {}) else " (แบบไม่ระบุขนาดคาน — กำหนดและตรวจกำลังโดยโปรแกรม)")
    return li1 + li2 + li3
P("<h2>ข้อมูลที่ผู้ใช้ยืนยัน และสมมติฐานที่วิศวกรกำหนดเพิ่มเติม</h2><ul class='note'>"
  "<li>แบบที่ได้รับ: " + META["source"] + " ; " + (PROJ.get("notes") or "ตำแหน่งเสา คาน และพื้นถอดจากแบบตามมาตราส่วน") + "</li>"
  + _assume_li() +
  "<li>จุดที่ต้องตรวจทาน: เสาสมมติ %s (มุมคานที่ไม่มีเสาในแบบ) ; คานที่ใช้เสาใกล้เคียงเป็นจุดรองรับแบบเยื้องศูนย์ %s ; คานสั้นที่ตัดออกเพราะหาจุดรองรับไม่ได้ %d เส้น</li>"
  "<li>@SEISNOTE@</li></ul>" % (", ".join(PROJ.get("assumed_cols") or []) or "-", ", ".join("%s→%s" % tuple(e) for e in (PROJ.get("eccentric") or [])) or "-", len(PROJ.get("dropped") or [])))
endp()

# ---------------------------------------------------------------- 1 CRITERIA
page()
P("<h1>1. ข้อกำหนดการออกแบบและมาตรฐานที่ใช้</h1>")
_std_li = ("<li><b>มาตรฐานที่เลือก: %s</b></li>" % CODE["name"]) + ("<li>มาตรฐานสำหรับอาคารคอนกรีตเสริมเหล็กโดยวิธีกำลัง วสท. 011008 และ มยผ. 1103 (สอดคล้อง ACI 318)</li>" if STD == "EIT" else "<li>ACI 318-19 Building Code Requirements for Structural Concrete (แปลงหน่วยเป็น ksc, กก.)</li>") + ("<li>มยผ. 1301/1302-61 การออกแบบอาคารต้านทานการสั่นสะเทือนของแผ่นดินไหว (แรงสถิตเทียบเท่า)</li>" if SEISR.get("on") else "")
P("<h2>1.1 มาตรฐานอ้างอิง</h2><ul>" + _std_li +
  "<li>กฎกระทรวงกำหนดการออกแบบโครงสร้างอาคารและลักษณะและคุณสมบัติของวัสดุที่ใช้ในงานโครงสร้างอาคาร พ.ศ. 2566 (ใช้แทนกฎกระทรวงฉบับที่ 6 (พ.ศ. 2527))</li>"
  + ("<li>AISC 360-16 Specification for Structural Steel Buildings — วิธี LRFD (U = 1.2D + 1.6L, φ = 0.90) สำหรับโครงหลังคาเหล็ก</li>" if STEEL_METHOD == "LRFD" else "<li>มาตรฐานการออกแบบอาคารเหล็กรูปพรรณ วสท. (วิธีหน่วยแรงใช้งาน ASD) สำหรับโครงหลังคา</li>") +
  "<li>มอก. 20 (SR24), มอก. 24 (SD%d), มอก. 107 (เหล็กโครงสร้างรูปพรรณกลวง)</li></ul>" % (MAT["fy"] / 100))
P("<h2>1.2 คุณสมบัติวัสดุ</h2><table><tr><th>รายการ</th><th>ค่า</th><th>หมายเหตุ</th></tr>"
  "<tr><td class='l'>กำลังอัดคอนกรีต f'c (ทรงกระบอก 28 วัน)</td><td>%s ksc</td><td>ฐานราก เสา คาน พื้น</td></tr>"
  "<tr><td class='l'>โมดูลัสคอนกรีต Ec = 15,100√f'c</td><td>%s ksc</td><td></td></tr>"
  "<tr><td class='l'>เหล็กข้ออ้อย SD%d fy</td><td>%s ksc</td><td>เหล็กยืน/เหล็กหลัก DB</td></tr>"
  "<tr><td class='l'>เหล็กกลม SR24 fy</td><td>%s ksc</td><td>เหล็กปลอก/พื้น RB</td></tr>"
  "<tr><td class='l'>ระยะหุ้มคอนกรีต ฐานราก / เสา-คาน / พื้น</td><td>%.1f / %.1f / %.1f ซม.</td><td>ตามผู้ใช้กำหนด</td></tr>"
  "<tr><td class='l'>เหล็กรูปพรรณกล่อง Fy, E</td><td>2,400 / 2.04x10⁶ ksc</td><td>Fb=0.60Fy, Fv=0.40Fy</td></tr>"
  "<tr><td class='l'>กำลังรับน้ำหนักดินที่ยอมให้ q,a (ฐานแผ่)</td><td>%g ตัน/ตร.ม.</td><td>ตามผู้ใช้กำหนด (ควรยืนยันด้วยผลเจาะสำรวจดิน)</td></tr></table>" % (
      n0(MAT["fc"]), n0(MAT["Ec"]), MAT["fy"] / 100, n0(MAT["fy"]), n0(MAT["fys"]), MAT["cover_ftg"], MAT["cover"], MAT["cover_slab"], LOAD["qa"]))
P("<h2>1.3 ตัวคูณน้ำหนักบรรทุกและตัวคูณลดกำลัง</h2><div class='calc'>"
  + "U = %g DL + %g LL%s   (%s)\n" % (KD, KL, " และ U = 1.4 DL" if D14 else "", "กฎกระทรวง พ.ศ. 2566 ข้อ 7" if STD == "EIT" else "ACI 318-19 ตาราง 5.3.1")
  + "φ ดัด = %.2f | φ เฉือน = %.2f | φ เสาปลอกเดี่ยว = %.2f (%s)\n" % (PHI_B, PHI_V, PHI_C, "เพิ่มเป็น 0.90 เมื่อแรงอัดต่ำ" if STD == "EIT" else "แปรผันตามความเครียดเหล็กดึง εt: 0.65 → 0.90")
  + ("".join("กรณีแผ่นดินไหว: U = %s\n" % cb[3] for cb in CODE["E_combos"]) if SEISR.get("on") else "")
  + "ρmax = 0.75ρb = %.4f  ,  As,min = 14bd/fy  (หรือ 4/3 As,req)  ,  พื้น As,min = 0.0025bt (SR24) / 0.0018bt (SD40)</div>" % rho_max)
P("<h2>1.4 น้ำหนักบรรทุกที่ใช้ออกแบบ (ข้อมูลจากผู้ใช้)</h2><table><tr><th>รายการ</th><th>ค่า</th></tr>"
  "<tr><td class='l'>น้ำหนักพื้น PS (แผ่นพื้น 5 ซม. + ทับหน้า 5 ซม.) / พื้น S1 หนา 10 ซม.</td><td>%s กก./ตร.ม.</td></tr>"
  "<tr><td class='l'>น้ำหนักคงที่เพิ่มเติม SDL</td><td>%s กก./ตร.ม.</td></tr>"
  "<tr><td class='l'>น้ำหนักบรรทุกจรพื้น LL (ห้องต่างๆ)</td><td>%s กก./ตร.ม.</td></tr>"
  "<tr><td class='l'>บันได (ไม่มีแบบขยาย) DL / LL บนพื้นที่ฉาย</td><td>%s / %s กก./ตร.ม.</td></tr>"
  "<tr><td class='l'>ผนังอิฐมอญ 10 ซม.: %s กก./ตร.ม. x สูง %.2f ม.</td><td>%s กก./ม.</td></tr>"
  "<tr><td class='l'>ผนัง 20 ซม. (เต็มแผ่น): %s กก./ตร.ม. x สูง %.2f ม.</td><td>%s กก./ม.</td></tr>"
  "<tr><td class='l'>หลังคา DL %s กก./ตร.ม. (ตามลาด) ÷ cos%g° + จันทัน/แป/อกไก่/ข้อต่อ %.1f</td><td>%.1f กก./ตร.ม. (พื้นที่ฉาย)</td></tr>"
  "<tr><td class='l'>หลังคา LL</td><td>%s กก./ตร.ม.</td></tr></table>" % (
      n0(SLAB_DL), n0(LOAD["SDL"]), n0(LOAD["LL"]), n0(LOAD["stair_DL"]), n0(LOAD["LL_stair"]), n0(LOAD["wall_unit"]), LOAD["wall_h"], n0(LOAD["wall10"]),
      n0(LOAD["wall20_unit"]), LOAD["wall20_h"], n0(LOAD["wall20"]), n0(LOAD["roof_DL"]), LOAD["slope_deg"], ROOF_STEEL_SW, ROOF_D, n0(LOAD["roof_LL"])))
P("<p class='note'>ชนิดอาคาร: %s (ประเภทความสำคัญ %s) — น้ำหนักบรรทุกจรไม่น้อยกว่ากฎกระทรวงการออกแบบโครงสร้างอาคาร พ.ศ. 2566 ข้อ 11</p>" % (BLD_NAME, IMPORTANCE))
endp()
page()
P("<h2>1.5 ตารางน้ำหนักบรรทุกจรตามกฎหมายควบคุมอาคาร (กฎกระทรวง พ.ศ. 2566 ข้อ 12) – บางส่วน</h2>")
P("<table><tr><th>ประเภทการใช้งาน</th><th>LL (กก./ตร.ม.)</th></tr>"
  "<tr><td class='l'>หลังคา</td><td>50</td></tr><tr><td class='l'>กันสาดหรือหลังคาคอนกรีต</td><td>100</td></tr>"
  "<tr><td class='l'>ดาดฟ้า</td><td>200</td></tr>"
  "<tr><td class='l'><b>บ้านพักอาศัย – ห้องต่างๆ, ระเบียง และบันได</b></td><td><b>200</b></td></tr>"
  "<tr><td class='l'>ตึกแถว/ห้องแถว ส่วนพักอาศัย</td><td>200</td></tr><tr><td class='l'>ตึกแถว ส่วนพาณิชย์</td><td>300</td></tr>"
  "<tr><td class='l'>โรงแรม อาคารชุด หอพัก – ห้องนอน ห้องนั่งเล่น ห้องน้ำ</td><td>200</td></tr>"
  "<tr><td class='l'>สำนักงาน/ธนาคาร – สำนักงาน / ห้องโถง ทางเดิน</td><td>250 / 300</td></tr>"
  "<tr><td class='l'>อาคารเรียน – ห้องเรียน / ห้องโถง บันได</td><td>250 / 400</td></tr>"
  "<tr><td class='l'><b>ที่จอดรถยนต์ไม่เกิน 7 ที่นั่ง และรถจักรยานยนต์</b></td><td><b>300</b></td></tr>"
  "<tr><td class='l'>ตลาด ห้างสรรพสินค้า – ขายปลีก / ขายส่ง</td><td>400 / 500</td></tr>"
  "<tr><td class='l'>คลังสินค้า พื้นที่โรงงาน</td><td>500</td></tr>"
  "<tr><td class='l'>ที่จอดรถโดยสารและรถบรรทุกเปล่า</td><td>800</td></tr></table>")
P("<p class='note'>สรุป: LL พื้น 200 กก./ตร.ม. และ LL หลังคา 50 กก./ตร.ม. ที่ใช้ออกแบบ ≥ ค่าขั้นต่ำตามกฎหมายสำหรับบ้านพักอาศัย (200 / 50) จึงใช้ได้ "
  "บันไดใช้ 300 กก./ตร.ม. (สูงกว่าค่าขั้นต่ำ เผื่อความปลอดภัย) ; กฎกระทรวง พ.ศ. 2566 ใช้บังคับแทนกฎกระทรวงฉบับที่ 6 (พ.ศ. 2527) ซึ่งถูกยกเลิกแล้ว</p>")
P("<p class='note'><b>วิธีวิเคราะห์โครงสร้าง: %s</b></p>" % (
  "FEM — พื้นหล่อในที่สองทาง %d แผ่น%s เป็น plate element (Kirchhoff ACM 4 จุดต่อ ชิ้น ≤ 0.50 ม., ความแข็ง %s) ต่อร่วมกับคาน/เสาในโครงข้อแข็ง 3 มิติ ; "
  "น้ำหนักพื้นเข้าคานตามความแข็งจริงของพื้นและคาน (ไม่ใช้พื้นที่รับน้ำหนัก 45°) ; คานออกแบบจากโครง 3 มิติล้วน (ไม่ใช้ค่าต่ำสุดปลายคาน ACI 6.5.2) ; พื้นออกแบบจากโมเมนต์ Wood–Armer ; "
  "บันไดวิเคราะห์แยกเป็นแผ่นพับ shell (ท้องบันได + ชานพักต่อเนื่อง) ได้โมเมนต์และแรงปฏิกิริยาลงคาน/เสาชานพัก ; ขอบพื้นที่วางบนผนังรับแรงเฉือน/ปล่องลิฟต์รองรับด้วยผนัง ; พื้นสำเร็จรูป/พื้นวางบนดิน ยังถ่ายน้ำหนักแบบพื้นที่รับน้ำหนัก ; การแอ่นตัวของคานและแรงลงเสาสำหรับฐานรากยังคำนวณจากการถ่ายน้ำหนักแบบพื้นที่รับน้ำหนัก (ผลรวมเท่ากัน)" % (
      len(SLAB_FEM), (" (ทุกชั้นของผังชั้นซ้ำ ใช้ค่าสูงสุดของทุกชั้น)" if (NSTORY > 1 and not EXPL) else ""), "Ig" if FRAME_IG == "gross" else "0.25Ig (ACI 6.6.3.1.1)")
  if FEM_ON else ("Frame + Coefficient — โครงข้อแข็ง 3 มิติ (Direct Stiffness) + พื้นวิธีสัมประสิทธิ์ ACI/วสท. วิธีที่ 2 + ถ่ายน้ำหนักพื้นแบบพื้นที่รับน้ำหนัก 45°"
                  )))
P("<h2>1.6 ขั้นตอนการวิเคราะห์</h2><ol class='note'>"
  "<li>ถ่ายน้ำหนักพื้นสำเร็จรูป (One-way) ลงคานที่รองรับปลายแผ่น: w = q·L/2; พื้นสองทาง S1 แบ่งน้ำหนักด้วยเส้น 45° — ด้านสั้นรับสามเหลี่ยม ด้านยาวรับคางหมู ใส่ตามรูปจริงแบบขั้นบันได 10 ช่วง (โมเมนต์เท่าน้ำหนักเทียบเท่า qS/3, (qS/3)(3−m²)/2 ; แรงปฏิกิริยาถูกต้อง รวม = q·S·L)</li>"
  "<li>คานรองวิเคราะห์ก่อน แล้วถ่ายแรงปฏิกิริยาเป็นแรงจุดลงคานหลัก</li>"
  "<li>คานต่อเนื่องวิเคราะห์ด้วยวิธี Direct Stiffness (จุดรองรับแบบหมุดที่เสา) พร้อมการจัดวางน้ำหนักจรแบบสลับช่วง (Pattern Live Load) เพื่อหา Envelope ของ Mu และ Vu</li>"
  "<li>หลังคา: จันทันพาดคานหลังคา@RBMAT@ ริมอาคารถึงอกไก่ (มีชายคายื่น @OVH@ ม.) → แรงแผ่ลงคานหลังคา ; อกไก่ถ่ายลงดั้ง CS/โครงขื่อ → แรงจุดลงคานหลังคา ; คานหลังคาวิเคราะห์เป็นคานต่อเนื่องบนหัวเสา</li>"
  "<li>แรงลงเสา = ผลรวมแรงปฏิกิริยาคานหลังคา@RBMAT@ (เสาชั้น 1) + คานคอดิน (ตอม่อ) + น้ำหนักตัวเอง; โมเมนต์ในเสาประมาณจากโมเมนต์ปลายคาน (wL²/16 เสาริม, ผลต่าง FEM/12 เสากลาง) : เสาชั้น 1 ใช้ค่ามากของโมเมนต์คานหลังคาและครึ่งหนึ่งของคานคอดิน ตอม่อใช้ครึ่งหนึ่งของคานคอดิน รวมสองแกน Mx+My และขยายผลความชะลูด δns</li></ol>")
endp()

# ---------------------------------------------------------------- 2 PLAN DATA
page()
P("<h1>2. ข้อมูลแบบ แนวผนัง และการถ่ายน้ำหนัก</h1>")
_bx = [min(v[0] for v in EXTRA_COLS.values()), max(v[0] for v in EXTRA_COLS.values())]; _by = [min(v[1] for v in EXTRA_COLS.values()), max(v[1] for v in EXTRA_COLS.values())]
P("<h2>2.1 กริดและเสา</h2><div class='calc'>ขอบเขตเสา: X %.2f – %.2f ม. , Y %.2f – %.2f ม. (X ตามกริด @GRIDX@, Y ตามกริด @GRIDY@)\n"
  "เสา %d ต้น (พิกัดจากแบบ):\n%s\n"
  "คานคอดิน %d แนว (คานหลัก/รองถอดจากแบบ) ; พื้น PS %d แผ่น, S1 %d แผ่น</div>" % (_bx[0], _bx[1], _by[0], _by[1], len(COLS),
  "  ".join("%s(%.2f,%.2f)" % (c, EXTRA_COLS[c][0], EXTRA_COLS[c][1]) for c in COLS), len([l for l in LINES if l["level"] == F]),
  len([s_ for s_ in SLABS if s_["mark"] == "PS"]), len([s_ for s_ in SLABS if s_["mark"] == "S1"])))
P("<h2>2.2 แนวผนังบนคานคอดิน (สมมติ — ไม่มีแปลนสถาปัตย์ ; ผนังอิฐ สูง 3.00 ม.)</h2><table><tr><th>แนวคาน</th><th>ช่วง (ม.)</th><th>หนา (ซม.)</th><th>w (กก./ม.)</th><th class='l'>รายละเอียด</th></tr>")
for lid, a, b, w, t, d in WALLS:
    P("<tr><td>%s</td><td>%.2f – %.2f</td><td>%s</td><td>%s</td><td class='l'>%s</td></tr>" % (lid, a, b, t, n0(w), d))
P("</table>")
P("<h2>2.3 การถ่ายน้ำหนักพื้นลงคาน (service, กก./ม.)</h2><table><tr><th>พื้น</th><th>ลงคาน</th><th>ช่วง (ม.)</th><th>w DL+SDL</th><th>w LL</th></tr>")
for sid, lid, a, b, wD, wL in SLAB_TO_BEAM:
    P("<tr><td>%s</td><td>%s</td><td>%.2f – %.2f</td><td>%s</td><td>%s</td></tr>" % (sid, lid, a, b, n0(wD), n0(wL)))
P("</table>")
endp()
page()
import json as _json
try: _LVV = _json.load(open(os.path.join(FIG, "lv_views.json"), encoding="utf-8"))
except Exception: _LVV = dict(views=[], roof7=[], fig6=[], roof=None)
_VW = _LVV.get("views") or []
_MULTI = len(_VW) > 1
def _vlab(v): return "%s +%.2f" % (v["name"], v["z"])
P("<h2>2.3.1 ทิศทางการถ่ายน้ำหนักพื้นลงคาน — ทางเดียว / สองทาง (อ้างอิงสัญลักษณ์พื้นในแบบโครงสร้าง)%s</h2>" % ((" — " + _vlab(_VW[0])) if _MULTI else ""))
P(img("slab_transfer.png", "88%"))
P("<table><tr><th>พื้น</th><th class='l'>สัญลักษณ์ในแบบ</th><th>ขนาด (ม.)</th><th>m = S/L</th><th>การถ่ายน้ำหนัก</th><th class='l'>คานที่รับ</th></tr>")
for z in SLABS:
    Sx_, Sy_ = z["x"][1] - z["x"][0], z["y"][1] - z["y"][0]
    if z["kind"] == "plank": sym, m_, act = "PS ลูกศรสองหัวแนว %s" % z["span"].upper(), "-", "ทางเดียว ↔ %s" % z["span"].upper()
    elif z["kind"] == "ground": sym, m_, act = "GS (พื้นวางบนดิน)", "-", "ลงดินโดยตรง"
    else:
        m = min(Sx_, Sy_) / max(Sx_, Sy_); sym, m_ = "S1 (ไม่มีลูกศร)", "%.2f" % m
        act = "สองทาง" if m >= 0.5 else "ทางเดียว ↔ %s (m < 0.5)" % ("Y" if Sy_ <= Sx_ else "X")
    bms = ", ".join(sorted(set(lid for (sid, lid, *_r) in SLAB_TO_BEAM if sid == z["id"])))
    P("<tr><td>%s</td><td class='l'>%s</td><td>%.2f x %.2f</td><td>%s</td><td>%s</td><td class='l'>%s</td></tr>" % (z["id"], sym, Sx_, Sy_, m_, act, bms))
P("</table><p class='note'>PS ในแบบโครงสร้างมีลูกศรสองหัวแสดงทิศทางการวางแผ่นพื้น → ถ่ายน้ำหนักทางเดียวลงคาน 2 ด้านที่ปลายแผ่น ; S1 ไม่มีลูกศร (พื้นหล่อในที่) จึงจำแนกจาก m = S/L "
  "(m ≥ 0.5 สองทาง ด้านสั้นรับสามเหลี่ยม (สูงสุด qS/2, เฉลี่ย qS/4) ด้านยาวรับคางหมู (เฉลี่ย qS/4·(2−m)) ใส่เป็นน้ำหนักขั้นบันได 10 ช่วงตามรูปจริง — โมเมนต์เท่าค่าเทียบเท่า qS/3, qS/3·(3−m²)/2 และแรงปฏิกิริยารวมเท่า q·S·L ; m < 0.5 ทางเดียว qS/2)</p>")
endp()
for _i, _v in enumerate(_VW[1:]):                         # multi-storey: load path of every upper floor
    _f = _v["figs"].get("slab_transfer.png")
    if not (_f and os.path.exists(os.path.join(FIG, _f))): continue
    page(); P("<h2>2.3.1.%d ทิศทางการถ่ายน้ำหนักพื้นลงคาน — %s%s</h2>" % (_i + 1, _vlab(_v), (" (ชั้น %s ใช้ผังเดียวกัน)" % ", ".join(map(str, _v["floors"]))) if len(_v["floors"]) > 1 else ""))
    P(img(_f, "92%", maxh="225mm")); endp()
page()
if not STEEL_ON:
    P("<h2>2.4 น้ำหนักหลังคา</h2><div class='calc'>%s</div>" % (
        "หลังคาเป็นพื้น ค.ส.ล. Flat Slab วางบนเสาโดยตรง (ไม่มีคานหลังคาและโครงหลังคาเหล็ก) — น้ำหนักพื้นหลังคาลงเสาตามรายการคำนวณหัวข้อ 7" if FLAT_BOOK
        else "ไม่ได้ออกแบบหลังคาในขอบเขตงานนี้ (ไม่มีคานหลังคาและโครงหลังคาเหล็ก)"))
else:
  P("<h2>2.4 น้ำหนักหลังคาลงคานหลังคา@RBMAT@ (service)</h2>")
if not STEEL_ON: pass
elif ROOF_AUTO:
    _s = ROOF_AUTO_RES["stats"]
    P("<div class='calc'>หลังคาอัตโนมัติ (ผู้ใช้เลือกในหน้าโมเดล 3D): <b>%s</b>%s ลาดเอียง %g° ชายคายื่น %.2f ม. ; ขอบเขตจากคานหลังคา ค.ส.ล. พื้นที่ฉาย %.2f ตร.ม.\n"
      "จันทัน @%.2f ม. ตั้งฉากชายคา วางบนคานริมตัวแรกที่ผ่านและอกไก่/ตะเข้ด้านบน (ช่วงราบยาวสุด %.2f ม.) ; แป @%.2f ม. ตามลาด\n"
      "อกไก่/ตะเข้รับแรงจากปลายจันทัน ถ่ายลงคานที่ผ่าน (ผ่านด้านบนคาน → ดั้ง CS) และดั้ง/โครงขื่อที่ปลาย ; น้ำหนักรวมเท่ากับ q × พื้นที่ฉายหลังคา\n"
      "q DL = %.1f กก./ตร.ม. , q LL = %.0f กก./ตร.ม. (พื้นที่ฉาย) ; ดั้ง CS %d ต้น ; โครงขื่อ-ดั้ง %d ชุด</div>" % (
          _s["type_th"], (" แนวสัน " + _s["rdir"].upper()) if _s["type"] in ("gable", "hipgable") else ((" ด้านต่ำ " + _s["shed_low"]) if _s["type"] == "shed" else ""),
          _s["slope"], _s["ov"], _s["area"], _s["sp_r"], _s["run_max"], _s["sp_p"], ROOF_D, ROOF_L, len([p for p in ROOF_PTS if p[4] == "CS"]), len(TRUSSES)))
else:
    P("<div class='calc'>จันทันตัวหลัก (A-D x 1-4): ระยะราบ %.3f ม. + ยื่น %.2f ม. → ลงคานริม %.3f q , ลงอกไก่ %.3f q ต่อด้าน (q ต่อ ม. ของจันทัน)\n"
      "จันทันปีกโรงจอดรถ (B-D x 4-5): ระยะราบ %.2f ม. + ยื่น %.2f ม. → ลงคานริม %.3f q , ลงอกไก่ %.3f q ต่อด้าน\n"
      "q DL = %.1f กก./ตร.ม. , q LL = %.0f กก./ตร.ม. (พื้นที่ฉาย)</div>" % (RUN1, OV, E1, R1, RUN2, OV, E2, R2, ROOF_D, ROOF_L))
if STEEL_ON:
    P("<table><tr><th>คาน</th><th>ช่วง (ม.)</th><th>ที่มา</th><th>w DL (กก./ม.)</th><th>w LL (กก./ม.)</th></tr>")
    for lid, a, b, wD, wL, src in ROOF_LOADS:
        P("<tr><td>%s</td><td>%.2f – %.2f</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (lid, a, b, "หลังคา (คานริม)", n0(wD), n0(wL)))
    P("</table><table><tr><th>คาน</th><th>ตำแหน่ง (ม.)</th><th class='l'>แรงจุดจาก</th><th>P DL (กก.)</th><th>P LL (กก.)</th></tr>")
    for lid, pos, PD, PL, src, d in ROOF_PTS:
        P("<tr><td>%s</td><td>%.2f</td><td class='l'>%s</td><td>%s</td><td>%s</td></tr>" % (lid, pos, d, n0(PD), n0(PL)))
    P("</table>")
P("<h2>2.5 รายการแนวคาน (ขนาดเบื้องต้น)</h2><table><tr><th>แนว</th><th>ระดับ</th><th>เบอร์ในแบบ</th><th>จุดรองรับ</th><th>b x h (ม.)</th><th>น้ำหนักตัวเอง</th></tr>")
for l in LINES:
    P("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%.2f x %.2f</td><td>%s</td></tr>" % (
        l["id"], (("+%.2f" % GEO["floor_top"]) if LEV(l) == 1 else "+%.2f (%s)" % (LEVZ[LEV(l)], LEVNAME.get(LEV(l), ""))) if l["level"] == F else ("+%.2f (ระดับกลาง)" % l.get("z", 0) if l["level"] == MID else "+%.2f (หลังคา)" % (GEO["z_roof"])), ", ".join(l["marks"]), " – ".join(s[0] for s in l["sups"]), l["b_"], l["h_"], n0(l["sw"])))
P("</table>")
endp()

# ---------------------------------------------------------------- 3 FIGURES
_C3 = {"fig1_wall.png": "แปลนคาน 2 มิติ แสดงแรงกระทำจากผนัง (กก./ม.)", "fig2_slabD.png": "แปลนคาน 2 มิติ แสดงแรงกระทำจากพื้น กรณี SDL + DL + Self-weight",
       "fig3_slabL.png": "แปลนคาน 2 มิติ แสดงแรงกระทำจากพื้น กรณี LL", "fig5_combo.png": "การรวมแรงทั้งหมดกระทำกับคาน แปลน 2 มิติ (บน: DL+LL, ล่าง: @FCT2@)"}
figs = []
_vws = _VW or [dict(name="คานคอดิน", z=GEO["floor_top"], floors=[1], figs={k_: k_ for k_ in _C3}, fig7=[])]
for _n, _k in enumerate(("fig1_wall.png", "fig2_slabD.png", "fig3_slabL.png")):
    for _v in _vws:
        _f = _v["figs"].get(_k, _k)
        if os.path.exists(os.path.join(FIG, _f)): figs.append((_f, "รูปที่ %d%s %s — %s" % (_n + 1, ("." + str(_vws.index(_v) + 1)) if _MULTI else "", _C3[_k], _vlab(_v) if _VW else "คานคอดิน")))
if STEEL_ON: figs.append(("fig4_roof.png", "รูปที่ 4 แปลนหลังคา 2 มิติ แสดงแรงกระทำ DL และ LL บนคานหลังคา ค.ส.ล. และแรงจุดจากดั้ง/โครงขื่อ"))
for _v in _vws:
    _f = _v["figs"].get("fig5_combo.png", "fig5_combo.png")
    if os.path.exists(os.path.join(FIG, _f)): figs.append((_f, "รูปที่ 5%s %s — %s" % (("." + str(_vws.index(_v) + 1)) if _MULTI else "", _C3["fig5_combo.png"], _vlab(_v) if _VW else "คานคอดิน")))
figs.append(("fig6_column.png", "รูปที่ 6 แปลนน้ำหนักลงเสา 2 มิติ (Pu และ Mu ของเสา/ตอม่อทุกต้น)%s" % (" — เสาชั้น 1 / ตอม่อ" if _LVV.get("fig6") else "")))
for _j, (_f, _st) in enumerate(_LVV.get("fig6") or []):
    if os.path.exists(os.path.join(FIG, _f)): figs.append((_f, "รูปที่ 6.%d แปลนน้ำหนักลงเสาชั้น %d (Pu และ ratio)" % (_j + 1, _st)))
_f7 = [x for _v in _vws for x in (_v.get("fig7") or [])] + list(_LVV.get("roof7") or [])
if not _f7: _f7 = [(x, "คานคอดิน +%.2f" % GEO["floor_top"] if "floor" in x else "คานหลังคา +%.2f" % GEO["z_roof"]) for x in _json.load(open(os.path.join(FIG, "fig7_list.json")))]
for _j, (_f, _lv) in enumerate(_f7):
    if os.path.exists(os.path.join(FIG, _f)):
        figs.append((_f, "รูปที่ 7.%d แผนภาพ%s %s (แปลน 2 มิติ, @FCT2@)" % (_j + 1, "โมเมนต์ดัด (BMD)" if "bmd" in _f else "แรงเฉือน (SFD)", _lv)))
for i, (f, cap) in enumerate(figs):
    page()
    if i == 0: P("<h1>3. การวิเคราะห์โครงสร้างและแผนภาพ 2 มิติ</h1>")
    P("<h3>%s</h3>" % cap)
    P(img(f, h="222mm") if f.startswith("fig5_combo") else img(f, "100%", maxh="225mm"))
    endp()

if FRAME3D.get("on"):                                   # whole-building 3D frame check
    FR = FRAME3D; page()
    P("<h2>3.1 ตรวจสอบด้วยโครงข้อแข็ง 3 มิติ (ทั้งอาคาร)</h2>")
    P("<div class='calc'>แบบจำลอง: %d จุดต่อ %d ชิ้นส่วน (6 องศาอิสระต่อจุด) — %s, GJ = 0.15GcJ ; คานเหล็กใช้ Es·Ix และไม่ถ่ายโมเมนต์เข้าเสา ; คานโค้งเป็นชิ้นตรงย่อยตามแนวโค้ง ; ฐานยึดแน่นที่หลังฐานราก\n"
      "น้ำหนัก: ชุดเดียวกับการวิเคราะห์คานทีละแนว (DL, LL) + น้ำหนักเสา + น้ำหนักจุดหัวเสา ; แรงจากคานรองถ่ายผ่านจุดต่อจริง (ไม่ใส่ซ้ำ)%s\n"
      "กรณีรวมแรง: %s ; ไม่สลับ LL รายช่วง (การวิเคราะห์ทีละแนวครอบคลุมกรณีนั้นแล้ว)\n"
      "ใช้ออกแบบคาน: โมเมนต์ปลายคานทั้งสองด้านที่จุดรองรับ (รวมปลายริมที่หล่อติดเสา) โมเมนต์บวกกลางช่วง และแรงเฉือน จากโครงข้อแข็ง ส่งกลับไปออกแบบเหล็กคาน (mom3d.json, วนจนผลนิ่ง) "
      "รวมกับการวิเคราะห์ทีละแนว (LL สลับช่วง) แบบเลือกค่าวิกฤต ; ปลายริมไม่น้อยกว่า wu·Ln²/16 (หล่อติดเสา) หรือ wu·Ln²/24 (วางบนคานขอบ) ตาม ACI 318-19 6.5.2\n"
      "ใช้ตรวจสอบ: เทียบโมเมนต์จากโครงข้อแข็งกับกำลัง φMn ของเหล็กที่ออกแบบไว้ และตรวจ P-M ของเสา/ตอม่อด้วย P, Mx, My จากโครงข้อแข็ง (ความชะลูดตามวิธีเดิม)</div>" % (
        FR["nn"], FR["ne"], ("ความแข็งหน้าตัดเต็ม (Ig) ทุกชิ้น — ตามที่ผู้ใช้เลือก (เทียบโปรแกรมวิเคราะห์ที่ไม่ลดความแข็ง ที่ไม่ตั้ง stiffness modifier)" if FRAME_IG == "gross"
                              else "หน้าตัดแตกร้าวตาม ACI 318-19 6.6.3.1.1: คาน ค.ส.ล. EI = 0.35EcIg, เสา ตอม่อ และผนัง 0.70EcIg"), (" ; แรงด้านข้าง " + ", ".join(FR["lateral"]) + " ที่หัวเสา") if FR["lateral"] else "", " · ".join(FR["combos"])))
    P("<table><tr><th>เสา/ตอม่อ</th><th>Pu 3D / ทีละแนว (กก.)</th><th>Mux / Muy 3D (กก.-ม.)</th><th>Mu ทีละแนว (กก.-ม.)</th><th>Mc (กก.-ม.)</th><th>อัตราส่วน 3D / ทีละแนว</th><th>กรณี</th><th>ผล</th></tr>")
    for c_ in sorted(FR["cols"], key=lambda q: -q["r"]):
        P("<tr><td>%s %s</td><td>%s / %s</td><td>%s / %s</td><td>%s</td><td>%s</td><td>%.2f / %.2f</td><td class='l'><small>%s</small></td><td>%s</td></tr>" % (
            "ตอม่อ" if c_["ped"] else "เสา", c_["col"], n0(c_["P"]), n0(c_["P_line"]), n0(c_["Mx"]), n0(c_["My"]), n0(c_["M_line"]), n0(c_["Mc"]), c_["r"], c_["r_line"], c_["combo"], okc(c_["ok"])))
    P("</table>")
    if NSTORY > 1:
        P("<p class='note'>อาคาร %d ชั้น: โครง 3 มิติมีคานพื้นทุกชั้น (ผังชั้นทั่วไป) และแรงด้านข้างเป็นแรงรายระดับ (Fx) ที่จุดต่อเสาทุกชั้น ; ผลรวมโมเมนต์/แรงเฉือนของคานทุกชั้น "
          "(แรงโน้มถ่วง + แรงด้านข้าง) ส่งกลับไปออกแบบเหล็กคาน (mom3d.json) — คานชั้นทั่วไปใช้เหล็กชุดเดียวกันทุกชั้นตามชั้นที่วิกฤต ; เสาทุกต้นที่โปรแกรมเลือกขนาดเริ่มที่ %dx%d ซม. "
          "เพื่อให้การเคลื่อนตัวรายชั้นผ่านเกณฑ์</p>" % (NSTORY, COL0["b"], COL0["h"]))
        if FLOOR_INFO:
            P("<h3>ผังรายชั้น (ชั้นที่ต่างจากชั้นทั่วไป)</h3><p class='note'>แต่ละชั้นวิเคราะห์คานต่อเนื่องใหม่ด้วยน้ำหนักของชั้นนั้น ; ช่วงคานที่วางบนช่วงคานที่ถูกตัดออก และพื้นที่ถ่ายน้ำหนักลงช่วงที่ถูกตัด ถูกตัดตามไปด้วย (ไม่มีที่รองรับ) ; "
              "น้ำหนักลงเสาแต่ละชั้น = น้ำหนักชั้นทั่วไป + (แรงปฏิกิริยาคานชั้นนั้น − แรงปฏิกิริยาคานชั้นทั่วไป) สะสมลงเสาชั้นล่าง ; เหล็กคานใช้ค่ามากสุดของทุกชั้นที่มีช่วงนั้น ; "
              "LL / SDL แทนค่าของแผ่นพื้นในชั้นนั้น (ความกว้างรับน้ำหนัก = น้ำหนักบรรทุกจรเดิม ÷ LL ของแผ่น)</p>")
            P("<table class='cs'><tr><th>ชั้น</th><th class='l'>ช่วงคานที่ไม่มี</th><th class='l'>พื้นที่ไม่มี</th><th>LL / SDL (กก./ตร.ม.)</th><th>ผนัง ×</th><th>น้ำหนักพื้นลงเสารวม DL / LL (กก.)</th></tr>" + "".join(
                "<tr><td>%d</td><td class='l'>%s%s</td><td class='l'>%s</td><td>%s / %s</td><td>%.2f</td><td>%s / %s</td></tr>" % (
                    f_["m"], ", ".join(f_["v"]["user_spans"]) or "-",
                    (" <small>(ตัดตาม: " + ", ".join(x_ for x_ in f_["v"]["del_spans"] if x_ not in f_["v"]["user_spans"]) + ")</small>") if set(f_["v"]["del_spans"]) - set(f_["v"]["user_spans"]) else "",
                    (", ".join(f_["v"]["user_slabs"]) or "-") + ((" <small>(ตัดตาม: " + ", ".join(x_ for x_ in f_["v"]["del_slabs"] if x_ not in f_["v"]["user_slabs"]) + ")</small>") if set(f_["v"]["del_slabs"]) - set(f_["v"]["user_slabs"]) else ""), n0(f_["v"]["LL"]) if f_["v"]["LL"] is not None else "เดิม", n0(f_["v"]["SDL"]) if f_["v"]["SDL"] is not None else "เดิม",
                    f_["v"]["wall"], n0(f_["D"]), n0(f_["L"])) for f_ in FLOOR_INFO) + "</table>")
    endp(); page()
    P("<h3>คาน: โมเมนต์จากโครงข้อแข็ง 3 มิติ เทียบการวิเคราะห์ทีละแนว (เรียงจากอัตราส่วนสูงสุด)</h3><table><tr><th>คาน</th><th>Mu+ 3D / ทีละแนว</th><th>Mu− 3D / ทีละแนว</th><th>φMn ล่าง / บน</th><th>Tu 3D</th><th>อัตราส่วน</th><th>ผล</th></tr>")
    for b_ in sorted(FR["beams"], key=lambda q: -q["r"])[:40]:
        P("<tr><td>%s-%d%s (%s)</td><td>%s / %s</td><td>%s / %s</td><td>%s / %s</td><td>%s</td><td>%.2f</td><td>%s</td></tr>" % (
            b_["line"], b_["span"], (" ชั้น %d" % b_["storey"]) if NSTORY > 1 else "", b_["mark"], n0(max(b_["Mpos"], 0)), n0(b_["Mpos_l"]), n0(min(b_["Mneg"], 0)), n0(b_["Mneg_l"]), n0(b_["phib"]), n0(b_["phit"]), n0(b_["T"]), b_["r"], okc(b_["ok"])))
    P("</table><p class='note'>หน่วย กก.-ม. ; แสดง 40 ช่วงแรกจาก %d ช่วง — ไม่ผ่าน %d ช่วง ; โมเมนต์ลบที่ปลายคานจากโครงข้อแข็งมักสูงกว่าวิธีทีละแนวที่ปลายติดเสาริม (เสารับโมเมนต์จริง) และโมเมนต์บวกกลางช่วงต่ำกว่า</p>" % (
        len(FR["beams"]), sum(1 for b_ in FR["beams"] if not b_["ok"])))
    endp()

import calcsheets as CS
# ---------------------------------------------------------------- 4 SLABS
S1 = SLAB_RES["S1"]; PS = SLAB_RES["PS"]
_SK = set(z["kind"] for z in SLABS if not z.get("pool"))                     # only the slab types that exist in the model
_s4 = [0]
def _n4(): _s4[0] += 1; return "4.%d" % _s4[0]
_h4 = "<h1>4. รายการคำนวณพื้น</h1>"
if "twoway" in _SK: page(); P(_h4); _h4 = ""; P(CS.slab_s1_html(_n4(), img)); endp()
if "plank" in _SK: page(); P(_h4); _h4 = ""; P(CS.slab_ps_html(_n4(), img)); endp()
gs_ = [q for q in QTO["slab"] if q["kind"] == "ground"]
if gs_: page(); P(_h4); _h4 = ""
if gs_:
    P("<h3>%s พื้น GS – พื้นวางบนดิน</h3>" % _n4())
    P("<table><tr><th>แผ่น</th><th>ห้อง</th><th>ขนาด (ม.)</th><th>พื้นที่ (ตร.ม.)</th></tr>" + "".join("<tr><td>%s</td><td class='l'>%s</td><td>%.2f x %.2f</td><td>%.2f</td></tr>" % (q["id"], q["room"], q["Lx"], q["Ly"], q["area"]) for q in gs_) + "</table>")
    _gs = SLAB_SEC["GS"]; _gA = 0.636 * 100 / (_gs["s"] * 100); _gm = 0.0025 * 100 * _gs["t"] * 100
    P("<div class='calc'>พื้นวางบนดินถ่ายน้ำหนักลงดินโดยตรง (ไม่ลงคาน) ; หนา %g ซม. บนทรายบดอัด 5 ซม. ; เหล็ก RB9@%.2f ม. ทั้งสองทาง (กันร้าว)\n"
      "As = 0.636x100/%g = %.2f ตร.ซม./ม. %s 0.0025x100x%g = %.2f ตร.ซม./ม.  %s ; โรงจอดรถ LL 300 กก./ตร.ม. รับโดยดินบดอัดแน่น ≥ 95%% Standard Proctor ; ทำรอยต่อเผื่อหดตัวทุก 3–4 ม.</div>" % (
      _gs["t"] * 100, _gs["s"], _gs["s"] * 100, _gA, "≥" if _gA >= _gm else "<", _gs["t"] * 100, _gm, "<span class='ok'>OK</span>" if _gA >= _gm else "<span class='ng'>NG</span>"))
    P("<h3><u>Section Diagram</u></h3>" + img("cs_sec_GS.png", "88%"))
    endp()
for _k, _sd in enumerate(STAIR_DES):
    page(); P(_h4); _h4 = ""; P(CS.stair_sheet_html(_sd, _n4(), img)); endp()
for _k, _cs in enumerate(CSLABS):
    page(); P(_h4); _h4 = ""; P(CS.cs_sheet_html(_cs, _n4(), img)); endp()
import poolsheet as _PS
for _pr in POOLS:                                           # swimming pools (ACI 350 / 350.3)
    for _j, _html in enumerate(_PS.pool_html(_pr, _n4(), img)):
        page(); P(_h4); _h4 = ""; P(_html); endp()
# ---------------------------------------------------------------- 5 BEAMS
page()
P("<h1>5. รายการคำนวณคาน</h1><h2>5.1 ตารางสรุปการออกแบบคานทุกช่วง (เบอร์คานตามแบบ)</h2>")
P("<table><tr><th>แนว-ช่วง</th><th>L (ม.)</th><th>b x h</th><th>Mu+ (กก.-ม.)</th><th>Mu− (กก.-ม.)</th><th>Vu (กก.)</th><th>เหล็กบน</th><th>เหล็กล่าง</th><th>ปลอก</th><th>เบอร์</th></tr>")
for s in BEAM_SPANS:
    P("<tr><td>%s-%d</td><td>%.2f</td><td>%dx%d</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>RB%d@%.3f%s</td><td><b>%s</b></td></tr>" % (
        s["line"], s["span_no"], s["L"], s["b"], s["h"], n0(s["Mpos"]), n0(min(s["Mneg1"], s["Mneg2"])), n0(s["Vu"]),
        bars(s["top"]) + (" + %d-DB%d (L/%d)" % (s["top2"][0], s["top2"][1], s.get("cut", 4)) if s["top2"][0] else ""),
        bars(s["bot"]) + (" + %d-DB%d (3L/4)" % s["bot2"] if s["bot2"][0] else ""),
        s.get("sd", 6), s["stir"]["s"] / 100, {3: " (3 ขา)", 4: " (2 ปลอก 4 ขา)"}.get(s.get("nl", 2), "") + ((" ริม L/4 · กลาง @%.3f" % (s["stir"]["s2"] / 100)) if s["stir"].get("s2") else ""), s["group"] + ((" · Tu %s%s" % (n0(s["Tu"]), (" · ข้าง %d-DB%d" % tuple(s["tor"])) if s.get("tor", (0, 12))[0] else "")) if s.get("Tu", 0) > 0 else "") + ("" if s.get("tor_ok", True) else " <span class='ng'>แรงบิด NG</span>")))
P("</table>")
P("<p class='note'>คานคอดินชั้น 1 (+%.2f) ใช้เบอร์ตามแปลนโครงสร้าง (%s) โดยเหล็กเสริมของแต่ละเบอร์ใช้ค่าที่มากที่สุดของทุกช่วงที่ใช้เบอร์นั้น%s</p>" % (
    GEO["floor_top"], ", ".join(sorted(g_ for g_ in GROUP_INFO if not g_.startswith("RB"))) or "-",
    (" ; คานหลังคา ค.ส.ล. (+%.2f) ไม่มีเบอร์ในแบบ จึงจัดกลุ่มตามหน้าตัดและเหล็กเสริมเป็น RB1, RB2, …" % (GEO["z_roof"])) if any(g_.startswith("RB") for g_ in GROUP_INFO) else ""))
endp()
page()
P("<h2>5.2 สรุปเบอร์คาน</h2><table><tr><th>เบอร์คาน</th><th>แนวคานที่ใช้</th><th>b x h (ซม.)</th><th>เหล็กบน</th><th>เหล็กล่าง</th><th>เหล็กปลอก</th><th>จำนวนช่วง</th><th>ความยาวรวม (ม.)</th></tr>")
for g, gi in GROUP_INFO.items():
    P("<tr><td><b>%s</b></td><td>%s</td><td>%dx%d</td><td>%s</td><td>%s</td><td>RB6@%.3f</td><td>%d</td><td>%.2f</td></tr>" % (
        g, ", ".join(sorted(set(x["line"] for x in gi["spans"]))), gi["b"], gi["h"], bars(gi["top"]), bars(gi["bot"]), gi["s"] / 100, len(gi["spans"]), gi["total_len"]))
P("</table>")
P("<h3>สูตรที่ใช้</h3><div class='calc'>Rn = Mu/(φbd²) ; ρ = (0.85f'c/fy)[1 − √(1 − 2Rn/(0.85f'c))] ; As = ρbd ≤ ρmax·bd\n"
  "φMn = φAs·fy(d − a/2) , a = As·fy/(0.85f'c·b)\n"
  "Vc = 0.53√f'c·b·d ; ถ้า Vu > φVc → s = Av·fy·d/Vs , Vs = (Vu − φVc)/φ ; s ≤ d/2 และ s ≤ Av·fy/(3.5b)\n"
  "ความลึกต่ำสุด (ไม่ตรวจการแอ่นตัว): ช่วงเดี่ยว L/16 , ต่อเนื่องปลายเดียว L/18.5 , ต่อเนื่องสองปลาย L/21</div>")
endp()
_MARKS_CS = sorted(set(z["group"] for z in BEAM_SPANS), key=lambda g: (0 if any(z["group"] == g and z["level"] == F for z in BEAM_SPANS) else 1, g))
import re as _re_cs
for _k, _mk in enumerate(_MARKS_CS):                     # one beam mark = two pages (readable text): diagrams + design tables, then deflection + sections + elevation
    _hcs = CS.mark_sheet_html(_mk, "5.%d" % (_k + 3), img); _cut = _hcs.find("<h3><u>Long-term Deflection")
    if _cut < 0: _cut = _hcs.find("<h3><u>Section Diagram")
    if _cut > 0:
        _h2 = _re_cs.search(r"<h2>(.*?)</h2>", _hcs, _re_cs.S); _t2 = _re_cs.sub(r"\s*—.*", "", _h2.group(1)) if _h2 else "คาน %s" % _mk
        page("page fit1"); P(_hcs[:_cut]); endp()
        page("page fit1"); P("<h2>%s (ต่อ) — การแอ่นตัว รูปตัด และรูปด้านเหล็กเสริม</h2>" % _t2 + _hcs[_cut:]); endp()
    else:
        page("page fit1"); P(_hcs); endp()
# curved beams (คานโค้ง): one page each — plan, unit-load diagrams along the arc, design and the segment slab
def _cv_svg(cv):
    g = cv["g"]; pts = g["pts"]; xs = [p_[0] for p_ in pts]; ys = [p_[1] for p_ in pts]
    x0, x1, y0, y1 = min(xs) - 0.6, max(xs) + 0.6, min(ys) - 0.6, max(ys) + 0.6; k = 300 / max(x1 - x0, y1 - y0)
    Qs = lambda x_, y_: "%.1f,%.1f" % ((x_ - x0) * k + 10, (y1 - y_) * k + 10)
    W, Hh = (x1 - x0) * k + 20, (y1 - y0) * k + 20
    sl = "<polygon points='%s' fill='#fff3c4' stroke='none'/>" % " ".join(Qs(*p_) for p_ in pts) if cv["slab"]["on"] else ""
    arc = "<polyline points='%s' fill='none' stroke='#1565c0' stroke-width='%.1f'/>" % (" ".join(Qs(*p_) for p_ in pts), max(2, cv["b"] / 100 * k))
    chord = "<line x1='%s' y1='%s' x2='%s' y2='%s' stroke='#999' stroke-dasharray='4 3'/>" % tuple(Qs(*cv["p1"]).split(",") + Qs(*cv["p2"]).split(","))
    (mx, my), m2 = g["mid"], ((cv["p1"][0] + cv["p2"][0]) / 2, (cv["p1"][1] + cv["p2"][1]) / 2)
    xdim = "<line x1='%s' y1='%s' x2='%s' y2='%s' stroke='#c62828'/><text x='%s' y='%s' font-size='11' fill='#c62828'>x = %.2f ม.</text>" % tuple(Qs(*m2).split(",") + Qs(mx, my).split(",") + Qs((mx + m2[0]) / 2 + 0.15, (my + m2[1]) / 2).split(",") + [cv["x"]])
    lab = "".join("<circle cx='%s' cy='%s' r='5' fill='#333'/><text x='%s' y='%s' font-size='11'>%s</text>" % tuple(Qs(*p_).split(",") + Qs(p_[0] + 0.15, p_[1] + 0.15).split(",") + [e_[1]])
                  for p_, e_ in zip((cv["p1"], cv["p2"]), cv["ends"]))
    return "<svg viewBox='0 0 %.0f %.0f' width='%.0f' style='max-width:48%%'>%s%s%s%s%s</svg>" % (W, Hh, min(W, 330), sl, chord, arc, xdim, lab)
def _cv_dia(cv):
    r = cv["r"]; wu = cv["des"]["wu"]; el = r["el"]; L = r["Larc"]; Wd, Hd = 340, 70
    def strip(vals, col, lab):
        m = max(1e-9, max(abs(v_) for _s, v_ in vals)); sc = (Hd / 2 - 6) / m
        pl = " ".join("%.1f,%.1f" % (10 + s_ / L * (Wd - 20), Hd / 2 - v_ * sc) for s_, v_ in vals)
        return ("<svg viewBox='0 0 %d %d' width='100%%' style='max-width:340px'><line x1='10' y1='%d' x2='%d' y2='%d' stroke='#555'/><polyline points='%s' fill='none' stroke='%s' stroke-width='1.6'/>"
                "<text x='12' y='11' font-size='10' fill='%s'>%s (สูงสุด %s)</text></svg>") % (Wd, Hd, Hd / 2, Wd - 10, Hd / 2, pl, col, col, lab, "{:,.0f}".format(m))
    M_ = [(o["s0"], wu * o["M0"]) for o in el] + [(o["s0"] + (o["s1"] - o["s0"]) / 2, wu * o["Mm"]) for o in el] + [(el[-1]["s1"], wu * el[-1]["M1"])]
    M_.sort(); V_ = [(o["s0"], wu * o["V0"]) for o in el] + [(o["s1"], wu * o["V1"]) for o in el]; T_ = [(o["s0"], wu * o["Ta"]) for o in el] + [(el[-1]["s1"], wu * el[-1]["Tb"])]
    return strip(M_, "#1565c0", "Mu (กก.-ม.) + = ท้องคานรับแรงดึง") + strip(V_, "#2e7d32", "Vu (กก.)") + strip(T_, "#8e24aa", "Tu (กก.-ม.)")
def _cv_sec(cv):
    """cross-section of the curved beam (same bars along the whole arc): concrete, closed stirrup, top / bottom / side bars, dimensions"""
    d_ = cv["des"]; b, h = cv["b"], cv["h"]; k = min(150.0 / h, 110.0 / b); cv_ = MAT["cover"]; sd = d_["sd"] / 10.0
    X0, Y0 = 40, 22; W_, H_ = b * k, h * k
    def bars(n, db, yc):
        r_ = db / 20.0; x1 = cv_ + sd + r_; x2 = b - x1
        return "".join("<circle cx='%.1f' cy='%.1f' r='%.1f' fill='#b71c1c'/>" % (X0 + (x1 + (x2 - x1) * i / max(n - 1, 1) if n > 1 else b / 2) * k, Y0 + yc * k, max(r_ * k, 2.2)) for i in range(n))
    (nt, dt), (nb, db) = d_["top"], d_["bot"]
    g = ["<rect x='%.1f' y='%.1f' width='%.1f' height='%.1f' fill='#e8e8e8' stroke='#555' stroke-width='1.4'/>" % (X0, Y0, W_, H_),
         "<rect x='%.1f' y='%.1f' width='%.1f' height='%.1f' rx='3' fill='none' stroke='#1e88e5' stroke-width='1.8'/>" % (X0 + (cv_ + sd / 2) * k, Y0 + (cv_ + sd / 2) * k, W_ - (2 * cv_ + sd) * k, H_ - (2 * cv_ + sd) * k),
         bars(nt, dt, cv_ + sd + dt / 20.0), bars(nb, db, h - cv_ - sd - db / 20.0)]
    for j in range(1, d_["nside"] + 1):
        yc = cv_ + sd + (h - 2 * (cv_ + sd)) * j / (d_["nside"] + 1)
        for xc in (cv_ + sd + 0.6, b - cv_ - sd - 0.6): g.append("<circle cx='%.1f' cy='%.1f' r='%.1f' fill='#6a1b9a'/>" % (X0 + xc * k, Y0 + yc * k, max(0.6 * k, 2.2)))
    tx = X0 + W_ + 10
    g.append("<text x='%.1f' y='%.1f' font-size='11' text-anchor='middle'>b = %d ซม.</text>" % (X0 + W_ / 2, Y0 + H_ + 16, b))
    g.append("<text x='%.1f' y='%.1f' font-size='11' text-anchor='middle' transform='rotate(-90 %.1f %.1f)'>h = %d ซม.</text>" % (X0 - 10, Y0 + H_ / 2, X0 - 10, Y0 + H_ / 2, h))
    g.append("<text x='%.1f' y='%.1f' font-size='11' fill='#b71c1c' font-weight='bold'>บน %d-DB%d</text>" % (tx, Y0 + 12, nt, dt))
    g.append("<text x='%.1f' y='%.1f' font-size='11' fill='#b71c1c' font-weight='bold'>ล่าง %d-DB%d</text>" % (tx, Y0 + H_ - 2, nb, db))
    g.append("<text x='%.1f' y='%.1f' font-size='11' fill='#1e88e5'>ปลอก RB%d@%.3f</text>" % (tx, Y0 + H_ / 2 - 6, d_["sd"], d_["s"] / 100))
    if d_["nside"]: g.append("<text x='%.1f' y='%.1f' font-size='11' fill='#6a1b9a'>ข้าง %d-DB12/ด้าน</text>" % (tx, Y0 + H_ / 2 + 10, d_["nside"]))
    g.append("<text x='%.1f' y='%.1f' font-size='10' fill='#555'>cover %.1f ซม.</text>" % (tx, Y0 + H_ / 2 + 26, cv_))
    g.append("<text x='%.1f' y='13' font-size='11' font-weight='bold'>หน้าตัดคาน %s %d×%d ซม. (ตลอดแนวโค้ง)</text>" % (X0 - 30, cv["id"], b, h))
    return "<svg viewBox='0 0 %.0f %.0f' width='%.0f'>%s</svg>" % (tx + 120, Y0 + H_ + 24, tx + 120, "".join(g))
for _k, cv in enumerate(CBEAMS):
    d_ = cv["des"]; g_ = cv["g"]; r_ = cv["r"]; sl_ = cv["slab"]
    page()
    P("<h2>5.%d คานโค้ง %s (%s)</h2>" % (len(_MARKS_CS) + 3 + _k, cv["id"],
      "คานคอดิน" if cv["level"] == F else ("คานหลังคา" if cv["level"] == Rf else "ระดับ +%.2f" % cv["z"])))
    P("<div style='display:flex;gap:10px;align-items:flex-start'>" + _cv_svg(cv) + "<div style='flex:1'>" + _cv_dia(cv) + "</div></div>")
    P("<div class='calc'>รูปทรง: จุดรองรับ %s → %s ระยะ %.2f ม. ; x (ระยะจากแนวจุดรองรับถึงกึ่งกลางส่วนโค้ง) = %.2f ม. ; R = (c²/4 + x²)/(2x) = %.3f ม. ; มุม %.1f° ; ยาวตามส่วนโค้ง %.2f ม.\n"
      "หน้าตัด %d×%d ซม. ; วิเคราะห์แบบ grillage %d ชิ้นย่อย (w, θx, θy ต่อจุดต่อ) ปลายยึดแน่นทั้งดัดและบิด (หล่อเป็นเนื้อเดียวกับเสา/คาน) ; EI = 0.5EcIg, GJ = 0.5GcJ (Gc = Ec/2.4)\n"
      "น้ำหนัก: คานเอง %.0f + ผนัง %.0f%s = wD %.0f กก./ม. ; wL %.0f กก./ม. ; wu = %s = %.0f กก./ม.\n"
      "ผลวิเคราะห์ (×wu): Mu+ %s , Mu− %s กก.-ม. ; Vu %s กก. ; Tu %s กก.-ม. ; แรงที่ปลาย %s / %s กก. (DL+LL)</div>" % (
        cv["ends"][0][1], cv["ends"][1][1], g_["chord"], cv["x"], g_["R"], math.degrees(g_["th"]), g_["L"], cv["b"], cv["h"], len(r_["el"]), cv["sw"], cv["wall"],
        (" + พื้น %.0f" % (cv["wD"] - cv["sw"] - cv["wall"])) if cv["wD"] - cv["sw"] - cv["wall"] > 0.5 else "", cv["wD"], cv["wL"], "1.4D + 1.7L" if STD != "ACI" else "1.2D + 1.6L", d_["wu"],
        "{:,.0f}".format(d_["Mp"]), "{:,.0f}".format(d_["Mn"]), "{:,.0f}".format(d_["Vu"]), "{:,.0f}".format(d_["Tu"]),
        "{:,.0f}".format((cv["wD"] + cv["wL"]) * r_["R1"]), "{:,.0f}".format((cv["wD"] + cv["wL"]) * r_["R2"])))
    P("<table><tr><th>รายการตรวจ</th><th>ผล</th></tr>" + "".join("<tr><td class='l'>%s</td><td>%s</td></tr>" % (t_, okc(o_)) for t_, o_ in d_["checks"]) + "</table>")
    P("<p><b>เหล็กเสริม:</b> บน %d-DB%d ตลอดแนว · ล่าง %d-DB%d ตลอดแนว%s · ปลอกปิด RB%d@%.3f ม. (ดัดตามแนวโค้ง ; เหล็กยืนดัดโค้งตามรัศมี R %.2f ม.) ; ระยะฝังเข้าเสา/คาน ≥ 25db</p>" % (
        d_["top"][0], d_["top"][1], d_["bot"][0], d_["bot"][1], (" · เหล็กข้างรับแรงบิด %d-DB12/ด้าน" % d_["nside"]) if d_["nside"] else "", d_["sd"], d_["s"] / 100, g_["R"]))
    P("<div style='margin:4px 0 8px 0'>" + _cv_sec(cv) + "</div>")
    if sl_["on"]:
        ds_ = d_["slab"]
        P("<h3>พื้นโค้ง S-%s (%s) พื้นที่ %.2f ตร.ม.</h3><div class='calc'>%s</div><table>%s</table>" % (cv["id"], {"ground": "พื้นวางบนดิน", "plank": "แผ่นพื้นสำเร็จรูป PS + ทับหน้า"}.get(sl_["kind"], "พื้นหล่อในที่"), g_["area"],
          ("วางบนดิน ไม่ถ่ายน้ำหนักลงคาน" if sl_["kind"] == "ground" else (("น้ำหนัก DL %.0f + LL %.0f กก./ตร.ม. ; แผ่นพื้นสำเร็จรูปวางขนานแนวจุดรองรับ พาดจากคานโค้งถึงคานโค้ง (ยาวสุด c = %.2f ม. ที่แนวจุดรองรับ ตัดปลายตามโค้ง) ; น้ำหนักลงคานโค้งทั้งหมด"
           % (sl_["qD"], sl_["qL"], g_["chord"])) if sl_.get("dir") == "par" else ("น้ำหนัก DL %.0f + LL %.0f กก./ตร.ม. ; แผ่นพื้นสำเร็จรูปวางตั้งฉากแนวจุดรองรับ พาดจากคานแนวตรง %s ถึงคานโค้ง (ยาว 0 ถึง x = %.2f ม. ตัดปลายตามโค้ง) ; น้ำหนักแบ่งลงคานโค้งครึ่งหนึ่ง และคาน %s ครึ่งหนึ่ง"
           % (sl_["qD"], sl_["qL"], sl_["chord"][0] if sl_["chord"] else "-", cv["x"], sl_["chord"][0] if sl_["chord"] else "-"))) if sl_["kind"] == "plank" else "น้ำหนัก DL %.0f + LL %.0f กก./ตร.ม. ; ออกแบบเป็นแถบทางเดียวช่วง x = %.2f ม. (คานแนวตรง %s → คานโค้ง) ปลายหมุน ; น้ำหนักแบ่งลงคานโค้ง%s"
           % (sl_["qD"], sl_["qL"], cv["x"], sl_["chord"][0] if sl_["chord"] else "-", " ครึ่งหนึ่ง และคาน %s ครึ่งหนึ่ง" % sl_["chord"][0] if sl_["chord"] else "ทั้งหมด (ไม่มีคานแนวตรงที่แนวจุดรองรับ)")),
          "".join("<tr><td class='l'>%s</td><td>%s</td></tr>" % (t_, okc(o_)) for t_, o_ in ds_["checks"])))
    endp()
_SLO = [x for x in STEEL_LINES if x.get("level") != Rf or not STEEL_ON]      # steel beams at the ground / custom level (roof steel beams: section 7.3)
if _SLO:
    _lrfd = STEEL_METHOD == "LRFD"; _lvn = lambda x: "หลังคา (บนหัวเสา)" if x.get("level") == Rf else ("คานคอดิน" if x.get("level") == F else "ระดับ +%.2f" % LN[x["line"]].get("z", 0))
    page()
    P("<h2>5.%d คานเหล็กรูปพรรณ (%s)</h2>" % (len(_MARKS_CS) + 3 + len(CBEAMS), "LRFD — AISC 360-16" if _lrfd else "ASD"))
    P("<div class='calc'>" + ("กำลัง: น้ำหนักประลัย %gDL + %gLL (จัดเรียง LL สลับช่วง) ; Mu/Sx ≤ φbFy = %s ksc ; Vu/Aw ≤ φv0.6Fy = %s ksc\n" % (SKD, SKL, n0(Fb), n0(Fv)) if _lrfd else
      "น้ำหนักใช้งาน DL + LL (จัดเรียง LL สลับช่วง) ; fb = M/Sx ≤ Fb = 0.60Fy = %s ksc ; fv = V/Aw ≤ Fv = 0.40Fy = %s ksc\n" % (n0(Fb), n0(Fv))) +
      "การแอ่นตัว (น้ำหนักใช้งาน DL + LL, Es = %s ksc) δ ≤ L/240 (คานยื่น 2L/240) ; ยึดรั้งด้านข้างโดยพื้น/ผนังที่วางบนคาน</div>" % n0(MAT["steel_E"]))
    P("<table><tr><th>คาน</th><th>ระดับ</th><th>หน้าตัด</th><th>%s (กก.-ม.)</th><th>%s (ksc)</th><th>%s (กก.)</th><th>%s (ksc)</th><th>δ / δall (มม.)</th><th>ผล</th></tr>" % (
      ("Mu", "Mu/Sx / φbFy", "Vu", "Vu/Aw / φvFv") if _lrfd else ("M", "fb / Fb", "V", "fv / Fv")))
    for x in _SLO:
        P("<tr><td>%s-%d (%s)</td><td>%s</td><td>%s</td><td>%s</td><td>%s / %s</td><td>%s</td><td>%.1f / %s</td><td>%.1f / %.1f</td><td>%s</td></tr>" % (
            x["line"], x["span"], x["mark"], _lvn(x), x["name"], n0(x["M"] / 100), n0(x["fb"]), n0(Fb), n0(x["V"]), x["fv"], n0(Fv), x["d"], x["dall"], okc(x["ok"])))
    P("</table><p class='note'>คานเหล็กที่ระดับคานคอดิน/ระดับกำหนดเอง ยึดข้างเสาด้วยแผ่นเหล็กฝัง + สลักเกลียว (จุดต่อแบบยึดหมุน ไม่ถ่ายโมเมนต์เข้าเสา) หลังคานอยู่ที่ระดับคาน ; คานยื่นต่อที่โคนแบบรับโมเมนต์ (เชื่อมเต็มรอบ + แผ่นเหล็กเสริม) ; "
      "คานที่วางบนหัวเสายึดด้วยแผ่นเหล็กฝัง ; ทาสีกันสนิม 2 ชั้น</p>")
    endp()

# ---------------------------------------------------------------- 6 COLUMNS
page()
P("<h1>6. รายการคำนวณเสาและตอม่อ</h1><h2>6.1 ตารางสรุป</h2>")
P("<table><tr><th>เสา</th><th>Type เสา</th><th>หน้าตัดเสาชั้น 1</th><th>Pu เสา (กก.)</th><th>Mc เสา (กก.-ม.)</th><th>φMn@Pu</th><th>อัตราส่วน</th><th>Type ตอม่อ</th><th>หน้าตัดตอม่อ</th><th>Pu ตอม่อ (กก.)</th><th>Mc ตอม่อ</th><th>φMn@Pu</th><th>อัตราส่วน</th></tr>")
for c in COLUMNS:
    ps_ = c["psec"]; pdiff = c.get("ped_edited")
    P("<tr><td>%s</td><td>%s</td><td>%dx%d %d-DB%d</td><td>%s</td><td>%s</td><td>%s</td><td>%.2f</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
        c["id"], c["type"], c["sec"]["b"], c["sec"]["h"], c["sec"]["n"], c["sec"]["db"], n0(c["Pu_c"]), n0(c["sl_c"]["Mc"]), n0(c["capM_c"]), c["ratio_c"],
        "-" if c.get("planted") else c["ptype"], "-" if c.get("planted") else (("<b>%dx%d %d-DB%d</b>" if pdiff else "%dx%d %d-DB%d") % (ps_["b"], ps_["h"], ps_["n"], ps_["db"])),
        n0(c["Pu_p"]), n0(c["sl_p"]["Mc"]), n0(c["capM_p"]), "%.2f" % c["ratio_p"] if not c.get("planted") else "-"))
P("</table><p class='note'>ตัวหนา = ตอม่อหน้าตัดแยกจากเสาชั้น 1 (กำหนดในหน้าโมเดล 3D) ; ตอม่อไม่ได้ระบุแยกใช้หน้าตัดเดียวกับเสา</p>")
if SUGGEST:
    P("<p class='note'><b>เสา/ตอม่อที่ผู้ออกแบบกำหนดหน้าตัดเองแล้วไม่ผ่าน — หน้าตัดที่แนะนำ</b> (โปรแกรมไม่เปลี่ยนค่าที่กำหนด ; แก้ในหน้าโมเดล 3D แล้วสั่ง Run): " + " ; ".join(
        "%s %s %dx%d ซม. %d-DB%d (อัตราส่วน %.2f)" % ("ตอม่อ" if k_ == "ped" else "เสา", cid_, q_["b"], q_["h"], q_["n"], q_["db"], q_["r"]) for cid_, g_ in SUGGEST.items() for k_, q_ in g_.items()) + "</p>")
P("<table><tr><th>Type</th><th>ชิ้นส่วน</th><th>หน้าตัด</th><th>เหล็กยืน</th><th>เหล็กปลอก</th><th>ใช้กับ</th></tr>")
for t, sec in COL_TYPES.items():
    _pp = [c["id"] for c in COLUMNS if c["ptype"] == t and not c.get("planted")]
    P("<tr><td>%s</td><td>เสาชั้น 1%s</td><td>%dx%d ซม.</td><td>%d-DB%d</td><td>%s</td><td>เสา: %s%s</td></tr>" % (t, " + ตอม่อ" if _pp else "", sec["b"], sec["h"], sec["n"], sec["db"], [c for c in COLUMNS if c["type"] == t][0]["tie_str"],
        ", ".join(c["id"] for c in COLUMNS if c["type"] == t), ("<br>ตอม่อ: " + ", ".join(_pp)) if _pp else ""))
for t in sorted({c["ptype"] for c in COLUMNS if c.get("ped_edited") and not c.get("planted")}, key=lambda x: (len(x), x)):
    cs_ = [c for c in COLUMNS if c["ptype"] == t and c.get("ped_edited")]; ps_ = cs_[0]["psec"]
    P("<tr><td>%s</td><td>ตอม่อ</td><td>%dx%d ซม.</td><td>%d-DB%d</td><td>%s</td><td>%s</td></tr>" % (t, ps_["b"], ps_["h"], ps_["n"], ps_["db"], cs_[0]["ptie_str"], ", ".join(c["id"] for c in cs_)))
P("</table><div class='calc'>" + ("ความชะลูด (ออกแบบเสาให้เล็กที่สุด, ACI 318 6.2.5 / 6.6.4): โครงยึดรั้ง k จาก alignment chart แยกแต่ละทิศ Ψ = Σ(0.70EIc/lc) ÷ Σ(0.35EIb/lb) ;\n"
  "k = (3ΨAΨB + 1.4(ΨA+ΨB) + 0.64)/(3ΨAΨB + 2(ΨA+ΨB) + 1.28), 0.5 ≤ k ≤ 1.0 ; lu = ความสูงช่องว่างใต้คานในทิศนั้น ; r = 0.3h ;\n"
  "เสายาวเมื่อ klu/r > min(34 + 12M1/M2, 40) → δns = Cm/(1 − Pu/0.75Pc) ≥ 1, Cm = 0.6 − 0.4M1/M2 ≥ 0.4 (M1/M2 จากโครง 3 มิติ: + โค้งสองทาง, − โค้งทางเดียว ; Cm = 1 เมื่อ Mmin ควบคุม)\n"
  if COLMIN else "ความชะลูด: k = 1.0 (โครงยึดรั้งด้วยผนังก่อ), r = 0.3h ; klu/r > 34 → ขยายโมเมนต์ δns = Cm/(1 − Pu/0.75Pc), Cm = 1.0\n") +
  "Pc = π²EI/(klu)² , EI = 0.4EcIg/(1+βd) , βd = 0.6 ; Mmin = Pu(1.5 + 0.03h) ซม.\n"
  "ระยะเรียงปลอก ≤ min(16db, 48dปลอก, b) = 15 ซม. → RB6@0.15 ม. ; ช่วงเสาบริเวณรอยต่อคาน-เสาเสริมปลอกต่อเนื่อง</div>")
endp()
for _k, c in enumerate(COLUMNS):
    page(); P(CS.column_sheet_html(c, img).replace("<h2>11.%s เสา %s" % (c["id"], c["id"]), "<h2>6.%d เสา %s" % (_k + 2, c["id"]))); endp()
if SEISR.get("on"):
    LAT_B(); page()
    P("<h2>6.%d แรงแผ่นดินไหว (มยผ. 1301/1302-61 วิธีแรงสถิตเทียบเท่า) และการตรวจเสา</h2>" % (len(COLUMNS) + 2))
    P("<div class='calc'>ความสูงอาคาร H = %.2f ม. → Ta = 0.02H = %.3f วินาที ; SDS = %.3f g , SD1 = %.3f g ; R = %g , Ie = %g\n"
      "Cs = SDS/(R/Ie) = %.4f ≤ SD1/(Ta·R/Ie) ; ≥ max(0.01, 0.044·SDS·Ie) → ใช้ Cs = %.4f\n"
      "น้ำหนักอาคารประสิทธิผล W = น้ำหนักคงที่หลังคาลงเสา + ½ น้ำหนักผนัง (%s กก.) + ½ น้ำหนักเสา = %s กก.\n"
      "แรงเฉือนที่ฐาน V = Cs·W = %s กก. (แยกคิดแต่ละทิศ) ; กระจายให้เสาที่ถึงหลังคาตามความแข็งแกร่ง b·h³\n"
      "โมเมนต์ปลายเสา ME = Vi·Hc/2 (เสายึดแน่นสองปลาย, Hc = %.2f ม.) ; โมเมนต์เดียวกันส่งเข้าตอม่อ\n"
      "หมายเหตุ: ไม่รวมแรงอัด/ดึงจากการพลิกคว่ำ (อาคารชั้นเดียว ผลน้อย) ; ผลต่อคานหลังคาให้ตรวจในขั้นละเอียดถ้าอยู่ในพื้นที่เสี่ยงสูง</div>" % (
          SEISR["H"], SEISR["Ta"], SEISR["SDS"], SEISR["SD1"], SEISR["R"], SEISR["Ie"], SEISR["SDS"] / (SEISR["R"] / SEISR["Ie"]), SEISR["Cs"],
          n0(SEISR["walls"] / 2), n0(SEISR["W"]), n0(SEISR["V"]), GEO["col_h"]))
    _S = SEISR; _dg = _S["diaph"]; _Ri = _S["R"] / _S["Ie"]
    import seis_th as _SZ
    _sd = _S["sdc"]; _sysn = (_SZ.RC_MRF.get(round(float(_S["R"]) * 2) / 2) or ("ระบบที่ผู้ใช้กำหนด",))[0]
    P("<h3>ที่ตั้ง ประเภทการออกแบบ และระบบโครงสร้าง</h3><table><tr><th class='l'>รายการ</th><th class='l'>ค่า</th><th class='l'>อ้างอิง</th></tr>"
      + "<tr><td class='l'>ที่ตั้ง</td><td class='l'>%s</td><td class='l'>%s</td></tr>" % (
          ("จ.%s %s" % (_S["loc"][0], ("อ.%s" % _S["loc"][1]) if _S["loc"][1] not in ("", "*") else "(ทั้งจังหวัด)")) if _S["loc"][0] else "-",
          ("แอ่งกรุงเทพฯ โซน %s → SDS, SD1 ตามตาราง 1.4-5 (ความหน่วง 5%%)" % _S["zone"]) if _S.get("basin") else ("ตาราง 1.4-1 : Ss = %.3f , S1 = %.3f g ; ชั้นดิน %s (ตาราง 1.4-2, 1.4-3)" % (float(_S.get("Ss") or 0), float(_S.get("S1") or 0), _S.get("site", "D"))))
      + "<tr><td class='l'>ประเภทการออกแบบต้านทานแผ่นดินไหว</td><td class='l'><b>%s</b>%s</td><td class='l'>ตาราง %s ; ความสำคัญ %s ; T = %.3f วินาที, Ts = %.3f</td></tr>" % (
          _sd["cat"], " (ไม่ต้องออกแบบ — คำนวณไว้เพื่อความปลอดภัย)" if _sd["cat"] == "ก" else "", _sd["by"], _sd["occ"], _sd["T"], _sd["Ts"])
      + "<tr><td class='l'>ระบบต้านแรงด้านข้าง</td><td class='l'>%s R = %g %s</td><td class='l'>ตาราง 2.3-1%s</td></tr></table>" % (
          _sysn, _S["R"], okc(_S["sys_ok"]), (" — " + _S["sys_note"]) if _S.get("sys_note") else ""))
    _c1 = _S["SDS"] / _Ri; _c2 = _S["SD1"] / (_S["Ta"] * _Ri) if _S["SD1"] > 0 else float("inf"); _c3 = max(0.01, 0.044 * _S["SDS"] * _S["Ie"])
    _roofW = sum(COL_LOAD[c["id"]]["roofD"] for c in COLUMNS); _colW = _S["W"] - _roofW - _S["walls"] / 2
    P("<h3>ก. พารามิเตอร์ความเร่งตอบสนอง</h3><table><tr><th class='l'>รายการ</th><th>ค่า</th><th class='l'>ที่มา</th></tr>"
      + ("<tr><td class='l'>ประเภทชั้นดิน / Ss / S1</td><td>%s / %.3f / %.3f g</td><td class='l'>มยผ. 1301/1302 แผนที่ความเร่ง + ตารางสัมประสิทธิ์ Fa, Fv</td></tr>" % (SEIS.get("site", "-"), float(SEIS.get("Ss", 0) or 0), float(SEIS.get("S1", 0) or 0)) if SEIS.get("Ss") else "")
      + "<tr><td class='l'>SDS / SD1</td><td>%.3f / %.3f g</td><td class='l'>%s</td></tr>" % (_S["SDS"], _S["SD1"], "ตามที่ป้อน" if SEIS.get("mode") == "direct" else "SDS = ⅔·Fa·Ss , SD1 = ⅔·Fv·S1")
      + "<tr><td class='l'>R / Ie</td><td>%g / %g</td><td class='l'>%s (ตาราง 2.3-1) / ประเภทความสำคัญ (ตาราง 1.5-1)</td></tr>" % (_S["R"], _S["Ie"], _sysn)
      + "<tr><td class='l'>H / Ta = 0.02H</td><td>%.2f ม. / %.3f วินาที</td><td class='l'>คาบการสั่นโดยประมาณ</td></tr></table>" % (_S["H"], _S["Ta"]))
    P("<h3>ข. น้ำหนักอาคารประสิทธิผล W</h3><table><tr><th class='l'>ส่วน</th><th>กก.</th></tr><tr><td class='l'>น้ำหนักคงที่หลังคา/คานหลังคาลงเสา Σ roof DL</td><td>%s</td></tr>"
      "<tr><td class='l'>½ น้ำหนักผนัง (%s กก.)</td><td>%s</td></tr><tr><td class='l'>½ น้ำหนักเสาชั้น 1</td><td>%s</td></tr><tr><th class='l'>W</th><th>%s</th></tr></table>" % (
        n0(_roofW), n0(_S["walls"]), n0(_S["walls"] / 2), n0(_colW), n0(_S["W"])))
    P("<h3>ค. สัมประสิทธิ์ Cs และแรงเฉือนที่ฐาน</h3><table><tr><th class='l'>สูตร</th><th>ค่า</th></tr><tr><td class='l'>Cs = SDS/(R/Ie)</td><td>%.4f</td></tr>"
      "<tr><td class='l'>Cs,max = SD1/(Ta·R/Ie)</td><td>%s</td></tr><tr><td class='l'>Cs,min = max(0.01, 0.044·SDS·Ie)</td><td>%.4f</td></tr>"
      "<tr><th class='l'>ใช้ Cs</th><th>%.4f</th></tr><tr><th class='l'>V = Cs·W (แต่ละทิศ)</th><th>%s กก.</th></tr></table>" % (_c1, "%.4f" % _c2 if _c2 != float("inf") else "-", _c3, _S["Cs"], n0(_S["V"])))
    P(story_block("E", "ค.1"))
    P("<h3>ง. กระจายแรงให้เสา (ไดอะแฟรม%s: CM (%.2f, %.2f) CR (%.2f, %.2f) ex %.2f ey %.2f ม.)</h3>" % ("แข็งเกร็ง" if _dg["rigid"] else "ยืดหยุ่น", _dg["xm"], _dg["ym"], _dg["xr"], _dg["yr"], _dg["ex"], _dg["ey"]))
    P("<table><tr><th>เสา</th><th>kx = h·b³</th><th>ky = b·h³</th><th>Vx ตรง</th><th>Vx บิด</th><th>Vi,x</th><th>Vy ตรง</th><th>Vy บิด</th><th>Vi,y</th><th>ME (กก.-ม.)</th></tr>"
      + "".join("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td><b>%s</b></td><td>%s</td><td>%s</td><td><b>%s</b></td><td>%s</td></tr>" % (
          c_, n0(v.get("kx", 0)), n0(v.get("ky", 0)), n0(v.get("x0", v["x"])), n0(v.get("tx", 0)), n0(v["x"]), n0(v.get("y0", v["y"])), n0(v.get("ty", 0)), n0(v["y"]), n0(max(v["Mx"], v["My"]))) for c_, v in sorted(_S["Vi"].items()))
      + "</table>")
    P(img("lat_seis.png", "70%"))
    if D3 and DIA3D:
        _cb = {}; _wb = {}
        for k_ in ("Ex", "Ey"):
            _cb[k_] = sum(r_[3] for c_, rows_ in ((LATF.get(k_) or {}).get("cols") or {}).items() for r_ in rows_[:2] if not r_[7] and abs(r_[0] - GEO["floor_top"]) < 0.05)
            _wb[k_] = sum((o_.get("E") or [0])[0] for g_, o_ in (FRAME_LAT.get("walls") or {}).items() if next((q_ for q_ in SW_LEGS if q_["id"] == g_), {}).get("orient") == k_[1])
        P("<h3>ง.1 แบบจำลอง: โครงข้อแข็ง 3 มิติ + ไดอะแฟรมแข็งรายชั้น (ใช้ออกแบบจริง)</h3>"
          "<p>แต่ละระดับพื้นเป็นไดอะแฟรมแข็งในระนาบ (master node ที่จุดศูนย์กลางมวลของชั้น ผูกทุกจุดต่อของชั้นนั้น) ผนังรับแรงเฉือน/แกนลิฟต์เป็นชิ้นส่วนแนวดิ่งในโมเดล (0.70Ig, คิดการเสียรูปเฉือน) "
          "แรงแต่ละชั้นใส่ที่ CM พร้อมแรงบิดโดยบังเอิญจากการเลื่อน CM ±5% ของความกว้างอาคารตั้งฉากกับแรง (แยกเป็น 2 กรณีในการรวมน้ำหนัก) ; แรงลมใส่ที่กึ่งกลางผังอาคาร ; "
          "โครงสร้างแบ่งแรงให้เสาและผนังเองตามความแข็ง แรง N, M ของเสาและแรงของผนังที่ใช้ออกแบบมาจากโมเดลนี้ (ตารางข้อ ง. เป็นการกระจายแบบประมาณเพื่อเปรียบเทียบ)</p>"
          "<table><tr><th>ระดับ</th><th>z (ม.)</th><th>CM x, y (ม.)</th><th>น้ำหนัก W (กก.)</th><th>e บังเอิญ X / Y (ม.)</th><th>จุดต่อในไดอะแฟรม</th></tr>"
          + "".join(("<tr><td>%s</td><td>%.2f</td><td>%.2f, %.2f</td><td>%s</td><td>±%.2f / ±%.2f</td><td>%d</td></tr>" % (LEVNAME.get(d_["k"], "ชั้น %d" % d_["k"]) if EXPL else ("หลังคา" if d_["k"] == NSTORY + 1 else "ชั้น %d" % d_["k"]),
                    d_["z"], d_["xm"], d_["ym"], n0(d_["W"]), 0.05 * d_["By"], 0.05 * d_["Bx"], d_["n"])) if not d_.get("flex") else
                    ("<tr><td>%s</td><td>%.2f</td><td colspan='2'>ไดอะแฟรมยืดหยุ่น (หลังคาไม่มีพื้น) — แรงแบ่งเข้าหัวเสา/ผนังตามน้ำหนัก %s กก.</td><td>-</td><td>%d</td></tr>" % (
                    LEVNAME.get(d_["k"], "หลังคา") if EXPL else "หลังคา", d_["z"], n0(d_["W"]), d_["n"])) for d_ in DIA3D)
          + "</table><p>แรงเฉือนที่ฐานจากโมเดล (E ไม่คูณ factor): แนว X เสา %s กก. + ผนัง %s กก. ; แนว Y เสา %s กก. + ผนัง %s กก. (V = %s กก.)</p>" % (
              n0(_cb["Ex"]), n0(_wb["Ex"]), n0(_cb["Ey"]), n0(_wb["Ey"]), n0(_S["V"])))
        if TORS3D:
            P("<h4>ความไม่สม่ำเสมอเชิงบิด (มยผ. 1301/1302-61 ตาราง 1ก/1ข) และตัวประกอบขยายแรงบิดโดยบังเอิญ Ax = (δmax/1.2δavg)² ≤ 3.0</h4>"
              "<table><tr><th>ชั้น</th><th>แรงแนว</th><th>Δmax (มม.)</th><th>Δavg (มม.)</th><th>Δmax/Δavg</th><th>ประเภท</th><th>Ax</th><th>ใช้ในการออกแบบ</th></tr>"
              + "".join("<tr><td>%d</td><td>%s</td><td>%.2f</td><td>%.2f</td><td>%.2f</td><td>%s</td><td>%.2f</td><td>%s</td></tr>" % (t_["st"], t_["dir"].upper(), t_["dmax"], t_["davg"], t_["ratio"], t_["type"], t_["Ax"], "ใช่" if (t_.get("applied") and t_["Ax"] > 1) else "-") for t_ in TORS3D)
              + "</table><p class='note'>Δ = การเคลื่อนตัวสัมพัทธ์ระหว่างชั้นที่เสาริมอาคารสองด้าน (รวมแรงบิดโดยบังเอิญ ±5%, Ax = 1) ; Ax ใช้กับประเภทการออกแบบ ค/ง (ตามแนว ASCE 7-16 12.8.4.3)"
              " ; ความไม่สม่ำเสมอ 1ข ในประเภท ง ต้องวิเคราะห์เชิงพลศาสตร์</p>")
    P("<h3>จ. ตรวจเสาและตอม่อกรณีรวมแรงแผ่นดินไหว</h3>")
    P("<table><tr><th>เสา</th><th>Vi,x</th><th>Vi,y</th><th>ME (กก.-ม.)</th><th>กรณี</th><th>Pu เสา</th><th>Mc เสา</th><th>อัตราส่วน</th><th>Pu ตอม่อ</th><th>Mc ตอม่อ</th><th>อัตราส่วน</th></tr>")
    for c in COLUMNS:
        _ee = [e for e in (c.get("seis") or []) if e.get("lat", "E") == "E"]
        if not _ee: continue
        v = SEISR["Vi"].get(c["id"]) or dict(x=0.0, y=0.0, Mx=0.0, My=0.0)      # a column whose lateral force comes from the 3D frame only (e.g. it stops at the ground beams)
        for i, e in enumerate(_ee):
            P("<tr>%s<td>%s</td><td>%s</td><td>%s</td><td>%.2f %s</td><td>%s</td><td>%s</td><td>%.2f %s</td></tr>" % (
                ("<td rowspan='%d'>%s</td><td rowspan='%d'>%s</td><td rowspan='%d'>%s</td><td rowspan='%d'>%s</td>" % (len(_ee), c["id"], len(_ee), n0(v["x"]), len(_ee), n0(v["y"]), len(_ee), n0(max(v["Mx"], v["My"])))) if i == 0 else "",
                e["combo"], n0(e["Pc"]), n0(e["Mc"]), e["rc"], okc(e["rc"] <= 1), n0(e["Pp"]), n0(e["Mp"]), e["rp"], okc(e["rp"] <= 1)))
    P("</table>")
    if SEIS_DET.get("on"):
        P("<h3>ฉ. การให้รายละเอียดการเสริมเหล็กต้านแผ่นดินไหว (%s)</h3>" % ("โครงความเหนียวปานกลาง ข้อ 5.2.7" if SEIS_DET["imf"] else "โครงธรรมดา ข้อ 5.2.6"))
        P("<p class='note'>ระยะปลอกในตารางเป็นค่าที่ใช้ (ออกแบบให้ผ่าน) ; แรงเฉือนออกแบบตามข้อ 5.2.7.2 = ค่าที่น้อยกว่าของแรงจากกำลังโมเมนต์ (5.2.7.2.1) และแรงจากชุดรวมที่ E × 2 (5.2.7.2.2) — คานใช้แบบกำลังโมเมนต์</p>")
        P("<table><tr><th>ชิ้นส่วน</th><th>ช่วงปลาย / l0 (ซม.)</th><th>ปลอก (ซม.)</th><th>Ve (กก.)</th><th>φVn (กก.)</th><th class='l'>รายการตรวจ</th></tr>"
          + "".join("<tr><td>%s</td><td>%.0f</td><td>@%.1f</td><td>%s</td><td>%s</td><td class='l'>%s</td></tr>" % (k, v.get("l_end", v.get("l0", 0)) if not v.get("zone") == "ตลอดความสูง" else 0, v.get("s_end", v.get("s0")), n0(v["Ve"]), n0(v["phVn"]),
                    " ; ".join(("%s %s" % (t_.split(" (")[0], okc(o_))) for k_, o_, t_ in v["checks"]))
                    for g_, pre_ in (("beams", "คาน "), ("cols", "เสา "), ("peds", "ตอม่อ ")) for k, v in sorted(SEIS_DET[g_].items()) for k in [pre_ + k])
          + "</table>")
    endp(); LAT_E()

if WINDR.get("on"):
    LAT_B(); page(); W_ = WINDR; dg_ = W_["diaph"]
    P("<h2>6.%d แรงลม (มยผ. 1311-50 วิธีอย่างง่ายสำหรับอาคารเตี้ย) และการตรวจเสา</h2>" % (len(COLUMNS) + (3 if SEISR.get("on") else 2)))
    P("<div class='calc'>ที่ตั้ง: %s → กลุ่มความเร็วลม %s : V50 = %.0f ม./วินาที , TF = %.2f → V = %.1f ม./วินาที (สภาวะกำลัง)\n"
      "q = ½ρV² = 0.5 × 1.25 × %.1f² / 9.806 = %.1f กก./ตร.ม. ; Iw = %.2f ; ภูมิประเทศแบบ %s , h (กึ่งกลางหลังคา, ≥ 6 ม.) = %.2f ม. → Ce = %.2f\n"
      "หลังคาลาด %g° สูงจากหัวผนัง %.2f ม. ; ค่า CpCg ภายนอก (รูป ข.1 ผนังด้านต้นลม 1/1E, ท้ายลม 4/4E, หลังคา 2/2E, 3/3E)\n"
      "แรงต่อไดอะแฟรมหลังคา F = Iw·q·Ce·[ΣΔCpCg·B·(Hc/2 + ส่วนเหนือเสา) + ΣΔCpCg(หลังคา)·B·rise]\n"
      "  ลมตามแนว X (ผนังกว้าง %.2f ม.): F = %s กก. ; ลมตามแนว Y (ผนังกว้าง %.2f ม.): F = %s กก.\n"
      "แรงดูดหลังคาสูงสุด ≈ %.1f กก./ตร.ม. (เทียบน้ำหนักหลังคา %.1f กก./ตร.ม.%s)\n"
      "ไดอะแฟรม%s: CM (%.2f, %.2f) , CR (%.2f, %.2f) , ex = %.2f , ey = %.2f ม. %s\n"
      "โมเมนต์ปลายเสา MW = Vi·Hc/2 ; กรณีรวมน้ำหนัก: %s</div>" % (
        W_["prov"] or "-", W_["group"], W_["V50"], W_["TF"], W_["V"], W_["V"], W_["q"], W_["Iw"], W_["terrain"] + (" (บังคับตามข้อ 2.4.1 ข้อยกเว้น: V ≤ 25 ม./วินาที)" if W_.get("terrain_forced") else ""), W_["h"], W_["Ce"], W_["slope"], W_["rise"],
        W_["dir"]["x"]["Bw"], n0(W_["dir"]["x"]["F"]), W_["dir"]["y"]["Bw"], n0(W_["dir"]["y"]["F"]), W_["uplift"], ROOF_D,
        " — แรงยกมากกว่าน้ำหนัก ต้องยึดแป/จันทันกันแรงยก" if (-W_["uplift"] > ROOF_D and STEEL_ON) else "", "แข็งเกร็ง (rigid)" if dg_["rigid"] else "ยืดหยุ่น (ไม่คิดแรงบิด)",
        dg_["xm"], dg_["ym"], dg_["xr"], dg_["yr"], dg_["ex"], dg_["ey"], "→ รวมแรงเฉือนจากแรงบิด" if dg_["rigid"] else "", " ; ".join(cb[3] for cb in CODE["W_combos"])))
    P("<h3>ก. ค่า CpCg ภายนอกและแรงต่อทิศ</h3><table><tr><th>ทิศลม</th><th>กว้างผนัง B (ม.)</th><th>เขตปลาย y (ม.)</th><th>1 / 1E</th><th>4 / 4E</th><th>2 / 2E</th><th>3 / 3E</th><th>Σ ผนัง (ต่อ ม.สูง)</th><th>Σ หลังคา</th><th>F (กก.)</th></tr>"
      + "".join("<tr><td>%s</td><td>%.2f</td><td>%.2f</td><td>%.2f / %.2f</td><td>%.2f / %.2f</td><td>%.2f / %.2f</td><td>%.2f / %.2f</td><td>%.2f</td><td>%.2f%s</td><td><b>%s</b></td></tr>" % (
          d_.upper(), v["Bw"], v["y"], v["cp"]["c1"], v["cp"]["c1E"], v["cp"]["c4"], v["cp"]["c4E"], v["cp"]["c2"], v["cp"]["c2E"], v["cp"]["c3"], v["cp"]["c3E"], v["wall"], v["roof"], " (ขนานสัน)" if v["par"] else "", n0(v["F"])) for d_, v in W_["dir"].items())
      + "</table>")
    P(story_block("W", "ก.1"))
    P("<h3>ข. กระจายแรงลมให้เสา</h3><table><tr><th>เสา</th><th>kx</th><th>ky</th><th>Vx ตรง</th><th>Vx บิด</th><th>Vi,x</th><th>Vy ตรง</th><th>Vy บิด</th><th>Vi,y</th><th>MW (กก.-ม.)</th></tr>"
      + "".join("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td><b>%s</b></td><td>%s</td><td>%s</td><td><b>%s</b></td><td>%s</td></tr>" % (
          c_, n0(v.get("kx", 0)), n0(v.get("ky", 0)), n0(v.get("x0", v["x"])), n0(v.get("tx", 0)), n0(v["x"]), n0(v.get("y0", v["y"])), n0(v.get("ty", 0)), n0(v["y"]), n0(max(v["Mx"], v["My"]))) for c_, v in sorted(W_["Vi"].items()))
      + "</table>")
    P(img("lat_wind.png", "70%"))
    P("<h3>ค. ตรวจเสาและตอม่อกรณีรวมแรงลม</h3>")
    P("<table><tr><th>เสา</th><th>Vi,x</th><th>Vi,y</th><th>MW (กก.-ม.)</th><th>กรณี</th><th>Pu เสา</th><th>Mc เสา</th><th>อัตราส่วน</th><th>Pu ตอม่อ</th><th>Mc ตอม่อ</th><th>อัตราส่วน</th></tr>")
    for c in COLUMNS:
        _ww = [e for e in (c.get("seis") or []) if e.get("lat") == "W"]
        if not _ww: continue
        v = W_["Vi"].get(c["id"]) or dict(x=0.0, y=0.0, Mx=0.0, My=0.0)
        for i, e in enumerate(_ww):
            P("<tr>%s<td>%s</td><td>%s</td><td>%s</td><td>%.2f %s</td><td>%s</td><td>%s</td><td>%.2f %s</td></tr>" % (
                ("<td rowspan='%d'>%s</td><td rowspan='%d'>%s</td><td rowspan='%d'>%s</td><td rowspan='%d'>%s</td>" % (len(_ww), c["id"], len(_ww), n0(v["x"]), len(_ww), n0(v["y"]), len(_ww), n0(max(v["Mx"], v["My"])))) if i == 0 else "",
                e["combo"], n0(e["Pc"]), n0(e["Mc"]), e["rc"], okc(e["rc"] <= 1), n0(e["Pp"]), n0(e["Mp"]), e["rp"], okc(e["rp"] <= 1)))
    P("</table><p class='note'>ค่ากลุ่มความเร็วลมตามตาราง ก-1 ; จังหวัดที่มีหลายกลุ่มตามอำเภอให้ตรวจกับมาตรฐานฉบับพิมพ์</p>")
    endp(); LAT_E()

# ---------------------------------------------------------------- 7 STEEL
_H7s = len(H)
if STEEL_ON:
    page()
    P("<h1>7. รายการคำนวณโครงหลังคาเหล็กรูปพรรณ (ASD)</h1>")
    P("<div class='calc'>เหล็กรูปพรรณ (กล่อง มอก. 107 / รูปพรรณขึ้นรูปเย็น มอก. 1228, SS400/STKR400) Fy = 2,400 ksc ; E = 2.04x10⁶ ksc ; Fb = 0.60Fy = %s ksc (หน้าตัดกล่องอัดแน่น ยึดรั้งด้านข้างโดยจันทัน/แป)\n"
      "Fv = 0.40Fy = %s ksc ; Fa ตาม AISC-ASD (Cc = %.1f) ; Δallow = L/240 (ยื่น 2L/240) ; น้ำหนักใช้งาน DL + LL\n"
      "หลังคาลาดเอียง %d° : น้ำหนักบนพื้นที่ฉาย q DL = %.1f , q LL = %.0f กก./ตร.ม.</div>" % (n0(Fb), n0(Fv), Cc, LOAD["slope_deg"], ROOF_D, ROOF_L))
    P(img("steel_secs.png", "100%"))
    P("<h2>7.1 จันทัน แป และอกไก่/ตะเข้</h2>")
    for k in ("rafter", "purlin", "ridge", "plate"):
        v = STEEL[k]; p = v["prop"]
        if k == "plate" and str(v.get("note", "")).startswith("ไม่มี"):       # no wall plates: name only, no dummy working
            P("<h3>%s</h3><p class='note'>%s</p>" % (v["name"].split(" □")[0], v["note"])); continue
        P("<h3>%s</h3><p class='note'>%s</p>" % (v["name"], v["note"]))
        P("<div class='calc'>A = %.2f ตร.ซม. , Ix = %.1f ซม.⁴ , Sx = %.2f ซม.³ , น้ำหนัก ≈ %.2f กก./ม.\n"
          "w = %.1f กก./ม. ; L = %.2f ม.\nM = %s กก.-ซม. → fb = %s ksc ≤ Fb %s  %s\n"
          "V = %s กก. → fv = %.1f ksc ≤ Fv %s  %s\nΔ = %.2f ซม. ≤ L/240 = %.2f ซม.  %s</div>" % (
              p["A"], p["Ix"], p["Sx"], p["w"], v["w"], v["L"], n0(v["M"]), n0(v["fb"]), n0(Fb), okc(v["fb"] <= Fb),
              n0(v["V"]), v["fv"], n0(Fv), okc(v["fv"] <= Fv), v["dl"], v["dall"], okc(v["dl"] <= v["dall"])))
    endp()
    page()
    P("<h2>7.2 ดั้ง CS และโครงขื่อ-ดั้ง (สมมติ)</h2>")
    v = STEEL["post"]; p = v["prop"]
    P("<h3>%s</h3><p class='note'>%s</p><div class='calc'>P = %s กก. (DL+LL สูงสุด) ; A = %.2f ตร.ซม. , r = %.2f ซม. ; KL/r = %.1f\n"
      "Fa = %s ksc ; fa = P/A = %.1f ksc ≤ Fa  %s</div>" % (v["name"], v["note"], n0(v["P"]), p["A"], p.get("rmin", p["rx"]), v["klr"], n0(v["Fa"]), v["fa"], okc(v["ok"])))
    v = STEEL["truss"]; p = v["prop"]
    P("<h3>%s</h3><p class='note'>%s</p><div class='calc'>แรงที่ยอดโครง (ปลายอกไก่ที่ไม่มีดั้งรับ) P = %s กก.\n"
      "ขาจันทันเอก: C = (P/2)/sin@SLOPE@° = %s กก. ; KL/r = %.1f → Fa = %s ksc ; fa = %.1f ksc  %s\n"
      "ขื่อ (tie): T = (P/2)/tan@SLOPE@° = %s กก. ; ft = %.1f ksc ≤ 0.60Fy = %s  %s\n"
      "ปฏิกิริยาที่ปลายโครงแบ่งตามระยะยอดโครง ลงคานหลังคา@RBMAT@ สองข้าง</div>" % (v["name"], v["note"], n0(v["P"]), n0(v["C"]), v["klr"], n0(v["Fa"]), v["fa"], okc(v["fa"] <= v["Fa"]),
        n0(v["T"]), v["ft"], n0(v["Ft"]), okc(v["ft"] <= v["Ft"])))
    P(("<p><b>สรุปโครงหลังคา:</b> จันทัน %s @%.2f ม., แป %s @%.2f ม., อกไก่/ตะเข้สัน/ตะเข้ราง %s, ดั้ง CS %s, โครงขื่อ-ดั้ง %s ; " % (
        secname(STEEL["rafter"]["sec"]), SP_RAFTER, secname(STEEL["purlin"]["sec"]), SP_PURLIN, secname(STEEL["ridge"]["sec"]), secname(STEEL["post"]["sec"]), secname(STEEL["truss"]["sec"])))
      + ("จุดต่อ (ตามหัวข้อจุดต่อเหล็ก): " + " ; ".join("%s: %s" % (c_["name"], c_["spec"]) for c_ in CONNS) if CONNS else "รอยเชื่อม E70 หนา ≥ 6 มม. ; ยึดจันทันกับคานหลังคาด้วยแผ่นเหล็กฝัง + เหล็กเดือย") + "</p>")
    if [x for x in STEEL_LINES if x.get("level") == Rf]:
        P("<h2>7.3 คานรับหลังคาเหล็กรูปพรรณ (ASD)</h2><table><tr><th>คาน</th><th>หน้าตัด</th><th>M (กก.-ม.)</th><th>fb / Fb (ksc)</th><th>V (กก.)</th><th>fv / Fv (ksc)</th><th>δ / L/240 (มม.)</th><th>ผล</th></tr>")
        for x in [x for x in STEEL_LINES if x.get("level") == Rf]:
            P("<tr><td>%s (%s)</td><td>%s</td><td>%s</td><td>%s / %s</td><td>%s</td><td>%.1f / %s</td><td>%.1f / %.1f</td><td>%s</td></tr>" % (
                "%s-%d" % (x["line"], x["span"]), x["mark"], x["name"], n0(x["M"] / 100), n0(x["fb"]), n0(Fb), n0(x["V"]), x["fv"], n0(Fv), x["d"], x["dall"], okc(x["ok"])))
        P("</table><p class='note'>คานเหล็กวางบนหัวเสา ยึดด้วยแผ่นเหล็กฝัง ; ไม่ถ่ายโมเมนต์เข้าเสา</p>")
        if SUGGEST_S:
            P("<p class='note'><b>คานเหล็กที่ผู้ออกแบบกำหนดหน้าตัดเองแล้วไม่ผ่าน — หน้าตัดที่แนะนำ</b> (เบาที่สุดในกลุ่มเดียวกันที่ผ่านด้วยแรงชุดเดิม ; ยืนยันเมื่อ Run ใหม่ ; โปรแกรมไม่เปลี่ยนค่าที่กำหนด): " + " ; ".join(
                "%s: %s → %s (fb %s ≤ %s ksc, δ %.1f ≤ %.1f มม.)" % (k_, g_["old"], g_["name"], n0(g_["fb"]), n0(Fb), g_["d"], g_["dall"]) for k_, g_ in SUGGEST_S.items()) + "</p>")
    P(img("model3d_roof.png", "92%"))
    endp()
    if UPLIFT.get("on"):                                   # wind uplift on the steel roof
        U = UPLIFT; lr = STEEL_METHOD == "LRFD"; LAT_B(); page()
        P("<h2>7.4 ตรวจแรงยกจากลม (มยผ. 1311-50)</h2>")
        P("<div class='calc'>q = ½ρV² = 0.5 × 1.25 × %.1f² / 9.81 = %.1f กก./ตร.ม. ; Iw = %.2f ; Ce = %.2f%s\n"
          "แรงดูดสุทธิตั้งฉากผิวหลังคา (โครงสร้างหลัก) p = Iw·q·Ce·(|CpCg| + CpiCgi) = %.2f × %.1f × %.2f × (%.2f + %.2f) = %.1f กก./ตร.ม. (CpCg โซนขอบ 2E/3E รูป ข.1, CpiCgi = +%.2f)\n"
          "กรณีแรงยก: %s ; น้ำหนักตายคิดเฉพาะส่วนตั้งฉากผิวหลังคา (×cosθ) ; เมื่อแรงสุทธิกลับทิศ ปีกล่างรับแรงอัด ยึดรั้งเฉพาะที่เหล็กยึดแป/ค้ำปีกล่าง\n"
          "โก่งเดาะด้านข้าง (หน้าตัดเปิด): Fe = Cb·π²·E·d·Iyc / (Sx·Lb²), Cb = 1 ; Fc = Fy (Fe ≥ 2.78Fy) / (10/9)Fy(1 − 10Fy/36Fe) / Fe ; %s ; หน้าตัดปิด (กล่อง/ท่อ) ไม่โก่งเดาะด้านข้าง</div>" % (
            U["V"], U["q"], U["Iw"], U["Ce"], "" if U["wind_on"] else " (ตรวจแรงยกเสมอ แม้ไม่ได้เปิดคิดแรงลมด้านข้าง)", U["Iw"], U["q"], U["Ce"], abs(U["cpe"]), U["cpi"], U["p"], U["cpi"],
            "0.9D + 1.6W" if lr else "0.6D + W", "φb = 0.90" if lr else "Ω = 1.67"))
        if U.get("cc"):                                    # components & cladding (secondary members) — figures ข.3 / ข.5
            import wind_th as _WTR
            _fg = {"le7": "ข.3 (α ≤ 7°)", "le27": "ข.5 (7° < α ≤ 27°)", "le45": "ข.5 (27° < α ≤ 45°)"}[U["band"]]
            P("<div class='calc'>แป จันทัน และสลักยึด เป็นโครงสร้างรอง/ผนังหลังคา → ใช้ CpCg ของชิ้นส่วนย่อยตามรูป %s แยกตามโซน r (ภายใน) s (แถบขอบ) c (มุม) "
              "ตามพื้นที่รับลมประสิทธิผล A = ช่วง × max(ระยะห่าง, ช่วง/3) (ค่าระหว่าง 1–10 ตร.ม. ประมาณเชิงเส้นบน log A)\n"
              "ความกว้างโซน z = min(0.1 × ด้านแคบ, 0.4h) ≥ max(0.04 × ด้านแคบ, 1.0 ม.) = %.2f ม. ; ชายคายื่นใช้ CpCg สุทธิ (บน + ล่าง) ของส่วนยื่น ไม่บวก Cpi\n"
              "p = Iw·q·Ce·(|CpCg| + CpiCgi) โดย CpiCgi = %.2f (Cpi +0.3 × Cgi 2.0, ข้อ 2.6.2 กรณีที่ 2) ; แรงยกทั้งหลังคา (โครงสร้างหลัก รูป ข.1) p = %.1f กก./ตร.ม.\n"
              "จันทันภายใน: โซน r ช่วงกลาง + โซน s ยาว z ที่ปลายทั้งสอง (ชายคา/สันหลังคา) ; จันทันริมจั่ว: โซน s ช่วงกลาง + โซน c ที่ปลาย ; แป: ทั้งช่วงอยู่ในโซนเดียว (r, s หรือ c) — "
              "หน้าตัดและจำนวนแถวค้ำเดียวกันทุกโซน</div>" % (_fg, U["z"], U["cpi"], U["p"]))
            P("<table><tr><th>ชิ้นส่วน / กรณีโซน</th><th>A (ตร.ม.)</th><th>CpCg</th><th>p ช่วง / ปลาย / ยื่น (กก./ตร.ม.)</th><th>M (กก.-ม.)</th><th>ค้ำยัน</th><th>fb / Fb (ksc)</th><th>R (กก.)</th><th>ผล</th></tr>")
            for k_, rs_ in U["zones"].items():
                for m_ in rs_:
                    P("<tr><td class='l'>%s<br><small>%s</small></td><td>%.1f</td><td>%.2f</td><td>%s / %s / %s</td><td>%s</td><td class='l'>%s<br><small>%s</small></td><td>%s / %s</td><td>%s</td><td>%s</td></tr>" % (
                        m_["name"], m_["zlab"], m_["A"], m_["cpcg"], n0(m_["pm"]), n0(m_["pe"]) if m_["pe"] else "-", n0(m_["po"]) if m_["po"] else "-",
                        n0(m_["M"] / 100), ("%s %d แถว" % (m_["brace"], m_["nb"]) if m_["nb"] else "-"), m_["note"], n0(m_["fb"]), n0(m_["Fbl"]), n0(m_["R"]), okc(m_["ok"])))
        else:
            P("<table><tr><th>ชิ้นส่วน</th><th>หน้าตัด</th><th>ช่วง (ม.)</th><th>แรงสุทธิ (กก./ม.)</th><th>M (กก.-ม.)</th><th>ค้ำยัน</th><th>Lb (ม.)</th><th>fb / Fb (ksc)</th><th>ผล</th></tr>")
            for m_ in U["members"]:
                P("<tr><td class='l'>%s</td><td>%s</td><td>%.2f</td><td>%s</td><td>%s</td><td class='l'>%s</td><td>%.2f</td><td>%s / %s</td><td>%s</td></tr>" % (
                    m_["name"], m_["sec"], m_["L"], ("%.1f (ยก)" % m_["w_net"]) if m_["w_net"] > 0 else ("%.1f (กด)" % m_["w_net"]), n0(m_["M"] / 100),
                    ("%s %d แถว" % (m_["brace"], m_["nb"]) if m_["nb"] else "-") + "<br><small>%s</small>" % m_["note"], m_["Lb"], n0(m_["fb"]), n0(m_["Fbl"]), okc(m_["ok"])))
        a_ = U["anchor"]
        _rs = next((c_ for c_ in CONNS if c_.get("key") == "rafter_seat"), None)
        if _rs and "M" not in _rs["spec"]:            # rafters welded to steel roof beams: the uplift goes through the weld (checked in the connection section)
            P("</table><p><b>ยึดจันทันกับคานหลังคาเหล็ก:</b> แรงถอนต่อจันทัน %s กก. รับด้วย %s (ตรวจในหัวข้อจุดต่อเหล็ก) — ไม่ใช้สลักฝังในคอนกรีต</p>" % (n0(U["anchor"]["T"]), _rs["spec"]))
        else: P("</table><p><b>สลักยึดจันทันกับคานหลังคา:</b> แรงถอนต่อจันทัน %s กก. ; M12 (เกรด 4.6) รับแรงดึง %s กก./ตัว → ใช้ %d-M12 ฝังลึก ≥ %.0f ซม. ต่อจุด — %s</p>"
          "<p class='note'>แป/จันทัน/สลักตรวจด้วยค่าโซนของชิ้นส่วนย่อย (ค่าสูงสุดของทุกโซน) — สลักทุกจุดใช้จำนวนตามจุดที่แรงถอนมากที่สุด ; แรงยกทั้งหลังคาต้องน้อยกว่าน้ำหนักหลังคา + คานหลังคา หรือยึดลงเสาด้วยเหล็กเสริมต่อเนื่อง</p>" % (
            n0(a_["T"]), n0(a_["Tb"]), a_["n"], a_["emb"], okc(a_["ok"])))
        if ROOF_UPC:                                       # load path: roof → column (tension) → pedestal → footing (9L)
            P("<h3>ทางเดินแรงยก: หลังคา → เสา → ตอม่อ → ฐานราก</h3><div class='calc'>แรงยกต่อเสา U = p × พื้นที่หลังคา × (น้ำหนักหลังคาที่เสารับ / รวม) ; p = %.1f กก./ตร.ม. (รูป ข.1), พื้นที่ %.1f ตร.ม.\n"
              "เสาและตอม่อ: กรณีลม %s รวม aW·U ; เมื่อแรงสุทธิเป็นแรงดึง (P < 0): Tu/φTn + M/φMn(P = 0) ≤ 1, φTn = 0.90·As·fy — เหล็กยืนต่อเนื่องจากคานหลังคาถึงฐานราก (งอฉากในคานหลังคา ฝังในฐานราก ≥ ld)\n"
              "ฐานราก: หัวข้อ 9L (0.6D + W + แรงยก) ; คานหลังคาเหล็กบนหัวเสา: แผ่นรองรับรับแรงถอนสุทธิ kW·U − kD·(น้ำหนักหลังคาที่เสา) — ดูหัวข้อจุดต่อ</div>" % (
                ROOF_UPC["p"], ROOF_UPC["A"], " ; ".join(cb[3] for cb in CODE["W_combos"]) + ("" if WINDR.get("on") else " (ไม่ได้เปิดแรงลมด้านข้าง: ตรวจแรงยกอย่างเดียวกับกรณี %s)" % next((cb[3] for cb in CODE["W_combos"] if cb[1] == 0), ""))))
            P("<table><tr><th>เสา</th><th>U (กก.)</th><th>กรณีวิกฤต</th><th>P เสา (กก.)</th><th>อัตราส่วนเสา</th><th>P ตอม่อ (กก.)</th><th>อัตราส่วนตอม่อ</th></tr>")
            for c in COLUMNS:
                ww_ = [e for e in (c.get("seis") or []) if e.get("lat") == "W"]
                if not ww_ or roof_up(c["id"]) <= 0: continue
                e = min(ww_, key=lambda e: e["Pc"])
                P("<tr><td>%s</td><td>%s</td><td class='l'><small>%s</small></td><td>%s%s</td><td>%.2f %s</td><td>%s</td><td>%.2f %s</td></tr>" % (
                    c["id"], n0(roof_up(c["id"])), e["combo"], n0(e["Pc"]), " (ดึง)" if e["Pc"] < 0 else "", e["rc"], okc(e["rc"] <= 1), n0(e["Pp"]), e["rp"], okc(e["rp"] <= 1)))
            P("</table>")
        endp(); LAT_E()

def brace_page():
    B_ = ROOF_BRACE
    if not B_.get("on"): return
    LAT_B(); page(); lr = STEEL_METHOD == "LRFD"
    P("<h2>7.4B ค้ำยันในระนาบหลังคา (ลมขนานสันหลังคา)</h2>")
    P("<div class='calc'>แรงลมบนหน้าจั่ว (มยผ. 1311-50 รูป ข.1 ลมขนานสัน, ผนังด้านต้นลม 1E − ท้ายลม 4E = %.2f): F = Iw·q·Ce·ΔCpCg·A,จั่ว = %.2f × %.1f × %.2f × %.2f × %.2f = %s กก.\n"
      "ถ่ายผ่านแปเข้าโครงค้ำยันช่วงริมทั้งสองด้านจั่ว %s → แรงเฉือนต่อแผง V = %s กก. ; โครงค้ำยันยื่นจากหัวผนังขึ้นตามความลาด (ยาว %.2f ม.) กว้าง %d ช่วงจันทัน = %.2f ม. แบ่ง %d แผง (ทแยงยาว %.2f ม.)\n"
      "เหล็กทแยง (รับแรงดึงอย่างเดียว ไขว้ X): T = %s·V·dg/w = %s กก. ≤ %s กก. → <b>RB%d</b> (SR24 ; %s)\n"
      "แปที่ชายคาเป็นค้ำอัด: P = %s กก. → fa %.0f ≤ Fa %.0f ksc (KL = ระยะจันทัน %.2f ม.) %s\n"
      "จันทันริมเป็นคอร์ดของโครงค้ำยัน: P = %s·V·Ls/(2w) = %s กก. → fa %.0f , Fa %.0f ksc (KL = ระยะแป %.2f ม.) ; ร่วมกับการดัดของจันทัน fb %.0f / Fb %.0f ksc (AISC H1: %s) = %.2f ≤ 1.00 %s\n"
      "จำนวน: %d เส้น ยาวรวม %.1f ม. น้ำหนักรวมเผื่อ 5%% = %.1f กก. ; ปลายเกลียวพร้อมเกลียวเร่ง (turnbuckle) ยึดแผ่นเหล็กเชื่อมที่จันทัน</div>" % (
        B_["dcp"], B_["Iw"], B_["q"], B_["Ce"], B_["dcp"], B_["Ag"], n0(B_["F"]), "(หลังคาเพิงด้านเดียว)" if B_["shed"] else "และทั้งสองด้านลาด (V = F/2)", n0(B_["V"]),
        B_["Ls"], B_["nr"], B_["w"], B_["np"], B_["dg"], "1.6" if lr else "1.0", n0(B_["T"]), n0(B_["cap"]), B_["db"],
        "φ: min(0.9Fy·Ag, 0.75·0.75Fu·Ag)" if lr else "min(0.6Fy·Ag, 0.75·0.75Fu·Ag/2.0)",
        n0(B_["strut"]["P"]), B_["strut"]["f"], B_["strut"]["Fa"], SP_RAFTER, okc(B_["strut"]["ok"]),
        "1.6" if lr else "1.0", n0(B_["chord"]["P"]), B_["chord"]["f"], B_["chord"]["Fa"], SP_PURLIN, B_["chord"]["fb"], B_["chord"]["Fb"],
        "fa/Fa + 8/9·fb/Fb" if B_["chord"]["f"] / B_["chord"]["Fa"] >= 0.2 else "fa/2Fa + fb/Fb", B_["chord"]["H1"], okc(B_["chord"]["ok"]), B_["nd"], B_["L"], B_["wt"]))
    P("<p>ผล: %s</p>" % okc(B_["ok"])); endp(); LAT_E()
if STEEL_ON and ROOF_BRACE.get("on"): brace_page()

def conn_page(no):
    """steel connections designed by steelconn.py"""
    if not CONNS: return
    page(); lr = STEEL_METHOD == "LRFD"
    P("<h2>%s จุดต่อเหล็ก (AISC 360-16 %s / ACI 318-19 บทที่ 17)</h2>" % (no, "LRFD" if lr else "ASD"))
    P("<div class='calc'>สลัก A307 (เกรด 4.6): Fnt = 3,165 ksc, Fnv = 1,900 ksc ; รอยเชื่อม E70: 0.60·FEXX·0.707a ต่อความยาว ; แผ่นเหล็ก SS400 Fy = 2,450 ksc ; %s\n"
      "แผ่นรองรับ: แรงแบกทานคอนกรีต 0.85f'c·A1·√(A2/A1) ; ความหนา t = m·√(2fp·Ω/Fy) (AISC DG1) ; สลักยึดในคอนกรีต: แตกรูปกรวย Ncb = (ANc/ANco)·ψed·10√f'c·hef^1.5 (หล่อฝัง, คอนกรีตแตกร้าว)</div>" % (
        "φ = 0.75 (สลัก/เชื่อม), 0.90 (แผ่น), 0.65 (แบกทาน), 0.70 (คอนกรีตแตก)" if lr else "Ω = 2.00 (สลัก/เชื่อม), 1.67 (แผ่น), 2.31 (แบกทาน)"))
    P("<table><tr><th>จุดต่อ</th><th>แรง V / T (กก.)</th><th>รายละเอียด</th><th>ผล</th></tr>")
    for c_ in CONNS:
        P("<tr><td class='l'>%s</td><td>%s / %s</td><td class='l'>%s<br><small>%s</small></td><td>%s</td></tr>" % (c_["name"] + (" <small>(ค่าที่ผู้ออกแบบกำหนดในโมเดล)</small>" if c_.get("user") else ""), n0(c_["V"]), n0(c_["T"]), c_["spec"],
          "<br>".join(("✓ " if o_ else "✗ ") + t_ for t_, o_ in c_["checks"]), okc(c_["ok"])))
    P("</table><p class='note'>แรง V/T เป็นแรงระดับเดียวกับวิธีออกแบบ (ASD: แรงใช้งาน, LRFD: แรงประลัย) ; สลักยึดในคอนกรีตใช้แบบปลายงอ/หัวหมุด ฝังก่อนเทคอนกรีต ; ทาสีกันสนิมหลังเชื่อม</p>")
    endp()
if CONNS: conn_page("7.5" if STEEL_ON else "ภาคผนวก —")

# ---------------------------------------------------------------- 7A FLAT-SLAB ROOF (flatslab.py)
if STEEL_ON and STEEL_METHOD == "LRFD":                  # same checks written as LRFD: factored demand / φ·nominal strength
    _lr = (("(ASD)", "(LRFD — AISC 360-16)"),
           ("Fb = 0.60Fy = %s ksc (หน้าตัดกล่องอัดแน่น ยึดรั้งด้านข้างโดยจันทัน/แป)" % n0(Fb), "φbMn/Sx = 0.90Fy = %s ksc (Mn = Fy·Sx ครากที่ผิวนอก — ใช้ได้กับหน้าตัดไม่กระชับ ; ยึดรั้งด้านข้างโดยจันทัน/แป)" % n0(Fb)),
           ("Fv = 0.40Fy = %s ksc ; Fa ตาม AISC-ASD (Cc = %.1f)" % (n0(Fv), Cc), "φvVn/Aw = 0.90·0.60Fy = %s ksc ; φcFcr ตาม AISC E3 (φc 0.90, Fe = π²E/(KL/r)², Fcr = 0.658^(Fy/Fe)·Fy หรือ 0.877Fe) ; φt = 0.90" % n0(Fv)),
           ("น้ำหนักใช้งาน DL + LL", "กำลัง: น้ำหนักประลัย %gDL + %gLL ; การแอ่นตัว: น้ำหนักใช้งาน DL + LL" % (SKD, SKL)),
           ("→ fb =", "→ fu = Mu/Sx ="), ("≤ Fb ", "≤ φbFy "), ("→ fv =", "→ fuv = Vu/Aw ="), ("≤ Fv ", "≤ φv0.6Fy "),
           ("Fa = ", "φcFcr = "), ("≤ Fa", "≤ φcFcr"), ("≤ 0.60Fy", "≤ φtFy"), ("fb / Fb (ksc)", "Mu/Sx / φbFy (ksc)"), ("fv / Fv (ksc)", "Vu/Aw / φvFv (ksc)"),
           ("<th>M (กก.-ม.)</th>", "<th>Mu (กก.-ม.)</th>"), ("<th>V (กก.)</th>", "<th>Vu (กก.)</th>"), (" กก./ม. ; L = ", " กก./ม. (ประลัย) ; L = "), ("\nM = ", "\nMu = "), ("\nV = ", "\nVu = "))
    for _i in range(_H7s, len(H)):
        for _a, _b in _lr: H[_i] = H[_i].replace(_a, _b)
_H7 = len(H)
if FLAT and FLAT["panels"]:
    F_ = FLAT; hd = {"drop": "แป้นหัวเสา (drop panel) หนาเพิ่ม %.3f ม. กว้าง ≥ %.2f·ช่วง" % (F_["drop_t"], F_["drop_k"]), "cap": "หัวเสาบาน (column capital) %.2f ม." % F_["cap"], "none": "ไม่มี (flat plate)"}[F_["head"]]
    page()
    FEM_ = F_.get("method") == "fem" and F_.get("fem")
    P("<h1>7A. รายการคำนวณพื้นหลังคา Flat Slab (%s)</h1>" % ("Finite Element Method — แผ่นพื้นต่อเนื่องทั้งผืน" if FEM_ else "Direct Design Method"))
    P("<ul class='note'><li>พื้นหนา t = %.3f ม. ; หัวเสา: %s ; แผง %d แผง (มีเสาครบ 4 มุม) ; ระยะยื่นขอบพื้นจากแนวเสาริม 0.15 ม.</li>"
      "<li>น้ำหนัก: พื้น %.0f + SDL %.0f = DL %.0f กก./ตร.ม. ; LL %.0f กก./ตร.ม. ; wu = %g·DL + %g·LL = %.0f กก./ตร.ม.</li>"
      "<li>ความหนาต่ำสุด (ACI ตาราง 8.3.1.1, ไม่มีคานขอบ): ln,max %.2f ม. → %.3f ม. %s</li>"
      "<li>(DDM — กรณีเลือก FEM ใช้เปรียบเทียบเท่านั้น) M0 = wu·l2·ln²/8 ; สัมประสิทธิ์ช่วงปลาย 0.26 / 0.52 / 0.70 ช่วงใน 0.65 / 0.35 / 0.65 ; แถบเสา (กว้าง min(l1,l2)/2) รับ 75%% ของ −M ภายใน 100%% ของ −M ริมนอก 60%% ของ +M ; เหล็ก DB12 As,min = 0.0018bt, s ≤ min(2t, 45 ซม.)</li>"
      "<li>เฉือนทะลุ: หน้าตัดวิกฤต d/2 จากผิวเสา (ความลึกรวมแป้นหัวเสา) และ d/2 นอกขอบแป้นหัวเสา (ความลึกพื้น) ; vu = Vu/(b0·d) + γv·Munb·c/Jc ≤ φvc, "
      "vc = min[0.53(1+2/β), 0.27(αs·d/b0+2), 1.06]√f'c ; Munb ภายใน 0.07[(qDu+0.5qLu)l2ln² − qDu·l2'ln'²], ริม/มุม 0.26M0 (ส่งเข้าเสาเพิ่มในการออกแบบเสา) ; กรณี FEM: Vu = แรงปฏิกิริยาเสาจาก FEM และ Munb = โมเมนต์ในสปริงเสา</li></ul>" % (
        F_["t"], hd, len(F_["panels"]), F_["t"] * MAT["gamma_c"], F_["SDL"], F_["wD"], F_["LL"], KD, KL, F_["wu"], F_["ln_max"], F_["tmin"], "✓" if F_["t_ok"] else "<b style='color:#c00'>NG</b>"))
    P("<h2>7A.0 เงื่อนไขการใช้ DDM (ACI 318-19 ข้อ 8.10.2)</h2><table><tr><th>ข้อ</th><th>เงื่อนไข</th><th>ผล</th></tr>%s</table><p class='note'>%s</p>" % (
        "".join("<tr><td>%s</td><td class='l'>%s</td><td>%s</td></tr>" % (c_["code"], c_["t"], "✓" if c_["ok"] else "<b style='color:#c00'>ไม่ผ่าน</b>") for c_ in F_.get("ddm_checks", [])),
        "วิเคราะห์ด้วย FEM จึงไม่ขึ้นกับเงื่อนไขเหล่านี้ (แสดงเพื่อเปรียบเทียบ)" if FEM_ else ("ครบทุกข้อ ใช้ DDM ได้" if all(c_["ok"] for c_ in F_.get("ddm_checks", [])) else "ไม่ครบ — ผล DDM เป็นค่าประมาณ แนะนำเลือกวิธี FEM ในหน้าโมเดล")))
    if FEM_:
        fe = F_["fem"]
        P("<h2>7A.0b แบบจำลอง FEM</h2><ul class='note'><li>แผ่นพื้น Kirchhoff ชิ้นส่วนสี่เหลี่ยม ACM 4 จุดต่อ (w, ∂w/∂x, ∂w/∂y) ขนาดไม่เกิน %.2f ม. : %d ชิ้น %d จุดต่อ ; แนวเสาและผิวเสาอยู่บนเส้นตาข่าย ; แป้นหัวเสาเป็นชิ้นส่วนหนา t + %.3f ม.</li>"
          "<li>เสา = จุดรองรับ w = 0 ที่ศูนย์กลาง + สปริงหมุน k = 4EcIc/H (Ec = 15,100√f'c, H = ความสูงเสา, ปลายล่างยึดแน่น) — โมเมนต์ในสปริง = Munb ส่งเข้าเสา</li>"
          "<li>น้ำหนัก D (พื้น + SDL + แป้น) และ L แยกกรณี ; wu = %g·D + %g·L%s</li>"
          "<li>โมเมนต์ออกแบบ Wood–Armer m± = m ± |mxy| อินทิเกรตตลอดแถบเสา/แถบกลางที่ผิวเสา (−M) และหน้าตัดที่ +M มากที่สุดในแผง ; เหล็กบนที่ขอบร่วมใช้ค่ามากของสองแผง</li>"
          "<li>การแอ่นตัวทันที D+L (หน้าตัดเต็ม) %.1f มม. ; ระยะยาวโดยประมาณ ×3 = %.1f มม. %s ln/240 = %.1f มม. %s</li></ul>" % (
            fe["h"], fe["n_el"], fe["n_node"], F_["drop_t"] if F_["head"] == "drop" else 0.0, KD, KL,
            (" ; LL > 0.75 DL → จัดเรียง LL %d แบบ (ตารางหมากรุก/สลับแถว) ใช้ค่าวิกฤต" % fe["patterns"]) if fe["patterns"] else " ; LL ≤ 0.75 DL ไม่ต้องจัดเรียง LL (ACI 6.4.3.2)",
            fe["wmax"] * 1000, fe["wlt"] * 1000, "≤" if fe["defl_ok"] else ">", fe["lim"] * 1000, "✓" if fe["defl_ok"] else "<b style='color:#c00'>เกิน</b>"))
        if os.path.exists(os.path.join(FIG, "flat_fem.png")): P(img("flat_fem.png", "96%"))
    P("<h2>7A.1 โมเมนต์และเหล็กเสริม (ต่อแผง ต่อทิศ)</h2><table><tr><th>แผง</th><th>ทิศ</th><th>l1 / l2 / ln (ม.)</th><th>M0 (กก.-ม.)</th><th>ตำแหน่ง</th><th>Mu แถบเสา / แถบกลาง</th><th>แถบเสา</th><th>แถบกลาง</th><th>ผล</th></tr>")
    for r_ in F_["ddm"]:
        for k_, row in enumerate(r_["rows"]):
            P("<tr>%s<td>%s</td><td>%s / %s</td><td>DB%d@%.3f%s</td><td>DB%d@%.3f%s</td><td>%s</td></tr>" % (
                ("<td rowspan=3>%s</td><td rowspan=3>%s</td><td rowspan=3>%.2f / %.2f / %.2f</td><td rowspan=3>%s</td>" % (r_["panel"], r_["ax"].upper(), r_["l1"], r_["l2"], r_["ln"], n0(r_["M0"]) + (" (ΣFEM %s)" % n0(r_["rows"][1]["Mcs"] + r_["rows"][1]["Mms"] + (r_["rows"][0]["Mcs"] + r_["rows"][0]["Mms"] + r_["rows"][2]["Mcs"] + r_["rows"][2]["Mms"]) / 2) if FEM_ else ""))) if k_ == 0 else "",
                row["loc"] + (" ⇔" if row.get("env") else ""), n0(row["Mcs"]), n0(row["Mms"]), row["cs"]["db"], row["cs"]["s"], " *" if row["cs"]["user"] else "", row["ms"]["db"], row["ms"]["s"], " *" if row["ms"]["user"] else "", "✓" if row["ok"] else "NG"))
    P("</table><p class='note'>⇔ = เหล็กบนที่ขอบร่วมใช้โมเมนต์ต่อเมตรที่มากกว่าของแผงข้างเคียง ; * = ขนาด/ระยะเหล็กที่ผู้ใช้กำหนดในหน้าโมเดล — ตรวจ As ≥ max(As ที่ต้องการ, 0.0018·b·t) และ 7.5 ซม. ≤ s ≤ min(2t, 45 ซม.)</p>")
    for _f, _c in (("flat_rebar_bot.png", "แปลนเหล็กล่าง (+M)"), ("flat_rebar_top.png", "แปลนเหล็กบน (−M) เหนือแนวเสา"), ("flat_rebar_sec.png", "รูปตัดแนว X (แถบเสา / แถบกลาง)"), ("flat_rebar_sec_y.png", "รูปตัดแนว Y (แถบเสา / แถบกลาง)")):
        if os.path.exists(os.path.join(FIG, _f)):
            endp(); page(); P("<h2>7A.1%s การเสริมเหล็ก — %s</h2>" % ("abcd"[["flat_rebar_bot.png", "flat_rebar_top.png", "flat_rebar_sec.png", "flat_rebar_sec_y.png"].index(_f)], _c))
            P(img(_f, "100%"))
            _fm = {"flat_rebar_sec.png": "flat_rebar_sec_xm.png", "flat_rebar_sec_y.png": "flat_rebar_sec_ym.png"}.get(_f)
            if _fm and os.path.exists(os.path.join(FIG, _fm)): P(img(_fm, "100%"))
            if _f == "flat_rebar_sec_y.png":
                P("<ul class='note'><li>แถบเสา (CS) กว้าง min(l1, l2)/2 คร่อมแนวเสา (ครึ่งละข้าง) ; แถบกลาง (MS) ส่วนที่เหลือ</li>"
                  "<li>เหล็กล่าง: ยาวตลอดช่วงทั้งสองทิศ ทิศ X อยู่ชั้นนอก ; ต่อทาบเหนือแนวเสาไม่น้อยกว่า 40db ; แถบเสาอย่างน้อย 2 เส้นผ่านแกนเสาทั้งสองทิศ (ACI 8.7.4.2)</li>"
                  "<li>เหล็กบน: ยื่นจากศูนย์เสา 0.30 ln + 0.15 ม. ทั้งสองข้าง (ACI รูป 8.7.4.1.3a) ; ที่ขอบร่วมของสองแผงใช้ชุดที่มากกว่า ; ขอบนอกงอฉาก 90° ลงในพื้น</li>"
                  "<li>ระยะเหล็ก @ ≤ min(2t, 45 ซม.) ; As ≥ 0.0018·b·t ; ระยะหุ้ม %.1f ซม.</li></ul>" % MAT["cover_slab"])
    P("<h2>7A.2 เฉือนทะลุและโมเมนต์ถ่ายเข้าเสา</h2><table><tr><th>เสา</th><th>ตำแหน่ง</th><th>พื้นที่รับ (ตร.ม.)</th><th>หน้าตัดวิกฤต</th><th>b0 / d (ซม.)</th><th>Vu (กก.)</th><th>Munb (กก.-ม.)</th><th>vu / φvc (กก./ตร.ซม.)</th><th>ผล</th></tr>")
    for cid, v in sorted(F_["cols"].items()):
        for k_, ch in enumerate(v["checks"]):
            P("<tr>%s<td class='l'>%s%s</td><td>%.0f / %.1f</td><td>%s</td><td>%s</td><td>%.2f / %.2f</td><td>%s</td></tr>" % (
                ("<td rowspan=%d>%s</td><td rowspan=%d>%s</td><td rowspan=%d>%.2f</td>" % (len(v["checks"]), cid, len(v["checks"]), {"interior": "ภายใน", "edge": "ริม", "corner": "มุม"}[v["kind"]], len(v["checks"]), v["A"])) if k_ == 0 else "",
                ch["where"], (" ทิศ " + ch["ax"].upper()) if ch["ax"] != "-" else "", ch["b0"], ch["d"], n0(ch["Vu"]), n0(ch["Mu"]), ch["v"], ch["phivc"], "✓" if ch["ok"] else "<b style='color:#c00'>NG</b>"))
    P("</table><p class='note'>แรงลงเสา (service): DL = DL·พื้นที่รับ + น้ำหนักแป้นหัวเสา, LL = LL·พื้นที่รับ — รวมใน “น้ำหนักจากหลังคา” ของตารางเสา ; ปริมาณงาน: คอนกรีต %.2f ลบ.ม. ไม้แบบ %.2f ตร.ม. DB12 %s กก.%s</p>" % (
        F_["qto"]["conc"], F_["qto"]["form"], n0(F_["qto"]["steel"]), (" ; " + " ; ".join(F_["notes"])) if F_["notes"] else ""))
    endp()

if not STEEL_ON:
    for _i in range(_H7, len(H)): H[_i] = H[_i].replace("7A.", "7.").replace("7A ", "7 ")
# ---------------------------------------------------------------- 8 FOOTING LOADS
page()
P("<h1>8. ตารางสรุปแรงลงฐานราก</h1>")
P("<table><tr><th>เสา</th><th>X (ม.)</th><th>Y (ม.)</th><th>DL (กก.)</th><th>LL (กก.)</th><th>P service (กก.)</th><th>Pu (กก.)</th><th>รูปแบบ</th><th>ขนาดฐาน B×L×t (ม.)</th><th>P/เข็ม หรือ q (กก., กก./ตร.ม.)</th><th>ชนิดฐานราก</th></tr>")
for f in FOOT:
    c = [x for x in COLUMNS if x["id"] == f["id"]][0]
    P("<tr><td>%s</td><td>%.2f</td><td>%.2f</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%.2f x %.2f x %.2f</td><td>%s</td><td><b>%s</b>%s</td></tr>" % (
        f["id"], c["x"], c["y"], n0(f["PD"]), n0(f["PL"]), n0(f["Ps"]), n0(f["Pu"]), ("เข็ม %d ต้น" % f["npile"]) if f["kind"] == "pile" else "ฐานแผ่", f["B"], f["L"], f["t"], n0(f["q_act"]), f["type"], (" <small>คานเชื่อม → %s</small>" % f["strap"]["to"]) if f.get("strap") else (" <small>รับคานเชื่อม (−%s)</small>" % n0(f["strap_in"][0])) if f.get("strap_in") else ""))
P("<tr><th colspan=3>รวม</th><th>%s</th><th>%s</th><th>%s</th><th>%s</th><th colspan=4></th></tr></table>" % (
    n0(sum(f["PD"] for f in FOOT)), n0(sum(f["PL"] for f in FOOT)), n0(sum(f["Ps"] for f in FOOT)), n0(sum(f["Pu"] for f in FOOT))))
_pf = [f for f in FOOT if f["kind"] == "pile"]; _sf = [f for f in FOOT if f["kind"] == "spread"]
P("<div class='calc'>" + ("ฐานรากเสาเข็ม: %s ; ผังเข็มมาตรฐาน F1–F8 (1–8 ต้น): ระยะห่างเข็ม s = 3D, ระยะจากศูนย์กลางเข็มถึงขอบฐาน = 1.5D ; ฐาน 3 ต้นรูปสามเหลี่ยมตัดมุม, 7 ต้นรูปหกเหลี่ยม ; P/เข็ม = (P service + น้ำหนักฐาน + ดินบนฐาน)/n ≤ min(Pa, Pst) โดย Pa = น้ำหนักปลอดภัยจากดิน/ผลทดสอบ และ Pst = กำลังของหน้าตัดเข็ม ; แรงลงเข็มสูงสุด %s กก. (%.0f%% ของ Pa)\n" % (
    " ; ".join(sorted(set("%s ยาว %g ม. Pa %s กก./ต้น (Pst %s)" % (PILE_CAT[f["pile"]]["label"], f["pL"], n0(f["Pa"]), n0(f["Pst"])) for f in _pf))), n0(max(f["Ppile"] for f in _pf)), 100 * max(f["Ppile"] / f["Pa"] for f in _pf)) if _pf else "") +
  ("ฐานแผ่: q,a = %s กก./ตร.ม. ; q,net = q,a − γc·t − γs·%.2f ; q = P service/(B·L) ≤ q,net\n" % (n0(qa), DTOP) if _sf else "") +
  ("ความยาวเข็มให้กำหนดตามผลเจาะสำรวจดิน/ทดสอบเข็ม" if _pf else "ค่า q,a ควรยืนยันด้วยผลเจาะสำรวจดินหรือทดสอบแรงแบกทาน") + "</div>")
P("<table><tr><th>ชนิด</th><th>รูปแบบ</th><th>B×L (ม.)</th><th>หนา (ม.)</th><th>เหล็กเสริม</th><th>จำนวนฐาน</th><th>เสา</th></tr>")
for ft in FTYPES:
    fl = [f for f in FOOT if f["type"] == ft]; f = fl[0]
    P("<tr><td><b>%s</b></td><td>%s</td><td>%.2f x %.2f</td><td>%.2f</td><td>X %d-DB%d @%.3f ; Y %d-DB%d @%.3f</td><td>%d</td><td>%s</td></tr>" % (
        ft, ("เข็ม %s x %d ต้น ยาว %g ม." % (f["pile"], f["npile"], f["pL"])) if f["kind"] == "pile" else "ฐานแผ่บนดิน", f["B"], f["L"], f["t"], f["n"], f["db"], f["s"] / 100, f["ny"], f["db"], f["sy"] / 100, len(fl), ", ".join(x["id"] for x in fl)))
P("</table>")
endp()
page()
P("<h2>8.1 แปลนฐานราก</h2>")
P(img("ftg_plan.png", "92%"))
P("<div class='calc'>ตำแหน่งฐานรากตามแนวเสา (ฐานที่มีคานเชื่อมเลื่อนศูนย์ฐานเข้าหาเสาต้นใน) ; ป้ายกำกับ = ชนิดฐานราก , ชนิดตอม่อ ; รายละเอียดเหล็กเสริมแต่ละชนิดอยู่ในหัวข้อ 9</div>")
endp()

# ---------------------------------------------------------------- 9 FOOTING DESIGN
for k_, ft in enumerate(FTYPES):
    f = max([x for x in FOOT if x["type"] == ft], key=lambda x: x["Pu"])
    c = [x for x in COLUMNS if x["id"] == f["id"]][0]; bc = c["psec"]["b"] / 100; hc = c["psec"]["h"] / 100
    B, L, t = f["B"], f["L"], f["t"]
    page()
    if k_ == 0: P("<h1>9. รายการคำนวณฐานราก</h1>")
    P("<h2>ฐานราก %s – %s %.2f x %.2f x %.2f ม. (ฐานวิกฤต: เสา %s)</h2>" % (ft, ("เข็ม %d ต้น" % f["npile"]) if f["kind"] == "pile" else "ฐานแผ่", B, L, t, f["id"]))
    okt = lambda v: "<span class='ok'>OK</span>" if v else "<span class='ng'>NG</span>"
    _fp = max([x for x in FOOT if x["type"] == ft], key=lambda x: x.get("Ppile", x.get("q_act", 0)))       # largest pile load / soil pressure of the type
    if _fp["id"] != f["id"]:
        P("<p class='note'>กำลังของฐาน (เฉือนทะลุ เฉือนทางเดียว ดัด) ตรวจที่เสา %s (Pu มากสุด) ; แรงต่อเข็ม/แรงดันดินมากสุดของ Type นี้อยู่ที่เสา %s: %s กก. ≤ %s กก. %s</p>" % (
            f["id"], _fp["id"], n0(_fp.get("Ppile", _fp.get("q_act", 0))), n0(min(_fp.get("Pa", 1e12), _fp.get("Pst", 1e12)) if _fp["kind"] == "pile" else _fp.get("qnet", 0)),
            okt(_fp.get("Ppile", 0) <= min(_fp.get("Pa", 1e12), _fp.get("Pst", 1e12)) if _fp["kind"] == "pile" else _fp["q_act"] <= _fp["qnet"])))
    if f["kind"] == "pile" and f["npile"] == 1:
        _bq = (f.get("det") or {}).get("basket") or {}; _lq = (f.get("det") or {}).get("loop") or {}
        _bkA = min(_bq.get("nUx", 0), _bq.get("nUy", 0)) * BAR_A[_bq.get("db", 12)] if _bq else f["n"] * BAR_A[f["db"]]
        _bkT = "เหล็กตะกร้อครอบหัวเข็ม" if _bq else ("เหล็กวงปิดสองทาง %d-DB%d# + DB12 รัดรอบ" % (_lq["nx"], _lq["db"]) if _lq else "ตะแกรง %d-DB%d ทั้งสองทาง" % (f["n"], f["db"]))
        P("<div class='calc'>P service = %s กก. ; Pu = %s กก. ; น้ำหนักฐานราก + ดินบนฐาน = %s กก.\n"
          "[กำลังเสาเข็ม] P/เข็ม = (%s + %s)/1 = %s กก. ≤ Pa = %s กก.  %s\n"
          "หนา t = %.2f ม. ; เข็มฝังในฐาน %.1f ซม. → d = %.0f − %.1f − %.1f − %.1f = %.1f ซม.\n"
          "[เฉือนทะลุ] เข็ม %.2f ม. อยู่ใต้เสาภายในเส้นรอบรูปวิกฤต → แรงจากเข็มไม่ข้ามหน้าตัดวิกฤต Vu ≈ 0 ≤ φVc = %s กก.  <span class='ok'>OK</span>\n"
          "[เฉือนแบบคาน/ดัด] เสาและเข็มอยู่แนวศูนย์เดียวกัน ถ่ายแรงตรง → Mu ≈ 0 ใช้เหล็กขั้นต่ำ\n"
          "   ใช้%s (รายละเอียดด้านล่าง) ; As,min = 0.0018·B·t = %.2f ตร.ซม./ทิศ ≤ ที่ใช้ %.2f ตร.ซม./ทิศ  %s</div>" % (
              n0(f["Ps"]), n0(f["Pu"]), n0(f["Wcap"]), n0(f["Ps"]), n0(f["Wcap"]), n0(f["Ppile"]), n0(f["Pa"]), okt(f["Ppile"] <= min(f["Pa"], f["Pst"])),
              t, f["emb"], t * 100, MAT["cover_ftg"], f["db"] / 10, f["emb"], f["d"], f["pD"], n0(f["phiVcp"]), _bkT, f["Asmin"], _bkA, okt(_bkA >= f["Asmin"] - 1e-6)))
    elif f["kind"] == "pile":
        P("<div class='calc'>P service = %s กก. ; Pu = %s กก. ; น้ำหนักฐานราก + ดินบนฐาน = %s กก. ; เข็ม %d ต้น ระยะ s = %.2f ม. ระยะขอบ %.2f ม.\n"
          "พิกัดเข็มจากศูนย์เสา (ม.): %s\n"
          "[กำลังเสาเข็ม] P/เข็ม = (%s + %s)/%d = %s กก. ≤ Pa = %s กก.  %s\n"
          "แรงประลัยต่อเข็ม Ru = (Pu + %g·Wcap)/n + Mux·x,max/Σx² + Muy·y,max/Σy² = %s กก. ; d = %.0f − %.1f − %.1f − %.1f (ฝังเข็ม) = %.1f ซม.\n"
          "[เฉือนทะลุรอบเสา] bo = 2[(%.0f + d) + (%.0f + d)] = %.1f ซม. ; Vu = ΣRu ของเข็มนอกเส้นวิกฤต = %s ≤ φVc = %.2f·%.3f√f'c·bo·d = %s กก.  %s\n"
          "[เฉือนแบบคาน] ทิศ X: Vu = %s ≤ φVc = %s กก. %s ; ทิศ Y: Vu = %s ≤ φVc = %s กก. %s\n"
          "[ดัด] ที่ผิวเสา Mu,x = ΣRu(xi − b/2) = %s กก.-ม. → As = %.2f ตร.ซม. ใช้ %d-DB%d @%.3f ; Mu,y = %s กก.-ม. → As = %.2f ใช้ %d-DB%d @%.3f (As,min = 0.0018bt)</div>" % (
              n0(f["Ps"]), n0(f["Pu"]), n0(f["Wcap"]), f["npile"], f["ps"], f["pe"], " ; ".join("(%.2f, %.2f)" % p_ for p_ in f["piles"]),
              n0(f["Ps"]), n0(f["Wcap"]), f["npile"], n0(f["Ppile"]), n0(f["Pa"]), okt(f["Ppile"] <= min(f["Pa"], f["Pst"])),
              KD, n0(f["Ru"]), t * 100, MAT["cover_ftg"], f["db"] / 10, f["emb"], f["d"],
              bc * 100, hc * 100, f["bo"], n0(f["Vp"]), PHI_V, f["phiVcp"] / max(PHI_V * math.sqrt(fc) * f["bo"] * f["d"], 1e-9), n0(f["phiVcp"]), okt(f["Vp"] <= f["phiVcp"]),
              n0(f["V1x"]), n0(f["phV1x"]), okt(f["V1x"] <= f["phV1x"]), n0(f["V1y"]), n0(f["phV1y"]), okt(f["V1y"] <= f["phV1y"]),
              n0(f["Mux"]), f["Asx"], f["n"], f["db"], f["s"] / 100, n0(f["Muy"]), f["Asy"], f["ny"], f["db"], f["sy"] / 100))
    else:
        P("<div class='calc'>P service = %s กก. ; Pu = %s กก. ; q,net = %s กก./ตร.ม.\n"
          "[แรงแบกทาน] q = %s/(%.2f×%.2f) = %s ≤ q,net = %s กก./ตร.ม.  %s\n"
          "qu = Pu/(B·L) = %s กก./ตร.ม. ; d = %.0f − %.1f − %.1f = %.1f ซม.\n"
          "[เฉือนทะลุ] bo = %.1f ซม. ; Vu = %s ≤ φVc = %s กก.  %s\n"
          "[เฉือนแบบคาน] ทิศ X: %s ≤ %s %s ; ทิศ Y: %s ≤ %s %s\n"
          "[ดัด] Mu,x = %s กก.-ม. → As = %.2f ใช้ %d-DB%d @%.3f ; Mu,y = %s กก.-ม. → As = %.2f ใช้ %d-DB%d @%.3f</div>" % (
              n0(f["Ps"]), n0(f["Pu"]), n0(f["qnet"]), n0(f["Ps"]), B, L, n0(f["q_act"]), n0(f["qnet"]), okt(f["q_act"] <= f["qnet"]),
              n0(f["qu"]), t * 100, MAT["cover_ftg"], f["db"] / 10, f["d"], f["bo"], n0(f["Vp"]), n0(f["phiVcp"]), okt(f["Vp"] <= f["phiVcp"]),
              n0(f["V1x"]), n0(f["phV1x"]), okt(f["V1x"] <= f["phV1x"]), n0(f["V1y"]), n0(f["phV1y"]), okt(f["V1y"] <= f["phV1y"]),
              n0(f["Mux"]), f["Asx"], f["n"], f["db"], f["s"] / 100, n0(f["Muy"]), f["Asy"], f["ny"], f["db"], f["sy"] / 100))
    dt_ = f.get("det") or {}
    if dt_ and dt_.get("loop"):
        _lp, _rg = dt_["loop"], dt_.get("ring")
        P("<div class='calc'><b>[ฐานเข็มเดี่ยว: เหล็กวงปิดสองทาง (#) + DB12 รัดรอบ — แบบมาตรฐาน]</b>\n"
          "[เหล็กวงปิด] DB%d# แนว X %d วง ยาว %.2f ม. + แนว Y %d วง ยาว %.2f ม. (วงสี่เหลี่ยมปิด ล่าง-ข้าง-บน สูง %.1f ซม. จากระดับเหล็กเหนือหัวเข็มถึงระยะหุ้มบน ทาบปิด 2×12db)\n"
          "   จำนวนต่อทิศจาก As ≥ 0.0018·B·t และระยะเรียง ≤ min(3t, 45 ซม.)\n"
          "%s"
          "[เหล็กเดือยตอม่อ] %d-DB%d As = %.2f ≥ 0.005·Ag = %.2f ตร.ซม. %s ; ldc = %.1f → %.1f ซม. ≤ %.1f ซม. %s ; ลงถึงระดับเหล็กล่างเหนือหัวเข็ม งอฉากออก ; ปลอกตอม่อต่อเนื่องลงในฐาน\n"
          "[ความลึก] d = %.1f ≥ 30 ซม. (ACI 13.4.2.1) %s ; หัวเข็มฝังในฐาน %.1f ซม. ; ศูนย์เข็มถึงขอบฐาน %.1f ≥ D = %.0f ซม. %s</div>" % (
              _lp["db"], _lp["nx"], _lp["Lx"], _lp["ny"], _lp["Ly"], _lp["h"],
              ("[เหล็กรัดรอบ] %d รอบ %s ยาวรอบละ %.2f ม. วางที่ระดับล่างรอบหัวเข็ม (ต่อทาบ 40db)\n" % (_rg["n"], ("RB%d" if _rg["db"] == 9 else "DB%d") % _rg["db"], _rg["L"])) if _rg else "",
              dt_["dw_n"], dt_["dw_db"], dt_["dw_As"], dt_["dw_Asmin"], okt(dt_["dw_ok"]), dt_["ldc0"], dt_["ldc"], dt_["ldc_av"], okt(dt_["ldc_ok"]),
              f["d"], okt(dt_["dmin_ok"]), f.get("emb", 7.5), dt_["emin"], dt_["Dp"], okt(dt_["e_ok"])))
    elif dt_ and dt_.get("basket"):
        _bk = dt_["basket"]
        P("<div class='calc'><b>[ฐานเข็มเดี่ยว: เหล็กตะกร้อครอบหัวเสาเข็ม (ตะกร้อคว่ำ) — แบบมาตรฐานที่นิยมใช้]</b>\n"
          "เข็มต้นเดียวอยู่ใต้ตอม่อโดยตรง น้ำหนักถ่ายลงเข็มตรง ๆ (ไม่มีแรงดัดจากการกระจายลงหลายต้น) เหล็กจึงทำหน้าที่โอบรัด/กันแตกรอบหัวเข็มและยึดตำแหน่ง\n"
          "[เหล็กยืนตะกร้อ] รูปตัว U คว่ำ 2 ชุดตั้งฉากกัน พาดผิวบนแล้วลงด้านข้างถึงระดับระยะหุ้มล่าง งอฉากเข้าใน 12db = %.1f ซม. ; จำนวนต่อทิศเท่าตะแกรงที่แทน (As ≥ 0.0018bt) → %d ขา (%d ขา/ด้านแนว Y) "
          "= DB%d รูป U แนว X %d เส้น ยาว %.2f ม. + แนว Y %d เส้น ยาว %.2f ม.\n"
          "[ปลอกตะกร้อ] 2 ชุด (ปลอกรอบนอก + ปลอกข้าวหลามตัดผ่านขากลางด้าน) RB%d @%.2f ม. = %d ชั้น ; ยาว %.2f + %.2f ม./ชั้น\n"
          "[เหล็กเดือยตอม่อ] %d-DB%d As = %.2f ≥ 0.005·Ag = %.2f ตร.ซม. %s ; ldc = %.1f → %.1f ซม. ≤ %.1f ซม. %s ; เหล็กเดือยลงถึงระดับเหล็กตะกร้อด้านล่าง งอฉาก 0.30 ม.\n"
          "[ความลึก] d = %.1f ≥ 30 ซม. (ACI 13.4.2.1) %s ; หัวเข็มฝังในฐาน %.1f ซม. ; ตะกร้อวางบนลูกปูน ให้ศูนย์กลางตะกร้อ หัวเข็ม และตอม่อตรงกัน</div>" % (
              _bk["hook"], _bk["nlegs"], _bk["mx"], _bk["db"], _bk["nUx"], _bk["LUx"], _bk["nUy"], _bk["LUy"], _bk["td"], _bk["ts"], _bk["nt"], _bk["Lt1"], _bk["Lt2"],
              dt_["dw_n"], dt_["dw_db"], dt_["dw_As"], dt_["dw_Asmin"], okt(dt_["dw_ok"]), dt_["ldc0"], dt_["ldc"], dt_["ldc_av"], okt(dt_["ldc_ok"]),
              f["d"], okt(dt_["dmin_ok"]), f.get("emb", 7.5)))
    elif dt_:
        _tp, _rg = dt_.get("top"), dt_.get("ring")
        P("<div class='calc'><b>[รายละเอียดการเสริมเหล็กตามมาตรฐาน ACI 318-19 / วสท. 011008]</b>\n"
          "[ตะแกรงล่าง] %s ; ระยะเรียง ≤ min(3t, 45 ซม.) = %.0f ซม. ; ปลายเหล็กงอฉากขึ้นยาว H − 15 ซม. (≥ 12db) = %.1f ซม. ทุกเส้น\n"
          "[ระยะฝังปลายงอ] ldh = max(0.075·fy/√fc'·db × As,req/As,prov, 8db, 15) : แนว X %.1f ≤ %.1f ซม. %s ; แนว Y %.1f ≤ %.1f ซม. %s (ระยะจากผิวตอม่อถึงปลายเหล็ก)\n"
          "[เหล็กเดือยตอม่อ] %d-DB%d As = %.2f ≥ 0.005·Ag = %.2f ตร.ซม. และ ≥ 4 เส้น %s ; ldc = max(0.075·fy/√fc', 0.0043·fy)·db = %.1f × As,req/As,prov → %.1f ซม. (≥ 20) ≤ ความลึกที่มี %.1f ซม. %s ; งอฉาก 0.30 ม. วางบนตะแกรง\n"
          "%s%s%s</div>" % (
              ("ด้านยาว/สั้นต่างกัน: เหล็กด้านสั้น × 2β/(β+1) = %.2f แล้วเรียงเท่ากันทั้งความกว้าง" % (2 * (max(B, L) / min(B, L)) / (max(B, L) / min(B, L) + 1))) if abs(B - L) > 1e-3 else "ฐานจัตุรัส: เรียงเท่ากันทั้งสองทิศ",
              min(3 * t * 100, 45), dt_["hook"], dt_["ldhx"], dt_["lax"], okt(dt_["lax"] >= dt_["ldhx"] - 1e-6), dt_["ldhy"], dt_["lay"], okt(dt_["lay"] >= dt_["ldhy"] - 1e-6),
              dt_["dw_n"], dt_["dw_db"], dt_["dw_As"], dt_["dw_Asmin"], okt(dt_["dw_ok"]), dt_["ldc0"], dt_["ldc"], dt_["ldc_av"], okt(dt_["ldc_ok"]),
              ("[ฐานเข็ม] ความลึกเหนือเหล็กล่าง d = %.1f ≥ 30 ซม. (ACI 13.4.2.1) %s ; ระยะเข็มน้อยสุด %.1f ≥ 3D = %.0f ซม. %s ; ศูนย์เข็มถึงขอบ %.1f ≥ D = %.0f ซม. %s ; เดือยงอฉากเหนือหัวเข็ม ปลอกตอม่อต่อลงในฐาน\n" % (
                  f["d"], okt(dt_["dmin_ok"]), dt_["smin"], 3 * dt_["Dp"], okt(dt_["s_ok"]), dt_["emin"], dt_["Dp"], okt(dt_["e_ok"]))) if f["kind"] == "pile" else "",
              ("[ตะแกรงบน] %s: As ≥ 0.0009·b·t (ครึ่งหนึ่งของเหล็กกันร้าว) ระยะ ≤ 30 ซม. → X %d-DB%d @%.3f ; Y %d-DB%d @%.3f\n" % (_tp["why"], _tp["nx"], _tp["db"], _tp["sx"] / 100, _tp["ny"], _tp["db"], _tp["sy"] / 100)) if _tp else
              ("[ตะแกรงบน] ไม่ใช้ — ฐานเข็มรับแรงอัด ใช้ DB12 รัดรอบด้านบนตามแบบมาตรฐาน\n" if f["kind"] == "pile" else "[ตะแกรงบน] ไม่ต้องใช้ (แรงดันดินเป็นบวกทั้งฐาน q,min = %s กก./ตร.ม.)\n" % n0(dt_["qmin"])),
              ("[เหล็กรัดรอบ] %d รอบ %s ยาวรอบละ %.2f ม. (ต่อทาบ 40db) เริ่มที่ระดับบน ระยะ ≤ 30 ซม. ตามความสูงด้านข้าง" % (_rg["n"], ("RB%d" if _rg["db"] == 9 else "DB%d") % _rg["db"], _rg["L"])) if _rg else ""))
    if f.get("strap"):
        P("<p class='note'><b>ฐานขอบของฐานคานเชื่อม</b> (เสา %s ริมแนวเขต → เสา %s): ฐานเยื้องศูนย์ e = %.2f ม. ออกจากเสา ออกแบบด้วยแรง R1 = %s กก. (ใช้งาน) / %s กก. (ประลัย) แทน P service — รายการคำนวณคานเชื่อมอยู่ในหัวข้อ 9A</p>" % (
            f["id"], f["strap"]["to"], f["strap"]["e"], n0(f["strap"]["R1s"]), n0(f["strap"]["R1u"])))
    elif any(x.get("strap_in") for x in FOOT if x["type"] == ft):
        P("<p class='note'>ฐานชนิดนี้มีฐานที่รับคานเชื่อม (%s): ใช้น้ำหนักที่ลดลงแล้ว P − ΔR (ΔR = R1 − P1 จากฐานขอบ) — ดูหัวข้อ 9A</p>" % ", ".join(x["id"] for x in FOOT if x["type"] == ft and x.get("strap_in")))
    P("<p class='note'>รองพื้นด้วยทรายหยาบบดอัดหนา 5 ซม. และคอนกรีตหยาบหนา 5 ซม. ; %s เหล็กยืนตอม่องอฉาก 0.30 ม. วางบน%s ; ระยะหุ้มคอนกรีต %.0f ซม. ; หลังฐานรากอยู่ที่ระดับ %.2f ม.</p>" % (
        "ตัดหัวเข็มให้ได้ระดับ ฝังเข็มในฐานราก 7.5 ซม. ;" if f["kind"] == "pile" else "", "เหล็กตะกร้อด้านล่าง" if (f.get("det") or {}).get("basket") else ("เหล็กวงปิดด้านล่าง" if (f.get("det") or {}).get("loop") else "ตะแกรงเหล็กฐานราก"), MAT["cover_ftg"], GEO["ftg_base"] + GEO["ftg_t"]))
    P(img("ftg_%s.png" % ft, "96%", maxh="150mm"))
    endp()

# ---------------------------------------------------------------- 9L FOOTINGS UNDER LATERAL LOADS (wind / seismic / roof uplift)
_FL = [f for f in FOOT if f.get("lat")]
if _FL:
    LAT_B(); page(); P("<h2>9L. ตรวจฐานรากรับแรงด้านข้าง (ลม แผ่นดินไหว และแรงยกหลังคา)</h2>")
    _src = [x for x, on in (("แรงลม มยผ. 1311-50", WINDR.get("on")), ("แผ่นดินไหว มยผ. 1301/1302-61%s" % (" (×%.1f ตามข้อ 2.3.1.2)" % E_FAC if E_FAC != 1 else ""), SEISR.get("on")),
                                ("แรงยกหลังคาเหล็ก p = %.1f กก./ตร.ม. (รูป ข.1) ตามพื้นที่หลังคาที่เสารับ" % ROOF_UPC["p"] if ROOF_UPC else "", bool(ROOF_UPC))) if on]
    P("<div class='calc'>แรงที่ฐาน: แรงปฏิกิริยาจากโครงข้อแข็ง 3 มิติ ภายใต้แรงด้านข้างแต่ละทิศ (±X, ±Y) — %s ; แรงในแนวดิ่งจากน้ำหนักบรรทุกตามวิธีคานต่อเนื่อง\n"
      "การรวมน้ำหนักแบบหน่วยแรงใช้งาน (สำหรับดินและเสาเข็ม, ASCE 7-16 ข้อ 2.4.1): D + 0.75L + 0.75W ; 0.6D + W (+ แรงยก) ; D + 0.75L + 0.525E ; 0.6D + 0.7E (E ระดับกำลัง × 0.7)\n"
      "โมเมนต์ที่ใต้ฐาน M = M,หัวฐาน + V·t ; N = P + αD·(น้ำหนักฐาน + ดินถม) โดย αD = 0.6 ในกรณี 0.6D และ 1.0 ในกรณีอื่น ; q,max = N/A(1 + 6e/B) หรือ 2N/(3L(B/2 − e)) เมื่อ e > B/6 ≤ qa = %s กก./ตร.ม. ; "
      "FS พลิกคว่ำ = N·B/2 / M ≥ 1.5 ; FS เลื่อนไถล = μN / V ≥ 1.5 (μ = %.2f)\n"
      "ฐานเข็ม: P/เข็ม = N/n ± M·x/Σx² ≤ Pa และ ≥ −Ta (Ta = %s กก./ต้น%s) ; แรงด้านข้าง V/n ≤ Ha = %s กก./ต้น ; ฐานเข็มต้นเดียว: โมเมนต์ถ่ายเข้าคานคอดิน (เช่นเดียวกับกรณีน้ำหนักแนวดิ่ง)\n"
      "ฐานที่ไม่ผ่านและผู้ออกแบบไม่ได้กำหนดขนาดเอง ขยายฐาน/เพิ่มจำนวนเข็มให้อัตโนมัติ ; μ, Ha, Ta เป็นค่าตั้งต้นที่ต้องยืนยันจากผลเจาะสำรวจดิน/ทดสอบเข็ม</div>" % (
        " + ".join(_src), n0(qa), LOAD["mu"], n0(LOAD["pile_Ta"]), " — ไม่ให้เข็มรับแรงดึง" if LOAD["pile_Ta"] <= 0 else "", n0(LOAD["pile_Ha"])))
    P("<table><tr><th>ฐาน</th><th>ชนิด</th><th>กรณีวิกฤต (แรงอัด)</th><th>q,max / P,เข็ม สูงสุด</th><th>กรณีวิกฤต (แรงยก/พลิก)</th><th>P,เข็ม ต่ำสุด / FS พลิก–เลื่อน</th><th>V ต่อต้น / V รวม (กก.)</th><th>ผล</th></tr>")
    for f in _FL:
        L_ = f["lat"]; pile = f["kind"] == "pile"
        gv = max(L_, key=lambda r: r["pmax"] if pile else r["q"]); lo = min(L_, key=lambda r: r["pmin"] if pile else min(r["FSo"], r["FSs"]))
        P("<tr><td>%s</td><td>%s</td><td class='l'><small>%s</small></td><td>%s</td><td class='l'><small>%s</small></td><td>%s</td><td>%s</td><td>%s%s</td></tr>" % (
            f["id"], ("เข็ม %d ต้น" % f["npile"]) if pile else "ฐานแผ่ %.2f×%.2f" % (f["B"], f["L"]), gv["n"],
            ("%s ≤ %s" % (n0(gv["pmax"]), n0(min(f["Pa"], f.get("Pst", f["Pa"]))))) if pile else ("%s ≤ %s" % (n0(gv["q"]), n0(qa))), lo["n"],
            n0(lo["pmin"]) if pile else "%.2f / %.2f" % (lo["FSo"], lo["FSs"]), n0(max(r["H"] for r in L_)), okc(f.get("lat_ok", True)),
            "" if f.get("lat_ok", True) else "<br><small>%s</small>" % next(r["why"] + " [" + r["n"] + "]" for r in L_ if not r["ok"])))
    P("</table>"); endp(); LAT_E()

# ---------------------------------------------------------------- 9W MASONRY WALLS UNDER WIND (tie columns / lintels)
if WALLW.get("on") and WALLW.get("walls"):
    W_ = WALLW; LAT_B(); page(); P("<h2>9W. ผนังก่ออิฐรับแรงลมตั้งฉากผนัง — เสาเอ็นและทับหลัง</h2>")
    P("<div class='calc'>แรงลมบนผนังภายนอก (มยผ. 1311-50 รูป ข.2 ชิ้นส่วนย่อย): p = Iw·q·Ce·CpCg,สุทธิ = %.2f × %.1f × %.2f × CpCg ; V = %.1f ม./วินาที%s\n"
      "CpCg,สุทธิ = max(|CpCg ลบ| + 0.6, CpCg บวก + 0.9) (CpiCgi −0.9 ถึง +0.6) ; โซน e = ช่องผนังที่อยู่ภายใน z = %.2f ม. จากมุมอาคาร, โซน w = ส่วนอื่น ; A = ช่วง × max(กว้าง, ช่วง/3)\n"
      "แผงผนังรองรับ 4 ด้าน (คานคอดิน/ทับหลัง/คานหลังคา และเสา/เสาเอ็น) — แบ่งแรงแบบแถบ: แนวดิ่ง αv = s⁴/(h⁴ + s⁴), แนวราบ 1 − αv ; M = α·p·L²/8 ต่อเมตร ; f = 6M/t²\n"
      "หน่วยแรงดึงจากการดัดที่ยอมให้ของผนังอิฐไม่เสริมเหล็ก (TMS 402-16 ตาราง 8.2.4.2 อิฐตัน ปูนก่อ type N): ตั้งฉากแนวรอยต่อนอน %.1f ksc (ช่วงแนวดิ่ง), ขนานแนวรอยต่อ %.1f ksc (ช่วงแนวราบ) ; "
      "t = ความหนาผนังรวมปูนฉาบ ; ระยะเสาเอ็น/ทับหลังไม่เกิน %.2f ม. ตามแนวปฏิบัติ ; ผนังภายในใช้ระยะตามแนวปฏิบัติ\n"
      "%s ; ปริมาณอยู่ใน BOQ หมวด 6 (ปิดได้)</div>" % (
        W_["Iw"], W_["q"], W_["Ce"], W_["V"], "" if W_["wind_on"] else " (ตรวจเสมอ แม้ไม่ได้เปิดคิดแรงลมด้านข้าง)", W_["z"], W_["ftn"], W_["ftp"], W_["smax"], ("ช่องเปิด %d ช่อง (ตารางด้านล่าง) ; ช่องที่ไม่ได้ใส่ในโมเดลต้องเพิ่มเสาเอ็นข้างวงกบและทับหลังตามแบบสถาปัตย์" % len(W_["openings"]) if W_.get("openings") else "หมายเหตุ: ยังไม่ได้ใส่ช่องเปิดประตู-หน้าต่าง (หน้าโมเดล › กลุ่มผนัง › ช่องเปิด) — ต้องเพิ่มเสาเอ็นข้างวงกบและทับหลังตามแบบสถาปัตย์")))
    P("<table><tr><th>แนวผนัง</th><th>ช่วง (ม.)</th><th>หนา / สูง</th><th>ตำแหน่ง</th><th>เสาเอ็น</th><th>ทับหลัง</th><th>แผงวิกฤต: โซน / A / p</th><th>f แนวดิ่ง / แนวราบ (ksc)</th><th>ผล</th></tr>")
    for w_ in W_["walls"]:
        g = w_["gov"]
        P("<tr><td>%s</td><td>%.2f–%.2f</td><td>%.0f ซม. / %.2f ม.</td><td>%s</td><td>%d ต้น (ระยะ ≤ %.2f ม.)</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            w_["line"], w_["a"], w_["b"], w_["t"], w_["H"], "ภายนอก" if w_["ext"] else "ภายใน", w_["ntc"], w_["s"], ("%d แนว (แผงสูง %.2f ม.)" % (w_["nL"], w_["hp"])) if w_["nL"] else "-",
            ("%s / %.1f ตร.ม. / %.0f กก./ตร.ม." % (g["zone"], g["A"], g["p"])) if g else "-", ("%.2f / %.2f" % (g["fv"], g["fh"])) if g else "-", okc(w_["ok"])))
    P("</table>")
    if W_.get("openings"):
        P("<h3>ช่องเปิดประตู/หน้าต่าง: เสาเอ็นข้างวงกบ และทับหลัง</h3><div class='calc'>ขอบช่องเปิดเป็นที่รองรับของแผงผนัง (เสาเอ็นข้างวงกบ เว้นแต่ตรงกับเสา/ปลายผนัง) ; ช่วงช่องเปิดไม่ตรวจแผงเต็มความสูง\n"
          "ทับหลังยาว = กว้างช่อง + 2 × 0.15 ม. (ระยะวางบนผนัง) ; น้ำหนัก = ผนังเหนือช่องเปิดเต็มความสูง (ไม่คิดผลโค้ง arching — ปลอดภัยกว่า) + น้ำหนักตัวเอง ; "
          "Mu = %.1f·w·L²/8 ≤ φMn , Vu ≤ φVc ; หน้าตัด หนาเท่าผนัง × hl (0.10–0.30 ม.) เหล็ก 2-RB9 / 2-DB12 / 2-DB16 เลือกค่าแรกที่ผ่าน</div>" % KD)
        P("<table><tr><th>ช่อง</th><th>แนว / ตำแหน่ง (ม.)</th><th>ชนิด</th><th>กว้าง × สูง (ม.)</th><th>ขอบล่าง (ม.)</th><th>เสาเอ็นข้างวงกบ</th><th>ผนังเหนือช่อง (ม.)</th><th>ทับหลัง</th><th>Mu / φMn (กก.-ม.)</th><th>ผล</th></tr>")
        for o_ in W_["openings"]:
            ln_ = o_["lintel"]
            P("<tr><td>%s</td><td>%s %.2f–%.2f</td><td>%s</td><td>%.2f × %.2f</td><td>%.2f</td><td>%s</td><td>%.2f</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                o_["id"], o_["line"], o_["a"], o_["b"], "ประตู" if o_["kind"] == "door" else "หน้าต่าง", o_["w"], o_["h"], o_["sill"],
                ", ".join("%.2f" % x_ for x_ in o_["jamb"]) or "ตรงกับเสา", o_["H_above"],
                ("%.0f×%.0f ซม. %d-%s%d ยาว %.2f ม." % (o_["t"], ln_["hl"] * 100, ln_["nb"], "RB" if ln_["db"] == 9 else "DB", ln_["db"], ln_["L"])) if ln_ else "ใช้คานหลังคา",
                ("%s / %s" % (n0(ln_["Mu"]), n0(ln_["phiMn"]))) if ln_ else "-", okc(ln_["ok"]) if ln_ else okc(True)))
        P("</table>")
    if W_.get("open_skip"): P("<p class='note'>ช่องเปิดที่ไม่อยู่บนช่วงผนังของแนวคาน (ไม่ได้ออกแบบ): %s — ตรวจตำแหน่งในหน้าโมเดล › กลุ่มผนัง › ช่องเปิด</p>" % ", ".join(W_["open_skip"]))
    P("<p><b>รวม:</b> เสาเอ็น %.1f ม. ; ทับหลังตามแนวผนัง %.1f ม. ; ทับหลังเหนือช่องเปิด %.1f ม. (ค.ส.ล. หนาเท่าผนัง × 10 ซม. เสริม 2-RB9 ปลอก RB6 @0.20 ม. ตามแบบมาตรฐาน เว้นแต่ระบุในตาราง)</p>" % (W_["Ltc"], W_["Lln"], W_.get("Lop", 0.0)))
    endp(); LAT_E()

# ---------------------------------------------------------------- 9A STRAP FOOTINGS
for k_, S in enumerate(STRAPS):
    f1 = [x for x in FOOT if x["id"] == S["frm"]][0]; f2 = [x for x in FOOT if x["id"] == S["to"]][0]
    page()
    if k_ == 0: P("<h1>9A. รายการคำนวณฐานคานเชื่อม (Strap Footing)</h1>")
    okt = lambda v: "<span class='ok'>OK</span>" if v else "<span class='ng'>NG</span>"
    P("<h2>SB-%s : เสา %s (ริมแนวเขต) → เสา %s ; คาน %.0f×%.0f ซม. ; ฐานขอบ %s (%s)</h2>" % (S["frm"], S["frm"], S["to"], S["b"] * 100, S["h"] * 100, f1["type"], "ฐานแผ่" if S["kind"] == "spread" else "เข็ม %d ต้น" % f1["npile"]))
    P("<div class='calc'>[วิธีคำนวณ] คานเชื่อมแข็ง (rigid strap) ตามหลักการ ACI 318 / วสท. 011008 : ฐานขอบชิดแนวเขตจึงเยื้องศูนย์จากเสา คานเชื่อมรับโมเมนต์ P1·e แล้วถ่ายแรงไปฐานภายใน ; สมมติแรงดันดิน/แรงเข็มใต้ฐานขอบสม่ำเสมอที่ศูนย์ฐาน ; คานไม่วางบนดิน (ใต้คานเป็นวัสดุอ่อน/โฟม)\n"
      "เสา %s ห่างแนวเขต: ผิวเสาถึงแนวเขต %.2f ม. → ศูนย์เสาถึงแนวเขต = %.2f ม. ; ระยะศูนย์เสาถึงศูนย์เสา l = %.2f ม.%s\n"
      "น้ำหนักเสา P1 = %s กก. (ใช้งาน) ; P1u = %s กก. ; น้ำหนักคานเชื่อม W = b·h·γc·l = %s กก.\n"
      "[ขนาดฐานขอบ] %s ; ศูนย์ฐานเยื้องจากศูนย์เสา e = L1/2 − %.2f = %.2f ม.\n"
      "[แรงปฏิกิริยา] ΣM รอบฐานภายใน: R1 = (P1 + W/2)·l/(l − e) = (%s + %s)·%.2f/%.2f = %s กก. ; R1u = %s กก.\n"
      "   ฐานภายใน %s รับน้ำหนักลดลง ΔR = R1 − P1 = %s กก. (ใช้งาน), %s กก. (ประลัย) → ออกแบบด้วย P2 − ΔR (ไม่นับผลบวกเพื่อความปลอดภัยเมื่อ LL ไม่เต็ม)\n"
      "%s"
      "[คานเชื่อม — ดัด] จาก statics (รวมน้ำหนักคาน %gW): Mu,ลบ สูงสุด = %s กก.-ม. ที่ %.2f ม. จากแนวเขต ; Mu,บวก = %s กก.-ม.\n"
      "   d = %.0f − 4 − 0.9 − 1.25 = %.1f ซม. ; As,req = %.2f ตร.ซม. (≥ 14/fy·b·d) → <b>เหล็กบน %d-DB%d</b> ยาวตลอดจากฐานขอบถึงเลยเสา %s 0.30 ม. ; ρ = %.4f ≤ 0.5ρb = %.4f %s\n"
      "   เหล็กล่าง %d-DB%d ตลอด (≥ 2-DB16, รับโมเมนต์บวก/กันร้าว)\n"
      "[คานเชื่อม — เฉือน] Vu ที่ระยะ d จากผิวเสา = %s กก. ; φVc = %.2f·0.53√fc'·b·d = %s กก. ; Vs,max = 2.1√fc'·b·d = %s กก. %s\n"
      "   ปลอก RB9 2 ขา: s,req = %s ; s ≤ min(Av·fy/(3.5b), d/2, 30 ซม.) → <b>ใช้ RB9 @%.3f ม.</b>\n"
      "[การยึดเหนี่ยว] เหล็กบนต้องพัฒนาแรงก่อนจุดโมเมนต์สูงสุด: ระยะจากปลายเหล็ก (งอฉาก 12db) ถึงจุด Mu,max = %.1f ≥ ldh = %.1f ซม. %s ; แนวคานเยื้อง %.2f ≤ 0.30 ม. %s</div>" % (
        S["frm"], S["edge"], S["cdist"], S["l"], (" (แนวเสาเยื้องกัน %.2f ม.)" % S["skew"]) if S["skew"] > 1e-3 else "",
        n0(S["P1s"]), n0(S["P1u"]), n0(S["Ws"]),
        ("ฐานแผ่ L1 (ตามแนวคาน) = %.2f ม. × B1 = %.2f ม. (B1 ≤ 1.6L1) หนา %.2f ม. ; q = R1/(B1·L1) = %s ≤ q,net = %s กก./ตร.ม. %s" % (
            S["L1"], S["B1"], f1["t"], n0(f1["q_act"]), n0(f1["qnet"]), okt(f1["q_act"] <= f1["qnet"] + 1e-6))) if S["kind"] == "spread" else
        ("ฐานเข็ม %d ต้น (%s) %.2f×%.2f×%.2f ม. วางใต้แรง R1 ; P/เข็ม = %s ≤ Pa %s กก. %s" % (f1["npile"], f1["pile"], f1["B"], f1["L"], f1["t"], n0(f1["Ppile"]), n0(f1["Pa"]), okt(f1["Ppile"] <= min(f1["Pa"], f1["Pst"]) + 1e-6))),
        S["cdist"], S["e"],
        n0(S["P1s"]), n0(S["Ws"] / 2), S["l"], S["l"] - S["e"], n0(S["R1s"]), n0(S["R1u"]),
        S["to"], n0(S["dRs"]), n0(S["dRu"]),
        ("[ฐานขอบ — แผ่] qu = R1u/(B1·L1) = %s กก./ตร.ม. ; คานยื่น a = (B1 − b)/2 ; เฉือนแบบคาน Vu = %s ≤ φVc = %s %s ; เฉือนทะลุ 3 ด้าน (ชิดแนวเขต) Vu = %s ≤ φVc = %s %s ; Mu = %s กก.-ม. → As = %.2f ตร.ซม.\n" % (
            n0(S["qu1"]), n0(max(f1["V1x"], f1["V1y"])), n0(f1["phV1x"]), okt(max(f1["V1x"], f1["V1y"]) <= f1["phV1x"] + 1e-6), n0(f1["Vp"]), n0(f1["phiVcp"]), okt(f1["Vp"] <= f1["phiVcp"] + 1e-6), n0(f1["Mu"]), max(f1["Asx"], f1["Asy"]))) if S["kind"] == "spread" else
        "[ฐานขอบ — เข็ม] ออกแบบหนา เหล็ก และเฉือนด้วยวิธีเดียวกับฐานเข็มทั่วไป (หัวข้อ 9) โดยใช้แรง R1 ที่ศูนย์ฐาน\n",
        KD, n0(S["Mneg"]), S["x_m"], n0(S["Mpos"]),
        S["h"] * 100, S["d"], S["As_top"], S["n_top"], S["db_top"], S["to"], S["rho"], 0.5 * S["rho_b"], okt(S["rho"] <= 0.5 * S["rho_b"] + 1e-9),
        S["n_bot"], S["db_bot"],
        n0(S["Vu"]), PHI_V, n0(S["phVc"]), n0(S["Vs_max"]), okt(S["Vu"] <= S["phVc"] + PHI_V * S["Vs_max"]),
        ("%.1f ซม." % S["s_req"]) if S["s_req"] < 900 else "— (Vu ≤ φVc ใช้ปลอกขั้นต่ำ)", S["s_st"] / 100,
        S["l_anc"], S["ldh"], okt(S["l_anc"] >= S["ldh"] - 1e-6), S["skew"], okt(S["skew"] <= 0.30)))
    P(img("strap_%s.png" % S["frm"], "92%", maxh="108mm"))
    endp()

# ---------------------------------------------------------------- 9B SERVICEABILITY & DETAILING
okt = lambda v: "<span class='ok'>OK</span>" if v else "<span class='ng'>NG</span>"
page()
P("<h1>9B. ตรวจสอบสภาพใช้งานและรายละเอียดการเสริมเหล็ก</h1>")
P("<h2>9B.1 ความหนาขั้นต่ำและการแอ่นตัวของพื้น</h2>")
P("<div class='calc'>[ความหนาขั้นต่ำ] พื้นสองทางบนคาน (αfm > 2) ACI 318-19 ตาราง 8.3.1.2: h = ln(0.8 + fy/1400)/(36 + 9β) ≥ 9 ซม. (fy เป็น MPa, β = ช่วงยาว/ช่วงสั้น) ; พื้นทางเดียว ACI ตาราง 7.3.1.1: l/20, l/24, l/28 (ไม่ต่อเนื่อง / ต่อเนื่องหนึ่งด้าน / สองด้าน) × (0.4 + fy/700)\n"
  "[การแอ่นตัว] เมื่อหนาน้อยกว่าค่าต่ำสุด ต้องคำนวณ: แถบด้านสั้นกว้าง 1 ม. δ = 5S²/(48·Ec·Ie)·[Mm − 0.1(Ma + Mb)] ใช้โมเมนต์ใช้งานจากสัมประสิทธิ์วิธีที่ 2 ; Ie ตาม Branson (Ma = Mm)\n"
  "   ระยะยาว λΔ = 2.0 (5 ปีขึ้นไป, ไม่มีเหล็กอัด) : 2δD + δL ≤ S/240 ; δL ทันที ≤ S/360 (ACI ตาราง 24.2.2) — พื้นผ่านเมื่อหนาพอ หรือการแอ่นตัวผ่านทั้งสองเกณฑ์</div>")
_S1p = (SLAB_RES["S1"] or {}).get("panels") or []
if not _S1p: P("<p class='note'>ไม่มีพื้นหล่อในที่ S1 ในโมเดล (พื้นสำเร็จรูป PS ตรวจช่วงพาดตามน้ำหนักปลอดภัยของผู้ผลิต)</p>")
if _S1p: P("<table class='cs'><tr><th class='l'>แผ่น</th><th>S × L (ม.)</th><th>ชนิด</th><th>t (ซม.)</th><th>h,min (ซม.)</th><th>Ie (ซม.⁴)</th><th>δD / δL (มม.)</th><th>2δD+δL ≤ S/240</th><th>δL ≤ S/360</th><th></th></tr>" +
  "".join("<tr><td class='l'>%s</td><td>%.2f × %.2f</td><td>%s</td><td>%.0f</td><td>%.1f %s</td><td>%s</td><td>%.2f / %.2f</td><td>%.2f ≤ %.1f</td><td>%.2f ≤ %.1f</td><td>%s</td></tr>" % (
      p_["id"], p_["S"], p_["Lg"], "สองทาง" if p_["kind"] == "two-way" else "ทางเดียว", SLAB_RES["S1"]["t"], p_["serv"]["hmin"], "✓" if p_["serv"]["t_ok"] else "&gt;",
      n0(p_["serv"]["Ie"]), p_["serv"]["dD"], p_["serv"]["dL"], p_["serv"]["dLT"], p_["serv"]["limLT"], p_["serv"]["dL"], p_["serv"]["limL"], okt(p_["serv"]["ok"])) for p_ in _S1p) + "</table>")
_extra = []
if CSLABS: _extra.append("พื้นยื่น CS: หนา ≥ L/10·(0.4 + fy/7000) และการแอ่นตัวปลาย ≤ 2L/240 — " + ", ".join("%s %s" % (c_["id"], "OK" if (c_["t"] * 100 >= c_["tmin"] - 1e-6 and c_["defl"] <= c_["dlim"]) else "NG") for c_ in CSLABS))
if FLAT and FLAT.get("panels"): _extra.append("พื้นหลังคา Flat Slab: หนา %.3f ม. ≥ ACI 8.3.1.1 %.3f ม. %s" % (FLAT["t"], FLAT["tmin"], "OK" if FLAT["t_ok"] else "NG"))
if _extra: P("<p class='note'>" + " ; ".join(_extra) + "</p>")
P("<h2>9B.2 ระยะฝัง ระยะทาบ และการควบคุมรอยร้าวของเหล็กคาน</h2>")
P("<div class='calc'>[ระยะฝังตรง ld] ACI 318-19 25.4.2.3 (ระยะหุ้ม ≥ db, ช่องว่าง ≥ 2db มีปลอก): ld = fy·ψt/(6.70√f'c)·db (DB ≤ 19 มม.), fy·ψt/(5.43√f'c)·db (DB ≥ 20 มม.) ≥ 30 ซม. ; ψt = 1.3 เหล็กบนที่มีคอนกรีตใต้เหล็ก > 30 ซม.\n"
  "[ระยะทาบ] ทาบแบบ B = 1.3·ld : เหล็กบนทาบช่วงกลางคาน (L/3 กลาง) เหล็กล่างทาบเหนือที่รองรับหรือช่วง L/4 จากที่รองรับ ; ห้ามทาบในบริเวณโมเมนต์สูง\n"
  "[ปลายไม่ต่อเนื่อง] เหล็กบนงอฉากเข้าเสา/คานรองรับ ldh = 0.075·fy/√f'c·db × As,req/As,prov ≥ max(8db, 15 ซม.) ต้องไม่เกินความกว้างที่รองรับ − 4 ซม. ; โมเมนต์ปลายใช้ไม่น้อยกว่า ACI 6.5.2 (wu·ln²/16 ปลายต่อกับเสา, /24 ต่อกับคาน ≈ 14/16 หรือ 14/24 ของ M+)\n"
  "[เหล็กบนชั้น 2] ตัดที่ L/4 หรือ L/3 จากริม (ตามที่กำหนด): ต้องยื่นเลยจุดดัดกลับ ≥ max(d, 12db, ln/16) และยาว ≥ ld (ACI 9.7.3.8)\n"
  "[ควบคุมรอยร้าว] ACI 24.3.2: s ≤ 380(280/fs) − 2.5cc และ ≤ 300(280/fs) มม. ; fs = 2/3·fy, cc = ระยะหุ้มถึงผิวเหล็ก</div>")
_bs = [s_ for s_ in BEAM_SPANS if s_.get("det")]
def _hk(e): return "-" if not e else "%.0f/%.0f%s" % (e["need"], e["av"], "" if e["ok"] else " ✗")
P("<table class='cs' style='font-size:7.4pt'><tr><th class='l'>ช่วงคาน</th><th>b×h</th><th>บน / ล่าง</th><th>ld บน/ล่าง</th><th>ทาบ บน/ล่าง</th><th>ldh/มี ซ้าย</th><th>ldh/มี ขวา</th><th>ชั้น 2 L/4·L/3</th><th>s บน/ล่าง ≤ s,max</th><th></th></tr>" +
  "".join("<tr><td class='l'>%s-%d (%s)</td><td>%.0f×%.0f</td><td>%d-DB%d / %d-DB%d</td><td>%.0f / %.0f</td><td>%.0f / %.0f</td><td>%s</td><td>%s</td><td>%s</td><td>%.1f / %.1f ≤ %.1f</td><td>%s</td></tr>" % (
      s_["line"], s_["span_no"], s_.get("group", s_.get("orig", "")), s_["b"], s_["h"], s_["top"][0], s_["top"][1], s_["bot"][0], s_["bot"][1], s_["det"]["ld_t"], s_["det"]["ld_b"],
      s_["det"]["lap_t"], s_["det"]["lap_b"], _hk(s_["det"]["ends"][0]), _hk(s_["det"]["ends"][1]),
      ("%.0f ≥ %.0f" % (s_["det"]["cut"]["have"], s_["det"]["cut"]["need"])) if s_["det"]["cut"] else "-", s_["det"]["s_t"], s_["det"]["s_b"], s_["det"]["smax"], okt(s_["det"]["ok"])) for s_ in _bs) + "</table>")
_ng = [s_ for s_ in _bs if not s_["det"]["ok"]]
P("<p class='note'>หน่วย ซม. ; “-” = ปลายต่อเนื่อง/ปลายยื่นอิสระ หรือไม่มีเหล็กชั้น 2%s</p>" % (
    (" ; <b>ไม่ผ่าน %d ช่วง</b> (%s): ระยะงอฉากในเสา/คานรองรับไม่พอ — แก้โดยขยายเสา/ตอม่อในทิศของคาน (เช่น 25 ซม.), ใช้เหล็กเส้นเล็กลงแต่เพิ่มจำนวน (DB16 → DB12), หรือเพิ่มเหล็กให้ As,prov สูงขึ้นเพื่อลด ldh" % (
        len(_ng), ", ".join("%s-%d" % (s_["line"], s_["span_no"]) for s_ in _ng))) if _ng else " ; ผ่านทุกช่วง"))
LAT_B(True); P("<h2>9B.3 การเคลื่อนตัวด้านข้าง (การเซของหลังคา)</h2>")
_dr = [(nm_, R_["drift"]) for nm_, R_ in (("แรงลม (มยผ. 1311-50, แรงใช้งาน)", WINDR), ("แผ่นดินไหว (มยผ. 1301/1302-61)", SEISR)) if R_.get("on") and R_.get("drift")]
if _dr:
    P("<div class='calc'>[วิธีคำนวณ] หลังคาเป็นแผ่นไดอะแฟรมชั้นเดียว แรงเฉือนชั้นแบ่งให้เสาตามสติฟเนส (รวมผลบิดเมื่อไดอะแฟรมแข็ง) เหมือนการออกแบบเสา ; เสายึดแน่นสองปลายสูง H, Ie = 0.70Ig : δi = Vi·H³/(12·Ec·0.7Ii)\n"
      "[เกณฑ์] แรงลม: δ ≤ H/500 ; แผ่นดินไหว: Δ = Cd·δe/Ie ≤ 0.020H (อาคารประเภทความสำคัญปกติ ; 0.015H เมื่อ Ie ≥ 1.5)</div>")
    P("<table class='cs'><tr><th class='l'>กรณี</th><th>H (ม.)</th><th>Cd / Ie</th><th>ทิศ X (มม.) เสา</th><th>ทิศ Y (มม.) เสา</th><th>ค่ายอมให้ (มม.)</th><th></th></tr>" +
      "".join("<tr><td class='l'>%s</td><td>%.2f</td><td>%s</td><td>%.2f %s</td><td>%.2f %s</td><td>%.1f</td><td>%s</td></tr>" % (
          nm_, D_["H"], ("%.1f / %.2f" % (D_["Cd"], D_["Ie"])) if D_["kind"] == "E" else "-", D_["dx"], D_["cx"], D_["dy"], D_["cy"], D_["lim"], okt(D_["ok"])) for nm_, D_ in _dr) + "</table>")
    if SEISR.get("on") and SEISR.get("nstory", 1) > 1:
        P("<h3>การกระจายแรงตามความสูงและการเคลื่อนตัวรายชั้น (%d ชั้น)</h3><div class='calc'>[สูตร] Fx = Cvx·V ; Cvx = wx·hx^k / Σ wi·hi^k ; k = %.2f (Ta = %.3f วินาที) ; "
          "Vs = Σ Fx เหนือชั้น ; Δ = Cd·δe/Ie ต่อชั้น ; θ = Px·Δ·Ie/(Vx·hsx·Cd)\n[สมมติฐาน] ผังชั้น 2 ขึ้นไปเหมือนชั้น 1 (ชั้นทั่วไป) ; น้ำหนักพื้นแต่ละชั้น = แรงปฏิกิริยาคานชั้นนั้น + เสาครึ่งชั้นบน/ล่าง</div>" % (
              SEISR["nstory"], SEISR["kexp"], SEISR["Ta"]))
        P("<table class='cs'><tr><th>ระดับ</th><th>สูงจากคานคอดิน (ม.)</th><th>wx (กก.)</th><th>Fx (กก.)</th><th>ชั้น</th><th>Vs (กก.)</th><th>Δx / Δy (มม.)</th><th>ยอมให้</th><th>θx / θy</th><th></th></tr>" + "".join(
            "<tr><td>%s</td><td>%.2f</td><td>%s</td><td>%s</td><td>%d</td><td>%s</td><td>%s</td><td>%s</td><td>%.4f / %.4f</td><td>%s</td></tr>" % (
                "หลังคา" if s_["st"] == SEISR["nstory"] else "พื้นชั้น %d" % (s_["st"] + 1), s_["hx"], n0(s_["w"]), n0(s_["F"]), s_["st"], n0(s_["V"]),
                ("%.1f / %.1f" % (s_["drift"]["dx"], s_["drift"]["dy"])) if s_["drift"] else "-", ("%.1f" % s_["drift"]["lim"]) if s_["drift"] else "-",
                s_["theta"]["x"], s_["theta"]["y"], okt((s_["drift"] or {}).get("ok", True) and s_["pd_ok"])) for s_ in reversed(SEISR["stories"])) + "</table>")
    _PD = SEISR.get("pdelta") if SEISR.get("on") else None
    if _PD:
        P("<h3>ผลของ P-Δ (เสถียรภาพ)</h3><div class='calc'>[สูตร] θ = Px·Δ·Ie / (Vx·hsx·Cd) (ASCE 7-16 ข้อ 12.8.7 ตามที่ มยผ. 1301/1302-61 อ้างอิง) ; θ ≤ 0.10 → ไม่ต้องคิดผล P-Δ ; "
          "0.10 < θ ≤ θmax → ขยายการเคลื่อนตัวและแรงในชิ้นส่วนด้วย 1/(1 − θ) ; θmax = 0.5/(β·Cd) ≤ 0.25 (β = 1 อย่างปลอดภัย) = %.3f\n"
          "[ค่า] Px = น้ำหนักบรรทุกคงที่ + จร (ไม่คูณตัวคูณ) เหนือชั้น = %s กก. ; Vx = %s กก. ; hsx = %.2f ม. ; Cd = %.1f ; Ie = %.2f</div>" % (
              _PD["thmax"], n0(_PD["Px"]), n0(_PD["V"]), _PD["hsx"], _PD["Cd"], _PD["Ie"]))
        P("<table class='cs'><tr><th>ทิศ</th><th>Δ (มม.)</th><th>θ</th><th>ผล</th><th></th></tr>" + "".join(
            "<tr><td>%s</td><td>%.2f</td><td>%.4f</td><td class='l'>%s</td><td>%s</td></tr>" % (d_.upper(), v_["Delta"], v_["theta"],
                "θ ≤ 0.10 — ไม่ต้องคิดผล P-Δ" if not v_["need"] else ("ขยายผลด้วย 1/(1 − θ) = %.3f" % v_["amp"] if v_["ok"] else "θ > θmax — โครงสร้างไม่เสถียร ต้องเพิ่มความแข็ง"), okt(v_["ok"]))
            for d_, v_ in _PD["dirs"].items()) + "</table>")
        if SMF.get("on"):                          # R = 8 special moment frame — ACI 318-19 ch. 18
            okS = lambda v: okt(v)
            P("<h3>โครงต้านแรงดัดที่มีความเหนียวพิเศษ (SMF, R = 8) — ACI 318-19 บทที่ 18</h3><div class='calc'>[คาน 18.6] b ≥ 25 ซม. และ ≥ 0.3h ; ln ≥ 4d ; As,min ทั้งบน/ล่าง ; ρ ≤ 0.025 ; M+ ≥ ½M− ที่หน้าจุดต่อ ; "
              "ปลอกปิดช่วง 2h จากหน้าเสา s ≤ min(d/4, 6db, 15 ซม.) ; Ve = (Mpr1 + Mpr2)/ln + wu·ln/2 (Mpr ที่ 1.25fy ; Vc = 0 เมื่อส่วนแผ่นดินไหว ≥ ½Ve)\n"
              "[เสา 18.7] ด้านแคบ ≥ 30 ซม., b/h ≥ 0.4 ; ρg 1–6 %% ; ช่วง lo = max(h, Lu/6, 45 ซม.) ปลอก s ≤ min(b/4, 6db, so) และ Ash ≥ max(0.3s·bc·f'c/fyt·(Ag/Ach − 1), 0.09s·bc·f'c/fyt) ; Ve จาก Mpr\n"
              "[จุดต่อ 18.7.3 / 18.8] เสาแข็งแรงกว่าคาน ΣMnc ≥ 1.2ΣMnb (ยกเว้นจุดต่อหลังคา) ; Vj = 1.25fy(As บน + As ล่าง) − Vcol ≤ 0.85·γ√f'c·Aj (γ = 5.3/4.0/3.2 ตามจำนวนด้านที่มีคานโอบ)\n"
              "[ผลต่อการออกแบบ] เสาที่โปรแกรมเลือกขนาดเริ่มที่ %dx%d ซม. ตามเกณฑ์ SMF / เสาแข็งแรงกว่าคาน ; ปลอกช่วงข้อหมุนพลาสติกออกแบบตามตารางด้านล่าง (ใช้ในแบบขยายและ BOQ)</div>" % (COL0["b"], COL0["h"]))
            P("<table class='cs' style='font-size:7.5pt'><tr><th>คาน</th><th>b×h</th><th>ปลอกช่วง 2h</th><th>Ve / φVn (กก.)</th><th class='l'>ไม่ผ่าน</th><th></th></tr>" + "".join(
                "<tr><td>%s-%s</td><td>%dx%d</td><td>%s%d @%.1f</td><td>%s / %s</td><td class='l'>%s</td><td>%s</td></tr>" % (b_["line"], b_["span"], b_["b"], b_["h"], "RB" if b_["hoop"]["db"] == 9 else "DB", b_["hoop"]["db"], b_["hoop"]["s"],
                    n0(b_["Ve"]), n0(b_["phiVn"]), " ; ".join((c[2] if c[2].startswith(c[0].split(" ")[0]) else c[0].split(" ")[0] + " " + c[2]) for c in b_["checks"] if not c[1]) or "-", okS(b_["ok"])) for b_ in SMF["beams"]) + "</table>")
            P("<table class='cs' style='font-size:7.5pt'><tr><th>เสา</th><th>หน้าตัด</th><th>ρg</th><th>ปลอกช่วง lo</th><th>Ash / ต้องการ (ตร.ซม.)</th><th>Ve / φVs (กก.)</th><th></th></tr>" + "".join(
                "<tr><td>%s</td><td>%dx%d</td><td>%.2f%%</td><td>%s%d %d ขา @%.1f, lo %.0f ซม.</td><td>%.2f / %.2f</td><td>%s / %s</td><td>%s</td></tr>" % (c_["id"], c_["b"], c_["h"], 100 * c_["rho"],
                    "RB" if c_["hoop"]["db"] == 9 else "DB", c_["hoop"]["db"], c_["hoop"]["legs"], c_["hoop"]["s"], c_["lo"], c_["Ash"], c_["Ash_req"], n0(c_["Ve"]), n0(c_["phiVn"]), okS(c_["ok"])) for c_ in SMF["cols"]) + "</table>")
            _jng = [j_ for j_ in SMF["joints"] if not j_["ok"]]
            P("<p>จุดต่อเสา–คาน %d จุด (ทุกชั้น ทั้งสองทิศ): ผ่าน %d จุด ; อัตราส่วน 1.2ΣMnb/ΣMnc สูงสุด %.2f ; Vj/φVn สูงสุด %.2f%s</p>" % (
                len(SMF["joints"]), len(SMF["joints"]) - len(_jng), max(j_["scwb"]["r"] for j_ in SMF["joints"]) if SMF["joints"] else 0, max(j_["joint"]["Vj"] / max(j_["joint"]["cap"], 1) for j_ in SMF["joints"]) if SMF["joints"] else 0,
                (" — ไม่ผ่าน: " + ", ".join("%s ชั้น %d ทิศ %s" % (j_["col"], j_["storey"], j_["dir"].upper()) for j_ in _jng[:12])) if _jng else ""))
            if not SMF["ok"]: P("<p class='note'>ข้อแนะนำ: อาคารบ้านพักขนาดเล็กที่คานกว้าง 20 ซม. หรือช่วงคานสั้น มักผ่านเกณฑ์ SMF ไม่ได้ — พิจารณาใช้โครงความเหนียวปานกลาง (IMF, R = 5) ถ้าประเภทการออกแบบอนุญาต หรือขยายคานเป็น ≥ 25 ซม.</p>")
        _FOM = (FRAME3D or {}).get("omega") or []
        P("<h3>กำลังส่วนเกิน Ω0 = %.1f</h3><p class='note'>ชิ้นส่วนที่รองรับชิ้นส่วนแนวดิ่งที่ไม่ต่อเนื่อง (คานที่รับเสาลอย) ตรวจด้วยแรงแผ่นดินไหวคูณ Ω0 (ASCE 7-16 ข้อ 12.3.3.3) ในโครงข้อแข็ง 3 มิติ ; "
          "อาคารชั้นเดียวหลังคาเหล็กไม่มีชิ้นส่วนรวมแรง (collector) ค.ส.ล. ที่ต้องใช้ Ω0%s</p>" % (SEISR["Omega0"], "" if _FOM else " ; โครงการนี้ไม่มีเสาลอย จึงไม่มีชิ้นส่วนที่ต้องตรวจด้วย Ω0"))
        if _FOM:
            P("<table class='cs'><tr><th>คาน</th><th>รับเสาลอย</th><th>Mu+ / φMn ล่าง (กก.-ม.)</th><th>|Mu−| / φMn บน</th><th>Vu (กก.)</th><th>อัตราส่วน</th><th></th></tr>" + "".join(
                "<tr><td>%s-%s</td><td>%s</td><td>%s / %s</td><td>%s / %s</td><td>%s</td><td>%.2f</td><td>%s</td></tr>" % (o_["line"], o_["span"], ", ".join(o_["cols"]), n0(max(o_["Mpos"], 0)), n0(o_["phib"]),
                    n0(-min(o_["Mneg"], 0)), n0(o_["phit"]), n0(o_["V"]), o_["r"], okt(o_["ok"])) for o_ in _FOM) + "</table>")
else:
    P("<p class='note'>ไม่ได้เปิดคิดแรงลมด้านข้างและแรงแผ่นดินไหว (Design › ตั้งค่าการออกแบบ) จึงไม่มีการตรวจการเซ ; เมื่อเปิดใช้ ระบบจะตรวจ δ ≤ H/500 (ลม) และ Cd·δe/Ie ≤ 0.020H (แผ่นดินไหว) ให้อัตโนมัติ</p>")
LAT_E(); endp()

# ---------------------------------------------------------------- 9C STRUCTURAL WALLS / LIFT CORES (shearwall.py)
if SWALL.get("on"):
    def _svg_pm(q_):
        cv_ = q_["curve"]; Ps = [p_ for p_, _m in cv_]; Ms = [m_ for _p, m_ in cv_]
        P0, P1 = min(Ps + [0]), max(Ps); M1 = max(Ms + [1.0]); W_, H_ = 260, 190
        X = lambda m_: 30 + m_ / M1 * (W_ - 40); Y = lambda p_: H_ - 20 - (p_ - P0) / max(P1 - P0, 1) * (H_ - 30)
        pts = " ".join("%.1f,%.1f" % (X(m_), Y(p_)) for p_, m_ in cv_)
        dots = "".join("<circle cx='%.1f' cy='%.1f' r='3' fill='%s'/>" % (X(c_["Mu"]), Y(c_["Pu"]), "#c62828" if c_ is q_["gov"]["case"] else "#1565c0") for c_ in q_["cases"])
        return ("<svg width='%d' height='%d' style='border:1px solid #ccc'><line x1='30' y1='%.1f' x2='%d' y2='%.1f' stroke='#999'/><line x1='30' y1='5' x2='30' y2='%d' stroke='#999'/>"
                "<polyline points='%s' fill='none' stroke='#2e7d32' stroke-width='1.5'/>%s<text x='34' y='14' font-size='9'>φPn (กก.)</text><text x='%d' y='%d' font-size='9' text-anchor='end'>φMn (กก.-ม.) %s</text></svg>") % (
                W_, H_, Y(0), W_ - 5, Y(0), H_ - 15, pts, dots, W_ - 5, H_ - 4, n0(M1))
    def _svg_rebar(w_):          # rebar plan of a core / multi-leg wall (shearwall.rebar_plan = the page's swRebarPlan)
        lg_ = [q_ for q_ in SWALL["legs"] if q_["leg"]["wall"] == w_["id"]]
        if len(lg_) < 2: return ""
        import shearwall as _SWr
        v_ = lg_[0]["ver"]; be_ = next((q_["be"] for q_ in lg_ if q_["be"]), None)
        rp_ = _SWr.rebar_plan([q_["leg"] for q_ in lg_], lg_[0]["t"], lg_[0]["curt"], v_["db"], v_["s"], v_["nb"], v_["dbb"], MAT["cover"], be_["L"] if be_ else 0.0)
        bx0, by0, bx1, by1 = rp_["box"]; m_ = 0.45; W_ = 330.0; sc = W_ / (bx1 - bx0 + 2 * m_); H_ = (by1 - by0 + 2 * m_) * sc
        X = lambda x: (x - bx0 + m_) * sc; Y = lambda y: H_ - (y - by0 + m_) * sc
        o = ["<svg width='%.0f' height='%.0f' style='border:1px solid #ccc;background:#fff'>" % (W_, H_)]
        o += ["<rect x='%.1f' y='%.1f' width='%.1f' height='%.1f' fill='#f5f5f5' stroke='#263238' stroke-width='0.8'/>" % (X(r_[0]), Y(r_[3]), (r_[2] - r_[0]) * sc, (r_[3] - r_[1]) * sc) for r_ in rp_["conc"]]
        o += ["<line x1='%.1f' y1='%.1f' x2='%.1f' y2='%.1f' stroke='#d32f2f' stroke-width='0.6' stroke-dasharray='9 2 2 2'/>" % (X(a_[0]), Y(a_[1]), X(a_[2]), Y(a_[3])) for a_ in rp_["axes"]]
        o += ["<line x1='%.1f' y1='%.1f' x2='%.1f' y2='%.1f' stroke='#1e40ff' stroke-width='0.7'/>" % (X(h_[0]), Y(h_[1]), X(h_[2]), Y(h_[3])) for h_ in rp_["hlines"]]
        o += ["<rect x='%.1f' y='%.1f' width='%.1f' height='%.1f' fill='none' stroke='#1e40ff' stroke-width='0.8'/>" % (X(r_[0]), Y(r_[3]), (r_[2] - r_[0]) * sc, (r_[3] - r_[1]) * sc) for r_ in rp_["hoops"]]
        o += ["<circle cx='%.1f' cy='%.1f' r='%.1f' fill='%s'/>" % (X(x_), Y(y_), 2.2 if k_ == "b" else 1.6, "#5d1010" if k_ == "b" else "#1e40ff") for x_, y_, k_ in rp_["bars"]]
        o.append("</svg><br><small>แปลนเหล็กเสริม: ● เหล็กขอบ %d-DB%d ต่อปลาย/มุม (%d เส้น) · ● เหล็กตั้ง DB%d @%.0f ซม. %s (%d เส้น) · ▭ ปลอกรัดมุม/ปลาย%s · — · — แนวศูนย์กลางผนัง</small>" % (
            v_["nb"], v_["dbb"], rp_["nB"], v_["db"], v_["s"], "2 แผง" if lg_[0]["curt"] == 2 else "1 แผง", rp_["nV"], (" ยาว %.0f ซม." % be_["L"]) if be_ else ""))
        return "".join(o)
    def _svg_plan(w_):
        lg_ = [q_ for q_ in SWALL["legs"] if q_["leg"]["wall"] == w_["id"]]; f_ = w_["ftg"]; X0, X1 = f_["X"]; Y0, Y1 = f_["Y"]; sc = 230 / max(X1 - X0, Y1 - Y0)
        T_ = lambda x, y: (10 + (x - X0) * sc, 10 + (Y1 - y) * sc)
        o = "<svg width='%d' height='%d' style='border:1px solid #ccc'>" % (20 + (X1 - X0) * sc, 20 + (Y1 - Y0) * sc)
        a_, b_ = T_(X0, Y1); o += "<rect x='%.1f' y='%.1f' width='%.1f' height='%.1f' fill='#eee' stroke='#888' stroke-dasharray='4 2'/>" % (a_, b_, (X1 - X0) * sc, (Y1 - Y0) * sc)
        for q_ in lg_:
            g_ = q_["leg"]; h_ = g_["t"] / 200.0
            x1_, y1_ = (g_["x1"], g_["y1"] + h_) if g_["orient"] == "x" else (g_["x1"] - h_, g_["y2"]); x2_, y2_ = (g_["x2"], g_["y1"] - h_) if g_["orient"] == "x" else (g_["x1"] + h_, g_["y1"])
            p_, r_ = T_(x1_, y1_), T_(x2_, y2_)
            o += "<rect x='%.1f' y='%.1f' width='%.1f' height='%.1f' fill='%s'/><text x='%.1f' y='%.1f' font-size='9'>%s</text>" % (p_[0], p_[1], r_[0] - p_[0], r_[1] - p_[1], "#5d8aa8" if q_["ok"] else "#c62828", (p_[0] + r_[0]) / 2, p_[1] - 3, g_["id"])
        return o + "</svg>"
    page(); P("<h1>9C. ผนังรับแรงเฉือนและแกนลิฟต์ (ACI 318-19 %s)</h1>" % ("บทที่ 18.10 ผนังพิเศษ" if SWALL["special"] else "บทที่ 11 ผนังทั่วไป"))
    _fr = SWALL.get("frac") or {}
    P("<div class='calc'>แบบจำลอง: ผนังแต่ละผืน (แกนลิฟต์แยกเป็นผืนตรงตามด้าน ด้านประตูแบ่งเป็น 2 ผืน) เป็นคานยื่นจากระดับคานคอดินถึงหลังคา "
      "ความแข็งด้านข้าง k = 1/(H³/3EcIe + 1.2H/GA) (Ie = 0.70Ig, G = Ec/2.4) เทียบเป็นเสาในการกระจายแรงเฉือนชั้นแบบไดอะแฟรมแข็ง (รวมแรงบิด) "
      "→ ผนังรับ X %.0f %% / Y %.0f %% ของแรงเฉือนชั้น ; เสาเก็บไว้อย่างน้อย 25 %% (ระบบโครงสร้างคู่)%s\n"
      "แรงออกแบบผนัง: %s ; Mu ฐาน = Σ แรงเฉือนชั้น × ความสูงชั้น + แรงเฉือนชั้น 1 × ความสูงตอม่อ (%.2f ม.) ; แรงอัด = น้ำหนักผนังเอง + น้ำหนักที่ระบุบนยอดผนัง (เช่น เครื่องลิฟต์) — คานยังวางบนเสาตามเดิม\n"
      "[เฉือน] φVn = 0.75·Acv(αc√f'c + ρt·fy) ≤ 0.75·2.65√f'c·Acv, αc = 0.80 (hw/lw ≤ 1.5) … 0.53 (≥ 2.0)%s\n"
      "[ดัด + แรงอัด] แผนภูมิ P-M หน้าตัด lw × t เหล็กตั้งกระจาย + เหล็กขอบผนัง (strain compatibility εcu = 0.003, φ 0.65–0.90, φPn ≤ 0.80φP0)\n"
      "[เหล็กน้อยสุด] ρl, ρt ≥ 0.0025 (ผนังพิเศษหรือแรงเฉือนสูง) / ρl 0.0012, ρt 0.0020 (11.6.1) ; s ≤ %s ; 2 แผงเมื่อ t ≥ 25 ซม.%s\n"
      "[ฐานราก] ฐานแผ่ใต้ผนังแต่ละชุด: qmax (D + L + แรงด้านข้างใช้งาน 0.7E / 1.0W) ≤ 1.33qa, น้ำหนักแรงโน้มถ่วง ≤ qa, ต้านการพลิกคว่ำ 0.6D ≥ 1.5M ; ความหนาจากแรงเฉือนทางเดียว</div>" % (
      100 * _fr.get("x", 0), 100 * _fr.get("y", 0), " ; ออกแบบผนังเผื่อรับแรงเฉือนทั้งหมดในทิศของผนัง (ผนังรับคนเดียว) ไม่น้อยกว่าส่วนตามความแข็ง" if SWALL.get("full") else "",
      " / ".join(nm for _a, _b, _c, nm, _k in [(aD, aL, aE, nm, "E") for aD, aL, aE, nm in CODE["E_combos"]] + [(aD, aL, aW, nm, "W") for aD, aL, aW, nm in CODE["W_combos"]]) or "-", SWALL["ped_h"],
      " ; ผนังพิเศษ Ve = Ωv·ωv·Vu (Ωv 1.5 เมื่อ hw/lw > 1.5, ωv = 0.9 + n/10)" if SWALL["special"] else "",
      "45 ซม." if SWALL["special"] else "min(3t, 45 ซม.)", " หรือแรงเฉือนสูง / hw/lw ≥ 2 (ผนังพิเศษ) ; ขอบผนังพิเศษเมื่อ σ = Pu/Ag + Mu/S > 0.2f'c: ยาว ≥ max(c − 0.1lw, c/2), ปลอก Ash ≥ 0.09·s·bc·f'c/fyt" if SWALL["special"] else ""))
    P("<table class='cs'><tr><th>ผืน</th><th>lw × t (ม. × ซม.)</th><th>VE / ME ฐาน (กก. / กก.-ม.)</th><th>เหล็กตั้ง + ขอบ</th><th>เหล็กนอน</th><th>Ve / φVn (กก.)</th><th>Pu / Mu / φMn</th><th>ขอบผนังพิเศษ</th><th>อัตราส่วน</th><th></th></tr>" + "".join(
        "<tr><td>%s</td><td>%.2f × %.0f</td><td>%s / %s</td><td>%s%d @%.0f %s + %d-%s%d/ปลาย</td><td>%s%d @%.0f</td><td>%s / %s</td><td>%s / %s / %s</td><td class='l'>%s</td><td>%.2f</td><td>%s</td></tr>" % (
            q_["leg"]["id"] + (" *" if q_.get("user") else ""), q_["leg"]["lw"], q_["t"], n0(q_["F"]["VE"]), n0(q_["F"]["ME"]), "DB", q_["ver"]["db"], q_["ver"]["s"], "2 แผง" if q_["curt"] == 2 else "1 แผง", q_["ver"]["nb"], "DB", q_["ver"]["dbb"],
            "RB" if q_["hor"]["db"] == 9 else "DB", q_["hor"]["db"], q_["hor"]["s"], n0(q_["Ve"]), n0(q_["hor"]["phiVn"]), *((n0(q_["gov"]["case"]["Pu"]), n0(q_["gov"]["case"]["Mu"]), n0(q_["gov"]["phiMn"])) if not q_.get("box") else ("ทั้งแกน %s" % q_["box"], "(ตารางกล่อง", "ด้านล่าง)")),
            ("ยาว %.0f ซม. %s%d %d ขา @%.1f" % (q_["be"]["L"], "RB" if q_["be"]["db"] == 9 else "DB", q_["be"]["db"], q_["be"]["legs"], q_["be"]["s"])) if q_["be"] else "-", q_["ratio"], okt(q_["ok"])) for q_ in SWALL["legs"]) + "</table>")
    if SWALL.get("box"):
        P("<h3>แกนลิฟต์/ผนังที่ต่อกันทำงานเป็นหน้าตัดเดียว (กล่อง / ตัว C)</h3><p class='note'>ผนังที่ต่อกันเป็นมุมของแกนเดียวกันเทหล่อเป็นเนื้อเดียว: เหล็กตั้งออกแบบจากโมเมนต์พลิกคว่ำรวมของทั้งแกนรอบแต่ละแกน "
          "(ผืนขนานแรง: โมเมนต์ในระนาบ ; ผืนตั้งฉาก: แรงตามแนวแกน × ระยะถึงศูนย์ถ่วงหน้าตัด — ทำหน้าที่ปีก ACI 318-19 18.10.5.2, R11.2.4) ด้วยแผนภูมิ P-M ของหน้าตัดทั้งแกน "
          "(แบ่งชิ้น strain compatibility εcu 0.003, Whitney 0.85f'c β1, ตรวจทั้งสองทิศของแต่ละแกน) ; แรงเฉือนยังตรวจรายผืน (ผืนขนานแรง) ; ความแข็งในโครง 3 มิติเชื่อมผืนที่มุมอยู่แล้วทั้งสองวิธี</p>")
        if not SWALL.get("cores"): P("<p class='note'>ไม่มีแกนที่มีผนังสองทิศต่อกัน — ทุกผืนออกแบบแยกตามเดิม</p>")
        for k_, c_ in (SWALL.get("cores") or {}).items():
            P("<table><tr><th>แกน %s</th><th>M ฐาน E / W (กก.-ม.)</th><th>V ผืนขนานแรง (กก.)</th><th>กรณีวิกฤต</th><th>Pu (กก.)</th><th>Mu (กก.-ม.)</th><th>φMn (กก.-ม.)</th><th>อัตราส่วน</th></tr>" % k_
              + "".join("<tr><td>แรงแนว %s</td><td>%s / %s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%.2f</td></tr>" % (
                  d_.upper(), n0(c_["dirs"][d_]["ME"]), n0(c_["dirs"][d_]["MW"]), n0(max(c_["dirs"][d_]["VE"], c_["dirs"][d_]["VW"])), g_["nm"], n0(g_["Pu"]), n0(g_["Mu"]), n0(g_["phiMn"]), g_["Mu"] / max(g_["phiMn"], 1e-6))
                  for d_ in ("x", "y") for g_ in [max([r_ for r_ in c_["res"] if r_["d"] == d_] or [dict(nm="-", Pu=c_["PD"], Mu=0.0, phiMn=1.0)], key=lambda r_: r_["Mu"] / max(r_["phiMn"], 1e-6))])
              + "</table><p class='note'>เหล็กตั้งทุกผืน DB%d @%.0f ซม. + ขอบผนัง %d-DB%d ต่อปลาย ; เหล็กตั้งรวม %.1f ตร.ซม. เทียบแยกผืน %.1f ตร.ซม. (%+.0f%%) ; อัตราส่วน P-M %.2f เทียบแยกผืน %.2f — %s</p>" % (
                c_["ver"]["db"], c_["ver"]["s"], c_["ver"]["nb"], c_["ver"]["dbb"], c_["ver"]["As"], c_["sep"]["As"], 100.0 * (c_["ver"]["As"] / max(c_["sep"]["As"], 1e-9) - 1.0), c_["ratio"], c_["sep"]["ratio"], okt(c_["ok"])))
            _cs = [r_ for r_ in c_["res"] if r_["d"] == c_["gov"]["d"]]; _g = max(_cs, key=lambda r_: r_["Mu"] / max(r_["phiMn"], 1e-6)) if _cs else None
            _bx = c_.get("bix") or []; _bg = max(_bx, key=lambda b_: b_["ratio"]) if _bx else None
            P("<div class='calc'><table class='lay'><tr><td>%s<br><span class='note'>P-M ทั้งแกน แรงแนว %s (ทิศ%s) — จุด: กรณีออกแบบ, แดง = วิกฤต</span></td><td>"
              "<b>แรงแผ่นดินไหวสองทิศพร้อมกัน</b> (ASCE 7 12.5.3: 100%% ทิศหนึ่ง + 30%% อีกทิศ) ตรวจด้วยเส้นขอบโมเมนต์ของหน้าตัดที่ Pu (24 ทิศของแกนสะเทิน): %s<br>"
              "<b>ขอบผนังพิเศษ</b> (18.10.6.3) จากหน่วยแรงของทั้งแกน σ = Pu/Ag + Mu·c/I: แนว X %.1f, แนว Y %.1f ksc เทียบ 0.2f'c = %.1f ksc — %s</td></tr></table></div>" % (
                _svg_pm(dict(curve=c_["curve"], cases=_cs, gov=dict(case=_g))) if _g else "", c_["gov"]["d"].upper(), "บวก" if c_["gov"].get("sense", 1) > 0 else "ลบ",
                ("%s: Pu %s, Mx %s, My %s กก.-ม. → อัตราส่วน %.2f %s" % (_bg["nm"], n0(_bg["Pu"]), n0(_bg["Mx"]), n0(_bg["My"]), _bg["ratio"], okt(all(b_["ok"] for b_ in _bx)))) if _bg else "ไม่มีแรงแผ่นดินไหว",
                c_["sig"]["x"], c_["sig"]["y"], c_["sig_lim"], "ต้องมีขอบผนังพิเศษ (ปีกที่ตั้งฉากกับทิศที่เกิน: ตลอดความยาวปีก)" if max(c_["sig"].values()) > c_["sig_lim"] else "ไม่ต้องมี"))
    for w_ in SWALL["walls"]:
        f_ = w_["ftg"]; lg_ = [q_ for q_ in SWALL["legs"] if q_["leg"]["wall"] == w_["id"]]; crit = max(lg_, key=lambda q_: q_["ratio"])
        P("<h2>%s %s</h2><table class='calc'><tr><td class='ck'>แผน / P-M</td><td>%s %s<br><small>%s</small></td></tr>%s"
          "<tr><td class='ck'>ฐานราก</td><td>%.2f × %.2f × %.2f ม. ; เหล็กล่าง DB%d @%.1f ซม. 2 ทาง%s ; P = %s กก. (รวมน้ำหนักฐาน) ; Mx / My ใช้งาน (ส่วนแรงเลื่อนตรง — คู่แรงบิดของแกนหักล้างกันในฐานเอง) %s / %s กก.-ม. ; %s ; พลิกคว่ำ/ถอนเข็ม %s %s</td></tr>"
          "<tr><td class='ck'>ตรวจรายผืน</td><td>%s</td></tr></table>" % (
            "แกนลิฟต์" if w_["kind"] == "core" else "ผนัง", w_["id"], _svg_plan(w_), ("" if crit.get("box") else _svg_pm(crit)), ("P-M ทั้งแกน: ดูหัวข้อหน้าตัดเดียว (กล่อง / ตัว C) ด้านบน" if crit.get("box") else "P-M ผืน %s (จุด = กรณีน้ำหนัก, แดง = วิกฤต)" % crit["leg"]["id"]), (("<tr><td class='ck'>แปลนเหล็ก</td><td>%s</td></tr>" % _svg_rebar(w_)) if len([q_ for q_ in SWALL["legs"] if q_["leg"]["wall"] == w_["id"]]) > 1 else ""), f_["Bx"], f_["By"], f_["t"], f_["db"], f_["s"], (" ; เหล็กบน DB%d @%.1f ซม. 2 ทาง (As %.2f ≥ %.2f ตร.ซม./ม.%s)" % (f_["tdb"], f_["ts"], f_["As_t_prov"], f_["As_t"], " — แรงถอนเข็ม" if f_.get("Mup") else " — ขั้นต่ำ 0.0009bh ต่อหน้า")) if f_.get("tdb") else "", n0(f_["P"]), n0(w_["Mx"]), n0(w_["My"]),
            (("ฐานเข็ม %d ต้น (%s) ระยะ %.2f ม. ; ต่อต้น: แรงโน้มถ่วง %s ≤ Pa %s ; รวมแรงด้านข้าง %s ≤ 1.33Pa %s ; ต่ำสุด %s ≥ −%s กก. (ถอนได้ 25%% Pa — สมมติ ให้ตรวจกับผลทดสอบเข็ม)" % (
                f_["npile"], PILE_CAT[LOAD["pile"]]["label"], f_["s_pile"], n0(f_["Pg"]), n0(f_["Pa"]), n0(f_["Pmax"]), n0(1.33 * f_["Pa"]), n0(f_["Pmin"]), n0(f_["Pt"])))
             if f_.get("kind") == "pile" else "qmax %s ≤ 1.33qa %s กก./ตร.ม." % (n0(f_["qmax"]), n0(1.33 * f_["qa"])))
            + ((" ; บ่อลิฟต์ลึก %.2f ม. (หลังฐาน +%.2f)" % (f_["pit"], f_["ztop"])) if f_.get("pit") else "")
            + ((" ; " + f_["sump"]["txt"] + ("" if f_["sump"].get("ok", True) else " <span class='ng'>ไม่ผ่าน</span>")) if f_.get("sump") else "")
            + (" ; <b>ขนาด/เหล็กที่ผู้ใช้กำหนด</b>" if f_.get("user") else "")
            + (" ; เฉือนทางเดียวที่หน้าผนัง %s ; เหล็ก As %.2f %s %.2f ตร.ซม./ม." % ("ผ่าน" if f_.get("v_ok", True) else "<span class='ng'>ไม่ผ่าน — เพิ่มความหนา</span>", f_.get("As_prov", 0), "≥" if f_.get("as_ok", True) else "<", f_["As"]) if "v_ok" in f_ else ""),
            "ผ่าน" if f_["otm_ok"] else "ไม่ผ่าน", okt(f_["ok"]),
            "<br>".join("<b>%s</b>: " % q_["leg"]["id"] + " ; ".join(("✓ " if c_[1] else "✗ ") + c_[0] + " — " + c_[2] for c_ in q_["checks"]) for q_ in lg_)))
        r_ = (SWALL.get("roofs") or {}).get(w_["id"])
        if r_ and r_.get("chk"):      # lift-roof slab (shearwall.roof_design)
            P("<table class='calc'><tr><td class='ck'>พื้นหลังคาลิฟต์</td><td>หนา %.0f ซม. ; wu = %s กก./ตร.ม. ; ห่วงยก Pu = %s กก. ; Mx / My / M− = %s / %s / %s กก.-ม./ม. ; ล่าง DB%d @%.1f ซม. 2 ทาง (As %.2f ≥ %.2f) ; "
              "บนที่ขอบผนัง DB%d @%.1f ซม. ยาว %.2f ม. (As %.2f ≥ %.2f) ; Vu %s ≤ φVc %s กก./ม.<br>%s%s</td></tr></table>" % (
                100 * float(r_.get("t") or 0.15), n0(r_["wu"]), n0(r_["Pu"]), n0(r_["Mx"]), n0(r_["My"]), n0(r_["Mt"]), r_["db"], r_["s"], r_["As_b_prov"], r_["As_b"], r_["tdb"], r_["ts"], r_["Ltop"], r_["As_t_prov"], r_["As_t"],
                n0(r_["Vu"]), n0(r_["phiVc"]), " ; ".join(("✓ " if c_[1] else "✗ ") + c_[0] for c_ in r_["chk"]), ("<br><span class='ng'>⚠ %s</span>" % r_["warn"]) if r_.get("warn") else ""))
    if SEISR.get("on") and float(SEIS.get("R", 3)) >= 7.5: P("<p class='note'>ค่า R = %g ที่ตั้งไว้เป็นของโครงต้านแรงดัดพิเศษอย่างเดียว — อาคารนี้มีผนังรับแรงเฉือนพิเศษร่วมด้วยจึงเป็นระบบโครงสร้างคู่ โปรแกรมใช้ R = 7 (Cd 5.5) คำนวณแรงแผ่นดินไหวให้อัตโนมัติ ตาม มยผ. 1301/1302-61 ตาราง 2.2-1 ; โครงต้านแรงดัดยังคงรายละเอียดความเหนียวพิเศษ (SMF)</p>" % float(SEIS["R"]))
    P("<p class='note'>หมายเหตุ: วิธีนี้เป็นการออกแบบเบื้องต้น — แกนลิฟต์คิดเป็นผืนแยก (ไม่รวมการทำงานร่วมเป็นหน้าตัดรูปตัว C/กล่อง) จึงปลอดภัยสำหรับกำลังดัดของผืนแต่ไม่ได้ตรวจคานทับหลังประตู (coupling beam) ; "
      "ฐานรากที่ใหญ่มากจากการพลิกคว่ำ ควรรวมกับฐานรากเสาข้างเคียงหรือใช้เสาเข็ม ; บ่อลิฟต์ (pit) และพื้นห้องเครื่องให้ออกแบบเพิ่มตามข้อกำหนดผู้ผลิตลิฟต์</p>")
    if LINTELS:
        P("<h3>คานทับหลังช่องประตูลิฟต์ / ช่องผนัง (%s)</h3><table><tr><th>คาน</th><th>ผนัง</th><th>b × h (ซม.)</th><th>ln (ซม.)</th><th>ln/h</th><th>Vu (กก.)</th><th>ผลตรวจ</th><th>ผล</th></tr>"
          % ("คานเชื่อมผนัง ACI 318-19 18.10.7" if any(o_["special"] for o_ in LINTELS) else "คานลึก ACI 318-19 9.9")
          + "".join("<tr><td>%s</td><td>%s</td><td>%.0f × %.0f</td><td>%.0f</td><td>%.2f</td><td>%s</td><td class='l'>%s</td><td>%s</td></tr>" % (
              o_["id"], o_["wall"], o_["b"], o_["h"], o_["ln"], o_["ratio_lh"], n0(o_["Vu"]), "<br>".join(("✓ " if c_[1] else "✗ ") + c_[0] + " — " + c_[2] for c_ in o_["chk"]), "ผ่าน" if o_["ok"] else "ไม่ผ่าน") for o_ in LINTELS)
          + "</table>")
    COLLECT, DIAPH_SH = globals().get("COLLECT") or [], globals().get("DIAPH_SH") or []
    if COLLECT or DIAPH_SH:           # collectors (Ω0) + diaphragm in-plane shear
        P("<h3>ชิ้นส่วนรวมแรง (collector) และแรงเฉือนในระนาบพื้น (ACI 318-19 12.5.3–12.5.4, 18.12.7.6)</h3><p class='note'>แรงชั้นที่ผนังแนวเดียวกันรับ "
          "V = F<sub>k</sub> · สัดส่วนผนัง · Σlw³ ของแนว / Σlw³ ทั้งทิศ ; พื้นส่งแรงตลอดความยาวอาคาร B → v = V/B ; แรงรวมที่ปลายผนัง Fc = v · ระยะอาคารเลยปลายผนัง ; "
          "ออกแบบด้วย Ω0 = %.2f ; คานบนแนวผนังเป็น collector (φTn = 0.9·fy·As เหล็กยาวทั้งหมด) ไม่มีคาน → เหล็กรวมแรงในพื้นตามแนวผนัง ; "
          "แรงเฉือนในระนาบพื้น φvn = 0.75(0.53√f'c + ρt·fy)·t</p>" % (COLLECT[0]["Om"] if COLLECT else 1.0))
        if COLLECT:
            P("<table><tr><th>ชั้น</th><th>ทิศ / แนว</th><th>ด้าน</th><th>ยาวรวมแรง (ม.)</th><th>Fc (กก.)</th><th>Ω0·Fc (กก.)</th><th>collector</th><th>φTn (กก.)</th><th>ผล</th></tr>"
              + "".join("<tr><td>%d</td><td>%s %.2f</td><td>%s</td><td>%.2f</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                  c_["level"] + 1, c_["dir"].upper(), c_["line"], c_["side"], c_["L"], n0(c_["Fc"]), n0(c_["Fu"]),
                  ("คาน " + c_["beam"]) if c_["beam"] else ("พื้น: เสริม %d-DB12 ตามแนวผนัง" % c_["add"]), n0(c_["phiT"]),
                  "ผ่าน" if c_["ok"] else ("ไม่ผ่าน — เพิ่ม %d-DB12" % c_["add"])) for c_ in COLLECT) + "</table>")
        if DIAPH_SH:
            P("<table><tr><th>ชั้น</th><th>ทิศ / แนวผนัง</th><th>V แนว (กก.)</th><th>v (กก./ม.)</th><th>φvn (กก./ม.)</th><th>ผล</th></tr>"
              + "".join("<tr><td>%d</td><td>%s %.2f</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (q_["level"] + 1, q_["dir"].upper(), q_["line"], n0(q_["V"]), n0(q_["v"]), n0(q_["phiv"]), "ผ่าน" if q_["ok"] else "ไม่ผ่าน") for q_ in DIAPH_SH)
              + "</table>")
    endp()

# ---------------------------------------------------------------- 9D LIFT-CORE / WALL FOOTINGS (shearwall.footing / footing_pile)
def _svg_wftg(w_):
    """plan of a wall / lift-core footing: cap, piles (numbered), walls, critical perimeters (punching round the core, d from the faces for one-way shear)"""
    f_ = w_["ftg"]; c_ = f_.get("calc") or {}; (x0, x1), (y0, y1) = f_["X"], f_["Y"]
    lg_ = [q_["leg"] for q_ in SWALL["legs"] if q_["leg"]["wall"] == w_["id"]]
    W_ = 300.0; m_ = 0.55; sc = W_ / (x1 - x0 + 2 * m_); H_ = (y1 - y0 + 2 * m_) * sc
    X = lambda x: (x - x0 + m_) * sc; Y = lambda y: (y - y0 + m_) * sc
    o = ["<svg width='%.0f' height='%.0f' style='border:1px solid #ccc;background:#fff'>" % (W_, H_),
         "<rect x='%.1f' y='%.1f' width='%.1f' height='%.1f' fill='#eef2f7' stroke='#2b3a55' stroke-width='1'/>" % (X(x0), Y(y0), (x1 - x0) * sc, (y1 - y0) * sc)]
    xs = [v for g in lg_ for v in (g["x1"], g["x2"])]; ys = [v for g in lg_ for v in (g["y1"], g["y2"])]; tm = max(g["t"] for g in lg_) / 100.0
    W0, W1, H0, H1 = min(xs) - tm / 2, max(xs) + tm / 2, min(ys) - tm / 2, max(ys) + tm / 2; d_ = f_["d"] / 100.0
    for g in lg_:
        t_ = g["t"] / 100.0
        r_ = (min(g["x1"], g["x2"]), g["y1"] - t_ / 2, abs(g["x2"] - g["x1"]), t_) if g["orient"] == "x" else (g["x1"] - t_ / 2, min(g["y1"], g["y2"]), t_, abs(g["y2"] - g["y1"]))
        o.append("<rect x='%.1f' y='%.1f' width='%.1f' height='%.1f' fill='#8d99a6' stroke='#263238' stroke-width='0.6'/>" % (X(r_[0]), Y(r_[1]), r_[2] * sc, r_[3] * sc))
    o.append("<rect x='%.1f' y='%.1f' width='%.1f' height='%.1f' fill='none' stroke='#d32f2f' stroke-width='0.8' stroke-dasharray='5 3'/>" % (X(W0 - d_ / 2), Y(H0 - d_ / 2), (W1 - W0 + d_) * sc, (H1 - H0 + d_) * sc))
    o.append("<rect x='%.1f' y='%.1f' width='%.1f' height='%.1f' fill='none' stroke='#1e88e5' stroke-width='0.7' stroke-dasharray='2 2'/>" % (X(W0 - d_), Y(H0 - d_), (W1 - W0 + 2 * d_) * sc, (H1 - H0 + 2 * d_) * sc))
    pb_ = (c_.get("D") or LOAD.get("pile_b", 0.26))
    for k_, (px, py) in enumerate(f_.get("piles") or [] if f_.get("kind") == "pile" else []):
        o.append("<rect x='%.1f' y='%.1f' width='%.1f' height='%.1f' fill='#fff' stroke='#444' stroke-width='0.7'/><text x='%.1f' y='%.1f' font-size='8' text-anchor='middle'>%d</text>" % (
            X(px - pb_ / 2), Y(py - pb_ / 2), pb_ * sc, pb_ * sc, X(px), Y(py) + 3, k_ + 1))
    o.append("<text x='%.1f' y='%.1f' font-size='9' text-anchor='middle'>Bx = %.2f ม.</text>" % (X((x0 + x1) / 2), Y(y1) + 13, f_["Bx"]))
    o.append("<text x='%.1f' y='%.1f' font-size='9' text-anchor='middle' transform='rotate(-90 %.1f %.1f)'>By = %.2f ม.</text>" % (X(x0) - 8, Y((y0 + y1) / 2), X(x0) - 8, Y((y0 + y1) / 2), f_["By"]))
    o.append("</svg><br><small>แปลนฐานราก: เทา = ผนัง/แกน · แดงประ = เส้นวิกฤตเฉือนทะลุ (d/2 จากผิวนอกแกน) · น้ำเงินประ = เส้นวิกฤตเฉือนทางเดียว (d จากผิวผนัง)%s</small>" % (" · □ = เสาเข็ม (หมายเลข)" if f_.get("kind") == "pile" else ""))
    return "".join(o)
if SWALL.get("on") and any((w_.get("ftg") or {}).get("calc") for w_ in SWALL["walls"]):
    okt = lambda v: "<span class='ok'>OK</span>" if v else "<span class='ng'>NG</span>"
    for k_, w_ in enumerate([w_ for w_ in SWALL["walls"] if (w_.get("ftg") or {}).get("calc")]):
        f_ = w_["ftg"]; c_ = f_["calc"]; cv_ = MAT["cover_ftg"]; fc_ = MAT["fc"]; fy_ = MAT["fy"]; nm_ = "แกนลิฟต์" if w_["kind"] == "core" else "ผนัง"
        page()
        if k_ == 0: P("<h1>9D. รายการคำนวณฐานรากแกนลิฟต์ / ผนังรับแรงเฉือน</h1>")
        P("<h2>ฐานราก%s %s – %s %.2f × %.2f × %.2f ม.</h2>" % (nm_, w_["id"], ("เข็ม %d ต้น" % f_["npile"]) if f_.get("kind") == "pile" else "ฐานแผ่", f_["Bx"], f_["By"], f_["t"]))
        P("<table class='calc'><tr><td class='ck'>แปลน</td><td>%s</td></tr></table>" % _svg_wftg(w_))
        Wx_, Wy_ = c_["W"]
        hd_ = ("น้ำหนักบรรทุกจากผนังทุกผืนของ%s (ใช้งาน): PD = %s กก. ; PL = %s กก. ; โมเมนต์พลิกคว่ำจากแรงด้านข้าง (ใช้งาน) Mx = %s , My = %s กก.-ม.\n"
               "ขนาดกลุ่มผนัง (ผิวนอก) %.0f × %.0f ซม. ; ฐาน Bx × By × t = %.2f × %.2f × %.2f ม. ; น้ำหนักฐาน Wf = Bx·By·t·γc = %s กก.%s\n"
               "d = %.0f − %.1f (ระยะหุ้ม) − 1.6 = %.1f ซม. ; f'c = %.0f ksc ; fy = %.0f ksc\n") % (
               nm_, n0(c_["P_D"]), n0(c_["P_L"]), n0(abs(c_["Mx"])), n0(abs(c_["My"])), Wx_, Wy_, f_["Bx"], f_["By"], f_["t"], n0(f_["Wf"]),
               (" ; บ่อลิฟต์ลึก %.2f ม. หลังฐาน %+.2f" % (f_["pit"], f_["ztop"])) if f_.get("pit") else "", f_["t"] * 100, cv_, f_["d"], fc_, fy_)
        if f_.get("kind") == "pile":
            pl_ = f_["piles"]; xc_ = sum(p[0] for p in pl_) / len(pl_); yc_ = sum(p[1] for p in pl_) / len(pl_)
            Sx_ = sum((p[0] - xc_) ** 2 for p in pl_); Sy_ = sum((p[1] - yc_) ** 2 for p in pl_)
            dx_ = max(abs(p[0] - xc_) for p in pl_); dy_ = max(abs(p[1] - yc_) for p in pl_)
            body = ("[เสาเข็ม] %s ; Pa = %s กก./ต้น ; แรงถอน Pt = %s กก./ต้น ; เข็ม %d ต้น (%d × %d) ระยะ %.2f ม. ≥ 3D = %.2f ม. ; ศูนย์เข็มถึงขอบ ≥ 1.5D = %.2f ม.\n"
                    "พิกัดเข็ม (ม.): %s\n"
                    "[แรงต่อเข็ม] P/เข็ม = (PD + PL + Wf)/n = (%s + %s + %s)/%d = %s ≤ Pa = %s กก.  %s\n"
                    "   ΣX² = %.3f ม.² , ΣY² = %.3f ม.² ; ΔP = My·x,max/ΣX² + Mx·y,max/ΣY² = %s·%.2f/%.3f + %s·%.2f/%.3f = %s กก.\n"
                    "   รวมแรงด้านข้าง Pmax = %s + %s = %s ≤ 1.33Pa = %s กก.  %s\n"
                    "   ต่ำสุด Pmin = 0.6(PD + Wf)/n − ΔP = %s ≥ −Pt = −%s กก.  %s\n"
                    "[แรงประลัยต่อเข็ม] Ru = 1.4·max(min(Pmax, 1.33Pa), P/เข็ม) = %s กก.\n"
                    "[เฉือนทางเดียว] ที่ระยะ d จากผิวผนัง: Vu = ΣRu ของเข็มที่อยู่นอกเส้นวิกฤต / ความกว้างฐาน = %s กก./ม. ≤ φVc = 0.75·0.53√f'c·100·d = %s กก./ม.  %s\n"
                    "[เฉือนทะลุรอบแกน] bo = 2[(%.0f + d) + (%.0f + d)] = %.1f ซม. ; เข็มนอกเส้นวิกฤต %d ต้น → Vu = %d × %s = %s ≤ φVc = 0.75·min(0.53(1+2/β), 0.27(αs·d/bo + 2), 1.06)√f'c·bo·d = %s กก.  %s\n"
                    "[เฉือนทะลุรอบเข็ม] เข็มริม/มุม: bo = %.1f ซม. (ครึ่ง/เสี้ยววงกลมรอบเข็ม + ระยะถึงขอบฐาน) ; Vu = Ru = %s ≤ φVc = 0.75·1.06√f'c·bo·d = %s กก.  %s\n"
                    "[ดัด — เหล็กล่าง] ยื่นจากผิวผนัง: Mu = ΣRu·(ระยะเข็มถึงผิวผนัง)/ความกว้าง = %s กก.-ม./ม.%s ; ใช้ Mu = %s กก.-ม./ม.\n"
                    "   Rn = Mu/(0.9·b·d²) = %.2f ksc → ρ = %.5f → As = ρbd = %.2f ; As,min = 0.0018·b·t = %.2f → As,req = %.2f ตร.ซม./ม. ; ใช้ DB%d @%.1f ซม. = %.2f ตร.ซม./ม. 2 ทาง  %s\n") % (
                    PILE_CAT[LOAD["pile"]]["label"], n0(f_["Pa"]), n0(f_["Pt"]), f_["npile"], f_["nx"], f_["ny"], f_["s_pile"], 3 * c_["D"], c_["e"],
                    " ; ".join("%d (%.2f, %.2f)" % (i_ + 1, p[0], p[1]) for i_, p in enumerate(pl_)),
                    n0(c_["P_D"]), n0(c_["P_L"]), n0(f_["Wf"]), f_["npile"], n0(f_["Pg"]), n0(f_["Pa"]), okt(f_["Pg"] <= f_["Pa"] + 1e-6),
                    Sx_, Sy_, n0(abs(c_["My"])), dx_, Sx_, n0(abs(c_["Mx"])), dy_, Sy_, n0(f_["Pmax"] - f_["Pg"]),
                    n0(f_["Pg"]), n0(f_["Pmax"] - f_["Pg"]), n0(f_["Pmax"]), n0(1.33 * f_["Pa"]), okt(f_["Pmax"] <= 1.33 * f_["Pa"] + 1e-6),
                    n0(f_["Pmin"]), n0(f_["Pt"]), okt(f_["Pmin"] >= -f_["Pt"] - 1e-6), n0(c_["Pu"]),
                    n0(c_["V1"]), n0(c_["phV1"]), okt(c_["V1"] <= c_["phV1"] + 1e-6),
                    Wx_, Wy_, c_["bo"], c_["nout"], c_["nout"], n0(c_["Pu"]), n0(c_["Vp"]), n0(c_["phVp"]), okt(c_["Vp"] <= c_["phVp"] + 1e-6),
                    c_["bo1"], n0(c_["Vp1"]), n0(c_["phVp1"]), okt(c_["Vp1"] <= c_["phVp1"] + 1e-6),
                    n0(c_["Mc"] / 100.0), ((" ; แผ่นในแกน (เข็ม %d ต้นภายใน) Mu = w·L²/8 = %s กก.-ม./ม." % (c_["n_in"], n0(c_["Mi"] / 100.0))) if c_["n_in"] else " ; ไม่มีเข็มภายในแกน (แผ่นในแกนไม่รับแรงเข็ม)"),
                    n0(c_["Mu"] / 100.0), c_["Rn"], c_["rho"], c_["rho"] * 100 * f_["d"], c_["Asmin"], f_["As"], f_["db"], f_["s"], f_["As_prov"], okt(f_["as_ok"]))
        else:
            body = ("[แรงแบกทาน] A = %.2f ตร.ม. ; q,gravity = (PD + PL + Wf)/A = %s ≤ qa = %s กก./ตร.ม.  %s\n"
                    "   รวมแรงด้านข้าง: ex = My/P = %.3f ม. , ey = Mx/P = %.3f ม. → qmax = %s ≤ 1.33qa = %s กก./ตร.ม.  %s\n"
                    "[พลิกคว่ำ] 0.6(PD + Wf)·B/2 ≥ 1.5·M ทั้งสองทิศ  %s\n"
                    "[แรงดันประลัย] qu = 1.4·min(qmax, 1.33qa) = %.3f ksc\n"
                    "[เฉือนทางเดียว] ที่ระยะ d จากผิวผนัง: Vu = qu·(ยื่น − d)·100 = %s ≤ φVc = 0.75·0.53√f'c·100·d = %s กก./ม.  %s\n"
                    "[เฉือนทะลุรอบแกน] bo = 2[(%.0f + d) + (%.0f + d)] = %.1f ซม. ; Vu = qu·(A − (Wx+d)(Wy+d)) = %s ≤ φVc = %s กก.  %s\n"
                    "[ดัด — เหล็กล่าง] Mu = qu·ยื่น²/2 = %s กก.-ม./ม. ; Rn = %.2f ksc → ρ = %.5f ; As,min = 0.0018bt = %.2f → As,req = %.2f ตร.ซม./ม. ; ใช้ DB%d @%.1f ซม. = %.2f  %s\n") % (
                    f_["A"], n0(f_["q_g"]), n0(f_["qa"]), okt(f_["q_g"] <= f_["qa"] + 1e-6), f_["ex"], f_["ey"], n0(f_["qmax"]), n0(1.33 * f_["qa"]), okt(f_["qmax"] <= 1.33 * f_["qa"] + 1e-6),
                    okt(f_["otm_ok"]), c_["qu"], n0(c_["V1"]), n0(c_["phV1"]), okt(c_["V1"] <= c_["phV1"] + 1e-6),
                    Wx_, Wy_, c_["bo"], n0(c_["Vp"]), n0(c_["phVp"]), okt(c_["Vp"] <= c_["phVp"] + 1e-6),
                    n0(c_["Mu"] / 100.0), c_["Rn"], c_["rho"], c_["Asmin"], f_["As"], f_["db"], f_["s"], f_["As_prov"], okt(f_["as_ok"]))
        tail_ = ("[เหล็กบน] พื้นบ่อลิฟต์/ฐานแผ่: ตะแกรงสองผิว As ≥ 0.0009·b·t%s = %.2f ตร.ซม./ม. ; ใช้ DB%d @%.1f ซม. = %.2f  %s\n"
                 "[เหล็กผนัง] เหล็กยืนผนังลงฐานงอฉากรอบเหล็กล่าง ระยะฝัง ≥ ldh ; ผนังบ่อลิฟต์ต่อขึ้นจากฐาน\n"
                 "<b>สรุป: ฐานราก%s %s %s</b>") % (
                 (" และรับโมเมนต์จากแรงถอนเข็ม Mup = %s กก.-ม./ม." % n0(f_["Mup"] / 100.0)) if f_.get("Mup") else "", f_["As_t"], f_["tdb"], f_["ts"], f_["As_t_prov"], okt(f_["at_ok"]),
                 nm_, w_["id"], "<span class='ok'>ผ่านทุกข้อ</span>" if f_["ok"] else "<span class='ng'>ไม่ผ่าน — ดูรายการ NG</span>")
        P("<div class='calc'>" + hd_ + body + tail_ + "</div>")
        if f_.get("sump"): P("<p class='note'>บ่อพักน้ำ (sump): %s</p>" % f_["sump"]["txt"])
        P("<p class='note'>ฐานราก%sคิดน้ำหนักและโมเมนต์จากผนังทุกผืนรวมกัน (แกนทำงานเป็นเสาต้นเดียวบนฐาน) ; รองพื้นทรายหยาบ 5 ซม. + คอนกรีตหยาบ 5 ซม. ; ระยะหุ้มคอนกรีต %.0f ซม.%s</p>" % (
            nm_, cv_, " ; ตัดหัวเข็มให้ได้ระดับ ฝังเข็มในฐาน 7.5 ซม." if f_.get("kind") == "pile" else ""))
        endp()

# ---------------------------------------------------------------- 10 QTO
page()
P("<h1>10. ตารางสรุปปริมาณงานโครงสร้าง (QTO Summary – ปริมาณสุทธิ)</h1><style>td,th{padding:1px 5px}</style>")
Sf, Sc, Sb, Ss = SUM["footing"], SUM["column"], SUM["beam"], SUM["slab"]
rows = [
    ("1. งานฐานราก", None, None),
    *[("%s ยาว %g ม." % (PILE_CAT[pk]["label"], pl_), "ต้น", n_) for (pk, pl_), n_ in sorted(Sf["pile_groups"].items())],
    ("ขุดดินฐานราก", "ลบ.ม.", Sf["exc"]), ("ทรายหยาบรองพื้น 5 ซม.", "ลบ.ม.", Sf["sand"]), ("คอนกรีตหยาบ 5 ซม.", "ลบ.ม.", Sf["lean"]),
    ("คอนกรีตโครงสร้าง 240 ksc", "ลบ.ม.", Sf["conc"]), ("ไม้แบบ", "ตร.ม.", Sf["form"]), ("เหล็ก DB12", "กก.", Sf["w12"]), ("ดินถมกลับบดอัด", "ลบ.ม.", Sf["backfill"]),
    *([("คานเชื่อมฐานราก (%d คาน): ขุดดิน" % SUM["strap"]["n"], "ลบ.ม.", SUM["strap"]["exc"]), ("คานเชื่อม: ทราย + คอนกรีตหยาบ 5+5 ซม.", "ลบ.ม.", SUM["strap"]["sand"] + SUM["strap"]["lean"]),
       ("คานเชื่อม: คอนกรีตโครงสร้าง", "ลบ.ม.", SUM["strap"]["conc"]), ("คานเชื่อม: ไม้แบบ", "ตร.ม.", SUM["strap"]["form"])] +
      [("คานเชื่อม: เหล็ก DB%d" % d_, "กก.", w_) for d_, w_ in sorted(SUM["strap"]["rebar"].items()) if w_ > 0] +
      [("คานเชื่อม: เหล็กปลอก RB9", "กก.", SUM["strap"]["w9"]), ("คานเชื่อม: ดินถมกลับ", "ลบ.ม.", SUM["strap"]["backfill"])] if SUM["strap"]["n"] else []),
    ("2. งานเสา (ตอม่อและชั้น 1)", None, None),
    ("คอนกรีตตอม่อ", "ลบ.ม.", Sc["conc_ped"]), ("ไม้แบบตอม่อ", "ตร.ม.", Sc["form_ped"]), ("คอนกรีตเสาชั้น 1", "ลบ.ม.", Sc["conc_col"]), ("ไม้แบบเสา", "ตร.ม.", Sc["form_col"]),
    ("เหล็ก DB12", "กก.", Sc["rebar"][12]), ("เหล็ก DB16", "กก.", Sc["rebar"][16]), ("เหล็ก DB20", "กก.", Sc["rebar"][20]), ("เหล็ก RB6 (ปลอก)", "กก.", Sc["rebar"][6]),
    ("3. งานคาน (คานคอดิน%s)" % (" และคานหลังคา ค.ส.ล." if Sb["conc_r"] > 1e-6 else ""), None, None),
    ("คอนกรีตคานคอดิน", "ลบ.ม.", Sb["conc_f"]), ("ไม้แบบคานคอดิน", "ตร.ม.", Sb["form_f"]), ("คอนกรีตคานหลังคา", "ลบ.ม.", Sb["conc_r"]), ("ไม้แบบคานหลังคา", "ตร.ม.", Sb["form_r"]),
    ("เหล็ก DB12", "กก.", Sb["rebar_f"][12] + Sb["rebar_r"][12]), ("เหล็ก DB16", "กก.", Sb["rebar_f"][16] + Sb["rebar_r"][16]), ("เหล็ก DB20", "กก.", Sb["rebar_f"][20]), ("เหล็ก DB25", "กก.", Sb["rebar_f"][25]), ("เหล็ก RB6 (ปลอก)", "กก.", Sb["rebar_f"][6] + Sb["rebar_r"][6]), ("เหล็ก RB9 (ปลอกปิดรับแรงบิด)", "กก.", Sb["rebar_f"][9] + Sb["rebar_r"][9]),
    ("4. งานพื้น", None, None),
    ("แผ่นพื้นสำเร็จรูป 5 ซม. (PS)", "ตร.ม.", Ss["plank"]), ("คอนกรีตทับหน้า 5 ซม.", "ลบ.ม.", Ss["topping"]), ("Wire mesh Ø4 มม. @0.15", "ตร.ม.", Ss["mesh"]),
    ("คอนกรีตพื้น S1", "ลบ.ม.", Ss["conc_s1"]), ("ไม้แบบพื้น S1", "ตร.ม.", Ss["form_s1"]), 
    ("เหล็ก RB9 พื้น S1", "กก.", Ss["w9_s1"]),
    ("ทรายรองพื้น GS 5 ซม.", "ลบ.ม.", Ss["sand_gs"]), ("คอนกรีตพื้นวางบนดิน GS", "ลบ.ม.", Ss["conc_gs"]), ("ไม้แบบขอบพื้น GS", "ตร.ม.", Ss["form_gs"]), ("เหล็ก RB9 พื้น GS", "กก.", Ss["w9_gs"]),
    ] + ([("คอนกรีตพื้นหลังคา Flat Slab", "ลบ.ม.", SUM["flat"]["conc"]), ("ไม้แบบพื้นหลังคา Flat Slab", "ตร.ม.", SUM["flat"]["form"])] +
         [("เหล็ก DB%d พื้นหลังคา Flat Slab" % int(k), "กก.", v) for k, v in sorted((SUM["flat"].get("steel_by") or {}).items())] if FLAT_BOOK else []) + (
        [("5. งานโครงหลังคาเหล็กรูปพรรณ", None, None)] + [("เหล็กกล่อง %s" % k, "กก.", v) for k, v in SUM["steel"].items()] if STEEL_ON else [])
if SUM.get("ties"):
    T_ = SUM["ties"]; rows += [("6. งานเสาเอ็น-ทับหลัง ผนังก่อ และทับหลังเหนือช่องเปิด", None, None), ("คอนกรีต", "ลบ.ม.", T_["conc"]), ("ไม้แบบ", "ตร.ม.", T_["form"]),
                              ("เหล็ก RB9", "กก.", T_["w9"]), ("เหล็ก DB12 (ทับหลังช่องเปิด)", "กก.", T_.get("w12", 0.0)), ("เหล็ก DB16 (ทับหลังช่องเปิด)", "กก.", T_.get("w16", 0.0)), ("เหล็ก RB6 (ปลอก)", "กก.", T_["w6"])]
_QC = QTO.get("conns") if "QTO" in globals() else None
if _QC:
    rows += [("จุดต่อโครงหลังคาเหล็ก", None, None), ("แผ่นเหล็กรองรับ/แผ่นฐาน", "กก.", sum(q["kg_pl"] for q in _QC)),
             ("สลักเกลียว/พุกยึด", "ตัว", sum((q["anc"] or q["bolts"] or (0, 0))[0] for q in _QC)), ("ฉากยึดแป L50x50x5", "กก.", sum(q["kg_cl"] for q in _QC))]
P("<table style='font-size:8pt'><tr><th class='l'>รายการ</th><th>หน่วย</th><th>ปริมาณสุทธิ</th></tr>")
for nm, u, q in rows:
    if u is not None and abs(q) < 1e-6: continue
    if u is None: P("<tr><th class='l' colspan=3>%s</th></tr>" % nm)
    else: P("<tr><td class='l'>%s</td><td>%s</td><td>%s</td></tr>" % (nm, u, n2(q)))
P("</table>")
tot_conc = Sf["conc"] + Sc["conc_ped"] + Sc["conc_col"] + Sb["conc_f"] + Sb["conc_r"] + Ss["topping"] + Ss["conc_s1"] + Ss["conc_gs"] + (SUM["flat"]["conc"] if FLAT_BOOK else 0.0) + (SUM["ties"]["conc"] if SUM.get("ties") else 0.0)
tot_reb = Sf["w12"] + sum(Sc["rebar"].values()) + sum(Sb["rebar_f"].values()) + sum(Sb["rebar_r"].values()) + Ss["w9_s1"] + Ss["w9_gs"] + (SUM["flat"]["steel"] if FLAT_BOOK else 0.0) + \
          ((SUM["ties"]["w9"] + SUM["ties"].get("w12", 0.0) + SUM["ties"].get("w16", 0.0) + SUM["ties"]["w6"]) if SUM.get("ties") else 0.0)
_TOT = ("<p><b>รวมคอนกรีตโครงสร้าง ≈ %.2f ลบ.ม. ; เหล็กเสริมรวม ≈ %s กก. (%.1f กก./ลบ.ม.) ; เหล็กรูปพรรณหลังคา ≈ %s กก. (%.1f กก./ตร.ม. พื้นที่หลังคาตามลาด)</b> — รายละเอียดวิธีคิดและราคาดูไฟล์ BOQ_and_QTO_Backup_Sheet.xlsx</p>" % (
    tot_conc, n0(tot_reb), tot_reb / tot_conc, n0(sum(SUM["steel"].values())), sum(SUM["steel"].values()) / max(ROOF_AREA_SLOPE, 1e-9)))
if not STEEL_ON: _TOT = re.sub(r" ; เหล็กรูปพรรณหลังคา[^<]*", "", _TOT)
P(_TOT)
endp()

# ---------------------------------------------------------------- 12 2D summary plans (every level + foundation plan with the designed footings)
_ROOF_RC = any(s_["level"] != F for s_ in BEAM_SPANS)
_P11 = []
if os.path.exists(os.path.join(FIG, "sum_ftg.png")):
    _P11.append(("sum_ftg.png", "11.1 แปลนฐานราก — ขนาดฐานรากที่ออกแบบได้ (ก×ย×หนา ม., จำนวนเสาเข็ม, เหล็กเสริม 2 ทาง)"))
for _i, _v in enumerate(_VW or [dict(name="คานคอดิน", z=GEO["floor_top"], floors=[1], sum="sum_plan.png")]):
    _f = _v.get("sum")
    if _f and os.path.exists(os.path.join(FIG, _f)):
        _P11.append((_f, "11.%d แปลนสรุปโครงสร้าง %s%s — เบอร์คาน ขนาด พื้น และเสา (2 มิติ)" % (len(_P11) + 1, _vlab(_v), (" (ชั้น %s ใช้ผังเดียวกัน)" % ", ".join(map(str, _v["floors"]))) if len(_v.get("floors", [])) > 1 else "")))
if _LVV.get("roof") and os.path.exists(os.path.join(FIG, _LVV["roof"])):
    _P11.append((_LVV["roof"], "11.%d แปลนโครงหลังคา%s (2 มิติ)" % (len(_P11) + 1, " ค.ส.ล. และเหล็ก" if (_ROOF_RC and STEEL_ON) else (" ค.ส.ล." if _ROOF_RC else ""))))
for _k, (f, cap) in enumerate(_P11):
    page()
    if _k == 0: P("<h1>11. แปลนสรุปโครงสร้าง 2 มิติ ทุกชั้น</h1>")
    P("<h2>%s</h2>" % cap); P(img(f, "100%", maxh="212mm"))
    if _k == len(_P11) - 1:
        P("<p class='note'>สิ้นสุดรายการคำนวณ — วิศวกรผู้ออกแบบ: %s %s</p>" % (META["engineer"], META["license"]))
    endp()
H[-1] = "</div>"  # last page: no forced break after

import re as _re
def _calc_tbl(m):
    """calculation block → two-column list without background: [หัวข้อ] in the left column, the working on the right ;
    lines indented with spaces (continuations) and plain lines sit in the right column ; long or bold headings span the row"""
    rows = []
    for ln in m.group(1).split("\n"):
        if not ln.strip(): continue
        ind = len(ln) - len(ln.lstrip(" ")); t = ln.strip()
        mh = _re.match(r"^<b>\[(.+?)\]</b>\s*(.*)$", t) or (_re.match(r"^\[(.+?)\]\s*(.*)$", t) if ind == 0 else None)
        if mh and (t.startswith("<b>") or len(mh.group(1)) > 24):
            rows.append('<tr><td class="ch" colspan="2">%s</td></tr>' % mh.group(1))
            if mh.group(2): rows.append('<tr><td class="ck"></td><td class="cv">%s</td></tr>' % mh.group(2))
        elif mh: rows.append('<tr><td class="ck">%s</td><td class="cv">%s</td></tr>' % (mh.group(1), mh.group(2)))
        else: rows.append('<tr><td class="ck"></td><td class="cv%s">%s</td></tr>' % (" ci" if ind else "", t))
    if not any('<td class="ck">' in r_ and '<td class="ck"></td>' not in r_ for r_ in rows) and not any('class="ch"' in r_ for r_ in rows):
        rows = [r_.replace('<td class="ck"></td>', '') for r_ in rows]          # block without [หัวข้อ]: one column, flush left
    return '<table class="calc">%s</table>' % "".join(rows)
_body = _re.sub(r"<div class='calc'>(.*?)</div>", _calc_tbl, "\n".join(H), flags=_re.S)
html = "<html><head><meta charset='utf-8'><style>%s</style></head><body>%s</body></html>" % (CSS, _body)
for _a, _b in (("@PHIV@", "%.2f" % PHI_V), ("@FC@", "%g" % fc), ("@KD@", "%g" % KD), ("@KL@", "%g" % KL), ("@SLABDL@", n0(SLAB_DL)), ("@SDL@", n0(LOAD["SDL"])), ("@LL@", n0(LOAD["LL"])), ("@FCT2@", FCT2), ("@SEISNOTE@", ("รวมแรงแผ่นดินไหวตาม มยผ. 1301/1302-61 (แรงสถิตเทียบเท่า SDS = %.3f g, SD1 = %.3f g, R = %g, Ie = %g) — ไม่รวมแรงลม" % (SEISR["SDS"], SEISR["SD1"], SEISR["R"], SEISR["Ie"])) if SEISR.get("on") else "ไม่รวมแรงลม/แผ่นดินไหว (อาคารพักอาศัยชั้นเดียว) ตามที่ผู้ใช้ไม่ได้กำหนด")):
    html = html.replace(_a, _b)
if NSTORY > 1 or SW_LEGS:                      # texts written for the 1-storey building
    _ms = [("อาคาร ค.ส.ล. ชั้นเดียว", "อาคาร ค.ส.ล. %d ชั้น" % NSTORY)] if NSTORY > 1 else []
    if NSTORY > 1:
        _ms += [("9B.3 การเคลื่อนตัวด้านข้าง (การเซของหลังคา)", "9B.3 การเคลื่อนตัวด้านข้าง (รายชั้น — ตารางรายชั้นในหัวข้อแผ่นดินไหว/ลม)"),
                ("หลังคาเป็นแผ่นไดอะแฟรมชั้นเดียว", "พื้นแต่ละชั้นและหลังคาเป็นแผ่นไดอะแฟรม (ตารางนี้ = ชั้น 1)"),
                ("W = น้ำหนักคงที่หลังคาลงเสา + ½ น้ำหนักผนัง", "W = Σ น้ำหนักคงที่รายระดับ (พื้นชั้น 2–%d + หลังคา + เสา/ผนังครึ่งชั้นบน-ล่าง%s ; ตารางรายชั้น) — ผนังก่อ ½" % (NSTORY, " + ผนังรับแรงเฉือน" if SW_LEGS else "")),
                ("(อาคารชั้นเดียว ผลน้อย)", "(ยังไม่ได้รวมในการออกแบบเสา/ฐานราก — อาคาร %d ชั้น ควรตรวจแรงอัด/ดึงจากการพลิกคว่ำที่เสาริมและฐานรากเพิ่ม)" % NSTORY),
                ("พื้นชั้นทั่วไปเหนือชั้นนั้น", "พื้นทุกชั้นเหนือชั้นนั้น (ผังรายชั้น)"), ("(โครง 3 มิติหลายชั้นอยู่ในระยะ 6B)", "(โมเมนต์รายชั้นจากโครง 3 มิติหลายชั้น ดูหัวข้อ 3.1)")]
    if SW_LEGS:
        _ms += [("อาคารชั้นเดียวหลังคาเหล็กไม่มีชิ้นส่วนรวมแรง (collector) ค.ส.ล. ที่ต้องใช้ Ω0",
                 "ผนังรับแรงเฉือนที่ไม่อยู่บนแนวคาน ต้องมีชิ้นส่วนรวมแรง (collector/drag) ถ่ายแรงไดอะแฟรมเข้าผนัง ออกแบบด้วย Ω0 — ยังไม่ได้ออกแบบในรายการนี้ (ให้วิศวกรกำหนดเพิ่ม)")]
    elif NSTORY > 1:
        _ms += [("อาคารชั้นเดียวหลังคาเหล็กไม่มีชิ้นส่วนรวมแรง (collector) ค.ส.ล. ที่ต้องใช้ Ω0", "โครงต้านแรงดัดทุกแนวรับแรงโดยตรง ไม่มีชิ้นส่วนรวมแรง (collector) ที่ต้องใช้ Ω0")]
    for _a, _b in _ms: html = html.replace(_a, _b)
if not STEEL_ON:
    _t7 = ("รายการคำนวณพื้นหลังคา Flat Slab (วิธี %s, เฉือนทะลุ, เหล็กเสริมรายแผง)" % ("FEM" if FLAT.get("method") == "fem" else "DDM")) if FLAT_BOOK else "หลังคา — ไม่อยู่ในขอบเขตการออกแบบ"
    for _a, _b in (("อาคาร ค.ส.ล. ชั้นเดียว และโครงหลังคาเหล็กรูปพรรณ", "อาคาร ค.ส.ล. ชั้นเดียว" + (" หลังคาพื้น Flat Slab" if FLAT_BOOK else "")),
                   ("รายการคำนวณโครงหลังคาเหล็กรูปพรรณ (จันทัน, แป, อกไก่/ตะเข้, ดั้ง, โครงขื่อ)", _t7),
                   ("<li>มาตรฐานการออกแบบอาคารเหล็กรูปพรรณ วสท. (วิธีหน่วยแรงใช้งาน ASD) สำหรับโครงหลังคา</li>", ""),
                   ("<li>AISC 360-16 Specification for Structural Steel Buildings — วิธี LRFD (U = 1.2D + 1.6L, φ = 0.90) สำหรับโครงหลังคาเหล็ก</li>", ""),
                   (", มอก. 107 (เหล็กโครงสร้างรูปพรรณกลวง)", ""),
                   ("<tr><td class='l'>เหล็กรูปพรรณกล่อง Fy, E</td><td>2,400 / 2.04x10⁶ ksc</td><td>Fb=0.60Fy, Fv=0.40Fy</td></tr>", "")):
        html = html.replace(_a, _b)
    _fl = ("<tr><td class='l'>หลังคาพื้น Flat Slab: พื้นหนา %.3f ม. %s กก./ตร.ม. + SDL %s กก./ตร.ม.</td><td>DL %s กก./ตร.ม.</td></tr><tr><td class='l'>หลังคา (ดาดฟ้า) LL</td><td>%s กก./ตร.ม.</td></tr>" % (
        FLAT["t"], n0(FLAT["t"] * MAT["gamma_c"]), n0(FLAT["SDL"]), n0(FLAT["wD"]), n0(FLAT["LL"]))) if FLAT_BOOK else ""
    html = re.sub(r"<tr><td class='l'>หลังคา DL [^<]*</td><td>[^<]*</td></tr><tr><td class='l'>หลังคา LL</td><td>[^<]*</td></tr>", _fl, html)
    html = re.sub(r"<li>หลังคา: จันทันพาดคานหลังคา.*?</li>", ("<li>หลังคา: พื้น Flat Slab วางบนเสา วิเคราะห์ด้วย%s → แรงลงเสาและโมเมนต์ถ่ายเข้าเสา (หัวข้อ 7)</li>" % (" FEM แผ่นพื้นต่อเนื่องทั้งผืน" if FLAT.get("method") == "fem" else " Direct Design Method")) if FLAT_BOOK else "", html, flags=re.S)
    html = html.replace("แรงลงเสา = ผลรวมแรงปฏิกิริยาคานหลังคา@RBMAT@ (เสาชั้น 1)", "แรงลงเสา = แรงจากพื้นหลังคา Flat Slab (เสาชั้น 1)" if FLAT_BOOK else "แรงลงเสา = (ไม่มีหลังคา) เสาชั้น 1")
html = html.replace("แบบฟอร์มรายการคำนวณ 1 แนวคานต่อ 1 หน้า", "แบบฟอร์มรายการคำนวณ 1 เบอร์คานต่อ 1 หน้า")
_rbm_ = sorted({"ค.ส.ล." if l_["mat"] != ST else "เหล็ก" for l_ in LINES if l_["level"] == Rf})
if not any(l_["mat"] != ST for l_ in LINES if l_["level"] == Rf):        # no RC roof beams: steel beams / plates on the column tops
    html = html.replace("เหล็กยืนต่อเนื่องจากคานหลังคาถึงฐานราก (งอฉากในคานหลังคา ฝังในฐานราก ≥ ld)", "เหล็กยืนต่อเนื่องจากหัวเสาถึงฐานราก (งอฉากใต้แผ่นรองรับคานเหล็กที่หัวเสา ฝังในฐานราก ≥ ld)")
if not any(f_["kind"] != "pile" for f_ in FOOT):                            # pile caps only: the allowable soil pressure row does not apply
    html = re.sub(r"<tr><td class='l'>กำลังรับน้ำหนักดินที่ยอมให้ q,a \(ฐานแผ่\)</td><td>[^<]*</td><td>[^<]*</td></tr>", "<tr><td class='l'>เสาเข็ม (ฐานรากทั้งหมดเป็นฐานเข็ม)</td><td>%s ยาว %g ม. Pa %s กก./ต้น</td><td>ตามผู้ใช้กำหนด (ควรยืนยันด้วยผลทดสอบเข็ม)</td></tr>" % (LOAD.get("pile", "-"), LOAD.get("pile_L", 0), n0(LOAD.get("pile_Pa", 0))), html)
if FIRE.get("on"):                     # fire rating: covers raised to ACI 216.1-14 where larger than the user's values
    html = html.replace("<td>%.1f / %.1f / %.1f ซม.</td><td>ตามผู้ใช้กำหนด</td>" % (MAT["cover_ftg"], MAT["cover"], MAT["cover_slab"]),
        "<td>%.1f / %.1f / %.1f ซม.</td><td>ค่ามากของที่ผู้ใช้กำหนด (เสา-คาน %.1f / พื้น %.1f) กับอัตราทนไฟ %g ชม. (ACI 216.1-14: คาน %.1f, เสา %.1f, พื้น %.1f ซม. ; เสาด้านแคบ ≥ %.1f ซม.)</td>" % (
            MAT["cover_ftg"], MAT["cover"], MAT["cover_slab"], COVER_USER["cover"], COVER_USER["cover_slab"], FIRE["h"], FIRE["beam"], FIRE["col"], FIRE["slab"], FIRE["col_min"]), 1)
html = html.replace("@RBMAT@", (" " + "/".join(_rbm_)) if _rbm_ else "").replace("@OVH@", "%.2f" % LOAD["overhang"]).replace("@SLOPE@", "%g" % LOAD["slope_deg"])
html = html.replace("@GRIDX@", ("%s→%s" % (min(X, key=X.get), max(X, key=X.get))) if X else "-").replace("@GRIDY@", ("%s→%s" % (min(Y, key=Y.get), max(Y, key=Y.get))) if Y else "-")
import html as _hlT
_TOC = []
for lv_, h_ in re.findall(r"<h([12])[^>]*>(.*?)</h[12]>", html, re.S):
    t_ = " ".join(_hlT.unescape(re.sub(r"<[^>]+>", "", h_)).split())
    if not t_ or t_ in ("สารบัญ", "สรุปผลการตรวจสอบ") or not t_[:1].isdigit(): continue
    if lv_ == "2" and not re.match(r"^\d+[A-Z]?\.\d+ ", t_): continue                   # sub-sections: only numbered x.y headings
    if "(ต่อ)" in t_: continue                                                          # continuation page of a member sheet
    if lv_ == "2" and sum(1 for l_, _t in _TOC if l_ == "2" and _t.split(" ")[0].split(".")[0] == t_.split(".")[0]) >= 8: continue
    _TOC.append((lv_, t_))
html = html.replace("@TOC@", "<table><tr><th class='l'>หัวข้อ</th><th>หน้า</th></tr>" + "".join(
    "<tr><td class='l'%s>%s</td><td class='tocpg' data-k='%d'>–</td></tr>" % (" style='padding-left:18px;font-size:92%'" if lv_ == "2" else " style='font-weight:bold'", t_[:90], i_)
    for i_, (lv_, t_) in enumerate(_TOC)) + "</table>", 1)
html = html.replace("<style>", "<style>" + rfonts.face_css(), 1)      # the Thai / Arial-metric fonts shipped in ./fonts, by file address (Windows: no fontconfig)
MONO_RPT = (META.get("rpt_font") == "mono")
if MONO_RPT:                          # setup window › หัวกระดาษ › ฟอนต์รายการคำนวณ = ตัวพิมพ์: Courier text-report look (black, double / dashed rules, no fills)
    _MC = ("body,table,td,th,p,li,div{font-family:%s!important;color:#000!important}body{font-size:9.6pt;line-height:1.38}"
           "h1{font-size:12.5pt;color:#000!important;border:none!important;border-top:0.4pt solid #000!important;border-bottom:0.4pt solid #000!important;padding:2px 0;letter-spacing:.02em}"
           "h2{font-size:11pt;color:#000!important;border:none!important;border-bottom:0.3pt solid #000!important;padding-bottom:1px}h3{font-size:10pt;color:#000!important}"
           "table,table.cs,table.calc{border:none!important;border-collapse:collapse}"
           "th{background:none!important;font-weight:bold;border:none!important;border-top:0.3pt solid #000!important;border-bottom:0.3pt solid #000!important}"
           "td{border:none!important;border-bottom:0.1pt solid #9a9a9a!important}table.calc td{border:none!important}"          # hairline row rules: thin, crisp at any zoom
           "table.calc td.ck,table.calc td.ch{color:#000!important}"
           ".ok{color:#000!important;font-weight:normal}.ng{color:#000!important;text-decoration:underline}.note{color:#000!important}"
           ".box{border:0.4pt solid #000!important}.cover .t1{color:#000!important}svg text{font-family:%s}table.cs{font-size:8.4pt}table.calc{font-size:8.8pt}"
           "hr{border:none;border-top:0.25pt solid #000}" % (rfonts.MONO, rfonts.MONO))
    html = html.replace("</style>", _MC + "</style>", 1)
open(P_DIR + "/report.html", "w", encoding="utf-8").write(html)

# ---------------------------------------------------------------- separate book: wind + seismic only (the same pages as in the full report)
LAT_PDF = P_DIR + "/out/Wind_Seismic_Calculation_Report.pdf"
_LB = re.findall(r"<!--LATB(W?)-->(.*?)<!--LATE-->", html, re.S)
html_lat = None
if (SEISR.get("on") or WINDR.get("on")) and _LB:
    _sum = []
    if SEISR.get("on"):
        _S = SEISR; _sum += [("แผ่นดินไหว: ที่ตั้ง / ประเภทการออกแบบ", "%s / %s" % (" ".join(x_ for x_ in _S.get("loc") or () if x_ and x_ != "*") or "-", _S["sdc"]["cat"])),
                             ("SDS / SD1 ; R / Ie ; Ta", "%.3f / %.3f g ; %g / %g ; %.3f วินาที" % (_S["SDS"], _S["SD1"], _S["R"], _S["Ie"], _S["Ta"])),
                             ("W ; Cs ; V = Cs·W (แต่ละทิศ)", "%s กก. ; %.4f ; <b>%s กก.</b>" % (n0(_S["W"]), _S["Cs"], n0(_S["V"])))]
    if WINDR.get("on"):
        _W = WINDR; _sum += [("ลม: ที่ตั้ง / กลุ่ม ; V", "%s / %s ; %.1f ม./วินาที" % (_W.get("prov") or "-", _W.get("group"), _W["V"])),
                             ("q ; Iw ; Ce", "%.1f กก./ตร.ม. ; %.2f ; %.2f" % (_W["q"], _W["Iw"], _W["Ce"])),
                             ("แรงเฉือนที่ฐาน ลมทิศ X / Y", "<b>%s / %s กก.</b>" % (n0(_W["dir"]["x"]["F"]), n0(_W["dir"]["y"]["F"])))]
    for nm_, R_ in (("การเซจากแผ่นดินไหว", SEISR), ("การเซจากลม", WINDR)):
        if R_.get("on") and R_.get("drift"):
            _dl = [(s_["st"], s_["drift"]) for s_ in (R_.get("stories") or []) if s_.get("drift")] or [(1, R_["drift"])]
            st_, D_ = max(_dl, key=lambda q_: max(q_[1]["dx"], q_[1]["dy"]) / max(q_[1]["lim"], 1e-9))       # governing storey
            _sum.append((nm_ + (" (ชั้นวิกฤต %d)" % st_ if len(_dl) > 1 else ""), "X %.2f / Y %.2f มม. ≤ %.1f มม. %s" % (D_["dx"], D_["dy"], D_["lim"], okc(D_["ok"] and all(q_[1]["ok"] for q_ in _dl)))))
    _heads = [" ".join(_hlT.unescape(re.sub(r"<[^>]+>", "", h_)).split()) for blk_ in _LB for h_ in re.findall(r"<h2[^>]*>(.*?)</h2>", blk_[1], re.S)]
    _front = ("<div class='page'><h1>รายการคำนวณแรงลมและแรงแผ่นดินไหว</h1>"
              "<table><tr><td class='l' style='width:28%%'>โครงการ</td><td class='l'>%s</td></tr><tr><td class='l'>เจ้าของโครงการ</td><td class='l'>%s</td></tr>"
              "<tr><td class='l'>สถานที่</td><td class='l'>%s</td></tr><tr><td class='l'>วิศวกรออกแบบ</td><td class='l'>%s (%s)</td></tr></table>" % (
                  META["project"], META["owner"], META["location"], META["engineer"], META["license"])
              + "<h2>สรุปค่าที่ใช้ออกแบบ</h2><table>" + "".join("<tr><td class='l' style='width:38%%'>%s</td><td class='l'>%s</td></tr>" % r_ for r_ in _sum) + "</table>"
              + "<h2>หัวข้อในเล่มนี้</h2><ul>" + "".join("<li>%s</li>" % h_ for h_ in _heads) + "</ul>"
              + "<p class='note'>เล่มนี้รวมเฉพาะหน้าที่เกี่ยวกับแรงลมและแรงแผ่นดินไหว คัดจากรายการคำนวณรวม (Engineering_Calculation_Report.pdf) — เลขหัวข้อตรงกับเล่มรวม ; "
                "รายการคำนวณชิ้นส่วน (คาน เสา ฐานราก) ที่ใช้แรงเหล่านี้ในการรวมน้ำหนักอยู่ในเล่มรวม</p></div>")
    _parts = [("<div class='page'>%s</div>" % b_) if w_ else b_ for w_, b_ in _LB]
    html_lat = re.sub(r"<body>.*</body>", lambda m_: "<body>" + _front + "\n".join(_parts) + "</body>", html, count=1, flags=re.S)
    open(P_DIR + "/report_lat.html", "w", encoding="utf-8").write(html_lat)
elif os.path.exists(LAT_PDF): os.remove(LAT_PDF)              # wind and seismic both off: no separate book

_HF = rfonts.MONO.replace("'", "") if META.get("rpt_font") == "mono" else "Arial,Liberation Sans,Noto Sans Thai,sans-serif"
import base64 as _b64
_LOGO_F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "stabix_logo_hdr.png")
_LOGO = ('<td rowspan="3" style="width:31mm; padding:0 3mm 0 0; vertical-align:middle; border-right:0.6px solid #c9d3dc;"><img src="data:image/png;base64,%s" style="height:7.2mm; display:block;"></td>'
         % _b64.b64encode(open(_LOGO_F, "rb").read()).decode()) if (META.get("rpt_logo") != "none" and os.path.exists(_LOGO_F)) else ""
def _hv(v):                                       # header value: blank placeholders (dots) shortened so a line never wraps
    v = re.sub(r"\.{6,}", "..............", str(v or "").strip()); return v or ".............."
_eng = _hv(META["engineer"]) + ((" &nbsp;กว. " + _hv(META["license"]).strip("() ")) if str(META.get("license") or "").strip("(). ") else "")
_TD = "padding:0.3mm 0 0.3mm %s; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;" % ("3mm" if _LOGO else "0")
_HLB = "color:#6b7b8c;"
HEADER = ("""<div style="font-family:@HF@; font-size:7.3pt; width:100%; margin:0 15mm 0 18mm; border-bottom:0.8px solid #0b3c5d; padding-bottom:1.2mm; color:#0b3c5d; -webkit-print-color-adjust:exact;">
<table style="width:100%; border-collapse:collapse; table-layout:fixed; font-size:7.3pt;"><colgroup>""" + ('<col style="width:31mm">' if _LOGO else "") + """<col><col style="width:64mm"></colgroup>
<tr>@LOGO@<td style="@TD@ font-weight:bold; font-size:8.6pt;">@DOC@</td><td style="@TD@ text-align:right;"><span style="@LB@">หน้า</span> <b><span class="pageNumber"></span></b> / <span class="totalPages"></span></td></tr>
<tr><td style="@TD@"><span style="@LB@">โครงการ :</span> @PRJ@</td><td style="@TD@ text-align:right;"><span style="@LB@">วันที่ :</span> @DATE@</td></tr>
<tr><td style="@TD@"><span style="@LB@">เจ้าของโครงการ :</span> @OWN@</td><td style="@TD@ text-align:right;"><span style="@LB@">วิศวกรผู้ออกแบบ :</span> @ENG@</td></tr>
</table></div>""").replace("@TD@", _TD).replace("@LB@", _HLB).replace("@DOC@", _hv(META["doc"])).replace("@PRJ@", _hv(META["project"])).replace(
    "@OWN@", _hv(META["owner"])).replace("@DATE@", _hv(META["date"])).replace("@ENG@", _eng)
def _blank(v): return not re.sub(r"[\s.()\-–]", "", str(v or ""))
_nm = "&nbsp;" * 46 if _blank(META["engineer"]) else str(META["engineer"]).strip().strip("()").strip()
_lic = "" if _blank(META["license"]) else str(META["license"]).strip().strip("()").strip()
_grade = {"ภย": "ภาคีวิศวกรโยธา", "สย": "สามัญวิศวกรโยธา", "วย": "วุฒิวิศวกรโยธา"}.get(re.sub(r"[^ก-๙]", "", _lic)[:2], "วิศวกรโยธา")
_SIG = ('<div style="text-align:center; line-height:1.55; color:#000; font-size:7.4pt; white-space:nowrap; margin:0 1mm 4.5mm 0;">ลงชื่อ ' + "." * (24 if META.get("rpt_font") == "mono" else 36) +
        ' วิศวกรผู้ออกแบบ<br><b>( %s )</b><br>%s&nbsp; เลขทะเบียน %s</div>' % ("&nbsp;" * (30 if META.get("rpt_font") == "mono" else 40) if _nm.startswith("&nbsp;") else _nm, _grade, _lic or "." * 16))
FOOTER = ("""<div style="font-family:@HF@; width:100%; margin:0 15mm 0 18mm; display:flex; justify-content:space-between; align-items:flex-end; -webkit-print-color-adjust:exact;">
<div style="font-size:6.5pt; color:#777; padding-bottom:0.5mm;">Engineering_Calculation_Report.pdf</div>""" + _SIG + "</div>")
HEADER, FOOTER = HEADER.replace("@HF@", _HF).replace("@LOGO@", _LOGO), FOOTER.replace("@HF@", _HF)
_BOT = 26                                           # bottom margin (mm): signature block of the designing engineer on every page (= @page bottom in the CSS)
_PH = round((297 - 30 - _BOT) * 96 / 25.4)          # printable height (CSS px) for the one-member-per-page fitting
if META.get("rpt_font") == "mono": HEADER = HEADER.replace("#0b3c5d", "#000").replace("border-bottom:0.8px solid", "border-bottom:0.4pt solid").replace("#6b7b8c", "#444"); FOOTER = FOOTER.replace("#777", "#000")

from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch(executable_path=rcenv.chrome(), args=["--allow-file-access-from-files"])
    pg = br.new_page()
    pg.goto(rcenv.file_uri(P_DIR + "/report.html"), timeout=180000)
    try: pg.wait_for_load_state("networkidle", timeout=120000)          # big reports (many figures) take longer than the 30 s default
    except Exception as _er: print("report: network idle not reached (%s) — printing anyway" % type(_er).__name__)
    # sheets marked .fit1 (one member per page) are scaled down when taller than the printable A4 area ; the PDF is checked and the
    # target tightened until every such sheet starts on its own page and the next sheet starts on the very next page
    pg.emulate_media(media="print"); pg.set_viewport_size({"width": 669, "height": _PH})
    # data tables: the first all-<th> row becomes <thead> → repeated on every page and never left alone at the foot of a page
    pg.evaluate("""() => document.querySelectorAll('table.cs').forEach(t => { if (t.tHead) return; const r = t.rows[0];
        if (!r || r.querySelector('td') || t.rows.length < 2) return; const h = t.createTHead(); h.appendChild(r); })""")
    pg.evaluate("() => document.querySelectorAll('.fit1').forEach((el, i) => el.setAttribute('data-fit', i))")
    import pymupdf as _pm
    nfit = pg.evaluate("() => document.querySelectorAll('.fit1').length")
    PDF_ = P_DIR + "/out/Engineering_Calculation_Report.pdf"
    for fac in (0.92, 0.86, 0.80, 0.74):
        pg.evaluate("""f => document.querySelectorAll('.fit1').forEach(el => { el.style.zoom = ''; const H = f[1] * f[0], h = el.scrollHeight; if (h > H) el.style.zoom = (H / h).toFixed(3); })""", [fac, _PH])
        pg.pdf(path=PDF_, format="A4", print_background=True, display_header_footer=True, header_template=HEADER, footer_template=FOOTER,
               margin=dict(top="27mm", bottom="%dmm" % _BOT, left="18mm", right="15mm"))
        heads = pg.evaluate("() => [...document.querySelectorAll('.fit1 h2')].map(h => h.textContent.trim().slice(0, 40))")
        doc = _pm.open(PDF_); txt = [" ".join(q.get_text().split()) for q in doc]; doc.close()
        _kT = next((k for k, t in enumerate(txt) if "สารบัญ" in t), -1); _kT2 = next((k for k, t in enumerate(txt) if k > _kT and "สรุปผลการตรวจสอบ" in t), _kT)
        pages = [next((k for k, t in enumerate(txt) if k > _kT2 and " ".join(h.split()) in t), None) for h in heads]      # skip the contents / summary pages
        if all(a is not None for a in pages) and all(b - a == 1 for a, b in zip(pages, pages[1:])): break
        print("fit1: sheets overflow at factor %.2f -> tighten" % fac)
    doc = _pm.open(PDF_); txt = [" ".join(q.get_text().split()) for q in doc]; doc.close()
    kT = next((k for k, t in enumerate(txt) if "สารบัญ" in t), 0)
    kS = next((k for k in range(kT, len(txt)) if "สรุปผลการตรวจสอบ" in txt[k]), kT)        # the contents may run over two pages: search after the summary page
    tpg = []
    for lv_, t_ in _TOC:
        key_ = " ".join(t_.split())[:34]
        tpg.append(next((k + 1 for k in range(max(kT, kS) + 1, len(txt)) if key_ in txt[k]), None))
    pg.evaluate("ps => document.querySelectorAll('.tocpg').forEach(td => { const v = ps[+td.dataset.k]; td.textContent = v ? String(v) : '–'; })", tpg)
    if not NG_ALL:
        pg.pdf(path=PDF_, format="A4", print_background=True, display_header_footer=True, header_template=HEADER, footer_template=FOOTER,
               margin=dict(top="27mm", bottom="%dmm" % _BOT, left="18mm", right="15mm"))
    if NG_ALL:                                # second pass: the summary table gets the page where each NG member is first shown after the summary page
        k0 = next((k for k, t in enumerate(txt) if "สรุปผลการตรวจสอบ" in t), 0)
        k0 = next((k - 1 for k in range(k0 + 1, len(txt)) if "1. ข้อกำหนดการออกแบบ" in txt[k]), k0)          # last page of the summary (it may run over pages)
        import re as _re, html as _hl
        HEADS_ = [" ".join(_hl.unescape(_re.sub(r"<[^>]+>", "", h_)).split())[:28] for h_ in _re.findall(r"<h[12][^>]*>(.*?)</h[12]>", html, _re.S)]
        HEADS_ = [h_ for h_ in HEADS_ if h_[:1].isdigit()]
        GEN = {"anchor", "brace", "sys", "drift", "driftW", "flat"}
        def _find(n_):
            hd = next((h_ for h_ in HEADS_ if h_.startswith(n_["sec"] + ".") or h_.startswith(n_["sec"] + " ")), None) or {"9S": "ความเหนียวพิเศษ (SMF, R = 8)"}.get(n_["sec"])    # the section's own heading text
            k1 = next((k for k in range(k0 + 1, len(txt)) if hd and hd in txt[k]), k0 + 1)                                    # first page of the report section
            if n_["id"] in GEN or n_["cat"] in ("rsteel", "upl", "brace"): return k1 + 1
            return next((k + 1 for k in range(k1, len(txt)) if n_["id"] in txt[k]), k1 + 1)
        pgs = [_find(n_) for n_ in NG_ALL]
        pg.evaluate("ps => document.querySelectorAll('.ngpg').forEach(td => { const v = ps[+td.dataset.k]; td.textContent = v ? String(v) : '–'; })", pgs)
        pg.pdf(path=PDF_, format="A4", print_background=True, display_header_footer=True, header_template=HEADER, footer_template=FOOTER,
               margin=dict(top="27mm", bottom="%dmm" % _BOT, left="18mm", right="15mm"))
    if html_lat:
        pg.goto(rcenv.file_uri(P_DIR + "/report_lat.html"), timeout=180000)
        try: pg.wait_for_load_state("networkidle", timeout=120000)
        except Exception: pass
        pg.emulate_media(media="print")
        pg.evaluate("""() => document.querySelectorAll('table.cs').forEach(t => { if (t.tHead) return; const r = t.rows[0];
            if (!r || r.querySelector('td') || t.rows.length < 2) return; const h = t.createTHead(); h.appendChild(r); })""")
        pg.pdf(path=LAT_PDF, format="A4", print_background=True, display_header_footer=True, header_template=HEADER.replace(META["doc"], "รายการคำนวณแรงลมและแรงแผ่นดินไหว", 1),
               footer_template=FOOTER.replace("Engineering_Calculation_Report.pdf", "Wind_Seismic_Calculation_Report.pdf"), margin=dict(top="27mm", bottom="%dmm" % _BOT, left="18mm", right="15mm"))
    br.close()
print("done")
