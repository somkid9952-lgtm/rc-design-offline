# -*- coding: utf-8 -*-
"""Export model members to Collada (.dae, SketchUp-importable) and a SketchUp Ruby builder (.rb).
Plan coordinates are written with y' = YT - y so the model has the same handedness as the structural plan (grid 1 at the north/top, no mirror)."""
import os as _os_pd; P_DIR = _os_pd.environ.get("RC_PROJ_DIR") or _os_pd.path.dirname(_os_pd.path.abspath(__file__))   # project folder: env RC_PROJ_DIR or this script's folder
import json, math
import numpy as np
J = json.load(open(P_DIR + "/out/Structural_Model_3D.json"))
sec = J["sections"]; nodes = {n["id"]: n for n in J["nodes"]}
YT = round(max(n.get('y', 0) for n in J['nodes']) + 1.0, 1)
def tf(p): return (p[0], YT - p[1], p[2])
def abox(c1, c2):
    x1, y1, z1 = c1; x2, y2, z2 = c2
    return [(x1, y1, z1), (x2, y1, z1), (x2, y2, z1), (x1, y2, z1), (x1, y1, z2), (x2, y1, z2), (x2, y2, z2), (x1, y2, z2)]
def obox(a, b, w, h):
    a, b = np.array(a, float), np.array(b, float); d = b - a; d /= np.linalg.norm(d)
    s = np.cross(d, [0, 0, 1.0])
    if np.linalg.norm(s) < 1e-6: s = np.array([1.0, 0, 0])
    s /= np.linalg.norm(s); u = np.cross(s, d); u /= np.linalg.norm(u)
    S, U = s * w / 2, u * h / 2
    v = [a - S - U, b - S - U, b + S - U, a + S - U, a - S + U, b - S + U, b + S + U, a + S + U]
    return [tuple(map(float, p)) for p in v]
