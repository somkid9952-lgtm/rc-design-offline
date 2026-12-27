# -*- coding: utf-8 -*-
"""Refined graphics for the calculation report (patches figs.py functions)."""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, FancyBboxPatch, Polygon, Patch
from matplotlib.lines import Line2D
import figs as FG
from engine import *
from qto import QTO
FCT = "%gDL + %gLL" % (KD, KL); FCT2 = "%gDL+%gLL" % (KD, KL)

# ---------------------------------------------------------------- style
INK, INK2, GRID, SURF = "#191919", "#666666", "#e6e6e6", "#ffffff"
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"
CONC, CONC_E, STEEL_C, STIR = "#eeece8", "#8c8a85", "#c0392b", "#257de0"
plt.rcParams.update({
    "font.family": __import__("rfonts").MPL, "font.size": 8, "text.color": INK, "axes.labelcolor": INK2, "axes.edgecolor": "#bdbdbd",
    "axes.linewidth": 0.8, "xtick.color": INK2, "ytick.color": INK2, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "axes.titlesize": 9, "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 8,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "legend.frameon": False, "legend.fontsize": 7, "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF})
FG.C_W10, FG.C_W20, FG.C_D, FG.C_L, FG.C_U = BLUE, ORANGE, "#5a5a5a", GREEN, VIOLET
ZF, ZR = FG.ZF, FG.ZR
BOX = dict(boxstyle="round,pad=0.18", fc="white", ec="none", alpha=0.85)
import collections as _cl
XLAB_Y = _cl.defaultdict(lambda: -1.2)
LVT = dict(en="GROUND-BEAM", en2="GROUND BEAMS", en3="ground beams", th="คานคอดิน", k=1)    # level wording of the 2D plan figures (per-level views swap it)


def _ext():
    xs = [v[0] for v in EXTRA_COLS.values()] + [v for l in LINES for v in ((l["a"], l["b"]) if l["orient"] == "x" else (l["fixed"],))]
    ys = [v[1] for v in EXTRA_COLS.values()] + [v for l in LINES for v in ((l["a"], l["b"]) if l["orient"] == "y" else (l["fixed"],))]
    return min(xs), max(xs), min(ys), max(ys)
EX0, EX1, EY0, EY1 = _ext()
def base3d(ax, z=ZF, roof=False, cols=True, title=""):
    for l in LINES:
        if (l["level"] == Rf) != roof: continue
        zz = ZR if roof else ZF
        x1, y1 = FG.line_xy(l, l["a"]); x2, y2 = FG.line_xy(l, l["b"])
        sec = l["id"].startswith(("F-BC", "F-X", "F-Y"))
        ax.plot([x1, x2], [y1, y2], [zz, zz], color="#2b2b2b", lw=1.3 if sec else 2.0, solid_capstyle="round", zorder=3)
    if cols:
        for c in COLS:
            x, y = cxy(c)
            ax.plot([x, x], [y, y], [GEO["ftg_base"] + GEO["ftg_t"], ZF if c in NO_UPPER else ZR], color="#a3a3a3", lw=2.6, solid_capstyle="butt", zorder=2)
    for a in (ax.xaxis, ax.yaxis, ax.zaxis):
        a.pane.set_facecolor((0.985, 0.985, 0.98, 1)); a.pane.set_edgecolor("#e3e3e3")
        a._axinfo["grid"].update(color="#ececec", linewidth=0.5)
        a.label.set_color(INK2); a.label.set_size(7)
    ax.tick_params(labelsize=6.5, colors="#8a8a8a", pad=0)
    ax.set_xlabel("X (m)", labelpad=2); ax.set_ylabel("Y (m)", labelpad=2); ax.set_zlabel("Z (m)", labelpad=0)
    ax.set_xlim(EX0 - 1.5, EX1 + 1.5); ax.set_ylim(EY1 + 1.5, EY0 - 1.5); ax.set_zlim(-1.2, 5.6)
    ax.set_box_aspect((EX1 - EX0 + 3, EY1 - EY0 + 3, 6.8), zoom=1.05); ax.view_init(elev=26, azim=-122)
    for k, v in X.items(): ax.text(v, XLAB_Y[k], ZF, k, color=INK, fontsize=8.5, weight="bold", ha="center", bbox=dict(boxstyle="circle,pad=0.2", fc="white", ec="#9a9a9a", lw=0.6))
    for k, v in Y.items(): ax.text(-1.1, v, ZF, k, color=INK, fontsize=8.5, weight="bold", ha="center", bbox=dict(boxstyle="circle,pad=0.2", fc="white", ec="#9a9a9a", lw=0.6))
    if title: ax.text2D(0.02, 0.97, title, transform=ax.transAxes, fontsize=10.5, weight="bold", color=INK, ha="left", va="top")

def arrows(ax, l, segs, color, scale, zz, step=0.25, label_each=True, fmt="{:,.0f}"):
    for (a, b, w, *r) in segs:
        if w <= 0: continue
        n = max(2, int((b - a) / step) + 1)
        for t in np.linspace(a, b, n):
            x, y = FG.line_xy(l, t); Lh = w * scale
            ax.quiver(x, y, zz + Lh, 0, 0, -Lh, color=color, arrow_length_ratio=0.22, lw=0.55, alpha=0.9)
        x1, y1 = FG.line_xy(l, a); x2, y2 = FG.line_xy(l, b)
        ax.plot([x1, x2], [y1, y2], [zz + w * scale] * 2, color=color, lw=1.4, solid_capstyle="round")
        if label_each and b - a > 0.4:
            xm, ym = FG.line_xy(l, (a + b) / 2)
            ax.text(xm, ym, zz + w * scale + 0.16, fmt.format(w), color=INK, fontsize=6.2, ha="center", bbox=BOX, zorder=10)

def legend3d(fig, items, loc="lower left"):
    hs = [Line2D([0], [0], color=c, lw=2.5) for c, _ in items]
    fig.legend(hs, [t for _, t in items], loc="lower left", ncol=len(items), fontsize=7.5, bbox_to_anchor=(0.03, 0.10))
    fig.subplots_adjust(left=-0.02, right=1.02, top=1.04, bottom=0.0)

FG.base3d, FG.arrows = base3d, arrows

def fig1():
    fig = plt.figure(figsize=(11, 7)); ax = fig.add_subplot(111, projection="3d")
    base3d(ax, title="Fig.1  Wall loads on ground-floor beams  (kg/m)")
    for l in LINES:
        for (a, b, w, t) in l["wall"]:
            arrows(ax, l, [(a, b, w)], ORANGE if t == "20" else BLUE, 0.0018, ZF)
    legend3d(fig, [(BLUE, "Wall 10 cm  = 180 kg/m² × 3.0 m = 540 kg/m"), (ORANGE, "Wall 20 cm  = 2 × 540 = 1,080 kg/m")])
    FG.save(fig, "fig1_wall.png")

def fig2():
    fig = plt.figure(figsize=(11, 8.5)); ax = fig.add_subplot(111, projection="3d")
    base3d(ax, title="Fig.2  Slab DL + SDL and beam self-weight on floor beams  (kg/m)")
    for s in SLABS:
        x1, x2 = s["x"]; y1, y2 = s["y"]
        col = {"plank": "#fbe3a6", "twoway": "#cfe3f7", "ground": "#ececec"}[s["kind"]]
        ax.add_collection3d(FG.Poly3DCollection([[(x1, y1, ZF - 0.02), (x2, y1, ZF - 0.02), (x2, y2, ZF - 0.02), (x1, y2, ZF - 0.02)]], facecolor=col, alpha=0.55, edgecolor="#c9c9c9", lw=0.4))
        ax.text((x1 + x2) / 2, (y1 + y2) / 2, ZF, s["id"], fontsize=6.5, color="#7a5a00", ha="center")
    for l in LINES:
        if l["level"] != F: continue
        arrows(ax, l, [(a, b, w) for (a, b, w, tag) in l["D"] if tag == "SW"], "#b5b5b5", 0.0018, ZF, step=0.5, label_each=False)
        arrows(ax, l, [(a, b, w) for (a, b, w, tag) in l["D"] if str(tag).startswith(("PS", "S1"))], "#4a4a4a", 0.0018, ZF + 192 * 0.0018)
    legend3d(fig, [("#b5b5b5", "Beam self-weight 0.20×0.40×2,400 = 192 kg/m"), ("#4a4a4a", "Slab DL 240 + SDL 120 = 360 kg/m² × L/2")])
    FG.save(fig, "fig2_slabD.png")

def fig3():
    fig = plt.figure(figsize=(11, 8.5)); ax = fig.add_subplot(111, projection="3d")
    base3d(ax, title="Fig.3  Slab live load LL = 200 kg/m² transferred to floor beams  (kg/m)")
    for l in LINES:
        if l["level"] != F: continue
        arrows(ax, l, [(a, b, w) for (a, b, w, *r) in l["L"]], GREEN, 0.004, ZF)
    legend3d(fig, [(GREEN, "LL 200 kg/m² × tributary width (one-way: L/2, two-way S1: equivalent uniform)")])
    FG.save(fig, "fig3_slabL.png")

def fig4():
    fig = plt.figure(figsize=(11, 7)); ax = fig.add_subplot(111, projection="3d")
    base3d(ax, roof=True, title="Fig.4  Roof DL and LL on roof beams  (kg/m)")
    for i in range(13):
        x = float(i); y0 = 0 if x <= 8.5 else 1.14
        ax.plot([x, x], [y0, 6.85], [ZR + 0.25] * 2, color="#f6b98f", lw=0.6)
    for y in [0, 1.14, 2.28, 3.43, 4.57, 5.71, 6.85]:
        ax.plot([0, 8.5 if y < 1 else 12], [y, y], [ZR + 0.2] * 2, color="#d9772f", lw=1.0)
    for lid, tr in ROOF_TRIB.items():
        l = LN[lid]
        arrows(ax, l, [(l["a"], l["b"], ROOF_D * tr)], "#5a5a5a", 0.006, ZR, step=0.6)
        arrows(ax, l, [(l["a"], l["b"], ROOF_L * tr)], GREEN, 0.006, ZR + ROOF_D * tr * 0.006, step=0.6)
    legend3d(fig, [("#5a5a5a", "Roof DL %.1f kg/m² × trib." % ROOF_D), (GREEN, "Roof LL 50 kg/m² × trib."), ("#d9772f", "Rafters / purlins (steel)")])
    FG.save(fig, "fig4_roof.png")

def fig5():
    fig = plt.figure(figsize=(11, 13))
    for k, (ttl, fd, fl, col) in enumerate([("Fig.5a  Total service load  DL + LL  on beams  (kg/m)", 1.0, 1.0, ORANGE),
                                            ("Fig.5b  Factored load  " + FCT + "  on beams  (kg/m)", KD, KL, VIOLET)]):
        ax = fig.add_subplot(2, 1, k + 1, projection="3d")
        base3d(ax, title=ttl); base3d(ax, roof=True, cols=False)
        for l in LINES:
            zz = ZR if l["level"] == Rf else (l["z"] if l["level"] == MID else ZF)
            brk = sorted(set([l["a"], l["b"]] + [s[0] for s in l["D"] + l["L"]] + [s[1] for s in l["D"] + l["L"]]))
            segs = []
            for a, b in zip(brk[:-1], brk[1:]):
                m = (a + b) / 2
                w = fd * sum(s[2] for s in l["D"] if s[0] <= m <= s[1]) + fl * sum(s[2] for s in l["L"] if s[0] <= m <= s[1])
                if b - a > 1e-6: segs.append((a, b, w))
            arrows(ax, l, segs, col, 0.0011, zz, step=0.4)
            pm = {}
            for (xp, P, src) in l["PD"]:
                PL = [p[1] for p in l["PL"] if p[2] == src][0]; pm[round(xp, 3)] = pm.get(round(xp, 3), 0) + fd * P + fl * PL
            for xp, Pt in pm.items():
                x, y = FG.line_xy(l, xp)
                ax.quiver(x, y, zz + 1.6, 0, 0, -1.6, color=RED, lw=1.5, arrow_length_ratio=0.12)
                ax.text(x, y, zz + 1.75, "P = %s kg" % "{:,.0f}".format(Pt), color=INK, fontsize=6.3, ha="center", bbox=BOX)
    fig.legend([Line2D([0], [0], color=ORANGE, lw=2.5), Line2D([0], [0], color=VIOLET, lw=2.5), Line2D([0], [0], color=RED, lw=2.5)],
               ["Service DL+LL (kg/m)", "Factored " + FCT2 + " (kg/m)", "Point load from secondary beam"], loc="lower center", ncol=3, fontsize=8)
    fig.subplots_adjust(left=-0.02, right=1.02, top=1.02, bottom=0.03, hspace=-0.08)
    FG.save(fig, "fig5_combo.png")

def fig6():
    fig = plt.figure(figsize=(11, 7.5)); ax = fig.add_subplot(111, projection="3d")
    base3d(ax, title="Fig.6  Column / pedestal loads  —  Pu (t) and Mc (t-m), " + FCT2 + "", cols=False); base3d(ax, roof=True, cols=False)
    Pm = max(c["Pu_p"] for c in COLUMNS)
    cmap = matplotlib.colormaps["Blues"]
    for c in COLUMNS:
        x, y = c["x"], c["y"]; z0 = GEO["ftg_base"] + GEO["ftg_t"]; r = max(c["ratio_c"], c["ratio_p"])
        ax.plot([x, x], [y, y], [z0, ZF if not c["upper"] else ZR], color=cmap(0.35 + 0.6 * c["Pu_p"] / Pm), lw=2.0 + 7 * c["Pu_p"] / Pm, solid_capstyle="butt")
        ax.text(x + 0.15, y, ZR + 0.35, "%s\nPu %.1f t\nMc %.2f t-m\nratio %.2f" % (c["id"], c["Pu_p"] / 1000, max(c["sl_c"]["Mc"], c["sl_p"]["Mc"]) / 1000, r),
                fontsize=6, color=INK, bbox=BOX, zorder=10)
    fig.subplots_adjust(left=-0.02, right=1.02, top=1.04, bottom=0.0)
    fig.text(0.04, 0.10, "Column line width and shade ∝ factored axial load at pedestal (max %.1f t at %s).  ratio = Mc / φMn ≤ 1.00" % (Pm / 1000, max(COLUMNS, key=lambda c: c["Pu_p"])["id"]), fontsize=7.5, color=INK2)
    FG.save(fig, "fig6_column.png")

def fig7():
    fig = plt.figure(figsize=(11, 14))
    for k, (ttl, key) in enumerate([("Fig.7a  Bending moment envelope Mu (kg-m)  —  ground beams +0.45 and RC roof beams +3.45", "M"),
                                    ("Fig.7b  Shear force envelope Vu (kg)  —  " + FCT + "", "V")]):
        ax = fig.add_subplot(2, 1, k + 1, projection="3d")
        base3d(ax, title=ttl); base3d(ax, roof=True, cols=False)
        for l in LINES:
            r = RES[l["id"]]; xs = r["x"]; zz = ZR if l["level"] == Rf else (l["z"] if l["level"] == MID else ZF)
            vals = [(-r["Mu_max"], BLUE), (-r["Mu_min"], RED)] if key == "M" else [(r["Vu_max_V_r"], AQUA), (r["Vu_min_V_r"], VIOLET)]
            sc = 1 / 4000 if key == "M" else 1 / 7000
            for v, col in vals:
                X_, Y_ = FG.line_xy(l, xs); X_ = np.broadcast_to(X_, xs.shape); Y_ = np.broadcast_to(Y_, xs.shape)
                verts = [list(zip(X_, Y_, zz + v * sc)) + list(zip(X_[::-1], Y_[::-1], np.full(len(xs), zz)))]
                ax.add_collection3d(FG.Poly3DCollection(verts, facecolor=col, alpha=0.18, edgecolor="none"))
                ax.plot(X_, Y_, zz + v * sc, color=col, lw=1.0)
            arr = (r["Mu_max"], r["Mu_min"]) if key == "M" else (r["Vu_max_V_r"], r["Vu_min_V_r"])
            for a_, col in zip(arr, (BLUE, RED) if key == "M" else (AQUA, VIOLET)):
                i = int(np.argmax(abs(a_)))
                if abs(a_[i]) > 300:
                    X_, Y_ = FG.line_xy(l, xs[i]); zt = zz - a_[i] * sc if key == "M" else zz + a_[i] * sc
                    ax.text(X_, Y_, zt + (0.12 if zt >= zz else -0.18), "{:,.0f}".format(a_[i]), fontsize=6, color=INK, ha="center", bbox=BOX, zorder=10)
        h = [Line2D([0], [0], color=BLUE if key == "M" else AQUA, lw=2.5), Line2D([0], [0], color=RED if key == "M" else VIOLET, lw=2.5)]
        ax.legend(h, ["Mu max (sagging, drawn down)", "Mu min (hogging, drawn up)"] if key == "M" else ["Vu max", "Vu min"], loc="lower left", fontsize=7.5, bbox_to_anchor=(0.03, 0.08))
    fig.subplots_adjust(left=-0.02, right=1.02, top=1.02, bottom=0.0, hspace=-0.08)
    FG.save(fig, "fig7_bmd_sfd.png")

# ---------------------------------------------------------------- 2D beam line diagrams
def support(ax, x, y=0, s=1.0):
    ax.add_patch(Polygon([[x, y], [x - 0.09 * s, y - 0.16 * s * ax._yspan], [x + 0.09 * s, y - 0.16 * s * ax._yspan]], closed=True, fc="#4a4a4a", ec="none", clip_on=False, zorder=5))

def beam_line_plot(lid, fname, hl=None):
    l = LN[lid]; r = RES[lid]; xs = r["x"]
    fig, axs = plt.subplots(4, 1, figsize=(8.2, 8.8), sharex=True, gridspec_kw=dict(height_ratios=[1.0, 1.0, 1.35, 1.15], hspace=0.42))
    brk = sorted(set([l["a"], l["b"]] + [s[0] for s in l["D"] + l["L"]] + [s[1] for s in l["D"] + l["L"]]))
    for ax, (fd, fl, ttl, col) in zip(axs[:2], [(1, 1, "Service load  DL + LL", ORANGE), (KD, KL, "Factored load  " + FCT, VIOLET)]):
        wmax = 0; pm = {}
        for a, b in zip(brk[:-1], brk[1:]):
            m = (a + b) / 2
            w = fd * sum(s[2] for s in l["D"] if s[0] <= m <= s[1]) + fl * sum(s[2] for s in l["L"] if s[0] <= m <= s[1]); wmax = max(wmax, w)
            ax.fill_between([a, b], 0, w, color=col, alpha=0.22, lw=0, step=None); ax.plot([a, b], [w, w], color=col, lw=1.6)
            if b - a > 0.3: ax.text(m, w, "{:,.0f}".format(w), ha="center", va="bottom", fontsize=7, color=INK)
        for (xp, P, src) in l["PD"]:
            PL = [p[1] for p in l["PL"] if p[2] == src][0]; pm[round(xp, 3)] = pm.get(round(xp, 3), 0) + fd * P + fl * PL
        ax.set_ylim(0, wmax * 1.45 if wmax else 1); ax._yspan = ax.get_ylim()[1]
        for xp, Pt in pm.items():
            ax.annotate("", xy=(xp, 0), xytext=(xp, wmax * 1.32), arrowprops=dict(arrowstyle="-|>", color=RED, lw=1.6, mutation_scale=10))
            ax.text(xp, wmax * 1.34, "P = {:,.0f} kg".format(Pt), color=RED, fontsize=7, ha="center", va="bottom", weight="bold")
        ax.axhline(0, color="#2b2b2b", lw=2.2)
        for (sid, x) in l["sups"]: support(ax, x); ax.text(x, -0.30 * ax._yspan, sid, ha="center", fontsize=7, color=INK2)
        ax.set_title(ttl + "   (kg/m, kg)", color=INK); ax.set_ylabel("w (kg/m)"); ax.grid(axis="x", visible=False)
    ax = axs[2]
    ax.fill_between(xs, 0, r["Mu_max"], where=r["Mu_max"] > 0, color=BLUE, alpha=0.18, lw=0)
    ax.fill_between(xs, 0, r["Mu_min"], where=r["Mu_min"] < 0, color=RED, alpha=0.16, lw=0)
    ax.plot(xs, r["Mu_max"], color=BLUE, lw=1.6, label="Mu max (pattern LL)"); ax.plot(xs, r["Mu_min"], color=RED, lw=1.6, label="Mu min")
    ax.plot(xs, r["Ms"], color="#8a8a8a", lw=1.0, ls=(0, (4, 3)), label="Service DL+LL")
    ax.axhline(0, color="#2b2b2b", lw=0.9); ax.invert_yaxis()
    for arr, col in ((r["Mu_max"], BLUE), (r["Mu_min"], RED)):
        i = int(np.argmax(abs(arr)))
        if abs(arr[i]) > 1: ax.annotate("{:,.0f}".format(arr[i]), (xs[i], arr[i]), xytext=(0, 9 if arr[i] < 0 else -12), textcoords="offset points", ha="center", fontsize=7.5, color=col, weight="bold")
    ax.set_title("Bending moment Mu (kg-m)", color=INK); ax.set_ylabel("Mu (kg-m)")
    ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=3, borderaxespad=0.2)
    lo, hi = min(r["Mu_min"].min(), 0), max(r["Mu_max"].max(), 0); pad = 0.22 * (hi - lo + 1); ax.set_ylim(hi + pad, lo - pad)
    ax = axs[3]
    ax.fill_between(xs, r["Vu_min_V_r"], r["Vu_max_V_r"], color=AQUA, alpha=0.14, lw=0, step="post")
    ax.step(xs, r["Vu_max_V_r"], where="post", color=AQUA, lw=1.5, label="Vu max"); ax.step(xs, r["Vu_min_V_r"], where="post", color=VIOLET, lw=1.5, label="Vu min")
    ax.axhline(0, color="#2b2b2b", lw=0.9)
    for arr, col in ((r["Vu_max_V_r"], AQUA), (r["Vu_min_V_r"], VIOLET)):
        i = int(np.argmax(abs(arr))); ax.annotate("{:,.0f}".format(arr[i]), (xs[i], arr[i]), xytext=(4, 4 if arr[i] > 0 else -11), textcoords="offset points", fontsize=7.5, color=col, weight="bold")
    ax.set_title("Shear force Vu (kg)", color=INK); ax.set_ylabel("Vu (kg)"); ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=2, borderaxespad=0.2)
    lo, hi = min(r["Vu_min_V_r"].min(), 0), max(r["Vu_max_V_r"].max(), 0); pad = 0.2 * (hi - lo + 1); ax.set_ylim(lo - pad, hi + pad)
    ax.set_xlabel("Distance along beam line %s (m)   —   shaded band = governing span" % lid)
    for a_ in axs:
        if hl: a_.axvspan(hl[0], hl[1], color=YELLOW, alpha=0.08, lw=0)
        for (sid, x) in l["sups"]: a_.axvline(x, color="#cfcfcf", lw=0.6, zorder=0)
    fig.subplots_adjust(left=0.1, right=0.98, top=0.96, bottom=0.07)
    FG.save(fig, fname)

# ---------------------------------------------------------------- cross sections
def draw_section(ax, b, h, top, bot, s_cm, top2=(0, 12), bot2=(0, 12), title="", dims=True):
    c = MAT["cover"]; ds = 0.6
    ax.add_patch(Rectangle((0, 0), b, h, fc=CONC, ec="#7a7a7a", lw=1.2, zorder=1))
    ax.add_patch(Rectangle((0, 0), b, h, fc="none", ec="#7a7a7a", lw=1.2, zorder=2))
    ax.add_patch(FancyBboxPatch((c + ds / 2, c + ds / 2), b - 2 * c - ds, h - 2 * c - ds, boxstyle="round,pad=0,rounding_size=1.2", fc="none", ec=STIR, lw=1.8, zorder=3))
    hx, hy = b - c - ds / 2, h - c - ds / 2   # 135-degree hooks
    ax.plot([hx - 1.2, hx - 3.2], [hy, hy - 2.0], color=STIR, lw=1.8, zorder=3); ax.plot([hx, hx - 2.0], [hy - 1.2, hy - 3.2], color=STIR, lw=1.8, zorder=3)
    def row(n, db, y, col=STEEL_C, xs=None):
        r_ = db / 20.0; off = c + ds + r_
        xs = xs if xs is not None else (np.linspace(off, b - off, n) if n > 1 else [b / 2])
        for x in xs: ax.add_patch(Circle((x, y), r_, fc=col, ec="#4a0d0d", lw=0.6, zorder=4))
        return list(xs)
    yt = h - c - ds - top[1] / 20.0; yb = c + ds + bot[1] / 20.0
    def lay(l1, l2, yfun, y2):        # split rule: odd extra -> 1 bar centred in the main row, the rest (even) in layer 2
        r1, r2 = split2(l2)
        if r1:
            n = l1[0] + 1; dm = max(l1[1], l2[1]); off = c + ds + dm / 20.0; X = np.linspace(off, b - off, n); mid = (n - 1) / 2.0
            ci = sorted(range(1, n - 1), key=lambda i: (abs(i - mid), i))[0] if n > 2 else n - 1
            for i, x in enumerate(X): row(1, l2[1] if i == ci else l1[1], yfun(l2[1] if i == ci else l1[1]), "#1f1f1f" if i == ci else STEEL_C, [x])
        else: row(l1[0], l1[1], yfun(l1[1]))
        if r2: row(r2, l2[1], y2, "#1f1f1f")
    lay(top, top2, lambda d: h - c - ds - d / 20.0, yt - top[1] / 20.0 - max(2.5, top[1] / 10, top2[1] / 10) - top2[1] / 20.0)
    lay(bot, bot2, lambda d: c + ds + d / 20.0, yb + bot[1] / 20.0 + max(2.5, bot[1] / 10, bot2[1] / 10) + bot2[1] / 20.0)
    tt = "%d-DB%d" % tuple(top) + (" + %d-DB%d" % tuple(top2) if top2[0] else ""); bt = "%d-DB%d" % tuple(bot) + (" + %d-DB%d" % tuple(bot2) if bot2[0] else "")
    ax.text(b / 2, h + 2.6, tt, ha="center", fontsize=8, color=STEEL_C, weight="bold")
    ax.text(b / 2, -3.6, bt, ha="center", fontsize=8, color=STEEL_C, weight="bold")
    ax.text(b + 2.0, h * 0.5, "RB6\n@%.3f" % (s_cm / 100.0), fontsize=7.5, color=STIR, va="center")
    if dims:
        ax.annotate("", (0, -7.5), (b, -7.5), arrowprops=dict(arrowstyle="<->", color=INK2, lw=0.7)); ax.text(b / 2, -9.8, "%d" % b, ha="center", fontsize=7, color=INK2)
        ax.annotate("", (-3.5, 0), (-3.5, h), arrowprops=dict(arrowstyle="<->", color=INK2, lw=0.7)); ax.text(-5.0, h / 2, "%d" % h, ha="right", va="center", fontsize=7, color=INK2, rotation=90)
    ax.set_xlim(-9, b + 11); ax.set_ylim(-12, h + 6); ax.set_aspect("equal"); ax.axis("off")
    if title: ax.set_title(title, fontsize=8.5, loc="center", color=INK)

def group_figs():
    for g, gi in GROUP_INFO.items():
        gov = gi["gov"]
        beam_line_plot(gov["line"], "beam_%s_diag.png" % g, hl=(gov["x1"], gov["x2"]))
        cont = gov["cont"]
        secs = [("Section (single span)", gi["top"], gi["bot"])] if not (cont[0] or cont[1]) else \
               [("End support", gi["top"], gi["bot"]), ("Mid-span", (2, 12), gi["bot"]), ("Continuous support", gi["top"], gi["bot"])]
        fig, axs = plt.subplots(1, len(secs), figsize=(2.7 * len(secs), 3.1)); axs = np.atleast_1d(axs)
        for ax, (t, top, bot) in zip(axs, secs): draw_section(ax, int(gi["b"]), int(gi["h"]), top, bot, gi["s"], title=t)
        fig.suptitle("Beam %s   %d × %d cm   (units: cm)" % (g, gi["b"], gi["h"]), fontsize=9, weight="bold", x=0.02, ha="left")
        fig.tight_layout(); FG.save(fig, "beam_%s_sec.png" % g)

def mod_figs():
    for s in BEAM_SPANS:
        if not s.get("mod"): continue
        fig, axs = plt.subplots(1, 2, figsize=(5.8, 3.2))
        draw_section(axs[0], int(s["b"]), int(s["h"]), s["top"], s["bot"], s["stir"]["s"], top2=s["top2"], title="End support (top layer 2, L/%d)" % s.get("cut", 4))
        draw_section(axs[1], int(s["b"]), int(s["h"]), s["top"], s["bot"], s["stir"].get("s2") or s["stir"]["s"], bot2=s["bot2"], title="Mid-span (bottom layer 2, 3L/4)")
        fig.suptitle("%s  span %s-%d  (edited)  —  black = layer-2 bars" % (s["orig"], s["line"], s["span_no"]), fontsize=9, weight="bold", x=0.02, ha="left")
        fig.tight_layout(); FG.save(fig, "mod_%s-%d.png" % (s["line"], s["span_no"]))

