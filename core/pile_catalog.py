# -*- coding: utf-8 -*-
"""Standard pile catalogue (Thailand) used by engine.py, qto/excel/report and the 3D page (exported in the model JSON).

Sizes / sections
  * precast prestressed square piles (เสาเข็มสี่เหลี่ยมตัน, มอก. 396-2549): S-0.15 … S-0.45 ; A = b² (corner chamfers neglected)
  * precast prestressed I-section piles (เสาเข็มตัวไอ, มอก. 396-2549): I-0.18 … I-0.40 ; areas from a manufacturer's
    catalogue (I-0.18 274.5, I-0.22 386, I-0.26 489, I-0.30 660, I-0.35 880, I-0.40 1,240 cm²)
  * bored piles (เสาเข็มเจาะ): dry process Ø0.35–0.60 m, wet process Ø0.80–1.20 m ; A = πD²/4
Structural safe load of the pile section (upper limit — the design safe load Pa comes from the soil report / pile test)
  * prestressed precast: Pst = (0.33 f'c − 0.27 fpe)·A with f'c 350 ksc (มอก. 396), fpe 50 ksc
  * bored (cast in place, unreinforced section): Pst = 0.25 f'c·A with f'c 240 ksc
Prices: rough reference per metre (THB, editable in the BOQ) — material and labour (driving / boring).
"""
import math

def _drv(kind, b, A, label):
    pst = (0.33 * 350 - 0.27 * 50) * A                      # kg
    return dict(kind=kind, D=b, A_cm2=A, shape="square", fc=350, fpe=50, Pst=round(pst, -1), w_kgm=round(A * 1e-4 * 2400, 1),
                label=label, method="ตอก", embed=0.075, price_m=round(0.75 * A, -1), labour_m=125)

def _bor(D, wet=False):
    A = math.pi * (D * 100) ** 2 / 4
    return dict(kind="bored", D=D, A_cm2=round(A, 1), shape="circle", fc=240, fpe=0, Pst=round(0.25 * 240 * A, -1), w_kgm=round(A * 1e-4 * 2400, 1),
                label="เสาเข็มเจาะ%s Ø%.2f ม." % ("ระบบเปียก" if wet else "ระบบแห้ง", D), method="เจาะ", embed=0.10,
                price_m=round(A * 1e-4 * 2600 + (150 if D <= 0.6 else 400 * D), -1), labour_m=round(250 + 500 * D, -1))

PILE_CAT = {}
for b in (0.15, 0.18, 0.20, 0.22, 0.25, 0.26, 0.30, 0.35, 0.40, 0.45):
    PILE_CAT["S-%.2f" % b] = _drv("square", b, round((b * 100) ** 2, 1), "เสาเข็มตอก ค.อ.ร. สี่เหลี่ยมตัน S-%.2fx%.2f ม." % (b, b))
for b, A in ((0.18, 274.5), (0.22, 386.0), (0.26, 489.0), (0.30, 660.0), (0.35, 880.0), (0.40, 1240.0)):
    PILE_CAT["I-%.2f" % b] = _drv("I", b, A, "เสาเข็มตอก ค.อ.ร. รูปตัวไอ I-%.2fx%.2f ม." % (b, b))
for D in (0.35, 0.40, 0.50, 0.60):
    PILE_CAT["BP-%.2f" % D] = _bor(D)
for D in (0.80, 1.00, 1.20):
    PILE_CAT["BP-%.2f" % D] = _bor(D, wet=True)
PILE_DEFAULT = "I-0.26"
KIND_TH = {"square": "เสาเข็มสี่เหลี่ยมตัน", "I": "เสาเข็มตัวไอ", "bored": "เสาเข็มเจาะ"}

def pile_short(key):
    return key if not key.startswith("BP") else "Ø%s" % key[3:]

if __name__ == "__main__":
    for k, v in PILE_CAT.items(): print(k, v["A_cm2"], v["Pst"], v["price_m"], v["labour_m"], v["label"])
