"""读取使用者自己的游戏文件。只读、不联网。解码要用的参数都从游戏文件里现取，仓库里不带。"""
import base64
import hashlib
import io
import os
import re
import string
import struct
from functools import cached_property
from pathlib import Path

import UnityPy
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

from .dotnet import Assembly

PRODUCT = "alicegearaegisexe"
CACHE = Path.home() / "AppData/LocalLow/COLOPL, Inc_/アリス・ギア・アイギス"


def find_game(arg=None):
    """命令行参数 → 环境变量 AGA_GAME → 各盘前三层目录。"""
    given = arg or os.environ.get("AGA_GAME")
    if given:
        dirs = [Path(given)]
    else:
        roots = [Path(f"{d}:/") for d in string.ascii_uppercase[2:]]
        dirs = (p for r in roots if r.exists() for pre in ("", "*/", "*/*/") for p in r.glob(pre + PRODUCT))
    for d in dirs:
        if (d / "alice_main_Data").is_dir():
            return d
    raise SystemExit("找不到游戏目录，请用 --game 指定（里面要有 alice_main.exe）")


class Game:
    def __init__(self, game=None, cache=None):
        self.dir = find_game(game)
        self.cache = Path(cache) if cache else CACHE

    def bundle_path(self, name):
        """缓存文件名是资源名（UTF-16LE）的 MD5。"""
        p = self.cache / (hashlib.md5(name.encode("utf-16-le")).hexdigest() + ".unity3d")
        if not p.exists():
            raise SystemExit(f"缺少资源 {name}（{p.name}）。先启动一次游戏，让它下载完必需数据。")
        return p

    def version(self, name):
        """本地文件头里的校验字样，资源更新后会变。"""
        with open(self.bundle_path(name), "rb") as f:
            return f.read(32).decode("ascii", "replace")

    @cached_property
    def _mask(self):
        """资源包开头一小段做过 16 字节循环异或。游戏自带的 data.unity3d 是明文，
        和 globalAssets 由同一版 Unity 打包，文件头相同，对照一下就得到异或用的字节。"""
        with open(self.dir / "alice_main_Data/data.unity3d", "rb") as f:
            plain = f.read(64)
        plain = plain[:_header_size(plain)]
        body = _strip(self.bundle_path("globalAssets").read_bytes())
        mask = {}
        for p in range(8, len(plain)):
            if mask.setdefault((p + len(body)) & 15, body[p] ^ plain[p]) != body[p] ^ plain[p]:
                raise SystemExit("还原不了资源包文件头，游戏可能换了格式")
        return bytes(mask[i] for i in range(16))

    def read_bundle(self, path):
        """去掉 32 字节校验头，还原开头的异或，返回标准的 UnityFS 数据。"""
        body = bytearray(_strip(Path(path).read_bytes()))
        n = len(body)
        if body[8:11] != b"\0\0\0":
            for p in range(8, min(136, n)):
                body[p] ^= self._mask[(p + n) & 15]
        if struct.unpack_from(">q", body, _header_size(body))[0] != n:
            raise ValueError(f"{path} 解开后长度对不上")
        return bytes(body)

    def text_assets(self, name):
        env = UnityPy.load(io.BytesIO(self.read_bundle(self.bundle_path(name))))
        for o in env.objects:
            if o.type.name == "TextAsset":
                d = o.read()
                yield d.m_Name, d.m_Script.encode("utf-8", "surrogateescape")

    def dll(self, name):
        """游戏把自家 DLL 的头几个字节取反了，还原后普通工具才能读。"""
        b = bytearray((self.dir / "alice_main_Data/Managed" / name).read_bytes())
        if b[:2] != b"MZ":
            b[:10] = bytes(x ^ 0xFF for x in b[:10])
        return bytes(b)

    @cached_property
    def code(self):
        return Assembly(self.dll("Assembly-CSharp.dll"))

    @cached_property
    def code_strings(self):
        return set(self.code.strings())

    def table_decoder(self, sample):
        """剧情文本表是 AES-CBC + Base64。密钥和 IV 是游戏代码里的字符串常量，逐个试出来。"""
        keys = [s.encode() for s in self.code_strings if re.fullmatch(r"[A-Za-z0-9]{32}", s)]
        ivs = [s.encode() for s in Assembly(self.dll("BlowFishCS.dll")).strings() if re.fullmatch(r"[A-Za-z0-9]{16}", s)]
        data = base64.b64decode(sample)
        for key in keys:
            for iv in ivs:
                if AES.new(key, AES.MODE_CBC, iv).decrypt(data[:32]).startswith(b'{"message'):
                    return key, iv
        raise SystemExit("解不开剧情文本表，游戏可能换了加密方式")


def _strip(raw):
    return raw[32:] if raw[:5] == b"CRC32" else raw


def _header_size(b):
    """UnityFS 文件头里两个版本字符串结束的位置，后面 8 字节是文件总长。"""
    return b.index(b"\0", b.index(b"\0", 12) + 1) + 1


def decode_table(text, key_iv):
    if text.startswith('{"message'):
        return text
    if not text:
        return "{}"
    key, iv = key_iv
    return unpad(AES.new(key, AES.MODE_CBC, iv).decrypt(base64.b64decode(text)), 16).decode("utf-8")