# ---------------------------------------------------------------- columns P-M
def pm_points(b, h, n, db, td=0.6, cover=2.5):
    """uniaxial interaction about depth h (same layers / φ rule as engine.col_section_capacity): nominal (Mn, Pn) and design (φMn, φPn), both capped at 0.80·P0 ;
    returns arrays over c plus the labelled points (pure compression … balanced … pure bending)"""
    As_t = n * BAR_A[db]; dp = cover + td + db / 20.0
    layers = [(dp, As_t / 2), (h - dp, As_t / 2)]
    if n >= 12: layers = [(dp, As_t * 4 / 12), (dp + (h - 2 * dp) / 3, As_t * 2 / 12), (dp + 2 * (h - 2 * dp) / 3, As_t * 2 / 12), (h - dp, As_t * 4 / 12)]
    elif n >= 8: layers = [(dp, As_t * 3 / 8), (h / 2, As_t * 2 / 8), (h - dp, As_t * 3 / 8)]
    Ag = b * h; P0 = 0.85 * fc * (Ag - As_t) + fy * As_t; Pcap = 0.80 * P0; dt = h - dp; ety = fy / MAT["Es"]
    def at(c):
        a = min(b1 * c, h); Cc = 0.85 * fc * a * b; Fs = Ms = 0.0
        for yy, As in layers:
            fs = max(-fy, min(fy, 0.003 * (c - yy) / c * MAT["Es"]))
            if yy < a and fs > 0: fs -= 0.85 * fc
            Fs += fs * As; Ms += fs * As * (h / 2 - yy)
        Pn = Cc + Fs; Mn = Cc * (h / 2 - a / 2) + Ms; et = 0.003 * (dt - c) / c
        if CODE["phi_strain"]: phi = min(0.90, max(PHI_C, PHI_C + (0.90 - PHI_C) * (et - ety) / 0.003))
        elif Pn >= 0.1 * fc * Ag: phi = PHI_C
        else: phi = 0.9 - (0.9 - PHI_C) * max(Pn, 0) / (0.1 * fc * Ag)
        return Pn, Mn, phi
    # P = 0 (pure bending): c by bisection
    lo, hi = 0.05, h
    for _ in range(60):
        mid = (lo + hi) / 2
        if at(mid)[0] > 0: hi = mid
        else: lo = mid
    c0 = (lo + hi) / 2
    cs = np.concatenate([np.geomspace(c0, 3 * h, 220), [1e6]])
    rows = [at(c) for c in cs]
    Pn = np.array([min(r[0], Pcap) for r in rows]); Mn = np.array([r[1] for r in rows]); ph = np.array([r[2] for r in rows])
    Pd = np.array([min(r[0] * r[2], PHI_C * Pcap) for r in rows]); Md = Mn * ph
    cb = 0.003 / (0.003 + ety) * dt          # balanced
    lab_c = [1.25 * dt, dt, 0.85 * dt, 0.72 * dt, cb, 0.45 * dt, 0.32 * dt, c0]
    lab = []
    for c in lab_c:
        r = at(c); lab.append((r[1] / 1e5, min(r[0], Pcap) / 1e3, r[1] * r[2] / 1e5, min(r[0] * r[2], PHI_C * Pcap) / 1e3, abs(c - cb) < 1e-9))
    # the corner where the 0.80·P0 cap meets the curve (nominal and design)
    def corner(Pc, P_arr, M_arr):
        k = int(np.argmax(P_arr < Pc - 1e-6)); return float(np.interp(Pc, [P_arr[k], P_arr[k - 1] if k > 0 else P_arr[k]], [M_arr[k], M_arr[k - 1] if k > 0 else M_arr[k]]))
    raw = np.array([r[0] for r in rows]); rawd = np.array([r[0] * r[2] for r in rows])
    Mn_c = corner(Pcap, raw[::-1], Mn[::-1]); Md_c = corner(PHI_C * Pcap, rawd[::-1], Md[::-1])
    return dict(Mn=Mn / 1e5, Pn=Pn / 1e3, Md=Md / 1e5, Pd=Pd / 1e3, lab=lab, Pcap=Pcap / 1e3, Pdcap=PHI_C * Pcap / 1e3, Mn_c=Mn_c / 1e5, Md_c=Md_c / 1e5, cb=cb, dt=dt)

def col_figs():
    NOM, DES, BAL, LOADC = "#f47230", "#2e9e44", "#f2c200", "#b0222c"
    for c in COLUMNS:
        s_ = c["sec"]; bb_, hh_ = max(s_["b"], s_["h"]), min(s_["b"], s_["h"])
        pm = pm_points(bb_, hh_, s_["n"], s_["db"], td=c["tie"][0] / 10.0)
        fig, axs = plt.subplots(1, 2, figsize=(8.8, 4.3), gridspec_kw=dict(width_ratios=[1.85, 1]))
        ax = axs[0]; ax.set_facecolor("#eaf3fb")
        ax.grid(True, color="white", lw=1.0); ax.set_axisbelow(True)
        # nominal and design curves, first quadrant, 0.80·P0 caps drawn as the flat tops
        ax.plot(np.r_[0, pm["Mn_c"], pm["Mn"][::-1][pm["Pn"][::-1] < pm["Pcap"] - 1e-6]], np.r_[pm["Pcap"], pm["Pcap"], pm["Pn"][::-1][pm["Pn"][::-1] < pm["Pcap"] - 1e-6]], color=NOM, lw=1.6, label="(Mn , Pn)")
        ax.plot(np.r_[0, pm["Md_c"], pm["Md"][::-1][pm["Pd"][::-1] < pm["Pdcap"] - 1e-6]], np.r_[pm["Pdcap"], pm["Pdcap"], pm["Pd"][::-1][pm["Pd"][::-1] < pm["Pdcap"] - 1e-6]], color=DES, lw=1.6, label="(φMn , φPn)")
        xmax = max(pm["Mn"].max(), 1e-3) * 1.12; ymax = pm["Pcap"] * 1.22
        ps_ = c["psec"]; pdiff_ = bool(c.get("ped_edited")) and not c.get("planted")
        if pdiff_:    # pedestal of its own section: its design curve (dashed) — the ■ point is checked against this curve
            slp_ = c["sl_p"]; mx_, my_ = slp_.get("Mcx", slp_["Mc"]), slp_.get("Mcy", 0.0)
            if abs(mx_) + abs(my_) < 1e-6: mx_ = 1.0
            pts_ = []; pmx_ = col_biax(ps_["b"], ps_["h"], ps_["n"], ps_["db"], c["ptie"][0], 1.0, mx_, my_).get("pmax") or c["pcurve"]["phiPnmax"]
            for f_ in np.linspace(0.0, 0.999, 22):     # design curve of the pedestal section along the demand's own moment direction (same check as the ■ ratio)
                try:
                    q_ = col_biax(ps_["b"], ps_["h"], ps_["n"], ps_["db"], c["ptie"][0], f_ * pmx_, mx_, my_)
                    if q_["cap"] > 0: pts_.append((q_["cap"] / 1e3, f_ * pmx_ / 1e3))
                except Exception: pass
            if pts_:
                pts_ = [(0.0, pts_[-1][1])] + pts_[::-1]
                ax.plot([x_ for x_, _ in pts_], [y_ for _, y_ in pts_], color="#6a3fb5", lw=1.5, ls=(0, (5, 3)),
                        label="ตอม่อ %d×%d %d-DB%d (φ ตามทิศโมเมนต์)" % (ps_["b"], ps_["h"], ps_["n"], ps_["db"]))
                xmax = max(xmax, max(x_ for x_, _ in pts_) * 1.12); ymax = max(ymax, max(y_ for _, y_ in pts_) * 1.22)
        lab_ = [l for l in pm["lab"] if l[1] < pm["Pcap"] - 1e-6] + [(pm["Mn_c"], pm["Pcap"], pm["Md_c"], pm["Pdcap"], False)]
        placed = []
        def free(x_, y_):                         # skip a label that would sit on another (axes-fraction distance)
            ok_ = all(abs(x_ - a_) / xmax > 0.09 or abs(y_ - b_) / ymax > 0.05 for a_, b_ in placed)
            if ok_: placed.append((x_, y_))
            return ok_
        for k, (mn, pn, md, pd, isb) in enumerate(lab_):
            if pn < -1e-6 or pd < -1e-6: continue
            ax.plot(mn, pn, "o", color=NOM, ms=4.2, mec="white", mew=0.6, zorder=4); ax.plot(md, pd, "^", color=DES, ms=4.6, mec="white", mew=0.6, zorder=4)
            dx = xmax * 0.012
            if free(mn, pn): ax.text(mn + dx, pn + ymax * 0.012, "%.2f, %.1f" % (mn, max(pn, 0.0)), fontsize=6.2, color="#8a3a12", va="bottom")
            if free(md, pd - ymax * 0.03): ax.text(md + dx, pd - ymax * 0.03, "%.2f, %.1f" % (md, max(pd, 0.0)), fontsize=6.2, color="#1d6b2d", va="top")
        ax.text(0.0 + xmax * 0.01, pm["Pcap"] + ymax * 0.012, "0, %.1f" % pm["Pcap"], fontsize=6.2, color="#8a3a12", va="bottom")
        ax.text(0.0 + xmax * 0.01, pm["Pdcap"] + ymax * 0.012, "0, %.1f" % pm["Pdcap"], fontsize=6.2, color="#1d6b2d", va="bottom")
        # balanced point + eb line, control zones
        bal = next(l for l in pm["lab"] if l[4])
        ax.plot([0, bal[0] * 1.0], [0, bal[1]], color=BAL, lw=1.6, zorder=3); ax.plot(bal[0], bal[1], "o", color=BAL, ms=8, mec="#8a6d00", zorder=5)
        ax.text(bal[0] * 0.80, bal[1] * 0.80 + ymax * 0.035, "eb", fontsize=9, color="#6b5600", weight="bold")
        zone_lbl = (bal, )
        # demand: column and pedestal (Mc, Pu) ; ratio = exact biaxial check
        dem = []
        for (Pu, Mc, ratio, mk, nm) in [(c["Pu_c"], c["sl_c"]["Mc"], c["ratio_c"], "o", "เสา"), (c["Pu_p"], c["sl_p"]["Mc"], c["ratio_p"], "s", "ตอม่อ")]:
            if nm == "เสา" and not c["upper"]: continue
            sl_ = c["sl_c"] if nm == "เสา" else c["sl_p"]; sec_ = s_ if nm == "เสา" else c["psec"]
            try:      # capacity on the same ray in the demand's own moment direction (exact biaxial) → hollow marker ; ratio = |demand| / |capacity|
                q_ = col_biax(sec_["b"], sec_["h"], sec_["n"], sec_["db"], (c["tie"] if nm == "เสา" else c["ptie"])[0], Pu, sl_.get("Mcx", Mc), sl_.get("Mcy", 0.0))
                if q_["cap"] > 0:
                    ax.plot([0, q_["cap"] / 1e3], [0, q_["Pcap"] / 1e3], color=LOADC, lw=0.7, ls=(0, (2, 2)), zorder=5)
                    ax.plot(q_["cap"] / 1e3, q_["Pcap"] / 1e3, mk, mfc="none", mec=LOADC, ms=8, mew=1.3, zorder=6)
            except Exception: pass
            ax.plot(Mc / 1e3, Pu / 1e3, mk, color=LOADC, ms=7.5, mec="white", mew=1.0, zorder=6)
            dem.append(("●" if mk == "o" else "■") + " %s : Mu %.2f t-m , Pu %.1f t  →  อัตราส่วน %.2f" % (nm, Mc / 1e3, Pu / 1e3, ratio))
        ax.set_xlim(0, xmax); ax.set_ylim(min(0, -ymax * 0.03), ymax)
        # zone labels along the eb line (rotated to the line as drawn), compression above / tension below
        fig.canvas.draw(); p0 = ax.transData.transform((0, 0)); p1 = ax.transData.transform((bal[0], bal[1]))
        ang = np.degrees(np.arctan2(p1[1] - p0[1], p1[0] - p0[0]))
        ax.text(bal[0] * 0.24, bal[1] * 0.24, "Compression Control", rotation=ang, rotation_mode="anchor", fontsize=7.5, color=INK2, va="bottom", ha="left",
                transform=ax.transData + matplotlib.transforms.ScaledTranslation(-4 / 72, 4 / 72, fig.dpi_scale_trans))
        ax.text(bal[0] * 0.30, bal[1] * 0.30, "Tension Control", rotation=ang, rotation_mode="anchor", fontsize=7.5, color=INK2, va="top", ha="left",
                transform=ax.transData + matplotlib.transforms.ScaledTranslation(4 / 72, -4 / 72, fig.dpi_scale_trans))
        ax.set_xlabel("Moment, M (t-m)"); ax.set_ylabel("Axial load, P (tons)")
        dem_txt = "     ".join(dem) + "\nอัตราส่วน = แรง / กำลัง บนแนวเดียวกัน (○ / □) ตรวจแบบสองแกนตามทิศโมเมนต์จริง"
        ax.plot([], [], "o", mfc="none", mec=LOADC, label="กำลังตามทิศโมเมนต์จริง (สองแกน)"); ax.plot([], [], "o", color=LOADC, label="แรงที่ตรวจ (Mc, Pu)")
        ax.legend(loc="upper right", fontsize=7, frameon=True)
        ax.set_title("Interaction Diagram  %s  %d×%d cm  %d-DB%d" % (c["id"], s_["b"], s_["h"], s_["n"], s_["db"]), color=INK, fontsize=9.5, weight="bold")
        # section with the real bar layout used by the biaxial check (engine.col_bars)
        ax = axs[1]; cv = MAT["cover"]
        def _sec(sx, sec_, tie_, tstr, lab, col_lab, tp="S"):
            b, h = sec_["b"], sec_["h"]; td_ = tie_[0] / 10.0
            ax.add_patch(Rectangle((sx, 0), b, h, fc=CONC, ec="#5a5a5a", lw=1.3))
            ax.add_patch(FancyBboxPatch((sx + cv + td_ / 2, cv + td_ / 2), b - 2 * cv - td_, h - 2 * cv - td_, boxstyle="round,pad=0,rounding_size=1.0", fc="none", ec=STIR, lw=1.8))
            BR_ = col_bars(b, h, sec_["n"], sec_["db"], td_, cv)
            for (x_, y_) in BR_: ax.add_patch(Circle((sx + b / 2 + x_, h / 2 + y_), sec_["db"] / 20, fc=STEEL_C, ec="#4a0d0d", lw=0.6))
            XS_ = sorted(set(round(p[0], 3) for p in BR_)); YS_ = sorted(set(round(p[1], 3) for p in BR_)); e0 = cv + td_ / 2
            tp = TIE_ALIAS.get(tp, tp); xm_, ym_ = XS_[1:-1], YS_[1:-1]; r_ = sec_["db"] / 20 + td_ / 2
            vline = lambda x_: ax.plot([sx + b / 2 + x_] * 2, [e0, h - e0], color=STIR, lw=1.4); hline = lambda y_: ax.plot([sx + e0, sx + b - e0], [h / 2 + y_] * 2, color=STIR, lw=1.4)
            if tp == "X":                                  # crossties at every middle bar
                for x_ in xm_: vline(x_)
                for y_ in ym_: hline(y_)
            elif tp == "D":                                # diamond
                ax.plot([sx + b / 2, sx + b - e0, sx + b / 2, sx + e0, sx + b / 2], [e0, h / 2, h - e0, h / 2, e0], color=STIR, lw=1.4)
            elif tp == "H":                                # inner hoop round the middle bars of each face pair (crosstie where there is one)
                if len(xm_) >= 2: ax.add_patch(Rectangle((sx + b / 2 + xm_[0] - r_, e0 + td_), xm_[-1] - xm_[0] + 2 * r_, h - 2 * e0 - 2 * td_, fc="none", ec=STIR, lw=1.4))
                elif xm_: vline(xm_[0])
                if len(ym_) >= 2: ax.add_patch(Rectangle((sx + e0 + td_, h / 2 + ym_[0] - r_), b - 2 * e0 - 2 * td_, ym_[-1] - ym_[0] + 2 * r_, fc="none", ec=STIR, lw=1.4))
                elif ym_: hline(ym_[0])
            ax.annotate("", (sx, -3), (sx + b, -3), arrowprops=dict(arrowstyle="<->", color=INK2, lw=0.7)); ax.text(sx + b / 2, -6.0, "b = %d cm" % b, ha="center", fontsize=7, color=INK2)
            ax.annotate("", (sx - 3, 0), (sx - 3, h), arrowprops=dict(arrowstyle="<->", color=INK2, lw=0.7)); ax.text(sx - 5.2, h / 2, "h = %d cm" % h, ha="center", va="center", rotation=90, fontsize=7, color=INK2)
            ax.text(sx + b / 2, h + 2.0, lab, ha="center", fontsize=7.5, color=col_lab, weight="bold")
            ax.text(sx + b / 2, -10.0, "%d-DB%d  %s" % (sec_["n"], sec_["db"], tstr), ha="center", fontsize=7.5, color=STEEL_C, weight="bold")
            ax.text(sx + b / 2, -13.5, "ρg = %.2f%%" % (100 * sec_["n"] * BAR_A[sec_["db"]] / (b * h)), ha="center", fontsize=7, color=INK2)
            return b, h
        bc, hc = _sec(0, s_, c["tie"], c["tie_str"], "เสา %s (Type %s)" % (c["id"], c["type"]), INK, c.get("tp", "S"))
        W_ = bc; H_ = hc
        if pdiff_:
            bp, hp = _sec(bc + 16, ps_, c["ptie"], c["ptie_str"], "ตอม่อ (Type %s)" % c["ptype"], "#6a3fb5", c.get("ptp", "S")); W_ = bc + 16 + bp; H_ = max(hc, hp)
        ax.text(W_ / 2, -17.0, "cover %.1f cm" % cv, ha="center", fontsize=7, color=INK2)
        ax.set_xlim(-9, W_ + 4); ax.set_ylim(-19, H_ + 5); ax.set_aspect("equal"); ax.axis("off")
        ax.set_title("Section Diagram  %s%s" % (c["id"], " : เสา + ตอม่อ" if pdiff_ else " (type %s)" % c["type"]), color=INK, fontsize=9.5, weight="bold")
        fig.tight_layout(rect=[0, 0.075, 1, 1]); fig.text(0.015, 0.012, dem_txt, ha="left", va="bottom", fontsize=7, color=LOADC)
        FG.save(fig, "col_%s.png" % c["id"])

# ---------------------------------------------------------------- footings
def footing_figs():
    """footing detail (Rev.1 Thai pile-cap practice), every bar set in its own colour (legend under the drawing):
    PLAN: mat / loops, piles, pedestal, rings, chain dimensions ; SECTION X–X: mat with legs bent up to H − 15 cm, or single-pile closed loops (#) / basket,
    DB12 rings (top for pile groups, bottom round the head for a single pile), dowels hooked above the pile head, pedestal ties carried into the cap, lean / sand, piles and labels"""
    RC = dict(x="#d62728", y="#1f77b4", loop="#7b2cbf", basket="#3949ab", ring="#2ca02c", dowel="#c2185b", tie="#ff7f0e", top="#17becf")
    def m2(v): v = round(abs(v), 3); return "%.2f" % v if abs(v * 100 - round(v * 100)) < 1e-6 else "%.3f" % v
    def chain(ax, pts, at, horiz, ext_from, fs=6.6):
        for a, b in zip(pts[:-1], pts[1:]):
            P0, P1 = ((a, at), (b, at)) if horiz else ((at, a), (at, b))
            ax.annotate("", P0, P1, arrowprops=dict(arrowstyle="<|-|>", color=INK2, lw=0.6, mutation_scale=5.5, shrinkA=0, shrinkB=0))
            bb_ = dict(fc="white", ec="none", pad=0.5)
            if horiz: ax.text((a + b) / 2, at + 0.02, m2(b - a), ha="center", va="bottom", fontsize=fs, color=INK2, bbox=bb_, zorder=8)
            else: ax.text(at - 0.02, (a + b) / 2, m2(b - a), ha="right", va="center", rotation=90, fontsize=fs, color=INK2, bbox=bb_, zorder=8)
        for v in pts:
            if horiz: ax.plot([v, v], [ext_from, at + 0.03 * np.sign(at - ext_from)], color=INK2, lw=0.35)
            else: ax.plot([ext_from, at + 0.03 * np.sign(at - ext_from)], [v, v], color=INK2, lw=0.35)
    def bn(d_): return ("RB%d" if d_ == 9 else "DB%d") % d_
    for ft in FTYPES:
        f = [x for x in FOOT if x["type"] == ft][0]; col = [c for c in COLUMNS if c["id"] == f["id"]][0]; bc = col["psec"]["b"] / 100; hc = col["psec"]["h"] / 100
        B, L, t = f["B"], f.get("L", f["B"]), f["t"]; nx, ny, dbf = f["n"], f.get("ny", f["n"]), f.get("db", 12); pile = f.get("kind", "pile") == "pile"
        cf = MAT["cover_ftg"] / 100; bp = f.get("pD", LOAD["pile_b"]); circ_ = f.get("pile", "").startswith("BP"); emb = f.get("emb", 0) / 100 if pile else 0.0
        det_ = f.get("det") or {}; tp_, rg_, bk_, lp_ = det_.get("top"), det_.get("ring"), det_.get("basket"), det_.get("loop")
        hk_ = (det_.get("hook") or 12 * dbf / 10) / 100; ox_, oy_ = f.get("off") or (0.0, 0.0)     # strap (edge) footing: column set back -off from the footing centre
        ol_ = f.get("outline") or [(-B / 2, -L / 2), (B / 2, -L / 2), (B / 2, L / 2), (-B / 2, L / 2)]
        x0_, x1_ = min(p_[0] for p_ in ol_), max(p_[0] for p_ in ol_); y0_, y1_ = min(p_[1] for p_ in ol_), max(p_[1] for p_ in ol_)
        fig, axs = plt.subplots(1, 2, figsize=(9.2, 5.1), gridspec_kw=dict(width_ratios=[1, 1.25]))
        # ================================ PLAN
        ax = axs[0]
        cap_ = Polygon(ol_, closed=True, fc=CONC, ec="#3a3a3a", lw=1.4); ax.add_patch(cap_)
        cX, cY = (RC["loop"], RC["loop"]) if lp_ else (RC["basket"], RC["basket"]) if bk_ else (RC["x"], RC["y"])
        nX_ = bk_["nUx"] if bk_ else nx; nY_ = bk_["nUy"] if bk_ else ny
        tri_ = det_.get("tri")
        if tri_:                                   # 3-pile cap: three families ⟂ the long sides (engine.tri_bars)
            for k_, fam_ in enumerate(tri_["fams"]):
                for (p1_, p2_) in fam_["segs"]: ax.plot([p1_[0], p2_[0]], [p1_[1], p2_[1]], color=("#1f4fd6", "#d62728", "#1a7f37")[k_ % 3], lw=1.0, zorder=3)
        else:
            for yy in np.linspace(y0_ + cf, y1_ - cf, nX_): ln_, = ax.plot([x0_ + cf, x1_ - cf], [yy, yy], color=cX, lw=1.0); ln_.set_clip_path(cap_)
            for xx in np.linspace(x0_ + cf, x1_ - cf, nY_): ln_, = ax.plot([xx, xx], [y0_ + cf, y1_ - cf], color=cY, lw=1.0, ls=(0, (5, 1.5)) if (lp_ or bk_) else "-"); ln_.set_clip_path(cap_)
        if rg_: ax.add_patch(Polygon([(px_ * (1 - 1.2 * cf / max(x1_ - x0_, 0.1) * 2), py_ * (1 - 1.2 * cf / max(y1_ - y0_, 0.1) * 2)) for px_, py_ in ol_], closed=True, fc="none", ec=RC["ring"], lw=1.1, ls=(0, (5, 2)), zorder=6))
        if bk_:
            ax.add_patch(Polygon([((x0_ + x1_) / 2, y0_ + cf), (x1_ - cf, (y0_ + y1_) / 2), ((x0_ + x1_) / 2, y1_ - cf), (x0_ + cf, (y0_ + y1_) / 2)], closed=True, fc="none", ec=RC["ring"], lw=1.0, ls=(0, (4, 2)), zorder=6))
        ax.plot([x0_ - 0.12, x1_ + 0.12], [0, 0], color="#7a7a7a", lw=0.5, ls=(0, (8, 3, 2, 3)), zorder=6); ax.text(x0_ - 0.14, 0, "X", va="center", ha="right", fontsize=7.5, color=INK2)
        ax.plot([0, 0], [y0_ - 0.12, y1_ + 0.12], color="#7a7a7a", lw=0.5, ls=(0, (8, 3, 2, 3)), zorder=6); ax.text(0, y0_ - 0.14, "Y", ha="center", va="top", fontsize=7.5, color=INK2)
        ax.add_patch(Rectangle((-ox_ - bc / 2, -oy_ - hc / 2), bc, hc, fc="#8f8f8f", ec="#3a3a3a", lw=1, zorder=5))
        for px_, py_ in col_bars(col["psec"]["b"], col["psec"]["h"], col["psec"]["n"], col["psec"]["db"], col.get("ptie", (6, 0.15))[0] / 10.0):      # dowels = pedestal bars
            ax.add_patch(Circle((-ox_ + px_ / 100, -oy_ + py_ / 100), 0.012, fc=RC["dowel"], ec="none", zorder=5.5))
        if f.get("strap"):                                        # strap stub + property line on the plan
            S_ = f["strap"]; sg_ = S_["sg"]; hb_ = S_["b"] / 2; ext_ = max(x1_ - x0_, y1_ - y0_) * 0.55; pl_ = -sg_ * S_["cdist"]
            if S_["ax"] == "x":
                xa_ = -ox_; ax.add_patch(Rectangle((min(xa_, xa_ + sg_ * (abs(ox_) + ext_)), -oy_ - hb_), abs(ox_) + ext_, 2 * hb_, fc="#cfcfcb", ec="#555", lw=0.6, ls="--", zorder=3.5, alpha=0.6))
                ax.plot([xa_ + pl_] * 2, [y0_ - 0.15, y1_ + 0.15], color="#c62828", lw=1.0, ls=(0, (8, 2, 1.5, 2)), zorder=7); ax.text(xa_ + pl_, y1_ + 0.17, "แนวเขตที่ดิน", color="#c62828", fontsize=6.5, ha="center", va="bottom")
                ax.text(-ox_ + sg_ * (abs(ox_) + ext_ * 0.8), -oy_ + hb_ + 0.03, "คานเชื่อม SB-%s → %s" % (f["id"], S_["to"]), fontsize=6.3, ha="center", va="bottom", color=INK2)
            else:
                ya_ = -oy_; ax.add_patch(Rectangle((-ox_ - hb_, min(ya_, ya_ + sg_ * (abs(oy_) + ext_))), 2 * hb_, abs(oy_) + ext_, fc="#cfcfcb", ec="#555", lw=0.6, ls="--", zorder=3.5, alpha=0.6))
                ax.plot([x0_ - 0.15, x1_ + 0.15], [ya_ + pl_] * 2, color="#c62828", lw=1.0, ls=(0, (8, 2, 1.5, 2)), zorder=7); ax.text(x1_ + 0.17, ya_ + pl_, "แนวเขตที่ดิน", color="#c62828", fontsize=6.5, ha="left", va="center")
                ax.text(-ox_ + hb_ + 0.03, -oy_ + sg_ * (abs(oy_) + ext_ * 0.8), "SB-%s → %s" % (f["id"], S_["to"]), fontsize=6.3, ha="left", va="center", color=INK2, rotation=90)
        for px, py in f.get("piles", []):
            if circ_: ax.add_patch(Circle((px, py), bp / 2, fc="#9dbfe0", ec="#1b3f66", lw=0.8, ls="--", zorder=4, alpha=0.85))
            else:
                ax.add_patch(Rectangle((px - bp / 2, py - bp / 2), bp, bp, fc="#9dbfe0", ec="#1b3f66", lw=0.8, ls="--", zorder=4, alpha=0.85))
                ax.plot([px - bp * 0.3, px + bp * 0.3], [py + bp * 0.3, py + bp * 0.3], color="#1b3f66", lw=0.9, zorder=4.5); ax.plot([px - bp * 0.3, px + bp * 0.3], [py - bp * 0.3, py - bp * 0.3], color="#1b3f66", lw=0.9, zorder=4.5)
                ax.plot([px, px], [py - bp * 0.3, py + bp * 0.3], color="#1b3f66", lw=0.9, zorder=4.5)          # I-pile symbol
        xa = x1_ + 0.06
        if tri_:
            ax.text((x0_ + x1_) / 2, y1_ + 0.09, "เหล็กเสริม 3 ทาง ทางละ %d-DB%d (แผ่เป็นรูปพัด)" % (tri_["nb"], tri_["db"]), fontsize=7, color=INK2, ha="center", va="bottom", weight="bold")
        else:
          ax.annotate("", (xa, y0_ + cf), (xa, y1_ - cf), arrowprops=dict(arrowstyle="<|-|>", color=cX, lw=0.7, mutation_scale=6, shrinkA=0, shrinkB=0))
          ax.text(xa + 0.03, (y0_ + y1_) / 2, ("%d-DB%d#\n(วงปิด แนว X)" % (nx, dbf)) if lp_ else ("%d-DB%d\n(ตะกร้อ U แนว X)" % (nX_, bk_["db"])) if bk_ else "%d-DB%d @%.3f\n(แนว X)" % (nx, dbf, f["s"] / 100),
                fontsize=7, color=cX, va="center", weight="bold")
          ya = y1_ + 0.06
          ax.annotate("", (x0_ + cf, ya), (x1_ - cf, ya), arrowprops=dict(arrowstyle="<|-|>", color=cY, lw=0.7, mutation_scale=6, shrinkA=0, shrinkB=0))
          ax.text((x0_ + x1_) / 2, ya + 0.03, ("%d-DB%d# (วงปิด แนว Y)" % (ny, dbf)) if lp_ else ("%d-DB%d (ตะกร้อ U แนว Y)" % (nY_, bk_["db"])) if bk_ else "%d-DB%d @%.3f (แนว Y)" % (ny, dbf, f.get("sy", f["s"]) / 100),
                fontsize=7, color=cY, ha="center", va="bottom", weight="bold")
        cx_ = sorted(set([round(x0_, 3), round(x1_, 3), 0.0] + [round(p_[0], 3) for p_ in f.get("piles", [])]))
        cy_ = sorted(set([round(y0_, 3), round(y1_, 3), 0.0] + [round(p_[1], 3) for p_ in f.get("piles", [])]))
        chain(ax, cx_, y0_ - 0.26, True, y0_ - 0.02); chain(ax, [x0_, x1_], y0_ - 0.42, True, y0_ - 0.28)
        chain(ax, cy_, x0_ - 0.12, False, x0_ - 0.02); chain(ax, [y0_, y1_], x0_ - 0.28, False, x0_ - 0.14)
        ax.set_aspect("equal"); ax.axis("off"); ax.set_xlim(x0_ - 0.42, x1_ + 0.95); ax.set_ylim(y0_ - 0.52, y1_ + 0.24)
        ax.set_title("PLAN  %s  (%s × %s m, %s)" % (ft, m2(x1_ - x0_), m2(y1_ - y0_), ("%d pile%s" % (f["npile"], "s" if f["npile"] > 1 else "")) if pile else "spread footing"), color=INK, fontsize=9.5)
        # ================================ SECTION X–X
        ax = axs[1]
        dep = 0.70 if pile else 0.15; hp_ = 0.70
        ax.add_patch(Rectangle((-0.3, -dep), B + 0.38, t + dep + hp_ - 0.08, fc="#faf7f0", ec="#e3dccb", lw=0, hatch="////", zorder=0))
        ax.add_patch(Rectangle((0, -0.10), B, 0.05, fc="#f7e7c4", ec="#9a8a6a", lw=0.6, hatch="..", zorder=1))      # sand 5 cm (= QTO)
        ax.add_patch(Rectangle((0, -0.05), B, 0.05, fc="#d9d9d9", ec="#7a7a7a", lw=0.6, zorder=1))
        ax.add_patch(Rectangle((0, 0), B, t, fc=CONC, ec="#3a3a3a", lw=1.4, zorder=2))
        if pile:
            for px in sorted(set(round(p_[0], 3) for p_ in f["piles"])):
                ax.add_patch(Rectangle((B / 2 + px - bp / 2, -dep + 0.02), bp, dep - 0.02 + emb, fc="#9dbfe0", ec="#1b3f66", lw=1.0, zorder=2.4))
                ax.plot([B / 2 + px - bp / 2 - 0.03, B / 2 + px + bp / 2 + 0.03], [-dep + 0.02, -dep + 0.02], color="white", lw=2.2, zorder=2.5)
            ax.text(B / 2, -dep - 0.04, "%s จำนวน %d ต้น ยาว %g ม.\nน้ำหนักบรรทุกปลอดภัย %g ตัน/ต้น ; หัวเข็มฝังในฐาน %.1f ซม. ; ระยะหุ้ม %.1f ซม." % (f.get("pile_label", f.get("pile", "")), f["npile"], f["pL"], f["Pa"] / 1000, f.get("emb", 0), cf * 100),
                    ha="center", va="top", fontsize=6.6, color=INK)
        xc_ = B / 2 - ox_; zb = t + hp_; zz = np.linspace(xc_ - bc / 2 - 0.05, xc_ + bc / 2 + 0.05, 9)
        ax.add_patch(Rectangle((xc_ - bc / 2, t), bc, hp_, fc="#bdbdbd", ec="none", zorder=2))
        ax.plot([xc_ - bc / 2] * 2, [t, zb], color="#3a3a3a", lw=1.2, zorder=3); ax.plot([xc_ + bc / 2] * 2, [t, zb], color="#3a3a3a", lw=1.2, zorder=3)
        ax.plot(zz, zb + np.array([0, 0, 0, 0.03, -0.03, 0.03, 0, 0, 0]), color="#3a3a3a", lw=0.8, zorder=3)
        zm = emb + cf + dbf / 2000                       # bottom bar level (over the pile head)
        lab = []                                           # (y on the section, text, colour, anchor x)
        if lp_:                                            # single pile: closed loops #
            z1 = t - cf
            ax.add_patch(Rectangle((cf, zm), B - 2 * cf, z1 - zm, fc="none", ec=RC["loop"], lw=2.0, zorder=3.3))
            for xx in np.linspace(cf + 0.02, B - cf - 0.02, ny):
                for zz_ in (zm + 0.02, z1 - 0.02): ax.add_patch(Circle((xx, zz_), 0.010, fc=RC["loop"], ec="none", zorder=3.5))
            lab.append((z1, "%d-DB%d# วงปิดสองทาง" % (nx, dbf), RC["loop"], B - cf))
        elif bk_:
            zt_b = t - cf - 0.012
            ax.plot([cf + bk_["hook"] / 100, cf, cf, B - cf, B - cf, B - cf - bk_["hook"] / 100], [cf, cf, zt_b, zt_b, cf, cf], color=RC["basket"], lw=2.2, zorder=3.3)
            for zz_ in np.arange(cf + 0.03, zt_b - 0.02, bk_["ts"]):
                for xr_ in (cf + 0.016, B - cf - 0.016): ax.add_patch(Circle((xr_, zz_), 0.008, fc=RC["ring"], ec="none", zorder=3.5))
            lab.append((zt_b, "ตะกร้อ U คว่ำ %d-DB%d / %d-DB%d" % (bk_["nUx"], bk_["db"], bk_["nUy"], bk_["db"]), RC["basket"], B - cf))
            lab.append((cf + 0.03 + bk_["ts"], "ปลอก 2 ชุด RB%d @%.2f (%d ชั้น)" % (bk_["td"], bk_["ts"], bk_["nt"]), RC["ring"], B - cf - 0.016))
        else:                                              # mat: X bars with legs bent up to H − 15 cm, Y bars as dots
            ztop_leg = min(zm + hk_, t - cf)
            ax.plot([cf, cf, B - cf, B - cf], [ztop_leg, zm, zm, ztop_leg], color=RC["x"], lw=2.0, zorder=3.3)
            for xx in np.linspace(cf + 0.02, B - cf - 0.02, ny): ax.add_patch(Circle((xx, zm + 0.022), 0.010, fc=RC["y"], ec="none", zorder=3.5))
            if tri_: lab.append((zm, "เหล็กเสริม 3 ทาง ทางละ %d-DB%d รูปพัด (งอขึ้น %.2f)" % (tri_["nb"], tri_["db"], hk_), RC["x"], B - cf - 0.02))
            else:
                lab.append((zm, "%d-DB%d @%.3f แนว X (งอขึ้น %.2f)" % (nx, dbf, f["s"] / 100, hk_), RC["x"], B - cf - 0.02))
                lab.append((zm + 0.022, "%d-DB%d @%.3f แนว Y" % (ny, dbf, f.get("sy", f["s"]) / 100), RC["y"], B - cf - 0.06))
        if tp_:
            zt_ = t - cf - 0.012
            ax.plot([cf, B - cf], [zt_, zt_], color=RC["top"], lw=1.6, zorder=3.2)
            for xx in np.linspace(cf + 0.02, B - cf - 0.02, tp_["ny"]): ax.add_patch(Circle((xx, zt_ - 0.02), 0.009, fc=RC["top"], ec="none", zorder=3.4))
            lab.append((zt_, "ตะแกรงบน %d-DB%d / %d-DB%d" % (tp_["nx"], tp_["db"], tp_["ny"], tp_["db"]), RC["top"], B - cf - 0.03))
        if rg_:
            zs_ = ([t - cf - 0.03 - 0.30 * k_ for k_ in range(rg_["n"])] if rg_.get("pos", "top") == "top" else [cf + 0.03 + 0.30 * k_ for k_ in range(rg_["n"])])
            for zr_ in zs_:
                ax.plot([cf - 0.015, B - cf + 0.015], [zr_, zr_], color=RC["ring"], lw=1.0, ls=(0, (5, 2)), zorder=3.1)
                for xr_ in (cf - 0.015, B - cf + 0.015): ax.add_patch(Circle((xr_, zr_), 0.010, fc=RC["ring"], ec="none", zorder=3.6))
            lab.append((zs_[0], "%s รัดรอบ %d รอบ (%s)" % (bn(rg_["db"]), rg_["n"], "บน" if rg_.get("pos", "top") == "top" else "ล่าง"), RC["ring"], B - cf + 0.015))
        # pedestal ties into the cap, dowels hooked outward above the pile head / on the mat
        ptd_, pts_ = col.get("ptie", (6, 0.15)); dv = bc / 2 - 0.04
        for zz_ in np.arange(zb - 0.05, zm + 0.10, -pts_):
            ax.plot([xc_ - bc / 2 + 0.025, xc_ + bc / 2 - 0.025], [zz_, zz_], color=RC["tie"], lw=1.0, ls=(0, (4, 1.5)), zorder=3.2)
        hkd = min(0.30, B / 2 - cf - 0.03 - dv) if abs(ox_) < 1e-6 else min(0.30, B - xc_ - cf - 0.03 - dv) if ox_ > 0 else min(0.30, xc_ - cf - 0.03 - dv)   # edge footing: both hooks turn towards the footing
        for sx in (-1, 1):
            xv = xc_ + sx * dv; hs_ = sx if abs(ox_) < 1e-6 else (1 if ox_ > 0 else -1); ax.plot([xv, xv, xv + hs_ * hkd], [zb - 0.02, zm + 0.045, zm + 0.045], color=RC["dowel"], lw=1.5, ls=(0, (6, 2)), zorder=3.6)
        lab.append((zb - 0.25, "เดือยตอม่อ %d-DB%d งอฉาก %.2f" % (col["psec"]["n"], col["psec"]["db"], hkd), RC["dowel"], xc_ + dv))
        lab.append((zb - 0.10, "ปลอกตอม่อ %s @%.2f (ต่อลงในฐาน)" % (bn(ptd_), pts_), RC["tie"], xc_ + bc / 2 - 0.03))
        # leaders: stacked on the right, ordered top → bottom
        lab.sort(key=lambda r_: -r_[0]); ytop = zb - 0.02; step = (zb - 0.02 - (-0.10)) / max(len(lab) + 2, 6)
        for k_, (zl, tx, cl, xa_) in enumerate(lab):
            yl = ytop - k_ * step
            ax.annotate(tx, (xa_, zl), (B + 0.12, yl), fontsize=6.2, color=cl, va="center", arrowprops=dict(arrowstyle="-", color=cl, lw=0.5))
        for yy, yt_, lbl in ((-0.025, 0.02, "คอนกรีตหยาบ 5 ซม."), (-0.075, -0.13, "ทรายอัดแน่น 5 ซม.")):
            ax.plot([B, B + 0.06, B + 0.10], [yy, yt_, yt_], color="#9a8a6a", lw=0.5); ax.text(B + 0.12, yt_, lbl, fontsize=6.2, color=INK2, va="center")
        chain(ax, [0.0, t], -0.40, False, -0.02)
        if pile:
            sx_ = sorted(set([0.0, round(B, 3)] + [round(B / 2 + p_[0], 3) for p_ in f["piles"]]))
            chain(ax, sx_, -dep + 0.12, True, -0.10)
        else: chain(ax, [0.0, B], -dep - 0.06, True, -0.10)
        ax.set_aspect("equal"); ax.axis("off"); ax.set_xlim(-0.52, B + 1.35); ax.set_ylim(-dep - (0.20 if pile else 0.14), zb + 0.05)
        ax.set_title("SECTION X–X  %s  (H = %s m, d = %.1f cm)" % (ft, m2(t), f["d"]), color=INK, fontsize=9.5)
        used = [("x", "เหล็กเสริม 3 ทาง (รูปพัด)")] if tri_ else [("x", "เหล็กแนว X"), ("y", "เหล็กแนว Y")] if not (lp_ or bk_) else [("loop", "วงปิด #")] if lp_ else [("basket", "ตะกร้อ")]
        used += ([("top", "ตะแกรงบน")] if tp_ else []) + ([("ring", "รัดรอบ / ปลอก")] if (rg_ or bk_) else []) + [("dowel", "เดือยตอม่อ"), ("tie", "ปลอกตอม่อ")]
        fig.legend(handles=[Line2D([], [], color=RC[k_], lw=2.2, label=n_) for k_, n_ in used], loc="lower center", ncol=len(used), fontsize=7, frameon=False, bbox_to_anchor=(0.5, -0.005))
        fig.tight_layout(rect=(0, 0.05, 1, 1)); FG.save(fig, "ftg_%s.png" % ft)

