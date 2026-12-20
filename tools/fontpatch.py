"""Patch the system font S24RM04.FON -> assets/disc/S24RM04.FON.

  python tools/fontpatch.py

- Blanks '・' (JIS 0x2126): in the English script it is only the Yes/No highlight separator
  ("Yes・  No  "), which the dialog code splits on but should not show.
- Half-width '~' (row 0x29) is an overline in the original: redrawn as a tilde.
The first record is untouched, so the loader's file-table check word stays valid.
"""
import math, os, sys
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fon

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLANK = [(0x21, 0x26)]   # (row, col) JIS


def main():
    d, glyphs = fon.load(os.path.join(ROOT, 'work', 'disc', 'S24RM04.FON'))
    d = bytearray(d)
    for rc in BLANK:
        o = glyphs[rc]
        assert o != 0
        fon.set_glyph(d, o, Image.new('L', (24, 24), 0))
    big = Image.new('L', (24 * 8, 24 * 8), 0)               # half-width glyphs sit at x 6..17
    pts = [(8 * (7 + 10 * t / 40), 8 * (12 - 1.8 * math.sin(2 * math.pi * t / 40))) for t in range(41)]
    ImageDraw.Draw(big).line(pts, fill=255, width=16, joint='curve')
    tilde = big.resize((24, 24), Image.BOX)
    fon.set_glyph(d, glyphs[(0x29, 0x7E)], tilde)
    out = os.path.join(ROOT, 'assets', 'disc', 'S24RM04.FON')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'wb').write(d)
    print('wrote', out)


if __name__ == '__main__':
    main()
