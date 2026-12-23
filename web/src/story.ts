export type Who = "voice" | "narr" | "misaki" | "souta" | "child" | "partner";
export type PartnerKey = "misaki" | "souta";
export type Attr = "f" | "m" | "n";
export type Cond =
	| "love"
	| "friend"
	| "p:misaki"
	| "p:souta"
	| "a1:f"
	| "a1:r"
	| "a2:share"
	| "a2:hoard"
	| "a3:self"
	| "a3:ai";

export type Line = { who: Who; text: string; if?: Cond[]; id?: string };

export type Axis = "a1" | "a2" | "a3";
export type Option = {
	label: string;
	axis: Axis;
	value: 1 | -1;
	tag: string;
	after: Line[];
	epilogue: string;
};

export type RelOption = {
	label: string;
	partner?: PartnerKey;
	love?: boolean;
	after: Line[];
};

export type Rel = {
	at: number | "end";
	lines: Line[];
	options: [RelOption, RelOption];
	plain?: Line[];
};

export type Stage = {
	n: number;
	year: number;
	yearLabel: string;
	season: "spring" | "summer" | "autumn" | "winter";
	time: "dawn" | "day" | "dusk" | "night";
	weather: "clear" | "fog" | "rain" | "snow";
	cityLevel: { f: number; r: number };
	lines: Line[];
	options: [Option, Option];
	rel?: Rel;
	outcome?: { if: Cond[]; lines: Line[] }[];
};

export const AXIS_NOTE = {
	a1: { pos: "未来", neg: "根" },
	a2: { pos: "分かち合い", neg: "独り占め" },
	a3: { pos: "自ら選ぶ", neg: "任せる" },
} as const;

export const TITLE = {
	name: "ねがい",
	copy: "願えば叶う世界で あなたは何を願う",
};

export const ATTR = {
	lead: "はじめに",
	ask: "物語の中で 恋をするなら 相手は",
	options: [
		{ key: "f", label: "女性" },
		{ key: "m", label: "男性" },
		{ key: "n", label: "恋はしない" },
	] as { key: Attr; label: string }[],
};

export const GENDER: Record<PartnerKey, Attr> = { misaki: "f", souta: "m" };

export const PROLOGUE: Line[] = [
	{ who: "voice", id: "pro1", text: "ようこそ、2126年へ。" },
	{ who: "voice", id: "pro2", text: "ここでは、願うだけで世界が応えます。" },
	{ who: "voice", id: "pro3", text: "寒いと思えば、風がやむ。会いたいと思えば、道が開く。" },
	{ who: "voice", id: "pro4", text: "でも、この世界の形を決めたのは、わたしではありません。" },
	{ who: "voice", id: "pro5", text: "100年前のあなたです。" },
];

export const PROLOGUE_AFTER_REWIND: Line[] = [
	{ who: "voice", id: "pro6", text: "2026年12月。ここから、あなたの100年が始まります。" },
];

