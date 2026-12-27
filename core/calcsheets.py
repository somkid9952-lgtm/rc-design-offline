# -*- coding: utf-8 -*-
"""Calculation sheets in the user's sample format (item 10):
   header (Materials Data | Design Section | Strength Reduction Factor) -> FBD / SFD / BMD of the whole beam line with values
   -> Design Reinforcement table (Middle span | Support) -> Shear & Stirrup table -> Section Diagram (Middle | Support).
   Also columns (P-M) and slabs in the same layout.  Used by report.py (section 11)."""
import math, os
import numpy as np
import matplotlib, matplotlib.transforms
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from engine import *
import figs as FG
from figs2 import draw_section, FCT2

RED, BLUE, INK = "#d7191c", "#1f4fd6", "#222"
import rfonts; rfonts.mpl()

def n0(v): return "{:,.0f}".format(v)
def n2(v): return "{:,.2f}".format(v)

def _peaks(x, y, a, b, f):
    m = (x >= a - 1e-6) & (x <= b + 1e-6)
    if not m.any(): return None
    i = np.where(m)[0]; j = i[np.argmax(y[i])] if f == "max" else i[np.argmin(y[i])]
    return j

def _wu_pieces(l, a, b):
    br = sorted(set([a, b] + [p for (s1, s2, *_r) in l["D"] + l["L"] for p in (s1, s2) if a < p < b] + [p[1] for p in l["sups"] if a < p[1] < b]))
    out = []
    for x1, x2 in zip(br[:-1], br[1:]):
        if x2 - x1 < 1e-6: continue
        xm = (x1 + x2) / 2
        wD = sum(w for (s1, s2, w, *_r) in l["D"] if s1 - 1e-9 <= xm <= s2 + 1e-9); wL = sum(w for (s1, s2, w, *_r) in l["L"] if s1 - 1e-9 <= xm <= s2 + 1e-9)
        wu = fu(wD, wL)
        if out and abs(out[-1][2] - wu) < 0.5: out[-1][1] = x2
        else: out.append([x1, x2, wu])
    return out

def _jump(x, Vl, Vr):
    """polyline with vertical jumps where V_l != V_r (supports / point loads)"""
    X, Y = [], []
    for i in range(len(x)):
        if abs(Vl[i] - Vr[i]) > 1e-6: X += [x[i], x[i]]; Y += [Vl[i], Vr[i]]
        else: X.append(x[i]); Y.append(Vr[i])
    return np.array(X), np.array(Y)

def beam_fbd_fig(line_id, fname):
    """FBD (factored loads: stepped uniform loads + point loads + reactions), SFD and BMD.
    Solid = 1.4D+1.7L on all spans (smooth, statically consistent) ; dashed = design envelope (LL pattern) whose
    extreme values are the labels and the values used in the design tables."""
    l = LN[line_id]; r = RES[line_id]; x = r["x"]; sx = [s[1] for s in l["sups"]]
    fig, axs = plt.subplots(3, 1, figsize=(6.8, 3.9), gridspec_kw=dict(height_ratios=[1.05, 1, 1.1]), sharex=True)        # drawn small, shown page-wide: readable labels
    a, b = x[0], x[-1]
    live = sorted(q["span_no"] for q in BEAM_SPANS if q["line"] == line_id)          # spans deleted on the page are not drawn
    if live and (live[0] > 1 or live[-1] < len(sx) - 1):
        if live[0] > 1: a = sx[live[0] - 1]
        if live[-1] < len(sx) - 1: b = sx[live[-1]]
    _in = lambda p_: a - 1e-6 <= p_ <= b + 1e-6
    # ---------------- FBD
    ax = axs[0]; ax.axhline(0, color=INK, lw=1.6)
    pcs = _wu_pieces(l, a, b); wmax = max([p[2] for p in pcs] + [1])
    Pxs = [p[0] for p in l.get("PD", [])]
    for ip, (x1, x2, wu) in enumerate(pcs):
        hgt = 0.18 + 0.42 * wu / wmax
        ax.add_patch(plt.Rectangle((x1, 0.02), x2 - x1, hgt, fc="#e8eefc", ec="none"))
        ax.plot([x1, x2], [0.02 + hgt] * 2, color=INK, lw=0.8)
        nn = max(2, int((x2 - x1) / 0.45) + 1)
        xs_ = np.linspace(x1 + 0.03, x2 - 0.03, nn)
        if ip > 0: xs_ = xs_[1:]
        for xx in xs_: ax.annotate("", (xx, 0.03), (xx, 0.02 + hgt), arrowprops=dict(arrowstyle="-|>", color=INK, lw=0.6, mutation_scale=6))
        if x2 - x1 >= 0.6:
            xl = (x1 + x2) / 2
            for px in Pxs:
                if abs(px - xl) < 0.45: xl = px + 0.5 if px + 0.5 < x2 - 0.2 else px - 0.5
            ax.text(xl, 0.06 + hgt, n0(wu), ha="center", fontsize=7.2, color=INK)
    # point loads from secondary beams / roof posts
    PLd = {round(p[0], 3): p[1] for p in l.get("PL", [])}
    for p in l.get("PD", []):
        Pu = fu(p[1], PLd.get(round(p[0], 3), 0.0))
        if Pu < 1 or not _in(p[0]): continue
        ax.annotate("", (p[0], 0.03), (p[0], 0.95), arrowprops=dict(arrowstyle="-|>", color=RED, lw=1.4, mutation_scale=9))
        ax.text(p[0], 0.98, "P=%s" % n0(Pu) + (" (%s)" % p[2] if len(p) > 2 and p[2] else ""), ha="center", va="bottom", fontsize=7, color=RED, weight="bold")
    for k in range(len(sx) - 1):
        if not (_in(sx[k]) and _in(sx[k + 1])): continue
        ax.text((sx[k] + sx[k + 1]) / 2, -0.36, "%.2f" % (sx[k + 1] - sx[k]), ha="center", fontsize=7.2, color=INK)
    for (sid, p_), j in zip(l["sups"], r["sup_nodes"]):
        if not _in(p_): continue
        R = r["Vu_max_V_r"][j] - r["Vu_min_V_l"][j]
        Rf = (KD * (r["D"]["V_r"][j] - r["D"]["V_l"][j]) + KL * (r["Lfull"]["V_r"][j] - r["Lfull"]["V_l"][j]))
        tw = max(0.05, min(0.12, 0.012 * (b - a)))
        ax.plot([p_ - tw, p_, p_ + tw, p_ - tw], [-0.16, -0.02, -0.16, -0.16], color=INK, lw=0.9)
        ax.text(p_, -0.62, n0(Rf), ha="center", fontsize=7, color=INK)
        ax.text(p_, -0.85, sid, ha="center", fontsize=6, color="#777")
    ax.set_ylim(-0.95, 1.18); ax.axis("off"); ax.text(1.0, 0.45, "FBD", transform=ax.transAxes, color=RED, fontsize=9, weight="bold", va="center", ha="left")
    # ---------------- SFD
    ax = axs[1]; ax.axhline(0, color=INK, lw=0.9)
    VDl, VDr, VLl, VLr = r["D"]["V_l"], r["D"]["V_r"], r["Lfull"]["V_l"], r["Lfull"]["V_r"]
    X, Y = _jump(x, KD * VDl + KL * VLl, KD * VDr + KL * VLr)
    ax.fill_between(X, Y, 0, color=BLUE, alpha=0.10, lw=0); ax.plot(X, Y, color=BLUE, lw=1.2)
    for kk in ("Vu_max", "Vu_min"):
        Xe, Ye = _jump(x, r[kk + "_V_l"], r[kk + "_V_r"]); Ye = Ye.copy()
        ax.plot(x[:-1], r[kk + "_V_r"][:-1], color=BLUE, lw=0.6, ls=(0, (3, 2)), alpha=0.6)
    for p_, j in zip(sx, r["sup_nodes"]):
        if not _in(p_): continue
        vl, vr = r["Vu_min_V_l"][j], r["Vu_max_V_r"][j]
        if j > 0 and abs(vl) > 1: ax.text(p_ - 0.04, vl, n2(vl), fontsize=6.6, ha="right", va="top", color=INK)
        if j < len(x) - 1 and abs(vr) > 1: ax.text(p_ + 0.04, vr, n2(vr), fontsize=6.6, ha="left", va="bottom", color=INK)
    ax.axis("off"); ax.text(1.0, 0.0, "SFD", transform=matplotlib.transforms.blended_transform_factory(ax.transAxes, ax.transData), color=RED, fontsize=9, weight="bold", va="center")
    # ---------------- BMD (+M up, -M down as in the sample)
    ax = axs[2]; ax.axhline(0, color=INK, lw=0.9)
    Mf = r["Mu_full"]
    ax.fill_between(x, Mf, 0, where=Mf >= 0, color=BLUE, alpha=0.10, lw=0, interpolate=True)
    ax.fill_between(x, Mf, 0, where=Mf < 0, color=RED, alpha=0.08, lw=0, interpolate=True)
    ax.plot(x, Mf, color=BLUE, lw=1.2)
    Mdn = design_Mmin(line_id)                    # design (−) envelope incl. the end moments from the 3D frame / ACI exterior floor
    ax.plot(x, r["Mu_max"], color=BLUE, lw=0.6, ls=(0, (3, 2)), alpha=0.6); ax.plot(x, Mdn, color=RED, lw=0.6, ls=(0, (3, 2)), alpha=0.6)
    ax.fill_between(x, Mdn, 0, where=Mdn < -1, color=RED, alpha=0.08, lw=0, interpolate=True)
    for k in range(len(sx) - 1):
        if not (_in(sx[k]) and _in(sx[k + 1])): continue
        j = _peaks(x, r["Mu_max"], sx[k], sx[k + 1], "max")
        if j is not None and r["Mu_max"][j] > 1: ax.text(x[j], r["Mu_max"][j], n2(r["Mu_max"][j]), ha="center", va="bottom", fontsize=7, color=INK)
    for p_, j in zip(sx, r["sup_nodes"]):
        if not _in(p_): continue
        v = Mdn[j]
        ax.text(p_, v, n2(v) if abs(v) > 1 else "0.00", ha="center", va="top", fontsize=7, color=INK)
    ax.axis("off"); ax.text(1.0, 0.0, "BMD", transform=matplotlib.transforms.blended_transform_factory(ax.transAxes, ax.transData), color=RED, fontsize=9, weight="bold", va="center")
    for ax in axs: ax.set_xlim(a - 0.25, b + 0.25)
    for ax in axs[1:]:
        lo, hi = ax.get_ylim(); m_ = max(abs(lo), abs(hi)); lo = min(lo, -0.3 * m_); hi = max(hi, 0.3 * m_)
        pad = 0.14 * (hi - lo); ax.set_ylim(lo - pad, hi + pad)
    axs[2].text(0.0, -0.06, "เส้นทึบ: %s ทุกช่วง   เส้นประ: Envelope (จัด LL สลับช่วง) — ตัวเลขเป็นค่าออกแบบจาก Envelope" % FCT2, transform=axs[2].transAxes, fontsize=6.5, color="#666", va="top")
    fig.tight_layout(h_pad=0.2); FG.save(fig, fname)

def section_pair_fig(gi, s, fname):
    fig, axs = plt.subplots(1, 2, figsize=(5.6, 2.6))
    for ax, (ttl, top2, bot2) in zip(axs, [("Middle", (0, 12), s.get("bot2", (0, 12))), ("Support", s.get("top2", (0, 12)), (0, 12))]):
        draw_section(ax, s["b"], s["h"], s["top"], s["bot"], (s["stir"].get("s2") or s["stir"]["s"]) if ttl == "Middle" else s["stir"]["s"], top2=top2, bot2=bot2, dims=True)
        ax.set_title(ttl, color="#1a7f37" if ttl == "Middle" else "#1a7f37", fontsize=9, weight="bold")
    fig.tight_layout(); FG.save(fig, fname)

