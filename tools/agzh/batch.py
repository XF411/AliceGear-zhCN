"""batch：把待翻内容切成批次给译者，译好后合并回 translations/。

make   写出 /extracted/batches/<批次>.json。译者把结果存成同目录的 <批次>.out.json：{"编号": "译文", …}
merge  检查并合并全部 *.out.json。不合格的条目自动放进新批次 <批次>r，附上原因。
status 列出还没交回的批次。
"""
import json
import re
from collections import Counter, defaultdict

from . import diff, lint
from .category import CATEGORIES, ORDER, SCENARIO
from .memory import Memory, blocks, continues, template
from .store import EXTRACTED, load_glossary, load_texts, load_translations, load_uses, read_tsv, save_translations
from .text import JP, esc, scenario_body, sig, strip_ruby, width, wrap

DIR = EXTRACTED / "batches"
DONE = DIR / "merged"
KEEP = "占位符 {0}、尖括号标签、\\@、‰ ¤ § ℡ ¶ ∂ 等符号和换行位置之外的格式一个不少地照抄；数字写法不变（不要改成汉字数字）"
RULES = {
    "scenario": [
        "items 每条是 [编号, 说话人或用途, 日文]。编号为 0 的是上下文，不用翻；有第 4 个元素的，是已有译文或原文改动前的旧译文，供参考",
        "只翻编号大于 0 的，输出 JSON 对象 {\"编号\": \"译文\"}，一条不漏",
        "口语自然，符合说话人性格；同一脚本里称呼前后一致；译名按 glossary",
        "不用管换行，合并时会自动断行；想强调停顿时才自己写换行（每行不超过 18 字，最多 3 行）。原文中间有 \\@ 的除外：照原文的位置断行，\\@ 留在行尾",
        KEEP, "“选项”是玩家点的按钮，尽量短；2-1 这类标记表示第 2 组选项里选了第 1 项后的对话",
    ],
    "master": [
        "items 每条是 [编号, 类型, 日文]。编号为 0 的是上下文，不用翻；第 4 个元素是已有译文，供参考",
        "只翻编号大于 0 的，输出 JSON 对象 {\"编号\": \"译文\"}，一条不漏",
        "类型末尾带 + 的是接着上一条没说完的那句话，两条的译文连起来要通顺",
        "行数和原文相同或更少，每行不宽于原文最宽的一行；标点不要放在行首；译名按 glossary",
        "类型 RUBY 是名字的注音，写成罗马字，如 Yamada Hanako", KEEP, "[['回数','∞']] 这种写法只翻单引号里的字，结构和单引号不动",
    ],
}
KIND = {"dialogue": "", "choice": "选项", "choice_title": "选项标题", "chat": "聊天", "title": "地名标题", "telop": "字幕",
        "tutorial": "操作提示", "variable": "填进句子的词", "minigame": "小游戏", "": "用途不明"}


def group_key(key):
    """同一件东西的名称、说明、短说明归到一起；问答题按题号。"""
    m = re.match(r"(?:.*?_MSG_(?:GEXCH_)?[A-Z]+|Q|A|W\d)_(.*\d.*)$", key)
    return m.group(1) if m else key


def outstanding():
    """还没合并的批次：{批次名: 对照表}"""
    return {p.name[:-9]: json.loads(p.read_text(encoding="utf-8")) for p in sorted(DIR.glob("*.map.json"))}


def expand(glossary):
    """人名补上不带空格的写法，以及单独的姓和名。"""
    out = dict(glossary)
    for ja, zh in glossary.items():
        a, b = ja.split(" "), zh.split(" ")
        if len(a) == len(b) == 2:
            out.setdefault("".join(a), "".join(b))
            for x, y in zip(a, b):
                if len(x) > 1 and not re.fullmatch(r"[\u3041-\u309f]+", x):       # 平假名的名字太容易误中
                    out.setdefault(x, y)
    return {ja: zh for ja, zh in out.items() if ja != zh}


