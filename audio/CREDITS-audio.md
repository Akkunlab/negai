# BGM の素材と権利

BGM 9 曲（`web/public/audio/bgm/*.ogg` / `*.mp3`）で使った素材の記録。確認日は 2026-12-21。

## 楽器の録音素材

| 素材 | 作者 | ライセンス | 確かめたページ | 使った楽器 → 曲 |
| --- | --- | --- | --- | --- |
| Salamander Grand Piano V3（Yamaha C5, 44.1kHz/16bit 版 `SalamanderGrandPianoV3+20161209_44khz16bit`） | Alexander Holm | CC BY 3.0 | https://freepats.zenvoid.org/Piano/acoustic-grand-piano.html （配布元。"Author: Alexander Holm … Creative Commons Attribution 3.0 license"）<br>https://archive.org/details/SalamanderGrandPianoV3 （作者の公開。licenseurl = http://creativecommons.org/licenses/by/3.0/ ）<br>同梱の README に "Licence: CC-by http://creativecommons.org/licenses/by/3.0/" | ピアノ → now, sato, ending_light, ending_dark, rewind, wish |
| VSCO 2 Community Edition | Versilian Studios LLC（録音 Sam Gossner, Simon Dalzell／切り出し Elan Hickler / Soundemote） | CC0 1.0 | https://versilian-studios.com/vsco-community/ （"under a Creative Commons 0 (i.e. public domain) license"）<br>https://github.com/sgossner/VSCO-2-CE （LICENSE = CC0 1.0 Universal） | Violin Section susVib → title, crisis, ending_light, ending_dark, rewind<br>Viola Section susvib → title, sato, crisis, ending_light<br>Cello Section susvib → title, sato, crisis, ending_light, ending_dark, rewind<br>Cello Section trem → crisis<br>Solo Contrabass SusNV → title, crisis, ending_light, ending_dark<br>Harp → sato |
| Versilian Community Sample Library（VCSL） | Versilian Studios LLC | CC0 1.0 | https://versilian-studios.com/vcsl/ （"This collection is under a Creative Commons 0 (zero) license"）<br>https://github.com/sgossner/VCSL （LICENSE = CC0 1.0 Universal） | Baroque Tenor Recorder（木の笛）→ sato<br>Hand Chimes → title, ending_light, rewind<br>Vibraphone Bowed → title, tenso<br>Glockenspiel → tenso<br>Tubular Bells 2 → title, ending_light<br>Bass Drum 2（鼓動）→ crisis<br>Timpani 1 → crisis |

- 取得元: Salamander は freepats の tar.xz、VSCO 2 CE と VCSL は GitHub の各リポジトリ（master）から必要なフォルダだけ取得。置き場は `audio/src/`（git に入れない）
- 加工: 音程を最大 ±7 半音ずらし（多くは ±2 以内）、音量・長さ・残響を付けて重ねた。CC BY の表示では「改変あり」と書く

## 自前で作った音（素材なし）

- シンセの音（now の電子音・ブリップ・低音、tenso のパッド・アルペジオ・鐘の音・低音、title の高い空気のパッド、rewind の風の音）は `audio/engine.py` の numpy で合成
- 残響はノイズから作った合成の残響（`make_ir`）。外部のインパルス応答は使っていない

## 作曲・編曲

- 楽譜と編曲・ミックスは `audio/tracks.py` と `audio/engine.py` にコードで記述（AI アシスタントの Claude が依頼を受けて作成）
- 音楽や音声を生成する AI モデル、有料素材、出典の分からない素材は使っていない

## クレジット画面に載せる文（案）

```
Piano: "Salamander Grand Piano V3" by Alexander Holm
  CC BY 3.0  https://creativecommons.org/licenses/by/3.0/  (改変あり)
Orchestral samples: "VSCO 2 Community Edition" and
  "Versilian Community Sample Library" by Versilian Studios (CC0)
```

CC0 の 2 つは表示の義務がないが、出典として並べる。CC BY 3.0 のピアノは作者名・素材名・ライセンスへのリンク・改変の有無を必ず表示する。

