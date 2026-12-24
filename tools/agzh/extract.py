"""extract：从自己的游戏离线提取全部日文，写到 /extracted/（不进仓库）。

texts.tsv  h, ja, cat              去重后的原文；cat 是最靠前的类别
uses.tsv   ctx, h, cat, kind, who, branch   每个出现位置，保持原表、原脚本的顺序
version.txt  游戏资源版本，用来判断是不是同一版

另外把预制体文字的哈希和路径记到 translations/prefab.tsv（进仓库）：插件只在界面物体上替换这些。
"""
import re
import shutil
from collections import defaultdict

from . import master, scenario, ui
from .category import CATEGORIES, ORDER
from .gamefiles import Game
from .store import EXTRACTED, TRANS, read_tsv, write_tsv
from .text import xxh


def collect(game, all_prefabs=False):
    rows, known, speakers = master.extract(game)
    print(f"主数据 {len(rows)} 处", flush=True)
    rows += master.extract_resources(game)
    rows += ui.extract_prefabs(game, all_prefabs)
    rows += ui.extract_literals(game)
    n = len(rows)
    rows += scenario.extract(game, known | game.code_strings, speakers)
    print(f"剧情 {len(rows) - n} 处", flush=True)
    return rows


def unique(rows):
    """{h: (原文, 类别)}，顺便检查哈希有没有撞。"""
    out = {}
    for r in rows:
        r["h"] = xxh(r["ja"])
        old = out.setdefault(r["h"], (r["ja"], r["cat"]))
        if old[0] != r["ja"]:
            raise ValueError("哈希相撞：" + r["h"])
        if ORDER[r["cat"]] < ORDER[old[1]]:
            out[r["h"]] = r["ja"], r["cat"]
    return out


def remember_prefabs(rows):
    """只增不减：各人电脑上下载过的资源包不一样多。"""
    path = TRANS / "prefab.tsv"
    found = {r["h"]: r["ctx"] for r in reversed(rows) if r["ctx"].startswith("p:")}
    found.update((r["h"], r["ctx"]) for r in read_tsv(path))
    write_tsv(path, ["h", "ctx"], ({"h": h, "ctx": found[h]} for h in sorted(found)))


def table(texts):
    """各类别去重后的条数和字数。同一原文只算在最靠前的类别里。"""
    count = defaultdict(lambda: [0, 0])
    for ja, cat in texts.values():
        count[cat][0] += 1
        count[cat][1] += len(re.sub(r"\s|\\[n@!]|<rt>.*?</rt>|<[^<>]*>", "", ja))
    out = [f"{'类别':<14}{'条数':>9}{'字数':>11}"]
    for cat, label in CATEGORIES.items():
        if cat in count:
            out.append(f"{cat:<10}{count[cat][0]:>9}{count[cat][1]:>11}  {label}")
    todo = [v for c, v in count.items() if c[0] != "-"]
    return "\n".join(out + [f"{'需要翻译':<10}{sum(v[0] for v in todo):>5}{sum(v[1] for v in todo):>11}"])


def main(args):
    game = Game(args.game, args.cache)
    print("游戏目录：", game.dir, flush=True)
    version = "\n".join(f"{b}\t{game.version(b)}" for b in ("binaryTableV2Assets", "scriptAssets", *ui.BUNDLES)) + "\n"
    rows = collect(game, args.all_prefabs)
    texts = unique(rows)
    remember_prefabs(rows)
    out = EXTRACTED
    old_version = out / "version.txt"
    if old_version.exists() and old_version.read_text(encoding="utf-8") != version:
        keep = out / "old"      # 换了版本，留下旧的给 diff 用
        keep.mkdir(exist_ok=True)
        for name in ("texts.tsv", "uses.tsv", "version.txt"):
            shutil.copy2(out / name, keep / name)
        print("上一版提取结果已移到", keep)
    write_tsv(out / "texts.tsv", ["h", "ja", "cat"], ({"h": h, "ja": t, "cat": c} for h, (t, c) in texts.items()))
    write_tsv(out / "uses.tsv", ["ctx", "h", "cat", "kind", "who", "branch"], rows)
    old_version.write_text(version, encoding="utf-8", newline="\n")
    print(table(texts))
