# -*- coding: utf-8 -*-
"""One-off: build the drawing-style template (style_ref.dxf) from a user's sample DWG/DXF.
python3 make_template.py <sample.dxf (dwg2dxf output)> <insert-name map json | -> <out.dxf>
Copies every layer / linetype / text style / dim style and the symbol blocks the styled writer uses, plus the
typical-detail areas as blocks (TYP_*). LibreDWG writes anonymous block references as "*U" — the map (INSERT handle → block name, from dwgread JSON) repairs them."""
import sys, json, ezdxf
from ezdxf.addons import Importer
src = ezdxf.readfile(sys.argv[1])
if sys.argv[2] != "-":
    ih = json.load(open(sys.argv[2])); names = set(b.name for b in src.blocks)
    for lay in [src.modelspace()] + list(src.blocks):
        for e in lay:
            if e.dxftype() == "INSERT" and e.dxf.name not in names and ih.get(e.dxf.handle) in names: e.dxf.name = ih[e.dxf.handle]
dst = ezdxf.new("R2018"); dst.units = ezdxf.units.M
imp = Importer(src, dst)
imp.import_tables(["layers", "linetypes", "styles", "dimstyles"], replace=True)
BLOCKS = ["column bubble2", "PL11", "PS", "PSX", "PSY", "P35", "Cut-Symbol", "DIMA", "DIM1", "DOT1", "_Oblique", "@40-TICK DIM", "DIM-2", "Mark-2", "TICK1"]
imp.import_blocks([b for b in BLOCKS if b in src.blocks])
msp = src.modelspace()
from ezdxf import bbox
def area_block(name, x0, x1, y0, y1):
    """entities whose box centre lies in the window → one block (base point = lower-left of the window)"""
    ents = []
    for e in msp:
        try: b = bbox.extents([e])
        except Exception: continue
        if not b.has_data: continue
        cx, cy = (b.extmin.x + b.extmax.x) / 2, (b.extmin.y + b.extmax.y) / 2
        if x0 <= cx <= x1 and y0 <= cy <= y1: ents.append(e)
    blk = dst.blocks.new(name, base_point=(x0, y0))
    def flat(es, depth=0):                  # dimensions → their drawn geometry (their *D blocks do not survive the import) ; nested blocks with dimensions likewise
        out = []
        for e in es:
            if e.dxftype() == "DIMENSION":
                try: out += list(e.virtual_entities())
                except Exception: pass
            elif e.dxftype() == "INSERT" and depth < 3 and any(q.dxftype() == "DIMENSION" for q in src.blocks.get(e.dxf.name) or []):
                out += flat(list(e.virtual_entities()), depth + 1)
            else: out.append(e)
        return out
    ents = flat(ents)
    real = [e for e in ents if e.doc is src and e.dxf.handle]; virt = [e for e in ents if not (e.doc is src and e.dxf.handle)]
    imp.import_entities(real, blk)
    for e in virt:
        try: blk.add_entity(e.copy())
        except Exception: pass
    return len(ents)
AREAS = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
for k, (x0, x1, y0, y1) in AREAS.items(): print(k, area_block(k, x0, x1, y0, y1))
imp.finalize()
au = dst.audit(); dst.saveas(sys.argv[3]); print("audit fixes", len(au.fixes), "errors", len(au.errors)); print("template", sys.argv[3], len(dst.blocks), "blocks", len(dst.layers), "layers")
