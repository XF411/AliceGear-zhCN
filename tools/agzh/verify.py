"""verify：核对“离线提取的字符串”和“插件在挂点拿到的字符串”逐字节一致。

默认核对主数据：直接调用游戏自带的读表库 appplugin.dll（getJp 最终取字符串用的就是它），
把每张消息表的每一行读一遍，和 tables.py 解出来的比。只加载这个库，不启动游戏。
--runtime 文件：核对插件诊断日志（每行 ctx、h）。m、s、l 类应能在 uses.tsv 里找到同样的一对；
c 类换了主剧本、p 类多了场景路径，只看原文在不在。
"""
import ctypes
import struct
from collections import Counter, defaultdict

from .gamefiles import Game
from .store import load_texts, load_uses
from .tables import BUNDLE, Table, crc32
from .text import unesc

ARRAY, BIN = 6, 8


class Native:
    """读表库的最小封装。对象是 16 字节：u32 类型，之后是 u32 个数和指针。"""

    def __init__(self, path):
        self.lib = ctypes.WinDLL(str(path))
        for name, args in {"prmTblSetup": "pi", "prmTblTable": "pu", "prmTblMapUnpack": "pp",
                           "prmTblMapKeyIdArray": "pp", "prmTblStr": "pp"}.items():
            fn = getattr(self.lib, name)
            fn.restype = ctypes.c_void_p
            fn.argtypes = [{"p": ctypes.c_void_p, "i": ctypes.c_int, "u": ctypes.c_uint32}[a] for a in args]
        self.lib.prmTblRelease.argtypes = [ctypes.c_void_p]
        self.lib.prmTblRelease.restype = None

    @staticmethod
    def array(p):
        kind, size, ptr = struct.unpack("<IIQ", ctypes.string_at(p, 16))
        if kind != ARRAY:
            raise ValueError(f"应是数组，实际类型 {kind}")
        return size, ptr

    def open_map(self, handle, p):
        if struct.unpack("<I", ctypes.string_at(p, 4))[0] == BIN:
            p = self.lib.prmTblMapUnpack(handle, p)
        size, items = self.array(p)
        n, ids = self.array(self.lib.prmTblMapKeyIdArray(handle, p))
        keys = [k for _, k, _ in struct.iter_unpack("<IIQ", ctypes.string_at(ids, 16 * n))]
        return {k: items + 16 * i for i, k in enumerate(keys[:size])}

    def column(self, raw, table, col):
        """{行键 CRC: 该列字符串的原始字节}"""
        buf = ctypes.create_string_buffer(raw, len(raw))
        handle = self.lib.prmTblSetup(ctypes.addressof(buf), len(raw))
        try:
            out, cid = {}, crc32(col)
            for key, p in self.open_map(handle, self.lib.prmTblTable(handle, crc32(table))).items():
                s = self.lib.prmTblStr(handle, self.open_map(handle, p)[cid])
                out[key] = ctypes.string_at(s) if s else b""
            return out
        finally:
            self.lib.prmTblRelease(handle)


def check_native(game):
    native = Native(game.dir / "alice_main_Data/Plugins/x86_64/appplugin.dll")
    tables = rows = bad = 0
    for name, raw in game.text_assets(BUNDLE):
        t = Table(name, raw)
        if "jp" not in t.cols or not t.keys:
            continue
        got = native.column(raw, t.name, "jp")
        tables += 1
        for key, h, r in t.rows():
            rows += 1
            if got.get(h) != r["jp"].encode("utf-8"):
                bad += 1
                if bad <= 10:
                    print("不一致", t.name, key, repr(r["jp"])[:60], got.get(h))
    print(f"读表库核对：{tables} 张表 {rows} 行，不一致 {bad}")
    return bad


def check_runtime(path):
    texts, _ = load_texts()
    known = defaultdict(set)
    for u in load_uses():
        known[u["ctx"]].add(u["h"])
    count, shown = Counter(), 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            ctx, h = map(unesc, (line.rstrip("\n") + "\t").split("\t")[:2])
            if len(h) != 16 or ctx[1:2] != ":":
                continue
            kind = "一致" if h in known.get(ctx, ()) else "原文在、位置不同" if h in texts else \
                "同一位置、哈希不同" if ctx in known else "提取结果里没有"
            count[ctx[:1], kind] += 1
            if kind == "同一位置、哈希不同" and (shown := shown + 1) <= 10:
                print(kind, ctx, h, "应为", *known[ctx])
    for (src, kind), n in sorted(count.items()):
        print(src, kind, n)
    return sum(n for (_, kind), n in count.items() if kind == "同一位置、哈希不同")


def main(args):
    bad = check_runtime(args.runtime) if args.runtime else check_native(Game(args.game, args.cache))
    raise SystemExit(1 if bad else 0)