def beam_sheet_tables(s):
    """tables for one governing span (dict from BEAM_SPANS)"""
    b, h, cov = s["b"], s["h"], MAT["cover"]; d = s["d"]; dB, dT = s.get("dB", d), s.get("dT", d)
    rb = 0.85 * b1 * fc / fy * 6120 / (6120 + fy); rmax = 0.75 * rb; rmin = 14.0 / fy
    def col(Mu, dd, bars):
        Mu = abs(Mu); Ru = Mu * 100 / (PHI_B * b * dd * dd) if Mu > 0 else 0.0
        t = 1 - 2 * Ru / (0.85 * fc); rho = 0.85 * fc / fy * (1 - math.sqrt(t)) if t > 0 else 9
        a_ = rmax * b * dd * fy / (0.85 * fc * b); phiMn1 = PHI_B * rmax * b * dd * fy * (dd - a_ / 2) / 100
        Mu1 = min(Mu, phiMn1); Mu2 = max(Mu - phiMn1, 0.0)
        rreq = max(rho, rmin) if rho < 9 else rho; use = "Use 14/fy" if rho < rmin else "Use ρ"
        As2 = Mu2 * 100 / (PHI_B * fy * (dd - (cov + 1.2))) if Mu2 > 0 else 0.0
        As = rreq * b * dd + As2; Aprov = bars[0] * BAR_A[bars[1]]
        return dict(Mu=Mu, rb=rb, phiMn1=phiMn1, Ru=Ru, rho=rho, Mu1=Mu1, Mu2=Mu2, rreq=rreq, use=use, As2=As2, As=As, Aprov=Aprov, bars=bars)
    mid = col(s["Mpos"], dB, s["bot"]); sup = col(min(s["Mneg1"], s["Mneg2"]), dT, s["top"])
    st = s["stir"]; Av = 2 * BAR_A[6]
    sh = dict(Vu=s["Vu"], phiVc=PHI_V * 0.53 * math.sqrt(fc) * b * d, p11=PHI_V * 1.1 * math.sqrt(fc) * b * d, p21=PHI_V * 2.1 * math.sqrt(fc) * b * d,
              smax=min(d / 2, Av * fys / (3.5 * b)) / 100, suse=st["s"] / 100)
    return mid, sup, sh

def head_table(b, h, extra="", cover=None, fy_main=None):
    return ("<table class='cs'><tr><th colspan=3 class='l'><u>Materials Data</u></th><th colspan=3 class='l'><u>Design Section</u></th><th colspan=3 class='l'><u>Strength Reduction Factor</u></th></tr>"
            "<tr><td class='l'>f'c</td><td>= %s</td><td class='l'>ksc.</td><td class='l'>Width</td><td>= %.2f</td><td class='l'>m.</td><td class='l'>β1</td><td>= %.2f</td><td>-</td></tr>"
            "<tr><td class='l'>fy</td><td>= %s</td><td class='l'>ksc.</td><td class='l'>Depth</td><td>= %.2f</td><td class='l'>m.</td><td class='l'>φb</td><td>= %.2f</td><td>-</td></tr>"
            "<tr><td class='l'>fv</td><td>= %s</td><td class='l'>ksc.</td><td class='l'>Cover</td><td>= %.3f</td><td class='l'>m.</td><td class='l'>φv</td><td>= %.2f</td><td>-</td></tr>%s</table>" % (
                n0(fc), b / 100, b1, n0(fy if fy_main is None else fy_main), h / 100, PHI_B, n0(fys), (MAT["cover"] if cover is None else cover) / 100, PHI_V, extra))

def fs_(v):
    """stirrup spacing in m: 3 decimals only when needed (0.125, but 0.15)"""
    return ("%.3f" % v).rstrip("0").rstrip(".") if abs(round(v, 2) - v) > 1e-6 else "%.2f" % v
def ok(v): return "<span class='ok'>&lt;&lt; [Ok]</span>" if v else "<span class='ng'>&lt;&lt; [NG]</span>"

def beam_sheet_html(mark, img):
    gi = GROUP_INFO[mark]; s = gi["gov"]
    fname = "cs_beam_%s.png" % mark; beam_fbd_fig(s["line"], fname)
    sname = "cs_sec_%s.png" % mark; section_pair_fig(gi, s, sname)
    mid, sup, sh = beam_sheet_tables(s)
    H = ["<h2>11.%s คาน %s (ช่วงวิกฤต %s-%d แนว %s, %s)</h2>" % (mark, mark, s["line"], s["span_no"], s["line"], LVTXT(LN[s["line"]]))]
    H.append(head_table(s["b"], s["h"]))
    H.append(img(fname, "84%"))
    if s.get("M3d") and NSTORY > 1:              # multi-storey: the governing design forces include the 3D frame envelope of every storey
        m3 = s["M3d"]; H.append("<p class='note' style='margin:2px 0'>อาคาร %d ชั้น: แรงออกแบบ = ค่ามากของการวิเคราะห์ทีละแนวกับโครงข้อแข็ง 3 มิติทุกชั้น (แรงโน้มถ่วง + ลม/แผ่นดินไหว, หัวข้อ 3.1) — "
                                "3D: Mu+ %s, Mu− ปลาย %s / %s กก.-ม., Vu %s กก. ; ใช้เหล็กชุดเดียวกันทุกชั้นทั่วไป</p>" % (NSTORY, n0(m3[0]), n0(m3[1]), n0(m3[2]), n0(m3[3])))
    src_ = s.get("Mend_src") or {}
    if src_ and NSTORY == 1:
        _f = src_.get("f3d"); _a = src_.get("aci")
        H.append("<p class='note' style='margin:2px 0'>Mu− ปลายคาน ซ้าย / ขวา (กก.-ม.): ทีละแนว %s / %s%s%s → ใช้ออกแบบ %s / %s (ค่าวิกฤต ; ปลายริมหล่อติดเสามีโมเมนต์จากความแข็งของเสา)</p>" % (
            n0(src_["line"][0]), n0(src_["line"][1]),
            (" · โครงข้อแข็ง 3 มิติ %s / %s" % (n0(_f[0]), n0(_f[1]))) if _f else "",
            (" · ACI 6.5.2 ปลายริม %s / %s" % (n0(_a[0]), n0(_a[1]))) if _a else "", n0(s["Mneg1"]), n0(s["Mneg2"])))
    rows = [("Mu", "Maximum Moment", n2(mid["Mu"]), "&lt;&lt; [Positive +]", n2(sup["Mu"]), "&lt;&lt; [Negative -]", "kg.-m."),
            ("ρb", "0.85β1(f'c/fy)(6120/(6120+fy))", "%.4f" % mid["rb"], "", "%.4f" % sup["rb"], "", "-"),
            ("φbMn", "φAsfy(d−a/2) at 0.75ρb", n2(mid["phiMn1"]), "", n2(sup["phiMn1"]), "", "kg.-m."),
            ("Ru", "Mu/φbd²", "%.3f" % mid["Ru"], "", "%.3f" % sup["Ru"], "", "ksc."),
            ("ρ", "(0.85f'c/fy)(1−√(1−2Ru/0.85f'c))", "%.4f" % mid["rho"], "", "%.4f" % sup["rho"], "", "-"),
            ("Mu1", "φRu,max·bd² (singly)", n2(mid["Mu1"]), "", n2(sup["Mu1"]), "", "kg.-m."),
            ("Mu2", "Mu − Mu1", n2(mid["Mu2"]), "", n2(sup["Mu2"]), "", "kg.-m."),
            ("ρreq", "max(ρ, 14/fy)", "%.4f" % mid["rreq"], "&lt;&lt; [%s]" % mid["use"], "%.4f" % sup["rreq"], "&lt;&lt; [%s]" % sup["use"], "-"),
            ("As2", "Mu2/φfy(d−d')", "%.3f" % mid["As2"], "", "%.3f" % sup["As2"], "", "sq.cm."),
            ("As", "ρreq·bd + As2", "%.3f" % mid["As"], "", "%.3f" % sup["As"], "", "sq.cm."),
            ("Using Rebar Bot (As_bot)", "%d-DB%d" % s["bot"], "%.3f" % mid["Aprov"], ok(mid["Aprov"] >= mid["As"] - 1e-6 or s["phiMn_bot"] >= mid["Mu"]), "", "", "sq.cm."),
            ("Using Rebar Top (As_top)", "%d-DB%d" % s["top"], "", "", "%.3f" % sup["Aprov"], ok(sup["Aprov"] >= sup["As"] - 1e-6 or s["phiMn_top"] >= sup["Mu"]), "sq.cm.")]
    H.append("<h3><u>Design Reinforcement</u></h3><table class='cs'><tr><th class='l'>Data</th><th></th><th>Middle Span</th><th></th><th>Support Span</th><th></th><th>Unit</th></tr>")
    for a, b_, c, d, e, f, g in rows: H.append("<tr><td class='l'>%s</td><td class='l f'>%s</td><td>%s</td><td class='l'>%s</td><td>%s</td><td class='l'>%s</td><td>%s</td></tr>" % (a, b_, c, d, e, f, g))
    H.append("</table>")
    H.append("<h3><u>Shear &amp; Stirrup</u></h3><table class='cs'><tr><th class='l'>Data</th><th></th><th>Middle / Support</th><th></th><th>Unit</th></tr>")
    for a, b_, c, d, g in [("Vu", "Maximum Shear", n2(sh["Vu"]), "", "kg."), ("φvVc", "φ0.53√f'c·bd", n2(sh["phiVc"]), "", "kg."),
                           ("φv1.1√f'c·bd", "", n2(sh["p11"]), "", "kg."), ("φv2.1√f'c·bd", "", n2(sh["p21"]), ok(sh["Vu"] <= sh["p21"] + sh["phiVc"]), "kg."),
                           ("Maximum Stirrups Spacing (S_max)", "min(d/2, Av·fy/3.5b)", "%.3f" % sh["smax"], "&lt;&lt; [Available]", "m."),
                           ("Using Stirrups Spacing (S_use)", "", "%s @%s" % (_stl(s), fs_(sh["suse"])), ok(sh["suse"] <= sh["smax"] + 1e-6), "m.")]:
        H.append("<tr><td class='l'>%s</td><td class='l f'>%s</td><td>%s</td><td class='l'>%s</td><td>%s</td></tr>" % (a, b_, c, d, g))
    H.append("</table><h3><u>Section Diagram</u></h3>" + img(sname, "40%"))
    return "\n".join(H)

def _slt(sl):
    """K ; kLu/r (limit) ; short/long ; δ — ACI 6.2.5 / 6.6.4"""
    kind = "เสายาว" if sl.get("kind") == "long" else "เสาสั้น"
    tag = {"auto": "", "short": " (กำหนดเสาสั้น)", "long": " (กำหนดเสายาว)"}.get(sl.get("mode", "auto"), "")
    w = " <b style='color:#c00'>⚠ เกินขีดจำกัด</b>" if sl.get("warn") else ""
    cm = (" (Cm %.2f)" % sl["Cm"]) if sl.get("Cm") is not None and abs(sl["Cm"] - 1.0) > 1e-6 else ""
    return "%.2f ; %.1f (%.1f) ; %s%s ; %.3f%s%s" % (sl.get("K", 1.0), sl["klr"], sl.get("lim", 34), kind, tag, sl["delta"], cm, w)


