"""Patches for the English Dream Passport 2_DP.BIN (assets/dp_en, from Sonic Adventure 2), applied
by build.py. Each patch checks the original bytes first.

  python tools/dppatch.py            check that every patch applies to assets/dp_en/2_DP.BIN
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (file offset, original bytes, new bytes, note)
PATCHES = []

# VMU icon of the browser's saves (DREAMKEY.*): tennis ball instead of the grey "DREAM KEY"
# (tools/dpicon.py; block layout there). Checked against the base SA2 build's first bytes.
ICON_BLOCK = 0x1BC52C
_ORIG_HEAD = {0x020: bytes.fromhex('11111111'), 0x220: bytes.fromhex('00001863'),
              0x240: bytes.fromhex('00000000')}


def _icon_patches():
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import dpicon
    out = []
    for rel, new in dpicon.blocks().items():
        out.append((ICON_BLOCK + rel, _ORIG_HEAD[rel], new, 'vmu icon +0x%03X' % rel))
    return out


HERE = os.path.dirname(os.path.abspath(__file__))


def apply(data):
    """old may be shorter than new: then only its first len(old) bytes are checked."""
    data = bytearray(data)
    for off, old, new, note in PATCHES + _icon_patches():
        assert len(old) <= len(new), note
        if data[off:off + len(old)] != old:
            raise ValueError('dppatch: %s: bytes at 0x%X do not match' % (note, off))
        data[off:off + len(new)] = new
    return bytes(data)


if __name__ == '__main__':
    apply(open(os.path.join(ROOT, 'assets', 'dp_en', '2_DP.BIN'), 'rb').read())
    print('%d patches ok' % (len(PATCHES) + len(_icon_patches())))
