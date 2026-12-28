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

        def run(cmd, n=0):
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
            verify(p.returncode == 0, message)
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
                            after = run('install' if step < 2 else 'uninstall', -1 if name == 'A' else 0)
                        case['left'] = [k for k in after if k not in before and not k.startswith('AliceGear-保留\\')]
                        if item == CONFIG:
                            verify(CONFIG not in after, '原来缺失的启动配置未被收走')
                        for k, v in before.items():
                            verify(after.get(k) == v or item is not None and any(
                                p.startswith('AliceGear-保留\\') and p.endswith('\\' + k) and h == v
                                for p, h in after.items()), '交接丢失原件 ' + k)
                        update()

                short = b'[UnityDoorstop]\r\nenabled=true\r\ntargetAssembly=BepInEx\\core\\BepInEx.Preloader.dll\r\n'
                for preset in (True, False):
                    for order in ('AZAZ', 'AZZA'):
                        game = fresh(f'旧配置短模板 {"预置" if preset else "已编辑"} {order}')
                        for k, v in old.items():
                            if k != CONFIG:
                                save(game / k, v)
                        if preset:
                            save(game / CONFIG, short)
                        before = tree(game)
                        run('install', -1)
                        run('install')
                        verify((game / CONFIG).read_bytes() == short, '旧配置模板内容变化')
                        expected = short if preset else short + b'[Custom]\r\nenabled=false\r\n'
                        if not preset:
                            save(game / CONFIG, expected)
                        for operation in order[2:]:
                            after = run('uninstall', -1 if operation == 'A' else 0)
                        verify(all(after.get(k) == v for k, v in before.items()), '旧引导原件有改动')
                        verify((game / CONFIG).read_bytes() == expected, '误删预置或已编辑的旧配置')

                game = fresh('新配置模板保留错代的后盖短模板')
                run('install')
                entire = (game / CONFIG).read_bytes()
                save(game / CONFIG, short)
                run('uninstall')
                verify((game / CONFIG).read_bytes() == short, '丢失后盖的短模板')
                for preset, extra in [(True, b''), (True, b'[Custom]\r\nenabled=false\r\n'), (False, b'')]:
                    game = fresh('旧代理下整份新配置' + ('预置其他节' if extra else '预置' if preset else '后盖'))
                    for k, v in old.items():
                        if k != CONFIG:
                            save(game / k, v)
                    if preset:
                        save(game / CONFIG, entire + extra)
                    run('install', -1)
                    run('install')
                    verify((game / CONFIG).read_bytes() == short, '未使用短模板')
                    if not preset:
                        save(game / CONFIG, entire)
                    run('uninstall', -1)
                    run('uninstall')
                    verify((game / CONFIG).read_bytes() == entire + extra, '丢失整份新配置')
                    verify(not (game / (CONFIG + '.zhcn-backup')).exists(), '整份新配置备份未收回')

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

            # 在安装之前主动关闭的引导，由最后一个工具恢复。后装不同版本则原地保留。
            game = fresh('取随包引导')
            run('install')
            current_loader = {str(p.relative_to(game)): p.read_bytes() for p in game.rglob('*')
                              if p.is_file() and (p.parent == game and p.name not in ('alice_main.exe',)
                              or p.parent == game / 'BepInEx' / 'core')}
            verify(len(current_loader) == 22 and current_loader.get(CONFIG) and current_loader.get(PROXY), '未取得当前发行引导')
            run('uninstall')
            for version, base, key in [('旧', old, b'enabled=true'), ('随包', current_loader, b'enabled = true')]:
                disabled = key.replace(b'true', b'false')
                private = b'\r\n[Custom]\r\nenabled=false\r\n'
                verify(key in base[CONFIG], '测试用的启动配置格式变化')
                off = base[CONFIG].replace(key, disabled, 1) + private
                orders = [('Z', 'Z')]
                if args.assistant:
                    orders += [('AZ', 'AZ'), ('AZ', 'ZA'), ('ZA', 'AZ'), ('ZA', 'ZA'), ('A', 'A')]
                for first, last in orders:
                    game = fresh(f'预装禁用{version}引导 {first} {last}')
                    case = report['cases'][-1]
                    for k, v in base.items():
                        save(game / k, off if k == CONFIG else v)
                    before = case['before'] = tree(game)
                    for cmd, seq in [('install', first), ('uninstall', last)]:
                        for pos, name in enumerate(seq):
                            files = run(cmd, -1 if name == 'A' else 0)
                            final = cmd == 'uninstall' and pos == len(seq)-1
                            expect = off if final else base[CONFIG] + private
                            verify((game / CONFIG).read_bytes() == expect, '启用、还原或其他节不符 ' + case['title'])
                            verify(all(files.get(k) == h for k, h in before.items() if k != CONFIG),
                                   '预装引导其他原件被改动 ' + case['title'])
                    case['left'] = [k for k in files if k not in before]
                    update()

                    # 先原地重现禁用状态，再从相同的初始状态改用另一整套引导。
                    game = fresh(f'预装禁用{version}后换代 {first} {last}')
                    case = report['cases'][-1]
                    for k, v in base.items():
                        save(game / k, off if k == CONFIG else v)
                    for name in first:
                        run('install', -1 if name == 'A' else 0)
                    replacement = old if base is current_loader else current_loader
                    for k, v in replacement.items():
                        save(game / k, v)
                    before = case['before'] = tree(game)
                    for name in last:
                        after = run('uninstall', -1 if name == 'A' else 0)
                        verify(all(after.get(k) == before[k] for k in replacement),
                               '玩家后装的引导或配置未原样保留 ' + case['title'])
                        verify(any(h == hashlib.sha256(off).hexdigest() for h in after.values()),
                               '玩家最初的禁用配置没有保留 ' + case['title'])
                    case['left'] = [k for k in after if k not in before]
                    update()

            # 玩家自装核心保留修好的组件，错代预装按能否核实实际写入版本分别处理。
            missing = r'BepInEx\core\MonoMod.Utils.dll'
            for label, base, skip, cfg, keep in [
                ('旧引导缺工具库', old, missing, old[CONFIG], False),
                ('当前引导缺工具库', current_loader, missing, current_loader[CONFIG], False),
                ('旧引导配新开关', old, None, current_loader[CONFIG].replace(b'enabled = true', b'enabled = false', 1), False),
                ('新核心配旧配置', current_loader, None, old[CONFIG], True),
                ('新核心缺代理配旧配置', current_loader, PROXY, old[CONFIG], True),
            ]:
                game = fresh(label)
                case = report['cases'][-1]
                for k, v in base.items():
                    if k != skip:
                        save(game / k, cfg if k == CONFIG else v)
                before = case['before'] = tree(game)
                run('install')
                run('install')
                run('status')
                verify('BepInEx Good' in case['steps'][-1]['message'], '修复后仍无法启动 ' + label)
                after = run('uninstall')
                for k, v in before.items():
                    if keep and k == CONFIG:
                        verify(after.get(k + '.zhcn-backup') == v and
                               after.get(k) == hashlib.sha256(current_loader[CONFIG]).hexdigest() and
                               CONFIG + '.zhcn-backup' in case['steps'][-1]['message'], '错代配置保留或提示不符 ' + label)
                    else:
                        verify(after.get(k) == v, '预装原件未放回 ' + k + ' ' + label)
                if skip == missing:
                    verify(after.get(skip) == hashlib.sha256(current_loader[skip]).hexdigest()
                           and skip in case['steps'][-1]['message'] and '安装时补上的文件也留着' in case['steps'][-1]['message'],
                           '未保留或未提示补上的组件 ' + label)
                case['left'] = [k for k in after if k not in before]
                update()

            if args.assistant:
                # 两种用户编辑时点。两款工具均要把原位文件和可直接打开的备份路径说清楚。
                off = b"# mine\r\n[General]\r\nenabled=false\r\ntarget_assembly=BepInEx\\core\\BepInEx.Preloader.dll\r\n"
                for phase in ('双装后', '助手前'):
                    for ending in ('AZ', 'ZA'):
                        game = fresh('配置编辑 ' + phase + ' 卸载 ' + ending)
                        case = report['cases'][-1]
                        config = game / CONFIG
                        backup = game / (CONFIG + '.zhcn-backup')
                        save(config, off)
                        run('install')
                        if phase == '双装后':
                            run('install', -1)
                            save(config, config.read_bytes() + b'# added\r\n')
                            run('install', -1)
                        else:
                            save(config, off + b'# note\r\n')
                            run('install', -1)
                            run('install')
                        edited = off.replace(b'false', b'true') + (b'# added\r\n' if phase == '双装后' else b'# note\r\n')
                        for name in ending:
                            run('uninstall', -1 if name == 'A' else 0)
                            verify(config.read_bytes() == edited and backup.read_bytes() == off,
                                   '配置或原备份丢失 ' + case['title'])
                        message = case['steps'][-1]['message'].replace('<隔离目录>', str(root))
                        for file, content in ((config, edited), (backup, off)):
                            line = next((s for s in message.splitlines() if s.endswith(str(file))), '')
                            verify(line and Path(line[line.index(str(file)):]).read_bytes() == content,
                                   '未按提示找到实际文件 ' + case['title'] + ' ' + file.name)
                        update()

            # 旧版按整份 UTF-8 改开关，跨节启用并丢失 BOM。新版只保留有证据的文件。
            original = (b"\xef\xbb\xbf[General]\r\ntarget_assembly = BepInEx/core/BepInEx.Preloader.dll\r\n"
                        b"enabled = false\r\n[Mine]\r\nenabled = false\r\n# \xd6\xd0\xce\xc4\r\n")
            for n in range(len(exes)):
                game = fresh('多节与旧版启动配置 ' + str(n))
                case = report['cases'][-1]
                for k, v in current_loader.items():
                    save(game / k, original if k == CONFIG else v)
                case['before'] = tree(game)
                path = game / CONFIG
                side = game / (CONFIG + '.zhcn-backup')
                run('install', n)
                initial = path.read_bytes()
                run('install')
                current = path.read_bytes()
                run('uninstall')
                message = case['steps'][-1]['message'].replace('<隔离目录>', str(root))
                if n == 0 or initial == original.replace(b'false', b'true', 1):
                    verify(current == original.replace(b'false', b'true', 1)
                           and path.read_bytes() == original and any(line.endswith(str(path)) for line in message.splitlines()), '多节配置未正确恢复')
                else:
                    verify(current == initial == path.read_bytes() and side.read_bytes() == original
                           and all(any(line.endswith(str(f)) for line in message.splitlines()) for f in (path, side)), '旧版修改的多节配置或提示不符')
                update()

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
