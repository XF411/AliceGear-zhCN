"""主数据表：6 元素 msgpack 数组（行键、列名、两组 CRC、行数据、字符串池）。"""
import zlib

import lz4.block
import msgpack

BUNDLE = "binaryTableV2Assets"


def crc32(s):
    """游戏的 CRC32 只取每个字符的低 8 位，不是 UTF-8。键名里有全角字符时差别很大。"""
    return zlib.crc32(bytes(ord(c) & 0xFF for c in s)) if s else 0


def _names(blob):
    b, out, i = zlib.decompress(blob) if blob else b"", [], 0
    while i < len(b):
        out.append(b[i + 1:i + 1 + b[i]].decode("utf-8"))
        i += 1 + b[i]
    return out


def _pool(blob):
    parts = []
    for data in msgpack.unpackb(blob, raw=True, ext_hook=lambda code, d: d) if blob else ():
        size = max(4096, len(data) * 4)
        while True:
            try:
                parts.append(lz4.block.decompress(data, uncompressed_size=size))
                break
            except lz4.block.LZ4BlockError:
                size *= 4
                if size > 1 << 28:
                    raise
    return b"".join(parts)


class Offset(int):
    """字符串单元格：池内偏移"""


class Table:
    def __init__(self, name, raw):
        self.name = name.removesuffix(".json")
        keys, cols, self.row_crc, col_crc, self._rows, pool = msgpack.unpackb(raw, raw=True)
        self.keys, self.cols, self.pool = _names(keys), _names(cols), _pool(pool)
        by_crc = {crc32(c): c for c in self.cols}
        self.order = [by_crc[h] for h in col_crc]   # 与行内数组同序

    def _value(self, v):
        if isinstance(v, Offset):
            n = int.from_bytes(self.pool[v:v + 2], "little")
            return self.pool[v + 2:v + 2 + n].decode("utf-8")
        return [self._value(x) for x in v] if isinstance(v, list) else v

    def strings(self):
        """按顺序走完字符串池。"""
        i, p = 3, self.pool
        while i < len(p):
            n = int.from_bytes(p[i:i + 2], "little")
            yield p[i + 2:i + 2 + n].decode("utf-8")
            i += 2 + n

    def rows(self):
        """按原表顺序给出 (行键, 行键 CRC, {列: 值})。"""
        index = {h: i for i, h in enumerate(self.row_crc)}
        for k in self.keys:
            h = crc32(k)
            cells = msgpack.unpackb(self._rows[index[h]], raw=True, ext_hook=lambda code, d: Offset.from_bytes(d, "little"))
            yield k, h, {c: self._value(v) for c, v in zip(self.order, cells)}
