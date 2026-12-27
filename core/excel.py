# -*- coding: utf-8 -*-
import os as _os_pd; P_DIR = _os_pd.environ.get("RC_PROJ_DIR") or _os_pd.path.dirname(_os_pd.path.abspath(__file__))   # project folder: env RC_PROJ_DIR or this script's folder
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as CL
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.comments import Comment
from engine import *
from pile_catalog import PILE_CAT
from qto import ROOF_AREA_SLOPE
from qto import QTO, SUM, STEEL_W

wb = Workbook()
FN = "Arial"
fT = Font(name=FN, bold=True, size=13, color="0B3C5D"); fH = Font(name=FN, bold=True, size=9.5, color="FFFFFF")
fB = Font(name=FN, size=9.5); fBb = Font(name=FN, size=9.5, bold=True); fIn = Font(name=FN, size=9.5, color="0000FF")
fLink = Font(name=FN, size=9.5, color="008000")
HF = PatternFill("solid", fgColor="0B3C5D"); YF = PatternFill("solid", fgColor="FFF9C4"); GF = PatternFill("solid", fgColor="E8EEF4")
SF = PatternFill("solid", fgColor="DDEBF7")
th = Side(style="thin", color="999999"); BR = Border(left=th, right=th, top=th, bottom=th)
CEN = Alignment(horizontal="center", vertical="center", wrap_text=True)

def hdr(ws, r, cols, widths=None):
    for i, c in enumerate(cols, 1):
        x = ws.cell(r, i, c); x.font = fH; x.fill = HF; x.alignment = CEN; x.border = BR
    ws.row_dimensions[r].height = 30
    if widths:
        for i, w in enumerate(widths, 1): ws.column_dimensions[CL(i)].width = w
import re as _re_e
def _empty_sum(v):
    """SUM over an empty block (no rows of that kind, e.g. no slabs: SUM(I6:I5)) is a self-reference / #VALUE! in Excel → 0"""
    if not (isinstance(v, str) and v.startswith("=") and "SUM(" in v): return v
    def f(m): return "0" if m.group(1) == m.group(3) and int(m.group(4)) < int(m.group(2)) else m.group(0)
    return _re_e.sub(r"SUM\(\$?([A-Z]{1,3})\$?(\d+):\$?([A-Z]{1,3})\$?(\d+)\)", f, v)
def put(ws, r, c, v, fmt=None, font=None, fill=None, al=None):
    x = ws.cell(r, c, _empty_sum(v)); x.border = BR; x.font = font or fB
    if fmt: x.number_format = fmt
    if fill: x.fill = fill
    if al: x.alignment = al
    return x
def title(ws, t, sub=None):
    ws["A1"] = t; ws["A1"].font = fT
    ws["A2"] = sub or ("โครงการ: %s | เจ้าของ: %s | วิศวกร: %s (%s)" % (META["project"], META["owner"], META["engineer"], META["license"]))
    ws["A2"].font = Font(name=FN, size=9, italic=True, color="555555")

# ================================================================ Ref table
ref = wb.active; ref.title = "Ref_Thai_Steel_Table"
title(ref, "ตารางอ้างอิงน้ำหนักเหล็กเส้น มอก. 20/24 และเหล็กรูปพรรณกลวง มอก. 107")
hdr(ref, 4, ["รหัส", "ชนิด", "ขนาด (มม.)", "น้ำหนัก (กก./ม.)", "พื้นที่หน้าตัด (ตร.ซม.)", "มาตรฐาน"], [16, 22, 12, 16, 18, 16])
REF_ROWS = [("RB6", "เหล็กกลม SR24", 6, 0.222, 0.283, "มอก. 20"), ("RB9", "เหล็กกลม SR24", 9, 0.499, 0.636, "มอก. 20"), ("RB12", "เหล็กกลม SR24", 12, 0.888, 1.131, "มอก. 20"),
            ("DB12", "เหล็กข้ออ้อย SD%d" % (MAT["fy"] / 100), 12, 0.888, 1.131, "มอก. 24"), ("DB16", "เหล็กข้ออ้อย SD%d" % (MAT["fy"] / 100), 16, 1.578, 2.011, "มอก. 24"),
            ("DB20", "เหล็กข้ออ้อย SD%d" % (MAT["fy"] / 100), 20, 2.466, 3.142, "มอก. 24"), ("DB25", "เหล็กข้ออ้อย SD%d" % (MAT["fy"] / 100), 25, 3.853, 4.909, "มอก. 24"),
            ] + [(k, "เหล็กรูปพรรณ (คำนวณจากหน้าตัด ρ 7,850)", None, w, round(w / 0.785, 2), "มอก. 107") for k, w in sorted(STEEL_W.items())]
for i, row in enumerate(REF_ROWS):
    for j, v in enumerate(row):
        put(ref, 5 + i, j + 1, v, "0.000" if j in (3, 4) else None, fIn if j in (3, 4) else None)
REF_RANGE = "Ref_Thai_Steel_Table!$A$5:$D$%d" % (4 + len(REF_ROWS))
def W(code_cell): return "VLOOKUP(%s,%s,4,FALSE)" % (code_cell, REF_RANGE)

# ================================================================ 01 waste & rates
ws1 = wb.create_sheet("01_Waste_and_UnitRates", 0)
title(ws1, "01 ตารางควบคุมเกณฑ์ % เผื่อวัสดุ และค่าดำเนินการ/กำไร (Factor F) – แก้ค่าในช่องสีเหลือง")
hdr(ws1, 4, ["รหัส", "ประเภทวัสดุ", "% เผื่อวัสดุ", "หมายเหตุ"], [12, 40, 14, 58])
WASTE = [("CON", "คอนกรีตโครงสร้าง %g ksc / คอนกรีตทับหน้า" % MAT["fc"], 0.05, "มาตรฐานงานก่อสร้างไทย 5%"),
         ("LEAN", "คอนกรีตหยาบ", 0.05, ""), ("SAND", "ทรายหยาบรองพื้น", 0.10, "รวมการยุบตัวจากการบดอัด"),
         ("FORM", "ไม้แบบ (พื้นที่สัมผัส)", 0.10, "ตามผู้ใช้ยืนยัน 10%"),
         ("RB6", "เหล็ก RB6", 0.07, ""), ("RB9", "เหล็ก RB9", 0.07, ""), ("RB12", "เหล็ก RB12", 0.07, ""), ("DB12", "เหล็ก DB12", 0.07, ""),
         ("DB16", "เหล็ก DB16", 0.07, ""), ("DB20", "เหล็ก DB20 ขึ้นไป", 0.07, ""),
         ("STEEL", "เหล็กรูปพรรณ (เหล็กกล่อง)", 0.06, "5–7%"), ("PLANK", "แผ่นพื้นสำเร็จรูป", 0.03, ""),
         ("MESH", "Wire mesh", 0.05, "รวมระยะทาบ"), ("PILE", "เสาเข็ม (ต้น)", 0.00, "นับจำนวนต้น ไม่คิดเผื่อ"), ("BOLT", "สลักเกลียว/พุก (ตัว)", 0.00, "นับจำนวนตัว ไม่คิดเผื่อ"), ("EXC", "งานดิน (ขุด/ถมกลับ)", 0.00, "ปริมาณตามแบบ")]
_PW = (PAR.get("waste") or {}) if isinstance(PAR, dict) else {}
WASTE = [(k, nm, float(_PW[k]) if k in _PW else v, nt + (" (ตั้งค่าจากหน้าโมเดล 3D)" if k in _PW else "")) for k, nm, v, nt in WASTE]
WROW = {}
for i, (k, nm, v, nt) in enumerate(WASTE):
    r = 5 + i; WROW[k] = r
    put(ws1, r, 1, k); put(ws1, r, 2, nm); put(ws1, r, 3, v, "0.0%", fIn, YF); put(ws1, r, 4, nt)
r0 = 5 + len(WASTE) + 2
ws1.cell(r0, 1, "ค่าดำเนินการ กำไร และภาษี").font = fT
hdr(ws1, r0 + 1, ["รหัส", "รายการ", "ค่า", "คำอธิบาย"])
CTRL = [("MODE", "รูปแบบการคิด (OP หรือ F)", "F", "OP = คิด % ค่าดำเนินการและกำไร + VAT แยก ; F = ใช้ตัวคูณ Factor F (รวม VAT แล้ว)"),
        ("OP", "% ค่าดำเนินการและกำไร (Overhead & Profit)", 0.12, "ใช้เมื่อ MODE = OP"),
        ("FF", "ค่า Factor F ที่ใช้", 1.27, "ใช้เมื่อ MODE = F (เลือกจากตารางอ้างอิงด้านล่างตามมูลค่างานต้นทุน)"),
        ("VAT", "ภาษีมูลค่าเพิ่ม", 0.07, "ใช้เมื่อ MODE = OP")]
_PC = (PAR.get("cost") or {}) if isinstance(PAR, dict) else {}
CTRL = [(k, nm, (str(_PC[k]) if k == "MODE" else float(_PC[k])) if k in _PC else v, nt) for k, nm, v, nt in CTRL]
CROW = {}
for i, (k, nm, v, nt) in enumerate(CTRL):
    r = r0 + 2 + i; CROW[k] = r
    put(ws1, r, 1, k); put(ws1, r, 2, nm)
    put(ws1, r, 3, v, None if k == "MODE" else ("0.0%" if k in ("OP", "VAT") else "0.0000"), fIn, YF, CEN)
    put(ws1, r, 4, nt)
dv = DataValidation(type="list", formula1='"OP,F"', allow_blank=False); ws1.add_data_validation(dv); dv.add("C%d" % CROW["MODE"])
r1 = r0 + 2 + len(CTRL) + 1
ws1.cell(r1, 1, "ตารางอ้างอิง Factor F งานก่อสร้างอาคาร (ค่าโดยประมาณ – ต้องตรวจสอบกับตาราง Factor F ของกรมบัญชีกลางฉบับปัจจุบันก่อนใช้งานจริง)").font = fBb
hdr(ws1, r1 + 1, ["ลำดับ", "ค่างานต้นทุน (บาท) ไม่เกิน", "Factor F (โดยประมาณ)", "เงื่อนไข"])
FFT = [(500000, 1.3000), (1000000, 1.2900), (2000000, 1.2800), (5000000, 1.2650), (10000000, 1.2450), (20000000, 1.2300)]
for i, (v, f) in enumerate(FFT):
    put(ws1, r1 + 2 + i, 1, i + 1); put(ws1, r1 + 2 + i, 2, v, "#,##0"); put(ws1, r1 + 2 + i, 3, f, "0.0000", fIn)
    put(ws1, r1 + 2 + i, 4, "เงินล่วงหน้า 0%, เงินประกันผลงาน 0%, ดอกเบี้ยเงินกู้ ~6%, VAT 7% (รวมใน F)")
rL = r1 + 2 + len(FFT) + 1
ws1.cell(rL, 1, "หมายเหตุ / Legend").font = fBb
ws1.cell(rL + 1, 1, "ช่องสีเหลือง + ตัวอักษรสีน้ำเงิน = ค่าที่ผู้ใช้แก้ได้ ; ตัวเลขสีดำ = สูตรคำนวณ ; สีเขียว = ลิงก์ข้ามชีต").font = fB
ws1.cell(rL + 2, 1, "% เผื่อวัสดุ: ใช้เกณฑ์มาตรฐานงานก่อสร้างไทยตามที่ผู้ใช้ยืนยัน (คอนกรีต 5%, เหล็กเสริมทุกขนาด 7%, ไม้แบบ 10%, เหล็กรูปพรรณ 6%)").font = fB
def WREF(k): return "'01_Waste_and_UnitRates'!$C$%d" % WROW[k]
def CREF(k): return "'01_Waste_and_UnitRates'!$C$%d" % CROW[k]

# ================================================================ 02 footing
ws2 = wb.create_sheet("02_Footing_Backup")
title(ws2, "02 วิธีคิดถอดปริมาณงานฐานรากและเสาตอม่อ (ทีละฐาน)")
ws2["A3"] = "ระยะหุ้มฐานราก (ม.)"; ws2["D3"] = MAT["cover_ftg"] / 100; ws2["D3"].font = fIn; ws2["D3"].fill = YF
ws2["F3"] = "ระยะหุ้มตอม่อ (ม.)"; ws2["H3"] = MAT["cover"] / 100; ws2["H3"].font = fIn; ws2["H3"].fill = YF
ws2["J3"] = "ระยะเผื่อขุดข้างละ (ม.)"; ws2["M3"] = 0.25; ws2["M3"].font = fIn; ws2["M3"].fill = YF
ws2["O3"] = "ระยะเรียงปลอก/ชนิดปลอก กำหนดรายต้นในคอลัมน์ AD–AE"
cols2 = ["ฐาน/เสา", "ชนิด", "B (ม.)", "L (ม.)", "t (ม.)", "Df (ม.)", "ขุดดิน (ลบ.ม.)", "ทราย 5ซม. (ลบ.ม.)", "คอนกรีตหยาบ 5ซม. (ลบ.ม.)",
         "คอนกรีตฐาน (ลบ.ม.)", "ไม้แบบฐาน (ตร.ม.)", "จำนวนเหล็ก/ทิศ", "เหล็ก", "ยาว/เส้น (ม.)", "น้ำหนักเหล็กฐาน (กก.)",
         "ตอม่อ b (ม.)", "ตอม่อสูง (ม.)", "คอนกรีตตอม่อ (ลบ.ม.)", "ไม้แบบตอม่อ (ตร.ม.)", "เหล็กยืน (เส้น)", "เหล็กยืน", "ยาว/เส้น (ม.)",
         "น.น.เหล็กยืน (กก.)", "ปลอก (ตัว)", "ยาว/ตัว (ม.)", "น.น.ปลอก (กก.)", "ตอม่อใต้ดิน (ลบ.ม.)", "ดินถมกลับ (ลบ.ม.)",
         "ตอม่อ h (ม.)", "ระยะปลอก (ม.)", "ปลอก", "เสาเข็ม (ต้น)",
         "พื้นที่ฐาน A (ตร.ม.)", "เส้นรอบรูป (ม.)", "ยาวเฉลี่ยแนว X (ม.)", "ยาวเฉลี่ยแนว Y (ม.)", "ชนิด/ขนาดเข็ม", "ยาวเข็ม (ม.)", "เหล็กบน X (เส้น)", "เหล็กบน Y (เส้น)", "เหล็กบน", "น.น.เหล็กบน (กก.)", "เหล็กรัดรอบ (รอบ)", "เหล็กรัดรอบ", "ยาว/รอบ (ม.)", "น.น.รัดรอบ (กก.)", "ตะกร้อ U แนว X (เส้น)", "ตะกร้อ U แนว Y (เส้น)", "ตะกร้อ", "ยาว U (ม.)", "น.น.ตะกร้อ U (กก.)", "ปลอกตะกร้อ (ชั้น×2 ชุด)", "ยาวปลอกนอก+ข้าวหลามตัด (ม.)", "น.น.ปลอกตะกร้อ RB9 (กก.)", "วงปิด # แนว X (วง)", "วงปิด # แนว Y (วง)", "ยาว/วง (ม.)", "น.น.วงปิด (กก.)"]
