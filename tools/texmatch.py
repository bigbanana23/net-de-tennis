"""Locate Flycast-dumped textures (rend.DumpTextures) inside decompressed SLW files.

  python tools/texmatch.py DUMPDIR [--out gfx/texmap.json]

For each PNG: re-encode as 4444/1555/565 twiddled (also v-flipped variants), take several
distinctive 32-byte probes and search them in work/slw/*.bin. Records file, offset, w, h, fmt.
Results are merged into the output JSON (keyed by "NAME@offset").
"""
import sys, os, glob, json, argparse
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pvrtex

ap = argparse.ArgumentParser()
ap.add_argument('dumpdir')
ap.add_argument('--out', default='gfx/texmap.json')
a = ap.parse_args()

bins = {os.path.splitext(os.path.basename(f))[0]: open(f, 'rb').read() for f in glob.glob('work/slw/*.bin')}
res = json.load(open(a.out)) if os.path.exists(a.out) else {}
found = 0
for f in sorted(glob.glob(os.path.join(a.dumpdir, '*.png'))):
    im = Image.open(f).convert('RGBA')
    w, h = im.size
    if w * h < 64 * 64:
        continue
    hit = None
    for flip in (False, True):
        src = im.transpose(Image.FLIP_TOP_BOTTOM) if flip else im
        for fmt in ('4444', '1555', '565'):
            buf = bytearray(w * h * 2)
            pvrtex.write_tex(buf, 0, src, fmt, 'tw')
            # probes: chunks with many distinct words
            words = np.frombuffer(bytes(buf), '<u2')
            cands = []
            for k in range(0, len(words) - 16, 997):
                seg = words[k:k + 16]
                if len(set(seg.tolist())) >= 6:
                    cands.append(k)
            for k in cands[:6]:
                probe = bytes(buf[k * 2:k * 2 + 32])
                for name, data in bins.items():
                    p = data.find(probe)
                    while p >= 0:
                        o = p - k * 2
                        if o >= 0 and o % 32 == 0 and o + len(buf) <= len(data):
                            seg = np.frombuffer(data[o:o + len(buf)], '<u2')
                            if (seg == words).mean() > 0.97:
                                hit = (name, o, fmt, flip)
                                break
                        p = data.find(probe, p + 2)
                    if hit:
                        break
                if hit:
                    break
            if hit:
                break
        if hit:
            break
    if hit:
        name, off, fmt, flip = hit
        key = '%s@%06X' % (name, off)
        res[key] = {'file': name, 'off': off, 'w': w, 'h': h, 'fmt': fmt, 'dump': os.path.basename(f)}
        found += 1
        print('%-12s %-8s off=%06X %dx%d %s%s' % (os.path.basename(f), name, off, w, h, fmt, ' flip' if flip else ''))
    else:
        print('%-12s ?? %dx%d' % (os.path.basename(f), w, h))
os.makedirs(os.path.dirname(a.out), exist_ok=True)
json.dump(dict(sorted(res.items())), open(a.out, 'w'), indent=1)
print('found', found)
