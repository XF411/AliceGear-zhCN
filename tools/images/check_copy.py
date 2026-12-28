"""核对外部定稿表、图层排字和包内字层。原文及审稿记录留在仓库外。"""
import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def clean(text):
    return text.replace("|", "")


def check(layer):
    if layer.get("mode") == "emptySlot":
        if layer["text"] or layer.get("print") or layer.get("runs"):
            raise ValueError("应清空的拆字仍有内容")
        return "（清空）", "", ""
    parts = layer.get("runs", [layer])
    if not parts or "|".join(p["text"] for p in parts) != layer["text"]:
        raise ValueError("分段文字与图层不一致")
    if "runs" in layer and "print" in layer:
        raise ValueError("分段排版不能忽略局部文字")
    if not layer.get("typeset") and ("runs" in layer or "print" in layer):
        raise ValueError("实际渲染未启用分段排字")
    full, printed, kept = [], [], []
    for part in parts:
        text = clean(part["text"])
        if part.get("decoration"):
            if layer["id"] != "title_129#1" or text != "★" or full != ["机甲"]:
                raise ValueError("非标题星号不得作为装饰跳过")
            continue
        drawn = part.get("print", part["text"])
        if not drawn or drawn not in part["text"]:
            raise ValueError("局部重画字不在完整字符串内")
        for line in drawn.split("|"):
            if not line or line[0] in "，。、；：！？）」』】" or line[-1] in "（「『【":
                raise ValueError("断行位置错误")
            if line.startswith("…") and not (layer["id"] == "evi1_015_02#1" and line == "……了吗？"):
                raise ValueError("行首省略号")
            if re.search(r"[\u3041-\u30ff\uff66-\uff9f]", line):
                raise ValueError("字层含假名")
        if any(len(f)>3 and f[3].get("nativeStar") for f in part.get("fragments", [])):
            if layer["id"] != "login_banner_349_01#4" or drawn != "银河★地铁":
                raise ValueError("未核验的原图星号")
            printed.append("银河地铁")
            full.append(text)
            kept.append("★")
            continue
        printed.append(clean(drawn))
        full.append(text)
        kept.append(text.replace(clean(drawn), "", 1))
    if "originalReading" in layer:
        if layer["id"] != "ins1_010#2":
            raise ValueError("未登记的原版读音")
        kept.append(layer["originalReading"])
        full.append(layer["originalReading"])
    return "".join(full), "".join(printed), "".join(kept).strip()


