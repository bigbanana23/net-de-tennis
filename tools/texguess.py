"""Decode a region of a decompressed SLW as a rectangular twiddled texture, for layout guessing.

  python tools/texguess.py NAME OFFSET WxH[,WxH...] OUTPREFIX [--fmt 4444]
Writes OUTPREFIX_WxH.png (v-flipped, on a checkerboard).
"""
import sys, os, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pvrtex
from PIL import Image
from gfx import flat

ap = argparse.ArgumentParser()
ap.add_argument('name')
ap.add_argument('offset')
ap.add_argument('sizes')
ap.add_argument('out')
ap.add_argument('--fmt', default='4444')
ap.add_argument('--noflip', action='store_true')
a = ap.parse_args()
raw = open('work/slw/%s.bin' % a.name, 'rb').read()
off = int(a.offset, 0)
for s in a.sizes.split(','):
    w, h = map(int, s.split('x'))
    need = off + w * h * 2
    buf = raw + b'\0' * max(0, need - len(raw))
    im = pvrtex.read_tex(buf, off, w, h, a.fmt, 'tw')
    if not a.noflip:
        im = im.transpose(Image.FLIP_TOP_BOTTOM)
    flat(im).save('%s_%s.png' % (a.out, s))
    print('%s_%s.png' % (a.out, s))