def column_sheet_html(c, img):
    s = c["sec"]; Ag = s["b"] * s["h"]; As = s["n"] * BAR_A[s["db"]]
    ps = c["psec"]; pdiff = bool(c.get("ped_edited")) and not c.get("planted")
    H = ["<h2>11.%s เสา %s (Type %s) %d×%d ซม.%s</h2>" % (c["id"], c["id"], c["type"], s["b"], s["h"], (" · ตอม่อ (Type %s) %d×%d ซม." % (c["ptype"], ps["b"], ps["h"])) if pdiff else "")]
    if c.get("ped_edited"):
        ps = c["psec"]; H.append("<p><b>ตอม่อหน้าตัดแยกจากเสาชั้น 1:</b> Type %s %d×%d ซม. %d-DB%d ปลอก %s — คอลัมน์ “ตอม่อ” ด้านล่างใช้หน้าตัดนี้ (น้ำหนักตัว ความชะลูด และ P-M)</p>" % (c["ptype"], ps["b"], ps["h"], ps["n"], ps["db"], c["ptie_str"]))
    _ht = head_table(s["b"], s["h"]).replace("Width", "b").replace("Depth", "h").replace("φv</td><td>= %.2f" % PHI_V, "φc</td><td>= %.2f" % PHI_C)
    if pdiff:     # column / pedestal of different sections: both in the Design Section block
        _ht = _ht.replace("<td class='l'>b</td><td>= %.2f</td><td class='l'>m.</td>" % (s["b"] / 100), "<td class='l'>b เสา / ตอม่อ</td><td>= %.2f / %.2f</td><td class='l'>m.</td>" % (s["b"] / 100, ps["b"] / 100))
        _ht = _ht.replace("<td class='l'>h</td><td>= %.2f</td><td class='l'>m.</td>" % (s["h"] / 100), "<td class='l'>h เสา / ตอม่อ</td><td>= %.2f / %.2f</td><td class='l'>m.</td>" % (s["h"] / 100, ps["h"] / 100))
    H.append(_ht)
    H.append("<h3><u>Design Loads</u></h3><table class='cs'><tr><th class='l'>Data</th><th>เสาชั้น 1</th><th>ตอม่อ</th><th>Unit</th></tr>"
             "<tr><td class='l'>P (DL / LL)</td><td>%s / %s</td><td>%s / %s</td><td>kg.</td></tr>"
             "%s<tr><td class='l'>Pu = %gD + %gL</td><td>%s</td><td>%s</td><td>kg.</td></tr>"
             "<tr><td class='l'>Mx / My (%s)</td><td>%s / %s</td><td>%s / %s</td><td>kg.-m.</td></tr>"
             "<tr><td class='l'>K ; klu/r (ขีดจำกัด) ; ชนิด ; δns</td><td>%s</td><td>%s</td><td>-</td></tr>"
             "<tr><td class='l'>Mc = √(δx·Mx)² + (δy·My)²</td><td>%s</td><td>%s</td><td>kg.-m.</td></tr>"
             "<tr><td class='l'>φMn ตามทิศโมเมนต์ (P-M สองแกน, รังสีผ่าน Pu-Mc)</td><td>%s</td><td>%s</td><td>kg.-m.</td></tr>"
             "<tr><td class='l'>Mc/φMn</td><td>%.2f %s</td><td>%.2f %s</td><td>-</td></tr></table>" % (
                 n0(c["colD"]), n0(c["colL"]), n0(c["pedD"]), n0(c["pedL"]),
                 ("<tr><td class='l'>รวมน้ำหนักจุดบนหัวเสา (DL / LL)</td><td colspan='2'>%s / %s</td><td>kg.</td></tr>" % (n0(c["Ptop"][0]), n0(c["Ptop"][1]))) if c.get("Ptop") else "", KD, KL, n0(c["Pu_c"]), n0(c["Pu_p"]), "โครง 3 มิติ" if c.get("mom_src") == "frame" else "สัมประสิทธิ์ ACI", n0(c["Mx"]), n0(c["My"]), n0(c.get("Mpx", 0)), n0(c.get("Mpy", 0)),
                 _slt(c["sl_c"]), _slt(c["sl_p"]), n0(c["sl_c"]["Mc"]), n0(c["sl_p"]["Mc"]), n0(c["capM_c"]), n0(c["capM_p"]),
                 c["ratio_c"], ok(c["ratio_c"] <= 1), c["ratio_p"], ok(c["ratio_p"] <= 1)))
    def _rf(sec_, tie_, cur_, Pu_):
        As_ = sec_["n"] * BAR_A[sec_["db"]]; Ag_ = sec_["b"] * sec_["h"]; sm_ = min(16 * sec_["db"] / 10, 48 * tie_[0] / 10, min(sec_["b"], sec_["h"]))
        return dict(sec="%d×%d ซม." % (sec_["b"], sec_["h"]), bars="%d-DB%d = %.2f ตร.ซม." % (sec_["n"], sec_["db"], As_), rho="%.2f%% %s" % (100 * As_ / Ag_, ok(0.01 <= As_ / Ag_ <= 0.08)),
                    pn="%s %s" % (n0(cur_["phiPnmax"]), ok(Pu_ <= cur_["phiPnmax"])), tie="RB%d @%.2f %s" % (tie_[0], tie_[1], ok(tie_[1] * 100 <= sm_ + 1e-6)))
    rc_ = _rf(s, c["tie"], c["curve"], c["Pu_c"]); rp_ = None if c.get("planted") else _rf(ps, c["ptie"], c.get("pcurve") or c["curve"], c["Pu_p"])
    H.append("<h3><u>Reinforcement</u></h3><table class='cs'><tr><th class='l'>Data</th><th class='l'>เกณฑ์</th><th>เสาชั้น 1</th><th>ตอม่อ</th><th>Unit</th></tr>" + "".join(
        "<tr><td class='l'>%s</td><td class='l f'>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (nm_, cr_, rc_[k_], rp_[k_] if rp_ else "-", u_)
        for nm_, cr_, k_, u_ in (("Section", "b × h", "sec", "-"), ("Main bars", "As", "bars", "-"), ("ρg", "As/Ag (1%–8%)", "rho", "-"),
                                ("φPn,max", "0.80φ[0.85f'c(Ag−As)+fyAs] ≥ Pu", "pn", "kg."), ("Tie", "s ≤ min(16db, 48dt, b)", "tie", "m."))) + "</table>")
    if len(c.get("storeys") or []) > 1:          # multi-storey: the same section checked on every storey (axial drops going up)
        H.append("<h3><u>Storeys (หน้าตัดเดียวกันทุกชั้น)</u></h3><table class='cs'><tr><th>ชั้น</th><th>สูง (ม.)</th><th>DL (กก.)</th><th>LL (กก.)</th><th>Pu (กก.)</th><th>P-M</th><th></th></tr>" + "".join(
            "<tr><td>%d</td><td>%.2f</td><td>%s</td><td>%s</td><td>%s</td><td>%.2f</td><td>%s</td></tr>" % (r_["st"], r_["h"], n0(r_["D"]), n0(r_["L"]), n0(r_["Pu"]), r_["ratio"], ok(r_["ratio"] <= 1.0))
            for r_ in c["storeys"]) + "</table><p class='note' style='margin:2px 0'>ชั้น k รับหลังคา + พื้นชั้นทั่วไปเหนือชั้นนั้น + น้ำหนักเสาเอง ; โมเมนต์ใช้ค่าเดียวกับชั้น 1 (โครง 3 มิติหลายชั้นอยู่ในระยะ 6B)</p>")
    H.append("<h3><u>P-M Interaction &amp; Section Diagram</u></h3>" + img("col_%s.png" % c["id"], "92%"))
    return "\n".join(H)

def slab_sheet_html(img):
    S1 = SLAB_RES["S1"]; PSr = SLAB_RES["PS"]; H = []
    if S1:
        H += ["<h2>11.S1 พื้นหล่อในที่ S1 (แผ่นวิกฤต %s %s)</h2>" % (S1["gov"], S1["room"])]
        H.append(head_table(100, S1["t"] * 100 if S1["t"] < 2 else S1["t"], cover=MAT.get("cover_slab", 2.0), fy_main=fys).replace("Width", "Strip").replace("Depth", "t"))
        H.append("<h3><u>Design Loads</u></h3><table class='cs'><tr><th class='l'>Data</th><th></th><th>Value</th><th>Unit</th></tr>"
                 "<tr><td class='l'>DL (slab + SDL)</td><td class='l f'>%s + %s</td><td>%s</td><td>kg/sq.m.</td></tr>"
                 "<tr><td class='l'>LL</td><td></td><td>%s</td><td>kg/sq.m.</td></tr>"
                 "<tr><td class='l'>wu</td><td class='l f'>%gDL + %gLL</td><td>%s</td><td>kg/sq.m.</td></tr>"
                 "<tr><td class='l'>S × L ; m</td><td></td><td>%.2f × %.2f ; %.3f</td><td>m.</td></tr>"
                 "<tr><td class='l'>Type</td><td></td><td>%s</td><td></td></tr></table>" % (
                     n0(SLAB_DL), n0(LOAD["SDL"]), n0(SLAB_DL + LOAD["SDL"]), n0(LOAD["LL"]), KD, KL, n0(S1["wu"]), S1["S"], S1["Lg"], S1["m"], "%s · ACI/วสท. วิธีที่ 2 กรณี %d (ขอบไม่ต่อเนื่อง %d ด้าน)" % (S1["kind"], S1.get("case", 5), S1.get("case", 5) - 1)))
        H.append("<h3><u>Moment Coefficients (ทุกแผ่น)</u></h3><table class='cs'><tr><th class='l'>แผ่น</th><th>S × L (m.)</th><th>m</th><th>กรณี</th><th>C− สั้น</th><th>C+ สั้น</th><th>C− ยาว</th><th>C+ ยาว</th><th>M+ / M− สั้น</th><th></th></tr>"
                 + "".join("<tr><td class='l'>%s</td><td>%.2f × %.2f</td><td>%.2f</td><td>%d</td><td>%s</td><td>%.3f</td><td>%s</td><td>%.3f</td><td>%s / %s</td><td>%s</td></tr>" % (
                     p_["id"], p_["S"], p_["Lg"], p_["m"], p_["case"], " / ".join("%.3f" % v for v in p_["Cs"]), p_["Cp"], " / ".join("%.3f" % v for v in p_["Cl"]), p_["Cpl"],
                     n0(p_["Mps"]), n0(p_["Mns"]), ok(p_["ok"])) for p_ in S1["panels"]) + "</table><p class='note' style='margin:0'>ขอบต่อเนื่อง = มีพื้นหล่อในที่ด้านตรงข้ามยาว ≥ 50% ของขอบ ; ออกแบบเหล็กจากค่าสูงสุดของทุกแผ่น</p>")
        _fp = [p_ for p_ in S1["panels"] if p_.get("fem")]
        if _fp:
            H.append("<h3><u>FEM Plate Moments (Wood–Armer, %gD + %gL)</u></h3><table class='cs'><tr><th class='l'>แผ่น</th><th>+M สั้น</th><th>−M สั้น</th><th>+M ยาว</th><th>−M ยาว</th><th>δ D+L (mm.)</th><th></th></tr>" % (KD, KL)
                     + "".join("<tr><td class='l'>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%.1f</td><td>%s</td></tr>" % (
                         p_["id"], n0(p_["Mps"]), n0(p_["Mns"]), n0(p_["Mpl"]), n0(p_["Mnl"]), float(p_.get("fem_w") or 0), ok(p_["ok"])) for p_ in _fp)
                     + "</table><p class='note' style='margin:0'>วิธีวิเคราะห์ FEM: พื้นหล่อในที่สองทางเป็น plate element (ACM 4 จุดต่อ, ชิ้น ≤ 0.50 ม.) ต่อร่วมกับคานในโครง 3 มิติ ; "
                       "+M = mx, my + |mxy| สูงสุดที่กลางชิ้น ; −M = ค่าเฉลี่ยครึ่งกลางของขอบ (mx, my − |mxy|) ; แผ่นนี้แทนค่าสัมประสิทธิ์ในตารางข้างบน</p>")
        H.append("<h3><u>Design Reinforcement</u></h3><table class='cs'><tr><th class='l'>ตำแหน่ง</th><th>M (kg.-m./m.)</th><th>As,req</th><th>As,min</th><th>Using</th><th>As,prov</th><th></th></tr>")
        for nm, M, As, Ad, db, s_ in S1["rows"]:
            H.append("<tr><td class='l'>%s</td><td>%s</td><td>%.2f</td><td>%.2f</td><td>RB9 @%.2f</td><td>%.2f</td><td class='l'>%s</td></tr>" % (nm, n2(M), As, S1["Asmin"], S1["s"], S1["As_prov"], ok(S1["As_prov"] >= Ad - 1e-6)))
        H.append("</table><h3><u>Shear</u></h3><table class='cs'><tr><td class='l'>Vu = wu·S/2</td><td>%s</td><td class='l'>≤ φVc %s</td><td>%s</td><td>kg./m.</td></tr></table>" % (n2(S1["Vu"]), n2(S1["phiVc"]), ok(S1["Vu"] <= S1["phiVc"])))
        H.append("<h3><u>Section Diagram</u></h3>" + img("slab_S1.png", "70%"))
    H.append("<h2>11.PS แผ่นพื้นสำเร็จรูป PS</h2><table class='cs'><tr><th class='l'>Data</th><th>Value</th><th>Unit</th></tr>"
             "<tr><td class='l'>wu</td><td>%s</td><td>kg/sq.m.</td></tr><tr><td class='l'>ช่วงพาดยาวสุด Lmax</td><td>%.2f</td><td>m.</td></tr>"
             "<tr><td class='l'>น้ำหนักบรรทุกปลอดภัยที่ต้องการจากผู้ผลิต</td><td>%s</td><td>kg/sq.m.</td></tr><tr><td class='l'>Wire mesh ในคอนกรีตทับหน้า</td><td>Ø4 @0.15</td><td>-</td></tr></table>" % (
                 n0(PSr["wu"]), PSr["Lmax"], n0(PSr["wsup"])))
    return "\n".join(H)

# ====================================================================== per-member sheets (one page per beam line / column / slab)
def _stl(s):
    """stirrup set label: 1-RB9 / 1-RB9 + crosstie (3 legs) / 2-RB9 (4 legs)"""
    nl = s.get("nl", 2); sd = s.get("sd", 6)
    return {3: "1-RB%d + ตัวรัด (3 ขา)" % sd, 4: "2-RB%d ซ้อน (4 ขา)" % sd}.get(nl, "1-RB%d" % sd)
def _bar_xs(b, n, db, sd=0.6, c=None):
    c = MAT["cover"] if c is None else c
    x0 = -b / 2 + c + sd + db / 20.0; x1 = -x0
    return [x0] if n == 1 else list(np.linspace(x0, x1, n))

