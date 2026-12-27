#!/bin/bash
# copy the skill's code (master: /home/claude/proj) into core/ — code only, no project data
set -e; SRC=${1:-/home/claude/proj}; DST=$(dirname "$0")/../core
rm -rf "$DST"; mkdir -p "$DST/pdf_import" "$DST/fonts"
for f in $(cd "$SRC" && ls *.py viewer_tpl.html); do case "$f" in test_viewer.py) ;; *) cp "$SRC/$f" "$DST/";; esac; done
cp "$SRC"/pdf_import/*.py "$SRC"/pdf_import/*.sh "$DST/pdf_import/" 2>/dev/null || true
cp "$SRC"/pdf_import/extra_lines.example.json "$DST/pdf_import/" 2>/dev/null || true
cp "$SRC"/fonts/*.ttf "$SRC"/fonts/*.png "$DST/fonts/"
mkdir -p "$DST/dxf_style" && cp "$SRC"/dxf_style/*.py "$SRC"/dxf_style/style_ref.dxf "$DST/dxf_style/"
echo "core: $(ls "$DST" | wc -l) files"
