"""离线测试，不需要游戏。文字都是随手编的，不含游戏原文。运行：python -m unittest discover tools/tests"""
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import lz4.block
import msgpack
from agzh import batch, diff, extract, kite, lint, memory, pack
from agzh.dotnet import Assembly
from agzh.gamefiles import Game, decode_table
from agzh.store import file_for, load_translations, read_tsv, write_tsv
from agzh.tables import Table, crc32
from agzh.text import JP, esc, scenario_body, sig, strip_ruby, unesc, width, wrap, xxh
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

FIXTURES = TOOLS.parent / "src/Plugin.Tests/fixtures"


class Text(unittest.TestCase):
    def test_hash_same_as_plugin(self):
        self.assertEqual(xxh(""), "ef46db3751d8e999")
        if (FIXTURES / "xxh64.tsv").exists():       # 插件测试用的同一份向量
            for line in (FIXTURES / "xxh64.tsv").read_text().splitlines():
                h, data = line.split("\t")
                self.assertEqual(xxh(bytes.fromhex(data).decode("utf-8")), h)

    def test_escape(self):
        for s in ("a\\nb\nc\td\\", "\\\\n", "普通", "\\@\\n    "):
            self.assertEqual(unesc(esc(s)), s)
            self.assertNotIn("\n", esc(s))

    def test_japanese(self):
        self.assertTrue(JP.search("人々") and JP.search("ア") and JP.search("ｱ"))
        self.assertFalse(JP.search("gacha: {0} ・・・ー ※！"))

    def test_width(self):
        self.assertEqual(width("攻击力AB"), 4)
        self.assertEqual(width("<color=#ff0000ff>红</color>\\@"), 1)

    def test_scenario_roundtrip(self):
        raw = "    こんにちは\\n    <ruby><rb>隊長</rb><rt>たいちょう</rt></ruby>さん\\@\\n    "
        self.assertEqual(scenario_body(raw), ("    ", "こんにちは\n隊長さん", "\\@\\n    "))
        zh = batch.restore(raw, "你好\n队长")
        self.assertEqual(zh, "    你好\\n队长\\@\\n    ")
        self.assertEqual(lint.check(zh, sig(raw, True), "s:x:0"), ([], []))

    def test_inner_wait(self):
        raw = "    前方に敵です\\@\\n    迎撃を\\@\\n    "
        zh = batch.restore(raw, "前方有敌人\\@\n开始迎击")
        self.assertEqual(zh, "    前方有敌人\\@\\n开始迎击\\@\\n    ")
        self.assertEqual(lint.check(zh, sig(raw, True), "s:x:0"), ([], []))

    def test_nested_ruby(self):
        self.assertEqual(strip_ruby("<ruby>空<rb>～</rb><rt>そら</rt></ruby>の<ruby><rb>海</rb><rt>うみ</rt></ruby>"), "空～の海")

    def test_wrap(self):
        long = "今天的训练就到这里，大家辛苦了，回去以后记得好好休息，明天早上九点在事务所集合。"
        out = wrap(long).split("\n")
        self.assertLessEqual(len(out), 3)
        self.assertEqual("".join(out), long)
        for x in out:
            self.assertLessEqual(width(x), 18)
            self.assertNotIn(x[0], "，。")
        self.assertEqual(wrap("短句\n停顿"), "短句\n停顿")
        self.assertEqual(wrap("啊，队长，让你特地跑一\n趟，真是不好意思"), "啊，队长，让你特地\n跑一趟，真是不好意思")      # 不拆词
        self.assertIn("<var>名字</var>", wrap("啊" * 17 + "<var>名字</var>" + "哦" * 10))


