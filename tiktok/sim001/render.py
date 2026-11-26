# -*- coding: utf-8 -*-
"""SIMULATION No.001 の映像を1フレームずつ描画して mp4 にする。

使い方: python3 render.py            # 全編
        python3 render.py --stills   # 確認用の静止画だけ書き出す
"""
import math
import os
import random
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import timeline as TL

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
W, H = 1080, 1920
FPS = TL.FPS

# ---- 色 ----
BG0 = (8, 14, 28)
CY = (56, 242, 255)
CY_DIM = (30, 110, 130)
RED = (255, 59, 78)
YEL = (255, 225, 77)
WHT = (240, 248, 255)
INK = (0, 0, 0)

# ---- レイアウト（TikTokのUIに隠れにくい位置） ----
PX, PY, PW, PH = 75, 430, 900, 730      # 中央の「監視モニター」
CX = PX + PW // 2                       # テロップの中心x
TELOP_Y = 1325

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


TLD = TL.build()
SCENES = TLD["scenes"]
CAPS = TLD["caps"]
TOTAL = TLD["total"]
NFR = TLD["nframes"]
SCENE_BY = {s["scene"]: s for s in SCENES}


def scene_at(t):
    for s in SCENES:
        if s["start"] <= t < s["end"]:
            return s
    return SCENES[-1]


def cap_times(s):
    """シーン内のテロップ開始時刻（シーン先頭からの相対秒）"""
    return [c["start"] - s["start"] for ln in s["lines"] for c in ln["caps"]]


# ---------------------------------------------------------------- 背景・仕上げ
def make_bg():
    y = np.linspace(0, 1, H)[:, None, None]
    top = np.array([10, 18, 36], float)
    bot = np.array([3, 5, 12], float)
    arr = top * (1 - y) + bot * y
    arr = np.broadcast_to(arr, (H, W, 3)).copy()
    # うっすらグリッド
    arr[::60, :, :] += np.array([8, 20, 28])
    arr[:, ::60, :] += np.array([8, 20, 28])
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def make_finish_mask():
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    vig = np.clip(1.15 - d * 0.55, 0.55, 1.0)
    scan = np.where((yy % 4) == 0, 0.86, 1.0)
    return (vig * scan)[:, :, None].astype(np.float32)


BG = None
MASK = None