## 語り手の声（英語版）

英語版の語り手の音声 27 本（`web/public/audio/voice/en/*.ogg` / `*.mp3`）の記録。人の声を録音したものではなく、合成音声。確認日は 2026-12-24。

| 素材 | 作者 | ライセンス | 確かめたページ |
| --- | --- | --- | --- |
| Phonon 31M（英語の音声合成モデル） | Gradium | Apache License 2.0 | https://huggingface.co/gradium/phonon-31m-en （"released under Apache 2.0, which allows commercial use"。使いみちの例に games がある） |
| Everly（Phonon の声の一覧にある声） | Gradium | Apache License 2.0 | https://huggingface.co/gradium/phonon-voices |

- 作り方は `audio/voice/synth_en.py`。`pip install ptts==0.10.0 numpy` を済ませ、`python audio/voice/synth_en.py web/src/story.ts web/public/audio/voice/en` で 27 本を作る。後ろに id（`rev2` など）を付けると、その文だけを作る
- 番号（seed）が同じでも、作るたびに声がわずかに変わる。今のファイルは、何本も作って聴き比べて選んだもの。文を直したときは、その文だけ作り直し、聴いて確かめる
- 配布元の決まり: 実在の人になりすまさない、聞く人をだまさない、合成音声だと伝える。ゲームのエンドロールにも、合成音声だと書いた

## 効果音

効果音 7 本（`web/public/audio/sfx/*.ogg` / `*.mp3`）で使った素材の記録。星が落ちる音の `approach`・`impact` の記録は、下の「星が落ちる音」にある。作り方は `audio/sfx.py`（`audio/.venv/bin/python audio/sfx.py` で同じ音が出る）。確認日は 2026-12-21。

### 録音素材

| 素材 | 作者 | ライセンス | 確かめたページ | 使った楽器 → 効果音 |
| --- | --- | --- | --- | --- |
| Versilian Community Sample Library（VCSL） | Versilian Studios LLC | CC0 1.0 | https://github.com/sgossner/VCSL （LICENSE = CC0 1.0 Universal、GitHub の license 判定も CC0-1.0）<br>https://versilian-studios.com/vcsl/ （"This collection is under a Creative Commons 0 (zero) license"）<br>取得した各フォルダと同じリポジトリの `LICENSE` を手元で確認 | Bass Drum 2（打撃・ロール）→ rumble<br>Timpani 1（ロール）→ rumble<br>Frame Drum（ミュート打撃）→ rumble<br>Ocean Drum → rumble<br>Gong 1（f・スクレープ）→ rumble<br>Clash Cymbals 2 → rumble<br>Suspended Cymbal 1（ロール・弓）→ rumble, whoosh_down<br>Suspended Cymbal 2（クレッシェンド）→ whoosh_up<br>Brake Drum（ハンマー・弓）→ rumble<br>Anvil → rumble<br>Slapstick → rumble<br>Claves → rumble, tick<br>Woodblock → rumble, tape, tick<br>Cabasa / Shaker, Large → rumble<br>Guiro / Ratchet → rumble<br>Vibraphone Bowed → rumble<br>Mark Trees / Hand Chimes / Glockenspiel / Wine Glasses → shimmer<br>Hand Chimes / Glockenspiel → chime |
| VSCO 2 Community Edition | Versilian Studios LLC | CC0 1.0 | https://github.com/sgossner/VSCO-2-CE （LICENSE = CC0 1.0 Universal） | Harp・Violin Section susVib（短い曲を組んで逆再生・早回しした音の元）→ tape |

