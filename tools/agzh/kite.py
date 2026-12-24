"""剧情脚本字节码的只读解析：解出语句，再静态走一遍，得到每条文本的用途、说话人和所在分支。

说话人是静态推断的：条件判断不了时两边都走，少数分支里可能不准，只供翻译参考。
"""
import bisect
import struct
from collections import defaultdict
from dataclasses import dataclass

MAGIC = 34234238
BINARY = {6: "+", 7: "-", 8: "*", 9: "/", 10: "%", 11: "..", 12: "==", 13: "!=", 14: "<", 15: "<=", 16: ">", 17: ">="}

# 会把文字显示出来的脚本函数：名字 -> (第几个参数, 用途)
SINKS = {
    "addSelectCommand": (0, "choice"), "setSelectTitle": (0, "choice_title"),
    "addCustomSelectCommand": (1, "choice"), "setCustomSelectTitle": (1, "choice_title"),
    "msgAddMessageAssign": (1, "dialogue"),
    "addTextSystemMsg": (1, "chat"), "addTextSystemMsgWithWait": (1, "chat"),
    "setTVShowMessage": (2, "telop"), "playEffectiveTitle": (1, "title"), "msgAddVariable": (1, "variable"),
    "minigame_setMsg": (1, "minigame"), "homerun_setupBallSetting": (3, "minigame"),
    "BoatRacing_setNpcAccountMap": (2, "minigame"), "BoatRacing_setRaceTitle": (1, "minigame"),
    "BoatRacing_setPlaceName": (0, "minigame"), "volleyball_setTmpParam": (1, "minigame"),
    "milking_result": (0, "minigame"), "doa_addPhotoFrame": (1, "minigame"),
    "showTutorialText": (0, "tutorial"),
}
PRIORITY = ["dialogue", "choice", "choice_title", "chat", "title", "telop", "tutorial", "variable", "minigame"]
STATE_CALLS = {"msgSetStoryteller", "msgResetSetting", "showSelectCommand"}


@dataclass
class Script:
    name: str
    consts: list
    funcs: list      # (是否本脚本定义, 短名, 入口, 参数个数)
    fibers: list
    imports: list
    gvals: dict
    cvals: dict
    code: list       # (操作, 类型, 引用方式, 值)


@dataclass
class Stmt:
    pc: int
    kind: str
    a: object
    b: object
    fn: tuple


def _int(b, o):
    return struct.unpack_from("<i", b, o)[0]


def _str(b, o):
    n = _int(b, o)
    return b[o + 4:o + 4 + n].decode("utf-8", "replace"), o + 4 + n


