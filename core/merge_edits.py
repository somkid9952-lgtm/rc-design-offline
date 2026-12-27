# -*- coding: utf-8 -*-
"""Merge a new 3D-page payload (runs/latest -> edits) into the cumulative edits.json.
Each Run regenerates the viewer with all earlier edits built in, so the page only sends NEW edits.
Usage: python3 merge_edits.py edits.json new_edits.json  (writes edits.json)"""
import json, sys
old = json.load(open(sys.argv[1])) if len(sys.argv) > 1 else {}
new = json.load(open(sys.argv[2]))
out = dict(old)
for k in ("sec", "del", "col", "btype", "rel", "ftg", "par", "slab", "cs", "cpl", "steel", "rbmat", "scope", "colh", "ped", "fsbar", "colk", "steelauto", "conn", "bmark"):
    out[k] = dict(old.get(k) or {}); out[k].update(new.get(k) or {})
for k in ("user", "delLines", "delSlabs", "delCols", "delColTop", "delColBase", "delSpans"):
    seen = old.get(k) or []
    out[k] = seen + [x for x in (new.get(k) or []) if x not in seen]
out["add"] = {kk: (old.get("add") or {}).get(kk, []) + (new.get("add") or {}).get(kk, []) for kk in ("cols", "beams", "slabs")}
if new.get("roof"): out["roof"] = new["roof"]
if new.get("stairs"):
    st = [s for s in (old.get("stairs") or [])]
    for s in new["stairs"]:
        st = [z for z in st if z.get("id") != s.get("id")]
        st.append({"id": s["id"], "deleted": True} if s.get("deleted") else s)       # keep the marker: a stair read from the drawing (project.json) stays deleted
    out["stairs"] = st
if new.get("curves"):                                   # curved beams: by id (full record or {id, deleted})
    cv = [c for c in (old.get("curves") or [])]
    for c in new["curves"]:
        cv = [z for z in cv if z.get("id") != c.get("id")]
        if not c.get("deleted"): cv.append(c)
    out["curves"] = cv
if "floors" in new: out["floors"] = new["floors"]
if "swalls" in new: out["swalls"] = new["swalls"]
if "pools" in new: out["pools"] = new["pools"]                     # swimming pools: full list from the page
if new.get("plan"):                                     # 2D plan review: levels by key, ops appended (applied in order on the imported geometry)
    pl = dict(old.get("plan") or {}); pl["levels"] = dict(pl.get("levels") or {}, **(new["plan"].get("levels") or {})); pl["ops"] = (pl.get("ops") or []) + (new["plan"].get("ops") or [])
    out["plan"] = pl
if "openings" in new: out["openings"] = new["openings"]         # wall openings (doors / windows): the page sends the full list
if new.get("autopass"): out["autopass"] = 1                 # ออกแบบให้ผ่านอัตโนมัติ: autopass.py runs the engine until the NG list is clear, then drops the flag
for k in ("split_existing", "delStair", "source"):
    if k in new: out[k] = new[k]
json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False, indent=1)
print("merged:", {k: len(v) if hasattr(v, "__len__") else v for k, v in out.items()})