def steel_figs():
    fig, axs = plt.subplots(1, 3, figsize=(8, 2.8))
    for ax, (nm, B, H, t) in zip(axs, [("Purlin □50×50×2.3", 50, 50, 2.3), ("Rafter □100×50×2.3", 50, 100, 2.3), ("Ridge □100×50×3.2", 50, 100, 3.2)]):
        k = 3.0
        ax.add_patch(FancyBboxPatch((0, 0), B, H, boxstyle="round,pad=0,rounding_size=%.1f" % (2 * t), fc="#5b6770", ec="#2f363b", lw=1))
        ax.add_patch(FancyBboxPatch((t * k, t * k), B - 2 * t * k, H - 2 * t * k, boxstyle="round,pad=0,rounding_size=%.1f" % t, fc="white", ec="#2f363b", lw=0.6))
        ax.annotate("", (0, -6), (B, -6), arrowprops=dict(arrowstyle="<->", color=INK2, lw=0.6)); ax.text(B / 2, -13, "%d" % B, ha="center", fontsize=7, color=INK2)
        ax.annotate("", (-6, 0), (-6, H), arrowprops=dict(arrowstyle="<->", color=INK2, lw=0.6)); ax.text(-9, H / 2, "%d" % H, ha="right", va="center", fontsize=7, color=INK2)
        ax.set_xlim(-25, 80); ax.set_ylim(-20, 112); ax.set_aspect("equal"); ax.axis("off"); ax.set_title(nm + " mm  (t = %.1f)" % t, fontsize=8.5, loc="center", color=INK)
    fig.tight_layout(); FG.save(fig, "steel_secs.png")


# ======================================================================= 2D PLAN LOAD DIAGRAMS
from matplotlib.collections import PolyCollection, LineCollection
def swall_plan(ax, ftg=False, lab=True, zo=5.5, pile_b=None, pools=True):
    """structural walls / lift cores on a 2D plan: legs filled (wall thickness), lift shaft crossed, wall id ;
    ftg = True: the wall / lift footing (outline, piles, label size) under them (foundation plan)"""
    if pools and not ftg:                           # swimming pools of the level shown (wall centre lines ± tw/2, water hatched)
        k_ = int((globals().get("LVT") or {}).get("k", 1) or 1)
        for p_ in (globals().get("POOLS") or []):
            if int(p_.get("lev") or 1) != k_: continue
            (xa, xb), (ya, yb) = p_["x"], p_["y"]; tw_ = float(p_.get("tw", 0.2))
            ax.add_patch(Rectangle((xa - tw_ / 2, ya - tw_ / 2), xb - xa + tw_, yb - ya + tw_, fc="#9ecae1", ec="#08519c", lw=1.0, alpha=0.45, zorder=zo - 0.5))
            ax.add_patch(Rectangle((xa + tw_ / 2, ya + tw_ / 2), xb - xa - tw_, yb - ya - tw_, fc="none", ec="#08519c", lw=0.7, hatch=".", alpha=0.45, zorder=zo - 0.4))
            if lab: ax.text((xa + xb) / 2, (ya + yb) / 2, "สระว่ายน้ำ %s\n%.2f × %.2f ม.%s" % (p_["id"], xb - xa, yb - ya, " (จม)" if p_.get("sunk") else ""), fontsize=6.4, color="#08306b",
                            ha="center", va="center", zorder=zo + 1, bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))
    SW_ = globals().get("SWALL") or {}
    if not SW_.get("on"): return
    for w_ in SW_.get("walls") or []:
        lg_ = [q_["leg"] for q_ in SW_["legs"] if q_["leg"]["wall"] == w_["id"]]
        if not lg_: continue
        if ftg and w_.get("ftg"):
            f_ = w_["ftg"]; (x0, x1), (y0, y1) = f_["X"], f_["Y"]
            ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#eef2f7", ec="#2b3a55", lw=0.9, zorder=3))
            pb_ = pile_b or LOAD.get("pile_b", 0.26)
            for (px, py) in (f_.get("piles") or []) if f_.get("kind") == "pile" else []:
                h_ = pb_ / 2; ax.add_patch(Rectangle((px - h_, py - h_), pb_, pb_, fc="white", ec="#555", lw=0.6, zorder=4))
                ax.plot([px - h_, px + h_], [py - h_, py + h_], color="#555", lw=0.5, zorder=4); ax.plot([px - h_, px + h_], [py + h_, py - h_], color="#555", lw=0.5, zorder=4)
            ax.text(x0, y0 - 0.08, "%s , %s %.2f×%.2f×%.2f%s" % ("FL" if w_["kind"] == "core" else "FW", w_["id"], f_["Bx"], f_["By"], f_["t"],
                    (" ; %d ต้น" % len(f_.get("piles") or [])) if f_.get("kind") == "pile" else ""), fontsize=7.0, weight="bold", color=INK, ha="left", va="bottom", zorder=8)
        for g_ in lg_:
            t_ = g_["t"] / 100.0
            if g_["orient"] == "x": r_ = (min(g_["x1"], g_["x2"]), g_["y1"] - t_ / 2, abs(g_["x2"] - g_["x1"]), t_)
            else: r_ = (g_["x1"] - t_ / 2, min(g_["y1"], g_["y2"]), t_, abs(g_["y2"] - g_["y1"]))
            ax.add_patch(Rectangle(r_[:2], r_[2], r_[3], fc="#8d99a6", ec="#263238", lw=0.6, hatch="////" if not ftg else None, zorder=zo))
        rc_ = w_.get("rec") or {}
        if w_["kind"] == "core" and rc_.get("Lx"):
            cx, cy, Lx, Ly = float(rc_["cx"]), float(rc_["cy"]), float(rc_["Lx"]), float(rc_["Ly"])
            ax.plot([cx - Lx / 2, cx + Lx / 2], [cy - Ly / 2, cy + Ly / 2], color="#607d8b", lw=0.6, zorder=zo - 0.2)
            ax.plot([cx - Lx / 2, cx + Lx / 2], [cy + Ly / 2, cy - Ly / 2], color="#607d8b", lw=0.6, zorder=zo - 0.2)
            if lab: ax.text(cx, cy, "%s\nช่องลิฟต์ %.2f×%.2f" % (w_["id"], Lx, Ly), fontsize=6.2, color="#263238", ha="center", va="center", zorder=zo + 1,
                            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))
        elif lab:
            g_ = lg_[0]; ax.text((g_["x1"] + g_["x2"]) / 2, (g_["y1"] + g_["y2"]) / 2, w_["id"], fontsize=6.2, color="#263238", ha="center", va="center", zorder=zo + 1,
                                 bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.85))

def plan_base(ax, level, slabs=True, title=""):
    xs_all = list(X.values()); ys_all = list(Y.values())
    for k, v in X.items():
        ax.plot([v, v], [-1.0, 7.6], color="#b8b8b8", lw=0.6, ls=(0, (8, 3, 2, 3)), zorder=0)
        ax.text(v, -1.35, k, ha="center", va="center", fontsize=9, weight="bold", bbox=dict(boxstyle="circle,pad=0.25", fc="white", ec="#7a7a7a", lw=0.7), zorder=6)
    for k, v in Y.items():
        ax.plot([-1.0, 14.6], [v, v], color="#b8b8b8", lw=0.6, ls=(0, (8, 3, 2, 3)), zorder=0)
        ax.text(-1.35, v, k, ha="center", va="center", fontsize=9, weight="bold", bbox=dict(boxstyle="circle,pad=0.25", fc="white", ec="#7a7a7a", lw=0.7), zorder=6)
    if slabs and level == F:
        for z in SLABS:
            x1, x2 = z["x"]; y1, y2 = z["y"]
            col = {"plank": "#fdf3d7", "twoway": "#e3effb", "ground": "#f2f2f2"}[z["kind"]]
            ax.add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1, fc=col, ec="none", zorder=0.5))
            ax.text((x1 + x2) / 2, (y1 + y2) / 2, z["id"], ha="center", va="center", fontsize=6.5, color="#9a7b2a" if z["kind"] == "plank" else "#5b7fa6", alpha=0.9, zorder=1)
    for l in LINES:
        if l["level"] != level: continue
        x1, y1 = FG.line_xy(l, l["a"]); x2, y2 = FG.line_xy(l, l["b"])
        ax.plot([x1, x2], [y1, y2], color="#2b2b2b", lw=2.6 if not l["id"].startswith(("F-BC", "F-X", "F-Y")) else 1.8, solid_capstyle="butt", zorder=4)
    for c in COLUMNS:
        b = c["sec"]["b"] / 100
        ax.add_patch(Rectangle((c["x"] - b / 2, c["y"] - b / 2), b, b, fc="#3a3a3a", ec="none", zorder=5))
    swall_plan(ax, pools=(level == F))
    ax.set_xlim(EX0 - 1.8, EX1 + 1.8); ax.set_ylim(EY1 + 1.8, EY0 - 1.8); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([]); ax.grid(False)
    for sp in ax.spines.values(): sp.set_visible(False)
    if title: ax.set_title(title, loc="left", fontsize=10, color=INK, pad=4)

def band(ax, l, a, b, w, col, scale, offset=0.0, label=True, fmt="{:,.0f}", lab_pos=0.5, zo=2):
    """load diagram on plan: polygon offset perpendicular to the beam (x-beams -> +y (drawn downward), y-beams -> +x)."""
    if w <= 0 or b - a < 1e-6: return offset
    h = w * scale
    if l["orient"] == "x":
        y0 = l["fixed"] + offset
        poly = [(a, y0), (b, y0), (b, y0 + h), (a, y0 + h)]; edge = ([a, b], [y0 + h, y0 + h])
        ticks = [((t, y0 + h), (t, y0)) for t in np.arange(a + 0.12, b - 0.05, 0.22)]
        lp = (a + (b - a) * lab_pos, y0 + h + 0.05); va, ha, rot = "top", "center", 0
    else:
        x0 = l["fixed"] + offset
        poly = [(x0, a), (x0, b), (x0 + h, b), (x0 + h, a)]; edge = ([x0 + h, x0 + h], [a, b])
        ticks = [((x0 + h, t), (x0, t)) for t in np.arange(a + 0.12, b - 0.05, 0.22)]
        lp = (x0 + h + 0.05, a + (b - a) * lab_pos); va, ha, rot = "center", "left", 0
    ax.add_patch(Polygon(poly, closed=True, fc=col, ec="none", alpha=0.20, zorder=zo))
    ax.plot(*edge, color=col, lw=1.3, zorder=zo + 0.1)
    for (p, q) in ticks:
        ax.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle="-|>", color=col, lw=0.5, mutation_scale=4, shrinkA=0, shrinkB=0), zorder=zo)
    if label and (b - a) > 0.45:
        ax.text(*lp, fmt.format(w), ha=ha, va=va, fontsize=6.3, color=INK, rotation=rot, bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.85), zorder=8)
    return offset + h

def merge_segments(segs):
    """sum overlapping (a,b,w) into piecewise-constant pieces."""
    brk = sorted(set([p for s_ in segs for p in s_[:2]]))
    out = []
    for a, b in zip(brk[:-1], brk[1:]):
        m = (a + b) / 2; w = sum(s_[2] for s_ in segs if s_[0] <= m <= s_[1])
        if w > 0:
            if out and abs(out[-1][2] - w) < 1e-6 and abs(out[-1][1] - a) < 1e-6: out[-1] = (out[-1][0], b, w)
            else: out.append((a, b, w))
    return out

def plan_legend(ax, items, y=1.02):
    ax.legend([Line2D([0], [0], color=c, lw=6, alpha=0.45) for c, _ in items], [t for _, t in items], loc="lower left", bbox_to_anchor=(0.0, y), ncol=len(items), fontsize=7.5, handlelength=1.6)

SC = 0.55 / 1000      # m of band per kg/m

def fig1():
    fig, ax = plt.subplots(figsize=(11, 6.6))
    plan_base(ax, F, title="Fig.1  Wall loads on ground-floor beams — plan  (kg/m)")
    for l in LINES:
        if l["level"] != F: continue
        for (a, b, w, t) in l["wall"]: band(ax, l, a, b, w, ORANGE if t == "20" else BLUE, SC)
    plan_legend(ax, [(BLUE, "Wall 10 cm: 180 kg/m² × 3.0 m = 540 kg/m"), (ORANGE, "Wall 20 cm: 2 × 540 = 1,080 kg/m")], y=-0.06)
    fig.tight_layout(); FG.save(fig, "fig1_wall.png")

def fig2():
    fig, ax = plt.subplots(figsize=(11, 6.6))
    plan_base(ax, F, title="Fig.2  Slab DL + SDL and beam self-weight on floor beams — plan  (kg/m)")
    for z in SLABS:                                  # one-way span arrows
        if z["kind"] != "plank": continue
        x1, x2 = z["x"]; y1, y2 = z["y"]; cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        if z["span"] == "x": ax.annotate("", (x2 - 0.12, cy + 0.28), (x1 + 0.12, cy + 0.28), arrowprops=dict(arrowstyle="<->", color="#b08a2e", lw=0.8), zorder=1)
        else: ax.annotate("", (cx + 0.32, y2 - 0.08), (cx + 0.32, y1 + 0.08), arrowprops=dict(arrowstyle="<->", color="#b08a2e", lw=0.8), zorder=1)
    for l in LINES:
        if l["level"] != F: continue
        sw = [(a, b, w) for (a, b, w, tag) in l["D"] if tag == "SW"]
        sl = merge_segments([(a, b, w) for (a, b, w, tag) in l["D"] if str(tag).startswith(("PS", "S1"))])
        for (a, b, w) in sw: band(ax, l, a, b, w, "#8a8a8a", SC, label=False)
        for (a, b, w) in sl: band(ax, l, a, b, w, "#5a5a5a", SC, offset=192 * SC)
    plan_legend(ax, [("#8a8a8a", "Beam self-weight 192 kg/m (inner band)"), ("#5a5a5a", "Slab DL 240 + SDL 120 = 360 kg/m² × tributary"), ("#b08a2e", "↔ precast plank span direction")], y=-0.06)
    fig.tight_layout(); FG.save(fig, "fig2_slabD.png")

def fig3():
    fig, ax = plt.subplots(figsize=(11, 6.6))
    plan_base(ax, F, title="Fig.3  Slab live load LL = 200 kg/m² on floor beams — plan  (kg/m)")
    for l in LINES:
        if l["level"] != F: continue
        for (a, b, w) in merge_segments([(a, b, w) for (a, b, w, *r) in l["L"]]): band(ax, l, a, b, w, GREEN, SC * 2)
    plan_legend(ax, [(GREEN, "LL 200 kg/m² × tributary width  (band scale ×2 for readability)")], y=-0.06)
    fig.tight_layout(); FG.save(fig, "fig3_slabL.png")

def fig4():
    fig, axs = plt.subplots(2, 1, figsize=(11, 12.4))
    for ax, (ttl, getw, col) in zip(axs, [("Fig.4a  Roof DL on roof beams — plan  (kg/m, band ×4; R-A/R-C/R-D = tie beams)", lambda tr: ROOF_D * tr, "#5a5a5a"),
                                         ("Fig.4b  Roof LL on roof beams — plan  (kg/m, band ×4)", lambda tr: ROOF_L * tr, GREEN)]):
        plan_base(ax, Rf, slabs=False, title=ttl)
        for i in range(13):
            x = float(i); y0 = 0 if x <= 8.5 else 1.14
            ax.plot([x, x], [y0, 6.85], color="#f3c9a8", lw=0.7, zorder=1)
        for y in [0, 1.14, 2.28, 3.43, 4.57, 5.71, 6.85]:
            ax.plot([0, 8.5 if y < 1 else 12], [y, y], color="#e0a070", lw=1.0, ls=(0, (6, 3)), zorder=1)
        for lid, tr in ROOF_TRIB.items():
            l = LN[lid]; band(ax, l, l["a"], l["b"], getw(tr), col, SC * 4, lab_pos=0.25)
            band(ax, l, l["a"], l["b"], l["sw"], "#b5b5b5", SC * 4, offset=getw(tr) * SC * 4, label=False) if col == "#5a5a5a" else None
        plan_legend(ax, [(col, ("Roof DL %.1f kg/m² × tributary" % ROOF_D) if col == "#5a5a5a" else "Roof LL 50 kg/m² × tributary"),
                         ("#e0a070", "Rafters □100×50×2.3 (dashed) / purlins @1.00"), ] + ([("#b5b5b5", "RB self-weight")] if col == "#5a5a5a" else []), y=-0.07)
    fig.tight_layout(); FG.save(fig, "fig4_roof.png")

def fig5():
    fig, axs = plt.subplots(2, 1, figsize=(11, 12.6))
    for ax, (ttl, fd, fl, col) in zip(axs, [("Fig.5a  Total service load DL + LL on ground-floor beams — plan  (kg/m)", 1.0, 1.0, ORANGE),
                                            ("Fig.5b  Factored load " + FCT + " on ground-floor beams — plan  (kg/m)", KD, KL, VIOLET)]):
        plan_base(ax, F, slabs=False, title=ttl)
        sc = 0.7 / 2700
        for l in LINES:
            if l["level"] != F: continue
            segs = merge_segments([(a, b, fd * w) for (a, b, w, *r) in l["D"]] + [(a, b, fl * w) for (a, b, w, *r) in l["L"]])
            for (a, b, w) in segs: band(ax, l, a, b, w, col, sc)
            pm = {}
            for (xp, P, src) in l["PD"]:
                PL = [p[1] for p in l["PL"] if p[2] == src][0]; pm[round(xp, 3)] = pm.get(round(xp, 3), 0) + fd * P + fl * PL
            for xp, Pt in pm.items():
                x, y = FG.line_xy(l, xp)
                ax.plot(x, y, marker="o", ms=9, mfc="white", mec=RED, mew=1.8, zorder=9); ax.plot(x, y, marker="x", ms=5, color=RED, mew=1.4, zorder=10)
                dx, dy = (0.25, -0.38) if l["orient"] == "x" else (-0.25, -0.32)
                ax.text(x + dx, y + dy, "P = {:,.0f} kg".format(Pt), fontsize=6.8, color=RED, weight="bold", ha="left" if dx > 0 else "right", bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.9), zorder=10)
        plan_legend(ax, [(col, "Distributed load (walls + slabs + self-weight)"), (RED, "⊗ Point load from secondary beam (kg)")], y=-0.07)
    fig.tight_layout(); FG.save(fig, "fig5_combo.png")


# ======================================================================= 3D SOLID LOAD FIGURES (beams with real b x h, no axis grid)
from mpl_toolkits.mplot3d.art3d import Poly3DCollection as P3C
def _box(ax, x1, x2, y1, y2, z1, z2, fc, ec="#444444", lw=0.3, alpha=1.0, zo=1):
    V = [(x1, y1, z1), (x2, y1, z1), (x2, y2, z1), (x1, y2, z1), (x1, y1, z2), (x2, y1, z2), (x2, y2, z2), (x1, y2, z2)]
    Fc = [[V[i] for i in f] for f in [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]]
    shade = [0.78, 1.0, 0.88, 0.70, 0.88, 0.70]
    import matplotlib.colors as mc
    base = np.array(mc.to_rgb(fc))
    cols = [tuple(np.clip(base * k + (1 - k) * 0.0, 0, 1)) for k in shade]
    ax.add_collection3d(P3C(Fc, facecolors=cols, edgecolor=ec, linewidths=lw, alpha=alpha, zorder=zo))

