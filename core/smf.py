# -*- coding: utf-8 -*-
"""Special moment frame (R = 8, SMF) detailing checks — ACI 318-19 ch. 18.6 (beams), 18.7 (columns), 18.8 (joints) in kg-cm units,
as used by มยผ. 1301/1302-61 for โครงต้านแรงดัดที่มีความเหนียวพิเศษ. Pure functions: engine passes the designed members, returns checks.
Units: fc, fy, fyt ksc ; dimensions cm ; moments kg-m ; forces kg."""
import math
BA = {6: 0.283, 9: 0.636, 12: 1.131, 16: 2.011, 20: 3.142, 25: 4.909, 28: 6.158}


def _mn(n, db, b, d, fy, fc):            # nominal (or probable with fy×1.25) moment of a singly reinforced section, kg-m
    As = n * BA[db]; a = As * fy / (0.85 * fc * b); return As * fy * (d - a / 2) / 100.0


def beam(s, fc, fy, fyt, cover, wu=None):
    """one RC beam span (engine BEAM_SPANS item, gravity wu kg/m optional) → SMF checks 18.6"""
    b, h = s["b"], s["h"]; d = h - cover - s.get("sd", 6) / 10 - 0.8; ln = max((s["x2"] - s["x1"]) * 100 - 30.0, 1.0)
    (nt, dt), (nb, db) = s["top"], s["bot"]
    Ast, Asb = nt * BA[dt], nb * BA[db]
    rmin = max(0.8 * math.sqrt(fc) / fy, 14.0 / fy)
    Mn_t, Mn_b = _mn(nt, dt, b, d, fy, fc), _mn(nb, db, b, d, fy, fc)
    Mpr_t, Mpr_b = _mn(nt, dt, b, d, 1.25 * fy, fc), _mn(nb, db, b, d, 1.25 * fy, fc)
    wu = wu if wu is not None else (2 * max(abs(s["Mneg1"]), abs(s["Mneg2"]), s["Mpos"]) * 8 / max(ln / 100, 0.5) ** 2 / 2 if ln > 0 else 0.0)
    Ve = (Mpr_t + Mpr_b) / (ln / 100.0) + wu * ln / 100.0 / 2          # capacity shear (sway either way)
    Vg = wu * ln / 100.0 / 2; Vc0 = (Ve - Vg) >= 0.5 * Ve              # earthquake part ≥ ½ → Vc = 0
    s_hoop = min(d / 4, 6 * min(dt, db) / 10, 15.0)
    Vc = 0.0 if Vc0 else 0.53 * math.sqrt(fc) * b * d
    hoop = None                                   # hinge zone (2h from each face): closed hoops RB9 / DB12, 2 legs, s ≤ s_hoop and Ve
    for dh_, fyh_ in ((9, fyt), (12, max(fyt, 4000.0))):
        Av_ = 2 * BA[dh_]; s_ve = Av_ * fyh_ * d / max(Ve / 0.75 - Vc, 1e-6); s_ = math.floor(min(s_hoop, s_ve) * 2) / 2
        if s_ >= 5.0: hoop = (dh_, s_, Av_, fyh_); break
    if hoop is None: dh_ = 12; Av_ = 2 * BA[12]; hoop = (12, 5.0, Av_, max(fyt, 4000.0))
    sd, sh, Av, fyh = hoop; Vs = Av * fyh * d / sh; phiVn = 0.75 * (Vc + Vs)
    ck = [("b ≥ 25 ซม. และ b ≥ 0.3h", b >= 25 - 1e-6 and b >= 0.3 * h - 1e-6, "%d×%d ซม." % (b, h)),
          ("ln ≥ 4d", ln >= 4 * d - 1e-6, "ln %.0f %s 4d = %.0f ซม." % (ln, "≥" if ln >= 4 * d - 1e-6 else "<", 4 * d)),
          ("As,min ทั้งบนและล่าง ≥ max(0.8√f'c, 14)/fy·bd", min(Ast, Asb) >= rmin * b * d - 1e-6, "%.2f / %.2f ≥ %.2f ตร.ซม." % (Ast, Asb, rmin * b * d)),
          ("ρ ≤ 0.025", max(Ast, Asb) / (b * d) <= 0.025 + 1e-9, "ρ %.4f" % (max(Ast, Asb) / (b * d))),
          ("M+ ที่หน้าจุดต่อ ≥ ½ M− (≥ 2 เส้นตลอดทั้งบนล่าง)", Mn_b >= 0.5 * Mn_t - 1e-6 and nt >= 2 and nb >= 2, "Mn+ %.0f ≥ %.0f" % (Mn_b, 0.5 * Mn_t)),
          ("ปลอกปิด 2h จากหน้าจุดต่อ s ≤ min(d/4, 6db, 15)", sh <= s_hoop + 1e-6, "ใช้ %s%d @%.1f ซม. (≤ %.1f) ช่วง %.0f ซม. จากหน้าเสา" % ("RB" if sd == 9 else "DB", sd, sh, s_hoop, 2 * h)),
          ("แรงเฉือนกำลังส่วนเกิน Ve = (Mpr1 + Mpr2)/ln + wu·ln/2 ≤ φVn%s" % (" (Vc = 0)" if Vc0 else ""), phiVn >= Ve - 1e-6, "Ve %.0f ≤ φVn %.0f กก." % (Ve, phiVn))]
    return dict(line=s["line"], span=s["span_no"], b=b, h=h, d=d, ln=ln, hoop=dict(db=sd, s=sh, L=2 * h), Mpr_t=Mpr_t, Mpr_b=Mpr_b, Mn_t=Mn_t, Mn_b=Mn_b, Ve=Ve, phiVn=phiVn, Vc0=Vc0, s_hoop=s_hoop,
                checks=ck, ok=all(c[1] for c in ck))


