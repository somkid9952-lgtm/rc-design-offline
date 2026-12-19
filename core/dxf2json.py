# -*- coding: utf-8 -*-
"""Structural_Details.dxf -> compact drawing JSON for the CAD page of the 3D viewer (item 18).
Entities (blocks / dimensions exploded): L line [x1,y1,x2,y2] ; P polyline [[x,y]..], c closed, f filled ; C circle [x,y,r] ;
A arc [x,y,r,a0,a1] (deg) ; T text [x,y,h,rot,s,align]. Units: drawing units of the DXF (mm)."""
import json, sys, math
import ezdxf
from ezdxf.colors import aci2rgb

def conv(path):
    doc = ezdxf.readfile(path); msp = doc.modelspace()
    layers = {}
    for l in doc.layers:
        c = abs(l.dxf.color or 7); rgb = aci2rgb(c) if 0 < c < 256 else (255, 255, 255)
        layers[l.dxf.name] = dict(c="#%02x%02x%02x" % tuple(rgb), on=l.is_on())
    E = []
    def r(v): return round(v, 1)
    def add(e):
        k = e.dxftype(); ly = e.dxf.layer
        if k == "LINE": E.append(dict(t="L", l=ly, p=[r(e.dxf.start.x), r(e.dxf.start.y), r(e.dxf.end.x), r(e.dxf.end.y)]))
        elif k == "LWPOLYLINE":
            E.append(dict(t="P", l=ly, p=[[r(x), r(y)] for x, y in e.get_points("xy")], c=bool(e.closed)))
        elif k == "POLYLINE":
            E.append(dict(t="P", l=ly, p=[[r(v.dxf.location.x), r(v.dxf.location.y)] for v in e.vertices], c=bool(e.is_closed)))
        elif k == "CIRCLE": E.append(dict(t="C", l=ly, p=[r(e.dxf.center.x), r(e.dxf.center.y), r(e.dxf.radius)]))
        elif k == "ARC": E.append(dict(t="A", l=ly, p=[r(e.dxf.center.x), r(e.dxf.center.y), r(e.dxf.radius), r(e.dxf.start_angle), r(e.dxf.end_angle)]))
        elif k in ("TEXT", "MTEXT"):
            s = e.dxf.text if k == "TEXT" else e.plain_text(); h = e.dxf.height if k == "TEXT" else (e.dxf.char_height or 2.5)
            p = e.dxf.insert
            al = 0
            if k == "TEXT" and (e.dxf.halign or e.dxf.valign):
                p = e.dxf.align_point if e.dxf.hasattr("align_point") else p; al = 1 if e.dxf.halign in (1, 4) else (2 if e.dxf.halign == 2 else 0)
            E.append(dict(t="T", l=ly, p=[r(p.x), r(p.y), r(h), r(e.dxf.get("rotation", 0) or 0)], s=s, a=al))
        elif k == "HATCH":
            for path in e.paths:
                try:
                    pts = [[r(v[0]), r(v[1])] for v in path.vertices] if hasattr(path, "vertices") else None
                    if not pts:
                        pts = []
                        for ed in path.edges:
                            if ed.type.name == "LINE": pts.append([r(ed.start[0]), r(ed.start[1])])
                    if len(pts) > 2: E.append(dict(t="P", l=ly, p=pts, c=True, f=bool(e.dxf.solid_fill)))
                except Exception: pass
        elif k in ("INSERT", "DIMENSION"):
            try:
                for v in e.virtual_entities(): add(v)
            except Exception: pass
    for e in msp: add(e)
    return dict(units=doc.header.get("$INSUNITS", 4), layers=layers, ents=E)

if __name__ == "__main__":
    d = conv(sys.argv[1]); json.dump(d, open(sys.argv[2], "w"), ensure_ascii=False, separators=(",", ":"))
    print(len(d["ents"]), "entities", len(d["layers"]), "layers")
