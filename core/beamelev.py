# -*- coding: utf-8 -*-
"""Longitudinal reinforcement elevation of one beam line (drafting style, as the page's Design Reinforcement window draws it):
grid bubbles + columns / girders at the supports, beam outline, stirrups (end zones when the seismic detailing sets them),
main top / bottom bars continuous with 90° hooks at discontinuous ends (cantilever tip: top bars bent down), layer-2 top bars
L/cut from each support centre, layer-2 bottom bars 3L/4 in the middle, labels, span (c/c) and clear-span (Ln) dimensions,
section marks 1-1 / 2-2 / 3-3 on the highlighted span.  Vertical scale exaggerated (beam drawn ≥ 6 % of the line length)."""
import math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle

RED, ORG, TIE, INK = "#c62828", "#e67e22", "#00897b", "#222222"


def line_data(G, lid):
    """spans of the line with bars and supports (from engine globals G)"""
    LN = G.get("LN") or {q["id"]: q for q in G["LINES"]}; BS = G["BEAM_SPANS"]; l = LN[lid]
    sp = sorted([s for s in BS if s["line"] == lid], key=lambda s: s["span_no"])
    cols = {c["id"]: c for c in G["COLUMNS"]}
    F = G.get("F", "floor"); lev = int(l.get("lev") or 1)
    def sup_w(sid):
        if sid in cols:
            c = cols[sid]; sec = c["psec"] if (l["level"] == F and lev == 1 and c.get("psec")) else c["sec"]
            return (sec["b"] if l["orient"] == "x" else sec.get("h", sec["b"])) / 100.0
        if sid in LN: return LN[sid]["b_"]
        if str(sid).startswith("PW:"):                       # beam end on a pool wall top: the wall thickness
            p_ = next((p for p in (G.get("POOLS") or []) if p.get("id") == str(sid).split(":")[1]), None)
            return float(p_["tw"]) if p_ else 0.2
        if str(sid).startswith("WS:"):                       # beam end in a structural wall / lift core leg: the wall thickness
            wid = ((G.get("WALL_SUPS") or {}).get(sid) or [None, None, None])[2]
            q_ = next((q for q in ((G.get("SWALL") or {}).get("legs") or []) if q["leg"]["wall"] == wid), None)
            return (q_["t"] if q_ else 20.0) / 100.0
        return 0.0
    if l["level"] == F: z = (G["LEVZ"][lev] if (G.get("EXPL") and lev > 1) else G["GEO"]["floor_top"])
    elif l["level"] == G.get("Rf", "roof"): z = G["GEO"]["z_roof"]
    else: z = float(l.get("z") or 0.0)
    return dict(l=l, spans=sp, sups=[(sid, pos, sup_w(sid)) for sid, pos in l["sups"]], z=z, cover=G["MAT"]["cover"] / 100.0)


