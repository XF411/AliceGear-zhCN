# 图片文字构建

## 从干净副本复建单文件安装器

以下步骤以 DMM Windows x64 1.109.1 和补丁 0.1.0-beta.3 为准。在新的源码副本根目录执行，避免覆盖留存的安装器。保持 Git 的 LF 行尾设置。构建用现有译表和中文排版规则，游戏在运行时提供底图。无需提取原文、导出图集、登录账号或启动游戏。

### 本地输入

- 使用自己合法安装的游戏和 [BepInEx 5.4.23.6](https://github.com/BepInEx/BepInEx/releases/tag/v5.4.23.6)。可在仓库外另存只读引用目录，按下表保留相对结构。要运行下方的完整验证，请同时准备第三列。也可以给出已有这些文件的游戏目录。编译时显式指定该目录以免自动查找。
- 另备官方原包 `BepInEx_win_x64_5.4.23.6.zip`，用于封装加载器。`tools/build_installer.py` 核对固定的 SHA-256。不要用已安装目录自行压缩代替。
- [资源圆体 v1.910](../../fonts/README.md) 的 `ResourceHanRoundedCN-VF.otf` 和下节所列七个原始 TTF。使用同一套字体生成常规字形及图片字层。字库无需安装到系统。
- 思源宋体 `NotoSerifSC-VF.ttf` 2.02，SHA-256 `a4aed9985a5916fbf6690456f8732a9fccd517938e353165d4142b4f11a39280`。新版 Windows 自带，在 `C:\Windows\Fonts`。没有的话另备同一版，用环境变量 `ZH_SERIF` 指定文件路径。版本不对时排图会停下并提示。
- 使用 Windows x64、Visual Studio 的开发者 PowerShell、可编译 WPF 的 MSBuild（验收用 18.11.1.51303）、.NET SDK 10.0.404 和 .NET Framework 4.7.2 目标包。NuGet 需提供 `Microsoft.NETFramework.ReferenceAssemblies` 和 `Microsoft.NETFramework.ReferenceAssemblies.net472` 1.0.3。
- 本次使用 Python 3.12.14、Node.js 24.14.0、npm 11.12.0。npm 锁文件固定 `@napi-rs/canvas` 1.2.1。首次安装工具依赖或还原包需要可用的包源或本地缓存。

| 相对目录 | 插件编译所需 | 离线测试还需 |
|---|---|---|
| `alice_main_Data/Managed` | `UnityEngine.dll`、`UnityEngine.CoreModule.dll`、`UnityEngine.InputLegacyModule.dll`、`UnityEngine.TextRenderingModule.dll`、`UnityEngine.UI.dll`、`UnityEngine.UIModule.dll`、`UnityEngine.UnityWebRequestModule.dll` | 同版本的其余 `UnityEngine*.dll` 和 `netstandard.dll` |
| `BepInEx/core` | `BepInEx.dll`、`0Harmony.dll` | 原包此目录内的其余 DLL，包括 Mono.Cecil 和 MonoMod 依赖 |

以上只需要未改动的引用文件。不要复制游戏业务程序集、存档、账号配置或其他插件。如果只提供第二列，插件和安装器可以编译，但测试程序可能在打印结果前退出。补齐后重新编译 Plugin.Tests。

### 构建与检查

将下列四个输入变量改成各自的本地路径，示例使用仓库旁的独立输入目录。使用 PowerShell 7.3 以上版本。若使用已有环境，可直接将 `$py` 指向对应环境的解释器，跳过环境创建和依赖安装。更换工具链时先核对各分包，再核对安装器。

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$refs = (Resolve-Path '../inputs/refs').Path
$loader = (Resolve-Path '../inputs/BepInEx_win_x64_5.4.23.6.zip').Path
$rhr = (Resolve-Path '../inputs/ResourceHanRoundedCN-VF.otf').Path
$env:ZH_HANDS = (Resolve-Path '../inputs/hands').Path
# 系统里没有思源宋体时才需要：$env:ZH_SERIF = (Resolve-Path '../inputs/NotoSerifSC-VF.ttf').Path
$ms = (Get-Command MSBuild.exe).Source
$env:PYTHONUTF8 = '1'
$env:AGZH_ROOT = $null
$env:ZH_FACES = $null
$env:ZH_SAMPLE = $null
$env:ZH_SAMPLE_FILE = $null
python -m venv .venv
$py = (Resolve-Path '.venv/Scripts/python.exe').Path
& $py -m pip install -r tools/requirements.txt fonttools==4.69.1 numpy==2.5.5 pillow==13.0.0
npm.cmd ci --prefix tools/images --ignore-scripts --no-audit --no-fund
& $py fonts/build_font.py --font $rhr
& $py tools/images/prepare_faces.py $rhr dist/faces
node tools/images/render.cjs $rhr
& $py tools/build_installer.py 0.1.0-beta.3 --game $refs --loader $loader --msbuild $ms
& $ms src/Plugin.Tests/Plugin.Tests.csproj /restore /t:Rebuild /p:Configuration=Release "/p:GameDir=$refs" /v:q /nologo
& ./src/Plugin.Tests/bin/Release/net472/Plugin.Tests.exe --images dist/zhimages.pack --font dist/zhfont.pack
& $py -m unittest discover -s tools/tests
Get-FileHash -Algorithm SHA256 -Path dist/*.pack,dist/*beta.3.exe,dist/*beta.3.zip | Format-List
```

安装器脚本会编译插件、检查译文、生成 `zh.pack`、组装载荷并编译安装器。没有本机原文时，`lint` 跳过与原文对比的检查，警告数可能不同。测试需在打包并编译测试程序后执行，避免因缺少产物而跳过。安装器测试只在临时模拟目录操作，以上命令不安装补丁。离线测试不涵盖真实引擎挂点和所有游戏画面。

### 验收指纹

下表是发布页上 0.1.0-beta.3 的指纹，对应标签 `v0.1.0-beta.3` 的源码。图包共 1,556 组、3,580 层。修改译文、字体、工具链或许可文本都可能影响结果。

| dist 下的文件 | SHA-256 |
|---|---|
| `zh.pack` | `7f3d838fd86e4442cc421c80f6bcb1eb1b282e3f0175ff1413b855ecd7e9a121` |
| `zhfont.pack` | `1cd6e9c4a53d2fe9635b27f74cf627f89ca5bb1ea65602363af0059bd77ae496` |
| `zhimages.pack` | `04cd33a356df37e58b276cfc2f0e95590d633648f42ac89c0eed5b1fd22e6b2f` |
| `AliceGear-zhCN-0.1.0-beta.3.exe` | `3c83213568bc44c864f86a46da88d6b895ccdffa301999a8c7b279b3acc6c6d1` |
| `AliceGear-zhCN-0.1.0-beta.3.zip` | `3ad08f394519a0cd177f321f961d495f95016ab07cbcd6796abb441378f79026` |

仅单文件安装器即可安装。代码库保留译文、资源指纹、排版参数、生成工具、测试和必要的第三方许可。原游戏与引用程序集来自本机，字体原件和加载器压缩包从对应发行版取得。原画、解包副本、原文提取结果、截图及日志含第三方内容或个人信息，留在仓库外。临时字库、依赖缓存、安装包及其他可生成文件不纳入源码。

## 单独构建图片文字

使用 Python 3、fontTools 4.69.1、Node.js 24 和与 [中文字形](../../fonts/README.md) 相同的资源圆体 v1.910。用项目根目录作为工作目录。先将以下四个 OFL 1.1 发行版的原始 TTF 存入 `dist/hands`，也可以用 `ZH_HANDS` 指定离线目录。思源宋体见上面的“本地输入”。

- [小赖字体 3.126](https://github.com/lxgw/kose-font/releases/tag/v3.126) 的 Xiaolai-Regular
- [悠哉字体 0.868](https://github.com/lxgw/yozai-font/releases/tag/v0.868) 的 Yozai-Light、Yozai-Regular、Yozai-Medium
- [霞鹜文楷 1.530](https://github.com/lxgw/LxgwWenKai/releases/tag/v1.530) 的 LXGWWenKai-Light、LXGWWenKai-Regular
- [马善政毛笔楷书](https://github.com/google/fonts/tree/main/ofl/mashanzheng) 的 MaShanZheng-Regular，许可副本在 `src/Installer/licenses/MaShanZheng-OFL.txt`

`hands.json` 固定七个文件的 SHA-256。构建前校验各自实际使用的字符。手写字体只供本机渲染，成品包含位图字层和许可文件。

```powershell
npm.cmd ci --prefix tools/images --ignore-scripts --no-audit
python tools/images/prepare_faces.py "资源圆体所在目录/ResourceHanRoundedCN-VF.otf" dist/faces
node tools/images/render.cjs "资源圆体所在目录/ResourceHanRoundedCN-VF.otf"
```

脚本校验字体 SHA-256，只读取字体、排版规则和样式。结果为 `dist/zhimages.pack`。可选第二个参数是已有的本地预览目录，生成逐层 PNG，不含游戏底图。字形准备脚本按规则字符集裁剪临时字体，固定圆度为 0、字重为 450、650、840 和 900，仅用于离线排版。修改字体准备脚本后需重新生成缓存。临时字体不参与打包。打包时同时保留 OFL 许可。构建安装器时可以用 `--msbuild` 传入 Visual Studio 的 MSBuild.exe。

## 定稿与分发核对

复建使用已确认的 `rules.json`。同目录 `approved.json` 记录外部定稿表的原始文件摘要、重画编号、分发组数及物理层数。重画编号的摘要按去重后排序、用 LF 连接、末尾不加换行的 UTF-8 字节计算。多个编号可合并成一层，也可用多层承接同一条定稿。保留原字、纯装饰和不替换的行不计作重画。分组覆盖及编号集合必须和定稿相同。正式包需由整套渲染生成，`zhimages.pack.json` 和 `zhimages.pack` 一起检查。构建前清空环境变量 `ZH_SAMPLE`、`ZH_SAMPLE_FILE`。调试时才设置前者为名称正则、后者为全新的仓库外 `.sample` 文件路径。

需要重新审校时，另备游戏原图切片索引、日中定稿表和同目录 `已定稿.txt` 摘要，运行 `python tools/images/check_copy.py <定稿表> <外部结果目录> --atlas <切片索引> --pack dist/zhimages.pack`。对照 `text`、分栏 `runs`、保留部分及实际绘制字段 `print`，再看运行时合成。图上字形是否完好、位置是否适合按钮、素材能否在当前版本实际触发，都需要看画面。更新定稿时先审查新增和撤回编号，再更新摘要及规则。安装回归见[双工具升级验证](../../docs/installer-checks.md)。

### 重算补底

`patches.json` 已经算好，平时不用管。改过 `grounds.json` 才需要重算。先在仓库外写一份原图清单，每行是 `贴图名<TAB>PNG 路径`，再运行：

```powershell
& $py tools/images/patch_ground.py ../inputs/sources.tsv 贴图名 --root ../inputs
```

不写贴图名就全部重算。参数写法见脚本开头的说明。

## 新增与校对

1. 在本机用游戏正常取得对应版本的素材。游戏文件、拆包内容、截图和原文留在仓库外。先分清是动态文本、普通纹理、独立透明字图，还是材质共用的图集。动态文字改译文表。
2. 用原图未改动时的名字、宽高、格式、mipmap 数和像素摘要锁定资源。摘要按照插件 ImagePatcher 的 Encode 方法计算，原点在左下，RGB565 和 ARGB4444 使用小端，DXT1 和 DXT5 按解压后的 RGBA32 计算，文字框的起点和宽高都要对齐 4 像素压缩块。双纹理材质还需要独立的 RGB24 色度摘要。Mask8 用于独立的角色形态或许可按钮 Alpha8 字图。
3. 在 rules.json 中添加中文与左上角坐标。对照 glossary.tsv 和对应界面译表。以 `|` 分行。文字限定在原切片内，双纹理切片如遇奇数边界，清字区可延伸至经过核对的 1 像素空白边距，对齐完整 2×2 色度块。同名不同尺寸、状态图和不同分辨率的资源分别核对。同名异版用 `原名@宽x高_格式` 区分，每种尺寸和格式只允许一个指纹，未知版本保持原图。
4. styles.json 按填色、描边、字重、倾斜、描边比例、阴影、辉光的次序定义样式。颜色用十六进制，斜杠分隔纵向渐变。角度单位为度。size 限制字号，leading 指定行距，wide 限制宽度拉伸。履历栏标题的 ruleFrom 指定细线的起始位置。图层可选择直接替换、横纵插值、保护非全不透明边缘的 badge、带多边形的 cut 或用于 RGB565、ARGB4444 的柔边 soft。cut 在包中以透明度 0 表示保留，以 1 表示清空。
5. 精细排版可启用 typeset。box 指定相对清字区的字框，runs 按行或组件指定独立字框及样式。face 对应准备的四档字体，track 以百分之一字身为单位调整间距，slant 是水平错切量。marks 指定强调词和颜色，highlight 设置强调词底色，rim 增加外描边。soft 可通过 fade 设置横向与纵向羽化宽度、最小混合比例，通过 mask 限定多边形，保持原图透明度。美术样式和局部底色均由参数生成。
6. 履历正文保留角色译表分句，按原栏目的起笔位置和高度排版。第一行的罗马字来自对应角色的 NAME_RO，经原图、RUBY 与 READING 校对，第二行中文名沿用项目译表。保留 y=143 分隔线。原注音压线时只在已核实的笔画范围内清边。标签继续使用印刷体。`hand` 选择手写字体，`pen` 启用笔迹变化，`drift` 按角色调整幅度，`paper` 用两项数字指定折痕下边和栏位底纹结束位置，按坐标重算纸纹。页眉、页脚、左右细字各自有字层。
7. 日文压在照片、人物或花纹上时，用补底：擦掉的每个像素从同一张原图的干净处照抄，线条和底纹能接上。在 `grounds.json` 写清擦哪里、从哪里抄。同一行字的擦除范围会自动抹成一条，免得数据里留下笔画的形状。再运行 `patch_ground.py` 算出 `patches.json`，把字层改成只叠字（`mode` 用 `poster`，`erase` 写 `[]`）。包里只有相对位置，没有原画的颜色，运行时才从玩家自己的贴图里取。只支持 RGB565 和 ARGB4444。算的时候要读本机原图，构建安装器时不用。
8. 编号、分组或层数变了，要同步改 `approved.json` 的 `groups`、`layers`、`required` 和 `ids`，算法见[定稿与分发核对](#定稿与分发核对)，不改的话生成图包会报错停下。`sheet` 只供维护者核对，不用改。
9. 运行 `python -m unittest discover -s tools/tests -p test_images.py`。编译 Plugin.Tests 后用 `src/Plugin.Tests/bin/Release/net472/Plugin.Tests.exe --images dist/zhimages.pack` 核对每一层实际能解压。最后在游戏里核对日志、各状态画面和同图集的相邻按钮。

运行时只替换已加载的内存纹理。读回和上传在主线程，核对、补底和叠字在后台线程，同时最多三张；算好之前显示原图，首次出现时可能闪过一下日文。色度图配对不唯一时不处理。更换 GPU、游戏更新或加载了别的画质版本，像素摘要不匹配时会记录“图片保留原版”。不要关闭指纹检查来兼容新版。
