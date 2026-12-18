"""Infer the texture layout of a decompressed SLW (a raw VRAM image of twiddled textures).

  python tools/texlayout.py [NAME ...]          writes/updates gfx/layout.json
  python tools/texlayout.py --show NAME OUT.png  sheet with texture boundaries

A 2s x 2s twiddled texture is byte-identical to its four s x s quadrants stored in order
(TL, BL, TR, BR in un-flipped space), so the question per region is only how large the real
texture is. We grow greedily: at each offset try the biggest square whose quadrant seams are
continuous. Textures confirmed by Flycast dumps (gfx/texmap.json) are fixed first.
Format per texture: from texmap if known, else the format with the smoothest decode.
"""
import sys, os, json, argparse
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pvrtex

FMTS = ('4444', '1555', '565')


def decode(raw, off, w, h, fmt):
    px = np.frombuffer(raw, '<u2', count=w * h, offset=off)[pvrtex.twiddle_index(w, h)]
    return pvrtex.decode16(px, fmt).reshape(h, w, 4).astype(np.int32)


def roughness(img):
    a = img[..., 3:4] / 255.0
    rgb = img[..., :3] * a
    dx = np.abs(np.diff(rgb, axis=1)).sum(-1)
    dy = np.abs(np.diff(rgb, axis=0)).sum(-1)
    return dx, dy


def seam_ok(raw, off, s, fmt):
    """Is a 2s texture at off plausible (seams between its quadrants continuous)?"""
    S = 2 * s
    img = decode(raw, off, S, S, fmt)
    a = img[..., 3:4] / 255.0
    rgb = img[..., :3] * a
    # seam diffs: across row s-1|s and column s-1|s
    sr = np.abs(rgb[s] - rgb[s - 1]).sum(-1)
    sc = np.abs(rgb[:, s] - rgb[:, s - 1]).sum(-1)
    # reference: diffs one row/col inside each side
    rr = (np.abs(rgb[s + 1] - rgb[s]).sum(-1) + np.abs(rgb[s - 1] - rgb[s - 2]).sum(-1)) / 2
    rc = (np.abs(rgb[:, s + 1] - rgb[:, s]).sum(-1) + np.abs(rgb[:, s - 1] - rgb[:, s - 2]).sum(-1)) / 2
    seam = sr.mean() + sc.mean()
    ref = rr.mean() + rc.mean()
    active = (sr > 0).mean() + (sc > 0).mean()
    if seam < 1.0:  # nothing crosses the seams: ambiguous, accept (editing is equivalent)
        return True, seam, ref
    return seam <= ref * 1.6 + 4, seam, ref


def best_fmt(raw, off, w, h):
    v = np.frombuffer(raw, '<u2', count=w * h, offset=off)
    nz = v[v != 0]
    if len(nz) == 0:
        return '4444'
    hi = (nz & 0x8000) != 0
    if hi.mean() > 0.97:
        return '1555'
    top = nz >> 12
    if ((top == 0) | (top == 15)).mean() > 0.6 and (top == 15).mean() > 0.05 and ((nz & 0x0F00) != 0x0F00).any():
        # 4444 has opaque (F) and clear (0) alpha with mid levels at edges
        if (hi.mean() < 0.97):
            return '4444'
    sc = []
    for f in FMTS:
        img = decode(raw, off, w, h, f)
        dx, dy = roughness(img)
        sc.append((dx.mean() + dy.mean(), f))
    return min(sc)[1]


def infer(name, texmap):
    raw = open('work/slw/%s.bin' % name, 'rb').read()
    n = len(raw)
    known = sorted((v['off'], v['w'], v['h'], v['fmt']) for v in texmap.values() if v['file'] == name)
    out = []
    o = 0
    while o < n:
        k = [t for t in known if t[0] == o]
        if k:
            off, w, h, fmt = k[0]
            out.append({'off': off, 'w': w, 'h': h, 'fmt': fmt, 'src': 'dump'})
            o += w * h * 2
            continue
        # limit: do not run into a known texture
        nxt = min([t[0] for t in known if t[0] > o] + [n])
        avail = nxt - o
        s = 8
        while (2 * s) * (2 * s) * 2 <= avail and 2 * s <= 1024:
            s *= 2
        # s = largest square that fits; now shrink until seams ok
        fmt = best_fmt(raw, o, s, s) if s >= 16 else '4444'
        while s > 64:
            ok, _, _ = seam_ok(raw, o, s // 2, fmt)
            if ok:
                break
            s //= 2
            fmt = best_fmt(raw, o, s, s)
        if s * s * 2 > avail:
            # tail smaller than any square: split as rectangle w x h
            w = s
            h = max(8, avail // (w * 2))
            while w * h * 2 > avail and w > 8:
                w //= 2
            out.append({'off': o, 'w': w, 'h': min(h, w), 'fmt': fmt, 'src': 'tail'})
            o += w * min(h, w) * 2 if w * min(h, w) * 2 > 0 else avail
            if w <= 8:
                break
            continue
        out.append({'off': o, 'w': s, 'h': s, 'fmt': fmt, 'src': 'guess'})
        o += s * s * 2
    return out


def show(name, layout, outp):
    raw = open('work/slw/%s.bin' % name, 'rb').read()
    texs = layout[name]
    W = sum(t['w'] for t in texs) + 8 * len(texs)
    H = max(t['h'] for t in texs) + 14
    sheet = Image.new('RGB', (W, H), (0, 0, 0))
    d = ImageDraw.Draw(sheet)
    x = 0
    for i, t in enumerate(texs):
        img = Image.fromarray(decode(raw, t['off'], t['w'], t['h'], t['fmt']).astype(np.uint8), 'RGBA')
        img = img.transpose(Image.FLIP_TOP_BOTTOM)
        bg = Image.new('RGBA', img.size, (60, 60, 60, 255))
        bg.alpha_composite(img)
        sheet.paste(bg.convert('RGB'), (x, 14))
        d.text((x + 1, 1), '%d:%X %s %s' % (i, t['off'], t['fmt'], t['src'][0]), fill=(255, 255, 0))
        x += t['w'] + 8
    sheet.save(outp)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('names', nargs='*')
    ap.add_argument('--show', nargs=2)
    ap.add_argument('--force', action='store_true', help='re-infer even if present')
    a = ap.parse_args()
    lp = 'gfx/layout.json'
    layout = json.load(open(lp)) if os.path.exists(lp) else {}
    if a.show:
        show(a.show[0], layout, a.show[1])
        return
    texmap = json.load(open('gfx/texmap.json')) if os.path.exists('gfx/texmap.json') else {}
    names = a.names or sorted(os.path.splitext(f)[0] for f in os.listdir('work/slw'))
    for nm in names:
        if nm in layout and not a.force and any(t.get('src') == 'manual' for t in layout[nm]):
            continue
        layout[nm] = infer(nm, texmap)
        print(nm, ' '.join('%X:%dx%d/%s%s' % (t['off'], t['w'], t['h'], t['fmt'], t['src'][0]) for t in layout[nm]))
    json.dump(layout, open(lp, 'w'), indent=0)


if __name__ == '__main__':
    main()
