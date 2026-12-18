"""Insert translated strings into 1ST_READ.BIN.

Strings come from text/main.json (catalog entries + "en"). An English string that fits its
original slot is written in place; otherwise it is relocated into free space and every pointer
word that referenced it is rewritten (keeping the pointer's original area bits, 0x0C/0x8C/0xAC).

Free space: tails of shrunk strings (4-aligned, only in strings with no alias pointing inside),
the pad between the program image end and BSS start, and any extra regions in FREE_EXTRA.

Text encoding: ASCII -> single bytes (renderer draws JIS row 0x29 half-width glyphs at half
advance); anything else -> cp932 (full-width). Escapes: {XX} raw byte.
"""
import json, re, struct

BASE = 0x8C010000
IMAGE_END_PAD = (0x1A36B4, 0x1A3F00)   # file offsets: after the image up to BSS start
FREE_EXTRA = []


def encode(s):
    out = bytearray()
    i = 0
    while i < len(s):
        m = re.match(r'\{([0-9A-Fa-f]{2})\}', s[i:])
        if m:
            out.append(int(m.group(1), 16)); i += 4; continue
        ch = s[i]
        if ord(ch) < 0x80:
            out.append(ord(ch))
        else:
            out += ch.encode('cp932')
        i += 1
    return bytes(out)


def safe_slot(d, off, nbytes, next_start):
    """Bytes usable in place: string + NUL, rounded up to 4 unless the zero run reaches the next string."""
    end = off + nbytes  # NUL position
    j = end
    while j < len(d) and d[j] == 0 and j < next_start:
        j += 1
    if j == next_start:
        return next_start - off
    a4 = (end + 1 + 3) & ~3
    return min(a4, j) - off


def insert(d, entries, log=None):
    """d: bytearray of 1ST_READ. entries: list of dicts with addr(hex str), bytes, refs, jp, en."""
    d = d if isinstance(d, bytearray) else bytearray(d)
    starts = sorted(int(e['addr'], 16) - BASE for e in entries)
    aliases = [int(e['addr'], 16) - BASE for e in entries if e.get('alias')]
    import bisect
    free = []   # (off, size)
    reloc = []
    stats = {'inplace': 0, 'reloc': 0, 'kept': 0}
    for e in entries:
        if e.get('alias'):
            continue
        off = int(e['addr'], 16) - BASE
        k = bisect.bisect_right(starts, off)
        nxt = starts[k] if k < len(starts) else len(d)
        slot = safe_slot(d, off, e['bytes'], nxt)
        has_alias = any(off < a < off + e['bytes'] for a in aliases)
        en = e.get('en')
        if en is None:
            stats['kept'] += 1
            continue
        enc = encode(en) + b'\0'
        if len(enc) <= slot:
            d[off:off + slot] = enc + b'\0' * (slot - len(enc))
            stats['inplace'] += 1
            tail = (off + len(enc) + 3) & ~3
            if not has_alias and off + slot - tail >= 8:
                free.append((tail, off + slot - tail))
        else:
            reloc.append((e, enc))
            if not has_alias:
                d[off:off + slot] = b'\0' * slot
                a = (off + 3) & ~3
                if off + slot - a >= 8:
                    free.append((a, off + slot - a))
    # handle alias entries (pointers into the middle of a string): translate as own string
    for e in entries:
        if e.get('alias') and e.get('en'):
            reloc.append((e, encode(e['en']) + b'\0'))
    # extend image into the pad before BSS
    pad0, pad1 = IMAGE_END_PAD
    if len(d) < pad1:
        d += b'\0' * (pad1 - len(d))
    free.append((pad0, pad1 - pad0))
    free += FREE_EXTRA
    # best-fit placement, largest strings first
    reloc.sort(key=lambda x: -len(x[1]))
    fails = []
    for e, enc in reloc:
        need = len(enc)
        cand = [i for i, (o, s) in enumerate(free) if s >= need]
        if not cand:
            fails.append(e['id'])
            continue
        i = min(cand, key=lambda i: free[i][1])
        o, s = free[i]
        d[o:o + need] = enc
        used = (need + 3) & ~3
        free[i] = (o + used, s - used)
        new = o + BASE
        for r in e['refs']:
            r = int(r, 16)
            old = struct.unpack_from('<I', d, r)[0]
            struct.pack_into('<I', d, r, (old & 0xE0000000) | (new & 0x1FFFFFFF))
        stats['reloc'] += 1
        if log is not None:
            log.append('%s %s -> %08X (%d bytes)' % (e['id'], e['addr'], new, need))
    stats['free_left'] = sum(s for o, s in free)
    stats['fails'] = fails
    return d, stats
