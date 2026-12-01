# -*- coding: utf-8 -*-
"""SIMULATION No.002（A版）もしも5秒後に、重力が半分になったら？

前提: 「地球の重力だけ」が半分になる（宇宙全体の重力定数は変わらない）。
数字の根拠（標準大気・水の蒸気圧から計算）:
  富士山頂の気圧 ≒ 635hPa（地上の63%）。地上の気圧が半分(≒507hPa)になると、標高約5,500m相当 → 富士山頂より薄い
  507hPa での水の沸点 ≒ 82℃
  ジャンプの高さ・滞空時間は同じ踏み切り速度なら 2倍（h=v²/2g, t=2v/g）
  制動距離 = v²/(2μg) → 摩擦の効きが半分になり、ブレーキが効き始めてからの距離は約2倍
  月の公転速度 ≒ 1,022m/s、地球の質量が半分のときの脱出速度 ≒ 1,018m/s → 月は離れていく
"""
import math
import random

from PIL import ImageDraw

from engine import core as C
from engine.core import A, CY, CY_DIM, INK, PH, PW, RED, WHT, YEL, F, clamp, draw_text, ease_back, ease_out
from engine.icons import VOTE_NEXT

NO = "002"
TITLE1 = "もしも5秒後に"
TITLE2 = "重力が半分になったら？"

LINES = [
    dict(key="l01", scene="countdown", gap=0.0,
         tts="警告。ごびょうご、地球の重力が、半分になります。",
         caps=["[警告]", "5秒後、地球の", "[重力]が半分になります"]),
    dict(key="l02", scene="scale", gap=0.3,
         tts="その瞬間。あなたの体重も、半分になる。",
         caps=["その瞬間", "あなたの[体重]も", "[半分]になる"]),
    dict(key="l03", scene="title", gap=0.2,
         tts="シミュレーション、開始。",
         caps=["シミュレーション開始"]),
    dict(key="l04", scene="jump", gap=0.3,
         tts="じゅうびょうご。ジャンプすると、いつもの2倍の高さ。空中にいる時間も、2倍になる。",
         caps=["ジャンプすると", "いつもの[2倍]の高さ", "空中にいる時間も[2倍]"]),
    dict(key="l05", scene="air", gap=0.3,
         tts="いっぷんご。少し歩くだけで、息が切れる。気圧が半分になり、空気は、富士山の山頂より薄くなる。",
         caps=["少し歩くだけで/[息が切れる]", "気圧が[半分]になり", "空気は[富士山の山頂]より/薄くなる"]),
    dict(key="l06", scene="cook", gap=0.3,
         tts="いちじかんご。お湯が、およそ80度で沸騰する。カップ麺が、ぬるい。",
         caps=["お湯が[約80℃]で沸騰", "[カップ麺]がぬるい"]),
    dict(key="l07", scene="car", gap=0.3,
         tts="いちにちご。車が、止まれない。ブレーキをかけてから止まるまでの距離が、およそ2倍になる。",
         caps=["車が[止まれない]", "ブレーキをかけてから/止まるまでの距離が", "およそ[2倍]になる"]),
    dict(key="l08", scene="ball", gap=0.3,
         tts="いっしゅうかんご。野球場では、ホームランが止まらない。",
         caps=["野球場では", "[ホームラン]が/止まらない"]),
    dict(key="l09", scene="moon", gap=0.5,
         tts="いっかげつご。夜空の月が、少しずつ小さくなっていく。半分の重力では、月をつなぎとめておけない。",
         caps=["夜空の[月]が", "少しずつ/小さくなっていく", "半分の重力では/月をつなぎとめておけない"]),
    dict(key="l10", scene="question", gap=0.4,
         tts="重力が半分の世界。あなたは、まず何をする？",
         caps=["重力が半分の世界", "あなたは/[まず何をする？]"]),
    dict(key="l11", scene="kit", gap=0.2,
         tts="この世界を生き抜く、サバイバルキット。",
         caps=["この世界を生き抜く", "[サバイバルキット]"]),
    dict(key="l12", scene="kit", gap=0.3,
         tts="携帯用の酸素缶。圧力鍋。そして、すべりにくい靴。",
         caps=["携帯用の酸素缶", "圧力鍋", "すべりにくい靴"]),
    dict(key="l13", scene="vote", gap=0.25,
         tts="ナンバー3のテーマも、コメントで決まる。エーなら、世界中の電気が止まる。ビーなら、地球の自転が止まる。",
         caps=["[No.003]のテーマも/コメントで決まる", "[A] 世界中の/電気が止まる", "[B] 地球の/自転が止まる"]),
    dict(key="l14", scene="loop", gap=0.0,
         tts="なお、この動画にも、隠しメッセージがある。では、もう一度。",
         caps=["この動画にも", "[隠しメッセージ]がある", "では、[もう一度]"]),
]

