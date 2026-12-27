#!/bin/bash
# bundle a computed project as the program's example (examples/<name>): inputs + computed outputs, page rebuilt with local file links
# usage: bash build/make_example.sh <workdir> <name> "<display name>"
set -e
SRC="$1"; NAME="$2"; DISP="$3"; ROOT="$(cd "$(dirname "$0")/.." && pwd)"; DST="$ROOT/examples/$NAME"
rm -rf "$DST"; mkdir -p "$DST/out" "$DST/.db" "$DST/work"
for f in project.json edits.json auto_sec.json hookw.json pcfg.json; do [ -f "$SRC/$f" ] && cp "$SRC/$f" "$DST/"; done
for f in overlay.png levels_overlay.png import_report.json import_report.md; do [ -f "$SRC/$f" ] && cp "$SRC/$f" "$DST/work/"; done
for f in Engineering_Calculation_Report.pdf BOQ_and_QTO_Backup_Sheet.xlsx Structural_Model_3D.json Structural_Details.dxf Structural_Drawings.dxf \
         Structural_Model_3D.dae Structural_Model_3D_SketchUp.rb CAD_SketchUp_Files.zip drawing.json build_id.txt; do [ -f "$SRC/out/$f" ] && cp "$SRC/out/$f" "$DST/out/"; done
echo '{}' > "$DST/out/asset_urls.json"
T=$(mktemp -d); cp -r "$SRC"/. "$T"/; echo '{}' > "$T/out/asset_urls.json"
( cd "$ROOT/core" && RC_PROJ_DIR="$T" RC_FILE_URL="files/" python3 build_viewer.py >/dev/null )
cp "$T/out/Structural_Model_3D.html" "$DST/out/"; rm -rf "$T"
python3 - "$DST" "$DISP" "${4:-}" <<'PY'
import json, sys, time
d, n, src = sys.argv[1], sys.argv[2], sys.argv[3]
json.dump({"name": n, "example": True, "src": [src] if src else []}, open(d + "/rcdesign.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump({"state": "done", "pct": 100, "step": "เสร็จ", "note": "ผลคำนวณตัวอย่าง (คำนวณไว้แล้ว)", "at": time.strftime("%d/%m/%Y %H:%M")}, open(d + "/.db/runs__status.json", "w", encoding="utf-8"), ensure_ascii=False)
PY
du -sh "$DST"
