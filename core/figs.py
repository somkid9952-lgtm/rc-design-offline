# -*- coding: utf-8 -*-
import os as _os_pd; P_DIR = _os_pd.environ.get("RC_PROJ_DIR") or _os_pd.path.dirname(_os_pd.path.abspath(__file__))   # project folder: env RC_PROJ_DIR or this script's folder
import os, math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, FancyArrowPatch
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from engine import *
from qto import QTO

OUT = P_DIR + "/fig"; os.makedirs(OUT, exist_ok=True)
import rfonts; plt.rcParams.update({"font.family": rfonts.MPL, "font.size": 8})
ZF, ZR = GEO["floor_top"], GEO["z_roof"]
C_W10, C_W20, C_D, C_L, C_U = "#2b7bba", "#d7301f", "#555555", "#1a9850", "#7b3294"

def line_xy(l, t):
    if l["orient"] == "x": return t, l["fixed"]
    return l["fixed"], t

def base3d(ax, z=ZF, roof=False, cols=True, title=""):
    for l in LINES:
        if (l["level"] == Rf) != roof: continue
        zz = ZR if roof else ZF
        x1, y1 = line_xy(l, l["a"]); x2, y2 = line_xy(l, l["b"])
        ax.plot([x1, x2], [y1, y2], [zz, zz], color="k", lw=2.2 if not l["id"].startswith(("F-BC", "F-X", "F-Y")) else 1.4)
    if cols:
        for c in COLS:
            x, y = cxy(c)
            ax.plot([x, x], [y, y], [GEO["ftg_base"] + GEO["ftg_t"], ZR], color="#888", lw=2.5)
    ax.set_xlabel("X (m)  grid 1-5"); ax.set_ylabel("Y (m)  grid A-D"); ax.set_zlabel("Z (m)")
    ax.set_xlim(-0.5, 14.5); ax.set_ylim(-0.5, 7.5); ax.set_zlim(-1.2, 6.0)
    ax.set_box_aspect((14.5, 8, 5))
    ax.view_init(elev=28, azim=-60)
    for k, v in X.items(): ax.text(v, -0.9, ZF, k, color="#b2182b", fontsize=9, weight="bold")
    for k, v in Y.items(): ax.text(-1.0, v, ZF, k, color="#b2182b", fontsize=9, weight="bold")
    if title: ax.set_title(title, fontsize=10, weight="bold")

def arrows(ax, l, segs, color, scale, zz, step=0.25, label_each=True, fmt="{:.0f}"):
    for (a, b, w, *r) in segs:
        n = max(2, int((b - a) / step) + 1)
        ts = np.linspace(a, b, n)
        for t in ts:
            x, y = line_xy(l, t)
            Lh = w * scale
            ax.quiver(x, y, zz + Lh, 0, 0, -Lh, color=color, arrow_length_ratio=0.25, lw=0.7)
        x1, y1 = line_xy(l, a); x2, y2 = line_xy(l, b)
        ax.plot([x1, x2], [y1, y2], [zz + w * scale] * 2, color=color, lw=1)
        if label_each:
            xm, ym = line_xy(l, (a + b) / 2)
            ax.text(xm, ym, zz + w * scale + 0.15, fmt.format(w), color=color, fontsize=6.5)

def save(fig, name):
    p = os.path.join(OUT, name)
    fig.savefig(p, dpi=150, bbox_inches="tight"); plt.close(fig)
    from PIL import Image, ImageOps
    im = Image.open(p).convert("RGB")
    bb = ImageOps.invert(im).point(lambda v: 255 if v > 12 else 0).getbbox()
    if bb:
        bb = (max(0, bb[0] - 12), max(0, bb[1] - 12), min(im.width, bb[2] + 12), min(im.height, bb[3] + 12))
        im.crop(bb).save(p)

def fig1():
    fig = plt.figure(figsize=(11, 7.2)); ax = fig.add_subplot(111, projection="3d")
    base3d(ax, title="Fig.1  Wall loads on ground-floor beams (kg/m)  -  blue: 10 cm wall 540 kg/m, red: 20 cm wall 1,080 kg/m")
    for l in LINES:
        for (a, b, w, t) in l["wall"]:
            arrows(ax, l, [(a, b, w)], C_W20 if t == "20" else C_W10, 0.0018, ZF)
    save(fig, "fig1_wall.png")

