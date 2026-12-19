#!/bin/bash
# DWG/DXF structural ground-floor plan -> project.json (same pipeline as pdf_import.sh, beam marks read from the drawing text)
# usage: bash dxf_import.sh <plan.dwg|plan.dxf> <workdir> [plan index | auto]   (steps: pipeline.import_dxf)
set -eo pipefail; H=$(dirname "$(realpath "$0")")
python3 "$H/../pipeline.py" import "$(realpath "$1")" "${2:-/home/claude/dxfwork}" "${3:-auto}" | grep -v "^@@ "
echo "done: ${2:-/home/claude/dxfwork}/project.json (+ overlay.png to check against the drawing)"
