# -*- coding: utf-8 -*-
"""SIMULATION No.002（B版）もしも5秒後に、24時間夜が来なくなったら？

前提: 夜9時に、空が真昼の明るさになり、そのまま24時間続く（仕組みは問わない「もしも」）。
根拠のある部分:
  明るい光は、眠りをうながすホルモン（メラトニン）の分泌を抑える
  夜に気温が下がるのは、日射がなくなり地面や空気が熱を逃がすため → 日が当たり続ければ下がらない
  体内時計のずれは、すぐには戻らない（時差ボケと同じで数日かかる）
"""
import math
import random

from PIL import ImageDraw

from engine import core as C
from engine.core import A, CY, CY_DIM, INK, PH, PW, RED, WHT, YEL, F, clamp, draw_text, ease_back, ease_out
from engine.icons import VOTE_NEXT

NO = "002"
TITLE1 = "もしも5秒後に"
TITLE2 = "24時間、夜が来なくなったら？"

LINES = [
    dict(key="l01", scene="countdown", gap=0.0,
         tts="警告。ごびょうご、この先24時間、夜が来なくなります。",
         caps=["[警告]", "5秒後、この先24時間", "[夜]が来なくなります"]),
    dict(key="l02", scene="dawn", gap=0.3,
         tts="今、外が暗いなら。その空が、一瞬で、真昼になる。",
         caps=["今、外が暗いなら", "その空が[一瞬で]", "[真昼]になる"]),
    dict(key="l03", scene="title", gap=0.2,
         tts="シミュレーション、開始。",
         caps=["シミュレーション開始"]),
    dict(key="l04", scene="street", gap=0.3,
         tts="じゅうびょうご。夜の繁華街が、突然、真昼に。全員が、まぶしそうに、目を細める。",
         caps=["夜の繁華街が/[突然真昼]に", "全員がまぶしそうに/[目を細める]"]),
    dict(key="l05", scene="bedroom", gap=0.3,
         tts="いちじかんご。子どもが、寝ない。カーテンのすき間から、太陽の光。",
         caps=["[子どもが寝ない]", "カーテンのすき間から", "[太陽の光]"]),
    dict(key="l06", scene="sleep", gap=0.3,
         tts="さんじかんご。眠気が、来ない。明るい光は、眠りをうながすホルモンを、抑えてしまう。",
         caps=["[眠気]が来ない", "明るい光は/眠りをうながすホルモンを", "[抑えてしまう]"]),
    dict(key="l07", scene="heat", gap=0.3,
         tts="ごじかんご。午前2時。気温が、下がらない。夜に冷えるはずの空気が、温められ続ける。",
         caps=["[午前2時]", "[気温]が下がらない", "夜に冷えるはずの/空気が", "[温められ続ける]"]),
    dict(key="l08", scene="birds", gap=0.3,
         tts="ろくじかんご。午前3時。鳥たちが、一斉に、鳴き始める。",
         caps=["[午前3時]", "鳥たちが/[一斉に鳴き始める]"]),
    dict(key="l09", scene="back", gap=0.5,
         tts="にじゅうよじかんご。ついに、夜が戻ってくる。でも、体内時計は、すぐには戻らない。",
         caps=["ついに[夜]が戻ってくる", "でも[体内時計]は/すぐには戻らない"]),
    dict(key="l10", scene="question", gap=0.4,
         tts="夜が来ない24時間。あなたは、寝る？それとも、遊び尽くす？",
         caps=["夜が来ない24時間", "あなたは[寝る？]", "それとも[遊び尽くす？]"]),
    dict(key="l11", scene="kit", gap=0.2,
         tts="この世界を生き抜く、サバイバルキット。",
         caps=["この世界を生き抜く", "[サバイバルキット]"]),
    dict(key="l12", scene="kit", gap=0.3,
         tts="遮光カーテン。アイマスク。そして、日焼け止め。",
         caps=["遮光カーテン", "アイマスク", "日焼け止め"]),
    dict(key="l13", scene="vote", gap=0.25,
         tts="ナンバー3のテーマも、コメントで決まる。エーなら、世界中の電気が止まる。ビーなら、地球の自転が止まる。",
         caps=["[No.003]のテーマも/コメントで決まる", "[A] 世界中の/電気が止まる", "[B] 地球の/自転が止まる"]),
    dict(key="l14", scene="loop", gap=0.0,
         tts="なお、この動画にも、隠しメッセージがある。では、もう一度。",
         caps=["この動画にも", "[隠しメッセージ]がある", "では、[もう一度]"]),
]