def fig2():
    fig = plt.figure(figsize=(11, 8.5)); ax = fig.add_subplot(111, projection="3d")
    base3d(ax, title="Fig.2  Slab DL+SDL and beam self-weight on floor beams (kg/m)")
    for l in LINES:
        if l["level"] != F: continue
        segs = [(a, b, w) for (a, b, w, tag) in l["D"] if tag == "SW"]
        arrows(ax, l, segs, "#999999", 0.0018, ZF, step=0.5, label_each=False)
        segs = [(a, b, w) for (a, b, w, tag) in l["D"] if tag.startswith(("PS", "S1"))]
        arrows(ax, l, segs, C_D, 0.0018, ZF + 192 * 0.0018)
    for s in SLABS:
        x1, x2 = s["x"]; y1, y2 = s["y"]
        col = {"plank": "#fdd49e", "twoway": "#c6dbef", "ground": "#e5e5e5"}[s["kind"]]
        ax.add_collection3d(Poly3DCollection([[(x1, y1, ZF - 0.02), (x2, y1, ZF - 0.02), (x2, y2, ZF - 0.02), (x1, y2, ZF - 0.02)]],
                                             facecolor=col, alpha=0.45, edgecolor="#999"))
        ax.text((x1 + x2) / 2, (y1 + y2) / 2, ZF, s["id"], fontsize=7, color="#7f2704")
    save(fig, "fig2_slabD.png")

def fig3():
    fig = plt.figure(figsize=(11, 8.5)); ax = fig.add_subplot(111, projection="3d")
    base3d(ax, title="Fig.3  Slab live load LL = 200 kg/m2 transferred to floor beams (kg/m)")
    for l in LINES:
        if l["level"] != F: continue
        segs = [(a, b, w) for (a, b, w, *r) in l["L"]]
        arrows(ax, l, segs, C_L, 0.004, ZF)
    save(fig, "fig3_slabL.png")

def fig4():
    fig = plt.figure(figsize=(11, 7.2)); ax = fig.add_subplot(111, projection="3d")
    base3d(ax, roof=True, title="Fig.4  Roof DL (grey) and LL (green) on roof beams (kg/m)")
    for lid, tr in ROOF_TRIB.items():
        l = LN[lid]
        arrows(ax, l, [(l["a"], l["b"], ROOF_D * tr)], C_D, 0.006, ZR, step=0.6)
        arrows(ax, l, [(l["a"], l["b"], ROOF_L * tr)], C_L, 0.006, ZR + ROOF_D * tr * 0.006, step=0.6)
    # roof steel
    for q in QTO["steel"]:
        pass
    for i in range(13):
        x = float(i); y0 = 0 if x <= 8.5 else 1.14
        ax.plot([x, x], [y0, 6.85], [ZR + 0.25] * 2, color="#fdae61", lw=0.6)
    for y in [0, 1.14, 2.28, 3.43, 4.57, 5.71, 6.85]:
        ax.plot([0, 8.5 if y < 1 else 12], [y, y], [ZR + 0.2] * 2, color="#d95f02", lw=1.0)
    save(fig, "fig4_roof.png")

def fig5():
    fig = plt.figure(figsize=(11, 13))
    for k, (ttl, fd, fl) in enumerate([("Fig.5a  Total service load DL+LL on beams (kg/m)", 1.0, 1.0),
                                       ("Fig.5b  Factored load 1.4DL + 1.7LL on beams (kg/m)", 1.4, 1.7)]):
        ax = fig.add_subplot(2, 1, k + 1, projection="3d")
        base3d(ax, title=ttl); base3d(ax, roof=True, cols=False)
        for l in LINES:
            zz = ZR if l["level"] == Rf else ZF
            # sum of distributed loads in pieces
            brk = sorted(set([l["a"], l["b"]] + [s[0] for s in l["D"] + l["L"]] + [s[1] for s in l["D"] + l["L"]]))
            segs = []
            for a, b in zip(brk[:-1], brk[1:]):
                m = (a + b) / 2
                w = fd * sum(s[2] for s in l["D"] if s[0] <= m <= s[1]) + fl * sum(s[2] for s in l["L"] if s[0] <= m <= s[1])
                if b - a > 1e-6: segs.append((a, b, w))
            arrows(ax, l, segs, C_U if k else "#e66101", 0.0011, zz, step=0.4)
            for (xp, P, src) in l["PD"]:
                PL = [p[1] for p in l["PL"] if p[2] == src][0]
                x, y = line_xy(l, xp); Pt = fd * P + fl * PL
                ax.quiver(x, y, zz + 1.6, 0, 0, -1.6, color="r", lw=1.6, arrow_length_ratio=0.15)
                ax.text(x, y, zz + 1.7, "P=%.0f kg" % Pt, color="r", fontsize=6.5)
    save(fig, "fig5_combo.png")

