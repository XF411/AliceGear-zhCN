# AliceGear-zhCN

《アリス・ギア・アイギス》（国服曾用名《机甲爱丽丝》）DMM Windows 版的简体中文汉化。**全部文本已译完，正在进游戏核对，暂无发布包。**

覆盖主数据、剧情、语音字幕和界面的全部文本，约 38 万条，对应游戏 1.109.1；游戏更新后可以增量补译。译文由 AI 翻译并抽查审校，专名参考国服和台服，难免有错漏，欢迎指正。

- 做法是一个 [BepInEx](https://github.com/BepInEx/BepInEx) 插件：游戏运行时把日文换成中文，并给游戏字体补上缺的简体字。
- 不改任何游戏文件，不联网，不碰通信内容和数值。
- 没翻到的句子照常显示日文。

## 安装

1. 从 BepInEx 的[发布页](https://github.com/BepInEx/BepInEx/releases)下载 **5.4.x 的 `BepInEx_win_x64`** 压缩包，全部解压到游戏目录，也就是 `alice_main.exe` 所在的文件夹。解压后这里会多出 `winhttp.dll` 和 `BepInEx` 文件夹。
   不知道游戏装在哪：开着游戏，在任务管理器里右键 `alice_main.exe`，选“打开文件所在的位置”。
2. 把汉化发布包里的四个文件放进 `BepInEx\plugins\AliceGearZhCN\`，没有这个文件夹就新建：

   | 文件 | 内容 |
   |---|---|
   | `AliceGearZhCN.dll` | 插件 |
   | `zh.pack` | 译文 |
   | `zhfont.pack` | 中文字形 |
   | `zhfont-OFL.txt` | 字体许可 |

3. 照常从 DMM 启动游戏。

**没有生效时**看 `BepInEx\LogOutput.log`：

- 没有这个文件：BepInEx 没装对位置，或者被杀毒软件删了 `winhttp.dll`。
- 有 `AliceGearZhCN` 开头的错误或“挂点”警告：多半是游戏更新了，把日志附在 issue 里。发之前先看一遍，删掉不想公开的内容。

## 更新

- **汉化更新**：关掉游戏，用新文件覆盖旧文件。三个文件要用同一次发布的。
- **游戏更新**：不用动汉化。没变的句子仍是中文，新增和改动的显示日文，等汉化补上。
- DMM 更新或修复游戏后如果汉化没了，重新做一遍安装步骤。

## 卸载

关掉游戏，删除 `BepInEx\plugins\AliceGearZhCN` 文件夹。

不再用任何 BepInEx 插件的话，把游戏目录里的 `BepInEx` 文件夹、`winhttp.dll`、`doorstop_config.ini`、`.doorstop_version`、`changelog.txt` 也删掉，就和没装过一样。

## 设置

第一次启动后生成 `BepInEx\config\alicegear.zhcn.cfg`，用记事本改，重启游戏生效。可以单独关掉翻译、字形或换行修正；“诊断”一节用来找漏翻，平时不要开。

## 已知限制

- 画在图片里的字（比如底部菜单）、游戏内网页（公告、规则）、服务器直接发来的文字、玩家的名字和留言不翻译。
- 问答题里考读音、考日语写法的选项保留日文，否则没法作答。
- 没有读音的列表按名称排序时，顺序和日文版不同；点唱机要用中文歌名搜索。
- 未翻译的日文里，汉字会显示成大陆写法。

## 参与翻译

仓库里只有译文和原文的哈希，没有日文。要翻译或校对，需要自己装好游戏，用工具从本地提取原文。步骤、命令和批次格式见 [tools/README.md](tools/README.md)，口吻、称呼和写法见[翻译规范](docs/style-guide.md)，文件格式见 [docs/design.md](docs/design.md)。

- 只想纠正一句：在 `translations/` 里搜到那句中文，改 `zh` 一列，其他列不要动。
- 人名和术语以 `translations/glossary.tsv` 为准。要改译名先提 issue，它会牵动很多句子。
- 占位符（`{0}`）、标签、`\@` 和 `‰ ¤ § ℡ ¶ ∂` 等符号必须原样保留。写错占位符会让游戏报错。
- 提交前运行 `tools/l10n.py lint`，不能有错误。
- 不要提交日文原文、游戏文件、反编译代码，也不要直接搬别人的汉化。`/extracted/` 已被忽略。

## 自己编译

需要 .NET SDK（开发用的是 10）、Python 3.12，以及装好 BepInEx 的游戏。

```powershell
dotnet build src/Plugin -c Release      # 得到 src/Plugin/bin/Release/net472/AliceGearZhCN.dll
python -m venv .venv
.venv\Scripts\pip install -r tools/requirements.txt
.venv\Scripts\python tools/l10n.py pack # 得到 dist/zh.pack
```

游戏目录会自动查找；找不到时，编译加 `-p:GameDir=游戏目录`，工具加 `--game 游戏目录`。`zhfont.pack` 的生成方法见 [fonts/README.md](fonts/README.md)。

不开游戏就能核对插件和当前游戏版本是否配套：

```powershell
dotnet build src/Plugin.Tests -c Release
.venv\Scripts\python tools/l10n.py hooks
```

## 风险与版权

- **风险自负。** 这是非官方项目，在运行时修改游戏客户端，可能违反游戏或 DMM 的使用条款，账号有可能因此受到处理。介意的话请不要使用。
- 与 COLOPL、Pyramid、DMM 无关。游戏及其文字、角色、商标的权利属于各自的权利人。
- 仓库和发布包不含游戏的原始文件、反编译代码和日文原文。
- 中文字形由[资源圆体](https://github.com/CyanoHao/Resource-Han-Rounded)渲染，按 [SIL OFL 1.1](fonts/OFL.txt) 分发，`zhfont.pack` 要和许可文件放在一起。
- 代码和译文的许可证还没定，正式发布前会补上。
