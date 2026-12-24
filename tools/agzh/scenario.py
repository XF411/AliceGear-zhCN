"""剧情：每个脚本一份字节码和一张文本表，都在 scriptAssets 里。"""
import json
import os
import pickle
import tempfile
from multiprocessing import Pool

from . import kite
from .category import script as script_cat
from .gamefiles import decode_table
from .tables import crc32
from .text import JP

SUFFIX = "_stringtable_jp.json"
_lib = None


def load(game):
    """返回 (字节码 {脚本: bytes}, 文本 {脚本: {序号: 原文}})。"""
    raw, tables = {}, {}
    for name, data in game.text_assets("scriptAssets"):
        if name.endswith(SUFFIX):
            tables[name.removesuffix(SUFFIX)] = data.decode("ascii")
        else:
            raw[name] = data
    key = game.table_decoder(next(t for t in tables.values() if t and t[0] != "{"))
    messages = {}
    for name, t in tables.items():
        rows = json.loads(decode_table(t, key))["message"]
        messages[name] = {int(k.rpartition(":")[2]): v["jp"] for k, v in rows.items()}
        if any(k.rpartition(":")[0] != name for k in rows):
            raise ValueError(f"{name} 的文本键前缀不是脚本名，上下文约定失效")
    return raw, messages


def _init(path):
    global _lib
    with open(path, "rb") as f:
        _lib = kite.Library(*pickle.load(f))


def _work(name):
    uses, consts = kite.analyse(_lib, name)
    return name, uses, consts, _lib.scripts[name].imports


def analyse(raw, messages, workers=None):
    """全部脚本静态走一遍。先采用脚本自己的结果，公共库里的文本才用别的脚本补。"""
    with tempfile.TemporaryDirectory() as d:        # 数据有一百多 MB，经文件传比逐个进程传快得多
        path = os.path.join(d, "scripts.pickle")
        with open(path, "wb") as f:
            pickle.dump((raw, messages), f, pickle.HIGHEST_PROTOCOL)
        with Pool(workers or min(12, os.cpu_count() or 4), _init, (path,)) as pool:
            results = sorted(pool.imap_unordered(_work, sorted(raw), chunksize=16))
    uses, consts, imports = {}, {}, {}
    for own in (True, False):
        for name, u, c, imp in results:
            imports[name] = imp
            for k, v in u.items():
                if (k[0] == name) == own:
                    uses.setdefault(k, v)
            for text, kind in c.items():
                consts[name, text] = kind
    return uses, consts, imports


class Speakers:
    """说话人编号 → 日文名。支援角色在界面上不显示名字，但翻译时需要知道是谁。"""
    TABLES = {"actress", "ex_actress", "chara_base", "npc", "assist_chara"}

    def __init__(self, tables, names):
        self.t, self.names = tables, names
        self.actress = {crc32(k): v for k, v in tables["actress"].items()}
        self.ex = {crc32(k): v for k, v in tables["ex_actress"].items()}

    def get(self, sid, chat=False):
        field, key = "handleName" if chat else "name", None
        if sid in self.t["chara_base"]:
            row = self.t["chara_base"][sid]
            key = (self.ex.get(row.get("exActressId"), {}) if chat else self.actress.get(row.get("actressId"), {})).get(field)
        elif sid in self.t["npc"]:
            key = self.t["npc"][sid].get(field)
        elif sid in self.t["assist_chara"]:
            key = self.t["assist_chara"][sid].get("name")
        return self.names.get(key, "")


def extract(game, known, speakers):
    """known 是主数据和代码里出现过的全部字符串，用来判断脚本有没有被引用。"""
    raw, messages = load(game)
    uses, consts, imports = analyse(raw, messages)
    live, todo = set(), [n for n in raw if n in known]
    while todo:
        n = todo.pop()
        if n in raw and n not in live:
            live.add(n)
            todo += imports[n]
    for name in sorted(messages):
        cat = script_cat(name, name in live)
        for i, ja in sorted(messages[name].items()):
            if JP.search(ja):
                kind, who, branch = uses.get((name, i), ("", "", ""))
                yield {"ctx": f"s:{name}:{i}", "ja": ja, "cat": cat, "kind": kind, "branch": branch,
                       "who": speakers.get(who, kind == "chat") or ("?" if who else "")}
    for (name, ja), kind in sorted(consts.items()):
        if JP.search(ja):
            yield {"ctx": f"c:{name}", "ja": ja, "cat": "const" if name in live else script_cat(name, False), "kind": kind}
