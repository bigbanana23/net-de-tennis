"""Re-center the network dialog lines for the English text.

The network/registration dialogs come from a message table: 0x8C142660 holds one pointer per
message, each to a list of 16-byte records {u32 colour, u32 x, u32 y, u32 string}, ended by
colour 0xFFFF (drawn by 0x8C02ACC0). x is in 640-wide screen space and was chosen by hand so
the Japanese line is centered on x=320, with full-width glyphs 24 px wide and ASCII 12 px.
The English strings keep the Japanese x, so they sit off-center. This recomputes x from the
string the record points to after text insertion.

Rules, per message:
- default: center the line on x=320 (trailing spaces are invisible and not counted);
- a group of lines that share one x but whose Japanese centers differ was a left-aligned
  block: it stays left-aligned, and the block is centered on the widest English line;
- KEEP_X strings (Yes/No row: its cursor is drawn at fixed x; input-field labels) keep x;
- RIGHT_EDGE strings are followed on the same line by a name/ID the code draws at a fixed
  x, so their right edge stays where the Japanese one was.

  python tools/msgpos.py [--bin build/disc/1ST_READ.BIN]   prints the table it would write
"""
import struct, json, os, re, sys

BASE = 0x8C010000
INDEX = 0x8C142660
CENTER = 320

KEEP_X = {'M0690', 'M0757', 'M0758'}
RIGHT_EDGE = {'M0679', 'M0780'}

# Float x literals of single-use draw calls (address -> (Japanese value, English value)).
# 0x8C014F2C draws "NET File = " (M0037) at x=200 and the port name 180 px (18 bytes) later;
# the English label is 11 bytes, so both move to keep "NET File = A-1" together and centered.
FLOATS = {
    0x8C014F00: (200.0, 235.0),   # M0037 label x
    0x8C014F10: (380.0, 345.0),   # port name / "None" x
    # Capcom IDs and timers are half-width now (asmpatch "half-width"): 12 px per digit, not 24.
    0x8C019108: (332.0, 344.0),   # "Capcom ID:" + opponent's ID (one space after the label)
    0x8C019370: (332.0, 344.0),
    0x8C02AA34: (332.0, 344.0),
    0x8C027BB0: (248.0, 284.0),   # own ID on a line of its own, centred
    0x8C026FD0: (360.0, 396.0),   # PLAYER STATUS: own ID, centred in its box
    0x8C0280AC: (104.0, 140.0),   # OPPONENT'S CAPCOM ID box
    0x8C0285A4: (462.0, 474.0),   # challenge popup timer (2 digits in a box)
    0x8C028FF8: (540.0, 552.0),   # timer (2 digits in a box)
    0x8C02A258: (308.0, 314.0),   # 1-digit timer
    0x8C032DB8: (400.0, 424.0),   # player select "Left" (M0954) ...
    0x8C032DCC: (450.0, 484.0),   # ... and its "19.65 sec"
}


def width(s):
    s = re.sub(r'\{..\}', '', s).rstrip(' \u3000')
    return sum(12 if ord(c) < 0x80 else 24 for c in s)


def read_cstr(d, off):
    end = d.index(b'\0', off)
    return d[off:end].decode('cp932', 'replace')


def tables(d):
    """Yield (message index, [record offsets]) for every message."""
    n = 0
    while True:
        p = struct.unpack_from('<I', d, INDEX - BASE + 4 * n)[0]
        if p >> 24 != 0x0C:
            return
        t = (p & 0x1FFFFFFF | 0x80000000) - BASE
        recs = []
        while struct.unpack_from('<I', d, t)[0] != 0xFFFF:
            recs.append(t)
            t += 16
        yield n, recs
        n += 1


def apply(exe, orig, entries, log=None):
    """exe: patched 1ST_READ (bytearray, text already inserted); orig: original bytes."""
    for a, (old, new) in FLOATS.items():
        assert struct.unpack_from('<f', orig, a - BASE)[0] == old, hex(a)
        struct.pack_into('<f', exe, a - BASE, new)
    by_addr = {int(e['addr'], 16) & 0x1FFFFFFF: e for e in entries}
    for n, recs in tables(orig):
        rows = []
        for r in recs:
            _, x, y, sp = struct.unpack_from('<4I', orig, r)
            e = by_addr.get(sp & 0x1FFFFFFF)
            jp = read_cstr(orig, (sp & 0x1FFFFFFF | 0x80000000) - BASE)
            newp = struct.unpack_from('<I', exe, r + 12)[0]
            en = read_cstr(exe, (newp & 0x1FFFFFFF | 0x80000000) - BASE)
            rows.append(dict(r=r, x=x, y=y, id=e['id'] if e else '?', jp=jp, en=en,
                             jc=x + width(jp) / 2))
        # left-aligned blocks: same x, different Japanese centers
        byx = {}
        for row in rows:
            if row['id'] not in KEEP_X | RIGHT_EDGE:
                byx.setdefault(row['x'], []).append(row)
        for grp in byx.values():
            if len(grp) > 1 and max(g['jc'] for g in grp) - min(g['jc'] for g in grp) >= 12:
                bx = CENTER - max(width(g['en']) for g in grp) // 2
                for g in grp:
                    g['nx'] = bx
        for row in rows:
            if row['id'] in KEEP_X:
                nx = row['x']
            elif row['id'] in RIGHT_EDGE:
                nx = row['x'] + width(row['jp']) - width(row['en'])
            elif 'nx' in row:
                nx = row['nx']
            else:
                nx = CENTER - width(row['en']) // 2
            nx = max(16, nx)
            struct.pack_into('<I', exe, row['r'] + 4, nx)
            if log is not None:
                log.append('%2d %s y=%3d x %3d -> %3d  %s' % (n, row['id'], row['y'], row['x'], nx, row['en']))
    return exe


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--bin', default='build/disc/1ST_READ.BIN')
    a = ap.parse_args()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(root)
    orig = open('work/disc/1ST_READ.BIN', 'rb').read()
    exe = bytearray(open(a.bin, 'rb').read())
    entries = json.load(open('text/main.json', encoding='utf-8'))
    log = []
    apply(exe, orig, entries, log)
    sys.stdout.reconfigure(encoding='utf-8')
    print('\n'.join(log))


if __name__ == '__main__':
    main()
