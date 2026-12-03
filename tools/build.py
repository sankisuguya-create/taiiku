"""配るページを組み立てる。`//@include <パス>` の行を、そのファイルの中身に置き換える。
- アプリの動きのページ：app/src/<名前>.html → app/pages/<名前>.html
- 試作：prototypes/<名前>/src.html → prototypes/<名前>/index.html
使い方: python3 tools/build.py   （リポジトリの一番上で）
組み立てたファイルは生成物。直す時は元（src）と lib/ を直してから、これを実行する。"""
import pathlib, re
root = pathlib.Path(__file__).resolve().parent.parent
jobs = [(s, root / 'app' / 'pages' / s.name) for s in sorted(root.glob('app/src/*.html'))]
jobs += [(s, s.with_name('index.html')) for s in sorted(root.glob('prototypes/*/src.html'))]
for src, dst in jobs:
    out = []
    for line in src.read_text(encoding='utf-8').split('\n'):
        m = re.match(r'\s*(?://@include\s+(\S+)|/\*@include\s+(\S+?)\s*\*/)', line)
        if m:
            name = m.group(1) or m.group(2)
            inc = (root / name).read_text(encoding='utf-8').rstrip('\n')
            out.append(f'/* ---- {name} ここから（tools/build.py が埋め込み。直す時は元のファイルを） */')
            out.append(inc)
            out.append(f'/* ---- {name} ここまで */')
        else:
            out.append(line)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text('<!-- 生成物：元のファイルと lib/ から tools/build.py で組み立て。直接直さない -->\n' + '\n'.join(out), encoding='utf-8')
    print('組み立て:', dst.relative_to(root))