def glitch(arr, amount, seed):
    """RGBずれ・横スライス・ノイズ。amount 0..1"""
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
        noise = rng.integers(0, int(amount * 70) + 1, size=(H // 4, W // 4, 1), dtype=np.int16)
        noise = np.repeat(np.repeat(noise, 4, axis=0), 4, axis=1)
        out = np.clip(out.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    return out


# ---------------------------------------------------------------- 文字
def draw_text(d, xy, text, font, fill, stroke=0, sfill=INK, anchor="la"):
    d.text(xy, text, font=font, fill=fill, stroke_width=stroke, stroke_fill=sfill, anchor=anchor)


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
    """テロップを RGBA 画像として作る（強調は [ ]）"""
    if style == "time":
        chars = [(c, CY) for c in "▶ " + text]
        size = 92
    else:
        hl = RED if text.startswith("[警告]") else YEL
        chars = parse_marks(text, hl)
        size = 86
    font = F(size)
    stroke = 13
    maxw = 860

    def width(cs):
        return sum(font.getlength(c) for c, _ in cs)

    lines = [chars]
    if any(c == "/" for c, _ in chars):
        i = [c for c, _ in chars].index("/")
        lines = [chars[:i], chars[i + 1:]]
        while max(width(l) for l in lines) > maxw:
            size -= 4
            font = F(size)
    elif width(chars) > maxw:
        # 2行に分ける（真ん中に近い位置で）
        best, bi = 1e9, len(chars) // 2
        for i in range(2, len(chars) - 1):
            diff = abs(width(chars[:i]) - width(chars[i:]))
            if diff < best:
                best, bi = diff, i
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
            a = (t - c["start"]) / 0.12
            sc = 1.0 + 0.22 * (1 - ease_out(a))
            if sc != 1.0:
                ti = ti.resize((int(ti.width * sc), int(ti.height * sc)), Image.BILINEAR)
            img.alpha_composite(ti, (int(CX - ti.width / 2), int(TELOP_Y - ti.height / 2)))


# ---------------------------------------------------------------- HUD
NODES = ["start", "train", "register", "meet", "login", "map", "sky"]
ELAPSED_BASE = {  # シーン開始時点の経過秒
    "train": 10, "register": 180, "meet": 3600, "login": 86400,
    "map": 7 * 86400, "sky": 30 * 86400,
}


def elapsed_seconds(t):
    """HUDに出す『シミュレーション内の経過時間』"""
    power_on = SCENE_BY["blackout_after"]["lines"][0]["caps"][-1]["start"]
    if t < power_on:
        return 0, False
    s = scene_at(t)
    if s["scene"] in ("blackout_after", "title"):
        return t - power_on, False
    order = ["train", "register", "meet", "login", "map", "sky"]
    if s["scene"] in order:
        base = ELAPSED_BASE[s["scene"]]
        lt = t - s["start"]
        return base + lt, lt < 0.45
    if s["scene"] == "loop":
        rew = s["lines"][0]["caps"][-1]["start"]
        if t >= rew:
            k = clamp((t - rew) / 1.3)
            v = (ELAPSED_BASE["sky"] + 30) * (1 - ease_out(k))
            return v, False
    base = ELAPSED_BASE["sky"] + (t - SCENE_BY["sky"]["start"])
    return base, False


def fmt_elapsed(sec):
    sec = int(sec)
    d, r = divmod(sec, 86400)
    h, r = divmod(r, 3600)
    m, s = divmod(r, 60)
    return f"DAY {d:02d} | {h:02d}:{m:02d}:{s:02d}"


def draw_hud(img, t, fi):
    d = ImageDraw.Draw(img)
    draw_text(d, (PX, 205), "SIMULATION No.001", F(34, "mono"), CY)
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
    s = scene_at(t)
    cur = NODES.index(s["scene"]) if s["scene"] in NODES else (0 if s["scene"] in ("blackout_after", "title") else 6)
    y = 395
    x0, x1 = PX + 10, PX + PW - 10
    d.line([x0, y, x1, y], fill=CY_DIM, width=3)
    for i in range(len(NODES)):
        x = x0 + (x1 - x0) * i / (len(NODES) - 1)
        r = 11 if i == cur else 7
        col = CY if i <= cur else (40, 70, 90)
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)
    xc = x0 + (x1 - x0) * cur / (len(NODES) - 1)
    d.line([x0, y, xc, y], fill=CY, width=4)


# ---------------------------------------------------------------- パネル共通
CAM = {
    "countdown": "TARGET: ALL SMARTPHONES", "blackout_after": "SIGNAL LOST",
    "title": "GLOBAL VIEW", "train": "CAM 03 / 電車内", "register": "CAM 12 / コンビニ",
    "meet": "CAM 07 / 駅前", "login": "SCREEN / 自宅PC", "map": "CAM 21 / 書店",
    "sky": "CAM 01 / 屋外", "question": "QUESTION", "vote": "NEXT SIMULATION",
    "loop": "◀◀ REWIND",
}


def panel_base():
    p = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    d = ImageDraw.Draw(p)
    d.rounded_rectangle([0, 0, PW - 1, PH - 1], radius=22, fill=(9, 17, 32, 240))
    return p


def panel_frame(p, g, scene, fi):
    d = ImageDraw.Draw(p)
    dg = ImageDraw.Draw(g)
    d.rounded_rectangle([0, 0, PW - 1, 46], radius=22, fill=(0, 0, 0, 150))
    d.rectangle([0, 24, PW - 1, 46], fill=(0, 0, 0, 150))
    draw_text(d, (22, 8), CAM.get(scene, ""), F(26, "bold"), CY)
    draw_text(d, (PW - 22, 10), "REC", F(24, "mono"), RED, anchor="ra")
    L = 46
    for (x, y, sx, sy) in [(4, 4, 1, 1), (PW - 5, 4, -1, 1), (4, PH - 5, 1, -1), (PW - 5, PH - 5, -1, -1)]:
        dg.line([x, y, x + sx * L, y], fill=CY + (255,), width=6)
        dg.line([x, y, x, y + sy * L], fill=CY + (255,), width=6)


def compose_panel(img, p, g, dx=0, dy=0):
    # グロー: 1/4 に縮小してぼかし、加算
    small = g.resize((PW // 4, PH // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(4))
    glow = small.resize((PW, PH), Image.BILINEAR)
    p.alpha_composite(g)
    base = np.asarray(p).astype(np.int16)
    ga = np.asarray(glow).astype(np.int16)
    add = (ga[:, :, :3] * (ga[:, :, 3:4] / 255.0) * 0.9).astype(np.int16)
    base[:, :, :3] = np.clip(base[:, :, :3] + add, 0, 255)
    base[:, :, 3] = np.maximum(base[:, :, 3], np.clip(ga[:, :, 3] * 0.7, 0, 255).astype(np.int16))
    p2 = Image.fromarray(base.astype(np.uint8), "RGBA")
    img.alpha_composite(p2, (PX + int(dx), PY + int(dy)))


def stamp(p, g, text, lt, color=CY):
    """時刻スタンプ（シーン冒頭 0〜0.95秒）"""
    if lt > 0.95:
        return
    d = ImageDraw.Draw(p)
    dim = int(170 * clamp(1 - (lt - 0.7) / 0.25))
    d.rounded_rectangle([0, 0, PW - 1, PH - 1], radius=22, fill=(0, 0, 0, dim))
    sc = 1 + 1.4 * (1 - ease_out(lt / 0.22))
    alpha = int(255 * clamp(1 - (lt - 0.75) / 0.2))
    size = int(170 * sc)
    f = F(size)
    lay = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    dl = ImageDraw.Draw(lay)
    dl.text((PW / 2, PH / 2), text, font=f, fill=color + (alpha,), anchor="mm",
            stroke_width=10, stroke_fill=(0, 0, 0, alpha))
    p.alpha_composite(lay)
    dg = ImageDraw.Draw(g)
    dg.text((PW / 2, PH / 2), text, font=f, fill=color + (int(alpha * 0.5),), anchor="mm")


def person(d, x, y_feet, h, col, head_up=1.0, look=0.0, eyes=True, tilt_back=0.0):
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
            d.ellipse([ex + sx * hr - er, ey - er, ex + sx * hr + er, ey + er], fill=(10, 16, 28))
    return hx, hy, hr


PCOL = [(150, 170, 205), (120, 190, 200), (175, 160, 205), (140, 185, 170),
        (195, 172, 160), (130, 160, 215), (185, 190, 140)]


# ---------------------------------------------------------------- 各シーン
def sc_countdown(img, p, g, lt, fi, s):
    d = ImageDraw.Draw(p)
    dg = ImageDraw.Draw(g)
    # 警告ストライプ
    off = (lt * 120) % 60
    for yy in (52, PH - 34):
        for i in range(-2, PW // 30 + 3):
            x = i * 60 - off
            d.polygon([(x, yy), (x + 30, yy), (x + 60, yy + 28), (x + 30, yy + 28)], fill=RED + (200,))
    # スマホ
    k = clamp(lt / 5)
    amp = 2 + k * k * 18
    rnd = random.Random(fi)
    sx = rnd.uniform(-amp, amp)
    sy = rnd.uniform(-amp, amp) * 0.5
    cx, cy = PW / 2 + sx, PH / 2 + 15 + sy
    pw, ph = 270, 500
    d.rounded_rectangle([cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2], radius=44, fill=(14, 30, 48, 255),
                        outline=WHT + (255,), width=9)
    d.rounded_rectangle([cx - pw / 2 + 20, cy - ph / 2 + 50, cx + pw / 2 - 20, cy + ph / 2 - 50], radius=16,
                        fill=(20, 70, 90, 255))
    d.rounded_rectangle([cx - 40, cy - ph / 2 + 18, cx + 40, cy - ph / 2 + 30], radius=6, fill=(60, 80, 100, 255))
    dg.rounded_rectangle([cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2], radius=44, outline=CY + (200,), width=8)
    # カウント
    n = max(1, 5 - int(lt))
    pop = ease_back((lt % 1) / 0.25)
    size = int(330 * (0.6 + 0.4 * pop))
    d.text((cx, cy), str(n), font=F(size), fill=RED + (255,), anchor="mm", stroke_width=12, stroke_fill=WHT + (255,))
    dg.text((cx, cy), str(n), font=F(size), fill=RED + (255,), anchor="mm")
    return sx, sy


def draw_title_top(img, t):
    d = ImageDraw.Draw(img)
    draw_text(d, (CX, 250), "もしも5秒後に", F(70), CY, stroke=9, anchor="mm")
    draw_text(d, (CX, 345), "世界中のスマホが消えたら？", F(68), WHT, stroke=10, anchor="mm")


def sc_lost(img, p, g, lt, fi, s):
    d = ImageDraw.Draw(p)
    cx, cy = PW / 2, PH / 2 + 10
    pw, ph = 270, 500
    # 点線のスマホ（消えた跡）
    seg = 22
    pts = []
    for i in range(0, int(pw), seg):
        pts.append(((cx - pw / 2 + i, cy - ph / 2), (cx - pw / 2 + i + 11, cy - ph / 2)))
        pts.append(((cx - pw / 2 + i, cy + ph / 2), (cx - pw / 2 + i + 11, cy + ph / 2)))
    for i in range(0, int(ph), seg):
        pts.append(((cx - pw / 2, cy - ph / 2 + i), (cx - pw / 2, cy - ph / 2 + i + 11)))
        pts.append(((cx + pw / 2, cy - ph / 2 + i), (cx + pw / 2, cy - ph / 2 + i + 11)))
    for a, b in pts:
        d.line([a, b], fill=(120, 140, 160, 255), width=6)
    if (fi // 8) % 2 == 0:
        d.text((cx, cy), "LOST", font=F(110, "mono"), fill=RED + (255,), anchor="mm")
        ImageDraw.Draw(g).text((cx, cy), "LOST", font=F(110, "mono"), fill=RED + (200,), anchor="mm")
    return 0, 0


def sc_title(img, p, g, lt, fi, s):
    d = ImageDraw.Draw(p)
    dg = ImageDraw.Draw(g)
    dur = s["end"] - s["start"]
    cx, cy, r = PW / 2, 330, 230
    rot = lt * 0.9
    dg.ellipse([cx - r, cy - r, cx + r, cy + r], outline=CY + (230,), width=5)
    for i in range(1, 6):  # 緯線
        yy = cy - r + 2 * r * i / 6
        w = math.sqrt(max(0, r * r - (yy - cy) ** 2))
        d.line([cx - w, yy, cx + w, yy], fill=CY_DIM + (255,), width=2)
    for i in range(6):  # 経線
        ph_ = rot + i * math.pi / 6
        w = abs(math.cos(ph_)) * r
        d.ellipse([cx - w, cy - r, cx + w, cy + r], outline=CY_DIM + (255,), width=2)
    rnd = random.Random(7)
    for i in range(140):
        lat = math.asin(rnd.uniform(-1, 1))
        lon = rnd.uniform(0, 2 * math.pi)
        z = math.cos(lat) * math.cos(lon + rot)
        if z < 0:
            continue
        x = cx + r * math.cos(lat) * math.sin(lon + rot)
        y = cy - r * math.sin(lat)
        alive = rnd.random() > clamp(lt / (dur * 0.8))
        col = (YEL if alive else (60, 70, 80))
        rr = 5 if alive else 3
        (dg if alive else d).ellipse([x - rr, y - rr, x + rr, y + rr], fill=col + (255,))
    draw_text(d, (cx, 610), "SIMULATION START", F(46, "mono"), WHT + (255,), anchor="mm")
    bw = 600
    d.rectangle([cx - bw / 2, 660, cx + bw / 2, 690], outline=CY + (255,), width=3)
    d.rectangle([cx - bw / 2 + 6, 666, cx - bw / 2 + 6 + (bw - 12) * clamp(lt / (dur * 0.9)), 684], fill=CY + (255,))
    return 0, 0


def sc_train(img, p, g, lt, fi, s):
    d = ImageDraw.Draw(p)
    cs = cap_times(s)
    d.rectangle([20, 56, PW - 20, PH - 20], fill=(16, 28, 46, 255))
    # 窓と流れる街
    sky = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sky)
    ds.rectangle([0, 0, PW, 300], fill=(28, 58, 92, 255))
    off = (lt * 420) % 900
    rnd = random.Random(3)
    blds = [(rnd.randint(40, 110), rnd.randint(60, 190)) for _ in range(30)]
    for rep in (0, 1, 2):
        x = -off + rep * 900
        for bw, bh in blds:
            ds.rectangle([x, 260 - bh, x + bw - 8, 300], fill=(12, 28, 48, 255))
            x += bw
            if x > rep * 900 + 900 - off:
                break
    mask = Image.new("L", (PW, PH), 0)
    dm = ImageDraw.Draw(mask)
    for x0 in (50, 330, 610):
        dm.rounded_rectangle([x0, 90, x0 + 240, 270], radius=18, fill=255)
    p.paste(sky, (0, 0), mask)
    for x0 in (50, 330, 610):
        d.rounded_rectangle([x0, 90, x0 + 240, 270], radius=18, outline=(70, 100, 130, 255), width=5)
    for x0 in range(90, PW - 40, 110):  # つり革
        d.line([x0, 56, x0, 80], fill=(90, 110, 130, 255), width=4)
        d.ellipse([x0 - 12, 80, x0 + 12, 104], outline=(90, 110, 130, 255), width=4)
    # 座席
    d.rounded_rectangle([40, 430, PW - 40, 560], radius=20, fill=(24, 84, 104, 255))
    d.rectangle([40, 555, PW - 40, 600], fill=(18, 64, 80, 255))
    up = ease_back((lt - cs[2]) / 0.18) if lt >= cs[2] else 0.0
    view = lt >= cs[4]           # 窓の外を見上げる
    awk = cs[3] <= lt < cs[4]
    look = 0.0
    if view:
        pulse = 0.6 + 0.4 * math.sin((lt - cs[4]) * 5)
        dgw = ImageDraw.Draw(g)
        for x0 in (50, 330, 610):
            dgw.rounded_rectangle([x0, 90, x0 + 240, 270], radius=18, outline=CY + (int(255 * pulse),), width=8)
    if awk:
        ph_ = (lt - cs[3]) * 2.2
        look = 1.0 if (int(ph_) % 2 == 0) else -1.0
    for i in range(6):
        x = 115 + i * 134
        tb = ease_out((lt - cs[4] - i * 0.06) / 0.3) * 0.9 if view else 0.0
        hx, hy, hr = person(d, x, 560, 260, PCOL[i] + (255,), head_up=up, look=look, tilt_back=tb)
        if up < 0.5:  # うつむいて手元を見る（スマホはもう無い）
            d.ellipse([x + 14, 470, x + 40, 496], fill=PCOL[i] + (255,))
        if lt >= cs[2] and lt < cs[2] + 0.6:
            d.text((hx + hr * 1.2, hy - hr * 1.4), "!", font=F(54), fill=YEL + (255,), anchor="mm",
                   stroke_width=5, stroke_fill=INK + (255,))
        if awk:
            k = lt - cs[3] - i * 0.08
            if k > 0:
                bx, by = hx, hy - hr * 2.3
                d.rounded_rectangle([bx - 46, by - 26, bx + 46, by + 26], radius=20, fill=WHT + (255,))
                dots = min(3, int(k / 0.15) + 1)
                d.text((bx, by - 4), "・" * dots, font=F(30), fill=INK + (255,), anchor="mm")
            if i in (1, 4) and k > 0.3:
                sx_, sy_ = hx + hr * 1.05, hy - hr * 0.3 + (k * 30) % 20
                d.ellipse([sx_ - 8, sy_ - 4, sx_ + 8, sy_ + 16], fill=(120, 200, 255, 255))
    return 0, 0


def sc_register(img, p, g, lt, fi, s):
    d = ImageDraw.Draw(p)
    dg = ImageDraw.Draw(g)
    cs = cap_times(s)
    d.rectangle([20, 56, PW - 20, PH - 20], fill=(18, 30, 48, 255))
    for x in range(40, PW - 40, 90):  # 棚
        d.rectangle([x, 80, x + 70, 300], fill=(28, 46, 68, 255))
        for yy in range(100, 290, 46):
            d.rectangle([x + 8, yy, x + 62, yy + 30], fill=(40 + (x * 7) % 60, 70, 90 + (yy % 50), 255))
    # カウンター
    d.rectangle([560, 480, PW - 20, PH - 20], fill=(30, 54, 78, 255))
    d.line([560, 480, PW - 20, 480], fill=CY + (255,), width=5)
    d.rounded_rectangle([700, 330, 860, 480], radius=12, fill=(40, 60, 84, 255))
    err = lt >= cs[1] + 0.3
    d.rectangle([716, 346, 844, 420], fill=(RED if err else CY_DIM) + (255,))
    d.text((780, 383), "ERROR" if err else "PAY", font=F(30, "mono"), fill=WHT + (255,), anchor="mm")
    # QR
    qx, qy, qs = 585, 360, 100
    d.rectangle([qx - 8, qy - 8, qx + qs + 8, qy + qs + 8], fill=WHT + (255,))
    rnd = random.Random(11)
    cell = qs / 9
    for i in range(9):
        for j in range(9):
            if rnd.random() < 0.5 or (i < 3 and j < 3) or (i > 5 and j < 3) or (i < 3 and j > 5):
                d.rectangle([qx + i * cell, qy + j * cell, qx + (i + 1) * cell, qy + (j + 1) * cell], fill=INK + (255,))
    if lt >= cs[1]:
        k = ease_back((lt - cs[1]) / 0.2)
        r = 90 * k
        c = (qx + qs / 2, qy + qs / 2)
        for a, b in [((-1, -1), (1, 1)), ((-1, 1), (1, -1))]:
            dg.line([c[0] + a[0] * r, c[1] + a[1] * r, c[0] + b[0] * r, c[1] + b[1] * r], fill=RED + (255,), width=22)
    # 行列
    n = min(6, 1 + int(lt * 1.4))
    for i in range(n):
        tgt = 470 - i * 92
        appear = i / 1.4
        x = tgt - 260 * (1 - ease_out((lt - appear) / 0.35)) if i > 0 else tgt
        hx, hy, hr = person(d, x, PH - 40, 330, PCOL[i % 7] + (255,), look=1.0)
        if i == 0 and lt >= cs[2]:
            k = ease_back((lt - cs[2]) / 0.25)
            bx, by = hx + 10, hy - 120 * k
            d.rectangle([bx - 70, by - 36, bx + 70, by + 36], fill=(220, 200, 90, 255), outline=(120, 100, 20, 255), width=4)
            d.text((bx, by), "¥", font=F(52), fill=(90, 70, 10, 255), anchor="mm")
            dg.rectangle([bx - 70, by - 36, bx + 70, by + 36], outline=YEL + (220,), width=6)
        if i == 0 and lt >= cs[3]:
            k = ease_back((lt - cs[3]) / 0.25)
            cx_, cy_ = hx, hy - 210
            w_ = 60 * k
            d.polygon([(cx_ - w_, cy_ + 30), (cx_ - w_, cy_ - 20), (cx_ - w_ / 2, cy_ + 5), (cx_, cy_ - 34),
                       (cx_ + w_ / 2, cy_ + 5), (cx_ + w_, cy_ - 20), (cx_ + w_, cy_ + 30)], fill=YEL + (255,))
            dg.polygon([(cx_ - w_, cy_ + 30), (cx_, cy_ - 34), (cx_ + w_, cy_ + 30)], fill=YEL + (160,))
        elif i > 0 and lt >= cs[3]:
            d.ellipse([hx + hr, hy - 10, hx + hr + 14, hy + 12], fill=(120, 200, 255, 255))
    return 0, 0


def sc_meet(img, p, g, lt, fi, s):
    d = ImageDraw.Draw(p)
    dg = ImageDraw.Draw(g)
    cs = cap_times(s)
    d.rectangle([20, 56, PW - 20, PH - 20], fill=(16, 26, 44, 255))
    d.rectangle([20, 620, PW - 20, PH - 20], fill=(26, 40, 58, 255))
    # 駅の時計（時間が早送り）
    cx, cy, r = PW / 2, 230, 130
    d.rectangle([cx - 10, cy + r, cx + 10, 620], fill=(60, 80, 100, 255))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(230, 236, 245, 255), outline=(60, 80, 100, 255), width=10)
    for i in range(12):
        a = i * math.pi / 6
        d.line([cx + math.sin(a) * r * 0.78, cy - math.cos(a) * r * 0.78, cx + math.sin(a) * r * 0.9,
                cy - math.cos(a) * r * 0.9], fill=INK + (255,), width=6)
    am = lt * 2 * math.pi * 1.3
    ah = am / 12 + 1.0
    d.line([cx, cy, cx + math.sin(ah) * r * 0.5, cy - math.cos(ah) * r * 0.5], fill=INK + (255,), width=12)
    d.line([cx, cy, cx + math.sin(am) * r * 0.8, cy - math.cos(am) * r * 0.8], fill=RED + (255,), width=7)
    dg.ellipse([cx - r, cy - r, cx + r, cy + r], outline=CY + (160,), width=6)
    n = 3 + (lt >= cs[3]) * 2 + (lt >= cs[4]) * 2
    xs = [140, 320, 600, 760, 230, 680, 450]
    for i in range(n):
        x = xs[i]
        look = math.sin(lt * 2.4 + i * 1.7)
        hx, hy, hr = person(d, x, 680, 300, PCOL[i] + (255,), look=look)
        qk = lt - cs[1] - i * 0.15
        if qk > 0:
            sc_ = ease_back(qk / 0.25)
            d.text((hx + 34, hy - hr * 2.0), "?", font=F(int(64 * sc_)), fill=YEL + (255,), anchor="mm",
                   stroke_width=6, stroke_fill=INK + (255,))
    if lt >= cs[2]:  # 連絡できない
        k = ease_back((lt - cs[2]) / 0.25)
        bx, by, br = 760, 150, 70 * k
        d.ellipse([bx - br, by - br, bx + br, by + br], fill=(30, 10, 16, 255), outline=RED + (255,), width=8)
        d.rounded_rectangle([bx - br * 0.3, by - br * 0.55, bx + br * 0.3, by + br * 0.55], radius=8,
                            outline=WHT + (255,), width=5)
        d.line([bx - br * 0.7, by - br * 0.7, bx + br * 0.7, by + br * 0.7], fill=RED + (255,), width=10)
    return 0, 0


HIDDEN_T = None


def sc_login(img, p, g, lt, fi, s):
    d = ImageDraw.Draw(p)
    cs = cap_times(s)
    bx0, by0, bx1, by1 = 70, 80, PW - 70, PH - 50
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=18, fill=(230, 236, 245, 255))
    d.rounded_rectangle([bx0, by0, bx1, by0 + 50], radius=18, fill=(190, 200, 215, 255))
    d.rectangle([bx0, by0 + 30, bx1, by0 + 50], fill=(190, 200, 215, 255))
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([bx0 + 22 + i * 34, by0 + 14, bx0 + 44 + i * 34, by0 + 36], fill=c + (255,))
    draw_text(d, (PW / 2, 200), "ログイン", F(56), (20, 30, 50, 255), anchor="mm")
    draw_text(d, (PW / 2, 270), "認証コードを入力してください", F(32, "bold"), (60, 70, 90, 255), anchor="mm")
    fail = lt >= cs[1] + 0.5
    shake = math.sin(lt * 60) * 12 if fail and lt < cs[1] + 0.9 else 0
    for i in range(6):
        x = PW / 2 - 6 * 50 + i * 100 + shake
        d.rounded_rectangle([x + 8, 320, x + 88, 420], radius=12, fill=WHT + (255,),
                            outline=(RED if fail else (120, 140, 170)) + (255,), width=5)
        if not fail:
            d.text((x + 48, 370), "?", font=F(44), fill=(170, 180, 200, 255), anchor="mm")
    if fail:
        draw_text(d, (PW / 2, 470), "コードが届きません", F(38), RED + (255,), anchor="mm")
    else:
        draw_text(d, (PW / 2, 470), "SMSでコードを送信しました", F(30, "bold"), (90, 100, 120, 255), anchor="mm")
        a = lt * 8
        for k in range(8):
            aa = a + k * math.pi / 4
            c = int(90 + 140 * (k / 8))
            d.ellipse([PW / 2 + math.cos(aa) * 34 - 6, 560 + math.sin(aa) * 34 - 6,
                       PW / 2 + math.cos(aa) * 34 + 6, 560 + math.sin(aa) * 34 + 6], fill=(c, c, c + 10, 255))
    # エラーが増殖
    if lt >= cs[2]:
        k = lt - cs[2]
        n = min(28, int(k * 6 + k * k * 4))
        rnd = random.Random(5)
        for i in range(n):
            x = rnd.uniform(-20, PW - 360)
            y = rnd.uniform(60, PH - 170)
            d.rectangle([x + 8, y + 8, x + 368, y + 168], fill=(0, 0, 0, 120))
            d.rectangle([x, y, x + 360, y + 160], fill=(36, 40, 52, 255), outline=(80, 90, 110, 255), width=3)
            d.rectangle([x, y, x + 360, y + 40], fill=RED + (255,))
            draw_text(d, (x + 14, y + 4), "ERROR", F(28, "mono"), WHT + (255,))
            draw_text(d, (x + 180, y + 100), "ログインできません", F(30, "bold"), WHT + (255,), anchor="mm")
    return 0, 0


def draw_hidden(img):
    """一時停止しないと読めない隠しメッセージ"""
    lay = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    x0, y0, x1, y1 = 110, 190, PW - 110, 560
    d.rectangle([x0, y0, x1, y1], fill=(255, 225, 77, 255), outline=INK + (255,), width=6)
    d.rectangle([x0, y0, x1, y0 + 64], fill=INK + (255,))
    draw_text(d, (PW / 2, y0 + 32), "隠しメッセージ", F(38), YEL + (255,), anchor="mm")
    draw_text(d, (PW / 2, y0 + 140), "見つけた人は", F(56), INK + (255,), anchor="mm")
    draw_text(d, (PW / 2, y0 + 230), "コメントに『圏外』", F(62), INK + (255,), anchor="mm")
    draw_text(d, (PW / 2, y0 + 310), "とだけ書いて", F(44, "bold"), INK + (255,), anchor="mm")
    img.alpha_composite(lay, (PX, PY))


def sc_map(img, p, g, lt, fi, s):
    d = ImageDraw.Draw(p)
    dg = ImageDraw.Draw(g)
    cs = cap_times(s)
    d.rectangle([20, 56, PW - 20, PH - 20], fill=(20, 28, 42, 255))
    sx0, sx1 = 70, PW - 70
    d.rectangle([sx0, 120, sx1, 680], fill=(52, 38, 30, 255))
    d.rounded_rectangle([PW / 2 - 170, 70, PW / 2 + 170, 124], radius=10, fill=CY_DIM + (255,))
    draw_text(d, (PW / 2, 97), "地図・ガイド", F(34), WHT + (255,), anchor="mm")
    rnd = random.Random(21)
    maps = []
    for si, sy in enumerate((300, 480, 660)):
        d.rectangle([sx0 + 10, sy, sx1 - 10, sy + 16], fill=(90, 66, 48, 255))
        x = sx0 + 20
        while x < sx1 - 60:
            if 270 < x < 600 and si < 2:
                maps.append((x, sy))
                x += 110
                continue
            bw = rnd.randint(26, 48)
            bh = rnd.randint(110, 160)
            col = (rnd.randint(60, 160), rnd.randint(60, 140), rnd.randint(80, 170), 255)
            d.rectangle([x, sy - bh, x + bw - 4, sy], fill=col)
            x += bw
    vanish0 = cs[1] + 0.3
    for i, (x, sy) in enumerate(maps):
        tv = vanish0 + i * 0.08
        if lt < tv:
            d.rectangle([x, sy - 150, x + 96, sy], fill=(225, 230, 210, 255), outline=(90, 110, 90, 255), width=3)
            for k in range(1, 3):
                d.line([x + 32 * k, sy - 150, x + 32 * k, sy], fill=(150, 160, 140, 255), width=2)
            d.line([x + 10, sy - 110, x + 50, sy - 80, x + 86, sy - 120], fill=(80, 150, 220, 255), width=5)
            d.ellipse([x + 54, sy - 64, x + 74, sy - 44], fill=RED + (255,))
        elif lt < tv + 0.4:
            k = (lt - tv) / 0.4
            r2 = random.Random(i)
            for _ in range(10):
                ang = r2.uniform(0, 2 * math.pi)
                dist = 90 * ease_out(k)
                px_, py_ = x + 48 + math.cos(ang) * dist, sy - 75 + math.sin(ang) * dist
                sz = 10 * (1 - k)
                dg.rectangle([px_ - sz, py_ - sz, px_ + sz, py_ + sz], fill=CY + (255,))
    t_sold = vanish0 + len(maps) * 0.08 + 0.25
    if lt >= t_sold:
        k = ease_back((lt - t_sold) / 0.2)
        lay = Image.new("RGBA", (560, 200), (0, 0, 0, 0))
        dl = ImageDraw.Draw(lay)
        dl.rounded_rectangle([6, 6, 554, 194], radius=20, outline=RED + (255,), width=14)
        dl.text((280, 100), "SOLD OUT", font=F(110, "mono"), fill=RED + (255,), anchor="mm")
        lay = lay.rotate(12, expand=True, resample=Image.BICUBIC)
        sc_ = 1 + 1.5 * (1 - k)
        lay = lay.resize((int(lay.width * sc_), int(lay.height * sc_)), Image.BILINEAR)
        p.alpha_composite(lay, (int(PW / 2 - lay.width / 2), int(380 - lay.height / 2)))
    return 0, 0


def sc_sky(img, p, g, lt, fi, s):
    cs = cap_times(s)
    arr = np.zeros((PH, PW, 4), np.uint8)
    y = np.linspace(0, 1, PH)[:, None]
    top = np.array([12, 22, 66])
    mid = np.array([70, 70, 140])
    bot = np.array([255, 150, 100])
    col = np.where(y < 0.55, top + (mid - top) * (y / 0.55), mid + (bot - mid) * ((y - 0.55) / 0.45))
    arr[:, :, :3] = np.broadcast_to(col[:, None, :], (PH, PW, 3)).astype(np.uint8)
    arr[:, :, 3] = 255
    sky = Image.fromarray(arr, "RGBA")
    mask = Image.new("L", (PW, PH), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, PW - 1, PH - 1], radius=22, fill=255)
    p.paste(sky, (0, 0), mask)
    d = ImageDraw.Draw(p)
    dg = ImageDraw.Draw(g)
    rnd = random.Random(31)
    for i in range(70):
        x, y_ = rnd.uniform(20, PW - 20), rnd.uniform(60, 380)
        tw = 0.5 + 0.5 * math.sin(lt * rnd.uniform(2, 5) + i)
        r = rnd.uniform(1.5, 3.5) * (0.6 + 0.6 * tw)
        d.ellipse([x - r, y_ - r, x + r, y_ + r], fill=(255, 255, 255, int(120 + 135 * tw)))
    if lt >= cs[2]:  # 流れ星
        k = clamp((lt - cs[2]) / 0.6)
        x, y_ = 150 + 520 * k, 90 + 160 * k
        dg.line([x - 140, y_ - 44, x, y_], fill=(255, 255, 255, int(255 * (1 - k))), width=5)
    d.ellipse([640, 120, 740, 220], fill=(250, 245, 220, 255))
    dg.ellipse([640, 120, 740, 220], fill=(250, 245, 220, 140))
    rnd = random.Random(8)
    x = 20
    while x < PW - 20:
        bw, bh = rnd.randint(60, 130), rnd.randint(90, 240)
        d.rectangle([x, PH - 20 - bh, x + bw, PH - 20], fill=(10, 14, 30, 255))
        for wy in range(PH - bh, PH - 40, 34):
            for wx in range(x + 12, x + bw - 16, 26):
                if rnd.random() < 0.3:
                    d.rectangle([wx, wy, wx + 10, wy + 14], fill=(255, 210, 120, 255))
        x += bw + 6
    for i, x in enumerate((240, 450, 660)):
        tb = clamp((lt - 0.3 - i * 0.2) / 0.8)
        person(d, x, PH - 20, 300, (6, 8, 18, 255), head_up=1.0, eyes=False, tilt_back=tb)
    return 0, 0


def sc_question(img, p, g, lt, fi, s):
    d = ImageDraw.Draw(p)
    dg = ImageDraw.Draw(g)
    cs = cap_times(s)
    # ダイヤルパッド
    keys = "123456789*0#"
    rnd = random.Random(int(lt * 6))
    hot = rnd.randrange(12)
    for i, k in enumerate(keys):
        cx, cy = 130 + (i % 3) * 110, 170 + (i // 3) * 125
        on = (i == hot)
        d.ellipse([cx - 46, cy - 46, cx + 46, cy + 46], fill=((40, 90, 110) if on else (22, 40, 60)) + (255,),
                  outline=CY_DIM + (255,), width=3)
        d.text((cx, cy), k, font=F(48, "mono"), fill=WHT + (255,), anchor="mm")
        if on:
            dg.ellipse([cx - 46, cy - 46, cx + 46, cy + 46], outline=CY + (255,), width=6)
    # 電話番号表示
    l11 = s["lines"][1]["start"] - s["start"]
    d.rounded_rectangle([440, 90, PW - 40, 220], radius=14, fill=(4, 10, 20, 255), outline=CY + (255,), width=3)
    r2 = random.Random(int(lt * 20))
    num = "090-" + "".join(r2.choice("0123456789") for _ in range(4)) + "-" + \
          "".join(r2.choice("0123456789?") for _ in range(4))
    d.text(((440 + PW - 40) / 2, 155), num, font=F(50, "mono"), fill=CY + (255,), anchor="mm")
    if lt >= l11:
        labels = ["父", "母", "きょうだい"]
        for i, lab in enumerate(labels):
            k = ease_out((lt - cs[3] - i * 0.15) / 0.25) if lt >= cs[3] else 0
            if k <= 0:
                continue
            y = 250 + i * 112
            x = 440 + (1 - k) * 200
            d.rounded_rectangle([x, y, PW - 40, y + 98], radius=14, fill=(20, 34, 54, 255))
            d.ellipse([x + 18, y + 18, x + 80, y + 80], fill=PCOL[i] + (255,))
            draw_text(d, (x + 98, y + 8), lab, F(30, "bold"), WHT + (255,))
            draw_text(d, (x + 98, y + 48), "???-????-????", F(34, "mono"), RED + (255,))
    if lt >= cs[4]:
        k = ease_back((lt - cs[4]) / 0.3)
        pul = 1 + 0.05 * math.sin(lt * 8)
        d.text((PW / 2, PH - 72), "あなたは何人？", font=F(int(60 * k * pul)), fill=YEL + (255,), anchor="mm",
               stroke_width=8, stroke_fill=INK + (255,))
    return 0, 0


def sc_vote(img, p, g, lt, fi, s):
    d = ImageDraw.Draw(p)
    dg = ImageDraw.Draw(g)
    cs = cap_times(s)
    l13 = s["lines"][1]["start"] - s["start"]
    if lt < l13:
        k = ease_back(lt / 0.3)
        cx, cy = PW / 2, 330
        w, h = 330 * k, 190 * k
        d.rounded_rectangle([cx - w, cy - h, cx + w, cy + h], radius=int(50 * k + 1), fill=WHT + (255,))
        d.polygon([(cx - 80 * k, cy + h - 4), (cx - 150 * k, cy + h + 90 * k), (cx + 10 * k, cy + h - 4)], fill=WHT + (255,))
        dots = int(lt * 3) % 4
        d.text((cx, cy - 40 * k), "コメント", font=F(int(80 * k) + 1), fill=INK + (255,), anchor="mm")
        d.text((cx, cy + 70 * k), "●" * dots + "○" * (3 - dots), font=F(int(48 * k) + 1), fill=(90, 100, 120, 255),
               anchor="mm")
        if lt >= cs[1]:
            draw_text(d, (PW / 2, 650), "NEXT ▶ SIMULATION No.002", F(40, "mono"), CY + (255,), anchor="mm")
        return 0, 0
    # A / B カード
    for idx, (x0, letter, col, t0) in enumerate([(40, "A", CY, cs[3]), (PW / 2 + 10, "B", YEL, cs[4])]):
        if lt < t0:
            continue
        k = ease_back((lt - t0) / 0.3)
        y0 = 90 + (1 - k) * 300
        x1 = x0 + PW / 2 - 50
        d.rounded_rectangle([x0, y0, x1, y0 + 520], radius=26, fill=(16, 28, 46, 255), outline=col + (255,), width=6)
        dg.rounded_rectangle([x0, y0, x1, y0 + 520], radius=26, outline=col + (200,), width=6)
        mx = (x0 + x1) / 2
        d.ellipse([mx - 60, y0 + 30, mx + 60, y0 + 150], fill=col + (255,))
        d.text((mx, y0 + 88), letter, font=F(90, "mono"), fill=INK + (255,), anchor="mm")
        cy = y0 + 270
        if letter == "A":
            bob = math.sin(lt * 3) * 18
            d.ellipse([mx - 90, cy - 90 + bob, mx + 90, cy + 90 + bob], fill=(70, 120, 200, 255))
            d.arc([mx - 150, cy - 40 + bob, mx + 150, cy + 40 + bob], 200, 340, fill=WHT + (255,), width=6)
            d.text((mx, cy + bob), "1/2", font=F(66, "mono"), fill=WHT + (255,), anchor="mm")
            draw_text(d, (mx, y0 + 420), "重力が", F(46), WHT + (255,), anchor="mm")
            draw_text(d, (mx, y0 + 475), "半分", F(58), col + (255,), anchor="mm")
        else:
            rot = lt * 0.8
            for i in range(12):
                a = rot + i * math.pi / 6
                d.line([mx + math.cos(a) * 100, cy + math.sin(a) * 100, mx + math.cos(a) * 130,
                        cy + math.sin(a) * 130], fill=YEL + (255,), width=10)
            d.ellipse([mx - 80, cy - 80, mx + 80, cy + 80], fill=(255, 190, 60, 255))
            d.text((mx, cy), "24h", font=F(56, "mono"), fill=INK + (255,), anchor="mm")
            draw_text(d, (mx, y0 + 420), "24時間", F(46), WHT + (255,), anchor="mm")
            draw_text(d, (mx, y0 + 475), "夜が来ない", F(52), col + (255,), anchor="mm")
    if len(cs) > 5 and lt >= cs[5]:  # 投票を促す帯
        k = ease_back((lt - cs[5]) / 0.25)
        pul = 1 + 0.04 * math.sin(lt * 7)
        bh = 64 * k
        d.rounded_rectangle([60, PH - 40 - bh, PW - 60, PH - 40 + bh * 0.1], radius=16, fill=RED + (255,))
        d.text((PW / 2, PH - 40 - bh * 0.45), "▼ コメントで投票 ▼", font=F(max(1, int(44 * k * pul))),
               fill=WHT + (255,), anchor="mm")
    return 0, 0


def sc_loop(img, p, g, lt, fi, s):
    d = ImageDraw.Draw(p)
    dg = ImageDraw.Draw(g)
    cs = cap_times(s)
    rnd = random.Random(fi)
    for _ in range(260):
        x, y = rnd.uniform(20, PW - 20), rnd.uniform(60, PH - 20)
        c = rnd.randint(30, 90)
        d.rectangle([x, y, x + 6, y + 6], fill=(c, c + 10, c + 20, 255))
    if lt < cs[3]:
        mx = PW / 2 + math.sin(lt * 1.6) * 260
        my = PH / 2 + math.cos(lt * 2.3) * 140
        dg.ellipse([mx - 90, my - 90, mx + 90, my + 90], outline=CY + (255,), width=12)
        dg.line([mx + 64, my + 64, mx + 150, my + 150], fill=CY + (255,), width=20)
        draw_text(d, (PW / 2, 120), "HIDDEN MESSAGE: 1", F(44, "mono"), YEL + (255,), anchor="mm")
        draw_text(d, (PW / 2, PH - 90), "一時停止して探せ", F(48), WHT + (255,), anchor="mm")
    else:
        k = lt - cs[3]
        for i in range(6):  # 巻き戻しのトラッキング線
            y = (i * 140 + k * 900) % PH
            d.rectangle([0, y, PW, y + 18], fill=(255, 255, 255, 60))
        if (fi // 6) % 2 == 0:
            d.text((PW / 2, PH / 2), "◀◀", font=F(200), fill=WHT + (255,), anchor="mm")
            dg.text((PW / 2, PH / 2), "◀◀", font=F(200), fill=CY + (180,), anchor="mm")
    return 0, 0


SCENE_FN = {
    "countdown": sc_countdown, "title": sc_title, "train": sc_train, "register": sc_register,
    "meet": sc_meet, "login": sc_login, "map": sc_map, "sky": sc_sky, "question": sc_question,
    "vote": sc_vote, "loop": sc_loop,
}
STAMP = {"train": "+10秒", "register": "+3分", "meet": "+1時間", "login": "+1日", "map": "+1週間",
         "sky": "+1ヶ月"}


# ---------------------------------------------------------------- 1フレーム
def render_countdown_like(t, fi):
    """カウントダウン画面（冒頭とループ末尾で共用）"""
    img = BG.copy().convert("RGBA")
    draw_title_top(img, t)
    p, g = panel_base(), Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    dx, dy = sc_countdown(img, p, g, t, fi, SCENE_BY["countdown"])
    panel_frame(p, g, "countdown", fi)
    compose_panel(img, p, g)
    return img


def render_frame(fi):
    t = fi / FPS
    s = scene_at(t)
    lt = t - s["start"]
    gl = 0.0
    power_on = SCENE_BY["blackout_after"]["lines"][0]["caps"][-1]["start"]
    loop_tail = TOTAL - 0.30

    if s["scene"] == "countdown":
        img = render_countdown_like(t, fi)
        if t > 3.0:
            gl = 0.15 * (math.sin(t * 23) > 0.7) + clamp((t - 4.4) / 0.6) * 0.5
    elif s["scene"] == "blackout_after" and t < TL.BLACK_START:
        img = render_countdown_like(4.99, fi)
        k = (t - TL.COUNTDOWN_END) / (TL.BLACK_START - TL.COUNTDOWN_END)
        if k < 0.2:
            img = Image.new("RGBA", (W, H), WHT + (255,))
        gl = 1.0
    elif s["scene"] == "blackout_after" and t < power_on + 0.25:
        img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
        d = ImageDraw.Draw(img)
        if t >= power_on:  # ブラウン管が点く
            k = (t - power_on) / 0.25
            hh = max(4, int(H * ease_out(k) ** 2 / 2))
            d.rectangle([0, H / 2 - hh, W, H / 2 + hh], fill=(200, 240, 255, 255))
        elif (fi // 12) % 2 == 0:
            draw_text(d, (W / 2, 820), "NO SIGNAL", F(40, "mono"), (90, 90, 90), anchor="mm")
    elif t >= loop_tail:
        img = render_countdown_like(0.0, fi)
        gl = 0.9 * (1 - (t - loop_tail) / 0.30)
    else:
        img = BG.copy().convert("RGBA")
        draw_hud(img, t, fi)
        p, g = panel_base(), Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
        fn = SCENE_FN.get(s["scene"], sc_lost)
        dx, dy = fn(img, p, g, lt, fi, s)
        if s["scene"] in STAMP:
            stamp(p, g, STAMP[s["scene"]], lt)
        panel_frame(p, g, s["scene"], fi)
        compose_panel(img, p, g, dx, dy)
        if s["scene"] == "login" and HIDDEN[0] <= fi < HIDDEN[1]:
            draw_hidden(img)
        if lt < 0.12 and s["scene"] != "blackout_after":
            gl = 0.5 * (1 - lt / 0.12)
        if s["scene"] == "blackout_after":
            gl = max(gl, 0.6 * (1 - (t - power_on - 0.25) / 0.3))
        if s["scene"] == "loop":
            gl = max(gl, 0.1 + 0.5 * clamp((lt - 2) / 3) * (math.sin(t * 17) > 0.3))
    draw_telop(img, t)
    arr = np.asarray(img.convert("RGB"))
    arr = glitch(arr, gl, fi)
    arr = (arr.astype(np.float32) * MASK).astype(np.uint8)
    return arr


def hidden_frames():
    s = SCENE_BY["login"]
    cs = cap_times(s)
    t = s["start"] + cs[3] + 0.35
    f0 = int(round(t * FPS))
    return (f0, f0 + 5)  # 5フレーム ≒ 0.17秒


HIDDEN = hidden_frames()


def init():
    global BG, MASK
    BG = make_bg()
    MASK = make_finish_mask()


def render_segment(args):
    idx, f0, f1 = args
    init()
    out = os.path.join(BUILD, f"seg_{idx:02d}.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
           "-crf", "17", "-pix_fmt", "yuv420p", out]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fi in range(f0, f1):
        pr.stdin.write(render_frame(fi).tobytes())
    pr.stdin.close()
    pr.wait()
    return out


def main():
    os.makedirs(BUILD, exist_ok=True)
    if "--stills" in sys.argv:
        init()
        os.makedirs(os.path.join(BUILD, "stills"), exist_ok=True)
        ts = [float(x) for x in sys.argv[sys.argv.index("--stills") + 1:]] or \
             [0.5, 3.2, 5.1, 6.5, 7.9, 9.8, 10.9, 13.5, 15.5, 18.5, 20.5, 25, 27.6, 30.5, 35,
              38, 42, 46, 49, 54, 57, 60.5, 61.6]
        for t in ts:
            Image.fromarray(render_frame(int(t * FPS))).save(
                os.path.join(BUILD, "stills", f"t{t:05.1f}.png"))
        fi = HIDDEN[0]
        Image.fromarray(render_frame(fi)).save(os.path.join(BUILD, "stills", "hidden.png"))
        print("hidden frames", HIDDEN, "t=", HIDDEN[0] / FPS)
        return
    nseg = 4
    bounds = [round(NFR * i / nseg) for i in range(nseg + 1)]
    with Pool(nseg) as pool:
        segs = pool.map(render_segment, [(i, bounds[i], bounds[i + 1]) for i in range(nseg)])
    lst = os.path.join(BUILD, "segs.txt")
    with open(lst, "w") as f:
        for sname in segs:
            f.write(f"file '{sname}'\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                    "-c", "copy", os.path.join(BUILD, "video_noaudio.mp4")], check=True)
    print("frames", NFR, "duration", TOTAL)


if __name__ == "__main__":
    main()
