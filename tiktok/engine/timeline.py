# -*- coding: utf-8 -*-
"""音声の実尺からタイムラインを組み立てる（映像と音声の両方が使う）。"""
import json
import os

FPS = 30
COUNTDOWN_END = 5.0      # 5→0 のカウントダウンが終わる瞬間（ここで「起きる」）
L01_START = 0.15
L02_START = 5.45         # 発生直後のセリフ
TAIL = 0.45              # 最後のセリフの後に残す尺（ループのつなぎ）
# シリーズ共通ルール: 尺は「1分を少し超える」。外れたら書き出しを止める
MIN_TOTAL, MAX_TOTAL = 61.0, 66.0


def strip_marks(s):
    return s.replace("[", "").replace("]", "").replace("/", "")


def build(ep, voice_dir, check=True):
    with open(os.path.join(voice_dir, "durations.json")) as f:
        dur = json.load(f)
    items = []
    t = None
    seen_scenes = set()
    for i, ln in enumerate(ep.LINES):
        if i == 0:
            t = L01_START
        elif i == 1:
            t = L02_START
        d = dur[ln["key"]]
        tts = ln["tts"]
        lead = 0.0
        caps = []
        # 時刻を読む冒頭（「10秒後。」など）はテロップを時刻表示にする
        if ln["scene"] in ep.LEAD_CAP and ln["scene"] not in seen_scenes:
            head = tts.split("。")[0] + "。"
            lead = len(head) / len(tts) * d * 0.92
            caps.append(dict(text=ep.LEAD_CAP[ln["scene"]], start=t, style="time"))
        seen_scenes.add(ln["scene"])
        weights = [len(strip_marks(c)) + 2 for c in ln["caps"]]
        tot = sum(weights)
        cur = t + lead
        span = d - lead
        for c, w in zip(ln["caps"], weights):
            caps.append(dict(text=c, start=cur))
            cur += span * w / tot
        items.append(dict(key=ln["key"], scene=ln["scene"], start=t, dur=d,
                          end=t + d, caps=caps, gap=ln["gap"]))
        t = t + d + ln["gap"]
    total = items[-1]["end"] + TAIL
    flat = [c for it in items for c in it["caps"]]
    for a, b in zip(flat, flat[1:]):
        a["end"] = b["start"]
    flat[-1]["end"] = total
    for it in items[:-1]:   # 行の最後のテロップは行末＋間で切る
        it["caps"][-1]["end"] = min(it["caps"][-1]["end"], it["end"] + it["gap"])
    items[0]["caps"][-1]["end"] = COUNTDOWN_END
    scenes = []
    for it in items:
        if scenes and scenes[-1]["scene"] == it["scene"]:
            scenes[-1]["end"] = it["end"] + it["gap"]
            scenes[-1]["lines"].append(it)
        else:
            scenes.append(dict(scene=it["scene"], start=it["start"],
                               end=it["end"] + it["gap"], lines=[it]))
    scenes[0]["start"] = 0.0
    scenes[0]["end"] = COUNTDOWN_END
    scenes[1]["start"] = COUNTDOWN_END
    for a, b in zip(scenes, scenes[1:]):
        a["end"] = b["start"]
    scenes[-1]["end"] = total
    if check and not (MIN_TOTAL <= total <= MAX_TOTAL) and not os.environ.get("ALLOW_ANY_LENGTH"):
        raise SystemExit(f"尺が {total:.2f} 秒です。{MIN_TOTAL}〜{MAX_TOTAL} 秒に収めてください"
                         "（台本の行・間を調整。確認だけなら ALLOW_ANY_LENGTH=1）")
    return dict(items=items, scenes=scenes, caps=flat, total=total,
                nframes=int(round(total * FPS)))


def cap_times(s):
    """シーン内のテロップ開始時刻（シーン先頭からの相対秒）"""
    return [c["start"] - s["start"] for ln in s["lines"] for c in ln["caps"]]


def cap_index(s, text):
    """シーン内で、印を除いた文字列が text を含む最初のテロップ番号"""
    caps = [c for ln in s["lines"] for c in ln["caps"]]
    for i, c in enumerate(caps):
        if text in strip_marks(c["text"]):
            return i
    raise KeyError(text)
