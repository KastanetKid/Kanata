# -*- coding: utf-8 -*-
"""台本を Open JTalk で読み上げ、「シミュレーター音声」風に加工する。

出力: build/voice/<key>.wav (48kHz mono) と build/voice/durations.json
"""
import json
import os
import subprocess
import sys

from script import LINES

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "build", "voice")
DIC = "/var/lib/mecab/dic/open-jtalk/naist-jdic"
VOICE = "/usr/share/hts-voice/nitech-jp-atr503-m001/nitech_jp_atr503_m001.htsvoice"

# 声の味付け: 少し速く、少し高く、抑揚を弱めて機械っぽく
JTALK_OPTS = ["-r", "1.3", "-fm", "1.5", "-jf", "0.75", "-a", "0.55"]

# 機械音声らしさ: 短い多重エコー + コーラスで「金属っぽい」質感、帯域を少し絞る
FX = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03,"
      "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.06,areverse,"
      "highpass=f=140,lowpass=f=7600,"
      "chorus=0.6:0.9:20|28:0.35|0.25:0.3|0.4:1.8|2.2,"
      "aecho=0.8:0.6:9|17:0.25|0.15,"
      "acompressor=threshold=-20dB:ratio=4:attack=5:release=80,"
      "loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000")


def main():
    os.makedirs(OUT, exist_ok=True)
    durations = {}
    readings = []
    for ln in LINES:
        raw = os.path.join(OUT, ln["key"] + "_raw.wav")
        out = os.path.join(OUT, ln["key"] + ".wav")
        trace = os.path.join(OUT, ln["key"] + ".trace")
        subprocess.run(["open_jtalk", "-x", DIC, "-m", VOICE, "-ow", raw, "-ot", trace]
                       + JTALK_OPTS, input=ln["tts"].encode("utf-8"), check=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af", FX,
                        "-ac", "1", out], check=True)
        d = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", out]).decode().strip())
        durations[ln["key"]] = d
        # 読み（カナ）を trace から拾って誤読チェック用に出す
        kana = []
        with open(trace, encoding="utf-8", errors="ignore") as f:
            in_nj = False
            for row in f:
                if row.startswith("[Text analysis result]"):
                    in_nj = True
                    continue
                if in_nj:
                    if not row.strip() or row.startswith("["):
                        break
                    cols = row.strip().split(",")
                    if len(cols) > 9:
                        kana.append(cols[9])
        readings.append(f"{ln['key']} {d:5.2f}s  {''.join(kana)}")
    with open(os.path.join(OUT, "durations.json"), "w") as f:
        json.dump(durations, f, indent=1)
    print("\n".join(readings))
    total = sum(durations.values()) + sum(l["gap"] for l in LINES)
    print(f"speech+gaps total: {total:.2f}s")


if __name__ == "__main__":
    sys.exit(main())
