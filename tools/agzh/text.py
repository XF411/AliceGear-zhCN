"""文本的公共规则：哈希、特征、转义、宽度、断行。插件和工具必须用同一套哈希。"""
import json
import re
import unicodedata

import xxhash

KANA = re.compile(r"[\u3041-\u3096\u30a1-\u30fa\uff66-\uff9f]")
# “含日文”：假名、汉字、々〆，不算中点和长音符。和插件的 Japanese.Any 必须一致
JP = re.compile(r"[\u3041-\u3096\u30a1-\u30fa\u3005\u3006\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff66-\uff9f]")

PLACEHOLDER = r"\{\d+(?:,-?\d+)?(?::[^{}]*)?\}"
RUBY = re.compile(r"\s*<rt>.*?</rt>\s*|</?(?:ruby|rb)>", re.S)
# 译文里必须原样保留、个数相同的东西
TOKEN = re.compile(
    PLACEHOLDER + r"|<var>.*?</var>|</?(?:color|size|b|i|material|quad|FORCE_ENDLINE_OR_MARK)\b[^<>]*>|\\@|\\!|\\t|[‰¤§℡¶∂]", re.S)
NO_LINE_START = "，。、；：！？）］｝〉》」』】〕,.!?;:)]}％%"
NO_BREAK_BEFORE = NO_LINE_START + "…—～·・ー☆♪♥"      # 自动断行时更严一点；译者自己这样开头是允许的
NO_LINE_END = "（［｛〈《「『【〔([{"
PARTICLES = set("的了吗呢吧啊呀哦啦嘛么着过地得们")          # 单独成词时尽量不落行首
WORD_COST = 30                                     # 把词拆开的代价


def xxh(s):
    """64 位哈希，16 位小写十六进制。原文一个字符都不改，直接取 UTF-8 字节。"""
    return xxhash.xxh64_hexdigest(s.encode("utf-8"))


def esc(s):
    return s.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r")


def unesc(s):
    return s if "\\" not in s else re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t", "r": "\r"}.get(m.group(1), m.group(1)), s)


def strip_ruby(s):
    """去掉注音，只留正文。"""
    return RUBY.sub("", s)


def width(line):
    """显示宽度，单位是全角字；半角算 0.5。标签和控制符不占位。"""
    line = re.sub(r"<var>.*?</var>", "口口口", TOKEN.sub(lambda m: m.group() if m.group()[0] in "{<‰¤§℡¶∂" else "", line))
    line = re.sub(PLACEHOLDER, "00", re.sub(r"<[^<>]*>", "", line))
    return sum(1 if unicodedata.east_asian_width(c) in "WFA" else 0.5 for c in line)


def lines_of(s, scenario):
    """按显示时的换行切开。剧情里的换行是两个字符 \\n，主数据里是真换行。"""
    s = strip_ruby(s)
    if scenario:
        s = re.sub(r"  +", "", s.replace("\\!", "\\n").replace("\\@", "")).strip()
        return re.sub(r"^(\\n)+|(\\n)+$", "", s).split("\\n")
    return s.split("\n")


def json_shape(s):
    """技能参数是单引号的类 JSON 数组；返回各层长度，不是这种格式时返回 None。"""
    if not s.startswith("[["):
        return None
    try:
        rows = json.loads(s.replace("'", '"'))
        return "J" + ",".join(str(len(r)) for r in rows)
    except (ValueError, TypeError):
        return "J?"


def marks(s):
    """必须照抄的符号，加上类 JSON 参数的结构。"""
    shape = json_shape(s)
    return " ".join(sorted(m.group() for m in TOKEN.finditer(strip_ruby(s))) + ([shape] if shape else []))


def sig(s, scenario):
    """原文特征：保留符号 + 类 JSON 结构 + 最宽一行x行数。没有原文时靠它检查译文。"""
    ls = lines_of(s, scenario)
    return ("%s %gx%d" % (marks(s), max(map(width, ls)), len(ls))).lstrip(" ")


def scenario_body(raw):
    """剧情原文拆成 (开头缩进, 正文, 结尾控制符)。正文去掉注音和缩进、换行变成真换行，只给译者看正文。"""
    head, body, tail = re.fullmatch(r"((?:[ \t\u3000]|\\n)*)(.*?)((?:[ \t\u3000]|\\[n@!])*)", raw, re.S).groups()
    body = strip_ruby(body).replace("  ", "")
    return head, re.sub(r" *\\n *", "\n", body), tail


