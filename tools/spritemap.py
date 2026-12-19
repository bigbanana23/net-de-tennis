"""Overlay the sprite rectangles the game sampled (tools/spritelog.py dumps) on a texture, to
see which texture areas are free for moved / widened English labels.

  python tools/spritemap.py NAME TEXID DUMPDIR PREFIX[,PREFIX..] OUT.png [--tex N] [--edited]
Red outlines = sampled rectangles (union of all listed dumps); --edited shows gfx/edits applied.
"""
import argparse, os, struct, sys
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gfx, spritelog


def rects(d, prefixes, texid):
    out = set()
    for p in prefixes:
        buf, ptr = spritelog.load(d, p)
        for i in range(len(buf) // 32):
            tex, x, y, du, dv, u0, v0, pr = struct.unpack_from('<IffffffI', buf, i * 32)
            if tex == texid and 0 < du <= 1 and 0 < dv <= 1:
                out.add((round(u0 * 512), round(v0 * 512), round(du * 512), round(dv * 512)))
    return sorted(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('name'); ap.add_argument('texid', type=int); ap.add_argument('dir')
    ap.add_argument('prefixes'); ap.add_argument('out')
    ap.add_argument('--tex', type=int, default=0)
    ap.add_argument('--edited', action='store_true')
    a = ap.parse_args()
    imgs = gfx.build(a.name, write=False) if a.edited else [gfx.load_tex(gfx.raw_of(a.name), t) for t in gfx.layout_of(a.name)]
    img = gfx.flat(imgs[a.tex]).resize((1024, 1024), Image.NEAREST)
    d = ImageDraw.Draw(img)
    rs = rects(a.dir, a.prefixes.split(','), a.texid)
    for u, v, w, h in rs:
        d.rectangle([u * 2, v * 2, (u + w) * 2 - 1, (v + h) * 2 - 1], outline=(255, 0, 0))
        print(u, v, w, h)
    for g in range(0, 512, 32):
        d.text((g * 2 + 1, 1), str(g), fill=(255, 255, 0))
        d.text((1, g * 2 + 1), str(g), fill=(0, 255, 255))
    img.save(a.out)


if __name__ == '__main__':
    main()