def fig6():
    fig = plt.figure(figsize=(11, 7.5)); ax = fig.add_subplot(111, projection="3d")
    base3d(ax, title="Fig.6  Column / pedestal loads: Pu (t) and Mu (t-m), factored 1.4DL+1.7LL")
    base3d(ax, roof=True, cols=False)
    Pm = max(c["Pu_p"] for c in COLUMNS)
    for c in COLUMNS:
        x, y = c["x"], c["y"]; z0 = GEO["ftg_base"] + GEO["ftg_t"]
        hgt = c["Pu_p"] / Pm * 2.5
        ax.quiver(x, y, z0 - 0.05 + hgt, 0, 0, -hgt, color="#b2182b", lw=2, arrow_length_ratio=0.12)
        ax.text(x + 0.15, y, ZR + 0.3, "%s\nPu=%.1f t\nMu=%.2f t-m" % (c["id"], c["Pu_p"] / 1000, max(c["sl_c"]["Mc"], c["sl_p"]["Mc"]) / 1000),
                fontsize=6.3, color="#67001f")
    save(fig, "fig6_column.png")

def fig7():
    fig = plt.figure(figsize=(11, 14))
    for k, (ttl, key) in enumerate([("Fig.7a  Bending moment diagram envelope Mu (kg-m) - floor (z=+0.45) & roof beams", "M"),
                                    ("Fig.7b  Shear force diagram Vu (kg) - 1.4DL+1.7LL", "V")]):
        ax = fig.add_subplot(2, 1, k + 1, projection="3d")
        base3d(ax, title=ttl); base3d(ax, roof=True, cols=False)
        for l in LINES:
            r = RES[l["id"]]; xs = r["x"]; zz = ZR if l["level"] == Rf else ZF
            if key == "M":
                vals = [(-r["Mu_max"], "#2166ac"), (-r["Mu_min"], "#b2182b")]; sc = 1 / 4000
            else:
                vals = [(r["Vu_max_V_r"], "#1b7837"), (r["Vu_min_V_r"], "#762a83")]; sc = 1 / 7000
            for v, col in vals:
                X_, Y_ = line_xy(l, xs)
                X_ = np.broadcast_to(X_, xs.shape); Y_ = np.broadcast_to(Y_, xs.shape)
                ax.plot(X_, Y_, zz + v * sc, color=col, lw=0.9)
                for i in range(0, len(xs), 6):
                    ax.plot([X_[i], X_[i]], [Y_[i], Y_[i]], [zz, zz + v[i] * sc], color=col, lw=0.3, alpha=0.6)
            # labels at extremes
            if key == "M":
                i = int(np.argmax(r["Mu_max"])); X_, Y_ = line_xy(l, xs[i])
                if r["Mu_max"][i] > 300: ax.text(X_, Y_, zz - r["Mu_max"][i] * sc - 0.2, "%.0f" % r["Mu_max"][i], fontsize=6, color="#2166ac")
                i = int(np.argmin(r["Mu_min"])); X_, Y_ = line_xy(l, xs[i])
                if r["Mu_min"][i] < -300: ax.text(X_, Y_, zz - r["Mu_min"][i] * sc + 0.1, "%.0f" % r["Mu_min"][i], fontsize=6, color="#b2182b")
            else:
                i = int(np.argmax(abs(r["Vu_max_V_r"]))); X_, Y_ = line_xy(l, xs[i])
                ax.text(X_, Y_, zz + r["Vu_max_V_r"][i] * sc + 0.1, "%.0f" % r["Vu_max_V_r"][i], fontsize=6, color="#1b7837")
    save(fig, "fig7_bmd_sfd.png")

