"""diff：游戏更新后，拿新的提取结果和现有译文比。

新增：没有译文的原文。改动：同一位置的原文变了，旧译文可以参考。消失：译文还在、游戏里已经没有。
只按哈希比，不依赖位置，所以剧情序号整体移位不会误报。结果写到 /extracted/diff.tsv。
"""
from collections import Counter

from .category import CATEGORIES
from .store import EXTRACTED, load_texts, load_translations, load_uses, read_tsv, write_tsv


def compare(texts, text_cat, uses, translations, old_uses=()):
    """返回行列表。old_uses 是上一版的出现位置，有它才能认出重复原文里的改动。"""
    gone = {h for h in translations if h not in texts}
    # c、l、p 类一处可能有好几条，看不出谁改成了谁，只算新增和消失
    before = {ctx: h for ctx, h in [*((r["ctx"], h) for h, r in translations.items()), *((u["ctx"], u["h"]) for u in old_uses)]
              if ctx[0] in "ms"}
    first, replaced = {}, {}
    for u in uses:
        h = u["h"]
        if text_cat[h][0] != "-" and h not in translations:
            first.setdefault(h, u["ctx"])
            if before.get(u["ctx"]) in gone:
                replaced.setdefault(h, before[u["ctx"]])
    rows = []
    for h, ctx in first.items():
        old = replaced.get(h)
        rows.append({"status": "改动" if old else "新增", "cat": text_cat[h], "h": h, "ctx": ctx, "ja": texts[h],
                     "old_h": old, "old_zh": translations[old]["zh"] if old else ""})
    rows += [{"status": "消失", "cat": "", "h": h, "ctx": translations[h]["ctx"], "old_zh": translations[h]["zh"]} for h in gone]
    return rows


def main(args):
    texts, text_cat = load_texts()
    rows = compare(texts, text_cat, load_uses(), load_translations(), read_tsv(EXTRACTED / "old/uses.tsv"))
    write_tsv(EXTRACTED / "diff.tsv", ["status", "cat", "h", "ctx", "ja", "old_h", "old_zh"], rows)
    count = Counter((r["status"], r["cat"]) for r in rows)
    for status in ("新增", "改动", "消失"):
        parts = [f"{CATEGORIES.get(c, '')}{n}" for (s, c), n in count.items() if s == status]
        print(f"{status} {sum(n for (s, _), n in count.items() if s == status)}  " + "，".join(parts))
    print("明细：", EXTRACTED / "diff.tsv")
