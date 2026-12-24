"""端到端：译文文件 → pack 打包 → 插件自己的代码读出来查。要先编译 src/Plugin.Tests，没编译就跳过。"""
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

from agzh.hooks import EXE, write_expect
from agzh.store import FIELDS, write_tsv
from agzh.text import sig, xxh

FONT = TOOLS.parent / "dist/zhfont.pack"


@unittest.skipUnless(EXE.exists() and sys.platform == "win32", "没有编译 src/Plugin.Tests")
class Plugin(unittest.TestCase):
    def run_plugin(self, *args):
        r = subprocess.run([str(EXE), *map(str, args)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = r.stdout.decode("utf-8", "replace")
        self.assertEqual(r.returncode, 0, out)
        return out

    def test_pack(self):
        rnd = random.Random(7)
        zh = {
            "テスト": "测试", "改行\nあり\t終": "换行\n有\t完", "台詞\\nです\\@\\n    ": "台词\\n在此\\@\\n    ", "円\\": "圆\\",
            "攻撃 {0:#,0}%": "攻击 {0:#,0}%", "<color=#ff0000ff>赤</color>い": "<color=#ff0000ff>红</color>的",
            "[['回数','∞']]": "[['次数','∞']]", "𠮷野😀家です": "𠮷野😀家", "‰¤§℡¶∂の": "‰¤§℡¶∂", "長" * 5000 + "い": "长" * 5000,
            "同じ": "普通", "消さない": "不该出现", "名前": "名字",
        }
        for i in range(3000):
            zh["".join(rnd.choices("あいうえおカキクケコ漢字中文ABC{}\\\n", k=rnd.randint(1, 60))) + f"の{i}"] = f"译文{i}" + "\n" * (i % 3)
        overrides = [("m:system_message:0000002a", "表里的特例"), ("s:story_test:7", "剧情\\n特例"), ("p:Win/Root/Text", "界面特例"),
                     (f"c:script_a:{xxh('同じ')}", "常量特例")]
        deny = ["m:webview_message:4f224c52", "s:story_test:8", "l:A.B+C::d"]
        expect = [("", ja, z) for ja, z in zh.items()] + [
            ("m:system_message:0000002a", "同じ", "表里的特例"), ("m:other_message:0000002a", "同じ", "普通"),
            ("s:story_test:7", "同じ", "剧情\\n特例"), ("s:story_test:8", "消さない", ""), ("s:story_test:9", "同じ", "普通"),
            ("m:webview_message:4f224c52", "同じ", ""), ("l:A.B+C::d", "同じ", ""), ("p:Scene/Win/Root/Text", "同じ", "界面特例"),
            ("c:script_a", "同じ", "常量特例"), ("c:script_a", "名前", "名字"), ("c:script_b", "同じ", "普通"),
            ("", "載っていない", ""), ("", "已经是中文", ""), ("", "gacha:", ""), ("", "sessionId={0}", ""),
        ]
        with tempfile.TemporaryDirectory() as d:
            t = Path(d) / "translations"
            rows = [{"h": xxh(ja), "sig": sig(ja, False), "zh": z, "ctx": "m:test_message:%08x" % i} for i, (ja, z) in enumerate(zh.items())]
            write_tsv(t / "master/a.tsv", FIELDS, rows[:100])
            write_tsv(t / "scenario/b.tsv", FIELDS, rows[100:])
            write_tsv(t / "overrides.tsv", ["ctx", "zh", "note"], ({"ctx": c, "zh": z} for c, z in overrides))
            write_tsv(t / "denylist.tsv", ["ctx", "note"], ({"ctx": c, "note": "说明"} for c in deny))
            write_tsv(t / "prefab.tsv", ["h", "ctx"], [{"h": xxh("テスト"), "ctx": "p:A/B"}, {"h": xxh("没有译文の"), "ctx": "p:A/C"}])
            subprocess.run([sys.executable, str(TOOLS / "l10n.py"), "pack"], check=True, stdout=subprocess.DEVNULL, env={**os.environ, "AGZH_ROOT": d})
            write_expect(Path(d) / "expect.tsv", expect)
            out = self.run_plugin("--text", Path(d) / "dist/zh.pack", Path(d) / "expect.tsv")
        self.assertIn(f"zh.pack：{len(zh)} 条，对照 {len(expect)} 条", out)

    @unittest.skipUnless(FONT.exists(), "没有 dist/zhfont.pack")
    def test_font(self):
        self.assertIn("common_font_1", self.run_plugin("--font", FONT))


if __name__ == "__main__":
    unittest.main()