# ---------------- 2D beam diagrams for each group's governing line
def beam_line_plot(lid, fname, hl=None):
    l = LN[lid]; r = RES[lid]; xs = r["x"]
    fig, axs = plt.subplots(4, 1, figsize=(8.2, 8.6), sharex=True, gridspec_kw=dict(height_ratios=[1.1, 1.1, 1.4, 1.2]))
    brk = sorted(set([l["a"], l["b"]] + [s[0] for s in l["D"] + l["L"]] + [s[1] for s in l["D"] + l["L"]]))
    for ax, (fd, fl, ttl, col) in zip(axs[:2], [(1, 1, "Service load  DL + LL  (kg/m, kg)", "#e66101"), (1.4, 1.7, "Factored load  1.4DL + 1.7LL  (kg/m, kg)", C_U)]):
        for a, b in zip(brk[:-1], brk[1:]):
            m = (a + b) / 2
            wD = sum(s[2] for s in l["D"] if s[0] <= m <= s[1]); wL = sum(s[2] for s in l["L"] if s[0] <= m <= s[1])
            w = fd * wD + fl * wL
            ax.fill_between([a, b], [0, 0], [w, w], color=col, alpha=0.35, step=None)
            ax.text(m, w * 1.02, "%.0f" % w, ha="center", fontsize=6.5)
        pmerge = {}
        for (xp, P, src) in l["PD"]:
            PL = [p[1] for p in l["PL"] if p[2] == src][0]
            pmerge[round(xp, 3)] = pmerge.get(round(xp, 3), 0) + fd * P + fl * PL
        for xp, Pt in pmerge.items():
            ax.annotate("", xy=(xp, 0), xytext=(xp, ax.get_ylim()[1] * 0.9), arrowprops=dict(arrowstyle="->", color="r", lw=1.5))
            ax.text(xp, ax.get_ylim()[1] * 0.92, "P=%.0f" % Pt, color="r", fontsize=7, ha="center")
        for (sid, x) in l["sups"]:
            ax.plot(x, 0, marker="^", ms=10, color="k")
        ax.set_title(ttl, fontsize=8.5, loc="left"); ax.grid(alpha=0.3)
    ax = axs[2]
    ax.plot(xs, r["Mu_max"], color="#2166ac", lw=1.2, label="Mu max (pattern LL)")
    ax.plot(xs, r["Mu_min"], color="#b2182b", lw=1.2, label="Mu min")
    ax.plot(xs, r["Ms"], color="#666", lw=0.8, ls="--", label="Service DL+LL")
    ax.fill_between(xs, r["Mu_min"], r["Mu_max"], color="#ccc", alpha=0.3)
    ax.axhline(0, color="k", lw=0.6); ax.invert_yaxis()
    for arr in (r["Mu_max"], r["Mu_min"]):
        i = int(np.argmax(abs(arr))); ax.text(xs[i], arr[i], " %.0f" % arr[i], fontsize=7)
    ax.set_title("Bending moment diagram (kg-m)  (+ sagging drawn downward)", fontsize=8.5, loc="left"); ax.legend(fontsize=6.5, loc="upper right"); ax.grid(alpha=0.3)
    ax = axs[3]
    ax.plot(xs, r["Vu_max_V_r"], color="#1b7837", lw=1.1, label="Vu max"); ax.plot(xs, r["Vu_min_V_r"], color="#762a83", lw=1.1, label="Vu min")
    ax.fill_between(xs, r["Vu_min_V_r"], r["Vu_max_V_r"], color="#d9f0d3", alpha=0.4); ax.axhline(0, color="k", lw=0.6)
    for arr in (r["Vu_max_V_r"], r["Vu_min_V_r"]):
        i = int(np.argmax(abs(arr))); ax.text(xs[i], arr[i], " %.0f" % arr[i], fontsize=7)
    ax.set_title("Shear force diagram (kg)", fontsize=8.5, loc="left"); ax.legend(fontsize=6.5); ax.grid(alpha=0.3)
    ax.set_xlabel("distance along beam line %s (m)  supports: %s" % (lid, ", ".join("%s@%.2f" % s for s in l["sups"])))
    if hl:
        for a_ in axs: a_.axvspan(hl[0], hl[1], color="#fee391", alpha=0.25)
    fig.tight_layout(); save(fig, fname)

def beam_section(ax, b, h, top, bot, s, title, top_extra=None):
    ax.add_patch(Rectangle((0, 0), b, h, fc="#f0f0f0", ec="k", lw=1.5))
    c = MAT["cover"]
    ax.add_patch(Rectangle((c, c), b - 2 * c, h - 2 * c, fc="none", ec="#2c7fb8", lw=1.2))
    def bars(n, db, y):
        r = db / 20
        xs = np.linspace(c + 0.6 + r, b - c - 0.6 - r, n) if n > 1 else [b / 2]
        for x in xs: ax.add_patch(Circle((x, y), r, color="#b2182b"))
    nt, dt = top; nb, dbb = bot
    bars(nt, dt, h - c - 0.6 - dt / 20); bars(nb, dbb, c + 0.6 + dbb / 20)
    ax.set_xlim(-12, b + 12); ax.set_ylim(-9, h + 8); ax.set_aspect("equal"); ax.axis("off")
    ax.text(b / 2, h + 3, "%d-DB%d" % (nt, dt), ha="center", fontsize=8, color="#b2182b")
    ax.text(b / 2, -4, "%d-DB%d" % (nb, dbb), ha="center", fontsize=8, color="#b2182b")
    ax.text(b + 1.5, h / 2, "RB6\n@%.3f" % (s / 100), fontsize=7.5, color="#2c7fb8", va="center")
    ax.text(b / 2, -8, "%dx%d cm" % (b, h), ha="center", fontsize=7.5)
    ax.set_title(title, fontsize=8.5)

def group_figs():
    for g, gi in GROUP_INFO.items():
        gov = gi["gov"]
        beam_line_plot(gov["line"], "beam_%s_diag.png" % g, hl=(gov["x1"], gov["x2"]))
        cont = gov["cont"]
        secs = []
        if not (cont[0] or cont[1]):
            secs = [("Section (single span)", gi["top"], gi["bot"])]
        else:
            secs = [("End support (riim)", gi["top"], gi["bot"]), ("Mid-span", (2, 12), gi["bot"]), ("Continuous support", gi["top"], gi["bot"])]
        fig, axs = plt.subplots(1, len(secs), figsize=(2.6 * len(secs), 2.8))
        axs = np.atleast_1d(axs)
        labels = ["ที่ริมคาน", "กลางคาน", "คานต่อเนื่อง"]
        for ax, (t, top, bot) in zip(axs, secs):
            beam_section(ax, int(gi["b"]), int(gi["h"]), top, bot, gi["s"], t.replace("riim", "end"))
        fig.tight_layout(); save(fig, "beam_%s_sec.png" % g)