def solid3d(ax, level, title="", slabs=True, full_cols=False, zoom=1.28, zr=(-2.0, 2.6)):
    ax.computed_zorder = False
    zt = ZF if level == F else ZR
    # grid lines + bubbles at the level (structural grid, not plot axes)
    for k, v in X.items():
        ax.plot([v, v], [-0.9, 7.6], [zt, zt], color="#c8c8c8", lw=0.6, ls=(0, (8, 3, 2, 3)), zorder=0)
        ax.text(v, -1.25, zt, k, ha="center", va="center", fontsize=8.5, weight="bold", bbox=dict(boxstyle="circle,pad=0.22", fc="white", ec="#8a8a8a", lw=0.6), zorder=30)
    for k, v in Y.items():
        ax.plot([-0.9, 14.4], [v, v], [zt, zt], color="#c8c8c8", lw=0.6, ls=(0, (8, 3, 2, 3)), zorder=0)
        ax.text(-1.25, v, zt, k, ha="center", va="center", fontsize=8.5, weight="bold", bbox=dict(boxstyle="circle,pad=0.22", fc="white", ec="#8a8a8a", lw=0.6), zorder=30)
    if slabs and level == F:
        for z in SLABS:
            x1, x2 = z["x"]; y1, y2 = z["y"]; zz = ZF - 0.0 if z["kind"] != "ground" else 0.05
            col = {"plank": "#fbe8b6", "twoway": "#d3e6f8", "ground": "#ededed"}[z["kind"]]
            ax.add_collection3d(P3C([[(x1, y1, zz - 0.10), (x2, y1, zz - 0.10), (x2, y2, zz - 0.10), (x1, y2, zz - 0.10)]], facecolor=col, edgecolor="#d0d0d0", linewidths=0.3, alpha=0.9, zorder=1))
            ax.text((x1 + x2) / 2, (y1 + y2) / 2, zz - 0.08, z["id"], fontsize=6.2, color="#9a7b2a" if z["kind"] == "plank" else "#5b7fa6", ha="center", zorder=2)
    for c in COLUMNS:
        b = c["sec"]["b"] / 200
        z1 = (ZF - 0.9) if level == F else (ZR - 1.6)
        _box(ax, c["x"] - b, c["x"] + b, c["y"] - b, c["y"] + b, z1, zt + (0.02 if level == Rf else 0.35), "#9d9d9d", zo=3)
    beam_col = "#e8834a" if level == F else "#5b8fc9"
    for l in LINES:
        if l["level"] != level: continue
        bw, h = l["b_"] / 2, l["h_"]
        if l["orient"] == "x": _box(ax, l["a"], l["b"], l["fixed"] - bw, l["fixed"] + bw, zt - h, zt, beam_col, zo=4)
        else: _box(ax, l["fixed"] - bw, l["fixed"] + bw, l["a"], l["b"], zt - h, zt, beam_col, zo=4)
    ax.set_xlim(EX0 - 1.4, EX1 + 1.4); ax.set_ylim(EY0 - 1.4, EY1 + 1.4); ax.set_zlim(zt + zr[0], zt + zr[1])
    ax.set_box_aspect((EX1 - EX0 + 2.8, EY1 - EY0 + 2.8, (zr[1] - zr[0])), zoom=zoom); ax.view_init(elev=30, azim=-60); ax.set_axis_off()
    if title: ax.figure.text(0.015, ax.get_position().y1 - 0.01, title, fontsize=10.5, weight="bold", color=INK, ha="left", va="top")

def arr3(ax, l, segs, color, scale, zz, step=0.25, label=True, z0=None, zo=10, arrows=True, alpha=0.22):
    for (a, b, w, *r) in segs:
        if w <= 0 or b - a < 1e-6: continue
        base = zz if z0 is None else z0
        n = max(2, int((b - a) / step) + 1); Lh = w * scale
        if arrows:
            for t in np.linspace(a, b, n)[1:-1] if n > 2 else []:
                x, y = FG.line_xy(l, t)
                ax.quiver(x, y, base + Lh, 0, 0, -Lh, color=color, arrow_length_ratio=min(0.35, 0.09 / max(Lh, 1e-3)), lw=0.6, alpha=0.95, zorder=zo)
        x1, y1 = FG.line_xy(l, a); x2, y2 = FG.line_xy(l, b)
        ax.add_collection3d(P3C([[(x1, y1, base), (x2, y2, base), (x2, y2, base + Lh), (x1, y1, base + Lh)]], facecolor=color, alpha=alpha, edgecolor="none", zorder=zo - 1))
        ax.plot([x1, x2], [y1, y2], [base + Lh] * 2, color=color, lw=1.5, solid_capstyle="round", zorder=zo + 1)
        for (xe, ye) in ((x1, y1), (x2, y2)):                       # band ends tie the diagram to the beam top
            ax.plot([xe, xe], [ye, ye], [base, base + Lh], color=color, lw=1.0, zorder=zo + 1)
        ax.plot([x1, x2], [y1, y2], [base, base], color=color, lw=1.2, zorder=zo + 1)
        if label and b - a > 0.4:
            xm, ym = FG.line_xy(l, (a + b) / 2)
            ax.text(xm, ym, base + Lh + 0.14, "{:,.0f}".format(w), color=INK, fontsize=6.2, ha="center", bbox=BOX, zorder=40)

def legend_bottom(fig, items):
    fig.legend([Line2D([0], [0], color=c, lw=4) for c, _ in items], [t for _, t in items], loc="lower left", ncol=len(items), fontsize=7.5, bbox_to_anchor=(0.02, 0.02))

def fig1():
    fig = plt.figure(figsize=(11, 6.6)); ax = fig.add_subplot(111, projection="3d")
    solid3d(ax, F, "Fig.1  Wall loads on ground-floor beams  (kg/m)")
    for l in LINES:
        if l["level"] != F: continue
        for (a, b, w, t) in l["wall"]: arr3(ax, l, [(a, b, w)], ORANGE if t == "20" else BLUE, 0.0017, ZF)
    legend_bottom(fig, [(BLUE, "Wall 10 cm: 180 kg/m² × 3.0 m = 540 kg/m"), (ORANGE, "Wall 20 cm: 2 × 540 = 1,080 kg/m"), ("#e8834a", "Ground beam (true b × h)")])
    fig.subplots_adjust(0, 0, 1, 1); FG.save(fig, "fig1_wall.png")

def fig2():
    fig = plt.figure(figsize=(11, 6.6)); ax = fig.add_subplot(111, projection="3d")
    solid3d(ax, F, "Fig.2  Slab DL + SDL and beam self-weight on floor beams  (kg/m)")
    for l in LINES:
        if l["level"] != F: continue
        sw = [(a, b, w) for (a, b, w, tag) in l["D"] if tag == "SW"]
        sl = merge_segments([(a, b, w) for (a, b, w, tag) in l["D"] if str(tag).startswith(("PS", "S1"))])
        arr3(ax, l, sw, "#8f8f8f", 0.0017, ZF, label=False, arrows=False, alpha=0.55)
        arr3(ax, l, sl, "#4a4a4a", 0.0017, ZF, z0=ZF + 192 * 0.0017)
    legend_bottom(fig, [("#9a9a9a", "Beam self-weight 192 kg/m (lower band)"), ("#4a4a4a", "Slab DL 240 + SDL 120 = 360 kg/m² × tributary")])
    fig.subplots_adjust(0, 0, 1, 1); FG.save(fig, "fig2_slabD.png")

def fig3():
    fig = plt.figure(figsize=(11, 6.6)); ax = fig.add_subplot(111, projection="3d")
    solid3d(ax, F, "Fig.3  Slab live load LL = 200 kg/m² on floor beams  (kg/m)")
    for l in LINES:
        if l["level"] != F: continue
        arr3(ax, l, merge_segments([(a, b, w) for (a, b, w, *r) in l["L"]]), GREEN, 0.0035, ZF)
    legend_bottom(fig, [(GREEN, "LL 200 kg/m² × tributary width (one-way L/2, two-way S1 equivalent uniform)")])
    fig.subplots_adjust(0, 0, 1, 1); FG.save(fig, "fig3_slabL.png")

def fig4():
    fig = plt.figure(figsize=(11, 6.6)); ax = fig.add_subplot(111, projection="3d")
    solid3d(ax, Rf, "Fig.4  Roof DL and LL on roof beams  (kg/m)")
    for i in range(13):
        x = float(i); y0 = 0 if x <= 8.5 else 1.14
        ax.plot([x, x], [y0, 6.85], [ZR + 0.12] * 2, color="#f0b48a", lw=0.7, zorder=6)
    for y in [0, 1.14, 2.28, 3.43, 4.57, 5.71, 6.85]:
        ax.plot([0, 8.5 if y < 1 else 12], [y, y], [ZR + 0.06] * 2, color="#c96a2a", lw=1.2, zorder=6)
    for lid, tr in ROOF_TRIB.items():
        l = LN[lid]
        arr3(ax, l, [(l["a"], l["b"], ROOF_D * tr)], "#6a6a6a", 0.006, ZR, step=0.5, alpha=0.40)
        arr3(ax, l, [(l["a"], l["b"], ROOF_L * tr)], GREEN, 0.006, ZR, z0=ZR + ROOF_D * tr * 0.006, step=0.5)
    legend_bottom(fig, [("#4a4a4a", "Roof DL %.1f kg/m² × trib. (lower band)" % ROOF_D), (GREEN, "Roof LL 50 kg/m² × trib. (upper band)"), ("#c96a2a", "Rafters / purlins"), ("#5b8fc9", "Roof beam (true b × h)")])
    fig.subplots_adjust(0, 0, 1, 1); FG.save(fig, "fig4_roof.png")

def fig5():
    fig = plt.figure(figsize=(11, 12.6))
    for k, (ttl, fd, fl, col) in enumerate([("Fig.5a  Total service load  DL + LL  on ground-floor beams  (kg/m)", 1.0, 1.0, ORANGE),
                                            ("Fig.5b  Factored load  " + FCT + "  on ground-floor beams  (kg/m)", KD, KL, VIOLET)]):
        ax = fig.add_axes([0, 0.5 * (1 - k) + 0.03, 1, 0.46], projection="3d")
        solid3d(ax, F, ttl, slabs=False, zoom=1.34, zr=(-1.0, 1.7))
        for l in LINES:
            if l["level"] != F: continue
            segs = merge_segments([(a, b, fd * w) for (a, b, w, *r) in l["D"]] + [(a, b, fl * w) for (a, b, w, *r) in l["L"]])
            arr3(ax, l, segs, col, 1.1 / 2700, ZF, step=0.3)
            pm = {}
            for (xp, P, src) in l["PD"]:
                PL = [p[1] for p in l["PL"] if p[2] == src][0]; pm[round(xp, 3)] = pm.get(round(xp, 3), 0) + fd * P + fl * PL
            for xp, Pt in pm.items():
                x, y = FG.line_xy(l, xp)
                ax.quiver(x, y, ZF + 1.35, 0, 0, -1.35, color=RED, lw=1.8, arrow_length_ratio=0.14, zorder=20)
                ax.text(x, y, ZF + 1.5, "P = {:,.0f} kg".format(Pt), color=RED, fontsize=6.6, weight="bold", ha="center", bbox=BOX, zorder=41)
    legend_bottom(fig, [(ORANGE, "Service DL+LL (kg/m)"), (VIOLET, "Factored " + FCT2 + " (kg/m)"), (RED, "Point load from secondary beam")])
    FG.save(fig, "fig5_combo.png")


# ======================================================================= FENCE-STYLE 3D LOAD FIGURES (user reference style)
from matplotlib.font_manager import FontProperties
import rfonts; TH = FontProperties(family=rfonts.MPL, size=8.5)
def fence_base(ax, level, col_up=2.6):
    ax.computed_zorder = False
    zt = ZF if level == F else ZR
    bc = "#2b2b2b" if level == F else "#33557a"
    for l in LINES:
        if l["level"] != level: continue
        x1, y1 = FG.line_xy(l, l["a"]); x2, y2 = FG.line_xy(l, l["b"])
        ax.plot([x1, x2], [y1, y2], [zt, zt], color=bc, lw=1.6, solid_capstyle="round", zorder=2)
    for c in COLUMNS:
        if level == Rf and not c["upper"]: continue
        ax.plot([c["x"]] * 2, [c["y"]] * 2, [zt, zt + col_up], color="#a8a8a8", lw=0.8, zorder=1)
        ax.text(c["x"] - 0.12, c["y"] - 0.12, zt - 0.06, c["id"], fontsize=6.3, color="#777777", ha="right", va="top", zorder=3)
    for k, v in X.items(): ax.text(v, XLAB_Y[k], zt, k, fontsize=9, weight="bold", ha="center", va="center", zorder=3)
    for k, v in Y.items(): ax.text(-1.2, v, zt, k, fontsize=9, weight="bold", ha="center", va="center", zorder=3)
    ax.set_xlim(-1.6, 8.4); ax.set_ylim(13.4, -1.6); ax.set_zlim(zt - 0.6, zt + col_up)
    ax.set_box_aspect((10.0, 15.0, (col_up + 0.6) * 1.7), zoom=1.22); ax.view_init(elev=24, azim=-58); ax.set_axis_off()

def fence(ax, l, segs, color, scale, zz, z0=None, label=True, alpha=0.45, zo=10, edge=None):
    edge = edge or color
    for (a, b, w, *r) in segs:
        if w <= 0 or b - a < 1e-6: continue
        base = zz if z0 is None else z0; Lh = w * scale
        x1, y1 = FG.line_xy(l, a); x2, y2 = FG.line_xy(l, b)
        ax.add_collection3d(P3C([[(x1, y1, base), (x2, y2, base), (x2, y2, base + Lh), (x1, y1, base + Lh)]],
                                facecolor=color, alpha=alpha, edgecolor=edge, linewidths=0.6, zorder=zo))
        ax.plot([x1, x2], [y1, y2], [base] * 2, color=edge, lw=1.4, zorder=zo + 1)
        if label and b - a > 0.35:
            xm, ym = FG.line_xy(l, (a + b) / 2)
            ax.text(xm, ym, base + Lh + 0.06, "{:,.0f}".format(w), fontsize=6.3, ha="center", va="bottom", color=INK,
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=edge, lw=0.5, alpha=0.95), zorder=40)

def fence_fig(title, items, caption, figsize=(8.8, 7.0)):
    fig = plt.figure(figsize=figsize); ax = fig.add_axes([0.0, -0.02, 1.0, 0.96], projection="3d")
    fig.text(0.5, 0.975, title, ha="center", va="top", fontsize=11, weight="bold")
    fig.legend([Patch(fc=c, ec=e, alpha=0.6) for c, e, _ in items], [t for _, _, t in items], loc="upper left",
               bbox_to_anchor=(0.04, 0.945), fontsize=7.5, handlelength=2.4, frameon=False)
    if caption: fig.text(0.5, 0.025, caption, ha="center", va="bottom", fontproperties=TH)
    return fig, ax

W10C, W10E, W20C, W20E = "#7fb0dc", "#2f6fa8", "#e8857a", "#c0392b"
def fig1():
    fig, ax = fence_fig("3D GROUND-BEAM PLAN : WALL LINE LOADS (kg/m, service)",
        [(W10C, W10E, "Wall 10 cm  (w = 180 kg/m² × 3.00 m = 540 kg/m)"), (W20C, W20E, "Wall 20 cm  (× 2 = 1,080 kg/m) — none on this plan")],
        "สีฟ้า = ผนังอิฐมอญหนา 10 ซม. สูง 3.00 ม. (540 กก./ม.) ; ไม่พบผนังหนา 20 ซม. ในแปลนสถาปัตยกรรม — ค่าที่แสดงเป็นน้ำหนักใช้งาน (service) กก./ม.")
    fence_base(ax, F)
    for l in LINES:
        if l["level"] != F: continue
        for (a, b, w, t) in l["wall"]:
            c, e = (W20C, W20E) if t == "20" else (W10C, W10E)
            fence(ax, l, [(a, b, w)], c, 1.05 / 1080, ZF, edge=e)
    FG.save(fig, "fig1_wall.png")

def fig2():
    fig, ax = fence_fig("3D GROUND-BEAM PLAN : SLAB DL + SDL + SELF-WEIGHT (kg/m, service)",
        [("#bdbdbd", "#7a7a7a", "Beam self-weight (lower band)"), ("#6e6e6e", "#333333", "Slab DL + SDL (240 + 100 = 340 kg/m²) × tributary")],
        "แถบล่างสีเทาอ่อน = น้ำหนักคานเอง , แถบบนสีเทาเข้ม = น้ำหนักพื้น DL+SDL ถ่ายลงคาน — หน่วย กก./ม.")
    fence_base(ax, F); sc = 1.2 / 1500
    for l in LINES:
        if l["level"] != F: continue
        sw = [(a, b, w) for (a, b, w, tag) in l["D"] if tag == "SW"]
        sl = merge_segments([(a, b, w) for (a, b, w, tag) in l["D"] if str(tag).startswith(("PS", "S1"))])
        fence(ax, l, sw, "#bdbdbd", sc, ZF, label=False, edge="#7a7a7a", alpha=0.6)
        swv = sw[0][2] if sw else 0
        fence(ax, l, sl, "#6e6e6e", sc, ZF, z0=ZF + swv * sc, edge="#333333", alpha=0.45)
    FG.save(fig, "fig2_slabD.png")

def fig3():
    fig, ax = fence_fig("3D GROUND-BEAM PLAN : SLAB LIVE LOAD LL = 200 kg/m² (kg/m)",
        [("#7fcf8f", GREEN, "LL 200 kg/m² × tributary width")],
        "สีเขียว = น้ำหนักบรรทุกจรจากพื้นถ่ายลงคาน (พื้นทางเดียว L/2 , พื้นสองทาง S1 แปลงเป็นน้ำหนักแผ่สม่ำเสมอเทียบเท่า) — หน่วย กก./ม.")
    fence_base(ax, F)
    for l in LINES:
        if l["level"] != F: continue
        fence(ax, l, merge_segments([(a, b, w) for (a, b, w, *r) in l["L"]]), "#7fcf8f", 1.2 / 800, ZF, edge=GREEN)
    FG.save(fig, "fig3_slabL.png")

def fig4():
    fig, ax = fence_fig("3D ROOF-BEAM PLAN : ROOF DL + LL (kg/m, service)",
        [("#9a9a9a", "#555555", "Roof DL %.1f kg/m² × tributary (lower band)" % ROOF_D), ("#7fcf8f", GREEN, "Roof LL 50 kg/m² × tributary (upper band)")],
        "แถบล่างสีเทา = น้ำหนักคงที่หลังคา , แถบบนสีเขียว = น้ำหนักบรรทุกจรหลังคา 50 กก./ตร.ม. — หน่วย กก./ม.")
    fence_base(ax, Rf, col_up=1.6); sc = 1.1 / 300
    for lid, tr in ROOF_TRIB.items():
        l = LN[lid]
        fence(ax, l, [(l["a"], l["b"], ROOF_D * tr)], "#9a9a9a", sc, ZR, edge="#555555", alpha=0.5)
        fence(ax, l, [(l["a"], l["b"], ROOF_L * tr)], "#7fcf8f", sc, ZR, z0=ZR + ROOF_D * tr * sc, edge=GREEN)
    FG.save(fig, "fig4_roof.png")

def fig5():
    fig = plt.figure(figsize=(8.8, 11.6))
    fig.text(0.5, 0.985, "3D GROUND-BEAM PLAN : COMBINED LOADS (kg/m)", ha="center", va="top", fontsize=11, weight="bold")
    for k, (ttl, fd, fl, c, e) in enumerate([("(a) Service  DL + LL", 1.0, 1.0, "#f6b07f", ORANGE), ("(b) Factored  " + FCT, KD, KL, "#b3a4ef", VIOLET)]):
        ax = fig.add_axes([0, 0.47 * (1 - k) - 0.02, 1, 0.56], projection="3d")
        fig.text(0.05, 0.47 * (1 - k) + 0.475, ttl, fontsize=9.5, weight="bold", color=e)
        fence_base(ax, F)
        for l in LINES:
            if l["level"] != F: continue
            segs = merge_segments([(a, b, fd * w) for (a, b, w, *r) in l["D"]] + [(a, b, fl * w) for (a, b, w, *r) in l["L"]])
            fence(ax, l, segs, c, 1.1 / 4000, ZF, edge=e)
            pm = {}
            for (xp, P, src) in l["PD"]:
                PL = [p[1] for p in l["PL"] if p[2] == src][0]; pm[round(xp, 3)] = pm.get(round(xp, 3), 0) + fd * P + fl * PL
            for xp, Pt in pm.items():
                x, y = FG.line_xy(l, xp)
                ax.quiver(x, y, ZF + 1.9, 0, 0, -1.9, color=RED, lw=1.6, arrow_length_ratio=0.1, zorder=20)
                ax.text(x, y, ZF + 1.95, "P = {:,.0f} kg".format(Pt), color=RED, fontsize=6.5, weight="bold", ha="center", va="bottom",
                        bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=RED, lw=0.5), zorder=41)
    fig.legend([Patch(fc="#f6b07f", ec=ORANGE), Patch(fc="#b3a4ef", ec=VIOLET), Line2D([0], [0], color=RED, lw=2)],
               ["Service DL+LL (kg/m)", "Factored " + FCT2 + " (kg/m)", "Point load from secondary beam (kg)"], loc="lower center", ncol=3, fontsize=7.5, bbox_to_anchor=(0.5, 0.005))
    FG.save(fig, "fig5_combo.png")


# ======================================================================= PROJECT-SPECIFIC OVERRIDES (steel roof, slabs, 3D model)
from roofgeom import ROOF_GEOM as RG_, zpt as ZPT_, MEM as RMEM_
RIDGES = RG_["ridges"]
def roof_outline():
    o = RG_["outline"]; return [list(o) + [o[0]]] if o else []
HIPS = RG_["hips_all"]

def fig4():
    fig, ax = fence_fig("3D ROOF-BEAM PLAN : ROOF DL + LL ON RC ROOF BEAMS RB (kg/m, service)",
        [("#9a9a9a", "#555555", "Roof DL + beam self-weight (lower band)"), ("#7fcf8f", GREEN, "Roof LL 50 kg/m² × tributary (upper band) — label: DL / LL"),
         ("#f6a3a3", RED, "Point load from ridge post CS / king-post truss (DL+LL, kg)")],
        "แถบเทา = น้ำหนักคงที่หลังคา (วัสดุมุง+แป+จันทัน %.1f กก./ตร.ม. ระนาบราบ) + น้ำหนักคาน , แถบเขียว = น้ำหนักจร , ลูกศรแดง = แรงจากดั้ง/โครงขื่อ" % ROOF_D)
    fence_base(ax, Rf, col_up=1.6); sc = 1.1 / 1500
    for x0, y0_ in RIDGES:
        ax.plot([x0[0], y0_[0]], [x0[1], y0_[1]], [ZR + 1.2] * 2, color="#c96a2a", lw=1.4, ls=(0, (5, 3)), zorder=3)
    for l in LINES:
        if l["level"] != Rf: continue
        segD = merge_segments([(a, b, w) for (a, b, w, *r) in l["D"]])
        segL = merge_segments([(a, b, w) for (a, b, w, *r) in l["L"]])
        fence(ax, l, segD, "#9a9a9a", sc, ZR, edge="#555555", alpha=0.5, label=False)
        # LL band on top of the DL band piecewise ; one label "DL / LL" per segment
        for (a, b, w) in segL:
            m = (a + b) / 2; wd = sum(w_ for (a_, b_, w_) in segD if a_ <= m <= b_)
            fence(ax, l, [(a, b, w)], "#7fcf8f", sc, ZR, z0=ZR + wd * sc, edge=GREEN, label=False)
        for (a, b, wd) in segD:
            if b - a < 0.35: continue
            m = (a + b) / 2; wl = sum(w_ for (a_, b_, w_) in segL if a_ <= m <= b_)
            xm, ym = FG.line_xy(l, m)
            ax.text(xm, ym, ZR + (wd + wl) * sc + 0.06, "{:,.0f} / {:,.0f}".format(wd, wl) if wl else "{:,.0f}".format(wd), fontsize=6.0, ha="center", va="bottom",
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#555555", lw=0.5, alpha=0.95), zorder=40)
    for (lid, pos, PD, PL, src, d) in ROOF_PTS:
        l = LN[lid]; x, y = FG.line_xy(l, pos)
        ax.quiver(x, y, ZR + 1.5, 0, 0, -1.5, color=RED, lw=1.5, arrow_length_ratio=0.12, zorder=20)
        ax.text(x, y, ZR + 1.55, "P = {:,.0f}".format(PD + PL), color=RED, fontsize=6.2, weight="bold", ha="center", va="bottom",
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=RED, lw=0.4), zorder=41)
    FG.save(fig, "fig4_roof.png")

def steel_figs():
    items = [("Rafter", STEEL["rafter"]["sec"]), ("Purlin", STEEL["purlin"]["sec"]), ("Ridge/Hip/Valley", STEEL["ridge"]["sec"]),
             ("Post CS", STEEL["post"]["sec"]), ("Truss TR", STEEL["truss"]["sec"]), ("Plate (อเส)", STEEL["plate"]["sec"])]
    fig, axs = plt.subplots(1, len(items), figsize=(10, 2.6))
    for ax, (nm, (B, H, t)) in zip(axs, items):
        B, H, t = B * 10, H * 10, t * 10; k = 2.5
        ax.add_patch(FancyBboxPatch((0, 0), B, H, boxstyle="round,pad=0,rounding_size=%.1f" % (2 * t), fc="#5b6770", ec="#2f363b", lw=1))
        ax.add_patch(FancyBboxPatch((t * k, t * k), B - 2 * t * k, H - 2 * t * k, boxstyle="round,pad=0,rounding_size=%.1f" % t, fc="white", ec="#2f363b", lw=0.6))
        ax.annotate("", (0, -10), (B, -10), arrowprops=dict(arrowstyle="<->", color=INK2, lw=0.6)); ax.text(B / 2, -24, "%d" % B, ha="center", fontsize=7, color=INK2)
        ax.annotate("", (-10, 0), (-10, H), arrowprops=dict(arrowstyle="<->", color=INK2, lw=0.6)); ax.text(-15, H / 2, "%d" % H, ha="right", va="center", fontsize=7, color=INK2)
        ax.set_xlim(-45, 130); ax.set_ylim(-35, 125); ax.set_aspect("equal"); ax.axis("off")
        ax.set_title("%s\n□%dx%dx%.1f" % (nm, H, B, t), fontsize=8, loc="center", color=INK)
    fig.tight_layout(); FG.save(fig, "steel_secs.png")

def slab_figs():
    S1r = SLAB_RES["S1"] or dict(S=3.0, gov="-")          # no S1 in the model: a nominal 3 m strip (picture only, not used in the book)
    fig, ax = plt.subplots(figsize=(7.5, 2.4))
    Lx = S1r["S"]; t = 0.10
    ax.add_patch(Rectangle((0, 0), Lx, t, fc=CONC, ec="#555555"))
    for xx in (-0.2, Lx): ax.add_patch(Rectangle((xx, -0.30), 0.2, 0.40, fc="#d0d0d0", ec="#555555"))
    ax.plot([0.0, Lx], [0.03, 0.03], color=STEEL_C, lw=1.5)
    for xx in np.arange(0.05, Lx, 0.2): ax.add_patch(Circle((xx, 0.045), 0.006, color=STEEL_C))
    ax.plot([-0.1, Lx / 4], [0.075, 0.075], color=STEEL_C, lw=1.5); ax.plot([Lx - Lx / 4, Lx + 0.1], [0.075, 0.075], color=STEEL_C, lw=1.5)
    ax.text(Lx / 2, 0.14, "S1  t = %g cm  RB9@%.2f bottom both ways + RB9@%.2f top at edges L/4  (governing %s, S = %.2f m)" % (SLAB_SEC["S1"]["t"] * 100, SLAB_SEC["S1"]["s"], SLAB_SEC["S1"]["s"], S1r["gov"], Lx), ha="center", fontsize=7.2)
    ax.set_aspect("equal"); ax.axis("off"); ax.set_xlim(-0.3, Lx + 0.3); ax.set_ylim(-0.35, 0.2)
    FG.save(fig, "slab_S1.png")
    fig, ax = plt.subplots(figsize=(7.5, 2.3))
    Lx = SLAB_RES["PS"]["Lmax"] or 3.0
    for xx in np.arange(0, Lx, 0.35): ax.add_patch(Rectangle((xx, 0), 0.34, 0.05, fc="#fbe3a6", ec="#7a6a3a", lw=0.5))
    ax.add_patch(Rectangle((0, 0.05), Lx, 0.05, fc=CONC, ec="#555555"))
    ax.plot([0, Lx], [0.075, 0.075], color=STEEL_C, lw=1, ls="--")
    for xx in (-0.25, Lx): ax.add_patch(Rectangle((xx, -0.35), 0.25, 0.45, fc="#d0d0d0", ec="#555555"))
    ax.text(Lx / 2, 0.15, "PS: precast plank 5 cm + topping 5 cm + wire mesh Ø4 mm @0.15 m (max span %.2f m)" % Lx, ha="center", fontsize=7.5)
    ax.set_aspect("equal"); ax.axis("off"); ax.set_xlim(-0.3, Lx + 0.3); ax.set_ylim(-0.4, 0.22)
    FG.save(fig, "slab_PS.png")

# viewer palette (viewer_tpl.html LAYERS) so the report pictures look like the 3D model page
VC = dict(ftg="#bdbdb8", ped="#8a8a85", col="#6b6b67", gb="#e07a3f", rb="#3d7ab8", mid="#41ab5d", steel="#a63603", pile="#8d6e63",
          plank="#f2d16b", twoway="#9ecae1", ground="#d6d6d2", cant="#8fd19e", grid="#999999", bg="#fafaf8", edge="#222222")
def _shade(hexc, nrm, light=(-0.45, -0.55, 0.85)):
    """Lambert-like face shading: hemisphere ambient + one sun (as in the viewer)"""
    import matplotlib.colors as mc
    r, g, b = mc.to_rgb(hexc); n = np.array(nrm, float); n = n / (np.linalg.norm(n) or 1); L_ = np.array(light, float); L_ = L_ / np.linalg.norm(L_)
    k = 0.74 + 0.30 * max(0.0, float(n @ L_)) + 0.04 * n[2]
    return (min(1, r * k), min(1, g * k), min(1, b * k))