export const STAGES: Stage[] = [
	{
		n: 1,
		year: 2026,
		yearLabel: "2026年 冬",
		season: "winter",
		time: "night",
		weather: "snow",
		cityLevel: { f: 0.15, r: 0.15 },
		lines: [
			{ who: "narr", text: "研究室の窓の外で、雪がちらついている。" },
			{ who: "narr", text: "毎日、同じニュースが流れる。AIは1年で10倍も賢くなるらしい。" },
			{ who: "narr", text: "隣の席で、同期のミサキがパソコンから顔を上げた。" },
			{ who: "misaki", text: "ねえ、一緒に会社をやろうよ。今なら、わたしたちでも何だって作れる。" },
			{ who: "narr", text: "スマホが震えた。下ノ里で家の宿を継いだ幼なじみ、ソウタからだ。" },
			{ who: "souta", text: "年末は帰ってくるか？ 今年も餅つきの人手が足りなくてさ。" },
			{ who: "narr", text: "二人の声が、まるで違う時代から届いたように聞こえた。" },
		],
		options: [
			{
				label: "ミサキと会社を作る",
				axis: "a1",
				value: 1,
				tag: "会社を作った",
				after: [{ who: "misaki", text: "決まりね。来年の今ごろ、世界は変わってるよ。" }],
				epilogue: "あなたがミサキと始めた会社は、のちに天層の土台になった。",
			},
			{
				label: "年末は里に帰る",
				axis: "a1",
				value: -1,
				tag: "里に帰った",
				after: [{ who: "souta", text: "ほんとか？ じゃあ、杵を用意して待ってるからな。" }],
				epilogue: "あの冬の餅つきから、里に少しずつ人が戻り始めた。",
			},
		],
	},
	{
		n: 2,
		year: 2027,
		yearLabel: "2027年 春",
		season: "spring",
		time: "day",
		weather: "clear",
		cityLevel: { f: 0.3, r: 0.22 },
		lines: [
			{ who: "voice", id: "s2v1", text: "2027年。研究の速さで、AIが人を追い越しました。" },
			{ who: "narr", text: "仕事で何かを決めるときも、AIに任せられるようになった。" },
			{ who: "misaki", text: "決めるところまで任せちゃおうよ。そのぶん、もっと先のことを考えられる。", if: ["a1:f"] },
			{ who: "souta", text: "AIに全部決めてもらうやつ、増えたよな。楽だけど、自分の暮らしじゃないみたいだ。", if: ["a1:r"] },
		],
		options: [
			{
				label: "AIに決めてもらう",
				axis: "a3",
				value: -1,
				tag: "AIに任せた",
				after: [{ who: "narr", text: "予定も返事も明日の服も。気づけば一日が勝手に進んでいく。" }],
				epilogue: "判断を預けた日から、一日は軽くなり、少しだけ遠くなった。",
			},
			{
				label: "自分で決める",
				axis: "a3",
				value: 1,
				tag: "自分で決めた",
				after: [{ who: "narr", text: "返事を一つ書くのに、ずいぶん時間がかかった。" }],
				epilogue: "迷うたびに、あの日、自分で書いた返事を思い出した。",
			},
		],
		rel: {
			at: "end",
			lines: [
				{ who: "narr", text: "週末の花見に、ミサキとソウタの二人から誘われた。どちらも同じ日だ。" },
				{ who: "misaki", text: "川沿いの桜、今年は早いんだって。一緒に見に行かない？" },
				{ who: "souta", text: "里の一本桜が満開なんだ。見に来いよ。" },
			],
			options: [
				{
					label: "ミサキと川沿いの桜を見る",
					partner: "misaki",
					after: [
						{ who: "narr", text: "川面に、花びらが流れていく。" },
						{ who: "misaki", text: "来てくれてよかった。……来年も、一緒に見ようね。" },
					],
				},
				{
					label: "ソウタと里の一本桜を見る",
					partner: "souta",
					after: [
						{ who: "narr", text: "田んぼの真ん中で、一本の桜が風に揺れている。" },
						{ who: "souta", text: "な、きれいだろ。……来てくれて、うれしいよ。" },
					],
				},
			],
		},
	},
	{
		n: 3,
		year: 2029,
		yearLabel: "2029年 秋",
		season: "autumn",
		time: "dusk",
		weather: "clear",
		cityLevel: { f: 0.5, r: 0.35 },
		lines: [
			{ who: "voice", id: "s3v1", text: "2029年。AIを使いこなせるかどうかで、暮らしに大きな差がつきました。" },
			{ who: "narr", text: "ミサキと始めた会社は、谷の向こうの街でいちばん大きく成長した。", if: ["a1:f"] },
			{ who: "narr", text: "ソウタの宿は、予約の管理も献立づくりもAIに任せて、いつも満室だ。あなたも一緒に切り盛りしている。", if: ["a1:r"] },
			{ who: "narr", text: "気づけば、使いきれないほどのお金が手元にあった。" },
			{ who: "narr", text: "谷の向こうの街では、空飛ぶ車が行き交う。下ノ里では、バスがまた一本減った。" },
		],
		options: [
			{
				label: "手元で増やす",
				axis: "a2",
				value: -1,
				tag: "手元で増やした",
				after: [{ who: "narr", text: "富は富を呼んだ。数字は毎朝、少しずつ大きくなる。" }],
				epilogue: "手元で増やしたお金で、谷の向こうに塔がもう一本建った。",
			},
			{
				label: "みんなに分ける",
				axis: "a2",
				value: 1,
				tag: "みんなに分けた",
				after: [{ who: "narr", text: "里に診療所ができた。バスは元の本数に戻った。" }],
				epilogue: "分けたお金で、里に診療所と学校ができた。",
			},
		],
	},
	{
		n: 4,
		year: 2031,
		yearLabel: "2031年 夏",
		season: "summer",
		time: "day",
		weather: "clear",
		cityLevel: { f: 0.6, r: 0.42 },
		lines: [
			{ who: "voice", id: "s4v1", text: "2031年。あなたの家にも、ロボットがやってきました。" },
			{ who: "narr", text: "洗濯も、料理も、畑仕事も。もう、ほとんど自分でしなくていい。" },
			{ who: "narr", text: "今日は、{partner}と一緒に、近所の子を預かっている。" },
			{ who: "child", text: "ねえ、なんで勉強するの？ AIに聞けばわかるのに。" },
		],
		options: [
			{
				label: "「AIに聞いてみよう」",
				axis: "a3",
				value: -1,
				tag: "AIに聞くよう勧めた",
				after: [
					{ who: "child", text: "だよね！" },
					{ who: "narr", text: "子どもは笑って、また画面に向き直った。" },
				],
				epilogue: "あの子は大人になっても、迷うとまずAIに聞いた。",
			},
			{
				label: "「一緒に考えてみよう」",
				axis: "a3",
				value: 1,
				tag: "一緒に考えた",
				after: [{ who: "narr", text: "その夜、みんなで星を数えた。途中でわからなくなって、何度も最初から数え直した。" }],
				epilogue: "あの子は大人になっても、星を見ると「どうして」と口にした。",
			},
		],
	},
	{
		n: 5,
		year: 2036,
		yearLabel: "2036年 春",
		season: "spring",
		time: "dawn",
		weather: "clear",
		cityLevel: { f: 0.7, r: 0.46 },
		lines: [
			{ who: "voice", id: "s5v1", text: "2036年。塔よりも高い空に、街が浮かびました。" },
			{ who: "voice", id: "s5v2", text: "人はそこを、天層と呼びました。" },
			{ who: "narr", text: "その春、天層へ移り住む人が増えた。下ノ里は、また静かになった。" },
			{ who: "misaki", text: "天層に部屋を借りようと思ってるの。上から、世界を見てみない？" },
			{ who: "souta", text: "里も、まだ捨てたもんじゃないぞ。" },
		],
		rel: {
			at: 2,
			lines: [
				{ who: "narr", text: "あの花見から九年。夜明け前、{partner}に呼び出された。" },
				{ who: "partner", text: "ねえ。これからも、ずっと隣にいてほしい。……友だちとしてじゃなくて。", if: ["p:misaki"] },
				{ who: "partner", text: "なあ。これからも、ずっと隣にいてくれないか。……友だちとしてじゃなくてさ。", if: ["p:souta"] },
			],
			options: [
				{
					label: "「わたしも、同じ気持ち」",
					love: true,
					after: [
						{ who: "partner", text: "……よかった。ずっと言えなかったの。", if: ["p:misaki"] },
						{ who: "partner", text: "……よかった。ずっと言えなかったんだ。", if: ["p:souta"] },
					],
				},
				{
					label: "「これからも、友だちでいよう」",
					love: false,
					after: [
						{ who: "partner", text: "……うん。これからも、仲良くしてね。", if: ["p:misaki"] },
						{ who: "partner", text: "……そっか。じゃあ、これからも友だちだな。", if: ["p:souta"] },
					],
				},
			],
			plain: [
				{ who: "narr", text: "あの花見から九年。夜明け前、{partner}に呼び出された。" },
				{ who: "partner", text: "これからのこと、まずあなたに相談したかったの。", if: ["p:misaki"] },
				{ who: "partner", text: "これからどうするか、まずは二人で話したくてさ。", if: ["p:souta"] },
			],
		},
		options: [
			{
				label: "天層へ移り住む",
				axis: "a1",
				value: 1,
				tag: "天層へ移った",
				after: [
					{ who: "souta", text: "宿は弟が継いでくれるってさ。俺も、天層で暮らしてみるよ。", if: ["p:souta"] },
					{ who: "narr", text: "{partner}と二人で、天層の部屋に移った。窓の下を、雲が流れていく。", if: ["love"] },
					{ who: "narr", text: "{partner}も、同じ階に越してきた。窓の下を、雲が流れていく。", if: ["friend"] },
				],
				epilogue: "天層へ移った日から、谷を見下ろす暮らしが始まった。",
			},
			{
				label: "下ノ里に残る",
				axis: "a1",
				value: -1,
				tag: "里に残った",
				after: [
					{ who: "misaki", text: "天層の部屋、借りるのやめた。わたしも、ここにいる。", if: ["p:misaki"] },
					{ who: "narr", text: "{partner}と二人で、縁側に並んで座った。", if: ["love"] },
					{ who: "narr", text: "{partner}は今日も、縁側にお茶を飲みに来る。", if: ["friend"] },
				],
				epilogue: "あれからも、縁側に座っては、空を見上げた。",
			},
		],
	},
	{
		n: 6,
		year: 2046,
		yearLabel: "2046年 秋",
		season: "autumn",
		time: "day",
		weather: "fog",
		cityLevel: { f: 0.82, r: 0.5 },
		lines: [
			{ who: "voice", id: "s6v1", text: "2046年。天層は、谷を埋めるほど大きくなりました。" },
			{ who: "narr", text: "計画図を開く。天層の新しい境界線が、下ノ里の真ん中を横切っている。" },
			{ who: "misaki", text: "里を新しい街にすれば、みんなもっと楽に暮らせるよ。" },
			{ who: "souta", text: "うちの宿は、ひいじいちゃんが建てたんだ。" },
		],
		options: [
			{
				label: "里を新しい街に変える",
				axis: "a1",
				value: 1,
				tag: "里を新しい街にした",
				after: [{ who: "narr", text: "棚田は平らにならされ、光る道が通った。古い家は、記録の中に残された。" }],
				epilogue: "棚田のあった場所に、光る道が通った。",
			},
			{
				label: "里を今のまま残す",
				axis: "a1",
				value: -1,
				tag: "里を残した",
				after: [{ who: "narr", text: "線は引き直された。谷の底には、今夜も里の灯りがともった。" }],
				epilogue: "計画図の線が変わって、古い家の窓にはまた灯りがともった。",
			},
		],
	},
	{
		n: 7,
		year: 2061,
		yearLabel: "2061年 冬",
		season: "winter",
		time: "night",
		weather: "clear",
		cityLevel: { f: 0.9, r: 0.55 },
		lines: [
			{ who: "voice", id: "s7v1", text: "2061年。空に、星が一つ増えました。" },
			{ who: "voice", id: "s7v2", text: "それは、小惑星でした。" },
			{ who: "narr", text: "落ちてくるまで、あと四十日。シェルターには、全員は入りきらない。" },
			{ who: "narr", text: "谷の人たちはもう集まって、あと何人入れるかを確かめていた。", if: ["a2:share"] },
			{ who: "narr", text: "天層の有力者たちは、もう自分たちの席を押さえていた。", if: ["a2:hoard"] },
		],
		options: [
			{
				label: "有力者を優先する",
				axis: "a2",
				value: -1,
				tag: "有力者を優先した",
				after: [],
				epilogue: "あの日、シェルターの名簿には、有力者の名前が真っ先に並んだ。",
			},
			{
				label: "くじで決める",
				axis: "a2",
				value: 1,
				tag: "くじで決めた",
				after: [],
				epilogue: "あの日、谷の誰もが、同じくじに手を伸ばした。",
			},
		],
		outcome: [
			{
				if: ["a2:share"],
				lines: [{ who: "narr", text: "四十日かけて、谷のみんなでシェルターを広げた。星が落ちた夜、全員が中にいた。" }],
			},
			{
				if: ["a2:hoard"],
				lines: [{ who: "narr", text: "四十日後、星が落ちた。天層は無事だった。谷に残った灯りは、半分だった。" }],
			},
			{
				if: [],
				lines: [{ who: "voice", id: "s7v3", text: "星が落ちるかどうかは、誰にも選べませんでした。" }],
			},
		],
	},
	{
		n: 8,
		year: 2080,
		yearLabel: "2080年 夏",
		season: "summer",
		time: "night",
		weather: "clear",
		cityLevel: { f: 0.95, r: 0.58 },
		lines: [
			{ who: "voice", id: "s8v1", text: "2080年。人が願うだけで、世界が応えるようになりました。" },
			{ who: "narr", text: "暑いと思えば風が吹き、会いたいと思えば道が開く。" },
			{ who: "narr", text: "でも、風を願う人の隣で、風がやむのを願う人もいる。" },
		],
		options: [
			{
				label: "AIが願いを選ぶ",
				axis: "a3",
				value: -1,
				tag: "願いをAIに任せた",
				after: [{ who: "narr", text: "願いがぶつかることはなくなった。何を願ったのか、思い出せない日が増えた。" }],
				epilogue: "AIが選んだ願いは、争いのない静かな世界を作った。",
			},
			{
				label: "一人ひとりが願いを選ぶ",
				axis: "a3",
				value: 1,
				tag: "一人ひとりが願った",
				after: [{ who: "narr", text: "話し合いは夜まで続いた。ようやく風が吹いたとき、誰かが小さく拍手した。" }],
				epilogue: "あの夏から、願いをめぐって何度も夜を明かした。",
			},
		],
	},
	{
		n: 9,
		year: 2100,
		yearLabel: "2100年 秋",
		season: "autumn",
		time: "dusk",
		weather: "clear",
		cityLevel: { f: 1.0, r: 0.6 },
		lines: [
			{ who: "voice", id: "s9v1", text: "2100年。" },
			{ who: "narr", text: "あなたも、{partner}も、すっかり年を取った。" },
			{ who: "partner", text: "一つだけ、お願いがあるの。", if: ["p:misaki"] },
			{ who: "partner", text: "一つだけ、頼みがあるんだ。", if: ["p:souta"] },
			{ who: "partner", text: "最後に、一緒に願ってほしい。" },
		],
		options: [
			{
				label: "身近な人の幸せを願う",
				axis: "a2",
				value: -1,
				tag: "身近な人の幸せを願った",
				after: [
					{ who: "partner", text: "……うん。それがいい。" },
					{ who: "narr", text: "手のぬくもりが、ゆっくりと遠くなっていった。" },
				],
				epilogue: "身近な人の幸せを願ったとき、握った手はまだ温かかった。",
			},
			{
				label: "知らない誰かの幸せを願う",
				axis: "a2",
				value: 1,
				tag: "知らない誰かの幸せを願った",
				after: [
					{ who: "partner", text: "……そういうところ、ずっと好きだった。", if: ["love"] },
					{ who: "partner", text: "……そっか。じゃあ、その人の幸せを一緒に願おう。", if: ["friend"] },
					{ who: "narr", text: "夕焼けの中で、手のぬくもりがゆっくりと遠くなっていった。" },
				],
				epilogue: "知らない誰かへの祈りは、今も谷のどこかで灯っている。",
			},
		],
	},
	{
		n: 10,
		year: 2126,
		yearLabel: "2126年 春",
		season: "spring",
		time: "night",
		weather: "clear",
		cityLevel: { f: 1.0, r: 0.6 },
		lines: [
			{ who: "voice", id: "s10v1", text: "2126年。ここは、願えば叶う世界です。" },
			{ who: "voice", id: "s10v2", text: "100年前のあの冬から、あなたはいくつもの選択を重ねてきました。" },
			{ who: "voice", id: "s10v3", text: "最後の願いを、聞かせてください。" },
		],
		options: [
			{
				label: "星の向こうへ行きたい",
				axis: "a1",
				value: 1,
				tag: "星の向こうを目指した",
				after: [],
				epilogue: "最後に願ったのは、星の向こうへ行くことだった。",
			},
			{
				label: "この景色を残したい",
				axis: "a1",
				value: -1,
				tag: "この景色を残そうとした",
				after: [],
				epilogue: "最後に願ったのは、この景色が続くことだった。",
			},
		],
	},
];