hdr(ws2, 5, cols2, [9, 7] + [10] * (len(cols2) - 2))
ws2["AG4"] = "ฐานเข็ม 3/7 ต้นเป็นรูปตัดมุม (สามเหลี่ยม/หกเหลี่ยม): คอนกรีต ทราย หยาบ ไม้แบบ คิดจากพื้นที่และเส้นรอบรูปจริง ; ความยาวเหล็กใช้ความยาวเฉลี่ย"
r = 6
def zone_f(Lc, sc, q):
    """stirrup / tie count: closer spacing se over le at both ends (มยผ. 1301/1302-61 ข้อ 5.2.7, = qto.nzone)"""
    se, le = q.get("se"), q.get("le") or 0.0
    if se: return "=IF({se}<{s},2*ROUNDUP(MIN({le},{L}/2)/{se}-0.000000001,0)+ROUNDUP(MAX({L}-2*{le},0)/{s}-0.000000001,0)+1,ROUNDUP({L}/{s},0)+1)".format(se=round(se, 4), le=round(le, 4), L=Lc, s=sc)
    return "=ROUNDUP({L}/{s},0)+1".format(L=Lc, s=sc)
for qf, qp in zip(QTO["footing"], QTO["pedestal"]):
    v = [qf["id"], qf["type"], qf["B"], qf.get("L", qf["B"]), qf["t"], DTOP + qf["t"]]
    for j, x in enumerate(v): put(ws2, r, j + 1, x, "0.00" if j > 1 else None, fIn if j > 1 else None)
    put(ws2, r, 33, round(qf.get("A", qf["B"] * qf["L"]), 4), "0.000", fIn); put(ws2, r, 34, round(qf.get("per", 2 * (qf["B"] + qf["L"])), 4), "0.000", fIn)
    put(ws2, r, 35, round(qf.get("Be", qf["B"]), 4), "0.000", fIn); put(ws2, r, 36, round(qf.get("Le", qf["L"]), 4), "0.000", fIn)
    F_ = {7: "=(C{r}+2*$M$3)*(D{r}+2*$M$3)*F{r}", 8: "=AG{r}*0.05", 9: "=AG{r}*0.05", 10: "=AG{r}*E{r}",
          11: "=AH{r}*E{r}"}
    for c, f in F_.items(): put(ws2, r, c, f.format(r=r), "0.000")
    _db = qf.get("db", 12); _ny = qf.get("nbar_y", qf["nbar"])
    put(ws2, r, 12, 0 if qf.get("nUx", 0) + qf.get("nUy", 0) + qf.get("nLx", 0) + qf.get("nLy", 0) > 0 else qf["nbar"], "0", fIn); put(ws2, r, 13, "DB%d" % _db, None, fIn)
    put(ws2, r, 14, "=AI{r}-2*$D$3+2*{hk}".format(r=r, hk=round(qf.get("hkm", 12 * _db / 1000), 4)), "0.000")
    put(ws2, r, 39, qf.get("ntx", 0), "0", fIn); put(ws2, r, 40, qf.get("nty", 0), "0", fIn); put(ws2, r, 41, "DB%d" % qf.get("dbt", 12), None, fIn)
    put(ws2, r, 42, "=(AM{r}*(AI{r}-2*$D$3+2*12*{d}/1000)+AN{r}*(AJ{r}-2*$D$3+2*12*{d}/1000))*{w}".format(r=r, d=qf.get("dbt", 12), w=W("AO%d" % r)), "0.00")
    put(ws2, r, 43, qf.get("nring", 0), "0", fIn); put(ws2, r, 44, "RB%d" % qf.get("dbr", 9) if qf.get("dbr", 9) == 9 else "DB%d" % qf.get("dbr"), None, fIn)
    put(ws2, r, 45, "=IF(AQ{r}>0,AH{r}-8*$D$3+40*{d}/1000,0)".format(r=r, d=qf.get("dbr", 9)), "0.000")
    put(ws2, r, 46, "=AQ{r}*AS{r}*{w}".format(r=r, w=W("AR%d" % r)), "0.00")
    _bk = qf.get("nUx", 0) + qf.get("nUy", 0) > 0
    put(ws2, r, 47, qf.get("nUx", 0), "0", fIn); put(ws2, r, 48, qf.get("nUy", 0), "0", fIn); put(ws2, r, 49, "DB%d" % qf.get("dbk", 12), None, fIn)
    _nU = qf.get("nUx", 0) + qf.get("nUy", 0); put(ws2, r, 50, round((qf.get("nUx", 0) * qf.get("LUx", 0.0) + qf.get("nUy", 0) * qf.get("LUy", 0.0)) / _nU, 4) if _nU else 0, "0.000", fIn)
    put(ws2, r, 51, "=(AU{r}+AV{r})*AX{r}*{w}".format(r=r, w=W("AW%d" % r)), "0.00")
    put(ws2, r, 52, qf.get("ntie_b", 0), "0", fIn); put(ws2, r, 53, round(qf.get("Lt1", 0.0) + qf.get("Lt2", 0.0), 3), "0.000", fIn)
    put(ws2, r, 54, "=AZ{r}*BA{r}*{w}".format(r=r, w=W('"RB9"')), "0.00")
    _lp = qf.get("nLx", 0) + qf.get("nLy", 0) > 0
    put(ws2, r, 55, qf.get("nLx", 0), "0", fIn); put(ws2, r, 56, qf.get("nLy", 0), "0", fIn)
    put(ws2, r, 57, round((qf.get("nLx", 0) * qf.get("LLx", 0.0) + qf.get("nLy", 0) * qf.get("LLy", 0.0)) / max(qf.get("nLx", 0) + qf.get("nLy", 0), 1), 4), "0.000", fIn)
    put(ws2, r, 58, "=(BC{r}+BD{r})*BE{r}*{w}".format(r=r, w=W("M%d" % r)), "0.00")
    put(ws2, r, 15, "=(L{r}*N{r}+{ny}*(AJ{r}-2*$D$3+2*{hk}))*{w}+AP{r}+AT{r}+AY{r}+BB{r}+BF{r}".format(r=r, ny=0 if (_bk or _lp) else _ny, hk=round(qf.get("hkm", 12 * _db / 1000), 4), w=W("M%d" % r)), "0.00")
    put(ws2, r, 16, qp["b"], "0.00", fIn); put(ws2, r, 17, round(qp["h"], 3), "0.00", fIn)
    put(ws2, r, 32, qf["npile"], "0", fIn); put(ws2, r, 37, qf.get("pile") or "-", None, fIn); put(ws2, r, 38, qf.get("pL") or 0, "0.0", fIn)
    put(ws2, r, 29, qp["hh"], "0.00", fIn); put(ws2, r, 30, qp["ts"], "0.000", fIn); put(ws2, r, 31, "RB%d" % qp["td"], None, fIn)
    put(ws2, r, 18, "=P{r}*AC{r}*Q{r}".format(r=r), "0.000"); put(ws2, r, 19, "=2*(P{r}+AC{r})*Q{r}".format(r=r), "0.000")
    put(ws2, r, 20, qp["n"], "0", fIn); put(ws2, r, 21, "DB%d" % qp["db"], None, fIn)
    put(ws2, r, 22, "=Q{r}+0.30+40*{d}/1000".format(r=r, d=qp["db"]), "0.000")
    put(ws2, r, 23, "=T{r}*V{r}*{w}".format(r=r, w=W("U%d" % r)), "0.00")
    put(ws2, r, 24, zone_f("Q%d" % r, "AD%d" % r, qp), "0")
    put(ws2, r, 25, "=2*((P{r}-2*$H$3)+(AC{r}-2*$H$3))+2*0.075".format(r=r), "0.000")
    put(ws2, r, 26, "=X{r}*Y{r}*VLOOKUP(AE{r},{rg},4,FALSE)".format(r=r, rg=REF_RANGE), "0.00")
    put(ws2, r, 27, "=P{r}*AC{r}*(F{r}-E{r}-0.10)".format(r=r), "0.000")
    put(ws2, r, 28, "=G{r}-J{r}-H{r}-I{r}-AA{r}".format(r=r), "0.000")
    r += 1
FT2 = r
put(ws2, r, 1, "รวม", font=fBb, fill=GF); put(ws2, r, 32, "=SUM(AF6:AF%d)" % (r - 1), "0", fBb, GF)
for c in list(range(7, 12)) + [15, 18, 19, 23, 26, 27, 28, 42, 46, 51, 54, 58]:
    put(ws2, r, c, "=SUM(%s6:%s%d)" % (CL(c), CL(c), r - 1), "#,##0.00", fBb, GF)
ws2.cell(r + 1, 23, "DB12").font = fBb; put(ws2, r + 1, 24, '=SUMIF(U6:U%d,"DB12",W6:W%d)' % (r - 1, r - 1), "#,##0.00", fBb)
ws2.cell(r + 2, 23, "DB16").font = fBb; put(ws2, r + 2, 24, '=SUMIF(U6:U%d,"DB16",W6:W%d)' % (r - 1, r - 1), "#,##0.00", fBb)
ws2.cell(r + 3, 23, "DB20").font = fBb; put(ws2, r + 3, 24, '=SUMIF(U6:U%d,"DB20",W6:W%d)' % (r - 1, r - 1), "#,##0.00", fBb)
ws2.cell(r + 5, 1, "สูตร: ขุดดิน = (B+2x0.25)(L+2x0.25)Df ; เหล็กฐาน = n_x(B − 2·cover + 2x12db) + n_y(L − 2·cover + 2x12db) ; เหล็กยืนตอม่อ = h + งอฉากฐาน 0.30 + ระยะทาบ 40db ; ดินถมกลับ = ขุด − ฐาน − ทราย − คอนกรีตหยาบ − ตอม่อใต้ดิน").font = fB
ws2.freeze_panes = "C6"

