"""List word-level glyph clusters of a texture (for writing gfx edit files).

  python tools/gfxboxes.py NAME TEX [--region x,y,w,h] [--gap 5] [--out boxes.png]
Clusters = connected components of alpha>thr after dilating by --gap horizontally (and 1 vertically).
Prints x,y,w,h per cluster sorted by row; --out draws numbered boxes over the texture (zoom 2).
"""
import sys, os, argparse
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gfx

ap = argparse.ArgumentParser()
ap.add_argument('name')
ap.add_argument('tex', type=int)
ap.add_argument('--region')
ap.add_argument('--gap', type=int, default=5)
ap.add_argument('--thr', type=int, default=40)
ap.add_argument('--out')
a = ap.parse_args()
os.chdir(gfx.ROOT)
img = gfx.load_tex(gfx.raw_of(a.name), gfx.layout_of(a.name)[a.tex])
arr = np.array(img)
x0, y0, w, h = (0, 0, arr.shape[1], arr.shape[0])
if a.region:
    x0, y0, w, h = map(int, a.region.split(','))
m = arr[y0:y0 + h, x0:x0 + w, 3] > a.thr
st = np.ones((3, 2 * a.gap + 1), bool)
md = ndimage.binary_dilation(m, structure=st)
lab, n = ndimage.label(md)
boxes = []
for sl in ndimage.find_objects(lab):
    sub = m[sl]
    ys, xs = np.nonzero(sub)
    if len(xs) == 0:
        continue
    bx = sl[1].start + xs.min() + x0
    by = sl[0].start + ys.min() + y0
    bw = xs.max() - xs.min() + 1
    bh = ys.max() - ys.min() + 1
    if bw * bh < 12:
        continue
    boxes.append((by // 8, bx, by, bw, bh))
boxes.sort()
for i, (_, bx, by, bw, bh) in enumerate(boxes):
    print('%3d  [%d, %d, %d, %d]' % (i, bx, by, bw, bh))
if a.out:
    z = 2
    vis = gfx.flat(img).resize((img.width * z, img.height * z), Image.NEAREST)
    d = ImageDraw.Draw(vis)
    for i, (_, bx, by, bw, bh) in enumerate(boxes):
        d.rectangle([bx * z, by * z, (bx + bw) * z - 1, (by + bh) * z - 1], outline=(255, 0, 0))
        d.text((bx * z + 1, by * z - 10), str(i), fill=(255, 255, 0))
    if a.region:
        vis = vis.crop((x0 * z, max(0, y0 * z - 12), (x0 + w) * z, (y0 + h) * z))
    vis.save(a.out)
