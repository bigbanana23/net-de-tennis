"""Write the sprite rectangles of gfx/edits/*.json ("sprite" entries, see tools/gfx.py) into
1ST_READ: bytes u,v,w,h (and x for '+xy' records) in 2-pixel units. Run by build.py.

  python tools/spritepatch.py      (dry run: list the changes)
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gfx

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def changes():
    """[(file offset, old bytes, new bytes, label)]"""
    orig = gfx.exe_orig()
    out = []
    seen = {}
    d = os.path.join(ROOT, 'gfx', 'edits')
    for fn in sorted(os.listdir(d)):
        if not fn.endswith('.json'):
            continue
        spec = json.load(open(os.path.join(d, fn), encoding='utf-8'))
        for e in spec['edits'] if isinstance(spec, dict) else spec:
            sp = e.get('sprite')
            if not sp:
                continue
            old, new = gfx.sprite_rects(sp)
            for r in sp['recs']:
                off, xy = gfx.rec_off(r)
                ob = list(orig[off:off + (6 if xy else 4)])
                if [2 * b for b in ob[:4]] != old:
                    raise SystemExit('%s %s: record %s is %s, expected %s' % (fn, e.get('text'), r, [2 * b for b in ob[:4]], old))
                nb = [v // 2 for v in new]
                if xy:
                    x, y = 2 * ob[4], 2 * ob[5]
                    if sp.get('anchor') == 'center':
                        x -= (new[2] - old[2]) // 2
                    elif sp.get('anchor') == 'right':
                        x -= new[2] - old[2]
                    x += sp.get('sx', 0)
                    y += sp.get('sy', 0)
                    if x % 2 or y % 2 or not (0 <= x <= 510 and 0 <= y <= 510):
                        raise SystemExit('%s %s: screen pos %d,%d not even / in range' % (fn, e.get('text'), x, y))
                    nb += [x // 2, y // 2]
                if off in seen and seen[off] != nb:
                    raise SystemExit('record %s patched twice differently (%s)' % (r, fn))
                seen[off] = nb
                out.append((off, bytes(ob), bytes(nb), '%s %r' % (fn[:-5], e.get('text', ''))))
    return out


def apply(exe):
    exe = bytearray(exe)
    for off, ob, nb, label in changes():
        if bytes(exe[off:off + len(ob)]) != ob:
            raise SystemExit('spritepatch: %08X was changed by an earlier patch (%s)' % (0x8C010000 + off, label))
        exe[off:off + len(nb)] = nb
    return exe


if __name__ == '__main__':
    for off, ob, nb, label in changes():
        print('%08X %-22s -> %-22s %s' % (0x8C010000 + off, [2 * b for b in ob], [2 * b for b in nb], label))
