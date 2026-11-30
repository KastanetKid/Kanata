# -*- coding: utf-8 -*-
"""共通シーン・フレーム合成・mp4 書き出し。"""
import importlib.util
import math
import os
import random
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw

from . import core as C
from . import timeline as TL
from .core import (A, CY, CY_DIM, INK, PH, PW, RED, WHT, YEL, F, clamp, draw_text, ease_back, ease_out)


# ---------------------------------------------------------------- 共通シーン
def sc_countdown(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    off = (lt * 120) % 60
    for yy in (52, PH - 34):
        for i in range(-2, PW // 30 + 3):
            x = i * 60 - off
            d.polygon([(x, yy), (x + 30, yy), (x + 60, yy + 28), (x + 30, yy + 28)], fill=A(RED, 200))
    k = clamp(lt / 5)
    amp = 2 + k * k * 18
    rnd = random.Random(fi)
    sx, sy = rnd.uniform(-amp, amp), rnd.uniform(-amp, amp) * 0.5
    cx, cy = PW / 2 + sx, PH / 2 + 15 + sy
    C.EP.countdown_icon(d, dg, cx, cy, lt)
    n = max(1, 5 - int(lt))
    pop = ease_back((lt % 1) / 0.25)
    size = int(330 * (0.6 + 0.4 * pop))
    d.text((cx, cy), str(n), font=F(size), fill=A(RED), anchor="mm", stroke_width=12, stroke_fill=A(WHT))
    dg.text((cx, cy), str(n), font=F(size), fill=A(RED), anchor="mm")
    return 0, 0


def draw_title_top(img):
    d = ImageDraw.Draw(img)
    draw_text(d, (C.CX, 250), C.EP.TITLE1, F(70), CY, stroke=9, anchor="mm")
    t2 = C.EP.TITLE2
    size = 68
    while F(size).getlength(t2) > 900:
        size -= 2
    draw_text(d, (C.CX, 345), t2, F(size), WHT, stroke=10, anchor="mm")


def sc_title(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    dur = s["end"] - s["start"]
    cx, cy, r = PW / 2, 330, 230
    rot = lt * 0.9
    dg.ellipse([cx - r, cy - r, cx + r, cy + r], outline=A(CY, 230), width=5)
    for i in range(1, 6):
        yy = cy - r + 2 * r * i / 6
        w = math.sqrt(max(0, r * r - (yy - cy) ** 2))
        d.line([cx - w, yy, cx + w, yy], fill=A(CY_DIM), width=2)
    for i in range(6):
        w = abs(math.cos(rot + i * math.pi / 6)) * r
        d.ellipse([cx - w, cy - r, cx + w, cy + r], outline=A(CY_DIM), width=2)
    draw_text(d, (cx, 610), "SIMULATION START", F(46, "mono"), A(WHT), anchor="mm")
    bw = 600
    d.rectangle([cx - bw / 2, 660, cx + bw / 2, 690], outline=A(CY), width=3)
    d.rectangle([cx - bw / 2 + 6, 666, cx - bw / 2 + 6 + (bw - 12) * clamp(lt / (dur * 0.9)), 684], fill=A(CY))
    return 0, 0


def sc_question(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    if hasattr(C.EP, "question_art"):
        C.EP.question_art(d, dg, lt, s)
        return 0, 0
    pul = 1 + 0.06 * math.sin(lt * 6)
    d.text((PW / 2, PH / 2), "?", font=F(int(420 * pul)), fill=A(YEL), anchor="mm", stroke_width=14, stroke_fill=A(INK))
    dg.text((PW / 2, PH / 2), "?", font=F(int(420 * pul)), fill=A(YEL, 160), anchor="mm")
    return 0, 0


def sc_kit(img, p, g, lt, fi, s):
    """SURVIVAL KIT: その回の世界で役立つ物を3つ（商品名ではなく一般名）"""
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    cs = C.cap_times(s)
    k0 = ease_back(lt / 0.3)
    d.rounded_rectangle([PW / 2 - 300 * k0, 70, PW / 2 + 300 * k0, 150], radius=16, fill=A(YEL))
    if k0 > 0.5:
        d.text((PW / 2, 110), "SURVIVAL KIT", font=F(58, "mono"), fill=A(INK), anchor="mm")
    cw = 262
    for i, (name, icon) in enumerate(C.EP.KIT):
        t0 = cs[C.cap_index(s, name)]
        if lt < t0:
            # まだ伏せてあるカード
            x0 = 40 + i * (cw + 17)
            d.rounded_rectangle([x0, 190, x0 + cw, 640], radius=22, fill=(20, 32, 52, 255), outline=A(CY_DIM), width=4)
            d.text((x0 + cw / 2, 380), "?", font=F(120), fill=A(CY_DIM), anchor="mm")
            continue
        k = ease_back((lt - t0) / 0.3)
        x0 = 40 + i * (cw + 17)
        y0 = 190 + (1 - k) * 60
        d.rounded_rectangle([x0, y0, x0 + cw, y0 + 450], radius=22, fill=(16, 28, 46, 255), outline=A(YEL), width=6)
        dg.rounded_rectangle([x0, y0, x0 + cw, y0 + 450], radius=22, outline=A(YEL, 180), width=6)
        draw_text(d, (x0 + cw / 2, y0 + 34), "ITEM UNLOCKED", F(24, "mono"), A(YEL), anchor="mm")
        icon(d, dg, x0 + cw / 2, y0 + 200, lt - t0)
        # 名前（長ければ2行）
        size = 38
        lines = [name]
        if F(size).getlength(name) > cw - 24:
            mid = len(name) // 2
            lines = [name[:mid], name[mid:]] if "の" not in name else name.split("の", 1)
            if len(lines) == 2 and "の" in name:
                lines[0] += "の"
        for li, ln in enumerate(lines):
            draw_text(d, (x0 + cw / 2, y0 + 360 + li * 46 - (len(lines) - 1) * 23), ln, F(size), A(WHT), anchor="mm")
    return 0, 0


def sc_vote(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    cs = C.cap_times(s)
    ta, tb = cs[C.cap_index(s, "A ")], cs[C.cap_index(s, "B ")]
    if lt < ta:
        k = ease_back(lt / 0.3)
        cx, cy = PW / 2, 330
        w, h = 330 * k, 190 * k
        d.rounded_rectangle([cx - w, cy - h, cx + w, cy + h], radius=int(50 * k + 1), fill=A(WHT))
        d.polygon([(cx - 80 * k, cy + h - 4), (cx - 150 * k, cy + h + 90 * k), (cx + 10 * k, cy + h - 4)], fill=A(WHT))
        dots = int(lt * 3) % 4
        d.text((cx, cy - 40 * k), "コメント", font=F(int(80 * k) + 1), fill=A(INK), anchor="mm")
        d.text((cx, cy + 70 * k), "●" * dots + "○" * (3 - dots), font=F(int(48 * k) + 1), fill=(90, 100, 120, 255), anchor="mm")
        draw_text(d, (PW / 2, 650), f"NEXT ▶ SIMULATION No.{int(C.EP.NO[:3]) + 1:03d}", F(40, "mono"), A(CY), anchor="mm")
        return 0, 0
    for x0, letter, col, t0 in [(40, "A", CY, ta), (PW / 2 + 10, "B", YEL, tb)]:
        if lt < t0:
            continue
        k = ease_back((lt - t0) / 0.3)
        y0 = 90 + (1 - k) * 300
        x1 = x0 + PW / 2 - 50
        d.rounded_rectangle([x0, y0, x1, y0 + 520], radius=26, fill=(16, 28, 46, 255), outline=A(col), width=6)
        dg.rounded_rectangle([x0, y0, x1, y0 + 520], radius=26, outline=A(col, 200), width=6)
        mx = (x0 + x1) / 2
        d.ellipse([mx - 60, y0 + 30, mx + 60, y0 + 150], fill=A(col))
        d.text((mx, y0 + 88), letter, font=F(90, "mono"), fill=A(INK), anchor="mm")
        icon, l1, l2 = C.EP.VOTE[letter]
        icon(d, dg, mx, y0 + 275, lt - t0)
        draw_text(d, (mx, y0 + 420), l1, F(42), A(WHT), anchor="mm")
        draw_text(d, (mx, y0 + 475), l2, F(50), A(col), anchor="mm")
    if lt >= tb + 1.2:  # 投票を促す帯
        k = ease_back((lt - tb - 1.2) / 0.25)
        pul = 1 + 0.04 * math.sin(lt * 7)
        bh = 64 * k
        d.rounded_rectangle([60, PH - 40 - bh, PW - 60, PH - 40 + bh * 0.1], radius=16, fill=A(RED))
        d.text((PW / 2, PH - 40 - bh * 0.45), "▼ コメントで投票 ▼", font=F(int(44 * k * pul)), fill=A(WHT), anchor="mm")
    return 0, 0


def sc_loop(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    cs = C.cap_times(s)
    rnd = random.Random(fi)
    for _ in range(260):
        x, y = rnd.uniform(20, PW - 20), rnd.uniform(60, PH - 20)
        c = rnd.randint(30, 90)
        d.rectangle([x, y, x + 6, y + 6], fill=(c, c + 10, c + 20, 255))
    if lt < cs[-1]:
        mx = PW / 2 + math.sin(lt * 1.6) * 260
        my = PH / 2 + math.cos(lt * 2.3) * 140
        dg.ellipse([mx - 90, my - 90, mx + 90, my + 90], outline=A(CY), width=12)
        dg.line([mx + 64, my + 64, mx + 150, my + 150], fill=A(CY), width=20)
        draw_text(d, (PW / 2, 120), "HIDDEN MESSAGE: 1", F(44, "mono"), A(YEL), anchor="mm")
        draw_text(d, (PW / 2, PH - 90), "一時停止して探せ", F(48), A(WHT), anchor="mm")
    else:
        k = lt - cs[-1]
        for i in range(6):
            y = (i * 140 + k * 900) % PH
            d.rectangle([0, y, PW, y + 18], fill=(255, 255, 255, 60))
        if (fi // 6) % 2 == 0:
            d.text((PW / 2, PH / 2), "◀◀", font=F(200), fill=A(WHT), anchor="mm")
            dg.text((PW / 2, PH / 2), "◀◀", font=F(200), fill=A(CY, 180), anchor="mm")
    return 0, 0


def draw_hidden(img):
    lay = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    x0, y0, x1, y1 = 110, 190, PW - 110, 560
    d.rectangle([x0, y0, x1, y1], fill=A(YEL), outline=A(INK), width=6)
    d.rectangle([x0, y0, x1, y0 + 64], fill=A(INK))
    draw_text(d, (PW / 2, y0 + 32), "隠しメッセージ", F(38), A(YEL), anchor="mm")
    l1, l2, l3 = C.EP.HIDDEN["lines"]
    draw_text(d, (PW / 2, y0 + 140), l1, F(56), A(INK), anchor="mm")
    draw_text(d, (PW / 2, y0 + 230), l2, F(62), A(INK), anchor="mm")
    draw_text(d, (PW / 2, y0 + 310), l3, F(44, "bold"), A(INK), anchor="mm")
    img.alpha_composite(lay, (C.PX, C.PY))


COMMON = {"countdown": sc_countdown, "title": sc_title, "question": sc_question,
          "kit": sc_kit, "vote": sc_vote, "loop": sc_loop}


# ---------------------------------------------------------------- フレーム
def render_countdown_like(t, fi):
    img = C.BG.copy().convert("RGBA")
    draw_title_top(img)
    p, g = C.panel_base(), Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    sc_countdown(img, p, g, t, fi, C.SCENE_BY["countdown"])
    C.panel_frame(p, g, "countdown")
    C.compose_panel(img, p, g)
    return img


def render_frame(fi):
    t = fi / C.FPS
    s = C.scene_at(t)
    lt = t - s["start"]
    gl = 0.0
    loop_tail = C.TOTAL - 0.30
    fns = dict(COMMON)
    fns.update(C.EP.SCENES)
    if s["scene"] == "countdown":
        img = render_countdown_like(t, fi)
        if t > 3.0:
            gl = 0.15 * (math.sin(t * 23) > 0.7) + clamp((t - 4.4) / 0.6) * 0.5
    elif TL.COUNTDOWN_END <= t < TL.COUNTDOWN_END + 0.1:
        img = Image.new("RGBA", (C.W, C.H), A(WHT))
        gl = 0.6
    elif t >= loop_tail:
        img = render_countdown_like(0.0, fi)
        gl = 0.9 * (1 - (t - loop_tail) / 0.30)
    else:
        img = C.BG.copy().convert("RGBA")
        C.draw_hud(img, t, fi)
        p, g = C.panel_base(), Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
        dx, dy = fns[s["scene"]](img, p, g, lt, fi, s) or (0, 0)
        if s["scene"] in C.EP.STAMP:
            C.stamp(p, g, C.EP.STAMP[s["scene"]], lt)
        C.panel_frame(p, g, s["scene"])
        C.compose_panel(img, p, g, dx, dy)
        if C.HIDDEN_FR[0] <= fi < C.HIDDEN_FR[1]:
            draw_hidden(img)
        if lt < 0.12:
            gl = 0.5 * (1 - lt / 0.12)
        if s["scene"] == C.SCENES[1]["scene"]:
            gl = max(gl, 0.6 * (1 - (t - TL.COUNTDOWN_END - 0.1) / 0.4))
        if s["scene"] == "loop":
            gl = max(gl, 0.1 + 0.5 * clamp((lt - 2) / 3) * (math.sin(t * 17) > 0.3))
    if getattr(C.EP, "PR", False):
        C.draw_pr(img)
    C.draw_telop(img, t)
    arr = np.asarray(img.convert("RGB"))
    arr = C.glitch(arr, gl, fi)
    return (arr.astype(np.float32) * C.MASK).astype(np.uint8)


# ---------------------------------------------------------------- 書き出し
def load_episode(ep_dir):
    spec = importlib.util.spec_from_file_location("episode", os.path.join(ep_dir, "episode.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules["episode"] = mod
    spec.loader.exec_module(mod)
    return mod


def _segment(args):
    ep_dir, idx, f0, f1 = args
    ep = load_episode(ep_dir)
    build = os.path.join(ep_dir, "build")
    C.init(ep, os.path.join(build, "voice"))
    out = os.path.join(build, f"seg_{idx:02d}.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{C.W}x{C.H}",
           "-r", str(C.FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", out]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fi in range(f0, f1):
        pr.stdin.write(render_frame(fi).tobytes())
    pr.stdin.close()
    pr.wait()
    return out


def video(ep_dir, nseg=4):
    ep = load_episode(ep_dir)
    build = os.path.join(ep_dir, "build")
    C.init(ep, os.path.join(build, "voice"))
    nfr = C.NFR
    bounds = [round(nfr * i / nseg) for i in range(nseg + 1)]
    with Pool(nseg) as pool:
        segs = pool.map(_segment, [(ep_dir, i, bounds[i], bounds[i + 1]) for i in range(nseg)])
    lst = os.path.join(build, "segs.txt")
    with open(lst, "w") as f:
        for sname in segs:
            f.write(f"file '{sname}'\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
                    os.path.join(build, "video_noaudio.mp4")], check=True)


def stills(ep_dir, times):
    ep = load_episode(ep_dir)
    build = os.path.join(ep_dir, "build")
    C.init(ep, os.path.join(build, "voice"))
    os.makedirs(os.path.join(build, "stills"), exist_ok=True)
    paths = []
    for t in times:
        pth = os.path.join(build, "stills", f"t{t:05.1f}.png")
        Image.fromarray(render_frame(int(t * C.FPS))).save(pth)
        paths.append(pth)
    pth = os.path.join(build, "stills", "hidden.png")
    Image.fromarray(render_frame(C.HIDDEN_FR[0])).save(pth)
    paths.append(pth)
    return paths
