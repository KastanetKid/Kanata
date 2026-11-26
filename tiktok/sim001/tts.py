# -*- coding: utf-8 -*-
"""台本を読み上げて build/voice/<key>.wav (48kHz mono) と durations.json を作る。

既定: VOICEVOX:玄野武宏（WEB版VOICEVOX API 低速・apiKey不要 / api.tts.quest）
  python3 tts.py                 # VOICEVOX
  python3 tts.py --engine jtalk  # Open JTalk（オフライン）
VOICEVOX の音声は build/vv_cache/ にキャッシュするので、文を変えた行だけ再合成される。
"""
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request

from script import LINES

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "build", "voice")
CACHE = os.path.join(HERE, "build", "vv_cache")

# ---- VOICEVOX ----
VV_API = "https://api.tts.quest/v3/voicevox/synthesis"
VV_SPEAKER = 11          # 玄野武宏（ノーマル）
VV_TEMPO = 1.03          # ほんの少しだけ速く
# VOICEVOX は漢字の方がアクセントが自然なので、ひらがなで書いた時刻を戻す
VV_TEXT_FIX = {
    "ごびょうご": "5秒後", "じゅうびょうご": "10秒後", "さんぷんご": "3分後",
    "いちじかんご": "1時間後", "いっしゅうかんご": "1週間後",
}

# ---- Open JTalk ----
DIC = "/var/lib/mecab/dic/open-jtalk/naist-jdic"
JT_VOICE = "/usr/share/hts-voice/nitech-jp-atr503-m001/nitech_jp_atr503_m001.htsvoice"
JTALK_OPTS = ["-r", "1.3", "-fm", "1.5", "-jf", "0.75", "-a", "0.55"]

TRIM = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03,"
        "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.06,areverse,")
FX_JTALK = (TRIM + "highpass=f=140,lowpass=f=7600,"
            "chorus=0.6:0.9:20|28:0.35|0.25:0.3|0.4:1.8|2.2,"
            "aecho=0.8:0.6:9|17:0.25|0.15,"
            "acompressor=threshold=-20dB:ratio=4:attack=5:release=80,"
            "loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000")
# VOICEVOX は声そのものを活かし、軽く整えるだけ
FX_VV = (TRIM + f"atempo={VV_TEMPO},highpass=f=80,"
         "acompressor=threshold=-18dB:ratio=3:attack=5:release=100,"
         "loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000")


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "sim-video-tts/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def vv_synth(text, speaker, dst):
    key = hashlib.sha1(f"{speaker}:{text}".encode()).hexdigest()[:16]
    cached = os.path.join(CACHE, key + ".wav")
    if not os.path.exists(cached):
        os.makedirs(CACHE, exist_ok=True)
        q = urllib.parse.urlencode({"text": text, "speaker": speaker})
        for _ in range(10):
            d = get_json(f"{VV_API}?{q}")
            if d.get("success"):
                break
            wait = float(d.get("retryAfter", 5)) + 0.5
            time.sleep(wait)
        else:
            raise RuntimeError(f"VOICEVOX API failed: {d}")
        status = d["audioStatusUrl"]
        for _ in range(60):
            st = get_json(status)
            if st.get("isAudioError"):
                raise RuntimeError(f"VOICEVOX synthesis error: {st}")
            if st.get("isAudioReady"):
                break
            time.sleep(1.0)
        req = urllib.request.Request(d["wavDownloadUrl"], headers={"User-Agent": "sim-video-tts/1.0"})
        with urllib.request.urlopen(req, timeout=60) as r, open(cached, "wb") as f:
            f.write(r.read())
        time.sleep(1.5)  # 低速APIなので間隔をあける
    with open(cached, "rb") as a, open(dst, "wb") as b:
        b.write(a.read())


def main():
    engine = "jtalk" if "--engine" in sys.argv and sys.argv[sys.argv.index("--engine") + 1] == "jtalk" else "voicevox"
    os.makedirs(OUT, exist_ok=True)
    durations = {}
    for ln in LINES:
        raw = os.path.join(OUT, ln["key"] + "_raw.wav")
        out = os.path.join(OUT, ln["key"] + ".wav")
        if engine == "jtalk":
            subprocess.run(["open_jtalk", "-x", DIC, "-m", JT_VOICE, "-ow", raw] + JTALK_OPTS,
                           input=ln["tts"].encode("utf-8"), check=True)
            fx = FX_JTALK
        else:
            text = ln.get("vv", ln["tts"])
            for a, b in VV_TEXT_FIX.items():
                text = text.replace(a, b)
            vv_synth(text, ln.get("speaker", VV_SPEAKER), raw)
            fx = FX_VV
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af", fx, "-ac", "1", out], check=True)
        d = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out]).decode().strip())
        durations[ln["key"]] = d
        print(f"{ln['key']} {d:5.2f}s")
    with open(os.path.join(OUT, "durations.json"), "w") as f:
        json.dump(durations, f, indent=1)
    with open(os.path.join(OUT, "engine.txt"), "w") as f:
        f.write(engine)
    total = sum(durations.values()) + sum(l["gap"] for l in LINES)
    print(f"engine={engine} speech+gaps total: {total:.2f}s")


if __name__ == "__main__":
    sys.exit(main())
