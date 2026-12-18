"""Build the patched disc into build/.

  python tools/build.py [--no-gfx] [--no-text] [--no-disc]

Inputs: work/disc (extracted original), text/main.json, gfx/out/*.SLW (rebuilt archives),
patches in tools/asmpatch.py. Output: build/disc/* (changed files), build/track03.bin,
build/track01.bin, build/track02.raw, build/netdetennis_en.gdi
"""
import argparse, json, os, shutil, sys, hashlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import gdrom, textins


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--no-gfx', action='store_true')
    ap.add_argument('--no-text', action='store_true')
    ap.add_argument('--no-disc', action='store_true')
    a = ap.parse_args()
    os.chdir(ROOT)
    os.makedirs('build/disc', exist_ok=True)
    repl = {}

    exe = bytearray(open('work/disc/1ST_READ.BIN', 'rb').read())
    if not a.no_text:
        entries = json.load(open('text/main.json', encoding='utf-8'))
        log = []
        exe, st = textins.insert(exe, entries, log)
        open('build/reloc.log', 'w').write('\n'.join(log))
        print('text:', st)
        if st['fails']:
            print('FAILED to place:', st['fails'])
            sys.exit(1)
    import asmpatch
    exe = asmpatch.apply(exe)
    open('build/disc/1ST_READ.BIN', 'wb').write(exe)
    repl['1ST_READ.BIN'] = bytes(exe)

    if not a.no_gfx and os.path.isdir('gfx/out'):
        for f in sorted(os.listdir('gfx/out')):
            data = open(os.path.join('gfx/out', f), 'rb').read()
            repl[f] = data
            print('gfx:', f, len(data))
    extra = os.path.join('build', 'extra_files.json')
    if os.path.exists('assets/disc'):
        for dp, dn, fn in os.walk('assets/disc'):
            for f in fn:
                p = os.path.join(dp, f)
                rel = os.path.relpath(p, 'assets/disc').replace('\\', '/')
                repl[rel] = open(p, 'rb').read()
                print('asset:', rel)

    if a.no_disc:
        return
    print('building track03 ...')
    gdrom.build_track('rom/track03.bin', 'build/track03.bin', repl)
    for t in ('track01.bin', 'track02.raw'):
        if not os.path.exists('build/' + t):
            shutil.copyfile('rom/' + t, 'build/' + t)
    with open('build/netdetennis_en.gdi', 'w') as f:
        f.write('3\n1 0 4 2352 track01.bin 0\n2 450 0 2352 track02.raw 0\n3 45000 4 2352 track03.bin 0\n')
    print('ok: build/netdetennis_en.gdi')


if __name__ == '__main__':
    main()
