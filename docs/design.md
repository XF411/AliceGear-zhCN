# 设计

- `src/Plugin`：BepInEx 5 插件（net472，`AliceGearZhCN.dll`），运行时替换文本、给位图字体补中文字形。不改任何游戏文件。
- `tools`：Python 3.12 工具，从**使用者自己的游戏**离线提取日文、比对更新、检查译文、打包。
- `translations`：译文。
- `fonts`：字符集、渲染脚本和字体许可。

仓库里只有译文和原文的哈希，**没有成段的日文原文**，只有术语、技能说明的固定句式和考读音的选项这类短句。提取出的原文放 `/extracted/`，不进仓库。

## 文本键

`h` = XXH64(原文的 UTF-8 字节, seed 0)，16 位小写十六进制。原文是挂点拿到的完整字符串，不做任何规范化。

“含日文”指含 U+3041–3096、U+30A1–30FA、U+FF66–FF9F、U+3400–4DBF、U+4E00–9FFF、U+F900–FAFF、々、〆 之一；不含的不提取、不查表。两边的实现是 `tools/agzh/text.py` 的 `JP` 和插件的 `Japanese.Any`，改一处要一起改。

离线算出的 `h` 和挂点上的一致，靠这几条保证：

| 来源 | 依据 | 核对办法 |
|---|---|---|
| 主数据 | `getJp` 从 `appplugin.dll` 的 `prmTblStr` 取 UTF-8 字节，直接转成字符串 | `tools/l10n.py verify` 直接调用这个库，把 266 张消息表 428,518 行逐字节比对，1.109.1 全部一致 |
| 剧情 | 文本表解密后是 JSON，`getMessage` 原样返回其中的字符串 | 文件里只用了 `\uXXXX` 和 `\\` 两种转义，两边解析结果相同；没有控制字符和无效 UTF-8 |
| 预制体、字面量 | `m_Text` 和 `ldstr` 的内容就是文件里存的字符串 | 同上 |
| 哈希算法 | 插件自己实现 XXH64，工具用 `xxhash` 库 | 两边的测试用同一份 `src/Plugin.Tests/fixtures/xxh64.tsv` |

实机再用 `verify --runtime missing.tsv` 核对：诊断日志里的每个 `ctx`、`h` 都应在提取结果里找到同样的一对。

## 挂点

| 来源 | 位置 | 上下文 ctx |
|---|---|---|
| 主数据消息表 | 7 个 `*_MessageTableAccessorBase.getJp`（string、uint 两种重载）的 postfix | `m:<表名>:<行键 CRC32>` |
| 剧情 | `Common.KiteScript.AliceKitePlayer+MessageLocalizer.getMessage(string,int)` 的 postfix | `s:<脚本名>:<序号>` |
| 脚本字节码常量（教程提示等） | 白名单，不做全局替换 | `c:<主剧本名>` |
| prefab 固定文字 | `UnityEngine.UI.Text.OnEnable` 的 postfix，只认 `prefab.tsv` 里的文字 | `p:<物体路径>` |
| 代码字面量 | 白名单方法（连同里面的匿名函数、协程）的 transpiler | `l:<类型::方法>` |

ctx 的写法（译文文件、`overrides.tsv`、`denylist.tsv`、诊断日志都用这一种）：

