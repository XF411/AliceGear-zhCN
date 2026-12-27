"""校对图片规则和可选的已构建差分包。不依赖游戏资源。"""
import gzip
import json
import re
import struct
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "tools/images"
RULES = json.loads((SRC / "rules.json").read_text(encoding="utf-8-sig"))
PACK = ROOT / "dist/zhimages.pack"


class Images(unittest.TestCase):
    def test_metadata(self):
        styles = json.loads((SRC / "styles.json").read_text(encoding="utf-8-sig"))
        self.assertEqual(len(RULES), len({r["name"] for r in RULES}))
        for r in RULES:
            with self.subTest(name=r["name"]):
                self.assertRegex(r["hash"], "^[a-f0-9]{64}$")
                if r["format"] == "Alpha8":
                    self.assertTrue(r["name"].endswith(".Y"))
                    self.assertRegex(r["chroma"], "^[a-f0-9]{64}$")
                self.assertTrue(r["layers"])
                for i, a in enumerate(r["layers"]):
                    self.assertIn(a["style"], styles)
                    self.assertTrue(a["text"].strip())
                    self.assertIsNone(re.search("[ぁ-ヿｦ-ﾟ]", a["text"]))
                    x, y, w, h = (a[k] for k in "xywh")
                    self.assertTrue(0 <= x < x+w <= r["width"] and 0 <= y < y+h <= r["height"])
                    if r["format"] in ("DXT1", "DXT5"):
                        self.assertEqual((x | y | w | h) & 3, 0)
                    for b in r["layers"][:i]:
                        self.assertTrue(x+w <= b["x"] or b["x"]+b["w"] <= x or
                                        y+h <= b["y"] or b["y"]+b["h"] <= y, a)

    def test_lettering(self):
        styles = json.loads((SRC / "styles.json").read_text(encoding="utf-8-sig"))
        for rule in RULES:
            for layer in rule["layers"]:
                if not layer.get("typeset"):
                    continue
                parts = layer.get("runs", [layer])
                with self.subTest(name=rule["name"], text=layer["text"]):
                    self.assertEqual(layer["text"], "|".join(p["text"] for p in parts))
                    for p in parts:
                        self.assertIn(p.get("style") or layer["style"], styles)
                        self.assertIn(p.get("face", 650), (450, 650, 840))
                        for word in p.get("marks", {}):
                            self.assertIn(word, p["text"])
                        if "box" in p:
                            x, y, w, h = p["box"]
                            self.assertTrue(0 <= x < x+w <= layer["w"])
                            self.assertTrue(0 <= y < y+h <= layer["h"])
                    if layer.get("mode") == "soft":
                        self.assertIn(rule["format"], ("ARGB4444", "RGB565"))
                    if "mask" in layer:
                        self.assertGreaterEqual(len(layer["mask"]), 3)

    def test_title_and_name_fields(self):
        hands = json.loads((SRC / "hands.json").read_text(encoding="utf-8-sig"))
        title = next(r for r in RULES if r["name"] == "title_129")
        self.assertEqual([p["text"] for p in title["layers"][0]["runs"]], ["机甲", "★", "爱丽丝"])
        spellings = set()
        for rule in RULES:
            if not rule["name"].startswith("ins1_"):
                continue
            with self.subTest(name=rule["name"]):
                ruby, name = rule["layers"][1:3]
                self.assertEqual(ruby["y"] + ruby["h"], 143)
                if name["y"] == 143:
                    self.assertEqual(name["mode"], "cut")
                    self.assertEqual(name["crossbar"][::2], [0, 1])
                else:
                    self.assertEqual(name["y"], 144)
                self.assertEqual(ruby["runs"][0]["text"], "读音")
                self.assertEqual(name["runs"][0]["text"], "姓名")
                if "originalReading" in ruby:
                    self.assertEqual(rule["name"], "ins1_010")
                    self.assertLessEqual(ruby["x"] + ruby["w"], 240)
                    ro = ruby["originalReading"]
                else:
                    ro = ruby["runs"][1]["text"]
                self.assertRegex(ro, r"^[A-Za-z]+ [A-Za-z]+$")
                self.assertNotIn(ro, spellings)
                spellings.add(ro)
                self.assertNotIn(ro, name["text"])
                self.assertRegex(name["runs"][1]["text"], "[一-龥]")
                for layer in rule["layers"]:
                    for part in layer.get("runs", [layer]):
                        if part.get("pen"):
                            self.assertIn(part["hand"], hands)
        self.assertEqual(len(spellings), 22)

    def test_resume(self):
        for rule in RULES:
            if not rule["name"].startswith("ins1_"):
                continue
            layers = rule["layers"]
            with self.subTest(name=rule["name"]):
                fields = [l for l in layers if l.get("pen") and l["w"] > 600]
                self.assertEqual(len(fields), 4)
                self.assertEqual(sum(l.get("angle") == 90 for l in layers), 2)
                for field in fields:
                    fold, end = field["paper"]
                    self.assertTrue(0 <= fold < end <= field["h"])
                    lines = field["text"].split("|")
                    self.assertTrue(all(line.strip() for line in lines))
                    self.assertLessEqual(field["leading"] * len(lines), field["box"][3] + 0.001)

    @unittest.skipUnless(PACK.exists(), "尚未生成图片差分")
    def test_payload(self):
        with PACK.open("rb") as stream:
            def number(fmt="H"):
                return struct.unpack("<"+fmt, stream.read(struct.calcsize("<"+fmt)))[0]

            def string():
                return stream.read(number("B")).decode()

            self.assertEqual(string(), "AGUI3")
            self.assertEqual(number(), len(RULES))
            for r in RULES:
                for k in ("name", "format", "hash", "chroma"):
                    self.assertEqual(string(), r.get(k, ""))
                self.assertEqual([number() for _ in range(4)],
                                 [r["width"], r["height"], r.get("mips", 1), len(r["layers"])])
                for layer in r["layers"]:
                    self.assertEqual([number() for _ in range(4)], [layer[k] for k in "xywh"])
                    mode = ["replace", "vertical", "horizontal", "badge", "cut", "soft"][number()]
                    self.assertEqual(mode, layer.get("mode", "replace"))
                    pixels = gzip.decompress(stream.read(number("I")))
                    self.assertEqual(len(pixels), layer["w"] * layer["h"] * 4)
                    self.assertTrue(any(pixels[3::4]))
            self.assertEqual(string(), "END")
            self.assertFalse(stream.read(1))