TIMELINE = ["jump", "air", "cook", "car", "ball", "moon"]
LEAD_CAP = {"jump": "10秒後", "air": "1分後", "cook": "1時間後", "car": "1日後", "ball": "1週間後", "moon": "1ヶ月後"}
STAMP = {"jump": "+10秒", "air": "+1分", "cook": "+1時間", "car": "+1日", "ball": "+1週間", "moon": "+1ヶ月"}
ELAPSED_BASE = {"jump": 10, "air": 60, "cook": 3600, "car": 86400, "ball": 7 * 86400, "moon": 30 * 86400}
CAM = {"countdown": "TARGET: EARTH GRAVITY 9.8 → 4.9", "scale": "CAM 02 / 洗面所", "title": "GLOBAL VIEW",
       "jump": "CAM 05 / 公園", "air": "DATA / 気圧", "cook": "CAM 09 / キッチン", "car": "CAM 14 / 道路",
       "ball": "CAM 33 / 野球場", "moon": "CAM 01 / 夜空", "question": "QUESTION", "kit": "SURVIVAL KIT",
       "vote": "NEXT SIMULATION", "loop": "◀◀ REWIND"}
CALM_SCENES = ["moon"]
TENSE_SCENES = ["question"]
HIDDEN = dict(scene="car", cap=3, offset=0.35, lines=("見つけた人は", "コメントに『ふわっ』", "とだけ書いて"))
PR = False


# ---------------------------------------------------------------- アイコン
def countdown_icon(d, dg, cx, cy, lt):
    r = 190
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(40, 100, 190, 255))
    for ox, oy, rr in [(-60, -50, 70), (50, 60, 55), (80, -80, 35), (-90, 80, 30)]:
        d.ellipse([cx + ox - rr, cy + oy - rr * 0.7, cx + ox + rr, cy + oy + rr * 0.7], fill=(70, 160, 100, 255))
    dg.ellipse([cx - r, cy - r, cx + r, cy + r], outline=A(CY, 200), width=8)
    # 重力の矢印（だんだん短くなる）
    k = 1 - 0.5 * clamp(lt / 5)
    for i in range(8):
        a = i * math.pi / 4
        r1, r2 = r + 30 + 70 * k, r + 25
        x1, y1 = cx + math.cos(a) * r1, cy + math.sin(a) * r1
        x2, y2 = cx + math.cos(a) * r2, cy + math.sin(a) * r2
        d.line([x1, y1, x2, y2], fill=A(YEL), width=8)
        d.polygon([(x2, y2), (x2 - math.cos(a + 0.5) * 18, y2 - math.sin(a + 0.5) * 18),
                   (x2 - math.cos(a - 0.5) * 18, y2 - math.sin(a - 0.5) * 18)], fill=A(YEL))


def icon_oxygen(d, dg, cx, cy, lt):
    d.rounded_rectangle([cx - 45, cy - 80, cx + 45, cy + 100], radius=22, fill=(230, 240, 250, 255))
    d.rectangle([cx - 45, cy - 10, cx + 45, cy + 40], fill=(60, 140, 230, 255))
    d.text((cx, cy + 15), "O2", font=F(40, "mono"), fill=A(WHT), anchor="mm")
    d.ellipse([cx - 40, cy - 140, cx + 40, cy - 70], fill=(140, 200, 240, 255), outline=A(WHT), width=4)
    dg.rounded_rectangle([cx - 45, cy - 80, cx + 45, cy + 100], radius=22, outline=A(CY, 160), width=5)