- `m`：表名不带 `.json`；行键 CRC32 是游戏自己的算法（每个字符只取低 8 位），写 8 位小写十六进制，如 `m:system_message:0012ab34`。普通数据表写成 `表名.列名`，目前只有 `count_down.rwdWinMessage`。
- `c`：只在显示函数的参数上替换（地名标题、`<var>` 变量、电视字幕、小游戏文字、战斗教学提示），不碰常量表。剧本名是正在播放的主剧本，不是常量所在的公共库；战斗教学是关卡脚本名。
- `l`：白名单在 `tools/agzh/literals.txt`，提取工具读它，插件编译时嵌入。`march_map.difficultLabel` 和 `battleDefines` 的 `areaClearMessage` 没有合适的读取口，在取值的方法里替换，也算这一类。
- `p`：运行时是从场景根物体开始用 `/` 连接的完整路径，去掉 `(Clone)`。特例表里可以只写后半截（预制体内部路径），从某个物体名开始写全就行。只在物体第一次启用时替换，而且只替换 `prefab.tsv` 列出的几十条：代码可能在启用前就填好了内容，玩家起名“アリス”、留言写“よろしく”时不能被当成界面文字翻掉。
- `c`、`l` 一处可能有好几条，特例表里可以在末尾加 `:<h>` 只管其中一条，不加就管整处。

不挂 `Text.text` 的 setter。查找顺序：不含假名和汉字→原样；`denylist`→原样；`overrides`（按 ctx）→译文；主表（按 h）→译文；否则日文，诊断模式下记录。补丁出错一律返回日文。空译文当作没翻。取表很频繁，所以译文解码一次就留着，`m`、`s` 的特例先比末尾编号，对上了才拼 ctx，平时查一次不分配内存。键名带 `_READING_` 的是排序用的读音，不翻。

插件启动时自检挂点：日志里一行“挂点自检：消息表 16/16，…”，缺哪个另起一行警告，其余照常工作。没有包文件时不装任何补丁。

不开游戏也能核对：`tools/l10n.py hooks` 用游戏自带的 Mono 运行库载入游戏代码，把补丁真的装一遍，再读一遍 `dist/` 里的两个包。游戏更新后先跑它。

### 参与逻辑的字符串

按 1.109.1 的代码核对过，下面这些不会被改到：

- 网页通信的前缀、Cookie 模板、网址，以及 `P_LAB_MSG_STAR`（只取第一个字符）、任务编号和生日的分隔符：都不含日文，另外写进了 `denylist.tsv`，防止以后变。
- 排序用的读音：键名带 `_READING_`，跳过。没有读音的列表按显示名排序，译后顺序会变。
- 问答题按选项序号判对错，不比较文字。剧情脚本对文本表里的日文只做拼接、显示和“是否为空”的判断，没有拿它和别的文字比较。
- 技能参数是 `[['名称','说明'], …]`，游戏会按 JSON 解析。结构变了 `lint` 和 `pack` 都会拦下。

## 译文文件

`translations/**/*.tsv`，UTF-8、LF，表头 `h	sig	zh	ctx`。`zh` 和 `ctx` 里的换行写 `\n`，反斜杠写 `\\`，制表符写 `\t`。同一个 `h` 只出现一次，`ctx` 是它的第一个出现位置，只用来定位和分文件，插件不读。

`sig` 用来在没有原文时检查译文：原文里必须照抄的符号（占位符、标签、`<var>名字</var>`、`\@`、`‰` 等）排序后用空格隔开，类 JSON 参数加一项 `J` 和各行元素个数，最后是 `最宽一行x行数`（全角算 1）。例：`</color> <color=#ff0000> \@ 16x2`。

剧情（`s`、`c` 两类）的换行是**两个字符** `\n`，主数据是真换行；写进 TSV 后分别是 `\\n` 和 `\n`。剧情原文开头的缩进和结尾的 `\@\n    ` 由工具照搬，译者只看正文。

`segments.tsv`：`h	zh`，主数据的行块译文，不进发布包。主数据大量条目只是角色名、部位、数字不同，工具按行块切开只译一次，再拼回整条；数字不同的共用一份，写成 `{#1}`。游戏更新后，新条目能直接拼出来的不用再译。

`prefab.tsv`：`h	ctx`，预制体里写死的文字，`extract` 自动补充，只增不减。

