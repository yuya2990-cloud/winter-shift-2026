/**
 * 2026 冬期講習 シフト希望フォーム 自動生成スクリプト
 *
 * 使い方:
 *   1. https://script.google.com/ を開き「新しいプロジェクト」
 *   2. このファイルの中身を全部コピペ
 *   3. 上部の実行ボタンで createWinterShiftForm を実行（初回は権限承認）
 *   4. 実行ログに表示される「編集URL」でフォームを開き、見た目を確認
 *   5. 「公開URL」を講師に配布
 *
 * 名簿を更新したい時はこのファイルの配列を書き換えて再実行してください。
 */

// ========== 設定 ==========
const FORM_TITLE = "2026 冬期講習 チューターシフト希望表";
const FORM_DESCRIPTION =
  "〇=勤務可能、✖=勤務不可能、◎=優先\n" +
  "締切: 12/4(金)\n" +
  "※12/23(水)まで通常シフトとします。1/7(木)より通常シフトに戻ります。\n" +
  "※◎は 12/24・25 のどうしても入りたい枠に1つまで使えます。";

// true にすると Google アカウントのメアドを自動収集（重複提出防止・回答編集可）
// 講師が社用/個人アカウントで迷う場合は false のままで
const COLLECT_EMAIL = false;

// ========== 名簿 ==========
// name = 表示する氏名 / yomi = ソート用のよみがな（ひらがな、姓名スペース区切り）
// ※ よみは暫定推測。必ず確認して修正してください
const KASHIWA_ROSTER = [
  { name: "小泓 拓真",     yomi: "こぶち たくま" },
  { name: "中村 愼",       yomi: "なかむら しん" },
  { name: "中島 央資",     yomi: "なかじま おうすけ" },
  { name: "湯浅 凛太郎",   yomi: "ゆあさ りんたろう" },
  { name: "福井 健太",     yomi: "ふくい けんた" },
  { name: "阿部 光生",     yomi: "あべ こうき" },
  { name: "佐甲 遼",       yomi: "さこう りょう" },
  { name: "山田 祥平",     yomi: "やまだ しょうへい" },
  { name: "大瀧 昂季",     yomi: "おおたき こうき" },
  { name: "佐山 奈々実",   yomi: "さやま ななみ" },
  { name: "須賀 琉斗",     yomi: "すが るうと" },
  { name: "西森 花凜",     yomi: "にしもり かりん" },
  { name: "石井 美帆",     yomi: "いしい みほ" },
  { name: "石黒 大志",     yomi: "いしぐろ たいし" },
  { name: "山口 怜太",     yomi: "やまぐち りょうた" },
  { name: "村上 海惟",     yomi: "むらかみ かい" },
  { name: "田沼 志織",     yomi: "たぬま しおり" },
  { name: "宮下 侑也",     yomi: "みやした ゆうや" },
  { name: "窪田 暁",       yomi: "くぼた あきら" },
  { name: "川田 健仁",     yomi: "かわだ けんと" },
  { name: "長谷川 心暉",   yomi: "はせがわ てるき" },
  { name: "福西 美玲",     yomi: "ふくにし みれい" },
  { name: "菊地 心春",     yomi: "きくち こはる" },
  { name: "菱谷 大地",     yomi: "ひしたに だいち" },
  { name: "鈴木 桜子",     yomi: "すずき さくらこ" },
  { name: "高浦 理世",     yomi: "たかうら りよ" },
  { name: "花岡 巧真",     yomi: "はなおか たくま" },
  { name: "近藤 未侑",     yomi: "こんどう みう" },
  { name: "山口 未来",     yomi: "やまぐち みく" },
  { name: "猪狩 茉子",     yomi: "いがり まこ" },
  { name: "渡邉 海",       yomi: "わたなべ かい" },
  { name: "清水 悠真",     yomi: "しみず ゆうま" },
  { name: "石川 心葉",     yomi: "いしかわ ここは" },
  { name: "飯田 早紀",     yomi: "いいだ さき" },
  { name: "安川 隼平",     yomi: "やすかわ しゅんぺい" },
  { name: "谷山 菜津子",   yomi: "たにやま なつこ" },
  { name: "中村 慧",       yomi: "なかむら けい" },
  { name: "朝比奈 桜",     yomi: "あさひな さくら" },
  { name: "小嶋 晃平",     yomi: "おじま こうへい" },
  { name: "西川 蒼太",     yomi: "にしかわ そうた" },
  { name: "上野 いより",   yomi: "うえの いより" },
];

