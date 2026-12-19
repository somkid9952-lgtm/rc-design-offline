# -*- coding: utf-8 -*-
"""Steel connections for the 1-storey building: rafter seats, post bases, steel beams on column tops (bearing plate),
steel beams framing into a column side (shear tab on an embedded plate), purlin cleats.
AISC 360-16 (ASD Ω / LRFD φ) for bolts, welds and plates ; ACI 318-19 ch.17 (simplified) for anchors in concrete.
Units: kg, cm, ksc.  Bolts A307 / grade 4.6: Fnt = 3,165 ksc, Fnv = 1,900 ksc ; welds E70: FEXX = 4,920 ksc ; plates SS400 Fy = 2,450."""
import math

BOLT_A = {10: 0.785, 12: 1.131, 16: 2.011, 20: 3.142, 24: 4.524}          # gross area (cm²)
BOLT_AS = {10: 0.580, 12: 0.843, 16: 1.570, 20: 2.450, 24: 3.530}         # tensile stress area (cm²)
FNT, FNV, FEXX, FY_PL, FU_PL = 3165.0, 1900.0, 4920.0, 2450.0, 4080.0


class Conn:
    def __init__(self, method="ASD", fc=240.0):
        self.lrfd = method == "LRFD"; self.fc = fc

    def r(self, Rn, phi, omega):                      # available strength
        return Rn * phi if self.lrfd else Rn / omega

    def bolt_t(self, d): return self.r(FNT * BOLT_A[d], 0.75, 2.00)
    def bolt_v(self, d): return self.r(FNV * BOLT_A[d], 0.75, 2.00)
    def weld(self, a_mm, L_cm):                         # fillet weld, leg a (mm), length L (cm)
        return self.r(0.60 * FEXX * 0.707 * a_mm / 10.0 * L_cm, 0.75, 2.00)

    def anchor_breakout(self, n, hef, ca1, s=10.0):
        """concrete breakout of n cast-in anchors in one row (spacing s) in a member of width 2·ca1 (two free edges), ACI 318-19 17.6.2 simplified ;
        Nb = kc·√f'c·hef^1.5 (kc = 10, MPa-mm, cracked) ; ANc = min(2ca1, 3hef) × ((n−1)s + 3hef) ; ψed = 0.7 + 0.3ca1/1.5hef ; φ = 0.70 (ASD ÷ 1.5)"""
        fc_mpa = self.fc * 0.0981; hef_mm = hef * 10
        Nb = 10.0 * math.sqrt(fc_mpa) * hef_mm ** 1.5 / 9.81
        ANc = min(2 * ca1, 3 * hef) * ((n - 1) * s + 3 * hef); ANco = 9 * hef * hef
        psi = 0.7 + 0.3 * ca1 / (1.5 * hef) if ca1 < 1.5 * hef else 1.0
        Ncb = min(ANc / ANco, n) * psi * Nb
        return (0.70 * Ncb) if self.lrfd else (0.70 * Ncb / 1.5), Ncb

    def plate_t(self, fp, m_cm, Fy=FY_PL):
        """base / bearing plate thickness for a uniform bearing pressure fp (ksc) on a cantilever m (cm) (AISC DG1)"""
        return m_cm * math.sqrt(2 * fp / (0.90 * Fy)) if self.lrfd else m_cm * math.sqrt(2 * fp * 1.67 / Fy)

    def bearing(self, A1, A2):                          # concrete bearing (AISC J8)
        return self.r(0.85 * self.fc * A1 * min(math.sqrt(A2 / A1), 2.0), 0.65, 2.31)


def _pick(sizes, need):
    for s in sizes:
        if s >= need - 1e-9: return s
    return sizes[-1]


