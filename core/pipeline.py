# -*- coding: utf-8 -*-
"""Run the skill's steps from Python (no bash) — used by run_fast.sh / run_full.sh in the skill workspace and by the offline program RCDesign.
  python3 pipeline.py fast|full [project dir]        คำนวณ + BOQ + JSON/DXF + หน้าโมเดล  /  ทุกไฟล์รวมรายงาน PDF และ SketchUp
  python3 pipeline.py import <dwg|dxf|pdf|mgt> <workdir> [plan index|auto | scale for PDF] [page]   แบบโครงสร้าง → project.json (dxf_import / pdf_import)
  python3 pipeline.py levels <dwg|dxf|pdf> <workdir> [more files …]                           หลายระดับ (levels_import.py)
  python3 pipeline.py arch <pdf|dwg|dxf> <workdir> [scale] [page|auto] [open] [span] [slab]    แปลนสถาปัตย์อย่างเดียว (arch_import)
Each step is a separate Python process (the scripts keep their state in module globals) ; progress(pct, text) lines go to stdout as
"@@ pct text" so the program can show a progress bar.  Steps that need a tool the computer does not have (LibreOffice recalc, Ruby,
Tesseract) are skipped with a note instead of failing."""
import os, sys, json, subprocess, shutil, zipfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rcenv  # noqa: E402

NOTES = []


def progress(p, t):
    print("@@ %d %s" % (p, t), flush=True)


