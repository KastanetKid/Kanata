# -*- coding: utf-8 -*-
"""BGM・効果音を合成し、ナレーションとミックスする。出力: build/mix.wav"""
import math
import os
import subprocess
import wave

import numpy as np

import timeline as TL

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
SR = 48000
TLD = TL.build()
TOTAL = TLD["total"]
N = int(TOTAL * SR) + SR
SC = {s["scene"]: s for s in TLD["scenes"]}
rng = np.random.default_rng(1)


def read_wav(path):
    with wave.open(path) as w:
        assert w.getframerate() == SR, path
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        if w.getnchannels() == 2:
            x = x.reshape(-1, 2).mean(1)
    return x


def env(n, a=0.005, r=0.1):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / r)


def put(buf, x, t, gain=1.0):
    i = int(t * SR)
    if i >= len(buf):
        return
    x = x[: len(buf) - i]
    buf[i:i + len(x)] += x * gain


def lowpass(x, cutoff):
    """FFT で簡易ローパス"""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / (1 + (f / cutoff) ** 4)
    return np.fft.irfft(X, len(x)).astype(np.float32)


def highpass(x, cutoff):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 - 1 / (1 + (f / cutoff) ** 4)
    return np.fft.irfft(X, len(x)).astype(np.float32)


# ---- 効果音 ----
def beep(freq=1000, dur=0.09):
    t = np.arange(int(dur * SR)) / SR
    return (np.sign(np.sin(2 * np.pi * freq * t)) * 0.35 + np.sin(2 * np.pi * freq * t) * 0.4) * env(len(t), 0.002, dur / 2.5)


def kick(dur=0.35, f0=130, f1=42):
    t = np.arange(int(dur * SR)) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.04)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * env(len(t), 0.001, 0.12)


def hat(dur=0.05):
    n = int(dur * SR)
    return highpass(rng.standard_normal(n).astype(np.float32), 7000) * env(n, 0.001, 0.015)


def whoosh(dur=0.45, up=True):
    n = int(dur * SR)
    x = rng.standard_normal(n).astype(np.float32)
    out = np.zeros(n, np.float32)
    seg = 1024
    for i in range(0, n, seg):
        k = i / n
        c = 300 + (k if up else 1 - k) * 5000
        out[i:i + seg] = lowpass(x[i:i + seg], c)[: len(out[i:i + seg])]
    shape = np.sin(np.linspace(0, np.pi, n)) ** 1.5
    return out * shape * 1.4


def glitch_burst(dur=0.35):
    n = int(dur * SR)
    x = rng.standard_normal(n).astype(np.float32)
    x = np.round(x * 3) / 3  # ビットクラッシュ
    hold = 6
    x = np.repeat(x[::hold], hold)[:n]
    gate = (np.sin(np.arange(n) / SR * 2 * np.pi * 18) > -0.2).astype(np.float32)
    return x * gate * env(n, 0.001, dur / 2) * 0.6


def power_down(dur=0.7):
    t = np.arange(int(dur * SR)) / SR
    f = 400 * np.exp(-t * 5) + 30
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * (1 - t / dur) * 0.6


def power_on(dur=0.35):
    t = np.arange(int(dur * SR)) / SR
    f = 200 + 3000 * (t / dur) ** 2
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), 0.02, 0.3) * 0.25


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
    noise = highpass(rng.standard_normal(n).astype(np.float32), 3000) * 0.15
    return (sq + noise) * np.minimum(1, t / 0.1)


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
    a = np.minimum(1, t / 0.8) * np.minimum(1, (dur - t) / 0.8)
    return x * a / (len(freqs) * 3) * 0.5


