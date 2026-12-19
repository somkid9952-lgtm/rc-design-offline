#!/bin/bash
# IMPORT OPTION 2 — architectural drawings only: the skill draws the ground beams along the walls, the columns (drawn + generated) and the slabs itself
# usage: bash arch_import.sh <plan.pdf|plan.dwg|plan.dxf> <scale e.g. 100 (PDF)> <workdir> [page of the floor plan, PDF, default: first sheet classified arch]
#        [OPEN m: openings bridged by a beam, 3.0] [SPAN m: longest span before a column is added, 5.0] [SLABMAX m: room short side before a beam splits it, 4.0]
set -eo pipefail; H=$(dirname "$(realpath "$0")")   # steps: pipeline.import_arch
python3 "$H/../pipeline.py" arch "$(realpath "$1")" "${3:-/home/claude/archwork}" "${2:-100}" "${4:-auto}" "${5:-3.0}" "${6:-5.0}" "${7:-4.0}" | grep -v "^@@ "
echo "done: ${3:-/home/claude/archwork}/project.json (option 2: beams / columns / slabs drawn by the skill — review them in the 2D plan window of the model page)"
