"""从 .NET 程序集里取字符串字面量。只解析用得到的几张元数据表（ECMA-335 II.22～24），不依赖别的库。"""
import re
import struct

# 每张表的列：2/4 定长；S/G/B 字符串、GUID、Blob 堆；小写是“编码索引”；@xx 是指向 xx 号表的索引
SCHEMA = """2SGGG|rSS|4SSt@04@06|@04|2SB|@06|422SB@08|@08|22S|@02t|pSB|2cB|ayB|fB|2dB|24@02|4@04|B|@02@14|@14|2St|@02@17|@17|2SB
|2@06s|@02mm|S|B|2wS@1A|4@04|44|4|422224BSS|4|444|22224BSSB|4@23|444@23|4SB|44SSi|44Si|@02@02""".replace("\n", "").split("|")
CODED = {"t": (2, "02 01 1B"), "r": (2, "00 1A 23 01"), "p": (3, "02 01 1A 06 1B"), "c": (2, "04 08 17"),
         "a": (5, "06 04 01 02 08 09 0A 00 0E 17 14 11 1A 1B 20 23 26 27 28 2A 2C 2B"), "y": (3, "06 0A"), "f": (1, "04 08"),
         "d": (2, "02 06 20"), "s": (1, "14 17"), "m": (1, "06 0A"), "w": (1, "04 06"), "i": (2, "26 23 27")}
TYPEDEF, METHODDEF, NESTED = 0x02, 0x06, 0x29


class Assembly:
    def __init__(self, data):
        self.data = data
        root = data.index(b"BSJB")
        p = root + 16 + struct.unpack_from("<I", data, root + 12)[0]
        streams = {}
        for _ in range(struct.unpack_from("<H", data, p + 2)[0]):
            off, size = struct.unpack_from("<II", data, p + 4)
            end = data.index(b"\0", p + 12)
            streams[data[p + 12:end].decode()] = root + off, size
            p += 8 + ((end - p - 12) // 4 + 1) * 4
        self.us, self.us_size = streams["#US"]
        self.names, self.tables_at = streams["#Strings"][0], streams["#~"][0]

    def _user_string(self, i):
        """返回 (字符串, 下一项的位置)。"""
        b = self.data[i]
        if b < 0x80:
            n, i = b, i + 1
        elif b < 0xC0:
            n, i = (b & 0x3F) << 8 | self.data[i + 1], i + 2
        else:
            n, i = int.from_bytes(self.data[i:i + 4], "big") & 0x1FFFFFFF, i + 4
        return self.data[i:i + max(n - 1, 0)].decode("utf-16-le", "surrogatepass"), i + n

    def strings(self):
        """程序集里的全部字符串字面量。"""
        i, stop = self.us + 1, self.us + self.us_size
        while i < stop:
            s, i = self._user_string(i)
            if s:
                yield s

    def _table(self, number):
        """某张表的全部行，每行是整数元组。"""
        d, p = self.data, self.tables_at
        heaps, valid = d[p + 6], struct.unpack_from("<Q", d, p + 8)[0]
        present = [i for i in range(64) if valid >> i & 1]
        rows = dict(zip(present, struct.unpack_from(f"<{len(present)}I", d, p + 24)))
        heap = {"S": heaps & 1, "G": heaps & 2, "B": heaps & 4}

        def fmt(col):
            if col in "24":
                return "H" if col == "2" else "I"
            if col in heap:
                return "I" if heap[col] else "H"
            bits, targets = CODED[col] if col in CODED else (0, col[1:])
            return "I" if max(rows.get(int(t, 16), 0) for t in targets.split()) >= 1 << 16 - bits else "H"

        p += 24 + 4 * len(present)
        for i in present:
            row = struct.Struct("<" + "".join(map(fmt, re.findall(r"@..|.", SCHEMA[i]))))
            if i == number:
                return list(row.iter_unpack(d[p:p + row.size * rows[i]]))
            p += row.size * rows[i]
        return []

    def _name(self, i):
        return self.data[self.names + i:self.data.index(b"\0", self.names + i)].decode()

    def _offset(self, rva):
        d = self.data
        pe = struct.unpack_from("<I", d, 0x3C)[0]
        count, opt = struct.unpack_from("<H", d, pe + 6)[0], struct.unpack_from("<H", d, pe + 20)[0]
        for i in range(count):
            size, va, raw_size, raw = struct.unpack_from("<4I", d, pe + 24 + opt + 40 * i + 8)
            if va <= rva < va + max(size, raw_size):
                return rva - va + raw
        raise ValueError("RVA 不在任何节里")

    def _literals(self, rva):
        p, d = self._offset(rva), self.data
        size, skip = (d[p] >> 2, 1) if d[p] & 3 == 2 else (struct.unpack_from("<I", d, p + 4)[0], 12)
        for m in re.finditer(rb"\x72(...)\x70", d[p + skip:p + skip + size], re.S):     # ldstr + #US 记号
            yield self._user_string(self.us + int.from_bytes(m.group(1), "little"))[0]

    def literals_in(self, wanted):
        """wanted 是 {类型::方法}，嵌套类用 +。连同方法里的匿名函数，给出 (类型::方法, 字面量)。"""
        types, methods = self._table(TYPEDEF), self._table(METHODDEF)
        outer = dict(self._table(NESTED))
        name = [self._name(t[1]) for t in types]

        def full(i):
            if i + 1 in outer:
                return f"{full(outer[i + 1] - 1)}+{name[i]}"
            return f"{self._name(types[i][2])}.{name[i]}".lstrip(".")

        short = {re.split(r"[.+]", w.split("::")[0])[-1] for w in wanted}
        for i, t in enumerate(types):
            owner, lent = i, None
            if name[i][0] == "<" and i + 1 in outer:       # 匿名函数、迭代器编译出的嵌套类
                owner, lent = outer[i + 1] - 1, re.match(r"<(\w*)>", name[i])
            if name[owner] not in short:
                continue
            stop = types[i + 1][5] if i + 1 < len(types) else len(methods) + 1
            for m in methods[t[5] - 1:stop - 1]:
                own = self._name(m[3])
                inner = re.match(r"<(\w+)>", own)
                where = f"{full(owner)}::{inner.group(1) if inner else lent and lent.group(1) or own}"
                if where in wanted and m[0]:
                    yield where, None               # 方法本身找到了
                    for s in self._literals(m[0]):
                        yield where, s