def terms_in(text, glossary):
    """这段文字里出现的术语，长的优先。片假名词要整词匹配，“リン”不能从“プリンス”里挑出来。"""
    out, kata = {}, r"[\u30a1-\u30fa\u30fc]"
    for ja in sorted(glossary, key=len, reverse=True):
        if ja in text and (not re.fullmatch(kata + "+", ja) or re.search(f"(?<!{kata}){ja}(?!{kata})", text)):
            out[ja] = glossary[ja]
            text = text.replace(ja, "\0")
    return out


def write_batch(name, cat, items, index, glossary):
    """每条一行，省字数也方便看。index 是 编号 → 合并时要用的信息，不给译者。"""
    terms = terms_in("\n".join(str(x) for it in items for x in it[1:3]), glossary)
    head = {"id": name, "cat": CATEGORIES[cat], "rules": RULES["scenario" if cat in SCENARIO else "master"], "glossary": terms}
    dump = lambda v: json.dumps(v, ensure_ascii=False)
    body = ",\n".join(dump(it) for it in items)
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / f"{name}.json").write_text(dump(head)[:-1] + ', "items": [\n' + body + "\n]}\n", encoding="utf-8", newline="\n")
    (DIR / f"{name}.map.json").write_text(dump({"cat": cat, "items": index}), encoding="utf-8", newline="\n")


class Writer:
    def __init__(self, chars, limit, glossary):
        self.chars, self.limit, self.glossary = chars, limit, glossary
        used = [p.name.split(".")[0] for d in (DIR, DONE) for p in d.glob("*.map.json")]
        self.next = Counter()
        for n in used:
            cat, _, i = n.rstrip("r").rpartition("-")
            self.next[cat] = max(self.next[cat], int(i))
        self.count, self.size, self.items, self.index, self.cat = 0, 0, [], {}, None

    @property
    def full(self):
        return bool(self.limit) and self.count >= self.limit

    def add(self, cat, hint, ja, ref=None, zh=None):
        """ref 是合并信息；没有 ref 的只当上下文。"""
        self.cat = cat
        if ref is None:
            self.items.append([0, hint, ja] + ([zh] if zh else []))
            return
        i = len(self.index) + 1
        self.items.append([i, hint, ja] + ([zh] if zh else []))
        self.index[i] = ref
        self.size += len(ja)

    def flush(self, force=True):
        if self.index and (force or self.size >= self.chars):
            self.next[self.cat] += 1
            write_batch(f"{self.cat}-{self.next[self.cat]:04d}", self.cat, self.items, self.index, self.glossary)
            self.count += 1
        elif self.index:
            return False
        self.size, self.items, self.index = 0, [], {}
        return True


def make_master(cats, writer, texts, text_cat, uses, memory, translations):
    pending = {h for h, c in text_cat.items() if c in cats and h not in translations}
    # 切块要看全部主数据，不能只看这次的类别，否则别的类别里共用的行会漏掉
    cut = blocks(texts[h] for h, c in text_cat.items() if c not in SCENARIO and c[0] != "-")
    taken = {template(r["ja"])[0] for m in outstanding().values() for r in m["items"].values() if "ja" in r}
    for cat in cats:
        groups, seen = defaultdict(list), set()
        for u in uses:
            if text_cat[u["h"]] == cat and u["h"] in pending and u["h"] not in seen:
                seen.add(u["h"])
                groups[u["ctx"].split(":")[1], group_key(u["kind"])].append(u)
        for items in groups.values():
            for u in items:
                kind = re.match(r"(?:.*?_MSG_)?([A-Z]+\d?)_", u["kind"])
                hint = kind.group(1) if kind and group_key(u["kind"]) != u["kind"] else u["kind"] or CATEGORIES[cat]
                lines, parts = texts[u["h"]].split("\n"), []
                for a, b, zh in memory.cover(lines):
                    parts += [("\n".join(lines[a:b]), zh)] if zh is not None else [(x, None) for x in cut(lines[a:b])]
                previous, previous_zh, shown = "", None, True
                for block, zh in parts:
                    key = template(block)[0]
                    fresh = zh is None and JP.search(block) and key not in taken
                    if fresh:
                        taken.add(key)
                        more = continues(previous.split("\n")[-1], block.split("\n")[0])
                        if more and not shown:
                            writer.add(cat, hint, strip_ruby(previous), zh=previous_zh)
                        writer.add(cat, hint + "+" * more, strip_ruby(block), {"ja": block})
                    previous, previous_zh, shown = block, zh, fresh
            writer.flush(force=False)
            if writer.full:
                return
        writer.flush()


