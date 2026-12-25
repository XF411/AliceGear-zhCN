"""lint：检查译文。不需要原文也能查（靠 sig），有原文时查得更细。"""
import re
from collections import Counter
from functools import cache
from pathlib import Path

from .store import EXTRACTED, ROOT, TRANS, load_glossary, load_translations, read_tsv
from .text import KANA, NO_LINE_START, PLACEHOLDER, TOKEN, lines_of, sig, split_sig, strip_ruby, xxh

HERE = Path(__file__).parent
CTX = r"m:\w+(\.\w+)?:[0-9a-f]{8}$|s:\w[\w-]*:\d+$|c:[\w-]+(:[0-9a-f]{16})?$|l:[\w.+]+::\w+(:[0-9a-f]{16})?$|p:.+"


def _chars(path):
    if not path.exists():
        return ""
    return "".join(x for x in path.read_text(encoding="utf-8").split("\n") if not x.startswith("# "))


@cache
def glyphs():
    """能显示的字：字形包的字符集，加上原字体已有的符号和假名。"""
    han = _chars(ROOT / "fonts/charset.txt")
    kana = "".join(map(chr, range(0x3041, 0x30FF)))
    return frozenset(han + _chars(HERE / "symbols.txt") + kana + "\n\t") if han else None


@cache
def variants():
    s = _chars(HERE / "variants.txt")
    return dict(zip(s[::2], s[1::2]))


@cache
def _allowed():
    """术语表里认可的译名可以带假名或旧字形，如品牌名。"""
    words = [zh for zh in load_glossary().values() if KANA.search(zh) or any(c in variants() for c in zh)]
    return re.compile("|".join(map(re.escape, sorted(words, key=len, reverse=True)))) if words else None


def is_scenario(ctx):
    """剧情文本表和剧情脚本里的常量，换行都写成两个字符 \\n。"""
    return ctx[:2] in ("s:", "c:")


def check(zh, src_sig, ctx, ja=None):
    """返回 (错误, 警告)。有错误的译文不收。ja 是原文，没有也能查。"""
    errors, warnings = [], []
    if not zh.strip():
        return ["译文是空的"], []
    scenario = is_scenario(ctx)
    want, w0, n0 = split_sig(src_sig)
    got, w, n = split_sig(sig(zh, scenario))
    if want != got:
        a, b = Counter(want.split(" ")), Counter(got.split(" "))
        errors.append("占位符或标签不一致：少了 %s，多了 %s" % (" ".join((a - b).elements()) or "无", " ".join((b - a).elements()) or "无"))
    for tag in ("color", "size", "b", "i", "blank"):
        if len(re.findall(rf"<{tag}\b[^>]*>", zh)) != zh.count(f"</{tag}>"):
            errors.append(f"<{tag}> 没有成对")
    if not scenario and re.search(r"[{}]", re.sub(PLACEHOLDER, "", zh)):
        errors.append("多了花括号，游戏按模板填数字时会出错")
    if "<ruby" in zh or "<rt>" in zh:
        errors.append("注音要去掉")
    if scenario and "\n" in zh:
        errors.append("剧情里的换行要写成两个字符 \\n")
    if not scenario and "\\n" in zh:
        errors.append("这里应该用真换行，不是两个字符 \\n")

    plain = TOKEN.sub("", strip_ruby(zh))
    if _allowed():
        plain = _allowed().sub("", plain)
    kana = KANA.findall(plain)
    if kana:
        (warnings if ctx.startswith("m:quiz_") else errors).append("还有假名：" + "".join(kana[:10]))
    old = {c: variants()[c] for c in plain if c in variants()}
    if old:
        errors.append("日文或繁体字形：" + " ".join(f"{a}→{b}" for a, b in old.items()))
    if glyphs():
        missing = sorted(set(zh) - glyphs() - set(ja or ""))      # 原文自己就有的外文字母不算
        if missing:
            (errors if ja else warnings).append("字体里没有：" + "".join(missing))

    ls = lines_of(zh, scenario)
    if any(x[:1] in NO_LINE_START for x in ls[1:] if x):
        warnings.append("标点落在行首")
    if scenario:
        if w > max(18, w0):
            errors.append(f"一行太长：{w:g} 字，上限 {max(18, w0):g}")
        if n > max(3, n0):
            errors.append(f"行数太多：{n} 行，上限 {max(3, n0)}")
    else:
        if w > max(w0 * 1.1, w0 + 1):
            warnings.append(f"比原文宽：{w:g} 字，原文最宽 {w0:g}")
        if n > n0:
            warnings.append(f"比原文行数多：{n} 行，原文 {n0} 行")
    return errors, warnings


def main(args):
    rows = load_translations()
    texts = {r["h"]: r["ja"] for r in read_tsv(EXTRACTED / "texts.tsv")}
    count = Counter()

    def report(level, where, what):
        count[level] += 1
        if level == "错误" or args.warnings:
            print(f"{level} {where} {what}")

    for h, r in rows.items():
        where = f"{r['file'].relative_to(TRANS).as_posix()} {h} {r['ctx']}"
        ja = texts.get(h)
        errors, warnings = check(r["zh"], r["sig"], r["ctx"], ja)
        if ja is not None and sig(ja, is_scenario(r["ctx"])) != r["sig"]:
            errors.append("sig 和原文对不上，重新合并一次")
        for e in errors:
            report("错误", where, e)
        for w in warnings:
            report("警告", where, w)
    for name in ("overrides.tsv", "denylist.tsv"):
        seen = set()
        for r in read_tsv(TRANS / name):
            if not re.match(CTX, r["ctx"]):
                report("错误", name, "ctx 写法不对：" + r["ctx"])
            if r["ctx"] in seen:
                report("错误", name, "ctx 重复：" + r["ctx"])
            seen.add(r["ctx"])
    names = {}
    for r in read_tsv(TRANS / "glossary.tsv"):      # 游戏里有的界面靠两个名字是否相同决定显示什么
        if r["kind"] == "角色" and names.setdefault(r["zh"], r["ja"]) != r["ja"]:
            report("错误", "glossary.tsv", f"{names[r['zh']]} 和 {r['ja']} 译成了同一个名字 {r['zh']}")
    for h, r in rows.items():
        if xxh(r["zh"]) == h and KANA.search(r["zh"]):
            if r["ctx"].startswith("m:quiz_"):      # 考读音、考日语词的题，选项只能保留假名
                report("警告", h, "译文就是日文原文，确认是考日语的题")
            else:
                report("错误", h, "译文就是日文原文")
    print(f"译文 {len(rows)} 条，错误 {count['错误']}，警告 {count['警告']}" + ("" if args.warnings else "（加 --warnings 看警告）"))
    raise SystemExit(1 if count["错误"] else 0)
