# -*- coding: utf-8 -*-
"""Multi-level import (6D): every structural floor plan of a drawing set becomes its own level.
usage: python3 levels_import.py <drawing.dwg|.dxf> <workdir> [plan indexes "1,2,5,7,9" | auto]
  1. lists the plans of the file (cad_import.plans_of / classify) and keeps the structural ones (title STRUCT… / โครงสร้าง, or ≥ 2 beam marks,
     not an architectural plan) ;
  2. runs the single-plan importer (pdf_import/dxf_import.sh) on each into <workdir>/lv_<i>/ ;
  3. orders them by the slab tops (TOF) read on the plan — the lowest = level 1 (ground beams, the base project) ;
  4. aligns every plan on level 1 by the grid labels they share (offset = mean difference) ;
  5. maps columns to the level-1 columns by position (0.30 m) ; a column that is not on level 1 is added as a column planted on the beam below ;
     column continuity: top level of every column = the highest level whose plan still shows it ;
  6. writes <workdir>/project.json = level-1 project + "levels" [{k, name, z, plan, title}] + "upper" {k: {lines, slabs, cols, new_cols}} + "col_top",
     and <workdir>/import_report.json / import_report.md / levels_overlay.png (all plans side by side) for checking.
Line / slab ids of level k ≥ 2 get the prefix "L<k>-" ; supports pointing to other lines are renamed, to columns mapped to the level-1 ids."""
import sys, os, re, json, math, subprocess, statistics, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import rcenv
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import cad_import as CI

NAME_RX = [(r"GROUND|ชั้นล่าง|ชั้น ?(?:ที่ ?)?1\b|FIRST", "ชั้นล่าง"), (r"MEZ+ANINE|MAZ+ANINE|ชั้นลอย", "ชั้นลอย"), (r"SECOND|ชั้น ?(?:ที่ ?)?2", "ชั้น 2"), (r"THIRD|ชั้น ?(?:ที่ ?)?3", "ชั้น 3"),
           (r"FOURTH|ชั้น ?(?:ที่ ?)?4", "ชั้น 4"), (r"FIFTH|ชั้น ?(?:ที่ ?)?5", "ชั้น 5"), (r"ROOF|หลังคา|ดาดฟ้า", "หลังคา")]


def plan_list(src, work):
    path = CI.to_dxf(src, work); D = CI.read(path); plans = CI.plans_of(D); out = []
    for i, pl in enumerate(plans):
        kind, title, lvl = CI.classify(D, pl); x0, y0, x1, y1 = pl["bbox"]
        nb = sum(1 for t in D["T"] if x0 <= t["x"] <= x1 and y0 <= t["y"] <= y1 and re.fullmatch(r"(R?B\d+|BC|GB\d*|SB\d*)", t["t"].replace(" ", "").upper()))
        tof = [float(m_.group(1)) for t in D["T"] if x0 <= t["x"] <= x1 and y0 <= t["y"] <= y1 for m_ in [re.search(r"TOF\s*\+\s*(\d+(?:\.\d+)?)", t["t"].upper())] if m_]
        gr = {nm_: (g_["axis"], g_["v"]) for nm_, g_ in pl["grids"].items()}
        out.append(dict(i=i, kind=kind, title=title or "", nbeam=nb, tof=max(set(tof), key=tof.count) if tof else None, cgrids=gr))
    _K[0] = CI._scale(D["units"], [abs(b_[1] - a_[1]) for pl in plans for ax in "xy" for a_, b_ in zip(sorted((g_["axis"], g_["v"]) for g_ in pl["grids"].values() if g_["axis"] == ax)[:-1], sorted((g_["axis"], g_["v"]) for g_ in pl["grids"].values() if g_["axis"] == ax)[1:])])
    return out
_K = [1.0]                                   # metres per drawing unit of the source file (plan_list)



