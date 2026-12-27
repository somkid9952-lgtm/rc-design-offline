# -*- coding: utf-8 -*-
"""ออกแบบให้ผ่านอัตโนมัติ (auto-pass) — runs the engine, reads the NG list (data.pkl NG_ALL) and writes ordinary edits that make the failing
members pass, until the list is clear or nothing more can be changed (max 8 passes).  Edits written (all editable on the 3D page afterwards):
  beam (RC span, incl. 3D-frame / SMF beams) → edits.sec[span] = {b, h, top, bot, top2, bot2, tor, sd, s} : a span already edited first gets bars
      sized for its forces, then (and every auto-designed span at once) the section grows: h + 10 cm (≤ 100), then b + 5 cm (≤ 40)
  column / pedestal → the engine's suggested section (SUGGEST) or n + 2 bars → bigger bars → section + 5 cm  (edits.col / edits.ped)
  footing → edits.ftg[id] = {kind, auto: true} (standard sizing) ; then thicker / one more pile
  stair → edits.stairs (waist t + 2 cm, ≤ 0.25) ; slab S1 → edits.slab.S1.t + 2 cm (≤ 0.20) ; shear-wall leg → wall t + 5 cm (≤ 40)
Anything else (drift, connections, roof steel …) is listed as "ต้องแก้เอง".  The flag edits.autopass is removed at the end ; the log goes to
out/autopass_log.json (shown on the page and in the chat reply).
Usage: python3 autopass.py   (in the project folder ; RC_PROJ_DIR respected)"""
import json, math, os, pickle, subprocess, sys

P_DIR = os.environ.get("RC_PROJ_DIR") or os.path.dirname(os.path.abspath(__file__))
EF = os.path.join(P_DIR, "edits.json")
BAR_A = {6: 0.283, 9: 0.636, 12: 1.131, 16: 2.011, 20: 3.142, 25: 4.909}


def engine():
    for _ in range(8):
        out = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "engine.py")], cwd=P_DIR, capture_output=True, text=True, env=dict(os.environ, RC_PROJ_DIR=P_DIR))
        if out.returncode != 0: raise RuntimeError(out.stderr[-2000:])
        if not any(l.startswith("RERUN") for l in out.stdout.splitlines()): break
    return pickle.load(open(os.path.join(P_DIR, "data.pkl"), "rb"))


def as_req(Mu, b, d, fc, fy, phi=0.9):
    Mu = abs(Mu) * 100.0
    if Mu < 1: return 0.0
    Rn = Mu / (phi * b * d * d); t = 1 - 2 * Rn / (0.85 * fc)
    return 999.0 if t <= 0 else 0.85 * fc / fy * (1 - math.sqrt(t)) * b * d


def bars(As, b, sd, cover, mx=25):
    best = None
    for db in (12, 16, 20, 25):
        if db > mx: continue
        n = max(2, int(math.ceil(As / BAR_A[db] - 1e-9)))
        if n > 12: continue
        clr = (b - 2 * cover - 2 * sd / 10.0 - n * db / 10.0) / max(n - 1, 1)
        if clr < max(2.5, db / 10.0): continue
        if best is None or n * BAR_A[db] < best[0] * BAR_A[best[1]] - 1e-9: best = [n, db]
    return best


