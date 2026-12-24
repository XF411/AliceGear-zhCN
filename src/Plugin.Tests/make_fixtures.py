"""用 Python 按 docs/design.md 的格式生成测试数据，验证插件和打包工具读写一致。需要 pip install xxhash。

    python make_fixtures.py

文字都是随手编的，不含游戏原文。
"""
import gzip, os, random, struct, xxhash

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
h64 = lambda s: xxhash.xxh64(s.encode("utf-8")).intdigest()
short = lambda s: struct.pack("<H", len(s.encode("utf-8"))) + s.encode("utf-8")
long_ = lambda s: struct.pack("<I", len(s.encode("utf-8"))) + s.encode("utf-8")


def write(name, data):
    with open(os.path.join(HERE, name), "wb") as f:
        f.write(data)


def vectors():
    rnd = random.Random(1)
    pools = ["abc XYZ019{}\\@", "あいうアイウ漢字日本語", "简体中文，。！", "é€‰¤§", "😀𠮷\n\t"]
    lines = []
    for n in list(range(0, 100)) + [128, 255, 256, 1000, 5000]:
        s = "".join(rnd.choice(rnd.choice(pools)) for _ in range(n))
        lines.append(f"{h64(s):016x}\t{s.encode('utf-8').hex()}")
    write("xxh64.tsv", "\n".join(lines).encode())


def text_pack():
    zh = {"テスト": "测试", "攻撃力 {0}": "攻击力 {0}", "こんにちは、\\n世界\\@": "你好，\\n世界\\@", "公園": "公园", "空の訳": "",
          "消さない": "不该出现", "特例": "普通译法", "{0}月{1}日({2})": "{0}月{1}日（周{2}）", "火": "火", "水": "水"}
    zh.update({f"例文{i}": f"例句{i}" for i in range(500)})
    items = sorted((h64(k), v.encode("utf-8")) for k, v in zh.items())
    out = b"AGZH" + struct.pack("<II", 1, len(items)) + b"".join(struct.pack("<Q", h) for h, _ in items)
    pos, offs = 0, [0]
    for _, b in items:
        pos += len(b); offs.append(pos)
    out += struct.pack(f"<{len(offs)}I", *offs) + b"".join(b for _, b in items)
    day = "l:Common.FollowWin.PrivateMessageElemInfo::getDayOfWeekString"
    over = {"m:system_message:0000002a": "特别译法", f"{day}:{h64('火'):016x}": "二", f"{day}:{h64('水'):016x}": "三",
            "p:Win/Root/Text": "只在这里"}
    out += struct.pack("<I", len(over)) + b"".join(short(k) + long_(v) for k, v in over.items())
    deny = ["s:story_test:7", "c:script_a"]
    out += struct.pack("<I", len(deny)) + b"".join(short(k) for k in deny)
    out += struct.pack("<I2Q", 2, *sorted(map(h64, ["テスト", "特例"])))      # 预制体文字
    write("zh.pack", gzip.compress(out, mtime=0))
    write("broken.pack", gzip.compress(out[: len(out) // 2], mtime=0))


def font_pack():
    size = 64  # 真包是 4096
    out = b"AGZF" + struct.pack("<III", 1, size, 2)
    for name, base in (("common_font_0", 32), ("common_font_1", 40)):
        glyphs = [(ord("国"), 32, 1, 31, -37, -7, base, 0, 30, 30), (ord("败"), 32, 2, 30, -36, -8, 0, 33, 28, 28)]
        out += short(name) + struct.pack("<I", len(glyphs)) + b"".join(struct.pack("<I5h4H", *g) for g in glyphs)
        out += bytes((x + y) & 255 for y in range(size) for x in range(size))
    write("zhfont.pack", gzip.compress(out, mtime=0))


os.makedirs(HERE, exist_ok=True)
vectors(); text_pack(); font_pack()
