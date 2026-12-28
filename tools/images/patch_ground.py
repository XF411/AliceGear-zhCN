"""算出擦掉日文以后的补底：每个像素从同一张原图的哪里照抄。只输出相对位置，不输出颜色。

grounds.json 按贴图名写清三件事，坐标都是原图像素、左上角为原点。
  clear   擦哪里。in 是范围，pick 按颜色挑出笔画（不写就整块擦），grow 往外扩几格
  keep    擦的范围里不许动的地方
  ground  拿什么补，按顺序做。shift 平移照抄，可以给一串位移，前一个抄不到再用后一个，适合网格；smooth 由四周平滑接过来，
          其余按纹理找最像的地方抄，from 和 not 限定取样范围；seam 为 true 时把接缝的色差摊开
形状写 [x,y,宽,高] 或多边形 [[x,y],…]。
"""
import argparse
import base64
import json
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

BASE = Path(__file__).resolve().parent


def area(size, shapes):
    image = Image.new("1", size)
    draw = ImageDraw.Draw(image)
    if shapes and isinstance(shapes[0], (int, float)):
        shapes = [shapes]
    for s in shapes or []:
        if isinstance(s[0], (int, float)):
            draw.rectangle([s[0], s[1], s[0] + s[2] - 1, s[1] + s[3] - 1], fill=1)
        else:
            draw.polygon([tuple(p) for p in s], fill=1)
    return np.array(image)


def shapes_of(value):
    """单个多边形和一组形状都接受。"""
    if value and isinstance(value[0], list) and all(isinstance(p, list) and len(p) == 2 for p in value):
        return [value]
    return value


def grow(mask, n):
    for _ in range(n):
        q = mask.copy()
        q[1:] |= mask[:-1]
        q[:-1] |= mask[1:]
        q[:, 1:] |= mask[:, :-1]
        q[:, :-1] |= mask[:, 1:]
        mask = q
    return mask


def picked(rgb, rule):
    low, high = rgb.min(2), rgb.max(2)
    kind, *v = rule
    if kind == "light":
        return low >= v[0]
    if kind == "dark":
        return high <= v[0]
    if kind == "vivid":
        return high - low >= v[0]
    if kind == "near":
        return np.abs(rgb - np.array(v[:3])).max(2) <= v[3]
    raise ValueError(kind)


def hole_of(pixels, spec):
    size = (pixels.shape[1], pixels.shape[0])
    rgb = pixels[..., :3].astype(int)
    hole = np.zeros(pixels.shape[:2], bool)
    for item in spec["clear"]:
        zone = area(size, shapes_of(item["in"]))
        part = zone
        if "pick" in item:
            part = np.zeros_like(zone)
            for rule in item["pick"]:
                part |= picked(rgb, rule)
            part = grow(part & zone, item.get("grow", 2)) & zone
        hole |= part
    return hole & ~area(size, shapes_of(spec.get("keep", [])))


