# -*- coding: utf-8 -*-
"""描画の共通部品とフレーム合成。回ごとの中身はエピソードモジュール（episode.py）が持つ。

エピソードモジュールに必要なもの:
  NO, TITLE1, TITLE2, LINES, LEAD_CAP, STAMP, TIMELINE, ELAPSED_BASE, CAM,
  KIT [(名前, アイコン関数)], VOTE {"A": アイコン関数, "B": ...}, HIDDEN {...},
  countdown_icon(d, dg, cx, cy, lt), SCENES {シーン名: 関数}
  任意: PR (bool), question_art(d, dg, lt, s)
"""
import math
import os
import random
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import timeline as TL

W, H = 1080, 1920
FPS = TL.FPS
BG0 = (8, 14, 28)
CY = (56, 242, 255)
CY_DIM = (30, 110, 130)
RED = (255, 59, 78)
YEL = (255, 225, 77)
WHT = (240, 248, 255)
INK = (0, 0, 0)
PX, PY, PW, PH = 75, 430, 900, 730
CX = PX + PW // 2
TELOP_Y = 1325
PCOL = [(150, 170, 205), (120, 190, 200), (175, 160, 205), (140, 185, 170),
        (195, 172, 160), (130, 160, 215), (185, 190, 140)]

FONT_BLACK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
FONT_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"


@lru_cache(None)
def F(size, kind="black"):
    size = max(1, int(size))
    if kind == "mono":
        return ImageFont.truetype(FONT_MONO, size)
    return ImageFont.truetype(FONT_BLACK if kind == "black" else FONT_BOLD, size, index=0)


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def ease_back(x):
    x = clamp(x)
    c = 1.7
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def draw_text(d, xy, text, font, fill, stroke=0, sfill=INK, anchor="la"):
    d.text(xy, text, font=font, fill=fill, stroke_width=stroke, stroke_fill=sfill, anchor=anchor)


def A(c, a=255):
    return tuple(c[:3]) + (a,)


# ---------------------------------------------------------------- 状態（init で設定）
EP = None
TLD = None
SCENES = CAPS = None
TOTAL = NFR = 0
SCENE_BY = {}
BG = MASK = None
HIDDEN_FR = (0, 0)


def init(ep, voice_dir):
    global EP, TLD, SCENES, CAPS, TOTAL, NFR, SCENE_BY, BG, MASK, HIDDEN_FR
    EP = ep
    TLD = TL.build(ep, voice_dir)
    SCENES, CAPS, TOTAL, NFR = TLD["scenes"], TLD["caps"], TLD["total"], TLD["nframes"]
    SCENE_BY = {s["scene"]: s for s in SCENES}
    BG = make_bg()
    MASK = make_finish_mask()
    hs = SCENE_BY[ep.HIDDEN["scene"]]
    t = hs["start"] + TL.cap_times(hs)[ep.HIDDEN["cap"]] + ep.HIDDEN["offset"]
    f0 = int(round(t * FPS))
    HIDDEN_FR = (f0, f0 + 5)


def scene_at(t):
    for s in SCENES:
        if s["start"] <= t < s["end"]:
            return s
    return SCENES[-1]


cap_times = TL.cap_times
cap_index = TL.cap_index


def make_bg():
    y = np.linspace(0, 1, H)[:, None, None]
    arr = np.array([10, 18, 36], float) * (1 - y) + np.array([3, 5, 12], float) * y
    arr = np.broadcast_to(arr, (H, W, 3)).copy()
    arr[::60, :, :] += np.array([8, 20, 28])
    arr[:, ::60, :] += np.array([8, 20, 28])
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def make_finish_mask():
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    vig = np.clip(1.15 - d * 0.55, 0.55, 1.0)
    scan = np.where((yy % 4) == 0, 0.86, 1.0)
    return (vig * scan)[:, :, None].astype(np.float32)