def seat(C, name, V, T, bw, mem_b, mem_h, anchors=(12, 16, 20), ov=None, weld_only=False):
    """member resting on a concrete beam / column top: embedded plate + anchors (tension T, shear V/4 friction-free), fillet weld around the member
    V = vertical reaction (kg, available-strength level), T = uplift (kg) ; bw = concrete width under the plate (cm) ; mem_b × mem_h = member (cm)
    ov = user values from the 3D page {Lp, Bp, tp (cm), d, n, hef (cm), a (mm)} — a missing key keeps the automatic choice ;
    weld_only: the member is welded straight onto a steel beam (no plate / anchors / concrete bearing)"""
    ov = {k: v for k, v in (ov or {}).items() if v not in (None, "")}
    Bp = max(mem_b + 5.0, 10.0); Lp = max(mem_h + 8.0, 15.0)
    Bp = min(Bp, bw - 2.0) if bw > 12 else Bp
    Lp = float(ov.get("Lp", Lp)); Bp = float(ov.get("Bp", Bp))
    fp = V / (Bp * Lp); m = max((Lp - mem_h * 0.95) / 2, (Bp - mem_b * 0.8) / 2, 2.0)
    t_need = C.plate_t(fp, m)
    tp = float(ov["tp"]) if "tp" in ov else _pick([0.6, 0.8, 0.9, 1.0, 1.2, 1.5, 2.0, 2.5], max(t_need, 0.6))
    best = None
    for d in ([int(ov["d"])] if "d" in ov else anchors):
        n = int(ov["n"]) if "n" in ov else max(2, math.ceil(max(T, 1.0) / C.bolt_t(d)))
        hef = float(ov["hef"]) if "hef" in ov else max(12 * d / 10.0, 10.0)
        Nc, _ = C.anchor_breakout(n, hef, bw / 2.0)
        best = dict(d=d, n=n, hef=hef, Tb=C.bolt_t(d) * n, Nc=Nc)
        if C.bolt_t(d) * n >= T and Nc >= T: break
    a = int(ov["a"]) if "a" in ov else (4 if tp <= 1.0 else 6); Lw = 2 * (mem_b + mem_h)
    Rw = C.weld(a, Lw); Rb = C.bearing(Bp * Lp, (bw) * (Lp + 2 * 5))
    checks = [("แรงกดลงแผ่นเหล็ก %s กก. ≤ แรงแบกทานคอนกรีต %s กก." % (f0(V), f0(Rb)), V <= Rb),
              ("แผ่นเหล็ก PL %.0fx%.0fx%.0f มม. หนา ≥ %.1f มม. (ดัดยื่น m = %.1f ซม.)" % (Lp * 10, Bp * 10, tp * 10, t_need * 10, m), tp >= t_need - 1e-9),
              ("สลักยึด %d-M%d ฝัง %.0f ซม. รับแรงถอน %s ≥ %s กก. (เหล็ก) ; คอนกรีตแตกรูปกรวย %s กก." % (best["n"], best["d"], best["hef"], f0(best["Tb"]), f0(T), f0(best["Nc"])), best["Tb"] >= T and best["Nc"] >= T),
              ("รอยเชื่อมรอบชิ้นส่วน %d มม. ยาว %.0f ซม. รับ %s ≥ %s กก." % (a, Lw, f0(Rw), f0(max(V, T))), Rw >= max(V, T))]
    spec = "PL %.0fx%.0fx%.0f + %d-M%d ฝัง %.0f ซม. + เชื่อม %d มม. รอบ" % (Lp * 10, Bp * 10, tp * 10, best["n"], best["d"], best["hef"], a)
    if weld_only: checks = checks[3:]; spec = "เชื่อมรอบ %d มม. กับปีกบนคานเหล็ก" % a
    return dict(name=name, V=V, T=T, plate=(Lp, Bp, tp), t_need=t_need, anchor=best, weld=(a, Lw), checks=checks, ok=all(o for _t, o in checks), spec=spec,
                type="seat", inp=dict(V=V, T=T, bw=bw, mem_b=mem_b, mem_h=mem_h, anchors=list(anchors), weld_only=weld_only), ov=ov)