def col_figs():
    for c in COLUMNS:
        cur = c["curve"]; pts = np.array(cur["pts"])
        fig, axs = plt.subplots(1, 2, figsize=(8.4, 3.9), gridspec_kw=dict(width_ratios=[1.6, 1]))
        ax = axs[0]
        ax.plot(pts[:, 0] / 1000, pts[:, 1] / 1000, color="#2166ac", lw=1.6, label="phi Pn - phi Mn")
        ax.plot(-pts[:, 0] / 1000, pts[:, 1] / 1000, color="#2166ac", lw=1.6)
        ax.axhline(cur["phiPnmax"] / 1000, color="#2166ac", ls=":", lw=0.8)
        ax.plot(c["sl_c"]["Mc"] / 1000, c["Pu_c"] / 1000, "o", color="#d7301f", ms=7, label="Column  (Pu, Mc)")
        ax.plot(c["sl_p"]["Mc"] / 1000, c["Pu_p"] / 1000, "s", color="#1a9850", ms=7, label="Pedestal (Pu, Mc)")
        ax.axhline(0, color="k", lw=0.5); ax.axvline(0, color="k", lw=0.5)
        ax.set_xlabel("phi Mn (t-m)"); ax.set_ylabel("phi Pn (t)"); ax.grid(alpha=0.3); ax.legend(fontsize=7)
        ax.set_title("P-M interaction diagram  %s  (%dx%d cm, %d-DB%d)" % (c["id"], c["sec"]["b"], c["sec"]["h"], c["sec"]["n"], c["sec"]["db"]), fontsize=8.5)
        ax = axs[1]
        b, h = c["sec"]["b"], c["sec"]["h"]; cv = MAT["cover"]
        ax.add_patch(Rectangle((0, 0), b, h, fc="#f0f0f0", ec="k", lw=1.5))
        ax.add_patch(Rectangle((cv, cv), b - 2 * cv, h - 2 * cv, fc="none", ec="#2c7fb8", lw=1.2))
        r = c["sec"]["db"] / 20; o = cv + 0.6 + r
        pos = [(o, o), (b - o, o), (o, h - o), (b - o, h - o)]
        if c["sec"]["n"] == 8: pos += [(b / 2, o), (b / 2, h - o), (o, h / 2), (b - o, h / 2)]
        for p in pos: ax.add_patch(Circle(p, r, color="#b2182b"))
        ax.set_xlim(-6, b + 14); ax.set_ylim(-7, h + 5); ax.set_aspect("equal"); ax.axis("off")
        ax.text(b / 2, -3.5, "%dx%d cm" % (b, h), ha="center", fontsize=8)
        ax.text(b + 1, h * 0.65, "%d-DB%d" % (c["sec"]["n"], c["sec"]["db"]), fontsize=8, color="#b2182b")
        ax.text(b + 1, h * 0.35, "RB6@0.15", fontsize=8, color="#2c7fb8")
        ax.set_title("Section %s (type %s)" % (c["id"], c["type"]), fontsize=8.5)
        fig.tight_layout(); save(fig, "col_%s.png" % c["id"])