def glitch(arr, amount, seed):
    if amount <= 0.01:
        return arr
    rng = np.random.default_rng(seed)
    out = arr.copy()
    k = int(4 + amount * 26)
    out[:, :, 0] = np.roll(arr[:, :, 0], k, axis=1)
    out[:, :, 2] = np.roll(arr[:, :, 2], -k, axis=1)
    for _ in range(int(2 + amount * 14)):
        y0 = rng.integers(0, H - 20)
        hh = int(rng.integers(6, 30 + int(amount * 90)))
        sh = int(rng.integers(-1, 2) * amount * rng.integers(20, 160))
        out[y0:y0 + hh] = np.roll(out[y0:y0 + hh], sh, axis=1)
    if amount > 0.3:
        nz = rng.integers(0, int(amount * 70) + 1, size=(H // 4, W // 4, 1), dtype=np.int16)
        nz = np.repeat(np.repeat(nz, 4, axis=0), 4, axis=1)
        out = np.clip(out.astype(np.int16) + nz, 0, 255).astype(np.uint8)
    return out


# ---------------------------------------------------------------- テロップ
def parse_marks(text, hl):
    out, on = [], False
    for ch in text:
        if ch == "/":
            out.append(("/", None))
        elif ch == "[":
            on = True
        elif ch == "]":
            on = False
        else:
            out.append((ch, hl if on else WHT))
    return out


@lru_cache(None)
def telop_image(text, style):
    if style == "time":
        chars, size = [(c, CY) for c in "▶ " + text], 92
    else:
        chars, size = parse_marks(text, RED if text.startswith("[警告]") else YEL), 86
    font = F(size)
    stroke, maxw = 13, 860

    def width(cs):
        return sum(font.getlength(c) for c, _ in cs)

    lines = [chars]
    if any(c == "/" for c, _ in chars):
        i = [c for c, _ in chars].index("/")
        lines = [chars[:i], chars[i + 1:]]
    elif width(chars) > maxw:
        # 助詞・読点の直後で切れやすくする
        good = set("のがはをにでともへや、。")
        best, bi = 1e18, len(chars) // 2
        for i in range(2, len(chars) - 1):
            diff = abs(width(chars[:i]) - width(chars[i:]))
            cost = diff + (0 if chars[i - 1][0] in good else size * 3)
            if cost < best:
                best, bi = cost, i
        lines = [chars[:bi], chars[bi:]]
    while max(width(l) for l in lines) > maxw:
        size -= 4
        font = F(size)
    lh = int(size * 1.22)
    iw = int(max(width(l) for l in lines)) + stroke * 2 + 20
    ih = lh * len(lines) + stroke * 2 + 10
    img = Image.new("RGBA", (iw, ih), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for li, l in enumerate(lines):
        x = (iw - width(l)) / 2
        y = stroke + 5 + li * lh
        for c, col in l:
            d.text((x, y), c, font=font, fill=col, stroke_width=stroke, stroke_fill=INK)
            x += font.getlength(c)
    return img


def draw_telop(img, t):
    for c in CAPS:
        if c["start"] <= t < c["end"]:
            ti = telop_image(c["text"], c.get("style", "normal"))
            sc = 1.0 + 0.22 * (1 - ease_out((t - c["start"]) / 0.12))
            if sc != 1.0:
                ti = ti.resize((int(ti.width * sc), int(ti.height * sc)), Image.BILINEAR)
            img.alpha_composite(ti, (int(CX - ti.width / 2), int(TELOP_Y - ti.height / 2)))


# ---------------------------------------------------------------- HUD
def elapsed_seconds(t):
    s = scene_at(t)
    order = EP.TIMELINE
    if s["scene"] in order:
        lt = t - s["start"]
        return EP.ELAPSED_BASE[s["scene"]] + lt, lt < 0.45
    first = SCENE_BY[order[0]]["start"]
    last = SCENE_BY[order[-1]]
    if t < first:
        return max(0.0, t - TL.COUNTDOWN_END), False
    if s["scene"] == "loop":
        rew = s["lines"][-1]["caps"][-1]["start"]
        if t >= rew:
            v0 = EP.ELAPSED_BASE[order[-1]] + (rew - last["start"])
            return v0 * (1 - ease_out((t - rew) / 1.3)), False
    return EP.ELAPSED_BASE[order[-1]] + (t - last["start"]), False


def fmt_elapsed(sec):
    sec = int(sec)
    d, r = divmod(sec, 86400)
    h, r = divmod(r, 3600)
    m, s = divmod(r, 60)
    return f"DAY {d:02d} | {h:02d}:{m:02d}:{s:02d}"


def draw_hud(img, t, fi):
    d = ImageDraw.Draw(img)
    draw_text(d, (PX, 205), f"SIMULATION No.{EP.NO}", F(34, "mono"), CY)
    if (fi // 15) % 2 == 0:
        d.ellipse([PX + PW - 205, 216, PX + PW - 185, 236], fill=RED)
    draw_text(d, (PX + PW, 205), "LIVE SIM", F(34, "mono"), RED, anchor="ra")
    draw_text(d, (PX, 258), "経過時間", F(28, "bold"), CY_DIM)
    sec, scramble = elapsed_seconds(t)
    txt = fmt_elapsed(sec)
    if scramble:
        rnd = random.Random(fi)
        txt = "".join(rnd.choice("0123456789") if ch.isdigit() else ch for ch in txt)
    draw_text(d, (PX, 290), txt, F(62, "mono"), WHT, stroke=3, sfill=(0, 30, 40))
    nodes = ["start"] + list(EP.TIMELINE)
    s = scene_at(t)
    if s["scene"] in nodes:
        cur = nodes.index(s["scene"])
    elif t < SCENE_BY[EP.TIMELINE[0]]["start"]:
        cur = 0
    else:
        cur = len(nodes) - 1
    y, x0, x1 = 395, PX + 10, PX + PW - 10
    d.line([x0, y, x1, y], fill=CY_DIM, width=3)
    for i in range(len(nodes)):
        x = x0 + (x1 - x0) * i / (len(nodes) - 1)
        r = 11 if i == cur else 7
        d.ellipse([x - r, y - r, x + r, y + r], fill=CY if i <= cur else (40, 70, 90))
    d.line([x0, y, x0 + (x1 - x0) * cur / (len(nodes) - 1), y], fill=CY, width=4)


def draw_pr(img):
    """PR表記（商品を紹介する回は冒頭から最後まで出す）"""
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([PX, 140, PX + 96, 186], radius=8, fill=WHT)
    draw_text(d, (PX + 48, 163), "PR", F(32, "black"), INK, anchor="mm")


# ---------------------------------------------------------------- パネル
def panel_base():
    p = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    ImageDraw.Draw(p).rounded_rectangle([0, 0, PW - 1, PH - 1], radius=22, fill=(9, 17, 32, 240))
    return p


def panel_frame(p, g, scene):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    d.rounded_rectangle([0, 0, PW - 1, 46], radius=22, fill=(0, 0, 0, 150))
    d.rectangle([0, 24, PW - 1, 46], fill=(0, 0, 0, 150))
    draw_text(d, (22, 8), EP.CAM.get(scene, ""), F(26, "bold"), CY)
    draw_text(d, (PW - 22, 10), "REC", F(24, "mono"), RED, anchor="ra")
    L = 46
    for (x, y, sx, sy) in [(4, 4, 1, 1), (PW - 5, 4, -1, 1), (4, PH - 5, 1, -1), (PW - 5, PH - 5, -1, -1)]:
        dg.line([x, y, x + sx * L, y], fill=A(CY), width=6)
        dg.line([x, y, x, y + sy * L], fill=A(CY), width=6)


def compose_panel(img, p, g, dx=0, dy=0):
    small = g.resize((PW // 4, PH // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(4))
    glow = small.resize((PW, PH), Image.BILINEAR)
    p.alpha_composite(g)
    base = np.asarray(p).astype(np.int16)
    ga = np.asarray(glow).astype(np.int16)
    add = (ga[:, :, :3] * (ga[:, :, 3:4] / 255.0) * 0.9).astype(np.int16)
    base[:, :, :3] = np.clip(base[:, :, :3] + add, 0, 255)
    base[:, :, 3] = np.maximum(base[:, :, 3], np.clip(ga[:, :, 3] * 0.7, 0, 255).astype(np.int16))
    img.alpha_composite(Image.fromarray(base.astype(np.uint8), "RGBA"), (PX + int(dx), PY + int(dy)))


def clip_round(p, layer):
    """パネルの角丸に合わせて layer を貼る"""
    mask = Image.new("L", (PW, PH), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, PW - 1, PH - 1], radius=22, fill=255)
    p.paste(layer, (0, 0), mask)


def fill_bg(d, col=(16, 28, 46)):
    d.rectangle([20, 56, PW - 20, PH - 20], fill=A(col))


def stamp(p, g, text, lt, color=CY):
    if lt > 0.95:
        return
    d = ImageDraw.Draw(p)
    d.rounded_rectangle([0, 0, PW - 1, PH - 1], radius=22, fill=(0, 0, 0, int(170 * clamp(1 - (lt - 0.7) / 0.25))))
    sc = 1 + 1.4 * (1 - ease_out(lt / 0.22))
    alpha = int(255 * clamp(1 - (lt - 0.75) / 0.2))
    f = F(int(170 * sc))
    lay = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    ImageDraw.Draw(lay).text((PW / 2, PH / 2), text, font=f, fill=A(color, alpha), anchor="mm",
                             stroke_width=10, stroke_fill=(0, 0, 0, alpha))
    p.alpha_composite(lay)
    ImageDraw.Draw(g).text((PW / 2, PH / 2), text, font=f, fill=A(color, int(alpha * 0.5)), anchor="mm")


def person(d, x, y_feet, h, col, head_up=1.0, look=0.0, eyes=True, tilt_back=0.0, squint=False):
    hr = h * 0.15
    body_top = y_feet - h * 0.6
    d.rounded_rectangle([x - h * 0.17, body_top, x + h * 0.17, y_feet], radius=int(h * 0.12), fill=col)
    down = 1 - head_up
    hx = x + down * h * 0.09 - tilt_back * h * 0.03
    hy = body_top - hr * 1.0 + down * hr * 0.9
    d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=col)
    if eyes and head_up > 0.85:
        ex = hx + look * hr * 0.4
        ey = hy - hr * 0.1 - tilt_back * hr * 0.35
        er = max(3, hr * 0.13)
        for sx in (-0.33, 0.33):
            if squint:
                d.line([ex + sx * hr - er * 1.6, ey, ex + sx * hr + er * 1.6, ey], fill=(10, 16, 28), width=max(3, int(er)))
            else:
                d.ellipse([ex + sx * hr - er, ey - er, ex + sx * hr + er, ey + er], fill=(10, 16, 28))
    return hx, hy, hr


def bubble(d, x, y, text, size=34, fg=INK, bg=WHT):
    f = F(size)
    w = f.getlength(text) + 36
    d.rounded_rectangle([x - w / 2, y - size * 0.85, x + w / 2, y + size * 0.85], radius=int(size * 0.7), fill=A(bg))
    d.text((x, y), text, font=f, fill=A(fg), anchor="mm")


def label(d, xy, text, size=30, col=WHT, anchor="mm", kind="bold", stroke=5):
    d.text(xy, text, font=F(size, kind), fill=A(col), anchor=anchor, stroke_width=stroke, stroke_fill=A(INK))
