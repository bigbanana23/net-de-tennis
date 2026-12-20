"""VMU icon for the English Dream Passport saves (DREAMKEY.*): a tennis ball on the game's blue.

The icon block in 2_DP.BIN (file offset 0x1BC52C, read by 0x8C09AB32 / 0x8C09AD24 when the
browser builds a VMU file header):
  +0x000  32 B   description etc. (copied as is)
  +0x020  512 B  32x32, one nibble per pixel, 0 = off / non-zero = on -> packed into the
                 128-byte monochrome icon (the VMU's own LCD)
  +0x220  32 B   16 colours RGB555 (the browser converts them to ARGB4444, alpha forced on)
  +0x240  512 B  32x32 4bpp colour icon (Dreamcast file manager), high nibble = left pixel

  python tools/dpicon.py OUT.png      preview (colour icon and mono icon, 8x)
"""
import math, sys
from PIL import Image, ImageDraw

SS = 8                      # supersampling for the anti-aliased colour icon
BG = (26, 42, 138)          # the game's dark blue (network screens)
SEAM = 1.4                  # seam circle centres at +-SEAM * ball radius


def _ball(size, ss):
    """Tennis ball at size*ss: (RGBA image, seam mask)."""
    n = size * ss
    img = Image.new('RGBA', (n, n), BG + (255,))
    d = ImageDraw.Draw(img)
    c, r = n / 2, n * 0.44
    # body with a light from the upper left: concentric fills
    for i in range(40, 0, -1):
        t = i / 40
        rr = r * t
        cx, cy = c - r * 0.18 * (1 - t), c - r * 0.18 * (1 - t)
        g = 0.55 + 0.45 * (1 - t)
        col = (int(150 + 75 * g), int(175 + 70 * g), int(20 + 40 * g), 255)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=col)
    # the two seams: arcs of circles centred outside the ball, left and right
    seam = Image.new('L', (n, n), 0)
    sd = ImageDraw.Draw(seam)
    w = max(1, int(n * 0.07))
    R = r * 1.05
    for sx in (-1, 1):
        ox = c + sx * r * SEAM
        sd.ellipse([ox - R, c - R, ox + R, c + R], outline=255, width=w)
    ballmask = Image.new('L', (n, n), 0)
    ImageDraw.Draw(ballmask).ellipse([c - r, c - r, c + r, c + r], fill=255)
    seam = Image.composite(seam, Image.new('L', (n, n), 0), ballmask)
    img.paste((250, 250, 240, 255), (0, 0), seam)
    # dark outline
    d.ellipse([c - r, c - r, c + r, c + r], outline=(20, 40, 10, 255), width=max(1, int(n * 0.03)))
    return img, ballmask


def colour_icon():
    """(palette of 16 RGB tuples, 32x32 list of indices)."""
    img, _ = _ball(32, SS)
    small = img.convert('RGB').resize((32, 32), Image.LANCZOS)
    q = small.quantize(colors=16, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = q.getpalette()[:48]
    pal += [0] * (48 - len(pal))
    pal = [tuple(pal[i:i + 3]) for i in range(0, 48, 3)]
    return pal, [[q.getpixel((x, y)) for x in range(32)] for y in range(32)]


def mono_icon():
    """32x32 list of 0/1 (1 = LCD pixel on): ball outline and seams."""
    n = 32
    img = Image.new('1', (n, n), 0)
    d = ImageDraw.Draw(img)
    c, r = 15.5, 14
    d.ellipse([c - r, c - r, c + r, c + r], outline=1, width=2)
    seam = Image.new('1', (n, n), 0)
    sd = ImageDraw.Draw(seam)
    R = r * 1.05
    for sx in (-1, 1):
        ox = c + sx * r * SEAM
        sd.ellipse([ox - R, c - R, ox + R, c + R], outline=1, width=2)
    inner = Image.new('1', (n, n), 0)
    ImageDraw.Draw(inner).ellipse([c - r + 1, c - r + 1, c + r - 1, c + r - 1], fill=1)
    img.paste(1, (0, 0), Image.composite(seam, Image.new('1', (n, n), 0), inner))
    return [[img.getpixel((x, y)) and 1 for x in range(n)] for y in range(n)]


def _pack4(rows):
    out = bytearray()
    for row in rows:
        for x in range(0, 32, 2):
            out.append((row[x] << 4) | row[x + 1])
    return bytes(out)


def blocks():
    """{offset in the icon block: bytes} for dppatch."""
    pal, idx = colour_icon()
    p = bytearray()
    for r, g, b in pal:
        p += ((r >> 3) << 10 | (g >> 3) << 5 | (b >> 3)).to_bytes(2, 'little')
    return {0x020: _pack4(mono_icon()), 0x220: bytes(p), 0x240: _pack4(idx)}


def preview(path):
    pal, idx = colour_icon()
    mono = mono_icon()
    out = Image.new('RGB', (32 * 8 * 2 + 16, 32 * 8), (255, 255, 255))
    for y in range(32):
        for x in range(32):
            out.paste(pal[idx[y][x]], (x * 8, y * 8, x * 8 + 8, y * 8 + 8))
            out.paste((30, 40, 30) if mono[y][x] else (190, 215, 190),
                      (272 + x * 8, y * 8, 272 + x * 8 + 8, y * 8 + 8))
    out.save(path)


if __name__ == '__main__':
    preview(sys.argv[1] if len(sys.argv) > 1 else 'dpicon.png')
