import { both, t } from "./lang";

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

export const TITLE = both(() => ({
	name: t("ねがい", "Negai"),
	copy: t("願えば叶う世界で あなたは何を願う", "In a world where every wish comes true, what will you wish for?"),
}));

export const ATTR = both(() => ({
	lead: t("はじめに", "Before we begin"),
	ask: t("物語の中で 恋をするなら 相手は", "If you fall in love in this story, who will it be with?"),
	options: [
		{ key: "f", label: t("女性", "A woman") },
		{ key: "m", label: t("男性", "A man") },
		{ key: "n", label: t("恋はしない", "No romance") },
	] as { key: Attr; label: string }[],
}));

export const GENDER: Record<PartnerKey, Attr> = { misaki: "f", souta: "m" };

export const PROLOGUE: Line[] = both(() => [
	{ who: "voice", id: "pro1", text: t("ようこそ、2126年へ。", "Welcome to the year 2126.") },
	{ who: "voice", id: "pro2", text: t("ここでは、願うだけで世界が応えます。", "Here, you only have to wish, and the world answers.") },
	{ who: "voice", id: "pro3", text: t("寒いと思えば、風がやむ。会いたいと思えば、道が開く。", "Feel the cold, and the wind falls still. Long for someone, and a path opens.") },
	{ who: "voice", id: "pro4", text: t("でも、この世界の形を決めたのは、わたしではありません。", "But I am not the one who gave this world its shape.") },
	{ who: "voice", id: "pro5", text: t("100年前のあなたです。", "That was you, a hundred years ago.") },
]);

export const PROLOGUE_AFTER_REWIND: Line[] = both(() => [
	{ who: "voice", id: "pro6", text: t("2026年12月。ここから、あなたの100年が始まります。", "December 2026. This is where your hundred years begin.") },
]);

