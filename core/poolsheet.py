# -*- coding: utf-8 -*-
"""Calculation sheets of a swimming pool (pool.py result) for report.py: page 1 geometry, loads, plate analysis and the
section drawing ; page 2 reinforcement design of the walls and the base (ACI 350) ; page 3 seismic (ACI 350.3) and the checks."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon
import rcenv, rfonts
rfonts.mpl()
P_DIR = os.environ.get("RC_PROJ_DIR") or os.path.dirname(os.path.abspath(__file__)); FIG = P_DIR + "/fig"


def n0(v): return "{:,.0f}".format(v)
def n2(v): return "{:,.2f}".format(v)
def ok(c): return "<span class='ok'>OK</span>" if c else "<span class='ng'>NG</span>"
def bar(r): return "DB%d@%.3f" % (r["db"], r["s"])


def pool_fig(pr, fname):
    """section through the pool along X (walls, base, bars schematic, water) + small plan with the cells"""
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(11.5, 3.8), gridspec_kw=dict(width_ratios=[3.2, 1]))
    L, H, Hw, tw, tb = pr["Lx"], pr["H"], pr["Hw"], pr["tw"], pr["tb"]
    zb = -H - tb if pr["sunk"] else -tb                # base underside relative to the floor top (base top = floor level ; sunk: one wall height lower)
    x0, x1 = -tw / 2, L + tw / 2
    ax.add_patch(Rectangle((x0, zb), x1 - x0, tb, fc="#d9d9d9", ec="#333", lw=0.8))
    for xw in (x0, L - tw / 2):
        ax.add_patch(Rectangle((xw, zb + tb), tw, H, fc="#d9d9d9", ec="#333", lw=0.8))
    if pr.get("pb"):                                   # sunk pool, beams made for it: PB under each wall (top = base top)
        bb, hb = pr["pb"]
        for xc in (0.0, L):
            ax.add_patch(Rectangle((xc - bb / 2, zb + tb - hb), bb, hb - tb, fc="#bdbdbd", ec="#333", lw=0.8, hatch="//"))
        ax.text(L, zb + tb - hb - 0.05, "คานรับสระ PB %dx%d" % (round(bb * 100), round(hb * 100)), ha="center", va="top", fontsize=7)
    ax.add_patch(Rectangle((tw / 2, zb + tb), L - tw, Hw, fc="#9ecae1", ec="none", alpha=0.6))
    ax.plot([tw / 2, L - tw / 2], [zb + tb + Hw] * 2, color="#2171b5", lw=1.0)
    ax.text(L / 2, zb + tb + Hw / 2, "น้ำลึก Hw = %.2f ม.\nγw·Hw = %s กก./ตร.ม." % (Hw, n0(1000 * Hw)), ha="center", va="center", fontsize=8, color="#08306b")
    c = pr["cover"] / 100.0
    WD, BD = pr["WD"]["y"], pr["BD"]                     # walls at the X ends are the walls along y
    for xw, inner in ((x0, x0 + tw - c), (L - tw / 2, L - tw / 2 + c)):
        outer = xw + c if xw == x0 else xw + tw - c
        ax.plot([inner, inner], [zb + c, zb + tb + H - c], color="#c00000", lw=1.0)
        ax.plot([outer, outer], [zb + c, zb + tb + H - c], color="#c00000", lw=1.0, ls="--")
    ax.plot([x0 + c, x1 - c], [zb + tb - c] * 2, color="#c00000", lw=1.0)
    ax.plot([x0 + c, x1 - c], [zb + c] * 2, color="#c00000", lw=1.0, ls="--")
    ax.annotate("", (x0, zb - 0.15), (x1, zb - 0.15), arrowprops=dict(arrowstyle="<->", lw=0.6))
    ax.text(L / 2, zb - 0.18, "Lx = %.2f ม. (ศูนย์กลางผนัง)" % L, ha="center", va="top", fontsize=7.5)
    ax.text(x1 + 0.08, zb + tb + H / 2, "ผนัง t = %.2f\nผิวน้ำ %s\nผิวนอก %s\nนอน %s / %s" % (tw, bar(WD["v_in"]), bar(WD["v_out"]), bar(WD["h_in"]), bar(WD["h_out"])), fontsize=7, va="center")
    ax.text(L / 2, zb + tb / 2, "พื้นสระ t = %.2f : บน %s / ล่าง %s" % (tb, bar(BD["xn"]), bar(BD["xp"])), ha="center", va="center", fontsize=7)
    ax.axhline(0.0, color="#777", lw=0.6, ls=(0, (6, 3)))
    ax.text(x0 - 0.08, 0.03, "ระดับพื้น +%.2f" % pr["z"], fontsize=7, ha="right", va="bottom", color="#555")
    ax.set_aspect("equal"); ax.axis("off"); ax.set_xlim(x0 - 0.9, x1 + 1.9); ax.set_ylim(zb - 0.5, max(zb + tb + H, 0) + 0.3)
    ax.set_title("รูปตัดสระ %s แนว X%s" % (pr["id"], " (สระจมลดระดับพื้น)" if pr["sunk"] else ""), fontsize=9.5, weight="bold")
    (xa, xb), (ya, yb) = pr["x"], pr["y"]
    ax2.add_patch(Rectangle((xa, ya), xb - xa, yb - ya, fc="#deebf7", ec="#08519c", lw=2.0))
    ax2.text((xa + xb) / 2, (ya + yb) / 2, "%s\n%.2f × %.2f ม." % (pr["id"], xb - xa, yb - ya), ha="center", va="center", fontsize=8)
    ax2.set_aspect("equal"); ax2.set_xlim(xa - 0.8, xb + 0.8); ax2.set_ylim(yb + 0.8, ya - 0.8); ax2.set_title("ผังสระ (X %.2f–%.2f, Y %.2f–%.2f)" % (xa, xb, ya, yb), fontsize=8.5)
    ax2.tick_params(labelsize=7)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, fname), dpi=150); plt.close(fig)


def pool_html(pr, title, img):
    """→ [html of page 1, page 2, page 3]"""
    fname = "cs_pool_%s.png" % pr["id"]
    try: pool_fig(pr, fname)
    except Exception as er: print("pool fig:", er)
    W, B, S = pr["W"], pr["B"], pr.get("S")
    p1 = ["<h2>%s สระว่ายน้ำ %s — ระดับ +%.2f%s (ACI 350-06 / 350.3-06)</h2>" % (title, pr["id"], pr["z"], " สระจมลดระดับพื้น" if pr["sunk"] else "")]
    p1.append("<table class='cs'><tr><th class='l'>Data</th><th></th><th>Value</th><th>Unit</th></tr>"
              "<tr><td class='l'>ขนาดศูนย์กลางผนัง Lx × Ly</td><td class='l f'>ผนังวางบนคานทั้ง 4 ด้าน</td><td>%.2f × %.2f</td><td>m.</td></tr>"
              "<tr><td class='l'>น้ำลึก Hw ; ระยะเผื่อขอบ ; ผนังสูง H</td><td></td><td>%.2f ; %.2f ; %.2f</td><td>m.</td></tr>"
              "<tr><td class='l'>ผนังหนา tw ; พื้นสระหนา tb ; ระยะหุ้ม</td><td class='l f'>ผิวสัมผัสน้ำ ≥ 5 ซม. (ACI 350 7.7)</td><td>%.2f ; %.2f ; %.0f ซม.</td><td>m.</td></tr>"
              "<tr><td class='l'>f'c ; fy ; n = Es/Ec</td><td class='l f'>คอนกรีตกันซึม f'c ≥ 280 กก./ซม.², w/c ≤ 0.45</td><td>%.0f ; %.0f ; %.1f</td><td>ksc.</td></tr>"
              "<tr><td class='l'>น้ำหนักบนพื้นสระ q</td><td class='l f'>1000·Hw + 2400·tb + 100 (กระเบื้อง/กันซึม)</td><td>%s</td><td>kg/sq.m.</td></tr>"
              "<tr><td class='l'>น้ำหนักผนังลงคาน</td><td class='l f'>2400·tw·H</td><td>%s</td><td>kg/m.</td></tr>"
              "<tr><td class='l'>ชุดน้ำหนัก</td><td class='l f'>U = Sd·(1.4D + 1.7F), Sd = %.1f ; แผ่นดินไหว U = Sd·(1.2F + E)</td><td colspan=2></td></tr>"
              "<tr><td class='l'>เหล็กกันร้าวขั้นต่ำ</td><td class='l f'>ACI 350 รูป 7.12.2.1 ระยะรอยต่อ %.1f ม.</td><td>ρ = %.4f</td><td>(2 ผิว)</td></tr></table>" % (
                  pr["Lx"], pr["Ly"], pr["Hw"], pr["H"] - pr["Hw"], pr["H"], pr["tw"], pr["tb"], pr["cover"], pr["fc"], pr["fy"], pr["n"],
                  n0(pr["q"]), n0(pr["wall_w"]), pr["Sd"], pr["Lj"], pr["rho_sh"]))
    p1.append(img(fname, "100%"))
    p1.append("<h3><u>Plate Analysis</u> (แผ่นบาง ACM — โมเมนต์ต่อ 1 ม., สภาวะใช้งาน)</h3><table class='cs'><tr><th class='l'>ชิ้นส่วน</th><th>ขอบเขต</th><th>M ยืน ผิวน้ำ</th><th>M ยืน ผิวนอก</th>"
              "<th>M นอน ผิวน้ำ (มุม)</th><th>M นอน ผิวนอก</th><th>V โคน</th><th>N ดึง</th></tr>" + "".join(
                  "<tr><td class='l'>ผนังแนว %s (ยาว %.2f ม.)</td><td>ฐาน+ข้างยึดแน่น %s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                      k.upper(), W[k]["L"], ("บนยึดกับคาน (หมุนได้) ; แรงราบเข้าคานขอบ " + ", ".join("%s %s กก./ม." % (q_, n0(v_)) for q_, v_ in W[k].get("Rt_side", {}).items())) if W[k].get("top") == "ss"
                      else ("บนอิสระ" + ("" if not W[k].get("Rt_side") else " ; ด้าน " + ", ".join("%s ยึดกับคาน: แรงราบ %s กก./ม." % (q_, n0(v_)) for q_, v_ in W[k]["Rt_side"].items()))), n0(W[k]["Mv_in"]), n0(W[k]["Mv_out"]), n0(W[k]["Mh_in"]), n0(W[k]["Mh_out"]), n0(W[k]["V"]), n0(W[k]["N"])) for k in ("x", "y")) +
              "<tr><td class='l'>พื้นสระ %.2f × %.2f ม.</td><td>ขอบยึดแน่น / ขอบหมุนได้</td><td colspan=2>ขอบ −Mx %s ; −My %s</td><td colspan=2>กลาง +Mx %s ; +My %s</td><td colspan=2>w %.1f มม.</td></tr></table>" % (
                  pr["Lx"] - pr["tw"], pr["Ly"] - pr["tw"], n0(B["Mxn"]), n0(B["Myn"]), n0(B["Mxp"]), n0(B["Myp"]), B["w"]))
    p1.append("<p class='note'>พื้นสระวิเคราะห์เป็นแผ่นเดียวเต็มช่องใน (ไม่นับคานที่พาดกลางสระ — ค่าปลอดภัย) ; คานกลางสระใช้แบ่งช่องถ่ายน้ำหนักลงคานเท่านั้น%s</p>" % (
        (" ; สระจม — คานกลางสระ: " + {"drop": "ลดระดับลงใต้พื้นสระ", "cut": "ตัดออก", "auto": "ตัดออกที่ระดับพื้น ; สร้างคานรับพื้นสระและผนังสระ " + ", ".join(pr.get("low_lines") or []) + " (หลังคาน = หลังพื้นสระ)"}.get(pr.get("mid"), "-") + (" (ตัด %s)" % ", ".join(pr["mid_spans"]) if pr.get("mid_spans") else "")) if pr["sunk"] else ""))
    p1.append("<p class='note'>หน่วย กก.-ม./ม. และ กก./ม. ; ผนังแบบคานยื่นล้วน γw·Hw³/6 = %s — แผ่นยึดข้างรับได้น้อยกว่า ; แรงดึง N ในผนัง = แรงปฏิกิริยาขอบข้างของผนังที่ตั้งฉาก</p>" % n0(W["x"]["cant"]))
    p2 = ["<h2>%s สระ %s — ออกแบบเหล็กเสริม (ACI 350: φMn ≥ Mu และ fs ใช้งาน ≤ fs,max)</h2>" % (title, pr["id"])]
    rows = []
    for k in ("x", "y"):
        R = pr["WD"][k]
        for nm, r, mu in (("ผนัง %s ยืน ผิวน้ำ (โคน)" % k.upper(), R["v_in"], R["Mv_u"]), ("ผนัง %s ยืน ผิวนอก" % k.upper(), R["v_out"], None), ("ผนัง %s นอน ผิวน้ำ (มุม)" % k.upper(), R["h_in"], None), ("ผนัง %s นอน ผิวนอก" % k.upper(), R["h_out"], None)):
            rows.append((nm, r))
    BD = pr["BD"]
    rows += [("พื้น บนขอบ แนว X", BD["xn"]), ("พื้น บนขอบ แนว Y", BD["yn"]), ("พื้น ล่างกลาง แนว X", BD["xp"]), ("พื้น ล่างกลาง แนว Y", BD["yp"])]
    p2.append("<table class='cs'><tr><th class='l'>ตำแหน่ง</th><th>d (ซม.)</th><th>As ต้องการ</th><th>เหล็กที่ใช้</th><th>As ใช้</th><th>fs ใช้งาน</th><th>fs,max</th><th></th></tr>" + "".join(
        "<tr><td class='l'>%s</td><td>%.1f</td><td>%.2f</td><td>%s</td><td>%.2f</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            nm, r["d"], r["Areq"], bar(r), r["As"], n0(r["fs"]), n0(r["fsmax"]), ok(r["ok"])) for nm, r in rows) + "</table>")
    p2.append("<div class='calc'>As ต้องการ = max(As จาก Mu = Sd·1.7·M (ผนังยืน: max กับ Sd·(1.2M + M_E)) + Nu/(2·0.9fy), ρ_sh·b·t/2) ต่อผิว ; "
              "fs = M/(As·j·d), j = 1 − k/3, k = √(2ρn + (ρn)²) − ρn ; fs,max = 320/(β√(s² + 4(c + db/2)²)) ksi (ACI 350-06 10.6.4, ทางเดียว, สภาพแวดล้อมปกติ) 20–36 ksi</div>")
    p2.append("<table class='cs'><tr><th class='l'>แรงเฉือน</th><th>Vu</th><th>φVc = 0.85·0.53√f'c·b·d</th><th></th></tr>" + "".join(
        "<tr><td class='l'>โคนผนังแนว %s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (k.upper(), n0(pr["WD"][k]["Vu"]), n0(pr["WD"][k]["phiVc"]), ok(pr["WD"][k]["Vu"] <= pr["WD"][k]["phiVc"])) for k in ("x", "y")) +
        "<tr><td class='l'>พื้นสระ (ขอบ)</td><td>%s</td><td>%s</td><td>%s</td></tr></table>" % (n0(BD["Vu"]), n0(BD["phiVc"]), ok(BD["Vu"] <= BD["phiVc"])))
    p2.append("<p class='note'>รายละเอียด: Water stop PVC 6\" ที่รอยต่อพื้น-ผนังและรอยต่อหยุดเท ; เหล็กมุมผนังเสริม L ทั้งสองผิวยาว ≥ ld ; ระยะเหล็กไม่เกิน 30 ซม. ; ทดสอบขังน้ำ 24–72 ชม. ก่อนปูกระเบื้อง ; เหล็กผนังยืนยึดเข้าคานรองรับ</p>")
    p3 = ["<h2>%s สระ %s — แผ่นดินไหว (ACI 350.3 Housner) และสรุปการตรวจ</h2>" % (title, pr["id"])]
    if S:
        p3.append("<table class='cs'><tr><th class='l'>ทิศแรง</th><th>L (ม.)</th><th>Wi/WL ; hi</th><th>Wc/WL ; hc</th><th>Tc (s)</th><th>Ci ; Cc</th><th>Pi ; Pc ; Pw (กก./ม.)</th><th>M_E โคนผนัง</th><th>dmax (ม.)</th></tr>" + "".join(
            "<tr><td class='l'>%s</td><td>%.2f</td><td>%.3f ; %.2f</td><td>%.3f ; %.2f</td><td>%.2f</td><td>%.3f ; %.3f</td><td>%s ; %s ; %s</td><td>%s</td><td>%.2f</td></tr>" % (
                k.upper(), v["L"], v["Wi"], v["hi"], v["Wc"], v["hc"], v["Tc"], v["Ci"], v["Cc"], n0(v["Pi"]), n0(v["Pc"]), n0(v["Pw"]), n0(v["Md"]), v["dmax"]) for k, v in S.items()) + "</table>")
        p3.append("<div class='calc'>Ci = 0.4·SDS·(1 + 2z/h)·Ie (ชิ้นส่วนแข็งบนพื้นอาคาร, 0.3–1.6 SDS·Ie) ; Cc = 1.5·SD1/Tc ·Ie (Tc ≤ 4 s) ; Tc = 2π/λ·√L, λ = √(3.16g·tanh(3.16Hw/L)) ; "
                  "M_E = √((Pi·hi + Pw·H/2)² + (Pc·hc)²) ; dmax = (L/2)·Cc ; มวลน้ำทั้งหมดรวมในน้ำหนักแผ่นดินไหวของชั้น (ผ่านน้ำหนักพื้นสระ) — ค่าปลอดภัย</div>")
        if pr.get("slosh_note"): p3.append("<p class='note'>%s</p>" % pr["slosh_note"])
    else:
        p3.append("<p class='note'>โครงการไม่ได้เปิดการคำนวณแผ่นดินไหว — ไม่คิดแรงดันน้ำแบบพลศาสตร์</p>")
    p3.append("<h3><u>Checks</u></h3><table class='cs'><tr><th class='l'>รายการ</th><th></th></tr>" + "".join("<tr><td class='l'>%s</td><td>%s</td></tr>" % (t, ok(o)) for t, o in pr["checks"]) + "</table>")
    if pr.get("notes"): p3.append("<p class='note'>%s</p>" % " ; ".join(pr["notes"]))
    q = pr["qty"]
    p3.append("<p class='note'>ปริมาณ: คอนกรีต %.2f ลบ.ม. (ผนัง %.2f + พื้น %.2f) ; ไม้แบบ %.1f ตร.ม. ; เหล็ก %s กก. (%s) ; กันซึม %.1f ตร.ม. ; Water stop %.1f ม. ; น้ำ %.1f ลบ.ม.</p>" % (
        q["conc"], q["conc_w"], q["conc_b"], q["form"], n0(q["rebar"]), ", ".join("DB%d %s" % (d, n0(v)) for d, v in sorted(q["rebar_db"].items())), q["wp"], q["waterstop"], q["water"]))
    return ["".join(p1), "".join(p2), "".join(p3)]
