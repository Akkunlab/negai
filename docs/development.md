# 作り方

## 動かす

```sh
cd web
npm install
npm run dev
```

http://127.0.0.1:5180/ を開く。公開版は https://negai.akkunlab.dev/ （Cloudflare Workers の静的配信）。`web/` で `npm run deploy` を実行すると、ビルドして出し直す。設定は `web/wrangler.jsonc`、ログインは `npx wrangler login`。

## 自動で進める

URL に `?auto=1` を付けると自動で進む。

| 指定 | 意味 |
| --- | --- |
| `picks=0110100110` | 10 回の 2 択で選ぶ側 |
| `attr=f\|m\|n` | 最初の質問（恋をするなら 女性・男性・恋はしない） |
| `rel=01` | 花見の相手（0 ミサキ・1 ソウタ）と告白への答え（0 恋人・1 友だち） |
| `speed=2` | 速さ |
| `from=stage7\|ending\|rewind\|wish` | 途中から始める |

## 録画する

- `node scripts/capture.mjs --query="..." --video=out.mp4` で 1 コマずつ描いて動画にし、`python3 scripts/mix.py <出力先>` で音を合わせる
- `python3 scripts/icons.py` で、ファビコンと共有用の画像（`public/favicon.ico` など）を作り直す

## 紹介動画

`../audio/.venv/bin/python scripts/trailer.py <作業先> ../out/negai_trailer.mp4` で、30 秒の紹介動画（1080p・音つき・最後に https://negai.akkunlab.dev/ の QR コード）を作る。場面の撮影、文字の画像（`scripts/trailer_cards.mjs`）、合成、音の混ぜ合わせまでを行う。

- 曲は先に `audio/.venv/bin/python audio/trailer_cue.py` で作っておく
- QR コードに `segno` を使う（`uv pip install --python audio/.venv/bin/python segno`）

## 中身の置き場

| 部分 | 置き場 |
| --- | --- |
| 景色 | `blender/`。同じカメラから年・季節・都市の大きさを変えて描き、色・奥行き・灯り・空の 4 枚を `web/public/bg/` に出す |
| 物語 | `web/src/story.ts`。3 つの軸で 8 つの世界に分かれ、10 の選択それぞれに 100 年後の結びの文がある |
| 声 | `audio/voice/synth.mjs`（VOICEVOX） |
| 音楽・効果音 | `audio/`。素材の記録は `audio/CREDITS-audio.md` |
