import os
import ezdxf, sys
doc = ezdxf.new("R2013"); doc.header["$INSUNITS"] = 4; m = doc.modelspace()
for n in ("A-GRID", "A-COL", "A-FTG", "A-TEXT", "A-WALL", "HATCH", "S-BEAM"): doc.layers.add(n)
GX = {"A": 0, "B": 4000, "C": 8000}; GY = {"1": 0, "2": 5000, "3": 10000}
def plan(ox, oy, title, cols, ftg=False, walls=False, beams=False):
    for k, v in GX.items():
        m.add_line((ox + v, oy - 1500), (ox + v, oy + 11500), dxfattribs={"layer": "A-GRID"}); m.add_circle((ox + v, oy - 1900), 400, dxfattribs={"layer": "A-GRID"}); m.add_text(k, dxfattribs={"layer": "A-GRID", "height": 350}).set_placement((ox + v, oy - 1900), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
    for k, v in GY.items():
        m.add_line((ox - 1500, oy + v), (ox + 9500, oy + v), dxfattribs={"layer": "A-GRID"}); m.add_circle((ox - 1900, oy + v), 400, dxfattribs={"layer": "A-GRID"}); m.add_text(k, dxfattribs={"layer": "A-GRID", "height": 350}).set_placement((ox - 1900, oy + v), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
    for name, mark, filled in cols:
        x, y = ox + GX[name[0]], oy + GY[name[1]]
        m.add_lwpolyline([(x - 125, y - 125), (x + 125, y - 125), (x + 125, y + 125), (x - 125, y + 125)], close=True, dxfattribs={"layer": "A-COL"})
        if filled:
            h = m.add_hatch(color=7, dxfattribs={"layer": "HATCH"}); h.paths.add_polyline_path([(x - 125, y - 125), (x + 125, y - 125), (x + 125, y + 125), (x - 125, y + 125)], is_closed=True)
        m.add_text(mark, dxfattribs={"layer": "A-TEXT", "height": 200}).set_placement((x + 300, y + 300))
        if ftg:
            m.add_lwpolyline([(x - 600, y - 600), (x + 600, y - 600), (x + 600, y + 600), (x - 600, y + 600)], close=True, dxfattribs={"layer": "A-FTG"})
            m.add_circle((x, y), 130, dxfattribs={"layer": "A-FTG"}); m.add_text("F1", dxfattribs={"layer": "A-TEXT", "height": 200}).set_placement((x - 500, y - 900))
    if walls:
        for y in (0, 10000):
            m.add_line((ox, oy + y - 50), (ox + 8000, oy + y - 50), dxfattribs={"layer": "A-WALL"}); m.add_line((ox, oy + y + 50), (ox + 8000, oy + y + 50), dxfattribs={"layer": "A-WALL"})
        m.add_line((ox - 100, oy), (ox - 100, oy + 10000), dxfattribs={"layer": "A-WALL"}); m.add_line((ox + 100, oy), (ox + 100, oy + 10000), dxfattribs={"layer": "A-WALL"})
    if beams:                                   # beams: two lines 200 mm apart between neighbouring grid lines + a mark
        xs, ys = sorted(GX.values()), sorted(GY.values())
        for y in ys:
            for a_, b_ in zip(xs, xs[1:]):
                for d in (-100, 100): m.add_line((ox + a_ + 125, oy + y + d), (ox + b_ - 125, oy + y + d), dxfattribs={"layer": "S-BEAM"})
                m.add_text("B1", dxfattribs={"layer": "A-TEXT", "height": 200}).set_placement((ox + (a_ + b_) / 2 - 200, oy + y + 200))
        for x in xs:
            for a_, b_ in zip(ys, ys[1:]):
                for d in (-100, 100): m.add_line((ox + x + d, oy + a_ + 125), (ox + x + d, oy + b_ - 125), dxfattribs={"layer": "S-BEAM"})
                m.add_text("B2", dxfattribs={"layer": "A-TEXT", "height": 200, "rotation": 90}).set_placement((ox + x - 250, oy + (a_ + b_) / 2 - 200))
    m.add_text(title, dxfattribs={"layer": "A-TEXT", "height": 500}).set_placement((ox + 2000, oy - 3500))
allc = [g + n for g in GX for n in GY]
plan(0, 0, "แปลนฐานราก", [(c, "C1", False) for c in allc], ftg=True)
plan(20000, 0, "แปลนโครงสร้างชั้น 1", [(c, "C1", True) for c in allc], beams=True)
plan(40000, 0, "แปลนโครงสร้างชั้น 2", [(c, "C2", True) for c in allc], beams=True)
plan(60000, 0, "แปลนโครงสร้างหลังคา", [(c, "C2", False) for c in allc if c not in ("A3", "C3", "B2")])
plan(0, 30000, "แปลนพื้นชั้น 1 (สถาปัตย์)", [], walls=True)
doc.saveas(sys.argv[1] if len(sys.argv) > 1 else '/home/claude/tests/t2.dxf')