B = []   # (name, layer, 8 vertices, info)
for e in J["elements"]:
    t = e["type"]
    if t == "beam":
        s = sec[e["section"]]; b, h = s["b_cm"] / 100, s["h_cm"] / 100
        (x1, y1, z), (x2, y2, _) = e["start"], e["end"]
        if abs(y1 - y2) < 1e-6: c1, c2 = (min(x1, x2), y1 - b / 2, z - h), (max(x1, x2), y1 + b / 2, z)
        else: c1, c2 = (x1 - b / 2, min(y1, y2), z - h), (x1 + b / 2, max(y1, y2), z)
        if e.get("steel"):
            lay = "S-Beam-Roof"; info = "%s steel %s (line %s)" % (e["section"], s["name"], e["id"])
            sp = s.get("spec") or {}; ty = sp.get("type")
            if ty in ("H", "I", "U", "C", "L"):               # open profile = plates (flanges + web) so H / channel / angle read correctly in SketchUp
                ax = abs(y1 - y2) < 1e-6; H_ = sp["H"] / 1000; B_ = sp["B"] / 1000; t_ = sp["t"] / 1000; tf_ = sp.get("tf", sp["t"]) / 1000
                a1, a2 = (min(x1, x2), max(x1, x2)) if ax else (min(y1, y2), max(y1, y2)); o = y1 if ax else x1; zb = z - H_
                def pl(u1, u2, z1, z2):          # plate across the width u (offset from the beam centre line) and height z
                    return abox((a1, o + u1, z1), (a2, o + u2, z2)) if ax else abox((o + u1, a1, z1), (o + u2, a2, z2))
                if ty in ("H", "I"): parts = [pl(-B_ / 2, B_ / 2, zb, zb + tf_), pl(-B_ / 2, B_ / 2, z - tf_, z), pl(-t_ / 2, t_ / 2, zb + tf_, z - tf_)]
                elif ty in ("U", "C"): parts = [pl(-B_ / 2, B_ / 2, zb, zb + tf_), pl(-B_ / 2, B_ / 2, z - tf_, z), pl(-B_ / 2, -B_ / 2 + t_, zb + tf_, z - tf_)]
                else: parts = [pl(-B_ / 2, B_ / 2, zb, zb + t_), pl(-B_ / 2, -B_ / 2 + t_, zb + t_, z)]
                for k, v in enumerate(parts): B.append(("%s_%s_%d" % (e["section"], e["id"], k + 1), lay, v, info))
                continue
        else:
            lay = "S-Beam-Ground" if e["level"] == "floor" else ("S-Beam-Floor" if int(e.get("lev") or 1) > 1 else "S-Beam-Roof")      # 6D: beams of an upper structural level
            info = "%s %dx%d top %s bot %s %s (mark %s)" % (e["section"], s["b_cm"], s["h_cm"], s["top"], s["bottom"], s["stirrup"], e["original_mark"])
            if e.get("rebar_override"): info += " | EDITED: top +%d-DB%d L/4, bottom +%d-DB%d 3L/4" % tuple(e["rebar_override"]["top2"] + e["rebar_override"]["bot2"])
        B.append(("%s_%s" % (e["section"], e["id"]), lay, abox(c1, c2), info))
    elif t in ("column", "pedestal"):
        s = sec[e["section"]]; b = s["b_cm"] / 100; hc = s["h_cm"] / 100; n1, n2 = nodes[e["start_node"]], nodes[e["end_node"]]
        B.append(("%s_%s" % (e["section"], e["id"]), "S-Column" if t == "column" else "S-Pedestal",
                  abox((n1["x"] - b / 2, n1["y"] - hc / 2, n1["z"]), (n1["x"] + b / 2, n1["y"] + hc / 2, n2["z"])),
                  "%s %dx%d %s %s" % (e["section"], s["b_cm"], s["h_cm"], s["main"], s["tie"])))
    elif t == "footing":
        (cx, cy, cz), (Bw, L, th) = e["center"], e["size"]; s = sec[e["section"]]
        ol = e.get("outline") or []; info_ = "%s %.2fx%.2fx%.2f %s" % (e["section"], Bw, L, th, s["rebar"])
        if len(ol) > 4:                    # chamfered cap (3 / 7 piles): convex outline split into quad prisms (p0, p_i, p_i+1, p_i+2)
            pc = [(cx + p_[0], cy + p_[1]) for p_ in ol]
            for i in range(1, len(pc) - 1, 2):
                q = [pc[0], pc[i], pc[i + 1], pc[min(i + 2, len(pc) - 1)]]
                if q[3] == q[2]: q = [pc[0], pc[i - 1], pc[i], pc[i + 1]]
                B.append(("%s_%s_%d" % (e["section"], e["id"], i), "S-Footing", [(p_[0], p_[1], cz) for p_ in q] + [(p_[0], p_[1], cz + th) for p_ in q], info_))
        else:
            B.append(("%s_%s" % (e["section"], e["id"]), "S-Footing", abox((cx - Bw / 2, cy - L / 2, cz), (cx + Bw / 2, cy + L / 2, cz + th)), info_))
    elif t == "strap":                     # strap beam (ฐานคานเชื่อม) column -> column
        (x1, y1), (x2, y2), hb = e["p1"], e["p2"], e["b"] / 2
        lo, hi = ((min(x1, x2), y1 - hb, e["zb"]), (max(x1, x2), y1 + hb, e["zb"] + e["h"])) if e["ax"] == "x" else ((x1 - hb, min(y1, y2), e["zb"]), (x1 + hb, max(y1, y2), e["zb"] + e["h"]))
        B.append(("%s" % e["id"], "S-Footing", abox(lo, hi), "strap %s->%s %dx%d top %s bot %s %s" % (e["frm"], e["to"], round(e["b"] * 100), round(e["h"] * 100), e["top"], e["bot"], e["st"])))
    elif t == "swall":                     # structural wall leg: footing top → roof
        (x1, y1, z1), (x2, y2, z2) = e["start"], e["end"]; h_ = e["t_cm"] / 200.0
        c1, c2 = ((x1, y1 - h_, z1), (x2, y1 + h_, z2)) if e["orient"] == "x" else ((x1 - h_, y1, z1), (x1 + h_, y2, z2))
        B.append((e["id"], "S-ShearWall", abox(c1, c2), "wall %s t=%d cm %s" % (e["id"], e["t_cm"], ("vert %s hor %s" % (e["rebar"]["vert"], e["rebar"]["hor"])) if e.get("rebar") else "")))
    elif t == "swall_footing":
        B.append((e["id"], "S-Footing", abox((e["x"][0], e["y"][0], e["z"][0]), (e["x"][1], e["y"][1], e["z"][1])), "wall footing %s %s" % (e["wall"], e["rebar"])))
    elif t == "slab":
        z = e["z"]
        tt = e.get("t", 0.10)
        B.append(("%s" % e["id"], {"plank": "S-Slab-PS", "twoway": "S-Slab-S1", "ground": "S-Slab-GS", "cant": "S-Slab-CS"}[e["kind"]],
                  abox((e["x"][0], e["y"][0], z - tt), (e["x"][1], e["y"][1], z)), "%s %s t=%.2f" % (e["id"], e["room"], tt)))
