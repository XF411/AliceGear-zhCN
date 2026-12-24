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
NO_BREAK_BEFORE = NO_LINE_START + "…—～·・ー"      # 自动断行时更严一点；译者自己这样开头是允许的
NO_LINE_END = "（［｛〈《「『【〔([{"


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


def wrap(s, max_width=18, max_lines=3):
    """给剧情译文断行：本来就合格的不动，否则去掉换行按宽度重排，标点不落行首。"""
    ls = s.split("\n")
    if len(ls) <= max_lines and all(width(x) <= max_width for x in ls) and not any(x[:1] in NO_LINE_START for x in ls[1:] if x):
        return s
    flat = re.sub(r"(?<=[\x21-\x7e])\n(?=[\x21-\x7e])", " ", s).replace("\n", "")
    units = re.findall(r"<var>.*?</var>|<[^<>]*>|" + PLACEHOLDER + r"|\\.|[\x21-\x7e]+|.", flat, re.S)
    total, limit = width(flat), max_width - 0.5
    # 行数定了以后尽量均匀，避免最后一行只剩一两个字
    count = max(1, min(max_lines, -int(-total // limit)))
    limit = max(min(limit, total / count + 2), total / max_lines)
    out, cur = [], ""
    for i, u in enumerate(units):
        nxt = units[i + 1] if i + 1 < len(units) else ""
        if cur and width(cur + u) > limit and u[0] not in NO_BREAK_BEFORE and cur[-1] not in NO_LINE_END and not u.startswith("</"):
            out.append(cur)
            cur = ""
        cur += u
        # 离行尾不远又正好是句读，就在这里断开
        if u in "，。！？；…" and nxt and nxt[0] not in NO_BREAK_BEFORE and width(cur) >= limit * 0.7:
            out.append(cur)
            cur = ""
    return "\n".join(out + [cur] if cur else out)