def icon_cooker(d, dg, cx, cy, lt):
    d.rounded_rectangle([cx - 90, cy - 30, cx + 90, cy + 90], radius=18, fill=(180, 190, 200, 255))
    d.rounded_rectangle([cx - 100, cy - 50, cx + 100, cy - 25], radius=10, fill=(150, 160, 175, 255))
    d.rectangle([cx - 140, cy - 45, cx - 95, cy - 30], fill=(40, 40, 50, 255))
    d.rectangle([cx + 95, cy - 45, cx + 140, cy - 30], fill=(40, 40, 50, 255))
    d.ellipse([cx - 22, cy - 95, cx + 22, cy - 51], fill=A(WHT), outline=(40, 40, 50, 255), width=4)
    a = -math.pi / 2 + 1.2 + 0.2 * math.sin(lt * 6)
    d.line([cx, cy - 73, cx + math.cos(a) * 16, cy - 73 + math.sin(a) * 16], fill=A(RED), width=4)
    for i in range(3):
        k = (lt * 0.8 + i / 3) % 1
        y = cy - 110 - k * 60
        dg.ellipse([cx - 40 + i * 40 - 10, y - 10, cx - 40 + i * 40 + 10, y + 10], fill=(255, 255, 255, int(200 * (1 - k))))


def icon_shoe(d, dg, cx, cy, lt):
    pts = [(cx - 110, cy + 40), (cx - 110, cy - 30), (cx - 60, cy - 40), (cx - 20, cy - 80), (cx + 20, cy - 80),
           (cx + 30, cy - 30), (cx + 110, cy + 5), (cx + 115, cy + 40)]
    d.polygon(pts, fill=(80, 170, 230, 255))
    d.rectangle([cx - 115, cy + 40, cx + 120, cy + 62], fill=(240, 240, 240, 255))
    for i in range(9):
        x = cx - 105 + i * 26
        d.polygon([(x, cy + 62), (x + 13, cy + 78), (x + 26, cy + 62)], fill=(60, 60, 70, 255))
    for i in range(3):
        d.line([cx - 35 + i * 16, cy - 55 + i * 10, cx - 5 + i * 16, cy - 50 + i * 10], fill=A(WHT), width=4)
    dg.line([cx - 115, cy + 80, cx + 120, cy + 80], fill=A(YEL, 200), width=6)


KIT = [("携帯用の酸素缶", icon_oxygen), ("圧力鍋", icon_cooker), ("すべりにくい靴", icon_shoe)]
VOTE = VOTE_NEXT


