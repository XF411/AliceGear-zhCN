# 术语表的出处

`translations/glossary.tsv` 现有 9261 条。`source` 列的意思：

| 标记 | 条数 | 意思 |
|---|---|---|
| 国服 | 2513 | 与国服「机甲爱丽丝」（哔哩哔哩，2021-04-21～2022-04-21）的写法一致 |
| 台服 | 352 | 国服没有或明显译错，取台服「機戰少女Alice」（So-net，2019-01-23～2021-01-22）的写法，转成简体 |
| 世嘉版 | 7 | 取世嘉主机版《机甲少女★爱丽丝CS》官方简体页的写法 |
| 改译 | 479 | 有官方译名但没有照用，原译写在 `note` 里 |
| 原作译名 | 374 | 联动作品在原作里的通行中文名 |
| 社群 | 359 | 没有官方译名，取玩家和资料站的写法 |
| 规则 | 136 | 按 [style-guide.md](style-guide.md) 的称呼规则生成 |
| 自拟 | 5041 | 查不到中文写法，自己定的。汉字名直接转简体的也算在内 |

`confidence`：`high` 可直接用；`medium` 有依据但不唯一；`low` 多为音译或推测，发现更好的依据可以改。

只取了词、短语和技能说明里的固定短句，没有收录官方中文版的成段文字。改译名时先改 `glossary.tsv`，再重新切批次；已译的句子要另外查找替换。

## 主要依据