- 取得元: VCSL は GitHub のリポジトリ（master）から、BGM で取得済みのフォルダに加えて Bass Drum 1・Frame Drum・Ocean Drum・Gong 1/2・Clash Cymbals 1/2・Suspended Cymbal 1/2（一部）・Anvil・Brake Drum・Slapstick・Claves・Woodblock・Cabasa・Shaker, Large・Guiro・Ratchet・Vibraslap・Mark Trees・Bell Tree・Finger Cymbals・Hand Bells, Nepalese を取得。置き場は `audio/src/vcsl/`（git に入れない）。取得したうち効果音に使ったのは上の表の楽器だけ
- Salamander Grand Piano（CC BY 3.0）は効果音には使っていない。効果音の素材はすべて CC0

### 自前で作った音（素材なし）

- numpy / scipy で合成: rumble の低いうなりのノイズ、whoosh の風（帯域の動くノイズ）、tape のモーター音と摩擦音
- 残響はノイズから作った合成の残響（外部のインパルス応答は使っていない）
- 加工: 音程の下げ上げ（最大 −24 半音）、再生速度を時間で変える変速、歪み、時間で動くローパス・バンドパス、粒状の重ね、リミッター
- 音を生成する AI モデル、有料素材、ログインが要るサイトの素材、出典の分からない素材は使っていない

### クレジット画面に載せる文（案）

効果音の素材はすべて CC0 なので表示の義務はない。BGM の案にある次の行がそのまま効果音の出典も兼ねる。

```
Orchestral samples: "VSCO 2 Community Edition" and
  "Versilian Community Sample Library" by Versilian Studios (CC0)
```

効果音を分けて書くなら次の 1 行を足す。

```
Sound effects: built from "Versilian Community Sample Library" by Versilian Studios (CC0)
```

## 星が落ちる音

星が近づく音と落ちる音（`web/public/audio/sfx/` の `approach`・`impact`）の記録。録音ではなく、AI が作った音。確認日は 2026-12-24。

- OpenAI の Sound（Codex から使える音の生成機能）で、ロケットの打ち上げ・採石場の発破・山崩れ・遠い雷の 4 つの音を作り、`audio/meteor.py` で重ねた（`audio/.venv/bin/python audio/meteor.py` で同じ音が出る）
- 元の音 4 つと、作ったときの指示文・設定は `audio/src/meteor/` に置く（git に入れない）。同じ指示文でも作るたびに音が変わるので、元の音をなくすと同じ音は作れない
- 加工: 高音域の強調、歪み、発破の音を遅らせて重ねたこだま、リミッター
- OpenAI の利用規約 https://openai.com/policies/terms-of-use/ では、作った音の権利は Sound を使った人が持つ。人が作ったと偽ることは禁止。エンドロールに Sound で作ったと書いた

## 環境音と時の流れる音

環境音 11 本（`web/public/audio/amb/*.ogg` / `*.mp3`）と、早回し・巻き戻し・風の音 3 本（`web/public/audio/sfx/` の `lapse_up`・`lapse_down`・`gust`）の記録。作り方は `audio/ambience.py` と `audio/passage.py`。

録音素材は使っていない。風・水・虫・鳥・街・火のどれも、ノイズと正弦波から numpy / scipy で合成した。

| 音 | 中身 |
| --- | --- |
| snow | 雪の夜の風 |
| spring | 風、小川、うぐいす、四十雀、すずめ、ひばり |
| summer | 風、木の葉、蝉、すずめ |
| eaves | summer に、軒先のガラスの風鈴を足した音 |
| autumn | 風、木の葉、鈴虫、こおろぎ、かねたたき |
| night | 風、小川、かえる、こおろぎ |
| city | 街のざわめき、車の通る音 |
| sky | 高い所の風、低い響き |
| lake | 風、岸の水音、遠くの鈴虫 |
| fire | 炎、火のはぜる音、遠くで崩れる音 |
| room | 窓の外の風、機械の低い音 |
| lapse_up / lapse_down | 風の中で、昼の鳥と夜の虫が、昼夜の切り替わりに合わせて入れ替わる（早回し／巻き戻し） |
| gust | 強い風と木の葉 |

環境音は 28 秒で、終わりと始まりを 4 秒かけて重ねて切れ目なくつなぐ。残響はノイズから作った合成の残響で、外部のインパルス応答は使っていない。