def build_bgm():
    drums = np.zeros(N, np.float32)
    bass = np.zeros(N, np.float32)
    pads = np.zeros(N, np.float32)
    beat = 0.5  # 120BPM
    # カウントダウン: 心音とせり上がるドローン
    for i in range(5):
        put(drums, kick(0.3, 90, 40), i * 1.0, 0.9)
        put(drums, kick(0.25, 80, 40), i * 1.0 + 0.22, 0.5)
    n5 = int(5.0 * SR)
    t = np.arange(n5) / SR
    drone = np.sin(2 * np.pi * np.cumsum(55 + 40 * (t / 5) ** 2) / SR) * (t / 5) * 0.25
    put(pads, drone.astype(np.float32), 0.0)
    # 本編ビート: タイトル〜地図、投票〜ループ
    groove = [(SC["title"]["start"] + 0.6, SC["sky"]["start"]), (SC["vote"]["start"], TOTAL - 1.0)]
    roots = [55.0, 43.65, 49.0, 41.2]  # A F G E
    for g0, g1 in groove:
        tb = g0
        k = 0
        while tb < g1:
            put(drums, kick(), tb, 0.85)
            put(drums, hat(), tb + beat / 2, 0.35)
            if k % 4 == 2:
                put(drums, highpass(rng.standard_normal(int(0.12 * SR)).astype(np.float32), 1500) * env(int(0.12 * SR), 0.001, 0.04), tb, 0.35)
            root = roots[(k // 8) % 4]
            for j in range(4):
                put(bass, bass_note(root * (2 if j == 2 else 1), beat / 4 * 0.9), tb + j * beat / 4, 0.8)
            tb += beat
            k += 1
    # 空のシーン: ビートが抜けて静かなパッド
    s0, s1 = SC["sky"]["start"], SC["question"]["start"]
    put(pads, pad([220, 277.2, 329.6, 440], s1 - s0 + 0.8), s0 - 0.2, 1.0)
    for i, m in enumerate([69, 73, 76, 81, 76, 73, 69, 76, 81, 85]):
        f = 440 * 2 ** ((m - 69) / 12)
        tt = np.arange(int(1.2 * SR)) / SR
        put(pads, (np.sin(2 * np.pi * f * tt) * env(len(tt), 0.005, 0.5)).astype(np.float32), s0 + 0.3 + i * 0.45, 0.12)
    # 質問: 時計のチクタクと緊張パッド
    q0, q1 = SC["question"]["start"], SC["vote"]["start"]
    tt = q0
    while tt < q1:
        put(drums, beep(2400, 0.02), tt, 0.25)
        tt += 0.5
    put(pads, pad([110, 130.8, 164.8], q1 - q0 + 0.5), q0, 1.0)
    bass = lowpass(bass, 900)
    return drums, bass, pads


def main():
    voice = np.zeros(N, np.float32)
    for it in TLD["items"]:
        put(voice, read_wav(os.path.join(BUILD, "voice", it["key"] + ".wav")), it["start"])
    se = np.zeros(N, np.float32)
    for i in range(5):
        put(se, beep(1000 if i < 4 else 1400, 0.1), i * 1.0, 0.45)
    put(se, glitch_burst(0.4), TL.COUNTDOWN_END, 0.9)
    put(se, power_down(), TL.COUNTDOWN_END + 0.05, 0.8)
    power_on_t = SC["blackout_after"]["lines"][0]["caps"][-1]["start"]
    put(se, power_on(), power_on_t, 0.9)
    put(se, chime([69, 72, 76, 81]), SC["title"]["start"], 0.8)
    for name in ("train", "register", "meet", "login", "map", "sky"):
        t0 = SC[name]["start"]
        put(se, whoosh(0.35), t0 - 0.12, 0.5)
        put(se, kick(0.5, 100, 35), t0 + 0.2, 0.7)
        put(se, glitch_burst(0.08), t0, 0.3)
    # シーン内の効果音（描画側のタイミングと同じ計算）
    def cs(name):
        s = SC[name]
        return [c["start"] for ln in s["lines"] for c in ln["caps"]]
    c = cs("train"); put(se, pop(), c[2], 0.6)
    c = cs("register"); put(se, err_beep(), c[1] + 0.3, 0.6); put(se, chime([76, 81, 88], 0.06, 0.4), c[3], 0.6)
    c = cs("meet"); put(se, err_beep(), c[2], 0.5)
    c = cs("login")
    put(se, err_beep(), c[1] + 0.5, 0.6)
    k = 0.0
    last = -1
    while c[2] + k < SC["login"]["end"]:
        n = min(28, int(k * 6 + k * k * 4))
        if n != last and n > 0 and n % 2 == 0:
            put(se, beep(900 + (n % 5) * 80, 0.04), c[2] + k, 0.25)
        last = n
        k += 1 / 30
    c = cs("map")
    v0 = c[1] + 0.3
    for i in range(6):
        put(se, pop(), v0 + i * 0.08, 0.4)
    put(se, kick(0.5, 100, 35), v0 + 6 * 0.08 + 0.25, 0.8)
    c = cs("vote")
    put(se, whoosh(0.3), c[3] - 0.1, 0.4); put(se, chime([72, 79], 0.05, 0.4), c[3], 0.5)
    put(se, whoosh(0.3), c[4] - 0.1, 0.4); put(se, chime([74, 81], 0.05, 0.4), c[4], 0.5)
    c = cs("loop")
    put(se, rewind(TOTAL - c[3] - 0.25), c[3], 0.7)
    put(se, glitch_burst(0.3), TOTAL - 0.3, 0.8)
    # 隠しメッセージの瞬間にだけ小さなノイズ
    hid = cs("login")[3] + 0.35
    put(se, glitch_burst(0.12), hid, 0.35)

    drums, bass, pads = build_bgm()
    bgm = drums * 0.55 + bass * 0.6 + pads * 0.7
    # ダッキング: 声の音量に応じて BGM を下げる
    a = np.abs(voice)
    win = int(0.08 * SR)
    ker = np.ones(win, np.float32) / win
    e = np.convolve(a, ker, "same")
    e = np.clip(e / (e.max() + 1e-9) * 4, 0, 1)
    duck = 1 - 0.55 * e
    mix = voice * 1.0 + bgm * duck * 0.55 + se * 0.6
    # ブラックアウト中は BGM を切る
    b0, b1 = int(TL.BLACK_START * SR), int(power_on_t * SR)
    mix[b0:b1] = voice[b0:b1] + se[b0:b1] * 0.6 + 0.01 * np.sin(2 * np.pi * 50 * np.arange(b1 - b0) / SR)
    mix = mix[: int(TOTAL * SR)]
    mix = mix / (np.abs(mix).max() + 1e-9) * 0.9
    st = np.stack([mix, mix], 1)
    out_raw = os.path.join(BUILD, "mix_raw.wav")
    with wave.open(out_raw, "w") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", out_raw, "-af",
                    "loudnorm=I=-14:TP=-1.0:LRA=9", "-ar", str(SR), os.path.join(BUILD, "mix.wav")], check=True)
    print("audio ok", round(TOTAL, 2))


if __name__ == "__main__":
    main()