class Lint(unittest.TestCase):
    def errors(self, ja, zh, ctx="m:system_message:00000001"):
        return lint.check(zh, sig(ja, lint.is_scenario(ctx)), ctx, ja)[0]

    def test_good(self):
        self.assertEqual(self.errors("{0}回<color=#ff0000>回復</color>‰", "恢复<color=#ff0000>{0}次</color>‰"), [])

    def test_bad(self):
        for ja, zh, word in [("{0}回", "次", "占位符"), ("{0:00}分", "{0}分", "占位符"), ("<color={1}>赤</color>", "<color={1}>红", "没有成对"),
                             ("攻撃", "こうげき", "假名"), ("攻撃", "攻撃", "字形"), ("火", " ", "空的"), ("{0}回", "{0}次}", "花括号"),
                             ("[['回数','∞'],['時間','30秒']]", "[['次数','∞','时间','30秒']]", "占位符"), ("種¶", "种", "占位符")]:
            self.assertTrue(any(word in e for e in self.errors(ja, zh)), (ja, zh, self.errors(ja, zh)))

    def test_scenario(self):
        self.assertTrue(any("少了 \\@" in e for e in self.errors("はい\\@", "好的", "s:a:1")))
        self.assertTrue(any("太长" in e for e in self.errors("はい\\@", "好" * 19 + "\\@", "s:a:1")))
        self.assertTrue(any("行数" in e for e in self.errors("はい\\@", "一\\n二\\n三\\n四\\@", "s:a:1")))


class MemoryTest(unittest.TestCase):
    def test_template(self):
        self.assertEqual(memory.template("攻撃力が 25%上昇（{0}回）Mk2"), ("攻撃力が {#1}%上昇（{0}回）Mk2", ["25"]))
        self.assertEqual(memory.zh_template(["25", "10"], "10秒内提升25%"), "{#2}秒内提升{#1}%")
        self.assertIsNone(memory.zh_template(["2"], "提升两次"))
        self.assertIsNone(memory.zh_template(["1", "1", "2"], "2个1再1"))

    def test_compose(self):
        m = memory.Memory({})
        m.add("攻撃力が 25%上昇する", "攻击力提升25%")
        m.add("【花子 専用】", "【花子 专用】")
        self.assertEqual(m.compose("【花子 専用】\n攻撃力が 40%上昇する\n★"), "【花子 专用】\n攻击力提升40%\n★")
        self.assertIsNone(m.compose("【花子 専用】\n知らない行"))

    def test_blocks(self):
        cut = memory.blocks(["A。\n長い文の\n続きです。\nB。", "A。\n別の行。\nB。"])
        self.assertEqual(cut(["A。", "長い文の", "続きです。", "B。"]), ["A。", "長い文の\n続きです。", "B。"])


def make_table(name, rows):
    """按游戏的格式拼一张只有 id、jp 两列的表。"""
    pool, offs = bytearray(3), {}
    for s in [x for r in rows.items() for x in r]:
        offs.setdefault(s, len(pool))
        if offs[s] == len(pool):
            pool += struct.pack("<H", len(s.encode())) + s.encode()
    names = lambda xs: zlib.compress(b"".join(bytes([len(x.encode())]) + x.encode() for x in xs))
    ref = lambda s: msgpack.ExtType(1, struct.pack("<H", offs[s]))
    cols = sorted(["id", "jp"], key=crc32)
    keys = sorted(rows, key=crc32)
    data = [msgpack.packb([ref(k if c == "id" else rows[k]) for c in cols]) for k in keys]
    return Table(name, msgpack.packb([names(rows), names(["id", "jp"]), [crc32(k) for k in keys], [crc32(c) for c in cols], data,
                                      msgpack.packb([msgpack.ExtType(99, lz4.block.compress(bytes(pool), store_size=False))])]))