`overrides.tsv`：`ctx	zh	note`。`denylist.tsv`：`ctx	note`。`glossary.tsv`：`ja	zh	kind	source	confidence	note`（只收人名、专有名词等短词）。`characters.tsv`：`ja	zh	gender_pronoun	self_ref	speech_style	address_captain	note`，给译者看的角色口吻，工具不读。

## 发布包 `zh.pack`（小端）

`"AGZH"`、u32 版本=1、u32 N、N×u64 升序哈希、(N+1)×u32 文本偏移、UTF-8 文本；然后 u32 M 条 overrides：每条 u16 长度+ctx、u32 长度+文本；然后 u32 K 条 denylist：u16 长度+ctx；最后 u32 P、P×u64 预制体文字的哈希（升序，只含有译文的）。整个文件用 gzip 压缩。

`pack` 会比对每条译文的保留符号和 `sig`，有一条对不上就不打包：占位符写错会让游戏的界面流程报错中断。

## 字形包 `zhfont.pack`（小端，整体 gzip）

`"AGZF"`、u32 版本=1、u32 图集边长=4096、u32 字体数；每个字体：u16 长度+名字、u32 字形数、每个字形 `u32 码位, i16 advance, i16 minX, i16 maxX, i16 minY, i16 maxY, u16 px, u16 py, u16 pw, u16 ph`（像素，原点左下），随后是 4096×4096 字节的 Alpha8（自下而上），**左下角 2048×2048 留空**给游戏原图集。

字形框四周各含 1 像素透明边，所以 minX、maxY 会比墨迹外扩 1。收全部常用汉字和原字体没有或不能用的符号，同一个码位以字形包为准；`·`（U+00B7）原字体里步进只有 1，换成半格 16，`—` 占满一格可连用。其余假名、字母、数字、符号沿用原字体。

字体名：`common_font_0`、`common_font_1`；`install_font`、`common_font_0_Multi` 沿用 `common_font_0` 的字形。

运行时：新建 4096² Alpha8 贴图，载入字形包，用 `Graphics.CopyTexture` 把原 2048² 图集拷进左下角；原字形 UV×0.5（`common_font_0_Multi` 只缩放 U<1 的），新字形合并进去。贴图和字形表都备好后再一起换上，免得只换了一半，文字变成碎块；写回后读出来逐字核对，对不上的个数写进日志。最后让用到这个字体的 Text 全部重画。重复调用不会再缩放一次。

实测（1.109.1）：`Font.characterInfo` 的 `index` 等于**字符码减 32**（空格是 0）；汉字 advance 32、minY≈-37、maxY≈-7；原贴图 2048² Alpha8、不可读；`Graphics.CopyTexture` 可用。

## 插件的文件与诊断

`AliceGearZhCN.dll`、`zh.pack`、`zhfont.pack` 和图片差分 `zhimages.pack` 放在同一个目录（`BepInEx/plugins/AliceGearZhCN/`）。配置在 `BepInEx/config/alicegear.zhcn.cfg`。

**卸载时不放回、只留备份的情况**：玩家自己的 BepInEx 核心配着另一代写法的配置时，安装会换上能启动的配置；卸载后保留这份，原件在旁边的 `.zhcn-backup`，并在提示里写明位置。

玩家的 BepInEx 里还有别的插件时，卸载不动 BepInEx：原来关着的会一直开着，换下的文件留在旁边的 `.zhcn-backup`。没有别的插件，但玩家装完以后换过整套的，这套也不动，旁边的 `.zhcn-backup` 全部收进 `AliceGear-保留`，免得以后被当成新换那套的原件。

安装前 BepInEx 关着或缺配置，装好以后玩家又重新解压过一整套，配置内容和安装器写的相同时分不出是谁放的，卸载会恢复成安装前的样子。

装好以后玩家又换过整套 BepInEx、自己把它关掉，再更新汉化会重新打开，卸载后仍是打开的。关着的那份配置在 `AliceGear-保留`。原来缺的会收走，提示里写明这套 BepInEx 不会启动、要放回哪几个文件。