# storeys 2..N (typical floors / per-floor plans 6C): columns run to the roof ; the floor-level beams and slabs repeated on every upper floor
#   without the spans / slabs absent there ; a slab on grade becomes the suspended S1 above
STY = J.get("storeys") or {"n": 1}
if STY.get("n", 1) > 1 and not STY.get("expl"):        # 6D explicit levels: every element already sits at its own level (no repetition)
    FLV = J.get("floors") or {}; z1 = STY["z"][0]; base = list(B)
    for i_, (nm, lay, v, info) in enumerate(base):
        if lay == "S-Column": B[i_] = (nm, lay, [(p[0], p[1], p[2] + (STY["h_above1"] if k_ >= 4 else 0.0)) for k_, p in enumerate(v)], info + " (storeys 1-%d)" % STY["n"])
    for m_ in range(2, STY["n"] + 1):
        dz = STY["z"][m_ - 1] - z1; fv = FLV.get(str(m_)) or {}; gone = set(fv.get("del_spans") or []) | set(fv.get("del_slabs") or [])
        for e in J["elements"]:
            if e["id"] in gone: continue
            if e["type"] == "beam" and e["level"] == "floor":
                s = sec[e["section"]]; b, h = s["b_cm"] / 100, s["h_cm"] / 100; (x1, y1, z), (x2, y2, _) = e["start"], e["end"]; z += dz
                if abs(y1 - y2) < 1e-6: c1, c2 = (min(x1, x2), y1 - b / 2, z - h), (max(x1, x2), y1 + b / 2, z)
                else: c1, c2 = (x1 - b / 2, min(y1, y2), z - h), (x1 + b / 2, max(y1, y2), z)
                B.append(("%s_%s_F%d" % (e["section"], e["id"], m_), "S-Beam-Floor", abox(c1, c2), "floor %d: %s %dx%d top %s bot %s %s" % (m_, e["section"], s["b_cm"], s["h_cm"], s["top"], s["bottom"], s["stirrup"])))
            elif e["type"] == "slab" and (e["kind"] != "cant" or abs(e["z"] - z1) < 0.05):
                gs = e["id"] in (STY.get("upper_gs") or []); tt = STY.get("s1_t", 0.10) if gs else e.get("t", 0.10); z = (z1 if gs else e["z"]) + dz
                B.append(("%s_F%d" % (e["id"], m_), "S-Slab-S1" if gs else {"plank": "S-Slab-PS", "twoway": "S-Slab-S1", "ground": "S-Slab-GS", "cant": "S-Slab-CS"}[e["kind"]],
                          abox((e["x"][0], e["y"][0], z - tt), (e["x"][1], e["y"][1], z)), "floor %d: %s %s t=%.2f" % (m_, e["id"], e["room"], tt)))
