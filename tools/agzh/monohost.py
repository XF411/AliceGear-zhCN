"""用游戏自带的 Mono 运行库跑一个 .NET 程序，由 hooks.py 在单独的进程里调用。不启动游戏，只读它的文件。

python monohost.py 游戏目录 程序集搜索路径 程序.exe [参数…]
"""
import ctypes
import os
import sys


def main(game, search, exe, *args):
    root = os.path.join(game, "MonoBleedingEdge")
    mono = ctypes.WinDLL(os.path.join(root, "EmbedRuntime", "mono-2.0-bdwgc.dll"))
    ctypes.WinDLL(os.path.join(root, "EmbedRuntime", "MonoPosixHelper.dll"))      # 解压要用，游戏里也是事先载入的

    def call(name, *values, returns=None):
        fn = getattr(mono, name)
        fn.restype = returns
        fn.argtypes = [ctypes.c_char_p if v is None or isinstance(v, bytes) else ctypes.c_void_p for v in values]
        return fn(*values)

    pointer = ctypes.c_void_p
    call("mono_set_dirs", root.encode(), os.path.join(root, "etc").encode())
    call("mono_set_assemblies_path", search.encode())
    call("mono_config_parse", None)
    domain = pointer(call("mono_jit_init_version", b"agzh", b"v4.0.30319", returns=pointer))
    call("mono_domain_set_config", domain, os.path.dirname(exe).encode(), (exe + ".config").encode())
    assembly = pointer(call("mono_domain_assembly_open", domain, exe.encode(), returns=pointer))
    if not assembly:
        raise SystemExit("打不开 " + exe)
    argv = (ctypes.c_char_p * (len(args) + 1))(exe.encode(), *(a.encode() for a in args))
    run = mono.mono_jit_exec
    run.argtypes = [pointer, pointer, ctypes.c_int, pointer]
    code = run(domain, assembly, len(argv), argv)
    sys.stdout.flush()
    os._exit(code & 0xFF)       # 不做运行库清理，直接结束进程


if __name__ == "__main__":
    main(*sys.argv[1:])