class Formats(unittest.TestCase):
    def test_table(self):
        rows = {"MSG_Ａ_1": "一つ目\n二行目", "MSG_B": "二つ目"}
        t = make_table("x_message.json", rows)
        self.assertEqual([(k, r["jp"]) for k, _, r in t.rows()], list(rows.items()))
        self.assertEqual(set(t.strings()), set(rows) | set(rows.values()))
        self.assertEqual(crc32("Ａ"), zlib.crc32(b"\x21"))      # 全角字符只取低 8 位

    def test_bundle_mask(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "alicegear/alice_main_Data").mkdir(parents=True)
            head = b"UnityFS\0\0\0\0\x085.x.x\x002022.3.1f1\0"
            (d / "alicegear/alice_main_Data/data.unity3d").write_bytes(head + bytes(64))
            game = Game(d / "alicegear", d)
            key = bytes(range(50, 66))

            def store(name, header):
                n = len(header) + 8 + 300
                plain = header + struct.pack(">q", n) + bytes(i & 255 for i in range(300))
                enc = bytearray(plain)
                for p in range(8, 136):
                    enc[p] ^= key[(p + n) & 15]
                path = d / (__import__("hashlib").md5(name.encode("utf-16-le")).hexdigest() + ".unity3d")
                path.write_bytes(b"CRC32".ljust(32, b"0") + enc)
                return path, plain
            store("globalAssets", head)
            path, plain = store("other", b"UnityFS\0\0\0\0\x065.x.x\x002018.4.36f1\0")
            self.assertEqual(game.read_bundle(path), plain)

    def test_decode_table(self):
        key, iv = b"k" * 32, b"i" * 16
        text = '{"message": {"a:0": {"jp": "テスト"}}}'
        enc = __import__("base64").b64encode(AES.new(key, AES.MODE_CBC, iv).encrypt(pad(text.encode(), 16))).decode()
        self.assertEqual(decode_table(enc, (key, iv)), text)
        self.assertEqual(decode_table(text, None), text)

    def test_dotnet(self):
        dll = Path(os.environ.get("WINDIR", "")) / "Microsoft.NET/Framework64/v4.0.30319/System.dll"
        if not dll.exists():
            self.skipTest("没有可用的程序集")
        a = Assembly(dll.read_bytes())
        self.assertIn("System.Uri", {f"{a._name(t[2])}.{a._name(t[1])}" for t in a._table(2)})
        found = list(a.literals_in({"System.Uri::GetException"}))
        self.assertTrue(found and all(w == "System.Uri::GetException" for w, _ in found))


def script(name, consts, funcs, code):
    """拼一段最小的脚本字节码。"""
    s = lambda x: struct.pack("<i", len(x.encode())) + x.encode()
    parts = [b"".join(map(s, consts)), b"".join(struct.pack("<11B", op, ty, ref, *struct.pack("<q", v)) for op, ty, ref, v in code),
             b"".join(b"\0" + s(f"{name}:{f}@@{n}") + struct.pack("<iB", -1, n) for f, n in funcs), s(name)]
    at, pos = [], 12 + 80
    for p in parts:
        at.append(pos)
        pos += len(p)
    head = [at[0], len(consts), at[1], len(parts[1]), at[2], len(funcs), 0, 0, 0, 0, 0, 0, 0, 0, at[3], len(name.encode()), 0, 0, 0, 0]
    return struct.pack("<3i", kite.MAGIC, pos, 100) + struct.pack("<20i", *head) + b"".join(parts)


class Kite(unittest.TestCase):
    def test_speaker_choice_const(self):
        num = lambda v: (1, 1, 0, v)
        const = lambda i: (1, 3, 0, i)
        msg = lambda i: (1, 3, 0, 2 << 48 | i)

        def call(f, *args):
            return [num(0), *args, num(len(args)), (19, 0, 0, f), (2, 1, 0, len(args) + 4)]
        code = (call(0, const(0)) + [(26, 1, 0, 2 << 48 | 0)] + call(1, msg(1), num(1)) + call(1, msg(2), num(1)) + call(2)
                + call(3, num(0), const(1)))
        raw = {"demo": script("demo", ["chara_1", "喫茶店"],
                              [("msgSetStoryteller", 1), ("addSelectCommand", 2), ("showSelectCommand", 0), ("playEffectiveTitle", 2)], code)}
        uses, consts = kite.analyse(kite.Library(raw, {"demo": {0: "はい", 1: "行く", 2: "行かない"}}), "demo")
        self.assertEqual(uses["demo", 0], ("dialogue", "chara_1", ""))
        self.assertEqual([uses["demo", i][0::2] for i in (1, 2)], [("choice", "1-1"), ("choice", "1-2")])
        self.assertEqual(consts, {"喫茶店": "title"})