const TSUDANUMA_ROSTER = [
  { name: "野田 栄美",     yomi: "のだ えみ" },
  { name: "山下 皓人",     yomi: "やました ひろと" },
  { name: "荒澤 希音",     yomi: "あらさわ ねね" },
  { name: "丹野 杏",       yomi: "たんの あんず" },
  { name: "長谷川 翔哉",   yomi: "はせがわ しょうや" },
  { name: "濱口 賢太",     yomi: "はまぐち けんた" },
  { name: "山田 夏碧",     yomi: "やまだ なつみ" },
  { name: "芦沢 凜",       yomi: "あしざわ りん" },
  { name: "飯島 颯大",     yomi: "いいじま そうた" },
  { name: "泉澤 由羽",     yomi: "いずみさわ ゆう" },
  { name: "小林 明日香",   yomi: "こばやし あすか" },
  { name: "村田 彩花",     yomi: "むらた あやか" },
  { name: "山内 陵太",     yomi: "やまうち りょうた" },
  { name: "山中 志織",     yomi: "やまなか しおり" },
  { name: "青木 海周宇",   yomi: "あおき かいしゅう" },
  { name: "岩井 航星",     yomi: "いわい こうせい" },
  { name: "江間 亮太",     yomi: "えま りょうた" },
  { name: "徳永 桃子",     yomi: "とくなが ももこ" },
  { name: "峯岸 全",       yomi: "みねぎし ぜん" },
  { name: "山口 源喜",     yomi: "やまぐち げんき" },
  { name: "松田 唯愛",     yomi: "まつだ ゆいな" },
  { name: "上野 真琉",     yomi: "うえの まる" },
  { name: "市原 柊花",     yomi: "いちはら しゅうか" },
  { name: "黒澤 俊夢",     yomi: "くろさわ たかむ" },
  { name: "佐藤 宏太",     yomi: "さとう こうた" },
  { name: "佐藤 壮真",     yomi: "さとう そうま" },
  { name: "曽我 隆仁",     yomi: "そが りゅうと" },
  { name: "土田 莉子",     yomi: "つちだ りこ" },
  { name: "野田 奈央",     yomi: "のだ なお" },
  { name: "細尾 律希",     yomi: "ほそお りつき" },
  { name: "町田 優奈",     yomi: "まちだ ゆうな" },
  { name: "石川 葉月",     yomi: "いしかわ はづき" },
  { name: "岩井中 愛結",   yomi: "いわいなか あゆ" },
  { name: "宇野 智朗",     yomi: "うの ともろう" },
  { name: "漆原 結太",     yomi: "うるしはら ゆうた" },
  { name: "加藤 凛香",     yomi: "かとう りんか" },
  { name: "古賀 陽裕",     yomi: "こが はるひ" },
  { name: "志摩 呼春",     yomi: "しま こはる" },
  { name: "竹内 花織",     yomi: "たけうち かおり" },
  { name: "二國 悠生",     yomi: "にくい ゆうい" },
];