def shear_tab(C, name, V, beam_h, col_b, ov=None):
    """steel beam into the side of an RC column: embedded plate (with headed studs / anchors) + shear tab, bolts in single shear ; ov = {d, n, tp (cm), a (mm)}"""
    ov = {k: v for k, v in (ov or {}).items() if v not in (None, "")}
    for d in ([int(ov["d"])] if "d" in ov else (12, 16, 20)):
        n = int(ov["n"]) if "n" in ov else max(2, math.ceil(V / C.bolt_v(d)))
        if n <= max(2, int((beam_h * 0.8) // (3 * d / 10.0)) + 1): break
    hp = max((n - 1) * 3 * d / 10.0 + 2 * 1.5 * d / 10.0, beam_h * 0.6); tp = float(ov["tp"]) if "tp" in ov else (0.9 if V < 6000 else 1.2)
    Rbv = C.bolt_v(d) * n; Rbr = C.r(2.4 * d / 10.0 * tp * FU_PL, 0.75, 2.0) * n
    Rpl = C.r(0.60 * FY_PL * hp * tp, 1.0, 1.5)
    a = int(ov["a"]) if "a" in ov else 6; Rw = C.weld(a, 2 * hp)
    nst = max(2, math.ceil(V / C.r(FU_PL * 1.131 * 0.8, 0.65, 2.31)))
    fit = (n - 1) * 3 * d / 10.0 + 2 * 1.5 * d / 10.0 <= beam_h - 2 * 1.0 + 1e-9
    checks = [("สลัก %d-M%d เฉือนเดี่ยว %s ≥ %s กก. ; แรงแบกทานที่รู %s กก." % (n, d, f0(Rbv), f0(V), f0(Rbr)), Rbv >= V and Rbr >= V),
              ("แผ่นต่อ (shear tab) %.0fx%.0f มม. คราก %s ≥ %s กก." % (hp * 10, tp * 10, f0(Rpl), f0(V)), Rpl >= V),
              ("เชื่อมแผ่นต่อกับแผ่นฝัง 2 ข้าง %d มม. ยาว %.0f ซม. รับ %s กก." % (a, hp, f0(Rw)), Rw >= V),
              ("ระยะสลัก %d ตัว (ระยะห่าง 3d, ขอบ 1.5d) ลงในความลึกคาน %.0f ซม." % (n, beam_h), fit),
              ("แผ่นฝังในเสา PL %.0fx%.0fx12 มม. + หมุดสตัด/เหล็กยึด %d-DB12 ยาว 25 ซม." % (min(col_b - 4, 20) * 10, (hp + 6) * 10, nst), True)]
    return dict(name=name, V=V, T=0.0, bolts=(n, d), tab=(hp, tp), weld=(a, hp), checks=checks, ok=all(o for _t, o in checks),
                spec="แผ่นฝัง + shear tab %.0fx%.0f มม. + %d-M%d" % (hp * 10, tp * 10, n, d), type="tab", inp=dict(V=V, beam_h=beam_h, col_b=col_b), ov=ov)


def cleat(C, name, V, mem_h, ov=None):
    """purlin on rafter: angle cleat L50x50x5 welded to the rafter, purlin bolted (default 2-M10) ; ov = {d, n, a (mm), Lw (cm per side)}"""
    ov = {k: v for k, v in (ov or {}).items() if v not in (None, "")}
    d = int(ov.get("d", 10)); n = int(ov.get("n", 2)); a = int(ov.get("a", 4)); Lw = float(ov.get("Lw", 5.0))
    Rb = C.bolt_v(d) * n; Rw = C.weld(a, 2 * Lw)
    checks = [("สลัก %d-M%d เฉือน %s ≥ %s กก." % (n, d, f0(Rb), f0(V)), Rb >= V), ("เชื่อมฉากกับจันทัน %d มม. ยาว 2×%.0f ซม. รับ %s กก." % (a, Lw, f0(Rw)), Rw >= V)]
    return dict(name=name, V=V, T=0.0, bolts=(n, d), weld=(a, Lw), checks=checks, ok=all(o for _t, o in checks),
                spec="ฉาก L50x50x5 ยาว %.0f มม. + %d-M%d" % (max(50, mem_h * 10), n, d), type="cleat", inp=dict(V=V, mem_h=mem_h), ov=ov)


def f0(v): return "{:,.0f}".format(v)