def texture(img, known, conf, off, todo, good, step, reach, size):
    """从外圈往里补，先补周围线索最多、线条最清楚的地方。"""
    h, w = known.shape
    r = size // 2
    gray = img.mean(2)
    left = int((todo & ~known).sum())
    while left:
        edge = todo & ~known & grow(known, 1)
        ys, xs = np.where(edge)
        if not len(ys):
            raise ValueError("要补的地方和已知底图不相连")
        s = np.pad(np.pad(conf, r).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
        weight = (s[ys + size, xs + size] - s[ys, xs + size] - s[ys + size, xs] + s[ys, xs]) / size ** 2
        y0, y1, x0, x1 = max(0, ys.min() - 4), ys.max() + 5, max(0, xs.min() - 4), xs.max() + 5
        gy, gx = np.gradient(np.where(known[y0:y1, x0:x1], gray[y0:y1, x0:x1], np.nan))
        slope = np.pad(np.nan_to_num(np.hypot(gx, gy)), 2)
        line = np.max([slope[ys - y0 + 2 + i, xs - x0 + 2 + j] for i in (-2, 0, 2) for j in (-2, 0, 2)], axis=0)
        best = int(np.argmax(weight * (line + 12)))
        y, x = int(ys[best]), int(xs[best])
        cy = np.arange(max(r, y - reach) + (y - max(r, y - reach)) % step, min(h - r, y + reach + 1), step)
        cx = np.arange(max(r, x - reach) + (x - max(r, x - reach)) % step, min(w - r, x + reach + 1), step)
        allowed = good[np.ix_(cy, cx)]
        if not allowed.any():
            raise ValueError(f"({x},{y}) 附近没有可抄的地方，放宽 from 或 reach")
        cost, n = np.zeros(allowed.shape, np.float32), 0
        for j in range(-r, r + 1):
            for k in range(-r, r + 1):
                if 0 <= y + j < h and 0 <= x + k < w and known[y + j, x + k]:
                    d = img[cy[0] + j:cy[-1] + j + 1:step, cx[0] + k:cx[-1] + k + 1:step] - img[y + j, x + k]
                    cost += (d * d).sum(2)
                    n += 1
        cost = cost / n + ((cy[:, None] - y) ** 2 + (cx[None] - x) ** 2) * 1e-3
        cost[~allowed] = np.inf
        b = np.unravel_index(int(np.argmin(cost)), cost.shape)
        dy, dx = int(cy[b[0]]) - y, int(cx[b[1]]) - x
        ty, tx = np.meshgrid(np.arange(max(0, y - r), min(h, y + r + 1)), np.arange(max(0, x - r), min(w, x + r + 1)), indexing="ij")
        need = (todo & ~known)[ty, tx]
        ty, tx = ty[need], tx[need]
        img[ty, tx] = img[ty + dy, tx + dx]
        gray[ty, tx] = img[ty, tx].mean(1)
        off[ty, tx] = dx, dy
        known[ty, tx] = True
        conf[ty, tx] = weight[best]
        left -= len(ty)


def solve(pixels, spec):
    h, w = pixels.shape[:2]
    size = (w, h)
    hole = hole_of(pixels, spec)
    img = pixels[..., :3].astype(np.float32)
    known = ~hole
    conf = known.astype(np.float32)
    off = np.zeros((h, w, 2), np.int32)
    kind = np.zeros((h, w), np.uint8)
    for item in spec.get("ground", []) + [{}]:
        zone = hole & ~known & (area(size, shapes_of(item["in"])) if "in" in item else True)
        if not zone.any():
            continue
        copy = 2 if item.get("seam") else 1
        clean = ~hole & ~area(size, shapes_of(item.get("not", [])))
        if "from" in item:
            clean &= area(size, shapes_of(item["from"]))
        if item.get("smooth"):
            kind[zone] = 3
            # 只为后面的纹理匹配提供一个大致颜色，运行时会重新算。
            mean = img[known & grow(zone, 3)].mean(0)
            img[zone], known[zone], conf[zone] = mean, True, .1
            continue
        if "shift" in item:
            moves = item["shift"]
            for dx, dy in moves if isinstance(moves[0], list) else [moves]:
                ys, xs = np.where(zone & ~known)
                ok = (ys + dy >= 0) & (ys + dy < h) & (xs + dx >= 0) & (xs + dx < w)
                ys, xs = ys[ok], xs[ok]
                ok = clean[ys + dy, xs + dx]
                ys, xs = ys[ok], xs[ok]
                img[ys, xs] = pixels[ys + dy, xs + dx, :3]
                off[ys, xs] = dx, dy
                known[ys, xs], conf[ys, xs], kind[ys, xs] = True, .7, copy
            continue
        block = item.get("size", 9)
        good = clean.copy()
        for _ in range(block // 2):
            for axis in (0, 1):
                g = np.pad(good, 1)
                good = good & (g[2:, 1:-1] & g[:-2, 1:-1] if axis == 0 else g[1:-1, 2:] & g[1:-1, :-2])
        texture(img, known, conf, off, zone, good, item.get("step", 4), item.get("reach", 120), block)
        kind[zone] = copy
    return off, kind


def encode(off, kind):
    ys, xs = np.where(kind > 0)
    x, y, r, b = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
    off, kind = off[y:b, x:r], kind[y:b, x:r]
    bits = np.where((kind == 1) | (kind == 2), (off[..., 0] + 2048) | (off[..., 1] + 2048) << 12, 0)
    data = np.stack([bits & 255, bits >> 8 & 255, bits >> 16 & 255, kind], 2).astype(np.uint8)
    return {"box": [x, y, r - x, b - y], "map": base64.b64encode(zlib.compress(data.tobytes(), 9)).decode()}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sources", type=Path, help="本机原图清单，每行：贴图名<TAB>PNG 路径")
    parser.add_argument("names", nargs="*", help="只算这几张，默认全部")
    parser.add_argument("--grounds", type=Path, default=BASE / "grounds.json")
    parser.add_argument("--out", type=Path, default=BASE / "patches.json")
    parser.add_argument("--root", type=Path, default=Path("."), help="清单里相对路径的起点")
    args = parser.parse_args()
    grounds = json.loads(args.grounds.read_text(encoding="utf-8"))
    sources = dict(line.split("\t") for line in args.sources.read_text(encoding="utf-8").splitlines() if line)
    patches = json.loads(args.out.read_text(encoding="utf-8")) if args.out.is_file() else {}
    for name in args.names or list(grounds):
        with Image.open(args.root / sources[name]) as image:
            pixels = np.array(image.convert("RGBA"))
        off, kind = solve(pixels, grounds[name])
        patches[name] = encode(off, kind)
        print(name, "擦", int((kind > 0).sum()), "像素")
    text = ",\n".join(json.dumps(n) + ": " + json.dumps(patches[n]) for n in sorted(patches) if n in grounds)
    args.out.write_text("{\n" + text + "\n}\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
