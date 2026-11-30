# -*- coding: utf-8 -*-
"""BGM・効果音を合成し、ナレーションとミックスする。出力: <回>/build/mix.wav

回ごとの設定（エピソードモジュール）:
  CALM_SCENES : ビートを抜いて静かなパッドにするシーン
  TENSE_SCENES: ビートを抜いて時計のチクタクにするシーン
  extra_se(ctx): 任意。回ごとの効果音を足す
"""
import os
import subprocess
import wave

import numpy as np

from . import timeline as TL

SR = 48000
rng = np.random.default_rng(1)


def env(n, a=0.005, r=0.1):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / r)


def put(buf, x, t, gain=1.0):
    i = int(t * SR)
    if i < 0 or i >= len(buf):
        return
    x = np.asarray(x, np.float32)[: len(buf) - i]
    buf[i:i + len(x)] += x * gain


def _filt(x, cutoff, high=False):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    lp = 1 / (1 + (f / cutoff) ** 4)
    X *= (1 - lp) if high else lp
    return np.fft.irfft(X, len(x)).astype(np.float32)


def lowpass(x, c):
    return _filt(x, c)


def highpass(x, c):
    return _filt(x, c, True)


def noise(n):
    return rng.standard_normal(n).astype(np.float32)


# ---- 効果音 ----
def beep(freq=1000, dur=0.09):
    t = np.arange(int(dur * SR)) / SR
    return (np.sign(np.sin(2 * np.pi * freq * t)) * 0.35 + np.sin(2 * np.pi * freq * t) * 0.4) * env(len(t), 0.002, dur / 2.5)


def kick(dur=0.35, f0=130, f1=42):
    t = np.arange(int(dur * SR)) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.04)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), 0.001, 0.12)


def hat(dur=0.05):
    n = int(dur * SR)
    return highpass(noise(n), 7000) * env(n, 0.001, 0.015)


def whoosh(dur=0.45, up=True):
    n = int(dur * SR)
    x = noise(n)
    out = np.zeros(n, np.float32)
    seg = 1024
    for i in range(0, n, seg):
        k = i / n
        c = 300 + (k if up else 1 - k) * 5000
        out[i:i + seg] = lowpass(x[i:i + seg], c)[: len(out[i:i + seg])]
    return out * np.sin(np.linspace(0, np.pi, n)) ** 1.5 * 1.4


def glitch_burst(dur=0.35):
    n = int(dur * SR)
    x = np.round(noise(n) * 3) / 3
    x = np.repeat(x[::6], 6)[:n]
    gate = (np.sin(np.arange(n) / SR * 2 * np.pi * 18) > -0.2).astype(np.float32)
    return x * gate * env(n, 0.001, dur / 2) * 0.6


def impact():
    out = kick(0.8, 160, 30) * 1.2
    g = glitch_burst(0.3) * 0.6
    out[: len(g)] += g
    return out


def chime(notes, step=0.09, dur=0.6):
    out = np.zeros(int((step * len(notes) + dur) * SR), np.float32)
    for i, m in enumerate(notes):
        f = 440 * 2 ** ((m - 69) / 12)
        t = np.arange(int(dur * SR)) / SR
        tone = (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)) * env(len(t), 0.003, 0.25)
        put(out, tone, i * step, 0.35)
    return out


def pop():
    t = np.arange(int(0.08 * SR)) / SR
    f = 600 + 900 * np.exp(-t * 40)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), 0.001, 0.03) * 0.5


def err_beep():
    return np.concatenate([beep(880, 0.06), beep(660, 0.08)]) * 0.5