def make_scenario(cats, writer, texts, text_cat, uses, translations):
    # 原文改动过的，把旧译文给译者参考
    old = {r["h"]: r["old_zh"] for r in diff.compare(texts, text_cat, uses, translations, read_tsv(EXTRACTED / "old/uses.tsv"))}
    same = defaultdict(list)      # 正文相同、只有缩进或控制符不同的，译一次
    for h, c in text_cat.items():
        if c in SCENARIO:
            same[scenario_body(texts[h])[1]].append(h)
    taken = {h for m in outstanding().values() for r in m["items"].values() for h in r.get("hs", ())}
    scripts = defaultdict(list)
    seen = set()
    for u in uses:
        if u["ctx"].startswith("s:") and u["cat"][0] != "-":
            scripts[u["ctx"].split(":")[1]].append(u)
        elif u["ctx"].startswith("c:") and u["cat"][0] != "-" and u["h"] not in seen:     # 常量没有前后文，集中到一起
            seen.add(u["h"])
            scripts[f"各脚本里的地名等（{CATEGORIES[u['cat']]}）"].append(u)
    order = sorted(scripts, key=lambda s: ORDER[scripts[s][0]["cat"]])
    for name in order:
        cat = scripts[name][0]["cat"]
        if cat not in cats:
            continue
        rows = []
        for u in scripts[name]:
            body = scenario_body(texts[u["h"]])[1]
            todo = [h for h in same.get(body, [u["h"]]) if h not in translations]
            fresh = u["h"] in todo and u["h"] not in taken and text_cat[u["h"]] in SCENARIO
            if fresh:
                taken.update(todo)
            who = u["who"] or ("旁白" if u["kind"] == "dialogue" else "")
            hint = " ".join(x for x in (KIND[u["kind"]], who, u["branch"]) if x)
            zh = translations[u["h"]]["zh"] if u["h"] in translations else old.get(u["h"])
            rows.append((hint, body, {"hs": todo} if fresh else None, zh and scenario_body(zh)[1]))
        wanted = [i for i, r in enumerate(rows) if r[2]]
        if not wanted:
            continue
        near = {j for i in wanted for j in range(i - 3, i + 2)}
        writer.flush(force=cat != writer.cat)
        writer.add(cat, "脚本", name)
        for i, (hint, body, ref, zh) in enumerate(rows):
            if i in near:
                writer.add(cat, hint, body, ref, zh)
            if writer.size >= writer.chars and any(j > i for j in wanted):
                writer.flush()
                if writer.full:
                    return
                writer.add(cat, "脚本", name + "（接上一批）")
                for r in rows[max(0, i - 5):i + 1]:
                    writer.add(cat, r[0], r[1], None, r[3])
        writer.flush(force=False)
        if writer.full:
            return
    writer.flush()


def make(args):
    texts, text_cat = load_texts()
    uses, translations = load_uses(), load_translations()
    cats = args.cat or [c for c in CATEGORIES if c[0] != "-"]
    bad = [c for c in cats if c not in CATEGORIES or c[0] == "-"]
    if bad:
        raise SystemExit("没有这个类别：" + " ".join(bad) + "\n可用：" + " ".join(c for c in CATEGORIES if c[0] != "-"))
    writer = Writer(args.chars, args.limit, expand(load_glossary()))
    plain = [c for c in cats if c not in SCENARIO]
    if plain:
        make_master(plain, writer, texts, text_cat, uses, Memory(translations), translations)
    if not writer.full and (story := [c for c in cats if c in SCENARIO]):
        writer.flush()
        make_scenario(story, writer, texts, text_cat, uses, translations)
    print(f"写出 {writer.count} 个批次到 {DIR}")


def tidy(zh):
    """译者常见的小毛病顺手改掉。"""
    zh = zh.replace("\r", "").replace("\\n", "\n").replace("...", "…")
    return re.sub(r"[ \t]+\n", "\n", zh).rstrip()


