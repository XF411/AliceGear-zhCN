"""status：按类别统计翻译进度。同一原文只算一次，归在最靠前的类别。"""
from collections import defaultdict

from .category import CATEGORIES
from .store import load_texts, load_translations


def main(args):
    texts, text_cat = load_texts()
    done = load_translations()
    count = defaultdict(lambda: [0, 0, 0, 0])
    for h, ja in texts.items():
        for key in (text_cat[h], "total") if text_cat[h][0] != "-" else ():
            c = count[key]
            c[0] += 1
            c[1] += len(ja)
            if h in done:
                c[2] += 1
                c[3] += len(ja)
    print(f"{'类别':<10}{'已译':>9}{'总数':>9}{'按字数':>9}")
    for key in [*CATEGORIES, "total"]:
        if key in count:
            n, chars, d, dc = count[key]
            print(f"{key:<12}{d:>9}{n:>11}{dc / chars:>11.1%}  {CATEGORIES.get(key, '合计')}")
    stale = sum(h not in texts for h in done)
    if stale:
        print(f"另有 {stale} 条译文对应的原文已经不在游戏里（见 diff）")