def rewind(dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 300 + 1600 * (t / dur) + 120 * np.sin(2 * np.pi * 9 * t)
    sq = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.15
    return (sq + highpass(noise(n), 3000) * 0.15) * np.minimum(1, t / 0.1)


# ---- BGM ----
def saw(f, n):
    t = np.arange(n) / SR
    return sum(np.sin(2 * np.pi * f * k * t) / k for k in range(1, 7))


def bass_note(f, dur):
    n = int(dur * SR)
    return saw(f, n) * env(n, 0.004, dur * 0.6) * 0.32


def pad(freqs, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.zeros(n, np.float32)
    for f in freqs:
        for det in (-0.4, 0.0, 0.4):
            x += np.sin(2 * np.pi * (f + det) * t + rng.uniform(0, 6))
    a = np.minimum(1, t / 0.8) * np.minimum(1, np.maximum(0, dur - t) / 0.8)
    return x * a / (len(freqs) * 3) * 0.5


def read_wav(path):
    with wave.open(path) as w:
        assert w.getframerate() == SR, path
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        if w.getnchannels() == 2:
            x = x.reshape(-1, 2).mean(1)
    return x


class Ctx:
    """extra_se から使う道具一式"""

    def __init__(self, tl, se):
        self.tl, self.se = tl, se
        self.SC = {s["scene"]: s for s in tl["scenes"]}

    def caps(self, scene):
        s = self.SC[scene]
        return [c["start"] for ln in s["lines"] for c in ln["caps"]]

    def at(self, scene, text):
        s = self.SC[scene]
        return s["start"] + TL.cap_times(s)[TL.cap_index(s, text)]

    def put(self, x, t, gain=1.0):
        put(self.se, x, t, gain)


def run(ep, build_dir):
    tl = TL.build(ep, os.path.join(build_dir, "voice"))
    total = tl["total"]
    N = int(total * SR) + SR
    SC = {s["scene"]: s for s in tl["scenes"]}
    voice = np.zeros(N, np.float32)
    for it in tl["items"]:
        put(voice, read_wav(os.path.join(build_dir, "voice", it["key"] + ".wav")), it["start"])
    se = np.zeros(N, np.float32)
    for i in range(5):
        put(se, beep(1000 if i < 4 else 1400, 0.1), i * 1.0, 0.45)
    put(se, impact(), TL.COUNTDOWN_END, 0.9)
    put(se, whoosh(0.5), TL.COUNTDOWN_END - 0.3, 0.5)
    if "title" in SC:
        put(se, chime([69, 72, 76, 81]), SC["title"]["start"], 0.8)
    for name in ep.TIMELINE:
        t0 = SC[name]["start"]
        put(se, whoosh(0.35), t0 - 0.12, 0.5)
        put(se, kick(0.5, 100, 35), t0 + 0.2, 0.7)
        put(se, glitch_burst(0.08), t0, 0.3)
    ctx = Ctx(tl, se)
    if "kit" in SC:
        for name, _ in ep.KIT:
            t = ctx.at("kit", name)
            put(se, whoosh(0.25), t - 0.1, 0.35)
            put(se, chime([76, 83, 88], 0.05, 0.4), t + 0.05, 0.55)
    if "vote" in SC:
        for k in ("A", "B"):
            t = ctx.at("vote", k + " ")
            put(se, whoosh(0.3), t - 0.1, 0.4)
            put(se, chime([72, 79] if k == "A" else [74, 81], 0.05, 0.4), t, 0.5)
    if "loop" in SC:
        rw = SC["loop"]["lines"][-1]["caps"][-1]["start"]
        put(se, rewind(total - rw - 0.25), rw, 0.7)
    put(se, glitch_burst(0.3), total - 0.3, 0.8)
    hs = SC[ep.HIDDEN["scene"]]
    put(se, glitch_burst(0.12), hs["start"] + TL.cap_times(hs)[ep.HIDDEN["cap"]] + ep.HIDDEN["offset"], 0.35)
    if hasattr(ep, "extra_se"):
        ep.extra_se(ctx)

    # ---- BGM ----
    drums = np.zeros(N, np.float32)
    bass = np.zeros(N, np.float32)
    pads = np.zeros(N, np.float32)
    for i in range(5):  # 心音
        put(drums, kick(0.3, 90, 40), i * 1.0, 0.9)
        put(drums, kick(0.25, 80, 40), i * 1.0 + 0.22, 0.5)
    n5 = int(5.0 * SR)
    t = np.arange(n5) / SR
    put(pads, (np.sin(2 * np.pi * np.cumsum(55 + 40 * (t / 5) ** 2) / SR) * (t / 5) * 0.25).astype(np.float32), 0.0)
    quiet = [(SC[s]["start"], SC[s]["end"]) for s in getattr(ep, "CALM_SCENES", []) + getattr(ep, "TENSE_SCENES", []) if s in SC]
    beat = 0.5
    roots = getattr(ep, "BASS_ROOTS", [55.0, 43.65, 49.0, 41.2])
    tb = TL.COUNTDOWN_END + 0.5
    k = 0
    while tb < total - 1.0:
        if not any(a - 0.1 <= tb < b for a, b in quiet):
            put(drums, kick(), tb, 0.85)
            put(drums, hat(), tb + beat / 2, 0.35)
            if k % 4 == 2:
                put(drums, highpass(noise(int(0.12 * SR)), 1500) * env(int(0.12 * SR), 0.001, 0.04), tb, 0.35)
            root = roots[(k // 8) % len(roots)]
            for j in range(4):
                put(bass, bass_note(root * (2 if j == 2 else 1), beat / 4 * 0.9), tb + j * beat / 4, 0.8)
        tb += beat
        k += 1
    for s in getattr(ep, "CALM_SCENES", []):
        if s not in SC:
            continue
        s0, s1 = SC[s]["start"], SC[s]["end"]
        put(pads, pad([220, 277.2, 329.6, 440], s1 - s0 + 0.8), s0 - 0.2, 1.0)
        for i, m in enumerate([69, 73, 76, 81, 76, 73, 69, 76, 81, 85, 81, 76]):
            if s0 + 0.3 + i * 0.45 > s1:
                break
            f = 440 * 2 ** ((m - 69) / 12)
            tt = np.arange(int(1.2 * SR)) / SR
            put(pads, np.sin(2 * np.pi * f * tt) * env(len(tt), 0.005, 0.5), s0 + 0.3 + i * 0.45, 0.12)
    for s in getattr(ep, "TENSE_SCENES", []):
        if s not in SC:
            continue
        q0, q1 = SC[s]["start"], SC[s]["end"]
        tt = q0
        while tt < q1:
            put(drums, beep(2400, 0.02), tt, 0.25)
            tt += 0.5
        put(pads, pad([110, 130.8, 164.8], q1 - q0 + 0.5), q0, 1.0)
    bass = lowpass(bass, 900)
    bgm = drums * 0.55 + bass * 0.6 + pads * 0.7
    a = np.abs(voice)
    win = int(0.08 * SR)
    e = np.convolve(a, np.ones(win, np.float32) / win, "same")
    e = np.clip(e / (e.max() + 1e-9) * 4, 0, 1)
    mix = voice + bgm * (1 - 0.55 * e) * 0.55 + se * 0.6
    mix = mix[: int(total * SR)]
    mix = mix / (np.abs(mix).max() + 1e-9) * 0.9
    raw = os.path.join(build_dir, "mix_raw.wav")
    with wave.open(raw, "w") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.stack([mix, mix], 1) * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af", "loudnorm=I=-14:TP=-1.0:LRA=9",
                    "-ar", str(SR), os.path.join(build_dir, "mix.wav")], check=True)
    print(f"audio: {total:.2f}s")
