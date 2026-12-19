#!/bin/bash
# PDF (vector, e.g. "Print to PDF" from CAD) structural plan -> project.json for engine.py
# usage: bash pdf_import.sh <plan.pdf> <scale e.g. 100> <workdir> [page no. of the ground-floor structural plan, default 1]   (steps: pipeline.import_pdf)
set -eo pipefail; H=$(dirname "$(realpath "$0")")
python3 "$H/../pipeline.py" import "$(realpath "$1")" "${3:-/home/claude/pdfwork}" "${2:-100}" "${4:-1}" | grep -v "^@@ "
echo "done: ${3:-/home/claude/pdfwork}/project.json (+ overlay.png to check against the drawing)"