def beam_fix(s, D, E, tries, grow, mx=25, kA=1.0):
    M = D["MAT"]; fc, fy, fys, cv = M["fc"], M["fy"], M["fys"], M["cover"]
    b, h = float(s["b"]), float(s["h"])
    if grow:
        if h < 100 - 1e-9: h += 10
        elif b < 40 - 1e-9: b += 5
        else: return None
    for sd in (max(int(s.get("sd") or 9), 9), 12):
        for _ in range(12):
            d = h - cv - sd / 10.0 - 1.0; Amin = max(14.0 / fy, 0.8 * math.sqrt(fc) / fy) * b * d
            Mn_ = min(float(s.get("Mneg1") or 0), float(s.get("Mneg2") or 0))
            A_ = lambda q: (q[0] * BAR_A.get(int(q[1]), 0) * kA) if q else 0.0
            bot = bars(max(as_req(s["Mpos"], b, d, fc, fy) * 1.05, Amin, A_(s.get("bot")), A_(s.get("bot_req"))), b, sd, cv, mx)     # never less steel than the
            top = bars(max(as_req(Mn_, b, d, fc, fy) * 1.05, Amin, A_(s.get("top")), A_(s.get("top_req"))), b, sd, cv, mx)       # engine's own design (torsion Al)
            for nl in (2, 3, 4):                 # one hoop → hoop + crosstie → two hoops, before the section grows
                if not (bot and top) or (nl > 2 and min(top[0], bot[0]) < nl): continue
                Vc = 0.53 * math.sqrt(fc) * b * d; Vs = max(float(s["Vu"]) / 0.85 - Vc, 0.0); Av = nl * BAR_A[sd]
                st0 = s.get("stir") or {}; Av0 = int(s.get("nl") or 2) * BAR_A[int(s.get("sd") or 9)]
                sp = min(d / 2.0, 30.0, Av * fys * d / Vs if Vs > 0 else 99.0, float(s.get("s_req") or 99.0) * (Av / Av0),
                         float(st0.get("s", 99.0) if isinstance(st0, dict) else 99.0) * (Av / Av0))
                sp = math.floor(sp / 2.5) * 2.5
                if sp >= 7.5:
                    tor = list(s.get("tor") or (0, 12))
                    v = dict(b=int(round(b)), h=int(round(h)), top=top, bot=bot, top2=[0, 12], bot2=[0, 12], tor=[int(tor[0]), int(tor[1])], sd=sd, s=round(sp / 100.0, 3))
                    if nl > 2: v["nl"] = nl
                    if s.get("cut") in (3, 4): v["cut"] = int(s["cut"])
                    return v
            if h < 100 - 1e-9: h += 5          # bars / stirrups do not fit: deeper, then wider
            elif b < 40 - 1e-9: b += 5
            else: break
    return None


def hook_bars(s, D):
    """top bars that let the hooked ends of a beam fit in their supports (engine.beam_det: ldh = max(0.075·fy/√f'c·db·As,req/As,prov, 8db, 15) ≤ w − 4) :
    the smallest top steel ≥ the span's own requirement (top_req, ρmin, M−) in one layer, trying DB12 → DB25 ; None when no bar fits (support too narrow)"""
    M = D["MAT"]; fc, fy, cv = M["fc"], M["fy"], M["cover"]
    ends = [e for e in ((s.get("det") or {}).get("ends") or []) if e and not e.get("ok", True)]
    if not ends: return None
    b, h, sd = float(s["b"]), float(s["h"]), int(s.get("sd") or 6)
    d = h - cv - sd / 10.0 - 1.0
    t2 = s.get("top2") or (0, 12)
    AsT = s["top"][0] * BAR_A[int(s["top"][1])] + (t2[0] * BAR_A[int(t2[1])] if t2[0] > 0 else 0.0)
    AsR = max(e["r"] for e in ends) * AsT; av = min(e["av"] for e in ends)
    tr = s.get("top_req") or (0, 12)
    Aneed = max(max(14.0 / fy, 0.8 * math.sqrt(fc) / fy) * b * d, tr[0] * BAR_A.get(int(tr[1]), 0.0),
                as_req(min(float(s.get("Mneg1") or 0), float(s.get("Mneg2") or 0)), b, d, fc, fy) * 1.05, AsR)
    best = None
    for db in (12, 16, 20, 25):
        for n in range(max(2, int(math.ceil(Aneed / BAR_A[db] - 1e-9))), 13):
            if (b - 2 * cv - 2 * sd / 10.0 - n * db / 10.0) / max(n - 1, 1) < max(2.5, db / 10.0): break
            Ap = n * BAR_A[db]
            ldh = max(0.075 * fy / math.sqrt(fc) * db / 10.0 * min(AsR / Ap, 1.0), 8 * db / 10.0, 15.0)
            if ldh <= av + 1e-6:
                if best is None or Ap < best[0] - 1e-9: best = (Ap, n, db)
                break
    return [best[1], best[2]] if best else None


