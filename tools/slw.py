"""Capcom SLW codec (Net de Tennis), reversed from 1ST_READ 0x8C0117B4.

Stream of 16-bit LE words. A flag word is read whenever the mask runs out (mask 0x8000 ->
0x0001, MSB first). Flag bit 1 = reference word w: len = w>>11, off = w&0x7FF; if len == 0
then off = w and len = next word. off == 0: len zero words (len == 0 too: end of stream).
Otherwise copy len words from dst - off words. Flag bit 0 = literal word.

  python tools/slw.py d IN OUT      decompress
  python tools/slw.py c IN OUT      compress
  python tools/slw.py test FILES..  roundtrip check
"""
import struct, sys
from array import array


def decompress(data):
    src = array('H')
    src.frombytes(data[:len(data) // 2 * 2])
    out = array('H')
    i = 0
    mask = 0
    flags = 0
    n = len(src)
    while i < n:
        if mask == 0:
            flags = src[i]; i += 1
            mask = 0x8000
        if flags & mask:
            w = src[i]; i += 1
            ln = w >> 11
            if ln:
                off = w & 0x7FF
            else:
                off = w
                ln = src[i]; i += 1
            if off == 0:
                if ln == 0:
                    return out.tobytes(), i * 2
                out.extend([0] * ln)
            else:
                s = len(out) - off
                for k in range(ln):
                    out.append(out[s + k])
        else:
            out.append(src[i]); i += 1
        mask >>= 1
    raise ValueError('no end marker')


def compress(data):
    if len(data) & 1:
        data += b'\0'
    w = array('H')
    w.frombytes(data)
    n = len(w)
    out = array('H')
    flagpos = -1
    bit = 0

    def put(isref, *words):
        nonlocal flagpos, bit
        if bit == 0:
            flagpos = len(out)
            out.append(0)
            bit = 0x8000
        if isref:
            out[flagpos] |= bit
        out.extend(words)
        bit >>= 1

    # hash chains on word pairs
    head = {}
    prev = [-1] * n
    i = 0
    MAXCHAIN = 64
    while i < n:
        # zero run
        z = 0
        while i + z < n and w[i + z] == 0 and z < 0xFFFF:
            z += 1
        best_len, best_off = 0, 0
        if i + 1 < n:
            key = (w[i] << 16) | w[i + 1]
            j = head.get(key, -1)
            chain = 0
            while j >= 0 and i - j <= 0x7FF and chain < MAXCHAIN:
                l = 0
                lim = min(n - i, 0xFFFF)
                while l < lim and w[j + l] == w[i + l]:
                    l += 1
                if l > best_len:
                    best_len, best_off = l, i - j
                    if l == lim:
                        break
                j = prev[j]
                chain += 1
        if z >= 2 and z >= best_len:
            if z <= 31:
                put(1, z << 11)
            else:
                put(1, 0, z)
            adv = z
        elif best_len >= 2:
            if best_len <= 31:
                put(1, (best_len << 11) | best_off)
            else:
                put(1, best_off, best_len)
            adv = best_len
        else:
            put(0, w[i])
            adv = 1
        for k in range(i, min(i + adv, n - 1)):
            key = (w[k] << 16) | w[k + 1]
            prev[k] = head.get(key, -1)
            head[key] = k
        i += adv
    put(1, 0, 0)
    return out.tobytes()


def main():
    cmd = sys.argv[1]
    if cmd == 'd':
        d, used = decompress(open(sys.argv[2], 'rb').read())
        open(sys.argv[3], 'wb').write(d)
        print(len(d), 'bytes, consumed', used)
    elif cmd == 'c':
        c = compress(open(sys.argv[2], 'rb').read())
        open(sys.argv[3], 'wb').write(c)
        print(len(c), 'bytes')
    elif cmd == 'test':
        for f in sys.argv[2:]:
            raw = open(f, 'rb').read()
            d, used = decompress(raw)
            c = compress(d)
            d2, _ = decompress(c)
            print(f, len(raw), used, '->', len(d), 're', len(c), 'OK' if d2 == d else 'FAIL')


if __name__ == '__main__':
    main()
