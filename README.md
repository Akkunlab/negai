# ねがい

願えば叶う世界で あなたは何を願う

2026 年の冬から 2126 年までの 100 年を、10 回の 2 択で進むウェブのノベルゲーム。AI で空へ伸びる都市「天層」と、古民家の里「下ノ里」が同じ谷に並ぶ。選んだ道で景色が変わり、最後は 8 つの世界のどれかにたどり着く。終わったあとは 100 年を巻き戻して今日に戻り、自分の言葉で願いを打ち込む。

## 遊び方

```sh
cd web
npm install
npm run dev
```

ブラウザで http://127.0.0.1:5180/ を開く。クリック・Space・Enter で進み、選択肢は 1・2 キーでも選べる。

### 自動で進める・録画する

- `?auto=1` 自動で進む（`picks=0110100110` で選ぶ側、`rel=01` で花見の相手（0 ミサキ・1 ソウタ）と告白への答え（0 恋人・1 友だち）、`speed=2` で速さ、`from=stage7|ending|rewind|wish` で途中から）
- `node scripts/capture.mjs --query="..." --video=out.mp4` で 1 コマずつ描いて動画にし、`python3 scripts/mix.py <出力先>` で音を合わせる
- `python3 scripts/trailer.py <作業先> ../out/negai_trailer.mp4` で、7 つの場面をつないだ約 30 秒の紹介動画（1080p・音つき）を作る

## 作り

| 部分 | 中身 |
| --- | --- |
| 景色 | Blender（`blender/`）で同じカメラから年・季節・都市の大きさを変えて描き、色・奥行き・灯り・空の 4 枚を出す。ブラウザの WebGL がそれを重ね、早回し・逆再生・視差・灯りのまたたき・雪や花びら・空飛ぶ車の光を動かす |
| 物語 | `web/src/story.ts`。3 つの軸（未来↔根、独り占め↔分かち合い、任せる↔自ら選ぶ）で 8 つの世界に分かれ、10 の選択それぞれに 100 年後の結びの文がある。ほかに花見の相手（ミサキかソウタ）と告白への答え（恋人か友だち）を物語の中で選ぶ |
| 声 | VOICEVOX（波音リツ）で読み上げ（`audio/voice/synth.mjs`） |
| 音楽 | 主題 1 つを場面ごとに編曲（`audio/`） |

## クレジット

- 作成 Atsushi Kishimoto、Claude Opus 5.5（Anthropic）
- 声 VOICEVOX:波音リツ
- 景色の素材 Poly Haven（CC0）。一覧は `assets/CREDITS.md`
- 音楽の素材 一覧は `audio/CREDITS-audio.md`
- 文字 しっぽり明朝、Zen角ゴシック New（SIL Open Font License）
- 出典（ゲームの最後に 13 件を表示。一覧は `web/src/story.ts` の `SOURCES`）METR、LEAP、Forecasting Research Institute、AI 2027 の著者の予想の更新、Elad Gil、落合陽一さんの note など
