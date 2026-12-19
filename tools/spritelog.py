"""Debug build: log every 2D sprite the game draws (for finding label rectangles).

Every literal-pool word 0x0C0EB420 (the sprite draw routine, struct in r4) is redirected to a
shim in a zero-filled, unused part of 1ST_READ (0x8C18C600). The shim appends 32 bytes per call
to a ring buffer at 0x8CCC0000-0x8CDC0000 (unused RAM) and jumps on to the real routine:
    tex, x, y, du, dv, u0, v0, caller PR      (struct +0 +4 +8 +16 +20 +24 +28; floats, uv 0..1)
The write pointer is at 0x8C18C5F0.

  python tools/build.py --spritelog                  -> build/log/netdetennis_log.gdi
  route: ... then 'dump 0x8C180000 0x40000 m06' + 'dump 0x8CCC0000 0x40000 l0' .. 'l3'
  python tools/spritelog.py DUMPDIR [PREFIX] [--all] list the sprites of the last ~3000 draws
                                                     (dumps named PREFIXl0..l3, PREFIXm06)
"""
import glob, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

BASE = 0x8C010000
DRAW = 0x0C0EB420
SHIM = 0x8C18C600
PTR = 0x8C18C5F0
BUF0, BUF1 = 0x8CCC0000, 0x8CDC0000


def shim():
    from sh4asm import asm
    return asm('''
        mov.l @PTRA,r1
        mov.l @r1,r2
        mov.l @END,r3
        cmp/hs r3,r2
        bf ok
        mov.l @START,r2
    ok:
        mov.l @r4,r0
        mov.l r0,@r2
        mov.l @(4,r4),r0
        mov.l r0,@(4,r2)
        mov.l @(8,r4),r0
        mov.l r0,@(8,r2)
        mov.l @(16,r4),r0
        mov.l r0,@(12,r2)
        mov.l @(20,r4),r0
        mov.l r0,@(16,r2)
        mov.l @(24,r4),r0
        mov.l r0,@(20,r2)
        mov.l @(28,r4),r0
        mov.l r0,@(24,r2)
        .word 0x002A
        mov.l r0,@(28,r2)
        add #32,r2
        mov.l r2,@r1
        mov.l @REAL,r0
        jmp @r0
        nop
        .align 4
    PTRA:  .long 0x8C18C5F0
    END:   .long 0x8CDC0000
    START: .long 0x8CCC0000
    REAL:  .long 0x8C0EB420
    ''', SHIM)[0]


def apply(exe):
    exe = bytearray(exe)
    code = shim()
    o = SHIM - BASE
    assert exe[o - 0x20:o + len(code)] == bytes(0x20 + len(code)), 'shim area not empty'
    exe[o:o + len(code)] = code
    struct.pack_into('<I', exe, PTR - BASE, BUF0)
    n = 0
    tgt = struct.pack('<I', DRAW)
    i = exe.find(tgt)
    while i >= 0:
        if i % 4 == 0 and i < 0x100000:          # literal pools in code
            struct.pack_into('<I', exe, i, SHIM & 0x1FFFFFFF | 0x0C000000)
            n += 1
        i = exe.find(tgt, i + 1)
    print('spritelog: %d call sites hooked' % n)
    return exe


def load(d, pre=''):
    buf = b''.join(open(os.path.join(d, pre + 'l%d.bin' % k), 'rb').read() for k in range(4))
    m06 = open(os.path.join(d, pre + 'm06.bin'), 'rb').read()
    ptr = struct.unpack_from('<I', m06, PTR - 0x8C180000)[0]
    return buf, ptr


def main():
    d = sys.argv[1]
    pre = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith('-') else ''
    buf, ptr = load(d, pre)
    recs = []
    pos = ptr - BUF0
    n = len(buf) // 32
    limit = n if '--all' in sys.argv else 3000
    # walk backwards from the write pointer (ring buffer): the last ~3000 draws
    seen = set()
    order = []
    for k in range(1, limit):
        i = (pos // 32 - k) % n
        tex, x, y, du, dv, u0, v0, pr = struct.unpack_from('<IffffffI', buf, i * 32)
        if tex == 0 and pr == 0:
            break
        key = (pr, tex, round(u0 * 512), round(v0 * 512), round(du * 512), round(dv * 512), round(x), round(y))
        if key not in seen:
            seen.add(key)
            order.append(key)
    for key in sorted(order, key=lambda t: (t[1], t[3], t[2])):
        pr, tex, u, v, w, h, x, y = key
        print('tex%-3d uv=(%3d,%3d,%3d,%3d) at (%4d,%4d)  from %08X' % (tex, u, v, w, h, x, y, pr))


if __name__ == '__main__':
    main()