def hook_widen(s, D, end_):
    """the hooked top bars cannot fit in a support that cannot grow (a wall, or no bar set fits the beam's width): a wider / deeper beam whose
    own top steel (ρmin, M−) lets more, smaller bars make ldh ≤ the room in the support — b +5 … 40 cm, h +0 / +10 / +20 cm ; None if nothing works"""
    M = D["MAT"]; fc, fy, cv = M["fc"], M["fy"], M["cover"]
    ends = [e for e in ((s.get("det") or {}).get("ends") or []) if e and not e.get("ok", True)]
    if not ends: return None
    av = min(e["av"] for e in ends); sd = int(s.get("sd") or 6); b0, h0 = int(round(float(s["b"]))), int(round(float(s["h"])))
    Mn_ = min(float(s.get("Mneg1") or 0), float(s.get("Mneg2") or 0))
    for h in (h0, h0 + 10, h0 + 20):
        for b in range(b0 + 5 if h == h0 else b0, 45, 5):
            d = h - cv - sd / 10.0 - 1.0
            AsR = max(as_req(Mn_, b, d, fc, fy) * 1.05, max(14.0 / fy, 0.8 * math.sqrt(fc) / fy) * b * d)
            for db in (12, 16, 20):
                for n in range(max(2, int(math.ceil(AsR / BAR_A[db] - 1e-9))), 13):
                    if (b - 2 * cv - 2 * sd / 10.0 - n * db / 10.0) / max(n - 1, 1) < max(2.5, db / 10.0): break
                    ldh = max(0.075 * fy / math.sqrt(fc) * db / 10.0 * min(AsR / (n * BAR_A[db]), 1.0), 8 * db / 10.0, 15.0)
                    if ldh <= av + 1e-6: return dict(b=b, h=h, top=[n, db])
    return None


def keep_sec(s, **kw):
    """the span's present section as an edits.sec entry, with the changes kw"""
    st = s.get("stir") or {}; t2 = s.get("top2") or (0, 12); b2 = s.get("bot2") or (0, 12); tor = s.get("tor") or (0, 12)
    v = dict(b=int(round(float(s["b"]))), h=int(round(float(s["h"]))), top=[int(s["top"][0]), int(s["top"][1])], bot=[int(s["bot"][0]), int(s["bot"][1])],
             top2=[int(t2[0]), int(t2[1])], bot2=[int(b2[0]), int(b2[1])], tor=[int(tor[0]), int(tor[1])], sd=int(s.get("sd") or 6), nl=int(s.get("nl") or 2),
             s=round(float(st.get("s", 15.0) if isinstance(st, dict) else 15.0) / 100.0, 3))
    if s.get("cut") in (3, 4): v["cut"] = int(s["cut"])
    v.update(kw); return v