TIMELINE = ["street", "bedroom", "sleep", "heat", "birds", "back"]
LEAD_CAP = {"street": "10秒後", "bedroom": "1時間後", "sleep": "3時間後", "heat": "5時間後",
            "birds": "6時間後", "back": "24時間後"}
STAMP = {"street": "+10秒", "bedroom": "+1時間", "sleep": "+3時間", "heat": "+5時間", "birds": "+6時間",
         "back": "+24時間"}
ELAPSED_BASE = {"street": 10, "bedroom": 3600, "sleep": 3 * 3600, "heat": 5 * 3600, "birds": 6 * 3600,
                "back": 24 * 3600}
CAM = {"countdown": "TARGET: NIGHT SKY", "dawn": "CAM 04 / 窓の外", "title": "GLOBAL VIEW",
       "street": "CAM 11 / 繁華街 21:00", "bedroom": "CAM 06 / 子ども部屋 22:00", "sleep": "DATA / 体内時計 0:00",
       "heat": "DATA / 気温 2:00", "birds": "CAM 19 / 電線 3:00", "back": "CAM 01 / 夜空 21:00",
       "question": "QUESTION", "kit": "SURVIVAL KIT", "vote": "NEXT SIMULATION", "loop": "◀◀ REWIND"}
CALM_SCENES = ["back"]
TENSE_SCENES = ["question"]
HIDDEN = dict(scene="heat", cap=3, offset=0.35, lines=("見つけた人は", "コメントに『白夜』", "とだけ書いて"))
PR = False
SKY_DAY = (110, 185, 250)
SKY_NIGHT = (10, 14, 40)
PCOL_MAIN = (150, 190, 230)


def lerp(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def sun(d, dg, x, y, r, lt):
    for i in range(12):
        a = lt * 0.5 + i * math.pi / 6
        d.line([x + math.cos(a) * (r + 12), y + math.sin(a) * (r + 12), x + math.cos(a) * (r + 40),
                y + math.sin(a) * (r + 40)], fill=(255, 220, 90, 255), width=8)
    d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 225, 110, 255))
    dg.ellipse([x - r - 20, y - r - 20, x + r + 20, y + r + 20], fill=(255, 230, 120, 170))


def clock_text(d, x, y, txt, size=54):
    w = F(size, "mono").getlength(txt) + 30
    d.rounded_rectangle([x - w / 2, y - size * 0.7, x + w / 2, y + size * 0.7], radius=10, fill=(10, 10, 14, 255),
                        outline=A(RED), width=3)
    d.text((x, y), txt, font=F(size, "mono"), fill=A(RED), anchor="mm")


def skyline(d, base_y, col, seed=8, lit=False):
    rnd = random.Random(seed)
    x = 20
    while x < PW - 20:
        bw, bh = rnd.randint(60, 130), rnd.randint(90, 250)
        d.rectangle([x, base_y - bh, min(PW - 20, x + bw), base_y], fill=A(col))
        if lit:
            for wy in range(base_y - bh + 14, base_y - 20, 32):
                for wx in range(x + 12, min(PW - 30, x + bw - 14), 26):
                    if rnd.random() < 0.35:
                        d.rectangle([wx, wy, wx + 10, wy + 14], fill=(255, 210, 120, 255))
        x += bw + 6


# ---------------------------------------------------------------- アイコン
def countdown_icon(d, dg, cx, cy, lt):
    r = 190
    k = clamp((lt - 3.5) / 1.5)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=A(lerp((14, 20, 60), (90, 150, 220), k)))
    rnd = random.Random(2)
    for i in range(30):
        a, rr = rnd.uniform(0, 2 * math.pi), rnd.uniform(0, r - 20)
        x, y = cx + math.cos(a) * rr, cy + math.sin(a) * rr
        d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(255, 255, 255, int(255 * (1 - k))))
    mx, my = cx - 60, cy - 40
    d.ellipse([mx - 70, my - 70, mx + 70, my + 70], fill=(250, 240, 200, 255))
    d.ellipse([mx - 40, my - 85, mx + 100, my + 55], fill=A(lerp((14, 20, 60), (90, 150, 220), k)))
    dg.ellipse([cx - r, cy - r, cx + r, cy + r], outline=A(CY, 200), width=8)