- 玩家项目 [MurakumoIndustries](https://github.com/MurakumoIndustries) 保存了国服（截至 2021-10-23）和台服（截至 2021-01-21）停服前的数据表，编号和日服相同，可以逐条对应。角色、武装、技能、敌人、素材、调查地图、饰品的官方译名主要来自这里。该项目没有写许可证，这里只引用名称和技能说明里的固定短句，用来对照译法。
- 国服公告来自 TapTap 官方账号、7723 手游网和 BWIKI 的转录。
- 旧民间汉化只用来参考用词。
- 《战斗女子学园》官方中文版把「咲」改成「樱」、「昴」改成「昂」（粒樱杏子、若叶昂），照用，不是错字。

括号里的数字是引用它的考据条目数。标「仅摘要」的网页没能打开原文，只看到搜索结果里的摘要，按二手依据看待。同一网页在不同条目里可能一处读过原文、一处只见摘要。

## 国服、台服、日服游戏数据（玩家整理）

- <https://github.com/MurakumoIndustries/Actress/blob/master/src/data/bilibili/skillpassive.json>（551）：電撃、重力、焼夷
- <https://github.com/MurakumoIndustries/Actress/blob/master/src/data/bilibili/skillactive.json>（551）：一斉射撃、旋回射撃、ピジョン
- <https://github.com/MurakumoIndustries/Gear/blob/master/src/data/bilibili/weapon.json>（436）：ヴァイス、シャード、エミッション
- <https://github.com/MurakumoIndustries/Actress/blob/master/src/data/bilibili/costume.json>（340）：幡ヶ谷婦人会、チーム・バーベナ、グラストカフェ
- <https://github.com/MurakumoIndustries/Frontier/blob/master/src/data/bilibili/maplist.json>（254）：レルネー宙域、エネアド宙域、エドフ宙域
- <https://github.com/MurakumoIndustries/Frontier/blob/master/src/data/bilibili/enemy.json>（161）：コア、特異型、属性亜種
- <https://github.com/MurakumoIndustries/Frontier/blob/master/src/data/bilibili/items.json>（160）：シェル、アニマ、ゴールド
- <https://github.com/MurakumoIndustries/Gear/blob/master/src/data/bilibili/equipment.json>（159）：トライステラ☆、東京シャード、エミッション
- <https://github.com/MurakumoIndustries/Actress/tree/master/src/data/bilibili>（157）：成子坂、AEGiS、成子坂製作所
- <https://github.com/MurakumoIndustries/Gear/blob/master/src/data/bilibili/material.json>（130）：ヴァイス、ショットギア、特異型
- <https://github.com/MurakumoIndustries/Actress/tree/master/src/data/sonet>（130）：成子坂、AEGiS、成子坂製作所
- <https://github.com/MurakumoIndustries/Gear/blob/master/src/data/bilibili/company.json>（50）：AEGiS兵器開発局、成子坂製作所、叢雲工業
- <https://github.com/MurakumoIndustries/Gear/blob/master/src/data/bilibili/skillpassive.json>（32）：焼夷、冷撃、電撃
- <https://github.com/MurakumoIndustries/Gear/blob/master/src/js/ui.js>（7）：機動タイプ、高機動、バランス
- <https://github.com/MurakumoIndustries/Chatnoir/blob/master/src/data/sonet/scenario_event.json>（2）：大型ヴァイス、級

## 国服公告

- <https://www.taptap.cn/app/211074/all-info>（61）：シェル、解析、解析機
- <https://www.taptap.cn/moment/244851239194460823>（37）：藤野 やよい、藤野やよい、やよい
- <https://3g.7723.cn/strategy/207927.html>（27）：比良坂 夜露、比良坂夜露、夜露
- <https://wiki.biligame.com/aga/首页>（20）：日向 リン、日向リン、リン
- <https://www.taptap.cn/moment/161521128676788411>（18）：依城 えり、依城えり、えり
- <https://3g.7723.cn/strategy/136380.html>（14）：四谷 ゆみ、四谷ゆみ、ゆみ
- <https://wiki.biligame.com/aga/国服2021年06月01日16时00分公告>（13）：シェル、マテリアルシェル、ゴールド
- <https://3g.7723.cn/strategy/136395.html>（13）：日向 リン、日向リン、リン
- <https://3g.7723.cn/strategy/136364.html>（13）：兼志谷 シタラ、兼志谷シタラ、シタラ
- <https://3g.7723.cn/strategy/136356.html>（13）：日向 リン、日向リン、リン
- <https://www.taptap.cn/moment/156774999959538935>（12）：スカウト、スカウトポイント、アクトレススカウト
- <https://3g.7723.cn/strategy/136391.html>（12）：二子玉 舞、二子玉舞、舞
- <https://3g.7723.cn/strategy/136370.html>（12）：依城 えり、依城えり、えり
- <https://3g.7723.cn/strategy/136365.html>（12）：一条 綾香、一条綾香、綾香
- <https://wiki.biligame.com/aga/国服2021年09月15日11时46分公告>（10）：AEGiS東京、AEGiS東京本部、アラーニェ
- <https://wiki.biligame.com/aga/国服2021年10月20日20时00分公告>（9）：マルチ任務、交換所、マルチ
- <https://3g.7723.cn/strategy/136382.html>（9）：萬場 盟華、萬場盟華、盟華
- <https://wiki.biligame.com/aga/国服2021年08月03日15时13分公告>（8）：バンシー宙域、シャード、東京シャード
- <https://wiki.biligame.com/aga/国服2021年07月29日16时00分公告>（8）：アクトレス、シャード、東京シャード
- <https://3g.7723.cn/strategy/136367.html>（8）：王 紅花、王紅花、紅花
- <https://www.taptap.cn/moment/200731471168670514>（7）：解析でんち、ギアメダル、メダル
- <https://www.taptap.cn/moment/137277323685659939>（6）：特設交換所、ショップ、おにぎり
- <https://www.taptap.cn/moment/134447886191559341>（6）：メダル、バレンタインメダル、バレンタインシェル
- <https://www.taptap.cn/moment/161508495567359386>（5）：調査任務、任務、ストーリー任務
- <https://www.taptap.cn/moment/149900313128601404>（5）：チャレンジ任務、緊急任務、属性
- <https://www.taptap.cn/moment/135100670796629899>（5）：調査宙域、宙域、特殊宙域
- <https://wiki.biligame.com/aga/国服2021年07月29日14时00分公告>（5）：調査目録、解析でんち
- <https://wiki.biligame.com/aga/国服2021年07月15日17时14分公告>（5）：ヴァイス、大型ヴァイス、大規模侵攻
- <https://wiki.biligame.com/aga/国服2021年06月16日16时00分公告>（5）：緊急指令、報酬、初回クリア報酬
- <https://www.taptap.cn/moment/144473773704219384>（4）：メダル、バニーメダル、バニーシェル
- <https://3g.7723.cn/strategy/136375.html>（4）：日向 リン、日向リン、リン
- <https://3g.7723.cn/strategy/136359.html>（4）：小鳥遊 怜、小鳥遊怜、怜
- <https://3g.7723.cn/strategy/136355.html>（4）：小鳥遊 怜、小鳥遊怜、怜
- <https://www.taptap.cn/moment/148456153964088057>（3）：アナザー、アナザーアクトレス、定期パス
- <https://www.taptap.cn/moment/135775710655548812>（3）：設定、ギアスキル、リザルト
- <https://wiki.biligame.com/aga/国服2021年10月28日20时31分公告>（3）：通常スカウト、ピックアップスカウト、ノーマル
- <https://wiki.biligame.com/aga/国服2021年10月08日15时17分公告>（3）：不動通り、不動通り商店街
- <https://wiki.biligame.com/aga/国服2021年09月15日16时00分公告>（3）：トライアル任務、初回クリア報酬、チーム
- <https://wiki.biligame.com/aga/国服2021年08月14日17时00分公告>（3）：アナザー、アナザーギア、アクトレスアナザーモデル
- <https://wiki.biligame.com/aga/国服2021年08月10日19时00分公告>（3）：隊長代行、調査任務、幡ヶ谷婦人会
- <https://wiki.biligame.com/aga/国服2021年07月27日18时02分公告>（3）：カラット、アライアンス、カラットショップ
- <https://wiki.biligame.com/aga/国服2021年06月23日14时00分公告>（3）：ギア、専用ギア、専用
- <https://wiki.biligame.com/aga/国服2021年05月28日17时00分公告>（3）：アリス・ギア・アイギス、隊長、ギアメダル
- <https://www.taptap.cn/moment/237985476584145998>（2）：バランス、パッシブスキル
- <https://www.taptap.cn/moment/156424132290939030>（2）：カーネーションメダル、カーネーションシェル
- <https://www.taptap.cn/moment/151726615255056661>（2）：イベントギア、納品用テープ
- <https://www.taptap.cn/moment/147386216533200478>（2）：交換所、復刻イベント交換所
- <https://www.taptap.cn/moment/140893560097475237>（2）：アニマ、ゴールド
- <https://www.taptap.cn/moment/127095253109837291>（2）：10回＋1回、ガイドミッション
- <https://www.taptap.cn/app/2716>（2）：ゴシックは魔法乙女 ～さっさと契約しなさい！～、ゴシックは魔法乙女
- <https://wiki.biligame.com/aga/国服2021年09月30日20时00分公告>（2）：宙域、宙域調査
- <https://wiki.biligame.com/aga/国服2021年09月24日18时56分公告>（2）：チーム・バーベナ、バーベナ
- <https://wiki.biligame.com/aga/国服2021年07月06日18时00分公告>（2）：特殊宙域作戦、高難度作戦
- <https://wiki.biligame.com/aga/国服2021年06月22日14时00分公告>（2）：シェル、エンパイア中野
- <https://www.taptap.cn/moment/15207764011779781>（1，仅摘要）：スザク
- <https://www.taptap.cn/moment/143750404121824701>（1）：イベント調査任務
- <https://www.taptap.cn/moment/137587355279164931>（1）：ガイドミッション
- <https://www.taptap.cn/moment/133272813099290596>（1）：カラット
- <https://www.taptap.cn/app/211074/all-info?platform=android>（1，仅摘要）：スワイプ
- <https://wiki.biligame.com/loststories/首页>（1，仅摘要）：コードギアス 反逆のルルーシュ
- <https://wiki.biligame.com/aga/国服2021年10月03日00时00分公告>（1）：整備士
- <https://wiki.biligame.com/aga/国服2021年09月24日19时30分公告>（1）：アナザー
- <https://wiki.biligame.com/aga/国服2021年09月15日18时00分公告>（1）：週末エキスパート任務
- <https://wiki.biligame.com/aga/国服2021年08月27日16时30分公告>（1）：トライステラ☆
- <https://wiki.biligame.com/aga/国服2021年08月27日16时00分公告>（1）：コミマ
- <https://wiki.biligame.com/aga/国服2021年08月11日12时00分公告>（1）：幡ヶ谷婦人会
- <https://wiki.biligame.com/aga/国服2021年07月30日14时00分公告>（1）：完全回避
- <https://wiki.biligame.com/aga/国服2021年07月30日12时00分公告>（1）：南国シャード

## 台服新闻稿与报道

- <https://gnn.gamer.com.tw/detail.php?sn=171751>（48）：ショット、クロス、トップス
- <https://gnn.gamer.com.tw/detail.php?sn=171398>（25）：比良坂 夜露、比良坂夜露、夜露
- <https://www.nownews.com/news/3210838>（18）：ヴァイス、アリスギア、ギア
- <https://news.qoo-app.com/post/146749>（11）：成子坂製作所、アマルテア女学院、聖アマルテア女学院
- <https://news.gamebase.com.tw/news/detail/99188943>（11）：フレームアームズ・ガール、轟雷、スティレット
- <https://game.udn.com/game/story/10453/4207572>（11）：バトルガール ハイスクール、バトガ、星守
- <https://www.hk01.com/%E9%81%8A%E6%88%B2%E5%8B%95%E6%BC%AB/286986/%E5%A4%A7%E5%9E%8B3d%E5%B0%84%E6%93%8A%E6%89%8B%E9%81%8A%E6%96%B0%E4%BD%9C-%E6%A9%9F%E6%88%B0%E5%B0%91%E5%A5%B3alice-%E6%B8%AF%E6%BE%B3%E5%8F%B0%E7%B9%81%E4%B8%AD%E7%89%88%E6%AD%A3%E5%BC%8F%E4%B8%8A%E5%B8%82>（10）：アクトレス、シャード、東京シャード
- <https://gnn.gamer.com.tw/detail.php?sn=189632>（7，仅摘要）：神樹ヶ峰女学園、神樹祭、イロウス
- <https://gnn.gamer.com.tw/detail.php?sn=187067>（5，仅摘要）：メガミデバイス、SOL ラプター、SOL ストライクラプター
- <https://news.qoo-app.com/post/301442/alice-gear-aegis-expansion-april-onair>（4）：高幡 のどか、高幡のどか、のどか
- <https://gnn.gamer.com.tw/detail.php?sn=284121>（4，仅摘要）：星衣フローラ、星衣フローラ・エルピス、ミサキ
- <https://gnn.gamer.com.tw/detail.php?sn=236894>（4，仅摘要）：幼女戦記、ターニャ・デグレチャフ、ターニャ
- <https://gnn.gamer.com.tw/detail.php?sn=237652>（3）：得意ギア、コンボ、アシスト
- <https://gnn.gamer.com.tw/detail.php?sn=58449>（2，仅摘要）：ダライアスバースト アナザークロニクル、アナザークロニクル
- <https://gnn.gamer.com.tw/detail.php?sn=282800>（2，仅摘要）：成海 遥香、ミサキ
- <https://gnn.gamer.com.tw/detail.php?sn=230246>（2，仅摘要）：煌上 花音、国枝 詩穂
- <https://www.4gamers.com.tw/news/detail/41435/battle-girl-high-school-alice-gear-aegis-cooperation-traditional-chinese>（1）：バトルガール ハイスクール
- <https://www.4gamers.com.tw/news/detail/40737/alice-gear-aegis-sol-raptor-cooperation>（1）：SOL ラプター
- <https://gnn.gamer.com.tw/detail.php?sn=251753>（1，仅摘要）：高幡 のどか
- <https://gnn.gamer.com.tw/detail.php?sn=220236>（1，仅摘要）：プロジェクト東京ドールズ
- <https://gnn.gamer.com.tw/detail.php?sn=194107>（1，仅摘要）：DEAD OR ALIVE Xtreme Venus Vacation
- <https://gnn.gamer.com.tw/detail.php?sn=161328>（1，仅摘要）：ゴシックは魔法乙女 ～さっさと契約しなさい！～

## 世嘉主机版官方中文页

- <https://asia.sega.com/alicegearaegis/cn/character.html>（185）：比良坂 夜露、比良坂夜露、夜露
- <https://asia.sega.com/alicegearaegis/cht/character.html>（108）：比良坂 夜露、比良坂夜露、夜露
- <https://games.sina.com.cn/t/n/2022-09-08/mqmmtha6479306.shtml>（4）：エミッション、エミッション能力、アリス

## 国服时期玩家 wiki（哔哩哔哩）

- <https://wiki.biligame.com/aga/基础物品图鉴>（184）：ショット、クロス、許可証
- <https://wiki.biligame.com/aga/服装图鉴>（68）：仁紀藤 奏、仁紀藤奏、奏
- <https://wiki.biligame.com/aga/装备机制>（49）：ギア整備室、ギアペイ、ギアマイル
- <https://wiki.biligame.com/aga/资源和功能介绍>（41）：スカウトカード、シェル、解析
- <https://wiki.biligame.com/aga/主界面相关>（31）：ガチャ、コスチュームガチャ、シェル解析
- <https://wiki.biligame.com/aga/世界观简介>（22）：アウトランド、トラベルオーダー、トラベルオーダー東京
- <https://wiki.biligame.com/aga/比良坂_夜露>（10，仅摘要）：トップスギア、ボトムスギア、新人アクトレス
- <https://wiki.biligame.com/aga/星月_みき>（8，仅摘要）：焼夷攻撃力、属性、打撃
- <https://wiki.biligame.com/aga/在賀_奈々>（8，仅摘要）：重力攻撃力、重力耐性、エリア移動毎に
- <https://wiki.biligame.com/aga/二階堂_司>（6，仅摘要）：戦闘開始から{n}秒後に、冷撃弾倉追加、電撃弾倉追加
- <https://wiki.biligame.com/aga/Item84>（6）：充電、充電時間、ギア進化素材
- <https://wiki.biligame.com/aga/籠目_深沙希>（5，仅摘要）：[规则]〇〇を召喚するSPスキル、臨界強化された〇〇を召喚するSPスキル、秋波のイグノア
- <https://wiki.biligame.com/aga/地面裁缝>（5）：AEGiSイル=ド=フランス、AEGiSイル=ド=フランス本部
- <https://wiki.biligame.com/aga/リタ・H>（5，仅摘要）：電撃耐性、無敵時間、イノヴァチオン
- <https://wiki.biligame.com/aga/Item11>（5）：調査目録、調査依頼
- <https://wiki.biligame.com/aga/金潟_すぐみ>（4，仅摘要）：EN、カルペ・ディエム、ヴァニタス
- <https://wiki.biligame.com/aga/接待员/YS>（4）：ヤシマ重工株式会社、ヤシマ重工
- <https://wiki.biligame.com/aga/州天頃_椎奈>（4，仅摘要）：電撃アクセル追加、散華、無我
- <https://wiki.biligame.com/aga/小鳥遊_怜>（4，仅摘要）：あらゆる攻撃に当たらなくなる、冷撃弾倉追加、重力弾倉追加
- <https://wiki.biligame.com/aga/宇佐元_杏奈>（4，仅摘要）：ダメージ耐性、フィニッシュ、攻撃動作からの下フリックでフィニッシュムーブを放つ
- <https://wiki.biligame.com/aga/图鉴>（4）：バージニア・グリンベレー、バージニア・G、バージニア
- <https://wiki.biligame.com/aga/兼志谷_星>（4，仅摘要）：攻撃ダメージ、重力アクセル追加、重力弾倉追加
- <https://wiki.biligame.com/aga/二子玉_舞>（4，仅摘要）：弾幕、重力アクセル追加、冷撃弾倉追加
- <https://wiki.biligame.com/aga/一条_绫香>（4，仅摘要）：長押し、戦闘開始から{n}秒後に、焼夷弾倉追加
- <https://wiki.biligame.com/aga/Item3>（4）：アニマ、完全回避
- <https://wiki.biligame.com/aga/Item21>（4）：ギア、汎用ギア、シェル
- <https://wiki.biligame.com/aga/Item13>（4）：コスチューム交換所、コス交換券、〈名词〉券・〈名词〉チケット
- <https://wiki.biligame.com/aga/00式战斗服>（4）：整備長、スーツ、アクトレススーツ
- <https://wiki.biligame.com/aga/煌上_花音>（3，仅摘要）：電撃弾倉追加、私の力を見せてあげる、インフィニティライト
- <https://wiki.biligame.com/aga/接待员KB>（3）：カバレット、カバレット広報
- <https://wiki.biligame.com/aga/小芦_睦海>（3，仅摘要）：移動性能、無敵時間、無敵時間が延長する
- <https://wiki.biligame.com/aga/Item4>（3）：シャード、東京シャード、ゴールド
- <https://wiki.biligame.com/aga/Item14>（3）：ギアメダル、ギフトークン、ギフトークン交換所
- <https://wiki.biligame.com/aga/Item12>（3）：カラットショップ、新服袋、カラットショップ 〈主题〉
- <https://wiki.biligame.com/aga/BD护士A>（3）：アメジスト、イングランドシャード、BDナース
- <https://wiki.biligame.com/gwdz/红月卡莲>（2，仅摘要）：紅月 カレン、カレン
- <https://wiki.biligame.com/allb/莉莉:高町奈叶/防护服>（2，仅摘要）：レイジングハート、バリアジャケット
- <https://wiki.biligame.com/aga/轟雷>（2，仅摘要）：焼夷弾倉追加、Hモジュール追加
- <https://wiki.biligame.com/aga/跃进篇>（2）：新宿エリア、赤坂エリア
- <https://wiki.biligame.com/aga/赛车服BW>（2）：パネム
- <https://wiki.biligame.com/aga/相河_爱花>（2，仅摘要）：電撃弾倉追加、Eモジュール追加
- <https://wiki.biligame.com/aga/王_紅花>（2，仅摘要）：焼夷耐性、[规则]【】内的变体名
- <https://wiki.biligame.com/aga/東雲_チヱ>（2，仅摘要）：焼夷弾倉追加、Hモジュール追加
- <https://wiki.biligame.com/aga/新谷_芹菜>（2，仅摘要）：重力弾倉追加、Gモジュール追加
- <https://wiki.biligame.com/aga/接待员_AF>（2）：アルルカンフォース
- <https://wiki.biligame.com/aga/接待员FC>（2）：フォカロル
- <https://wiki.biligame.com/aga/我龍_絵美>（2，仅摘要）：冬夏青青、画龍点睛
- <https://wiki.biligame.com/aga/国服2021年06月01日16时00分卡池更新>（2）：スカウト、ピックアップアクトレス
- <https://wiki.biligame.com/aga/周年纪念礼服W>（2）：カッセルシャード、アニバドレス
- <https://wiki.biligame.com/aga/依城_えり>（2，仅摘要）：冷撃攻撃力、冷撃耐性
- <https://wiki.biligame.com/aga/伊戸倉_音緒>（2，仅摘要）：オーバードライブ、NEOエクスペリエンス
- <https://wiki.biligame.com/aga/ダイヤフラム>（2）：東京アクトレスフェスティバル、アクフェス
- <https://wiki.biligame.com/aga/Item6>（2）：スカウトカード、〈名词〉券・〈名词〉チケット
- <https://wiki.biligame.com/aga/Item5>（2，仅摘要）：スカウトポイント、完全回避
- <https://wiki.biligame.com/aga/Item163>（2）：ヴァイス、V・フレーム
- <https://wiki.biligame.com/aga/Grammatica_Cos服星>（2）：グランマティカストーリー、グラスト
- <https://wiki.biligame.com/aga/BD护士AB>（2）：モエロナージュ、イル=ド=フランスシャード
- <https://wiki.biligame.com/aga/AnGear系统>（2）：アナザーギア、ギアチューン
- <https://wiki.biligame.com/aga/AGA_究竟怎么躺着玩>（2）：特別任務、BDシェル
- <https://wiki.biligame.com/srwdd/红月卡莲>（1，仅摘要）：紅月 カレン
- <https://wiki.biligame.com/loststories/>（1，仅摘要）：スラッシュハーケン
- <https://wiki.biligame.com/aga/阿玛女中高中部制服>（1）：アマ女
- <https://wiki.biligame.com/aga/蛙坂_来弥>（1）：登録アクトレス
- <https://wiki.biligame.com/aga/膝丸>（1）：博多シャード
- <https://wiki.biligame.com/aga/统治者之盾>（1）：センテンス・インダストリー
- <https://wiki.biligame.com/aga/繁星大道>（1）：スタープロムナード
- <https://wiki.biligame.com/aga/索蒂尔>（1）：テムドール
- <https://wiki.biligame.com/aga/私立若叶女子高中制服>（1）：私立若葉女子高等学校
- <https://wiki.biligame.com/aga/百科_文嘉>（1，仅摘要）：冷撃弾倉追加
- <https://wiki.biligame.com/aga/界限>（1）：ベルクラント・アーゲー
- <https://wiki.biligame.com/aga/璀璨星空>（1）：チーム・バーベナ
- <https://wiki.biligame.com/aga/王牌服装B>（1）：エーススーツ
- <https://wiki.biligame.com/aga/猫耳连帽衣>（1）：ねこみみパーカ
- <https://wiki.biligame.com/aga/焔牙槍>（1）：華鈴武装技術
- <https://wiki.biligame.com/aga/浮屠>（1）：ラスコル
- <https://wiki.biligame.com/aga/水花飞溅Gear全国大会編_-芦原VS桃学->（1）：スプラッシュギア
- <https://wiki.biligame.com/aga/死海>（1）：ミラノシャード
- <https://wiki.biligame.com/aga/欢乐派对>（1）：メリーパーティ
- <https://wiki.biligame.com/aga/桃学水花飞溅！>（1）：桃学
- <https://wiki.biligame.com/aga/村尾_未羅>（1，仅摘要）：崩壊
- <https://wiki.biligame.com/aga/星期一协力一览>（1）：特異型
- <https://wiki.biligame.com/aga/成子坂工作服>（1）：整備部
- <https://wiki.biligame.com/aga/心之理想乡>（1）：ヤシマ
- <https://wiki.biligame.com/aga/彗星>（1）：戦闘スーツ
- <https://wiki.biligame.com/aga/常见物品图鉴>（1）：クロスギア
- <https://wiki.biligame.com/aga/山野_薫子>（1）：教導隊
- <https://wiki.biligame.com/aga/娃娃屋制服>（1）：ドールハウス制服
- <https://wiki.biligame.com/aga/夏诺阿>（1）：シャノアール
- <https://wiki.biligame.com/aga/夏日守护者>（1）：センテンス・インダストリー
- <https://wiki.biligame.com/aga/啦啦队制服_成子坂>（1）：チアガール
- <https://wiki.biligame.com/aga/同人展战斗服星>（1）：コミマ
- <https://wiki.biligame.com/aga/千島_美幸>（1，仅摘要）：[规则]〇〇を召喚するSPスキル
- <https://wiki.biligame.com/aga/八八式战斗服>（1）：八八式戦闘服
- <https://wiki.biligame.com/aga/任性>（1）：マウンテンウィッチ
- <https://wiki.biligame.com/aga/人偶屋制服>（1）：ドールハウス制服
- <https://wiki.biligame.com/aga/东京水域大学实验衣>（1）：東京水域大学
- <https://wiki.biligame.com/aga/下落合_桃歌>（1，仅摘要）：エリア開始時に
- <https://wiki.biligame.com/aga/上野艺术大学白衣>（1）：上野芸術大学
- <https://wiki.biligame.com/aga/ヤシマ>（1）：ヤシマ
- <https://wiki.biligame.com/aga/ヤクモ【剣花菱】>（1）：イズモ
- <https://wiki.biligame.com/aga/フープバニッシュ>（1）：東京アクトレスフェスティバル
- <https://wiki.biligame.com/aga/ファティマ・B>（1）：アルフライラ
- <https://wiki.biligame.com/aga/トツカ>（1）：専用
- <https://wiki.biligame.com/aga/ソングストレス>（1）：竹取工業
- <https://wiki.biligame.com/aga/サンティ・R>（1）：傭兵
- <https://wiki.biligame.com/aga/クヴァルダ>（1）：マヤコフスキーOKB
- <https://wiki.biligame.com/aga/アルセナル>（1）：プロムナード・アビアシオン
- <https://wiki.biligame.com/aga/アイダ・ウェド>（1）：エオス
- <https://wiki.biligame.com/aga/たしかにわかる！_あんなこと>（1）：シャードエンジニア
- <https://wiki.biligame.com/aga/OHO护士服>（1）：アウトランド保健機関
- <https://wiki.biligame.com/aga/Item9>（1）：ギアメダル
- <https://wiki.biligame.com/aga/Item42>（1）：専用ギア
- <https://wiki.biligame.com/aga/Item33>（1）：焼夷
- <https://wiki.biligame.com/aga/Item32>（1）：冷撃
- <https://wiki.biligame.com/aga/Item31>（1）：電撃
- <https://wiki.biligame.com/aga/Item30>（1）：重力
- <https://wiki.biligame.com/aga/Item26>（1）：マテリアルシェル
- <https://wiki.biligame.com/aga/Item24>（1）：ショットギア
- <https://wiki.biligame.com/aga/Item2>（1）：ギアペイ
- <https://wiki.biligame.com/aga/Item160>（1）：出撃
- <https://wiki.biligame.com/aga/Item15>（1）：アニマ
- <https://wiki.biligame.com/aga/Item136>（1）：エリア
- <https://wiki.biligame.com/aga/Item1>（1）：ギアマイル
- <https://wiki.biligame.com/aga/Chr2_027_22>（1）：コンパニオン
- <https://wiki.biligame.com/aga/C19カーヴ>（1）：シャンデリア
- <https://wiki.biligame.com/aga/BD护士O>（1）：れんたにずむ
- <https://wiki.biligame.com/aga/BD护士B>（1）：ジェイ・サトコ
- <https://wiki.biligame.com/aga/Anthony>（1）：専用スーツ
- <https://wiki.biligame.com/aga/Amule.>（1）：海外シャード
- <https://wiki.biligame.com/aga/Actress·舞衣>（1）：御成屋
- <https://wiki.biligame.com/aga/AMSR>（1）：アーリー・ファイヤーアームズ
- <https://wiki.biligame.com/aga/AEGIS运动服红色>（1）：AEGiSジャージ
- <https://wiki.biligame.com/aga/AEGIS体操服_深蓝>（1）：AEGiS体操着
- <https://wiki.biligame.com/aga/001_PSET/B>（1）：AEGiS兵器開発局

## 台服玩家讨论

- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=1424>（22，仅摘要）：ギアペイ、ギアマイル、ギアオク
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=326>（18）：重装、バランス、高機動
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=598>（14）：無敵、ブースト、ブーストゲージ
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=837>（9，仅摘要）：スカウトカード、シェル、解析
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=334>（8，仅摘要）：ガチャ、アクセガチャ、マルチ
- <https://forum.gamer.com.tw/G2.php?bsn=33288&sn=409>（7）：爆風、中型ヴァイス、リムルインバス
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=345>（5）：焼夷、冷撃、SPスキル
- <https://forum.gamer.com.tw/G2.php?bsn=33288&sn=474>（4）：拳銃、バディリンク、リンク
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=796>（4）：四谷 ゆみ、四谷ゆみ、ゆみ
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=2019>（4，仅摘要）：BUスカウトチケット、復刻、バックアップキャラ
- <https://forum.gamer.com.tw/G2.php?bsn=33288&sn=467>（3）：光弾、チャージ攻撃、ピーフォール
- <https://forum.gamer.com.tw/G2.php?bsn=33288&sn=466>（3）：チャージ行動、サーペント、サイフォゾーア
- <https://forum.gamer.com.tw/G2.php?bsn=33288&sn=448>（3）：ノックバック、誘導弾、パグロ
- <https://forum.gamer.com.tw/G2.php?bsn=33288&sn=232>（3）：パッシブスキル、エニグマ、セル
- <https://www.pttweb.cc/bbs/AGA/M.1566288327.A.A37>（2）：スカウトレベル、調査任務
- <https://forum.gamer.com.tw/G2.php?bsn=33288&sn=472>（2）：自身によるバディリンク展開時、バディの活動可能時間を{n}%延長し、行動時の被ダメージ耐久力が{n}%上昇する
- <https://forum.gamer.com.tw/G2.php?bsn=33288&sn=464>（2）：ビーム、キュクロプス
- <https://forum.gamer.com.tw/G2.php?bsn=33288&sn=138>（2）：高速移動、ステップ
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=2010>（2，仅摘要）：特定の大型ヴァイス登場時、神使偶像
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=1995>（2，仅摘要）：アクセサリーチケット、コス交換券
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=1927>（2）：エミッショントランス、派生
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=1599>（2）：派生、目押し
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=1595>（2，仅摘要）：宮藤 芳佳、坂本 美緒
- <https://forum.gamer.com.tw/B.php?bsn=33288>（2）：敵弾消滅機能、子機
- <https://www.pttweb.cc/bbs/AGA/M.1658323731.A.3AF>（1）：ファクター
- <https://www.pttweb.cc/bbs/AGA>（1）：アリス・ギア・アイギス Expansion
- <https://forum.gamer.com.tw/G2.php?bsn=33288&sn=8>（1）：弱点
- <https://forum.gamer.com.tw/G2.php?bsn=33288&sn=410>（1）：コンディション
- <https://forum.gamer.com.tw/G2.php?bsn=33288&sn=40>（1）：放出
- <https://forum.gamer.com.tw/G2.php?bsn=33288&sn=233>（1，仅摘要）：エニグマ
- <https://forum.gamer.com.tw/C.php?bsn=76941&snA=334>（1，仅摘要）：ダライアス
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=588>（1）：完全回避
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=366>（1，仅摘要）：調査目録
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=1969>（1，仅摘要）：ステラー
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=1949>（1，仅摘要）：SEASON３
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=186>（1，仅摘要）：品質
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=185>（1，仅摘要）：ギア整備室
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=1686>（1，仅摘要）：寿 武希子
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=1629>（1）：撃破
- <https://forum.gamer.com.tw/C.php?bsn=33288&snA=103>（1，仅摘要）：ギアメダル

## 日服官网（核对读音）

- <https://colopl.co.jp/alicegearaegis/character/detail.php?c=77>（4）：浮立 ナキュア、浮立ナキュア、ナキュア
- <https://colopl.co.jp/alicegearaegis/character/detail.php?c=76>（4）：華符 まるみ、華符まるみ、まるみ
- <https://colopl.co.jp/alicegearaegis/character/detail.php?c=75>（4）：ヴェスパー・デヴェロー、ヴェスパー・D、ヴェスパー
- <https://colopl.co.jp/alicegearaegis/character/detail.php?c=73>（4）：彗聖 紬、彗聖紬、紬
- <https://colopl.co.jp/alicegearaegis/character/detail.php?c=72>（4）：楽華 明瑠、楽華明瑠、明瑠
- <https://colopl.co.jp/alicegearaegis/character/detail.php?c=71>（4）：リリ・シャハール、リリ・S、リリ
- <https://colopl.co.jp/alicegearaegis/character/detail.php?c=69>（4）：蒼浜 麻駆理、蒼浜麻駆理、麻駆理
- <https://colopl.co.jp/alicegearaegis/character/detail.php?c=68>（4）：佐士原 七海、佐士原七海、七海
- <https://colopl.co.jp/alicegearaegis/character/detail.php?c=67>（4）：エマ・アシュフィールド、エマ・A、エマ
- <https://colopl.co.jp/alicegearaegis/character/detail.php?c=65>（4）：ニコル・フランシスカ、ニコル・F、ニコル
- <https://colopl.co.jp/alicegearaegis/character/detail.php?c=64>（4）：アンジェリカ・グラズノワ、アンジェリカ・G、アンジェリカ
- <https://colopl.co.jp/alicegearaegis/character/detail.php?c=56>（4）：アデライーデ・ブルートハウゼン、アデライーデ・B、アデライーデ
- <https://colopl.co.jp/alicegearaegis/character/detail.php?c=54>（4）：春日丘 もえ、春日丘もえ、もえ
- <https://colopl.co.jp/alicegearaegis/character/detail.php?c=42>（4）：ファティマ・ベトロラム、ファティマ・B、ファティマ
- <https://colopl.co.jp/alicegearaegis/character/detail.php?c=35>（4）：シャーリー・オークレイ、シャーリー・O、シャーリー
- <https://colopl.co.jp/alicegearaegis/character/detail.php?c=62>（3）：ノエル・フランシスカ、ノエル・F、ノエル

## 百科、资料库

- <https://mzh.moegirl.org.cn/Template:机甲爱丽丝>（134）：山野 薫子、山野薫子、薫子
- <https://bangumi.tv/subject/220668/characters>（106）：日向 リン、日向リン、リン
- <https://zh.wikipedia.org/zh-cn/強襲魔女角色列表>（61）：第501統合戦闘航空団、カールスラント、ガリア
- <https://rekowiki.org/wiki/機戰少女Alice/登場人物>（48，仅摘要）：SIN、御成屋、ノーブルヒルズ
- <https://zh.wikipedia.org/zh-cn/戰鬥女子學園人物列表>（45）：バトルガール ハイスクール、バトガ、星守
- <https://zh.wikipedia.org/zh-cn/命运石之门>（41）：STEINS;GATE、雷ネット翔、雷ネット
- <https://mzh.moegirl.org.cn/机甲爱丽丝>（30）：的場 アオイ、的場アオイ、アオイ
- <https://zh.wikipedia.org/zh-cn/機戰少女Alice>（25）：的場 アオイ、的場アオイ、アオイ
- <https://zh.wikipedia.org/zh-cn/銀河特快車_Milky☆Subway>（21）：カート、チハル、マキナ
- <https://zh.wikipedia.org/zh-cn/強襲魔女>（20）：ストライクウィッチーズ、ウィッチ、ストライカーユニット
- <https://zh.wikipedia.org/zh-cn/機甲少女_Frame_Arms_Girl>（18）：フレームアームズ・ガール、FAガール、轟雷
- <https://zh.wikipedia.org/zh-cn/幼女戰記>（18）：幼女戦記、ターニャ・デグレチャフ、ターニャ
- <https://baike.baidu.com/item/命运石之门/10823>（18，仅摘要）：STEINS;GATE、シュタインズゲート、運命石の扉
- <https://zh.wikipedia.org/zh-cn/Code_Geass_反叛的魯路修>（16）：コードギアス 反逆のルルーシュ、コードギアス、ルルーシュ
- <https://zh.wikipedia.org/wiki/戰鬥女子學園>（16）：神樹ヶ峰女学園、奏乃宮女学院、イロウス
- <https://baike.baidu.com/item/强袭魔女/85597>（16，仅摘要）：ストライクウィッチーズ、ウィッチ、ストライカーユニット
- <https://zh.wikipedia.org/wiki/命運石之門>（15）：未来ガジェット研究所、柳林神社、鳳凰院 凶真
- <https://zh.moegirl.org.cn/机战少女_Alice>（13，仅摘要）：アウトランド、ヤシマ重工、アクトレス事業者連合
- <https://aga.huijiwiki.com/wiki/主线剧情>（13，仅摘要）：SIN、北条グループ、防衛審議会
- <https://zh.wikipedia.org/zh-cn/大流士战机II>（11）：ダライアス宇宙軍、ダライアス、ダライアスバースト
- <https://zh.wikipedia.org/zh-cn/魔法少女奈葉_EXCEEDS_Gun_Blaze_Vengeance>（10）：魔法少女リリカルなのは、魔法少女リリカルなのは EXCEEDS Gun Blaze Vengeance、高町 なのは
- <https://zh.wikipedia.org/zh-cn/Code_Geass角色列表>（10）：紅月 カレン、C.C.、ルルーシュ・ランペルージ
- <https://zh.wikipedia.org>（10）：セルケト、ヘケト、グリフォン
- <https://zh.wikipedia.org/zh-cn/搞怪拍檔>（9）：ダーティペア、ダーティーペア
- <https://zh.wikipedia.org/zh-cn/搖曳露營△>（9）：ゆるキャン△、志摩 リン、各務原 なでしこ
- <https://zh.wikipedia.org/zh-cn/TAITO>（9）：ダライアス、ダライアスバースト、ダライアスバースト アナザークロニクル
- <https://zh.wikipedia.org/wiki/機戰少女Alice>（9）：磐田 宗一郎、鈴木 有人、富田 海良
- <https://zh.moegirl.org.cn/Milky✩Highway>（8，仅摘要）：銀河特急 ミルキー☆サブウェイ、銀河特急ミルキー☆サブウェイ、九乗 千春
- <https://mzh.moegirl.org.cn/摇曳露营>（8，仅摘要）：ゆるキャン△、志摩 リン、各務原 なでしこ
- <https://zh.wikipedia.org/zh-cn/魔法少女奈叶系列>（7）：魔導師、八神 はやて、シグナム
- <https://zh.wikipedia.org/zh-cn/Code_Geass機動兵器列表>（7）：紅蓮弐式、ガウェイン、ナイトメアフレーム
- <https://zh.wikipedia.org/zh-cn/寿屋>（6）：フレームアームズ・ガール、フレームアームズ、メガミデバイス
- <https://zh.wikipedia.org/wiki/強襲魔女>（5）：扶桑皇国、ブリタニア連邦、ガリア共和国
- <https://baike.baidu.com/item/机甲爱丽丝>（5，仅摘要）：アリス・ギア・アイギス Expansion、高幡 のどか、のどか
- <https://zh.wikipedia.org/zh-cn/魔法少女奈叶>（4）：魔法少女リリカルなのは、高町 なのは、なのは
- <https://zh.wikipedia.org/wiki/搖曳露營△>（4）：本栖高校、大垣 千明、犬山 あおい
- <https://zh.wikipedia.org/zh-cn/死或生系列>（3）：DEAD OR ALIVE、かすみ、エレナ様
- <https://zh.wikipedia.org/zh-cn/机战少女Alice>（3）：メガミデバイス、コトブキヤ、セガ
- <https://zh.wikipedia.org/zh-cn/幼女战记>（3）：帝国軍エレニウム工廠、エレニウム
- <https://zh.wikipedia.org/zh-cn/初音未来>（3）：初音ミク、初音 ミク、ミク
- <https://zh.wikipedia.org/wiki/Code_Geass_反叛的魯路修>（3）：黒の騎士団、アッシュフォード学園、ルルーシュ・L
- <https://zh.moegirl.org.cn/卡特蕾娅>（3，仅摘要）：5乙女、カトレア、【水鞭】カトレア
- <https://mzh.moegirl.org.cn/zh-hans/坂本美绪>（3，仅摘要）：坂本 美緒、ペリーヌ=H・クロステルマン、ミーナ・ディートリンデ・ヴィルケ
- <https://baike.baidu.com/item/歌尔特露特·巴克霍隆/7111195>（3，仅摘要）：ゲルトルート・バルクホルン、バルクホルン、ジャーマンポインター章
- <https://baike.baidu.com/item/机甲少女/22026976>（3，仅摘要）：スティレット、バーゼラルド、フレズヴェルク
- <https://baike.baidu.com/item/搞怪拍档/2430178>（3，仅摘要）：ダーティペア、ケイ、ユリ
- <https://baike.baidu.com/item/Code>（3，仅摘要）：神根島、ハドロン砲、ドルイドシステム
- <https://zh.wikipedia.org/wiki/魔法少女奈葉_EXCEEDS_Gun_Blaze_Vengeance>（2）：EXCEEDS、エクシーズ隊員
- <https://zh.wikipedia.org/wiki/蘇摩>（2，仅摘要）：ハオマ、ハオマ+
- <https://zh.wikipedia.org/wiki/感質>（2）：クオリア、〈角色全名〉のクオリア。
- <https://zh.wikipedia.org/wiki/幼女戰記>（2）：帝国軍エレニウム工廠、存在X
- <https://zh.moegirl.org.cn/玛丽·萝丝>（2，仅摘要）：マリー・ローズ、エレナ様
- <https://zh.moegirl.org.cn/旭日之心>（2，仅摘要）：レイジングハート
- <https://zh.moegirl.org.cn/弗兰西斯卡·鲁奇尼>（2，仅摘要）：フランチェスカ・ルッキーニ、ルッキーニ
- <https://zh.moegirl.org.cn/DOAXVV>（2，仅摘要）：DEAD OR ALIVE Xtreme Venus Vacation、DOAXVV
- <https://mzh.moegirl.org.cn/粒咲杏子>（2，仅摘要）：粒咲 あんこ、楠 明日葉
- <https://mzh.moegirl.org.cn/哥特式魔法少女>（2，仅摘要）：ゴシックは魔法乙女 ～さっさと契約しなさい！～、ゴシックは魔法乙女
- <https://baike.baidu.com/item/红莲/4095186>（2，仅摘要）：紅蓮弐式、輻射波動
- <https://baike.baidu.com/item/大垣千明/22313436>（2，仅摘要）：本栖高校、野外活動サークル
- <https://zh.wikipedia.org/wiki/魔法少女奈葉系列角色列表>（1）：八神 はやて
- <https://zh.wikipedia.org/wiki/Frame_Arms_Girl>（1）：フレームアームズ・ガール
- <https://zh.moegirl.org.cn/机战少女Alice>（1）：迎撃
- <https://zh.moegirl.org.cn/强袭魔女>（1，仅摘要）：ネウロイ
- <https://zh.moegirl.org.cn/El_Psy_Kongroo>（1，仅摘要）：エル・プサイ・コングルゥ
- <https://mzh.moegirl.org.cn/高町奈叶>（1，仅摘要）：スターライトブレイカー
- <https://mobile.moegirl.org.cn/zh-hant/世嘉>（1，仅摘要）：セガ
- <https://baike.baidu.com/item/粒樱杏子/23466200>（1，仅摘要）：粒咲 あんこ
- <https://baike.baidu.com/item/太空哈利2/3125561>（1，仅摘要）：スペースハリアー
- <https://baike.baidu.com/item/哥特式魔法少女：缔结契约/16774925>（1，仅摘要）：ゴシックは魔法乙女 ～さっさと契約しなさい！～
- <https://baike.baidu.com/item/冈部伦太郎/10996924>（1，仅摘要）：天王寺 綯
- <https://baike.baidu.com/item/RPG制作大师MZ/62587226>（1，仅摘要）：RPG Maker
- <https://baike.baidu.com/item/EL>（1，仅摘要）：エル・プサイ・コングルゥ

## 其他（攻略、模型、联动作品资料）

- <https://www.233leyuan.com/post-detail/2003195824843031710>（17）：ギア交換所、ギフトークン、ヘクス
- <https://www.toy-people.com/?tag=創彩少女庭園>（13，仅摘要）：聖アイリス女学園、一条 星羅、早乙女 瑠衣
- <https://www.hpoi.net/hobby/78017>（12）：金潟 すぐみ、金潟すぐみ、すぐみ
- <https://www.haveagood-holiday.com/zh-CN/articles/alice-gear-aegis-nanoha-exgv-collaboration-event>（12）：アリス・ギア・アイギス Expansion、魔法少女リリカルなのは、魔法少女リリカルなのは EXCEEDS Gun Blaze Vengeance
- <https://apps.qoo-app.com/zh/app/6895>（12）：斑目 セツナ、南田 カナ、プロジェクト東京ドールズ
- <https://acg.gamer.com.tw/acgDetail.php?s=122447>（12，仅摘要）：的場 アオイ、的場アオイ、アオイ
- <https://www.haveagood-holiday.com/zh-TW/articles/alice-gear-aegis-nicole-triumphal-song-noelle-friendship>（11）：ニーナ・カリーニナ、ニーナ・K、ニーナ
- <https://www.youxiniao.com/news/xinshou/2691422_full.html>（8）：カスタムキット、強化、進化
- <https://www.9k9k.com/shouyou/jjals_242082.html>（8）：ショット、クロス、トップス
- <https://shulanapp.com/gamenews/alicegearaegisjp20250314>（8）：山野 薫子、山野薫子、薫子
- <https://www.haveagood-holiday.com/zh-TW/articles/alice-gear-aegis-dariusburst-cs-core-collaboration-2026>（7）：ダライアスバーストCSコア、AIT、Ti2
- <https://www.doyo.cn/article/445708>（7）：白金エリア、赤坂エリア、新宿エリア
- <https://www.gcores.com/articles/129196>（6）：メガミデバイス、SOL ラプター、ラプター
- <https://www.bilibili.com/read/cv65431/>（6，仅摘要）：ダライアスバースト、Ti2、シルバーホーク
- <https://www.toy-people.com/?tag=hexa-gear>（5，仅摘要）：ヘキサギア、アグニレイジ、レイブレード・インパルス
- <https://www.bilibili.com/video/BV1vrKuetECY/>（5）：超空間、超空間ゲート、アルフライラシャード
- <https://game.xiaomi.com/viewpoint/1108081308_1606191318001_14>（5）：DEAD OR ALIVE Xtreme Venus Vacation、DEAD OR ALIVE、かすみ
- <https://anihk.com/character/nanoha-takamachi-magical-girl-lyrical-nanoha-exceeds-gun-blaze-vengeance>（5）：魔法少女リリカルなのは EXCEEDS Gun Blaze Vengeance、久瀬 シイナ、セツナ
- <https://acg.78dm.net/ct/115738.html>（5，仅摘要）：デスクトップアーミー、シルフィーII、シルフィー
- <https://www.youxiniao.com/news/gonglve/2692185_full.html>（4）：金潟 すぐみ、金潟すぐみ、すぐみ
- <https://www.ithome.com/0/604/270.htm>（4）：ヴァイス、アリスギア、高次元
- <https://www.hpoi.net/search?category=200&keyword=机甲爱丽丝>（4）：高幡 のどか、高幡のどか、のどか
- <https://www.hpoi.net/hobby/51486>（4）：金潟 すぐみ、金潟すぐみ、すぐみ
- <https://www.toy-people.com/?p=71903>（3，仅摘要）：デスクトップアーミー、シルフィーII、シルフィー
- <https://www.toy-people.com/?p=108084>（3，仅摘要）：無限邂逅メガロマリア、プリンシパル、アナザー
- <https://www.japan.travel/hk/spot/1465/>（3，仅摘要）：アクアワールド・大洗、アクアワールド、大洗水族館
- <https://www.biubiu001.com/jzsn/4439.html>（3）：焼夷、冷撃、電撃
- <https://www.bilibili.com/video/BV1dy4y1T7mL/>（3）：ヴァイスミディアム、ヴァイスコロニー、アキ作戦
- <https://www.bilibili.com/video/BV1Ru411U7sf/>（3）：超空間ゲート、大規模侵攻、侵蝕編
- <https://www.bilibili.com/video/BV1HK4y1Y7DD/>（3，仅摘要）：小鳥遊 暦、佐伯 リツカ、リツカ
- <https://www.bilibili.com/video/BV18N411d7gk>（3）：ピンクサイクロン、ピンサ、陰謀編
- <https://tieba.baidu.com/p/3735945556>（3，仅摘要）：シルバーホーク、ムラクモ シルバーホークバースト、オリジン シルバーホーク
- <https://boatrace.jp/owpc/pc/site/cn_s/place/stadium/>（3）：ボートレース江戸川、江戸川ボートレース場、ボートレース
- <https://www.zhihu.com/question/1958338465801441368>（2，仅摘要）：銀河特急ミルキー☆サブウェイ、ミルキー☆サブウェイ
- <https://www.taghobby.com/archives/737649>（2，仅摘要）：無限邂逅メガロマリア、プリンシパル
- <https://www.gotokyo.org/cn/spot/1852/index.html>（2，仅摘要）：SMALL WORLDS TOKYO、SMALL WORLDS
- <https://www.bilibili.com/video/BV1pg411u78q/>（2）：桃学、スプラッシュギア
- <https://www.bilibili.com/video/BV1mA411M7t6>（2）：防衛審議会、アライアンス
- <https://www.bilibili.com/video/BV1Nkc9z7ERU/>（2）：ヴェルサス、遠征部隊
- <https://www.bilibili.com/video/BV1Mo4y1R776>（2）：ヴァイスコロニー、激動編
- <https://www.bilibili.com/video/BV11U4y147PP>（2）：アーバン流.net、アーバン流忍術
- <https://www.ana.co.jp/zh/cn/japan-travel-planner/ibaraki/0000014.html>（2，仅摘要）：アクアワールド・大洗、大洗水族館
- <https://haveagood-holiday.com/zh-TW/articles/alice-gear-aegis-nanoha-exgv-collaboration-event>（2）：レイジングハート、危険生物調査機関
- <https://bnamodelworld.com/gaianotes>（2，仅摘要）：ガイアノーツ、ガイアカラー
- <https://anihk.com/anime/alice-gear-aegis-expansion>（2）：アリス・ギア・アイギス Expansion、高幡 のどか
- <https://zhuanlan.zhihu.com/p/681276713>（1，仅摘要）：ブーストゲージ
- <https://zhuanlan.zhihu.com/p/1956401608515647185>（1，仅摘要）：シュタインズゲート
- <https://zhuanlan.zhihu.com/p/170491340>（1，仅摘要）：レイブレード・インパルス
- <https://www.toy-people.com/?p=74188>（1，仅摘要）：レイブレード
- <https://www.toy-people.com/?p=73452>（1，仅摘要）：バーゼラルド
- <https://www.toy-people.com/?p=55706>（1，仅摘要）：ガネーシャ
- <https://www.sony.co.jp/en/Products/Developer-Spatial-Reality-display/zh/develop/Specifications.html>（1，仅摘要）：空間再現ディスプレイ
- <https://www.hpoi.net/hobby/56396>（1）：メガミデバイス
- <https://www.gcores.com/articles/143828>（1，仅摘要）：サーガイア
- <https://www.gcores.com/articles/128183>（1）：創彩少女庭園
- <https://www.gamer.ne.jp/game/1000050471/>（1，仅摘要）：ごまおつ
- <https://www.bilibili.com/video/BV1xnJSzDEUS/>（1，仅摘要）：銀河特急ミルキー☆サブウェイ
- <https://www.bilibili.com/video/BV1vj411S7BB/>（1）：ヴェルサス
- <https://www.bilibili.com/video/BV1vf4y197WL/>（1，仅摘要）：シルフィーII
- <https://www.bilibili.com/video/BV1ui4y1t7e9/>（1，仅摘要）：スペースハリアー
- <https://www.bilibili.com/video/BV1ZK4y1Q7aD>（1）：バンシー宙域
- <https://www.bilibili.com/video/BV1QgeP6DEP7/>（1）：SIN
- <https://www.bilibili.com/video/BV1JEpxz1EMh/>（1）：アルフライラへの道
- <https://www.bilibili.com/video/BV1J5411N7uz>（1）：ノーブルヒルズ
- <https://www.9game.cn/xiazai/787668/>（1，仅摘要）：イロウス
- <https://www.9game.cn/news/5109899.html>（1）：シャノアール
- <https://www.3loumao.org/8222.html>（1）：ショットギア
- <https://www.233leyuan.com/post-detail/1973729955255588163>（1）：チャージ
- <https://store.steampowered.com/app/1096900/RPG_Maker_MZ/?l=schinese>（1，仅摘要）：RPG Maker
- <https://saiganak.com/zh/news/alicegearaegis-youjo-senki-collabo/>（1，仅摘要）：幼女戦記
- <https://livejapan.com/zh-cn/in-tokyo/in-pref-tokyo/in-odaiba/spot-lj0070622/reviews/>（1，仅摘要）：SMALL WORLDS TOKYO
- <https://gameplayhk.com/mobile-game/project-tokyo-dolls>（1，仅摘要）：戦闘人形
- <https://anihk.com/character/shiina-kuze-magical-girl-lyrical-nanoha-exceeds-gun-blaze-vengeance>（1）：瑞穂
- <https://acg.gamer.com.tw/acgDetail.php?s=86930>（1，仅摘要）：粒咲 あんこ
- <https://acg.78dm.net/ct/109890.html>（1，仅摘要）：ヘキサギア

## 没能读到的网站

巴哈姆特部分帖子、知乎、百度贴吧、百度百科、哔哩哔哩专栏、灰机 wiki、玩具人拒绝自动读取或正文为空；萌娘百科部分页面只返回标题；BWIKI 中途开始拒绝读取。都没有绕过。这些站点上可能还有更好的译名依据。
