# 中文字形

游戏的界面字体是固定字库，缺大半简体字。这里用[资源圆体](https://github.com/CyanoHao/Resource-Han-Rounded)补上，格式和用法见 [docs/design.md](../docs/design.md)。

- `charset.txt`：要渲染的字。GB2312 全部汉字、通用规范汉字表一二级（取自 Unihan 的 `kTGH`）、游戏原字体里已有的汉字，再加原字体没有或不能用的符号。假名、字母、数字和其他符号仍用原字体。`‰ ¤ § ℡ ¶ ∂ ™` 在游戏里被改画成图标，不要加进来。
- `build_font.py`：渲染脚本。
- `OFL.txt`：资源圆体的许可（SIL OFL 1.1）。`zhfont.pack` 是它的衍生作品，同样按 OFL 分发，要和许可放在一起。

## 生成

1. 从[资源圆体 v1.910](https://github.com/CyanoHao/Resource-Han-Rounded/releases/tag/v1.910) 下载 `RHR-CFF2-CN-1.910.7z`，解压出 `ResourceHanRoundedCN-VF.otf`。
2. 运行 `uv run fonts/build_font.py --font <字体路径>`，约一分钟，生成 `dist/zhfont.pack` 和 `dist/zhfont-OFL.txt`。
3. 检查：`uv run --with fonttools,numpy,pillow python -m unittest discover fonts`
