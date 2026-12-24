"""界面上写死的文字：预制体里的 Text，以及白名单方法里的字符串字面量。"""
import io
import re
from pathlib import Path

import UnityPy

from .text import JP

BUNDLES = ("globalAssets", "pageAssets", "layouterAssets", "gameSceneAssets", "battleAssets")
SAMPLES = re.compile(r"sample_layout|adv_layout|Pages_Frame_DummyPage|ConfigSubPage(Config|Help)/dummy")
LITERALS = Path(__file__).with_name("literals.txt")


def _texts(env):
    """带日文、且不会被消息表自动覆盖的 Text：(物体路径, 文字)"""
    parent, name, transform_of = {}, {}, {}
    texts, auto = [], set()
    for o in env.objects:
        t = o.type.name
        if t == "GameObject":
            name[o.path_id] = o.read_typetree()["m_Name"]
        elif t in ("Transform", "RectTransform"):
            d = o.read_typetree()
            parent[o.path_id] = d["m_GameObject"]["m_PathID"], d["m_Father"]["m_PathID"]
            transform_of[d["m_GameObject"]["m_PathID"]] = o.path_id
        elif t == "MonoBehaviour" and o.serialized_type and o.serialized_type.node:
            d = o.read_typetree()
            if "m_Text" in d and "m_FontData" in d:
                if JP.search(d["m_Text"]):
                    texts.append((d["m_GameObject"]["m_PathID"], d["m_Text"]))
            elif "messageId_" in d:
                auto.add(d["m_GameObject"]["m_PathID"])
    for go, ja in texts:
        if go in auto:
            continue
        path, t = [], transform_of.get(go)
        while t in parent:
            path.append(name.get(parent[t][0], "?"))
            t = parent[t][1]
        yield "/".join(reversed(path)), ja


def extract_prefabs(game, everything=False):
    """everything=True 时连已下载的零散资源包也扫（下完全部资源后用，较慢）。"""
    paths = [game.bundle_path(b) for b in BUNDLES]
    if everything:
        paths += sorted(set(game.cache.glob("*.unity3d")) - set(paths))
    seen = set()
    for p in paths:
        data = game.read_bundle(p)
        if everything and p not in paths[:len(BUNDLES)] and p.stat().st_size > 40 << 20:
            continue        # 主数据和剧情包，另外处理
        for path, ja in _texts(UnityPy.load(io.BytesIO(data))):
            if (path, ja) not in seen and not SAMPLES.search(path):
                seen.add((path, ja))
                yield {"ctx": f"p:{path}", "ja": ja, "cat": "prefab"}


def literal_methods():
    """允许替换字面量的方法。插件编译时嵌入的是同一份。"""
    lines = LITERALS.read_text(encoding="utf-8").split("\n")
    return {x.strip() for x in lines if x.strip() and x[0] != "#"}


def extract_literals(game):
    wanted, found = literal_methods(), set()
    for where, s in game.code.literals_in(wanted):
        found.add(where)
        if s and JP.search(s):
            yield {"ctx": f"l:{where}", "ja": s, "cat": "code"}
    if wanted - found:
        print("literals.txt 里这些方法在游戏里找不到了：", *sorted(wanted - found), sep="\n  ")
