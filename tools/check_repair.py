"""使用真实旧加载器和历代汉化，验证残件修复和手放文件的升级、卸载。全程在新目录操作。"""
import argparse
import hashlib
import json
import subprocess
import tempfile
import zipfile
from pathlib import Path

from check_upgrade import ZH, RECORD, digest, save, stage, tree, verify

PROXY = 'winhttp.dll'
CONFIG = 'doorstop_config.ini'
PRELOADER = r'BepInEx\core\BepInEx.Preloader.dll'
LEGACY_ZIP = '2af69fe0aaf821e95c4cd3e4d53860e667c54648f97dca6f971a5bcd3c22aa34'
NEW_PROXY = '0f39399eba05dea9419781187ae2a6b0555afcdf1859f1319b6213be7729013b'
NEW_PRELOADER = '80abc22c8d77622f1af422686749f572a8ee6606b922b8346fe110c0f628817c'


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--candidate', type=Path, required=True)
    cli.add_argument('--history', type=Path, nargs='*', default=[])
    cli.add_argument('--assistant', type=Path, help='可选，联测旧引导交接')
    cli.add_argument('--legacy-loader', type=Path, help='官方 BepInEx_x64_5.4.21.0.zip')
    cli.add_argument('--evidence', type=Path, required=True)
    args = cli.parse_args()
    if args.assistant and not args.legacy_loader:
        cli.error('联测需要 --legacy-loader')
    args.evidence.mkdir(parents=True, exist_ok=False)
    result = args.evidence / 'repair.json'
    with tempfile.TemporaryDirectory(prefix='安装回归 ') as tmp:
        root = Path(tmp).resolve()
        exes = [stage(f, root / str(i)) for i, f in enumerate([args.candidate] + args.history)]
        report = {'exe': [digest(e) for e in exes], 'cases': []}

        def update():
            result.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')

        def fresh(title):
            g = root / ('游戏 目录 ' + str(len(report['cases'])))
            save(g / 'alice_main.exe', b'fixture')
            save(g / 'alice_main_Data/globalgamemanagers', b'fixture')
            report['cases'].append({'title': title, 'steps': []})
            return g

        def run(cmd, n=0, conflict=False):
            exe = helper if n == -1 else exes[n]
            command = [exe, '--' + cmd, '--game', game] if n == -1 else [exe, '--cli', cmd, game]
            verify(game.is_relative_to(root), '只允许操作新建的模拟目录')
            p = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, cwd=exe.parent, timeout=110,
                               creationflags=subprocess.CREATE_NO_WINDOW)
            message = p.stdout.decode('utf8', 'replace').replace(str(root), '<隔离目录>')
            files = tree(game)
            report['cases'][-1]['steps'].append(dict(index=n, command=cmd, status=p.returncode, files=files, message=message))
            update()
            verify(p.returncode == 0 or conflict and p.returncode == 4 and files == before, message)
            if cmd == 'status':
                verify('BepInEx Good' in message, message)
            return files

        if args.legacy_loader:
            verify(digest(args.legacy_loader) == LEGACY_ZIP, '旧加载器包来源不符')
            report['legacy'] = LEGACY_ZIP
            with zipfile.ZipFile(args.legacy_loader) as src:
                old = {str(Path(i.filename)): src.read(i) for i in src.infolist() if not i.is_dir()}
            for title, omitted in [('仅旧代理和配置', set(old) - {PROXY, CONFIG}), ('缺代理', {PROXY}),
                                   ('缺配置', {CONFIG}), ('缺预载', {PRELOADER}), ('完整旧引导', set())]:
                game = fresh(title)
                for k, v in old.items():
                    if k not in omitted:
                        save(game / k, v)
                before = tree(game)
                for cmd in ['install', 'status', 'install']:
                    files = run(cmd)
                    expected = (NEW_PROXY, NEW_PRELOADER) if omitted else (before[PROXY], before[PRELOADER])
                    verify((files.get(PROXY), files.get(PRELOADER)) == expected, title + ' 代理和预载入口错配')
                    section = b'[General]' if omitted else b'[UnityDoorstop]'
                    verify(section in (game / CONFIG).read_bytes(), title + ' 配置与代理错配')
                remaining = run('uninstall')
                verify(all(remaining.get(k) == v for k, v in before.items()), title + ' 原件有改动')
                verify(all(k in before or k.startswith('AliceGear-保留\\') for k in remaining), title + ' 有意外残留')

            if args.assistant:
                helper = stage(args.assistant, root / '助手', True)
                report['assistant'] = digest(helper)
                # 两代中相同的官方文件也要留下，尤其是先换代再把引导交给另一方的路径。
                for item in [r'BepInEx\core\HarmonyXInterop.dll', PROXY, CONFIG, PRELOADER, None]:
                    for order in ('AZAZ', 'AZZA', 'ZAAZ', 'ZAZA'):
                        game = fresh(f'旧引导交接 {item or "完整"} {order}')
                        case = report['cases'][-1]
                        for k, v in old.items():
                            if k != item:
                                save(game / k, v)
                            elif k.endswith('HarmonyXInterop.dll'):
                                save(game / k, v[:128])
                        before = tree(game)
                        case['before'] = before
                        for step, name in enumerate(order):
                            damaged = item is not None and item.endswith('HarmonyXInterop.dll')
                            after = run('install' if step < 2 else 'uninstall', -1 if name == 'A' else 0,
                                        step == 0 and name == 'A' and damaged)
                        case['left'] = [k for k in after if k not in before and not k.startswith('AliceGear-保留\\')]
                        for k, v in before.items():
                            verify(after.get(k) == v or item is not None and any(
                                p.startswith('AliceGear-保留\\') and p.endswith('\\' + k) and h == v
                                for p, h in after.items()), '交接丢失原件 ' + k)
                        update()

            # 玩家在两款工具装好后再解压官方旧引导。相同字节的组件也属于这套引导。
            for first, last in [('Z', 'Z')] + ([
                ('AZ', 'AZ'), ('AZ', 'ZA'), ('ZA', 'AZ'), ('ZA', 'ZA'), ('A', 'A')
            ] if args.assistant else []):
                game = fresh(f'后盖完整旧引导 {first} {last}')
                for name in first:
                    run('install', -1 if name == 'A' else 0)
                for k, v in old.items():
                    save(game / k, v)
                original = {k: digest(game / k) for k in old}
                report['cases'][-1]['covered'] = original
                for name in last:
                    after = run('uninstall', -1 if name == 'A' else 0)
                    for k, v in original.items():
                        verify(after.get(k) == v, '后盖引导有缺损 ' + k)

        # 先实装提取各版本插件目录，再手放到另一全新游戏目录。没有安装记录，没有冒充记录。
        for n in range(len(exes)):
            game = fresh('安装样本 ' + str(n))
            run('install', n)
            manual = {p.relative_to(game): p.read_bytes() for p in (game / ZH).rglob('*')
                      if p.is_file() and p != game / RECORD}
            verify(manual and not any('installed.json' in p.name for p in manual), '手放样本不纯')
            if n == 0:
                current = manual
            game = fresh('手放 ' + str(n))
            case = report['cases'][-1]
            for k, v in manual.items():
                save(game / k, v)
            save(game / ZH / 'custom.tsv', b'custom')
            case['before'] = tree(game)
            run('install')
            verify(all((game / k).read_bytes() == v for k, v in current.items()), '新版载荷不完整')
            run('install')
            after = run('uninstall')
            verify((game / ZH / 'custom.tsv').read_bytes() == b'custom', '自定义词库丢失')
            case['result'] = {}
            for path, data in manual.items():
                sha = hashlib.sha256(data).hexdigest()
                copies = [p for p, h in after.items() if h == sha and p.endswith(str(path))]
                status = '原位' if str(path) in copies else '另存' if copies else '已清理'
                case['result'][str(path)] = status
                update()
                verify(copies or current.get(path) == data, '未留存与本版内容不同的手动文件 ' + str(path))
        report['passed'] = True
        update()
        print(len(report['cases']), '组通过，见', result)


if __name__ == '__main__':
    main()