def _sec_one(ax, s, where, title):
    """sample-style section: rectangle with width/depth/cover dims, bars, labels on the right"""
    b, h, c = s["b"], s["h"], MAT["cover"]; sd = s["stir"].get("db", 6) / 10.0 if isinstance(s["stir"], dict) else 0.6
    top, bot = s["top"], s["bot"]
    t2 = s.get("top2", (0, 12)) if where == "sup" else (0, 12)
    b2 = s.get("bot2", (0, 12)) if where == "mid" else (0, 12)
    stc = "#d7191c" if where == "sup" else INK
    ax.add_patch(plt.Rectangle((-b / 2, 0), b, h, fc="#f2f2f2", ec=INK, lw=1.1))
    ax.add_patch(plt.Rectangle((-b / 2 + c, c), b - 2 * c, h - 2 * c, fc="none", ec=stc, lw=1.3))
    if s.get("nl", 2) in (3, 4):                 # crosstie at the middle bar / inner hoop round the middle bars
        xs_ = _bar_xs(b, max(min(top[0], bot[0]), s["nl"]), max(top[1], bot[1]))
        if s["nl"] == 3: ax.plot([0, 0], [c, h - c], color=stc, lw=1.1)
        else: ax.add_patch(plt.Rectangle((xs_[1] - 1.2, c + 0.4), xs_[-2] - xs_[1] + 2.4, h - 2 * c - 0.8, fc="none", ec=stc, lw=1.1))
    def row(y, n, db, col="#111"):
        for x in _bar_xs(b, n, db): ax.add_patch(plt.Circle((x, y), max(db / 20.0, 0.55), color=col))
    yb = c + sd + bot[1] / 20.0; yt = h - c - sd - top[1] / 20.0
    row(yt, top[0], top[1]); row(yb, bot[0], bot[1])
    for (l2, y1, sg, l1) in ((t2, yt, -1, top), (b2, yb, 1, bot)):
        r1, r2 = split2(l2)
        if r1: ax.add_patch(plt.Circle((0, y1), max(l2[1] / 20.0, 0.55), color="#111"))
        if r2:
            y2 = y1 + sg * (l1[1] / 20.0 + max(2.5, l1[1] / 10.0, l2[1] / 10.0) + l2[1] / 20.0)
            xs = _bar_xs(b, l1[0], l1[1]); xs = xs if r2 >= len(xs) else (xs[:r2 // 2] + xs[len(xs) - (r2 - r2 // 2):])
            for x in xs[:r2]: ax.add_patch(plt.Circle((x, y2), max(l2[1] / 20.0, 0.55), color="#111"))
    def txt(m, l2):
        t = "%dDB%d" % m
        return t + (" + %dDB%d" % l2 if l2[0] else "")
    st = s["stir"]; ss = st["s"] / 100 if isinstance(st, dict) else 0.15
    kx = b / 2 + 3
    ax.text(kx, yt, txt(top, t2), fontsize=7.5, va="center"); ax.text(kx, h / 2, "SL-%s @%s" % (_stl(s), fs_(ss)), fontsize=7.5, va="center")
    ax.text(kx, yb, txt(bot, b2), fontsize=7.5, va="center")
    # dims
    ax.annotate("", (-b / 2, h + 3), (b / 2, h + 3), arrowprops=dict(arrowstyle="<->", color=BLUE, lw=0.8))
    ax.text(0, h + 4, "%.2f" % (b / 100), color=BLUE, ha="center", fontsize=7.5)
    ax.annotate("", (-b / 2 - 4, 0), (-b / 2 - 4, h), arrowprops=dict(arrowstyle="<->", color=BLUE, lw=0.8))
    ax.text(-b / 2 - 6, h / 2, "%.2f" % (h / 100), color=BLUE, ha="right", va="center", rotation=90, fontsize=7.5)
    ax.plot([-b / 2, -b / 2], [-1, -4], color=BLUE, lw=0.6); ax.plot([-b / 2 + c, -b / 2 + c], [-1, -4], color=BLUE, lw=0.6)
    ax.text(-b / 2 - 2, -4, "%.3f" % (c / 100), color=BLUE, ha="right", va="center", fontsize=7)
    ax.set_title(title, color="#1a7f37", fontsize=9, weight="bold")
    ax.set_xlim(-b / 2 - 14, b / 2 + 34); ax.set_ylim(-8, h + 9); ax.set_aspect("equal"); ax.axis("off")

def section_pair_fig2(mid_s, sup_s, fname):
    fig, axs = plt.subplots(1, 2, figsize=(6.4, 2.5))
    _sec_one(axs[0], mid_s, "mid", "Middle"); _sec_one(axs[1], sup_s, "sup", "Support")
    fig.tight_layout(); FG.save(fig, fname)

def _flex(s, Mu, dd, bars):
    b = s["b"]; cov = MAT["cover"]
    rb = 0.85 * b1 * fc / fy * 6120 / (6120 + fy); rmax = 0.75 * rb; rmin = 14.0 / fy
    Mu = abs(Mu); Ru = Mu * 100 / (PHI_B * b * dd * dd) if Mu > 0 else 0.0
    t = 1 - 2 * Ru / (0.85 * fc); rho = 0.85 * fc / fy * (1 - math.sqrt(t)) if t > 0 else 9
    a_ = rmax * dd * fy / (0.85 * fc); phiMn1 = PHI_B * rmax * b * dd * fy * (dd - a_ / 2) / 100
    Mu1 = min(Mu, phiMn1); Mu2 = max(Mu - phiMn1, 0.0)
    rreq = max(rho, rmin) if rho < 9 else rho; use = "Use 14/fy" if rho < rmin else "Use ρ"
    As2 = Mu2 * 100 / (PHI_B * fy * (dd - (cov + 1.2))) if Mu2 > 0 else 0.0
    return dict(Mu=Mu, rb=rb, phiMn1=phiMn1, Ru=Ru, rho=rho, Mu1=Mu1, Mu2=Mu2, rreq=rreq, use=use, As2=As2, As=rreq * b * dd + As2)

def _shear(s):
    b, d = s["b"], s["d"]; Av = s.get("nl", 2) * BAR_A[s.get("sd", 6)]; st = s["stir"]
    return dict(Vu=s["Vu"], phiVc=PHI_V * 0.53 * math.sqrt(fc) * b * d, p11=PHI_V * 1.1 * math.sqrt(fc) * b * d, p21=PHI_V * 2.1 * math.sqrt(fc) * b * d,
                smax=min(d / 2, Av * fys / (3.5 * b)) / 100, suse=st["s"] / 100)

def _As(l1, l2=(0, 12)): return l1[0] * BAR_A[l1[1]] + (l2[0] * BAR_A[l2[1]] if l2 and l2[0] else 0)

def tor_provided(s_):
    """Al available = surplus of top/bottom bars over flexure + torsion side bars (both faces)"""
    AsT, dT, _ = face_d(s_["h"], s_["top"], s_.get("top2")); AsB, dB, _ = face_d(s_["h"], s_["bot"], s_.get("bot2"))
    reqT = As_req(min(s_["Mneg1"], s_["Mneg2"]), s_["b"], dT)[0]; reqB = As_req(s_["Mpos"], s_["b"], dB)[0]
    tor = s_.get("tor", (0, 12))
    return max(0.0, AsT - reqT) + max(0.0, AsB - reqB) + 2 * tor[0] * BAR_A[tor[1]]
def torsion_table(sp):
    """ACI 318 torsion check for the spans of a line that carry a cantilever slab (mode ข)"""
    tsp = [s_ for s_ in sp if s_.get("TD") and s_["TD"].get("need")]
    lowT = [s_ for s_ in sp if s_.get("Tu", 0) > 0 and not (s_.get("TD") or {}).get("need")]
    if not tsp and not lowT: return ""
    src_ = lambda s_: ("โครง 3 มิติ" if s_.get("T3c", 0) > max(s_.get("T1", 0), s_.get("T2", 0)) + 1e-6 else "พื้นยื่น/แรงบิดตามแนว")
    srcs = sorted({src_(s_) for s_ in tsp + lowT})
    H = ["<h3><u>Torsion (แรงบิดจาก%s)</u></h3>" % " และ ".join(srcs) + "<table class='cs'><tr><th class='l'>ช่วง</th><th>Tu (กก.-ม.)</th><th>φTth</th><th>หน้าตัด √(v²+t²) ≤ φ(vc+2.12√f'c)</th>"
         "<th>At/s (ซม.²/ซม.)</th><th>Av/s</th><th>(Av+2At)/s ต้องการ / ใช้</th><th>s ต้องการ / ใช้ (ซม.)</th><th>Al ต้องการ / มี (ซม.²)</th><th>เหล็กข้าง</th><th></th></tr>"]
    for s_ in lowT:
        H.append("<tr><td class='l'>%s-%d%s</td><td>%s</td><td>%s</td><td colspan='7' class='l'>Tu ≤ φTth = φ·0.27√f'c·Acp²/pcp → ไม่ต้องออกแบบรับแรงบิด</td><td>%s</td></tr>" % (
            s_["line"], s_["span_no"], "*" if src_(s_) == "โครง 3 มิติ" else "", n0(s_["Tu"]), n0(s_["TD"]["phiTth"]), ok(True)))
    for s_ in tsp:
        T = s_["TD"]; sd = s_.get("sd", 6); s_use = s_["stir"]["s"]; prov = s_.get("nl", 2) * BAR_A[sd] / s_use; Alp = tor_provided(s_)
        okk = T["ok_sec"] and prov >= T["req"] - 1e-9 and s_use <= T["smax"] + 1e-9 and Alp >= T["Al"] - 1e-6 and (s_.get("tor", (0, 12))[0] > 0 or not T["side_needed"])
        H.append(("<tr><td class='l'>%s-%d" + ("*" if src_(s_) == "โครง 3 มิติ" else "") + "</td><td>%s</td><td>%s</td><td>%.1f ≤ %.1f</td><td>%.4f</td><td>%.4f</td><td>%.4f / %.4f</td><td>%.1f / %.1f</td><td>%.2f / %.2f</td><td>%s</td><td>%s</td></tr>") % (
            s_["line"], s_["span_no"], n0(s_["Tu"]), n0(T["phiTth"]), T["lhs"], T["rhs"], T["At_s"], T["Av_s"], T["req"], prov, min(T["s_req"], T["smax"]), s_use,
            T["Al"], Alp, ("%d-DB%d / ด้าน" % tuple(s_.get("tor", (0, 12)))) if s_.get("tor", (0, 12))[0] else "-", ok(okk)))
    t3 = [s_ for s_ in tsp + lowT if src_(s_) == "โครง 3 มิติ"]
    H.append("</table>" + ("<p class='note' style='margin:2px 0'>* แรงบิดจากโครงข้อแข็ง 3 มิติ (หัวข้อ 3.1, GJ หน้าตัดแตกร้าว): แรงบิดเพื่อความเข้ากันได้ (compatibility torsion) ที่จุดต่อคาน–คาน ; "
             "ออกแบบด้วย Tu = min(T3D, φTcr), Tcr = 4·Tth (ACI 318-19 ข้อ 22.7.3.2 ยอมให้กระจายแรงบิดได้) — %s</p>" % " ; ".join("%s-%d: T3D %s → Tu %s กก.-ม." % (s_["line"], s_["span_no"], n0(s_["T3d"]), n0(s_["T3c"])) for s_ in t3) if t3 else "") +
             "<p class='note' style='margin:2px 0'>ACI 318 (หน่วย กก.-ซม.): Tth = 0.27√f'c·Acp²/pcp ; Ao = 0.85Aoh ; At/s = Tu/(φ·2Ao·fyt) ; (Av+2At)/s ≥ max(0.2√f'c, 3.5)·bw/fyt ; s ≤ min(ph/8, 30 ซม., d/2) ; "
             "Al = (At/s)·ph·fyt/fy ≥ 1.33√f'c·Acp/fy − (At/s)ph·fyt/fy ; Al แบ่งให้เหล็กบน/ล่าง (ส่วนเกินจากการรับโมเมนต์) และเหล็กข้างเมื่อความลึกปลอก > 30 ซม. ; "
             "ปลอกต้องเป็นปลอกปิดงอ 135° ; แรงบิดที่ปลายคานส่งเป็นโมเมนต์ดัดให้เสา (รวมในรายการเสาแล้ว) ; ถ้าหน้าตัดไม่พอ ให้ขยาย b × h ในหน้าโมเดล</p>")
    return "\n".join(H)
def cs_fig(c, fname):
    fig, ax = plt.subplots(figsize=(7.2, 2.6))
    bw, hb, t, Lc = c["bw"], 0.40, c["t"], c["Lc"]
    ax.add_patch(plt.Rectangle((0, -hb), bw, hb, fc="#eeeeea", ec=INK, lw=1.2))
    ax.add_patch(plt.Rectangle((bw, -t), Lc, t, fc="#eeeeea", ec=INK, lw=1.2))
    cv = MAT["cover_slab"] / 100; yb = -cv - c["db"] / 2000
    if c["mode"] == "balanced":
        ext = max(Lc, 0.60); ax.add_patch(plt.Rectangle((-1.0, -t), 1.0, t, fc="#f5f5f2", ec=INK, lw=1, ls="--"))
        ax.plot([-ext, bw + Lc - 0.03], [yb, yb], color=RED, lw=2); ax.text(-1.0, 0.04, "พื้นหล่อในที่ด้านใน (รับโมเมนต์ต่อเนื่อง)", fontsize=7)
    else:
        ax.plot([0.05, 0.05, bw + Lc - 0.03], [yb - 12 * c["db"] / 1000, yb, yb], color=RED, lw=2); ax.text(-0.25, -hb - 0.12, "เหล็กบนงอฉากเข้าคาน 12db ; คานรับแรงบิด (ปลอกปิด 135°)", fontsize=7)
    ax.plot([bw + 0.03, bw + Lc - 0.03], [-t + cv + 0.005, -t + cv + 0.005], color=BLUE, lw=1, ls="--")
    for xx in np.arange(bw + 0.05, bw + Lc - 0.03, max(c["s_dist"], 0.08)): ax.plot(xx, yb - 0.012, "o", ms=2.2, color=BLUE)
    if c["Ptip"] > 0: ax.annotate("", (bw + Lc - 0.02, 0.0), (bw + Lc - 0.02, 0.18), arrowprops=dict(arrowstyle="->", color="#c0392b")); ax.text(bw + Lc, 0.12, " P ปลาย %s กก./ม." % n0(c["Ptip"]), fontsize=7, color="#c0392b")
    ax.annotate("", (bw, -t - 0.08), (bw + Lc, -t - 0.08), arrowprops=dict(arrowstyle="<->", color="#555", lw=0.7)); ax.text(bw + Lc / 2, -t - 0.15, "Lc = %.2f ม." % Lc, ha="center", fontsize=7.5)
    ax.text(bw + Lc / 2, 0.10, "บน %s@%.2f (หลัก) ; RB9@%.2f กระจาย/ล่าง ; t = %.2f ม." % (("RB%d" if c["db"] == 9 else "DB%d") % c["db"], c["s"], c["s_dist"], t), ha="center", fontsize=7.5, color=RED)
    ax.set_aspect("equal"); ax.axis("off"); ax.set_xlim(-1.25 if c["mode"] == "balanced" else -0.3, bw + Lc + 0.9); ax.set_ylim(-hb - 0.25, 0.3)
    fig.tight_layout(); FG.save(fig, fname)
def cs_sheet_html(c, title, img):
    fname = "cs_cant_%s.png" % c["id"]
    if c.get("kind") != "corner": cs_fig(c, fname)
    bar = ("RB%d" if c["db"] == 9 else "DB%d") % c["db"]
    if c.get("kind") == "corner":
        H = ["<h2>%s พื้นยื่นมุม %s (CC) — ยื่นสองทิศจากคาน %s และ %s ที่มุม (%.2f, %.2f)</h2>" % (title, c["id"], c["line"], c["l2"], c["px"], c["py"])]
        H.append(head_table(100, c["t"] * 100).replace("Width", "Strip").replace("Depth", "t"))
        H.append("<div class='calc'>แผ่นมุม %.2f × %.2f ม. (ยื่น %.2f ม. ทิศ X จากคาน %s, %.2f ม. ทิศ Y จากคาน %s) ; หนา %.2f ม.\n"
                 "wu = %s กก./ตร.ม. ; Pu ขอบ = %s กก./ม. ; ทิศวิกฤต Lc = %.2f ม. → Mu = wu·Lc²/2 + Pu·Lc = %s กก.-ม./ม. ; Vu = %s กก./ม.\n"
                 "As = %.2f ; As,min = %.2f → ใช้ %s@%.2f ทั้งสองทิศ (As = %.2f ตร.ซม./ม.) + เหล็กบนแนวทแยง 3 เส้นที่มุม %s\n"
                 "การแอ่นตัวที่มุม (ยื่นทแยง %.2f ม., Ie = 0.5Ig) = %.2f ≤ %.1f มม. %s\n"
                 "น้ำหนักแผ่นมุม WD = %s, WL = %s กก. แบ่งลงปลายคาน %s และ %s ข้างละครึ่ง (ที่จุดรองรับมุม) ; โมเมนต์บิดเข้าเสามุมโดยตรง</div>" % (
                     c["x"][1] - c["x"][0], c["y"][1] - c["y"][0], c["Lc2"], c["l2"], c["Lc1"], c["line"], c["t"],
                     n0(c["wu"]), n0(c["Pu"]), c["Lc"], n0(c["Mu"]), n0(c["Vu"]), c["As"], c["Asmin"], ("RB%d" if c["db"] == 9 else "DB%d") % c["db"], c["s"], c["Ause"],
                     ok(c["Ause"] >= max(c["As"], c["Asmin"]) - 1e-6), math.hypot(c["Lc1"], c["Lc2"]), c["defl"], c["dlim"], ok(c["defl"] <= c["dlim"]),
                     n0(c["wD"]), n0(c["wL"]), c["line"], c["l2"]))
        H.append("<table class='cs'><tr><th class='l'>รายการตรวจ</th><th></th></tr>" + "".join("<tr><td class='l'>%s</td><td>%s</td></tr>" % (t_, ok(o_)) for t_, o_ in c["checks"]) + "</table>")
        return "\n".join(H)
    H = ["<h2>%s พื้นยื่น %s (CS หล่อในที่) — คานที่ยึด %s, %s</h2>" % (title, c["id"], c["line"], "แบบ (ก) มีพื้นด้านในรับโมเมนต์" if c["mode"] == "balanced" else "แบบ (ข) คานรับแรงบิด")]
    H.append(head_table(100, c["t"] * 100).replace("Width", "Strip").replace("Depth", "t"))
    H.append("<div class='calc'>ช่วงตามคาน %.2f–%.2f ม. (ยาว %.2f ม.) ; ระยะยื่นจากผิวคาน Lc = %.2f ม. ; หนา t = %.2f ม. ; คาน b = %.2f ม.\n"
             "DL = %.0f (น.น.พื้น %.0f + SDL %.0f) กก./ตร.ม. ; LL = %.0f กก./ตร.ม. ; น้ำหนักปลาย (ราว/ผนัง) P = %.0f กก./ม.\n"
             "wu = %g·DL + %g·LL = %s กก./ตร.ม. ; Pu = %g·P = %s กก./ม.\n"
             "Mu = wu·Lc²/2 + Pu·Lc = %s กก.-ม./ม. ; Vu = wu·Lc + Pu = %s กก./ม.\n"
             "d = %.1f − %.1f − %.2f = %.2f ซม. ; fy (%s) = %s ksc → As = %.2f ; As,min = %.2f ตร.ซม./ม. → ใช้ %s@%.2f (As = %.2f ตร.ซม./ม.) %s\n"
             "φVc = %.2f·%.3f√f'c·100·d = %s กก./ม. %s ; t,min = Lc/10·(0.4 + fy/7000) = %.1f ซม. %s ; δ ปลาย (Ie = 0.5Ig) = %.2f ≤ %.1f มม. %s\n"
             "น้ำหนักลงคาน %s: wD = %s, wL = %s กก./ม.%s</div>" % (
                 c["a"], c["b"], c["b"] - c["a"], c["Lc"], c["t"], c["bw"], c["qD"], c["t"] * 2400, LOAD["SDL"], c["qL"], c["Ptip"],
                 KD, KL, n0(c["wu"]), KD, n0(c["Pu"]), n0(c["Mu"]), n0(c["Vu"]),
                 c["t"] * 100, MAT["cover_slab"], c["db"] / 20, c["d"], bar, n0(c["fyb"]), c["As"], c["Asmin"], bar, c["s"], c["Ause"], ok(c["Ause"] >= max(c["As"], c["Asmin"]) - 1e-6),
                 PHI_V, c["phiVc"] / (PHI_V * math.sqrt(fc) * 100 * c["d"]), n0(c["phiVc"]), ok(c["Vu"] <= c["phiVc"]), c["tmin"], ok(c["t"] * 100 >= c["tmin"] - 1e-6), c["defl"], c["dlim"], ok(c["defl"] <= c["dlim"]),
                 c["line"], n0(c["wD"]), n0(c["wL"]),
                 (" ; แรงบิดต่อเมตร tD = %s, tL = %s กก.-ม./ม. (คิดแขนถึงแกนคาน b/2 + Lc/2)" % (n0(c["tD"]), n0(c["tL"]))) if c["mode"] == "torsion" else " ; ไม่มีแรงบิดในคาน (โมเมนต์ถ่ายเข้าพื้นด้านใน)"))
    H.append("<table class='cs'><tr><th class='l'>รายการตรวจ</th><th></th></tr>" + "".join("<tr><td class='l'>%s</td><td>%s</td></tr>" % (t_, ok(o_)) for t_, o_ in c["checks"]) + "</table>")
    H.append("<h3><u>Section Diagram</u></h3>" + img(fname, "86%"))
    return "\n".join(H)
def line_sheet_html(lid, title_no, img):
    """one page = one continuous beam line (all spans)"""
    sp = sorted([s for s in BEAM_SPANS if s["line"] == lid], key=lambda z: z["span_no"])
    if not sp: return ""
    return _spans_sheet(sp, title_no, img, lid, None)


def mark_sheet_html(mark, title_no, img):
    """one page = one beam mark (เบอร์คาน): governing spans of every line that uses the mark ; FBD of the line holding the governing span"""
    sp = sorted([s for s in BEAM_SPANS if s["group"] == mark], key=lambda z: (z["line"], z["span_no"]))
    if not sp: return ""
    gov = max(sp, key=lambda z: max(abs(z["Mpos"]), abs(min(z["Mneg1"], z["Mneg2"]))))
    return _spans_sheet(sp, title_no, img, gov["line"], mark)


def _spans_sheet(sp, title_no, img, lid, mark):
    ms = max(sp, key=lambda z: z["Mpos"]); ss = max(sp, key=lambda z: abs(min(z["Mneg1"], z["Mneg2"])))
    if abs(min(ss["Mneg1"], ss["Mneg2"])) < 1: ss = max(sp, key=lambda z: z["Vu"])
    vs = max(sp, key=lambda z: z["Vu"])
    tag = ("M_" + mark) if mark else lid
    fname = "cs_line_%s.png" % lid; beam_fbd_fig(lid, fname)
    sname = "cs_lsec_%s.png" % tag; section_pair_fig2(ms, ss, sname)
    mid = _flex(ms, ms["Mpos"], ms.get("dB", ms["d"]), ms["bot"]); sup = _flex(ss, min(ss["Mneg1"], ss["Mneg2"]), ss.get("dT", ss["d"]), ss["top"])
    Abot = _As(ms["bot"], ms.get("bot2")); Atop = _As(ss["top"], ss.get("top2"))
    shm, shs = _shear(ms), _shear(vs)
    marks = []
    for s in sp:
        if not marks or marks[-1][0] != s["group"]: marks.append([s["group"], s["span_no"], s["span_no"]])
        else: marks[-1][2] = s["span_no"]
    mk = ", ".join("%s (ช่วง %s)" % (g, a if a == b_ else "%d–%d" % (a, b_)) for g, a, b_ in marks)
    _lvs = sorted({LEV(LN[q_["line"]]) for q_ in sp if LN[q_["line"]]["level"] == F}) if EXPL else []
    lvl = ("คานระดับ " + ", ".join("%s +%.2f" % (LEVNAME.get(k_, k_), LEVZ[k_]) for k_ in _lvs)) if len(_lvs) > 1 else LVTXT(LN[sp[0]["line"]], "คานหลังคา ค.ส.ล.")
    if mark:
        lines_ = sorted(set(s["line"] for s in sp), key=lambda v: [s["line"] for s in sp].index(v))
        H = ["<h2>%s คาน %s — %s, %d ช่วง (L รวม %.2f ม.)</h2><p class='note' style='margin:0 0 3px'>ใช้กับแนว %s ; ออกแบบจากช่วงวิกฤต: +M %s-%d · −M %s-%d · Vu %s-%d ; แผนภาพด้านล่างเป็นแนว %s ซึ่งมีช่วงวิกฤต</p>" % (
            title_no, mark, lvl, len(sp), sum(s["L"] for s in sp), ", ".join(lines_), ms["line"], ms["span_no"], ss["line"], ss["span_no"], vs["line"], vs["span_no"], lid)]
    else:
        H = ["<h2>%s คาน %s — แนว %s, %s, %d ช่วง (L รวม %.2f ม.)</h2>" % (title_no, mk, lid, lvl, len(sp), sum(s["L"] for s in sp))]
    bw = max(s["b"] for s in sp); hh = max(s["h"] for s in sp)
    H.append(head_table(bw, hh))
    H.append(img(fname, "80%"))
    def bt(l1, l2): return "%d-DB%d" % l1 + (" + %d-DB%d" % l2 if l2 and l2[0] else "")
    okb = Abot >= mid["As"] - 1e-6 or ms["phiMn_bot"] >= mid["Mu"]; okt = Atop >= sup["As"] - 1e-6 or ss["phiMn_top"] >= sup["Mu"]
    rows = [("Mu", "Maximum Moment", n2(mid["Mu"]), "&lt;&lt; [Positive +]", n2(sup["Mu"]), "&lt;&lt; [Negative -]", "kg.-m."),
            ("ρb", "0.85β1(f'c/fy)(6120/(6120+fy))", "%.4f" % mid["rb"], "", "%.4f" % sup["rb"], "", "-"),
            ("φbMn", "φbAsfy(d−a/2) at 0.75ρb", n2(mid["phiMn1"]), "", n2(sup["phiMn1"]), "", "kg.-m."),
            ("Ru", "Mu/φbbd²", "%.3f" % mid["Ru"], "", "%.3f" % sup["Ru"], "", "ksc."),
            ("&nbsp;&nbsp;or", "(ρ−ρ')fy(1−0.59(ρ−ρ')(fy/f'c))", "-", "", "-", "", "ksc."),
            ("Mu1", "φbRubd²", n2(mid["Mu1"]), "", n2(sup["Mu1"]), "", "kg.-m."),
            ("Mu2", "Mu − Mu1", n2(mid["Mu2"]), "", n2(sup["Mu2"]), "", "kg.-m."),
            ("ρreq", "0.85(f'c/fy)(1−√(1−2Ru/0.85f'c))", "%.4f" % mid["rreq"], "&lt;&lt; [%s]" % mid["use"], "%.4f" % sup["rreq"], "&lt;&lt; [%s]" % sup["use"], "-"),
            ("As2", "Mu2/φbfy(d−d')", "%.3f" % mid["As2"], "", "%.3f" % sup["As2"], "", "sq.cm."),
            ("As", "ρreq·bd or As1 + As2", "%.3f" % mid["As"], "", "%.3f" % sup["As"], "", "sq.cm."),
            ("Using Rebar Top (As_top)", bt(ms["top"], (0, 12)) + " / " + bt(ss["top"], ss.get("top2")), "%.3f" % _As(ms["top"]), ok(True), "%.3f" % Atop, ok(okt), "sq.cm."),
            ("Using Rebar Bot (As_bot)", bt(ms["bot"], ms.get("bot2")) + " / " + bt(ss["bot"], (0, 12)), "%.3f" % Abot, ok(okb), "%.3f" % _As(ss["bot"]), ok(True), "sq.cm.")]
    H.append("<h3><u>Design Reinforcement</u></h3><table class='cs'><tr><th class='l'>Data</th><th></th><th>Middle Span<br><small>(%s-%d)</small></th><th></th><th>Support Span<br><small>(%s-%d)</small></th><th></th><th>Unit</th></tr>" % (lid, ms["span_no"], lid, ss["span_no"]))
    for a, b_, c, d, e, f, g in rows: H.append("<tr><td class='l'>%s</td><td class='l f'>%s</td><td>%s</td><td class='l'>%s</td><td>%s</td><td class='l'>%s</td><td>%s</td></tr>" % (a, b_, c, d, e, f, g))
    H.append("</table>")
    H.append("<h3><u>Shear &amp; Stirrup</u></h3><table class='cs'><tr><th class='l'>Data</th><th></th><th>Middle Span</th><th></th><th>Support Span</th><th></th><th>Unit</th></tr>")
    for a, b_, k, fm, g in [("Vu", "Maximum Shear", "Vu", n2, "kg."), ("φvVc", "φv0.53√f'c·bd", "phiVc", n2, "kg."),
                            ("φv1.1√f'c·bd", "", "p11", n2, "kg."), ("φv2.1√f'c·bd", "", "p21", n2, "kg."),
                            ("Maximum Stirrups Spacing (S_max)", "min(d/2, Av·fy/3.5b)", "smax", lambda v: "%.3f" % v, "m."),
                            ("Using Stirrups Spacing (S_use)", "", "suse", lambda v: "%s @%s" % (_stl(sp[0]), fs_(v)), "m.")]:
        def note(sh):
            if k == "smax": return "&lt;&lt; [Available]"
            if k == "suse": return ok(sh["suse"] <= sh["smax"] + 1e-6)
            if k == "p21": return ok(sh["Vu"] <= sh["p21"] + sh["phiVc"])
            return ""
        H.append("<tr><td class='l'>%s</td><td class='l f'>%s</td><td>%s</td><td class='l'>%s</td><td>%s</td><td class='l'>%s</td><td>%s</td></tr>" % (a, b_, fm(shm[k]), note(shm), fm(shs[k]), note(shs), g))
    H.append("</table>")
    chk = []
    for s_ in sp:
        Ab, At = _As(s_["bot"], s_.get("bot2")), _As(s_["top"], s_.get("top2"))
        pb = cap_As(Ab, s_["b"], s_.get("dB", s_["d"])); pt = cap_As(At, s_["b"], s_.get("dT", s_["d"]))
        Mn_ = abs(min(s_["Mneg1"], s_["Mneg2"])); sh_ = _shear(s_)
        phVn = sh_["phiVc"] + PHI_V * s_.get("nl", 2) * BAR_A[s_.get("sd", 6)] * fys * s_["d"] / s_["stir"]["s"]
        chk += [(s_, "Mu+ ≤ φMn", s_["Mpos"] <= pb + 1), (s_, "|Mu−| ≤ φMn", Mn_ <= pt + 1), (s_, "Vu ≤ φVn", s_["Vu"] <= phVn + 1),
                (s_, "s ≤ s,max", sh_["suse"] <= sh_["smax"] + 1e-6),
                (s_, "layer 2 ≤ เหล็กหลัก", split2(s_.get("top2"))[1] <= s_["top"][0] and split2(s_.get("bot2"))[1] <= s_["bot"][0])]
        chk += [(s_, t, bool(o)) for (t, o) in s_.get("checks", []) if "จุดตัด" in t]
        if s_.get("lt"): chk.append((s_, "δ ระยะยาว ≤ L/%d" % (480 if s_["lt"]["wall"] else 240), s_["lt"]["ok"]))
    ng = [(s_, t) for s_, t, o in chk if not o]
    _lts = [s_ for s_ in sp if s_.get("lt")]
    if _lts:                                     # long-term deflection: the governing span of this mark
        g_ = max(_lts, key=lambda z: abs(z["lt"]["d"]) / z["lt"]["lim"]); t_ = g_["lt"]
        H.append("<h3><u>Long-term Deflection</u> <small>(ACI 318-19 24.2 ; ช่วงวิกฤต %s-%d)</small></h3><table class='cs'>"
                 "<tr><td class='l'>Mcr = fr·Ig/yt , fr = 2√f'c</td><td>%s kg.-m.</td><td class='l'>Ma (DL+LL ใช้งาน)</td><td>%s kg.-m.</td></tr>"
                 "<tr><td class='l'>Ig / Icr (n = Es/Ec)</td><td>%s / %s cm⁴</td><td class='l'>Ie = (Mcr/Ma)³Ig + [1−(Mcr/Ma)³]Icr</td><td>%s cm⁴</td></tr>"
                 "<tr><td class='l'>δD, δL ทันที (×0.5Ig/Ie)</td><td>%.2f , %.2f mm.</td><td class='l'>λΔ = 2/(1+50ρ')</td><td>%.2f</td></tr>"
                 "<tr><td class='l'>δ = λΔ·δD + δL</td><td>%.2f mm.</td><td class='l'>≤ %s/%d %s</td><td>%.1f mm. %s</td></tr></table>" % (
                     g_["line"], g_["span_no"], n2(t_["Mcr"]), n2(t_["Ma"]), n2(t_["Ig"]), n2(t_["Icr"]), n2(t_["Ie"]), t_["dD"], t_["dL"], t_["lam"], t_["d"],
                     "2L" if g_.get("cant") else "L", 480 if t_["wall"] else 240, "(รับผนังก่อ)" if t_["wall"] else "", t_["lim"], ok(t_["ok"])))
    H.append("<p class='note' style='margin:2px 0'>ตรวจหน้าตัดและเหล็กเสริมที่ใช้จริงทุกช่วง (%d รายการ: กำลังดัด, จุดตัดเหล็กเสริม L/4–3L/4, เฉือน, ระยะปลอก, layer เหล็ก): %s</p>" % (
        len(chk), "<span class='ok'>ผ่านทั้งหมด</span>" if not ng else "<span class='ng'>ไม่ผ่าน: " + " ; ".join("%s-%d %s" % (s_["line"], s_["span_no"], t) for s_, t in ng) + "</span>"))
    if mark:                                     # torsion: the governing span only (others listed as checked)
        tsp = [s_ for s_ in sp if s_.get("TD") and s_["TD"].get("need")]; lowT = [s_ for s_ in sp if s_.get("Tu", 0) > 0]
        pick = [max(tsp, key=lambda z: z["Tu"])] if tsp else ([max(lowT, key=lambda z: z["Tu"])] if lowT else [])
        tt = torsion_table(pick)
        if tt and len(lowT) > 1: tt += "<p class='note' style='margin:0'>แสดงช่วงที่ Tu มากสุด ; ช่วงอื่นที่มีแรงบิด %d ช่วงตรวจแล้วรวมในรายการตรวจด้านบน</p>" % (len(lowT) - 1)
        H.append(tt)
    else:
        H.append(torsion_table(sp))
    H.append("<h3><u>Section Diagram</u></h3>" + img(sname, "62%" if mark else "46%"))
    try:                                         # longitudinal elevation of the line holding the governing span (as the page's Design Reinforcement window)
        import beamelev as _BE
        _hl = max([z for z in sp if z["line"] == lid] or sp, key=lambda z: max(abs(z["Mpos"]), abs(min(z["Mneg1"], z["Mneg2"]))))["span_no"]
        ef = "cs_elev_%s.png" % tag
        _wr = _BE.line_fig(dict(globals()), lid, os.path.join(FG.OUT, ef), hl=_hl, title="รูปด้านเหล็กเสริมคาน%s แนว %s (ช่วงวิกฤต %s-%d)" % ((" " + mark) if mark else "", lid, lid, _hl))
        H.append("<h3><u>Longitudinal Reinforcement</u></h3>" + img(ef, "%.0f%%" % (100 * (min(1.0, max(0.85, _wr or 1.0)) if mark else (_wr or 1.0)))) +
                 "<p class='note' style='margin:0'>แดง = เหล็กหลักต่อเนื่อง (งอ 90° ที่ปลายไม่ต่อเนื่อง) · ส้ม = เหล็กเสริมชั้น 2 (บน L/%d จากศูนย์กลางที่รองรับ, ล่าง 3L/4 กลางช่วง) · เขียว = ปลอก · รูปตัด 1-1 / 3-3 = ริมคาน, 2-2 = กลางคาน (Section Diagram)</p>" % CUT_ALL)
    except Exception as er: print("beam elevation %s:" % lid, er)
    return "\n".join(H)

def slab_s1_html(title, img):
    return slab_sheet_html(img).split("<h2>11.PS")[0].replace("<h2>11.S1 ", "<h2>%s " % title)

def slab_ps_html(title, img):
    slab_detail_figs()
    h = slab_sheet_html(img); return "<h2>%s " % title + h.split("<h2>11.PS ")[1] + "<h3><u>Section Diagram</u></h3>" + img("cs_sec_PS.png", "88%")


def slab_ps_html(title, img):
    slab_detail_figs()
    h = slab_sheet_html(img); return "<h2>%s " % title + h.split("<h2>11.PS ")[1] + "<h3><u>Section Diagram</u></h3>" + img("cs_sec_PS.png", "88%")


def _dimv(ax, x, y1, y2, txt):
    ax.annotate("", (x, y1), (x, y2), arrowprops=dict(arrowstyle="<->", color=BLUE, lw=0.8))
    ax.text(x - 0.6, (y1 + y2) / 2, txt, color=BLUE, ha="right", va="center", fontsize=7.5)

def slab_detail_figs():
    """sample-style slab sections (cm units, true scale): PS (precast plank + topping) and GS (slab on grade)"""
    # ---- PS
    fig, ax = plt.subplots(figsize=(7.4, 2.2)); W = 120
    ax.add_patch(plt.Rectangle((-20, -40), 20, 50, fc="#e6e6e6", ec=INK, lw=1))          # supporting beam
    ax.text(-10, -43, "คานรองรับ", ha="center", va="top", fontsize=7)
    for x0 in np.arange(0, W, 35):
        ax.add_patch(plt.Rectangle((x0, 0), 34.5, 5, fc="#fbe3a6", ec="#7a6a3a", lw=0.7))
        for xx in (x0 + 6, x0 + 17, x0 + 28): ax.add_patch(plt.Circle((xx, 1.6), 0.45, color="#7a6a3a"))
    ax.add_patch(plt.Rectangle((-20, 5), W + 20, 5, fc="#f2f2f2", ec=INK, lw=1))
    ax.plot([-18, W], [7.5, 7.5], color=RED, lw=1, ls=(0, (4, 2)))
    for xx in np.arange(-15, W, 15): ax.add_patch(plt.Circle((xx, 7.5), 0.45, color=RED))
    kx = W + 3
    ax.text(kx, 7.5, "คอนกรีตทับหน้า 5 ซม. + Wire mesh Ø4 @0.15×0.15", fontsize=7.5, va="center")
    ax.text(kx, 2.5, "แผ่นพื้นสำเร็จรูปอัดแรง 5×35 ซม. (ลวดอัดแรง)", fontsize=7.5, va="center")
    ax.text(kx, -5, "ระยะวางบนคาน ≥ 5 ซม.", fontsize=7.5, va="center")
    _dimv(ax, -24, 0, 5, "0.05"); _dimv(ax, -24, 5, 10, "0.05")
    ax.set_title("Section PS (พื้นสำเร็จรูป, ช่วงพาดยาวสุด %.2f ม.)" % SLAB_RES["PS"]["Lmax"], color="#1a7f37", fontsize=9, weight="bold", loc="left")
    ax.set_aspect("equal"); ax.axis("off"); ax.set_xlim(-34, W + 75); ax.set_ylim(-48, 14)
    fig.tight_layout(); FG.save(fig, "cs_sec_PS.png")
    # ---- GS
    fig, ax = plt.subplots(figsize=(7.4, 2.2)); W = 120
    ax.add_patch(plt.Rectangle((0, -15), W, 10, fc="#f6edd2", ec="#b29a5a", lw=0.6, hatch="...."))     # compacted soil
    ax.add_patch(plt.Rectangle((0, -5), W, 5, fc="#fff7dc", ec="#b29a5a", lw=0.6, hatch=".."))        # sand
    ax.plot([0, W], [0, 0], color="#555", lw=1.4)                                                         # PE sheet
    ax.add_patch(plt.Rectangle((0, 0), W, 10, fc="#f2f2f2", ec=INK, lw=1))
    ax.plot([2, W - 2], [5.45, 5.45], color=RED, lw=1.2)
    for xx in np.arange(10, W, 20): ax.add_patch(plt.Circle((xx, 4.55), 0.6, color=RED))
    kx = W + 3
    ax.text(kx, 5, "พื้น GS หนา %g ซม. RB9 @%.2f ทั้งสองทาง (กึ่งกลางความหนา)" % (SLAB_SEC["GS"]["t"] * 100, SLAB_SEC["GS"]["s"]), fontsize=7.5, va="center")
    ax.text(kx, 0, "แผ่นพลาสติกกันความชื้น", fontsize=7.5, va="center")
    ax.text(kx, -2.5, "ทรายบดอัด 5 ซม.", fontsize=7.5, va="center")
    ax.text(kx, -10, "ดินถมบดอัด ≥ 95% Standard Proctor", fontsize=7.5, va="center")
    _dimv(ax, -4, 0, 10, "0.10"); _dimv(ax, -4, -5, 0, "0.05")
    ax.set_title("Section GS (พื้นวางบนดิน: ซักล้าง, โรงจอดรถ +0.10)", color="#1a7f37", fontsize=9, weight="bold", loc="left")
    ax.set_aspect("equal"); ax.axis("off"); ax.set_xlim(-16, W + 75); ax.set_ylim(-17, 14)
    fig.tight_layout(); FG.save(fig, "cs_sec_GS.png")


def _dimv(ax, x, y1, y2, txt):
    ax.annotate("", (x, y1), (x, y2), arrowprops=dict(arrowstyle="<->", color=BLUE, lw=0.8, shrinkA=0, shrinkB=0))
    ax.plot([x - 1.5, x + 4], [y1, y1], color=BLUE, lw=0.5); ax.plot([x - 1.5, x + 4], [y2, y2], color=BLUE, lw=0.5)
    ax.text(x - 2.5, (y1 + y2) / 2, txt, color=BLUE, ha="right", va="center", fontsize=7.5)

def _lead(ax, x, y, tx, ty, txt):
    ax.annotate(txt, (x, y), (tx, ty), fontsize=7.5, va="center", ha="left",
                arrowprops=dict(arrowstyle="-", color="#555", lw=0.6, shrinkA=0, shrinkB=1))

def slab_detail_figs():
    """sample-style slab sections (cm, vertical scale ×3 for legibility): PS (precast plank + topping) and GS (slab on grade)"""
    VS = 3.0
    # ---- PS
    fig, ax = plt.subplots(figsize=(7.6, 2.5)); W = 140
    ax.add_patch(plt.Rectangle((-20, -30 * VS / 3), 20, 30 * VS / 3 + 10 * VS, fc="#e6e6e6", ec=INK, lw=1))
    ax.text(-10, -30 * VS / 3 - 2, "คานรองรับ", ha="center", va="top", fontsize=7)
    for x0 in np.arange(-5, W - 5, 35):
        ax.add_patch(plt.Rectangle((x0, 0), 34.6, 5 * VS, fc="#fbe3a6", ec="#7a6a3a", lw=0.7))
        ax.plot([x0 + 6, x0 + 13, x0 + 21, x0 + 28], [1.8 * VS] * 4, "o", ms=2.2, color="#7a6a3a")
    ax.add_patch(plt.Rectangle((-20, 5 * VS), W + 20, 5 * VS, fc="#f2f2f2", ec=INK, lw=1))
    ax.plot([-18, W - 2], [7.5 * VS] * 2, color=RED, lw=1, ls=(0, (4, 2)))
    ax.plot(np.arange(-15, W, 15), [7.5 * VS] * len(np.arange(-15, W, 15)), "o", ms=2.6, color=RED)
    kx = W + 8
    _lead(ax, W - 10, 7.5 * VS, kx, 12 * VS, "Wire mesh Ø4 มม. @0.15×0.15 ม.")
    _lead(ax, W - 30, 9 * VS, kx, 8.2 * VS, "คอนกรีตทับหน้า 5 ซม. (f'c %s ksc)" % n0(fc))
    _lead(ax, W - 20, 2.5 * VS, kx, 3.5 * VS, "แผ่นพื้นสำเร็จรูปอัดแรง 5×35 ซม.")
    _lead(ax, W - 31, 1.8 * VS, kx, -0.8 * VS, "ลวดอัดแรง (ตามผู้ผลิต)")
    ax.annotate("", (-5, -3), (0, -3), arrowprops=dict(arrowstyle="<->", color=BLUE, lw=0.8, shrinkA=0, shrinkB=0))
    ax.text(2, -3, "ระยะวางบนคาน ≥ 0.05", color=BLUE, fontsize=7.2, va="center")
    _dimv(ax, -27, 0, 5 * VS, "0.05"); _dimv(ax, -27, 5 * VS, 10 * VS, "0.05")
    ax.set_title("Section PS — พื้นสำเร็จรูป ช่วงพาดยาวสุด %.2f ม. (ขยายแนวดิ่ง ×3)" % SLAB_RES["PS"]["Lmax"], color="#1a7f37", fontsize=9, weight="bold", loc="left")
    ax.set_aspect("equal"); ax.axis("off"); ax.set_xlim(-40, W + 85); ax.set_ylim(-20, 40)
    fig.tight_layout(); FG.save(fig, "cs_sec_PS.png")
    # ---- GS
    fig, ax = plt.subplots(figsize=(7.6, 2.5)); W = 140
    ax.add_patch(plt.Rectangle((0, -12 * VS), W, 7 * VS, fc="#efe3c2", ec="#b29a5a", lw=0.6, hatch="xx"))
    ax.add_patch(plt.Rectangle((0, -5 * VS), W, 5 * VS, fc="#fff7dc", ec="#b29a5a", lw=0.6, hatch="...."))
    ax.add_patch(plt.Rectangle((0, 0), W, 10 * VS, fc="#f2f2f2", ec=INK, lw=1))
    ax.plot([0, W], [0, 0], color="#333", lw=2)
    ax.plot([3, W - 3], [5.45 * VS] * 2, color=RED, lw=1.3)
    ax.plot(np.arange(10, W, 20), [4.4 * VS] * len(np.arange(10, W, 20)), "o", ms=3.2, color=RED)
    kx = W + 8
    _lead(ax, W - 15, 5.45 * VS, kx, 11 * VS, "RB9 @%.2f ม. ทั้งสองทาง (กึ่งกลางความหนา)" % SLAB_SEC["GS"]["s"])
    _lead(ax, W - 40, 8.5 * VS, kx, 6.5 * VS, "คอนกรีต GS หนา 10 ซม. (f'c %s ksc)" % n0(fc))
    _lead(ax, W - 25, 0, kx, 1.5 * VS, "แผ่นพลาสติกกันความชื้น")
    _lead(ax, W - 20, -2.5 * VS, kx, -3 * VS, "ทรายบดอัด 5 ซม.")
    _lead(ax, W - 30, -8 * VS, kx, -8 * VS, "ดินถมบดอัด ≥ 95% Standard Proctor")
    _dimv(ax, -6, 0, 10 * VS, "0.10"); _dimv(ax, -6, -5 * VS, 0, "0.05")
    ax.set_title("Section GS — พื้นวางบนดิน ซักล้าง / โรงจอดรถ +0.10 (ขยายแนวดิ่ง ×3)", color="#1a7f37", fontsize=9, weight="bold", loc="left")
    ax.set_aspect("equal"); ax.axis("off"); ax.set_xlim(-22, W + 95); ax.set_ylim(-38, 38)
    fig.tight_layout(); FG.save(fig, "cs_sec_GS.png")


# ====================================================================== automatic stairs (item 9)
def stair_fig(dz, fname):
    g = dz["g"]; fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.6, 2.9), gridspec_kw=dict(width_ratios=[1, 1.5]))
    # plan
    W = g["w"]
    for k, f in enumerate(g["flights"]):
        a, b, d = f["a"], f["b"], f["d"]; nrm = (-d[1], d[0])
        P = [(a[0] + nrm[0] * W / 2, a[1] + nrm[1] * W / 2), (b[0] + nrm[0] * W / 2, b[1] + nrm[1] * W / 2),
             (b[0] - nrm[0] * W / 2, b[1] - nrm[1] * W / 2), (a[0] - nrm[0] * W / 2, a[1] - nrm[1] * W / 2)]
        ax.add_patch(plt.Polygon(P, fc="#f2f2f2", ec=INK, lw=1))
        for i in range(1, f["n"]):
            u = i * g["tread"] if f["n"] > 1 else 0
            if u > f["run"] + 1e-6: break
            c = (a[0] + d[0] * u, a[1] + d[1] * u)
            ax.plot([c[0] + nrm[0] * W / 2, c[0] - nrm[0] * W / 2], [c[1] + nrm[1] * W / 2, c[1] - nrm[1] * W / 2], color="#777", lw=0.5)
        ax.annotate("", (b[0] - d[0] * 0.1, b[1] - d[1] * 0.1), (a[0] + d[0] * 0.1, a[1] + d[1] * 0.1), arrowprops=dict(arrowstyle="->", color=RED, lw=1))
        ax.text(a[0], a[1], " ขึ้น" if k == 0 else "", color=RED, fontsize=7)
    for L in g["landings"]:
        ax.add_patch(plt.Rectangle((L["c"][0] - L["sx"] / 2, L["c"][1] - L["sy"] / 2), L["sx"], L["sy"], fc="#e7eefc", ec=INK, lw=1))
        ax.text(L["c"][0], L["c"][1], "ชานพัก\n%+.2f" % L["z"], ha="center", va="center", fontsize=6.5)
    for p in dz["posts"]: ax.add_patch(plt.Rectangle((p["p"][0] - 0.075, p["p"][1] - 0.075), 0.15, 0.15, color="#555"))
    ax.set_aspect("equal"); ax.axis("off"); ax.autoscale_view(); ax.set_title("Plan", color="#1a7f37", fontsize=9, weight="bold")
    # section of flight 1 (walking line unfolded)
    f = g["flights"][0]; r, tr, t = g["riser"], g["tread"], dz["t"]
    xs, ys = [0.0], [0.0]
    for i in range(f["n"]): xs += [i * tr, i * tr]; ys += [i * r, (i + 1) * r]
    xs.append(f["n"] * tr); ys.append(f["n"] * r)
    L = f["n"] * tr; H = f["n"] * r; c = dz["cos"]
    bot = [(L, H - t / c), (0, -t / c)]
    poly = list(zip(xs, ys)) + bot
    bx.add_patch(plt.Polygon(poly, fc="#f2f2f2", ec=INK, lw=1))
    off = t / c * 0.45
    bx.plot([0.05, L - 0.05], [-off + 0.05 * H / L, H - off - 0.05 * H / L], color=RED, lw=1.3)
    dt_ = dz.get("det") or {}
    if dt_:                                          # top bars at both supports (L_top from the support), drawn near the top face
        lt_ = min(dt_["L_top"] / c, L * 0.45); up_ = -t / c * 0.15
        bx.plot([0, lt_ * c], [up_ + 0.0, up_ + lt_ * c * H / L], color="#1565c0", lw=1.1)
        bx.plot([L - lt_ * c, L], [H + up_ - lt_ * c * H / L, H + up_], color="#1565c0", lw=1.1)
    for i in range(f["n"]): bx.plot(i * tr + tr * 0.5, (i + 0.5) * r - t / c * 0.2, "o", ms=2, color=RED)
    bx.text(L * 0.55, H * 0.35, "ท้องบันได t = %.2f ม.\nDB%d @%.3f (ล่าง หลัก)\nDB%d @%.3f (บน ที่จุดรองรับ)\nRB9 @%.3f (กระจาย)" % (t, dt_.get("db", 12), dz["s_main"], dt_.get("tdb", 12), dt_.get("s_top", 0), dt_.get("s_dist", 0.20)), fontsize=7, va="top")
    bx.text(0, H + 0.08, "ลูกตั้ง %.3f ม. × %d  ลูกนอน %.2f ม." % (r, f["n"], tr), fontsize=7)
    bx.set_aspect("equal"); bx.axis("off"); bx.autoscale_view(); bx.set_title("Section ช่วงที่ 1", color="#1a7f37", fontsize=9, weight="bold")
    fig.tight_layout(); FG.save(fig, fname)

