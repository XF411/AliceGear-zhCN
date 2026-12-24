"""python -m unittest discover fonts。有 dist/zhfont.pack 时连成品一起检查。"""
import gzip
import struct
import unittest
from pathlib import Path

import numpy as np

import build_font as bf

PACK = Path(__file__).resolve().parent.parent / "dist" / "zhfont.pack"


def read_pack(data):
    """返回 {字体名: (字形列表, 自下而上的图集)}。"""
    magic, version, side, count = struct.unpack_from("<4s3I", data)
    assert (magic, version, side) == (b"AGZF", 1, bf.ATLAS)
    pos, fonts = 16, {}
    for _ in range(count):
        n, = struct.unpack_from("<H", data, pos)
        name = data[pos + 2:pos + 2 + n].decode()
        pos += 2 + n
        n, = struct.unpack_from("<I", data, pos)
        pos += 4
        glyphs = [struct.unpack_from("<I5h4H", data, pos + 22 * i) for i in range(n)]
        pos += 22 * n
        fonts[name] = glyphs, np.frombuffer(data, np.uint8, side * side, pos).reshape(side, side)
        pos += side * side
    assert pos == len(data)
    return fonts


class FontTest(unittest.TestCase):
    def check_layout(self, glyphs, atlas):
        used = np.zeros((bf.ATLAS, bf.ATLAS), np.uint8)
        for code, adv, x0, x1, y0, y1, px, py, w, h in glyphs:
            self.assertEqual((x1 - x0, y1 - y0), (w, h), hex(code))
            self.assertTrue(px + w <= bf.ATLAS and py + h <= bf.ATLAS, hex(code))
            used[py:py + h, px:px + w] += 1
        self.assertEqual(used.max(), 1, "字形重叠")
        self.assertFalse(used[:bf.KEEP, :bf.KEEP].any() or atlas[:bf.KEEP, :bf.KEEP].any(), "占了原图集的位置")
        self.assertFalse(atlas[used == 0].any(), "字形框外有像素")

    def test_charset(self):
        chars = set(bf.load_charset())
        gb = {bytes([hi, lo]).decode("gb2312", "ignore") for hi in range(0xB0, 0xF8) for lo in range(0xA1, 0xFF)} - {""}
        self.assertEqual(len(gb), 6763)
        self.assertFalse(gb - chars)
        self.assertLess(max(map(ord, chars)), 0x10000)
        # 假名、ASCII，以及被游戏改画成图标的符号，都用原字体
        keep = set("‰¤§℡¶∂™・ー。，！？") | {chr(c) for c in (*range(0x20, 0x7F), *range(0x3041, 0x30FF))}
        self.assertFalse(chars & keep)

    def test_pack(self):
        rng = np.random.default_rng(1)
        chars = [chr(0x4E00 + i) for i in range(9000)]
        glyphs = [(32, -1, -6, rng.integers(1, 255, rng.integers(20, 36, 2), np.uint8)) for _ in chars]
        (parsed, atlas), = read_pack(bf.header(1) + bf.pack_font("测试", chars, glyphs)).values()
        self.check_layout(parsed, atlas)
        for ch, (adv, x0, y1, img), g in zip(chars, glyphs, parsed):
            self.assertEqual((g[0], g[1], g[2], g[5]), (ord(ch), adv, x0, y1))
            self.assertTrue((atlas[g[7]:g[7] + g[9], g[6]:g[6] + g[8]][::-1] == img).all())

    def test_atlas_full(self):
        with self.assertRaises(ValueError):
            bf.place([(40, 40)] * 9000)

    @unittest.skipUnless(PACK.exists(), "还没生成 dist/zhfont.pack")
    def test_built_pack(self):
        fonts = read_pack(gzip.decompress(PACK.read_bytes()))
        self.assertEqual(list(fonts), list(bf.STYLES))
        for glyphs, atlas in fonts.values():
            self.assertEqual([chr(g[0]) for g in glyphs], bf.load_charset())
            self.check_layout(glyphs, atlas)
            for code, adv, x0, x1, y0, y1, px, py, w, h in glyphs:
                img = atlas[py:py + h, px:px + w]
                self.assertFalse(img[[0, -1]].any() or img[:, [0, -1]].any(), f"{chr(code)} 边缘被裁")
                self.assertGreater(img.max(), 128, chr(code))
                if 0x3400 <= code <= 0xFAFF:
                    self.assertEqual(adv, 32, chr(code))
                    self.assertTrue(-2 <= x0 and x1 <= 34 and -41 <= y0 and y1 <= -5, (chr(code), x0, x1, y0, y1))


if __name__ == "__main__":
    unittest.main()