def icon_curtain(d, dg, cx, cy, lt):
    d.rectangle([cx - 110, cy - 110, cx + 110, cy - 100], fill=(160, 160, 170, 255))
    for side in (-1, 1):
        x0 = cx + side * 8
        x1 = cx + side * 110
        for i in range(5):
            xa = x0 + (x1 - x0) * i / 5
            xb = x0 + (x1 - x0) * (i + 1) / 5
            col = (50, 60, 90, 255) if i % 2 else (40, 48, 76, 255)
            d.rectangle([min(xa, xb), cy - 100, max(xa, xb), cy + 110], fill=col)
    dg.line([cx, cy - 100, cx, cy + 110], fill=(255, 230, 120, 60), width=3)


def icon_mask(d, dg, cx, cy, lt):
    d.line([cx - 140, cy - 10, cx + 140, cy - 10], fill=(60, 60, 80, 255), width=8)
    d.rounded_rectangle([cx - 110, cy - 55, cx + 110, cy + 45], radius=45, fill=(90, 80, 160, 255))
    for sx in (-1, 1):
        x = cx + sx * 48
        d.arc([x - 30, cy - 15, x + 30, cy + 15], 20, 160, fill=A(WHT), width=6)
    d.text((cx + 120, cy - 90), "Zz", font=F(40), fill=A(CY), anchor="mm")


def icon_sunscreen(d, dg, cx, cy, lt):
    d.polygon([(cx - 55, cy - 110), (cx + 55, cy - 110), (cx + 45, cy + 80), (cx - 45, cy + 80)], fill=(250, 250, 245, 255))
    d.rounded_rectangle([cx - 30, cy + 80, cx + 30, cy + 120], radius=8, fill=(255, 150, 60, 255))
    d.rectangle([cx - 55, cy - 60, cx + 52, cy - 10], fill=(255, 190, 60, 255))
    d.text((cx, cy - 35), "SPF", font=F(34, "mono"), fill=A(INK), anchor="mm")
    sun(d, dg, cx + 70, cy - 120, 26, lt)


KIT = [("遮光カーテン", icon_curtain), ("アイマスク", icon_mask), ("日焼け止め", icon_sunscreen)]
VOTE = VOTE_NEXT