def rho_min(q):
    """at least 1 % steel (ACI 10.6.1.1): more bars (even count), then a bigger bar"""
    while q["n"] * BAR_A[q["db"]] < 0.01 * q["b"] * q["h"] - 1e-9:
        if q["n"] + 2 <= max(4, int(2 * (q["b"] + q["h"] - 12) // 10)): q["n"] += 2
        elif q["db"] < 25: q["db"] = {12: 16, 16: 20, 20: 25}.get(q["db"], 16)
        else: break
    return q


def col_fix(c, D, E, ped):
    sg = (D.get("SUGGEST") or {}).get(c["id"], {}).get("ped" if ped else "col")
    q0 = (E.get("ped" if ped else "col") or {}).get(c["id"]) or dict(c["psec"] if ped and c.get("psec") else c["sec"])
    q = dict(b=int(q0["b"]), h=int(q0["h"]), n=int(q0["n"]), db=int(q0["db"]), td=int(q0.get("td") or 6), ts=float(q0.get("ts") or 0.15))
    if sg: q.update(b=int(sg["b"]), h=int(sg["h"]), n=int(sg["n"]), db=int(sg["db"])); return q0, rho_min(q)
    per = 2 * (q["b"] + q["h"] - 4 * D["MAT"]["cover"])
    if min(q["b"], q["h"]) < 20: q["b"] = max(q["b"], 20); q["h"] = max(q["h"], 20)
    elif q["n"] + 2 <= max(4, int(per // 10)): q["n"] += 2
    elif q["db"] < 20: q["db"] = {12: 16, 16: 20}.get(q["db"], 16)
    else: q["b"] += 5; q["h"] += 5
    return q0, rho_min(q)


def run(maxit=8):
    E = json.load(open(EF)) if os.path.exists(EF) else {}
    log, left, tries = [], [], {}
    D = None
    for it in range(maxit):
        D = engine(); NG = D.get("NG_ALL") or []
        if not NG: break
        n = 0; left = []
        spans = {"%s-%d" % (s["line"], s["span_no"]): s for s in D["BEAM_SPANS"]}
        cols = {c["id"]: c for c in D["COLUMNS"]}
        colng = any(g["cat"] in ("col", "ftg") and tries.get(g["cat"] + ":" + str(g["id"]), 0) < 5 for g in NG)     # columns / footings first, while they can still change
        for g in NG:
            cat, gid = g["cat"], str(g["id"])
            if colng and it < 6 and cat in ("beam", "f3d", "smf") and gid not in cols and gid.replace("-smf", "") not in cols: left.append(g); continue      # columns / footings first
            key = cat + ":" + gid; t = tries[key] = tries.get(key, 0) + 1
            if t > 5: left.append(g); continue
            if cat in ("beam", "f3d", "smf") and (gid in spans or gid.rsplit("-", 1)[0] in spans):
                sid = gid if gid in spans else gid.rsplit("-", 1)[0]
                if sid not in spans or str(spans[sid].get("mat", "")) == "steel": left.append(g); continue
                s = spans[sid]; ed = sid in (E.get("sec") or {})
                why_ = str(g.get("why", "")); det_ = ("งอฉาก" in why_ or "รายละเอียด" in why_ or "ระยะฝัง" in why_)
                end_ = ("ปลายซ้าย" in why_, "ปลายขวา" in why_)
                if det_ and ";" not in why_ and any(end_) and t <= 2:          # hooked top bars do not fit in the support: first smaller / more top bars ...
                    hb = hook_bars(s, D)
                    if hb and hb != [int(s["top"][0]), int(s["top"][1])]:
                        E.setdefault("sec", {})[sid] = keep_sec(s, top=hb, top2=[0, 12]); n += 1
                        log.append("คาน %s: เหล็กบน %d-DB%d → %d-DB%d ให้เหล็กงอฉากที่ปลายไม่ต่อเนื่องฝังในที่รองรับได้ (ldh ≤ ความกว้างที่รองรับ − 4 ซม.)" % (sid, s["top"][0], s["top"][1], hb[0], hb[1])); continue
                    sup_ = s.get("sup1") if end_[0] else s.get("sup2")       # ... else a wider support: a girder +5 cm (the column case below)
                    if str(sup_ or "").startswith("WS:") or (not hb and sup_ not in cols and not any(q_["line"] == sup_ for q_ in spans.values())):     # a wall (cannot grow) → the beam itself grows
                        hw_ = hook_widen(s, D, end_)
                        if hw_:
                            E.setdefault("sec", {})[sid] = keep_sec(s, b=hw_["b"], h=hw_["h"], top=hw_["top"], top2=[0, 12]); n += 1
                            log.append("คาน %s: %dx%d → %dx%d ซม. เหล็กบน %d-DB%d ให้เหล็กงอฉากฝังในผนัง/ที่รองรับได้ (ldh ≤ ความกว้างที่รองรับ − ระยะหุ้ม)" % (sid, s["b"], s["h"], hw_["b"], hw_["h"], hw_["top"][0], hw_["top"][1]))
                            continue
                    if sup_ and sup_ not in cols and sup_ != "FREE":
                        Lb = next((L for L in D.get("LINES") or [] if L.get("id") == s["line"]), None); Lg = next((L for L in D.get("LINES") or [] if L.get("id") == sup_), None)
                        at = Lb.get("fixed") if Lb else None
                        gs = [k_ for k_, q_ in spans.items() if q_["line"] == sup_ and (at is None or q_["x1"] - 0.05 <= at <= q_["x2"] + 0.05) and str(q_.get("mat", "")) != "steel"]
                        if gs and Lg is not None:
                            for k_ in gs:
                                q_ = spans[k_]; base = (E.get("sec") or {}).get(k_) or keep_sec(q_)
                                if base["b"] >= 40: continue
                                E.setdefault("sec", {})[k_] = dict(base, b=int(base["b"]) + 5); n += 1
                                log.append("คาน %s (รองรับปลายคาน %s): กว้าง %d → %d ซม. ให้เหล็กงอฉากฝังได้" % (k_, sid, base["b"], base["b"] + 5))
                            continue
                    # hooked bars still do not fit in the supporting column: widen that column (5 cm)
                    cid_ = s.get("sup1") if end_[0] else s.get("sup2")
                    if cid_ in cols:
                        q0, q = col_fix(cols[cid_], D, E, False); q0 = dict(q0); q = rho_min(dict(b=int(q0["b"]) + 5, h=int(q0["h"]) + 5, n=int(q0["n"]), db=int(q0["db"]), td=int(q0.get("td") or 6), ts=float(q0.get("ts") or 0.15)))
                        E.setdefault("col", {})[cid_] = q; n += 1
                        log.append("เสา %s: %dx%d → %dx%d ซม. ให้เหล็กงอฉากปลายคาน %s ฝังในเสาได้" % (cid_, q0["b"], q0["h"], q["b"], q["h"], sid)); continue
                det1_ = det_ and ";" not in why_                                 # detailing only — with flexure / shear also failing the bars are sized freely
                mx_ = max(12, min(int(s["top"][1]), int(s["bot"][1])) - 4) if det1_ else 25
                v = beam_fix(s, D, E, t, grow=not (ed and t == 1) and not (det_ and all(k_ in why_ for k_ in ("รายละเอียด",)) and ";" not in why_), mx=mx_, kA=1.15 if det1_ and min(int(s["top"][1]), int(s["bot"][1])) <= 12 else 1.0)
                if not v: left.append(g); continue
                E.setdefault("sec", {})[sid] = v; n += 1
                log.append("คาน %s: %dx%d → %dx%d ซม. บน %d-DB%d ล่าง %d-DB%d ปลอก RB%d@%.3f%s (%s)" % (sid, s["b"], s["h"], v["b"], v["h"], v["top"][0], v["top"][1], v["bot"][0], v["bot"][1], v["sd"], v["s"], {3: " 3 ขา", 4: " 2 ปลอก 4 ขา"}.get(v.get("nl", 2), ""), g.get("why", "")))
            elif cat in ("col", "f3d", "smf") and gid.replace("-smf", "").replace("-fire", "") in cols:
                cid = gid.replace("-smf", "").replace("-fire", ""); c = cols[cid]
                ped = (c.get("ratio_p") or 0) > 1 and not ((c.get("ratio_c") or 0) > 1) and not c.get("planted")
                q0, q = col_fix(c, D, E, ped)
                E.setdefault("ped" if ped else "col", {})[cid] = q; n += 1
                log.append("%s %s: %dx%d %d-DB%d → %dx%d %d-DB%d" % ("ตอม่อ" if ped else "เสา", cid, q0["b"], q0["h"], q0["n"], q0["db"], q["b"], q["h"], q["n"], q["db"]))
            elif cat == "ftg" and "รายละเอียด" in str(g.get("why", "")) and not ((next((x for x in D["FOOT"] if x["id"] == gid), {}).get("det") or {}).get("ok", True)):
                f = next((x for x in D["FOOT"] if x["id"] == gid), {}); dt = f.get("det") or {}; o = dict((E.get("ftg") or {}).get(gid) or {}); ch = []
                o.setdefault("kind", f.get("kind") or "pile"); pile = o["kind"] == "pile"
                if not dt.get("ldh_ok", True):            # hooked mat bars too short beyond the pedestal face: a wider cap / footing
                    if pile: o["e"] = round(float(o.get("e") or f.get("pe") or 0.30) + 0.05, 2); ch.append("ระยะเข็มถึงขอบฐาน %.2f ม." % o["e"])
                    else: o["B"] = round(float(o.get("B") or f.get("B") or 1.0) + 0.1, 2); o["L"] = round(float(o.get("L") or f.get("L") or o["B"]) + 0.1, 2); ch.append("ขนาด %.2fx%.2f ม." % (o["B"], o["L"]))
                if not dt.get("ldc_ok", True) or not dt.get("dmin_ok", True): o["t"] = round(float(o.get("t") or f.get("t") or 0.5) + 0.1, 2); ch.append("หนา %.2f ม." % o["t"])
                if pile and not dt.get("s_ok", True): o["s"] = round(math.ceil(3 * float(f.get("pD") or 0.3) * 20 - 1e-9) / 20.0, 2); ch.append("ระยะห่างเข็ม %.2f ม. (≥ 3D)" % o["s"])
                if pile and not dt.get("e_ok", True): o["e"] = max(float(o.get("e") or 0.0), round(math.ceil(float(f.get("pD") or 0.3) * 20 - 1e-9) / 20.0, 2)); ch.append("ระยะเข็มถึงขอบ %.2f ม. (≥ D)" % o["e"])
                if not ch or t > 4: left.append(g); continue
                E.setdefault("ftg", {})[gid] = o; n += 1; log.append("ฐานราก %s: %s (รายละเอียดเหล็กฐานราก)" % (gid, ", ".join(ch)))
            elif cat == "ftg":
                o = dict((E.get("ftg") or {}).get(gid) or {})
                if not o.get("auto"): o = {"kind": o.get("kind") or "pile", "auto": True}; log.append("ฐานราก %s: ปรับขนาด/จำนวนเข็มตามมาตรฐานอัตโนมัติ" % gid)
                else:
                    o = {k: v for k, v in o.items() if k != "auto"}; f = next((x for x in D["FOOT"] if x["id"] == gid), {})
                    if o.get("kind", "pile") == "pile": o["np"] = int(o.get("np") or f.get("npile") or f.get("np") or 1) + 1; log.append("ฐานราก %s: เพิ่มเข็มเป็น %d ต้น" % (gid, o["np"]))
                    else:
                        o["B"] = round(float(o.get("B") or f.get("B") or 1.0) + 0.2, 2); o["L"] = round(float(o.get("L") or f.get("L") or o["B"]) + 0.2, 2); o["t"] = round(float(o.get("t") or f.get("t") or 0.4) + 0.05, 2)
                        log.append("ฐานราก %s: ขยายเป็น %.2fx%.2f หนา %.2f ม." % (gid, o["B"], o["L"], o["t"]))
                E.setdefault("ftg", {})[gid] = o; n += 1
            elif cat == "stair":
                sd = next((x for x in D.get("STAIR_DES") or [] if x["id"] == gid), None)
                if not sd: left.append(g); continue
                st = dict(sd["st"]); t0 = float(st.get("t") or sd.get("t") or 0.14)
                if t0 >= 0.25: left.append(g); continue
                st["t"] = round(t0 + 0.02, 2); E["stairs"] = [z for z in (E.get("stairs") or []) if z.get("id") != gid] + [st]; n += 1
                log.append("บันได %s: ท้องบันไดหนา %.2f → %.2f ม." % (gid, t0, st["t"]))
            elif cat == "slab" and gid == "S1":
                sl = E.setdefault("slab", {}).setdefault("S1", {}); t0 = float(sl.get("t") or 0.10)
                if t0 >= 0.20: left.append(g); continue
                sl["t"] = round(t0 + 0.02, 2); n += 1; log.append("พื้น S1: หนา %.2f → %.2f ม." % (t0, sl["t"]))
            elif cat == "swall" and not any(x in gid for x in ("clash", "shaft", "ftgclash")) and (E.get("swalls") or D.get("SWALLS_IN")):
                W = [dict(w) for w in (E.get("swalls") or D.get("SWALLS_IN") or [])]
                w = next((w for w in W if gid == w["id"] or gid.startswith(w["id"] + "-")), None)
                if not w: left.append(g); continue
                if gid.endswith("-ftg"):
                    rb = dict(w.get("ftg_rb") or {}); why_ = str(g.get("why", "")); ch = []
                    if True:                               # the user's footing kept: one step at a time (bars, then one more pile row, then thicker)
                        if "เหล็ก" in why_: rb["db"] = {12: 16, 16: 20, 20: 25}.get(int(rb.get("db") or 16), 25); rb["s"] = float(rb.get("s") or 0.10); ch.append("เหล็ก DB%d@%.2f" % (rb["db"], rb["s"]))
                        if "พลิกคว่ำ" in why_ or "แรงถอน" in why_ or "เข็ม" in why_ or "แบกทาน" in why_:
                            fw = next((x_.get("ftg") or {} for x_ in (D.get("SWALL") or {}).get("walls") or [] if x_.get("id") == w["id"]), {})
                            P_ = fw.get("piles") or []; nx0 = len({round(p_[0], 2) for p_ in P_}) or 2; ny0 = len({round(p_[1], 2) for p_ in P_}) or 2
                            nx_, ny_ = int(rb.get("nx") or nx0), int(rb.get("ny") or ny0)
                            if nx_ <= ny_: nx_ += 1
                            else: ny_ += 1
                            rb["nx"], rb["ny"] = nx_, ny_; ch.append("เข็ม %d×%d" % (nx_, ny_))
                        if "เฉือน" in why_ or not ch: rb["t"] = round(float(rb.get("t") or 0.8) + 0.1, 2); ch.append("หนา %.2f ม." % rb["t"])
                    if rb: w["ftg_rb"] = rb
                    else: w.pop("ftg_rb", None)
                    log.append("ฐานรากผนัง %s: %s" % (w["id"], ", ".join(ch)))
                else:
                    t0 = float(w.get("t") or 20)
                    if t0 >= 40: left.append(g); continue
                    w["t"] = t0 + 5; w.pop("rb", None); log.append("ผนัง/แกนลิฟต์ %s: หนา %d → %d ซม. (เหล็กออกแบบใหม่)" % (w["id"], t0, w["t"]))
                E["swalls"] = W; n += 1
            else: left.append(g)
        json.dump(E, open(EF, "w"), ensure_ascii=False, indent=1)
        if not n: break
    else:
        D = engine()
    left = [g for g in (D.get("NG_ALL") or [])] if D else left
    E.pop("autopass", None); json.dump(E, open(EF, "w"), ensure_ascii=False, indent=1)
    res = dict(changed=log, left=[dict(cat=g["cat"], id=str(g["id"]), nm=g.get("nm", ""), why=g.get("why", "")) for g in left])
    os.makedirs(os.path.join(P_DIR, "out"), exist_ok=True)
    json.dump(res, open(os.path.join(P_DIR, "out", "autopass_log.json"), "w"), ensure_ascii=False, indent=1)
    print("autopass: changed %d, still NG %d" % (len(log), len(left)))
    for t in log: print("  +", t)
    for g in left: print("  NG", g.get("nm"), g.get("why"))
    return res


if __name__ == "__main__":
    run()