class Pack(unittest.TestCase):
    def test_roundtrip(self):
        texts = {xxh(f"文{i}"): f"译文{i}\n\\@" for i in range(300)}
        data = pack.build(texts, {"s:a:1": "特例"}, ["m:x:00000001"])
        r = pack.Reader(data)
        self.assertTrue(all(r.find(h) == zh for h, zh in texts.items()))
        self.assertIsNone(r.find(xxh("没有")))
        self.assertEqual((r.overrides, r.denylist), ({"s:a:1": "特例"}, ["m:x:00000001"]))
        self.assertEqual(data, pack.build(dict(reversed(texts.items())), {"s:a:1": "特例"}, ["m:x:00000001"]))

    def test_plugin_fixture(self):
        f = FIXTURES / "zh.pack"
        if f.exists():
            self.assertEqual(pack.Reader(f.read_bytes()).find(xxh("テスト")), "测试")


class Diff(unittest.TestCase):
    def test_compare(self):
        old = ["一行目", "二行目", "三行目"]
        done = {xxh(s): {"h": xxh(s), "zh": "译" + s[0], "ctx": f"s:a:{i}"} for i, s in enumerate(old)}
        new = ["挿入", "一行目", "二行目を変更", "四行目"]      # 前面插了一句，序号整体后移
        texts = {xxh(s): s for s in new}
        uses = [{"ctx": f"s:a:{i}", "h": xxh(s)} for i, s in enumerate(new)]
        rows = diff.compare(texts, {h: "story" for h in texts}, uses, done)
        got = {(r["status"], r.get("ja") or r["old_zh"]) for r in rows}
        self.assertEqual({x for x in got if x[0] == "消失"}, {("消失", "译二"), ("消失", "译三")})
        self.assertIn(("改动", "二行目を変更"), got)
        self.assertIn(("新增", "挿入"), got)
        self.assertNotIn("一行目", {ja for _, ja in got})