def _grid_bubbles(ax, z, pad=1.6, fs=9):
    """grid lines (dashed) with bubbles at BOTH ends -> the drawing stays centred"""
    for k, v in X.items():
        ax.plot([v, v], [EY0 - pad + 0.5, EY1 + pad - 0.5], [z, z], color=VC["grid"], lw=0.5, ls=(0, (5, 3)), zorder=0.5)
        for yy in (EY0 - pad, EY1 + pad): ax.text(v, yy, z, k, color="#b2182b", fontsize=fs, weight="bold", ha="center", va="center", zorder=30,
                                                  bbox=dict(boxstyle="circle,pad=0.25", fc="white", ec="#b2182b", lw=0.7))
    for k, v in Y.items():
        ax.plot([EX0 - pad + 0.5, EX1 + pad - 0.5], [v, v], [z, z], color=VC["grid"], lw=0.5, ls=(0, (5, 3)), zorder=0.5)
        for xx in (EX0 - pad, EX1 + pad): ax.text(xx, v, z, k, color="#b2182b", fontsize=fs, weight="bold", ha="center", va="center", zorder=30,
                                                  bbox=dict(boxstyle="circle,pad=0.25", fc="white", ec="#b2182b", lw=0.7))

def strap_figs():
    """strap footing (ฐานคานเชื่อม) per edge column: PLAN (property line, edge footing set back e, interior footing, strap, chain dims) ;
    BMD / SFD of the rigid strap (factored, incl. self weight) ; LONG SECTION with top (hogging) bars hooked at the property-line end, bottom bars,
    RB9 stirrups, both footings, and the strap cross-section"""
    RC = dict(top="#d62728", bot="#1f77b4", st="#ff7f0e", conc="#e4e4e0")
    for S in STRAPS:
        c1 = [x for x in COLUMNS if x["id"] == S["frm"]][0]; c2 = [x for x in COLUMNS if x["id"] == S["to"]][0]
        f1 = [x for x in FOOT if x["id"] == S["frm"]][0]; f2 = [x for x in FOOT if x["id"] == S["to"]][0]
        ax_ = S["ax"]; cd, l, e = S["cdist"], S["l"], S["e"]
        a1 = f1["B"] if ax_ == "x" else f1["L"]; w1 = f1["L"] if ax_ == "x" else f1["B"]; a2 = f2["B"] if ax_ == "x" else f2["L"]; w2 = f2["L"] if ax_ == "x" else f2["B"]
        b1p = (c1["psec"]["b"] if ax_ == "x" else c1["psec"]["h"]) / 100; w1p = (c1["psec"]["h"] if ax_ == "x" else c1["psec"]["b"]) / 100
        b2p = (c2["psec"]["b"] if ax_ == "x" else c2["psec"]["h"]) / 100; w2p = (c2["psec"]["h"] if ax_ == "x" else c2["psec"]["b"]) / 100
        x1c, x2c, xf1 = cd, cd + l, cd + e
        fig = plt.figure(figsize=(9.2, 9.6)); gs = fig.add_gridspec(3, 2, height_ratios=[0.62, 0.8, 1.0], width_ratios=[1, 1], hspace=0.42, wspace=0.22)
        # --- plan
        ax = fig.add_subplot(gs[0, :]); ax.set_aspect("equal"); ax.axis("off"); ax.set_title("แปลนฐานคานเชื่อม SB-%s : เสา %s (ริมแนวเขต) → เสา %s" % (S["frm"], S["frm"], S["to"]))
        ax.add_patch(Rectangle((xf1 - a1 / 2, -w1 / 2), a1, w1, fc=CONC, ec=CONC_E, lw=1.0, zorder=2))
        ax.add_patch(Rectangle((x2c - a2 / 2, -w2 / 2), a2, w2, fc=CONC, ec=CONC_E, lw=1.0, zorder=2))
        ax.add_patch(Rectangle((x1c, -S["b"] / 2), l, S["b"], fc="#cfcfcb", ec="#555", lw=0.8, zorder=3))
        for xc, bb, ww in ((x1c, b1p, w1p), (x2c, b2p, w2p)): ax.add_patch(Rectangle((xc - bb / 2, -ww / 2), bb, ww, fc="#8f8f8f", ec="#333", lw=1, zorder=4))
        for ff, xo in ((f1, xf1), (f2, x2c)):
            for px, py in ff.get("piles", []):
                pa, pw = (px, py) if ax_ == "x" else (py, px); bp = ff.get("pD", 0.26)
                ax.add_patch(Rectangle((xo + S["sg"] * pa - bp / 2, pw - bp / 2), bp, bp, fc="#9dbfe0", ec="#1b3f66", lw=0.7, ls="--", zorder=3.6, alpha=0.9))
        W_ = max(w1, w2) / 2 + 0.35
        ax.plot([0, 0], [-W_, W_], color="#c62828", lw=1.3, ls=(0, (8, 2, 1.5, 2)), zorder=6); ax.text(-0.04, W_ - 0.02, "แนวเขตที่ดิน", color="#c62828", ha="right", va="top", fontsize=7)
        ax.text(xf1, -w1 / 2 - 0.08, "ฐาน %s %.2f×%.2f×%.2f" % (f1["type"], f1["B"], f1["L"], f1["t"]), ha="center", va="top", fontsize=6.8)
        ax.text(x2c, -w2 / 2 - 0.08, "ฐาน %s %.2f×%.2f×%.2f" % (f2["type"], f2["B"], f2["L"], f2["t"]), ha="center", va="top", fontsize=6.8)
        ax.text((x1c + x2c) / 2, S["b"] / 2 + 0.05, "คานเชื่อม %.0f×%.0f ซม." % (S["b"] * 100, S["h"] * 100), ha="center", va="bottom", fontsize=7, bbox=BOX, zorder=7)
        yd = W_ + 0.35
        for k_, (a, b, tx) in enumerate(((0, x1c, "%.2f" % cd), (x1c, xf1, "e %.2f" % e), (x1c, x2c, "l %.2f" % l))):
            yy = yd + 0.3 * k_
            ax.annotate("", (a, yy), (b, yy), arrowprops=dict(arrowstyle="<|-|>", color=INK2, lw=0.6, mutation_scale=6, shrinkA=0, shrinkB=0))
            ax.text(b + 0.05 if b - a < 0.8 else (a + b) / 2, yy, tx, va="center", ha="left" if b - a < 0.8 else "center", fontsize=6.8, color=INK2, bbox=dict(fc="white", ec="none", pad=0.4))
        ax.set_xlim(-0.6, x2c + a2 / 2 + 0.5); ax.set_ylim(-W_ - 0.4, yd + 0.75)
        if S["sg"] < 0: ax.invert_xaxis()
        # --- BMD / SFD
        xs = np.array(S["xs"]); M = np.array(S["M"]); V = np.array(S["V"])
        for k, (arr, ttl, col, un) in enumerate(((M, "BMD (%s) กก.-ม." % FCT, BLUE, "M"), (V, "SFD (%s) กก." % FCT, ORANGE, "V"))):
            axd = fig.add_subplot(gs[1, k]); axd.fill_between(xs, 0, arr, color=col, alpha=0.25, lw=0); axd.plot(xs, arr, color=col, lw=1.2); axd.axhline(0, color=INK2, lw=0.6)
            axd.set_title(ttl); axd.set_xlabel("ระยะจากแนวเขต (ม.)")
            for xv_, lb in ((x1c, S["frm"]), (x2c, S["to"])): axd.axvline(xv_, color="#999", lw=0.5, ls=":"); axd.text(xv_, axd.get_ylim()[1], lb, fontsize=6.5, ha="center", va="bottom", color=INK2)
            i = int(np.argmax(np.abs(arr))); axd.annotate("%s %s" % (un, "{:,.0f}".format(arr[i])), (xs[i], arr[i]), xytext=(6, -10 if arr[i] < 0 else 6), textcoords="offset points", fontsize=6.8, bbox=BOX)
            if k == 0: axd.invert_yaxis()
        # --- long section + strap cross-section
        ax = fig.add_subplot(gs[2, 0:2]); ax.set_aspect("equal"); ax.axis("off"); ax.set_title("รูปตัดตามแนวคานเชื่อม (ฐาน + คาน) และหน้าตัดคาน")
        t1, t2, h = f1["t"], f2["t"], S["h"]; ztop = t1; cv = 0.04
        ax.add_patch(Rectangle((0, 0), a1, t1, fc=CONC, ec=CONC_E, lw=1, zorder=2)); ax.add_patch(Rectangle((x2c - a2 / 2, t1 - t2), a2, t2, fc=CONC, ec=CONC_E, lw=1, zorder=2))
        ax.add_patch(Rectangle((0, 0), x2c, h, fc="#d7d7d3", ec="#555", lw=0.9, zorder=2.2, alpha=0.85))
        hp_ = 0.45
        for xc, bb in ((x1c, b1p), (x2c, b2p)): ax.add_patch(Rectangle((xc - bb / 2, max(ztop, h)), bb, hp_, fc="#bdbdbd", ec="#3a3a3a", lw=1, zorder=2.4))
        for xa_, wa_, zb_ in ((0, a1, 0), (x2c - a2 / 2, a2, t1 - t2)):
            ax.add_patch(Rectangle((xa_, zb_ - 0.05), wa_, 0.05, fc="#d9d9d9", ec="#999", lw=0.3)); ax.add_patch(Rectangle((xa_, zb_ - 0.10), wa_, 0.05, fc="#f2e6c4", ec="#b9a66d", lw=0.3))
        ax.plot([0, 0], [-0.25, max(ztop, h) + hp_ + 0.15], color="#c62828", lw=1.2, ls=(0, (8, 2, 1.5, 2)))
        zt_b = h - cv - 0.009 - S["db_top"] / 2000; zb_b = MAT["cover_ftg"] / 100 + 0.009 + S["db_bot"] / 2000; xe_ = x2c + 0.30; x0b = 0.075
        hk = 12 * S["db_top"] / 1000
        ax.plot([x0b, x0b, xe_], [zt_b - hk, zt_b, zt_b], color=RC["top"], lw=1.8, zorder=5)
        ax.plot([x0b, xe_], [zb_b, zb_b], color=RC["bot"], lw=1.6, zorder=5)
        for xx in np.arange(x1c + 0.05, x2c - 0.05, S["s_st"] / 100): ax.plot([xx, xx], [zb_b - 0.01, zt_b + 0.01], color=RC["st"], lw=0.6, zorder=4)
        ax.text(x1c + l * 0.35, zt_b + 0.06, "บน %d-DB%d (รับโมเมนต์ลบ) ยาวตลอด งอฉาก 12db ที่ปลายแนวเขต" % (S["n_top"], S["db_top"]), color=RC["top"], fontsize=6.8, ha="center", va="bottom", bbox=BOX, zorder=8)
        ax.text(x1c + l * 0.65, zb_b + 0.05, "ล่าง %d-DB%d" % (S["n_bot"], S["db_bot"]), color=RC["bot"], fontsize=6.8, ha="center", va="bottom", bbox=BOX, zorder=8)
        ax.text(x1c + l * 0.5, -0.20, "ปลอก RB%d @%.2f ม. ตลอดช่วง ; ท้องคานเสมอท้องฐานขอบ ; หลังฐานที่ระดับ %.2f ม." % (S["st_db"], S["s_st"] / 100, GEO["ftg_base"] + GEO["ftg_t"]), color=RC["st"], fontsize=6.8, ha="center", va="top")
        # cross-section inset at the right
        ox0 = x2c + a2 / 2 + 0.6; bb_, hh_ = S["b"], S["h"]
        ax.add_patch(Rectangle((ox0, 0), bb_, hh_, fc="#d7d7d3", ec="#333", lw=1, zorder=2))
        ax.add_patch(Rectangle((ox0 + cv, cv), bb_ - 2 * cv, hh_ - 2 * cv, fc="none", ec=RC["st"], lw=1.0, zorder=3))
        for n_, d_, zz, cc in ((S["n_top"], S["db_top"], hh_ - cv - 0.009 - S["db_top"] / 2000, RC["top"]), (S["n_bot"], S["db_bot"], cv + 0.009 + S["db_bot"] / 2000, RC["bot"])):
            for xx in np.linspace(ox0 + cv + 0.009 + d_ / 2000, ox0 + bb_ - cv - 0.009 - d_ / 2000, n_): ax.add_patch(Circle((xx, zz), max(d_ / 2000, 0.007), fc=cc, ec="none", zorder=4))
        ax.text(ox0 + bb_ / 2, -0.05, "หน้าตัดคาน %.0f×%.0f ซม." % (bb_ * 100, hh_ * 100), ha="center", va="top", fontsize=6.8)
        ax.set_xlim(-0.4, ox0 + bb_ + 0.3); ax.set_ylim(-0.42, max(ztop, h) + hp_ + 0.3)
        fig.savefig("fig/strap_%s.png" % S["frm"], dpi=170, bbox_inches="tight"); plt.close(fig)

def ucs2d(ax, L=1.0):
    """UCS icon at the model origin on a 2D plan (as in the model page): X red → right, Y green → down the sheet (model y), Z blue out of the plan"""
    ax.add_patch(Rectangle((-0.09, -0.09), 0.18, 0.18, fc="none", ec="#333333", lw=0.8, zorder=40))
    ax.annotate("", (L, 0), (0, 0), arrowprops=dict(arrowstyle="-|>", color="#d62728", lw=1.6, mutation_scale=9, shrinkA=0, shrinkB=0), zorder=41)
    ax.annotate("", (0, L), (0, 0), arrowprops=dict(arrowstyle="-|>", color="#2ca02c", lw=1.6, mutation_scale=9, shrinkA=0, shrinkB=0), zorder=41)
    ax.text(L + 0.12, 0, "X", color="#d62728", fontsize=8, weight="bold", va="center", zorder=41); ax.text(0, L + 0.15, "Y", color="#2ca02c", fontsize=8, weight="bold", ha="center", va="top" if ax.yaxis_inverted() else "bottom", zorder=41)
    ax.plot([0], [0], "o", color="#1f77b4", ms=3, zorder=42); ax.text(-0.18, -0.18, "Z", color="#1f77b4", fontsize=8, weight="bold", ha="right", va="bottom" if ax.yaxis_inverted() else "top", zorder=41)
def ucs3d(ax, z0, L=1.0):
    """UCS at the model origin in the 3D pictures: X, Y, Z of the model"""
    for (dx, dy, dz), col, t in (((L, 0, 0), "#d62728", "X"), ((0, L, 0), "#2ca02c", "Y"), ((0, 0, L), "#1f77b4", "Z")):
        ax.plot([0, dx], [0, dy], [z0, z0 + dz], color=col, lw=2.2, zorder=40); ax.text(dx * 1.25, dy * 1.25, z0 + dz * 1.25, t, color=col, fontsize=8, weight="bold", zorder=41)

def model3d(only=None, fname="model3d.png"):
    if only == F: return plan_floor(fname)
    fig = plt.figure(figsize=(11, 10)); fig.patch.set_facecolor("white")
    ax = fig.add_axes([0, 0, 1, 0.94], projection="3d"); ax.computed_zorder = False; ax.set_facecolor("white")
    def box3(x1, x2, y1, y2, z1, z2, col, a=1.0, zo=2):
        V = [(x1, y1, z1), (x2, y1, z1), (x2, y2, z1), (x1, y2, z1), (x1, y1, z2), (x2, y1, z2), (x2, y2, z2), (x1, y2, z2)]
        Fi = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]; Nn = [(0, 0, -1), (0, 0, 1), (0, 1, 0), (1, 0, 0), (0, -1, 0), (-1, 0, 0)]
        # y axis is drawn inverted (plan y grows downward) -> flip normal y for the light
        ax.add_collection3d(FG.Poly3DCollection([[V[i] for i in f] for f in Fi], facecolors=[_shade(col, (n[0], -n[1], n[2])) for n in Nn],
                                                edgecolor=(0.13, 0.13, 0.13, 0.35), lw=0.3, alpha=a, zorder=zo))
    lab = dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85)
    _grid_bubbles(ax, ZF if only is None else ZR)
    if only is None:
        zt_ = GEO["ftg_base"] + GEO["ftg_t"]
        for f in FOOT:
            c = [x for x in COLUMNS if x["id"] == f["id"]][0]; B = f["B"]; L_ = f.get("L", B); ox_, oy_ = f.get("off") or (0.0, 0.0); cx_, cy_ = c["x"] + ox_, c["y"] + oy_
            box3(cx_ - B / 2, cx_ + B / 2, cy_ - L_ / 2, cy_ + L_ / 2, zt_ - f["t"], zt_, VC["ftg"])
            for px, py in f.get("piles", []):                 # pile stubs (cut) below the cap
                bp = f.get("pD", 0.26) / 2; box3(cx_ + px - bp, cx_ + px + bp, cy_ + py - bp, cy_ + py + bp, zt_ - f["t"] - 0.6, zt_ - f["t"], VC["pile"], 1.0, 1.5)
        for S_ in STRAPS:                                     # strap beams column → column, bottom at the edge footing's bottom
            c1_ = [x for x in COLUMNS if x["id"] == S_["frm"]][0]; c2_ = [x for x in COLUMNS if x["id"] == S_["to"]][0]; f1_ = [x for x in FOOT if x["id"] == S_["frm"]][0]
            hb_ = S_["b"] / 2; zb_ = zt_ - f1_["t"]
            if S_["ax"] == "x": box3(min(c1_["x"], c2_["x"]), max(c1_["x"], c2_["x"]), c1_["y"] - hb_, c1_["y"] + hb_, zb_, zb_ + S_["h"], VC["ftg"])
            else: box3(c1_["x"] - hb_, c1_["x"] + hb_, min(c1_["y"], c2_["y"]), max(c1_["y"], c2_["y"]), zb_, zb_ + S_["h"], VC["ftg"])
        for c in COLUMNS:
            bp_ = c["psec"]["b"] / 200; hp_ = c["psec"]["h"] / 200; b = c["sec"]["b"] / 200; h = c["sec"]["h"] / 200
            box3(c["x"] - bp_, c["x"] + bp_, c["y"] - hp_, c["y"] + hp_, zt_, ZF, VC["ped"])
            if c["upper"]: box3(c["x"] - b, c["x"] + b, c["y"] - h, c["y"] + h, ZF, ZR, VC["col"])
            ax.text(c["x"] + 0.2, c["y"] - 0.2, (ZR if c["upper"] else ZF) + 0.12, "%s\n%s" % (c["id"], c["type"]), fontsize=6, color="#222", zorder=22)
        for s in BEAM_SPANS:
            if s["level"] != F: continue
            l = LN[s["line"]]; bw = s["b"] / 200; h = s["h"] / 100
            if l["orient"] == "x": box3(s["x1"], s["x2"], l["fixed"] - bw, l["fixed"] + bw, ZF - h, ZF, VC["gb"], 0.82)
            else: box3(l["fixed"] - bw, l["fixed"] + bw, s["x1"], s["x2"], ZF - h, ZF, VC["gb"], 0.82)
            xm, ym = FG.line_xy(l, (s["x1"] + s["x2"]) / 2)
            ax.text(xm, ym, ZF + 0.1, s["group"], fontsize=6.3, color="#7f2704", ha="center", bbox=lab, zorder=20)
        for cb in CBEAMS:
            pts = (cb.get("g") or {}).get("pts") or []
            if len(pts) > 1:
                zc = ZF if cb["level"] == F else ZR
                ax.plot([p_[0] for p_ in pts], [p_[1] for p_ in pts], [zc] * len(pts), color=VC["gb"] if cb["level"] == F else VC["rb"], lw=4, solid_capstyle="butt", zorder=3)
        for z in SLABS:
            x1, x2 = z["x"]; y1, y2 = z["y"]; zs_ = ZF if z["kind"] != "ground" else z["top"]
            ax.add_collection3d(FG.Poly3DCollection([[(x1, y1, zs_), (x2, y1, zs_), (x2, y2, zs_), (x1, y2, zs_)]], facecolor=VC.get(z["kind"], VC["plank"]), alpha=0.85,
                                                    edgecolor=(0.3, 0.3, 0.3, 0.5), lw=0.3, zorder=1))
            ax.text((x1 + x2) / 2, (y1 + y2) / 2, ZF + 0.03, z["id"], fontsize=6.5, color="#3f007d", weight="bold", ha="center", zorder=21)
    _steel_only = only == Rf and bool(SCOPE_ROOF) and ROOF_EDIT.get("type") not in ("flat", "none") and bool(RMEM_)      # steel roof plan: steel members only (no RC beams / columns)
    for s_ in [x for x in BEAM_SPANS if x["level"] == MID and not _steel_only]:
        l = LN[s_["line"]]; bw = s_["b"] / 200; h = s_["h"] / 100; zt_ = l["z"]
        if l["orient"] == "x": box3(s_["x1"], s_["x2"], l["fixed"] - bw, l["fixed"] + bw, zt_ - h, zt_, VC["mid"], 1, 3)
        else: box3(l["fixed"] - bw, l["fixed"] + bw, s_["x1"], s_["x2"], zt_ - h, zt_, VC["mid"], 1, 3)
        xm, ym = FG.line_xy(l, (s_["x1"] + s_["x2"]) / 2)
        ax.text(xm, ym, zt_ + 0.08, "%s +%.2f" % (s_["group"], zt_), fontsize=6.3, color="#00441b", ha="center", bbox=lab, zorder=20)
    for s_ in BEAM_SPANS:
        if s_["level"] != Rf or _steel_only: continue
        l = LN[s_["line"]]; bw = s_["b"] / 200; h = s_["h"] / 100
        if l["orient"] == "x": box3(s_["x1"], s_["x2"], l["fixed"] - bw, l["fixed"] + bw, ZR - h, ZR, VC["rb"], 1, 3)
        else: box3(l["fixed"] - bw, l["fixed"] + bw, s_["x1"], s_["x2"], ZR - h, ZR, VC["rb"], 1, 3)
        xm, ym = FG.line_xy(l, (s_["x1"] + s_["x2"]) / 2)
        ax.text(xm, ym, ZR + 0.15, s_["group"] if only is None else "%s\n%s-%d" % (s_["group"], s_["line"], s_["span_no"]), fontsize=6.3, color="#08306b", ha="center", bbox=lab, zorder=20)
    if only == Rf and not _steel_only:                     # roof view: column tops as reference
        for c in COLUMNS:
            if c["upper"]: b = c["sec"]["b"] / 200; box3(c["x"] - b, c["x"] + b, c["y"] - b, c["y"] + b, ZR - 0.6, ZR, VC["col"], 1, 2)
    STEEL_ROOF_ = bool(SCOPE_ROOF) and ROOF_EDIT.get("type") not in ("flat", "none")
    if FLAT and FLAT.get("panels"):
        zt = FLAT.get("z_top", ZR); tt = FLAT["t"]
        for P_ in FLAT["panels"]:
            box3(P_["x"][0], P_["x"][1], P_["y"][0], P_["y"][1], zt - tt, zt, VC["twoway"], 0.55, 3)
            ax.text((P_["x"][0] + P_["x"][1]) / 2, (P_["y"][0] + P_["y"][1]) / 2, zt + 0.05, "%s\nt %.2f" % (P_["id"], tt), fontsize=6.5, color="#08306b", ha="center", bbox=lab, zorder=20)
        for cid, c in FLAT["cols"].items():
            if c.get("drop"): box3(c["x"] - c["drop"][0] / 2, c["x"] + c["drop"][0] / 2, c["y"] - c["drop"][1] / 2, c["y"] + c["drop"][1] / 2, zt - tt - FLAT["drop_t"], zt - tt, VC["rb"], 0.7, 3)
    for m_ in (RMEM_ if STEEL_ROOF_ else []):              # steel roof: one colour as in the viewer, width by member kind
        lw_ = {"ridge": 2.4, "hip": 1.6, "valley": 1.6, "rafter": 0.7, "purlin": 0.5, "post": 1.8, "truss": 1.0, "trusspost": 1.0, "plate": 1.8}.get(m_["kind"], 1.0)
        ax.plot([m_["a"][0], m_["b"][0]], [m_["a"][1], m_["b"][1]], [m_["a"][2], m_["b"][2]], color=VC["steel"], lw=lw_, alpha=0.95 if lw_ > 0.6 else 0.75,
                zorder=6 if lw_ > 0.6 else 4, ls="--" if m_["kind"].startswith("truss") else "-")
    ox = (roof_outline() or [[]])[0] if STEEL_ROOF_ else []
    if ox: ax.plot([p[0] for p in ox], [p[1] for p in ox], [ZPT_(ox[0])] * len(ox), color=VC["steel"], lw=0.8, ls=(0, (4, 2)), zorder=5)
    _w, _d = EX1 - EX0 + 3.2, EY1 - EY0 + 3.2
    ax.set_xlim(EX0 - 1.6, EX1 + 1.6); ax.set_ylim(EY1 + 1.6, EY0 - 1.6); ax.set_zlim(-1.3 if only is None else ZF, 6.0)
    ax.set_box_aspect((_w, _d, (7.3 if only is None else 6.0 - ZF) * max(_w, _d) / 15.1), zoom=1.3 if only is None else 1.05)
    ax.view_init(elev=55 if only else 26, azim=-122); ax.set_axis_off()
    ttl = {None: "3D structural model — footings / piles, pedestals, columns, ground beams (orange), RC roof beams (blue), slabs PS (yellow) / S1 (blue), steel roof (brown)",
           Rf: "Roof level +%.2f — %ssteel roof members (ridge / hips / valleys / rafters / purlins / posts), assumed trusses dashed" % (ZR, "RC roof beams, " if (any(x["level"] == Rf for x in BEAM_SPANS) and not _steel_only) else "")}[only]
    if _steel_only: ttl = "Roof level +%.2f — steel roof members only (ridge / hips / valleys / rafters / purlins / posts), assumed trusses dashed" % ZR
    if FLAT and FLAT.get("panels") and not STEEL_ROOF_:
        ttl = {None: "3D structural model — footings, pedestals, columns, ground beams (orange), slabs, flat-slab roof (blue) with drop panels",
               Rf: "Roof level — flat slab panels (t, drop panels) on the columns"}.get(only, ttl)
    fig.text(0.5, 0.965, ttl, fontsize=9.5, weight="bold", ha="center")
    try: ucs3d(ax, ZF if only is None else ZR)
    except Exception: pass
    FG.save(fig, fname)

