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


FILE_TABLE = 0x117A2C - 0x10000   # 1ST_READ offset of the 0x2C-byte file entries


def fix_file_table(exe, fname, data):
    """The loader (0x8C010ACC) checks the file's first u32 against entry+8; keep entry+4 = size
    rounded to 0x20 as the original does."""
    import struct
    key = fname.lower().encode()
    for i in range(64):
        e = FILE_TABLE + i * 0x2C
        name = bytes(exe[e + 0x1C:e + 0x2C]).split(b'\0')[0]
        if name == key:
            struct.pack_into('<I', exe, e + 4, (len(data) + 0x1F) & ~0x1F)
            struct.pack_into('<I', exe, e + 8, struct.unpack_from('<I', data, 0)[0])
            return
    raise SystemExit('file table: %s not found' % fname)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--no-gfx', action='store_true')
    ap.add_argument('--no-text', action='store_true')
    ap.add_argument('--no-disc', action='store_true')
    ap.add_argument('--spritelog', action='store_true', help='debug disc in build/log that logs sprite draws')
    a = ap.parse_args()
    os.chdir(ROOT)
    os.makedirs('build/disc', exist_ok=True)
    repl = {}
    if not os.path.exists('work/disc/1ST_READ.BIN'):     # fresh clone: extract the player's own disc
        print('extracting rom/track03.bin -> work/disc ...')
        t = gdrom.GDTrack('rom/track03.bin')
        for n in t.files:
            p = os.path.join('work/disc', n)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, 'wb').write(t.read(n))
    if not a.no_gfx and not os.path.isdir('gfx/out'):    # git-ignored: rebuilt from the disc's archives
        import subprocess
        subprocess.run([sys.executable, os.path.join('tools', 'gfx.py'), 'build'], check=True)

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
        import msgpos             # re-center network dialog lines for the English widths
        orig = open('work/disc/1ST_READ.BIN', 'rb').read()
        exe = msgpos.apply(exe, orig, entries)
    import asmpatch
    exe = asmpatch.apply(exe)
    if not a.no_gfx:
        import spritepatch            # widened / moved label sprites (gfx/edits "sprite" entries)
        exe = spritepatch.apply(exe)
    if os.path.exists(os.path.join(ROOT, 'tools', 'asmpatch_tour.py')):
        import asmpatch_tour          # offline tournament mode (separate file, own PATCHES list)
        exe = asmpatch_tour.apply(exe)

    if not a.no_gfx and os.path.isdir('gfx/out'):
        for f in sorted(os.listdir('gfx/out')):
            data = open(os.path.join('gfx/out', f), 'rb').read()
            repl[f] = data
            fix_file_table(exe, f, data)
            print('gfx:', f, len(data))
    out, gdi = 'build', 'netdetennis_en.gdi'
    if a.spritelog:                   # debug disc that logs sprite draws (tools/spritelog.py)
        import spritelog
        exe = spritelog.apply(exe)
        out, gdi = 'build/log', 'netdetennis_log.gdi'
        os.makedirs(out, exist_ok=True)
    else:
        open('build/disc/1ST_READ.BIN', 'wb').write(exe)
    repl['1ST_READ.BIN'] = bytes(exe)
    import fontpatch
    fontpatch.main()              # derived from work/disc, regenerated every build
    extra = os.path.join('build', 'extra_files.json')
    # assets/dp_en: English Dream Passport (2_DP.BIN, DPETC, DPFONT, DPTEX; git-ignored, see
    # docs/decisions.md). New names (DP2.INI, DP2.DPS, EU fonts, ...) are added to the disc.
    # assets/disc comes last, so it wins (our DP2.INI). tools/dppatch.py then patches 2_DP.BIN.
    for root in ('assets/dp_en', 'assets/disc'):
        if not os.path.exists(root):
            continue
        for dp, dn, fn in os.walk(root):
            for f in sorted(fn):
                p = os.path.join(dp, f)
                rel = os.path.relpath(p, root).replace('\\', '/')
                repl[rel] = open(p, 'rb').read()
                print('asset:', rel)
    if os.path.exists('assets/dp_en/2_DP.BIN'):
        import dppatch                # English browser: VMU icon etc.
        repl['2_DP.BIN'] = dppatch.apply(repl['2_DP.BIN'])

    if a.no_disc:
        return
    print('building track03 ...')
    gdrom.build_track('rom/track03.bin', out + '/track03.bin', repl)
    for t in ('track01.bin', 'track02.raw'):
        if not os.path.exists(out + '/' + t):
            shutil.copyfile('rom/' + t, out + '/' + t)
    with open(out + '/' + gdi, 'w') as f:
        f.write('3\n1 0 4 2352 track01.bin 0\n2 450 0 2352 track02.raw 0\n3 45000 4 2352 track03.bin 0\n')
    print('ok: %s/%s' % (out, gdi))


if __name__ == '__main__':
    main()
