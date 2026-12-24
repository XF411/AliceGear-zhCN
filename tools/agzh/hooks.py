"""hooks：在游戏自带的 Mono 运行库里跑插件的测试，核对挂点和两个包。不启动游戏。

游戏更新后先跑一次，就知道插件的挂点还在不在。要先编译：dotnet build src/Plugin.Tests -c Release
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from .gamefiles import Game
from .store import EXTRACTED, ROOT, load_translations, read_tsv
from .text import esc

EXE = Path(__file__).resolve().parents[2] / "src/Plugin.Tests/bin/Release/net472/Plugin.Tests.exe"


def write_expect(path, rows):
    """对照表：每行 ctx、日文、应得的译文（空表示保持日文）。"""
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.writelines("\t".join(map(esc, r)) + "\n" for r in rows)


def main(args):
    if not EXE.exists():
        raise SystemExit("先编译测试程序：dotnet build src/Plugin.Tests -c Release")
    game = Game(args.game, args.cache)
    managed = game.dir / "alice_main_Data/Managed"
    with tempfile.TemporaryDirectory() as tmp:
        for p in managed.glob("*.dll"):         # 头几个字节被取反的几个 DLL，还原到临时目录
            with open(p, "rb") as f:
                plain = f.read(2) == b"MZ"
            if not plain:
                (Path(tmp) / p.name).write_bytes(game.dll(p.name))
        cmd = [sys.executable, Path(__file__).with_name("monohost.py"), game.dir, f"{tmp};{managed}", EXE, "--game-asm", tmp]
        font, pack = ROOT / "dist/zhfont.pack", ROOT / "dist/zh.pack"
        if font.exists():
            cmd += ["--font", font]
        texts = {r["h"]: r["ja"] for r in read_tsv(EXTRACTED / "texts.tsv")} if pack.exists() else {}
        if texts:
            write_expect(Path(tmp) / "expect.tsv", (("", texts[h], r["zh"]) for h, r in load_translations().items() if h in texts))
            cmd += ["--text", pack, Path(tmp) / "expect.tsv"]
        out = subprocess.run(list(map(str, cmd)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    for line in out.stdout.decode("utf-8", "replace").splitlines():
        if re.search(r"[\u4e00-\u9fff]|Exception|^\s+at ", line):       # 运行库会抱怨找不到引擎的内部函数，那是正常的
            print(line.strip("\ufeff"))
    raise SystemExit(out.returncode)