def plan_floor(fname="model3d_floor.png", lev=None):
    _LV = (lev or 1) if EXPL else None          # 6D: one plan per structural level
    """2D plan of the ground-beam level: grid (bubbles both ends), columns, beams to width with mark + line-span, curved beams, slabs by kind with id"""
    W_, D_ = EX1 - EX0 + 3.4, EY1 - EY0 + 3.4
    fig, ax = plt.subplots(figsize=(10.5, 10.5 * min(1.45, max(0.55, D_ / W_)))); fig.patch.set_facecolor("white")
    pad = 1.7
    for k, v in X.items():
        ax.plot([v, v], [EY0 - pad + 0.45, EY1 + pad - 0.45], color=VC["grid"], lw=0.5, ls=(0, (8, 3, 2, 3)), zorder=0)
        for yy in (EY0 - pad, EY1 + pad): ax.text(v, yy, k, color="#b2182b", fontsize=9, weight="bold", ha="center", va="center", zorder=30, bbox=dict(boxstyle="circle,pad=0.3", fc="white", ec="#b2182b", lw=0.8))
    for k, v in Y.items():
        ax.plot([EX0 - pad + 0.45, EX1 + pad - 0.45], [v, v], color=VC["grid"], lw=0.5, ls=(0, (8, 3, 2, 3)), zorder=0)
        for xx in (EX0 - pad, EX1 + pad): ax.text(xx, v, k, color="#b2182b", fontsize=9, weight="bold", ha="center", va="center", zorder=30, bbox=dict(boxstyle="circle,pad=0.3", fc="white", ec="#b2182b", lw=0.8))
    for z in SLABS:
        if _LV and z.get("lev", 1) != _LV: continue
        x1, x2 = z["x"]; y1, y2 = z["y"]
        ax.add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1, fc=VC.get(z["kind"], VC["plank"]), ec="none", alpha=0.75, zorder=1))
        ax.text((x1 + x2) / 2, (y1 + y2) / 2, z["id"], fontsize=8, color="#3f007d", weight="bold", ha="center", va="center", zorder=12)
        if z["kind"] == "plank":                              # span direction of the planks
            if z.get("span") == "y": ax.annotate("", ((x1 + x2) / 2, y1 + 0.15), ((x1 + x2) / 2, y2 - 0.15), arrowprops=dict(arrowstyle="<->", color="#8c6d1f", lw=0.6), zorder=2)
            else: ax.annotate("", (x1 + 0.15, (y1 + y2) / 2 + 0.35), (x2 - 0.15, (y1 + y2) / 2 + 0.35), arrowprops=dict(arrowstyle="<->", color="#8c6d1f", lw=0.6), zorder=2)
    for s in BEAM_SPANS:
        if s["level"] != F or (_LV and LEV(LN[s["line"]]) != _LV): continue
        l = LN[s["line"]]; bw = max(s["b"] / 100, 0.12)
        if l["orient"] == "x": r = Rectangle((s["x1"], l["fixed"] - bw / 2), s["x2"] - s["x1"], bw)
        else: r = Rectangle((l["fixed"] - bw / 2, s["x1"]), bw, s["x2"] - s["x1"])
        r.set(fc=VC["gb"], ec="#7f2704", lw=0.5, zorder=4); ax.add_patch(r)
        xm, ym = FG.line_xy(l, (s["x1"] + s["x2"]) / 2)
        ax.text(xm, ym, "%s\n%s-%d" % (s["group"], s["line"], s["span_no"]), fontsize=6.3, color="#7f0000", ha="center", va="center", rotation=0 if l["orient"] == "x" else 90,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="#e07a3f", lw=0.4, alpha=0.95), zorder=14, linespacing=1.0)
    for cb in CBEAMS:
        pts = (cb.get("g") or {}).get("pts") or []
        if cb["level"] == F and len(pts) > 1:
            ax.plot([p_[0] for p_ in pts], [p_[1] for p_ in pts], color=VC["gb"], lw=5, solid_capstyle="butt", zorder=4)
            p_ = pts[len(pts) // 2]; ax.text(p_[0], p_[1], cb["id"], fontsize=6.5, color="#7f0000", ha="center", va="center", bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="#e07a3f", lw=0.4), zorder=14)
    for c in COLUMNS:
        if _LV and COLTOP(c["id"]) < _LV: continue
        bp_ = c["psec"]["b"] / 100; hp_ = c["psec"]["h"] / 100
        ax.add_patch(Rectangle((c["x"] - bp_ / 2, c["y"] - hp_ / 2), bp_, hp_, fc=VC["col"] if c["upper"] else VC["ped"], ec="#222", lw=0.6, zorder=8))
        ax.text(c["x"] + 0.22, c["y"] + 0.22, c["id"], fontsize=6.3, color="#222", va="top", zorder=13)
    # legend (bottom centre)
    items = [(VC["gb"], "ground beam (mark / line-span)"), (VC["col"], "column"), (VC["ped"], "pedestal only")] + \
            [(VC[k], n) for k, n in (("plank", "PS precast plank"), ("twoway", "S1 cast-in-place two-way"), ("ground", "slab on grade"), ("cant", "cantilever")) if any(z["kind"] == k for z in SLABS)]
    ax.legend(handles=[Patch(fc=c_, ec="#555", lw=0.4, label=n_) for c_, n_ in items], loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=min(4, len(items)), fontsize=7.5, frameon=False)
    swall_plan(ax)            # lift core / structural walls on the plan
    ax.set_xlim(EX0 - pad - 0.5, EX1 + pad + 0.5); ax.set_ylim(EY1 + pad + 0.5, EY0 - pad - 0.5); ax.set_aspect("equal"); ax.axis("off")
    ucs2d(ax)
    ax.set_title("Ground-beam level +%.2f — plan: beam marks (mark / line-span) and slab marks" % ZF, fontsize=10, weight="bold", loc="center")
    fig.tight_layout(); FG.save(fig, fname)
FG.slab_figs, FG.model3d = slab_figs, model3d



def footing_plan_fig(fname="ftg_plan.png", sizes=False):
    """foundation plan (แปลนฐานราก): grid with bubbles and chain dimensions, every footing to scale at its column (strap footings at their offset),
    piles (square with cross), pedestals, strap beams, label 'F?, C?' (footing type, column type)"""
    W_, D_ = EX1 - EX0 + 3.6, EY1 - EY0 + 3.6
    fig, ax = plt.subplots(figsize=(9.0, 9.0 * min(1.5, max(0.6, D_ / W_)) + 0.4)); fig.patch.set_facecolor("white"); pad = 1.8
    xs_ = sorted(X.items(), key=lambda kv: kv[1]); ys_ = sorted(Y.items(), key=lambda kv: kv[1])
    for k, v in xs_:
        ax.plot([v, v], [EY0 - pad + 0.45, EY1 + pad - 0.45], color="#9a9a9a", lw=0.5, ls=(0, (10, 3, 2, 3)), zorder=0)
        ax.text(v, EY0 - pad, k, color=INK, fontsize=9, weight="bold", ha="center", va="center", zorder=30, bbox=dict(boxstyle="circle,pad=0.3", fc="white", ec=INK, lw=0.8))
    for k, v in ys_:
        ax.plot([EX0 - pad + 0.45, EX1 + pad - 0.45], [v, v], color="#9a9a9a", lw=0.5, ls=(0, (10, 3, 2, 3)), zorder=0)
        ax.text(EX0 - pad, v, k, color=INK, fontsize=9, weight="bold", ha="center", va="center", zorder=30, bbox=dict(boxstyle="circle,pad=0.3", fc="white", ec=INK, lw=0.8))
    def dim(p0, p1, at, horiz, txt, fs=7.2):
        P0, P1 = ((p0, at), (p1, at)) if horiz else ((at, p0), (at, p1))
        ax.annotate("", P0, P1, arrowprops=dict(arrowstyle="|-|", color=INK2, lw=0.6, mutation_scale=3, shrinkA=0, shrinkB=0))
        if horiz: ax.text((p0 + p1) / 2, at - 0.05, txt, ha="center", va="bottom", fontsize=fs, color=INK2)
        else: ax.text(at - 0.05, (p0 + p1) / 2, txt, ha="right", va="center", rotation=90, fontsize=fs, color=INK2)
    xv = [v for _, v in xs_]; yv = [v for _, v in ys_]
    for a, b in zip(xv[:-1], xv[1:]): dim(a, b, EY0 - 0.75, True, "%.2f" % (b - a))
    if len(xv) > 2: dim(xv[0], xv[-1], EY0 - 1.15, True, "%.2f" % (xv[-1] - xv[0]), 7.6)
    for a, b in zip(yv[:-1], yv[1:]): dim(a, b, EX0 - 0.75, False, "%.2f" % (b - a))
    if len(yv) > 2: dim(yv[0], yv[-1], EX0 - 1.15, False, "%.2f" % (yv[-1] - yv[0]), 7.6)
    CB = {c["id"]: c for c in COLUMNS}
    for S_ in (globals().get("STRAPS") or []):            # strap beams (dashed)
        c1, c2 = CB.get(S_["frm"]), CB.get(S_["to"])
        if not (c1 and c2): continue
        dx, dy = c2["x"] - c1["x"], c2["y"] - c1["y"]; L_ = math.hypot(dx, dy) or 1; nx, ny = -dy / L_ * S_["b"] / 2, dx / L_ * S_["b"] / 2
        ax.add_patch(Polygon([(c1["x"] + nx, c1["y"] + ny), (c2["x"] + nx, c2["y"] + ny), (c2["x"] - nx, c2["y"] - ny), (c1["x"] - nx, c1["y"] - ny)], closed=True, fc="#f3e6d0", ec="#8a6d3b", lw=0.7, ls="--", zorder=2))
        ax.text((c1["x"] + c2["x"]) / 2, (c1["y"] + c2["y"]) / 2, "SB-" + S_["frm"], fontsize=6, color="#8a6d3b", ha="center", va="center", zorder=6, bbox=dict(fc="white", ec="none", pad=0.4))
    pb = LOAD.get("pile_b", 0.26)
    for f in FOOT:
        c = CB.get(f["id"]);
        if not c: continue
        o_ = f.get("off") or (0.0, 0.0); cx, cy = c["x"] + o_[0], c["y"] + o_[1]
        ol = f.get("outline") or [(-f["B"] / 2, -f.get("L", f["B"]) / 2), (f["B"] / 2, -f.get("L", f["B"]) / 2), (f["B"] / 2, f.get("L", f["B"]) / 2), (-f["B"] / 2, f.get("L", f["B"]) / 2)]
        ax.add_patch(Polygon([(cx + p[0], cy + p[1]) for p in ol], closed=True, fc="#eef2f7", ec="#2b3a55", lw=0.9, zorder=3))
        if f["kind"] == "pile":
            for p in f.get("piles", []):
                px, py = cx + p[0], cy + p[1]; h_ = pb / 2
                ax.add_patch(Rectangle((px - h_, py - h_), pb, pb, fc="white", ec="#555", lw=0.6, zorder=4))
                ax.plot([px - h_, px + h_], [py - h_, py + h_], color="#555", lw=0.5, zorder=4); ax.plot([px - h_, px + h_], [py + h_, py - h_], color="#555", lw=0.5, zorder=4)
        b_, h_ = c["psec"]["b"] / 100, c["psec"]["h"] / 100
        ax.add_patch(Rectangle((c["x"] - b_ / 2, c["y"] - h_ / 2), b_, h_, fc="#333", ec="#000", lw=0.5, zorder=5))
        ys_l = [cy + p[1] for p in ol]; xs_l = [cx + p[0] for p in ol]
        ax.text(min(xs_l), min(ys_l) - 0.08, "%s , %s" % (f["type"], c.get("ptype") or c.get("type")), fontsize=7.4, weight="bold", color=INK, ha="left", va="bottom", zorder=8)
        if sizes:                                      # summary plan: designed size of every footing (B × L × t, piles or bearing)
            sz_ = "%.2f×%.2f×%.2f" % (f["B"], f.get("L", f["B"]), f.get("t", 0)) + (" ; %d ต้น" % len(f.get("piles") or []) if f["kind"] == "pile" else "") + \
                  ("\n%d-DB%d × %d-DB%d" % (f["n"], f["db"], f.get("ny") or f["n"], f["db"]) if f.get("n") and f.get("db") else "")
            ax.text(min(xs_l), max(ys_l) + 0.06, sz_, fontsize=5.8, color="#2b3a55", ha="left", va="top", zorder=8)
    swall_plan(ax, ftg=True, pile_b=pb)
    ax.set_xlim(EX0 - pad - 0.5, EX1 + pad + 0.5); ax.set_ylim(EY1 + pad + 0.5, EY0 - pad - 0.5); ax.set_aspect("equal"); ax.axis("off")
    ft_ = sorted(set(f["type"] for f in FOOT))
    ax.set_title("แปลนฐานราก (FOUNDATION PLAN) — ฐาน %d ตำแหน่ง, ชนิด %s ; ป้าย = ชนิดฐาน , ชนิดตอม่อ ; □ = เสาเข็ม" % (len(FOOT), ", ".join(ft_)) + (" ; FL = ฐานแกนลิฟต์/ผนัง" if (globals().get("SWALL") or {}).get("on") else ""), fontsize=9.5, color=INK)
    try:                                              # UCS in the free top-left corner (between the grid bubbles), X right, Y down the sheet as in the model
        ox_, oy_ = EX0 - pad, EY0 - pad; L_ = 0.9
        ax.add_patch(Rectangle((ox_ - 0.09, oy_ - 0.09), 0.18, 0.18, fc="none", ec="#333", lw=0.8, zorder=40))
        ax.annotate("", (ox_ + L_, oy_), (ox_, oy_), arrowprops=dict(arrowstyle="-|>", color="#d62728", lw=1.6, mutation_scale=9, shrinkA=0, shrinkB=0), zorder=41)
        ax.annotate("", (ox_, oy_ + L_), (ox_, oy_), arrowprops=dict(arrowstyle="-|>", color="#2ca02c", lw=1.6, mutation_scale=9, shrinkA=0, shrinkB=0), zorder=41)
        ax.text(ox_ + L_ + 0.12, oy_, "X", color="#d62728", fontsize=8, weight="bold", va="center"); ax.text(ox_, oy_ + L_ + 0.12, "Y", color="#2ca02c", fontsize=8, weight="bold", ha="center", va="top")
        ax.text(ox_ - 0.15, oy_ - 0.15, "Z", color="#1f77b4", fontsize=8, weight="bold", ha="right", va="bottom")
    except Exception: pass
    fig.tight_layout(); FG.save(fig, fname)

def slab_transfer_fig():
    """2D plan: slab -> beam load path, drawn from the same data and rules as the model page (viewer buildTransfer):
    beams = actual spans (BEAM_SPANS, to width), curved beams + segment slab, grid from the model extents (bubbles both ends)"""
    from matplotlib.patches import FancyArrowPatch
    W_, D_ = EX1 - EX0 + 3.4, EY1 - EY0 + 3.4
    fig, ax = plt.subplots(figsize=(9.0, 9.0 * min(1.5, max(0.6, D_ / W_)) + 0.6)); fig.patch.set_facecolor("white")
    C1, C2 = "#d95f02", "#2171b5"; pad = 1.7
    for k, v in X.items():
        ax.plot([v, v], [EY0 - pad + 0.45, EY1 + pad - 0.45], color="#bbbbbb", lw=0.5, ls=(0, (8, 3, 2, 3)), zorder=0)
        for yy in (EY0 - pad, EY1 + pad): ax.text(v, yy, k, color="#b2182b", fontsize=9, weight="bold", ha="center", va="center", zorder=30, bbox=dict(boxstyle="circle,pad=0.3", fc="white", ec="#b2182b", lw=0.8))
    for k, v in Y.items():
        ax.plot([EX0 - pad + 0.45, EX1 + pad - 0.45], [v, v], color="#bbbbbb", lw=0.5, ls=(0, (8, 3, 2, 3)), zorder=0)
        for xx in (EX0 - pad, EX1 + pad): ax.text(xx, v, k, color="#b2182b", fontsize=9, weight="bold", ha="center", va="center", zorder=30, bbox=dict(boxstyle="circle,pad=0.3", fc="white", ec="#b2182b", lw=0.8))
    for s_ in BEAM_SPANS:
        if s_["level"] != F: continue
        l = LN[s_["line"]]; bw = max(s_["b"] / 100, 0.12)
        r = Rectangle((s_["x1"], l["fixed"] - bw / 2), s_["x2"] - s_["x1"], bw) if l["orient"] == "x" else Rectangle((l["fixed"] - bw / 2, s_["x1"]), bw, s_["x2"] - s_["x1"])
        r.set(fc="#5a5a5a", ec="#333", lw=0.4, zorder=3); ax.add_patch(r)
    for c in COLUMNS:
        b = c["psec"]["b"] / 100; h = c["psec"]["h"] / 100; ax.add_patch(Rectangle((c["x"] - b / 2, c["y"] - h / 2), b, h, fc="#6b6b67", ec="#222", zorder=4))
    def arr(x0, y0, x1, y1, col):
        if np.hypot(x1 - x0, y1 - y0) < 0.12: return
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=9, color=col, lw=1.0, zorder=5))
    def label(x, y, t, col):
        ax.text(x, y, t, ha="center", va="center", fontsize=6.6, color=col, weight="bold", zorder=7, bbox=dict(boxstyle="round,pad=0.18", fc="white", ec=col, lw=0.5, alpha=0.92))
    def ldlab(x, y, head_, col, qd_, ql_, small_=False):
        """slab label: header just above (x, y), loads DL / SDL / LL (kg/m², − = down) just below — offsets in points, scale-free"""
        fs_ = 5.6 if small_ else 6.6
        ax.annotate(head_, (x, y), xytext=(0, 1.5), textcoords="offset points", ha="center", va="bottom", fontsize=fs_, color=col, weight="bold", zorder=7,
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=col, lw=0.5, alpha=0.92))
        ax.annotate("DL : %.1f\nSDL : %.1f\nLL : %.1f" % (-SLAB_DL, -(qd_ - SLAB_DL), -ql_), (x, y), xytext=(0, -2.5), textcoords="offset points", ha="center", va="top", fontsize=fs_, color="#c00000", zorder=7, linespacing=1.1,
                    bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="#c00000", lw=0.4, alpha=0.9))
    ins = 0.12
    for z in SLABS:
        x1, x2 = z["x"]; y1, y2 = z["y"]; xm, ym = (x1 + x2) / 2, (y1 + y2) / 2; Sx, Sy = x2 - x1, y2 - y1
        if z["kind"] == "ground":
            ax.add_patch(Rectangle((x1, y1), Sx, Sy, fc=VC["ground"], ec="none", hatch="..", zorder=1)); label(xm, ym, "%s\nพื้นวางบนดิน\n(ไม่ลงคาน)" % z["id"], "#555"); continue
        if z["kind"] == "plank": one, sdir, m = True, z["span"], None
        else:
            S, Lg = min(Sx, Sy), max(Sx, Sy); m = S / Lg; one = m < 0.5; sdir = "y" if Sy <= Sx else "x"
        col = C1 if one else C2
        ax.add_patch(Rectangle((x1, y1), Sx, Sy, fc=VC["plank"] if z["kind"] == "plank" else VC["twoway"], ec="none", alpha=0.55, zorder=1))
        if one:
            if sdir == "x":
                ax.plot([xm, xm], [y1 + 0.05, y2 - 0.05], color=col, lw=0.8, ls=(0, (4, 3)), zorder=4)
                n = max(2, round(Sy / 1.1))
                for i in range(n): y = y1 + Sy * (i + 0.5) / n; arr(xm - 0.05, y, x1 + ins, y, col); arr(xm + 0.05, y, x2 - ins, y, col)
            else:
                ax.plot([x1 + 0.05, x2 - 0.05], [ym, ym], color=col, lw=0.8, ls=(0, (4, 3)), zorder=4)
                n = max(2, round(Sx / 1.1))
                for i in range(n): x = x1 + Sx * (i + 0.5) / n; arr(x, ym - 0.05, x, y1 + ins, col); arr(x, ym + 0.05, x, y2 - ins, col)
            lab = "%s\nทางเดียว ↔ %s" % (z["id"], sdir.upper()) + ("" if m is None else "\nm = %.2f" % m)
        else:
            S = min(Sx, Sy)
            if sdir == "y":
                ra, rb = x1 + S / 2, x2 - S / 2
                ax.plot([x1, ra, x1], [y1, ym, y2], color=col, lw=0.9, zorder=4); ax.plot([x2, rb, x2], [y1, ym, y2], color=col, lw=0.9, zorder=4); ax.plot([ra, rb], [ym, ym], color=col, lw=0.9, zorder=4)
                for x in ([ra + 0.05, xm, rb - 0.05] if rb - ra > 0.5 else [xm]): arr(x, ym - 0.08, x, y1 + ins, col); arr(x, ym + 0.08, x, y2 - ins, col)
                arr(ra - 0.1, ym, x1 + ins, ym, col); arr(rb + 0.1, ym, x2 - ins, ym, col)
            else:
                ra, rb = y1 + S / 2, y2 - S / 2
                ax.plot([x1, xm, x2], [y1, ra, y1], color=col, lw=0.9, zorder=4); ax.plot([x1, xm, x2], [y2, rb, y2], color=col, lw=0.9, zorder=4); ax.plot([xm, xm], [ra, rb], color=col, lw=0.9, zorder=4)
                for y in ([ra + 0.05, ym, rb - 0.05] if rb - ra > 0.5 else [ym]): arr(xm - 0.08, y, x1 + ins, y, col); arr(xm + 0.08, y, x2 - ins, y, col)
                arr(xm, ra - 0.1, xm, y1 + ins, col); arr(xm, rb + 0.1, xm, y2 - ins, col)
            lab = "%s\nสองทาง\nm = %.2f" % (z["id"], m)
        head_ = "%s (%s)" % (z["id"], "One" if one else "Two") + (" ↔%s" % sdir.upper() if one else "") + ("" if m is None else "  m=%.2f" % m)
        ldlab(xm, ym, head_, col, z.get("qD", qD0), z.get("qL", qL0), min(Sx, Sy) < 2.4)
    # curved beams + segment slab (same rule as viewer buildTransferCurves)
    for cb in CBEAMS:
        if cb["level"] != F: continue
        g = cb.get("g") or {}; pts = g.get("pts") or []
        if len(pts) > 1: ax.plot([p_[0] for p_ in pts], [p_[1] for p_ in pts], color="#5a5a5a", lw=3.2, solid_capstyle="butt", zorder=3)
        sl = cb.get("slab") or {}
        if not sl.get("on") or len(pts) < 2: continue
        (x1, y1), (x2, y2) = cb["p1"], cb["p2"]; c = g["chord"]; ux, uy = (x2 - x1) / c, (y2 - y1) / c; nx, ny = g["n"]; cx, cy = g["c"]; R_ = g["R"]
        ax.add_patch(Polygon([(p_[0], p_[1]) for p_ in pts], closed=True, fc=VC["plank"] if sl.get("kind") == "plank" else VC["twoway"], ec="none", alpha=0.55, zorder=1))
        def along_n(t):
            px, py = x1 + ux * t, y1 + uy * t; qx, qy = px - cx, py - cy; bq = qx * nx + qy * ny
            return px, py, -bq + np.sqrt(max(0.0, bq * bq - (qx * qx + qy * qy - R_ * R_)))
        nm = ("PS-" if sl.get("kind") == "plank" else "S-") + cb["id"]; chord_ = bool(sl.get("chord")); col = C1
        if sl.get("dir") == "par" and sl.get("kind") == "plank":
            ldlab((x1 + x2) / 2 + nx * float(cb["x"]) * 0.45, (y1 + y2) / 2 + ny * float(cb["x"]) * 0.45, "%s (One) ↔ขนานคอร์ด" % nm, col, sl.get("qD", qD0), sl.get("qL", qL0), True); continue
        mid = []
        for i in range(41):
            px, py, L = along_n(c * i / 40); mid.append((px + nx * L / 2, py + ny * L / 2))
        if chord_: ax.plot(*zip(*mid), color=col, lw=0.8, ls=(0, (4, 3)), zorder=4)
        k = max(2, round(c / 1.1))
        for i in range(k):
            px, py, L = along_n(c * (i + 0.5) / k)
            if L < 0.3: continue
            if chord_:
                arr(px + nx * (L / 2 - 0.05), py + ny * (L / 2 - 0.05), px + nx * ins, py + ny * ins, col); arr(px + nx * (L / 2 + 0.05), py + ny * (L / 2 + 0.05), px + nx * (L - ins), py + ny * (L - ins), col)
            else: arr(px + nx * 0.05, py + ny * 0.05, px + nx * (L - ins), py + ny * (L - ins), col)
        ax_ = "X" if abs(nx) > 0.995 else "Y" if abs(ny) > 0.995 else "⊥"
        ldlab((x1 + x2) / 2 + nx * float(cb["x"]) * 0.45, (y1 + y2) / 2 + ny * float(cb["x"]) * 0.45, "%s (One) %s%s" % (nm, "↔" if chord_ else "→", ax_), col, sl.get("qD", qD0), sl.get("qL", qL0), True)
    for (lid, a_, b_, run, desc) in STAIRS[:1]:
        y0s = Y.get("2", EY0)
        ax.add_patch(Rectangle((a_, y0s), b_ - a_, run, fc="none", ec="#999", hatch="//", lw=0, zorder=1))
        label((a_ + b_) / 2, y0s + run / 2, "บันได (STAIR)\n%s" % desc, "#555")
    swall_plan(ax)            # lift core / structural walls on the plan
    ax.set_xlim(EX0 - pad - 0.5, EX1 + pad + 0.5); ax.set_ylim(EY1 + pad + 0.5, EY0 - pad - 0.5); ax.set_aspect("equal"); ax.axis("off")
    ucs2d(ax)
    ax.legend(handles=[Line2D([], [], color="#c00000", lw=0, marker="s", ms=5, label="น้ำหนักบนพื้น (กก./ตร.ม., ค่าลบ = ทิศลง): DL = น้ำหนักพื้นเอง, SDL = น้ำหนักบรรทุกคงที่เพิ่ม, LL = น้ำหนักจร"),
                       Line2D([], [], color=C1, lw=2, label="ทางเดียว (One-way): PS ตามลูกศรในแบบ / S1 ที่ m < 0.5 → ลงคาน 2 ด้าน w = qS/2"),
                       Line2D([], [], color=C2, lw=2, label="สองทาง (Two-way): S1 ที่ m ≥ 0.5 → เส้นแบ่ง 45° ด้านสั้นสามเหลี่ยม ด้านยาวคางหมู"),
                       Line2D([], [], color="#5a5a5a", lw=3, label="%s (ปลายลูกศร = คานที่รับน้ำหนัก)" % LVT["th"])],
              loc="upper center", bbox_to_anchor=(0.5, 0.0), fontsize=7.8, frameon=False)
    ax.set_title("SLAB LOAD PATH TO %s (+%.2f) — as in the 3D model page" % (LVT["en2"], ZF), fontsize=10.5, weight="bold")
    fig.tight_layout(); FG.save(fig, "slab_transfer.png")

def lat_plan(R, fname, title, col, tag):
    """plan of the columns with the lateral force share Vi (X and Y arrows, kg), centre of mass CM and centre of rigidity CR"""
    if not R.get("on"): return
    fig, ax = plt.subplots(figsize=(8.2, 7.4)); dg = R["diaph"]
    vals = [v for c in R["Vi"].values() for v in (c["x"], c["y"])]; sc = 2.2 / max(vals + [1.0])
    for l in LINES:
        if l["level"] != F: continue
        if l["orient"] == "x": ax.plot([l["a"], l["b"]], [l["fixed"], l["fixed"]], color="#c8c8c8", lw=1.2, zorder=1)
        else: ax.plot([l["fixed"], l["fixed"]], [l["a"], l["b"]], color="#c8c8c8", lw=1.2, zorder=1)
    for c in COLUMNS:
        ax.add_patch(plt.Rectangle((c["x"] - 0.15, c["y"] - 0.15), 0.3, 0.3, color="#555", zorder=3))
        v = R["Vi"].get(c["id"])
        if not v: continue
        ax.annotate("", xy=(c["x"] + v["x"] * sc, c["y"]), xytext=(c["x"], c["y"]), arrowprops=dict(arrowstyle="-|>", color=col, lw=1.6), zorder=4)
        ax.annotate("", xy=(c["x"], c["y"] + v["y"] * sc), xytext=(c["x"], c["y"]), arrowprops=dict(arrowstyle="-|>", color=col, lw=1.6, ls="--"), zorder=4)
        ax.text(c["x"] + v["x"] * sc + 0.1, c["y"] + 0.12, "%s %s\n%s / %s" % (c["id"], tag, "{:,.0f}".format(v["x"]), "{:,.0f}".format(v["y"])), fontsize=6.6, color=col, zorder=5)
    ax.plot(dg["xm"], dg["ym"], "o", ms=9, mfc="white", mec="#c62828", mew=2, zorder=6); ax.text(dg["xm"] + 0.2, dg["ym"] - 0.3, "CM", color="#c62828", fontsize=9, weight="bold")
    ax.plot(dg["xr"], dg["yr"], "s", ms=8, mfc="white", mec="#1565c0", mew=2, zorder=6); ax.text(dg["xr"] + 0.2, dg["yr"] + 0.45, "CR", color="#1565c0", fontsize=9, weight="bold")
    swall_plan(ax)            # lift core / structural walls on the plan
    ax.set_xlim(EX0 - 1.5, EX1 + 3.5); ax.set_ylim(EY1 + 1.5, EY0 - 1.5); ax.set_aspect("equal"); ax.axis("off")
    fig.text(0.5, 0.97, title, ha="center", fontsize=10.5, weight="bold"); fig.text(0.5, 0.025, "ลูกศรเส้นทึบ = แรงทิศ X · เส้นประ = แรงทิศ Y (กก. ที่หัวเสา) ; CM ศูนย์กลางมวล · CR ศูนย์กลางความแข็งแกร่ง", ha="center", fontsize=8)
    FG.save(fig, fname)

def lat_story_fig(kind, fname):
    """storey forces drawn on the building (oblique 3D wireframe, one view per direction X / Y) + force / storey-shear diagram over the height"""
    L_ = lat_story_levels(kind)
    if not L_: return
    col = "#8e24aa" if kind == "E" else "#00838f"
    xs = [c["x"] for c in COLUMNS]; ys = [c["y"] for c in COLUMNS]; x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    z0 = GEO["floor_top"]; ztop = max(LEVZ.values()) if LEVZ else GEO["z_roof"]
    ca, sa = 0.5 * math.cos(math.radians(35)), 0.5 * math.sin(math.radians(35))
    VIEW = ["x"]
    def pr(x, y, z):                                                   # cabinet oblique, the force direction drawn across the page:
        if VIEW[0] == "x": d = y1 - y; return x + ca * d, z + sa * d    #   X view — grid y1 in front, y0 at the back
        d = x - x0; return y + ca * d, z + sa * d                       #   Y view — seen from the x0 side
    def wire(ax):
        segs = []
        for c in COLUMNS:
            zt = LEVZ.get(COLTOP(c["id"]), ztop) if EXPL else ztop
            segs.append(((c["x"], c["y"], z0), (c["x"], c["y"], zt)))
        for l in LINES:
            if l["id"] in DEL_LINES: continue
            if "z" in l: zz = [l["z"]]
            elif l["level"] == F: zz = [LEVZ[k] for k in range(1, NSTORY + 1)] if NSTORY > 1 else [z0]
            else: zz = [ztop]
            for z_ in zz:
                a_, b_ = ((l["a"], l["fixed"]), (l["b"], l["fixed"])) if l["orient"] == "x" else ((l["fixed"], l["a"]), (l["fixed"], l["b"]))
                segs.append(((a_[0], a_[1], z_), (b_[0], b_[1], z_)))
        for p_, q_ in segs:
            (u1, v1), (u2, v2) = pr(*p_), pr(*q_); ax.plot([u1, u2], [v1, v2], color="#9aa3ad", lw=0.7, zorder=1)
        for c in COLUMNS:
            u, v = pr(c["x"], c["y"], z0); ax.plot([u], [v], marker="^", ms=3.5, color="#555", zorder=2)
    Fm = max([abs(r[3]) for r in L_] + [abs(r[4]) for r in L_] + [1.0]); Lmax = 0.42 * max(x1 - x0, y1 - y0, 4.0)
    fig = plt.figure(figsize=(12.0, 5.6))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.0, 1.0, 0.62], wspace=0.06)
    for i, d in enumerate(("x", "y")):
        VIEW[0] = d; ax = fig.add_subplot(gs[0, i]); wire(ax)
        xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
        for n_, nm_, z_, Fx, Fy, Vx, Vy in L_:
            Fv, Vv = (Fx, Vx) if d == "x" else (Fy, Vy)
            Ln = max(0.30 * Lmax, Lmax * abs(Fv) / Fm)
            if d == "x": h = pr(x0 - 0.15, ym, z_); t = pr(x0 - 0.15 - Ln, ym, z_)
            else: h = pr(xm, y0 - 0.15, z_); t = pr(xm, y0 - 0.15 - Ln, z_)
            t = (t[0], t[1]); h = (h[0], t[1])
            ax.annotate("", xy=h, xytext=t, arrowprops=dict(arrowstyle="-|>,head_width=0.35,head_length=0.6", color=col, lw=2.2), zorder=5)
            ax.plot([t[0] - 0.05, h[0]], [t[1], h[1]], alpha=0)
            ax.text(t[0] - 0.12, t[1] + 0.12, "%s +%.2f\nF%s %s · V %s กก." % (nm_, z_, d.upper(), "{:,.0f}".format(Fv), "{:,.0f}".format(Vv)),
                    ha="right" if d == "x" else "center", va="bottom", fontsize=7.2, color=col, zorder=6,
                    bbox=dict(boxstyle="round,pad=0.18", fc="white", ec=col, lw=0.5, alpha=0.9))
        ax.set_aspect("equal"); ax.axis("off"); ax.margins(0.12)
        ax.set_title("แรงทิศ %s (มองจากด้าน %s)" % (d.upper(), "หน้า" if d == "x" else "ข้าง"), fontsize=10, weight="bold", color=col)
    # force / shear over the height
    ax = fig.add_subplot(gs[0, 2])
    zs = [z0] + [r[2] for r in L_]
    for d, ls_, mk in (("x", "-", "o"), ("y", "--", "s")):
        V_ = [r[5] if d == "x" else r[6] for r in L_]
        sx, sz = [], []
        for j, r in enumerate(L_):
            sx += [V_[j], V_[j]]; sz += [zs[j], zs[j + 1]]
        ax.plot(sx, sz, ls_, color=col if d == "x" else "#555", lw=1.6, label="V ชั้น ทิศ %s" % d.upper())
        for r in L_:
            Fv = r[3] if d == "x" else r[4]
            ax.plot([Fv], [r[2]], mk, color=col if d == "x" else "#555", ms=4)
    for r in L_:
        ax.axhline(r[2], color="#ddd", lw=0.6, zorder=0); ax.text(ax.get_xlim()[1] if False else 0, r[2], " %s" % r[1], fontsize=7, va="bottom", color="#444")
    ax.axhline(z0, color="#888", lw=0.8)
    ax.set_xlabel("กก.", fontsize=8); ax.set_ylabel("ระดับ (ม.)", fontsize=8); ax.tick_params(labelsize=7); ax.set_xlim(left=0)
    ax.legend(fontsize=7, loc="upper right", frameon=False); ax.set_title("แรงเข้าชั้น F (จุด) และแรงเฉือนชั้น V", fontsize=9)
    ttl = ("แรงแผ่นดินไหวเข้าแต่ละชั้น (มยผ. 1301/1302-61 แรงสถิตเทียบเท่า)" if kind == "E" else "แรงลมเข้าแต่ละชั้น (มยผ. 1311-50)")
    fig.text(0.5, 0.965, ttl, ha="center", fontsize=11, weight="bold")
    fig.text(0.5, 0.02, "F = แรงที่ใส่ที่ระดับพื้น/หลังคา · V = แรงเฉือนในชั้นใต้ระดับนั้น (ผลรวม F ด้านบน) ; กก. ไม่คูณ factor%s" % (
        " ; แรงแผ่นดินไหวทิศ X และ Y เท่ากัน (V = Cs·W แต่ละทิศ)" if kind == "E" else " ; แรงลมแต่ละทิศคิดจากความกว้างผนังรับลมของทิศนั้น"), ha="center", fontsize=8)
    FG.save(fig, fname)