def compare(rules, approved, atlas):
    seen = set()
    groups = {}
    result = []
    for group in rules:
        for layer in group["layers"]:
            key = layer["id"]
            if key in seen:
                raise ValueError("字层编号重复 " + key)
            seen.add(key)
            ref = layer.get("ref", key)
            for alias in layer.get("aliases", []):
                if (key, alias) != ("3677#1", "3677#2"):
                    raise ValueError("未核实的同词合层 " + key)
                groups.setdefault(alias, []).append((group, layer))
            groups.setdefault(ref, []).append((group, layer))
    for key in list(approved) + sorted(groups.keys() - approved.keys()):
        row = approved.get(key, {})
        use = row.get("处理", "")
        name = row.get("贴图", "")
        expected = row.get("中文", "").replace("⏎", "")
        items = groups.get(key, [])
        actual, printed, kept, notes = [], [], [], []
        error = ""
        try:
            if not key or not use or use not in ("重画", "沿用原图", "不改"):
                raise ValueError("缺少对应定稿")
            if use != "重画":
                if items:
                    raise ValueError("不应重画")
                if use == "沿用原图" and row["日文"] != row["中文"]:
                    raise ValueError("沿用行原文与定稿不符")
                notes.append(use)
            elif not items:
                raise ValueError("缺重画字层")
            else:
                if name.isdigit():
                    sprite = atlas.get(name)
                    if not sprite:
                        raise ValueError("缺少图集切片原始归属")
                    name = sprite["n"] + (".Y" if items[0][0]["name"].endswith(".Y") else "")
                elif name.startswith("layouter内置_"):
                    name = name.split("_", 1)[1]
                    if name == "chr9_001_01":
                        name += "@512x128_DXT5"
                links = {l.get("link", "") for _, l in items}
                if len(items) > 1 and links not in ({"split"}, {"repeat"}):
                    raise ValueError("重复映射未说明")
                for i, (g, layer) in enumerate(items):
                    if g["name"] != name or g.get("native"):
                        raise ValueError("贴图或变体不一致")
                    if name != row["贴图"] and row["贴图"].isdigit():
                        x, y, w, h = (sprite[k] for k in "xywh")
                        if not (x-1 <= layer["x"] < layer["x"]+layer["w"] <= x+w+1 and
                                y-1 <= layer["y"] < layer["y"]+layer["h"] <= y+h+1):
                            raise ValueError("字层超出切片及色度对齐范围")
                    if len(items) > 1 and layer["id"] != f"{key}@{i+1}":
                        raise ValueError("多处绘制顺序不一致")
                    text, drawn, retained = check(layer)
                    actual.append(text)
                    printed.append(drawn)
                    kept.append(retained)
                    if not drawn:
                        notes.append("中文较短，清空动画字位")
                    if "decoration" in str(layer.get("runs", [])):
                        notes.append("标题间装饰星")
                    if layer["id"] != key:
                        notes.append(layer["id"])
                    if layer.get("viewport") or layer.get("foreground"):
                        notes.append("按原图裁切或保留前景遮挡")
                    if retained:
                        if re.search("[将誉令残欧怜冷芦海炉翔耀浅単画桜]", retained):
                            raise ValueError("保留了需改写的异形字")
                        original = row["日文"].replace("⏎", "")
                        if re.fullmatch(r"ins1_\d+#3|增-ins1_003-3", key):
                            original = original.replace("　", " ")
                        if key == "3282#1":
                            original = original.replace("...", "…")
                        if not re.search(".*".join(map(re.escape, retained)), original):
                            raise ValueError("保留部分与原文不符")
                candidates = actual if links == {"repeat"} else ["".join(actual)]
                if any(s != expected for s in candidates):
                    raise ValueError("字层和定稿不符")
        except ValueError as exc:
            error = str(exc)
        result.append([key, name, expected, " / ".join(actual), " / ".join(printed), " / ".join(kept),
                       use, "；".join(dict.fromkeys(notes)), error])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sheet", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--rules", type=Path, default=BASE / "rules.json")
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--atlas", type=Path, required=True, help="同版本原始切片定位索引")
    args = parser.parse_args()
    if not args.sheet.with_name("已定稿.txt").is_file():
        parser.error("尚无定稿标记")
    if digest(args.sheet) not in args.sheet.with_name("已定稿.txt").read_text(encoding="utf-8-sig").lower():
        parser.error("标记与定稿表摘要不一致")
    with args.sheet.open(encoding="utf-8-sig", newline="") as stream:
        entries = list(csv.DictReader(stream, delimiter="\t"))
    approved = {r["编号"]: r for r in entries}
    if not entries or len(approved) != len(entries) or "" in approved:
        parser.error("定稿表为空或有重复编号")
    rules = json.loads(args.rules.read_text(encoding="utf-8-sig"))
    atlas = {str(r["i"]): r for r in json.loads(args.atlas.read_text(encoding="utf-8-sig"))}
    rows = compare(rules, approved, atlas)
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "字层核对.tsv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t")
        writer.writerow(["编号", "贴图", "定稿", "规则", "重画", "保留原字", "处理", "说明", "错误"])
        writer.writerows(rows)
    report = {"sheet": digest(args.sheet), "rules": digest(args.rules), "rows": len(rows),
              "errors": sum(bool(row[-1]) for row in rows),
              "groups": sum(not g.get("native") for g in rules),
              "layers": sum(len(g["layers"]) for g in rules if not g.get("native"))}
    if args.pack:
        lock = json.loads(args.rules.with_name("approved.json").read_text(encoding="utf-8"))
        if lock["sheet"] != report["sheet"]:
            parser.error("外部定稿与本次分发使用的定稿不是同一版")
        info = json.loads(Path(str(args.pack) + ".json").read_text(encoding="utf-8"))
        report["sha256"] = digest(args.pack)
        if any(report[k] != info[k] for k in ("groups", "layers", "sha256")) or info["sources"]["rules.json"] != report["rules"]:
            parser.error("定稿核对与生成的包不是同一版本")
    (args.out / "字层统计.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(report)
    if report["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