class Pipeline(unittest.TestCase):
    """切批次 → 译 → 合并 → 检查 → 打包，在临时目录里走一遍。"""

    def run_tool(self, *args, code=0):
        p = subprocess.run([sys.executable, str(TOOLS / "l10n.py"), *args], capture_output=True, text=True, encoding="utf-8",
                           env={**os.environ, "AGZH_ROOT": str(self.root)})
        self.assertEqual(p.returncode, code, p.stdout + p.stderr)
        return p.stdout

    def test_all(self):
        with tempfile.TemporaryDirectory() as d:
            self.root = Path(d)
            rows = [("m:skill_message:00000001", "skill", "SKILL_MSG_DESC_A_1", "", "攻撃力が 25%上昇する。\n出撃毎に1回"),
                    ("m:skill_message:00000002", "skill", "SKILL_MSG_DESC_A_2", "", "攻撃力が 40%上昇する。\n出撃毎に1回"),
                    ("s:story_001001001N:0", "story", "dialogue", "山田 花子", "    こんにちは\\n    隊長\\@\\n    "),
                    ("s:story_001001001N:1", "story", "choice", "", "行く"),
                    ("s:event_00001_01:5", "event", "dialogue", "山田 花子", "こんにちは\\n隊長\\@")]
            uses = [{"ctx": c, "h": xxh(ja), "cat": cat, "kind": k, "who": w} for c, cat, k, w, ja in rows]
            write_tsv(self.root / "extracted/uses.tsv", ["ctx", "h", "cat", "kind", "who", "branch"], uses)
            write_tsv(self.root / "extracted/texts.tsv", ["h", "ja", "cat"], [{"h": xxh(r[4]), "ja": r[4], "cat": r[1]} for r in rows])
            write_tsv(self.root / "translations/glossary.tsv", ["ja", "zh", "kind", "note"], [{"ja": "山田 花子", "zh": "山田 小花"}])
            self.assertIn("写出 2 个批次", self.run_tool("batch", "make"))
            self.assertIn("写出 0 个批次", self.run_tool("batch", "make"))       # 没合并的不会重复切
            folder = self.root / "extracted/batches"
            skill = json.loads((folder / "skill-0001.json").read_text(encoding="utf-8"))
            self.assertEqual([i[2] for i in skill["items"]], ["攻撃力が 25%上昇する。", "出撃毎に1回"])
            story = json.loads((folder / "story-0001.json").read_text(encoding="utf-8"))
            self.assertEqual(story["glossary"], {"山田 花子": "山田 小花"})
            self.assertEqual([i[0] for i in story["items"]], [0, 1, 2])

            out = lambda name, v: (folder / f"{name}.out.json").write_text(json.dumps(v, ensure_ascii=False), encoding="utf-8")
            out("skill-0001", {"1": "攻击力提升25%。", "2": "每次出击1次"})
            out("story-0001", {"1": "你好，队长", "2": "いく"})
            self.assertIn("退回 1 条", self.run_tool("batch", "merge"))
            again = json.loads((folder / "story-0001r.json").read_text(encoding="utf-8"))
            self.assertIn("假名", again["items"][0][4])
            out("story-0001r", {"1": "出发"})
            self.run_tool("batch", "merge")

            zh = {r["ctx"]: r["zh"] for p in (self.root / "translations").rglob("*.tsv") if p.name not in ("segments.tsv", "glossary.tsv")
                  for r in read_tsv(p)}
            self.assertEqual(zh["m:skill_message:00000002"], "攻击力提升40%。\n每次出击1次")
            self.assertEqual(zh["s:story_001001001N:0"], "    你好，队长\\@\\n    ")
            self.assertEqual(zh["s:event_00001_01:5"], "你好，队长\\@")
            self.assertEqual(zh["s:story_001001001N:1"], "出发")
            self.assertIn("错误 0", self.run_tool("lint"))
            self.assertIn("100.0%", self.run_tool("status"))
            self.run_tool("diff")
            self.run_tool("pack")
            r = pack.Reader((self.root / "dist/zh.pack").read_bytes())
            self.assertEqual(r.find(xxh("行く")), "出发")

            broken = {"h": xxh("残り {0} 回"), "sig": "{0} 4x1", "zh": "剩余次数", "ctx": "m:a_message:00000001"}
            write_tsv(self.root / "translations/master/a_message.tsv", ["h", "sig", "zh", "ctx"], [broken])
            self.assertIn("a_message.tsv", self.run_tool("pack", code=1))

    def test_prefab_list_only_grows(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(extract, "TRANS", Path(d)):
            extract.remember_prefabs([{"h": "b", "ctx": "p:B/1"}, {"h": "b", "ctx": "p:B/2"}, {"h": "x", "ctx": "m:t:1"}])
            extract.remember_prefabs([{"h": "a", "ctx": "p:A"}])
            self.assertEqual(list(read_tsv(Path(d) / "prefab.tsv")), [{"h": "a", "ctx": "p:A"}, {"h": "b", "ctx": "p:B/1"}])

    def test_same_name_as_special_file(self):
        with tempfile.TemporaryDirectory() as d:
            write_tsv(Path(d) / "prefab.tsv", ["h", "ctx"], [{"h": "a", "ctx": "p:A"}])
            write_tsv(Path(d) / "ui/prefab.tsv", ["h", "sig", "zh", "ctx"], [{"h": "a", "sig": "1x1", "zh": "甲", "ctx": "p:A"}])
            self.assertEqual([r["zh"] for r in load_translations(Path(d)).values()], ["甲"])

    def test_file_for(self):
        self.assertEqual(file_for("m:voice_gallery_actress_message_001_01:00000000", "voice"), "voice/001_01.tsv")
        self.assertEqual(file_for("s:event_re00021_01:3", "event"), "scenario/event/event_re00021.tsv")
        self.assertEqual(file_for("s:story_001002003N:3", "story"), "scenario/story/story_001002.tsv")


if __name__ == "__main__":
    unittest.main()
