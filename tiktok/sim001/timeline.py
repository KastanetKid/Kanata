# -*- coding: utf-8 -*-
"""音声の実尺からタイムラインを組み立てる（映像と音声の両方が使う）。"""
import json
import os
import re

from script import LINES

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 30

COUNTDOWN_END = 5.0      # 5→0 のカウントダウンが終わる瞬間
BLACK_START = 5.35       # 画面が落ちる
L01_START = 0.15
L02_START = 5.6
TAIL = 0.45              # 最後のセリフの後に残す尺（ループのつなぎ）
# シリーズ共通ルール: 尺は「1分を少し超える」。外れたら書き出しを止める
MIN_TOTAL, MAX_TOTAL = 61.0, 66.0
LEAD_CAP = {"train": "10秒後", "register": "3分後", "meet": "1時間後",
            "login": "1日後", "map": "1週間後", "sky": "1ヶ月後"}


def strip_marks(s):
    return s.replace("[", "").replace("]", "").replace("/", "")


def build():
    with open(os.path.join(HERE, "build", "voice", "durations.json")) as f:
        dur = json.load(f)
    items = []
    t = None
    for i, ln in enumerate(LINES):
        if ln["key"] == "l01":
            t = L01_START
        elif ln["key"] == "l02":
            t = L02_START
        d = dur[ln["key"]]
        # テロップの割り当て: 時刻を読む冒頭（「10秒後。」など）はテロップ化せずスタンプで見せる
        tts = ln["tts"]
        lead = 0.0
        if ln["scene"] in ("train", "register", "meet", "login", "map", "sky"):
            head = tts.split("。")[0] + "。"
            lead = len(head) / len(tts) * d * 0.92
        weights = [len(strip_marks(c)) + 2 for c in ln["caps"]]
        tot = sum(weights)
        caps = []
        if lead:
            caps.append(dict(text=LEAD_CAP[ln["scene"]], start=t, style="time"))
        cur = t + lead
        span = d - lead
        for c, w in zip(ln["caps"], weights):
            caps.append(dict(text=c, start=cur))
            cur += span * w / tot
        items.append(dict(key=ln["key"], scene=ln["scene"], start=t, dur=d,
                          end=t + d, caps=caps, gap=ln["gap"]))
        t = t + d + ln["gap"]
    total = items[-1]["end"] + TAIL
    # 各テロップの終了 = 次のテロップ開始（行の最後は次の行の開始まで）
    flat = [c for it in items for c in it["caps"]]
    for a, b in zip(flat, flat[1:]):
        a["end"] = b["start"]
    flat[-1]["end"] = total
    for it in items[:-1]:   # 行の最後のテロップは行末＋間で切る
        it["caps"][-1]["end"] = min(it["caps"][-1]["end"], it["end"] + it["gap"])
    # l01 のテロップはブラックアウトで切る
    items[0]["caps"][-1]["end"] = BLACK_START
    # シーン区間（同じシーンが続く行はまとめる）
    scenes = []
    for it in items:
        if scenes and scenes[-1]["scene"] == it["scene"]:
            scenes[-1]["end"] = it["end"] + it["gap"]
            scenes[-1]["lines"].append(it)
        else:
            scenes.append(dict(scene=it["scene"], start=it["start"],
                               end=it["end"] + it["gap"], lines=[it]))
    scenes[0]["start"] = 0.0
    scenes[1]["start"] = COUNTDOWN_END  # ブラックアウトは l02 の前から
    scenes[0]["end"] = COUNTDOWN_END
    for a, b in zip(scenes, scenes[1:]):
        a["end"] = b["start"]
    scenes[-1]["end"] = total
    if not (MIN_TOTAL <= total <= MAX_TOTAL) and not os.environ.get("ALLOW_ANY_LENGTH"):
        raise SystemExit(f"尺が {total:.2f} 秒です。{MIN_TOTAL}〜{MAX_TOTAL} 秒に収めてください"
                         "（台本の行・間を調整。確認だけなら ALLOW_ANY_LENGTH=1）")
    return dict(items=items, scenes=scenes, caps=flat, total=total,
                nframes=int(round(total * FPS)))


if __name__ == "__main__":
    tl = build()
    for s in tl["scenes"]:
        print(f'{s["scene"]:15s} {s["start"]:6.2f} - {s["end"]:6.2f}')
    for c in tl["caps"]:
        print(f'   {c["start"]:6.2f}-{c["end"]:6.2f} {c["text"]}')
    print("total", round(tl["total"], 2), "frames", tl["nframes"])
