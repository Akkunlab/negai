<div align="center">

# ねがい

**願えば叶う世界で あなたは何を願う**

<img src="docs/images/hero.webp" alt="2126 年の光る街から西暦が巻き戻り、2026 年の雪の里に戻る" width="720">

**[▶ ブラウザで遊ぶ](https://negai.akkunlab.dev/)** ・ **[▶ Play in English](https://negai.akkunlab.dev/en/)**

ノベルゲーム ・ パソコンとスマホ ・ インストール不要 ・ 1 回 約 10 分 ・ 音が出ます

</div>

---

## どんなゲーム？

2026 年の冬から 2126 年までの 100 年を、2 択を 10 回選びながら進むノベルゲームです。
AI の力で空へ伸びる都市「天層」と、古民家の里「下ノ里」が同じ谷に並ぶ世界。選んだ道によって谷の景色が変わり、100 年後には 8 つの世界のどれかにたどり着きます。どの結末にも、正解・不正解はありません。

今日の小さな選択が 100 年後をつくる。そのことを、20 代の人に伝えたくて作りました。

<table>
<tr>
<td width="50%"><img src="docs/images/world.jpg" alt="2126 年の春の夜。桜と天灯が水面に映り、空に街が浮かぶ。「ここでは、願うだけで世界が応えます」"><br><sub>2126 年。願うだけで世界が応える</sub></td>
<td width="50%"><img src="docs/images/choice.jpg" alt="2027 年の春の里で「AIに決めてもらう」「自分で決める」の 2 択"><br><sub>10 回の 2 択。選んだ道で 100 年後の景色が変わる</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/images/talk.jpg" alt="2027 年の春、桜並木の川沿い。ミサキ「来てくれてよかった。……来年も、一緒に見ようね。」"><br><sub>研究室の同期のミサキと、里に残る幼なじみのソウタ</sub></td>
<td width="50%"><img src="docs/images/years.jpg" alt="2035 年。谷の向こうに、空に浮かぶ街が現れる"><br><sub>時が進むと、谷の景色も早回しで変わっていく</sub></td>
</tr>
</table>

## 遊び方

<img src="docs/images/mobile.jpg" alt="スマホで開いたタイトル画面" width="140" align="right">

| 操作 | パソコン | スマホ |
| --- | --- | --- |
| 進める | クリック ／ Space ／ Enter | タップ |
| 選ぶ | クリック ／ 1・2 キー | タップ |

声と音楽が流れます。イヤホンかスピーカーで遊ぶのがおすすめです。

<br clear="right">

## つくり

- **景色**：実際の山の標高データと星図をもとに、年代と季節の違う 42 の場面を Blender で描く。ブラウザ（three.js）で光と空を重ね、雲・霧・灯り・雪・花びらをその場で動かす
- **物語**：3 つの問い（未来へ進むか根を守るか、独り占めするか分かち合うか、任せるか自分で選ぶか）の組み合わせで、8 つの世界に分かれる
- **声**：VOICEVOX（波音リツ）。英語版は Phonon（Everly）
- **音**：主旋律を 1 つ書き下ろし、場面ごとに編曲。風・虫・街などの環境音はすべて合成。一部の効果音は OpenAI の Sound で生成

## 開発

```sh
cd web
npm install
npm run dev      # http://127.0.0.1:5180/
npm run deploy   # ビルドして Cloudflare Workers に公開
```

main に push すると、Cloudflare Workers Builds が自動でビルドして公開します。

フォントは、作中で使う文字だけを切り出して入れています。文章を書き換えたときは、`python3 scripts/fonts.py` で作り直してください（Python の fonttools と brotli が必要です）。

## クレジット

- 声：VOICEVOX:波音リツ
- 英語版の声：Everly（[Phonon 31M](https://huggingface.co/gradium/phonon-31m-en) by Gradium、合成音声、[Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0)）
- ピアノ："Salamander Grand Piano V3" by Alexander Holm（[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)、改変あり）

ほかの素材は [audio/CREDITS-audio.md](audio/CREDITS-audio.md) と [assets/CREDITS.md](assets/CREDITS.md)、作中の出典はゲームのエンドロールに載せています。

## ライセンス

- コード：[MIT](LICENSE)
- 物語の文章・景色の絵・曲：転載や作り替えはご遠慮ください
- 声：日本語版は [VOICEVOX](https://voicevox.hiroshiba.jp/term/) と[波音リツ](https://www.canon-voice.com/terms/)の利用規約、英語版は [Phonon](https://huggingface.co/gradium/phonon-31m-en) の利用条件に従ってください
- そのほかの素材：それぞれのライセンスに従ってください