# ================================================================ 02b strap beams (ฐานคานเชื่อม)
FT2b = None
if QTO["strap"]:
    ws2b = wb.create_sheet("02b_Strap_Backup")
    title(ws2b, "02b วิธีคิดถอดปริมาณงานคานเชื่อมฐานราก (Strap beam) — ทีละคาน")
    ws2b["A3"] = "ส่วนคานระหว่างฐาน Lclr = ศูนย์เสาถึงแนวเขต + l − ความยาวฐานขอบ − ครึ่งฐานใน ; ส่วนเหนือหลังฐาน = (h − t ฐานขอบ) ; ท้องคานเสมอท้องฐานขอบ"; ws2b["A3"].font = Font(name=FN, size=9, italic=True, color="555555")
    hdr(ws2b, 5, ["คาน", "จากเสา", "ถึงเสา", "b (ม.)", "h (ม.)", "l ศูนย์-ศูนย์ (ม.)", "ศูนย์เสาถึงแนวเขต (ม.)", "ฐานขอบตามแนวคาน (ม.)", "t ฐานขอบ (ม.)", "ฐานในตามแนวคาน (ม.)",
                  "Lclr (ม.)", "ส่วนเหนือหลังฐาน (ม.)", "คอนกรีต (ลบ.ม.)", "ไม้แบบ (ตร.ม.)", "ลึกขุด (ม.)", "ขุดดิน (ลบ.ม.)", "คอนกรีตหยาบ (ลบ.ม.)", "ทราย (ลบ.ม.)", "ดินถมกลับ (ลบ.ม.)",
                  "เหล็กบน (เส้น)", "ขนาด", "ยาว/เส้น (ม.)", "น้ำหนัก (กก.)", "เหล็กล่าง (เส้น)", "ขนาด", "ยาว/เส้น (ม.)", "น้ำหนัก (กก.)", "ปลอก @ (ม.)", "จำนวนปลอก", "ยาว/ปลอก (ม.)", "RB9 (กก.)"],
        [9, 8, 8, 7, 7, 9, 10, 10, 8, 10, 9, 10, 10, 10, 8, 10, 10, 9, 10, 8, 7, 9, 10, 8, 7, 9, 10, 8, 8, 9, 10])
    r = 6
    for q in QTO["strap"]:
        for c_, v_ in enumerate([q["id"], q["frm"], q["to"]], 1): put(ws2b, r, c_, v_)
        for c_, v_ in zip(range(4, 11), [q["b"], q["h"], q["l"], q["cdist"], q["a1"], q["t1"], q["a2"]]): put(ws2b, r, c_, round(v_, 3), "0.000", fIn, YF)
        F_ = lambda t_: t_.format(r=r, rg=REF_RANGE)
        put(ws2b, r, 11, F_("=MAX(G{r}+F{r}-H{r}-J{r}/2,0)"), "0.000"); put(ws2b, r, 12, F_("=MAX(E{r}-I{r},0)"), "0.000")
        put(ws2b, r, 13, F_("=D{r}*(E{r}*K{r}+L{r}*(H{r}+J{r}/2))"), "0.000"); put(ws2b, r, 14, F_("=2*E{r}*K{r}+2*L{r}*(H{r}+J{r}/2)"), "0.000")
        put(ws2b, r, 15, round(q["dexc"], 3), "0.000", fIn, YF); put(ws2b, r, 16, F_("=(D{r}+0.5)*K{r}*O{r}"), "0.000")
        put(ws2b, r, 17, F_("=D{r}*K{r}*0.05"), "0.000"); put(ws2b, r, 18, F_("=D{r}*K{r}*0.05"), "0.000"); put(ws2b, r, 19, F_("=P{r}-D{r}*E{r}*K{r}-Q{r}-R{r}"), "0.000")
        put(ws2b, r, 20, q["n_top"], "0", fIn, YF); put(ws2b, r, 21, "DB%d" % q["db_top"], None, fIn, YF)
        put(ws2b, r, 22, F_("=G{r}+F{r}+0.30-0.075+12*VLOOKUP(U{r},{rg},3,FALSE)/1000"), "0.000"); put(ws2b, r, 23, F_("=T{r}*V{r}*VLOOKUP(U{r},{rg},4,FALSE)"), "0.00")
        put(ws2b, r, 24, q["n_bot"], "0", fIn, YF); put(ws2b, r, 25, "DB%d" % q["db_bot"], None, fIn, YF)
        put(ws2b, r, 26, F_("=G{r}+F{r}+0.30-0.075"), "0.000"); put(ws2b, r, 27, F_("=X{r}*Z{r}*VLOOKUP(Y{r},{rg},4,FALSE)"), "0.00")
        put(ws2b, r, 28, round(q["s_st"], 3), "0.000", fIn, YF); put(ws2b, r, 29, F_("=ROUNDUP(F{r}/AB{r},0)+1"), "0")
        put(ws2b, r, 30, F_("=2*((D{r}-0.08)+(E{r}-0.08))+2*0.075"), "0.000"); put(ws2b, r, 31, F_('=AC{r}*AD{r}*VLOOKUP("RB9",{rg},4,FALSE)'), "0.00")
        r += 1
    FT2b = r
    put(ws2b, r, 1, "รวม", font=fBb, fill=GF)
    for c_ in [13, 14, 16, 17, 18, 19, 23, 27, 31]: put(ws2b, r, c_, "=SUM(%s6:%s%d)" % (CL(c_), CL(c_), r - 1), "#,##0.00", fBb, GF)
    STRAP_DB = sorted(set([q["db_top"] for q in QTO["strap"]] + [q["db_bot"] for q in QTO["strap"]])); STRAP_DBROW = {}
    for k_, d_ in enumerate(STRAP_DB):
        rr = r + 1 + k_; STRAP_DBROW[d_] = rr; ws2b.cell(rr, 22, "DB%d" % d_).font = fBb
        put(ws2b, rr, 23, '=SUMIF(U6:U{e},"DB{d}",W6:W{e})+SUMIF(Y6:Y{e},"DB{d}",AA6:AA{e})'.format(e=r - 1, d=d_), "#,##0.00", fBb)
    ws2b.cell(r + 2 + len(STRAP_DB), 1, "สูตร: เหล็กบนยาว = ศูนย์เสาถึงแนวเขต + l + 0.30 − ระยะหุ้มปลาย 0.075 + งอฉาก 12db ; เหล็กล่างไม่งอ ; ปลอก RB9 2 ขา = ROUNDUP(l/s)+1 ; ขุดดิน = (b + 0.50)·Lclr·ความลึกถึงท้องคาน + 0.10").font = fB
    ws2b.freeze_panes = "D6"

# ================================================================ 03 column
ws3 = wb.create_sheet("03_Column_Backup")
title(ws3, "03 วิธีคิดถอดปริมาณงานเสาชั้น 1 (ทีละต้น)")
ws3["A3"] = "ระยะหุ้ม (ม.)"; ws3["C3"] = MAT["cover"] / 100; ws3["C3"].font = fIn; ws3["C3"].fill = YF
ws3["E3"] = "ระยะเรียงปลอก/ชนิดปลอก กำหนดรายต้นในคอลัมน์ Q–R"
cols3 = ["เสา", "Type", "b (ม.)", "h (ม.)", "ความสูงชั้น H (ม.)", "ลึกคานหลังคา (ม.)", "สูงสุทธิ (ม.)", "คอนกรีต (ลบ.ม.)", "ไม้แบบ (ตร.ม.)",
         "เหล็กยืน (เส้น)", "เหล็กยืน", "ยาว/เส้น (ม.) = H+0.30", "น.น.เหล็กยืน (กก.)", "ปลอก (ตัว)", "ยาว/ตัว (ม.)", "น.น.ปลอก (กก.)", "ระยะปลอก (ม.)", "ปลอก"]
hdr(ws3, 5, cols3, [8, 7] + [11] * 16)
r = 6
def _tie_x(q, r):
    """+ crossties / diamond / inner hoops of a tie set (engine.tie_coef A·b' + B·h' + K·hook + Dg·diamond)"""
    A, B, K, Dg = q.get("tcoef") or (0, 0, 0, 0); t = ""
    if A: t += "+%g*(C{r}-2*$C$3)" % round(A, 4)
    if B: t += "+%g*(D{r}-2*$C$3)" % round(B, 4)
    if Dg: t += "+%g*4*SQRT(((C{r}-2*$C$3)/2)^2+((D{r}-2*$C$3)/2)^2)" % Dg
    if K: t += "+%g*0.075" % K
    return t.format(r=r)
for q in QTO["column"]:
    for j, x in enumerate([q["id"], q["type"], q["b"], q["hh"], q["H"], q["hrb"]]):
        put(ws3, r, j + 1, x, "0.00" if j > 1 else None, fIn if j > 1 else None)
    put(ws3, r, 7, "=E{r}-F{r}".format(r=r), "0.00"); put(ws3, r, 8, "=C{r}*D{r}*G{r}".format(r=r), "0.000")
    put(ws3, r, 9, "=2*(C{r}+D{r})*G{r}".format(r=r), "0.000")
    put(ws3, r, 10, q["n"], "0", fIn); put(ws3, r, 11, "DB%d" % q["db"], None, fIn)
    put(ws3, r, 12, ("=E{r}+0.30" + ("+%g" % ((NSTORY - 1) * 40 * q["db"] / 1000.0) if NSTORY > 1 else "")).format(r=r), "0.00");      # + one lap 40db at every floor above put(ws3, r, 13, "=J{r}*L{r}*{w}".format(r=r, w=W("K%d" % r)), "0.00")
    put(ws3, r, 17, q["ts"], "0.000", fIn); put(ws3, r, 18, "RB%d" % q["td"], None, fIn)
    put(ws3, r, 14, zone_f("G%d" % r, "Q%d" % r, q), "0"); put(ws3, r, 15, "=2*((C{r}-2*$C$3)+(D{r}-2*$C$3))+2*0.075".format(r=r) + _tie_x(q, r), "0.000")      # + crossties / diamond / inner hoops
    put(ws3, r, 16, "=N{r}*O{r}*VLOOKUP(R{r},{rg},4,FALSE)".format(r=r, rg=REF_RANGE), "0.00")
    r += 1
FT3 = r
put(ws3, r, 1, "รวม", font=fBb, fill=GF)
for c in (8, 9, 13, 16): put(ws3, r, c, "=SUM(%s6:%s%d)" % (CL(c), CL(c), r - 1), "#,##0.00", fBb, GF)
ws3.cell(r + 1, 12, "DB12").font = fBb; put(ws3, r + 1, 13, '=SUMIF(K6:K%d,"DB12",M6:M%d)' % (r - 1, r - 1), "#,##0.00", fBb)
ws3.cell(r + 2, 12, "DB16").font = fBb; put(ws3, r + 2, 13, '=SUMIF(K6:K%d,"DB16",M6:M%d)' % (r - 1, r - 1), "#,##0.00", fBb)
ws3.cell(r + 3, 12, "DB20").font = fBb; put(ws3, r + 3, 13, '=SUMIF(K6:K%d,"DB20",M6:M%d)' % (r - 1, r - 1), "#,##0.00", fBb)
ws3.cell(r + 4, 12, "DB25").font = fBb; put(ws3, r + 4, 13, '=SUMIF(K6:K%d,"DB25",M6:M%d)' % (r - 1, r - 1), "#,##0.00", fBb)
ws3.cell(r + 6, 1, "สูตร: หักความลึกคานหลังคา ค.ส.ล. ที่ต่อเข้าเสาแต่ละต้น (คอลัมน์ F ; คานหลังคาเหล็กวางบนหัวเสา = 0) ออกจากความสูงเสา ; เหล็กยืน = H + ระยะฝัง/ทาบ 0.30 ม. (ระยะทาบกับเหล็กตอม่อคิดในชีต 02)").font = fB
ws3.freeze_panes = "C6"

# ================================================================ 04 beam
ws4 = wb.create_sheet("04_Beam_Backup")
title(ws4, "04 วิธีคิดถอดปริมาณงานคานคอดินชั้น 1 และคานหลังคา ค.ส.ล. (ทีละช่วง)")
ws4["A3"] = "ระยะหุ้ม (ม.)"; ws4["C3"] = MAT["cover"] / 100; ws4["C3"].font = fIn; ws4["C3"].fill = YF
ws4["E3"] = "ระยะฝัง/ทาบปลายละ (x db)"; ws4["H3"] = 25; ws4["H3"].font = fIn; ws4["H3"].fill = YF
ws4["J3"] = "ขอปลอก 135° ต่อข้าง (ม.)"; ws4["M3"] = 0.075; ws4["M3"].font = fIn; ws4["M3"].fill = YF
cols4 = ["แนว-ช่วง", "ระดับ", "เบอร์ใหม่", "เบอร์เดิม", "b (ม.)", "h (ม.)", "L ศก.-ศก. (ม.)", "หักเสา/คานตัด (ม.)", "Ln สุทธิ (ม.)",
         "คอนกรีต (ลบ.ม.)", "ไม้แบบ ท้อง+ข้าง (ตร.ม.)", "เหล็กบน (เส้น)", "dia บน", "ยาว/เส้นบน (ม.)", "เพิ่มพิเศษ (ม.)", "น.น.บน (กก.)",
         "เหล็กล่าง (เส้น)", "dia ล่าง", "ยาว/เส้นล่าง (ม.)", "น.น.ล่าง (กก.)", "ระยะปลอก (ม.)", "ปลอก (ตัว)", "ยาว/ตัว (ม.)", "น.น.ปลอก (กก.)",
         "เหล็กบนชั้น 2 ริมคาน (เส้น)", "dia บนชั้น 2", "ยาว/ท่อน L/4 หรือ L/3 +25db (ม.)", "น.น.บนชั้น 2 (กก.) 2 ท่อน/เส้น",
         "เหล็กล่างชั้น 2 กลางคาน (เส้น)", "dia ล่างชั้น 2", "ยาว 3L/4 (ม.)", "น.น.ล่างชั้น 2 (กก.)",
         "เหล็กข้างรับแรงบิด (เส้น/ด้าน)", "dia เหล็กข้าง", "ยาว/เส้น (ม.)", "น.น.เหล็กข้าง 2 ด้าน (กก.)", "ชนิดปลอก"]
hdr(ws4, 5, cols4, [10, 8, 8, 8] + [9.5] * 32)
r = 6
for q in QTO["beam"]:
    ded = q["L"] - q["Ln"]
    v = [q["id"], ("ชั้น %d" % q.get("storey", 1)) if q["level"] == F else "หลังคา", q["group"], q["orig"], q["b"], q["h"], q["L"], round(ded, 4)]
    for j, x in enumerate(v): put(ws4, r, j + 1, x, "0.00" if j > 3 else None, fIn if j > 3 else None)
    put(ws4, r, 9, "=G{r}-H{r}".format(r=r), "0.00"); put(ws4, r, 10, "=E{r}*F{r}*I{r}".format(r=r), "0.000")
    put(ws4, r, 11, "=(E{r}+2*F{r})*I{r}".format(r=r), "0.000")
    extra = 0.0
    put(ws4, r, 12, q["nt"], "0", fIn); put(ws4, r, 13, "DB%d" % q["dt"], None, fIn)
    put(ws4, r, 14, "=G{r}+2*$H$3*VALUE(MID(M{r},3,2))/1000+O{r}".format(r=r), "0.000"); put(ws4, r, 15, extra, "0.00", fIn)
    put(ws4, r, 16, "=L{r}*N{r}*{w}".format(r=r, w=W("M%d" % r)), "0.00")
    put(ws4, r, 17, q["nb"], "0", fIn); put(ws4, r, 18, "DB%d" % q["db"], None, fIn)
    put(ws4, r, 19, "=G{r}+2*$H$3*VALUE(MID(R{r},3,2))/1000".format(r=r), "0.000")
    put(ws4, r, 20, "=Q{r}*S{r}*{w}".format(r=r, w=W("R%d" % r)), "0.00")
    put(ws4, r, 21, q["ss"], "0.000", fIn); put(ws4, r, 22, zone_f("I%d" % r, "U%d" % r, q), "0")
    _inner = {3: "+(F{r}-2*$C$3)+2*$M$3", 4: "+2*((E{r}-2*$C$3)/3+(F{r}-2*$C$3))+2*$M$3"}.get(q.get("nl", 2), "").format(r=r)      # crosstie / inner hoop
    put(ws4, r, 23, "=2*((E{r}-2*$C$3)+(F{r}-2*$C$3))+2*$M$3".format(r=r) + _inner, "0.000")
    put(ws4, r, 37, "RB%d" % q.get("sd", 6), None, fIn)
    put(ws4, r, 24, "=V{r}*W{r}*VLOOKUP(AK{r},{rg},4,FALSE)".format(r=r, rg=REF_RANGE), "0.00")
    hl = YF if (q.get("n2t", 0) or q.get("n2b", 0)) else None
    put(ws4, r, 25, q.get("n2t", 0), "0", fIn, hl); put(ws4, r, 26, "DB%d" % q.get("d2t", 12), None, fIn)
    put(ws4, r, 27, "=IF(Y{r}>0,G{r}/4+$H$3*VALUE(MID(Z{r},3,2))/1000,0)".format(r=r), "0.000")
    put(ws4, r, 28, "=2*Y{r}*AA{r}*{w}".format(r=r, w=W("Z%d" % r)), "0.00")
    put(ws4, r, 29, q.get("n2b", 0), "0", fIn, hl); put(ws4, r, 30, "DB%d" % q.get("d2b", 12), None, fIn)
    put(ws4, r, 31, "=IF(AC{r}>0,0.75*G{r},0)".format(r=r), "0.000")
    put(ws4, r, 32, "=AC{r}*AE{r}*{w}".format(r=r, w=W("AD%d" % r)), "0.00")
    put(ws4, r, 33, q.get("ntor", 0), "0", fIn, YF if q.get("ntor", 0) else None); put(ws4, r, 34, "DB%d" % q.get("dtor", 12), None, fIn)
    put(ws4, r, 35, "=IF(AG{r}>0,G{r}+2*$H$3*VALUE(MID(AH{r},3,2))/1000,0)".format(r=r), "0.000")
    put(ws4, r, 36, "=2*AG{r}*AI{r}*{w}".format(r=r, w=W("AH%d" % r)), "0.00")
    r += 1
