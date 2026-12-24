"""检查 translations/glossary.tsv 和 characters.tsv。改过译名后跑一次：python tools/check_glossary.py

错误：重复的 ja、空译名、译名里有假名或日文字形、角色重名、角色表和术语表对不上。
提醒：字体里没有的字、不同的 NPC 译成同名、长词没有沿用短词的译法。
"""
import re
import sys
from collections import defaultdict

from agzh.lint import glyphs, variants
from agzh.store import TRANS, read_tsv
from agzh.text import KANA

HEAD = {"glossary.tsv": "ja zh kind source confidence note", "characters.tsv": "ja zh gender_pronoun self_ref speech_style address_captain note"}
KINDS = set("角色 称呼 NPC 组织 地点 世界观 系统 货币 道具 武装 饰品 技能 敌人 联动 用语".split())
errors, notes = [], []


def table(name):
    with open(TRANS / name, encoding="utf-8") as f:
        if f.readline().rstrip("\n") != HEAD[name].replace(" ", "\t"):
            errors.append(f"{name} 表头应为：{HEAD[name]}")
    rows, seen = list(read_tsv(TRANS / name)), set()
    for r in rows:
        if r["ja"] in seen:
            errors.append(f"{name} 重复：{r['ja']}")
        seen.add(r["ja"])
        if not r["zh"].strip():
            errors.append(f"{name} 没有译名：{r['ja']}")
        if KANA.search(r["zh"]):
            errors.append(f"{name} 译名里有假名：{r['ja']} → {r['zh']}")
        old = [c for c in r["zh"] if c in variants()]
        if old:
            errors.append(f"{name} 日文或繁体字形：{r['ja']} → {r['zh']}（{''.join(old)}）")
        missing = [c for c in r["zh"] if glyphs() and c not in glyphs()]
        if missing:
            notes.append(f"字体里没有「{''.join(missing)}」：{r['ja']} → {r['zh']}")
    return rows


def same_names(rows):
    """游戏里有的界面靠两个名字是否相同决定显示什么，所以角色不能重名。"""
    names = defaultdict(list)
    for r in rows:
        if r["kind"] in ("角色", "NPC"):
            names[r["zh"]].append(r)
    for zh, rs in names.items():
        if len(rs) > 1:
            (errors if sum(r["kind"] == "角色" for r in rs) > 1 else notes).append(f"同名「{zh}」：" + "、".join(r["ja"] for r in rs))


def reuse(rows):
    """长词里含有短词，但没用短词的译法。多数有道理，看一眼即可。"""
    kata = "[\u30a1-\u30fa\u30fc]"
    zh = {r["ja"]: r["zh"] for r in rows}
    for ja, z in zh.items():
        if len(ja) < 2 or re.fullmatch(r"[\u3041-\u309f]{1,3}", ja):
            continue
        whole = re.compile(f"(?<!{kata}){re.escape(ja)}(?!{kata})" if re.fullmatch(kata + "+", ja) else re.escape(ja))
        bad = [k for k in zh if len(k) > len(ja) and ja in k and whole.search(k) and z not in zh[k]]
        if bad:
            notes.append(f"「{ja}={z}」没有沿用：" + "；".join(f"{k} → {zh[k]}" for k in bad[:6]) + (f" 等 {len(bad)} 条" if len(bad) > 6 else ""))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    glossary, characters = table("glossary.tsv"), table("characters.tsv")
    for r in glossary:
        if r["kind"] not in KINDS:
            errors.append(f"kind 不认识：{r['ja']} {r['kind']}")
        if r["confidence"] not in ("high", "medium", "low"):
            errors.append(f"confidence 不对：{r['ja']} {r['confidence']}")
    same_names(glossary)
    zh = {r["ja"]: r["zh"] for r in glossary}
    for r in characters:
        if r["ja"] not in zh:
            errors.append(f"角色表里的 {r['ja']} 不在术语表里")
        elif zh[r["ja"]] != r["zh"]:
            errors.append(f"角色表和术语表译名不同：{r['ja']} {r['zh']} / {zh[r['ja']]}")
    if "--all" in sys.argv:
        reuse(glossary)
    for x in errors:
        print("错误", x)
    for x in notes:
        print("提醒", x)
    print(f"术语 {len(glossary)} 条，角色 {len(characters)} 名，错误 {len(errors)}，提醒 {len(notes)}" + ("" if "--all" in sys.argv else "（加 --all 检查长短词是否一致）"))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
