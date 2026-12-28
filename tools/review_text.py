"""在本机核对提取结果和译表，以类别、位置、原文哈希列出审校线索。输出含原文，须在仓库外。"""
import argparse
import collections
import json
import re
import unicodedata
from pathlib import Path

from agzh.store import EXTRACTED, TRANS, load_translations, read_tsv, write_tsv
from agzh.text import KANA, TOKEN, marks, strip_ruby, xxh

NUM = re.compile(r"\d+(?:\.\d+)?%?")
UI = {"ui", "item", "quest", "guide", "master", "gear", "weapon", "skill", "accessory", "festa"}
REPEAT = re.compile(r"的的|了了|你你|个个|进行进行|能能够|可以可以|并并|名名|将会将|Actresss|自选选拔|使用使用|个的|在在|此此|中中|获得获得")
LITERAL = re.compile(r"小物件队长|要击|提供角色|活动的|取得了?活跃|志愿成为|的情况下|的样子|有购买正在|每回|当成工作|进行着|作为一名|对应了|来进行|被选出|可以进行|的进行|可使用的券|以下所示|对其进行|无误吗|进行确认|是可能的|我方侧|得意武装")
MONEY = re.compile("無料|有料|無償|有償|課金|購入|カラット|スカウト|提供割合")
ORDER = re.compile(r"</?(?:size|color|b|i|material|quad|FORCE_ENDLINE_OR_MARK)\b[^<>]*>|\\[@!t]")
SURFACE = re.compile(r"隊長|武器|射撃|強化|任務|完了|有効|交換|調査|協力|出撃|解析|受取|一覧|支給|注意|機能|選択|挑戦|発動|残|限定|戦闘|依頼|発生|制限|更新")


def flat(t):
    return re.sub(r"\s+|\\n|<[^>]*>", "", strip_ruby(t))


def issues(j, z, cat, context):
    a, b = flat(j), flat(z)
    if not z.strip():
        yield "空译文"
    if marks(j) != marks(z):
        yield "控制符数量"
    if ORDER.findall(strip_ruby(j)) != ORDER.findall(strip_ruby(z)):
        yield "控制符次序"
    if KANA.search(b):
        yield "含假名"
    if a == b and re.search("[一-龥]", a):
        yield "同形界面" if cat in UI and SURFACE.search(a) else "原译相同"
    if REPEAT.search(b):
        yield "重叠"
    if LITERAL.search(b):
        yield "用语"
    if a.count("★") != b.count("★"):
        yield "星号"
    if MONEY.search(a):
        if re.search("有償|課金|有料", a) and not re.search("付费|氪金|花钱|充值|收费|有偿|购买|付钱", b):
            yield "付费"
        if re.search("無料|無償", a) and not re.search("免费|无偿|免收|不收|不用钱|不花|零元|不消耗", b):
            yield "免费"
        if "星探" in b and cat in UI:
            yield "星探"
    if "アクトレス" in a and "Actress" not in b:
        yield "Actress"
    if "隊長" in a and re.search("队长[他她]|[他她]这[个位]队长", b):
        yield "队长性别"
    if len(a) > 13 and (len(b)*4 < len(a) or len(b) > len(a)*2):
        yield "长短"
    if len(a) >= 8 and re.search(r"([一-龥]{4,})\1", b):
        yield "复句重复"
    if not context.startswith("m:quiz_") and cat in UI and "、" in b and re.search("[。！？]、", b):
        yield "标点"
    if re.search("[0-9０-９]", a+b):
        def nums(s):
            return NUM.findall(unicodedata.normalize("NFKC", TOKEN.sub("", s)))
        x,y = nums(a),nums(b)
        if x != y:
            if sorted(x) == sorted(y):
                yield "数序"
            else:
                yield "交易数值" if MONEY.search(a) else "数值"


def main(output):
    out = Path(output).resolve()
    if out.is_relative_to(TRANS.parent):
        raise ValueError("报告含原文，请输出到仓库以外")
    out.mkdir(parents=True, exist_ok=True)
    tr = load_translations()
    overrides = {r["ctx"]:r["zh"] for r in read_tsv(TRANS/"overrides.tsv")}
    originals, seen = {}, set()
    counts, by_cat, refs, skip = (collections.Counter() for _ in range(4))
    issues_out = []

    def check(h, j, zh, cat, ctx, source):
        for code in issues(j, zh, cat, ctx):
            counts[code] += 1
            issues_out.append(dict(code=code, cat=cat, h=h, ja=j, zh=zh, ctx=ctx, source=source))

    for row in read_tsv(EXTRACTED/"texts.tsv"):
        h, j, cat = row["h"], row["ja"], row["cat"]
        if h in originals or xxh(j) != h:
            raise ValueError("原文索引冲突 " + h)
        originals[h] = j
        if h not in tr:
            skip[cat] += 1
            continue
        t = tr[h]
        by_cat[cat] += 1
        check(h, j, t["zh"], cat, t["ctx"], str(t["file"].relative_to(TRANS)))
    for row in read_tsv(EXTRACTED/"uses.tsv"):
        h, ctx = row["h"], row["ctx"]
        if h not in originals:
            raise ValueError("引用缺原文 " + h)
        refs[ctx.split(":")[0]] += 1
        if ctx in overrides:
            seen.add(ctx)
            check(h, originals[h], overrides[ctx], row["cat"], ctx, "overrides.tsv")
    stats = dict(originals=len(originals), translations=len(tr), unused_translation=len(tr.keys()-originals.keys()),
                 overrides=len(overrides), matched=len(seen), references=refs, categories=by_cat, excluded=skip,
                 flags=counts, flagged_rows=len({(r["h"],r["ctx"]) for r in issues_out}))
    write_tsv(out/"风险.tsv", ["code","cat","h","ja","zh","ctx","source"], issues_out)
    (out/"统计.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output")
    main(parser.parse_args().output)
