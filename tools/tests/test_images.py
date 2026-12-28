"""校对图片规则和可选的已构建差分包。不依赖游戏资源。"""
import base64
import gzip
import json
import re
import struct
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "tools/images"
RULES = json.loads((SRC / "rules.json").read_text(encoding="utf-8-sig"))
PATCHES = json.loads((SRC / "patches.json").read_text(encoding="utf-8"))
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
                    if a.get("mode") == "emptySlot":
                        self.assertIn(a["id"], {"2592#1", "3663#1", "1030#1", "1358#1", "1703#1", "620#1", "1206#1", "977#1"})
                        self.assertEqual(a["text"], "")
                        self.assertEqual(r["format"], "Alpha8")
                    else:
                        self.assertTrue(a["text"].strip())
                    self.assertIsNone(re.search("[ぁ-ヿｦ-ﾟ]", a["text"]))
                    x, y, w, h = (a[k] for k in "xywh")
                    self.assertTrue(0 <= x < x+w <= r["width"] and 0 <= y < y+h <= r["height"])
                    if r["format"] in ("DXT1", "DXT5"):
                        self.assertEqual((x | y | w | h) & 3, 0)
                    for b in r["layers"][:i]:
                        # 斜切蒙版按实际包内像素检查，外接框允许触及前景矩形。
                        if any(t.get("releaseOverlap") for t in (a, b)):
                            continue
                        self.assertTrue(x+w <= b["x"] or b["x"]+b["w"] <= x or
                                        y+h <= b["y"] or b["y"]+b["h"] <= y, a)

    def test_patches(self):
        """补底只记相对位置，取样处必须是原图没擦过的地方。"""
        rules = {r["name"]: r for r in RULES}
        grounds = json.loads((SRC / "grounds.json").read_text(encoding="utf-8"))
        self.assertEqual(set(PATCHES), set(grounds))
        for name, patch in PATCHES.items():
            with self.subTest(name=name):
                rule = rules[name]
                self.assertIn(rule["format"], ("RGB565", "ARGB4444"))
                x, y, w, h = patch["box"]
                self.assertTrue(0 <= x < x+w <= rule["width"] and 0 <= y < y+h <= rule["height"])
                data = zlib.decompress(base64.b64decode(patch["map"]))
                self.assertEqual(len(data), 4*w*h)
                self.assertTrue(any(data[3::4]))
                erased = {(x+i % w, y+i//w) for i in range(w*h) if data[4*i+3]}
                # 照着笔画擦，横着数会有很多窄缝，从数据里就能认出日文。抹成条以后应该几乎没有。
                shape = bytes(map(bool, data[3::4]))
                gaps = sum(len(g) for i in range(h) for g in re.findall(rb"\x01(\0{1,12})(?=\x01)", shape[i*w:i*w+w]))
                self.assertLess(gaps/len(erased), .03, "擦除范围太贴着笔画，见 patch_ground.py 的 band")
                for i in range(w*h):
                    kind = data[4*i+3]
                    bits = int.from_bytes(data[4*i:4*i+3], "little")
                    if kind in (0, 3):
                        self.assertEqual(bits, 0)
                        continue
                    self.assertIn(kind, (1, 2))
                    at = (x+i % w+(bits & 4095)-2048, y+i//w+(bits >> 12)-2048)
                    self.assertTrue(0 <= at[0] < rule["width"] and 0 <= at[1] < rule["height"] and at not in erased, at)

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
                        self.assertIn(p.get("face", 650), (450, 650, 840, 900))
                        for word in p.get("marks", {}):
                            self.assertIn(word, p["text"])
                        if p.get("fragments"):
                            self.assertEqual(sum(v[0] for v in p["fragments"]), len(p.get("print", p["text"]).replace("|", "")))
                            for size, box, *options in p["fragments"]:
                                self.assertGreater(size, 0)
                                self.assertTrue(0 <= box[0] < box[0]+box[2] <= layer["w"])
                                self.assertTrue(0 <= box[1] < box[1]+box[3] <= layer["h"])
                                if len(options) == 2:
                                    if options[1].get("nativeStar"):
                                        self.assertEqual((layer["id"], p["text"], size), ("login_banner_349_01#4", "银河★地铁", 1))
                                        self.assertEqual(options[1], {"nativeStar": True})
                                        self.assertEqual(p["fragments"][1][1], box)
                                        self.assertEqual(p["fragments"][0][0], 2)
                                        continue
                                    self.assertTrue(set(options[1]) <= {"face", "size", "fill", "track", "wide", "bold", "stroke", "thick",
                                                                          "rim", "copyShadow", "slant", "dy", "left"})
                        if "box" in p:
                            x, y, w, h = p["box"]
                            if p.get("viewport"):
                                # 旋转前的矩形可能在窗口外。至少要有有效交集，且旋转中心在窗内。
                                if not re.match("新-tips|[新增]-bgnr", layer["id"]):
                                    self.assertTrue(0 <= x+w/2 <= layer["w"] and 0 <= y+h/2 <= layer["h"])
                                self.assertTrue(max(0, x) < min(layer["w"], x+w))
                                self.assertTrue(max(0, y) < min(layer["h"], y+h))
                                continue
                            self.assertTrue(0 <= x < x+w <= layer["w"])
                            # 分段特效在同一张画布排字后按行切开。既验证字框，也验证本段的可见范围。
                            canvas_height = layer["h"]
                            if "slice" in layer:
                                start, canvas_height = layer["slice"]
                                self.assertTrue(0 <= start < start+layer["h"] <= canvas_height)
                            self.assertTrue(0 <= y < y+h <= canvas_height)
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
                if name.get("print"):
                    self.assertIn(rule["name"], {"ins1_001", "ins1_003", "ins1_012", "ins1_016", "ins1_018", "ins1_019"})
                    self.assertEqual(name["print"], "姓名")
                    self.assertLessEqual(name["x"] + name["w"], 228)
                else:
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
                self.assertRegex(name["text"].split("|", 1)[1], "[一-龥]")
                for layer in rule["layers"]:
                    for part in layer.get("runs", [layer]):
                        if part.get("pen"):
                            self.assertIn(part["hand"], hands)
        self.assertEqual(len(spellings), 23)

    def test_resume(self):
        for rule in RULES:
            if not rule["name"].startswith("ins1_"):
                continue
            layers = rule["layers"]
            with self.subTest(name=rule["name"]):
                patched = rule["name"] in PATCHES  # 补底已经接好纸纹，字层不再自己画
                fields = [l for l in layers if l.get("pen") and (patched or l.get("paper")) and l["w"] > 340]
                self.assertEqual(len(fields), 4)
                self.assertEqual(sum(l.get("angle") == 90 for l in layers), 2)
                for field in fields:
                    if not patched:
                        fold, end = field["paper"]
                        self.assertTrue(0 <= fold < end <= field["h"])
                    lines = field["text"].split("|")
                    self.assertTrue(all(line.strip() for line in lines))
                    for p in field.get("runs", [field]):
                        count = len(p["text"].split("|"))
                        self.assertLessEqual(p.get("leading", p["box"][3]/count) * count, p["box"][3] + 0.001)

    @unittest.skipUnless(PACK.exists(), "尚未生成图片差分")
    def test_build_preflight(self):
        import importlib.util
        import tempfile
        spec = importlib.util.spec_from_file_location("packaging_check", ROOT / "tools/build_installer.py")
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        data = build.checked_images()
        self.assertEqual(data, PACK.read_bytes())
        # 不允许过期的输入摘要、子集包或错误的覆盖计数进入安装器。
        with tempfile.TemporaryDirectory() as tmp:
            pack = Path(tmp) / PACK.name
            sidecar = Path(str(pack) + ".json")
            original = Path(str(PACK) + ".json").read_text(encoding="utf-8")
            pack.write_bytes(data)
            for field in ("groups", "layers", "sources"):
                meta = json.loads(original)
                if field == "sources":
                    meta[field]["rules.json"] = "0" * 64
                else:
                    meta[field] -= 1
                sidecar.write_text(json.dumps(meta), encoding="utf-8")
                with self.assertRaises(ValueError):
                    build.checked_images(Path(tmp))
            sidecar.write_text(original, encoding="utf-8")
            pack.write_bytes(data[:100])
            with self.assertRaises(ValueError):
                build.checked_images(Path(tmp))

    @unittest.skipUnless(PACK.exists(), "尚未生成图片差分")
    def test_payload(self):
        with PACK.open("rb") as stream:
            def number(fmt="H"):
                return struct.unpack("<"+fmt, stream.read(struct.calcsize("<"+fmt)))[0]

            def string():
                return stream.read(number("B")).decode()

            self.assertEqual(string(), "AGUI4")
            rendered = [r for r in RULES if not r.get("native")]
            self.assertEqual(number(), len(rendered))
            for r in rendered:
                for k in ("name", "format", "hash", "chroma"):
                    self.assertEqual(string(), r.get(k, ""))
                patch = PATCHES.get(r["name"])
                self.assertEqual([number() for _ in range(4)],
                                 [r["width"], r["height"], r.get("mips", 1), len(r["layers"])+bool(patch)])
                if patch:
                    self.assertEqual([number() for _ in range(5)], patch["box"]+[41])
                    self.assertEqual(gzip.decompress(stream.read(number("I"))), zlib.decompress(base64.b64decode(patch["map"])))
                masks = {}
                for layer in r["layers"]:
                    self.assertEqual([number() for _ in range(4)], [layer[k] for k in "xywh"])
                    mode = ["replace", "vertical", "horizontal", "badge", "cut", "soft", "paperInk", "headerInk", "labelInk", "plateInk", "litInk", "whiteInk", "colorInk", "dotsG", "dotsB", "dotsY", "stripeP", "aquaBand", "pinkBand", "jadeBand", "sootInk", "snowInk", "badgeWash", "oliveInk", "readoutInk", "ribbonInk", "emptySlot", "atlasInk", "chalkInk", "stageCaption", "screenInk", "poster", "posterGold", "posterRed", "posterBlue", "posterLight", "outlinedInk", "posterCyan", "posterOrange", "joinName", "posterPrint"][number()]
                    self.assertEqual(mode, layer.get("mode", "replace"))
                    pixels = gzip.decompress(stream.read(number("I")))
                    self.assertEqual(len(pixels), layer["w"] * layer["h"] * 4)
                    if layer.get("releaseOverlap"):
                        self.assertTrue(mode == "cut" or mode.startswith("poster"))
                        masks[layer["id"]] = pixels
                        x, y, w, h = (layer[k] for k in "xywh")
                        for other in r["layers"]:
                            if layer is other:
                                continue
                            for v in range(max(y, other["y"]), min(y+h, other["y"]+other["h"])):
                                for u in range(max(x, other["x"]), min(x+w, other["x"]+other["w"])):
                                    if not pixels[((v-y)*w+u-x)*4+3]:
                                        continue
                                    self.assertTrue(other.get("releaseOverlap"), other["id"])
                                    if other["id"] in masks:
                                        at = ((v-other["y"])*other["w"]+u-other["x"])*4+3
                                        self.assertEqual(masks[other["id"]][at], 0, layer["id"])
                    if mode == "emptySlot":
                        self.assertEqual(pixels, (b"\0\0\0\xff" if layer.get("bg") else bytes(4)) * layer["w"] * layer["h"])
                    else:
                        self.assertTrue(any(pixels[3::4]))
            self.assertEqual(string(), "END")
            self.assertFalse(stream.read(1))
