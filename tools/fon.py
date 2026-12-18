"""S24RM04.FON: 160-byte records: [col, row] JIS bytes, 00 FF, 62 09 16 00, then 24 rows x 6 bytes
(2bpp, MSB-first pixels), 8 bytes pad.

  python tools/fon.py render FON ROW OUT.png        render one JIS row (0x21..0x7E)
  python tools/fon.py rows FON                      list rows present
"""
import sys
from PIL import Image

REC = 160


def load(path):
    d = open(path, 'rb').read()
    glyphs = {}
    for o in range(0, len(d), REC):
        col, row = d[o], d[o + 1]
        glyphs[(row, col)] = o
    return d, glyphs


def glyph_img(d, o, scale=1):
    im = Image.new('L', (24, 24))
    px = im.load()
    for y in range(24):
        for x in range(24):
            b = d[o + 8 + y * 6 + x // 4]
            v = (b >> (6 - 2 * (x % 4))) & 3
            px[x, y] = v * 85
    return im


def set_glyph(d, o, im):
    """im: 'L' 24x24, values quantized to 0..3."""
    px = im.load()
    for y in range(24):
        for xb in range(6):
            b = 0
            for k in range(4):
                v = px[xb * 4 + k, y]
                q = min(3, (v + 42) // 85)
                b |= q << (6 - 2 * k)
            d[o + 8 + y * 6 + xb] = b


def main():
    cmd = sys.argv[1]
    d, g = load(sys.argv[2])
    if cmd == 'rows':
        rows = sorted({r for r, c in g})
        print([hex(r) for r in rows])
    elif cmd == 'render':
        row = int(sys.argv[3], 0)
        S = Image.new('L', (94 * 26, 26), 40)
        for c in range(0x21, 0x7F):
            if (row, c) in g:
                S.paste(glyph_img(d, g[(row, c)]), ((c - 0x21) * 26, 1))
        S = S.resize((S.width * 2, S.height * 2), Image.NEAREST)
        S.save(sys.argv[4])


if __name__ == '__main__':
    main()