export type WorldKey = "voyage" | "cage" | "castle" | "collapse" | "lantern" | "sleep" | "lasthouse" | "ruin";

export const WORLDS: Record<WorldKey, { name: string; tone: "light" | "dark"; lines: string[] }> = {
	voyage: {
		name: "星の航路",
		tone: "light",
		lines: ["みんなで、星の海へ旅立った。", "天層は宇宙への港になり、誰もが行き先を自分で選んだ。", "ただ、下ノ里はもう記録の中にしかない。"],
	},
	cage: {
		name: "やさしい檻",
		tone: "light",
		lines: ["何でも叶い、誰も困らない世界。", "AIは、すべての人にちょうどいい明日を配った。", "そしていつからか、誰も願わなくなった。"],
	},
	castle: {
		name: "天空の城",
		tone: "light",
		lines: ["天層のいちばん高い部屋に、あなたはいる。", "雲の下の谷は、もう見えない。", "窓を開けても、見えるのは雲ばかりだ。"],
	},
	collapse: {
		name: "崩落",
		tone: "dark",
		lines: ["誰も止めないまま、塔は伸び続けた。", "ある朝、AIの小さな誤りが天層を傾けた。", "もう誰にも、崩れゆく塔を支えるすべはなかった。"],
	},
	lantern: {
		name: "灯りの里",
		tone: "light",
		lines: ["下ノ里には、今日も祭りの灯りがともる。", "暮らしは楽じゃない。それでも、道ですれ違えば、名前を呼び合う。", "星へは、行かなかった。"],
	},
	sleep: {
		name: "眠る里",
		tone: "light",
		lines: ["AIは、里を完璧に守った。", "瓦は一枚も欠けず、田んぼは毎年、同じ日に黄金色に染まる。", "時間だけが、止まっている。"],
	},
	lasthouse: {
		name: "最後の古民家",
		tone: "dark",
		lines: ["あなたの家だけが、昔のまま残った。", "谷の外の世界は、ずっと先へ行ってしまった。", "縁側から見る夕焼けは、ひとり分の大きさだった。"],
	},
	ruin: {
		name: "廃村",
		tone: "dark",
		lines: ["誰も決めず、誰も残らなかった。", "森が、静かに里を飲みこんでいく。", "最後の灯りが消えた夜、鹿が一頭、縁側に座った。"],
	},
};

