"""GD-ROM high-density track (track03.bin, raw 2352 Mode 1 sectors) ISO9660 tool.

  python tools/gdrom.py list  rom/track03.bin
  python tools/gdrom.py extract rom/track03.bin OUTDIR
  python tools/gdrom.py ip rom/track03.bin OUT.BIN      (IP.BIN, first 16 sectors)

Library: GDTrack(path) -> .files {path: (lba, size)}, .read(path), .read_sectors(lba, n)
Rebuild: build_track(orig_path, out_path, replacements) with in-place-or-append file
placement and regenerated EDC/ECC.
"""
import os, struct, sys

TRACK_LBA = 45000
RAW = 2352


class GDTrack:
    def __init__(self, path, base_lba=TRACK_LBA):
        self.path = path
        self.base = base_lba
        self.f = open(path, 'rb')
        self.nsect = os.path.getsize(path) // RAW
        pvd = self.read_sectors(base_lba + 16, 1)
        assert pvd[1:6] == b'CD001', pvd[:8]
        self.pvd = pvd
        root = pvd[156:156 + 34]
        self.files = {}
        self.dirs = {}
        self._walk(struct.unpack_from('<I', root, 2)[0], struct.unpack_from('<I', root, 10)[0], '')

    def read_sectors(self, lba, n):
        out = bytearray()
        for i in range(n):
            self.f.seek((lba - self.base + i) * RAW + 16)
            out += self.f.read(2048)
        return bytes(out)

    def _walk(self, lba, size, prefix):
        self.dirs[prefix or '/'] = (lba, size)
        data = self.read_sectors(lba, (size + 2047) // 2048)
        pos = 0
        while pos < len(data):
            ln = data[pos]
            if ln == 0:
                pos = (pos // 2048 + 1) * 2048
                continue
            rec = data[pos:pos + ln]
            elba = struct.unpack_from('<I', rec, 2)[0]
            esize = struct.unpack_from('<I', rec, 10)[0]
            flags = rec[25]
            nl = rec[32]
            name = rec[33:33 + nl]
            if name not in (b'\x00', b'\x01'):
                n = name.decode('ascii').split(';')[0]
                full = prefix + '/' + n if prefix else n
                if flags & 2:
                    self._walk(elba, esize, full)
                else:
                    self.files[full] = (elba, esize)
            pos += ln

    def read(self, name):
        lba, size = self.files[name]
        return self.read_sectors(lba, (size + 2047) // 2048)[:size]


# ---------------- EDC / ECC (Mode 1) ----------------
_edc = []
for i in range(256):
    e = i
    for _ in range(8):
        e = (e >> 1) ^ (0xD8018001 if e & 1 else 0)
    _edc.append(e)
_ecc_f = [0] * 256
_ecc_b = [0] * 256
for i in range(256):
    j = (i << 1) ^ (0x11D if i & 0x80 else 0)
    _ecc_f[i] = j
    _ecc_b[i ^ j] = i


def _edc_calc(data):
    e = 0
    for b in data:
        e = (e >> 8) ^ _edc[(e ^ b) & 0xFF]
    return e


def _ecc_pq(sec, major_count, minor_count, major_mult, minor_inc, dest):
    size = major_count * minor_count
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        a = b = 0
        for minor in range(minor_count):
            t = sec[0xC + index]
            index += minor_inc
            if index >= size:
                index -= size
            a ^= t
            b ^= t
            a = _ecc_f[a]
        a = _ecc_b[_ecc_f[a] ^ b]
        sec[dest + major] = a
        sec[dest + major + major_count] = a ^ b


def lba_to_msf(lba):
    lba += 150
    m, r = divmod(lba, 75 * 60)
    s, f = divmod(r, 75)
    bcd = lambda v: ((v // 10) << 4) | (v % 10)
    return bytes([bcd(m), bcd(s), bcd(f)])


def make_sector(lba, data2048):
    sec = bytearray(RAW)
    sec[0:12] = b'\x00' + b'\xff' * 10 + b'\x00'
    sec[12:15] = lba_to_msf(lba)
    sec[15] = 1
    sec[16:16 + 2048] = data2048
    struct.pack_into('<I', sec, 0x810, _edc_calc(sec[0:0x810]))
    _ecc_pq(sec, 86, 24, 2, 86, 0x81C)
    _ecc_pq(sec, 52, 43, 86, 88, 0x8C8)
    return bytes(sec)


def _dir_records(data):
    """Split a directory extent into its records (bytes), in disc order."""
    recs, pos = [], 0
    while pos < len(data):
        ln = data[pos]
        if ln == 0:
            pos = (pos // 2048 + 1) * 2048
            continue
        recs.append(bytes(data[pos:pos + ln]))
        pos += ln
    return recs


def _file_record(template, name, lba, size):
    """A file record shaped like `template` (same date / volume fields) for NAME;1."""
    nm = name.encode('ascii') + b';1'
    ln = 33 + len(nm) + (1 - len(nm) % 2)
    r = bytearray(ln)
    r[0] = ln
    struct.pack_into('<I', r, 2, lba)
    struct.pack_into('>I', r, 6, lba)
    struct.pack_into('<I', r, 10, size)
    struct.pack_into('>I', r, 14, size)
    r[18:25] = template[18:25]          # recording date
    r[25] = 0                           # flags: plain file
    r[28:32] = template[28:32]          # volume sequence number
    r[32] = len(nm)
    r[33:33 + len(nm)] = nm
    return bytes(r)


def _layout_dir(recs, nsec, dname):
    """Lay records into nsec sectors (none may straddle a sector boundary)."""
    out = bytearray(nsec * 2048)
    pos = 0
    for r in recs:
        if pos % 2048 + len(r) > 2048:
            pos = (pos // 2048 + 1) * 2048
        if pos + len(r) > len(out):
            raise ValueError('directory %s is full: new files need it to grow (not supported)' % dname)
        out[pos:pos + len(r)] = r
        pos += len(r)
    return out


def build_track(orig_path, out_path, replacements, base_lba=TRACK_LBA, verbose=True):
    """Write a new track03 with files replaced. A file that fits its old sector run is
    rewritten in place; a bigger one is appended after the last sector and its directory
    record (and PVD volume size) updated. A name not on the disc is a new file: appended,
    and a record inserted (sorted) into its existing parent directory, which must have room.
    Only touched sectors are regenerated."""
    import shutil
    t = GDTrack(orig_path, base_lba)
    shutil.copyfile(orig_path, out_path)
    end_lba = base_lba + t.nsect
    dir_patches = {}  # name -> (newlba, newsize)
    new_files = {}    # parent dir ('/' or 'DPETC') -> [(name, lba, size)]
    sector_writes = {}
    used = sorted((l, l + (s + 2047) // 2048) for l, s in t.files.values())
    # match names case-insensitively (the disc is upper case)
    upper = {k.upper(): k for k in t.files}
    for name, data in replacements.items():
        name = upper.get(name.upper(), name)
        if name not in t.files:
            parent, _, base = name.upper().rpartition('/')
            parent = parent or '/'
            if parent not in t.dirs:
                raise ValueError('new file %s: no directory %s on the disc' % (name, parent))
            new_n = (len(data) + 2047) // 2048
            nl = end_lba
            end_lba += new_n
            pad = data + b'\x00' * (new_n * 2048 - len(data))
            for i in range(new_n):
                sector_writes[nl + i] = pad[i * 2048:(i + 1) * 2048]
            new_files.setdefault(parent, []).append((base, nl, len(data)))
            if verbose:
                print(f'  {name}: new file at {nl} ({len(data)})')
            continue
        lba, size = t.files[name]
        old_n = (size + 2047) // 2048
        new_n = (len(data) + 2047) // 2048
        # sectors free after this file (up to the next file or the track end)
        nxt = min([a for a, b in used if a >= lba + old_n] + [base_lba + t.nsect])
        if new_n <= old_n or lba + new_n <= nxt:
            nl = lba
        else:
            nl = end_lba
            end_lba += new_n
            if verbose:
                print(f'  {name}: relocated {lba}->{nl} ({size}->{len(data)})')
        pad = data + b'\x00' * (new_n * 2048 - len(data))
        for i in range(new_n):
            sector_writes[nl + i] = pad[i * 2048:(i + 1) * 2048]
        if nl != lba or len(data) != size:
            dir_patches[name] = (nl, len(data))
    # patch directory records
    for dname, (dlba, dsize) in t.dirs.items():
        nsec = (dsize + 2047) // 2048
        data = bytearray(t.read_sectors(dlba, nsec))
        changed = False
        pos = 0
        prefix = '' if dname == '/' else dname
        while pos < len(data):
            ln = data[pos]
            if ln == 0:
                pos = (pos // 2048 + 1) * 2048
                continue
            nl_ = data[pos + 32]
            nm = data[pos + 33:pos + 33 + nl_]
            if nm not in (b'\x00', b'\x01') and not data[pos + 25] & 2:
                n = nm.decode('ascii').split(';')[0]
                full = prefix + '/' + n if prefix else n
                if full in dir_patches:
                    a, s = dir_patches[full]
                    struct.pack_into('<I', data, pos + 2, a)
                    struct.pack_into('>I', data, pos + 6, a)
                    struct.pack_into('<I', data, pos + 10, s)
                    struct.pack_into('>I', data, pos + 14, s)
                    changed = True
            pos += ln
        if dname in new_files:
            recs = _dir_records(data)
            have = {r[33:33 + r[32]].split(b';')[0].upper() for r in recs[2:]}
            tmpl = next((r for r in recs[2:] if not r[25] & 2), recs[0])
            for base, a, s in new_files[dname]:
                if base.encode('ascii') in have:
                    raise ValueError('new file %s/%s already exists' % (dname, base))
                recs.append(_file_record(tmpl, base, a, s))
            # '.' and '..' stay first; the rest sorted by name (ISO 9660 order)
            recs = recs[:2] + sorted(recs[2:], key=lambda r: r[33:33 + r[32]].split(b';')[0])
            data = _layout_dir(recs, nsec, dname)
            changed = True
        if changed:
            for i in range(nsec):
                sector_writes[dlba + i] = bytes(data[i * 2048:(i + 1) * 2048])
    total = end_lba - base_lba
    if total > t.nsect:
        pvd = bytearray(t.pvd)
        struct.pack_into('<I', pvd, 80, end_lba)
        struct.pack_into('>I', pvd, 84, end_lba)
        sector_writes[base_lba + 16] = bytes(pvd)
    t.f.close()
    with open(out_path, 'r+b') as f:
        for lba in sorted(sector_writes):
            f.seek((lba - base_lba) * RAW)
            f.write(make_sector(lba, sector_writes[lba]))
    return dir_patches


def main():
    cmd = sys.argv[1]
    t = GDTrack(sys.argv[2])
    if cmd == 'list':
        for n, (lba, size) in sorted(t.files.items(), key=lambda x: x[1][0]):
            print(f'{lba:7d} {size:10d}  {n}')
        print(len(t.files), 'files', t.nsect, 'sectors')
    elif cmd == 'extract':
        out = sys.argv[3]
        for n in t.files:
            p = os.path.join(out, n)
            os.makedirs(os.path.dirname(p) or out, exist_ok=True)
            with open(p, 'wb') as f:
                f.write(t.read(n))
    elif cmd == 'ip':
        with open(sys.argv[3], 'wb') as f:
            f.write(t.read_sectors(TRACK_LBA, 16))


if __name__ == '__main__':
    main()
