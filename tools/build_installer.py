"""打出发给别人的安装包：python tools/build_installer.py 0.1.0-beta.1

编译插件、打包译文，连同 BepInEx 和字形塞进一个“安装汉化.exe”，再和说明一起压成 dist/AliceGear-zhCN-<版本>.zip。
要先生成 dist/zhfont.pack 和 dist/zhimages.pack（见 fonts/README.md 和 tools/images/README.md）。编译插件要有装好 BepInEx 的游戏，找不到时用 --game 指定。
"""
import argparse
import hashlib
import io
import re
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST, INSTALLER = ROOT / "dist", ROOT / "src" / "Installer"
LOADER = "BepInEx_win_x64_5.4.23.6.zip"
LOADER_URL = f"https://github.com/BepInEx/BepInEx/releases/download/v5.4.23.6/{LOADER}"
LOADER_SHA256 = "6c57a714a892efb4e9e1fef63d608a3391f30ec984031c465404e4ee381a0755"     # 官方发布页给的值
STAMP = (2026, 1, 1, 0, 0, 0)       # 固定时间，同样的内容打出同样的包


def run(*cmd):
    print(">", *cmd, flush=True)
    subprocess.run(cmd, cwd=ROOT, check=True)


def loader(given):
    """BepInEx 官方压缩包，校验不对就不用。"""
    path = Path(given) if given else DIST / LOADER
    if not path.exists():
        print("下载", LOADER_URL)
        path.parent.mkdir(exist_ok=True)
        with urllib.request.urlopen(LOADER_URL, timeout=60) as r:
            path.write_bytes(r.read())
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != LOADER_SHA256:
        raise SystemExit(f"{path} 的校验值和官方的对不上，删掉它再来")
    return data


def add(z, name, data):
    info = zipfile.ZipInfo(name, STAMP)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    z.writestr(info, data)


def text(s):
    """记事本要 BOM 和 CRLF 才稳。"""
    return ("\ufeff" + s.replace("\r\n", "\n").replace("\n", "\r\n")).encode("utf-8")