def footing_figs():
    for ft, (B, t, n) in FTYPES.items():
        f = [x for x in FOOT if x["type"] == ft][0]
        col = [c for c in COLUMNS if c["id"] == f["id"]][0]
        bc = col["sec"]["b"] / 100
        fig, axs = plt.subplots(1, 2, figsize=(8.4, 3.6))
        ax = axs[0]
        ax.add_patch(Rectangle((0, 0), B, B, fc="#f7f7f7", ec="k", lw=1.5))
        ax.add_patch(Rectangle((B / 2 - bc / 2, B / 2 - bc / 2), bc, bc, fc="#888", ec="k"))
        cf = MAT["cover_ftg"] / 100
        for xx in np.linspace(cf, B - cf, n):
            ax.plot([xx, xx], [cf, B - cf], color="#b2182b", lw=0.8); ax.plot([cf, B - cf], [xx, xx], color="#b2182b", lw=0.8)
        ax.set_aspect("equal"); ax.axis("off"); ax.set_xlim(-0.2, B + 0.5); ax.set_ylim(-0.25, B + 0.2)
        ax.text(B / 2, -0.15, "%.2f x %.2f m" % (B, B), ha="center"); ax.text(B + 0.03, B / 2, "%d-DB12\n@%.3f\n#" % (n, f["s"] / 100), fontsize=7.5, color="#b2182b")
        ax.set_title("Plan footing %s" % ft, fontsize=9)
        ax = axs[1]
        ax.add_patch(Rectangle((0, 0), B, t, fc="#f0f0f0", ec="k", lw=1.5))
        ax.add_patch(Rectangle((0, -0.05), B, 0.05, fc="#d9d9d9", ec="k", lw=0.6, hatch=".."))
        ax.add_patch(Rectangle((0, -0.10), B, 0.05, fc="#fee8c8", ec="k", lw=0.6))
        ax.add_patch(Rectangle((B / 2 - bc / 2, t), bc, 0.9, fc="#bdbdbd", ec="k"))
        ax.plot([cf, B - cf], [cf, cf], color="#b2182b", lw=2)
        for xx in np.linspace(cf, B - cf, n): ax.add_patch(Circle((xx, cf + 0.012), 0.008, color="#b2182b"))
        ax.text(B + 0.05, t / 2, "t = %.2f m" % t, fontsize=8); ax.text(B + 0.05, -0.05, "lean conc. 5 cm", fontsize=6.5)
        ax.text(B + 0.05, -0.12, "sand 5 cm", fontsize=6.5); ax.text(B / 2 + bc / 2 + 0.03, t + 0.5, "pedestal %dx%d" % (bc * 100, bc * 100), fontsize=7)
        ax.set_aspect("equal"); ax.axis("off"); ax.set_xlim(-0.1, B + 0.6); ax.set_ylim(-0.2, t + 1.0)
        ax.set_title("Section footing %s" % ft, fontsize=9)
        fig.tight_layout(); save(fig, "ftg_%s.png" % ft)

def slab_figs():
    # S1 section & plan
    fig, ax = plt.subplots(figsize=(7.5, 2.3))
    Lx = 1.36; t = 0.10
    ax.add_patch(Rectangle((0, 0), Lx, t, fc="#f0f0f0", ec="k"))
    for xx in (-0.2, Lx): ax.add_patch(Rectangle((xx, -0.30), 0.2, 0.40, fc="#d9d9d9", ec="k"))
    ax.plot([0.0, Lx], [0.03, 0.03], color="#b2182b", lw=1.5)
    for xx in np.arange(0.05, Lx, 0.2): ax.add_patch(Circle((xx, 0.045), 0.005, color="#b2182b"))
    ax.plot([-0.1, Lx / 4], [0.07, 0.07], color="#b2182b", lw=1.5); ax.plot([Lx - Lx / 4, Lx + 0.1], [0.07, 0.07], color="#b2182b", lw=1.5)
    ax.text(Lx / 2, 0.13, "S1  t = 10 cm   RB9@0.20 (bottom both ways)  + RB9@0.20 top at edges L/4", ha="center", fontsize=7.5)
    ax.set_aspect("equal"); ax.axis("off"); ax.set_xlim(-0.3, Lx + 0.3); ax.set_ylim(-0.35, 0.2)
    save(fig, "slab_S1.png")
    fig, ax = plt.subplots(figsize=(7.5, 2.3))
    Lx = 3.0
    for xx in np.arange(0, Lx, 0.35): ax.add_patch(Rectangle((xx, 0), 0.34, 0.05, fc="#fdd49e", ec="k", lw=0.5))
    ax.add_patch(Rectangle((0, 0.05), Lx, 0.05, fc="#f0f0f0", ec="k"))
    ax.plot([0, Lx], [0.075, 0.075], color="#b2182b", lw=1, ls="--")
    for xx in (-0.2, Lx): ax.add_patch(Rectangle((xx, -0.30), 0.2, 0.40, fc="#d9d9d9", ec="k"))
    ax.text(Lx / 2, 0.15, "PS: precast plank 5 cm + topping 5 cm + wire mesh 4 mm @0.15 m (max span 3.00 m)", ha="center", fontsize=7.5)
    ax.set_aspect("equal"); ax.axis("off"); ax.set_xlim(-0.3, Lx + 0.3); ax.set_ylim(-0.35, 0.22)
    save(fig, "slab_PS.png")
    fig, ax = plt.subplots(figsize=(7.5, 2.0))
    Lx = 3.0
    ax.add_patch(Rectangle((0, 0), Lx, 0.10, fc="#f0f0f0", ec="k"))
    ax.add_patch(Rectangle((0, -0.05), Lx, 0.05, fc="#fee8c8", ec="k", hatch=".."))
    ax.plot([0, Lx], [0.05, 0.05], color="#b2182b", lw=1.5)
    for xx in np.arange(0.05, Lx, 0.2): ax.add_patch(Circle((xx, 0.035), 0.006, color="#b2182b"))
    ax.text(Lx / 2, 0.15, "GS: ground slab t = 10 cm, RB9@0.20 both ways, on compacted sand 5 cm", ha="center", fontsize=7.5)
    ax.set_aspect("equal"); ax.axis("off"); ax.set_xlim(-0.2, Lx + 0.2); ax.set_ylim(-0.1, 0.22)
    save(fig, "slab_GS.png")