def flat_rebar_figs():
    """flat-slab reinforcement: bottom-bar plan, top-bar plan (one labelled bar per strip and direction) and a typical section"""
    if not (FLAT and FLAT.get("panels")): return
    pan = FLAT["panels"]; ddm = {(r["panel"], r["ax"]): r for r in FLAT["ddm"]}
    xs = [v for P_ in pan for v in P_["x"]]; ys = [v for P_ in pan for v in P_["y"]]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    def base(ax, ttl):
        for P_ in pan:
            ax.add_patch(plt.Rectangle((P_["x"][0], P_["y"][0]), P_["x"][1] - P_["x"][0], P_["y"][1] - P_["y"][0], fc="#f7f7f7", ec="#888", lw=0.8))
            ax.text(P_["x"][0] + 0.12, P_["y"][0] + 0.32, P_["id"], fontsize=7, color="#555", weight="bold")
        for cid, c in FLAT["cols"].items():
            if c.get("drop"): ax.add_patch(plt.Rectangle((c["x"] - c["drop"][0] / 2, c["y"] - c["drop"][1] / 2), c["drop"][0], c["drop"][1], fill=False, ec="#999", lw=0.6, ls="--"))
            ax.add_patch(plt.Rectangle((c["x"] - 0.15, c["y"] - 0.15), 0.3, 0.3, fc="#333", ec="#333")); ax.text(c["x"] + 0.18, c["y"] - 0.18, cid, fontsize=5.5, color="#333")
        ax.set_xlim(x0 - 0.8, x1 + 0.8); ax.set_ylim(y1 + 0.8, y0 - 0.8); ax.set_aspect("equal"); ax.axis("off"); ax.set_title(ttl, fontsize=10, weight="bold")
    def bands(P_, axn):
        r = ddm[(P_["id"], axn)]; a0, a1 = (P_["y"] if axn == "x" else P_["x"]); h = min(r["wcs"] / 2, (a1 - a0) / 2)
        return r, [(a0, a0 + h, "cs"), (a0 + h, a1 - h, "ms"), (a1 - h, a1, "cs")]
    def lab(row, st):
        b = row[st]; return "DB%d@%.3f%s" % (b["db"], b["s"], "*" if b.get("user") else "")
    for kind, fname, ttl in (("bot", "flat_rebar_bot.png", "เหล็กล่าง (+M) พื้นหลังคา Flat Slab — แปลน"), ("top", "flat_rebar_top.png", "เหล็กบน (−M) เหนือแนวเสา พื้นหลังคา Flat Slab — แปลน")):
        fig, ax = plt.subplots(figsize=(11, min(14.0, 11 * (y1 - y0 + 1.6) / max(x1 - x0 + 1.6, 1e-6) * 0.8 + 0.8)))
        base(ax, ttl)
        for P_ in pan:
            for axn, col in (("x", "#1f5fbf"), ("y", "#1a7f37")):
                r, bd = bands(P_, axn); b0, b1 = (P_["x"] if axn == "x" else P_["y"]); Lt = 0.30 * r["ln"] + 0.15
                seen = set()
                for k_, (a, c, st) in enumerate(bd):
                    if c - a < 0.05: continue
                    m = (a + c) / 2 + (0.08 if axn == "y" else 0.0)
                    segs = [(1, b0 + 0.08, b1 - 0.08)] if kind == "bot" else [(0, b0 - 0.0, b0 + Lt), (2, b1 - Lt, b1)]
                    for (ri, s0, s1) in segs:
                        row = r["rows"][ri]
                        p0, p1 = ((s0, m), (s1, m)) if axn == "x" else ((m, s0), (m, s1))
                        ax.plot([p0[0], p1[0]], [p0[1], p1[1]], color=col, lw=1.4 if st == "cs" else 1.0, solid_capstyle="butt")
                        hk = 0.12 if kind == "top" else -0.12
                        for q in (p0, p1): ax.plot([q[0], q[0] + (0 if axn == "x" else hk)], [q[1], q[1] + (hk if axn == "x" else 0)], color=col, lw=1.0)
                        key = (ri, st)
                        if key in seen: continue
                        seen.add(key)
                        t = ("%s %s" % ("CS" if st == "cs" else "MS", lab(row, st)))
                        if axn == "x": ax.text(p0[0] + 0.3 * (p1[0] - p0[0]) if kind == "bot" else (p0[0] + p1[0]) / 2, m - 0.06, t, fontsize=5.6, color=col, ha="center", va="bottom")
                        else: ax.text(m - 0.06, p0[1] + 0.7 * (p1[1] - p0[1]) if kind == "bot" else (p0[1] + p1[1]) / 2, t, fontsize=5.6, color=col, ha="right", va="center", rotation=90)
        fig.text(0.5, 0.015, ("น้ำเงิน = เหล็กทิศ X · เขียว = เหล็กทิศ Y ; CS แถบเสา (เส้นหนา) / MS แถบกลาง ; " +
                              ("เหล็กล่างยาวตลอดช่วง ต่อทาบเหนือเสา ≥ 40db" if kind == "bot" else "เหล็กบนยื่นจากศูนย์เสา 0.30 ln + 0.15 ม. ทั้งสองข้าง ; ขอบร่วมใช้ค่ามากของสองแผง") +
                              " ; * = ผู้ใช้กำหนด ; เส้นประ = แป้นหัวเสา"), ha="center", fontsize=7.5)
        FG.save(fig, fname)
    # typical sections: along X and along Y, through the column strip (cut on the column line) and the middle strip (cut mid-panel)
    t, dt = FLAT["t"], (FLAT["drop_t"] if FLAT["head"] == "drop" else 0.0); cv = MAT["cover_slab"] / 100
    for axn, st, fname in (("x", "cs", "flat_rebar_sec.png"), ("x", "ms", "flat_rebar_sec_xm.png"), ("y", "cs", "flat_rebar_sec_y.png"), ("y", "ms", "flat_rebar_sec_ym.png")):
        oa, ob = ("x", "y") if axn == "x" else ("y", "x")              # oa: along the section ; ob: across
        rows_ = {}
        for P_ in pan: rows_.setdefault((round(P_[ob][0], 2), round(P_[ob][1], 2)), []).append(P_)
        run = sorted(max(rows_.values(), key=len), key=lambda P_: P_[oa][0])
        ci = 0 if axn == "x" else 1
        fig, ax = plt.subplots(figsize=(11, 3.4))
        xa, xb = run[0][oa][0], run[-1][oa][1]
        ax.add_patch(plt.Rectangle((xa - 0.15, -t), xb - xa + 0.3, t, fc="#eeeeea", ec="#333", lw=1))
        for P_ in run:
            r = ddm[(P_["id"], axn)]
            for xc in P_[oa]:
                if st == "cs":
                    ax.add_patch(plt.Rectangle((xc - 0.15, -t - 0.9), 0.3, 0.9 - (dt if dt else 0), fc="#bdbdbd", ec="#333", lw=0.8))
                    if dt:
                        cc = [c for c in FLAT["cols"].values() if abs((c["x"] if axn == "x" else c["y"]) - xc) < 0.05 and c.get("drop")]
                        if cc: dx = cc[0]["drop"][ci]; ax.add_patch(plt.Rectangle((xc - dx / 2, -t - dt), dx, dt, fc="#e0e0dc", ec="#333", lw=0.8))
                else:
                    ax.plot([xc, xc], [-t - 0.45, 0.05], color="#888", lw=0.7, ls="--")
            b0, b1 = P_[oa]
            ax.plot([b0 + 0.05, b1 - 0.05], [-t + cv + 0.01] * 2, color="#1f5fbf", lw=1.6)
            ax.text((b0 + b1) / 2, -t + cv + 0.03, "ล่าง %s" % lab(r["rows"][1], st), fontsize=7, color="#1f5fbf", ha="center", va="bottom")
            ax.annotate("", (b0, 0.30), (b1, 0.30), arrowprops=dict(arrowstyle="<->", lw=0.7))
            ax.text((b0 + b1) / 2, 0.32, "%s\nl1 %.2f ม." % (P_["id"], b1 - b0), fontsize=6.5, ha="center", va="bottom", linespacing=1.0)
        # top bars: one continuous bar over each support line (0.30 ln + 0.15 each side), labelled once with the governing (larger As) bar
        sup_x = sorted(set(round(v, 3) for P_ in run for v in P_[oa]))
        for k_, xc in enumerate(sup_x):
            Lp = next((P_ for P_ in run if abs(P_[oa][1] - xc) < 1e-3), None); Rp = next((P_ for P_ in run if abs(P_[oa][0] - xc) < 1e-3), None)
            cand = []; xa_, xb_ = xc, xc
            if Lp: rL = ddm[(Lp["id"], axn)]; xa_ = xc - (0.30 * rL["ln"] + 0.15); cand.append(rL["rows"][2][st])
            if Rp: rR = ddm[(Rp["id"], axn)]; xb_ = xc + (0.30 * rR["ln"] + 0.15); cand.append(rR["rows"][0][st])
            g = max(cand, key=lambda b: b["Aprov"] / max(b["s"], 1e-6))
            ax.plot([xa_, xb_], [-cv - 0.01] * 2, color="#c62828", lw=1.6)
            ax.text(xc, -cv + 0.03 + (0.09 if k_ % 2 else 0.0), "บน DB%d@%.3f" % (g["db"], g["s"]), fontsize=6.5, color="#c62828", ha="center", va="bottom")
        ax.set_xlim(xa - 0.8, xb + 0.8); ax.set_ylim(-t - 1.0, 0.62); ax.set_aspect("auto"); ax.axis("off")
        ax.set_title("รูปตัดตามแนว %s ผ่าน%s (แผง %s) — พื้นหนา %.2f ม.%s ; ระยะหุ้ม %.1f ซม.%s" % (
            axn.upper(), "แถบเสา (แนวเสา)" if st == "cs" else "แถบกลาง (กลางแผง — เส้นประ = แนวเสา)", ", ".join(P_["id"] for P_ in run), t,
            (" + แป้นหัวเสา %.2f ม." % dt) if (dt and st == "cs") else "", MAT["cover_slab"], " ; เหล็ก" + ("ทิศ X ชั้นนอก" if axn == "x" else "ทิศ Y ชั้นใน")), fontsize=9, weight="bold")
        FG.save(fig, fname)



# ======================================================================= SECTION 3 FIGURES IN 2D (plan view, loads drawn as bands beside each beam)
def _plan2d(figw=9.4, rows=1, extra_h=0.0):
    W_, D_ = EX1 - EX0 + 3.4, EY1 - EY0 + 3.4
    h1 = figw * min(1.5, max(0.55, D_ / W_))
    fig, axs = plt.subplots(rows, 1, figsize=(figw, h1 * rows + extra_h)); fig.patch.set_facecolor("white")
    return fig, (axs if rows > 1 else [axs])
def _base2d(ax, level, title=None, pad=1.7):
    for k, v in X.items():
        ax.plot([v, v], [EY0 - pad + 0.45, EY1 + pad - 0.45], color="#c8c8c8", lw=0.45, ls=(0, (8, 3, 2, 3)), zorder=0)
        for yy in (EY0 - pad, EY1 + pad): ax.text(v, yy, k, color="#b2182b", fontsize=8.5, weight="bold", ha="center", va="center", zorder=30, bbox=dict(boxstyle="circle,pad=0.28", fc="white", ec="#b2182b", lw=0.7))
    for k, v in Y.items():
        ax.plot([EX0 - pad + 0.45, EX1 + pad - 0.45], [v, v], color="#c8c8c8", lw=0.45, ls=(0, (8, 3, 2, 3)), zorder=0)
        for xx in (EX0 - pad, EX1 + pad): ax.text(xx, v, k, color="#b2182b", fontsize=8.5, weight="bold", ha="center", va="center", zorder=30, bbox=dict(boxstyle="circle,pad=0.28", fc="white", ec="#b2182b", lw=0.7))
    bc = "#3a3a3a" if level == F else "#33557a"
    for l in LINES:
        if l["level"] != level: continue
        (x1, y1), (x2, y2) = FG.line_xy(l, l["a"]), FG.line_xy(l, l["b"])
        ax.plot([x1, x2], [y1, y2], color=bc, lw=1.6, solid_capstyle="butt", zorder=3)
    for cb in CBEAMS:
        pts = (cb.get("g") or {}).get("pts") or []
        if len(pts) > 1 and (cb["level"] == F) == (level == F): ax.plot([p_[0] for p_ in pts], [p_[1] for p_ in pts], color=bc, lw=1.6, zorder=3)
    for c in COLUMNS:
        if level != F and not c["upper"]: continue
        b = c["sec"]["b"] / 100; ax.add_patch(Rectangle((c["x"] - b / 2, c["y"] - b / 2), b, b, fc="#6b6b67", ec="#222", lw=0.5, zorder=6))
        ax.text(c["x"] + 0.16, c["y"] + 0.16, c["id"], fontsize=5.8, color="#777", va="top", zorder=6)
    swall_plan(ax, pools=(level == F))
    ax.set_xlim(EX0 - pad - 0.5, EX1 + pad + 0.5); ax.set_ylim(EY1 + pad + 0.5, EY0 - pad - 0.5); ax.set_aspect("equal"); ax.axis("off")
    ucs2d(ax)
    if title: ax.set_title(title, fontsize=10, weight="bold")
def _nrm(l):
    """drawing side of a band: x-lines up the page (-y), y-lines to the left (-x)"""
    return (0.0, -1.0) if l["orient"] == "x" else (-1.0, 0.0)
def band2d(ax, l, segs, fc, ec, sc, base=None, label=True, fs=5.9, zo=4, alpha=0.55):
    """segs (a, b, w) drawn as a filled band of height w*sc (m on the plan) beside the beam ; base = per-position offset function"""
    nx, ny = _nrm(l)
    for (a, b, w, *r) in segs:
        if w <= 0 or b - a < 1e-6: continue
        o0 = base(a) if base else 0.0; o1 = base(b) if base else 0.0; om = base((a + b) / 2) if base else 0.0
        (x1, y1), (x2, y2) = FG.line_xy(l, a), FG.line_xy(l, b)
        h = w * sc
        P_ = [(x1 + nx * o0, y1 + ny * o0), (x2 + nx * o1, y2 + ny * o1), (x2 + nx * (o1 + h), y2 + ny * (o1 + h)), (x1 + nx * (o0 + h), y1 + ny * (o0 + h))]
        ax.add_patch(Polygon(P_, closed=True, fc=fc, ec=ec, lw=0.6, alpha=alpha, zorder=zo))
        if label and b - a > 0.45:
            xm, ym = FG.line_xy(l, (a + b) / 2)
            ax.text(xm + nx * (om + h + 0.05), ym + ny * (om + h + 0.05), "{:,.0f}".format(w), fontsize=fs, color=INK, ha="center", va="bottom" if l["orient"] == "x" else "center",
                    rotation=0 if l["orient"] == "x" else 90, rotation_mode="anchor" if l["orient"] == "x" else "default",
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=ec, lw=0.4, alpha=0.95), zorder=20)
def pload2d(ax, l, xp, P, col=None, fs=5.8):
    col = col or RED; x, y = FG.line_xy(l, xp)
    ax.plot([x], [y], marker="v", ms=6.5, color=col, mec="white", mew=0.5, zorder=22)
    ax.text(x + 0.12, y + 0.12, "P {:,.0f}".format(P), fontsize=fs, color=col, weight="bold", ha="left", va="top", zorder=23,
            bbox=dict(boxstyle="round,pad=0.12", fc="white", ec=col, lw=0.4, alpha=0.95))
def _legend2d(fig, items, ncol=None):
    fig.legend([Patch(fc=c, ec=e, alpha=0.7) if kind == "p" else Line2D([], [], marker="v", ls="none", color=c, ms=7) for c, e, _, kind in items],
               [t for _, _, t, _ in items], loc="lower center", ncol=ncol or len(items), fontsize=7.4, frameon=False, bbox_to_anchor=(0.5, 0.0))
import re as _re2
def _slabtag(t):
    """slab load item (PS/S1/S-/GS id, 6D level prefix L2- etc. ignored)"""
    return _re2.sub(r"^L\d+-", "", str(t)).startswith(("PS", "S1", "S-", "GS"))
SCMAX = 0.62                                              # tallest band on the plan (m)
def _sc(vals):
    m = max([v for v in vals if v > 0] or [1.0]); return SCMAX / m
def fig1():
    fig, (ax,) = _plan2d(); _base2d(ax, F, "%s PLAN +%.2f : WALL LINE LOADS (kg/m, service)" % (LVT["en"], ZF))
    segs = [(l, a, b, w, t) for l in LINES if l["level"] == F for (a, b, w, t) in l["wall"]]; sc = _sc([w for *_, w, t in segs])
    for l, a, b, w, t in segs:
        c, e = (W20C, W20E) if t == "20" else (W10C, W10E); band2d(ax, l, [(a, b, w)], c, e, sc)
    _legend2d(fig, [(W10C, W10E, "ผนังหนา 10 ซม.", "p"), (W20C, W20E, "ผนังหนา 20 ซม. (×2)", "p"), ("#3a3a3a", "#3a3a3a", LVT["th"] + " (แถบอยู่ด้านบน/ซ้ายของคาน)", "p")])
    fig.tight_layout(rect=(0, 0.03, 1, 1)); FG.save(fig, "fig1_wall.png")
def fig2():
    fig, (ax,) = _plan2d(); _base2d(ax, F, "%s PLAN +%.2f : SELF-WEIGHT + SLAB DL/SDL (kg/m, service)" % (LVT["en"], ZF))
    allv = []
    for l in LINES:
        if l["level"] != F: continue
        allv += [w for (a, b, w, tag) in l["D"] if tag == "SW"] + [w + (l["sw"]) for (a, b, w) in merge_segments([(a, b, w) for (a, b, w, tag) in l["D"] if _slabtag(tag)])]
    sc = _sc(allv)
    for l in LINES:
        if l["level"] != F: continue
        sw = [(a, b, w) for (a, b, w, tag) in l["D"] if tag == "SW"]; swv = sw[0][2] if sw else 0.0
        sl = merge_segments([(a, b, w) for (a, b, w, tag) in l["D"] if _slabtag(tag)])
        band2d(ax, l, sw, "#d0d0d0", "#8a8a8a", sc, label=False, alpha=0.8)
        band2d(ax, l, sl, "#7d7d7d", "#333333", sc, base=lambda t_, s_=swv * sc: s_, alpha=0.55)
        if sw and l["b"] - l["a"] > 1.0:                     # self-weight value once per line, at its start
            x, y = FG.line_xy(l, l["a"] + 0.35); nx, ny = _nrm(l)
            ax.text(x + nx * 0.02, y + ny * 0.02, "sw %s" % "{:,.0f}".format(swv), fontsize=5.0, color="#666", ha="left", va="bottom", rotation=0 if l["orient"] == "x" else 90, zorder=21)
    _legend2d(fig, [("#d0d0d0", "#8a8a8a", "น้ำหนักคานเอง (แถบล่าง)", "p"), ("#7d7d7d", "#333333", "พื้น DL + SDL ถ่ายลงคาน (แถบบน, ตัวเลข = ค่าพื้น)", "p")])
    fig.tight_layout(rect=(0, 0.03, 1, 1)); FG.save(fig, "fig2_slabD.png")
def fig3():
    fig, (ax,) = _plan2d(); _base2d(ax, F, "%s PLAN +%.2f : SLAB LIVE LOAD (kg/m)" % (LVT["en"], ZF))
    segs = {l["id"]: merge_segments([(a, b, w) for (a, b, w, *r) in l["L"]]) for l in LINES if l["level"] == F}; sc = _sc([w for v in segs.values() for (a, b, w) in v])
    for l in LINES:
        if l["level"] == F: band2d(ax, l, segs[l["id"]], "#7fcf8f", GREEN, sc)
    _legend2d(fig, [("#7fcf8f", GREEN, "LL จากพื้น × ความกว้างรับน้ำหนัก (ทางเดียว L/2 ; สองทาง แปลงเป็นแรงแผ่เทียบเท่า)", "p")])
    fig.tight_layout(rect=(0, 0.03, 1, 1)); FG.save(fig, "fig3_slabL.png")
def fig4():
    fig, (ax,) = _plan2d(); _base2d(ax, Rf, "ROOF-BEAM PLAN +%.2f : ROOF DL + LL (kg/m, service) and point loads (kg)" % ZR)
    for x0, y0_ in RIDGES: ax.plot([x0[0], y0_[0]], [x0[1], y0_[1]], color="#c96a2a", lw=1.0, ls=(0, (5, 3)), zorder=2)
    D_ = {l["id"]: merge_segments([(a, b, w) for (a, b, w, *r) in l["D"]]) for l in LINES if l["level"] == Rf}
    L_ = {l["id"]: merge_segments([(a, b, w) for (a, b, w, *r) in l["L"]]) for l in LINES if l["level"] == Rf}
    def tot(lid, m): return sum(w for (a, b, w) in D_[lid] if a <= m <= b) + sum(w for (a, b, w) in L_[lid] if a <= m <= b)
    sc = _sc([tot(lid, (a + b) / 2) for lid in D_ for (a, b, w) in D_[lid]])
    for l in LINES:
        if l["level"] != Rf: continue
        segD, segL = D_[l["id"]], L_[l["id"]]
        band2d(ax, l, segD, "#a8a8a8", "#555555", sc, label=False, alpha=0.6)
        band2d(ax, l, segL, "#7fcf8f", GREEN, sc, base=lambda t_, sd=segD: sum(w for (a, b, w) in sd if a <= t_ <= b) * sc, label=False)
        nx, ny = _nrm(l)
        for (a, b, wd) in segD:
            if b - a < 0.45: continue
            m = (a + b) / 2; wl = sum(w for (a_, b_, w) in segL if a_ <= m <= b_); xm, ym = FG.line_xy(l, m); h = (wd + wl) * sc + 0.05
            ax.text(xm + nx * h, ym + ny * h, "{:,.0f} / {:,.0f}".format(wd, wl) if wl else "{:,.0f}".format(wd), fontsize=5.6, color=INK, ha="center", va="bottom" if l["orient"] == "x" else "center",
                    rotation=0 if l["orient"] == "x" else 90, bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="#555", lw=0.4, alpha=0.95), zorder=20)
    for (lid, pos, PD, PL, src, d) in ROOF_PTS: pload2d(ax, LN[lid], pos, PD + PL)
    _legend2d(fig, [("#a8a8a8", "#555555", "DL หลังคา + น้ำหนักคาน", "p"), ("#7fcf8f", GREEN, "LL หลังคา (ป้าย: DL / LL)", "p"), (RED, RED, "แรงจุดจากดั้ง/โครงขื่อ (DL+LL)", "m")])
    fig.tight_layout(rect=(0, 0.03, 1, 1)); FG.save(fig, "fig4_roof.png")
def fig5():
    fig, axs = _plan2d(figw=8.6, rows=2, extra_h=0.3)
    for ax, (ttl, fd, fl, c, e) in zip(axs, [("(a) Service  DL + LL  (kg/m, kg)", 1.0, 1.0, "#f6b07f", ORANGE), ("(b) Factored  %s  (kg/m, kg)" % FCT, KD, KL, "#b3a4ef", VIOLET)]):
        _base2d(ax, F, ttl)
        segs = {l["id"]: merge_segments([(a, b, fd * w) for (a, b, w, *r) in l["D"]] + [(a, b, fl * w) for (a, b, w, *r) in l["L"]]) for l in LINES if l["level"] == F}
        sc = _sc([w for v in segs.values() for (a, b, w) in v])
        for l in LINES:
            if l["level"] != F: continue
            band2d(ax, l, segs[l["id"]], c, e, sc, fs=5.4)
            pm = {}
            for (xp, P, src) in l["PD"]:
                PL = [p[1] for p in l["PL"] if p[2] == src][0]; pm[round(xp, 3)] = pm.get(round(xp, 3), 0) + fd * P + fl * PL
            for xp, Pt in pm.items(): pload2d(ax, l, xp, Pt, fs=5.2)
    _legend2d(fig, [("#f6b07f", ORANGE, "Service DL+LL", "p"), ("#b3a4ef", VIOLET, "Factored " + FCT2, "p"), (RED, RED, "แรงจุดจากคานรอง", "m")])
    fig.tight_layout(rect=(0, 0.02, 1, 1)); FG.save(fig, "fig5_combo.png")