def checked_images(dist=DIST, folder=ROOT / "tools/images"):
    """校验即将嵌入的同一份字节。拒绝过期、漏图、混版和中途截断的包。"""
    import base64
    import gzip
    import json
    import struct
    import zlib
    def require(ok, label):
        if not ok:
            raise ValueError("图片包校验失败，请完整重新渲染：" + str(label))
    data = (dist / "zhimages.pack").read_bytes()
    meta = json.loads((dist / "zhimages.pack.json").read_text(encoding="utf-8"))
    for name in ("rules.json", "patches.json", "approved.json", "styles.json", "hands.json", "lettering.cjs", "award.cjs", "dotmenu.cjs", "render.cjs", "prepare_faces.py"):
        require(hashlib.sha256((folder / name).read_bytes()).hexdigest() == meta["sources"][name], name)
    require(hashlib.sha256(data).hexdigest() == meta["sha256"], "SHA-256")
    rules = json.loads((folder / "rules.json").read_text(encoding="utf-8-sig"))
    require(len(rules) == len({r["name"] for r in rules}) >= 1225, "清单")
    rules = [r for r in rules if not r.get("native")]
    lock = json.loads((folder / "approved.json").read_text(encoding="utf-8"))
    identity = sorted({key for g in rules for layer in g["layers"]
                       for key in [layer.get("ref", layer["id"]), *layer.get("aliases", [])]})
    require(lock["version"] == 4 and lock["groups"] == len(rules) == meta["groups"], "分发组数")
    require(len(identity) == lock["required"] and meta["layers"] == lock["layers"] and
            hashlib.sha256("\n".join(identity).encode("utf-8")).hexdigest() == lock["ids"], "字层覆盖")
    require(sum(len(r["layers"]) for r in rules) == meta["layers"], "层数")
    patches = json.loads((folder / "patches.json").read_text(encoding="utf-8"))
    buf = io.BytesIO(data)

    def number():
        return struct.unpack("<H", buf.read(2))[0]

    def string():
        return buf.read(buf.read(1)[0]).decode("utf-8")

    require(string() == "AGUI4" and number() == len(rules), "版本或组数")
    modes = ("replace", "vertical", "horizontal", "badge", "cut", "soft", "paperInk", "headerInk",
             "labelInk", "plateInk", "litInk", "whiteInk", "colorInk", "dotsG", "dotsB", "dotsY", "stripeP", "aquaBand", "pinkBand", "jadeBand", "sootInk", "snowInk", "badgeWash", "oliveInk", "readoutInk", "ribbonInk", "emptySlot", "atlasInk", "chalkInk", "stageCaption",
             "screenInk", "poster", "posterGold", "posterRed", "posterBlue", "posterLight", "outlinedInk",
             "posterCyan", "posterOrange", "joinName", "posterPrint")
    for r in rules:
        title = r["name"]
        for k in ("name", "format", "hash", "chroma"):
            require(string() == r.get(k, ""), title)
        patch = patches.get(title)
        require([number() for _ in range(4)] == [r["width"], r["height"], r.get("mips", 1), len(r["layers"]) + bool(patch)], title)
        if patch:
            require([number() for _ in range(5)] == patch["box"] + [41], title)
            require(gzip.decompress(buf.read(struct.unpack("<I", buf.read(4))[0])) ==
                    zlib.decompress(base64.b64decode(patch["map"])), title)
        for layer in r["layers"]:
            require([number() for _ in range(4)] == [layer[k] for k in "xywh"], title)
            require(number() == modes.index(layer.get("mode", "replace")), title)
            size = struct.unpack("<I", buf.read(4))[0]
            pixels = gzip.decompress(buf.read(size))
            require(len(pixels) == 4*layer["w"]*layer["h"], title)
            if layer.get("mode") == "emptySlot":
                sample = b"\0\0\0\xff" if layer.get("bg") == "000000" else bytes(4)
                require(r["format"] == "Alpha8" and not layer["text"] and
                        pixels == sample * layer["w"] * layer["h"], title)
            else:
                require(any(pixels[3::4]), title)
    require(string() == "END" and not buf.read(1), "包尾")
    print(f"图片包 {len(rules)} 组 {meta['layers']} 层 {meta['sha256']}")
    return data


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("version", help="如 0.1.0-beta.1")
    ap.add_argument("--loader", help="已经下载好的 BepInEx 官方压缩包")
    ap.add_argument("--game", help="游戏目录，编译插件用")
    ap.add_argument("--msbuild", help="使用 Visual Studio 的 MSBuild.exe 编译")
    args = ap.parse_args()
    def build(project, *props):
        if args.msbuild:
            run(args.msbuild, f"src/{project}/" + ("AliceGearZhCN" if project == "Plugin" else project) + ".csproj",
                "/restore", "/t:Rebuild", "/p:Configuration=Release", "/v:q", "/nologo", *props)
        else:
            run("dotnet", "build", f"src/{project}", "-c", "Release", "-v", "q", "--nologo", "--no-incremental", *props)
    if not re.fullmatch(r"\d+\.\d+\.\d+(-[0-9A-Za-z.]+)?", args.version):
        raise SystemExit("版本号要写成 0.1.0 或 0.1.0-beta.1")

    changes = (ROOT / 'release/更新内容.md').read_text(encoding='utf-8-sig')
    if not re.search(r'^## 更新内容[ \t]*\n(?:[ \t]*\n)*[-*][ \t]+\S', changes, re.M):
        raise SystemExit('请在 release/更新内容.md 的“## 更新内容”下填写本次更新条目')
    images = checked_images()
    build("Plugin", f"-p:Version={args.version}", *([f"-p:GameDir={args.game}"] if args.game else []))
    run(sys.executable, "tools/l10n.py", "lint")
    run(sys.executable, "tools/l10n.py", "pack")

    licenses = (INSTALLER / "第三方许可.txt").read_text(encoding="utf-8")
    for f in [*sorted((INSTALLER / "licenses").glob("*.txt")), ROOT / "fonts" / "OFL.txt"]:
        licenses += f"\n\n{'=' * 20} {f.stem} {'=' * 20}\n\n" + f.read_text(encoding="utf-8-sig")

    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w") as z:
        with zipfile.ZipFile(io.BytesIO(loader(args.loader))) as src:
            for i in src.infolist():
                if not i.is_dir():
                    add(z, "loader/" + i.filename, src.read(i))
        add(z, "plugin/AliceGearZhCN.dll", (ROOT / "src/Plugin/bin/Release/net472/AliceGearZhCN.dll").read_bytes())
        for name in ("zh.pack", "zhfont.pack", "zhfont-OFL.txt", "zhimages.pack"):
            add(z, "plugin/" + name, images if name == "zhimages.pack" else (DIST / name).read_bytes())
        add(z, "plugin/licenses.txt", text(licenses))
        for f in sorted((INSTALLER / "licenses").glob("*.zip")):
            add(z, "plugin/" + f.name, f.read_bytes())
    packed = INSTALLER / "obj" / "payload.zip"
    packed.parent.mkdir(exist_ok=True)
    packed.write_bytes(payload.getvalue())

    build("Installer", f"-p:Version={args.version}", f"-p:Payload={packed}")
    exe = INSTALLER / "bin/Release/net472/AliceGearZhCN-Setup.exe"

    out = DIST / f"AliceGear-zhCN-{args.version}.zip"
    out.with_suffix(".exe").write_bytes(exe.read_bytes())
    folder = f"AliceGear-zhCN-{args.version}/"
    with zipfile.ZipFile(out, "w") as z:
        add(z, folder + "安装汉化.exe", exe.read_bytes())
        add(z, folder + "更新内容.md", text(changes))
        add(z, folder + "说明.txt", text((INSTALLER / "说明.txt").read_text(encoding="utf-8").replace("{VERSION}", args.version)))
        add(z, folder + "第三方许可/许可证.txt", text(licenses))
        for f in sorted((INSTALLER / "licenses").glob("*.zip")):      # LGPL 要求随附源码
            add(z, folder + "第三方许可/" + f.name, f.read_bytes())
    print(f"{out}  {out.stat().st_size / 1048576:.1f} MB  sha256 {hashlib.sha256(out.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