def parse(b):
    if _int(b, 0) != MAGIC or _int(b, 8) != 100:
        raise ValueError("不认识的脚本格式")
    h = struct.unpack_from("<20i", b, 12)

    def strings(o, n):
        out = []
        for _ in range(n):
            s, o = _str(b, o)
            out.append(s)
        return out

    def functions(o, n):
        out = []
        for _ in range(n):
            own = b[o] == 1
            name, o = _str(b, o + 1)
            out.append((own, name.split(":", 1)[-1].split("@@")[0], _int(b, o), b[o + 4]))
            o += 5
        return out

    def names(o, n):
        out = {}
        for _ in range(n):
            v = _int(b, o)
            out[v], o = _str(b, o + 4)
        return out

    code = [struct.unpack_from("<BBBq", b, h[2] + 11 * i) for i in range(h[3] // 11)]
    name = b[h[14] + 4:h[14] + 4 + h[15]].decode("utf-8", "replace")
    return Script(name, strings(h[0], h[1]), functions(h[4], h[5]), functions(h[6], h[7]), strings(h[8], h[9]),
                  names(h[10], h[11]), names(h[12], h[13]), code)


# ---------------------------------------------------------------- 还原语句
def _operand(sc, ty, ref, val, argc):
    if ty == 2 and ref == 0:
        return ("n", struct.unpack("<d", struct.pack("<q", val))[0])
    if ty == 3:
        table, i = val >> 48 & 0xFFFF, val & 0xFFFFFFFF
        return ("s", sc.consts[i]) if table == 0 else ("m", i) if table == 2 else ("?", i)
    if ref == 0:
        return ("n", val)
    if ref == 1:
        return ("A", argc + 3 + val) if val < 0 else ("L", val)
    return ("G", (sc.gvals if ref == 2 else sc.cvals).get(val, f"g{val}")) if ref in (2, 3) else ("?", val)


def decompile(sc):
    """按栈机规则线性还原。跳转目标保留字节码位置。"""
    code = sc.code
    bodies = []
    for own, name, start, argc in sc.funcs + sc.fibers:
        if own and start >= 0:
            # 函数体前面是一条跳过它的 jump，目标就是函数末尾
            end = code[start - 1][3] if start and code[start - 1][0] == 24 else len(code)
            bodies.append((start, end, name, argc))
    bodies = sorted(set(bodies))
    out, stack, fn, argc, stop, nxt, skip = [], [], ("main", 0), 0, None, 0, -1

    def pop():
        return stack.pop() if stack else ("?", "空栈")

    for i, (op, ty, ref, val) in enumerate(code):
        if stop is not None and i >= stop:
            fn, argc, stop = ("main", 0), 0, None
        if nxt < len(bodies) and bodies[nxt][0] == i:
            _, stop, name, argc = bodies[nxt]
            fn, stack, nxt = (name, argc), [], nxt + 1
        if i <= skip:
            continue

        def add(kind, a=None, b=None):
            out.append(Stmt(i, kind, a, b, fn))

        if (op == 1 and ty == 1 and ref == 0 and val in (0, 1) and i + 2 < len(code) and code[i + 1][0] == 24
                and code[i + 1][3] == i + 3 and code[i + 2][0] == 1 and len(out) >= 2
                and all(e.kind in ("if", "unless") and e.b == i + 2 for e in out[-2:])):
            right, left = out.pop(), out.pop()      # && 和 || 编译成固定的形状
            stack.append(("op", "&&" if val else "||", left.a, right.a))
            skip = i + 2
        elif op in (1, 3):
            stack.append(_operand(sc, ty, ref, val, argc))
        elif op == 2:
            for _ in range(val):
                e = pop()
                if e[0] == "call":
                    add("call", e)
        elif op == 4:
            r, l = pop(), pop()
            add("assign", l, r)
        elif op == 5:
            add("return", pop())
        elif op in BINARY:
            r, l = pop(), pop()
            stack.append(("op", BINARY[op], l, r))
        elif op in (18, 27):
            add("if" if op == 18 else "unless", pop(), val)
        elif op in (19, 20):
            n = pop()
            n = int(n[1]) if n[0] == "n" else 0
            args = tuple([pop() for _ in range(n)][::-1])
            pop()
            table = sc.funcs if op == 19 else sc.fibers
            name = table[val][1] if val < len(table) else f"f{val}"
            stack.append(("call", name, args))
            stack.extend([("n", 0)] * (n + 3))
        elif op == 24:
            add("jump", val)
        elif op == 26:
            add("msg", val & 0xFFFFFFFF)
        elif op == 28:
            add("eval", pop())
        elif op == 29:
            pop(), pop()
        elif op in (31, 32):
            r, l = pop(), pop()
            stack.append(("?", "elem"))
            if r[0] == "call":
                add("eval", r)
        elif op in (33, 34):
            add("inc" if op == 33 else "dec", stack[-1] if stack else None)
    return out


# ---------------------------------------------------------------- 静态执行
class Str:
    """字符串值，由片段拼成：('m', 脚本, 序号) / ('s', 脚本, 文字) / ('?',)"""

    def __init__(self, *parts):
        self.parts = parts


UNKNOWN = object()


class Library:
    """全部脚本和文本表，按需解析并缓存。"""

    def __init__(self, raw, messages):
        self.raw, self.messages = raw, messages
        self.scripts, self.body, self.own, self._visible, self._relevant = {}, {}, {}, {}, {}

    def load(self, name):
        if name not in self.scripts:
            sc = self.scripts[name] = parse(self.raw[name]) if name in self.raw else None
            if sc:
                body = defaultdict(list)
                for e in decompile(sc):
                    body[e.fn].append(e)
                self.body[name] = body
                self.own[name] = {(f[1], f[3]) for f in sc.funcs + sc.fibers if f[0]}
        return self.scripts[name]

    def visible(self, name):
        """脚本里能调到的脚本函数（含 import 进来的）：(名字, 参数个数) -> 定义它的脚本"""
        if name not in self._visible:
            found, seen = {}, set()

            def go(x):
                if x not in seen and self.load(x):
                    seen.add(x)
                    for k in self.own[x]:
                        found.setdefault(k, x)
                    for y in self.scripts[x].imports:
                        go(y)
            go(name)
            self._visible[name] = found
        return self._visible[name]

    def relevant(self, name, key):
        """函数会不会直接或间接影响说话人、选项或显示文字。"""
        k = (name, key)
        if k not in self._relevant:
            self._relevant[k] = False
            self._relevant[k] = any(e.kind == "msg" or self._touches(name, e.a) or self._touches(name, e.b)
                                    for e in self.body[name].get(key, ()))
        return self._relevant[k]

    def _touches(self, name, e):
        if not isinstance(e, tuple):
            return False
        if e[0] == "op":
            return self._touches(name, e[2]) or self._touches(name, e[3])
        if e[0] != "call":
            return False
        if e[1] in SINKS or e[1] in STATE_CALLS:
            return True
        key = (e[1], len(e[2]))
        target = self.visible(name).get(key)
        return bool(target and self.relevant(target, key)) or any(self._touches(name, x) for x in e[2])


class Frame:
    def __init__(self, script, args, depth, fn, pc=0):
        self.script, self.args, self.depth, self.fn, self.pc = script, list(args), depth, fn, pc
        self.locals, self.ret = {}, None


@dataclass
class Hit:
    kind: str
    value: Str
    teller: object
    fn: str
    pc: int
    sel: int = 0
    opt: int = -1


class Run:
    LIMIT = 400000

    def __init__(self, lib, root):
        self.lib, self.root = lib, root
        self.vars, self.teller, self.hits, self.steps = {}, None, [], 0
        self.sel, self.sel_open, self.opts = 0, False, 0

    def text(self, v):
        if isinstance(v, (int, float)):
            return "%g" % v
        if not isinstance(v, Str) or any(p[0] == "?" for p in v.parts):
            return None
        return "".join(p[2] if p[0] == "s" else self.lib.messages.get(p[1], {}).get(p[2], "") for p in v.parts)

    def truth(self, v):
        if v is UNKNOWN:
            return None
        if isinstance(v, Str):
            t = self.text(v)
            return None if t is None else t != ""
        return bool(v)

    def eval(self, e, fr):
        k = e[0]
        if k == "n":
            return e[1]
        if k in "sm":
            return Str((k, fr.script, e[1]))
        if k == "A":
            return fr.args[e[1]] if 0 <= e[1] < len(fr.args) else UNKNOWN
        if k == "L":
            return fr.locals.get(e[1], UNKNOWN)
        if k == "G":
            return self.vars.get(e[1], UNKNOWN)
        if k == "op":
            return self.binary(e[1], self.eval(e[2], fr), self.eval(e[3], fr))
        return self.call(e, fr) if k == "call" else UNKNOWN

    def binary(self, op, a, b):
        num = isinstance(a, (int, float)) and isinstance(b, (int, float))
        if op == "..":
            def parts(v):
                return v.parts if isinstance(v, Str) else (("?",),) if v is UNKNOWN else (("s", None, "%g" % v),)
            return Str(*parts(a), *parts(b))
        if op in ("==", "!="):
            if num:
                same = a == b
            elif isinstance(a, Str) and isinstance(b, Str):
                x, y = self.text(a), self.text(b)
                if x is None or y is None:
                    return UNKNOWN
                same = x == y
            elif a is UNKNOWN or b is UNKNOWN:
                return UNKNOWN
            else:
                same = False
            return int(same == (op == "=="))
        if op in ("&&", "||"):
            x, y, decisive = self.truth(a), self.truth(b), op == "||"
            if decisive in (x, y):
                return int(decisive)
            return UNKNOWN if None in (x, y) else int(not decisive)
        if not num:
            return UNKNOWN
        if op in "/%" and b == 0:
            return 0
        return {"+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b, "/": lambda: a / b, "%": lambda: a % b,
                "<": lambda: int(a < b), "<=": lambda: int(a <= b), ">": lambda: int(a > b), ">=": lambda: int(a >= b)}[op]()

    def call(self, e, fr):
        name, args = e[1], [self.eval(a, fr) for a in e[2]]
        key = (name, len(args))
        target = self.lib.visible(self.root).get(key) or self.lib.visible(fr.script).get(key)
        if target:
            body = self.lib.body[target].get(key, ())
            if fr.depth >= 10 or self.steps >= self.LIMIT or not (self.lib.relevant(target, key) or len(body) < 40):
                return UNKNOWN
            inner = Frame(target, args, fr.depth + 1, fr.fn, fr.pc)
            self.run(body, inner)
            return UNKNOWN if inner.ret is None else inner.ret
        if name == "msgSetStoryteller" and args:
            self.teller = args[0]
        elif name == "msgResetSetting":
            self.teller = None
        elif name in SINKS and SINKS[name][0] < len(args):
            i, kind = SINKS[name]
            opt = -1
            if kind in ("choice", "choice_title"):
                if not self.sel_open:
                    self.sel, self.sel_open, self.opts = self.sel + 1, True, 0
                if kind == "choice":
                    opt, self.opts = self.opts, self.opts + 1
            self.hit(kind, args[i], fr, opt)
        elif name in ("showSelectCommand", "showCustomSelectCommand"):
            self.sel_open = False
        return args[0] if name == "castStr" and len(args) == 1 else UNKNOWN

    def hit(self, kind, value, fr, opt=-1):
        if isinstance(value, Str):
            teller = self.teller if kind in ("dialogue", "chat") else None
            self.hits.append(Hit(kind, value, teller, fr.fn, fr.pc, self.sel if kind.startswith("choice") else 0, opt))

    def run(self, body, fr):
        """条件能判定就只走一边，判定不了两边都走；goto 不跟，保证文字都走到。"""
        pcs = [e.pc for e in body]
        loops = {e.a for e in body if e.kind == "jump" and e.a <= e.pc}
        taken, open_conds, i = set(), [], 0
        while i < len(body) and self.steps <= self.LIMIT:
            e = body[i]
            i += 1
            self.steps += 1
            open_conds = [x for x in open_conds if x > e.pc]
            if fr.depth == 0:
                fr.pc = e.pc
            if e.kind == "msg":
                self.hit("dialogue", Str(("m", fr.script, e.a)), fr)
            elif e.kind == "assign":
                v, (k, *name) = self.eval(e.b, fr), e.a
                if k == "G":
                    self.vars[name[0]] = v
                elif k == "L":
                    fr.locals[name[0]] = v
                elif k == "A" and 0 <= name[0] < len(fr.args):
                    fr.args[name[0]] = v
            elif e.kind in ("call", "eval"):
                self.eval(e.a, fr)
            elif e.kind in ("inc", "dec") and e.a and e.a[0] in ("G", "L"):
                store = self.vars if e.a[0] == "G" else fr.locals
                old = store.get(e.a[1])
                store[e.a[1]] = old + (1 if e.kind == "inc" else -1) if isinstance(old, (int, float)) else UNKNOWN
            elif e.kind in ("if", "unless"):
                t = self.truth(self.eval(e.a, fr))
                if e.kind == "unless" and t is not None:
                    t = not t
                j = bisect.bisect_left(pcs, e.b - 1)
                after = body[j] if j < len(body) and body[j].pc == e.b - 1 and body[j].kind == "jump" else None
                if t is True and after:
                    taken.add(after.pc)
                elif t is False:
                    i = bisect.bisect_left(pcs, e.b)
                elif t is None:
                    open_conds.append(after.a if after and after.a > e.b + 1 else e.b)
            elif e.kind == "jump" and e.a > e.pc and (e.pc in taken or e.pc + 1 in loops):
                i = bisect.bisect_left(pcs, e.a)
            elif e.kind == "return":
                v = self.eval(e.a, fr)
                if not open_conds:
                    fr.ret = v if fr.ret is None else UNKNOWN
                    break
                fr.ret = UNKNOWN


def branches(body):
    """`if (序号 == 选择结果) goto 标签` 折算成字节码区间：[(起, 止, 第几组选项, 第几项)]"""
    out, sel, var, cur = [], 0, None, []
    jumps = [e for e in body if e.kind == "jump"]

    def flush():
        if cur:
            starts = sorted(t for t, _ in cur)
            inside = [j for j in jumps if j.pc >= starts[0] and j.a > starts[-1]]
            for t, opt in cur:
                ends = [x for x in starts if x > t] + [j.pc + 1 for j in inside if j.pc >= t] + [j.a for j in inside]
                out.append((t, min(ends, default=1 << 30), sel, opt))
            cur.clear()

    for i, e in enumerate(body):
        if e.kind == "assign" and e.b[0] == "call" and e.b[1] in ("showSelectCommand", "showCustomSelectCommand"):
            flush()
            sel, var = sel + 1, e.a
        elif e.kind == "if" and var and e.a[0] == "op" and e.a[1] == "==" and var in e.a[2:]:
            other = e.a[3] if e.a[2] == var else e.a[2]
            if other[0] == "n" and i + 1 < len(body) and body[i + 1].kind == "jump" and body[i + 1].a > e.b:
                cur.append((body[i + 1].a, int(other[1])))
    flush()
    return out


def _messages_in(e, out):
    if isinstance(e, tuple):
        if e[0] == "m":
            out.add(e[1])
        for x in (e[2] if e[0] == "call" else e[2:] if e[0] == "op" else ()):
            _messages_in(x, out)


def analyse(lib, name):
    """返回 (用法 {(脚本, 序号): (用途, 说话人编号, 分支)}, 写死在字节码里的显示文字 {文字: 用途})"""
    lib.load(name)
    body, run = lib.body[name], Run(lib, name)
    run.run(body.get(("main", 0), []), Frame(name, [], 0, "main"))
    spans = branches(body.get(("main", 0), []))
    seen = {p[2] for h in run.hits for p in h.value.parts if p[0] == "m" and p[1] == name}
    for (fn, argc), stmts in body.items():       # 主流程没调到的函数（小游戏回调等）单独走一遍
        own = {e.a for e in stmts if e.kind == "msg"}
        for e in stmts:
            _messages_in(e.a, own)
            _messages_in(e.b, own)
        if fn != "main" and own - seen:
            run.teller, run.sel_open = UNKNOWN, False
            run.run(stmts, Frame(name, [UNKNOWN] * argc, 0, fn))
    uses, consts = {}, {}
    for h in run.hits:
        who = "?" if h.teller is UNKNOWN else run.text(h.teller) if h.teller is not None else ""
        branch = f"{h.sel}-{h.opt + 1}" if h.opt >= 0 else ""
        if h.fn == "main" and not branch:
            branch = next((f"{s}-{o + 1}" for a, b, s, o in spans if a <= h.pc < b), "")
        for p in h.value.parts:
            if p[0] == "m":
                old = uses.get((p[1], p[2]))
                if old is None or PRIORITY.index(h.kind) < PRIORITY.index(old[0]):
                    uses[p[1], p[2]] = (h.kind, who or "", branch)
            elif p[0] == "s" and p[1]:
                consts.setdefault(p[2], h.kind)
    return uses, consts
