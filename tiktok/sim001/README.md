# SIMULATION No.001 — もしも5秒後に、世界中のスマホが消えたら？

TikTok向けの縦動画シリーズ1本目です。投稿用のタイトル・説明文は [POST.md](POST.md) にあります。

## 作り直し方

必要なもの: `ffmpeg`、Python3（numpy, Pillow）、`open-jtalk`、`open-jtalk-mecab-naist-jdic`、`hts-voice-nitech-jp-atr503-m001`、`fonts-noto-cjk`、`fonts-noto-cjk-extra`、`fonts-dejavu-core`

```sh
python3 tts.py          # ナレーションを合成 → build/voice/
python3 audio.py        # BGM・効果音を足してミックス → build/mix.wav
python3 render.py       # 映像を描画 → build/video_noaudio.mp4
ffmpeg -y -i build/video_noaudio.mp4 -i build/mix.wav -c:v copy -c:a aac -b:a 192k \
  -shortest -movflags +faststart sim001.mp4
python3 render.py --stills 3.2 13.5   # 指定した秒の静止画だけ確認したいとき
```

| ファイル | 役割 |
|---|---|
| `script.py` | 台詞・テロップ・シーン割り（`[ ]` で囲むと強調色、`/` で改行） |
| `timeline.py` | 音声の長さから各行・テロップの開始時刻を決める |
| `tts.py` | Open JTalk で読み上げ、エフェクトをかけて機械音声風にする |
| `audio.py` | BGM（120BPM）と効果音の合成、ダッキング、-14 LUFS への正規化 |
| `render.py` | HUD・各シーンのアニメーション・グリッチ・隠しメッセージの描画 |