从旧测试版升级上来的，如果原来的 doorstop_config.ini 带 UTF-8 文件头（BOM），或者里面有自己加的节，卸载后保留旧版改过的那份，原件在旁边的 .zhcn-backup 里。

归属以记录加内容判断。单独还原旧的安装记录，会把同版引导当成本工具装的。备份和恢复时将记录与当时的实际文件一起处理。详见[安装回归与共用引导](installer-checks.md)。

打开诊断后，在 `BepInEx/AliceGearZhCN/` 里每次启动重写两个文件，每条原文只记一次：

- `missing.tsv`：`ctx	h`，挂点拿到了日文但没有译文。`p`、`c` 两类只记还带假名的。
- `visible.tsv`：`ctx	h`，画面上仍带假名的文字所在的物体路径，用来抓拼接的、服务器下发的文字。这里的 `h` 是显示出来的整段文字的哈希。

打开“同时记录原文”会多一列 `text`，转义规则和译文文件相同。

编译：`dotnet build src/Plugin -c Release`，游戏目录自动从 DMM GAME PLAYER 的安装记录里找，也可以 `-p:GameDir=...`。测试：`dotnet run --project src/Plugin.Tests -c Release`；编译过测试程序以后，`tools/tests` 里还有一项端到端测试：Python 打包，插件的代码读出来查，再写回去逐字节比。

工具用法见 [tools/README.md](../tools/README.md)。

## 新版本提示

| 文件 | 管什么 |
|---|---|
| `UpdateList.cs` | 翻页、比版本、挑出缺的每一版。不用引擎，离线测试 |
| `Json.cs` | 读接口返回的 JSON。不用引擎，离线测试 |
| `UpdateNotes.cs` | 发布说明变普通文字、拆段、断行。不用引擎，离线测试 |
| `UpdateNotice.cs` | 什么时候查、什么时候弹 |
| `GameScreen.cs` | 现在的画面能不能弹 |
| `UpdateWindow.cs` | 窗口 |

**查**：第一个场景载入后查一次 `https://api.github.com/repos/XF411/AliceGear-zhCN/releases`，每页 100 条，翻到当前版本或翻完为止，最多 10 页，每页限时 10 秒。哪一页没取到就整个当没查到，日志里留一行，不弹窗。自己设的请求头只有 `Accept` 和写着 `AliceGearZhCN` 的 `User-Agent`；引擎另外会带上 `X-Unity-Version`（所有玩家都一样的引擎版本号），去不掉。配置里关掉就不发请求。

**不能用 `JsonUtility`**：插件是游戏运行以后才载入的，引擎不认里面自己定义的类型，数组和嵌套对象读出来是 null，也不报错，看着就像“没有新版本”。写在 Unity 工程里编译的代码没有这个问题，所以在工程里试不出来，要把编好的 DLL 放进播放器才看得到。现在用自己的 `Json.cs`，离线测试跑的和游戏里是同一段；有一处读不懂就整个算没查到。

当前版本取自插件 DLL 的 `InformationalVersion`，所以打包时必须把版本号传给插件（`-p:Version=`）。漏了会变成 `0.1.0`，当成正式版，测试版就都不提示了。

**说明怎么写**：发布说明里有标题叫“更新内容”的，只显示那一节；没有就显示整篇，去掉 64 位校验值和只剩校验值的小节。只认标题、列表、加粗、代码、链接，其余原样显示。

**什么时候弹**（对照 1.109.1 的代码）：

