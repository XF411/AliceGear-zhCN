"""在 NTFS 隔离目录验证浏览器下载标记和玩家预装的三个版本的 BepInEx 5。"""
import argparse
import json
import subprocess
import tempfile
import zipfile
from pathlib import Path

from check_upgrade import digest, save, stage, tree, verify
from check_repair import LEGACY_ZIP


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--history', type=Path, nargs='*', default=[])
    parser.add_argument('--legacy-loader', type=Path, required=True)
    parser.add_argument('--compatible-loader', type=Path, required=True)
    parser.add_argument('--bundled-loader', type=Path, required=True)
    parser.add_argument('--evidence', type=Path, required=True)
    args = parser.parse_args()
    args.evidence.mkdir(parents=True, exist_ok=False)
    verify(digest(args.legacy_loader) == LEGACY_ZIP, '旧版引导来源不符')
    with zipfile.ZipFile(args.legacy_loader) as src:
        old = {str(Path(i.filename)): src.read(i) for i in src.infolist() if not i.is_dir()}
    # 只取同名的引导文件，不读取玩家的插件、日志和设置目录。
    modern = {key: (args.compatible_loader / key).read_bytes() for key in old
              if (args.compatible_loader / key).is_file()}
    verify(set(old) <= set(modern), '5.4.23.4 引导缺文件')
    with zipfile.ZipFile(args.bundled_loader) as src:
        latest = {str(Path(i.filename)): src.read(i) for i in src.infolist() if not i.is_dir()}
    verify(set(old) <= set(latest), '随包引导缺文件')
    verify(modern['winhttp.dll'] != latest['winhttp.dll'], '另版引导必须与随包代理不同')
    with tempfile.TemporaryDirectory(prefix='下载标记 ') as tmp:
        root = Path(tmp).resolve()
        exe = stage(args.candidate, root / '本次')
        mark = Path(str(exe) + ':Zone.Identifier')
        zone = b'[ZoneTransfer]\r\nZoneId=3\r\n'
        mark.write_bytes(zone)
        history = [stage(src, root / str(i)) for i, src in enumerate(args.history)]
        results = {'exe': digest(exe), 'history': list(map(digest, history)), 'cases': []}
        failed = 0
        for name, files in [('5.4.21.0', old), ('5.4.23.4', modern), ('5.4.23.6', latest)]:
            for idx, previous in enumerate([None] + history):
                game = root / f'测试 {name} {idx}'
                save(game / 'alice_main.exe', b'fixture')
                save(game / 'alice_main_Data/globalgamemanagers', b'fixture')
                for key, data in files.items():
                    save(game / key, data)
                if previous is None:
                    for key in files:
                        if key.lower().endswith('.dll'):
                            Path(str(game / key) + ':Zone.Identifier').write_bytes(zone)
                original = tree(game)
                case = {'loader': name, 'previous': idx, 'before': original, 'steps': []}
                results['cases'].append(case)
                seq = ([(previous, 'install')] if previous else []) + [
                    (exe, op) for op in ('install', 'status', 'install', 'uninstall')]
                for tool, op in seq:
                    verify(mark.read_bytes() == zone, '网络标记丢失')
                    p = subprocess.run([tool, '--cli', op, game], cwd=tool.parent, timeout=110,
                                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                       creationflags=subprocess.CREATE_NO_WINDOW)
                    now = tree(game)
                    message = p.stdout.decode('utf8', 'replace').replace(str(root), '<隔离目录>')
                    ok = (p.returncode == 0 and all(now.get(k) == v for k, v in original.items())
                          and (op != 'status' or 'BepInEx Good' in message))
                    case['steps'].append({'command': op, 'status': p.returncode, 'message': message,
                                          'files': now, 'marked': tool == exe, 'pass': ok})
                    if not ok:
                        failed += 1
                        break
                (args.evidence / 'results.json').write_text(
                    json.dumps(results, ensure_ascii=False, indent=2), encoding='utf8')
        # 让核心和其他组件分别在写入、放回途中被占用。只有测试自己的临时副本会被锁住。
        for action in ('install', 'uninstall'):
            for missing in ('winhttp.dll', r'BepInEx\core\BepInEx.Preloader.dll'):
                for component in (('BepInEx.dll', 'HarmonyXInterop.dll', 'doorstop_config.ini', '配置占用两次')
                                  if action == 'uninstall' else ('BepInEx.dll', 'HarmonyXInterop.dll')):
                    attempts = 2 if component == '配置占用两次' else 1
                    if attempts == 2:
                        component = 'doorstop_config.ini'
                    game = root / f'占用 {len(results["cases"])}'
                    save(game / 'alice_main.exe', b'fixture')
                    save(game / 'alice_main_Data/globalgamemanagers', b'fixture')
                    for key, data in old.items():
                        if component == 'doorstop_config.ini' and key.endswith('MonoMod.Utils.dll'):
                            save(game / key, bytes(len(data)))
                        elif key != missing:
                            save(game / key, data)
                    before = tree(game)
                    case = {'action': action, 'missing': missing, 'lock': component, 'attempts': attempts, 'before': before, 'steps': []}
                    results['cases'].append(case)

                    def step(op):
                        p = subprocess.run([exe, '--cli', op, game], cwd=exe.parent, timeout=110,
                                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                           creationflags=subprocess.CREATE_NO_WINDOW)
                        message = p.stdout.decode('utf8', 'replace').replace(str(root), '<隔离目录>')
                        case['steps'].append(dict(command=op, status=p.returncode, files=tree(game), message=message))
                        return p.returncode

                    if action == 'uninstall':
                        verify(step('install') == 0, '预装失败')
                    # Windows 文件对象允许并发读，但不允许替换正在打开的文件。
                    locked = game if component == 'doorstop_config.ini' else game / 'BepInEx/core'
                    with (locked / component).open('rb'):
                        blocked = [step(action) for _ in range(attempts)]
                    verb = '安装' if action == 'install' else '卸载'
                    rel = str((locked / component).relative_to(game))
                    check = f'{verb}没有完成：{rel} 正被别的程序占着。请关掉占用它的程序（或者重启电脑），再点一次{verb}'
                    case['identified'] = all(check in s['message'] for s in case['steps'][-attempts:])
                    rc = step('uninstall')
                    after = tree(game)
                    case['pass'] = case['identified'] and all(blocked) and rc == 0 and all(after.get(k) == h for k, h in before.items())
                    case['left'] = [key for key in after if key not in before and not key.startswith('AliceGear-保留\\')]
                    if not case['pass'] or any(not key.endswith('.zhcn-backup') for key in case['left']):
                        failed += 1
                    (args.evidence / 'results.json').write_text(
                        json.dumps(results, ensure_ascii=False, indent=2), encoding='utf8')
    print(len(results['cases']), '组，有问题', failed, '组')
    verify(not failed, '下载标记与旧版兼容验证未通过')


if __name__ == '__main__':
    main()
