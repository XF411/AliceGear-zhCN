"""安装器在仿真的游戏目录里跑一遍。要先打好包：python tools/build_installer.py <版本>
运行：python -m unittest discover -s tools/tests -p test_installer.py"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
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
    p = subprocess.run([EXE, "--cli", action, str(folder), *more], capture_output=True, encoding="utf-8", timeout=60)
    return p.returncode, p.stdout.strip()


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
        self.assertIn("重新安装", self.install())
        self.assertIn("恢复成日文", self.uninstall())
        self.assertEqual(tree(self.game), self.clean, "卸载后要和没装过一样")
        self.refused("uninstall", "没有装汉化")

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
        self.assertIn("恢复", self.uninstall())
        self.assertEqual(tree(self.game), before)

    def test_update_keeps_loader_record(self):
        self.install()
        record = self.game / PLUGIN / "installed.json"
        old = json.loads(record.read_text(encoding="utf-8"))
        record.write_text(json.dumps({**old, "Version": "0.0.1"}), encoding="utf-8")
        (self.game / PLUGIN / "zh.pack").write_bytes(b"old")
        self.assertIn("已更新到", self.install())
        self.assertEqual((self.game / PLUGIN / "zh.pack").read_bytes(), self.files["plugin/zh.pack"])
        self.uninstall()
        self.assertEqual(tree(self.game), self.clean)

    def test_existing_loader_is_untouched(self):
        self.loader()
        (self.game / "doorstop_config.ini").write_text("[General]\nenabled = true\n# 玩家自己改过\n", encoding="utf-8")
        other = self.game / "BepInEx/plugins/Other/Other.dll"
        other.parent.mkdir(parents=True)
        other.write_bytes(b"other")
        before = tree(self.game)
        self.install()
        after = tree(self.game)
        self.assertEqual({k: after[k] for k in before}, before)
        self.ran()
        self.assertIn("不是汉化装的", self.uninstall())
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

    def test_loader_is_handed_over_to_assistant(self):
        """日常助手还在用 BepInEx：清单并进它的安装记录，由它最后收尾。"""
        self.install()
        theirs = self.game / "BepInEx/plugins/AliceGearAssistant"
        theirs.mkdir(parents=True)
        (theirs / "AliceGearAssistant.dll").write_bytes(b"x")
        record = theirs / "installed.json"
        record.write_text('{"version":"1","plugin":["p"],"loader":["own.txt"],"backup":[]}', encoding="utf-8")
        self.uninstall()
        after = json.loads(record.read_text(encoding="utf-8"))
        self.assertIn("winhttp.dll", after["loader"])
        self.assertIn("own.txt", after["loader"])
        self.assertEqual((after["version"], after["plugin"]), ("1", ["p"]))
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
        self.assertIn("BepInEx Broken", cli("status", self.game)[1])
        self.install()
        self.assertIn("enabled = true", config.read_text())
        self.uninstall()
        self.assertEqual(tree(self.game), self.clean)

    def test_conflicts(self):
        (self.game / "winhttp.dll").write_bytes(self.files["loader/winhttp.dll"])
        self.refused("install", "别的 mod 工具")
        self.loader()       # 装了 BepInEx，但配置被别的工具改成加载它自己
        (self.game / "doorstop_config.ini").write_text("[General]\nenabled = true\ntarget_assembly = UnityModManager\\UnityModManager.dll\n")
        self.refused("install", "别的 mod 工具")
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
        (self.game / "winhttp.dll").write_bytes(b"")
        self.assertIn("BepInEx Broken", cli("status", self.game)[1])
        self.install()
        for n, data in self.files.items():
            if n.startswith("loader/"):
                self.assertEqual((self.game / n[7:]).read_bytes(), data, n)
        (self.game / PLUGIN / "zh.pack").unlink()
        self.assertIn("汉化缺文件", cli("status", self.game)[1])
        self.install()
        self.uninstall()
        self.assertEqual(tree(self.game), self.clean)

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
        self.assertIn("不是汉化装的", self.uninstall())
        self.assertEqual(tree(self.game), before)

    def test_players_disabled_loader(self):
        self.loader()
        config = self.game / "doorstop_config.ini"
        config.write_text("[General]\nenabled = false\ntarget_assembly = BepInEx\\core\\BepInEx.Preloader.dll\n")
        before = tree(self.game)
        self.install()
        self.assertIn("enabled = true", config.read_text())
        self.uninstall()
        self.assertEqual(tree(self.game), before)

    def test_uninstall_can_be_retried(self):
        self.install()
        lock = self.game / PLUGIN / "zh.pack"
        holder = subprocess.Popen(["powershell", "-NoProfile", "-Command", f"$f=[IO.File]::Open('{lock}','Open','Read','Read'); 'ok'; Start-Sleep 30"], stdout=subprocess.PIPE)
        try:
            holder.stdout.readline()
            self.assertEqual(cli("uninstall", self.game)[0], 1)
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
            self.install()
            self.assertFalse([f for f in self.game.rglob("*") if ".zhcn-" in f.name])
            if i % 2:
                self.uninstall()
                self.assertEqual(tree(self.game), self.clean, i)

    def test_antivirus_between_write_and_swap(self):
        code = "import sys,os,time\np=sys.argv[1]\nprint('ok',flush=True)\nt=time.time()+20\nwhile time.time()<t:\n    try: os.remove(p); break\n    except OSError: pass"
        watcher = subprocess.Popen([sys.executable, "-c", code, str(self.game / "winhttp.dll.zhcn-new")], stdout=subprocess.PIPE)
        watcher.stdout.readline()
        got, out = cli("install", self.game)
        watcher.kill()
        watcher.communicate()
        self.assertEqual(got, 1, out)
        self.assertIn("杀毒软件", out)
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
        self.assertEqual(tree(self.game), self.clean)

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
            self.assertEqual(tree_except(self.game, lock), before, "要还原，也不能留下临时文件")
        finally:
            holder.kill()
            holder.communicate()
        self.install()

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

    def test_bad_record(self):
        self.install()
        outside = self.top / "重要.txt"
        outside.write_text("x")
        record = self.game / PLUGIN / "installed.json"
        r = json.loads(record.read_text(encoding="utf-8"))
        record.write_text(json.dumps({"Version": "1", "Loader": r["Loader"] + ["..\\重要.txt", str(outside), "a|b", "", "."], "Plugin": ["..\\重要.txt"]}), encoding="utf-8")
        self.uninstall()
        self.assertTrue(outside.exists())
        self.assertEqual(tree(self.game), self.clean)
        self.install()
        record.write_text("坏了{", encoding="utf-8")
        self.assertIn("已装 未知版本", cli("status", self.game)[1])
        self.uninstall()
        self.assertFalse((self.game / PLUGIN).exists())


def tree_except(folder, skip):
    return {str(p.relative_to(folder)): hashlib.md5(p.read_bytes()).hexdigest() if p.is_file() else "dir" for p in folder.rglob("*") if p != skip}


if __name__ == "__main__":
    unittest.main()