def steel_figs():
    fig, axs = plt.subplots(1, 3, figsize=(8, 2.6))
    for ax, (nm, B, H, t) in zip(axs, [("Purlin 50x50x2.3", 50, 50, 2.3), ("Rafter 100x50x2.3", 50, 100, 2.3), ("Ridge 100x50x3.2", 50, 100, 3.2)]):
        ax.add_patch(Rectangle((0, 0), B, H, fc="#4d4d4d", ec="k"))
        ax.add_patch(Rectangle((t * 3, t * 3), B - 6 * t, H - 6 * t, fc="w", ec="k"))
        ax.set_xlim(-20, 80); ax.set_ylim(-20, 115); ax.set_aspect("equal"); ax.axis("off"); ax.set_title(nm + " mm", fontsize=8.5)
    fig.tight_layout(); save(fig, "steel_secs.png")

def model3d(only=None, fname="model3d.png"):
    fig = plt.figure(figsize=(12, 8.5)); ax = fig.add_subplot(111, projection="3d"); ax.computed_zorder = False
    def box3(x1, x2, y1, y2, z1, z2, col, a=0.6):
        V = [(x1, y1, z1), (x2, y1, z1), (x2, y2, z1), (x1, y2, z1), (x1, y1, z2), (x2, y1, z2), (x2, y2, z2), (x1, y2, z2)]
        Fc = [[V[i] for i in f] for f in [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]]
        ax.add_collection3d(Poly3DCollection(Fc, facecolor=col, edgecolor="#555", lw=0.25, alpha=a, zorder=2))
    for f in (FOOT if only is None else []):
        c = [x for x in COLUMNS if x["id"] == f["id"]][0]; B = f["B"]
        box3(c["x"] - B / 2, c["x"] + B / 2, c["y"] - B / 2, c["y"] + B / 2, GEO["ftg_base"], GEO["ftg_base"] + f["t"], "#bdbdbd")
    for c in (COLUMNS if only is None else []):
        b = c["sec"]["b"] / 200
        box3(c["x"] - b, c["x"] + b, c["y"] - b, c["y"] + b, GEO["ftg_base"] + GEO["ftg_t"], ZR, "#969696", 0.9)
        ax.text(c["x"] + 0.15, c["y"] + 0.15, ZR + 0.15, c["id"], fontsize=7, color="k", weight="bold")
    gl = {}
    for s in BEAM_SPANS:
        l = LN[s["line"]]; zz = ZR if l["level"] == Rf else ZF
        if only and l["level"] != only: continue
        bw = s["b"] / 200; h = s["h"] / 100
        if l["orient"] == "x": box3(s["x1"], s["x2"], l["fixed"] - bw, l["fixed"] + bw, zz - h, zz, "#fc8d59" if l["level"] == F else "#91bfdb", 0.75)
        else: box3(l["fixed"] - bw, l["fixed"] + bw, s["x1"], s["x2"], zz - h, zz, "#fc8d59" if l["level"] == F else "#91bfdb", 0.75)
        xm, ym = line_xy(l, (s["x1"] + s["x2"]) / 2)
        lab = s["group"] if only is None else "%s\n(%s)" % (s["group"], s["line"])
        ax.text(xm, ym, zz + 0.12, lab, fontsize=6.5 if only is None else 8, color="#7f0000" if l["level"] == F else "#08306b",
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8), zorder=20)
    for s in (SLABS if only in (None, F) else []):
        x1, x2 = s["x"]; y1, y2 = s["y"]
        zz = ZF if s["kind"] != "ground" else 0.05
        col = {"plank": "#fee391", "twoway": "#9ecae1", "ground": "#d9d9d9"}[s["kind"]]
        ax.add_collection3d(Poly3DCollection([[(x1, y1, zz), (x2, y1, zz), (x2, y2, zz), (x1, y2, zz)]], facecolor=col, alpha=0.55, edgecolor="#777", lw=0.3, zorder=1))
        ax.text((x1 + x2) / 2, (y1 + y2) / 2, zz + 0.05, s["id"], fontsize=7 if only is None else 9, color="#3f007d", weight="bold", zorder=21)
    for i in (range(13) if only in (None, Rf) else []):
        x = float(i); y0 = 0 if x <= 8.5 else 1.14
        ax.plot([x, x], [y0, 6.85], [ZR + 0.25] * 2, color="#e6550d", lw=0.5)
    for y in ([0, 1.14, 2.28, 3.43, 4.57, 5.71, 6.85] if only in (None, Rf) else []):
        ax.plot([0, 8.5 if y < 1 else 12], [y, y], [ZR + 0.18] * 2, color="#a63603", lw=1.1)
    if only:
        for c in COLUMNS:
            zz = ZR if only == Rf else ZF
            ax.plot([c["x"]], [c["y"]], [zz], "s", color="k", ms=5); ax.text(c["x"] - 0.3, c["y"] - 0.35, zz, c["id"], fontsize=7.5)
        ax.view_init(elev=55, azim=-70)
    ax.set_xlim(-0.8, 14.5); ax.set_ylim(-0.8, 7.6); ax.set_zlim(-1.3, 4.3); ax.set_box_aspect((15, 8.4, 5.6))
    if not only: ax.view_init(elev=24, azim=-58)
    ax.set_xlabel("X (m)"); ax.set_ylabel("Y (m)"); ax.set_zlabel("Z (m)")
    for k, v in X.items(): ax.text(v, -1.3, ZF, k, color="#b2182b", fontsize=10, weight="bold")
    for k, v in Y.items(): ax.text(-1.4, v, ZF, k, color="#b2182b", fontsize=10, weight="bold")
    if only: ax.set_title("3D model - %s level: beam groups (line) and slab marks" % ("ground floor +0.45" if only == F else "roof +3.45"), fontsize=10)
    else: ax.set_title("3D structural model - footings, pedestals, columns, ground beams (orange), roof beams (blue), slabs, steel roof", fontsize=9.5)
    save(fig, fname)