def restore(raw, zh):
    """给剧情译文断行，再套回原文开头的缩进和结尾的控制符。"""
    head, body, tail = scenario_body(raw)
    ls, zh = body.split("\n"), zh.strip()
    if "\\@" not in body:       # 句子中间还有停顿的，换行由译者决定
        zh = wrap(zh, max(18, *map(width, ls)), max(3, len(ls)))
    return head + zh.replace("\n", "\\n") + tail


def merge(args):
    texts, text_cat = load_texts()
    first = {}
    for u in load_uses():
        if u["cat"] == text_cat[u["h"]]:
            first.setdefault(u["h"], u["ctx"])
    translations, glossary = load_translations(), expand(load_glossary())
    memory, maps = Memory(translations), outstanding()
    files = [DIR / f"{n}.out.json" for n in (args.name or maps)]
    new, rejected, warned, moved = {}, defaultdict(list), [], []

    def accept(h, zh):
        ctx, ja = first[h], texts[h]
        s = sig(ja, lint.is_scenario(ctx))
        errors, warnings = lint.check(zh, s, ctx, ja)
        warned.extend(f"{h}\t{ctx}\t{w}\t{esc(zh)}" for w in warnings)
        if not errors:
            new[h] = {"h": h, "sig": s, "zh": zh, "ctx": ctx, "cat": text_cat[h]}
        return errors

    for path in files:
        name = path.name[:-9]
        if name not in maps:
            raise SystemExit(f"没有批次 {name}")
        if not path.exists():
            continue
        try:
            out = json.loads(path.read_text(encoding="utf-8-sig"))
        except ValueError as e:
            print(f"{path.name} 不是合法的 JSON，跳过：{e}")
            continue
        cat, source = maps[name]["cat"], json.loads((DIR / f"{name}.json").read_text(encoding="utf-8"))
        shown = {str(it[0]): it for it in source["items"] if it[0]}
        for i, ref in maps[name]["items"].items():
            zh, errors = out.get(i), []
            if not isinstance(zh, str) or not zh.strip():
                errors, zh = ["没有译文"], ""
            elif "hs" in ref:
                zh = tidy(zh)
                for h in ref["hs"]:
                    errors = errors or accept(h, restore(texts[h], zh))
            else:
                zh = tidy(zh)
                errors, _ = lint.check(zh, sig(ref["ja"], False), "m:quiz_" if cat == "quiz" else "m:", ref["ja"])
                if not errors:
                    memory.add(ref["ja"], zh)
            if errors:
                rejected[name].append((cat, shown[i][1], shown[i][2], ref, zh, "；".join(errors)))
        moved.append(name)

    # 新译的块可能凑齐了别的条目，所以把全部没译的主数据都拼一遍
    failed = 0
    for h, c in text_cat.items():
        if c[0] != "-" and h not in translations and h not in new and not lint.is_scenario(first[h]):
            zh = memory.compose(texts[h])
            if zh is not None and accept(h, zh):
                failed += 1
    save_translations(list(new.values()))
    memory.save(translations.keys() | new.keys())
    DONE.mkdir(parents=True, exist_ok=True)
    for name in moved:
        for p in DIR.glob(f"{name}.*"):
            p.replace(DONE / p.name)
        if rejected[name]:
            items = [[i, r[1], r[2], r[4], r[5]] for i, r in enumerate(rejected[name], 1)]
            write_batch(name + "r", rejected[name][0][0], items, {i: r[3] for i, r in enumerate(rejected[name], 1)}, glossary)
    if warned:
        with open(DIR / "warnings.tsv", "a", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(warned) + "\n")
    bad = sum(map(len, rejected.values()))
    print(f"合并 {len(moved)} 个批次，新增译文 {len(new)} 条，警告 {len(warned)} 条，退回 {bad} 条" + (f"，拼起来不合格 {failed} 条" if failed else ""))
    if bad:
        print("退回的在：" + " ".join(n + "r" for n in moved if rejected[n]) + "（第 4 个元素是旧译文，第 5 个是原因）")


def show(args):
    for name, m in outstanding().items():
        print(f"{name}\t{len(m['items'])} 条\t{'已交回，等合并' if (DIR / f'{name}.out.json').exists() else '未交回'}")


def main(args):
    {"make": make, "merge": merge, "status": show}[args.action](args)
