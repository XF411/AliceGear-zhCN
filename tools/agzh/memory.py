"""主数据的翻译记忆：把整条拆成行块，译一次到处用，再拼回整条。

- 块：总是连在一起出现的几行合成一块；被不同条目共用的行单独成块。句子中间一般不拆，除非这一行的搭配很多。
- 模板：只有数字不同的块共用一份译文，数字写成 {#1} {#2}。
译好的块存在 translations/segments.tsv（h 是块的哈希，没有日文），游戏更新后新条目也能用上。
"""
import re
from collections import defaultdict

from .store import TRANS, read_tsv, write_tsv
from .text import JP, TOKEN, xxh

NUMBER = re.compile(TOKEN.pattern + r"|(?<![A-Za-z\d.])(\d+(?:\.\d+)?)(?![A-Za-z\d.])", re.S)
PATH = TRANS / "segments.tsv"
SENTENCE_END = re.compile(r"[。！？!?」』】…♪\])）］：:～〜♡☆★]\s*$|^[\W\d_]*$")
LINE_HEAD = re.compile(r"[【「『（(・■●◆※○▼\u3000 ]")
COMMON = 20         # 一行的上下文多于这个数，就算在句子中间也拆开


def template(s):
    """返回 (数字换成 {#n} 的文字, [数字…])。占位符、标签和型号里的数字不动。"""
    nums = []

    def repl(m):
        if m.group(1) is None:
            return m.group()
        nums.append(m.group(1))
        return "{#%d}" % len(nums)
    return NUMBER.sub(repl, s), nums


def zh_template(ja_nums, zh):
    """把译文里的数字换成对应编号。数字对不上、分不清谁是谁时返回 None，只按原样记忆。"""
    zh_t, nums = template(zh)
    if sorted(nums) != sorted(ja_nums):
        return None
    if nums == ja_nums:
        return zh_t
    if len(set(nums)) != len(nums):
        return None
    order = [ja_nums.index(n) + 1 for n in nums]
    return re.sub(r"\{#(\d+)\}", lambda m: "{#%d}" % order[int(m.group(1)) - 1], zh_t)


def fill(t, nums):
    return re.sub(r"\{#(\d+)\}", lambda m: nums[int(m.group(1)) - 1], t)


class Memory:
    def __init__(self, translations):
        self.segments = {r["h"]: r["zh"] for r in read_tsv(PATH)}
        self.whole = {h: r["zh"] for h, r in translations.items() if r["ctx"][:2] not in ("s:", "c:")}

    def get(self, block):
        """一块的译文；没有日文的块原样返回。"""
        if not JP.search(block):
            return block
        h = xxh(block)
        found = self.whole.get(h) or self.segments.get(h)
        if found is None:
            t, nums = template(block)
            found = self.segments.get(xxh(t)) if nums else None
            found = found and fill(found, nums)
        return found

    def add(self, block, zh):
        t, nums = template(block)
        tz = zh_template(nums, zh) if nums else None
        self.segments[xxh(block if tz is None else t)] = zh if tz is None else tz

    def cover(self, lines):
        """用最长的已知块盖住各行：[(起, 止, 译文或 None)]，None 是还没译的一段。"""
        out, i = [], 0
        while i < len(lines):
            for j in range(len(lines), i, -1):
                zh = self.get("\n".join(lines[i:j]))
                if zh is not None:
                    out.append((i, j, zh))
                    break
            else:
                j = i + 1
                if out and out[-1][2] is None:
                    out[-1] = (out[-1][0], j, None)
                else:
                    out.append((i, j, None))
            i = j
        return out

    def compose(self, ja):
        """能完整拼出译文就返回，否则 None。"""
        parts = self.cover(ja.split("\n"))
        return None if any(p[2] is None for p in parts) else "\n".join(p[2] for p in parts)

    def save(self, whole):
        """whole 里已有整条译文的块不用再存一份。"""
        write_tsv(PATH, ["h", "zh"], ({"h": h, "zh": self.segments[h]} for h in sorted(self.segments) if h not in whole))


def continues(a, b):
    """b 行是不是接着 a 行的同一句话。"""
    return bool(a and b) and not SENTENCE_END.search(a) and not LINE_HEAD.match(b)


def blocks(texts):
    """按全部条目的共用情况，返回把若干行切成块的函数。"""
    after, before = defaultdict(set), defaultdict(set)
    for ja in texts:
        lines = [None, *ja.split("\n"), None]
        for a, b in zip(lines, lines[1:]):
            after[a].add(b)
            before[b].add(a)

    def together(a, b):
        most = max(len(after[a]), len(before[b]))
        return bool(a and b) and (most == 1 or most < COMMON and continues(a, b))

    def cut(lines):
        out = [[lines[0]]]
        for a, b in zip(lines, lines[1:]):
            out[-1].append(b) if together(a, b) else out.append([b])
        return ["\n".join(x) for x in out]
    return cut
