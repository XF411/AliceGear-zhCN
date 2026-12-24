"""译文和提取结果的读写。都是带表头的 TSV，UTF-8、LF。"""
import os
import re
from pathlib import Path

from .text import esc, unesc

ROOT = Path(os.environ.get("AGZH_ROOT") or Path(__file__).resolve().parents[2])      # 测试时指到临时目录
TRANS = ROOT / "translations"
EXTRACTED = ROOT / "extracted"
SPECIAL = {"overrides.tsv", "denylist.tsv", "glossary.tsv", "characters.tsv", "segments.tsv", "prefab.tsv"}
FIELDS = ["h", "sig", "zh", "ctx"]


def read_tsv(path):
    if not Path(path).exists():
        return
    with open(path, encoding="utf-8", newline="\n") as f:
        head = f.readline().rstrip("\n").split("\t")
        for n, line in enumerate(f, 2):
            cells = line.rstrip("\n").split("\t")
            if len(cells) != len(head):
                raise ValueError(f"{path}:{n} 应有 {len(head)} 列，实际 {len(cells)} 列")
            yield dict(zip(head, map(unesc, cells)))


def write_tsv(path, fields, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(fields) + "\n")
        for r in rows:
            f.write("\t".join(esc(r.get(k) or "") for k in fields) + "\n")
    tmp.replace(path)


def load_translations(root=TRANS):
    """{h: 行}。行里多一个 file 字段；同一个 h 出现两次直接报错。"""
    out = {}
    for p in sorted(Path(root).rglob("*.tsv")):
        if p.name in SPECIAL and p.parent == Path(root):       # ui/prefab.tsv 是译文，和根目录的 prefab.tsv 同名
            continue
        for r in read_tsv(p):
            if r["h"] in out:
                raise ValueError(f"{r['h']} 重复：{out[r['h']]['file']} 和 {p}")
            r["file"] = p
            out[r["h"]] = r
    return out


def natural(s):
    return [int(x) if x.isdecimal() else x for x in re.split(r"(\d+)", s)]


def file_for(ctx, cat):
    """译文放哪个文件：主数据按表，剧情按章或按角色，其余按类别。"""
    kind, _, rest = ctx.partition(":")
    if kind in "plc":
        return {"p": "ui/prefab.tsv", "l": "ui/code.tsv", "c": "ui/const.tsv"}[kind]
    if kind == "m":
        table = rest.split(":")[0]
        name = table.removeprefix("voice_gallery_actress_message_")
        return f"master/{table}.tsv" if name == table else f"voice/{name}.tsv"
    m = re.match(r"(story_\d{6}|event_(?:re)?\d{5}|[a-z]+_\d{3})", rest)
    return f"scenario/{cat}/{m.group(1) if m else 'misc'}.tsv"


def save_translations(rows):
    """把新译文并进各文件。rows 是 {h, sig, zh, ctx, cat} 的列表，同一个 h 以新的为准。"""
    old = load_translations()
    dirty = {}
    for r in rows:
        path = old[r["h"]]["file"] if r["h"] in old else TRANS / file_for(r["ctx"], r["cat"])
        dirty.setdefault(path, {})[r["h"]] = r
    for r in old.values():
        if r["file"] in dirty:
            dirty[r["file"]].setdefault(r["h"], r)
    for path, items in dirty.items():
        write_tsv(path, FIELDS, sorted(items.values(), key=lambda r: (natural(r["ctx"]), r["h"])))


def load_glossary():
    return {r["ja"]: r["zh"] for r in read_tsv(TRANS / "glossary.tsv") if r["zh"]}


def load_texts():
    """返回 ({h: 原文}, {h: 类别})。"""
    texts, cats = {}, {}
    for r in read_tsv(EXTRACTED / "texts.tsv"):
        texts[r["h"]], cats[r["h"]] = r["ja"], r["cat"]
    if not texts:
        raise SystemExit("没有提取结果，先运行 extract")
    return texts, cats


def load_uses():
    """每个出现位置，保持提取时的顺序。"""
    return list(read_tsv(EXTRACTED / "uses.tsv"))