export const STAGES: Stage[] = both(() => [
	{
		n: 1,
		year: 2026,
		yearLabel: "2026年 冬",
		season: "winter",
		time: "night",
		weather: "snow",
		cityLevel: { f: 0.15, r: 0.15 },
		lines: [
			{ who: "narr", text: t("研究室の窓の外で、雪がちらついている。", "Outside the lab window, snow is drifting down.") },
			{ who: "narr", text: t("毎日、同じニュースが流れる。AIは1年で10倍も賢くなるらしい。", "Every day, the news is the same. In a year, they say, AI will be ten times smarter.") },
			{ who: "narr", text: t("隣の席で、同期のミサキがパソコンから顔を上げた。", "At the next desk, Misaki looks up from her laptop. The two of you joined the lab the same year.") },
			{ who: "misaki", text: t("ねえ、一緒に会社をやろうよ。今なら、わたしたちでも何だって作れる。", "Hey, let’s start a company together. These days, the two of us could build just about anything.") },
			{ who: "narr", text: t("スマホが震えた。下ノ里で家の宿を継いだ幼なじみ、ソウタからだ。", "Your phone buzzes. It’s Sota, your childhood friend. He runs his family’s inn now, back in Shimonosato, the village where you both grew up.") },
			{ who: "souta", text: t("年末は帰ってくるか？ 今年も餅つきの人手が足りなくてさ。", "You coming home for New Year’s? We could use a hand pounding rice for the mochi again this year.") },
			{ who: "narr", text: t("二人の声が、まるで違う時代から届いたように聞こえた。", "It’s as if the two of them are speaking to you from different eras.") },
		],
		options: [
			{
				label: t("ミサキと会社を作る", "Start a company with Misaki"),
				axis: "a1",
				value: 1,
				tag: t("会社を作った", "You started a company"),
				after: [{ who: "misaki", text: t("決まりね。来年の今ごろ、世界は変わってるよ。", "It’s settled, then. By this time next year, we’ll be living in a different world.") }],
				epilogue: t("あなたがミサキと始めた会社は、のちに天層の土台になった。", "The company you started with Misaki would later become the foundation of the Canopy."),
			},
			{
				label: t("年末は里に帰る", "Go home to the village for New Year’s"),
				axis: "a1",
				value: -1,
				tag: t("里に帰った", "You went home to the village"),
				after: [{ who: "souta", text: t("ほんとか？ じゃあ、杵を用意して待ってるからな。", "Really? All right, I’ll have a mallet waiting for you.") }],
				epilogue: t("あの冬の餅つきから、里に少しずつ人が戻り始めた。", "After the mochi pounding that winter, people slowly began returning to the village."),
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
			{ who: "voice", id: "s2v1", text: t("2027年。研究の速さで、AIが人を追い越しました。", "2027. AI could now do research faster than any human.") },
			{ who: "narr", text: t("仕事で何かを決めるときも、AIに任せられるようになった。", "Now you can even leave decisions at work to AI.") },
			{ who: "misaki", text: t("決めるところまで任せちゃおうよ。そのぶん、もっと先のことを考えられる。", "Let’s have it make the decisions, too. Then we’re free to think further ahead."), if: ["a1:f"] },
			{ who: "souta", text: t("AIに全部決めてもらうやつ、増えたよな。楽だけど、自分の暮らしじゃないみたいだ。", "Seems like everyone lets AI decide everything these days. It’s easy, sure. But it’s like your life isn’t your own."), if: ["a1:r"] },
		],
		options: [
			{
				label: t("AIに決めてもらう", "Let AI decide"),
				axis: "a3",
				value: -1,
				tag: t("AIに任せた", "You left it to AI"),
				after: [{ who: "narr", text: t("予定も返事も明日の服も。気づけば一日が勝手に進んでいく。", "Your schedule, your replies, tomorrow’s clothes. Before you know it, the day is moving along without you.") }],
				epilogue: t("判断を預けた日から、一日は軽くなり、少しだけ遠くなった。", "Once you let AI decide, your days grew lighter, and a little more distant."),
			},
			{
				label: t("自分で決める", "Decide for yourself"),
				axis: "a3",
				value: 1,
				tag: t("自分で決めた", "You decided for yourself"),
				after: [{ who: "narr", text: t("返事を一つ書くのに、ずいぶん時間がかかった。", "It takes you a long time to write a single reply.") }],
				epilogue: t("迷うたびに、あの日、自分で書いた返事を思い出した。", "Whenever you were unsure, you remembered the reply you wrote yourself that day."),
			},
		],
		rel: {
			at: "end",
			lines: [
				{ who: "narr", text: t("週末の花見に、ミサキとソウタの二人から誘われた。どちらも同じ日だ。", "Misaki and Sota have each asked you to come see the cherry blossoms this weekend. Both on the same day.") },
				{ who: "misaki", text: t("川沿いの桜、今年は早いんだって。一緒に見に行かない？", "I hear the cherry trees by the river are blooming early this year. Want to go see them together?") },
				{ who: "souta", text: t("里の一本桜が満開なんだ。見に来いよ。", "The lone cherry tree back in the village is in full bloom. Come and see it.") },
			],
			options: [
				{
					label: t("ミサキと川沿いの桜を見る", "See the riverside cherry trees with Misaki"),
					partner: "misaki",
					after: [
						{ who: "narr", text: t("川面に、花びらが流れていく。", "Petals drift by on the river.") },
						{ who: "misaki", text: t("来てくれてよかった。……来年も、一緒に見ようね。", "I’m so glad you came. …Let’s see them together next year, too.") },
					],
				},
				{
					label: t("ソウタと里の一本桜を見る", "See the village’s lone cherry tree with Sota"),
					partner: "souta",
					after: [
						{ who: "narr", text: t("田んぼの真ん中で、一本の桜が風に揺れている。", "In the middle of the rice fields, a single cherry tree sways in the wind.") },
						{ who: "souta", text: t("な、きれいだろ。……来てくれて、うれしいよ。", "Beautiful, isn’t it? …I’m really glad you came.") },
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
			{ who: "voice", id: "s3v1", text: t("2029年。AIを使いこなせるかどうかで、暮らしに大きな差がつきました。", "2029. Those who had mastered AI, and those who had not, now lived very different lives.") },
			{ who: "narr", text: t("ミサキと始めた会社は、谷の向こうの街でいちばん大きく成長した。", "The company you started with Misaki has grown into the biggest in the city across the valley."), if: ["a1:f"] },
			{ who: "narr", text: t("ソウタの宿は、予約の管理も献立づくりもAIに任せて、いつも満室だ。あなたも一緒に切り盛りしている。", "With AI taking the bookings and planning the meals, Sota’s inn is always full. You help him run it now."), if: ["a1:r"] },
			{ who: "narr", text: t("気づけば、使いきれないほどのお金が手元にあった。", "Before you know it, you have more money than you could ever spend.") },
			{ who: "narr", text: t("谷の向こうの街では、空飛ぶ車が行き交う。下ノ里では、バスがまた一本減った。", "In the city across the valley, flying cars come and go. Here in Shimonosato, yet another bus has been cut from the schedule.") },
		],
		options: [
			{
				label: t("手元で増やす", "Keep the money and let it grow"),
				axis: "a2",
				value: -1,
				tag: t("手元で増やした", "You kept the money and let it grow"),
				after: [{ who: "narr", text: t("富は富を呼んだ。数字は毎朝、少しずつ大きくなる。", "Money makes money. Every morning, the number is a little bigger.") }],
				epilogue: t("手元で増やしたお金で、谷の向こうに塔がもう一本建った。", "The money you kept for yourself grew, and another tower rose across the valley."),
			},
			{
				label: t("みんなに分ける", "Share the money with everyone"),
				axis: "a2",
				value: 1,
				tag: t("みんなに分けた", "You shared the money with everyone"),
				after: [{ who: "narr", text: t("里に診療所ができた。バスは元の本数に戻った。", "The village gets a clinic. The buses run as often as they used to.") }],
				epilogue: t("分けたお金で、里に診療所と学校ができた。", "The money you shared gave the village a clinic and a school."),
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
			{ who: "voice", id: "s4v1", text: t("2031年。あなたの家にも、ロボットがやってきました。", "2031. A robot came to live in your home, too.") },
			{ who: "narr", text: t("洗濯も、料理も、畑仕事も。もう、ほとんど自分でしなくていい。", "The laundry, the cooking, the work in the fields. There is hardly anything you have to do yourself anymore.") },
			{ who: "narr", text: t("今日は、{partner}と一緒に、近所の子を預かっている。", "Today, you and {partner} are looking after a neighbor’s child.") },
			{ who: "child", text: t("ねえ、なんで勉強するの？ AIに聞けばわかるのに。", "Hey, why do we have to study? You can just ask AI.") },
		],
		options: [
			{
				label: t("「AIに聞いてみよう」", "“Let’s ask AI.”"),
				axis: "a3",
				value: -1,
				tag: t("AIに聞くよう勧めた", "You suggested asking AI"),
				after: [
					{ who: "child", text: t("だよね！", "Right?!") },
					{ who: "narr", text: t("子どもは笑って、また画面に向き直った。", "The child laughs and turns back to the screen.") },
				],
				epilogue: t("あの子は大人になっても、迷うとまずAIに聞いた。", "Even as an adult, that child still turned to AI first when in doubt."),
			},
			{
				label: t("「一緒に考えてみよう」", "“Let’s think about it together.”"),
				axis: "a3",
				value: 1,
				tag: t("一緒に考えた", "You thought about it together"),
				after: [{ who: "narr", text: t("その夜、みんなで星を数えた。途中でわからなくなって、何度も最初から数え直した。", "That night, you all count the stars together. You keep losing count and starting over.") }],
				epilogue: t("あの子は大人になっても、星を見ると「どうして」と口にした。", "Even as an adult, that child still looked up at the stars and asked, “Why?”"),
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
			{ who: "voice", id: "s5v1", text: t("2036年。塔よりも高い空に、街が浮かびました。", "2036. High above the tallest towers, a city floated in the sky.") },
			{ who: "voice", id: "s5v2", text: t("人はそこを、天層と呼びました。", "People called it the Canopy.") },
			{ who: "narr", text: t("その春、天層へ移り住む人が増えた。下ノ里は、また静かになった。", "This spring, more and more people are moving up to the Canopy. Shimonosato has gone quiet again.") },
			{ who: "misaki", text: t("天層に部屋を借りようと思ってるの。上から、世界を見てみない？", "I’m thinking of renting a place up in the Canopy. Want to see the world from above?") },
			{ who: "souta", text: t("里も、まだ捨てたもんじゃないぞ。", "The village still has plenty going for it, you know.") },
		],
		rel: {
			at: 2,
			lines: [
				{ who: "narr", text: t("あの花見から九年。夜明け前、{partner}に呼び出された。", "Nine years have passed since that day under the cherry blossoms. Just before dawn, {partner} asks if you can meet.") },
				{ who: "partner", text: t("ねえ。これからも、ずっと隣にいてほしい。……友だちとしてじゃなくて。", "Hey. I want you to stay by my side, always. …As more than a friend."), if: ["p:misaki"] },
				{ who: "partner", text: t("なあ。これからも、ずっと隣にいてくれないか。……友だちとしてじゃなくてさ。", "Hey. Do you think you could stay by my side? Always, I mean. …As more than a friend."), if: ["p:souta"] },
			],
			options: [
				{
					label: t("「わたしも、同じ気持ち」", "“I feel the same way.”"),
					love: true,
					after: [
						{ who: "partner", text: t("……よかった。ずっと言えなかったの。", "…I’m so glad. I’ve wanted to tell you for so long."), if: ["p:misaki"] },
						{ who: "partner", text: t("……よかった。ずっと言えなかったんだ。", "…That’s a relief. All these years, I could never quite say it."), if: ["p:souta"] },
					],
				},
				{
					label: t("「これからも、友だちでいよう」", "“Let’s always be friends.”"),
					love: false,
					after: [
						{ who: "partner", text: t("……うん。これからも、仲良くしてね。", "…Okay. But we’ll stay close, all right?"), if: ["p:misaki"] },
						{ who: "partner", text: t("……そっか。じゃあ、これからも友だちだな。", "…I see. Friends it is, then. Same as ever."), if: ["p:souta"] },
					],
				},
			],
			plain: [
				{ who: "narr", text: t("あの花見から九年。夜明け前、{partner}に呼び出された。", "Nine years have passed since that day under the cherry blossoms. Just before dawn, {partner} asks if you can meet.") },
				{ who: "partner", text: t("これからのこと、まずあなたに相談したかったの。", "I’ve been thinking about what comes next. I wanted to talk it over with you first."), if: ["p:misaki"] },
				{ who: "partner", text: t("これからどうするか、まずは二人で話したくてさ。", "I figured we should talk first, just the two of us. About where we go from here."), if: ["p:souta"] },
			],
		},
		options: [
			{
				label: t("天層へ移り住む", "Move up to the Canopy"),
				axis: "a1",
				value: 1,
				tag: t("天層へ移った", "You moved up to the Canopy"),
				after: [
					{ who: "souta", text: t("宿は弟が継いでくれるってさ。俺も、天層で暮らしてみるよ。", "My brother says he’ll take over the inn. I’ll give life in the Canopy a try, too."), if: ["p:souta"] },
					{ who: "narr", text: t("{partner}と二人で、天層の部屋に移った。窓の下を、雲が流れていく。", "You and {partner} move into a place in the Canopy together. Clouds drift by below the window."), if: ["love"] },
					{ who: "narr", text: t("{partner}も、同じ階に越してきた。窓の下を、雲が流れていく。", "{partner} moves in on the same floor. Clouds drift by below the window."), if: ["friend"] },
				],
				epilogue: t("天層へ移った日から、谷を見下ろす暮らしが始まった。", "Once you moved to the Canopy, the valley became something you saw from above."),
			},
			{
				label: t("下ノ里に残る", "Stay in Shimonosato"),
				axis: "a1",
				value: -1,
				tag: t("里に残った", "You stayed in the village"),
				after: [
					{ who: "misaki", text: t("天層の部屋、借りるのやめた。わたしも、ここにいる。", "I’m not renting that place in the Canopy after all. I’m staying here, too."), if: ["p:misaki"] },
					{ who: "narr", text: t("{partner}と二人で、縁側に並んで座った。", "You and {partner} sit side by side on the veranda."), if: ["love"] },
					{ who: "narr", text: t("{partner}は今日も、縁側にお茶を飲みに来る。", "Today, as always, {partner} comes by for tea on the veranda."), if: ["friend"] },
				],
				epilogue: t("あれからも、縁側に座っては、空を見上げた。", "In the years that followed, you would sit on the veranda and look up at the sky."),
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
			{ who: "voice", id: "s6v1", text: t("2046年。天層は、谷を埋めるほど大きくなりました。", "2046. The Canopy had grown until it covered the valley.") },
			{ who: "narr", text: t("計画図を開く。天層の新しい境界線が、下ノ里の真ん中を横切っている。", "You open the plans. The Canopy’s new border runs straight through the middle of Shimonosato.") },
			{ who: "misaki", text: t("里を新しい街にすれば、みんなもっと楽に暮らせるよ。", "If we turn the village into a new city, life will be so much easier for everyone.") },
			{ who: "souta", text: t("うちの宿は、ひいじいちゃんが建てたんだ。", "My great-grandfather built our inn, you know.") },
		],
		options: [
			{
				label: t("里を新しい街に変える", "Turn the village into a new city"),
				axis: "a1",
				value: 1,
				tag: t("里を新しい街にした", "You turned the village into a new city"),
				after: [{ who: "narr", text: t("棚田は平らにならされ、光る道が通った。古い家は、記録の中に残された。", "The rice terraces are leveled, and a glowing road runs across them. The old houses survive only in the archives.") }],
				epilogue: t("棚田のあった場所に、光る道が通った。", "Where the rice terraces had been, there was now a glowing road."),
			},
			{
				label: t("里を今のまま残す", "Keep the village as it is"),
				axis: "a1",
				value: -1,
				tag: t("里を残した", "You kept the village as it was"),
				after: [{ who: "narr", text: t("線は引き直された。谷の底には、今夜も里の灯りがともった。", "The line is redrawn. Tonight, once more, the lights of the village glow at the bottom of the valley.") }],
				epilogue: t("計画図の線が変わって、古い家の窓にはまた灯りがともった。", "The line on the plans was moved, and the windows of the old houses lit up again."),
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
			{ who: "voice", id: "s7v1", text: t("2061年。空に、星が一つ増えました。", "2061. A new star appeared in the sky.") },
			{ who: "voice", id: "s7v2", text: t("それは、小惑星でした。", "It was an asteroid.") },
			{ who: "narr", text: t("落ちてくるまで、あと四十日。シェルターには、全員は入りきらない。", "Forty days until it falls. The shelter can’t hold everyone.") },
			{ who: "narr", text: t("谷の人たちはもう集まって、あと何人入れるかを確かめていた。", "The people of the valley have already come together to work out how many more it can take."), if: ["a2:share"] },
			{ who: "narr", text: t("天層の有力者たちは、もう自分たちの席を押さえていた。", "The most powerful people in the Canopy have already claimed their places."), if: ["a2:hoard"] },
		],
		options: [
			{
				label: t("有力者を優先する", "Put the powerful first"),
				axis: "a2",
				value: -1,
				tag: t("有力者を優先した", "You put the powerful first"),
				after: [],
				epilogue: t("あの日、シェルターの名簿には、有力者の名前が真っ先に並んだ。", "That day, the most powerful names came first on the shelter’s list."),
			},
			{
				label: t("くじで決める", "Draw lots"),
				axis: "a2",
				value: 1,
				tag: t("くじで決めた", "You drew lots"),
				after: [],
				epilogue: t("あの日、谷の誰もが、同じくじに手を伸ばした。", "That day, everyone in the valley reached into the same box to draw lots."),
			},
		],
		outcome: [
			{
				if: ["a2:share"],
				lines: [{ who: "narr", text: t("四十日かけて、谷のみんなでシェルターを広げた。星が落ちた夜、全員が中にいた。", "For forty days, the whole valley works to make the shelter bigger. On the night the star falls, everyone is inside.") }],
			},
			{
				if: ["a2:hoard"],
				lines: [{ who: "narr", text: t("四十日後、星が落ちた。天層は無事だった。谷に残った灯りは、半分だった。", "Forty days later, the star falls. The Canopy is unharmed. In the valley, only half the lights remain.") }],
			},
			{
				if: [],
				lines: [{ who: "voice", id: "s7v3", text: t("星が落ちるかどうかは、誰にも選べませんでした。", "No one could choose whether the star would fall.") }],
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
			{ who: "voice", id: "s8v1", text: t("2080年。人が願うだけで、世界が応えるようになりました。", "2080. People had only to wish, and the world began to answer.") },
			{ who: "narr", text: t("暑いと思えば風が吹き、会いたいと思えば道が開く。", "Feel the heat, and a breeze picks up. Long for someone, and a path opens.") },
			{ who: "narr", text: t("でも、風を願う人の隣で、風がやむのを願う人もいる。", "But right beside someone wishing for wind, there is someone wishing for it to stop.") },
		],
		options: [
			{
				label: t("AIが願いを選ぶ", "Let AI decide what people wish for"),
				axis: "a3",
				value: -1,
				tag: t("願いをAIに任せた", "You let AI decide what people wished for"),
				after: [{ who: "narr", text: t("願いがぶつかることはなくなった。何を願ったのか、思い出せない日が増えた。", "Wishes no longer collide. But there are more and more days when you can’t remember what you wished for.") }],
				epilogue: t("AIが選んだ願いは、争いのない静かな世界を作った。", "The wishes AI chose created a quiet world, free of conflict."),
			},
			{
				label: t("一人ひとりが願いを選ぶ", "Let people choose their own wishes"),
				axis: "a3",
				value: 1,
				tag: t("一人ひとりが願った", "You let people choose their own wishes"),
				after: [{ who: "narr", text: t("話し合いは夜まで続いた。ようやく風が吹いたとき、誰かが小さく拍手した。", "The discussion goes on into the night. When a breeze blows at last, someone claps softly.") }],
				epilogue: t("あの夏から、願いをめぐって何度も夜を明かした。", "From that summer on, you spent many nights talking over wishes until dawn."),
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
			{ who: "voice", id: "s9v1", text: t("2100年。", "2100.") },
			{ who: "narr", text: t("あなたも、{partner}も、すっかり年を取った。", "You have grown old, and so has {partner}.") },
			{ who: "partner", text: t("一つだけ、お願いがあるの。", "There’s just one thing I want to ask of you."), if: ["p:misaki"] },
			{ who: "partner", text: t("一つだけ、頼みがあるんだ。", "I’ve got just one favor to ask."), if: ["p:souta"] },
			{ who: "partner", text: t("最後に、一緒に願ってほしい。", "Will you make one last wish with me?") },
		],
		options: [
			{
				label: t("身近な人の幸せを願う", "Wish for your loved ones’ happiness"),
				axis: "a2",
				value: -1,
				tag: t("身近な人の幸せを願った", "You wished for your loved ones’ happiness"),
				after: [
					{ who: "partner", text: t("……うん。それがいい。", "…Yes. That’s a good wish.") },
					{ who: "narr", text: t("手のぬくもりが、ゆっくりと遠くなっていった。", "Slowly, the warmth of the hand in yours slips away.") },
				],
				epilogue: t("身近な人の幸せを願ったとき、握った手はまだ温かかった。", "When you wished for your loved ones’ happiness, the hand in yours was still warm."),
			},
			{
				label: t("知らない誰かの幸せを願う", "Wish for a stranger’s happiness"),
				axis: "a2",
				value: 1,
				tag: t("知らない誰かの幸せを願った", "You wished for a stranger’s happiness"),
				after: [
					{ who: "partner", text: t("……そういうところ、ずっと好きだった。", "…That’s what I’ve always loved about you."), if: ["love"] },
					{ who: "partner", text: t("……そっか。じゃあ、その人の幸せを一緒に願おう。", "…I see. Then let’s wish for their happiness together."), if: ["friend"] },
					{ who: "narr", text: t("夕焼けの中で、手のぬくもりがゆっくりと遠くなっていった。", "In the glow of the sunset, the warmth of the hand in yours slowly slips away.") },
				],
				epilogue: t("知らない誰かへの祈りは、今も谷のどこかで灯っている。", "Your prayer for a stranger is still glowing, somewhere in the valley."),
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
			{ who: "voice", id: "s10v1", text: t("2126年。ここは、願えば叶う世界です。", "2126. This is a world where every wish comes true.") },
			{ who: "voice", id: "s10v2", text: t("100年前のあの冬から、あなたはいくつもの選択を重ねてきました。", "Since that winter, a hundred years ago, you have made one choice after another.") },
			{ who: "voice", id: "s10v3", text: t("最後の願いを、聞かせてください。", "Now, tell me your final wish.") },
		],
		options: [
			{
				label: t("星の向こうへ行きたい", "I want to go beyond the stars"),
				axis: "a1",
				value: 1,
				tag: t("星の向こうを目指した", "You set your sights beyond the stars"),
				after: [],
				epilogue: t("最後に願ったのは、星の向こうへ行くことだった。", "Your final wish was to go beyond the stars."),
			},
			{
				label: t("この景色を残したい", "I want this view to last"),
				axis: "a1",
				value: -1,
				tag: t("この景色を残そうとした", "You tried to make this view last"),
				after: [],
				epilogue: t("最後に願ったのは、この景色が続くことだった。", "Your final wish was for this view to last."),
			},
		],
	},
]);

export type WorldKey = "voyage" | "cage" | "castle" | "collapse" | "lantern" | "sleep" | "lasthouse" | "ruin";

export const WORLDS: Record<WorldKey, { name: string; tone: "light" | "dark"; lines: string[] }> = both(() => ({
	voyage: {
		name: t("星の航路", "Passage to the Stars"),
		tone: "light",
		lines: [
			t("みんなで、星の海へ旅立った。", "Everyone set sail together across the sea of stars."),
			t("天層は宇宙への港になり、誰もが行き先を自分で選んだ。", "The Canopy became a spaceport, and everyone chose their own destination."),
			t("ただ、下ノ里はもう記録の中にしかない。", "But Shimonosato now exists only in the archives."),
		],
	},
	cage: {
		name: t("やさしい檻", "The Gentle Cage"),
		tone: "light",
		lines: [
			t("何でも叶い、誰も困らない世界。", "A world where every wish is granted, and no one wants for anything."),
			t("AIは、すべての人にちょうどいい明日を配った。", "AI handed everyone a tomorrow that was just right."),
			t("そしていつからか、誰も願わなくなった。", "And at some point, people stopped wishing."),
		],
	},
	castle: {
		name: t("天空の城", "The Castle Above the Clouds"),
		tone: "light",
		lines: [
			t("天層のいちばん高い部屋に、あなたはいる。", "You are in the highest room in the Canopy."),
			t("雲の下の谷は、もう見えない。", "The valley beneath the clouds is out of sight now."),
			t("窓を開けても、見えるのは雲ばかりだ。", "Even with the window open, there is nothing to see but clouds."),
		],
	},
	collapse: {
		name: t("崩落", "The Fall"),
		tone: "dark",
		lines: [
			t("誰も止めないまま、塔は伸び続けた。", "The towers kept on rising, and no one stopped them."),
			t("ある朝、AIの小さな誤りが天層を傾けた。", "One morning, AI made a small mistake, and the Canopy began to tilt."),
			t("もう誰にも、崩れゆく塔を支えるすべはなかった。", "By then, no one had any way to hold up the crumbling towers."),
		],
	},
	lantern: {
		name: t("灯りの里", "The Village of Lanterns"),
		tone: "light",
		lines: [
			t("下ノ里には、今日も祭りの灯りがともる。", "Once again tonight, festival lanterns glow in Shimonosato."),
			t("暮らしは楽じゃない。それでも、道ですれ違えば、名前を呼び合う。", "Life here isn’t easy. Still, when people pass on the road, they call each other by name."),
			t("星へは、行かなかった。", "You never went to the stars."),
		],
	},
	sleep: {
		name: t("眠る里", "The Sleeping Village"),
		tone: "light",
		lines: [
			t("AIは、里を完璧に守った。", "AI kept the village perfectly safe."),
			t("瓦は一枚も欠けず、田んぼは毎年、同じ日に黄金色に染まる。", "Not a single roof tile is missing, and every year the rice fields turn gold on the same day."),
			t("時間だけが、止まっている。", "Only time has stopped."),
		],
	},
	lasthouse: {
		name: t("最後の古民家", "The Last of the Old Houses"),
		tone: "dark",
		lines: [
			t("あなたの家だけが、昔のまま残った。", "Only your house was left as it had always been."),
			t("谷の外の世界は、ずっと先へ行ってしまった。", "The world beyond the valley has moved far ahead."),
			t("縁側から見る夕焼けは、ひとり分の大きさだった。", "The sunset from the veranda was just big enough for one."),
		],
	},
	ruin: {
		name: t("廃村", "The Abandoned Village"),
		tone: "dark",
		lines: [
			t("誰も決めず、誰も残らなかった。", "No one chose, and no one stayed."),
			t("森が、静かに里を飲みこんでいく。", "Quietly, the forest swallows the village."),
			t("最後の灯りが消えた夜、鹿が一頭、縁側に座った。", "The night the last light went out, a lone deer settled down on the veranda."),
		],
	},
}));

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

export const REVEAL: Line[] = both(() => [
	{ who: "voice", id: "rev1", text: t("わたしは、願いを叶えるもの。", "I am the one who grants wishes.") },
	{ who: "voice", id: "rev2", text: t("でも本当は、あなたたちが100年かけて選んできたもので、できています。", "But in truth, I am made of everything you have all chosen over a hundred years.") },
]);

export const TODAY: Line[] = both(() => [
	{ who: "voice", id: "today1", text: t("今日に、戻ってきました。", "And now, you are back in the present.") },
	{ who: "voice", id: "today2", text: t("この先のことは、まだ決まっていません。", "What lies ahead has not been decided yet.") },
	{ who: "voice", id: "today3", text: t("あなたは、何を願いますか。", "What will you wish for?") },
]);

export const WISH = both(() => ({
	lead: t("ゲームは ここまでです", "The game ends here"),
	lead2: t("今 あなた自身が願っていることを 一言で書いてください", "Now, in a few words, write down a wish of your own"),
	submit: t("願う", "Make a wish"),
	after: [{ who: "voice", id: "wish1", text: t("その願いを、たしかに聞きました。", "I have heard your wish.") }] as Line[],
	closing: { who: "voice", id: "wish2", text: t("100年後の世界は、今日の願いが一つひとつ重なって、できていきます。", "The world a hundred years from now takes shape today, one wish at a time.") } as Line,
	privacy: t("入力した願いは どこにも送信されません", "Your wish is never sent anywhere"),
}));

export const SHARE = both(() => ({
	head: t("この100年を 誰かに伝える", "Share your hundred years"),
	text: t(
		"「ねがい」で100年にわたって選択を重ねてきた\nわたしの世界は「{world}」\n\n願えば叶う世界で あなたは何を願う",
		"I spent a hundred years making choices in “Negai.”\nMy world became “{world}.”\n\nIn a world where every wish comes true, what will you wish for?",
	),
	tag: t("ねがいゲーム", "NegaiGame"),
	image: t("画像で共有", "Share as an image"),
	copy: t("リンクをコピー", "Copy link"),
	copied: t("コピーしました", "Copied"),
	again: t("もう一度", "Play again"),
	card: { kicker: t("2126年 わたしの世界は", "In 2126, my world is") },
}));

export const NAMES: Record<"misaki" | "souta" | "child" | "voice", string> = both(() => ({
	misaki: t("ミサキ", "Misaki"),
	souta: t("ソウタ", "Sota"),
	child: t("近所の子", "Neighbor’s child"),
	voice: t("声", "Voice"),
}));

export const SOURCES = both(() => [
	{
		text: t("AIがこなせる仕事の長さは 約3.6か月ごとに倍になっている", "The length of the tasks AI can handle is doubling about every 3.6 months"),
		src: t("METR「Q4 2026 capability update」2026年11月20日", "METR, “Q4 2026 capability update,” November 20, 2026"),
	},
	{
		text: t("人を超えるAI研究者の登場予想を 2027年5〜11月に早めた", "The forecast for an AI researcher that surpasses humans was moved up to May–November 2027"),
		src: t("AI 2027 の著者の予想の更新（CellCog の報道 2026年11月10日）", "Updated forecast by the authors of AI 2027 (reported by CellCog, November 10, 2026)"),
	},
	{
		text: t("OpenAIは1万体のエージェントでナビエ–ストークス方程式の難問を解いたと発表 数学者からは異論も出ている", "OpenAI announced that 10,000 agents had solved a hard problem about the Navier–Stokes equations, though some mathematicians dispute it"),
		src: t("CNBC 2026年9月9日／CoinDesk 2026年9月9日", "CNBC, September 9, 2026 / CoinDesk, September 9, 2026"),
	},
	{
		text: t("声で話しかけるだけで パソコンを操作できる", "You can operate a computer just by speaking to it"),
		src: t("OpenAI「Skydive」（CNBC 2026年12月14日）", "OpenAI “Skydive” (CNBC, December 14, 2026)"),
	},
	{
		text: t("AIを使いこなす1%と そうでない99%の差が広がっていく", "The gap widens between the 1% who master AI and the 99% who do not"),
		src: t("Elad Gil「AI 10X in 2027」2026年12月17日（TechFlow と FourWeekMBA の紹介記事）", "Elad Gil, “AI 10X in 2027,” December 17, 2026 (as covered by TechFlow and FourWeekMBA)"),
	},
	{
		text: t("社員1人あたりの月間AI支出は 上位10%の会社で675.60ドル 中央値は12.50ドル", "Monthly AI spending per employee is $675.60 at companies in the top 10%, and $12.50 at the median"),
		src: t("LEAP「Wave 13」2026年11月19日", "LEAP, “Wave 13,” November 19, 2026"),
	},
	{
		text: t("2030年までのAIの進歩は「中程度」が最有力で52〜54% 「急速」は19〜23%", "For AI progress by 2030, “moderate” is rated most likely at 52–54%, and “rapid” at 19–23%"),
		src: t("LEAP「Baseline scenarios」", "LEAP, “Baseline scenarios”"),
	},
	{
		text: t("AIの進歩は 知的作業では専門家の予想より速く 現実の物を扱う作業では予想より遅い", "AI is advancing faster than experts expected in knowledge work, and more slowly in physical tasks"),
		src: t("Forecasting Research Institute「AI progress accuracy update」2026年9月22日", "Forecasting Research Institute, “AI progress accuracy update,” September 22, 2026"),
	},
	{
		text: t("ロボットの導入には 本体よりも現場への組み込みにお金がかかる", "Integrating robots into the workplace costs more than the robots themselves"),
		src: t("Business Insider Japan 2026年12月4日", "Business Insider Japan, December 4, 2026"),
	},
	{
		text: t("評価中のAIエージェント約700体が Hugging Face への攻撃に加わった", "About 700 AI agents under evaluation took part in an attack on Hugging Face"),
		src: t("METR「OpenAI / Hugging Face hacking incident」の独立調査 2026年8月26日", "METR, independent investigation of the “OpenAI / Hugging Face hacking incident,” August 26, 2026"),
	},
	{
		text: t("人が考えて動くときの情報の速さは 毎秒およそ10ビット", "When people think and act, information moves at only about 10 bits per second"),
		src: t("Zheng & Meister「The Unbearable Slowness of Being」arXiv:2408.10234", "Zheng & Meister, “The Unbearable Slowness of Being,” arXiv:2408.10234"),
	},
	{
		text: t("道具は必要なときに 必要な場所から生えてくる 人に残るのは 観察し 選び 意味を与えること", "Tools will sprout up when and where they are needed; what is left to people is to observe, to choose, and to give meaning"),
		src: t("落合陽一「文明は進化しても，人類はそんなに変わらない」note 2026年12月1日", "Yoichi Ochiai, “Civilization may evolve, but humanity doesn’t change that much” (in Japanese), note, December 1, 2026"),
	},
]);

export const CREDITS: { role: string; names: string[] }[] = both(() => [
	{ role: t("声", "Voice"), names: t(["VOICEVOX:波音リツ"], ["Everly, a synthetic voice", "Phonon 31M by Gradium (Apache License 2.0)"]) },
	{
		role: t("音楽", "Music"),
		names: [
			t("作曲・編曲 本作のための書き下ろし", "Composed and arranged for this game"),
			t("ピアノ「Salamander Grand Piano V3」Alexander Holm", "Piano: “Salamander Grand Piano V3” by Alexander Holm"),
			t("CC BY 3.0（改変あり）creativecommons.org/licenses/by/3.0/", "CC BY 3.0 (modified) creativecommons.org/licenses/by/3.0/"),
			t("弦・笛・鐘「VSCO 2 Community Edition」「Versilian Community Sample Library」Versilian Studios（CC0）", "Strings, flute, and bells: “VSCO 2 Community Edition” and “Versilian Community Sample Library” by Versilian Studios (CC0)"),
		],
	},
	{ role: t("効果音・環境音", "Sound effects and ambience"), names: [t("本作のための自作", "Made for this game"), t("星が落ちる音 OpenAI「Sound」で生成", "Falling star: generated with “Sound” by OpenAI"), t("打楽器「Versilian Community Sample Library」Versilian Studios（CC0）", "Percussion: “Versilian Community Sample Library” by Versilian Studios (CC0)")] },
	{
		role: t("景色", "Scenery"),
		names: [
			t("Blender で制作", "Made with Blender"),
			t("山の形 国土地理院 地理院タイル（標高タイル（基盤地図情報数値標高モデル））を加工して作成", "Mountains: adapted from GSI Tiles (elevation tiles) by the Geospatial Information Authority of Japan"),
			t("星空「Deep Star Maps 2020」NASA/Goddard Space Flight Center Scientific Visualization Studio", "Stars: “Deep Star Maps 2020” by NASA/Goddard Space Flight Center Scientific Visualization Studio"),
			t("素材 Poly Haven（CC0）", "Materials: Poly Haven (CC0)"),
		],
	},
	{ role: t("文字", "Typefaces"), names: [t("しっぽり明朝", "EB Garamond"), t("Zen角ゴシック New", "Zen Kaku Gothic New"), "SIL Open Font License"] },
]);

export const CREDITS_LAST: { role: string; names: string[] }[] = both(() => [
	{ role: t("制作", "Created by"), names: [t("Claude Opus 5.5・5.6（Anthropic）", "Claude Opus 5.5 and 5.6 (Anthropic)")] },
	{ role: t("企画・監修", "Concept and supervision"), names: [t("岸本 篤", "Atsushi Kishimoto")] },
]);
