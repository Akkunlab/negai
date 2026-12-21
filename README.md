<div align="center">

# ねがい

**願えば叶う世界で あなたは何を願う**

<img src="docs/images/hero.webp" alt="2126 年の光る街から西暦が巻き戻り、2026 年の雪の里に戻る" width="720">

**[▶ ブラウザで遊ぶ](https://negai.akkunlab.dev/)**

ノベルゲーム ・ パソコンとスマホ ・ インストール不要 ・ 1 回 約 10 分 ・ 音が出ます

</div>

---

## どんなゲーム？

2026 年の冬から 2126 年までの 100 年を、2 択を 10 回選びながら進むノベルゲームです。
AI の力で空へ伸びる都市「天層」と、古民家の里「下ノ里」が同じ谷に並ぶ世界。選んだ道によって谷の景色が変わり、100 年後には 8 つの世界のどれかにたどり着きます。どの結末にも、正解・不正解はありません。

今日の小さな選択が 100 年後をつくる。そのことを、20 代の人に伝えたくて作りました。

<table>
<tr>
<td width="50%"><img src="docs/images/world.jpg" alt="2126 年の夜。光る街と空に浮かぶ船。「ここでは、願うだけで世界が応えます」"><br><sub>2126 年。願うだけで世界が応える</sub></td>
<td width="50%"><img src="docs/images/choice.jpg" alt="2027 年の春の里で「AIに決めてもらう」「自分で決める」の 2 択"><br><sub>10 回の 2 択。選んだ道で 100 年後の景色が変わる</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/images/talk.jpg" alt="ミサキ「川沿いの桜、今年は早いんだって。一緒に見に行かない？」"><br><sub>研究室の同期のミサキと、里に残る幼なじみのソウタ</sub></td>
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

- **景色**：Blender で描いた、時代と季節の違う 29 の景色を、ブラウザ（three.js）で重ねて動かす。奥行きに応じて視差をつけ、灯り・雪・花びら・空飛ぶ車の光を動かす
- **物語**：3 つの問い（未来へ進むか根を守るか、独り占めするか分かち合うか、任せるか自分で選ぶか）の組み合わせで、8 つの世界に分かれる
- **声**：VOICEVOX（波音リツ）
- **音楽**：主旋律を 1 つ書き下ろし、場面ごとに編曲

企画・監修は岸本 篤、制作は Claude Opus 5.5（Anthropic）です。

## 開発

```sh
cd web
npm install
npm run dev      # http://127.0.0.1:5180/
npm run deploy   # ビルドして Cloudflare Workers に公開
```

自動プレイ・録画・紹介動画の作り方は [docs/development.md](docs/development.md) にあります。

## クレジット

- 声：VOICEVOX:波音リツ
- ピアノ："Salamander Grand Piano V3" by Alexander Holm（[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)、改変あり）
- 弦・笛・鐘・打楽器："VSCO 2 Community Edition"、"Versilian Community Sample Library" by Versilian Studios（CC0）
- 景色の素材：[Poly Haven](https://polyhaven.com/)（CC0）
- フォント：しっぽり明朝、Zen角ゴシック New（SIL Open Font License）

素材ごとの一覧は [audio/CREDITS-audio.md](audio/CREDITS-audio.md) と [assets/CREDITS.md](assets/CREDITS.md) にあります。作中の数字や言葉の出典は、ゲームのエンドロールと `web/src/story.ts` の `SOURCES` に載せています。

## ライセンス

コードは [MIT](LICENSE)。声（VOICEVOX:波音リツ）と音楽・景色の素材は、上のクレジットのとおり、それぞれの利用規約とライセンスに従います。