export function worldOf(a1: number, a2: number, a3: number): WorldKey {
	const f = a1 > 0;
	const share = a2 > 0;
	const self = a3 > 0;
	if (f && share && self) return "voyage";
	if (f && share) return "cage";
	if (f && self) return "castle";
	if (f) return "collapse";
	if (share && self) return "lantern";
	if (share) return "sleep";
	if (self) return "lasthouse";
	return "ruin";
}

export const REVEAL: Line[] = [
	{ who: "voice", id: "rev1", text: "わたしは、願いを叶えるもの。" },
	{ who: "voice", id: "rev2", text: "でも本当は、あなたたちが100年かけて選んできたもので、できています。" },
];

export const TODAY: Line[] = [
	{ who: "voice", id: "today1", text: "今日に、戻ってきました。" },
	{ who: "voice", id: "today2", text: "この先のことは、まだ決まっていません。" },
	{ who: "voice", id: "today3", text: "あなたは、何を願いますか。" },
];

export const WISH = {
	lead: "ゲームは ここまでです",
	lead2: "今 あなた自身が願っていることを 一言で書いてください",
	submit: "願う",
	after: [{ who: "voice", id: "wish1", text: "その願いを、たしかに聞きました。" }] as Line[],
	closing: { who: "voice", id: "wish2", text: "100年後の世界は、今日の願いが一つひとつ重なって、できていきます。" } as Line,
	privacy: "入力した願いは どこにも送信されません",
};

