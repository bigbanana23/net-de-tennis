"""Patch the system font S24RM04.FON -> assets/disc/S24RM04.FON.

  python tools/fontpatch.py

- Blanks '・' (JIS 0x2126): in the English script it is only the Yes/No highlight separator
  ("Yes・  No  "), which the dialog code splits on but should not show.
The first record is untouched, so the loader's file-table check word stays valid.
"""
import os, sys
from PIL import Image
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
    out = os.path.join(ROOT, 'assets', 'disc', 'S24RM04.FON')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'wb').write(d)
    print('wrote', out)


if __name__ == '__main__':
    main()
