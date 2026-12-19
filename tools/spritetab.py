"""Find the sprite records that draw each edited label of a texture.

Menu screens describe sprites as byte records in 2-pixel units: u, v, w, h [, x, y] (parsed by
0x8C03DCC2: u0 = 2b/512 ...; x = 2b). This tool searches 1ST_READ.BIN for byte quads (u,v,w,h)/2
whose rectangle tightly encloses the original glyphs of each edit box in gfx/edits/NAME.json.

  python tools/spritetab.py NAME [--slack 12] [--lo 0x8C100000]
"""
import argparse, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gfx

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 0x8C010000


def exe():
    return open(os.path.join(ROOT, 'work', 'disc', '1ST_READ.BIN'), 'rb').read()


def ink_boxes(name):
    raw = gfx.raw_of(name)
    lay = gfx.layout_of(name)
    spec = gfx.edits_of(name)
    edits = spec['edits'] if isinstance(spec, dict) else spec
    texs = {}
    out = []
    for i, e in enumerate(edits):
        if 'find' not in e and 'box' not in e:
            continue
        ti = e.get('tex', 0)
        if ti not in texs:
            texs[ti] = np.array(gfx.load_tex(raw, lay[ti]))
        b = gfx.tight_box(texs[ti], e['find'], e.get('thr', 40), 0) if 'find' in e else e['box']
        out.append((i, ti, b, e.get('text', '')))
    return out


def search(d, box, slack, lo, hi):
    x, y, w, h = box
    a = np.frombuffer(d, np.uint8).astype(int)
    n = len(a) - 4
    u, v, ww, hh = a[0:n] * 2, a[1:n + 1] * 2, a[2:n + 2] * 2, a[3:n + 3] * 2
    m = (u <= x) & (v <= y) & (u + ww >= x + w) & (v + hh >= y + h) & \
        (x - u <= slack) & (y - v <= slack) & (u + ww - x - w <= slack) & (v + hh - y - h <= slack) & (ww > 0) & (hh > 0)
    idx = np.nonzero(m)[0]
    return [int(i) for i in idx if lo <= BASE + i < hi]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('name')
    ap.add_argument('--slack', type=int, default=12)
    ap.add_argument('--lo', type=lambda s: int(s, 0), default=0x8C100000)
    ap.add_argument('--hi', type=lambda s: int(s, 0), default=0x8C200000)
    a = ap.parse_args()
    d = exe()
    for i, ti, b, text in ink_boxes(a.name):
        hits = search(d, b, a.slack, a.lo, a.hi)
        desc = ' '.join('%08X:%s' % (BASE + h, [2 * c for c in d[h:h + 6]]) for h in hits[:6])
        print('#%-3d tex%d ink=%s %-24r %s%s' % (i, ti, b, text[:24], desc, ' ...' if len(hits) > 6 else ''))


if __name__ == '__main__':
    main()