def draw(ax, D, hl=None):
    l, sp, sups = D["l"], D["spans"], D["sups"]
    if not sp: return
    nl_ = len(sups) - 1; f_, g_ = sp[0], sp[-1]
    x0 = min(l["a"], sups[0][1] - sups[0][2] / 2) if f_["span_no"] == 1 else f_["x1"] - sups[f_["span_no"] - 1][2] / 2 - 0.15
    x1 = max(l["b"], sups[-1][1] + sups[-1][2] / 2) if g_["span_no"] == nl_ else g_["x2"] + sups[g_["span_no"]][2] / 2 + 0.15
    Lt = x1 - x0
    live = {q["span_no"] for q in sp}
    hmax = max(s["h"] for s in sp) / 100.0; ky = max(1.0, 0.075 * Lt / hmax)          # exaggeration of the depth
    Y = lambda v: v * ky
    hd = Y(hmax); cv = Y(max(D["cover"], 0.03)) * 0.9
    # supports (columns / girders) + grid bubbles
    for i, (sid, pos, w) in enumerate(sups):
        if sid == "FREE" or w <= 0 or not (i in live or (i + 1) in live): continue          # only supports of the spans drawn
        isb = sid in (D.get("beams") or ()) or not sid.startswith(("C", "c")) and w < 0.5 and False
        ax.add_patch(Rectangle((pos - w / 2, -0.45 * hd), w, 1.9 * hd, fc="#eef3f6", ec="#455a64", lw=0.8, zorder=1))
        for t in (0.3, 0.7): ax.plot([pos - w / 2 + w * t] * 2, [-0.45 * hd, 1.45 * hd], color="#90a4ae", lw=0.4, zorder=1)
        ax.plot([pos, pos], [1.45 * hd, 2.05 * hd], color="#888", lw=0.5, ls=(0, (6, 3)))
        ax.add_patch(Circle((pos, 2.25 * hd), 0.2 * hd, fc="white", ec=INK, lw=0.8, zorder=5))
        ax.text(pos, 2.25 * hd, sid.split(":")[1] if ":" in sid else sid, ha="center", va="center", fontsize=6.5 if len(sid) < 8 else 5.5, weight="bold", zorder=6)
    # beam outline per span (own depth), highlighted span
    for s in sp:
        j = s["span_no"] - 1; h = Y(s["h"] / 100.0)
        a = (x0 if j == 0 else s["x1"] - sups[j][2] / 2) if (j == 0 or j not in live) else s["x1"]                 # j not in live: span j (left neighbour, 1-based) deleted
        b = (x1 if j == nl_ - 1 else s["x2"] + sups[j + 1][2] / 2) if (j == nl_ - 1 or j + 2 not in live) else s["x2"]
        on = hl is not None and s["span_no"] == hl
        ax.add_patch(Rectangle((a, hd - h), b - a, h, fc="#fff8d6" if on else "#f4f7f9", ec="#e0a800" if on else INK, lw=1.4 if on else 1.0, zorder=2))
    ax.plot([x0 - 0.075 * Lt], [hd + 0.12 * hd], marker="v", ms=6, mfc="white", mec=INK, mew=0.8)
    ax.plot([x0 - 0.085 * Lt, x0 - 0.01 * Lt], [hd, hd], color=INK, lw=0.6)
    ax.text(x0 - 0.065 * Lt, hd + 0.12 * hd, "+%.2f" % D["z"], ha="left", va="center", fontsize=7.5)
    # bars and stirrups per span
    for k, s in enumerate(sp):
        h = Y(s["h"] / 100.0); yb = hd - h; L = s["L"]; s1, s2 = s["x1"], s["x2"]
        j = s["span_no"] - 1; wl = sups[j][2]; wr = sups[j + 1][2]
        endL = j == 0 or j not in live; endR = j == nl_ - 1 or j + 2 not in live      # discontinuous ends: line ends or a deleted neighbour span
        a = (x0 if j == 0 else s1 - wl / 2) if endL else s1; b = (x1 if j == nl_ - 1 else s2 + wr / 2) if endR else s2
        yt_, yb_ = hd - cv, yb + cv
        # stirrups: faces of the supports, end zones (seismic detailing) else uniform
        fa, fb = s1 + wl / 2, s2 - wr / 2
        if j == 0 and x0 < s1 - 1e-6: fa = x0 + 0.05
        if j == nl_ - 1 and x1 > s2 + 1e-6: fb = x1 - 0.05
        st = s["stir"]["s"] / 100.0; imf = s.get("imf") or {}
        se = (imf.get("s0") or imf.get("s_end") or 0) / 100.0; le = (imf.get("l0") or imf.get("l_end") or 0) / 100.0
        def ties(u0, u1, sp_):
            n = max(1, int((u1 - u0) / sp_)); n = min(n, 80)
            for i in range(n + 1): ax.plot([u0 + (u1 - u0) * i / n] * 2, [yb_, yt_], color=TIE, lw=0.45, zorder=3)
        if se and le and fb - fa > 2 * le + 0.1:
            ties(fa, fa + le, se); ties(fa + le, fb - le, st); ties(fb - le, fb, se)
            txt = "ป. RB%d @%.2f (หัวเสา @%.2f ยาว %.2f)" % (s.get("sd", 6), st, se, le)
        else:
            ties(fa, fb, st); txt = "ป. RB%d @%.3f" % (s.get("sd", 6), st)
        ax.text((fa + fb) / 2, yb + 0.5 * h, txt, ha="center", va="center", fontsize=6.3, color=TIE, zorder=8,
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.85))
        # main bars: continuous, hooks at discontinuous ends
        ax.plot([a + D["cover"], b - D["cover"]], [yt_, yt_], color=RED, lw=1.6, zorder=4); ax.plot([a + D["cover"], b - D["cover"]], [yb_, yb_], color=RED, lw=1.6, zorder=4)
        cont = s.get("cont") or (False, False)
        for end, pos, w in ((0, a + D["cover"], wl), (1, b - D["cover"], wr)):
            sid = sups[j + end][0]
            if (endL and end == 0) or (endR and end == 1):
                if sid == "FREE": ax.plot([pos, pos], [yt_, yb_], color=RED, lw=1.6, zorder=4)            # cantilever tip: top bars bent down
                elif not cont[end] or (end == 0 and j > 0) or (end == 1 and j < nl_ - 1):
                    ax.plot([pos, pos], [yt_, yt_ - 0.35 * h], color=RED, lw=1.6, zorder=4)              # 90° hooks into the support (far face)
                    ax.plot([pos, pos], [yb_, yb_ + 0.35 * h], color=RED, lw=1.6, zorder=4)
        ax.text((a + b) / 2, hd + 0.78 * hd, "บน %d-DB%d" % tuple(s["top"]), ha="center", va="bottom", fontsize=6.6, color=RED)
        ax.text((a + b) / 2, yb - 0.5 * hd, "ล่าง %d-DB%d" % tuple(s["bot"]), ha="center", va="top", fontsize=6.6, color=RED)
        # layer 2: top L/cut from each support centre, bottom 3L/4
        cut = s.get("cut", 4) or 4; t2, b2 = s.get("top2") or (0, 12), s.get("bot2") or (0, 12)
        yt2, yb2 = yt_ - 0.14 * h, yb_ + 0.14 * h
        if t2[0]:
            for u0, u1, lab_x in ((s1, s1 + L / cut, s1 + L / cut / 2), (s2 - L / cut, s2, s2 - L / cut / 2)):
                if (u0 == s1 and sups[j][0] == "FREE") or (u1 == s2 and sups[j + 1][0] == "FREE"): continue
                ax.plot([u0, u1], [yt2, yt2], color=ORG, lw=1.5, zorder=5)
                ax.annotate("", (u0, hd + 0.18 * hd), (u1, hd + 0.18 * hd), arrowprops=dict(arrowstyle="|-|", lw=0.5, color=ORG, mutation_scale=2.5))
                ax.text(lab_x, hd + 0.2 * hd, "L/%d = %.2f" % (cut, L / cut), ha="center", va="bottom", fontsize=5.6, color=ORG)
            ax.text((s1 + L / cut / 2) if sups[j][0] != "FREE" else (s2 - L / cut / 2), yt2 - 0.06 * h, "%d-DB%d บนชั้น 2" % tuple(t2), ha="center", va="top", fontsize=5.6, color=ORG, zorder=9,
                    bbox=dict(boxstyle="round,pad=0.08", fc="white", ec="none", alpha=0.85))
        if b2[0]:
            ax.plot([s1 + L / 8, s2 - L / 8], [yb2, yb2], color=ORG, lw=1.5, zorder=5)
            ax.annotate("", (s1 + L / 8, yb - 0.25 * hd), (s2 - L / 8, yb - 0.25 * hd), arrowprops=dict(arrowstyle="|-|", lw=0.5, color=ORG, mutation_scale=2.5))
            ax.text(s1 + L / 2, yb - 0.27 * hd, "3L/4 = %.2f (%d-DB%d ล่างชั้น 2)" % (0.75 * L, b2[0], b2[1]), ha="center", va="top", fontsize=5.6, color=ORG)
        # dimensions: c/c and clear span
        ln_ = (s2 - wr / 2) - (s1 + wl / 2)
        for yy, u0, u1, t in ((yb - 0.95 * hd, s1 + wl / 2, s2 - wr / 2, "%.2f ช่วงว่าง (Ln)" % ln_), (yb - 1.3 * hd, s1, s2, "%.2f" % L)):
            ax.annotate("", (u0, yy), (u1, yy), arrowprops=dict(arrowstyle="|-|", lw=0.6, color="#555", mutation_scale=3))
            ax.text((u0 + u1) / 2, yy + 0.03 * hd, t, ha="center", va="bottom", fontsize=6.3, color="#333")
        if hl is not None and s["span_no"] == hl:                          # section marks (1-1 left end, 2-2 mid, 3-3 right end)
            for n_, xx in ((1, fa + min(0.15 * L, L / cut / 2)), (2, s1 + L / 2), (3, fb - min(0.15 * L, L / cut / 2))):
                ax.plot([xx, xx], [hd + 0.04 * hd, hd + 0.32 * hd], color=RED, lw=1.0, zorder=7); ax.plot([xx, xx], [yb - 0.04 * hd, yb - 0.2 * hd], color=RED, lw=1.0, zorder=7)
                ax.add_patch(Circle((xx, hd + 0.5 * hd), 0.13 * hd, fc="white", ec="#555", lw=0.7, zorder=8))
                ax.text(xx, hd + 0.5 * hd, str(n_), ha="center", va="center", fontsize=6, zorder=9)
    ax.set_xlim(x0 - 0.09 * Lt, x1 + 0.03 * Lt); ax.set_ylim(-1.55 * hd - 0.05, 2.6 * hd); ax.set_aspect("equal"); ax.axis("off")


def line_fig(G, lid, fname, hl=None, title=None):
    D = line_data(G, lid)
    Lt = max(D["l"]["b"], D["sups"][-1][1]) - min(D["l"]["a"], D["sups"][0][1])
    if D["spans"]: Lt = min(Lt, D["spans"][-1]["x2"] - D["spans"][0]["x1"] + 0.6)          # deleted spans are not drawn
    wf = max(5.0, min(10.5, 3.0 + 0.9 * Lt))                     # short lines: narrower figure (the page shows it at the same scale)
    fig, ax = plt.subplots(figsize=(wf, 3.3 if Lt > 6 else 3.0)); fig.patch.set_facecolor("white")
    draw(ax, D, hl)
    ax.set_title(title or ("รูปด้านเหล็กเสริมคาน แนว %s" % lid), fontsize=9.5 if wf > 7 else 8, weight="bold", loc="left", wrap=True)
    fig.tight_layout(); fig.savefig(fname, dpi=160); plt.close(fig)
    return wf / 10.5