for m in J["roof_geom"]["members"]:
    B.append(("%s_%s" % (m["id"], m["section"].replace("□", "BOX")), "S-Steel-Roof", obox(m["a"], m["b"], m["w"], m["h"]), "%s %s L=%.2f m" % (m["member"], m["section"], m["length"])))
B = [(nm, lay, [tf(p) for p in v], info) for nm, lay, v, info in B]
COL = {"S-Footing": (0.74, 0.74, 0.72), "S-Pedestal": (0.54, 0.54, 0.52), "S-Column": (0.42, 0.42, 0.40),
       "S-Beam-Ground": (0.88, 0.48, 0.25), "S-Beam-Floor": (0.80, 0.42, 0.30), "S-ShearWall": (0.36, 0.54, 0.66), "S-Beam-Roof": (0.24, 0.48, 0.72), "S-Slab-PS": (0.95, 0.82, 0.42),
       "S-Slab-S1": (0.62, 0.79, 0.88), "S-Slab-CS": (0.55, 0.80, 0.62), "S-Slab-GS": (0.80, 0.80, 0.80), "S-Steel-Roof": (0.65, 0.21, 0.01)}
QUADS = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]

# ------------------------------------------------ Collada
def tris(v):
    c = np.mean(np.array(v), axis=0); out = []
    for q in QUADS:
        for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
            p0, p1, p2 = (np.array(v[i]) for i in t); n = np.cross(p1 - p0, p2 - p0)
            if np.dot(n, (p0 + p1 + p2) / 3 - c) < 0: t = (t[0], t[2], t[1]); n = -n
            out.append((t, n / (np.linalg.norm(n) or 1)))
    return out
X = []
X.append('<?xml version="1.0" encoding="utf-8"?>\n<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">')
X.append('<asset><contributor><authoring_tool>RC 1-storey structural model export</authoring_tool></contributor><unit name="meter" meter="1"/><up_axis>Z_UP</up_axis></asset>')
X.append("<library_effects>")
for k, c in COL.items():
    X.append('<effect id="%s-fx"><profile_COMMON><technique sid="c"><lambert><diffuse><color>%.3f %.3f %.3f 1</color></diffuse></lambert></technique></profile_COMMON></effect>' % (k, *c))
X.append("</library_effects><library_materials>")
for k in COL: X.append('<material id="%s-mat" name="%s"><instance_effect url="#%s-fx"/></material>' % (k, k, k))
X.append("</library_materials><library_geometries>")
for i, (nm, lay, v, info) in enumerate(B):
    tr = tris(v)
    pos = " ".join("%.4f %.4f %.4f" % p for p in v)
    nr = " ".join("%.4f %.4f %.4f" % tuple(n) for _, n in tr)
    p = " ".join("%d %d %d %d %d %d" % (t[0], k, t[1], k, t[2], k) for k, (t, n) in enumerate(tr))
    X.append('<geometry id="g%d" name="%s"><mesh>'
             '<source id="g%d-p"><float_array id="g%d-pa" count="24">%s</float_array><technique_common><accessor source="#g%d-pa" count="8" stride="3"><param name="X" type="float"/><param name="Y" type="float"/><param name="Z" type="float"/></accessor></technique_common></source>'
             '<source id="g%d-n"><float_array id="g%d-na" count="36">%s</float_array><technique_common><accessor source="#g%d-na" count="12" stride="3"><param name="X" type="float"/><param name="Y" type="float"/><param name="Z" type="float"/></accessor></technique_common></source>'
             '<vertices id="g%d-v"><input semantic="POSITION" source="#g%d-p"/></vertices>'
             '<triangles count="12" material="m"><input semantic="VERTEX" source="#g%d-v" offset="0"/><input semantic="NORMAL" source="#g%d-n" offset="1"/><p>%s</p></triangles>'
             '</mesh></geometry>' % (i, nm, i, i, pos, i, i, i, nr, i, i, i, i, i, p))