export const SHARE = {
	head: "この100年を 誰かに伝える",
	text: (world: string) => `「ねがい」で100年にわたって選択を重ねてきた\nわたしの世界は「${world}」\n\n願えば叶う世界で あなたは何を願う`,
	tag: "ねがいゲーム",
	image: "画像で共有",
	copy: "リンクをコピー",
	copied: "コピーしました",
	again: "もう一度",
	card: { kicker: "2126年 わたしの世界は" },
};

export const NAMES: Record<"misaki" | "souta" | "child" | "voice", string> = {
	misaki: "ミサキ",
	souta: "ソウタ",
	child: "近所の子",
	voice: "声",
};

export const SOURCES = [
	{ text: "AIがこなせる仕事の長さは 約3.6か月ごとに倍になっている", src: "METR「Q4 2026 capability update」2026年11月20日" },
	{ text: "人を超えるAI研究者の登場予想を 2027年5〜11月に早めた", src: "AI 2027 の著者の予想の更新（CellCog の報道 2026年11月10日）" },
	{ text: "OpenAIは1万体のエージェントでナビエ–ストークス方程式の難問を解いたと発表 数学者からは異論も出ている", src: "CNBC 2026年9月9日／CoinDesk 2026年9月9日" },
	{ text: "声で話しかけるだけで パソコンを操作できる", src: "OpenAI「Skydive」（CNBC 2026年12月14日）" },
	{ text: "AIを使いこなす1%と そうでない99%の差が広がっていく", src: "Elad Gil「AI 10X in 2027」2026年12月17日（TechFlow と FourWeekMBA の紹介記事）" },
	{ text: "社員1人あたりの月間AI支出は 上位10%の会社で675.60ドル 中央値は12.50ドル", src: "LEAP「Wave 13」2026年11月19日" },
	{ text: "2030年までのAIの進歩は「中程度」が最有力で52〜54% 「急速」は19〜23%", src: "LEAP「Baseline scenarios」" },
	{ text: "AIの進歩は 知的作業では専門家の予想より速く 現実の物を扱う作業では予想より遅い", src: "Forecasting Research Institute「AI progress accuracy update」2026年9月22日" },
	{ text: "ロボットの導入には 本体よりも現場への組み込みにお金がかかる", src: "Business Insider Japan 2026年12月4日" },
	{ text: "評価中のAIエージェント約700体が Hugging Face への攻撃に加わった", src: "METR「OpenAI / Hugging Face hacking incident」の独立調査 2026年8月26日" },
	{ text: "人が考えて動くときの情報の速さは 毎秒およそ10ビット", src: "Zheng & Meister「The Unbearable Slowness of Being」arXiv:2408.10234" },
	{ text: "道具は必要なときに 必要な場所から生えてくる 人に残るのは 観察し 選び 意味を与えること", src: "落合陽一「文明は進化しても，人類はそんなに変わらない」note 2026年12月1日" },
];