B_END = r - 1
FT4 = r
put(ws4, r, 1, "รวม", font=fBb, fill=GF)
for c in (10, 11, 16, 20, 24, 28, 32, 36): put(ws4, r, c, "=SUM(%s6:%s%d)" % (CL(c), CL(c), r - 1), "#,##0.00", fBb, GF)
# summary by level/dia
sr = r + 2
ws4.cell(sr, 1, "สรุปตามระดับ").font = fBb
hdr_s = ["ระดับ", "คอนกรีต", "ไม้แบบ", "DB12", "DB16", "DB20", "DB25", "RB6", "RB9", "RB12"]
for j, h in enumerate(hdr_s): put(ws4, sr + 1, j + 1, h, font=fH, fill=HF, al=CEN)
for k, lv in enumerate(["ชั้น 1", "หลังคา"]):
    rr = sr + 2 + k; rg = lambda c: "%s6:%s%d" % (c, c, B_END)
    put(ws4, rr, 1, lv + (" – %d" % NSTORY if (lv == "ชั้น 1" and NSTORY > 1) else ""))
    CR_ = '"ชั้น*"' if lv == "ชั้น 1" else '"หลังคา"'      # every floor level (ชั้น 1 … N) in one row
    put(ws4, rr, 2, '=SUMIF(%s,%s,%s)' % (rg("B"), CR_, rg("J")), "#,##0.000")
    put(ws4, rr, 3, '=SUMIF(%s,%s,%s)' % (rg("B"), CR_, rg("K")), "#,##0.00")
    for j, dd in enumerate(["DB12", "DB16", "DB20", "DB25"]):
        put(ws4, rr, 4 + j, '=SUMIFS(%s,%s,%s,%s,"%s")+SUMIFS(%s,%s,%s,%s,"%s")+SUMIFS(%s,%s,%s,%s,"%s")+SUMIFS(%s,%s,%s,%s,"%s")+SUMIFS(%s,%s,%s,%s,"%s")' % (
            rg("P"), rg("B"), CR_, rg("M"), dd, rg("T"), rg("B"), CR_, rg("R"), dd, rg("AB"), rg("B"), CR_, rg("Z"), dd, rg("AF"), rg("B"), CR_, rg("AD"), dd, rg("AJ"), rg("B"), CR_, rg("AH"), dd), "#,##0.00")
    put(ws4, rr, 8, '=SUMIFS(%s,%s,%s,%s,"RB6")' % (rg("X"), rg("B"), CR_, rg("AK")), "#,##0.00")
    put(ws4, rr, 9, '=SUMIFS(%s,%s,%s,%s,"RB9")' % (rg("X"), rg("B"), CR_, rg("AK")), "#,##0.00")
    put(ws4, rr, 10, '=SUMIFS(%s,%s,%s,%s,"RB12")' % (rg("X"), rg("B"), CR_, rg("AK")), "#,##0.00")      # stirrups widened to 12 mm (auto-pass / Design Reinforcement)
B_SUM = {"ชั้น 1": sr + 2, "หลังคา": sr + 3}
ws4.cell(sr + 6, 1, "เหล็กชั้น 2 (ช่องสีเหลือง = แก้ไขจากหน้าโมเดล 3D): เหล็กบนยาว L/4 (หรือ L/3 ตามที่กำหนด) + 25db ที่ริมคานทั้ง 2 ด้าน (2 ท่อนต่อเส้น) ; เหล็กล่างยาว 3L/4 กลางคาน ; ถ้าเหล็กล่างชั้น 2 มี 1 เส้น วางระดับเดียวกับชั้น 1").font = fB
ws4.cell(sr + 5, 1, "สูตร: Ln = L − ½ความกว้างเสา/คานรองรับสองข้าง ; ไม้แบบ = (b+2h)·Ln ; ยาวเหล็ก = L + 2x25db (ฝัง/ทาบ) + เพิ่มพิเศษ ; ปลอก = ROUNDUP(Ln/s)+1 , ยาว = 2[(b−2c)+(h−2c)] + 2x0.075").font = fB
ws4.freeze_panes = "E6"

# ================================================================ 05 slab
ws5 = wb.create_sheet("05_Slab_Backup")
title(ws5, "05 วิธีคิดถอดปริมาณงานพื้น (ทีละแผ่น)")
ws5["A3"] = "ระยะเรียง RB9 กำหนดรายแผ่นในคอลัมน์ T (ค่าตั้งต้น 0.20 ม.)"
cols5 = ["พื้น", "เบอร์", "ชนิด", "ห้อง", "Lx (ม.)", "Ly (ม.)", "พื้นที่ (ตร.ม.)", "หนา t (ม.)", "แผ่นพื้นสำเร็จรูป (ตร.ม.)", "คอนกรีตทับหน้า (ลบ.ม.)",
         "Wire mesh (ตร.ม.)", "คอนกรีตหล่อในที่ (ลบ.ม.)", "ไม้แบบ (ตร.ม.)", "ทรายรองพื้น (ลบ.ม.)", "RB9 ทิศ X (เส้น)", "RB9 ทิศ Y (เส้น)",
         "ยาวเหล็กล่าง (ม.)", "ยาวเหล็กบนริม (ม.)", "น.น. RB9 (กก.)", "ระยะเรียง RB9 (ม.)"]
hdr(ws5, 5, cols5, [8, 7, 10, 18] + [10] * 15)
r = 6
KN = {"plank": "plank", "twoway": "twoway", "ground": "ground"}
for q in QTO["slab"]:
    v = [q["id"], q["mark"], q["kind"], q["room"], q["Lx"], q["Ly"]]
    for j, x in enumerate(v): put(ws5, r, j + 1, x, "0.00" if j > 3 else None, fIn if j > 3 else None)
    put(ws5, r, 7, "=E{r}*F{r}".format(r=r), "0.000")
    put(ws5, r, 8, 0.05 if q["kind"] == "plank" else q["t"], "0.00", fIn); put(ws5, r, 20, q.get("s", 0.20) if q["kind"] != "plank" else "-", "0.000", fIn)
    put(ws5, r, 9, '=IF(C{r}="plank",G{r},0)'.format(r=r), "0.000")
    put(ws5, r, 10, '=IF(C{r}="plank",G{r}*H{r},0)'.format(r=r), "0.000")
    put(ws5, r, 11, '=IF(C{r}="plank",G{r},0)'.format(r=r), "0.000")
    put(ws5, r, 12, '=IF(C{r}="plank",0,G{r}*H{r})'.format(r=r), "0.000")
    put(ws5, r, 13, '=IF(C{r}="twoway",G{r},IF(C{r}="ground",2*(E{r}+F{r})*H{r},0))'.format(r=r), "0.000")
    put(ws5, r, 14, '=IF(C{r}="ground",G{r}*0.05,0)'.format(r=r), "0.000")
    put(ws5, r, 15, '=IF(C{r}="plank",0,ROUNDUP(F{r}/T{r},0)+1)'.format(r=r), "0")
    put(ws5, r, 16, '=IF(C{r}="plank",0,ROUNDUP(E{r}/T{r},0)+1)'.format(r=r), "0")
    put(ws5, r, 17, '=IF(C{r}="twoway",O{r}*(E{r}+0.3)+P{r}*(F{r}+0.3),IF(C{r}="ground",O{r}*(E{r}+0.1)+P{r}*(F{r}+0.1),0))'.format(r=r), "0.00")
    put(ws5, r, 18, '=IF(C{r}="twoway",2*O{r}*(MIN(E{r},F{r})/4+0.2)+2*P{r}*(MIN(E{r},F{r})/4+0.2),0)'.format(r=r), "0.00")
    put(ws5, r, 19, '=(Q{r}+R{r})*VLOOKUP("RB9",{rg},4,FALSE)'.format(r=r, rg=REF_RANGE), "0.00")
    r += 1
S_END = r - 1; FT5 = r
put(ws5, r, 1, "รวม", font=fBb, fill=GF)
for c in range(9, 20):
    if c in (15, 16): continue
    put(ws5, r, c, "=SUM(%s6:%s%d)" % (CL(c), CL(c), r - 1), "#,##0.00", fBb, GF)
sr5 = r + 2
ws5.cell(sr5, 1, "แยกตามชนิด").font = fBb
for j, h in enumerate(["ชนิด", "คอนกรีต", "ไม้แบบ", "ทราย", "RB9 (กก.)"]): put(ws5, sr5 + 1, j + 1, h, font=fH, fill=HF, al=CEN)
S_SUM = {}
for k, kd in enumerate(["twoway", "ground"]):
    rr = sr5 + 2 + k; S_SUM[kd] = rr; rg = lambda c: "%s6:%s%d" % (c, c, S_END)
    put(ws5, rr, 1, kd)
    put(ws5, rr, 2, "=SUMIF(%s,A%d,%s)" % (rg("C"), rr, rg("L")), "#,##0.000")
    put(ws5, rr, 3, "=SUMIF(%s,A%d,%s)" % (rg("C"), rr, rg("M")), "#,##0.000")
    put(ws5, rr, 4, "=SUMIF(%s,A%d,%s)" % (rg("C"), rr, rg("N")), "#,##0.000")
    put(ws5, rr, 5, "=SUMIF(%s,A%d,%s)" % (rg("C"), rr, rg("S")), "#,##0.00")
ws5.cell(sr5 + 5, 1, "plank = แผ่นพื้นสำเร็จรูป 5 ซม. + ทับหน้า 5 ซม. + Wire mesh Ø4@0.15 ; twoway = พื้น S1 หล่อในที่ 10 ซม. RB9@0.20 (รวมแผ่นทางเดียว m < 0.5)").font = fB
ws5.freeze_panes = "E6"
# automatic stairs (if any): one row per stair
STR_ROW = None
if STAIR_DES:
    sr = sr5 + 8
    ws5.cell(sr, 1, "บันได ค.ส.ล. (จากหน้าโมเดล 3D)").font = fBb
    for j, h in enumerate(["บันได", "ชนิด", "ลูกตั้ง (ม.)", "ลูกนอน (ม.)", "กว้าง (ม.)", "ท้องบันได (ม.)", "คอนกรีต (ลบ.ม.)", "ไม้แบบ (ตร.ม.)", "DB12 ยาว (ม.)", "RB9 ยาว (ม.)", "DB12 (กก.)", "RB9 (กก.)", "DB16 ยาว (ม.)", "DB16 (กก.)", "RB6 ยาว (ม.)", "RB6 (กก.)", "DB20 ยาว (ม.)", "DB20 (กก.)"]):
        put(ws5, sr + 1, j + 1, h, font=fH, fill=HF, al=CEN)
    rr = sr + 2
    for d in STAIR_DES:
        for j, v in enumerate([d["id"], d["g"]["type"], d["g"]["riser"], d["g"]["tread"], d["g"]["w"], d["t"], d["q"]["conc"], d["q"]["form"], d["q"]["L12"], d["q"]["L9"]]):
            put(ws5, rr, j + 1, v, "0.000" if j >= 2 else None, fIn if j >= 2 else None)
        put(ws5, rr, 11, '=I{r}*VLOOKUP("DB12",{rg},4,FALSE)'.format(r=rr, rg=REF_RANGE), "0.00")
        put(ws5, rr, 12, '=J{r}*VLOOKUP("RB9",{rg},4,FALSE)'.format(r=rr, rg=REF_RANGE), "0.00")
        put(ws5, rr, 13, d["q"].get("L16", 0.0), "0.000", fIn)
        put(ws5, rr, 14, '=M{r}*VLOOKUP("DB16",{rg},4,FALSE)'.format(r=rr, rg=REF_RANGE), "0.00")
        put(ws5, rr, 15, d["q"].get("L6", 0.0), "0.000", fIn)             # landing beam stirrups + post ties
        put(ws5, rr, 16, '=O{r}*VLOOKUP("RB6",{rg},4,FALSE)'.format(r=rr, rg=REF_RANGE), "0.00")
        put(ws5, rr, 17, d["q"].get("L20", 0.0), "0.000", fIn)
        put(ws5, rr, 18, '=Q{r}*VLOOKUP("DB20",{rg},4,FALSE)'.format(r=rr, rg=REF_RANGE), "0.00")
        rr += 1
    STR_ROW = rr
    put(ws5, rr, 1, "รวม", font=fBb, fill=GF)
    for c in (7, 8, 11, 12, 14, 16, 18): put(ws5, rr, c, "=SUM(%s%d:%s%d)" % (CL(c), sr + 2, CL(c), rr - 1), "#,##0.000", fBb, GF)