X.append('</library_geometries><library_visual_scenes><visual_scene id="Scene" name="Structure">')
for lay in COL:
    X.append('<node id="%s" name="%s">' % (lay, lay))
    for i, (nm, ly, v, info) in enumerate(B):
        if ly != lay: continue
        X.append('<node id="n%d" name="%s"><instance_geometry url="#g%d"><bind_material><technique_common><instance_material symbol="m" target="#%s-mat"/></technique_common></bind_material></instance_geometry></node>' % (i, nm, i, lay))
    X.append("</node>")
X.append('</visual_scene></library_visual_scenes><scene><instance_visual_scene url="#Scene"/></scene></COLLADA>')
open(P_DIR + "/out/Structural_Model_3D.dae", "w").write("\n".join(X))

# ------------------------------------------------ SketchUp Ruby builder
R = ["# encoding: UTF-8"]
R.append("# Structural_Model_3D_SketchUp.rb  -  builds the RC 1-storey structural model (RC roof beams + steel hip roof) natively in SketchUp")
R.append("# Project: %s | Owner: %s | Engineer: %s (%s)" % (J["metadata"]["project"], J["metadata"]["owner"], J["metadata"]["engineer"], J["metadata"]["license"]))
R.append("# Use: Window > Ruby Console, then:  load 'C:/path/Structural_Model_3D_SketchUp.rb'   then File > Save As... Structural_Model_3D.skp")
R.append("# Plan orientation follows drawing ST1.3 (grid A..D along +X, grid 1 at +Y / north side).")
R.append("model = Sketchup.active_model")
R.append("model.start_operation('RC structural model', true)")
R.append("ents = model.active_entities")
R.append("COLS = {")
for k, c in COL.items(): R.append("  '%s' => [%d, %d, %d]," % (k, c[0] * 255, c[1] * 255, c[2] * 255))
R.append("}")
R.append("TAGS = {}; MATS = {}")
R.append("COLS.each do |k, c|")
R.append("  TAGS[k] = model.layers[k] || model.layers.add(k)")
R.append("  m = model.materials[k] || model.materials.add(k); m.color = Sketchup::Color.new(*c); MATS[k] = m")
R.append("end")
R.append("QUADS = %s" % json.dumps([list(q) for q in QUADS]))
R.append("root = ents.add_group; root.name = 'Structure - %s'" % "RC 1-storey house")
R.append("def member(parent, name, tag, verts, info)")
R.append("  g = parent.entities.add_group")
R.append("  pts = verts.map { |p| Geom::Point3d.new(p[0].m, p[1].m, p[2].m) }")
R.append("  QUADS.each { |q| begin; g.entities.add_face(q.map { |i| pts[i] }); rescue; end }")
R.append("  g.name = name; g.layer = TAGS[tag]; g.material = MATS[tag]")
R.append("  g.set_attribute('structure', 'description', info)")
R.append("  g")
R.append("end")
R.append("MEMBERS = [")
for nm, lay, v, info in B:
    R.append("  ['%s', '%s', %s, '%s']," % (nm, lay, json.dumps([[round(c, 4) for c in p] for p in v]), info.replace("'", "").replace("\\", "")))
R.append("]")
R.append("subs = {}")
R.append("MEMBERS.each do |nm, tag, verts, info|")
R.append("  sg = (subs[tag] ||= begin; s = root.entities.add_group; s.name = tag; s.layer = TAGS[tag]; s; end)")
R.append("  member(sg, nm, tag, verts, info)")
R.append("end")
R.append("model.commit_operation")
R.append("model.active_view.zoom_extents")
R.append("puts \"Created #{MEMBERS.size} structural members in #{subs.size} tags. Now use File > Save As to save as .skp\"")
open(P_DIR + "/out/Structural_Model_3D_SketchUp.rb", "w").write("\n".join(R) + "\n")
print(len(B), "members")
