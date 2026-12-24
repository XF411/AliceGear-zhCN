"""主数据：消息表的 jp 列，加上少数直接写日文、又会显示的字段；还有安装包里的登录前文本表。"""
import json
import re

import UnityPy

from . import category
from .scenario import Speakers
from .tables import BUNDLE, Table, crc32
from .text import JP

# 不在消息表里、但会显示到界面上的字段，以及插件在哪里替换它们
FRONTIER = "Pages.Frame.QuestTop.SubPages.FrontierMap."
SHOWN_FIELDS = {
    ("count_down", "rwdWinMessage"): ["m:count_down.rwdWinMessage:{crc}"],
    ("march_map", "difficultLabel"): ["l:" + FRONTIER + "InfoUI.MarchInfo::setDifficultyLabel",
                                      "l:" + FRONTIER + "Windows.MarchEditWin.Body::refreshDifficulty"],
    ("battleDefines", "str"): ["l:AreaManager::setup"],
}
# 表名由代码拼出来的消息表
COMPOSED = re.compile(r"voice_gallery_actress_message_.+|experience_center_.+_message")
RESOURCE_TABLES = ("pregame_message", "error_message", "inbox_message")


def _leaves(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, list):
        for x in v:
            yield from _leaves(x)


def extract(game):
    """返回 (出现位置列表, 全部表里的字符串集合, 说话人查询)。"""
    rows, known, sheets, message_tables, speaker_tables, names = [], set(), set(), {}, {}, {}
    for name, raw in game.text_assets(BUNDLE):
        t = Table(name, raw)
        strings = set(t.strings())
        known |= strings
        for col in ("msgSheetId", "msgTableName"):
            if col in t.cols:
                sheets |= {r[col] for _, _, r in t.rows()}
        if t.name in Speakers.TABLES:
            speaker_tables[t.name] = {k: r for k, _, r in t.rows()}
        if "jp" in t.cols:
            message_tables[t.name] = [(k, h, r["jp"]) for k, h, r in t.rows()]
        elif any(map(JP.search, strings)):
            for key, h, r in t.rows():
                for col, v in r.items():
                    shown = SHOWN_FIELDS.get((t.name, col))
                    for s in filter(JP.search, _leaves(v)):
                        for ctx in shown or [f"-:{t.name}.{col}:{{crc}}"]:
                            rows.append({"ctx": ctx.format(crc=f"{h:08x}"), "ja": s, "kind": key,
                                         "cat": "quest" if shown else "-note"})
    for table, items in sorted(message_tables.items()):
        live = table in game.code_strings or table in sheets or COMPOSED.fullmatch(table)
        for key, h, ja in items:
            names[key] = ja
            if JP.search(ja):
                rows.append({"ctx": f"m:{table}:{h:08x}", "ja": ja, "kind": key,
                             "cat": category.master(table, key) if live else "unref"})
    return rows, known, Speakers(speaker_tables, names)


def extract_resources(game):
    """登录前就要用的三张 JSON 表打包在 data.unity3d 里。"""
    for o in UnityPy.load(str(game.dir / "alice_main_Data/data.unity3d")).objects:
        if o.type.name != "TextAsset":
            continue
        d = o.read()
        table = d.m_Name.removesuffix(".json")
        if table in RESOURCE_TABLES:
            for key, row in json.loads(d.m_Script, strict=False)[table].items():
                if JP.search(row.get("jp") or ""):
                    yield {"ctx": f"m:{table}:{crc32(key):08x}", "ja": row["jp"], "cat": "pregame", "kind": key}