def align(J, B, GX, GY):
    """offset (dx, dy) that puts plan J on the level-1 plan B: shared grid labels (median) when both plans have real grids ;
    else (auto grids, too few shared labels, or labels that put < half the columns on level-1 columns) the translation that lands the most columns"""
    bc = list(B["cols"].values()); jc = list(J["cols"].values())
    hits = lambda dx, dy: sum(1 for x, y in jc if any(abs(x + dx - u) <= 0.30 and abs(y + dy - v) <= 0.30 for u, v in bc))
    cx = [GX[g] - v for g, v in J["grids"]["X"].items() if g in GX]; cy = [GY[g] - v for g, v in J["grids"]["Y"].items() if g in GY]
    auto = bool(J["grids"].get("auto") or B["grids"].get("auto"))
    if cx and cy and not auto:
        dx, dy = statistics.median(cx), statistics.median(cy)
        if not jc or hits(dx, dy) >= 0.5 * len(jc): return dx, dy, "grid"
    best = (0, 0.0, 0.0)
    cand = {(round(u - x, 2), round(v - y, 2)) for x, y in jc[:60] for u, v in bc}
    for dx, dy in cand:
        h_ = hits(dx, dy)
        if h_ > best[0] or (h_ == best[0] and abs(dx) + abs(dy) < abs(best[1]) + abs(best[2])): best = (h_, dx, dy)
    return best[1], best[2], "columns"

def is_struct(p):
    t = p["title"].upper()
    if p["kind"] == "architecture": return False
    return bool(re.search(r"STRUC|โครงสร้าง", t)) or (p["nbeam"] >= 2 and p["kind"] in ("structure", "roof", "unknown"))


def level_name(title, k):
    for rx, nm in NAME_RX:
        if re.search(rx, title.upper()): return nm
    return "ระดับ %d" % k


