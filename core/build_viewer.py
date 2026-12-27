import os as _os_pd; P_DIR = _os_pd.environ.get("RC_PROJ_DIR") or _os_pd.path.dirname(_os_pd.path.abspath(__file__))   # project folder: env RC_PROJ_DIR or this script's folder
import json, os, sys, time
OUT = P_DIR + "/out"
M = json.load(open(OUT + "/Structural_Model_3D.json"))
s = json.dumps(M, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
FILES = [("Engineering_Calculation_Report.pdf", "รายงานคำนวณ"), ("Wind_Seismic_Calculation_Report.pdf", "รายการคำนวณลม/แผ่นดินไหว"), ("BOQ_and_QTO_Backup_Sheet.xlsx", "BOQ Excel"),
         ("CAD_SketchUp_Files.zip", "DXF + SketchUp"), ("Structural_Model_3D.json", "โมเดล JSON")]
# url ของไฟล์ที่อัปโหลดเป็น asset ของหน้าโมเดล (upload_asset) ; ไม่มี url = ไม่แสดงปุ่ม
URLS = json.load(open(OUT + "/asset_urls.json")) if os.path.exists(OUT + "/asset_urls.json") else {}
if os.environ.get("RC_FILE_URL"):                     # offline program (RCDesign): the files are served next to the page
    URLS = {n: os.environ["RC_FILE_URL"] + n for n, _ in FILES}
def sz(n): return f"{n/1048576:.1f} MB" if n > 1048576 else f"{n/1024:.0f} KB"
# a PDF older than the model JSON comes from an earlier full run (⚡ Run เร็ว skips the PDF reports): flagged on the page with its date
try: _JT = float(open(OUT + "/run_start.txt").read().split()[0])          # start of the last pipeline run (pipeline.py)
except Exception: _JT = os.path.getmtime(OUT + "/Structural_Model_3D.json") - 600
def _when(t):
    try:
        from zoneinfo import ZoneInfo; import datetime as _dt
        return _dt.datetime.fromtimestamp(t, ZoneInfo("Asia/Bangkok")).strftime("%d/%m %H:%M")
    except Exception: return time.strftime("%d/%m %H:%M", time.localtime(t))
def _fi(n, l):
    t = os.path.getmtime(f"{OUT}/{n}"); d = {"name": n, "label": l, "url": URLS[n], "size": sz(os.path.getsize(f"{OUT}/{n}")), "date": _when(t)}
    if n.endswith(".pdf") and t < _JT - 1: d["stale"] = True
    return d
build = {"id": f"{M['metadata'].get('model_rev','')}-{int(time.time())}",
         "files": [_fi(n, l) for n, l in FILES if os.path.exists(f"{OUT}/{n}") and (URLS.get(n, "").startswith("/_blob/") or os.environ.get("RC_FILE_URL"))]}
open(OUT + "/build_id.txt", "w").write(build["id"])
import subprocess
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "dxf2json.py"), OUT + "/Structural_Details.dxf", OUT + "/drawing.json"], check=True, capture_output=True)
DRW = open(OUT + "/drawing.json").read().replace("</", "<\\/")
html = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "viewer_tpl.html"), encoding="utf-8").read().replace("__DRAWING__", DRW).replace("__MODEL__", s).replace("__BUILD__", json.dumps(build, ensure_ascii=False))
open(OUT + "/Structural_Model_3D.html", "w").write(html)
print(len(html), build["id"])
