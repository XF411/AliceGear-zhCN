"""补单件后，玩家另行解压一整套引导。版本之间字节相同的组件也应留下。"""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile

from check_repair import LEGACY_ZIP
from check_upgrade import digest, save, stage, tree, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--assistant', type=Path)
    parser.add_argument('--compatible-loader', type=Path, required=True)
    parser.add_argument('--legacy-loader', type=Path, required=True)
    parser.add_argument('--bundled-loader', type=Path, required=True)
    parser.add_argument('--evidence', type=Path, required=True)
    args = parser.parse_args()
    verify(digest(args.legacy_loader) == LEGACY_ZIP, '旧版引导来源不符')

    def unpack(path):
        with zipfile.ZipFile(path) as z:
            return {str(Path(f.filename)): z.read(f) for f in z.infolist() if not f.is_dir()}

    old, new = unpack(args.legacy_loader), unpack(args.bundled_loader)
    mid = {k: (args.compatible_loader / k).read_bytes() for k in old}
    args.evidence.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='补单件后整套覆盖 ') as tmp:
        root = Path(tmp).resolve()
        tools = {'Z': stage(args.candidate, root / '汉化')}
        if args.assistant:
            tools['A'] = stage(args.assistant, root / '助手', True)
        cases = []
        report = dict(inputs={k: digest(v) for k, v in tools.items()}, cases=cases)

        def run(action, who):
            exe = tools[who]
            cmd = [exe, '--cli', action, game] if who == 'Z' else [exe, '--' + action, '--game', game]
            p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               cwd=exe.parent, timeout=110, creationflags=subprocess.CREATE_NO_WINDOW)
            message = p.stdout.decode('utf8', 'replace').replace(str(root), '<隔离目录>')
            steps.append(dict(tool=who, action=action, status=p.returncode, message=message, files=tree(game)))
            verify(p.returncode == 0, message)

        sequences = [('Z', 'Z')]
        if args.assistant:
            sequences += [('ZA', 'ZA'), ('ZA', 'AZ'), ('AZ', 'AZ'), ('AZ', 'ZA')]
        for order, end in sequences:
            for name in ('MonoMod.Utils.dll', 'Mono.Cecil.dll'):
                path = str(Path('BepInEx/core') / name)
                verify(old[path] == new[path], '需要两版相同的组件')
                for base, cover, zero, direction in [
                    (new, old, False, '23.6 至 21'),
                    (new, old, True, '23.6 坏组件至 21'),
                    (mid, new, False, '23.4 至 23.6')
                ]:
                    for when in ('未覆盖', '整套覆盖', '覆盖再重装'):
                        game = root / str(len(cases))
                        save(game / 'alice_main.exe', b'fixture')
                        save(game / 'alice_main_Data/globalgamemanagers', b'fixture')
                        for key, data in base.items():
                            if key != path:
                                save(game / key, data)
                            elif zero:
                                save(game / key, bytes(len(data)))
                        before = tree(game)
                        steps = []
                        for who in order:
                            run('install', who)
                        verify((game / path).read_bytes() == new[path], '补单件失败')
                        expected = dict(before)
                        expected[path] = digest(game / path)
                        if when != '未覆盖':
                            for key, data in cover.items():
                                save(game / key, data)
                            expected = {k: v for k, v in tree(game).items() if k in cover}
                            if when == '覆盖再重装':
                                for who in order:
                                    run('install', who)
                        for who in end:
                            run('uninstall', who)
                        after = tree(game)
                        lost = [k for k, v in expected.items() if after.get(k) != v]
                        if zero and before[path] not in after.values():
                            lost.append('未保留损坏原件')
                        if not any(path in s['message'] and '安装时补上的文件' in s['message']
                                   for s in steps if s['action'] == 'uninstall'):
                            lost.append('缺补件路径提示')
                        cases.append(dict(order=order, end=end, file=name, direction=direction, zero=zero, when=when, before=before,
                                          expected=expected, steps=steps, errors=lost))
                        (args.evidence / 'results.json').write_text(
                            json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')
        bad = sum(bool(c['errors']) for c in cases)
        print(len(cases), '组，异常', bad, '组')
        verify(not bad, '未能保护玩家引导，详见 results.json')


if __name__ == '__main__':
    main()
