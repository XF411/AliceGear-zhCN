# 工具

需要 Python 3.12、自己安装并启动过一次的游戏（标题画面下载完必需数据即可，不需要登录很久的账号）。全程离线，只读游戏文件。

```powershell
python -m venv .venv
.venv\Scripts\pip install -r tools/requirements.txt
.venv\Scripts\python tools/l10n.py extract
```

游戏目录自动查找，找不到时加 `--game 目录`，或设环境变量 `AGA_GAME`。

| 命令 | 作用 |
|---|---|
| `extract` | 提取全部日文到 `/extracted/`（不进仓库）。约 1 分钟 |
| `verify` | 核对提取结果和游戏自己的读表库逐字节一致；`--runtime 文件` 核对插件的诊断日志 |
| `hooks` | 用游戏自带的运行库把插件的补丁装一遍，核对挂点和 `dist/` 里的包，不启动游戏。先 `dotnet build src/Plugin.Tests -c Release` |
| `diff` | 游戏更新后重新提取，列出新增、改动、消失 |
| `batch make` | 把待翻内容切成批次；`--cat 类别…` 只切这些，`--chars` 每批字数，`--limit` 最多几批 |
| `batch merge` | 检查并合并译好的批次 |
| `batch status` | 列出还没合并的批次 |
| `lint` | 检查全部译文；`--warnings` 连警告一起列 |
| `status` | 各类别的进度 |
| `pack` | 生成 `dist/zh.pack`；有占位符对不上的译文就不生成 |

`lint`、`pack` 不需要游戏；有 `/extracted/` 时 `lint` 会多查一些。

## 翻译流程

1. `batch make --cat ui --limit 5` 写出 `/extracted/batches/ui-0001.json` 等。每个批次自带规则和用得到的术语，`items` 每条是 `[编号, 说话人或类型, 日文]`，编号 0 的是上下文。
2. 译文存成同目录的 `ui-0001.out.json`：`{"1": "译文", "2": "译文"}`。
3. `batch merge`。合格的写进 `translations/`；不合格的自动放进 `ui-0001r`，附上原因，改完再合并一次。合并不要同时跑两份。

- 已经切出去、还没合并的内容不会重复切，可以多人同时译不同批次。
- 主数据按行块去重：同样的行、只有数字不同的行只出现一次，合并时拼回整条。
- 剧情按脚本成批，带说话人、选项和前后文；同一句在别处出现过就只当上下文。译者不用管断行和 `\@`。
- 改术语：先改 `translations/glossary.tsv`，跑 `python tools/check_glossary.py` 检查，再切批次；术语是切的时候写进去的。翻译规范见 [docs/style-guide.md](../docs/style-guide.md)。
- 个别位置要用不同译法时写 `translations/overrides.tsv`。
- `translations/prefab.tsv` 由 `extract` 自动补充，不用手改。

## 游戏更新后

1. 启动一次游戏，等它下载完，关掉。
2. `hooks` 看挂点还在不在，`verify` 看提取还准不准。
3. `extract`、`diff` 看新增和改动，再 `batch make` 补译。改动过的句子会附上旧译文。
4. `lint`、`pack`。没补译的句子在游戏里显示日文，不影响使用。

## 类别

`ui pregame prefab code chara guide quest skill item weapon gear accessory`（主数据和界面）、`story actress commu home lesson factor event festa scene const`（剧情）、`voice quiz unref old`。含义见 `agzh/category.py`。排序用的读音、开发测试脚本、策划备注不翻。

## 测试

```powershell
dotnet build src/Plugin.Tests -c Release   # 不编译就跳过端到端那一项
.venv\Scripts\python -m unittest discover tools/tests
```