def fig6():
    fig, (ax,) = _plan2d(); _base2d(ax, F, "COLUMN / PEDESTAL LOADS (plan) — Pu (t), Mc (t-m), ratio, %s" % FCT2)
    Pm = max(c["Pu_p"] for c in COLUMNS)
    cm = matplotlib.colormaps["RdYlGn_r"]
    for c in COLUMNS:
        r = max(c["ratio_c"], c["ratio_p"]); rad = 0.18 + 0.42 * max(c["Pu_p"] / Pm, 0.0) ** 0.5
        ax.add_patch(Circle((c["x"], c["y"]), rad, fc=cm(min(1.0, r)), ec="#333", lw=0.6, alpha=0.75, zorder=7))
        ax.text(c["x"] + rad + 0.08, c["y"] - rad - 0.02, "%s\nPu %.1f t\nMc %.2f t-m\nratio %.2f" % (c["id"], c["Pu_p"] / 1000, max(c["sl_c"]["Mc"], c["sl_p"]["Mc"]) / 1000, r),
                fontsize=5.6, color=INK, va="bottom", ha="left", zorder=21, bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#999", lw=0.4, alpha=0.93), linespacing=1.05)
    sm = matplotlib.cm.ScalarMappable(cmap=cm, norm=matplotlib.colors.Normalize(0, 1)); cb_ = fig.colorbar(sm, ax=ax, orientation="horizontal", fraction=0.025, pad=0.02, shrink=0.5)
    cb_.set_label("ratio = Mc / φMn (สองแกน) ; ขนาดวงกลมแปรตาม Pu ที่ตอม่อ (สูงสุด %.1f t ที่ %s)" % (Pm / 1000, max(COLUMNS, key=lambda c: c["Pu_p"])["id"]), fontsize=7.5)
    fig.tight_layout(); FG.save(fig, "fig6_column.png")
def _diag2d(ax, l, xs, vals, col, sc, side=1, lab=True):
    nx, ny = _nrm(l); X_, Y_ = FG.line_xy(l, xs); X_ = np.broadcast_to(X_, xs.shape); Y_ = np.broadcast_to(Y_, xs.shape)
    off = side * np.asarray(vals) * sc
    P_ = list(zip(X_ + nx * off, Y_ + ny * off)) + list(zip(X_[::-1], Y_[::-1]))
    ax.add_patch(Polygon(P_, closed=True, fc=col, ec="none", alpha=0.22, zorder=4)); ax.plot(X_ + nx * off, Y_ + ny * off, color=col, lw=0.8, zorder=5)
    if lab:
        i = int(np.argmax(np.abs(vals)))
        if abs(vals[i]) > 300:
            o = off[i] + side * 0.08 * np.sign(vals[i] or 1)
            ax.text(X_[i] + nx * o, Y_[i] + ny * o, "{:,.0f}".format(vals[i]), fontsize=5.4, color=INK, ha="center", va="center", rotation=0 if l["orient"] == "x" else 90,
                    bbox=dict(boxstyle="round,pad=0.12", fc="white", ec=col, lw=0.4, alpha=0.95), zorder=20)
def fig7(roof=True, sfx=""):
    """one plan per diagram (full page width): fig7a ground M, fig7b ground V, fig7c roof M, fig7d roof V ; returns [(file, level label)]"""
    lv = ([F] if any(l["level"] == F for l in LINES) else []) + ([Rf] if roof and any(l["level"] == Rf for l in LINES) else [])
    names = []
    for lev in lv:
        for key in ("M", "V"):
            zt = ZF if lev == F else ZR
            fig, (ax,) = _plan2d()
            _base2d(ax, lev, ("Bending moment envelope Mu (kg-m)" if key == "M" else "Shear envelope Vu (kg)") + " — %s +%.2f, %s" % (LVT["en3"] if lev == F else "roof beams", zt, FCT2))
            Ls = [l for l in LINES if l["level"] == lev]
            if key == "M": sc = SCMAX / max([max(np.max(np.abs(RES[l["id"]]["Mu_max"])), np.max(np.abs(RES[l["id"]]["Mu_min"]))) for l in Ls] + [1.0])
            else: sc = SCMAX / max([max(np.max(np.abs(RES[l["id"]]["Vu_max_V_r"])), np.max(np.abs(RES[l["id"]]["Vu_min_V_r"]))) for l in Ls] + [1.0])
            for l in Ls:
                r = RES[l["id"]]; xs = np.asarray(r["x"])
                if key == "M": _diag2d(ax, l, xs, r["Mu_max"], BLUE, sc, side=-1); _diag2d(ax, l, xs, r["Mu_min"], RED, sc, side=-1)
                else: _diag2d(ax, l, xs, r["Vu_max_V_r"], AQUA, sc, side=1); _diag2d(ax, l, xs, r["Vu_min_V_r"], VIOLET, sc, side=1)
            _legend2d(fig, [(BLUE, BLUE, "Mu max (โมเมนต์บวก วาดด้านล่าง/ขวาของคาน)", "p"), (RED, RED, "Mu min (โมเมนต์ลบ วาดด้านบน/ซ้าย)", "p")] if key == "M" else
                           [(AQUA, AQUA, "Vu max", "p"), (VIOLET, VIOLET, "Vu min", "p")])
            nm = "fig7%s_%s_%s.png" % ("abcd"[len(names)], "bmd" if key == "M" else "sfd", "floor" if lev == F else "roof")
            fig.tight_layout(rect=(0, 0.03, 1, 1)); FG.save(fig, nm)
            names.append((nm.replace(".png", sfx + ".png"), (LVT["th"] + " +%.2f" % ZF) if lev == F else "คานหลังคา +%.2f" % ZR))
    return names

def flat_fem_fig():
    """FEM flat-slab roof: deflection (service, mm) and factored moments Mx, My (kg-m/m) over the plate mesh"""
    if not (FLAT and FLAT.get("fem")): return
    import numpy as _np
    ms = FLAT["fem"]["mesh"]; xs, ys = _np.array(ms["xs"]), _np.array(ms["ys"])
    W = _np.full((len(ys), len(xs)), _np.nan)
    for (i, j), w in zip(ms["wn"], ms["w"]): W[j, i] = w
    MX = _np.full((len(ys) - 1, len(xs) - 1), _np.nan); MY = MX.copy()
    for (i, j), m in zip(ms["el"], ms["m"]): MX[j, i], MY[j, i] = m[0], m[1]
    fig, axs = plt.subplots(1, 3, figsize=(12.5, 6.2))
    for ax, (Z, ttl, cm, nodes) in zip(axs, ((W, "การแอ่นตัว D+L (มม.)", "viridis_r", True), (MX, "Mx ประลัย (กก.-ม./ม.) + ท้องพื้นรับดึง", "RdBu_r", False), (MY, "My ประลัย (กก.-ม./ม.)", "RdBu_r", False))):
        if nodes: pc = ax.contourf(xs, ys, _np.ma.masked_invalid(Z), 14, cmap=cm)
        else:
            v = float(_np.nanpercentile(_np.abs(Z), 95)) or 1.0; pc = ax.pcolormesh(xs, ys, _np.ma.masked_invalid(Z), cmap=cm, vmin=-v, vmax=v, shading="flat")
        fig.colorbar(pc, ax=ax, shrink=0.75)
        for cid, c in FLAT["cols"].items(): ax.plot(c["x"], c["y"], "s", ms=4, color="#222"); ax.text(c["x"] + 0.1, c["y"] + 0.1, cid, fontsize=6)
        ax.set_title(ttl, fontsize=9); ax.set_aspect("equal"); ax.set_xlim(xs.min() - 0.3, xs.max() + 0.3); ax.set_ylim(ys.max() + 0.3, ys.min() - 0.3); ax.tick_params(labelsize=7)
    fig.text(0.5, 0.02, "FEM แผ่นพื้นต่อเนื่องทั้งผืน (Kirchhoff ACM %d ชิ้น) ; เสา = จุดรองรับ + สปริงหมุน 4EcIc/H ; ค่าบวก = โมเมนต์ท้องพื้นรับดึง ; สีโมเมนต์อิ่มที่ P95 (ยอดที่หัวเสาสูงกว่า)" % FLAT["fem"]["n_el"], ha="center", fontsize=8)
    FG.save(fig, "flat_fem.png")

# ======================================================================= PER-LEVEL VIEWS (multi-storey: every floor gets its own 2D load / BMD / SFD / load-path plans)
import copy as _cp, json as _json
_G0 = dict(LINES=LINES, LN=LN, RES=RES, SLABS=SLABS, BEAM_SPANS=BEAM_SPANS, CBEAMS=CBEAMS, COLUMNS=COLUMNS, STAIRS=STAIRS, ZF=ZF)
def _zfloor(m_):
    """elevation of typical floor m (2..N) : floor top + storey heights below"""
    sh_ = STORY_H if isinstance(STORY_H, (list, tuple)) else [STORY_H] * NSTORY
    return GEO["floor_top"] + sum(float(sh_[i]) for i in range(min(m_ - 1, len(sh_))))
def level_views():
    """[(view, overrides)] ; view = dict(sfx, k, name, z, floors) ; the first view (sfx "") is the ground-beam level as before"""
    V = []
    if EXPL:
        for q_ in PLEV:
            k_ = q_["k"]; Ls = [l for l in LINES if l["level"] == F and LEV(l) == k_]
            if not Ls and k_ > 1: continue
            o_ = dict(LINES=Ls + [l for l in LINES if l["level"] != F], SLABS=[z for z in SLABS if int(z.get("lev") or 1) == k_],
                      BEAM_SPANS=[s_ for s_ in BEAM_SPANS if s_["level"] != F or LEV(LN[s_["line"]]) == k_],
                      CBEAMS=[c_ for c_ in CBEAMS if c_["level"] != F or int(c_.get("lev") or 1) == k_],
                      COLUMNS=[c_ for c_ in COLUMNS if COLTOP(c_["id"]) >= k_], STAIRS=STAIRS if k_ == 1 else [], ZF=LEVZ.get(k_, ZF))
            V.append((dict(sfx="" if k_ == 1 else "_L%d" % k_, k=k_, name=LEVNAME.get(k_, "ชั้น %d" % k_), z=LEVZ.get(k_, ZF), floors=[k_]), o_))
        return V
    V.append((dict(sfx="", k=1, name="ชั้น 1 (คานคอดิน)" if NSTORY > 1 else "คานคอดิน", z=ZF, floors=[1]), {}))
    if NSTORY > 1:
        grp = {}
        for m_ in range(2, NSTORY + 1):
            v_ = FVAR.get(m_) or {}; grp.setdefault(_json.dumps(v_, sort_keys=True, default=str), []).append(m_)
        for key_, ms_ in grp.items():
            m0 = ms_[0]; v_ = FVAR[m0]
            try: out_ = FLOOR_RES.get(m0) or floor_solve(v_)[0]
            except Exception as er: print("level view floor %d:" % m0, er); out_ = {}
            Ls = []
            for l in LINES:
                if l["level"] != F: continue
                if l["id"] not in out_: continue
                q = dict(l); D_, L_, PD_, PL_ = floor_items(l, v_)
                q.update(D=D_, L=L_, PD=PD_, PL=PL_, wall=[(a_, b_, w_ * v_.get("wall", 1.0), t_) for (a_, b_, w_, t_) in l["wall"]]); Ls.append(q)
            if not Ls: continue
            R_ = dict(RES); R_.update(out_)
            ds_ = set(v_.get("del_slabs") or []); dsp_ = set(v_.get("del_spans") or [])
            sl_ = []
            for z in SLABS:
                if z["id"] in ds_: continue
                if z["kind"] == "ground": z = dict(z, kind="twoway")          # slab on grade → suspended slab on the upper floors
                sl_.append(z)
            o_ = dict(LINES=Ls + [l for l in LINES if l["level"] != F], LN={**LN, **{q["id"]: q for q in Ls}}, RES=R_, SLABS=sl_,
                      BEAM_SPANS=[s_ for s_ in BEAM_SPANS if s_["level"] != F or ("%s-%d" % (s_["line"], s_["span_no"]) not in dsp_ and s_["line"] in out_)],
                      COLUMNS=[c_ for c_ in COLUMNS if c_["id"] not in NO_UPPER], STAIRS=[], ZF=_zfloor(m0))
            nm_ = ("ชั้น %d" % m0) if len(ms_) == 1 else ("ชั้น %d–%d" % (ms_[0], ms_[-1]) if ms_ == list(range(ms_[0], ms_[-1] + 1)) else "ชั้น " + ", ".join(map(str, ms_)))
            V.append((dict(sfx="_L%d" % m0, k=m0, name=nm_, z=_zfloor(m0), floors=ms_), o_))
    return V
class _View:
    """swap this module's model globals (and the save name suffix) for one level"""
    def __init__(s, v, o): s.v, s.o = v, o
    def __enter__(s):
        g = globals(); s.old = {k_: g[k_] for k_ in s.o}; g.update(s.o)
        s.lvt = dict(LVT); k_ = s.v["k"]; LVT["k"] = k_
        if k_ > 1 or EXPL and NSTORY > 1:
            LVT.update(en="LEVEL %s" % s.v["name"].replace("ชั้น", "FLOOR").replace("(คานคอดิน)", "(GROUND BEAM)").replace("หลังคา ค.ส.ล.", "RC ROOF") if k_ > 1 else "GROUND-BEAM",
                       en2="FLOOR BEAMS" if k_ > 1 else "GROUND BEAMS", en3="floor beams" if k_ > 1 else "ground beams", th=("คาน" + s.v["name"]) if k_ > 1 else "คานคอดิน")
            LVT["en"] = LVT["en"].replace("LEVEL FLOOR", "FLOOR")
        s.save0 = FG.save; sfx = s.v["sfx"]
        FG.save = lambda fig, name, _s=s.save0: _s(fig, name.replace(".png", sfx + ".png"))
        return s
    def __exit__(s, *a):
        globals().update(s.old); LVT.clear(); LVT.update(s.lvt); FG.save = s.save0
def fig6_story(st, sfx):
    """column loads of storey st (2..N): Pu and ratio of that storey (sizes and colours as fig6)"""
    cs_ = [(c, [q for q in (c.get("storeys") or []) if q.get("st") == st]) for c in COLUMNS]
    cs_ = [(c, q[0]) for c, q in cs_ if q]
    if not cs_: return None
    fig, (ax,) = _plan2d(); _base2d(ax, Rf if False else F, "COLUMN LOADS STOREY %d (plan) — Pu (t), ratio, %s" % (st, FCT2))
    Pm = max(q["Pu"] for c, q in cs_) or 1.0; cm = matplotlib.colormaps["RdYlGn_r"]
    for c, q in cs_:
        r = q.get("ratio", 0.0); rad = 0.18 + 0.42 * max(q["Pu"] / Pm, 0.0) ** 0.5
        ax.add_patch(Circle((c["x"], c["y"]), rad, fc=cm(min(1.0, r)), ec="#333", lw=0.6, alpha=0.75, zorder=7))
        ax.text(c["x"] + rad + 0.08, c["y"] - rad - 0.02, "%s\nPu %.1f t\nratio %.2f" % (c["id"], q["Pu"] / 1000, r), fontsize=5.6, color=INK, va="bottom", ha="left", zorder=21,
                bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#999", lw=0.4, alpha=0.93), linespacing=1.05)
    sm = matplotlib.cm.ScalarMappable(cmap=cm, norm=matplotlib.colors.Normalize(0, 1)); cb_ = fig.colorbar(sm, ax=ax, orientation="horizontal", fraction=0.025, pad=0.02, shrink=0.5)
    cb_.set_label("ratio ของเสาชั้น %d ; ขนาดวงกลมแปรตาม Pu (สูงสุด %.1f t)" % (st, Pm / 1000), fontsize=7.5)
    nm = "fig6_column_S%d.png" % st; fig.tight_layout(); FG.save(fig, nm); return nm

# ----------------------------------------------------------------------- 12. 2D summary plans (replace the 3D renders)
def _gridsum(ax, pad=1.7, dims=True):
    xs_ = sorted(X.items(), key=lambda kv: kv[1]); ys_ = sorted(Y.items(), key=lambda kv: kv[1])
    for k, v in xs_:
        ax.plot([v, v], [EY0 - pad + 0.45, EY1 + pad - 0.45], color="#9a9a9a", lw=0.45, ls=(0, (10, 3, 2, 3)), zorder=0)
        for yy in (EY0 - pad, EY1 + pad): ax.text(v, yy, k, color=INK, fontsize=8.5, weight="bold", ha="center", va="center", zorder=30, bbox=dict(boxstyle="circle,pad=0.28", fc="white", ec=INK, lw=0.7))
    for k, v in ys_:
        ax.plot([EX0 - pad + 0.45, EX1 + pad - 0.45], [v, v], color="#9a9a9a", lw=0.45, ls=(0, (10, 3, 2, 3)), zorder=0)
        for xx in (EX0 - pad, EX1 + pad): ax.text(xx, v, k, color=INK, fontsize=8.5, weight="bold", ha="center", va="center", zorder=30, bbox=dict(boxstyle="circle,pad=0.28", fc="white", ec=INK, lw=0.7))
    if dims:
        def dim(p0, p1, at, horiz, txt):
            P0, P1 = ((p0, at), (p1, at)) if horiz else ((at, p0), (at, p1))
            ax.annotate("", P0, P1, arrowprops=dict(arrowstyle="|-|", color=INK2, lw=0.5, mutation_scale=3, shrinkA=0, shrinkB=0))
            if horiz: ax.text((p0 + p1) / 2, at - 0.05, txt, ha="center", va="bottom", fontsize=6.8, color=INK2)
            else: ax.text(at - 0.05, (p0 + p1) / 2, txt, ha="right", va="center", rotation=90, fontsize=6.8, color=INK2)
        xv = [v for _, v in xs_]; yv = [v for _, v in ys_]
        for a, b in zip(xv[:-1], xv[1:]): dim(a, b, EY0 - 0.75, True, "%.2f" % (b - a))
        for a, b in zip(yv[:-1], yv[1:]): dim(a, b, EX0 - 0.75, False, "%.2f" % (b - a))
def plan_sum(fname, title, lev=F):
    """2D summary plan of one level (current view): slabs (id, kind, span), beams to width with mark b×h and line-span, columns with type and size"""
    W_, D_ = EX1 - EX0 + 3.4, EY1 - EY0 + 3.4
    fig, ax = plt.subplots(figsize=(10.5, 10.5 * min(1.45, max(0.55, D_ / W_)))); fig.patch.set_facecolor("white"); pad = 1.7
    _gridsum(ax, pad)
    if lev == F:
        for z in SLABS:
            x1, x2 = z["x"]; y1, y2 = z["y"]
            ax.add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1, fc=VC.get(z["kind"], VC["plank"]), ec="#9a9a9a", lw=0.3, alpha=0.6, zorder=1))
            kd_ = {"plank": "ทางเดียว ↔%s" % str(z.get("span", "")).upper(), "twoway": "หล่อในที่", "ground": "วางบนดิน", "cant": "พื้นยื่น"}.get(z["kind"], z["kind"])
            ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.28, "%s\n%s" % (z["id"], kd_), fontsize=6.6, color="#3f007d", weight="bold", ha="center", va="center", zorder=12, linespacing=1.0)
    for s in BEAM_SPANS:
        if s["level"] != lev: continue
        l = LN[s["line"]]; bw = max(s["b"] / 100, 0.12)
        r = Rectangle((s["x1"], l["fixed"] - bw / 2), s["x2"] - s["x1"], bw) if l["orient"] == "x" else Rectangle((l["fixed"] - bw / 2, s["x1"]), bw, s["x2"] - s["x1"])
        r.set(fc="#dcdcdc" if lev == F else "#cfe0f2", ec="#333", lw=0.5, zorder=4); ax.add_patch(r)
        xm, ym = FG.line_xy(l, (s["x1"] + s["x2"]) / 2)
        ax.text(xm, ym, "%s %d×%d\n%s-%d" % (s.get("group", ""), s["b"], s["h"], s["line"], s["span_no"]), fontsize=5.9, color="#7f0000" if lev == F else "#08306b", ha="center", va="center",
                rotation=0 if l["orient"] == "x" else 90, bbox=dict(boxstyle="round,pad=0.13", fc="white", ec="#888", lw=0.35, alpha=0.95), zorder=14, linespacing=1.0)
    for cb in CBEAMS:
        pts = (cb.get("g") or {}).get("pts") or []
        if (cb["level"] == F) == (lev == F) and len(pts) > 1:
            ax.plot([p_[0] for p_ in pts], [p_[1] for p_ in pts], color="#555", lw=4, solid_capstyle="butt", zorder=4)
            p_ = pts[len(pts) // 2]; ax.text(p_[0], p_[1], cb["id"], fontsize=6.2, color="#7f0000", ha="center", va="center", bbox=dict(boxstyle="round,pad=0.13", fc="white", ec="#888", lw=0.35), zorder=14)
    for c in COLUMNS:
        if lev != F and not c["upper"]: continue
        sc_ = c["sec"]; b_, h_ = sc_["b"] / 100, sc_.get("h", sc_["b"]) / 100
        ax.add_patch(Rectangle((c["x"] - b_ / 2, c["y"] - h_ / 2), b_, h_, fc="#333" if c["upper"] else "#888", ec="#000", lw=0.5, zorder=8))
        ax.text(c["x"] + max(b_, 0.2) / 2 + 0.06, c["y"] + max(h_, 0.2) / 2 + 0.06, "%s (%s)\n%d×%d" % (c["id"], c.get("type") or "-", sc_["b"], sc_.get("h", sc_["b"])),
                fontsize=5.6, color="#222", va="top", ha="left", zorder=13, linespacing=1.0)
    for p_ in ((POOLS or []) if lev == F else []):                 # swimming pools of this level: wall outline + mark
        if not p_.get("placed") or int(p_["lev"]) != int(LVT.get("k", 1)): continue
        (xa, xb), (ya, yb) = p_["x"], p_["y"]; h_ = p_["tw"] / 2
        ax.add_patch(Rectangle((xa - h_, ya - h_), xb - xa + 2 * h_, yb - ya + 2 * h_, fill=False, ec="#0d47a1", lw=2.2, zorder=9))
        ax.add_patch(Rectangle((xa + h_, ya + h_), xb - xa - 2 * h_, yb - ya - 2 * h_, fc="#bbdefb", ec="#0d47a1", lw=0.8, alpha=0.5, zorder=2))
        ax.text((xa + xb) / 2, (ya + yb) / 2 - 0.35, "สระว่ายน้ำ %s\nน้ำลึก %.2f ม. ผนัง %.2f / พื้น %.2f" % (p_["id"], p_["Hw"], p_["tw"], p_["tb"]), fontsize=7, color="#0d47a1", weight="bold",
                ha="center", va="center", zorder=15, bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#0d47a1", lw=0.5, alpha=0.9))
    for sw_ in (SW_LEGS if lev == F else []):
        try:
            h_ = sw_["t"] / 200.0                          # wall thickness (cm) drawn to scale
            if sw_["orient"] == "x": r_ = Rectangle((min(sw_["x1"], sw_["x2"]), sw_["y1"] - h_), abs(sw_["x2"] - sw_["x1"]), 2 * h_)
            else: r_ = Rectangle((sw_["x1"] - h_, min(sw_["y1"], sw_["y2"])), 2 * h_, abs(sw_["y2"] - sw_["y1"]))
            r_.set(fc="#2e7d32", ec="#1b5e20", lw=0.4, zorder=7); ax.add_patch(r_)
        except Exception: pass
    items = [("#dcdcdc" if lev == F else "#cfe0f2", "คาน (เบอร์ ก×ล ซม. / แนว-ช่วง)"), ("#333", "เสา (ชนิด, ขนาด ซม.)")] + ([("#2e7d32", "ผนังรับแรงเฉือน / ปล่องลิฟต์")] if SW_LEGS and lev == F else [])
    if lev == F: items += [(VC[k], n) for k, n in (("plank", "PS พื้นสำเร็จทางเดียว"), ("twoway", "S พื้นหล่อในที่"), ("ground", "พื้นวางบนดิน"), ("cant", "พื้นยื่น")) if any(z["kind"] == k for z in SLABS)]
    ax.legend(handles=[Patch(fc=c_, ec="#555", lw=0.4, label=n_) for c_, n_ in items], loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=min(4, len(items)), fontsize=7.5, frameon=False)
    swall_plan(ax, pools=(lev == F))            # lift core / structural walls on the plan
    ax.set_xlim(EX0 - pad - 0.5, EX1 + pad + 0.5); ax.set_ylim(EY1 + pad + 0.5, EY0 - pad - 0.5); ax.set_aspect("equal"); ax.axis("off"); ucs2d(ax)
    ax.set_title(title, fontsize=10, weight="bold", loc="center")
    fig.tight_layout(); FG.save(fig, fname)
def roof_plan_sum(fname="sum_roof.png"):
    """2D roof framing plan: RC roof beams (mark b×h) + steel roof members by kind (ridge/hip/valley/rafter/purlin/post), outline dashed"""
    STEEL_ROOF_ = bool(SCOPE_ROOF) and ROOF_EDIT.get("type") not in ("flat", "none")
    rc_ = any(s_["level"] == Rf for s_ in BEAM_SPANS)
    if not (STEEL_ROOF_ or rc_ or (FLAT and FLAT.get("panels"))): return None
    W_, D_ = EX1 - EX0 + 3.4, EY1 - EY0 + 3.4
    fig, ax = plt.subplots(figsize=(10.5, 10.5 * min(1.45, max(0.55, D_ / W_)))); fig.patch.set_facecolor("white"); pad = 1.7
    _gridsum(ax, pad)
    for c in COLUMNS:
        if not c["upper"]: continue
        b_ = c["sec"]["b"] / 100; ax.add_patch(Rectangle((c["x"] - b_ / 2, c["y"] - b_ / 2), b_, b_, fc="#333", ec="#000", lw=0.5, zorder=8))
        ax.text(c["x"] + 0.14, c["y"] + 0.14, c["id"], fontsize=5.6, color="#555", va="top", zorder=13)
    if FLAT and FLAT.get("panels") and not STEEL_ROOF_:
        for P_ in FLAT["panels"]:
            ax.add_patch(Rectangle((P_["x"][0], P_["y"][0]), P_["x"][1] - P_["x"][0], P_["y"][1] - P_["y"][0], fc=VC["twoway"], ec="#777", lw=0.4, alpha=0.6, zorder=1))
            ax.text((P_["x"][0] + P_["x"][1]) / 2, (P_["y"][0] + P_["y"][1]) / 2, "%s\nt %.2f" % (P_["id"], FLAT["t"]), fontsize=6.5, ha="center", va="center", zorder=12)
    for s in BEAM_SPANS:
        if s["level"] != Rf: continue
        l = LN[s["line"]]; bw = max(s["b"] / 100, 0.12)
        r = Rectangle((s["x1"], l["fixed"] - bw / 2), s["x2"] - s["x1"], bw) if l["orient"] == "x" else Rectangle((l["fixed"] - bw / 2, s["x1"]), bw, s["x2"] - s["x1"])
        r.set(fc="#cfe0f2", ec="#333", lw=0.5, zorder=4); ax.add_patch(r)
        xm, ym = FG.line_xy(l, (s["x1"] + s["x2"]) / 2)
        ax.text(xm, ym, "%s %d×%d" % (s.get("group", ""), s["b"], s["h"]), fontsize=5.9, color="#08306b", ha="center", va="center", rotation=0 if l["orient"] == "x" else 90,
                bbox=dict(boxstyle="round,pad=0.13", fc="white", ec="#888", lw=0.35, alpha=0.95), zorder=14)
    KC = {"ridge": ("#b2182b", 2.2), "hip": ("#d6604d", 1.6), "valley": ("#2166ac", 1.6), "rafter": ("#7a5c2e", 0.7), "purlin": ("#9e9e9e", 0.45), "post": ("#000", 1.8), "truss": ("#6a3d9a", 1.0), "trusspost": ("#6a3d9a", 1.0), "plate": ("#444", 1.8)}
    used = []
    for m_ in (RMEM_ if STEEL_ROOF_ else []):
        c_, lw_ = KC.get(m_["kind"], ("#555", 0.8))
        if m_["kind"] == "post" or (abs(m_["a"][0] - m_["b"][0]) < 1e-6 and abs(m_["a"][1] - m_["b"][1]) < 1e-6):
            ax.plot([m_["a"][0]], [m_["a"][1]], marker="s", ms=3.2, color="#000", zorder=9)
        else: ax.plot([m_["a"][0], m_["b"][0]], [m_["a"][1], m_["b"][1]], color=c_, lw=lw_, zorder=6 if lw_ > 0.6 else 5, ls="--" if m_["kind"].startswith("truss") else "-")
        if m_["kind"] not in used: used.append(m_["kind"])
    ox = (roof_outline() or [[]])[0] if STEEL_ROOF_ else []
    if ox: ax.plot([p[0] for p in ox] + [ox[0][0]], [p[1] for p in ox] + [ox[0][1]], color="#555", lw=0.8, ls=(0, (4, 2)), zorder=5)
    TH = {"ridge": "อกไก่", "hip": "ตะเข้สัน", "valley": "ตะเข้ราง", "rafter": "จันทัน", "purlin": "แป", "post": "เสาดั้ง", "truss": "โครงถัก", "trusspost": "โครงถัก", "plate": "อเส/แผ่นยึด"}
    nm_ = {}
    try:
        for k_, v_ in (STEEL or {}).items():
            if isinstance(v_, dict) and v_.get("name"): nm_[k_] = v_["name"]
    except Exception: pass
    h_ = [Line2D([], [], color=KC.get(k, ("#555", 1))[0], lw=max(1.0, KC.get(k, ("#555", 1))[1]), label=TH.get(k, k) + ((" — " + nm_[k].split(") ")[-1]) if nm_.get(k) else "")) for k in used if k != "trusspost"]
    if rc_: h_.insert(0, Patch(fc="#cfe0f2", ec="#333", label="คานหลังคา ค.ส.ล. (เบอร์ ก×ล ซม.)"))
    if h_: ax.legend(handles=h_, loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=3, fontsize=7.2, frameon=False)
    ax.set_xlim(EX0 - pad - 0.5, EX1 + pad + 0.5); ax.set_ylim(EY1 + pad + 0.5, EY0 - pad - 0.5); ax.set_aspect("equal"); ax.axis("off"); ucs2d(ax)
    ax.set_title("แปลนโครงหลังคา +%.2f (2 มิติ)" % ZR, fontsize=10, weight="bold", loc="center")
    fig.tight_layout(); FG.save(fig, fname); return fname
def run_level_views():
    """multi-storey: per-level figures ; writes lv_views.json (views, their figure files) for report.py"""
    out = []; st6 = []; f7 = fig7(roof=True)
    V = level_views()
    for i_, (v, o) in enumerate(V):
        ent = dict(v, figs={}, fig7=[])
        with _View(v, o):
            try:
                if i_ > 0 or EXPL:
                    slab_transfer_fig(); fig1(); fig2(); fig3(); fig5()
                    ent["fig7"] = fig7(roof=False, sfx=v["sfx"])
                ent["figs"] = {k_: k_.replace(".png", v["sfx"] + ".png") for k_ in ("slab_transfer.png", "fig1_wall.png", "fig2_slabD.png", "fig3_slabL.png", "fig5_combo.png")}
                for st in v["floors"]:
                    if 2 <= st <= NSTORY:
                        n_ = fig6_story(st, "")
                        if n_: st6.append((n_.replace(".png", v["sfx"] + ".png"), st))
                plan_sum("sum_plan.png", "แปลนสรุปโครงสร้าง %s +%.2f — เบอร์คาน (ก×ล ซม.) พื้น และเสา (2 มิติ)" % (v["name"], v["z"]))
                ent["sum"] = "sum_plan%s.png" % v["sfx"]
            except Exception as er:
                import traceback; traceback.print_exc(); print("level view %s:" % v["name"], er)
        out.append(ent)
    if not EXPL or len(V) == 1: out[0]["fig7"] = [x for x in f7 if "floor" in x[0]]
    roof7 = [x for x in f7 if "roof" in x[0]]
    try: footing_plan_fig("sum_ftg.png", sizes=True)
    except Exception as er: print("sum_ftg:", er)
    try: rp_ = roof_plan_sum()
    except Exception as er: rp_ = None; print("roof_plan_sum:", er)
    _json.dump(dict(views=out, roof7=roof7, fig6=st6, roof=rp_), open(os.path.join(FG.OUT, "lv_views.json"), "w"), ensure_ascii=False, default=str)
    _json.dump([x[0] for x in (out[0]["fig7"] + roof7)], open(os.path.join(FG.OUT, "fig7_list.json"), "w"))

if __name__ == "__main__":
    try: flat_fem_fig()
    except Exception as er: print("flat_fem_fig:", er)
    try: flat_rebar_figs()
    except Exception as er: print("flat_rebar_figs:", er)
    lat_plan(SEISR, "lat_seis.png", "SEISMIC STORY SHEAR TO COLUMN TOPS (มยผ. 1301/1302)", "#8e24aa", "E")
    lat_plan(WINDR, "lat_wind.png", "WIND STORY FORCE TO COLUMN TOPS (มยผ. 1311-50)", "#00838f", "W")
    for k_, f_ in (("E", "lat3d_E.png"), ("W", "lat3d_W.png")):
        try: lat_story_fig(k_, f_)
        except Exception as er: print("lat_story_fig:", er)
    slab_transfer_fig(); footing_plan_fig(); fig1(); fig2(); fig3(); fig4(); fig5(); fig6(); run_level_views()
    group_figs(); mod_figs(); col_figs(); footing_figs(); strap_figs(); steel_figs()
    FG.slab_figs(); FG.model3d(Rf, "model3d_roof.png")       # 3D roof render stays in section 7 ; section 12 = 2D summary plans (run_level_views)
    print("ok")