- 标题画面：场景 `title`，`TitleUI.isStart_` 为真（在等“点击开始”），没有对话框和小窗。名字对不上时只看场景名。
- 主页：场景 `game`，页面树最里层是 `HomeTop.MainPage`，数据读完，登录奖励和公告那一串弹完，黑幕已拉开，没有小窗、全屏窗、新手引导。名字对不上就不在主页弹。
- 两处都要：`EventSystem` 开着（载入、通信、切页面时游戏会关掉它），没有报错框，前台窗口是游戏而且没有最小化，日常助手没在动手。满足半秒才弹，不满足马上藏，藏起来就是整个停用。答过一次，这次启动就不再弹。
- 日常助手（`aga.assistant`）没有给别的插件用的接口，按名字读它插件类的私有字段 `runner` 和 `resident` 的 `Busy`。读不到就当它在忙。
- 循环解析动手前要先用射线探主页按钮点不点得到，探到了才动手、才算忙。所以窗口的 `PlayerRaycaster` 只挡输入模块（玩家的鼠标、触摸、手柄光标）发的射线，不挡别人自己造的；全挡的话，它等窗口关，窗口等它忙，会一直等下去。它一动手，窗口当帧就藏，它从下一帧才开始点，点不到窗口上。

**挡点击**：窗口用 Overlay 画布，排序 30000；游戏的画布画在相机上，最高 100，都在下面。标题画面只有 UGUI 按钮。主页的镜头、点角色、横幅和标签虽然直接读鼠标（`FingerInput`），但都要先由 UGUI 射线点中自己的区域才理会，所以一块全屏挡板就够。

**常驻**：自己建 `DontDestroyOnLoad` 的物体，全部标 `HideAndDontSave`。游戏弹报错框时 `ServiceLocatorRoot.pause` 会把 `FindObjectsOfType` 找得到的脚本都停用，标了就找不到。

**本插件自己的挂点**：`Text.OnEnable` 只在第一次启用时看一眼，那时字还没填，不会改到；`FontPatcher` 跳过动态字体；断行修正只管 `UITextEx`。

实机核对：

```
dotnet build src/Plugin -c Release -p:DefineConstants=UPDATE_TEST -p:Version=0.1.0-beta.3 -o 别的文件夹
```

这样编出来的插件不联网，读插件旁边 `update-test` 文件夹里的 `1.json`、`2.json`……（内容和接口返回的一样），没有那个文件就当没取到。正式编译里没有这段代码，**这个版本不能发出去**。

## 译文规则

- 占位符 `{0}`、标签、`\@`、JSON 结构、`‰ ¤ § ℡ ¶ ∂` 等特殊字符原样保留。剧情里的 `\@` 丢了，这句就不显示。
- 去掉 ruby 注音。剧情每行不超过 18 个全角字，最多 3 行。
- WebView 通信用的消息、网址、读音列不翻。

## 复核后补充的要求

- 脚本字节码常量里有约 1,387 条会显示的日文（地名标题、战斗教学提示等），不经过 `getMessage`。在显示函数上按整句替换：`playEffectiveTitle`、`showTutorialText`、`msgAddVariable`、`minigame_setMsg`、`addSelectCommand`、`setTVShowMessage`。不改常量表，里面还有逻辑用的日文。地名标题可能是「常量 + 文本表后半段」拼成的，后半段可能已被译成中文。
- 译文一律去掉 ruby：`RubyableText` 把注音正文当正则用，正文含半角括号、问号会抛错。
- 两个角色名不能译成同样的字：ギアオク 用两个标签文字是否相同决定显示。
- 名字超过 8、10、11、14 字的界面会缩小，译名尽量短。
- 载入后的词典只读，避免多线程问题。
- 运行中切换语言不能完全生效，改设置后重启游戏。
- **实测坑**：`CharacterInfo` 的 `uvBottomLeft`、`uvBottomRight`、`uvTopLeft`、`uvTopRight` 互相关联，必须先把四个角全部读出来再写回，边读边改会把坐标重复缩放，文字变成碎块。写回后逐个核对。
- 实测：同名字体可能同时有多个实例（如两个 `common_font_1`），按实例 ID 分别处理；带遮罩的文字用的是材质副本，换贴图后要对使用该字体的 Text 调 `SetAllDirty()`。
