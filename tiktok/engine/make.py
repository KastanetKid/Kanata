# -*- coding: utf-8 -*-
"""1本ぶんを通しで作る。

  cd tiktok
  python3 -m engine.make sim002a                 # 音声→ミックス→映像→mp4
  python3 -m engine.make sim002a --stills 3 12.5 # 確認用の静止画だけ（音声は作る）
  python3 -m engine.make sim002a --sheet         # 主要シーンの一覧画像
"""
import os
import subprocess
import sys

from . import audio, render, timeline as TL, tts

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    name = sys.argv[1]
    ep_dir = os.path.join(ROOT, name)
    build = os.path.join(ep_dir, "build")
    os.makedirs(build, exist_ok=True)
    ep = render.load_episode(ep_dir)
    tts.run(ep, build)
    tl = TL.build(ep, os.path.join(build, "voice"))
    print(f"total {tl['total']:.2f}s")
    if "--stills" in sys.argv or "--sheet" in sys.argv:
        if "--sheet" in sys.argv:
            times = [0.5, 3.5]
            for sc in tl["scenes"][1:]:
                for c in [c for ln in sc["lines"] for c in ln["caps"]]:
                    times.append(round(c["start"] + 0.5, 1))
        else:
            times = [float(x) for x in sys.argv[sys.argv.index("--stills") + 1:]]
        paths = render.stills(ep_dir, times)
        if "--sheet" in sys.argv:
            from PIL import Image
            w, h, cols = 216, 384, 8
            rows = (len(paths) + cols - 1) // cols
            S = Image.new("RGB", (w * cols, h * rows), "gray")
            for i, pth in enumerate(paths):
                S.paste(Image.open(pth).resize((w, h)), ((i % cols) * w, (i // cols) * h))
            S.save(os.path.join(build, "sheet.png"))
            print(os.path.join(build, "sheet.png"))
        return
    audio.run(ep, build)
    render.video(ep_dir)
    out = os.path.join(ep_dir, f"{name}.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(build, "video_noaudio.mp4"),
                    "-i", os.path.join(build, "mix.wav"), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-ar", "48000", "-shortest", "-movflags", "+faststart", out], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.5", "-i", out, "-frames:v", "1",
                    os.path.join(ep_dir, "cover.png")], check=True)
    print("done", out)


if __name__ == "__main__":
    main()
