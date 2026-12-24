"""pack：把 translations/ 打成插件用的 zh.pack（格式见 docs/design.md）。"""
import bisect
import gzip
import struct
from pathlib import Path

from .store import ROOT, TRANS, load_translations, read_tsv
from .text import marks


def _short(s):
    b = s.encode("utf-8")
    return struct.pack("<H", len(b)) + b


def _hashes(hs):
    return struct.pack(f"<{len(hs)}Q", *hs)


def build(texts, overrides, denylist, prefab=()):
    """texts: {16 位哈希: 译文}，overrides: {ctx: 译文}，denylist: [ctx]，prefab: [预制体文字的哈希]。
    内容相同则输出逐字节相同。"""
    items = sorted((int(h, 16), zh.encode("utf-8")) for h, zh in texts.items())
    offsets = [0]
    for _, b in items:
        offsets.append(offsets[-1] + len(b))
    out = [b"AGZH", struct.pack("<II", 1, len(items)), _hashes([h for h, _ in items]),
           struct.pack(f"<{len(offsets)}I", *offsets), *(b for _, b in items), struct.pack("<I", len(overrides))]
    for ctx, zh in sorted(overrides.items()):
        b = zh.encode("utf-8")
        out += [_short(ctx), struct.pack("<I", len(b)), b]
    prefab = sorted(int(h, 16) for h in prefab)
    out += [struct.pack("<I", len(denylist)), *map(_short, sorted(denylist)), struct.pack("<I", len(prefab)), _hashes(prefab)]
    return gzip.compress(b"".join(out), mtime=0)


class Reader:
    """按插件的读法读回来，打包后自检和测试用。"""

    def __init__(self, data):
        b = gzip.decompress(data)
        magic, version, n = struct.unpack_from("<4sII", b)
        assert (magic, version) == (b"AGZH", 1)
        self.hashes = struct.unpack_from(f"<{n}Q", b, 12)
        self.offsets = struct.unpack_from(f"<{n + 1}I", b, 12 + 8 * n)
        p = 16 + 12 * n
        self.text = b[p:p + self.offsets[-1]]
        p += self.offsets[-1]

        def take(fmt):
            nonlocal p
            size = struct.unpack_from(fmt, b, p)[0]
            p += struct.calcsize(fmt)
            p += size
            return b[p - size:p].decode("utf-8")

        def number():
            nonlocal p
            p += 4
            return struct.unpack_from("<I", b, p - 4)[0]
        self.overrides = {take("<H"): take("<I") for _ in range(number())}
        self.denylist = [take("<H") for _ in range(number())]
        n = number()
        self.prefab = ["%016x" % h for h in struct.unpack_from(f"<{n}Q", b, p)]
        assert p + 8 * n == len(b)

    def find(self, h):
        i = bisect.bisect_left(self.hashes, int(h, 16))
        if i < len(self.hashes) and self.hashes[i] == int(h, 16):
            return self.text[self.offsets[i]:self.offsets[i + 1]].decode("utf-8")
        return None


def main(args):
    rows = load_translations()
    # 占位符对不上会让游戏的界面流程报错中断，剧情少了 \@ 整句不显示，这样的译文不打包
    bad = [r for r in rows.values() if r["zh"] and marks(r["zh"]) != r["sig"].rpartition(" ")[0]]
    for r in bad[:20]:
        print(f"占位符或标签不一致：{r['file'].relative_to(TRANS).as_posix()} {r['h']} {r['ctx']}")
    if bad:
        raise SystemExit(f"有 {len(bad)} 条译文不能用，没有打包。运行 lint 看详情")
    texts = {h: r["zh"] for h, r in rows.items()}
    overrides = {r["ctx"]: r["zh"] for r in read_tsv(TRANS / "overrides.tsv")}
    denylist = [r["ctx"] for r in read_tsv(TRANS / "denylist.tsv")]
    prefab = [r["h"] for r in read_tsv(TRANS / "prefab.tsv") if r["h"] in texts]
    data = build(texts, overrides, denylist, prefab)
    back = Reader(data)
    if any(back.find(h) != zh for h, zh in texts.items()) or \
            (back.overrides, back.denylist, back.prefab) != (overrides, sorted(denylist), sorted(prefab)):
        raise SystemExit("打包后读回来不一致")
    out = Path(args.out) if args.out else ROOT / "dist/zh.pack"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(f"{out}  译文 {len(texts)}，特例 {len(overrides)}，黑名单 {len(denylist)}，预制体 {len(prefab)}，{len(data) / 1024:.0f} KB")