# ---------------------------------------------------------------- シーン
def sc_dawn(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    cs = C.cap_times(s)
    k = ease_out((lt - cs[2]) / 0.35) if lt >= cs[2] else 0.0
    C.fill_bg(d, lerp((20, 22, 36), (120, 110, 100), k))
    wx0, wy0, wx1, wy1 = 120, 90, PW - 120, 600
    d.rectangle([wx0, wy0, wx1, wy1], fill=A(lerp(SKY_NIGHT, SKY_DAY, k)))
    rnd = random.Random(3)
    for i in range(40):
        x, y = rnd.uniform(wx0 + 10, wx1 - 10), rnd.uniform(wy0 + 10, wy0 + 260)
        d.ellipse([x - 2.5, y - 2.5, x + 2.5, y + 2.5], fill=(255, 255, 255, int(230 * (1 - k))))
    if k < 0.5:
        d.ellipse([560, 150, 640, 230], fill=(250, 240, 200, int(255 * (1 - 2 * k))))
    else:
        sun(d, dg, 560, 200, 55, lt)
    skyline(d, wy1, lerp((8, 10, 22), (70, 90, 120), k), seed=5, lit=k < 0.5)
    for x in (wx0, (wx0 + wx1) / 2, wx1):
        d.rectangle([x - 10, wy0, x + 10, wy1], fill=(60, 50, 44, 255))
    for y in (wy0, (wy0 + wy1) / 2, wy1):
        d.rectangle([wx0 - 10, y - 10, wx1 + 10, y + 10], fill=(60, 50, 44, 255))
    if 0 < k < 1:
        d.rectangle([20, 56, PW - 20, PH - 20], fill=(255, 255, 255, int(200 * (1 - k))))
    return 0, 0


def sc_street(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    cs = C.cap_times(s)
    C.fill_bg(d, SKY_DAY)
    sun(d, dg, 760, 140, 50, lt)
    d.rectangle([20, 620, PW - 20, PH - 20], fill=(90, 90, 100, 255))
    for x0, w, sign, col in [(40, 200, "居酒屋", (220, 70, 60)), (260, 180, "BAR", (130, 80, 200)),
                             (460, 200, "カラオケ", (230, 120, 40)), (680, 200, "ラーメン", (200, 60, 90))]:
        d.rectangle([x0, 250, x0 + w - 10, 620], fill=(70, 80, 100, 255))
        d.rounded_rectangle([x0 + 10, 280, x0 + w - 20, 340], radius=8, fill=A(col))
        d.text((x0 + (w - 10) / 2, 310), sign, font=F(32), fill=A(WHT), anchor="mm")
        for yy in range(370, 600, 70):
            d.rectangle([x0 + 20, yy, x0 + w - 30, yy + 40], fill=(130, 170, 210, 255))
    sq = lt >= cs[2]
    for i, x in enumerate([140, 330, 540, 740]):
        hx, hy, hr = C.person(d, x, 700, 250, A(C.PCOL[i]), look=0.0, squint=sq)
        if sq:
            d.rounded_rectangle([hx - hr * 1.1, hy - hr * 1.1, hx + hr * 1.1, hy - hr * 0.6], radius=8, fill=A(C.PCOL[i]))
        elif lt >= cs[1] and int(lt * 3 + i) % 3 == 0:
            d.text((hx + hr, hy - hr * 1.6), "!?", font=F(40), fill=A(YEL), anchor="mm", stroke_width=4, stroke_fill=A(INK))
    return 0, 0


def sc_bedroom(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    cs = C.cap_times(s)
    C.fill_bg(d, (40, 44, 70))
    d.rectangle([20, 560, PW - 20, PH - 20], fill=(70, 60, 60, 255))
    # 窓とカーテン（すき間から光）
    d.rectangle([90, 90, 400, 420], fill=A(SKY_DAY))
    d.rectangle([90, 90, 236, 420], fill=(80, 60, 110, 255))
    d.rectangle([254, 90, 400, 420], fill=(80, 60, 110, 255))
    beam = [(236, 90), (254, 90), (640, 600), (520, 620)]
    if lt >= cs[2]:
        pul = 0.75 + 0.25 * math.sin(lt * 4)
        dg.polygon(beam, fill=(255, 230, 140, int(150 * pul)))
        d.polygon(beam, fill=(255, 230, 140, int(90 * pul)))
    else:
        d.polygon(beam, fill=(255, 230, 140, 50))
    # ベッドと子ども
    d.rounded_rectangle([420, 470, 860, 600], radius=16, fill=(200, 210, 230, 255))
    d.rounded_rectangle([430, 440, 540, 490], radius=16, fill=(240, 240, 250, 255))
    up = ease_back((lt - cs[1]) / 0.3) if lt >= cs[1] else 0.0
    hx, hy, hr = C.person(d, 560, 520 - 40 * up, 200, (255, 200, 170, 255), head_up=1.0 if up > 0.5 else 0.6, look=-0.6)
    d.rectangle([520, 480, 860, 560], fill=(120, 170, 230, 255))
    if up > 0.5:
        C.bubble(d, hx + 120, hy - 70, "眠くない！", 34)
    clock_text(d, 740, 120, "22:00")
    return 0, 0


def sc_sleep(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    cs = C.cap_times(s)
    C.fill_bg(d, (18, 26, 46))
    sun(d, dg, 140, 160, 50, lt)
    for i in range(5):
        a = math.radians(20 + i * 8)
        dg.line([190, 190, 190 + math.cos(a) * 260, 190 + math.sin(a) * 260], fill=(255, 230, 140, 90), width=10)
    # 横顔
    d.ellipse([300, 180, 560, 440], fill=A(PCOL_MAIN))
    d.rectangle([380, 420, 470, 560], fill=A(PCOL_MAIN))
    d.polygon([(300, 300), (270, 340), (305, 345)], fill=A(PCOL_MAIN))
    eye_open = int(lt * 2) % 4 != 3
    if eye_open:
        d.ellipse([330, 280, 352, 302], fill=(10, 16, 28, 255))
    else:
        d.line([328, 292, 354, 292], fill=(10, 16, 28, 255), width=5)
    clock_text(d, 750, 110, "0:00")
    # ゲージ
    def bar(y, label_txt, val, col):
        C.label(d, (610, y - 34), label_txt, 28, WHT, anchor="lm")
        d.rounded_rectangle([610, y, 870, y + 40], radius=10, outline=A(col), width=4)
        d.rounded_rectangle([616, y + 6, 616 + 248 * val, y + 34], radius=8, fill=A(col))
    sleepy = 0.15 + 0.05 * math.sin(lt * 3)
    bar(260, "眠気", sleepy, CY)
    mel = 0.85 - 0.7 * ease_out((lt - cs[3]) / 0.8) if lt >= cs[3] else 0.85
    bar(420, "メラトニン", mel, YEL)
    C.label(d, (610, 490), "（眠りをうながすホルモン）", 22, CY_DIM, anchor="lm")
    if lt >= cs[3]:
        k = ease_back((lt - cs[3]) / 0.25)
        d.text((760, 590), "↓ 抑えられる", font=F(int(40 * k) + 1), fill=A(RED), anchor="mm", stroke_width=5, stroke_fill=A(INK))
    return 0, 0


def sc_heat(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    cs = C.cap_times(s)
    C.fill_bg(d, (18, 26, 46))
    clock_text(d, 760, 110, "AM 2:00", 46)
    x0, x1, y0, y1 = 110, 840, 200, 600
    d.line([x0, y1, x1, y1], fill=A(CY_DIM), width=3)
    d.line([x0, y0, x0, y1], fill=A(CY_DIM), width=3)
    hours = ["21", "23", "1", "3", "5"]
    for i, h in enumerate(hours):
        x = x0 + (x1 - x0) * i / (len(hours) - 1)
        draw_text(d, (x, y1 + 26), f"{h}時", F(24, "bold"), A(CY_DIM), anchor="mm")
    C.label(d, (x0 - 10, y0 - 20), "気温", 26, CY_DIM, anchor="lm")
    prog = ease_out((lt - cs[1]) / 2.0) if lt >= cs[1] else 0.0
    n = int(60 * prog)
    usual = [(x0 + (x1 - x0) * i / 60, y0 + 90 + 260 * (i / 60) ** 0.7) for i in range(61)]
    today = [(x0 + (x1 - x0) * i / 60, y0 + 90 + 10 * math.sin(i / 6)) for i in range(61)]
    for i in range(0, n, 2):
        d.line([usual[i], usual[i + 1]], fill=A(CY_DIM), width=5)
    for i in range(n):
        dg.line([today[i], today[i + 1]], fill=A(RED), width=7)
    if n > 50:
        C.label(d, (x1 - 10, usual[-1][1] - 30), "いつもの夜", 28, CY_DIM, anchor="rm")
        C.label(d, (x1 - 10, today[-1][1] - 34), "今夜", 32, RED, anchor="rm")
    return 0, 0


def bird(d, x, y, s_, open_beak, col=(60, 60, 80)):
    d.ellipse([x - 30 * s_, y - 20 * s_, x + 30 * s_, y + 20 * s_], fill=A(col))
    d.ellipse([x + 14 * s_, y - 34 * s_, x + 40 * s_, y - 8 * s_], fill=A(col))
    if open_beak:
        d.polygon([(x + 38 * s_, y - 24 * s_), (x + 58 * s_, y - 30 * s_), (x + 40 * s_, y - 20 * s_), (x + 58 * s_, y - 12 * s_)], fill=(250, 170, 50, 255))
    else:
        d.polygon([(x + 38 * s_, y - 24 * s_), (x + 56 * s_, y - 20 * s_), (x + 38 * s_, y - 16 * s_)], fill=(250, 170, 50, 255))
    d.ellipse([x + 26 * s_, y - 26 * s_, x + 32 * s_, y - 20 * s_], fill=A(WHT))


def sc_birds(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    cs = C.cap_times(s)
    C.fill_bg(d, SKY_DAY)
    sun(d, dg, 140, 150, 45, lt)
    clock_text(d, 740, 120, "AM 3:00")
    d.line([20, 420, PW - 20, 400], fill=(40, 40, 50, 255), width=5)
    sing = lt >= cs[2]
    for i, x in enumerate([160, 300, 440, 580, 720]):
        y = 420 - (x - 20) / (PW - 40) * 20 - 22
        hop = 6 * abs(math.sin(lt * 5 + i)) if sing else 0
        bird(d, x, y - hop, 1.2, sing and int(lt * 6 + i) % 2 == 0)
        if sing:
            k = ((lt * 0.9 + i * 0.37) % 1)
            nx, ny = x + 50 + k * 60, y - 60 - k * 120
            d.text((nx, ny), "♪" if i % 2 else "♫", font=F(44), fill=(255, 255, 255, int(255 * (1 - k))), anchor="mm")
    skyline(d, PH - 20, (70, 90, 120), seed=11)
    return 0, 0


def sc_back(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    cs = C.cap_times(s)
    k = ease_out((lt - cs[1]) / 1.6) if lt >= cs[1] else 0.0
    C.fill_bg(d, lerp(SKY_DAY, (8, 12, 34), k))
    rnd = random.Random(31)
    for i in range(70):
        x, y = rnd.uniform(30, PW - 30), rnd.uniform(60, 420)
        tw = 0.5 + 0.5 * math.sin(lt * rnd.uniform(2, 5) + i)
        r = rnd.uniform(1.5, 3.2) * (0.6 + 0.6 * tw)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, int((120 + 135 * tw) * k)))
    if k < 0.6:
        sun(d, dg, 700, 140 + 300 * k, 50, lt)
    d.ellipse([640, 120, 720, 200], fill=(250, 240, 200, int(255 * k)))
    skyline(d, PH - 20, lerp((70, 90, 120), (8, 10, 22), k), seed=8, lit=k > 0.5)
    for i, x in enumerate((240, 450, 660)):
        hx, hy, hr = C.person(d, x, PH - 20, 280, (6, 8, 18, 255), eyes=False, tilt_back=0.6 * k)
        if lt >= cs[2]:
            kk = ease_back((lt - cs[2] - i * 0.15) / 0.25)
            if kk > 0:
                d.text((hx + 20, hy - hr * 2.2), "?", font=F(int(64 * kk) + 1), fill=A(YEL), anchor="mm", stroke_width=6, stroke_fill=A(INK))
    if lt >= cs[2]:
        cx, cy, r = PW / 2, 240, 80
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(230, 236, 245, 255), outline=(60, 80, 100, 255), width=8)
        a1, a2 = lt * 9, lt * 2.3
        d.line([cx, cy, cx + math.sin(a1) * r * 0.75, cy - math.cos(a1) * r * 0.75], fill=A(RED), width=6)
        d.line([cx, cy, cx + math.sin(a2) * r * 0.5, cy - math.cos(a2) * r * 0.5], fill=A(INK), width=10)
        C.label(d, (cx, cy + r + 34), "体内時計", 30, YEL)
    return 0, 0


def question_art(d, dg, lt, s):
    cs = C.cap_times(s)
    if lt < cs[1]:
        pul = 1 + 0.06 * math.sin(lt * 6)
        d.text((PW / 2, PH / 2), "?", font=F(int(420 * pul)), fill=A(YEL), anchor="mm", stroke_width=14, stroke_fill=A(INK))
        dg.text((PW / 2, PH / 2), "?", font=F(int(420 * pul)), fill=A(YEL, 160), anchor="mm")
        return
    for x0, col, t0, title, kind in [(60, CY, cs[1], "寝る", "sleep"), (PW / 2 + 30, YEL, cs[2], "遊び尽くす", "play")]:
        if lt < t0:
            continue
        k = ease_back((lt - t0) / 0.3)
        y0 = 110 + (1 - k) * 200
        x1 = x0 + PW / 2 - 90
        d.rounded_rectangle([x0, y0, x1, y0 + 520], radius=26, fill=(16, 28, 46, 255), outline=A(col), width=6)
        mx = (x0 + x1) / 2
        if kind == "sleep":
            d.rounded_rectangle([mx - 120, y0 + 220, mx + 120, y0 + 300], radius=30, fill=(230, 235, 250, 255))
            d.text((mx + 60, y0 + 140), "Zzz", font=F(60), fill=A(CY), anchor="mm")
        else:
            d.rounded_rectangle([mx - 130, y0 + 200, mx + 130, y0 + 310], radius=50, fill=(70, 70, 90, 255))
            d.rectangle([mx - 90, y0 + 245, mx - 50, y0 + 260], fill=A(WHT))
            d.rectangle([mx - 77, y0 + 232, mx - 63, y0 + 273], fill=A(WHT))
            d.ellipse([mx + 50, y0 + 230, mx + 72, y0 + 252], fill=A(RED))
            d.ellipse([mx + 80, y0 + 258, mx + 102, y0 + 280], fill=A(YEL))
        draw_text(d, (mx, y0 + 430), title, F(52), A(col), anchor="mm")
    if lt >= cs[2]:
        d.text((PW / 2, 370), "VS", font=F(60, "mono"), fill=A(WHT), anchor="mm", stroke_width=6, stroke_fill=A(INK))


SCENES = {"dawn": sc_dawn, "street": sc_street, "bedroom": sc_bedroom, "sleep": sc_sleep, "heat": sc_heat,
          "birds": sc_birds, "back": sc_back}