def split_sig(v):
    """拆成 (保留符号和结构, 最宽, 行数)。"""
    head, _, size = v.rpartition(" ")
    w, _, n = size.partition("x")
    return head, float(w), int(n)


_words = None


def words(s):
    """分词，断行时不拆开。角色名和术语表里的译名整体算一个词。"""
    global _words
    if _words is None:
        import csv
        import logging
        from pathlib import Path
        import jieba
        jieba.setLogLevel(logging.WARNING)
        _words = jieba.Tokenizer()
        root = Path(__file__).resolve().parents[2] / "translations"
        for name in ("glossary.tsv", "characters.tsv"):
            with open(root / name, encoding="utf-8", newline="") as f:
                for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
                    for part in re.split(r"[\s·・]+", r["zh"] or ""):
                        if 2 <= len(part) <= 8 and re.fullmatch(r"[\u4e00-\u9fff]+", part):
                            _words.add_word(part, 20000)
    return _words.lcut(s, HMM=False)


def _units(flat):
    """[(文字, 在它前面断行的代价)]，代价 None 表示不能断。"""
    out = []
    for u in re.findall(r"<var>.*?</var>|<[^<>]*>|" + PLACEHOLDER + r"|\\.|[\x21-\x7e]+|[\u4e00-\u9fff]+|.", flat, re.S):
        if not re.fullmatch(r"[\u4e00-\u9fff]+", u):
            out.append((u, 3))
            continue
        for w in words(u):
            out += [(c, WORD_COST if i else 7 if w in PARTICLES else 3) for i, c in enumerate(w)]
    for i, (u, cost) in enumerate(out):
        before = out[i - 1][0] if i else ""
        if not before or u[0] in NO_BREAK_BEFORE or before[-1] in NO_LINE_END or u.startswith("</"):
            cost = None
        elif before in "，。！？；…～" or before in "」』》】）" and i > 1 and out[i - 2][0] in "，。！？；…～":
            cost = 0
        elif before == "、":
            cost = 1
        out[i] = u, cost
    return out


def wrap(s, max_width=18, max_lines=3):
    """给剧情译文断行：断法本来就好的不动，否则去掉换行重排。不拆词，优先断在标点后，各行尽量均匀，标点不落行首。"""
    ls = s.split("\n")
    flat = re.sub(r"(?<=[\x21-\x7e])\n(?=[\x21-\x7e])", " ", s).replace("\n", "")
    units = _units(flat)
    if len(ls) <= max_lines and all(width(x) <= max_width for x in ls) and not any(x[:1] in NO_LINE_START for x in ls[1:] if x):
        cuts, at = set(), 0
        for x in ls[:-1]:
            at += len(x)
            cuts.add(at)
        at = 0
        for u, cost in units:       # 断在词中间的才要重排
            if at in cuts and cost == WORD_COST:
                break
            at += len(u)
        else:
            return s
    total = width(flat)
    if total <= max_width - 0.5:
        return flat
    best = None
    for count in range(-int(-total // max_width), max_lines + 1):
        plan = _fit(units, count, max_width, total / count)
        if plan and (best is None or plan[0] + count * 2 < best[0]):
            best = plan[0] + count * 2, plan[1]
    if best:
        return "\n".join(best[1])
    # 太长，排不进规定的行数：按宽度硬断，交给检查去报
    out, cur = [], ""
    for u, cost in units:
        if cur and cost is not None and width(cur + u) > max_width - 0.5:
            out.append(cur)
            cur = ""
        cur += u
    return "\n".join(out + [cur])


def _fit(units, count, max_width, target):
    """正好断成 count 行时代价最小的断法：(代价, 各行)。排不下返回 None。"""
    n = len(units)
    sizes = [0]
    for u, _ in units:
        sizes.append(sizes[-1] + width(u))
    best = {0: (0, [])}
    for line in range(count):
        step = {}
        for start, (cost, cuts) in best.items():
            for end in range(start + 1, n + 1):
                w = sizes[end] - sizes[start]
                if w > max_width:
                    break
                if (end == n) != (line == count - 1) or end < n and units[end][1] is None:
                    continue
                c = cost + (units[end][1] if end < n else 0) + ((w - target) / max(target, 1)) ** 2 * 12 + (8 if w <= 2 else 0)
                if end not in step or c < step[end][0]:
                    step[end] = c, cuts + [end]
        best = step
    if n not in best:
        return None
    cost, cuts = best[n]
    text = [u for u, _ in units]
    return cost, ["".join(text[a:b]) for a, b in zip([0] + cuts, cuts)]
