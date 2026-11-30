# -*- coding: utf-8 -*-
"""台本を VOICEVOX（WEB版VOICEVOX API 低速・apiKey不要）で読み上げる。

出力: <回>/build/voice/<key>.wav (48kHz mono) と durations.json
キャッシュ: tiktok/.vv_cache/（同じ文・同じ話者なら再合成しない）
"""
import hashlib
import json
import os
import subprocess
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, ".vv_cache")
VV_API = "https://api.tts.quest/v3/voicevox/synthesis"
VV_SPEAKER = 11          # 玄野武宏（ノーマル）
VV_TEMPO = 1.03
VV_TEXT_FIX = {
    "ごびょうご": "5秒後", "じゅうびょうご": "10秒後", "さんぷんご": "3分後",
    "いちじかんご": "1時間後", "いっしゅうかんご": "1週間後",
}
TRIM = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03,"
        "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.06,areverse,")
FX = (TRIM + f"atempo={VV_TEMPO},highpass=f=80,"
      "acompressor=threshold=-18dB:ratio=3:attack=5:release=100,"
      "loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000")
UA = {"User-Agent": "sim-video-tts/1.0"}


def _get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def synth(text, speaker, dst):
    key = hashlib.sha1(f"{speaker}:{text}".encode()).hexdigest()[:16]
    cached = os.path.join(CACHE, key + ".wav")
    if not os.path.exists(cached):
        os.makedirs(CACHE, exist_ok=True)
        q = urllib.parse.urlencode({"text": text, "speaker": speaker})
        d = {}
        for _ in range(12):
            d = _get_json(f"{VV_API}?{q}")
            if d.get("success"):
                break
            time.sleep(float(d.get("retryAfter", 5)) + 0.5)
        else:
            raise RuntimeError(f"VOICEVOX API failed: {d}")
        for _ in range(90):
            st = _get_json(d["audioStatusUrl"])
            if st.get("isAudioError"):
                raise RuntimeError(f"VOICEVOX synthesis error: {st}")
            if st.get("isAudioReady"):
                break
            time.sleep(1.0)
        with urllib.request.urlopen(urllib.request.Request(d["wavDownloadUrl"], headers=UA), timeout=60) as r:
            data = r.read()
        with open(cached, "wb") as f:
            f.write(data)
        time.sleep(1.5)  # 低速APIなので間隔をあける
    with open(cached, "rb") as a, open(dst, "wb") as b:
        b.write(a.read())


def run(ep, build_dir):
    out_dir = os.path.join(build_dir, "voice")
    os.makedirs(out_dir, exist_ok=True)
    durations = {}
    for ln in ep.LINES:
        raw = os.path.join(out_dir, ln["key"] + "_raw.wav")
        out = os.path.join(out_dir, ln["key"] + ".wav")
        text = ln.get("vv", ln["tts"])
        for a, b in VV_TEXT_FIX.items():
            text = text.replace(a, b)
        synth(text, ln.get("speaker", VV_SPEAKER), raw)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af", FX, "-ac", "1", out], check=True)
        durations[ln["key"]] = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out]).decode().strip())
    with open(os.path.join(out_dir, "durations.json"), "w") as f:
        json.dump(durations, f, indent=1)
    total = sum(durations.values()) + sum(l["gap"] for l in ep.LINES)
    print(f"voice: speech+gaps {total:.2f}s")
