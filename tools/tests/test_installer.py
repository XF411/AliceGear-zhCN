"""安装器在仿真的游戏目录里跑一遍。要先打好包：python tools/build_installer.py <版本>
运行：python -m unittest discover -s tools/tests -p test_installer.py"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXE = ROOT / "src/Installer/bin/Release/net472/AliceGearZhCN-Setup.exe"
PAYLOAD = ROOT / "src/Installer/obj/payload.zip"
PLUGIN = Path("BepInEx/plugins/AliceGearZhCN")
SYSTEM = Path(os.environ["SystemRoot"]) / "System32"


def cli(action, folder, *more):
    p = subprocess.run([EXE, "--cli", action, str(folder), *more], capture_output=True, encoding="utf-8", timeout=85)
    return p.returncode, p.stdout.strip()


def variant(dll, stamp=1):
    """内容不同、名字版本照样读得出来的同一个 DLL，当成别的发行版。只改 PE 头里的编译时间。"""
    at = int.from_bytes(dll[0x3C:0x40], "little") + 8
    return dll[:at] + stamp.to_bytes(4, "little") + dll[at + 4:]


def tree(folder):
    return {str(p.relative_to(folder)): hashlib.md5(p.read_bytes()).hexdigest() if p.is_file() else "dir" for p in folder.rglob("*")}


@unittest.skipUnless(EXE.exists() and PAYLOAD.exists(), "还没打包")
class Installer(unittest.TestCase):
    def setUp(self):
        self.top = Path(tempfile.mkdtemp(prefix="zhcn-setup-"))
        self.addCleanup(shutil.rmtree, self.top, True)
        self.game = self.top / "游戏 目录 & (1)"
        (self.game / "alice_main_Data").mkdir(parents=True)
        shutil.copy(SYSTEM / "PING.EXE", self.game / "alice_main.exe")
        (self.game / "alice_main_Data/globalgamemanagers").write_bytes(b"game")
        self.clean = tree(self.game)
        with zipfile.ZipFile(PAYLOAD) as z:
            self.files = {n: z.read(n) for n in z.namelist()}

    def loader(self, keep=lambda name: True):
        """像玩家自己那样解压 BepInEx。"""
        for n, data in self.files.items():
            if n.startswith("loader/") and keep(n[7:]):
                p = self.game / n[7:]
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data)

    def install(self):
        code, out = cli("install", self.game)
        self.assertEqual(code, 0, out)
        return out

    def uninstall(self):
        code, out = cli("uninstall", self.game)
        self.assertEqual(code, 0, out)
        return out

    def refused(self, action, word, code=1):
        before = tree(self.game)
        got, out = cli(action, self.game)
        self.assertEqual(got, code, out)
        self.assertIn(word, out)
        self.assertEqual(tree(self.game), before, "拒绝了就不该动任何文件")

    def ran(self, log="[Info   :AliceGearZhCN] 译文 381496 条，特例 109 条\n"):
        """像开过一次游戏那样留下运行时文件。"""
        for name, data in (("config/BepInEx.cfg", "x"), ("config/alicegear.zhcn.cfg", "x"), ("cache/chainloader_typeloader.dat", "x"), ("LogOutput.log", log)):
            p = self.game / "BepInEx" / name
            p.parent.mkdir(exist_ok=True)
            p.write_text(data, encoding="utf-8")
        (self.game / "BepInEx/patchers").mkdir(exist_ok=True)

    def assert_kept(self, expected, extra):
        """校验保留下来的每份文件及其内容，只允许这些文件的上级目录多出来。"""
        expected = dict(expected)
        for path, data in extra.items():
            rel = Path(path).relative_to(self.game)
            self.assertEqual((self.game / rel).read_bytes(), data)
            expected[str(rel)] = hashlib.md5(data).hexdigest()
            for folder in rel.parents:
                if folder != Path("."):
                    expected[str(folder)] = "dir"
        self.assertEqual(tree(self.game), expected)

    def saved(self, path, data):
        matches = [f for f in (self.game / "AliceGear-保留").glob("*/" + path.relative_to(self.game).as_posix())
                   if f.is_file() and f.read_bytes() == data]
        self.assertEqual(len(matches), 1, (path.name, matches))
        return matches[0]

    def restored(self, expected):
        # 活动目录必须完整复原。归档只能包含已知原件、临时文件或换入后的启动配置。
        actual = tree(self.game)
        allowed = {k: v for k, v in actual.items() if Path(k).parts[0] != "AliceGear-保留"}
        self.assertEqual(allowed, {k: v for k, v in expected.items() if Path(k).parts[0] != "AliceGear-保留"})

    def test_short_notice_for_many_components(self):
        for count in (5, 6):
            self.install()
            folder = self.game / "BepInEx/core"
            paths = sorted(p for p in folder.iterdir() if p.name != "BepInEx.dll")[:count]
            self.assertEqual(len(paths), count)
            for p in paths:
                p.write_bytes(b"player")
            msg = self.uninstall()
            for p in paths:
                self.assertEqual(p.read_bytes(), b"player")
                self.assertEqual(str(p) in msg, count == 5, msg)
                p.unlink()
            self.assertEqual(f"{folder}（{count} 个文件）" in msg, count == 6, msg)

    CORE = "BepInEx/core/BepInEx.dll"

    def replaced_loader(self, *broken):
        """玩家自己的一套，核心和随包的不同，又坏了几个组件。安装时会整套换掉。返回换掉以前的目录。"""
        self.loader()
        (self.game / self.CORE).write_bytes(variant(self.files["loader/" + self.CORE]))
        for name in broken:
            path = self.game / "BepInEx/core" / name
            path.write_bytes(bytes(path.stat().st_size))
        before = tree(self.game)
        self.install()
        self.assertEqual((self.game / self.CORE).read_bytes(), self.files["loader/" + self.CORE])
        self.assertGreater(len(self.beside()), 5)
        return before

    def wipe(self):
        """回到只有游戏的目录。"""
        for path in self.game.iterdir():
            if path.name not in self.clean:
                shutil.rmtree(path) if path.is_dir() else path.unlink()

    def beside(self):
        return [p for p in self.game.rglob("*.zhcn-backup") if "AliceGear-保留" not in p.parts]

    def once(self, message):
        """提示里的完整路径都真实存在，同一个只出现一句，写了个数的数得对。"""
        lines = [line[line.index(str(self.game)):] for line in message.splitlines() if str(self.game) in line]
        self.assertEqual(len(lines), len(set(lines)), message)
        for line in lines:
            path = Path(line.split("（")[0])
            self.assertTrue(path.exists(), line)
            if path.is_dir() and "AliceGear-保留" in path.parts:
                self.assertIn(f"（{len([p for p in path.iterdir() if p.name != 'BepInEx.dll'])} 个文件）", line)

    def test_backups_leave_with_the_record_after_loader_is_replaced(self):
        """玩家换过整套以后卸载，旧备份不能留在旁边。留着的话，以后再装再卸会把旧的那套放回来。"""
        self.replaced_loader("MonoMod.Utils.dll")
        originals = {p: p.read_bytes() for p in self.beside()}
        self.loader()
        (self.game / self.CORE).write_bytes(variant(self.files["loader/" + self.CORE], 2))
        theirs = {p: p.read_bytes() for p in self.game.rglob("*") if p.is_file() and p not in originals and PLUGIN.name not in p.parts}
        message = self.uninstall()
        self.assertIn("游戏里的 BepInEx 已经换过，没有动它", message)
        self.assertNotIn("旁边文件名带", message)
        self.once(message)
        self.assertEqual(self.beside(), [])
        for path, data in originals.items():
            self.saved(Path(str(path)[:-len(".zhcn-backup")]), data)
        for path, data in theirs.items():
            self.assertEqual(path.read_bytes(), data, path)
        # 后来换成随包同版的一套，再装再卸都不动它
        self.loader()
        good = tree(self.game)
        self.install()
        self.uninstall()
        self.assertEqual(tree(self.game), good)

    def test_backups_stay_beside_while_another_plugin_uses_the_loader(self):
        self.replaced_loader("MonoMod.Utils.dll")
        (self.game / self.CORE).write_bytes(variant(self.files["loader/" + self.CORE], 2))
        (self.game / "BepInEx/plugins/other.dll").write_bytes(b"other")
        beside = self.beside()
        message = self.uninstall()
        self.assertEqual(self.beside(), beside)
        self.assertEqual(sum(line.endswith(".zhcn-backup") for line in message.splitlines()), 5, message)
        self.assertIn(f"等 {len(beside)} 个", message)
        self.once(message)

    def test_uninstall_after_core_was_locked_during_install(self):
        """核心被占着没换成就卸，说的是玩家自己那套，旁边也不留一模一样的备份。"""
        before = self.replaced_loader("MonoMod.Utils.dll")
        self.uninstall()
        self.restored(before)
        core = self.game / self.CORE
        with core.open("rb"):
            self.assertIn("BepInEx.dll 正被别的程序占着", cli("install", self.game)[1])
        message = self.uninstall()
        self.assertIn("BepInEx 是你自己装的，留着没动", message)
        self.assertNotIn("已经换过", message)
        self.once(message)
        self.restored(before)

    def test_damaged_core_of_ours_is_not_a_replacement(self):
        """我们放的 BepInEx.dll 坏了，另存后照常卸载。"""
        core = self.game / self.CORE
        whole = self.files["loader/" + self.CORE]
        for broken in (b"", bytes(len(whole)), whole[:len(whole) // 2], whole[:-1]):
            with self.subTest(size=len(broken), zero=not any(broken)):
                self.install()
                core.write_bytes(broken)
                message = self.uninstall()
                self.assertNotIn("已经换过", message)
                self.assertIn(str(self.saved(core, broken)), message)
                self.restored(self.clean)
                before = self.replaced_loader("MonoMod.Utils.dll")
                core.write_bytes(broken)
                message = self.uninstall()
                self.assertIn("放回了安装前的 " + str(core), message)
                self.once(message)
                self.restored(before)
                self.wipe()

    def test_damaged_component_of_ours_gives_way_to_the_original(self):
        before = self.replaced_loader("MonoMod.Utils.dll")
        path = self.game / "BepInEx/core/MonoMod.Utils.dll"
        path.write_bytes(self.files["loader/BepInEx/core/MonoMod.Utils.dll"][:1000])
        message = self.uninstall()
        self.assertIn(str(self.saved(path, self.files["loader/BepInEx/core/MonoMod.Utils.dll"][:1000])), message)
        self.restored(before)

    def test_damaged_proxy_backup_is_not_restored(self):
        """早先的内部版会把坏的 winhttp.dll 留成备份，对方也可能移交过来。放回去游戏打不开。"""
        self.loader(lambda n: n != "winhttp.dll")
        before = tree(self.game)
        proxy = self.game / "winhttp.dll"
        side = self.game / "winhttp.dll.zhcn-backup"
        whole = self.files["loader/winhttp.dll"]
        other = variant(whole)
        for backup, usable in ((b"", False), (bytes(len(whole)), False), (whole[:len(whole) * 4 // 5], False),
                               (whole.replace(b"PE\0\0\x64\x86", b"PE\0\0\x4c\x01", 1), False), (other, True)):
            for archived in (False, True):
                with self.subTest(size=len(backup), usable=usable, archived=archived):
                    self.install()
                    record = self.game / PLUGIN / "installed.json"
                    raw = json.loads(record.read_text(encoding="utf-8"))
                    raw["Backup"] = ["winhttp.dll"]
                    raw["OriginalHashes"] = {"winhttp.dll": hashlib.sha256(backup).hexdigest().upper()}
                    record.write_text(json.dumps(raw), encoding="utf-8")
                    # 卸到一半再来时，备份已经在保留目录里
                    place = self.game / "AliceGear-保留/20260101-000000/winhttp.dll" if archived else side
                    place.parent.mkdir(parents=True, exist_ok=True)
                    place.write_bytes(backup)
                    message = self.uninstall()
                    self.once(message)
                    self.assertFalse(side.exists())
                    if usable:
                        self.assertEqual(proxy.read_bytes(), backup)
                        proxy.unlink()
                    else:
                        self.assertNotIn("放回了安装前的 " + str(proxy), message)
                        self.assertIn("另存到了 " + str(self.saved(proxy, backup)), message)
                        self.assertIn("安装时补上的 winhttp.dll 已经收走，这套 BepInEx 现在不会启动", message)
                    self.restored(before)
                    shutil.rmtree(self.game / "AliceGear-保留", ignore_errors=True)

    def test_restored_files_are_grouped_by_folder(self):
        broken = ("0Harmony.dll", "0Harmony20.dll", "HarmonyXInterop.dll", "Mono.Cecil.dll", "MonoMod.RuntimeDetour.dll", "MonoMod.Utils.dll")
        for count in (5, 6):
            before = self.replaced_loader(*broken[:count])
            message = self.uninstall()
            self.once(message)
            self.assertIn("放回了安装前的 " + str(self.game / self.CORE), message)
            for name in broken[:count]:
                self.assertEqual("放回了安装前的 " + str(self.game / "BepInEx/core" / name) in message, count == 5, message)
            self.assertEqual(f"放回了安装前的 {self.game / 'BepInEx' / 'core'}（6 个文件）" in message, count == 6, message)
            self.restored(before)

    def test_config_goes_back_after_being_locked(self):
        """配置被占一次、两次，放开后再卸，结果都和没被占过一样。"""
        config = self.game / "doorstop_config.ini"
        core = self.game / self.CORE

        def blocked(times):
            for _ in range(times):
                with config.open("rb"):
                    code, out = cli("uninstall", self.game)
                self.assertEqual(code, 1, out)
                self.assertIn("卸载没有完成：doorstop_config.ini 正被别的程序占着", out)
            return self.uninstall()

        for times in (1, 2):
            with self.subTest(times=times):
                # 玩家自己的核心，代理和配置都是我们补的
                self.loader(lambda n: n not in ("winhttp.dll", "doorstop_config.ini"))
                before = tree(self.game)
                self.install()
                message = blocked(times)
                self.assertIn("安装时补上的 doorstop_config.ini、winhttp.dll 已经收走，这套 BepInEx 现在不会启动", message)
                self.assertNotIn("不影响游戏", message)
                self.assertEqual(tree(self.game), before)
                # 装的时候配置被占，留下的临时件是安装器自己的，不当成玩家的另存
                config.write_bytes(self.files["loader/doorstop_config.ini"].replace(b"enabled = true", b"enabled = false", 1))
                before = tree(self.game)
                with config.open("rb"):
                    self.assertEqual(cli("install", self.game)[0], 1)
                self.assertNotIn(".zhcn-new", self.uninstall())
                self.restored(before)
                self.wipe()
                # 整套都是我们装的，核心后来不见了
                self.install()
                core.unlink()
                blocked(times)
                self.assertEqual(tree(self.game), self.clean)

    def test_old_record_survives_a_blocked_uninstall(self):
        """早期的记录没有游戏目录，要靠插件作证。卸到一半插件已经删了，再点一次也要认得出。"""
        record = self.game / PLUGIN / "installed.json"
        config = self.game / "doorstop_config.ini"
        for own in (False, True):
            for name in ("BepInEx/core/0Harmony.dll", "winhttp.dll", str(PLUGIN / "zh.pack")):
                with self.subTest(own=own, busy=name):
                    if own:
                        self.loader()
                        (self.game / self.CORE).write_bytes(variant(self.files["loader/" + self.CORE]))
                        config.write_bytes(config.read_bytes().replace(b"enabled = true", b"enabled = false", 1))
                    before = tree(self.game)
                    self.install()
                    old = json.loads(record.read_text(encoding="utf-8"))
                    del old["GameDir"], old["OriginalHashes"]
                    record.write_text(json.dumps(old), encoding="utf-8")
                    with (self.game / name).open("rb"):
                        cli("uninstall", self.game)
                    if record.exists():
                        self.uninstall()
                    self.restored(before)
                    self.wipe()

    def test_record_caught_in_the_middle_of_a_swap(self):
        """替换安装记录的一瞬间被结束，只剩写好的临时件，照样认得出是自己装的。"""
        record = self.game / PLUGIN / "installed.json"
        for again in (False, True):
            with self.subTest(again=again):
                self.install()
                record.rename(str(record) + ".zhcn-new")
                if again:
                    self.install()
                self.assertNotIn("没有记录", self.uninstall())
                self.assertEqual(tree(self.game), self.clean)

    def test_core_damaged_after_the_player_replaced_everything(self):
        """玩家换过整套以后核心又坏了，剩下的都是玩家的，一件不能删。"""
        core, preloader = self.game / self.CORE, "BepInEx/core/BepInEx.Preloader.dll"
        for broken in (b"", bytes(5000)):
            with self.subTest(size=len(broken)):
                self.install()
                self.loader()
                core.write_bytes(broken)
                (self.game / preloader).write_bytes(variant(self.files["loader/" + preloader]))
                theirs = {n[7:]: (self.game / n[7:]).read_bytes() for n in self.files if n.startswith("loader/")}
                self.assertIn("已经换过，没有动它", self.uninstall())
                for name, data in theirs.items():
                    self.assertEqual((self.game / name).read_bytes(), data, name)
                self.wipe()

    def test_blocked_restore_leaves_no_stray_copy(self):
        """放回原件时被占住，留下的临时件是自己写的，再卸时直接清掉，不说成玩家的文件。"""
        before = self.replaced_loader("MonoMod.Utils.dll")
        with (self.game / "BepInEx/core/MonoMod.Utils.dll").open("rb"):
            self.assertEqual(cli("uninstall", self.game)[0], 1)
        self.assertTrue(list(self.game.rglob("*.zhcn-new")))
        self.assertNotIn(".zhcn-new", self.uninstall())
        self.assertFalse(list(self.game.rglob("*.zhcn-new")))
        self.restored(before)

    def test_busy_files_are_not_mistaken_for_damaged_ones(self):
        """组件被别的程序占着一会儿，要等它放开，不能当成坏件把玩家的整套换掉。一直占着就说清是哪个文件。"""
        self.loader()
        (self.game / self.CORE).write_bytes(variant(self.files["loader/" + self.CORE]))
        before = tree(self.game)
        for name in (self.CORE, "BepInEx/core/0Harmony.dll", "winhttp.dll", "doorstop_config.ini"):
            with self.subTest(file=name):
                # 可写方式打开，安装器连读都读不了
                with (self.game / name).open("r+b"):
                    self.refused("install", "安装没有完成：" + str(Path(name)) + " 正被别的程序占着")
                held = (self.game / name).open("r+b")
                timer = threading.Timer(1, held.close)
                timer.start()
                self.install()
                timer.join()
                self.assertEqual({k: v for k, v in tree(self.game).items() if k in before}, before)
                self.assertEqual(self.beside(), [])
                self.uninstall()
                self.assertEqual(tree(self.game), before)

    def test_interrupted_replacement_is_finished_next_time(self):
        """整套换到一半被占住，再点一次要接着换完，不能新旧混着。"""
        core = self.game / "BepInEx/core"
        self.loader()
        for name in ("BepInEx.dll", "0Harmony20.dll", "HarmonyXInterop.dll"):
            (core / name).write_bytes(variant((core / name).read_bytes()))
        # 坏的这件排在被占的前面，第二次点安装时它已经换好，剩下的光看好坏看不出还没换
        (core / "0Harmony.dll").write_bytes(bytes(100))
        before = tree(self.game)
        with (core / "0Harmony20.dll").open("rb"):
            self.assertIn("0Harmony20.dll 正被别的程序占着", cli("install", self.game)[1])
        self.install()
        for name, data in self.files.items():
            if name.startswith("loader/"):
                self.assertEqual((self.game / name[7:]).read_bytes(), data, name)
        self.assertFalse(list(self.game.rglob("*.zhcn-new")))
        self.uninstall()
        self.restored(before)

    def test_fresh_install_and_uninstall(self):
        self.assertIn("已装 无；BepInEx None", cli("status", self.game)[1])
        self.assertIn("装好了", self.install())
        for n, data in self.files.items():
            p = self.game / (n[7:] if n.startswith("loader/") else PLUGIN / n[7:])
            self.assertEqual(p.read_bytes(), data, n)
        self.assertEqual(len([v for v in tree(self.game).values() if v != "dir"]), 2 + len(self.files) + 1)
        self.assertIn("BepInEx Good；上次启动 Unknown", cli("status", self.game)[1])
        self.ran()
        self.assertIn("上次启动 Works", cli("status", self.game)[1])
        for log, health in (("[Info] 别的\n", "Dead"), ("[Info   :AliceGearZhCN] 译文 0 条，特例 0 条\n", "Dead"), ("", "Unknown"),
                            ("[Info   :AliceGearZhCN] 译文 381496 条\n[Warning:AliceGearZhCN] 挂点 消息表：找不到\n", "Partial")):
            self.ran(log)
            self.assertIn("上次启动 " + health, cli("status", self.game)[1])
        runtime = {self.game / "BepInEx" / name: (self.game / "BepInEx" / name).read_bytes()
                   for name in ("config/BepInEx.cfg", "config/alicegear.zhcn.cfg", "cache/chainloader_typeloader.dat", "LogOutput.log")}
        self.assertIn("重新安装", self.install())
        self.assertIn("汉化已卸载", self.uninstall())
        self.assert_kept({**self.clean, str(Path("BepInEx/patchers")): "dir"}, runtime)
        before = tree(self.game)
        self.assertIn("没有安装汉化", self.uninstall())
        self.assertEqual(tree(self.game), before)

    def test_previous_manual_plugin_and_settings(self):
        self.loader()
        other = self.game / "BepInEx/plugins/AliceGearAssistant"
        other.mkdir(parents=True)
        (other / "AliceGearAssistant.dll").write_bytes(b"assistant")
        (other / "installed.json").write_bytes(b'{"version":"beta"}')
        old = self.game / PLUGIN
        old.mkdir()
        (old / "AliceGearZhCN.dll").write_bytes(b"previous")
        (old / "zh.pack").write_bytes(b"old text")
        cfg = self.game / "BepInEx/config/alicegear.zhcn.cfg"
        cfg.parent.mkdir(exist_ok=True)
        cfg.write_bytes(b"original")
        before = tree(self.game)
        self.install()
        self.assertEqual(cfg.read_bytes(), b"original")
        self.assertEqual((old / "zhimages.pack").read_bytes(), self.files["plugin/zhimages.pack"])
        cfg.write_bytes(b"edited")
        self.install()
        self.assertEqual(cfg.read_bytes(), b"edited")
        self.assertIn("放回了安装前的 " + str(old / "AliceGearZhCN.dll"), self.uninstall())
        self.assert_kept(before, {cfg: b"edited", self.saved(old / "AliceGearZhCN.dll", b"previous"): b"previous",
                                  self.saved(old / "zh.pack", b"old text"): b"old text"})

    def test_update_keeps_loader_record(self):
        self.install()
        record = self.game / PLUGIN / "installed.json"
        old = json.loads(record.read_text(encoding="utf-8"))
        record.write_text(json.dumps({**old, "Version": "0.0.1"}), encoding="utf-8")
        (self.game / PLUGIN / "zh.pack").write_bytes(b"old")
        self.assertIn("已更新到", self.install())
        self.assertEqual((self.game / PLUGIN / "zh.pack").read_bytes(), self.files["plugin/zh.pack"])
        self.uninstall()
        self.assert_kept(self.clean, {self.saved(self.game / PLUGIN / "zh.pack", b"old"): b"old"})

    def test_identical_loader_fragments_remain_unowned(self):
        proxy, ini, stamp, changes = "winhttp.dll", "doorstop_config.ini", ".doorstop_version", "changelog.txt"
        cases = [(proxy,), (ini,), (stamp,), (changes,), (proxy, ini), (proxy, ini, stamp, changes),
                 (proxy, "BepInEx/core/0Harmony20.dll")]
        for subset in cases:
            with self.subTest(files=subset):
                self.loader(lambda f: f in subset)
                expected = tree(self.game)
                for name in subset:
                    self.assertTrue((self.game / name).is_file(), name)
                self.install()
                installed = tree(self.game)
                self.install()
                self.assertEqual(tree(self.game), installed)
                self.uninstall()
                self.assertEqual(tree(self.game), expected)
                for name in subset:
                    (self.game / name).unlink()
                for folder in ["BepInEx/core", "BepInEx"]:
                    if (self.game / folder).exists():
                        (self.game / folder).rmdir()

    def test_existing_loader_is_untouched(self):
        self.loader()
        (self.game / "doorstop_config.ini").write_text("[General]\nenabled = true\ntarget_assembly=BepInEx\\core\\BepInEx.Preloader.dll\n# 玩家自己改过\n", encoding="utf-8")
        other = self.game / "BepInEx/plugins/Other/Other.dll"
        other.parent.mkdir(parents=True)
        other.write_bytes(b"other")
        before = tree(self.game)
        self.install()
        after = tree(self.game)
        self.assertEqual({k: after[k] for k in before}, before)
        self.ran()
        self.assertIn("别的插件", self.uninstall())
        left = tree(self.game)
        self.assertEqual({k: left[k] for k in before}, before)
        self.assertFalse((self.game / PLUGIN).exists())

    def test_loader_stays_for_other_plugins(self):
        self.install()
        other = self.game / "BepInEx/plugins/Other.dll"
        other.write_bytes(b"other")
        self.ran()
        self.assertIn("别的插件", self.uninstall())
        self.assertTrue(other.exists() and (self.game / "winhttp.dll").exists() and (self.game / "BepInEx/core/BepInEx.dll").exists())
        self.assertFalse((self.game / PLUGIN).exists())

    def test_history_is_not_a_plugin(self):
        history = self.game / "BepInEx/plugins/AliceGearAssistant/runtime/results/local.json"
        history.parent.mkdir(parents=True)
        history.write_bytes(b"{}")
        expected = tree(self.game)
        self.install()
        self.assertNotIn("别的插件", self.uninstall())
        self.assertEqual(tree(self.game), expected)

    def test_keep_other_dll_inside_our_plugin_folder(self):
        self.check_external_dll(PLUGIN / "nested/user.DLL")

    def test_keep_nested_patcher(self):
        self.check_external_dll(Path("BepInEx/patchers/nested/user.dll"))

    def check_external_dll(self, plugin):
        p = self.game / plugin
        p.parent.mkdir(parents=True)
        p.write_bytes(b"third party")
        self.install()
        self.assertIn("别的插件", self.uninstall())
        self.assertEqual(p.read_bytes(), b"third party")
        self.assertTrue((self.game / "BepInEx/core/BepInEx.dll").exists())

    def test_loader_is_handed_over_to_assistant(self):
        """日常助手还在用 BepInEx：清单并进它的安装记录，由它最后收尾。"""
        self.install()
        theirs = self.game / "BepInEx/plugins/AliceGearAssistant"
        theirs.mkdir(parents=True)
        (theirs / "AliceGearAssistant.dll").write_bytes(b"x")
        record = theirs / "installed.json"
        name = "BepInEx/plugins/AliceGearAssistant/AliceGearAssistant.dll"
        record.write_text(json.dumps({"version": "0.1.0-beta.9", "gameDir": str(self.game), "plugin": [name],
                                      "loader": ["doorstop_config.ini"], "backup": [], "other": 46}), encoding="utf-8")
        self.uninstall()
        after = json.loads(record.read_text(encoding="utf-8"))
        self.assertIn("winhttp.dll", after["loader"])
        self.assertIn("doorstop_config.ini", after["loader"])
        self.assertEqual((after["version"], after["plugin"]), ("0.1.0-beta.9", [name]))
        self.assertEqual(after["other"], 46)
        self.assertTrue((self.game / "winhttp.dll").exists())

    def test_players_own_files_survive_uninstall(self):
        self.install()
        mine = self.game / "BepInEx/config/other.cfg"
        mine.parent.mkdir(exist_ok=True)
        mine.write_text("x")
        note = self.game / PLUGIN / "我的笔记.txt"
        note.write_text("x")
        self.uninstall()
        self.assertTrue(mine.exists() and note.exists())
        self.assertFalse((self.game / "winhttp.dll").exists())

    def test_repair(self):
        self.install()
        (self.game / "winhttp.dll").unlink()
        self.assertIn("BepInEx Broken", cli("status", self.game)[1])
        self.install()
        self.assertEqual((self.game / "winhttp.dll").read_bytes(), self.files["loader/winhttp.dll"])
        config = self.game / "doorstop_config.ini"
        config.write_text(config.read_text().replace("enabled = true", "enabled = false"))
        changed = config.read_bytes()
        self.assertIn("BepInEx Broken", cli("status", self.game)[1])
        self.install()
        self.assertIn("enabled = true", config.read_text())
        self.uninstall()
        self.assert_kept(self.clean, {self.saved(config, changed): changed})

    def test_post_install_target_change(self):
        self.install()
        cfg = self.game / "doorstop_config.ini"
        original = cfg.read_bytes()
        target = b"target_assembly=UnityModManager\\UnityModManager.dll\r\n"
        for body in [b"[General]\r\nenabled=true\r\n" + target,
                     b"[General]\r\nenabled=invalid\r\n" + target,
                     original + b"\r\n[General]\r\n" + target,
                     b'[UnityDoorstop]\r\ntargetAssembly="Other.dll"\r\n']:
            cfg.write_bytes(body)
            prior = tree(self.game)
            self.assertIn("BepInEx Conflict", cli("status", self.game)[1])
            self.refused("install", "指向别的 mod 工具")
            self.assertEqual(tree(self.game), prior)
        before = tree(self.game)
        self.assertIn("BepInEx 可能有别的 mod 工具在用，留着没动", self.uninstall())
        self.assertEqual(cfg.read_bytes(), body)
        self.assertEqual(tree(self.game / "BepInEx/core"), {
            k[len("BepInEx\\core\\"):]: h for k, h in before.items() if k.startswith("BepInEx\\core\\")})
        self.assertFalse((self.game / PLUGIN / "AliceGearZhCN.dll").exists())

    def test_conflicts(self):
        (self.game / "winhttp.dll").write_bytes((SYSTEM / "version.dll").read_bytes())
        self.refused("install", "winhttp.dll")
        self.loader()       # 装了 BepInEx，但配置被别的工具改成加载它自己
        (self.game / "doorstop_config.ini").write_text("[General]\nenabled = true\ntarget_assembly = UnityModManager\\UnityModManager.dll\n")
        self.refused("install", "指向别的 mod 工具")
        shutil.rmtree(self.game / "BepInEx")
        (self.game / "doorstop_config.ini").unlink()
        (self.game / "winhttp.dll").write_bytes(self.files["loader/winhttp.dll"].replace(b"PE\0\0\x64\x86", b"PE\0\0\x4c\x01", 1))
        self.refused("install", "32 位")
        (self.game / "winhttp.dll").unlink()
        (self.game / "BepInEx/core").mkdir(parents=True)
        (self.game / "BepInEx/core/BepInEx.Core.dll").write_bytes(b"6")
        self.refused("install", "BepInEx 6")

    def test_repair_core_and_truncated(self):
        self.install()
        core = self.game / "BepInEx/core"
        (core / "0Harmony.dll").unlink()
        (core / "BepInEx.Preloader.dll").write_bytes(b"")
        (core / "BepInEx.dll").write_bytes(b"x" * 100)
        # 0 字节或只剩半截的代理装卸都拒绝，移走以后才接着修
        whole = (self.game / "winhttp.dll").read_bytes()
        for rest in (b"", whole[:len(whole) * 4 // 5]):
            (self.game / "winhttp.dll").write_bytes(rest)
            self.refused("install", "winhttp.dll 汉化用不了")
            self.refused("uninstall", "winhttp.dll 汉化用不了")
        (self.game / "winhttp.dll").unlink()
        self.assertIn("BepInEx Broken", cli("status", self.game)[1])
        self.install()
        for n, data in self.files.items():
            if n.startswith("loader/"):
                self.assertEqual((self.game / n[7:]).read_bytes(), data, n)
        (self.game / PLUGIN / "zh.pack").unlink()
        self.assertIn("汉化缺文件", cli("status", self.game)[1])
        self.install()
        self.uninstall()
        self.assert_kept(self.clean, {self.saved(core / "BepInEx.dll", b"x" * 100): b"x" * 100,
                                      self.saved(core / "BepInEx.Preloader.dll", b""): b""})

    def test_players_broken_loader(self):
        """玩家自己的 BepInEx 只补缺的；换掉的原件卸载时放回去。"""
        old = "[UnityDoorstop]\nenabled=true\ntargetAssembly=BepInEx\\core\\BepInEx.Preloader.dll\n"
        self.loader(lambda n: n not in ("winhttp.dll", "BepInEx/core/MonoMod.Utils.dll", "BepInEx/core/BepInEx.xml"))
        (self.game / "doorstop_config.ini").write_text(old)      # 旧版写法，新的 winhttp.dll 不认
        cfg = self.game / "BepInEx/config/BepInEx.cfg"
        cfg.parent.mkdir()
        cfg.write_text("mine")
        before = tree(self.game)
        self.assertIn("BepInEx Broken", cli("status", self.game)[1])
        self.install()
        self.assertIn("BepInEx Good", cli("status", self.game)[1])
        self.assertEqual((self.game / "doorstop_config.ini").read_bytes(), self.files["loader/doorstop_config.ini"])
        self.assertTrue((self.game / "BepInEx/core/MonoMod.Utils.dll").exists())
        self.assertFalse((self.game / "BepInEx/core/BepInEx.xml").exists())
        self.install()      # 再装一次不能把备份冲掉
        out = self.uninstall()
        # 新核心配旧格式时，完整官方配置也可能来自玩家后盖的原版，保留两份。
        active = self.game / "doorstop_config.ini"
        backup = active.with_name(active.name + ".zhcn-backup")
        self.assertIn("保留了现在的 " + str(active), out)
        self.assertIn("安装前的那份在 " + str(backup), out)
        self.assertNotIn("放回了安装前的 " + str(active), out)
        self.assertEqual(active.read_bytes(), self.files["loader/doorstop_config.ini"])
        self.assertEqual(hashlib.md5(backup.read_bytes()).hexdigest(), before[active.name])
        component = r"BepInEx\core\MonoMod.Utils.dll"
        self.assertIn(str(self.game / component), out)
        self.assertNotIn("没有记录能确认", out)
        self.assertNotIn("把 winhttp.dll 移到", out)
        before[component] = hashlib.md5(self.files["loader/BepInEx/core/MonoMod.Utils.dll"]).hexdigest()
        before[backup.name] = before[active.name]
        before[active.name] = hashlib.md5(active.read_bytes()).hexdigest()
        self.restored(before)

    def test_players_disabled_loader(self):
        self.loader()
        config = self.game / "doorstop_config.ini"
        config.write_text("[General]\nenabled = false\ntarget_assembly = BepInEx\\core\\BepInEx.Preloader.dll\n")
        before = tree(self.game)
        self.install()
        self.assertIn("enabled = true", config.read_text())
        self.uninstall()
        self.restored(before)

    def test_uninstall_can_be_retried(self):
        self.install()
        lock = self.game / PLUGIN / "zh.pack"
        holder = subprocess.Popen(["powershell", "-NoProfile", "-Command", f"$f=[IO.File]::Open('{lock}','Open','Read','Read'); 'ok'; Start-Sleep 30"], stdout=subprocess.PIPE)
        try:
            holder.stdout.readline()
            before = tree(self.game)
            self.assertEqual(cli("uninstall", self.game)[0], 1)
            self.assertEqual(tree(self.game)[str(lock.relative_to(self.game))], before[str(lock.relative_to(self.game))])
            self.assertTrue((self.game / PLUGIN / "installed.json").exists())
        finally:
            holder.kill()
            holder.communicate()
        self.uninstall()
        self.assertEqual(tree(self.game), self.clean)
        self.install()
        (self.game / PLUGIN / "AliceGearZhCN.dll").unlink()     # 被杀毒软件单独删掉
        self.uninstall()
        self.assertEqual(tree(self.game), self.clean)

    def test_read_only_files(self):
        self.install()
        for p in self.game.rglob("*"):
            if p.is_file():
                p.chmod(0o444)
        self.install()
        self.assertFalse([p for p in self.game.rglob("*") if ".zhcn-" in p.name])
        self.uninstall()
        self.assertEqual(tree(self.game), self.clean)

    def test_killed_half_way(self):
        """首次安装和更新途中强行结束，之后都能装好、卸干净。"""
        for i in range(12):
            p = subprocess.Popen([EXE, "--cli", "install", str(self.game)], stdout=subprocess.DEVNULL)
            end = time.time() + 10
            want = self.game / ("BepInEx/core/BepInEx.dll" if i % 3 else "winhttp.dll.zhcn-new")
            while time.time() < end and p.poll() is None and not want.exists():
                pass
            time.sleep(i * 0.004)
            p.kill()
            p.wait()
            # 强杀有可能只留下写了一半的临时件。不能因为名字像临时件就删除未知内容。
            retained = self.game / "AliceGear-保留"
            before = {f for f in retained.rglob("*") if f.is_file()}
            notice = self.install()
            for f in self.game.rglob("*"):
                if f.is_relative_to(retained):
                    if f.is_file() and f not in before:
                        self.assertTrue(f.name.endswith(".zhcn-new"), f)
                        self.assertIn(str(f), notice)
                    continue
                self.assertNotIn(".zhcn-", f.name)
            for n, data in self.files.items():
                target = self.game / (n[7:] if n.startswith("loader/") else PLUGIN / n[7:])
                self.assertEqual(target.read_bytes(), data, n)
            if i % 2:
                self.uninstall()
                self.restored(self.clean)

    def test_antivirus_between_write_and_swap(self):
        code = "import sys,os,time\np=sys.argv[1]\nprint('ok',flush=True)\nt=time.time()+20\nwhile time.time()<t:\n    try: os.remove(p); break\n    except OSError: pass"
        watcher = subprocess.Popen([sys.executable, "-c", code, str(self.game / "winhttp.dll.zhcn-new")], stdout=subprocess.PIPE)
        watcher.stdout.readline()
        got, out = cli("install", self.game)
        watcher.kill()
        watcher.communicate()
        self.assertEqual(got, 1, out)
        self.assertRegex(out, "杀毒软件|防病毒软件")
        self.install()
        self.uninstall()
        self.assertEqual(tree(self.game), self.clean)

    def test_shared_folders_stay_writable(self):
        """装在 Program Files 时，普通权限的游戏要能写设置和日志，别处仍写不了。"""
        code, out = cli("install", self.game, "--share")
        self.assertEqual(code, 0, out)
        self.assertIn("上次启动 Unknown", cli("status", self.game)[1])      # 预留的空日志不算开过
        me = os.environ["USERNAME"]
        subprocess.run(["icacls", self.game, "/inheritance:r", "/grant:r", f"{me}:(OI)(CI)(RX,WDAC,DC)"], check=True, capture_output=True)
        try:
            for ok in ("BepInEx/config/a.cfg", "BepInEx/cache/a.dat", "BepInEx/AliceGearZhCN/a.tsv", "BepInEx/LogOutput.log"):
                (self.game / ok).write_text("x")
            for no in ("a.txt", "BepInEx/plugins/a.dll", "BepInEx/core/a.dll"):
                with self.assertRaises(PermissionError):
                    (self.game / no).write_text("x")
        finally:
            subprocess.run(["icacls", self.game, "/reset", "/T"], check=True, capture_output=True)
        for f in ("config/a.cfg", "cache/a.dat", "AliceGearZhCN/a.tsv"):
            (self.game / "BepInEx" / f).unlink()
        self.uninstall()
        self.assert_kept({**self.clean, **{str(Path("BepInEx") / d): "dir" for d in ("config", "cache", "patchers", "AliceGearZhCN")}}, {self.game / "BepInEx/LogOutput.log": b"x"})

    def test_not_a_game(self):
        for folder in (self.top, self.top / "没有", "相对路径", "C:\\", "a|b"):
            code, out = cli("install", folder)
            self.assertEqual(code, 1, out)
            self.assertIn("没有游戏", out)

    def test_running_game(self):
        self.install()
        p = subprocess.Popen([self.game / "alice_main.exe", "-n", "30", "127.0.0.1"], stdout=subprocess.DEVNULL)
        try:
            time.sleep(0.5)
            self.refused("install", "游戏还开着")
            self.refused("uninstall", "游戏还开着")
        finally:
            p.kill()
            p.wait()

    def test_rollback_when_file_is_locked(self):
        self.install()
        old = self.game / PLUGIN / "AliceGearZhCN.dll"
        old.write_bytes(b"old plugin")
        (self.game / PLUGIN / "zh.pack").write_bytes(b"old pack")
        lock = self.game / PLUGIN / "zhfont.pack"
        holder = subprocess.Popen(["powershell", "-NoProfile", "-Command", f"$f=[IO.File]::Open('{lock}','Open','Read','None'); 'ok'; Start-Sleep 30"], stdout=subprocess.PIPE)
        try:
            holder.stdout.readline()
            before = {k: v for k, v in tree_except(self.game, lock).items()}
            code, out = cli("install", self.game)
            self.assertEqual(code, 1, out)
            self.assertIn("没有完成", out)
            partial = tree_except(self.game, lock)
            for k, value in before.items():
                if value != "dir" and partial.get(k) != value:
                    self.assertTrue(any(v == value and Path(f).parts[0] == "AliceGear-保留" for f, v in partial.items()), k)
        finally:
            holder.kill()
            holder.communicate()
        self.install()
        self.saved(old, b"old plugin")
        self.saved(self.game / PLUGIN / "zh.pack", b"old pack")
        self.uninstall()
        self.restored(self.clean)

    def test_rollback_on_fresh_install(self):
        blocked = self.game / "BepInEx"
        blocked.write_bytes(b"not a folder")       # 同名文件挡住建目录
        self.refused("install", "没有完成")

    def test_no_permission(self):
        user = os.environ["USERNAME"]
        subprocess.run(["icacls", self.game, "/deny", f"{user}:(OI)(CI)(WD,AD)"], check=True, capture_output=True)
        try:
            self.refused("install", "没有写入权限", 5)
        finally:
            subprocess.run(["icacls", self.game, "/remove:d", user], check=True, capture_output=True)
        self.install()

    def test_loader_preserves_existing_files_even_without_core(self):
        before = self.game / "BepInEx"
        for path in ("config/BepInEx.cfg", "LogOutput.log", "cache/chainloader_typeloader.dat",
                     "cache/harmony_interop_cache.dat"):
            (before / path).parent.mkdir(parents=True, exist_ok=True)
            (before / path).write_bytes(path.encode())
        previous = tree(self.game)
        self.install()
        self.install()
        self.uninstall()
        self.assertEqual(tree(self.game), previous)

    def test_same_length_damage(self):
        self.install()
        zh = self.game / PLUGIN / "zh.pack"
        original = zh.read_bytes()
        zh.write_bytes(bytes([original[0] ^ 1]) + original[1:])
        self.assertIn("汉化缺文件", cli("status", self.game)[1])
        self.install()
        self.assertEqual(zh.read_bytes(), original)

    def test_disabled_options_before_health_and_missing_loader(self):
        self.install()
        self.ran("[Info   :AliceGearZhCN] 译文 0 条，特例 0 条\n")
        cfg = self.game / "BepInEx/config/alicegear.zhcn.cfg"
        for section, off in [
            ("[别的]\n翻译图片=false\n[汉化]\n# 翻译文字=false\n补中文字形=True", ""),
            ("[汉化]\n补中文字形=false\n翻译文字 = False\n[设置]\n翻译文字=True", "翻译文字、补中文字形"),
            ("[汉化]\n翻译图片 = false\n翻译文字=true\n补中文字形 = false", "翻译图片、补中文字形"),
            ("[汉化]\n翻译图片=false\n翻译文字=False\n补中文字形=FALSE", "翻译文字、翻译图片、补中文字形"),
            ("[汉化]\n翻译图片=false\n翻译图片=true\n翻译文字 = unknown", ""),
        ]:
            cfg.write_text(section, encoding="utf-8-sig")
            before = tree(self.game)
            code, out = cli("status", self.game)
            self.assertEqual(code, 0, out)
            self.assertIn("上次启动 Unknown；已关闭 " + off if off else "上次启动 Dead", out)
            self.assertEqual(tree(self.game), before)
        cfg.write_text("[汉化]\n翻译文字=false", encoding="utf-8")
        (self.game / ".doorstop_version").unlink(missing_ok=True)
        self.assertIn("BepInEx Good", cli("status", self.game)[1])
        for rel in ("winhttp.dll", "doorstop_config.ini", "BepInEx/core/BepInEx.dll"):
            (self.game / rel).unlink()
            self.assertIn("BepInEx Broken", cli("status", self.game)[1])
        self.install()
        self.assertIn("BepInEx Good", cli("status", self.game)[1])
        self.assertEqual(cfg.read_text(encoding="utf-8"), "[汉化]\n翻译文字=false")
        self.uninstall()

    def test_disabled_user_doorstop_changed_after_install(self):
        self.loader()
        path = self.game / "doorstop_config.ini"
        cfg = path.read_bytes().replace(b"enabled = true", b"enabled = false", 1)
        path.write_bytes(cfg)
        self.install()
        changed = path.read_bytes() + b"\r\n[Custom]\r\nenabled=false\r\n"
        path.write_bytes(changed)
        self.install()
        result = self.uninstall()
        self.assertIn(str(path) + ".zhcn-backup", result)
        self.assertEqual(path.read_bytes(), changed)
        self.assertEqual((self.game / "doorstop_config.ini.zhcn-backup").read_bytes(), cfg)

    def test_missing_target_is_reversible(self):
        self.loader()
        path = self.game / "doorstop_config.ini"
        path.write_text("[General]\nenabled = true\n# 玩家自己改过\n", encoding="utf-8")
        before = tree(self.game)
        self.assertIn("BepInEx Broken", cli("status", self.game)[1])
        self.install()
        self.assertIn("target_assembly=", path.read_text(encoding="utf-8"))
        self.uninstall()
        self.restored(before)

    def test_doorstop_sections(self):
        for proxy in (True, False):
            for enabled in (b"true", b"false"):
                self.loader()
                if not proxy:
                    (self.game / "winhttp.dll").unlink()
                path = self.game / "doorstop_config.ini"
                data = (b"\xef\xbb\xbf[General]\r\nenabled = " + enabled +
                        b" \r\ntarget_assembly=BepInEx\\core\\BepInEx.Preloader.dll\r\n"
                        b"[Custom]\r\nenabled = false\r\ntarget_assembly=other\r\n#\x81\r\n")
                path.write_bytes(data)
                before = tree(self.game)
                self.install()
                self.assertEqual(path.read_bytes(), data.replace(b"enabled = " + enabled, b"enabled = true", 1))
                self.uninstall()
                self.restored(before)
        for pair in (b"\nenabled = false", b"\n[General]\nenabled = true", b"\ntarget_assembly = other"):
            path.write_bytes(self.files["loader/doorstop_config.ini"].replace(b"enabled = true", b"enabled = true" + pair))
            self.refused("install", "指向别的 mod 工具")

    def test_shared_install_mutex_and_pending_partner(self):
        import ctypes
        from ctypes import wintypes
        win = ctypes.WinDLL("kernel32", use_last_error=True)
        win.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        win.CreateMutexW.restype = wintypes.HANDLE
        win.ReleaseMutex.argtypes = [wintypes.HANDLE]
        win.CloseHandle.argtypes = [wintypes.HANDLE]
        name = "Local\\AliceGear.Install." + hashlib.sha256(str(self.game.resolve()).upper().encode()).hexdigest().upper()
        handle = win.CreateMutexW(None, True, name)
        self.assertTrue(handle)
        try:
            p = subprocess.Popen([EXE, "--cli", "install", str(self.game).lower() + "\\"], stdout=subprocess.PIPE)
            time.sleep(1.2)
            self.assertIsNone(p.poll())
            self.assertEqual(tree(self.game), self.clean)
            self.assertEqual(cli("status", self.game)[0], 0)
        finally:
            win.ReleaseMutex(handle)
            win.CloseHandle(handle)
        out, _ = p.communicate(timeout=65)
        self.assertEqual(p.returncode, 0, out)
        for f in ("AliceGearZhCN/installed.json.aga-next", "AliceGearAssistant/installed.json.aga-transaction"):
            path = self.game / "BepInEx/plugins" / f
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b"assistant")
            for action in ("install", "uninstall"):
                self.refused(action, "新版助手恢复")
            path.unlink()
        self.uninstall()
        self.assertFalse([p for p in self.game.rglob("*") if p.is_file() and str(p.relative_to(self.game)) not in self.clean])

    def test_default_enable_and_broken_owned_config(self):
        self.install()
        path = self.game / "doorstop_config.ini"
        path.write_bytes(b"[bad]")
        self.assertIn("BepInEx Broken", cli("status", self.game)[1])
        self.install()
        self.assertEqual(path.read_bytes(), self.files["loader/doorstop_config.ini"])
        self.uninstall()
        self.loader()
        path.write_bytes(b"[General]\r\ntarget_assembly=BepInEx\\core\\BepInEx.Preloader.dll\r\n")
        before = tree(self.game)
        self.assertIn("BepInEx Good", cli("status", self.game)[1])
        self.install()
        after = tree(self.game)
        self.assertTrue(all(after[k] == v for k, v in before.items()))
        self.uninstall()
        self.assertEqual(tree(self.game), before)

    def test_zero_core_and_dependency_identity(self):
        core = self.game / "BepInEx/core"
        core.mkdir(parents=True)
        (core / "BepInEx.dll").write_bytes(b"")
        before = tree(self.game)
        self.install()
        for key, value in self.files.items():
            if key.startswith("loader/"):
                self.assertEqual((self.game / key[7:]).read_bytes(), value)
        self.uninstall()
        self.restored(before)
        self.loader()
        (core / "HarmonyXInterop.dll").unlink()
        missing = tree(self.game)
        self.assertIn("BepInEx Broken", cli("status", self.game)[1])
        self.install()
        self.assertEqual((core / "HarmonyXInterop.dll").read_bytes(), self.files["loader/BepInEx/core/HarmonyXInterop.dll"])
        msg = self.uninstall()
        self.assertIn("安装时补上的文件也留着", msg)
        self.assertIn(str(core / "HarmonyXInterop.dll"), msg)
        missing[r"BepInEx\core\HarmonyXInterop.dll"] = hashlib.md5(self.files["loader/BepInEx/core/HarmonyXInterop.dll"]).hexdigest()
        self.restored(missing)
        shutil.copyfile(core / "BepInEx.dll", core / "BepInEx.Preloader.dll")
        self.assertIn("BepInEx Broken", cli("status", self.game)[1])
        wrong = tree(self.game)
        self.install()
        self.assertEqual((core / "BepInEx.Preloader.dll").read_bytes(), self.files["loader/BepInEx/core/BepInEx.Preloader.dll"])
        msg = self.uninstall()
        key = r"BepInEx\core\BepInEx.Preloader.dll"
        self.assertIn(str(self.game / key), msg)
        self.assertIn(str(self.game / (key + ".zhcn-backup")), msg)
        wrong[key + ".zhcn-backup"] = wrong[key]
        wrong[key] = hashlib.md5(self.files["loader/BepInEx/core/BepInEx.Preloader.dll"]).hexdigest()
        self.restored(wrong)

    def test_edited_owned_loader_kept(self):
        self.install()
        cfg = self.game / "doorstop_config.ini"
        data = cfg.read_bytes() + b"\r\n[Custom]\r\nenabled=false\r\n"
        cfg.write_bytes(data)
        words = self.game / "BepInEx/config/alicegear.zhcn.cfg"
        words.parent.mkdir(exist_ok=True)
        words.write_bytes(b"afterwards")
        response = self.uninstall()
        self.assertIn(cfg.name, response)
        self.assertIn(words.name, response)
        self.assert_kept(self.clean, {cfg: data, words: b"afterwards"})



    def test_records_from_other_game_never_claim_players_loader(self):
        self.install()
        record = self.game / PLUGIN / "installed.json"
        from_clean = json.loads(record.read_text(encoding="utf8"))
        self.uninstall()
        self.loader()
        files = tree(self.game)
        from_clean["GameDir"] = str(self.top / "另一份游戏")
        invalid = json.dumps(from_clean).encode()
        self.install()
        record.write_bytes(invalid)
        self.assertIn("未知版本", cli("status", self.game)[1])
        note = self.install()
        self.assertIn(str(self.saved(record, invalid)), note)
        self.assertEqual(json.loads(record.read_text(encoding="utf8"))["Loader"], [])
        self.uninstall()
        self.restored(files)

    def test_incomplete_record_and_unsafe_names(self):
        self.loader()
        sentinel = self.top / "personal"
        sentinel.write_bytes(b"original")
        word = self.game / PLUGIN / "zh.pack"
        record = word.with_name("installed.json")
        before = tree(self.game)
        for item in [None, b"", b"{", "故障".encode(), b"[]", b'{"Version":"0.1.0-beta.2"}',
                     json.dumps({"Version": "0.1.0-beta.3", "GameDir": str(self.game), "Plugin": [],
                                 "Loader": ["winhttp.dll", "..\\personal"], "Backup": []}).encode()]:
            with self.subTest(record=item):
                self.install()
                if item is None:
                    record.unlink()
                else:
                    record.write_bytes(item)
                edited = b"custom dictionary"
                word.write_bytes(edited)
                self.assertEqual(cli("status", self.game)[0], 0)
                message = self.install()
                self.assertIn(str(self.saved(word, edited)), message)
                if item is not None:
                    self.assertIn(str(self.saved(record, item)), message)
                self.assertEqual(word.read_bytes(), self.files["plugin/zh.pack"])
                self.uninstall()
                self.restored(before)
                self.assertEqual(sentinel.read_bytes(), b"original")

    def test_missing_record_direct_removal(self):
        self.loader()
        before = tree(self.game)
        self.install()
        f = self.game / PLUGIN / "installed.json"
        f.unlink()
        dll = f.with_name("AliceGearZhCN.dll")
        dll.write_bytes(b"manual replacement")
        note = self.uninstall()
        self.assertIn(str(self.saved(dll, b"manual replacement")), note)
        self.assertIn("保留", note)
        self.restored(before)

    def test_hand_installed_and_later_edited_words(self):
        old = self.game / PLUGIN
        old.mkdir(parents=True)
        pack = old / "zh.pack"
        dll = old / "AliceGearZhCN.dll"
        cfg = self.game / "BepInEx/config/alicegear.zhcn.cfg"
        cfg.parent.mkdir()
        custom = old / "自定义.tsv"
        custom.write_bytes(b"private")
        for p in (pack, dll, cfg):
            p.write_bytes(b"original")
        self.install()
        for p in (pack, dll, cfg):
            p.write_bytes(b"edited")
        message = self.install()
        for p in (pack, dll):
            self.assertIn(str(self.saved(p, b"edited")), message)
            self.saved(p, b"original")
        self.assertEqual(cfg.read_bytes(), b"edited")
        self.install()
        self.uninstall()
        for p in (pack, dll):
            self.assertEqual(p.read_bytes(), b"original")
            self.saved(p, b"edited")
        self.assertEqual(custom.read_bytes(), b"private")
        self.assertEqual(cfg.read_bytes(), b"edited")
        self.assertTrue((self.game / "winhttp.dll").exists())

    def test_edited_owned_files_are_not_reactivated(self):
        self.install()
        pack = self.game / PLUGIN / "zh.pack"
        for value in (b"first", b"second", b"first"):
            pack.write_bytes(value)
            note = self.install()
            self.assertIn(str(self.saved(pack, value)), note)
            self.assertEqual(pack.read_bytes(), self.files["plugin/zh.pack"])
        pack.write_bytes(b"third")
        message = self.uninstall()
        self.assertIn(str(self.saved(pack, b"third")), message)
        self.saved(pack, b"first")
        self.saved(pack, b"second")
        self.restored(self.clean)

    def test_partial_restore_can_resume(self):
        old = self.game / PLUGIN
        old.mkdir(parents=True)
        dll = old / "AliceGearZhCN.dll"
        pack = old / "zh.pack"
        dll.write_bytes(b"hand DLL")
        pack.write_bytes(b"hand words")
        self.install()
        Path(str(dll) + ".zhcn-backup").replace(dll)
        self.uninstall()
        self.assertEqual(dll.read_bytes(), b"hand DLL")
        self.assertEqual(pack.read_bytes(), b"hand words")
        self.assertTrue((self.game / "winhttp.dll").exists())

    def test_backup_collision_and_truncation(self):
        target = self.game / PLUGIN / "zh.pack"
        target.parent.mkdir(parents=True)
        target.write_bytes(b"manual")
        backup = Path(str(target) + ".zhcn-backup")
        backup.write_bytes(b"unrelated")
        message = self.install()
        self.assertIn(str(self.saved(backup, b"unrelated")), message)
        backup.write_bytes(b"")
        self.install()
        self.uninstall()
        self.assertEqual(target.read_bytes(), b"manual")
        self.assertEqual(backup.read_bytes(), b"")
        self.saved(backup, b"unrelated")

    def test_unknown_original_is_never_fabricated(self):
        target = self.game / PLUGIN / "zh.pack"
        target.parent.mkdir(parents=True)
        for broken in (None, b"", b"torn!!"):
            with self.subTest(backup=broken):
                target.write_bytes(b"manual")
                self.install()
                backup = Path(str(target) + ".zhcn-backup")
                if broken is None:
                    backup.unlink()
                else:
                    backup.write_bytes(broken)
                self.saved(target, b"manual").unlink()
                target.write_bytes(b"latest player file")
                message = self.uninstall()
                self.assertIn("未找到", message)
                self.assertEqual(target.read_bytes(), b"latest player file")
                if broken is not None:
                    self.assertEqual(backup.read_bytes(), broken)
                    backup.unlink()

    def test_manual_backup_hash_can_recover_from_archive(self):
        dll = self.game / PLUGIN / "AliceGearZhCN.dll"
        dll.parent.mkdir(parents=True)
        for broken in (None, b"", b"damage"):
            dll.write_bytes(b"manual")
            self.install()
            bak = Path(str(dll) + ".zhcn-backup")
            if broken is None:
                bak.unlink()
            else:
                bak.write_bytes(broken)
            self.uninstall()
            self.assertEqual(dll.read_bytes(), b"manual")
            if broken is not None:
                self.assertEqual(bak.read_bytes(), broken)
                bak.unlink()

    def test_wrong_path_known_bytes_and_zero_length(self):
        pack = self.game / PLUGIN / "zh.pack"
        pack.parent.mkdir(parents=True)
        pack.write_bytes(self.files["loader/BepInEx/core/BepInEx.dll"])
        font = pack.with_name("zhfont.pack")
        font.write_bytes(b"")
        before = tree(self.game)
        self.install()
        self.uninstall()
        self.restored(before)
        self.saved(pack, pack.read_bytes())
        self.saved(font, b"")

    def test_legacy_config_backup_migration(self):
        self.install()
        record = self.game / PLUGIN / "installed.json"
        cfg = Path("BepInEx/config/alicegear.zhcn.cfg")
        (self.game / cfg).parent.mkdir(exist_ok=True)
        (self.game / cfg).write_bytes(b"edited")
        backup = self.game / (str(cfg) + ".zhcn-backup")
        backup.write_bytes(b"previous")
        raw = json.loads(record.read_text(encoding="utf8"))
        del raw["GameDir"], raw["OriginalHashes"]
        raw.update(Version="0.1.0-beta.2", Previous=[str(cfg)])
        record.write_text(json.dumps(raw), encoding="utf8")
        message = self.install()
        self.assertIn(str(self.saved(self.game / cfg, b"previous")), message)
        self.assertFalse(backup.exists())
        raw = json.loads(record.read_text(encoding="utf8"))
        record.write_text(json.dumps({k:raw[k] for k in ("Version","Loader","Plugin","Backup")}), encoding="utf8")
        self.install()
        self.uninstall()
        self.assertEqual((self.game / cfg).read_bytes(), b"edited")
        self.assertFalse((self.game / "winhttp.dll").exists())

    def test_interrupted_payload(self):
        self.install()
        part = self.game / PLUGIN / "zh.pack.zhcn-new"
        side = self.game / PLUGIN / "zh.pack.zhcn-backup.zhcn-new"
        half = (part.parent / "zh.pack").read_bytes()[:8192]
        part.write_bytes(half)
        self.install()
        self.assertFalse(part.exists())
        part.write_bytes(half)
        side.write_bytes(half)
        self.uninstall()
        self.assertFalse(part.exists())
        self.assertFalse(any(self.game.rglob(part.name)))
        self.assertEqual(self.saved(side, half).read_bytes(), half)

    def test_stray_files_and_conflict_before_repair(self):
        cfg = self.game / "doorstop_config.ini"
        temp = Path(str(cfg) + ".zhcn-new")
        backup = Path(str(cfg) + ".zhcn-old")
        other = Path(str(cfg) + ".zhcn-backup.zhcn-new")
        for file in [temp, backup, other]:
            file.write_bytes(b"player")
        before = tree(self.game)
        self.uninstall()
        self.assertEqual(tree(self.game), before)
        issue = self.game / "BepInEx/core/BepInEx.Core.dll"
        issue.parent.mkdir(parents=True)
        issue.write_bytes(b"conflict")
        self.refused("install", "BepInEx 6")
        issue.unlink()
        message = self.install()
        self.assertIn(str(self.saved(temp, b"player")), message)
        message = self.uninstall()
        self.assertIn(str(self.saved(other, b"player")), message)
        self.assertEqual(backup.read_bytes(), b"player")

    def test_reparse_points_are_not_followed(self):
        target = self.top / "outside"
        target.mkdir()
        sentinel = target / "winhttp.dll"
        sentinel.write_bytes(b"mine")
        link = self.game / "BepInEx"
        # 仅创建测试用目录联接。清理由 Windows 的 rmdir 作用于联接本身。
        subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)
        try:
            self.refused("install", "链接")
            self.assertEqual(tree(target), {"winhttp.dll": hashlib.md5(b"mine").hexdigest()})
        finally:
            link.rmdir()
        # 要往保留目录里另存时才发现它是链接就晚了，得在动文件之前拒绝
        self.install()
        link = self.game / "AliceGear-保留"
        subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)
        try:
            self.refused("uninstall", "链接")
        finally:
            link.rmdir()

    def test_partner_missing_plugin_and_unrelated_backup(self):
        self.install()
        dest = self.game / "BepInEx/plugins/AliceGearAssistant/installed.json"
        dest.parent.mkdir(parents=True)
        dest.write_bytes(b"damaged")
        other = dest.with_name("installed.json.recovery")
        other.write_bytes(b"different")
        self.uninstall()
        self.assertEqual(dest.read_bytes(), b"damaged")
        self.assertEqual(other.read_bytes(), b"different")

    def test_legacy_pending_install_never_discarded(self):
        for name in (".alicegear-zhcn.pending", ".alicegear-zhcn.done"):
            path = self.game / name
            path.write_bytes(b"old pending")
            for action in ("install", "uninstall"):
                self.refused(action, "未完成")
            path.unlink()



def tree_except(folder, skip):
    return {str(p.relative_to(folder)): hashlib.md5(p.read_bytes()).hexdigest() if p.is_file() else "dir" for p in folder.rglob("*") if p != skip}


if __name__ == "__main__":
    unittest.main()