CS_ROW = None
if QTO["cs"]:
    sr = (STR_ROW + 3) if STR_ROW else sr5 + 8
    ws5.cell(sr, 1, "พื้นยื่น CS หล่อในที่ (จากหน้าโมเดล 3D) — เหล็กบนเป็นเหล็กหลัก, เหล็กกระจายและตะแกรงล่าง RB9").font = fBb
    hh = ["พื้น", "คานที่ยึด", "แบบ", "ยาวตามคาน (ม.)", "ยื่น Lc (ม.)", "หนา t (ม.)", "คอนกรีต (ลบ.ม.)", "ไม้แบบ (ตร.ม.)", "เหล็กหลักบน", "จำนวน (เส้น)", "ยาว/เส้น (ม.)",
          "น.น.เหล็กหลัก (กก.)", "RB9 กระจาย+ล่าง ยาวรวม (ม.)", "น.น. RB9 (กก.)"]
    for j, h in enumerate(hh): put(ws5, sr + 1, j + 1, h, font=fH, fill=HF, al=CEN)
    rr = sr + 2
    for c in QTO["cs"]:
        for j, v in enumerate([c["id"], c["line"], "ก (มีพื้นใน)" if c["mode"] == "balanced" else ("มุม (2 ทิศ)" if c["mode"] == "corner" else "ข (แรงบิด)"), c["Lw"], c["Lc"], c["t"]]):
            put(ws5, rr, j + 1, v, "0.000" if j >= 3 else None, fIn if j >= 3 else None)
        put(ws5, rr, 7, "=D{r}*E{r}*F{r}".format(r=rr), "0.000"); put(ws5, rr, 8, ("=D{r}*E{r}+(D{r}+E{r})*F{r}" if c["mode"] == "corner" else "=D{r}*E{r}+(D{r}+2*E{r})*F{r}").format(r=rr), "0.000")
        put(ws5, rr, 9, ("RB%d" if c["db"] == 9 else "DB%d") % c["db"], None, fIn); put(ws5, rr, 10, c["nm"], "0", fIn); put(ws5, rr, 11, c["Lm"], "0.000", fIn)
        put(ws5, rr, 12, '=J{r}*K{r}*VLOOKUP(I{r},{rg},4,FALSE)'.format(r=rr, rg=REF_RANGE), "0.00")
        put(ws5, rr, 13, c["nd"] * c["Ld"] + c["Lb"], "0.00", fIn); put(ws5, rr, 14, '=M{r}*VLOOKUP("RB9",{rg},4,FALSE)'.format(r=rr, rg=REF_RANGE), "0.00")
        rr += 1
    CS_ROW = rr
    put(ws5, rr, 1, "รวม", font=fBb, fill=GF)
    for c_ in (7, 8, 14): put(ws5, rr, c_, "=SUM(%s%d:%s%d)" % (CL(c_), sr + 2, CL(c_), rr - 1), "#,##0.000", fBb, GF)
    put(ws5, rr, 12, '=SUMIF(I%d:I%d,"DB12",L%d:L%d)' % (sr + 2, rr - 1, sr + 2, rr - 1), "#,##0.00", fBb, GF)
    put(ws5, rr, 15, '=SUMIF(I%d:I%d,"RB9",L%d:L%d)' % (sr + 2, rr - 1, sr + 2, rr - 1), "#,##0.00", fBb, GF)
    ws5.cell(rr, 16, "L = เหล็กหลัก DB12 ; O = เหล็กหลัก RB9").font = fB

# ================================================================ 06 roof steel
ws6 = wb.create_sheet("06_Roof_Steel_Backup")
title(ws6, "06 วิธีคิดถอดปริมาณงานโครงหลังคาเหล็กรูปพรรณ")
hdr(ws6, 5, ["รหัส", "ชิ้นส่วน", "หน้าตัด", "ยาว/ท่อน (ม.)", "จำนวน (ท่อน)", "น้ำหนัก (กก./ม.)", "น้ำหนักรวม (กก.)", "หมายเหตุ"], [9, 22, 14, 12, 12, 14, 15, 40])
r = 6
for q in QTO["steel"]:
    put(ws6, r, 1, q["id"]); put(ws6, r, 2, q["member"]); put(ws6, r, 3, q["sec"], None, fIn)
    put(ws6, r, 4, q["L"], "0.00", fIn); put(ws6, r, 5, q["n"], "0", fIn)
    put(ws6, r, 6, "=" + W("C%d" % r), "0.00"); put(ws6, r, 7, "=D{r}*E{r}*F{r}".format(r=r), "0.00")
    put(ws6, r, 8, "คานต่อเนื่องบนหัวเสา" if q["id"].startswith("R-") else ("วัดความยาวทีละชิ้นจากโมเดลโครงหลังคา 3D (พื้นที่หลังคาตามลาด %.1f ตร.ม.)" % (ROOF_AREA_SLOPE) if q["id"] in ("RF", "PU", "RG", "HP", "TR", "TRK", "CN", "CS", "PL") else ""))
    r += 1
T_END = r - 1
put(ws6, r, 1, "รวม", font=fBb, fill=GF); put(ws6, r, 7, "=SUM(G6:G%d)" % T_END, "#,##0.00", fBb, GF)
ST_SUM = {}
for k, sec in enumerate(sorted(STEEL_W)):
    rr = r + 2 + k; ST_SUM[sec] = rr
    put(ws6, rr, 3, sec); put(ws6, rr, 7, '=SUMIF(C6:C%d,C%d,G6:G%d)' % (T_END, rr, T_END), "#,##0.00", fBb)

# ================================================================ 07 wall ties / lintels and 08 steel connections (backup with formulas)
TIE_TOT = {}
if QTO.get("ties"):
    ws7 = wb.create_sheet("07_WallTie_Backup")
    title(ws7, "07 วิธีคิดถอดปริมาณงานเสาเอ็น-ทับหลัง ผนังก่อ และทับหลังเหนือช่องเปิด")
    hdr(ws7, 5, ["แนว/ช่อง", "เสาเอ็น (ม.)", "ทับหลังผนัง (ม.)", "ทับหลังช่องเปิด (ม.)", "หนา t (ม.)", "สูง h (ม.)", "คอนกรีต (ลบ.ม.)", "ไม้แบบ (ตร.ม.)",
                 "RB9 (กก.)", "DB12 (กก.)", "DB16 (กก.)", "RB6 (กก.)"], [22, 11, 11, 11, 9, 9, 12, 12, 11, 11, 11, 11])
    r = 6
    for q in QTO["ties"]:
        hl_ = (q["conc"] / max(q["t"] * q.get("Lop", 0.0), 1e-9)) if q.get("Lop") else 0.10
        put(ws7, r, 1, q["line"]); put(ws7, r, 2, q["Ltc"], "0.00", fIn); put(ws7, r, 3, q["Lln"], "0.00", fIn); put(ws7, r, 4, q.get("Lop", 0.0), "0.00", fIn)
        put(ws7, r, 5, q["t"], "0.00", fIn); put(ws7, r, 6, round(hl_, 3), "0.00", fIn)
        put(ws7, r, 7, "=E{r}*F{r}*(B{r}+C{r}+D{r})".format(r=r), "0.000")
        put(ws7, r, 8, "=IF(D{r}>0,(2*F{r}+E{r})*D{r},2*0.10*(B{r}+C{r}))".format(r=r), "0.000")
        for c_, k_ in ((9, "w9"), (10, "w12"), (11, "w16"), (12, "w6")): put(ws7, r, c_, round(q.get(k_, 0.0), 3), "0.00", fIn)
        r += 1
    put(ws7, r, 1, "รวม", font=fBb, fill=GF)
    for c_ in range(2, 13):
        if c_ in (5, 6): continue
        put(ws7, r, c_, "=SUM(%s6:%s%d)" % (CL(c_), CL(c_), r - 1), "#,##0.00", fBb, GF); TIE_TOT[c_] = "'07_WallTie_Backup'!%s%d" % (CL(c_), r)
    ws7.cell(r + 2, 1, "สูตร: คอนกรีต = t × h × ความยาว (เสาเอ็น/ทับหลังผนัง h = 0.10 ม. ; ทับหลังช่องเปิด h ตามการออกแบบ) ; ไม้แบบ 2 ด้าน (+ท้องทับหลังช่องเปิด) ; "
                       "เหล็กยืน 2 เส้น + ทาบ 10 % ; ปลอก RB6 @0.20 (เสาเอ็น/ทับหลัง) และ @0.15 (ทับหลังช่องเปิด) — น้ำหนักเหล็กจาก qto.py").font = Font(name=FN, size=9, italic=True)
