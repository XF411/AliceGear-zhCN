"""汉化工具入口。用法见 tools/README.md，或 python tools/l10n.py -h"""
import argparse
import importlib
import sys


def main():
    ap = argparse.ArgumentParser(description="《爱丽丝机甲》简体中文汉化工具")
    sub = ap.add_subparsers(dest="cmd", required=True)
    game = argparse.ArgumentParser(add_help=False)
    game.add_argument("--game", help="游戏目录；默认自动查找，也可设环境变量 AGA_GAME")
    game.add_argument("--cache", help="游戏资源缓存目录，默认在 LocalLow 下")

    p = sub.add_parser("extract", parents=[game], help="从自己的游戏提取日文到 /extracted/")
    p.add_argument("--all-prefabs", action="store_true", help="连零散资源包里的预制体文字也扫（慢）")
    p = sub.add_parser("verify", parents=[game], help="核对提取的字符串和游戏里拿到的一致")
    p.add_argument("--runtime", metavar="文件", help="改为核对插件的诊断日志")
    sub.add_parser("hooks", parents=[game], help="在游戏自带的运行库里核对插件的挂点和打好的包，不启动游戏")
    sub.add_parser("diff", help="游戏更新后，列出新增、改动、消失的文本")
    sub.add_parser("status", help="翻译进度")
    p = sub.add_parser("lint", help="检查译文")
    p.add_argument("--warnings", action="store_true", help="同时列出警告")
    p = sub.add_parser("pack", help="生成 dist/zh.pack")
    p.add_argument("--out", help="输出文件")

    p = sub.add_parser("batch", help="切翻译批次、合并译文")
    act = p.add_subparsers(dest="action", required=True)
    m = act.add_parser("make", help="切批次到 /extracted/batches/")
    m.add_argument("--cat", nargs="+", help="只切这些类别；默认全部。主数据排在剧情前面，各自按给出的顺序")
    m.add_argument("--chars", type=int, default=6000, help="每批大约多少字原文，默认 6000")
    m.add_argument("--limit", type=int, default=0, help="最多切几批，默认不限")
    m = act.add_parser("merge", help="合并译好的 *.out.json")
    m.add_argument("name", nargs="*", help="批次名；默认全部已交回的")
    act.add_parser("status", help="列出未完成的批次")

    args = ap.parse_args()
    for f in (sys.stdout, sys.stderr):
        f.reconfigure(encoding="utf-8")
    importlib.import_module("agzh." + args.cmd).main(args)


if __name__ == "__main__":
    main()
