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

## 効果音

効果音 9 本（`web/public/audio/sfx/*.ogg` / `*.mp3`）で使った素材の記録。作り方は `audio/sfx.py`（`audio/.venv/bin/python audio/sfx.py` で同じ音が出る）。確認日は 2026-12-21。

### 録音素材

| 素材 | 作者 | ライセンス | 確かめたページ | 使った楽器 → 効果音 |
| --- | --- | --- | --- | --- |
| Versilian Community Sample Library（VCSL） | Versilian Studios LLC | CC0 1.0 | https://github.com/sgossner/VCSL （LICENSE = CC0 1.0 Universal、GitHub の license 判定も CC0-1.0）<br>https://versilian-studios.com/vcsl/ （"This collection is under a Creative Commons 0 (zero) license"）<br>取得した各フォルダと同じリポジトリの `LICENSE` を手元で確認 | Bass Drum 1 / Bass Drum 2（打撃・ロール）→ impact, approach, rumble<br>Timpani 1（打撃・ロール）→ impact, approach, rumble<br>Frame Drum（ミュート打撃）→ impact, rumble<br>Ocean Drum → impact, rumble<br>Gong 1（fff・f・スクレープ）→ impact, rumble<br>Clash Cymbals 2 → impact, rumble<br>Suspended Cymbal 1（ロール・スクレープ・弓）→ approach, rumble, whoosh_down<br>Suspended Cymbal 2（ロール・クレッシェンド・スクレープ）→ impact, approach, whoosh_up<br>Brake Drum（ハンマー・弓）→ impact, rumble<br>Anvil → rumble<br>Slapstick → impact, approach, rumble<br>Claves → impact, approach, rumble, tick<br>Woodblock → impact, approach, rumble, tape, tick<br>Cabasa / Shaker, Large → impact, approach, rumble<br>Guiro / Ratchet → approach, rumble<br>Vibraphone Bowed → rumble<br>Mark Trees / Hand Chimes / Glockenspiel / Wine Glasses → shimmer<br>Hand Chimes / Glockenspiel → chime |
| VSCO 2 Community Edition | Versilian Studios LLC | CC0 1.0 | https://github.com/sgossner/VSCO-2-CE （LICENSE = CC0 1.0 Universal） | Harp・Violin Section susVib（短い曲を組んで逆再生・早回しした音の元）→ tape |

- 取得元: VCSL は GitHub のリポジトリ（master）から、BGM で取得済みのフォルダに加えて Bass Drum 1・Frame Drum・Ocean Drum・Gong 1/2・Clash Cymbals 1/2・Suspended Cymbal 1/2（一部）・Anvil・Brake Drum・Slapstick・Claves・Woodblock・Cabasa・Shaker, Large・Guiro・Ratchet・Vibraslap・Mark Trees・Bell Tree・Finger Cymbals・Hand Bells, Nepalese を取得。置き場は `audio/src/vcsl/`（git に入れない）。取得したうち効果音に使ったのは上の表の楽器だけ
- Salamander Grand Piano（CC BY 3.0）は効果音には使っていない。効果音の素材はすべて CC0

### 自前で作った音（素材なし）

- numpy / scipy で合成: impact の衝撃波の先頭（N 波）・超低音のうねり（31〜83Hz の下降正弦波＋55Hz 以下のノイズ）・爆風のノイズ・遠雷の粒（N 波の列）、approach の燃える音のノイズと火の粉の粒、whoosh の風（帯域の動くノイズ）、tape のモーター音と摩擦音
- 残響と谷のこだまはノイズから作った合成の残響と遅延（外部のインパルス応答は使っていない）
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

## トレーラーの曲

紹介動画用の 30 秒の曲（`audio/build/trailer/trailer_cue.wav`、48kHz・24bit・ステレオ）で使った素材の記録。作り方は `audio/trailer_cue.py`（`audio/.venv/bin/python audio/trailer_cue.py` で同じ音が出る）。旋律は BGM と同じ主題（`audio/tracks.py` の `THEME`）。確認日は 2026-12-21。

| 素材 | ライセンス | 使った楽器 |
| --- | --- | --- |
| Salamander Grand Piano V3（Alexander Holm） | CC BY 3.0 | ピアノ（全編。逆再生した和音を含む） |
| VSCO 2 Community Edition（Versilian Studios） | CC0 1.0 | Violin Section susVib、Viola Section susvib、Cello Section susvib、Solo Contrabass SusNV、Harp |
| Versilian Community Sample Library（Versilian Studios） | CC0 1.0 | Hand Chimes、Tubular Bells 2、Glockenspiel、Mark Trees、Suspended Cymbal 1（打撃を逆再生） |

- 素材の取得元・確かめたページは上の BGM・効果音の表と同じ。新しく取得した素材はない
- 自前で作った音: 柔らかいパッド・高い空気のパッド・チェレスタ風の鐘の音は `audio/engine.py` の numpy で合成。残響はノイズから作った合成の残響（`make_ir`）
- 加工: 音程を最大 ±2 半音ずらし、シンバルとピアノ和音の逆再生、音量の時間変化、声が入る 3.4–7.3 秒・16.0–19.1 秒だけ 320Hz–4kHz を 4dB 下げる処理
- 音楽や音声を生成する AI モデル、有料素材、出典の分からない素材は使っていない
- 表示: ピアノが CC BY 3.0 なので、動画の概要欄などに BGM の「クレジット画面に載せる文（案）」と同じ文（作者名・素材名・ライセンスへのリンク・改変あり）を載せる