CON_ROWS = {}
if QTO.get("conns"):
    ws8 = wb.create_sheet("08_SteelConn_Backup")
    title(ws8, "08 วิธีคิดถอดปริมาณจุดต่อเหล็ก (แผ่นรองรับ สลักยึด ฉากยึด)")
    hdr(ws8, 5, ["จุดต่อ", "รายละเอียด", "จำนวน (จุด)", "แผ่นเหล็ก B (ซม.)", "H (ซม.)", "t (ซม.)", "แผ่นเหล็ก (กก.)", "สลัก/พุก (ตัว/จุด)", "ขนาด", "สลักรวม (ตัว)", "ฉาก L50x50x5 (กก.)"],
        [30, 40, 10, 10, 9, 9, 12, 12, 8, 11, 12])
    r = 6
    for q in QTO["conns"]:
        put(ws8, r, 1, q["name"]); put(ws8, r, 2, q["spec"]); put(ws8, r, 3, q["n"], "0", fIn)
        if q["plate"]:
            for c_, v_ in ((4, q["plate"][0]), (5, q["plate"][1]), (6, q["plate"][2])): put(ws8, r, c_, v_, "0.0", fIn)
            put(ws8, r, 7, "=C{r}*D{r}*E{r}*F{r}*0.00785".format(r=r), "0.00")
        nb_, d_ = (q["anc"] or q["bolts"] or (0, 0))
        if nb_:
            put(ws8, r, 8, nb_ // max(q["n"], 1), "0", fIn); put(ws8, r, 9, "M%d" % d_, None, fIn); put(ws8, r, 10, "=C{r}*H{r}".format(r=r), "0")
        if q["kg_cl"]: put(ws8, r, 11, "=C{r}*0.05*3.77".format(r=r), "0.00")
        CON_ROWS[q["key"]] = r; r += 1
    put(ws8, r, 1, "รวม", font=fBb, fill=GF)
    for c_ in (7, 10, 11): put(ws8, r, c_, "=SUM(%s6:%s%d)" % (CL(c_), CL(c_), r - 1), "#,##0.00", fBb, GF)
    CON_TOT = r
    ws8.cell(r + 2, 1, "สูตร: จำนวนจุดจากโมเดลหลังคา (จันทัน ดั้ง แป×จันทัน จุดรองรับคานเหล็กบนเสา) ; แผ่นเหล็ก = B·H·t·7.85 กรัม/ลบ.ซม. ; ฉาก L50x50x5 = 3.77 กก./ม. ยาว 50 มม.").font = Font(name=FN, size=9, italic=True)

SW_TOT = {}
if QTO.get("swall"):
    ws9 = wb.create_sheet("09_ShearWall_Backup")
    title(ws9, "09 วิธีคิดถอดปริมาณผนังรับแรงเฉือน / แกนลิฟต์ และฐานรากผนัง")
    hdr(ws9, 5, ["ผืน", "ชุด", "ยาว lw (ม.)", "หนา t (ม.)", "สูง hw (ม.)", "คอนกรีต (ลบ.ม.)", "ไม้แบบ (ตร.ม.)", "เหล็กตั้ง Ø", "จำนวน", "ยาว/เส้น (ม.)",
                 "เหล็กขอบ Ø", "จำนวน", "ยาว/เส้น (ม.)", "เหล็กนอน Ø", "จำนวน", "ยาว/เส้น (ม.)", "ปลอกขอบ Ø", "จำนวน", "ยาว/ชุด (ม.)",
                 "DB12 (กก.)", "DB16 (กก.)", "DB20 (กก.)", "DB25 (กก.)", "RB9 (กก.)"], [10, 8, 9, 8, 8, 11, 11, 8, 7, 9, 8, 7, 9, 8, 7, 9, 8, 7, 9, 10, 10, 10, 10, 10])
    r = 6; bn = lambda d: ("RB%d" if d == 9 else "DB%d") % d
    for q in QTO["swall"]:
        for c_, v_ in ((1, q["id"]), (2, q["wall"])): put(ws9, r, c_, v_)
        for c_, v_ in ((3, q["lw"]), (4, q["t"]), (5, q["hw"])): put(ws9, r, c_, round(v_, 3), "0.000", fIn)
        put(ws9, r, 6, "=C{r}*D{r}*E{r}".format(r=r), "0.000")
        put(ws9, r, 7, ("=C{r}*E{r}+2*(C{r}+E{r})*D{r}" if q.get("roof") else "=2*C{r}*E{r}+2*D{r}*E{r}").format(r=r), "0.000")   # lift-roof slab row: C = length X, E = width Y
        for c_, (db_, n_, L_) in ((8, (q["dbv"], q["nv"], q["Lv"])), (11, (q["dbb"], q["nb"], q["Lb"])), (14, (q["dbh"], q["nh"], q["Lh"])), (17, (q["dbe"], q["ne"], q["Le"]))):
            if not n_: continue
            put(ws9, r, c_, bn(db_), None, fIn); put(ws9, r, c_ + 1, n_, "0", fIn); put(ws9, r, c_ + 2, round(L_, 3), "0.000", fIn)
        for col_, nm_ in ((20, "DB12"), (21, "DB16"), (22, "DB20"), (23, "DB25"), (24, "RB9")):
            put(ws9, r, col_, '=IF(H{r}="{n}",I{r}*J{r},0)*VLOOKUP("{n}",{rg},4,FALSE)+IF(K{r}="{n}",L{r}*M{r},0)*VLOOKUP("{n}",{rg},4,FALSE)+IF(N{r}="{n}",O{r}*P{r},0)*VLOOKUP("{n}",{rg},4,FALSE)+IF(Q{r}="{n}",R{r}*S{r},0)*VLOOKUP("{n}",{rg},4,FALSE)'.format(r=r, n=nm_, rg=REF_RANGE), "0.00")
        r += 1
    put(ws9, r, 1, "รวมผนัง", font=fBb, fill=GF)
    for c_ in (6, 7, 20, 21, 22, 23, 24): put(ws9, r, c_, "=SUM(%s6:%s%d)" % (CL(c_), CL(c_), r - 1), "#,##0.00", fBb, GF); SW_TOT[c_] = "'09_ShearWall_Backup'!%s%d" % (CL(c_), r)
    r += 2; hdr(ws9, r, ["ฐานรากผนัง", "Bx (ม.)", "By (ม.)", "t (ม.)", "ขุดดิน (ลบ.ม.)", "ทราย (ลบ.ม.)", "คอนกรีตหยาบ (ลบ.ม.)", "คอนกรีต (ลบ.ม.)", "ไม้แบบ (ตร.ม.)", "DB16 ยาวรวม (ม.)", "DB16 (กก.)", "ถมกลับ (ลบ.ม.)"], None)
    r0 = r + 1; r = r0
    for q in QTO["swall_ftg"]:
        put(ws9, r, 1, q["id"])
        for c_, v_ in ((2, q["Bx"]), (3, q["By"]), (4, q["t"])): put(ws9, r, c_, round(v_, 3), "0.000", fIn)
        put(ws9, r, 5, round(q["exc"], 3), "0.000", fIn); put(ws9, r, 6, "=B{r}*C{r}*0.05".format(r=r), "0.000"); put(ws9, r, 7, "=B{r}*C{r}*0.05".format(r=r), "0.000")
        put(ws9, r, 8, "=B{r}*C{r}*D{r}".format(r=r), "0.000"); put(ws9, r, 9, "=2*(B{r}+C{r})*D{r}".format(r=r), "0.000"); put(ws9, r, 10, round(q["L16"], 3), "0.000", fIn)
        put(ws9, r, 11, '=J{r}*VLOOKUP("DB{d}",{rg},4,FALSE)'.format(r=r, d=int(q.get("db") or 16), rg=REF_RANGE), "0.00");      # the cap's bar size (designed or the user's) put(ws9, r, 12, "=MAX(0,E{r}-H{r}-G{r}-F{r})".format(r=r), "0.000")
        put(ws9, r, 13, int(q.get("npile") or 0), "0", fIn); put(ws9, r, 14, round(q.get("pit") or 0.0, 2), "0.00", fIn)      # piles under the wall / core cap ; lift pit depth
        put(ws9, r, 15, "DB%d" % int(q.get("tdb") or 12), None, fIn); put(ws9, r, 16, round(q.get("Ltop") or 0.0, 3), "0.000", fIn); put(ws9, r, 17, '=P{r}*VLOOKUP(O{r},{rg},4,FALSE)'.format(r=r, rg=REF_RANGE), "0.00")      # top mesh
        r += 1
    put(ws9, r, 1, "รวมฐานราก", font=fBb, fill=GF)
    ws9.cell(r0 - 1, 13, "เสาเข็ม (ต้น)"); ws9.cell(r0 - 1, 14, "บ่อลิฟต์ลึก (ม.)"); ws9.cell(r0 - 1, 15, "เหล็กบน"); ws9.cell(r0 - 1, 16, "เหล็กบน ยาว (ม.)"); ws9.cell(r0 - 1, 17, "เหล็กบน (กก.)")
    put(ws9, r, 17, "=SUM(Q%d:Q%d)" % (r0, r - 1), "#,##0.00", fBb, GF); SW_TOT["f17"] = "'09_ShearWall_Backup'!Q%d" % r
    for c_ in range(5, 14):
        if c_ == 10: continue
        put(ws9, r, c_, "=SUM(%s%d:%s%d)" % (CL(c_), r0, CL(c_), r - 1), "#,##0.00", fBb, GF); SW_TOT["f%d" % c_] = "'09_ShearWall_Backup'!%s%d" % (CL(c_), r)
    ws9.cell(r + 2, 1, "สูตร: คอนกรีตผนัง = lw × t × hw (หลังฐานรากถึงหลังคา) ; ไม้แบบ 2 หน้า + ปลายผนัง ; เหล็กตั้งยาว hw + ฝังฐาน 0.30 ม. + ต่อทาบ 40db ทุกชั้น ; "
                       "เหล็กนอนยาว lw − 2 ระยะหุ้ม + งอขอ 2×12db ; ปลอกขอบผนังพิเศษช่วงสูง max(lw, Mu/4Vu) ; ฐานรากผนัง: เหล็กล่าง 2 ทาง + เหล็กบน 2 ทาง (พื้นบ่อลิฟต์/แพ ≥ 0.0009bh ต่อหน้า)").font = Font(name=FN, size=9, italic=True)

PL_TOT = {}
if QTO.get("pool"):                                   # swimming pools (pool.py): walls + base, bars by diameter, waterproofing, water stop
    wsP = wb.create_sheet("10_Pool_Backup")
    title(wsP, "10 วิธีคิดถอดปริมาณสระว่ายน้ำ (ผนัง + พื้นสระ ค.ส.ล. กันซึม)")
    _dbs = sorted({d for q in QTO["pool"] for d in q["rebar_db"]})
    hdr(wsP, 5, ["สระ", "ระดับ", "Lx (ม.)", "Ly (ม.)", "สูงผนัง H (ม.)", "ผนังหนา (ม.)", "พื้นหนา (ม.)", "คอนกรีตผนัง (ลบ.ม.)", "คอนกรีตพื้น (ลบ.ม.)", "ไม้แบบ (ตร.ม.)",
                 "กันซึม (ตร.ม.)", "Water stop (ม.)"] + ["DB%d (กก.)" % d for d in _dbs], [8, 7, 9, 9, 9, 9, 9, 12, 12, 11, 11, 11] + [11] * len(_dbs))
    r = 6
    for q in QTO["pool"]:
        put(wsP, r, 1, q["id"]); put(wsP, r, 2, q["lev"], "0", fIn)
        for c_, v_ in ((3, q["Lx"]), (4, q["Ly"]), (5, q["H"]), (6, q["tw"]), (7, q["tb"])): put(wsP, r, c_, round(v_, 3), "0.000", fIn)
        put(wsP, r, 8, "=2*(C{r}+D{r})*F{r}*E{r}".format(r=r), "0.000"); put(wsP, r, 9, "=(C{r}+F{r})*(D{r}+F{r})*G{r}".format(r=r), "0.000")
        put(wsP, r, 10, "=4*(C{r}+D{r})*E{r}+C{r}*D{r}".format(r=r), "0.00")
        put(wsP, r, 11, "=(C{r}-F{r})*(D{r}-F{r})+2*((C{r}-F{r})+(D{r}-F{r}))*E{r}".format(r=r), "0.00"); put(wsP, r, 12, "=2*((C{r}-F{r})+(D{r}-F{r}))".format(r=r), "0.00")
        for k_, d_ in enumerate(_dbs): put(wsP, r, 13 + k_, round(q["rebar_db"].get(d_, 0.0), 2), "#,##0.00", fIn)
        r += 1
    put(wsP, r, 1, "รวม", font=fBb, fill=GF)
    for c_ in list(range(8, 13)) + [13 + k_ for k_ in range(len(_dbs))]:
        put(wsP, r, c_, "=SUM(%s6:%s%d)" % (CL(c_), CL(c_), r - 1), "#,##0.00", fBb, GF); PL_TOT[c_] = "'10_Pool_Backup'!%s%d" % (CL(c_), r)
    PL_TOT["dbs"] = _dbs
    wsP.cell(r + 2, 1, "สูตร: คอนกรีตผนัง = 2(Lx+Ly)·t·H (ศูนย์กลางผนัง) ; พื้น = (Lx+t)(Ly+t)·tb ; ไม้แบบ 2 หน้าผนัง + ท้องพื้น ; กันซึมผิวใน (พื้น + ผนัง) ; "
                         "Water stop รอยต่อพื้น-ผนัง ; เหล็กตามการออกแบบ ACI 350 (ทาบ 40db ทุก 6 ม., เหล็กยืนยึดฐาน 0.60 ม.)")

# ================================================================ 00 BOQ
ws0 = wb.create_sheet("00_BOQ_Summary", 0)
title(ws0, "00 ตารางประมาณราคางานโครงสร้าง (BOQ) – %s" % META["project"])
ws0["A3"] = "ราคาต่อหน่วยในช่องสีเหลืองเป็นราคาอ้างอิงเบื้องต้น (บาท, ธ.ค. 2569) ให้แก้ไขตามราคาวัสดุ/ค่าแรงในพื้นที่ ; ปริมาณดึงจากชีต Backup ; ค่าวัสดุคิดจากปริมาณรวมเผื่อ ค่าแรงคิดจากปริมาณสุทธิ"
ws0["A3"].font = Font(name=FN, size=9, italic=True, color="C00000")
hdr(ws0, 5, ["ลำดับ", "รายการงาน", "หน่วย", "ปริมาณสุทธิ (Net Qty)", "% เผื่อวัสดุ", "ปริมาณรวมเผื่อ (Total Qty)", "ค่าวัสดุต่อหน่วย",
             "รวมค่าวัสดุ", "ค่าแรงต่อหน่วย", "รวมค่าแรง", "รวมเป็นเงินทั้งสิ้น (บาท)"], [7, 46, 8, 14, 10, 14, 13, 15, 13, 15, 17])
STEEL_USE = {}
for q in QTO["steel"]: STEEL_USE.setdefault(q["sec"], []).append(q["member"].split(" ")[0])
STEEL_USE = {k: ", ".join(sorted(set(v))) for k, v in STEEL_USE.items()}
S2, S3, S4, S5, S6 = "'02_Footing_Backup'", "'03_Column_Backup'", "'04_Beam_Backup'", "'05_Slab_Backup'", "'06_Roof_Steel_Backup'"
CATS = [
    ("1", "งานฐานราก", [
        *[("%s ยาว %g ม. (ราคาประมาณ — แก้ตามผู้ผลิต/ผลเจาะดิน)" % (PILE_CAT[pk]["label"], pl_), "ต้น", '=SUMIFS(%s!AF6:AF%d,%s!AK6:AK%d,"%s",%s!AL6:AL%d,%g)' % (S2, FT2 - 1, S2, FT2 - 1, pk, S2, FT2 - 1, pl_),
           "PILE", round(PILE_CAT[pk]["price_m"] * pl_, -1), round(PILE_CAT[pk]["labour_m"] * pl_, -1)) for (pk, pl_) in sorted(SUM["footing"]["pile_groups"])],
        ("ขุดดินฐานราก", "ลบ.ม.", "=%s!G%d" % (S2, FT2), "EXC", 0, 120),
        ("ทรายหยาบรองพื้นหนา 5 ซม.", "ลบ.ม.", "=%s!H%d" % (S2, FT2), "SAND", 500, 100),
        ("คอนกรีตหยาบหนา 5 ซม.", "ลบ.ม.", "=%s!I%d" % (S2, FT2), "LEAN", 1900, 350),
        ("คอนกรีตโครงสร้างฐานราก f'c %g ksc" % MAT["fc"], "ลบ.ม.", "=%s!J%d" % (S2, FT2), "CON", 2350, 450),
        ("ไม้แบบฐานราก", "ตร.ม.", "=%s!K%d" % (S2, FT2), "FORM", 280, 180),
        ("เหล็กเสริม %s (SD%d) ฐานราก" % ("/".join("DB%d" % d for d in sorted(set(q.get("db", 12) for q in QTO["footing"]))), MAT["fy"] / 100), "กก.", "=%s!O%d" % (S2, FT2), "DB12" if max(q.get("db", 12) for q in QTO["footing"]) <= 12 else "DB16", 24.5, 3.5),
        ("ดินถมกลับบดอัด", "ลบ.ม.", "=%s!AB%d" % (S2, FT2), "EXC", 0, 100)] + ([
        ("คานเชื่อมฐานราก: ขุดดิน", "ลบ.ม.", "='02b_Strap_Backup'!P%d" % FT2b, "EXC", 0, 120),
        ("คานเชื่อมฐานราก: ทรายหยาบรองพื้นหนา 5 ซม.", "ลบ.ม.", "='02b_Strap_Backup'!R%d" % FT2b, "SAND", 500, 100),
        ("คานเชื่อมฐานราก: คอนกรีตหยาบหนา 5 ซม.", "ลบ.ม.", "='02b_Strap_Backup'!Q%d" % FT2b, "LEAN", 1900, 350),
        ("คอนกรีตโครงสร้างคานเชื่อมฐานราก f'c %g ksc" % MAT["fc"], "ลบ.ม.", "='02b_Strap_Backup'!M%d" % FT2b, "CON", 2350, 450),
        ("ไม้แบบคานเชื่อมฐานราก", "ตร.ม.", "='02b_Strap_Backup'!N%d" % FT2b, "FORM", 280, 180)] +
        [("เหล็กเสริม DB%d (SD%d) คานเชื่อมฐานราก" % (d_, MAT["fy"] / 100), "กก.", "='02b_Strap_Backup'!W%d" % rr_, "DB%d" % d_ if d_ in (12, 16, 20) else "DB20", 24.5, 3.5) for d_, rr_ in sorted(STRAP_DBROW.items())] +
        [("เหล็กปลอก RB9 (SR24) คานเชื่อมฐานราก", "กก.", "='02b_Strap_Backup'!AE%d" % FT2b, "RB9", 26, 4),
         ("คานเชื่อมฐานราก: ดินถมกลับบดอัด", "ลบ.ม.", "='02b_Strap_Backup'!S%d" % FT2b, "EXC", 0, 100)] if FT2b else [])),
    ("2", "งานเสา (ตอม่อและชั้น 1)", [
        ("คอนกรีตตอม่อ f'c " + "%g" % MAT["fc"] + " ksc", "ลบ.ม.", "=%s!R%d" % (S2, FT2), "CON", 2350, 450),
        ("ไม้แบบตอม่อ", "ตร.ม.", "=%s!S%d" % (S2, FT2), "FORM", 280, 180),
        ("คอนกรีตเสาชั้น 1 f'c " + "%g" % MAT["fc"] + " ksc", "ลบ.ม.", "=%s!H%d" % (S3, FT3), "CON", 2350, 450),
        ("ไม้แบบเสาชั้น 1", "ตร.ม.", "=%s!I%d" % (S3, FT3), "FORM", 280, 180),
        ("เหล็กเสริม DB12 (SD" + "%d" % (MAT["fy"] / 100) + ") ตอม่อ+เสา", "กก.", "=%s!X%d+%s!M%d" % (S2, FT2 + 1, S3, FT3 + 1), "DB12", 24.5, 3.5),
        ("เหล็กเสริม DB16 (SD" + "%d" % (MAT["fy"] / 100) + ") ตอม่อ+เสา", "กก.", "=%s!X%d+%s!M%d" % (S2, FT2 + 2, S3, FT3 + 2), "DB16", 24.5, 3.5),
        ("เหล็กเสริม DB20 (SD" + "%d" % (MAT["fy"] / 100) + ") ตอม่อ+เสา", "กก.", "=%s!X%d+%s!M%d" % (S2, FT2 + 3, S3, FT3 + 3), "DB20", 24.5, 3.5),
        *([("เหล็กเสริม DB25 (SD" + "%d" % (MAT["fy"] / 100) + ") เสา", "กก.", "=%s!M%d" % (S3, FT3 + 4), "DB20", 24.5, 3.5)] if any(q.get("db") == 25 for q in QTO["column"]) else []),
        ("เหล็กปลอก RB6 (SR24) ตอม่อ+เสา", "กก.", "=%s!Z%d+%s!P%d" % (S2, FT2, S3, FT3), "RB6", 28, 4)]),
    ("3", "งานคาน (คานคอดินชั้น 1 และคานหลังคา ค.ส.ล.)", [
        ("คอนกรีตคานคอดินชั้น 1 f'c " + "%g" % MAT["fc"] + " ksc", "ลบ.ม.", "=%s!B%d" % (S4, B_SUM["ชั้น 1"]), "CON", 2350, 450),
        ("ไม้แบบคานคอดินชั้น 1", "ตร.ม.", "=%s!C%d" % (S4, B_SUM["ชั้น 1"]), "FORM", 280, 180),
        ("เหล็กเสริม DB12 (SD" + "%d" % (MAT["fy"] / 100) + ") คานคอดินชั้น 1", "กก.", "=%s!D%d" % (S4, B_SUM["ชั้น 1"]), "DB12", 24.5, 3.5),
        ("เหล็กเสริม DB16 (SD" + "%d" % (MAT["fy"] / 100) + ") คานคอดินชั้น 1", "กก.", "=%s!E%d" % (S4, B_SUM["ชั้น 1"]), "DB16", 24.5, 3.5),
        ("เหล็กเสริม DB20 (SD" + "%d" % (MAT["fy"] / 100) + ") คานคอดินชั้น 1", "กก.", "=%s!F%d" % (S4, B_SUM["ชั้น 1"]), "DB20", 24.5, 3.5),
        *([("เหล็กเสริม DB25 (SD" + "%d" % (MAT["fy"] / 100) + ") คานคอดินชั้น 1", "กก.", "=%s!G%d" % (S4, B_SUM["ชั้น 1"]), "DB20", 24.5, 3.5)] if any(25 in (q.get("dt"), q.get("db")) for q in QTO["beam"] if q.get("level") == F) else []),
        ("เหล็กปลอก RB6 (SR24) คานคอดินชั้น 1", "กก.", "=%s!H%d" % (S4, B_SUM["ชั้น 1"]), "RB6", 28, 4),
        *([("เหล็กปลอก RB9 (SR24) คานคอดินชั้น 1 (ปลอกปิดรับแรงบิด)", "กก.", "=%s!I%d" % (S4, B_SUM["ชั้น 1"]), "RB9", 26, 4)] if any(q.get("sd", 6) == 9 and q["level"] == F for q in QTO["beam"]) else []),
        *([("เหล็กปลอก RB12 (SR24) คานคอดินชั้น 1", "กก.", "=%s!J%d" % (S4, B_SUM["ชั้น 1"]), "RB12", 26, 4)] if any(q.get("sd", 6) == 12 and q["level"] == F for q in QTO["beam"]) else []),
        ("คอนกรีตคานหลังคา f'c " + "%g" % MAT["fc"] + " ksc", "ลบ.ม.", "=%s!B%d" % (S4, B_SUM["หลังคา"]), "CON", 2350, 450),
        ("ไม้แบบคานหลังคา", "ตร.ม.", "=%s!C%d" % (S4, B_SUM["หลังคา"]), "FORM", 280, 180),
        ("เหล็กเสริม DB12 (SD" + "%d" % (MAT["fy"] / 100) + ") คานหลังคา", "กก.", "=%s!D%d" % (S4, B_SUM["หลังคา"]), "DB12", 24.5, 3.5),
        ("เหล็กเสริม DB16 (SD" + "%d" % (MAT["fy"] / 100) + ") คานหลังคา", "กก.", "=%s!E%d" % (S4, B_SUM["หลังคา"]), "DB16", 24.5, 3.5),
        ("เหล็กเสริม DB20 (SD" + "%d" % (MAT["fy"] / 100) + ") คานหลังคา", "กก.", "=%s!F%d" % (S4, B_SUM["หลังคา"]), "DB20", 24.5, 3.5),
        ("เหล็กปลอก RB6 (SR24) คานหลังคา", "กก.", "=%s!H%d" % (S4, B_SUM["หลังคา"]), "RB6", 28, 4),
        *([("เหล็กปลอก RB9 (SR24) คานหลังคา (ปลอกปิดรับแรงบิด)", "กก.", "=%s!I%d" % (S4, B_SUM["หลังคา"]), "RB9", 26, 4)] if any(q.get("sd", 6) == 9 and q["level"] == Rf for q in QTO["beam"]) else []),
        *([("เหล็กปลอก RB12 (SR24) คานหลังคา", "กก.", "=%s!J%d" % (S4, B_SUM["หลังคา"]), "RB12", 26, 4)] if any(q.get("sd", 6) == 12 and q["level"] == Rf for q in QTO["beam"]) else []),
        ]),
    ("4", "งานพื้น", [
        ("แผ่นพื้นสำเร็จรูปอัดแรงท้องเรียบ หนา 5 ซม. (PS)", "ตร.ม.", "=%s!I%d" % (S5, FT5), "PLANK", 320, 60),
        ("คอนกรีตทับหน้าพื้น PS หนา 5 ซม.", "ลบ.ม.", "=%s!J%d" % (S5, FT5), "CON", 2350, 450),
        ("Wire mesh Ø4 มม. @0.15x0.15 ม.", "ตร.ม.", "=%s!K%d" % (S5, FT5), "MESH", 45, 10),
        ("คอนกรีตพื้นหล่อในที่ S1 หนา 10 ซม.", "ลบ.ม.", "=%s!B%d" % (S5, S_SUM["twoway"]), "CON", 2350, 450),
        ("ไม้แบบท้องพื้น S1", "ตร.ม.", "=%s!C%d" % (S5, S_SUM["twoway"]), "FORM", 280, 180),
        ("เหล็กเสริม RB9 (SR24) พื้น S1", "กก.", "=%s!E%d" % (S5, S_SUM["twoway"]), "RB9", 26, 4),
        ("ทรายรองพื้น GS หนา 5 ซม.", "ลบ.ม.", "=%s!D%d" % (S5, S_SUM["ground"]), "SAND", 500, 100),
        ("คอนกรีตพื้นวางบนดิน GS หนา 10 ซม.", "ลบ.ม.", "=%s!B%d" % (S5, S_SUM["ground"]), "CON", 2350, 450),
        ("ไม้แบบขอบพื้น GS", "ตร.ม.", "=%s!C%d" % (S5, S_SUM["ground"]), "FORM", 280, 180),
        ("เหล็กเสริม RB9 (SR24) พื้น GS", "กก.", "=%s!E%d" % (S5, S_SUM["ground"]), "RB9", 26, 4)] + ([
        ("คอนกรีตพื้นยื่น CS หล่อในที่ f'c %g ksc" % MAT["fc"], "ลบ.ม.", "=%s!G%d" % (S5, CS_ROW), "CON", 2350, 450),
        ("ไม้แบบพื้นยื่น CS (ท้อง + ขอบ)", "ตร.ม.", "=%s!H%d" % (S5, CS_ROW), "FORM", 280, 200),
        ("เหล็กเสริม DB12 (SD%d) พื้นยื่น CS" % (MAT["fy"] / 100), "กก.", "=%s!L%d" % (S5, CS_ROW), "DB12", 24.5, 3.5),
        ("เหล็กเสริม RB9 (SR24) พื้นยื่น CS", "กก.", "=%s!N%d+%s!O%d" % (S5, CS_ROW, S5, CS_ROW), "RB9", 26, 4)] if CS_ROW else []) + ([
        ("คอนกรีตบันได ค.ส.ล. (ท้องบันได ขั้น ชานพัก คาน/เสาชานพัก)", "ลบ.ม.", "=%s!G%d" % (S5, STR_ROW), "CON", 2350, 450),
        ("ไม้แบบบันได", "ตร.ม.", "=%s!H%d" % (S5, STR_ROW), "FORM", 280, 220),
        ("เหล็กเสริม DB12 (SD" + "%d" % (MAT["fy"] / 100) + ") บันได", "กก.", "=%s!K%d" % (S5, STR_ROW), "DB12", 24.5, 3.5),
        ("เหล็กเสริม RB9 (SR24) บันได", "กก.", "=%s!L%d" % (S5, STR_ROW), "RB9", 26, 4)] if STR_ROW else []) + ([
        ("เหล็กเสริม DB16 (SD" + "%d" % (MAT["fy"] / 100) + ") บันได", "กก.", "=%s!N%d" % (S5, STR_ROW), "DB16", 24.5, 3.5)] if STR_ROW and any(d_["q"].get("L16", 0) > 0 for d_ in STAIR_DES) else []) + ([
        ("เหล็กปลอก RB6 (SR24) คาน/เสาชานพักบันได", "กก.", "=%s!P%d" % (S5, STR_ROW), "RB6", 26, 4)] if STR_ROW and any(d_["q"].get("L6", 0) > 0 for d_ in STAIR_DES) else []) + ([
        ("เหล็กเสริม DB20 (SD" + "%d" % (MAT["fy"] / 100) + ") บันได", "กก.", "=%s!R%d" % (S5, STR_ROW), "DB20", 24.5, 3.5)] if STR_ROW and any(d_["q"].get("L20", 0) > 0 for d_ in STAIR_DES) else []) + ([
        ("คอนกรีตพื้นหลังคา Flat Slab หนา %.3f ม.%s f'c %g ksc" % (FLAT["t"], " + drop panel" if FLAT["head"] == "drop" else "", MAT["fc"]), "ลบ.ม.", round(SUM["flat"]["conc"], 3), "CON", 2350, 450),
        ("ไม้แบบพื้นหลังคา Flat Slab (ท้อง + ขอบ + แป้นหัวเสา)", "ตร.ม.", round(SUM["flat"]["form"], 3), "FORM", 280, 200),
    ] + [("เหล็กเสริม DB%d (SD%d) พื้นหลังคา Flat Slab" % (db_, MAT["fy"] / 100), "กก.", round(kg_, 2), "DB%d" % db_, 24.5, 3.5)
         for db_, kg_ in sorted((SUM["flat"].get("steel_by") or {12: SUM["flat"]["steel"]}).items()) if kg_ > 0] if FLAT and FLAT["panels"] else [])),
    ("5", "งานโครงหลังคาเหล็กรูปพรรณ (รวมทาสีกันสนิม)", [
        ] + [("เหล็กรูปพรรณ %s มม. (%s)" % (sec, STEEL_USE.get(sec, "")), "กก.", "=%s!G%d" % (S6, ST_SUM[sec]), "STEEL", 33, 12) for sec in sorted(STEEL_W) if sum(q["L"] * q["n"] * q["w"] for q in QTO["steel"] if q["sec"] == sec) > 1e-6]),
]
if SUM.get("brace"):                                 # roof-plane bracing rods → category 5
    for c_ in CATS:
        if c_[0] == "5": c_[2].append(("เหล็กกลม RB%d (SR24) ค้ำยันไขว้ในระนาบหลังคา %d เส้น รวมปลายเกลียว/เกลียวเร่ง" % (SUM["brace"]["db"], SUM["brace"]["n"]), "กก.", round(SUM["brace"]["kg"], 2), "STEEL", 30, 12))
if SUM.get("ties"):                                  # tie columns / lintels of the masonry walls (engine WALLW ; par.boq_ties)
    T_ = SUM["ties"]
    CATS.append(("6", "งานเสาเอ็น-ทับหลัง ค.ส.ล. ผนังก่อ (เสาเอ็น %.1f ม. ทับหลัง %.1f ม.%s)" % (T_["Ltc"], T_["Lln"], (" ทับหลังเหนือช่องเปิด %.1f ม." % T_["Lop"]) if T_.get("Lop") else ""), [
        ("คอนกรีตเสาเอ็น-ทับหลัง (หนาเท่าผนัง)", "ลบ.ม.", "=" + TIE_TOT[7], "CON", 2350, 450),
        ("ไม้แบบเสาเอ็น-ทับหลัง", "ตร.ม.", "=" + TIE_TOT[8], "FORM", 280, 180),
        ("เหล็กเสริม RB9 (SR24) เสาเอ็น-ทับหลัง", "กก.", "=" + TIE_TOT[9], "RB9", 26, 4),
        ("เหล็กปลอก RB6 (SR24) เสาเอ็น-ทับหลัง", "กก.", "=" + TIE_TOT[12], "RB6", 28, 4)] +
        [("เหล็กเสริม DB%d (SD%d) ทับหลังเหนือช่องเปิด" % (d_, MAT["fy"] / 100), "กก.", "=" + TIE_TOT[c_], "DB%d" % d_, 24.5, 3.5) for d_, c_ in ((12, 10), (16, 11)) if T_.get("w%d" % d_)]))
if any(SUM.get("smf", {}).values()):                 # SMF plastic-hinge hoops (beyond the regular stirrups / ties) → category 3
    for c_ in CATS:
        if c_[0] == "3":
            for d_, v_ in SUM["smf"].items():
                if v_ > 0: c_[2].append(("เหล็กปลอกเพิ่มช่วงข้อหมุนพลาสติก (SMF, R = 8) %s%d" % ("RB" if d_ == 9 else "DB", d_), "กก.", round(v_, 2), "RB9" if d_ == 9 else "DB12", 26 if d_ == 9 else 24.5, 4 if d_ == 9 else 3.5))
if QTO.get("conns"):                                 # steel connections → category 5
    for c_ in CATS:
        if c_[0] == "5":
            c_[2].append(("แผ่นเหล็กรองรับ/แผ่นฐาน จุดต่อโครงหลังคา (ตาม 08_SteelConn_Backup)", "กก.", "='08_SteelConn_Backup'!G%d" % CON_TOT, "STEEL", 33, 12))
            if any(q["anc"] or q["bolts"] for q in QTO["conns"]): c_[2].append(("สลักเกลียว/พุกยึด จุดต่อโครงหลังคา (ตาม 08_SteelConn_Backup)", "ตัว", "='08_SteelConn_Backup'!J%d" % CON_TOT, "BOLT", 25, 10))
            if any(q["kg_cl"] for q in QTO["conns"]): c_[2].append(("ฉากยึดแป L50x50x5", "กก.", "='08_SteelConn_Backup'!K%d" % CON_TOT, "STEEL", 33, 12))
if SW_TOT:                                           # structural walls / lift cores + their footings → category 7
    CATS.append(("7", "งานผนังรับแรงเฉือน / แกนลิฟต์ ค.ส.ล. และฐานรากผนัง", [
        *([("%s ยาว %g ม. ใต้ฐานรากผนัง/แกนลิฟต์" % (PILE_CAT[LOAD["pile"]]["label"], LOAD["pile_L"]), "ต้น", "=" + SW_TOT["f13"], "PILE", round(PILE_CAT[LOAD["pile"]]["price_m"] * LOAD["pile_L"], -1), round(PILE_CAT[LOAD["pile"]]["labour_m"] * LOAD["pile_L"], -1))]
          if any(q.get("npile") for q in QTO["swall_ftg"]) else []),
        ("ฐานรากผนัง: ขุดดิน", "ลบ.ม.", "=" + SW_TOT["f5"], "EXC", 0, 120), ("ฐานรากผนัง: ทรายหยาบรองพื้นหนา 5 ซม.", "ลบ.ม.", "=" + SW_TOT["f6"], "SAND", 500, 100),
        ("ฐานรากผนัง: คอนกรีตหยาบหนา 5 ซม.", "ลบ.ม.", "=" + SW_TOT["f7"], "LEAN", 1900, 350),
        ("คอนกรีตโครงสร้างฐานรากผนัง f'c %g ksc" % MAT["fc"], "ลบ.ม.", "=" + SW_TOT["f8"], "CON", 2350, 450), ("ไม้แบบฐานรากผนัง", "ตร.ม.", "=" + SW_TOT["f9"], "FORM", 280, 180),
        ("เหล็กเสริม DB16 (SD%d) ฐานรากผนัง" % (MAT["fy"] / 100), "กก.", "=" + SW_TOT["f11"], "DB16", 24.5, 3.5),
        ("เหล็กเสริมบน (SD%d) ฐานรากผนัง/พื้นบ่อลิฟต์" % (MAT["fy"] / 100), "กก.", "=" + SW_TOT["f17"], "DB12", 24.5, 3.5), ("ฐานรากผนัง: ดินถมกลับบดอัด", "ลบ.ม.", "=" + SW_TOT["f12"], "EXC", 0, 100),
        ("คอนกรีตผนังรับแรงเฉือน/แกนลิฟต์ f'c %g ksc" % MAT["fc"], "ลบ.ม.", "=" + SW_TOT[6], "CON", 2350, 550), ("ไม้แบบผนัง 2 หน้า (รวมปลายผนัง)", "ตร.ม.", "=" + SW_TOT[7], "FORM", 300, 220)] +
        [("เหล็กเสริม %s (SD%d) ผนัง" % (nm_, MAT["fy"] / 100), "กก.", "=" + SW_TOT[c_], nm_ if nm_ != "DB25" else "DB20", 24.5, 3.5) for c_, nm_ in ((20, "DB12"), (21, "DB16"), (22, "DB20"), (23, "DB25"))
         if any((q["dbv"] == int(nm_[2:]) or q["dbb"] == int(nm_[2:]) or q["dbh"] == int(nm_[2:]) or q["dbe"] == int(nm_[2:])) for q in QTO["swall"])] +
        ([("เหล็กเสริม RB9 (SR24) ผนัง (เหล็กนอน/ปลอกขอบ)", "กก.", "=" + SW_TOT[24], "RB9", 26, 4)] if any(9 in (q["dbh"], q["dbe"]) for q in QTO["swall"]) else [])))
if PL_TOT:                                           # swimming pools → category 8
    _fcp = max(p_["fc"] for p_ in POOLS)
    CATS.append(("8", "งานสระว่ายน้ำ ค.ส.ล. กันซึม (ACI 350)", [
        ("คอนกรีตกันซึมผนังสระ f'c %g ksc (w/c ≤ 0.45 + สารกันซึม)" % _fcp, "ลบ.ม.", "=" + PL_TOT[8], "CON", 2650, 600),
        ("คอนกรีตกันซึมพื้นสระ f'c %g ksc" % _fcp, "ลบ.ม.", "=" + PL_TOT[9], "CON", 2650, 500),
        ("ไม้แบบผนัง 2 หน้า + ท้องพื้นสระ", "ตร.ม.", "=" + PL_TOT[10], "FORM", 300, 220)] +
        [("เหล็กเสริม DB%d (SD%d) สระ" % (d_, MAT["fy"] / 100), "กก.", "=" + PL_TOT[13 + k_], "DB%d" % min(d_, 20), 24.5, 3.5) for k_, d_ in enumerate(PL_TOT["dbs"])] +
        [("Water stop PVC 6\" รอยต่อพื้น-ผนัง", "ม.", "=" + PL_TOT[12], "FORM", 180, 60),
         ("ระบบกันซึมผิวในสระ (ซีเมนต์กันซึม 2 ชั้น / Membrane)", "ตร.ม.", "=" + PL_TOT[11], "FORM", 450, 150)]))
CATS = [c_ for c_ in CATS if c_[2]]                 # a category with nothing designed (e.g. no steel roof) is left out
r = 6; sub_rows = []
for code, nm, items in CATS:
    put(ws0, r, 1, code, font=fBb, fill=SF); put(ws0, r, 2, nm, font=fBb, fill=SF)
    for c in range(3, 12): put(ws0, r, c, None, fill=SF)
    r += 1; first = r
    for k, (it, u, f, wk, mr, lr) in enumerate(items, 1):
        put(ws0, r, 1, "%s.%d" % (code, k), al=CEN); put(ws0, r, 2, it); put(ws0, r, 3, u, al=CEN)
        put(ws0, r, 4, f, "#,##0.00", fLink)
        put(ws0, r, 5, "=" + WREF(wk), "0.0%", fLink)
        put(ws0, r, 6, "=D{r}*(1+E{r})".format(r=r), "#,##0.00")
        put(ws0, r, 7, mr, "#,##0.00", fIn, YF); put(ws0, r, 8, "=F{r}*G{r}".format(r=r), "#,##0.00")
        put(ws0, r, 9, lr, "#,##0.00", fIn, YF); put(ws0, r, 10, "=D{r}*I{r}".format(r=r), "#,##0.00")
        put(ws0, r, 11, "=H{r}+J{r}".format(r=r), "#,##0.00")
        r += 1
    put(ws0, r, 2, "รวมหมวดที่ %s %s" % (code, nm), font=fBb, fill=GF)
    for c in (1, 3, 4, 5, 6, 7, 9): put(ws0, r, c, None, fill=GF)
    for c in (8, 10, 11): put(ws0, r, c, "=SUM(%s%d:%s%d)" % (CL(c), first, CL(c), r - 1), "#,##0.00", fBb, GF)
    sub_rows.append(r); r += 2
# grand summary
def sumsub(col): return "=" + "+".join("%s%d" % (col, x) for x in sub_rows)
gs = r
labels = [("รวมค่าวัสดุ", sumsub("H")), ("รวมค่าแรง", sumsub("J")),
          ("รวมค่างานต้นทุน (Total Direct Cost = ค่าวัสดุ + ค่าแรง)", "=K%d+K%d" % (gs, gs + 1)),
          ("ค่าดำเนินการและกำไร (Factor F หรือ Overhead & Profit %)", '=IF(%s="F",K%d*(%s-1),K%d*%s)' % (CREF("MODE"), gs + 2, CREF("FF"), gs + 2, CREF("OP"))),
          ("รวมราคาสุทธิก่อนภาษีมูลค่าเพิ่ม (Sub-Total Before VAT)", "=K%d+K%d" % (gs + 2, gs + 3)),
          ("ภาษีมูลค่าเพิ่ม 7% (VAT) – กรณี Factor F รวม VAT ไว้แล้ว = 0", '=IF(%s="F",0,K%d*%s)' % (CREF("MODE"), gs + 4, CREF("VAT"))),
          ("รวมราคาค่าก่อสร้างโครงสร้างทั้งสิ้น (Grand Total Including VAT)", "=K%d+K%d" % (gs + 4, gs + 5))]
for i, (t, f) in enumerate(labels):
    rr = gs + i
    ws0.merge_cells(start_row=rr, start_column=1, end_row=rr, end_column=10)
    c = ws0.cell(rr, 1, t); c.font = fBb; c.alignment = Alignment(horizontal="right"); c.fill = GF if i < 6 else PatternFill("solid", fgColor="FFE699")
    put(ws0, rr, 11, f, "#,##0.00", fBb, GF if i < 6 else PatternFill("solid", fgColor="FFE699"))
ws0.cell(gs + 3, 12, '=IF(%s="F","Factor F = "&TEXT(%s,"0.0000"),"O&P = "&TEXT(%s,"0.0%%"))' % (CREF("MODE"), CREF("FF"), CREF("OP"))).font = fLink
if "FF" not in _PC:            # Factor F from the reference table by the direct cost (first row whose limit is not exceeded) unless the user typed a value
    _dc = "'00_BOQ_Summary'!$K$%d" % (gs + 2); _f = "%.4f" % FFT[-1][1]
    for i_ in range(len(FFT) - 1, -1, -1): _f = "IF(%s<=$B$%d,$C$%d,%s)" % (_dc, r1 + 2 + i_, r1 + 2 + i_, _f)
    ws1.cell(CROW["FF"], 3).value = "=" + _f
    ws1.cell(CROW["FF"], 4).value = "สูตร: เลือกจากตารางอ้างอิงด้านล่างตามค่างานต้นทุน (ช่อง K ของสรุป BOQ) — พิมพ์ค่าเองแทนสูตรได้"
ws0.cell(gs + 8, 1, "ตัวอักษร (บาท): ใส่ด้วยมือหลังสรุปยอด ; ขอบเขต: เฉพาะงานโครงสร้าง ไม่รวมงานสถาปัตยกรรม งานระบบ แผ่นหลังคา และค่าออกแบบ").font = Font(name=FN, size=9, italic=True)
ws0.cell(gs + 9, 1, "จัดทำโดย %s (%s) – %s" % (META["engineer"], META["license"], META["date"])).font = Font(name=FN, size=9, italic=True)
ws0.freeze_panes = "C6"
ws0.column_dimensions["L"].width = 18
for w_ in wb.worksheets:
    w_.sheet_view.showGridLines = False
    w_.page_setup.orientation = "landscape"; w_.page_setup.fitToWidth = 1; w_.sheet_properties.pageSetUpPr.fitToPage = True; w_.page_setup.fitToHeight = 0
wb.move_sheet("Ref_Thai_Steel_Table", offset=10)
OUTX = P_DIR + "/out/BOQ_and_QTO_Backup_Sheet.xlsx"
if NSTORY > 1:                                   # multi-storey labels (typical floors listed with the ground-beam level, columns over every storey)
    _rl = [("เสาชั้น 1", "เสา (ชั้น 1–%d)" % NSTORY), ("คานคอดินชั้น 1", "คานคอดิน + คานพื้นชั้น 2–%d" % NSTORY), ("งานเสา (ตอม่อและชั้น 1)", "งานเสา (ตอม่อและเสาชั้น 1–%d)" % NSTORY),
           ("วิธีคิดถอดปริมาณงานเสาชั้น 1", "วิธีคิดถอดปริมาณงานเสา (ชั้น 1–%d)" % NSTORY)]
    for _ws in wb.worksheets:
        for _row in _ws.iter_rows():
            for _c in _row:
                if isinstance(_c.value, str) and not _c.value.startswith("=") and any(a in _c.value for a, _ in _rl):
                    v_ = _c.value
                    for a, b in _rl: v_ = v_.replace(a, b)
                    _c.value = v_
wb.save(OUTX)
print("saved", [s.title for s in wb.worksheets])
