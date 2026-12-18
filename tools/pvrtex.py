"""Dreamcast PVR texture pixel codec (16bpp formats, twiddled / linear, VQ not needed yet).

  python tools/pvrtex.py view RAW OFFSET W H FMT LAYOUT OUT.png
      FMT: 1555 565 4444 ;  LAYOUT: tw (twiddled) | lin (linear/stride)
  python tools/pvrtex.py scan RAW OUTDIR [--sizes 512,256]   render successive twiddled squares
"""
import sys, os, struct
import numpy as np
from PIL import Image

_tw_cache = {}


def twiddle_index(w, h):
    """Return array idx such that linear pixel (y*w+x) comes from twiddled position idx."""
    key = (w, h)
    if key in _tw_cache:
        return _tw_cache[key]
    s = min(w, h)
    xs = np.arange(w)
    ys = np.arange(h)

    def spread(v, bits):
        r = np.zeros_like(v)
        for b in range(bits):
            r |= ((v >> b) & 1) << (2 * b)
        return r
    bits = int(s).bit_length() - 1
    X, Y = np.meshgrid(xs, ys)
    # within square block: x bit -> odd positions, y bit -> even positions
    xi = X % s
    yi = Y % s
    inner = (spread(xi, bits) << 1) | spread(yi, bits)
    block = (X // s) + (Y // s)  # only one of these is non-zero for rectangular textures
    idx = block * s * s + inner
    _tw_cache[key] = idx.ravel()
    return _tw_cache[key]


def decode16(px, fmt):
    px = px.astype(np.uint32)
    if fmt == '565':
        r = (px >> 11) & 31; g = (px >> 5) & 63; b = px & 31
        a = np.full_like(px, 255)
        return np.stack([(r * 255 // 31), (g * 255 // 63), (b * 255 // 31), a], -1).astype(np.uint8)
    if fmt == '1555':
        a = ((px >> 15) & 1) * 255
        r = (px >> 10) & 31; g = (px >> 5) & 31; b = px & 31
        return np.stack([(r * 255 // 31), (g * 255 // 31), (b * 255 // 31), a], -1).astype(np.uint8)
    if fmt == '4444':
        a = (px >> 12) & 15; r = (px >> 8) & 15; g = (px >> 4) & 15; b = px & 15
        return np.stack([r * 17, g * 17, b * 17, a * 17], -1).astype(np.uint8)
    raise ValueError(fmt)


def encode16(rgba, fmt):
    r = rgba[..., 0].astype(np.uint32); g = rgba[..., 1].astype(np.uint32)
    b = rgba[..., 2].astype(np.uint32); a = rgba[..., 3].astype(np.uint32)
    if fmt == '565':
        return ((r * 31 + 127) // 255 << 11) | ((g * 63 + 127) // 255 << 5) | ((b * 31 + 127) // 255)
    if fmt == '1555':
        return ((a >= 128).astype(np.uint32) << 15) | ((r * 31 + 127) // 255 << 10) | ((g * 31 + 127) // 255 << 5) | ((b * 31 + 127) // 255)
    if fmt == '4444':
        return ((a + 8) // 17 << 12) | ((r + 8) // 17 << 8) | ((g + 8) // 17 << 4) | ((b + 8) // 17)
    raise ValueError(fmt)


def read_tex(raw, off, w, h, fmt, layout):
    px = np.frombuffer(raw, dtype='<u2', count=w * h, offset=off)
    if layout == 'tw':
        px = px[twiddle_index(w, h)]
    rgba = decode16(px, fmt).reshape(h, w, 4)
    return Image.fromarray(rgba, 'RGBA')


def write_tex(raw, off, img, fmt, layout):
    """Encode PIL image into bytearray raw at off."""
    w, h = img.size
    rgba = np.asarray(img.convert('RGBA'))
    px = encode16(rgba, fmt).astype(np.uint16).ravel()
    if layout == 'tw':
        out = np.zeros(w * h, dtype=np.uint16)
        out[twiddle_index(w, h)] = px
        px = out
    raw[off:off + w * h * 2] = px.astype('<u2').tobytes()


def flatten(img, bg=(255, 0, 255)):
    b = Image.new('RGBA', img.size, bg + (255,))
    b.alpha_composite(img)
    return b.convert('RGB')


def main():
    cmd = sys.argv[1]
    if cmd == 'view':
        raw = open(sys.argv[2], 'rb').read()
        off, w, h = int(sys.argv[3], 0), int(sys.argv[4]), int(sys.argv[5])
        img = read_tex(raw, off, w, h, sys.argv[6], sys.argv[7])
        flatten(img).save(sys.argv[8])
    elif cmd == 'scan':
        raw = open(sys.argv[2], 'rb').read()
        out = sys.argv[3]
        os.makedirs(out, exist_ok=True)
        fmt = sys.argv[4] if len(sys.argv) > 4 else '4444'
        s = int(sys.argv[5]) if len(sys.argv) > 5 else 512
        off = 0
        k = 0
        while off + s * s * 2 <= len(raw):
            flatten(read_tex(raw, off, s, s, fmt, 'tw')).save(os.path.join(out, '%02d_%06x.png' % (k, off)))
            off += s * s * 2
            k += 1


if __name__ == '__main__':
    main()