_BA_ST = {10: 0.785, 12: 1.131, 16: 2.011, 20: 3.142}
def stair_sheet_html(dz, title, img):
    import stairs as _SA
    g = dz["g"]; fname = "cs_stair_%s.png" % dz["id"]; stair_fig(dz, fname)
    H = ["<h2>%s บันได %s — %s</h2>" % (title, dz["id"], _SA.TYPES[g["type"]])]
    H.append(head_table(100, dz["t"] * 100, cover=MAT.get("cover_slab", 2.0), fy_main=fys).replace("Width", "Strip").replace("Depth", "t"))
    H.append("<h3><u>Geometry &amp; Loads</u></h3><table class='cs'><tr><th class='l'>Data</th><th></th><th>Value</th><th>Unit</th></tr>"
             "<tr><td class='l'>ระดับ ล่าง → บน</td><td></td><td>%+.2f → %+.2f (H = %.2f)</td><td>m.</td></tr>"
             "<tr><td class='l'>ลูกตั้ง × จำนวน ; ลูกนอน</td><td class='l f'>R ≤ 0.18 (กฎหมาย ≤ 0.20), T ≥ 0.22</td><td>%.3f × %d ; %.2f</td><td>m.</td></tr>"
             "<tr><td class='l'>กว้าง ; ช่วงพาดราบ L</td><td class='l f'>L = ช่วงลาด + ½ ชานพัก</td><td>%.2f ; %.2f</td><td>m.</td></tr>"
             "<tr><td class='l'>ท้องบันได t</td><td class='l f'>≥ L/20·(0.4 + fy/7000) (ACI ตาราง 7.3.1.1), ≥ 0.12</td><td>%.2f</td><td>m.</td></tr>"
             "<tr><td class='l'>DL (ท้อง/cosθ + ขั้น/2 + SDL)</td><td class='l f'>2400(t/cosθ + R/2) + SDL</td><td>%s</td><td>kg/sq.m.</td></tr>"
             "<tr><td class='l'>LL</td><td></td><td>%s</td><td>kg/sq.m.</td></tr>"
             "<tr><td class='l'>wu</td><td class='l f'>%gDL + %gLL</td><td>%s</td><td>kg/sq.m.</td></tr></table>" % (
                 g["zb"], g["zt"], g["H"], g["riser"], g["n"], g["tread"], g["w"], dz["L"], dz["t"], n0(dz["wD"]), n0(dz["wL"]), KD, KL, n0(dz["wu"])))
    H.append("<h3><u>Design Reinforcement</u> (ต่อความกว้าง 1 ม.)</h3><table class='cs'><tr><th class='l'>Data</th><th></th><th>Value</th><th></th><th>Unit</th></tr>"
             "<tr><td class='l'>Mu</td><td class='l f'>wu·L²/8</td><td>%s</td><td></td><td>kg.-m.</td></tr>"
             "<tr><td class='l'>d ; Ru</td><td class='l f'>t − cover − db/2 ; Mu/φbd²</td><td>%.1f ; %.3f</td><td></td><td>cm. ; ksc.</td></tr>"
             "<tr><td class='l'>ρ ; As,req</td><td class='l f'>max(ρbd, 0.0018bt)</td><td>%.4f ; %.2f</td><td></td><td>sq.cm.</td></tr>"
             "<tr><td class='l'>Using main bars</td><td class='l f'>DB%d @%.3f</td><td>%.2f</td><td class='l'>%s</td><td>sq.cm.</td></tr>"
             "<tr><td class='l'>φMn</td><td></td><td>%s</td><td class='l'>%s</td><td>kg.-m.</td></tr>"
             "<tr><td class='l'>Top bars at supports</td><td class='l f'>Mu− = wu·L²/24 ; DB%d @%.3f ยาว max(ld, L/4) = %.2f ม.</td><td>%.2f ≥ %.2f</td><td class='l'>%s</td><td>sq.cm.</td></tr>"
             "<tr><td class='l'>Distribution</td><td class='l f'>RB9 @%.3f ≥ 0.0020bt ; + 1-RB9 ทุกขั้น (จมูก)</td><td>%.2f ≥ %.2f</td><td class='l'>%s</td><td>sq.cm.</td></tr>"
             "<tr><td class='l'>Vu ≤ φVc</td><td class='l f'>wu·L/2 ; φ0.53√f'c·bd</td><td>%s ≤ %s</td><td class='l'>%s</td><td>kg.</td></tr></table>" % (
                 n2(dz["Mu"]), dz["d"], dz["Rn"], dz["rho"], dz["As_req"], dz["det"].get("db", 12), dz["s_main"], dz["As"], ok(dz["As"] >= dz["As_req"] - 1e-6), n2(dz["phiMn"]), ok(dz["phiMn"] >= dz["Mu"]),
                 dz["det"].get("tdb", 12), dz["det"]["s_top"], dz["det"]["L_top"], _BA_ST[dz["det"].get("tdb", 12)] * 100 / (dz["det"]["s_top"] * 100), dz["det"]["As_top"],
                 ok(_BA_ST[dz["det"].get("tdb", 12)] * 100 / (dz["det"]["s_top"] * 100) >= dz["det"]["As_top"] - 1e-6),
                 dz["det"]["s_dist"], 0.636 * 100 / (dz["det"]["s_dist"] * 100), dz["det"]["As_dist"], ok(0.636 * 100 / (dz["det"]["s_dist"] * 100) >= dz["det"]["As_dist"] - 1e-6),
                 n0(dz["Vu"]), n0(dz["phiVc"]), ok(dz["Vu"] <= dz["phiVc"])))
    H.append("<p class='note' style='margin:2px 0'>จุดรองรับ: %s%s</p>" % (" ; ".join(dz["sup"]), (" — " + " ; ".join(dz["notes"])) if dz["notes"] else ""))
    if dz["det"].get("user"):
        H.append("<p class='note' style='margin:2px 0'>ค่าที่ผู้ใช้กำหนดบนหน้าโมเดล: %s</p>" % ", ".join("%s = %g" % (k, v) for k, v in dz["det"]["user"].items()))
    if dz["det"].get("chk"):
        _ng = [t_ for t_, o_ in dz["det"]["chk"] if not o_]
        H.append("<p class='note' style='margin:2px 0'>ตรวจความหนา/ปริมาณ/ระยะเหล็ก %d รายการ: %s</p>" % (len(dz["det"]["chk"]),
                 ok(True) + " ผ่านทั้งหมด" if not _ng else ok(False) + " " + " ; ".join(_ng)))
    _ld = dz["det"].get("land")
    if _ld:                           # landing beam (simply supported between the posts) and the two landing posts
        B_, P_ = _ld["beam"], _ld["post"]
        H.append("<h3><u>Landing Beam &amp; Posts</u></h3><table class='cs'><tr><th>รายการ</th><th>สูตร / ค่า</th><th>ค่า</th><th>ผล</th><th>หน่วย</th></tr>"
                 "<tr><td class='l'>คานชานพัก b×h ; L</td><td class='l f'>วางบนเสาชานพัก 2 ต้น</td><td>%d×%d ; %.2f</td><td></td><td>cm. ; m.</td></tr>"
                 "<tr><td class='l'>Mu ; φMn</td><td class='l f'>wu·L²/8 ; ล่าง %d-DB%d, บน 2-DB12</td><td>%s ; %s</td><td class='l'>%s</td><td>kg.-m.</td></tr>"
                 "<tr><td class='l'>Vu ; φVn</td><td class='l f'>wu·L/2 ; ปลอก RB6@%.3f</td><td>%s ; %s</td><td class='l'>%s</td><td>kg.</td></tr>"
                 "<tr><td class='l'>เสาชานพัก b×b ; H</td><td class='l f'>%d-DB%d, ปลอก RB6@0.15</td><td>%d×%d ; %.2f</td><td></td><td>cm. ; m.</td></tr>"
                 "<tr><td class='l'>Pu ; Mc = δ·Pu·emin</td><td class='l f'>emin = 1.5 + 0.03h ซม., kLu/r %.0f, δ %.2f</td><td>%s ; %s</td><td></td><td>kg. ; kg.-m.</td></tr>"
                 "<tr><td class='l'>Pu/φPn0 + Mc/φMn0 ≤ 1</td><td class='l f'>ตรวจแบบเส้นตรง (ปลอดภัย)</td><td>%.2f</td><td class='l'>%s</td><td></td></tr></table>" % (
                     B_["b"], B_["h"], B_["L"], B_["n"], B_["db"], n0(B_["Mu"]), n0(B_["phiMn"]), ok(B_["phiMn"] >= B_["Mu"]),
                     B_["s"], n0(B_["Vu"]), n0(B_["phiVn"]), ok(B_["Vu"] <= B_["phiVn"]),
                     P_["n"], P_["db"], P_["b"], P_["b"], P_["H"], P_["lam"], P_["dlt"], n0(P_["Pu"]), n0(P_["Mc"]), P_["ratio"], ok(P_["ok"])))
    H.append("<h3><u>Reinforcement Detailing</u></h3><ul class='note' style='margin:2px 0 2px 16px'>" + "".join("<li>%s</li>" % x for x in dz["det"]["txt"]) +
             "<li>ระยะหุ้มคอนกรีต %.1f ซม. ; ต่อทาบเหล็กหลักห้ามทาบในช่วงกลางท้องบันได</li></ul>" % MAT.get("cover_slab", 2.0))
    H.append("<h3><u>Plan &amp; Section Diagram</u></h3>" + img(fname, "88%"))
    if dz["det"].get("fem"):          # analysis FEM: folded-plate shell moments / reactions
        _fe = dz["det"]["fem"]; H = [h_.replace("<td class='l f'>wu·L²/8</td>", "<td class='l f'>FEM shell %d ชิ้น (Wood–Armer)</td>" % _fe["n"]).replace("Mu− = wu·L²/24", "Mu− = max(wu·L²/24, FEM)").replace("wu·L/2 ; φ0.53", "max(wu·L/2, FEM R/b) ; φ0.53") for h_ in H]
    return "\n".join(H)