def column(c, fc, fyt, cover, Lu_m, Ve_beams=0.0):
    """one column (engine COLUMNS item, upper column) → SMF checks 18.7 (dimensions, ρ, confinement Ash / spacing / lo, capacity shear)"""
    S = c["sec"]; b, h = min(S["b"], S["h"]), max(S["b"], S["h"]); Ag = b * h; As = S["n"] * BA[S["db"]]
    bc = b - 2 * cover; hc = h - 2 * cover; Ach = bc * hc
    nleg = max(2 if S["n"] <= 4 else 3, int(c.get("tp_legs", 2)))     # 4 bars → closed hoop (2 legs) ; more → hoop + cross ties (legs of the tie pattern)
    hx = (bc - S["db"] / 10) / (nleg - 1) if nleg > 1 else bc
    so = min(max(10 + (35 - hx) / 3, 10.0), 15.0)
    s0 = min(b / 4, 6 * S["db"] / 10, so)
    lo = max(h, Lu_m * 100 / 6, 45.0)
    Mpr = c["capM_c"] / 0.65 * 1.25 if c.get("capM_c") else 0.0       # probable moment ≈ nominal × 1.25 at the design axial load
    Vu_col = max(2 * Mpr / max(Lu_m, 0.5), Ve_beams)
    best = None                                   # confinement in lo: RB9 / DB12 hoops + cross ties, spacing for s0, Ash and the capacity shear (Vc = 0)
    for td, fyh in ((9, fyt), (12, max(fyt, 4000.0))):
        d = h - cover - td / 10 - S["db"] / 20
        for s10 in range(int(s0 * 2), 9, -1):
            ts_cm = s10 / 2.0; Ash_req = max(0.3 * ts_cm * bc * fc / fyh * (Ag / Ach - 1), 0.09 * ts_cm * bc * fc / fyh)
            Ash = nleg * BA[td]; phiVn = 0.75 * (nleg * BA[td] * fyh * d / ts_cm)
            if Ash >= Ash_req - 1e-6 and phiVn >= Vu_col - 1e-6: best = (td, ts_cm, Ash, Ash_req, phiVn); break
        if best: break
    if best is None:
        td = 12; ts_cm = 5.0; d = h - cover - 1.2 - S["db"] / 20; fyh = max(fyt, 4000.0)
        best = (td, ts_cm, nleg * BA[12], max(0.3 * ts_cm * bc * fc / fyh * (Ag / Ach - 1), 0.09 * ts_cm * bc * fc / fyh), 0.75 * nleg * BA[12] * fyh * d / ts_cm)
    td, ts_cm, Ash, Ash_req, phiVn = best
    ck = [("ด้านแคบ ≥ 30 ซม. และ b/h ≥ 0.4", b >= 30 - 1e-6 and b / h >= 0.4 - 1e-9, "%dx%d ซม." % (S["b"], S["h"])),
          ("ρg 1%–6%", 0.01 - 1e-9 <= As / Ag <= 0.06 + 1e-9, "ρg %.2f%%" % (100 * As / Ag)),
          ("ปลอกโอบรัด s ≤ min(b/4, 6db, so) ในช่วง lo", ts_cm <= s0 + 1e-6, "ใช้ %s%d %d ขา @%.1f ซม. (≤ %.1f) ช่วง lo = %.0f ซม. ปลายเสาทั้งสองด้าน" % ("RB" if td == 9 else "DB", td, nleg, ts_cm, s0, lo)),
          ("Ash ≥ max(0.3s·bc·f'c/fyt·(Ag/Ach − 1), 0.09s·bc·f'c/fyt)", Ash >= Ash_req - 1e-6, "%d ขา RB%d = %.2f ≥ %.2f ตร.ซม." % (nleg, td, Ash, Ash_req)),
          ("แรงเฉือนกำลังส่วนเกิน Ve ≤ φVs (Vc = 0)", phiVn >= Vu_col - 1e-6, "Ve %.0f ≤ φVs %.0f กก." % (Vu_col, phiVn))]
    return dict(id=c["id"], b=S["b"], h=S["h"], rho=As / Ag, s0=s0, lo=lo, hoop=dict(db=td, s=ts_cm, legs=nleg, L=lo), Ash=Ash, Ash_req=Ash_req, nleg=nleg, Ve=Vu_col, phiVn=phiVn, checks=ck, ok=all(x[1] for x in ck))


def scwb(col_mn_above, col_mn_below, beam_mn):
    """strong column – weak beam at a joint: ΣMnc ≥ 1.2 ΣMnb (18.7.3.2)"""
    smc = col_mn_above + col_mn_below; smb = sum(beam_mn)
    return dict(Mnc=smc, Mnb=smb, r=(1.2 * smb / smc) if smc > 0 else 99.0, ok=smc >= 1.2 * smb - 1e-6)


def joint(fc, bj, hc, As_top, As_bot, fy, Vcol, faces):
    """joint shear 18.8.4: Vj = 1.25fy(As_top + As_bot) − Vcol ≤ φ·γ√f'c·Aj ; γ (ksc) = 5.3 (4 faces confined), 4.0 (3 faces / 2 opposite), 3.2 others ; φ = 0.85"""
    g = 5.3 if faces >= 4 else (4.0 if faces >= 3 else 3.2)
    Vj = 1.25 * fy * (As_top + As_bot) - Vcol; cap = 0.85 * g * math.sqrt(fc) * bj * hc
    return dict(Vj=Vj, cap=cap, gamma=g, faces=faces, ok=Vj <= cap + 1e-6)
