"""仅供构建时使用。将 OFL 资源圆体实例化为四档直角字形。"""
import json
import hashlib
import sys
import os
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont


def verify_hands(rules, directory):
    manifest = json.loads(Path(__file__).with_name("hands.json").read_text(encoding="utf-8-sig"))
    usage = {name: set() for name in manifest}
    for rule in rules:
        for layer in rule["layers"]:
            for part in layer.get("runs", [layer]):
                if part.get("hand"):
                    usage[part["hand"]].update(part["text"].replace("|", ""))
    for name, spec in manifest.items():
        path = directory / spec["file"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != spec["sha256"]:
            raise ValueError(f"手写字体版本不匹配 {path}")
        with TTFont(path, lazy=True) as font:
            cmap = font.getBestCmap()
            missing = {c for c in usage[name] if cmap.get(ord(c), ".notdef") == ".notdef"}
            if missing:
                raise ValueError(name + " 字形缺失 " + "".join(sorted(missing)))
        print(name, len(usage[name]), "个手写字符，字形完整")


def prepare(source, directory):
    expected = 'ee3f276c9f9ee77c726d4e9c88350a3de73fb297633c54d510971ee636dceb1e'
    if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
        raise ValueError("请使用约定版本资源圆体")
    rules = json.loads(Path(__file__).with_name("rules.json").read_text(encoding="utf-8-sig"))
    verify_hands(rules, Path(os.environ.get("ZH_HANDS", directory.parent / "hands")))
    chars = set("".join(l["text"] for r in rules for l in r["layers"]))
    key = hashlib.sha256("".join(sorted(chars)).encode()).hexdigest()
    directory.mkdir(parents=True, exist_ok=True)
    cache = directory / "charset.txt"
    if cache.exists() and cache.read_text() == key and all(
            (directory / f"Ui{w}.otf").exists() for w in (450, 650, 840, 900)):
        return
    font = TTFont(source, recalcTimestamp=False)
    options = subset.Options()
    options.layout_features = []
    sub = subset.Subsetter(options=options)
    sub.populate(text="".join(sorted(chars)))
    missing = chars.difference(map(chr, font.getBestCmap()))
    if missing:
        raise ValueError("字形缺失 " + "".join(sorted(missing)))
    sub.subset(font)
    for weight in (450, 650, 840, 900):
        name = f"Ui{weight}"
        instance = instantiateVariableFont(font, {"wght": weight, "ROND": 0}, downgradeCFF2=True)
        table = instance["name"]
        for i in (1, 2, 3, 4, 6, 16, 17, 25):
            table.removeNames(nameID=i)
        for i in (1, 2, 3, 4, 6):
            table.setName("Regular" if i == 2 else name, i, 3, 1, 1033)
        cff = instance["CFF "].cff
        cff.fontNames[0] = name
        cff[0].FamilyName = cff[0].FullName = name
        instance.save(directory / (name+".otf"))
    cache.write_text(key)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(sys.argv[2]))
