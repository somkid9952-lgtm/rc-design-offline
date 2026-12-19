# -*- coding: utf-8 -*-
"""Fire-resistance rating → minimum concrete cover and column size (prescriptive, ACI 216.1-14 §4.3 / §4.5 = IBC 721.2.3 / 721.2.4).
Values in inches as printed: slabs — siliceous aggregate, unrestrained (conservative) ; beams — unrestrained, by width (the listed width
not larger than b is used: no interpolation for unrestrained beams) ; columns — cover = 1 in per hour ≤ 2 in, least dimension (siliceous).
Twin: viewer fireReqJ."""
HOURS = (0, 1, 1.5, 2, 3, 4)
IN = 2.54
SLAB = {1: 0.75, 1.5: 0.75, 2: 1.0, 3: 1.25, 4: 1.625}
BEAM = {5: {1: 0.75, 1.5: 1.0, 2: 1.25}, 7: {1: 0.75, 1.5: 0.75, 2: 0.75, 3: 1.75, 4: 3.0}, 10: {1: 0.75, 1.5: 0.75, 2: 0.75, 3: 1.0, 4: 1.75}}
COLMIN = {1: 8, 1.5: 9, 2: 10, 3: 12, 4: 14}


def req(h, beam_widths_cm=(), col_secs=()):
    """h hours (0 = no rating) ; beam widths (cm) ; column sections [(id, b, h)] → dict with cover requirements (cm) and column checks"""
    h = float(h or 0)
    if h <= 0: return dict(h=0.0, on=False)
    h = min(HOURS[1:], key=lambda v: (v < h - 1e-9, abs(v - h)))          # the listed rating not lower than asked
    slab = SLAB[h] * IN
    bw = []
    for b in sorted(set(round(float(x), 1) for x in beam_widths_cm)):
        bi = b / IN; row = 10 if bi >= 10 - 1e-9 else (7 if bi >= 7 - 1e-9 else 5)
        v = BEAM[row].get(h)
        bw.append(dict(b=b, row=row, cover=(v * IN) if v is not None else None, ok=v is not None))
    beam = max([x["cover"] for x in bw if x["cover"] is not None] or [0.75 * IN])
    colc = min(1.0 * h, 2.0) * IN; cmin = COLMIN[h] * IN
    cols = [dict(id=i, b=b, h=hh, need=cmin, ok=min(b, hh) >= cmin - 1e-6) for i, b, hh in col_secs]
    return dict(h=h, on=True, slab=slab, beam=beam, beams=bw, col=colc, col_min=cmin, cols=cols, cover=max(beam, colc),
                ok=all(x["ok"] for x in bw) and all(c["ok"] for c in cols))
