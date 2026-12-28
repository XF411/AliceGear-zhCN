"""在独立临时目录验证新汉化和日常助手同一目录的互斥协议。"""
import argparse
import ctypes
import hashlib
import json
import subprocess
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

from check_upgrade import digest, save, stage, tree, verify


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("zh", type=Path)
    p.add_argument("assistant", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    args.out.mkdir(exist_ok=False, parents=True)
    result = {"steps": []}
    win = ctypes.WinDLL("kernel32", use_last_error=True)
    win.OpenMutexW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    win.OpenMutexW.restype = wintypes.HANDLE
    win.CloseHandle.argtypes = [wintypes.HANDLE]
    win.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    win.ReleaseMutex.argtypes = [wintypes.HANDLE]
    with tempfile.TemporaryDirectory(prefix="AliceGear 测试 ") as tmp:
        root = Path(tmp).resolve()
        exes = {"汉化": stage(args.zh, root / "zh"), "助手": stage(args.assistant, root / "as", True)}
        result["sha256"] = {k: digest(v) for k, v in exes.items()}
        game = root / "游戏 & 测试 (1)"
        save(game / "alice_main.exe", b"fixture")
        save(game / "alice_main_Data/globalgamemanagers", b"fixture")
        for path in ["config/BepInEx.cfg", "LogOutput.log", "cache/chainloader_typeloader.dat",
                     "cache/harmony_interop_cache.dat"]:
            save(game / "BepInEx" / path, path.encode("ascii"))
        initial = tree(game)
        name = "Local\\AliceGear.Install." + hashlib.sha256(str(game).upper().encode()).hexdigest().upper()

        def begin(key, action):
            exe = exes[key]
            command = [exe, "--cli", action, game] if key == "汉化" else [exe, "--" + action, "--game", game]
            return subprocess.Popen(command, cwd=exe.parent, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    creationflags=subprocess.CREATE_NO_WINDOW)

        def done(proc, key, action, accepted=True):
            output = proc.communicate(timeout=100)[0].decode("utf-8", "replace").replace(str(root), "<隔离目录>")
            result["steps"].append([key, action, proc.returncode, output[:350]])
            (args.out / "parallel.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            verify((proc.returncode == 0) == accepted, output)
            if not accepted:
                verify("安装器" in output or "正在" in output, "拒绝原因不是并发 " + output)

        for owner, peer in (("汉化", "助手"), ("助手", "汉化")):
            process = begin(owner, "install")
            handle = other = None
            deadline = time.monotonic() + 35
            try:
                while time.monotonic() < deadline and process.poll() is None:
                    handle = win.OpenMutexW(0x100001, False, name)
                    if handle:
                        # 创建命名对象和首个进程实际持锁之间可能有间隔。不得在此抢到锁后一直等首进程退出。
                        state = win.WaitForSingleObject(handle, 0)
                        if state == 258:  # WAIT_TIMEOUT，确认另一进程正在持锁
                            break
                        verify(state == 0, "初次检查时锁异常")
                        verify(win.ReleaseMutex(handle), "未能归还测试进程取得的空闲锁")
                        win.CloseHandle(handle)
                        handle = None
                    time.sleep(0.001)
                verify(handle, owner + "未取得约定的互斥锁")
                # 主进程结束后测试进程继续持锁，避免较慢的另一安装器取锁时原进程已经结束。
                other = begin(peer, "install")
                status = win.WaitForSingleObject(handle, 50000)
                verify(status == 0, "首个安装器未正常释放")
                try:
                    done(process, owner, "install")
                    snapshot = tree(game)
                    done(other, peer, "install", False)
                    verify(snapshot == tree(game), "拒绝安装仍更改文件")
                    done(begin(peer, "uninstall"), peer, "uninstall", False)
                    verify(snapshot == tree(game), "拒绝卸载仍更改文件")
                finally:
                    win.ReleaseMutex(handle)
            finally:
                if handle:
                    win.CloseHandle(handle)
                if process.poll() is None:
                    process.communicate(timeout=100)
                if other is not None and other.poll() is None:
                    other.communicate(timeout=100)
            done(begin(peer, "install"), peer, "install")
            for key in (owner, peer):
                done(begin(key, "uninstall"), key, "uninstall")
            verify(initial == tree(game), "重试后有残留或原件变化")
        result["passed"] = True
        result["originals"] = initial
        (args.out / "parallel.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(len(result["steps"]), "次跨工具调用通过")


if __name__ == "__main__":
    main()
