"""Inspect SLW texture tiles (512x512 twiddled view, v-flipped as displayed).

  python tools/gfxview.py NAME TILE [--fmt 4444] [--crop x,y,w,h] [--zoom 2] [--boxes] OUT.png

NAME = SLW base name (work/slw/NAME.bin). TILE = 512x512 tile index.
Draws a grid every 32 px with coordinates; --boxes marks connected alpha components.
"""
import argparse, os, sys
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pvrtex

TILE = 512 * 512 * 2


def load_tile(name, tile, fmt='4444', src=None):
    raw = open(src or 'work/slw/%s.bin' % name, 'rb').read()
    off = tile * TILE
    chunk = raw[off:off + TILE]
    if len(chunk) < TILE:
        chunk = chunk + b'\0' * (TILE - len(chunk))
    img = pvrtex.read_tex(chunk, 0, 512, 512, fmt, 'tw')
    return img.transpose(Image.FLIP_TOP_BOTTOM)


def checker(img, a=(60, 60, 60), b=(90, 90, 90), s=8):
    bg = Image.new('RGBA', img.size)
    d = ImageDraw.Draw(bg)
    for y in range(0, img.height, s):
        for x in range(0, img.width, s):
            d.rectangle([x, y, x + s - 1, y + s - 1], fill=(a if (x // s + y // s) % 2 else b) + (255,))
    bg.alpha_composite(img)
    return bg.convert('RGB')


def components(img, dil=4, thr=24):
    from scipy import ndimage
    a = np.asarray(img)[..., 3] > thr
    a = ndimage.binary_dilation(a, iterations=dil)
    lab, n = ndimage.label(a)
    boxes = ndimage.find_objects(lab)
    out = []
    for sl in boxes:
        y0, y1 = sl[0].start, sl[0].stop
        x0, x1 = sl[1].start, sl[1].stop
        out.append((x0 + dil, y0 + dil, x1 - x0 - 2 * dil, y1 - y0 - 2 * dil))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('name')
    ap.add_argument('tile', type=int)
    ap.add_argument('out')
    ap.add_argument('--fmt', default='4444')
    ap.add_argument('--crop')
    ap.add_argument('--zoom', type=int, default=1)
    ap.add_argument('--boxes', action='store_true')
    ap.add_argument('--src')
    a = ap.parse_args()
    img = load_tile(a.name, a.tile, a.fmt, a.src)
    vis = checker(img)
    d = ImageDraw.Draw(vis)
    if a.boxes:
        for i, (x, y, w, h) in enumerate(components(img)):
            if w * h < 30:
                continue
            d.rectangle([x, y, x + w - 1, y + h - 1], outline=(255, 0, 0))
    x0, y0, w, h = (0, 0, 512, 512)
    if a.crop:
        x0, y0, w, h = map(int, a.crop.split(','))
    vis = vis.crop((x0, y0, x0 + w, y0 + h))
    z = a.zoom
    vis = vis.resize((w * z, h * z), Image.NEAREST)
    # grid
    pad = 30
    out = Image.new('RGB', (w * z + pad, h * z + pad), (0, 0, 0))
    out.paste(vis, (pad, pad))
    d = ImageDraw.Draw(out)
    step = 32 if z == 1 else 16
    for gx in range((x0 // step) * step, x0 + w, step):
        if gx < x0:
            continue
        X = pad + (gx - x0) * z
        d.line([X, pad, X, pad + h * z], fill=(255, 255, 0) if gx % 64 == 0 else (120, 120, 0))
        d.text((X + 1, 2 if (gx // step) % 2 else 14), str(gx), fill=(255, 255, 0))
    for gy in range((y0 // step) * step, y0 + h, step):
        if gy < y0:
            continue
        Y = pad + (gy - y0) * z
        d.line([pad, Y, pad + w * z, Y], fill=(0, 255, 255) if gy % 64 == 0 else (0, 120, 120))
        d.text((1, Y + 1), str(gy), fill=(0, 255, 255))
    out.save(a.out)


if __name__ == '__main__':
    main()
