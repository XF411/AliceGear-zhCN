# /// script
# requires-python = ">=3.12"
# dependencies = ["fonttools", "numpy", "pillow>=11"]
# ///
"""把资源圆体渲染成字形包 dist/zhfont.pack（格式见 docs/design.md）。

用法：uv run fonts/build_font.py --font ResourceHanRoundedCN-VF.otf
"""
import argparse
import gzip
import hashlib
import shutil
import struct
from pathlib import Path

import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
FONT_SHA256 = "ee3f276c9f9ee77c726d4e9c88350a3de73fb297633c54d510971ee636dceb1e"  # v1.910
ATLAS = 4096
KEEP = 2048  # 左下角留给游戏原图集
CELL = 32  # 全角步进
SS = 8  # 超采样倍数
CANVAS = 56  # 单字画布，单位像素
ORIGIN = 8  # 画布里的字格左上角
PAD = 1  # 字形四周的透明边，缩放采样时不会切边，也不会串到邻字

# 字号、横移、基线（从行顶往下）、字重、圆度、描边（1/SS 像素）、破折号上下边。
# 位置和大小按原字体共有汉字的平均外框对齐，粗细按笔画少的常用字的墨迹面积对齐。
STYLES = {
    "common_font_0": dict(size=32.5, dx=-0.3, base=34.2, wght=660, rond=100, stroke=0, dash=(20.5, 23.5)),
    "common_font_1": dict(size=31.5, dx=0.1, base=35.6, wght=900, rond=30, stroke=1, dash=(20.5, 25.5)),
}
ADVANCE = {"·": 16}  # 间隔号占半格


def load_charset(path=HERE / "charset.txt"):
    lines = path.read_text(encoding="utf-8").splitlines()
    return sorted(set("".join(l for l in lines if not l.startswith("#"))))


def render(ch, font, style):
    """返回 (advance, minX, maxY, 像素)，像素自上而下。"""
    natural = CELL if ch == "—" else font.getlength(ch) / font.size * CELL
    advance = ADVANCE.get(ch, round(natural))
    x = ORIGIN + style["dx"] + (advance - natural) / 2
    y = ORIGIN + style["base"]
    img = Image.new("L", (CANVAS * SS, CANVAS * SS))
    draw = ImageDraw.Draw(img)
    if ch == "—":  # 字体里的不足一格，连用会断开，改画左右各多出 1 像素的横线
        y0, y1 = (round((ORIGIN + v) * SS) for v in style["dash"])
        draw.rectangle(((ORIGIN - 1) * SS, y0, (ORIGIN + CELL + 1) * SS - 1, y1 - 1), fill=255)
    else:
        draw.text((round(x * SS), round(y * SS)), ch, fill=255, font=font, anchor="ls", stroke_width=style["stroke"])
    a = np.asarray(img, np.float32).reshape(CANVAS, SS, CANVAS, SS).mean((1, 3)).round().astype(np.uint8)
    ink = a >= 8
    ys, xs = np.flatnonzero(ink.any(1)), np.flatnonzero(ink.any(0))
    if not len(ys):
        raise ValueError(f"{ch} U+{ord(ch):04X} 没有笔画")
    top, bottom, left, right = ys[0] - PAD, ys[-1] + 1 + PAD, xs[0] - PAD, xs[-1] + 1 + PAD
    if top < 0 or left < 0 or bottom > CANVAS or right > CANVAS:
        raise ValueError(f"{ch} U+{ord(ch):04X} 超出画布")
    glyph = np.where(ink, a, 0)[top:bottom, left:right]
    return advance, int(left - ORIGIN), int(ORIGIN - top), glyph


def place(sizes):
    """按高度分行摆放，返回各字形左下角坐标。先用上半张，再用右下角。"""
    regions = [(0, KEEP, ATLAS, ATLAS), (KEEP, 0, ATLAS, KEEP)]
    x0, y0, x1, y1 = regions.pop(0)
    x, y, row = x0, y0, 0
    out = [None] * len(sizes)
    for i in sorted(range(len(sizes)), key=lambda i: (-sizes[i][1], i)):
        w, h = sizes[i]
        while True:
            if x + w > x1:
                x, y, row = x0, y + row, 0
            if y + h <= y1:
                break
            if not regions:
                raise ValueError("图集放不下")
            x0, y0, x1, y1 = regions.pop(0)
            x, y, row = x0, y0, 0
        out[i] = (x, y)
        x, row = x + w, max(row, h)
    return out


def pack_font(name, chars, glyphs):
    atlas = np.zeros((ATLAS, ATLAS), np.uint8)  # 第 0 行是最底一行
    raw = name.encode()
    out = [struct.pack("<H", len(raw)), raw, struct.pack("<I", len(chars))]
    for ch, (adv, min_x, max_y, g), (px, py) in zip(chars, glyphs, place([g[3].shape[::-1] for g in glyphs])):
        h, w = g.shape
        atlas[py:py + h, px:px + w] = g[::-1]
        out.append(struct.pack("<I5h4H", ord(ch), adv, min_x, min_x + w, max_y - h, max_y, px, py, w, h))
    return b"".join(out) + atlas.tobytes()


def header(count):
    return b"AGZF" + struct.pack("<3I", 1, ATLAS, count)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--font", type=Path, required=True, help="ResourceHanRoundedCN-VF.otf 的路径")
    ap.add_argument("--out", type=Path, default=HERE.parent / "dist" / "zhfont.pack")
    args = ap.parse_args()

    if hashlib.sha256(args.font.read_bytes()).hexdigest() != FONT_SHA256:
        print("注意：字体文件和 v1.910 不一致，字重和对齐可能要重调")
    chars = load_charset()
    cmap = TTFont(args.font, lazy=True).getBestCmap()
    missing = [c for c in chars if ord(c) not in cmap]
    if missing:
        raise SystemExit("字体缺字：" + "".join(missing))

    body = [header(len(STYLES))]
    for name, style in STYLES.items():
        font = ImageFont.truetype(args.font, round(style["size"] * SS), layout_engine=ImageFont.Layout.BASIC)
        font.set_variation_by_axes([style["wght"], style["rond"]])
        body.append(pack_font(name, chars, [render(c, font, style) for c in chars]))
        print(f"{name}: {len(chars)} 个字形")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(gzip.compress(b"".join(body), 9, mtime=0))
    shutil.copyfile(HERE / "OFL.txt", args.out.with_name("zhfont-OFL.txt"))  # OFL 要求随字形分发
    print(f"{args.out}  {args.out.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
