"""真实安装器的离线升级回归。只在新建的临时目录执行，旧包和候选均为外部输入。"""
import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

ZH = Path("BepInEx/plugins/AliceGearZhCN")
ASSIST = Path("BepInEx/plugins/AliceGearAssistant")
RECORD = ZH / "installed.json"
DLL = ZH / "AliceGearZhCN.dll"
CFG = Path("BepInEx/config/alicegear.zhcn.cfg")
CORE = Path("BepInEx/core/BepInEx.dll")


def verify(value, why):
    if not value:
        raise AssertionError(why)


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree(folder):
    return {str(f.relative_to(folder)): digest(f) for f in folder.rglob("*") if f.is_file()}


def verify_history(known, fields, installed):
    # 只检查临时目录中这一版刚装好的文件，不能拿日志、玩家改过的词包补登记。
    rows = set()
    for line in known.splitlines():
        entry, sep, _ = line.partition(" # ")
        if sep and not line.startswith("#") and len(entry) > 65:
            rows.add((entry[65:].replace("/", "\\").casefold(), entry[:64].lower()))
    expected = fields["Loader"] + fields["Plugin"]
    verify(str(DLL) in expected and str(CORE) in expected, "历史包未安装完整的插件和引导")
    for name in expected:
        item = name.replace("/", "\\").casefold(), installed.get(name)
        verify(item in rows, "旧安装包的文件在历史摘要表中没有对应条目 " + name)
    return len(expected)