if __name__ == "__main__":
    fig1(); fig2(); fig3(); fig4(); fig5(); fig6(); fig7()
    group_figs(); col_figs(); footing_figs(); slab_figs(); steel_figs(); model3d(); model3d(F, "model3d_floor.png"); model3d(Rf, "model3d_roof.png")
    print(sorted(os.listdir(OUT)))

def mod_figs():
    for s in BEAM_SPANS:
        if not s.get("mod"): continue
        b, h, c = int(s["b"]), int(s["h"]), MAT["cover"]
        fig, axs = plt.subplots(1, 2, figsize=(5.6, 3.0))
        for ax, (ttl, t2, b2) in zip(axs, [("End support (top layer 2, L/4)", s["top2"], (0, 12)), ("Mid-span (bottom layer 2, 3L/4)", (0, 12), s["bot2"])]):
            ax.add_patch(Rectangle((0, 0), b, h, fc="#f0f0f0", ec="k", lw=1.5)); ax.add_patch(Rectangle((c, c), b - 2 * c, h - 2 * c, fc="none", ec="#2c7fb8", lw=1.2))
            def row(n, db, y, col, xs=None):
                r = db / 20; off = c + 0.6 + r
                xs = xs if xs is not None else (np.linspace(off, b - off, n) if n > 1 else [b / 2])
                for x in xs: ax.add_patch(Circle((x, y), r, color=col))
                return xs
            nt, dt = s["top"]; nb, dbb = s["bot"]
            row(nt, dt, h - c - 0.6 - dt / 20, "#b2182b"); xb = row(nb, dbb, c + 0.6 + dbb / 20, "#b2182b")
            if t2[0]: row(t2[0], t2[1], h - c - 0.6 - dt / 10 - max(2.5, dt / 10, t2[1] / 10) - t2[1] / 20, "#111")
            if b2[0] == 1:
                xx = b / 2 if nb % 2 == 0 else (xb[0] + xb[1]) / 2
                row(1, b2[1], c + 0.6 + b2[1] / 20, "#111", [xx])
            elif b2[0]: row(b2[0], b2[1], c + 0.6 + dbb / 10 + max(2.5, dbb / 10, b2[1] / 10) + b2[1] / 20, "#111")
            ax.set_xlim(-6, b + 16); ax.set_ylim(-6, h + 6); ax.set_aspect("equal"); ax.axis("off")
            top_txt = "%d-DB%d" % s["top"] + (" + %d-DB%d" % t2 if t2[0] else ""); bot_txt = "%d-DB%d" % s["bot"] + (" + %d-DB%d" % b2 if b2[0] else "")
            ax.text(b / 2, h + 2.5, top_txt, ha="center", fontsize=7.5, color="#b2182b"); ax.text(b / 2, -3.5, bot_txt, ha="center", fontsize=7.5, color="#b2182b")
            ax.text(b + 1, h / 2, "RB6\n@%.3f" % (s["stir"]["s"] / 100), fontsize=7, color="#2c7fb8"); ax.set_title(ttl, fontsize=7.5)
        fig.suptitle("%s  %s  (%dx%d cm)  black = layer-2 bars" % (s["orig"], "%s-%d" % (s["line"], s["span_no"]), b, h), fontsize=8.5)
        fig.tight_layout(); save(fig, "mod_%s-%d.png" % (s["line"], s["span_no"]))
if __name__ == "__main__":
    mod_figs()