def main(src, work, pick="auto"):
    os.makedirs(work, exist_ok=True)
    P = plan_list(src, work)
    sel = [p for p in P if is_struct(p)] if pick == "auto" else [p for p in P if p["i"] in [int(x) for x in pick.split(",")]]
    if not sel: raise SystemExit("ไม่พบผังโครงสร้างในไฟล์")
    imp = []
    for p in sel:
        d = os.path.join(work, "lv_%d" % p["i"])
        if not os.path.exists(os.path.join(d, "project.json")):
            os.makedirs(d, exist_ok=True)
            r = subprocess.run(rcenv.py("pipeline.py", "import", src, d, str(p["i"])), capture_output=True, text=True, timeout=1800)
            open(os.path.join(d, "log.txt"), "w").write(r.stdout + r.stderr)
            if r.returncode or not os.path.exists(os.path.join(d, "project.json")):
                imp.append(dict(p, ok=False, err=(r.stderr or r.stdout)[-400:])); continue
        J = json.load(open(os.path.join(d, "project.json")))
        tops = [round(s.get("top") / 0.05) * 0.05 for s in J["slabs"] if s.get("top") is not None]
        z = max(set(tops), key=lambda t_: (tops.count(t_), t_)) if tops else None          # the most common slab top (TOF), the higher on a tie
        m_ = re.search(r"slab tops: PS ([\d.]+) S1 ([\d.]+)", open(os.path.join(d, "log.txt")).read()) if os.path.exists(os.path.join(d, "log.txt")) else None
        if m_: z = max(float(m_.group(1)), float(m_.group(2)))       # importer: PS = the most common TOF of the sheet, S1 = the lowest (wet rooms)
        if z is None and p.get("tof") is not None: z = p["tof"]          # no slab marks: the TOF written on the plan
        imp.append(dict(p, ok=True, dir=d, J=J, z=z, n_lines=len(J["lines"]), n_cols=len(J["cols"]), n_slabs=len(J["slabs"])))
    # a beam plan with no column symbols (roof beams drawn over the columns of the floor below): the columns of the highest plan read are put
    # in through the shared grid names (RC_INJECT_COLS, drawing units) and the plan is read again ; its level = the TOF written on it
    ok_ = [q for q in imp if q["ok"]]
    for q in [q for q in imp if not q["ok"] and "iterable argument is empty" in (q.get("err") or "")]:
        if not ok_: break
        top_ = max(ok_, key=lambda r_: (r_["z"] if r_["z"] is not None else -1e9)); J_ = top_["J"]; G_ = J_["grids"]; cg_ = q.get("cgrids") or {}
        gx_ = {n_: v_ for n_, (a_, v_) in cg_.items() if a_ == "x" and n_ in G_["X"]}; gy_ = {n_: v_ for n_, (a_, v_) in cg_.items() if a_ == "y" and n_ in G_["Y"]}
        if not gx_ or not gy_: continue
        pts_ = []
        for c_, (x_, y_) in J_["cols"].items():
            nx_ = min(gx_, key=lambda n_: abs(G_["X"][n_] - x_)); ny_ = min(gy_, key=lambda n_: abs(G_["Y"][n_] - y_))
            pts_.append([gx_[nx_] + (x_ - G_["X"][nx_]) / _K[0], gy_[ny_] - (y_ - G_["Y"][ny_]) / _K[0]])
        d = os.path.join(work, "lv_%d" % q["i"]); env_ = dict(os.environ, RC_INJECT_COLS=json.dumps(pts_))
        r = subprocess.run(rcenv.py("pipeline.py", "import", src, d, str(q["i"])), capture_output=True, text=True, timeout=1800, env=env_)
        open(os.path.join(d, "log.txt"), "w").write(r.stdout + r.stderr)
        if r.returncode or not os.path.exists(os.path.join(d, "project.json")): q["err"] = (r.stderr or r.stdout)[-400:]; continue
        J = json.load(open(os.path.join(d, "project.json")))
        q.update(ok=True, dir=d, J=J, z=q.get("tof"), n_lines=len(J["lines"]), n_cols=len(J["cols"]), n_slabs=len(J["slabs"]), injected=len(pts_))
        print("plan %d: ไม่มีสัญลักษณ์เสา — ใช้เสาของผัง %d (%d ต้น) ผ่านชื่อกริด ; ระดับจาก TOF %s" % (q["i"], top_["i"], len(pts_), q.get("tof")))
    good = [q for q in imp if q["ok"]]
    # order: by slab top ; a plan without slabs goes by its name order (roof last)
    rank = {nm: r for r, (_rx, nm) in enumerate(NAME_RX)}
    good.sort(key=lambda q: (q["z"] if q["z"] is not None else 1e9, rank.get(level_name(q["title"], 0), 99)))
    base = good[0]; B = base["J"]; GX, GY = B["grids"]["X"], B["grids"]["Y"]
    # level 1 floor top: the ground-floor slab top when it is low (≤ 0.5 m) else 0
    levels = []; upper = {}; col_top = {c: 1 for c in B["cols"]}; rep = []; ext_log = []
    bcols = {c: tuple(v) for c, v in B["cols"].items()}
    next_c = 1 + max([int(re.sub(r"\D", "", c) or 0) for c in B["cols"]] + [0])
    gx_all = sorted(set(GX.values()) | {v[0] for v in bcols.values()}); gy_all = sorted(set(GY.values()) | {v[1] for v in bcols.values()})
    snap = lambda v, ref: min(ref, key=lambda r_: abs(r_ - v)) if ref and min(abs(r_ - v) for r_ in ref) <= 0.08 else v     # 5–8 cm drafting / grid-reading noise
    SYM = {}                                # column symbols of every level (aligned) — continuity / extension rules look up
    for k, q in enumerate(good, 1):
        J = q["J"]; dx_, dy_, q["align"] = align(J, B, GX, GY); q["dxy"] = (dx_, dy_)
        SYM[k] = [(x + dx_, y + dy_) for x, y in J["cols"].values()]
    seen_at = lambda X, Y, k0: [k_ for k_, pts in SYM.items() if k_ >= k0 and any(math.hypot(px - X, py - Y) <= 0.30 for px, py in pts)]
    for k, q in enumerate(good, 1):
        J = q["J"]; nm = level_name(q["title"], k); z = q["z"] if q["z"] is not None else (levels[-1]["z"] + 3.0 if levels else 0.0)
        if k == 1:
            levels.append(dict(k=1, name=nm, z=round(z, 3), plan=q["i"], title=q["title"])); rep.append(dict(k=1, name=nm, title=q["title"], z=z, lines=q["n_lines"], cols=q["n_cols"], slabs=q["n_slabs"], dx=0, dy=0, new_cols=[]))
            continue
        dx, dy = q["dxy"]
        cmap, new = {}, []
        for c, (x, y) in J["cols"].items():
            X, Y = snap(x + dx, gx_all), snap(y + dy, gy_all)
            hit = min(bcols.items(), key=lambda kv: math.hypot(kv[1][0] - X, kv[1][1] - Y)) if bcols else None
            if hit and math.hypot(hit[1][0] - X, hit[1][1] - Y) <= 0.30:
                cmap[c] = hit[0]; col_top[hit[0]] = max(col_top.get(hit[0], 1), k)
            else:     # not on level 1: a column the ground plan missed (it shows on ≥ 2 levels or under a level-1 beam end) or one planted on a beam
                nid = "C%d" % next_c; next_c += 1; cmap[c] = nid; new.append(dict(id=nid, xy=[round(X, 3), round(Y, 3)], level=k)); col_top[nid] = k
                bcols[nid] = (X, Y); gx_all.append(X); gy_all.append(Y)
        pre = "L%d-" % k; lids = {l["id"] for l in J["lines"]}
        rid = lambda s: (pre + s) if s in lids else cmap.get(s, s)
        lines = []
        for l in J["lines"]:
            ax = l["orient"] == "x"; fr, al = (gy_all, gx_all) if ax else (gx_all, gy_all)
            f = snap(l["fixed"] + (dy if ax else dx), fr); sh = dx if ax else dy
            lines.append(dict(l, id=pre + l["id"], fixed=round(f, 4), a=round(snap(l["a"] + sh, al), 4), b=round(snap(l["b"] + sh, al), 4),
                              sups=[[rid(s), round(snap(p + sh, al), 4)] for s, p in l["sups"]], lev=k))
        slabs = [dict(s, id=pre + s["id"], x=[round(snap(s["x"][0] + dx, gx_all), 4), round(snap(s["x"][1] + dx, gx_all), 4)],
                      y=[round(snap(s["y"][0] + dy, gy_all), 4), round(snap(s["y"][1] + dy, gy_all), 4)], lev=k) for s in J["slabs"]]
        # column continuity through plans that leave the symbol out: a beam end / crossing exactly over a column that reaches the level below
        # is carried by that column (support replaced or inserted, the span mark split), and the column rises to this level
        cxy_ = {c_: bcols[c_] for c_ in bcols}
        for l in lines:
            ax = l["orient"] == "x"; ups = []
            for c_, (cx_, cy_) in cxy_.items():
                if col_top.get(c_, 1) < k - 1: continue
                p_, o_ = (cx_, cy_) if ax else (cy_, cx_)
                if abs(o_ - l["fixed"]) > 0.10 or not (l["a"] - 0.05 <= p_ <= l["b"] + 0.05): continue
                ups.append((p_, c_))
            for p_, c_ in ups:
                j_ = next((j for j, (s_, q_) in enumerate(l["sups"]) if abs(q_ - p_) <= 0.10), None)
                if j_ is not None:
                    if l["sups"][j_][0] != c_ and not str(l["sups"][j_][0]).startswith("C"): l["sups"][j_][0] = c_; col_top[c_] = max(col_top.get(c_, 1), k)
                    elif l["sups"][j_][0] == c_: col_top[c_] = max(col_top.get(c_, 1), k)
                else:
                    sx_ = [q_ for _s, q_ in l["sups"]]; ins = sum(1 for q_ in sx_ if q_ < p_)
                    if 0 < ins < len(sx_):          # inside a span: split it (same mark both sides)
                        l["sups"].insert(ins, [c_, round(p_, 4)]); l["marks"].insert(ins - 1, l["marks"][ins - 1]); col_top[c_] = max(col_top.get(c_, 1), k)
        # a free (cantilever) end that stops short (≤ 2.5 m) of a column on the same axis, where the level below has a beam on that axis reaching the
        # column, is the importer losing the beam at an opening / symbol: the line is extended to the column (reported)
        prev = [l_ for l_ in (B["lines"] if k == 2 else upper[str(k - 1)]["lines"])]
        for l in lines:
            ax = l["orient"] == "x"
            for end in (0, -1):
                if l["sups"][end][0] != "FREE": continue
                p0 = l["sups"][end][1]; best = None
                for c_, (cx_, cy_) in bcols.items():
                    if col_top.get(c_, 1) < k - 1: continue
                    p_, o_ = (cx_, cy_) if ax else (cy_, cx_)
                    if abs(o_ - l["fixed"]) > 0.10: continue
                    d_ = (p_ - p0) if end == -1 else (p0 - p_)
                    if 0.05 < d_ <= 2.5 and (best is None or d_ < best[0]): best = (d_, c_, p_)
                if not best: continue
                _d, c_, p_ = best
                if not any(m_["orient"] == l["orient"] and abs(m_["fixed"] - l["fixed"]) <= 0.10 and m_["a"] - 0.05 <= p_ <= m_["b"] + 0.05 for m_ in prev): continue
                if not seen_at(*bcols[c_], k): continue           # the column must show on this level or a higher one (else the cantilever is real)
                l["sups"][end] = [c_, round(p_, 4)]
                if end == -1: l["b"] = max(l["b"], round(p_, 4))
                else: l["a"] = min(l["a"], round(p_, 4))
                fr_ = (l.get("rel") or {}).get("free") or []
                if fr_: l["rel"]["free"] = [i for i in fr_ if i != (len(l["sups"]) - 1 if end == -1 else 0)]
                col_top[c_] = max(col_top.get(c_, 1), k); ext_log.append("%s ต่อปลายถึงเสา %s (%.2f ม.)" % (l["id"], c_, _d))
        upper[str(k)] = dict(lines=lines, slabs=slabs, order=[pre + o for o in J.get("order", [])], cols=sorted(set(cmap.values())), new_cols=new)
        levels.append(dict(k=k, name=nm, z=round(z, 3), plan=q["i"], title=q["title"]))
        rep.append(dict(k=k, name=nm, title=q["title"], z=z, lines=q["n_lines"], cols=q["n_cols"], slabs=q["n_slabs"], dx=round(dx, 3), dy=round(dy, 3), align=q.get("align"), new_cols=[n["id"] for n in new]))
    planted = []
    seen_ = {}
    for u in upper.values():
        for n in u["new_cols"]: seen_.setdefault(n["id"], []).append(n["level"])
    for k_, u in upper.items():
        for c_ in u["cols"]:
            if c_ in seen_ and int(k_) not in seen_[c_]: seen_[c_].append(int(k_))
    for n_ in [n for u in upper.values() for n in u["new_cols"]]:
        B["cols"][n_["id"]] = n_["xy"]
        lv_ = sorted(set(seen_.get(n_["id"], [n_["level"]])))
        on_beam = [l for l in B["lines"] if abs((n_["xy"][1] if l["orient"] == "x" else n_["xy"][0]) - l["fixed"]) <= 0.05 and l["a"] - 0.05 <= (n_["xy"][0] if l["orient"] == "x" else n_["xy"][1]) <= l["b"] + 0.05]
        on_grid = any(abs(n_["xy"][0] - v) <= 0.05 for v in GX.values()) and any(abs(n_["xy"][1] - v) <= 0.05 for v in GY.values())
        if len(lv_) == 1 and lv_[0] == 2 and on_beam and not on_grid: planted.append(n_["id"]); continue      # stub column standing on a ground beam (no footing)
        for l in on_beam:                  # a column the ground plan missed (on a grid intersection): it carries that ground beam too
            p_ = n_["xy"][0] if l["orient"] == "x" else n_["xy"][1]; sx_ = [q_ for _s, q_ in l["sups"]]
            j_ = next((j for j, q_ in enumerate(sx_) if abs(q_ - p_) <= 0.10), None)
            if j_ is not None:
                if l["sups"][j_][0] == "FREE" or l["sups"][j_][0] not in B["cols"]: l["sups"][j_][0] = n_["id"]
            else:
                ins = sum(1 for q_ in sx_ if q_ < p_)
                if 0 < ins < len(sx_): l["sups"].insert(ins, [n_["id"], round(p_, 4)]); l["marks"].insert(ins - 1, l["marks"][ins - 1])
        ext_log.append("เสา %s (%.2f, %.2f) ไม่พบในผังชั้นล่าง — ถือว่าต่อจากฐานราก และรองรับคาน %s" % (n_["id"], n_["xy"][0], n_["xy"][1], ", ".join(l["id"] for l in on_beam) or "-"))
        for l in B["lines"]:               # a ground cantilever stopping short of it (≤ 2.5 m, same axis): the ground beam reaches that column
            ax = l["orient"] == "x"; p_, o_ = (n_["xy"][0], n_["xy"][1]) if ax else (n_["xy"][1], n_["xy"][0])
            if abs(o_ - l["fixed"]) > 0.10: continue
            for end in (0, -1):
                if l["sups"][end][0] != "FREE": continue
                d_ = (p_ - l["sups"][end][1]) if end == -1 else (l["sups"][end][1] - p_)
                if 0.05 < d_ <= 2.5:
                    l["sups"][end] = [n_["id"], round(p_, 4)]
                    if end == -1: l["b"] = max(l["b"], round(p_, 4))
                    else: l["a"] = min(l["a"], round(p_, 4))
                    fr_ = (l.get("rel") or {}).get("free") or []
                    if fr_: l["rel"]["free"] = [i for i in fr_ if i != (len(l["sups"]) - 1 if end == -1 else 0)]
                    ext_log.append("%s ต่อปลายถึงเสา %s (%.2f ม.)" % (l["id"], n_["id"], d_))
    B["planted_cols"] = planted
    B["plan_levels"] = levels; B["upper"] = upper; B["col_top"] = col_top
    B.setdefault("scope", {}).update(roof=False, levels=True)          # the top level is the roof structure (RC deck) : no generated steel roof
    B.setdefault("meta", {})["levels_import"] = dict(src=os.path.basename(src), plans=[dict(i=p["i"], kind=p["kind"], title=p["title"], used=any(q["i"] == p["i"] and q["ok"] for q in imp)) for p in P])
    shutil.copy(os.path.join(base["dir"], "overlay.png"), os.path.join(work, "overlay.png"))
    for f_ in ("pcfg.json",):
        if os.path.exists(os.path.join(base["dir"], f_)): shutil.copy(os.path.join(base["dir"], f_), os.path.join(work, f_))
    json.dump(B, open(os.path.join(work, "project.json"), "w"), ensure_ascii=False, indent=1)
    # report: what was read, per level ; columns that stop ; plans not used
    stops = {}
    for c, t in col_top.items(): stops.setdefault(t, []).append(c)
    R = dict(file=os.path.basename(src), plans=[dict(i=p["i"], kind=p["kind"], title=p["title"], structural=is_struct(p)) for p in P], levels=rep,
             failed=[dict(i=q["i"], title=q["title"], err=q.get("err")) for q in imp if not q["ok"]],
             col_top={str(k): sorted(v, key=lambda s: int(re.sub(r"\D", "", s) or 0)) for k, v in sorted(stops.items())},
             new_cols=[dict(n, planted=n["id"] in B["planted_cols"]) for u in upper.values() for n in u["new_cols"]], fixes=ext_log)
    warn = []                                   # what the importer had to guess: shown first in the report so the user checks those
    for k_, q in enumerate(good, 1):
        if q["J"]["grids"].get("auto"): warn.append("ระดับ %d (%s): ไม่พบวงกลมกริดที่อ่านได้ — ใช้แนวเสาเป็นกริดอัตโนมัติ (ชื่อกริด 1,2,…/A,B,…)" % (k_, q["title"]))
        if k_ > 1 and q.get("align") == "columns": warn.append("ระดับ %d (%s): จัดตำแหน่งผังด้วยตำแหน่งเสา (ชื่อกริดไม่ตรงกับผังชั้นล่าง)" % (k_, q["title"]))
        if q["z"] is None: warn.append("ระดับ %d (%s): ไม่พบระดับพื้น (TOF) ในผัง — สมมติสูงกว่าระดับล่าง 3.00 ม. ให้ตรวจ" % (k_, q["title"]))
        if q["n_lines"] == 0: warn.append("ระดับ %d (%s): ไม่พบแนวคาน" % (k_, q["title"]))
    R["warnings"] = warn
    json.dump(R, open(os.path.join(work, "import_report.json"), "w"), ensure_ascii=False, indent=1)
    md = ["# รายงานการอ่านแบบ: %s" % R["file"], ""] + (["**ต้องตรวจ:** " + " ; ".join(warn), ""] if warn else []) + ["", "| ระดับ | ชื่อ | ผัง | ระดับพื้น (ม.) | คาน (แนว) | เสา | พื้น | เลื่อนกริด (ม.) |", "|---|---|---|---|---|---|---|---|"]
    for r in rep: md.append("| %d | %s | %s | %+.2f | %d | %d | %d | %+.2f / %+.2f |" % (r["k"], r["name"], r["title"], r["z"] or 0, r["lines"], r["cols"], r["slabs"], r["dx"], r["dy"]))
    md += ["", "เสาสิ้นสุดที่ระดับ: " + " ; ".join("%s: %s" % (dict((l["k"], l["name"]) for l in levels).get(int(k), k), ", ".join(v)) for k, v in R["col_top"].items()),
           "", "เสาที่ไม่พบในผังชั้นล่าง: " + (" ; ".join("%s ที่ (%.2f, %.2f) เริ่มเห็นระดับ %d → %s" % (n["id"], n["xy"][0], n["xy"][1], n["level"], "ตั้งบนคานคอดิน" if n["planted"] else "ถือว่าต่อเนื่องจากฐานราก (ผังชั้นล่างขาดสัญลักษณ์)") for n in R["new_cols"]) or "-"),
           "", "แก้ไขอัตโนมัติ: " + (" ; ".join(R["fixes"]) or "-"),
           "", "ผังที่ไม่ใช้ (สถาปัตย์/อื่น): " + ", ".join("%s (%s)" % (p["title"] or "ไม่มีชื่อ", p["kind"]) for p in P if not is_struct(p))]
    if R["failed"]: md += ["", "อ่านไม่สำเร็จ: " + ", ".join("%s" % f["title"] for f in R["failed"])]
    open(os.path.join(work, "import_report.md"), "w").write("\n".join(md) + "\n")
    try:
        from PIL import Image, ImageDraw
        ims = [(q, Image.open(os.path.join(q["dir"], "overlay.png"))) for q in good]; W = 900
        ims = [(q, im.resize((W, int(im.height * W / im.width)))) for q, im in ims]; Hh = max(im.height for _q, im in ims) + 40; n = len(ims); cols_ = 2
        canvas = Image.new("RGB", (cols_ * W, ((n + 1) // 2) * Hh), "white"); dr = ImageDraw.Draw(canvas)
        for j, (q, im) in enumerate(ims):
            x0, y0 = (j % cols_) * W, (j // cols_) * Hh; canvas.paste(im, (x0, y0 + 40)); dr.text((x0 + 10, y0 + 10), "L%d  %s  z=%+.2f" % (j + 1, q["title"], q["z"] or 0), fill=(200, 0, 0))
        canvas.save(os.path.join(work, "levels_overlay.png"))
    except Exception as e:
        print("overlay:", e)
    try:                                        # masonry walls from the architectural plans + the drawing underlays for the 2D plan review
        import levels_walls; levels_walls.main(src, work)
    except Exception as e: print("walls / underlays:", e)
    print(open(os.path.join(work, "import_report.md")).read())
    return R


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "auto")