// ========== 日程 ✖ 前半開始時刻 ==========
// [日付ラベル, 柏の前半開始時刻, 津田沼の前半開始時刻]
const SCHEDULE = [
  ["12/24(木)", "10:00〜", "10:00〜"],
  ["12/25(金)", "8:30〜",  "10:00〜"],
  ["12/26(土)", "7:30〜",  "8:00〜"],
  ["12/27(日)", "7:30〜",  "8:00〜"],
  ["12/28(月)", "7:30〜",  "8:00〜"],
  ["12/29(火)", "7:30〜",  "8:00〜"],
  ["12/30(水)", "8:00〜",  "8:00〜"],
  ["12/31(木)", "8:00〜",  "8:00〜"],
  ["1/1(金)",   "8:00〜",  "8:00〜"],
  ["1/2(土)",   "8:00〜",  "8:00〜"],
  ["1/3(日)",   "8:00〜",  "8:00〜"],
  ["1/4(月)",   "8:00〜",  "8:00〜"],
  ["1/5(火)",   "8:00〜",  "8:00〜"],
  ["1/6(水)",   "8:00〜",  "8:00〜"],
];

// ========== メイン ==========
function createWinterShiftForm() {
  const form = FormApp.create(FORM_TITLE);
  form.setDescription(FORM_DESCRIPTION);
  form.setCollectEmail(COLLECT_EMAIL);
  form.setProgressBar(true);
  form.setShowLinkToRespondAgain(false);

  // --- Q1: 校舎選択（後でセクション分岐を設定） ---
  const campusItem = form.addListItem()
    .setTitle("校舎を選択してください")
    .setRequired(true);

  // --- 柏セクション ---
  const kashiwaPage = form.addPageBreakItem().setTitle("柏 希望入力");
  addCampusSection(form, "柏", KASHIWA_ROSTER, 1); // 1 = 柏の前半時刻カラム

  // 柏セクションの末尾：送信へ飛ばすためのダミーページ
  const endKashiwaPage = form.addPageBreakItem().setTitle("回答を送信してください");
  endKashiwaPage.setGoToPage(FormApp.PageNavigationType.SUBMIT);

  // --- 津田沼セクション ---
  const tsudanumaPage = form.addPageBreakItem().setTitle("津田沼 希望入力");
  addCampusSection(form, "津田沼", TSUDANUMA_ROSTER, 2); // 2 = 津田沼の前半時刻カラム

  // --- 校舎選択の分岐を設定 ---
  campusItem.setChoices([
    campusItem.createChoice("柏", kashiwaPage),
    campusItem.createChoice("津田沼", tsudanumaPage),
  ]);

  Logger.log("=== 完成 ===");
  Logger.log("編集URL: " + form.getEditUrl());
  Logger.log("公開URL: " + form.getPublishedUrl());
}

// セクション内のアイテム追加
function addCampusSection(form, campusName, roster, timeColIndex) {
  // 氏名（よみ基準で50音順にソート）
  const sortedNames = roster.slice()
    .sort((a, b) => a.yomi.localeCompare(b.yomi, "ja"))
    .map(p => p.name);
  form.addListItem()
    .setTitle(`氏名（${campusName}）`)
    .setChoiceValues(sortedNames)
    .setRequired(true);

  // 日程ごとに前半・後半まとめてグリッドで聞く
  SCHEDULE.forEach(row => {
    const dateLabel = row[0];
    const frontTime = row[timeColIndex];
    form.addGridItem()
      .setTitle(dateLabel)
      .setRows([`前半 ${frontTime}`, "後半 16:00〜"])
      .setColumns(["〇", "✖"])
      .setRequired(true);
  });

  // ◎優先希望（12/24・25 の4枠から1つまで）
  const front24 = SCHEDULE[0][timeColIndex];
  const front25 = SCHEDULE[1][timeColIndex];
  form.addListItem()
    .setTitle(`◎優先希望（${campusName}）`)
    .setHelpText("12/24・25 でどうしても入りたい枠があれば1つだけ選択。無ければ「使わない」。")
    .setChoiceValues([
      "使わない",
      `12/24(木) 前半 ${front24}`,
      `12/24(木) 後半 16:00〜`,
      `12/25(金) 前半 ${front25}`,
      `12/25(金) 後半 16:00〜`,
    ])
    .setRequired(true);
}
