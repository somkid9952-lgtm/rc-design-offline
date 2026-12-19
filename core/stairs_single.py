# -*- coding: utf-8 -*-
"""Stairs of a single-plan DWG/DXF import (pdf_import/dxf_import.sh last step): flights read by stairs_read.py on the imported plan ;
stairs from the floor level up one storey (zt = floor + par story height, default 3.00 m — ตรวจในหน้าโมเดล) ; the stair outline lines
the beam reader took for beams are removed (planops beam-) ; project.json stairs / import_notes."""
import sys, os, json, glob
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import cad_import as CI, stairs_read as SR, planops

def main(work):
    pj = os.path.join(work, "project.json"); fp = os.path.join(work, "dxf_plan.json")
    if not (os.path.exists(pj) and os.path.exists(fp)): return []
    PJ = json.load(open(pj)); F = json.load(open(fp)); pc = json.load(open(os.path.join(work, "pcfg.json")))
    dx = [p for p in glob.glob(os.path.join(work, "*.dxf"))]
    if not dx: return []
    D = CI.read(dx[0]); bx0, by0, bx1, by1 = F["bbox"]; k = F["k"]; S = pc.get("S", 100.0)
    xf = lambda X, Y: ((X - bx0) * k - pc.get("X0", 0.0) / S, (by1 - Y) * k - pc.get("Y0", 0.0) / S)
    found = SR.detect(D, F["bbox"], k, xf)
    zb = max([float(z.get("top", 0.2)) for z in PJ.get("slabs") or []] or [0.2]); zt = zb + float((PJ.get("par") or {}).get("story_h", 3.0))
    st_, ops, notes = [], [], []
    for s in found:
        sid = "ST%d" % (len(st_) + 1); sp = SR.spurious_lines(PJ["lines"], s["box"], PJ["cols"])
        st_.append(dict(id=sid, type=s["type"], x1=float(s["x1"]), y1=float(s["y1"]), x2=float(s["x2"]), y2=float(s["y2"]), w=float(s["w"]), zb=zb, zt=zt, src="import", lev=1,
                        **({"box": [float(v) for v in s["geom_box"]], "up": s.get("up", "y+")} if s.get("geom_box") else {}),
                        **({"side": s["side"]} if s.get("side") else {}), **({"gap": float(s["gap"])} if s.get("gap") is not None else {})))
        ops += [dict(op="beam-", id=l) for l in sp]
        notes.append(dict(kind="stair", t="บันได %s (%s) กว้าง %.2f ม. %d ลูกนอนในแบบ ; ระดับ +%.2f → +%.2f (สมมติสูงชั้น %.2f ม. — ตรวจ)%s ; ตัดเส้นขอบบันไดที่อ่านเป็นคาน %d แนว" % (
            sid, s["type"], s["w"], s["treads"], zb, zt, zt - zb, "" if s["up_known"] else " ; ไม่พบคำ UP/DN — ตรวจทิศขึ้น", len(sp))))
    if ops: planops.apply(PJ, {"ops": ops})
    if st_:
        PJ["stairs"] = st_; PJ["import_notes"] = (PJ.get("import_notes") or []) + notes; PJ["plan_review"] = True
        json.dump(PJ, open(pj, "w"), ensure_ascii=False, indent=1)
    print("stairs:", [n["t"] for n in notes] or "none")
    return st_

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.getcwd())
