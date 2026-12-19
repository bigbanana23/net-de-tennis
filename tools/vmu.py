"""VMU image (128 KB, 256 blocks of 512 bytes) reader.

  python tools/vmu.py IMAGE                 list files
  python tools/vmu.py IMAGE NAME OUT        extract a file (all its blocks, FAT order)
  python tools/vmu.py fixfat IMAGE          rebuild missing FAT chains in place
"""
import struct, sys

B = 512


def blocks(img):
    return [img[i * B:(i + 1) * B] for i in range(len(img) // B)]


def root(img):
    r = blocks(img)[255]
    fat_loc, fat_n, dir_loc, dir_n = struct.unpack_from('<HHHH', r, 0x46)
    return fat_loc, fat_n, dir_loc, dir_n


def fat(img):
    fat_loc = root(img)[0]
    return struct.unpack_from('<256H', blocks(img)[fat_loc])


def entries(img):
    _, _, dir_loc, dir_n = root(img)
    bl = blocks(img)
    out = []
    for k in range(dir_n):
        b = bl[dir_loc - k]
        for j in range(16):
            e = b[j * 32:(j + 1) * 32]
            if e[0] == 0:
                continue
            ftype, copy, first = e[0], e[1], struct.unpack_from('<H', e, 2)[0]
            name = e[4:16].decode('ascii', 'replace').rstrip()
            size, hdr = struct.unpack_from('<HH', e, 0x18)
            out.append(dict(type=ftype, copy=copy, first=first, name=name, size=size, hdr=hdr,
                            time=e[16:24].hex()))
    return out


def read(img, e):
    f = fat(img)
    bl = blocks(img)
    data, b = bytearray(), e['first']
    for _ in range(e['size']):
        data += bl[b]
        b = f[b]
        if b in (0xFFFA, 0xFFFC):
            break
    return bytes(data)


def fixfat(img):
    """Rebuild the FAT chains of all files (blocks first, first-1, ... as the game allocates).
    Saves made by the network mode in Flycast reach the card without their FAT update."""
    img = bytearray(img)
    fat_loc = root(img)[0]
    f = list(fat(img))
    for e in entries(img):
        bl = [e['first'] - k for k in range(e['size'])]
        for a, b in zip(bl, bl[1:] + [None]):
            f[a] = 0xFFFA if b is None else b
        print('fixed %s: blocks %d..%d' % (e['name'], bl[0], bl[-1]))
    struct.pack_into('<256H', img, fat_loc * B, *f)
    return bytes(img)


if __name__ == '__main__':
    if sys.argv[1] == 'fixfat':
        p = sys.argv[2]
        with open(p, 'rb') as fh:
            data = fixfat(fh.read())
        with open(p, 'wb') as fh:
            fh.write(data)
        sys.exit()
    img = open(sys.argv[1], 'rb').read()
    if len(sys.argv) > 3:
        e = [x for x in entries(img) if x['name'] == sys.argv[2]][0]
        open(sys.argv[3], 'wb').write(read(img, e))
    else:
        for e in entries(img):
            d = read(img, e)
            print('%-12s type %02X first %3d blocks %3d hdr %d time %s  desc %r' % (
                e['name'], e['type'], e['first'], e['size'], e['hdr'], e['time'],
                d[:16].decode('cp932', 'replace')))