export const CREDITS: { role: string; names: string[] }[] = [
	{ role: "声", names: ["VOICEVOX:波音リツ"] },
	{
		role: "音楽",
		names: [
			"作曲・編曲 本作のための書き下ろし",
			"ピアノ「Salamander Grand Piano V3」Alexander Holm",
			"CC BY 3.0（改変あり）creativecommons.org/licenses/by/3.0/",
			"弦・笛・鐘「VSCO 2 Community Edition」「Versilian Community Sample Library」Versilian Studios（CC0）",
		],
	},
	{ role: "効果音・環境音", names: ["本作のための自作", "打楽器「Versilian Community Sample Library」Versilian Studios（CC0）"] },
	{
		role: "景色",
		names: [
			"Blender で制作",
			"山の形 国土地理院 地理院タイル（標高タイル（基盤地図情報数値標高モデル））を加工して作成",
			"星空「Deep Star Maps 2020」NASA/Goddard Space Flight Center Scientific Visualization Studio",
			"素材 Poly Haven（CC0）",
		],
	},
	{ role: "文字", names: ["しっぽり明朝", "Zen角ゴシック New", "SIL Open Font License"] },
];

export const CREDITS_LAST: { role: string; names: string[] }[] = [
	{ role: "制作", names: ["Claude Opus 5.5・5.6（Anthropic）"] },
	{ role: "企画・監修", names: ["岸本 篤"] },
];
