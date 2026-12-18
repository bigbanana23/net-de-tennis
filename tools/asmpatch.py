"""Code patches for 1ST_READ.BIN (addresses are 0x8C010000-based). Each patch checks the
original bytes before writing so a wrong base or double application fails loudly."""
import struct

BASE = 0x8C010000

# (addr, original hex, new hex, note)
PATCHES = []


def apply(exe):
    exe = bytearray(exe)
    for addr, orig, new, note in PATCHES:
        o = addr - BASE
        ob = bytes.fromhex(orig.replace(' ', ''))
        nb = bytes.fromhex(new.replace(' ', ''))
        if exe[o:o + len(ob)] != ob:
            raise SystemExit('patch %s @%08X: original bytes mismatch (%s)' % (note, addr, exe[o:o + len(ob)].hex()))
        exe[o:o + len(nb)] = nb
    return exe
