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
            add(z, "plugin/" + name, (DIST / name).read_bytes())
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
        add(z, folder + "说明.txt", text((INSTALLER / "说明.txt").read_text(encoding="utf-8").replace("{VERSION}", args.version)))
        add(z, folder + "第三方许可/许可证.txt", text(licenses))
        for f in sorted((INSTALLER / "licenses").glob("*.zip")):      # LGPL 要求随附源码
            add(z, folder + "第三方许可/" + f.name, f.read_bytes())
    print(f"{out}  {out.stat().st_size / 1048576:.1f} MB  sha256 {hashlib.sha256(out.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
