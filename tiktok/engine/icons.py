# -*- coding: utf-8 -*-
"""回をまたいで使うアイコン。引数は (d, dg, cx, cy, lt)。d は通常描画、dg はグロー用。"""
import math

from .core import A, CY, INK, RED, WHT, YEL, F


def no_sign(d, cx, cy, r, width=12):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=A(RED), width=width)
    a = r * 0.7
    d.line([cx - a, cy - a, cx + a, cy + a], fill=A(RED), width=width)


def power_off(d, dg, cx, cy, lt):
    """電気が止まる：稲妻＋禁止マーク"""
    pts = [(cx + 10, cy - 95), (cx - 45, cy + 10), (cx - 5, cy + 10), (cx - 20, cy + 95), (cx + 45, cy - 15), (cx + 5, cy - 15)]
    flick = 1 if int(lt * 8) % 3 else 0.45
    d.polygon(pts, fill=A(YEL, int(255 * flick)))
    dg.polygon(pts, fill=A(YEL, int(150 * flick)))
    no_sign(d, cx, cy, 110)


def earth_stop(d, dg, cx, cy, lt):
    """地球の自転が止まる：地球＋回転矢印＋停止マーク"""
    r = 80
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(60, 120, 210, 255))
    for ox, oy, rr in [(-25, -20, 30), (20, 25, 24), (30, -35, 16)]:
        d.ellipse([cx + ox - rr, cy + oy - rr * 0.7, cx + ox + rr, cy + oy + rr * 0.7], fill=(80, 170, 110, 255))
    d.arc([cx - 115, cy - 115, cx + 115, cy + 115], 200, 330, fill=A(WHT), width=8)
    ax, ay = cx + 115 * math.cos(math.radians(330)), cy + 115 * math.sin(math.radians(330))
    d.polygon([(ax + 14, ay - 4), (ax - 10, ay - 16), (ax - 4, ay + 14)], fill=A(WHT))
    bw = 14
    d.rounded_rectangle([cx - 34, cy - 40, cx - 34 + bw * 1.6, cy + 40], radius=4, fill=A(RED))
    d.rounded_rectangle([cx + 12, cy - 40, cx + 12 + bw * 1.6, cy + 40], radius=4, fill=A(RED))
    dg.ellipse([cx - r, cy - r, cx + r, cy + r], outline=A(CY, 160), width=6)


VOTE_NEXT = {
    "A": (power_off, "世界中の", "電気が止まる"),
    "B": (earth_stop, "地球の", "自転が止まる"),
}
