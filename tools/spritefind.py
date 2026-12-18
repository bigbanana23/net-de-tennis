"""Search 1ST_READ.BIN for sprite rectangle tables: given approximate (x,y,w,h) boxes measured
from a texture, look for records containing them as u16, u32 or float (pixels or /size UVs).

  python tools/spritefind.py "x,y,w,h" ["x,y,w,h" ...] [--tol 2] [--size 512]
"""
import struct, sys, argparse
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument('boxes', nargs='+')
ap.add_argument('--tol', type=int, default=2)
ap.add_argument('--size', type=int, default=512)
a = ap.parse_args()
d = open('work/disc/1ST_READ.BIN', 'rb').read()
BASE = 0x8C010000
u16 = np.frombuffer(d[:len(d) // 2 * 2], '<u2').astype(np.int32)
f32 = np.frombuffer(d[:len(d) // 4 * 4], '<f4')

for b in a.boxes:
    x, y, w, h = map(int, b.split(','))
    print('box', b)
    # u16: look for w and h within tol at distance 1..4 words
    for name, arr, step in (('u16', u16, 2),):
        cand = np.nonzero(np.abs(arr - w) <= a.tol)[0]
        for i in cand:
            for dist in (1, 2, 3):
                if i + dist < len(arr) and abs(arr[i + dist] - h) <= a.tol:
                    ctx = arr[max(0, i - 4):i + 6]
                    print('  u16 @%08X w=%d h=%d(+%d) ctx=%s' % (BASE + i * step, arr[i], arr[i + dist], dist, list(ctx)))
    with np.errstate(all='ignore'):
        for scale in (1.0, float(a.size)):
            fw, fh = w / scale, h / scale
            tol = a.tol / scale
            cand = np.nonzero(np.abs(f32 - fw) <= tol)[0]
            for i in cand:
                for dist in (1, 2, 3):
                    if i + dist < len(f32) and abs(f32[i + dist] - fh) <= tol:
                        ctx = f32[max(0, i - 3):i + 5]
                        print('  f32/%d @%08X ctx=%s' % (scale, BASE + i * 4, ['%.4g' % v for v in ctx]))