def step(script, *args, cwd=None, env=None, check=True, quiet=True, timeout=3600):
    e = dict(os.environ); e.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8"); e.update(env or {})
    r = subprocess.run(rcenv.py(script, *args), cwd=cwd, env=e, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
    if not quiet and r.stdout: print(r.stdout, end="", flush=True)
    if check and r.returncode != 0:
        raise RuntimeError("%s ล้มเหลว:\n%s" % (os.path.basename(script), (r.stderr or r.stdout)[-3000:]))
    return r


def run(mode="fast", pdir=None):
    pdir = os.path.abspath(pdir or os.environ.get("RC_PROJ_DIR") or HERE)
    env = {"RC_PROJ_DIR": pdir, "PYTHONIOENCODING": "utf-8", "MPLBACKEND": "Agg"}
    os.makedirs(os.path.join(pdir, "out"), exist_ok=True)
    t0 = time.time()
    open(os.path.join(pdir, "out", "run_start.txt"), "w").write("%.0f %s" % (t0, mode))       # build_viewer: a PDF older than this run start is shown as an old set
    try: os.remove(os.path.join(pdir, "out", "autopass_log.json"))
    except OSError: pass
    ef = os.path.join(pdir, "edits.json")
    if os.path.exists(ef) and json.load(open(ef, encoding="utf-8")).get("autopass"):
        progress(5, "ออกแบบให้ผ่านอัตโนมัติ")
        r = step("autopass.py", cwd=pdir, env=env)
        open(os.path.join(pdir, "out", "autopass_run.txt"), "w", encoding="utf-8").write(r.stdout)
    progress(15, "วิเคราะห์และออกแบบ")
    for _ in range(12):                  # feedback files (sections, 3D-frame torques / moments / lateral forces) until stable ; multi-storey frames take ~8-9 runs
        r = step("engine.py", cwd=pdir, env=env)
        if not any(l.startswith("RERUN") for l in r.stdout.splitlines()): break
    else: print("คำเตือน: ผลวิเคราะห์ยังไม่นิ่งหลังรัน 12 รอบ (ค่าที่ป้อนกลับ: %s) — ผลหน้าเว็บอาจต่างจากรายการคำนวณเล็กน้อย" % "; ".join(l[6:60] for l in r.stdout.splitlines() if l.startswith("RERUN")))
    progress(45, "ถอดปริมาณ (QTO)"); step("qto.py", cwd=pdir, env=env)
    if mode == "full":
        progress(55, "รูปประกอบรายงาน"); step("figs2.py", cwd=pdir, env=env)
        progress(65, "รายงานคำนวณ PDF")
        if rcenv.chrome(): step("report.py", cwd=pdir, env=env)
        else: NOTES.append("ไม่พบ Microsoft Edge / Chrome — ข้ามรายงาน PDF")
    progress(75, "BOQ Excel"); step("excel.py", cwd=pdir, env=env)
    rc = os.environ.get("RC_RECALC") or "/mnt/skills/public/xlsx/scripts/recalc.py"
    if os.path.exists(rc) and (shutil.which("soffice") or shutil.which("libreoffice")):
        r = subprocess.run([sys.executable, rc, os.path.join(pdir, "out", "BOQ_and_QTO_Backup_Sheet.xlsx"), "120"], capture_output=True, text=True, timeout=300)
        if '"total_errors": 0' not in r.stdout: raise RuntimeError("BOQ: สูตร Excel มีข้อผิดพลาด\n" + r.stdout[-1500:])
    else: NOTES.append("BOQ: คำนวณสูตรเมื่อเปิดใน Excel")
    progress(82, "JSON + DXF"); step("cad_json.py", cwd=pdir, env=env)
    out = os.path.join(pdir, "out")
    if mode == "full":
        progress(88, "SketchUp"); step("skp_export.py", cwd=pdir, env=env)
        if shutil.which("ruby"):
            if subprocess.run(["ruby", "-c", os.path.join(out, "Structural_Model_3D_SketchUp.rb")], capture_output=True).returncode != 0: raise RuntimeError("SketchUp .rb syntax")
    zp = os.path.join(out, "CAD_SketchUp_Files.zip")
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for n in ("Structural_Drawings.dxf", "Structural_Details.dxf", "Structural_Model_3D.dae", "Structural_Model_3D_SketchUp.rb"):
            if os.path.exists(os.path.join(out, n)): z.write(os.path.join(out, n), n)
    progress(94, "หน้าโมเดล 3D"); step("build_viewer.py", cwd=pdir, env=env)
    if os.environ.get("RC_APP") != "1" and os.path.exists(os.path.join(HERE, "test_viewer.py")) and rcenv.npm("three/build/three.min.js"):
        r = step("test_viewer.py", cwd=pdir, env=env, check=False, timeout=300)
        print("\n".join(r.stdout.strip().splitlines()[-4:]), flush=True)
    progress(100, "เสร็จ (%.0f วินาที)" % (time.time() - t0))
    for n in NOTES: print("note:", n, flush=True)
    return NOTES


# ---------------------------------------------------------------- import (ports of pdf_import/*.sh)
def _pcfg(path, **kw):
    json.dump(kw, open(path, "w", encoding="utf-8"))


def istep(*a, **k):        # import steps print what they read (levels_import parses the log, e.g. "slab tops: PS … S1 …")
    k.setdefault("quiet", False); return step(*a, **k)


def pdf_page(src, page, dst):
    """one page of a PDF as its own file (pdfseparate) — PyMuPDF when Poppler is not installed"""
    t = rcenv.tool("pdfseparate")
    if t: subprocess.run([t, "-f", str(page), "-l", str(page), src, dst], check=True); return dst
    import pymupdf
    d = pymupdf.open(src); o = pymupdf.open(); o.insert_pdf(d, from_page=page - 1, to_page=page - 1); o.save(dst); return dst


def pdf_png(src, dpi, prefix, page=1):
    """pdftoppm -r dpi -png -f p -l p → prefix-<p>.png (pdftoppm pads the number to the page count's width ; one-page files give -1)"""
    t = rcenv.tool("pdftoppm")
    if t: subprocess.run([t, "-r", str(dpi), "-png", "-f", str(page), "-l", str(page), src, prefix], check=True); return
    import pymupdf
    d = pymupdf.open(src); w = len(str(len(d))); pix = d[page - 1].get_pixmap(dpi=dpi); pix.save("%s-%s.png" % (prefix, str(page).zfill(w)))


def _note(m):
    """a note for the program's project card ; printed at once so it also comes through a nested import (levels_import)"""
    print("note:", m, flush=True)


SCALES = (20, 25, 30, 40, 50, 60, 75, 100, 125, 150, 200, 250, 300, 500)

def scale_on_sheet(pdf, wd):
    """the "1:NN" written on the sheet (plan title), read by OCR in the 3 page orientations ; [] when there is no Tesseract"""
    ts = rcenv.tool("tesseract")
    if not ts: return []
    import re
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    pdf_png(pdf, 200, os.path.join(wd, "sc")); im = Image.open(os.path.join(wd, "sc-1.png")); found = []
    for r in (0, 90, 270):
        f = os.path.join(wd, "sc_r.png"); im.rotate(r, expand=True).save(f)
        out = subprocess.run([ts, f, "-", "--psm", "11"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
        found += [int(v) for v in re.findall(r"(?<![\d.])1\s?[:;]\s?(\d{2,3})(?![\d.])", out) if int(v) in SCALES]
    for f in ("sc-1.png", "sc_r.png"):
        try: os.remove(os.path.join(wd, f))
        except OSError: pass
    return found


def import_pdf(src, wd, scale=100, page=1):
    src = os.path.abspath(src); os.makedirs(wd, exist_ok=True); H = os.path.join(HERE, "pdf_import")
    pp = pdf_page(src, int(page), os.path.join(wd, "plan_page.pdf"))
    progress(6, "อ่านมาตราส่วนจากแบบ")
    try: on = scale_on_sheet(pp, wd)
    except Exception as e: on = []; _note("อ่านมาตราส่วนจากแบบไม่ได้ (%s) — ใช้ 1:%g" % (e, float(scale)))
    if len(set(on)) == 1 and on[0] != float(scale):
        _note("มาตราส่วน: ใช้ 1:%d ตามที่เขียนในแบบ (ค่าที่กรอกไว้ 1:%g)" % (on[0], float(scale))); scale = on[0]
    elif len(set(on)) > 1 and float(scale) not in on:
        _note("มาตราส่วน: ในแบบเขียนไว้หลายค่า (%s) แต่ใช้ 1:%g ตามที่กรอก — ถ้าระยะในโมเดลไม่ตรงแบบ ให้สร้างโครงการใหม่ด้วยมาตราส่วนที่ถูก" % (", ".join("1:%d" % v for v in sorted(set(on))), float(scale)))
    _pcfg(os.path.join(wd, "pcfg.json"), pdf=os.path.abspath(pp), S=72 / 25.4 * 1000 / float(scale))
    progress(10, "แปลงหน้าแบบเป็นภาพ")
    pdf_png(pp, 110, os.path.join(wd, "pg")); pdf_png(pp, 600, os.path.join(wd, "hr"))
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None; Image.open(os.path.join(wd, "hr-1.png")).rotate(90, expand=True).save(os.path.join(wd, "hr_r.png"))
    ts = rcenv.tool("tesseract")
    if ts: subprocess.run([ts, "hr_r.png", "ocr2", "--psm", "11", "-c", "tessedit_char_whitelist=BCSP123456", "tsv"], cwd=wd, capture_output=True)
    else:
        NOTES.append("ไม่มี Tesseract — ไม่อ่านตัวอักษรจากภาพ (เลขกำกับคาน/เสาอ่านจากเวกเตอร์เท่านั้น)")
        open(os.path.join(wd, "ocr2.tsv"), "w").write("level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n")
    for i, s in enumerate(("ext", "cols", "grids", "beams", "circ", "panels", "marks", "lines")):
        progress(15 + i * 8, "อ่านแบบ: " + s); istep(os.path.join(H, s + ".py"), cwd=wd)
    if istep(os.path.join(H, "sheets.py"), src, page, cwd=wd, check=False).returncode != 0: open(os.path.join(wd, "sheets.json"), "w").write("[]")
    for s in ("assemble", "overlay"): progress(85 if s == "assemble" else 95, "ประกอบโมเดล" if s == "assemble" else "ภาพซ้อนแบบ"); istep(os.path.join(H, s + ".py"), cwd=wd)
    progress(98, "แบบพื้นหลังสำหรับตรวจแปลน 2D")
    if istep(os.path.join(H, "struct_post.py"), src, page, cwd=wd, check=False).returncode != 0: _note("ไม่ได้แบบพื้นหลังของหน้าต่างตรวจแปลน 2D")
    return os.path.join(wd, "project.json")


def import_dxf(src, wd, pi="auto"):
    src = os.path.abspath(src); os.makedirs(wd, exist_ok=True); H = os.path.join(HERE, "pdf_import")
    progress(10, "อ่านไฟล์ CAD"); istep(os.path.join(H, "dxf_import.py"), src, pi, cwd=wd)
    for i, s in enumerate(("cols", "grids", "beams", "panels", "marks_dxf", "lines", "assemble", "overlay")):
        progress(20 + i * 9, "อ่านแบบ: " + s); istep(os.path.join(H, s + ".py"), cwd=wd)
    if istep("stairs_single.py", wd, cwd=wd, check=False).returncode != 0: NOTES.append("stairs: skipped")
    try:                                    # lift shafts of the plan → lift cores (lifts_read)
        import lifts_read
        for t_ in lifts_read.add_single(wd): print(t_)
    except Exception as e_: NOTES.append("lifts: skipped (%s)" % e_)
    return os.path.join(wd, "project.json")


def import_arch(src, wd, scale=100, page="auto", op=3.0, span=5.0, slab=4.0):
    src = os.path.abspath(src); os.makedirs(wd, exist_ok=True); H = os.path.join(HERE, "pdf_import")
    for n in ("pg-1.png", "hr-1.png", "vec.json", "grids.json", "levels.json"):
        try: os.remove(os.path.join(wd, n))
        except OSError: pass
    if src.lower().endswith(".pdf"):
        if istep(os.path.join(H, "sheets.py"), src, 0, cwd=wd, check=False).returncode != 0: open(os.path.join(wd, "sheets.json"), "w").write("[]")
        if page == "auto":
            s = json.load(open(os.path.join(wd, "sheets.json"), encoding="utf-8")); a = [x["page"] for x in s if x["kind"] == "arch"]; page = a[0] if a else 1
        pp = pdf_page(src, int(page), os.path.join(wd, "plan_page.pdf"))
        _pcfg(os.path.join(wd, "pcfg.json"), pdf=os.path.abspath(pp), S=72 / 25.4 * 1000 / float(scale))
        pdf_png(pp, 110, os.path.join(wd, "pg")); pdf_png(pp, 600, os.path.join(wd, "hr"))
        istep(os.path.join(H, "ext.py"), cwd=wd)
        istep(os.path.join(H, "arch.py"), op, span, slab, cwd=wd)
        istep(os.path.join(H, "grids.py"), cwd=wd, check=False)
        s = json.load(open(os.path.join(wd, "sheets.json"), encoding="utf-8"))
        for x in s: x.update(used=(x["page"] == int(page)))
        json.dump(s, open(os.path.join(wd, "sheets.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        istep(os.path.join(H, "levels.py"), src, cwd=wd, check=False)
    else:
        _pcfg(os.path.join(wd, "pcfg.json"), dxf=src, S=100.0, tof=[])
        istep(os.path.join(H, "arch.py"), op, span, slab, cwd=wd)
        istep(os.path.join(H, "grids.py"), cwd=wd, check=False)
    if not os.path.exists(os.path.join(wd, "grids.json")): json.dump({"X": {}, "Y": {}, "auto": True}, open(os.path.join(wd, "grids.json"), "w"))
    istep(os.path.join(H, "assemble.py"), cwd=wd); istep(os.path.join(H, "arch_post.py"), src, cwd=wd)
    istep(os.path.join(H, "overlay.py"), cwd=wd, check=False)
    return os.path.join(wd, "project.json")


if __name__ == "__main__":
    a = sys.argv[1:]
    try:
        if not a or a[0] in ("fast", "full"): run(a[0] if a else "fast", a[1] if len(a) > 1 else None)
        elif a[0] == "import":
            src, wd = a[1], a[2]
            if src.lower().endswith(".pdf"): import_pdf(src, wd, *(a[3:5]))
            elif src.lower().endswith(".mgt"):                   # analysis model in .mgt text format → explicit-level project (mgt_import.py)
                os.makedirs(wd, exist_ok=True); progress(20, "อ่านไฟล์ .mgt"); r = step("mgt_import.py", os.path.abspath(src), os.path.abspath(wd), quiet=False)
            else: import_dxf(src, wd, *(a[3:4]))
            print("done: %s" % os.path.join(wd, "project.json"))
        elif a[0] == "arch": import_arch(a[1], a[2], *a[3:8]); print("done: %s" % os.path.join(a[2], "project.json"))
        elif a[0] == "levels": r = step("levels_import.py", *a[1:], quiet=False); sys.exit(r.returncode)
        else: sys.exit(__doc__)
    except RuntimeError as e:
        print(str(e), file=sys.stderr); sys.exit(1)