def stage(src, folder, assistant=False):
    target = folder / ("AliceGearAssistant.exe" if assistant else "安装汉化.exe")
    (folder / "local").mkdir(parents=True, exist_ok=True)
    if src.suffix.lower() == ".zip":
        with zipfile.ZipFile(src) as archive:
            names = [n for n in archive.namelist() if Path(n).name == target.name]
            verify(len(names) == 1, "压缩包必须包含唯一的 " + target.name)
            save(target, archive.read(names[0]))
    else:
        shutil.copyfile(src, target)
    return target


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate", required=True, type=Path)
    p.add_argument("--version", required=True)
    p.add_argument("--history", required=True, type=Path, nargs="+")
    p.add_argument("--assistant", type=Path)
    p.add_argument("--old-assistant", type=Path)
    p.add_argument("--evidence", type=Path, required=True)
    args = p.parse_args()
    args.evidence.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="汉化升级 ") as work:
        root = Path(work).resolve()
        paths = [("新版", args.candidate)] + [(f"旧版{i}", f) for i, f in enumerate(args.history)]
        if args.assistant:
            paths.append(("助手", args.assistant))
        if args.old_assistant:
            paths.append(("旧助手", args.old_assistant))
        programs = {k: stage(src, root / k, "助手" in k) for k, src in paths}
        report = {"inputs": {k: {"source": digest(src), "exe": digest(programs[k])} for k, src in paths}, "runs": []}
        output = args.evidence / "matrix.json"

        def start(name, shared=False):
            nonlocal game, row
            row = {"name": name, "steps": []}
            report["runs"].append(row)
            game = root / ("游戏 & 目录 (测试) " + str(len(report["runs"])))
            save(game / "alice_main.exe", b"fixture")
            save(game / "alice_main_Data/globalgamemanagers", b"fixture")
            save(game / "other/save.sentinel", b"untouched")
            if shared:
                save(game / "BepInEx/config/BepInEx.cfg", b"[Logging]\r\nUnityLogListening = false\r\n")
                save(game / "BepInEx/LogOutput.log", b"existing")
                save(game / "BepInEx/cache/chainloader_typeloader.dat", b"custom")
                save(game / "BepInEx/cache/harmony_interop_cache.dat", b"local")
            row["before"] = tree(game)
            print(name, flush=True)
            return tree(game)

        def run(key="新版", action="install", success=True):
            verify(game.is_relative_to(root), "目标必须是临时目录")
            exe = programs[key]
            cmd = [exe, "--cli", action, game] if "助手" not in key else [exe, "--" + action, "--game", game]
            result = subprocess.run(cmd, cwd=exe.parent, capture_output=True, stdin=subprocess.DEVNULL,
                                    timeout=90, creationflags=subprocess.CREATE_NO_WINDOW)
            snapshots = {}
            for product in (ZH, ASSIST):
                for name in ("installed.json", "installed.json.recovery"):
                    path = game / product / name
                    if path.is_file():
                        snapshots[str(product / name)] = json.loads(path.read_text(encoding="utf-8-sig"))
            files = tree(game)
            for path, sha in row.get("after_play", row["before"]).items():
                verify(files.get(path) == sha, "本步更改了预存的配置、日志、缓存或游戏文件 " + path)
            stdout = result.stdout.decode("utf-8", "replace")
            stderr = result.stderr.decode("utf-8", "replace")
            row["steps"].append({"exe": key, "action": action, "exit": result.returncode, "files": files,
                                 "records": snapshots, "stdout": stdout, "stderr": stderr})
            output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            verify((result.returncode == 0) == success,
                   str(result.returncode) + " " + (stdout + stderr)[:500])
            return stdout + "\n" + stderr

        def same(before, allow_legacy_log=False):
            after = tree(game)
            log = str(Path("BepInEx/LogOutput.log"))
            if allow_legacy_log and log not in before and log in after:
                first = next(step for step in row["steps"] if log in step["files"])
                empty = hashlib.sha256(b"").hexdigest()
                verify(first["exe"] == "旧助手" and first["action"] == "install"
                       and all(step["files"].get(log, empty) == empty for step in row["steps"]),
                       "额外的日志不能证实是旧助手创建的空文件")
                row["retained"] = {"file": log, "sha256": after.pop(log), "reason": "旧助手创建，原清单无来源字段"}
            for rel in list(after):
                parts = Path(rel).parts
                if len(parts) < 3 or parts[0] != "AliceGear-保留":
                    continue
                original = str(Path(*parts[2:]))
                verify(before.get(original) == after[rel], "另存件未能和预存件对应 " + rel)
                verify(any(rel in step["stdout"] + step["stderr"] for step in row["steps"]),
                       "未告知另存位置 " + rel)
                row.setdefault("archives", {})[rel] = after.pop(rel)
            verify(not row.get("archives"), "同版或历史直升不应多留玩家文件副本")
            verify(before == after, "文件有变化 " + str(sorted(k for k in before.keys() | after.keys()
                                                         if before.get(k) != after.get(k))))

        def current():
            fields = json.loads((game / RECORD).read_text(encoding="utf-8-sig"))
            verify(fields["Version"] == args.version, "安装记录版本不对")
            verify((game / CORE).is_file(), "升级丢失共用引导")
            verify(all(digest(game / f) == ref[str(f)] for f in fields["Plugin"]), "和全新安装的文件不一致")
            status = run(action="status")
            verify("BepInEx Good" in status and "汉化缺文件" not in status, "安装器完整性检查失败")

        game = row = None
        before = start("新装和完整卸载")
        run()
        ref = tree(game)
        current()
        run(action="uninstall")
        same(before)
        for i in range(len(args.history)):
            key = f"旧版{i}"
            start(key + "直接覆盖、重装、回退、再次升级", True)
            run(key)
            fields = json.loads((game / RECORD).read_text(encoding="utf-8-sig"))
            known = Path(__file__).resolve().parents[1] / "src/Installer/known-files.txt"
            report["inputs"][key]["verified"] = verify_history(known.read_text(encoding="utf-8-sig"), fields, tree(game))
            save(game / CFG, "[汉化]\n翻译图片 = false\n修正中文换行 = false\n".encode())
            save(game / ZH / "本机备注.txt", b"custom")
            save(game / "BepInEx/plugins/third/other.dll", b"third party")
            legacy = tree(game)
            checkpoint = root / ("原件" + str(i))
            shutil.copytree(game, checkpoint)
            for _ in range(2):
                run()
                current()
                after = tree(game)
                for k, v in legacy.items():
                    if not Path(k).is_relative_to(ZH) or k.endswith("本机备注.txt"):
                        verify(after.get(k) == v, "升级意外更改 " + k)
            # 仅在自己的隔离目录做回滚。保留新版现场，旧目录按快照原样恢复。
            game.rename(root / ("新版副本" + str(i)))
            shutil.copytree(checkpoint, game)
            same(legacy)
            run(key, "status")
            run()
            current()
            run(action="uninstall")
            verify((game / CORE).exists() and (game / ZH / "本机备注.txt").exists(), "卸载影响其他插件")
            verify(not (game / DLL).exists(), "卸载残留")
        for order in (["新版"], ["助手", "新版"], ["新版", "助手"]):
            if "助手" in order and not args.assistant:
                continue
            for reverse in range(len(order)):
                out = order[::-1] if reverse else order
                before = start("原有配置日志 " + "+".join(order) + " 卸载 " + "+".join(out), True)
                for key in order:
                    run(key)
                for j, key in enumerate(out):
                    run(key, "uninstall")
                    if j == 0 and len(order) == 2:
                        verify((game / CORE).is_file(), "卸载误删共用引导")
                        if out[-1] == "新版":
                            current()
                        else:
                            run("助手", "check")
                same(before)
        if args.old_assistant and args.assistant:
            for legacy in [f"旧版{i}" for i in range(len(args.history))]:
                for owner in (legacy, "旧助手"):
                    for shared in (True, False):
                        for update in (["新版", "助手"], ["助手", "新版"]):
                            for first in ("新版", "助手"):
                                order = [owner, "旧助手" if owner == legacy else legacy] + update
                                before = start("→".join(order) + (" 预存四件" if shared else " 空目录") + " 先卸" + first, shared)
                                for key in order:
                                    run(key)
                                current()
                                run(first, "uninstall")
                                verify((game / CORE).is_file(), "卸载误删共用引导")
                                run("新版" if first == "助手" else "助手", "uninstall")
                                same(before, allow_legacy_log=True)
                # 旧助手覆盖汉化记录后只剩四项。旧版登记过的玩家汉化配置须留在原位。
                for reinstall in (False, True):
                    before = start("旧助手→" + legacy + "→新版→卸旧助手" + ("→重装" if reinstall else ""), True)
                    save(game / CFG, b"[settings]\ncustom = disabled\n")
                    before[str(CFG)] = digest(game / CFG)
                    row["before"] = before.copy()
                    for key in ("旧助手", legacy, "新版"):
                        run(key)
                    run("旧助手", "uninstall")
                    current()
                    if reinstall:
                        run()
                        current()
                    run("新版", "uninstall")
                    same(before)
            # 旧助手可能只保留四个字段，汉化再次运行时应认回可确认的引导。
            for order in (["旧助手", "新版"], ["新版", "旧助手"]):
                before = start("旧助手先卸 " + "→".join(order), True)
                for key in order:
                    note = run(key)
                if order[0] == "旧助手":
                    verify("先更新日常助手，再卸载任一工具" in note, "没有提示混用版本")
                run("旧助手", "uninstall")
                run()
                current()
                run("新版", "uninstall")
                same(before)

        # 两款均更新后再产生新的玩家数据。检查改动之后的每一步，也检查另存路径。
        if args.assistant:
            for order in (["助手", "新版"], ["新版", "助手"]):
                for first in order:
                    before = start("运行后修改设置 " + "→".join(order) + " 先卸" + first, True)
                    for key in order:
                        run(key)
                    for rel in list(before):
                        if rel.startswith("BepInEx"):
                            save(game / rel, b"changed during play " + rel.encode())
                    save(game / CFG, "[汉化]\n翻译图片 = false\n".encode())
                    save(game / ZH / "用户自定义.tsv", "个人词条".encode())
                    for path in [*before, CFG, ZH / "用户自定义.tsv"]:
                        before[str(path)] = digest(game / path)
                    row["after_play"] = before.copy()
                    for key in reversed(order):
                        run(key)
                    current()
                    run(first, "uninstall")
                    verify((game / CORE).is_file(), "另一个工具仍在使用引导")
                    run("新版" if first == "助手" else "助手", "uninstall")
                    same(before)
        report["passed"] = True
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(len(report["runs"]), "组通过，逐步退出码及哈希见 matrix.json")


if __name__ == "__main__":
    main()