# ---------------------------------------------------------------- シーン
def sc_scale(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    cs = C.cap_times(s)
    C.fill_bg(d, (22, 32, 50))
    d.rectangle([20, 610, PW - 20, PH - 20], fill=(32, 44, 64, 255))
    # 体重計の表示（60.0 → 30.0）
    k = ease_out((lt - cs[1]) / 1.4) if lt >= cs[1] else 0.0
    kg = 60.0 - 30.0 * k
    d.rounded_rectangle([520, 110, 860, 290], radius=18, fill=(10, 30, 24, 255), outline=(80, 120, 100, 255), width=5)
    d.text((690, 200), f"{kg:4.1f}", font=F(110, "mono"), fill=(120, 255, 170, 255), anchor="mm")
    dg.text((690, 200), f"{kg:4.1f}", font=F(110, "mono"), fill=(120, 255, 170, 120), anchor="mm")
    d.text((840, 270), "kg", font=F(32, "mono"), fill=(120, 255, 170, 255), anchor="rs")
    # 体重計と人（少しふわふわ）
    d.rounded_rectangle([290, 590, 610, 628], radius=10, fill=(225, 232, 240, 255))
    bob = -12 * math.sin(lt * 3.2) * clamp(lt / 0.8) - 8
    C.person(d, 450, 590 + bob, 380, A(PCOL_MAIN), look=0.5)
    # 浮く小物
    rnd = random.Random(4)
    for i in range(6):
        x = rnd.uniform(60, 260) if i % 2 else rnd.uniform(640, 860)
        base = rnd.uniform(380, 560)
        y = base - 30 * clamp(lt / 1.5) - 14 * math.sin(lt * 2 + i)
        col = random.Random(i).choice([(255, 190, 90), (120, 200, 255), (240, 120, 160)])
        if i % 3 == 0:
            d.rounded_rectangle([x - 22, y - 28, x + 22, y + 28], radius=6, fill=A(col))
        else:
            d.ellipse([x - 20, y - 20, x + 20, y + 20], fill=A(col))
    if lt >= cs[2]:
        kk = ease_back((lt - cs[2]) / 0.25)
        d.text((300, 230), "-50%", font=F(int(120 * kk)), fill=A(YEL), anchor="mm", stroke_width=8, stroke_fill=A(INK))
    return 0, 0


PCOL_MAIN = (150, 190, 230)


def sc_jump(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    cs = C.cap_times(s)
    C.fill_bg(d, (24, 40, 62))
    gy = 650
    d.rectangle([20, gy, PW - 20, PH - 20], fill=(40, 70, 60, 255))
    hn, hd = 130, 260
    for y, lab, col in [(gy - hn - 300 * 0.6, "いつも", CY_DIM), (gy - hd - 300 * 0.6, "2倍", YEL)]:
        for x in range(60, PW - 60, 34):
            d.line([x, y, x + 18, y], fill=A(col), width=4)
        C.label(d, (PW - 70, y - 24), lab, 30, col, anchor="rm")

    def hop(period, hmax, phase):
        u = ((lt + phase) % period) / period
        return 4 * u * (1 - u) * hmax

    # いつもの重力（半透明）と今
    h1 = hop(1.1, hn, 0.0)
    h2 = hop(1.1 * 2, hd, 0.0)
    C.person(d, 260, gy - h1, 300, (120, 140, 170, 130), look=0.3)
    C.person(d, 600, gy - h2, 300, A(PCOL_MAIN), look=-0.3)
    C.label(d, (260, gy + 40), "いつもの地球", 30, CY_DIM)
    C.label(d, (600, gy + 40), "重力 1/2", 30, YEL)
    if lt >= cs[3]:
        k = ease_back((lt - cs[3]) / 0.25)
        C.bubble(d, 260, 110, "空中 約0.5秒", int(32 * k) + 1)
        C.bubble(d, 600, 110, "空中 約1秒", int(36 * k) + 1, fg=INK, bg=YEL)
    return 0, 0


def sc_air(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    cs = C.cap_times(s)
    C.fill_bg(d, (16, 26, 44))

    def yh(h):
        return 680 - h * 0.0983

    d.line([110, yh(0), 110, yh(6000)], fill=A(CY_DIM), width=3)
    for h in range(0, 6001, 1000):
        d.line([100, yh(h), 120, yh(h)], fill=A(CY_DIM), width=3)
        draw_text(d, (92, yh(h)), f"{h // 1000}km" if h else "0", F(22, "mono"), A(CY_DIM), anchor="rm")
    d.polygon([(130, yh(0)), (300, yh(3776)), (330, yh(3776)), (530, yh(0))], fill=(70, 80, 120, 255))
    d.polygon([(255, yh(3000)), (300, yh(3776)), (330, yh(3776)), (378, yh(3000)), (340, yh(3150)), (310, yh(2950)), (285, yh(3150))],
              fill=(235, 240, 250, 255))
    C.label(d, (315, yh(3776) - 30), "富士山 山頂 約635hPa", 26, WHT)
    # 気圧計 1013 → 507
    k = ease_out((lt - cs[2]) / 1.2) if lt >= cs[2] else 0.0
    hpa = 1013 - 506 * k
    gx, gy_, r = 715, 330, 110
    d.ellipse([gx - r, gy_ - r, gx + r, gy_ + r], fill=(230, 236, 245, 255), outline=(60, 80, 100, 255), width=8)
    for v in range(0, 1101, 100):
        a = math.radians(225 - 270 * v / 1100)
        d.line([gx + math.cos(a) * r * 0.78, gy_ - math.sin(a) * r * 0.78, gx + math.cos(a) * r * 0.9,
                gy_ - math.sin(a) * r * 0.9], fill=A(INK), width=4)
    a = math.radians(225 - 270 * hpa / 1100)
    d.line([gx, gy_, gx + math.cos(a) * r * 0.75, gy_ - math.sin(a) * r * 0.75], fill=A(RED), width=8)
    d.ellipse([gx - 12, gy_ - 12, gx + 12, gy_ + 12], fill=A(INK))
    d.text((gx, gy_ + 70), f"{hpa:4.0f}hPa", font=F(34, "mono"), fill=A(INK), anchor="mm")
    if lt >= cs[3]:
        kk = ease_out((lt - cs[3]) / 0.4)
        y = yh(5477)
        for x in range(120, int(120 + 760 * kk), 30):
            dg.line([x, y, x + 16, y], fill=A(RED), width=6)
        C.label(d, (880, y + 34), "今の地上の空気 ＝ 標高 約5,500m", 30, RED, anchor="rm")
    if lt >= cs[1]:
        C.person(d, 715, 690, 230, A(PCOL_MAIN), look=0.0)
        if int(lt * 2.5) % 2 == 0:
            C.bubble(d, 715, 480, "ハァ…ハァ…", 28)
    return 0, 0


def sc_cook(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    cs = C.cap_times(s)
    C.fill_bg(d, (26, 32, 46))
    d.rectangle([20, 560, PW - 20, PH - 20], fill=(50, 56, 70, 255))
    # 鍋と泡
    px, py = 300, 470
    d.rounded_rectangle([px - 160, py - 120, px + 160, py + 90], radius=20, fill=(170, 180, 195, 255))
    d.rectangle([px - 210, py - 110, px - 160, py - 90], fill=(40, 40, 50, 255))
    d.rectangle([px + 160, py - 110, px + 210, py - 90], fill=(40, 40, 50, 255))
    d.rectangle([px - 150, py - 110, px + 150, py - 95], fill=(120, 190, 240, 255))
    for i in range(14):
        rr = random.Random(i)
        k = (lt * rr.uniform(0.6, 1.2) + rr.random()) % 1
        x = px - 130 + rr.uniform(0, 260)
        y = py - 100 - k * 30
        r_ = 6 + rr.uniform(0, 10)
        d.ellipse([x - r_, y - r_, x + r_, y + r_], outline=A(WHT), width=3)
    for i in range(4):
        k = (lt * 0.5 + i / 4) % 1
        x = px - 90 + i * 60 + math.sin(lt * 2 + i) * 10
        dg.line([x, py - 140 - k * 160, x + 10, py - 180 - k * 160], fill=(255, 255, 255, int(160 * (1 - k))), width=8)
    d.rectangle([px - 180, py + 90, px + 180, py + 110], fill=(30, 30, 38, 255))
    for i in range(7):
        x = px - 120 + i * 40
        dg.polygon([(x, py + 112), (x + 12, py + 112), (x + 6, py + 112 + 26 + 8 * math.sin(lt * 15 + i))], fill=(80, 160, 255, 220))
    # 温度計
    tx = 570
    d.rounded_rectangle([tx - 22, 110, tx + 22, 520], radius=22, fill=(235, 240, 248, 255))
    d.ellipse([tx - 40, 500, tx + 40, 580], fill=A(RED))
    temp = 20 + 61.7 * ease_out(lt / 1.2)
    top = 520 - (temp / 110) * 400
    d.rectangle([tx - 10, top, tx + 10, 520], fill=A(RED))
    y100 = 520 - (100 / 110) * 400
    for x in range(tx - 30, tx + 120, 20):
        d.line([x, y100, x + 10, y100], fill=A(CY_DIM), width=3)
    C.label(d, (tx + 40, y100), "いつも 100℃", 26, CY_DIM, anchor="lm")
    C.label(d, (tx + 40, top), f"約80℃で沸騰", 34, YEL, anchor="lm")
    # カップ麺
    if lt >= cs[2]:
        k = ease_back((lt - cs[2]) / 0.25)
        cx, cy = 770, 470
        d.polygon([(cx - 70 * k, cy - 80 * k), (cx + 70 * k, cy - 80 * k), (cx + 52 * k, cy + 80 * k), (cx - 52 * k, cy + 80 * k)],
                  fill=(250, 250, 245, 255))
        d.rectangle([cx - 70 * k, cy - 40 * k, cx + 70 * k, cy - 10 * k], fill=A(RED))
        C.bubble(d, cx, cy - 150, "ぬるい…", int(36 * k) + 1)
    return 0, 0


def car_shape(d, x, y, col):
    d.rounded_rectangle([x - 90, y - 40, x + 90, y + 10], radius=14, fill=A(col))
    d.polygon([(x - 50, y - 40), (x - 30, y - 75), (x + 40, y - 75), (x + 60, y - 40)], fill=A(col))
    d.polygon([(x - 38, y - 44), (x - 24, y - 68), (x + 8, y - 68), (x + 8, y - 44)], fill=(180, 220, 255, 255))
    d.polygon([(x + 14, y - 44), (x + 14, y - 68), (x + 36, y - 68), (x + 50, y - 44)], fill=(180, 220, 255, 255))
    for wx in (x - 55, x + 55):
        d.ellipse([wx - 22, y - 10, wx + 22, y + 34], fill=(20, 20, 26, 255))


def sc_car(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    cs = C.cap_times(s)
    C.fill_bg(d, (20, 30, 46))
    lanes = [(250, "いつもの地球", CY_DIM, 1.0), (520, "重力 1/2", YEL, 2.0)]
    bx = 160
    D1 = 280
    tb = cs[1]
    for ly, lab, col, mult in lanes:
        d.rectangle([20, ly - 70, PW - 20, ly + 70], fill=(40, 44, 52, 255))
        for x in range(30, PW - 30, 80):
            d.rectangle([x, ly + 62, x + 40, ly + 68], fill=(200, 200, 200, 255))
        d.line([bx, ly - 70, bx, ly + 70], fill=A(RED), width=5)
        C.label(d, (40, ly - 96), lab, 30, col, anchor="lm")
        D, T = D1 * mult, 1.0 * mult
        v0 = 2 * D / T
        if lt < tb:
            x = bx - v0 * (tb - lt)
        else:
            u = clamp((lt - tb) / T)
            x = bx + D * (1 - (1 - u) ** 2)
            if x - 60 > bx:
                d.rectangle([bx, ly + 18, x - 60, ly + 28], fill=(15, 15, 18, 255))
        car_shape(d, x, ly + 10, (230, 90, 90) if mult > 1 else (120, 170, 230))
        if lt >= cs[3]:
            k = ease_out((lt - cs[3]) / 0.4)
            y = ly - 60
            d.line([bx, y, bx + D * k, y], fill=A(col), width=6)
            d.line([bx, y - 14, bx, y + 14], fill=A(col), width=6)
            d.line([bx + D * k, y - 14, bx + D * k, y + 14], fill=A(col), width=6)
            C.label(d, (bx + D * k / 2, y - 26), "1" if mult == 1 else "約2倍", 32, col)
    C.label(d, (bx, 680), "ここでブレーキ", 28, RED)
    return 0, 0


def sc_ball(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    sky = (30, 50, 90)
    C.fill_bg(d, sky)
    gy = 620
    d.rectangle([20, gy, PW - 20, PH - 20], fill=(50, 130, 70, 255))
    fx = 640
    d.rectangle([fx, gy - 150, fx + 14, gy], fill=(30, 80, 50, 255))
    for i in range(10):
        d.rectangle([fx + 30 + i * 22, gy - 230 + (i % 3) * 10, fx + 46 + i * 22, gy - 150], fill=(60, 70, 100, 255))
    C.person(d, 120, gy, 200, A(PCOL_MAIN), look=1.0)
    # いつもの重力の打球（点線）
    for i in range(40):
        u = i / 40
        x = 150 + u * 380
        y = 540 - 4 * u * (1 - u) * 260
        if i % 2 == 0:
            d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=A(CY_DIM))
    C.label(d, (530, gy + 34), "いつもならここ", 24, CY_DIM)
    period = 1.0
    n = int(lt / period)
    hr = 0
    for j in range(max(0, n - 2), n + 1):
        u = (lt - j * period) / 1.6
        if u < 0:
            continue
        uu = min(u, 1.0)
        pts = []
        for i in range(int(uu * 40) + 1):
            w = i / 40
            pts.append((150 + w * 760, 540 - 4 * w * (1 - w) * 420))
        for a, b in zip(pts, pts[1:]):
            dg.line([a, b], fill=A(YEL, 200), width=4)
        if u < 1:
            x, y = pts[-1]
            d.ellipse([x - 10, y - 10, x + 10, y + 10], fill=A(WHT))
    for j in range(n + 1):
        if (lt - j * period) / 1.6 > (fx - 150) / 760:
            hr += 1
    d.rounded_rectangle([PW - 260, 70, PW - 40, 170], radius=12, fill=(10, 10, 14, 255), outline=A(YEL), width=4)
    d.text((PW - 150, 120), f"HR {hr:3d}", font=F(52, "mono"), fill=A(YEL), anchor="mm")
    if hr and (lt % period) < 0.6:
        d.text((PW / 2, 220), "HOME RUN!", font=F(70, "mono"), fill=A(YEL), anchor="mm", stroke_width=6, stroke_fill=A(INK))
    return 0, 0


def sc_moon(img, p, g, lt, fi, s):
    d, dg = ImageDraw.Draw(p), ImageDraw.Draw(g)
    dur = s["end"] - s["start"]
    C.fill_bg(d, (6, 10, 26))
    rnd = random.Random(31)
    for i in range(80):
        x, y = rnd.uniform(30, PW - 30), rnd.uniform(60, PH - 30)
        tw = 0.5 + 0.5 * math.sin(lt * rnd.uniform(2, 5) + i)
        r = rnd.uniform(1.5, 3.2) * (0.6 + 0.6 * tw)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, int(120 + 135 * tw)))
    # 地球（左下）
    d.ellipse([-180, 520, 260, 960], fill=(40, 100, 190, 255))
    dg.ellipse([-180, 520, 260, 960], outline=A(CY, 180), width=8)
    k = ease_out(lt / dur)
    r = 95 - 65 * k
    mx, my = 520 + 220 * k, 330 - 170 * k
    for i in range(1, 6):  # 軌跡
        kk = max(0, k - i * 0.06)
        x, y = 520 + 220 * kk, 330 - 170 * kk
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(200, 200, 220, 120))
    d.ellipse([mx - r, my - r, mx + r, my + r], fill=(235, 232, 210, 255))
    dg.ellipse([mx - r, my - r, mx + r, my + r], fill=(250, 245, 220, 150))
    C.label(d, (mx - r - 20, my + r + 30), "月", 34, WHT, anchor="mm")
    C.label(d, (PW - 60, 600), "遠ざかる →", 34, YEL, anchor="rm")
    return 0, 0


def question_art(d, dg, lt, s):
    pul = 1 + 0.06 * math.sin(lt * 6)
    d.text((620, 330), "?", font=F(int(360 * pul)), fill=A(YEL), anchor="mm", stroke_width=12, stroke_fill=A(INK))
    dg.text((620, 330), "?", font=F(int(360 * pul)), fill=A(YEL, 160), anchor="mm")
    y = 470 - 60 * math.sin(lt * 1.6)
    C.person(d, 250, y, 300, A(PCOL_MAIN), look=0.6)
    d.line([80, 660, 420, 660], fill=A(CY_DIM), width=4)


SCENES = {"scale": sc_scale, "jump": sc_jump, "air": sc_air, "cook": sc_cook, "car": sc_car,
          "ball": sc_ball, "moon": sc_moon}
