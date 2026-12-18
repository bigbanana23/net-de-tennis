"""Catalog Shift-JIS strings in 1ST_READ.BIN that are reached by an absolute pointer.

  python -X utf8 tools/catalog.py [--bin work/disc/1ST_READ.BIN] [--out text/main_jp.json]

A string counts when some aligned 32-bit word in the binary equals its address in the
0x0C/0x8C/0xAC mirrors (or it directly follows another referenced string in the same run,
i.e. a pointer to the run start). Each entry: id, addr, slot (bytes available incl. NUL
padding up to the next string/data), refs (file offsets of pointer words), jp text.
"""
import argparse, json, re, struct, sys, os

BASE = 0x8C010000
JP = re.compile(r'[\u3000-\u30ff\u4e00-\u9fff\uff01-\uff9f\u2010-\u2312\u25a0-\u266f]')


def sjis_run(d, i):
    """Return end index of a plausible SJIS/ASCII string starting at i (exclusive, at NUL)."""
    n = len(d)
    j = i
    while j < n and d[j] != 0:
        b = d[j]
        if (0x81 <= b <= 0x9F or 0xE0 <= b <= 0xEF) and j + 1 < n and 0x40 <= d[j + 1] <= 0xFC and d[j + 1] != 0x7F:
            j += 2
        elif 0x20 <= b < 0x7F or b in (0x0A, 0x0D, 0x09) or 0xA1 <= b <= 0xDF:
            j += 1
        else:
            return None
    return j


def build(path):
    d = open(path, 'rb').read()
    # pointer index: address -> list of offsets
    ptrs = {}
    for o in range(0, len(d) - 3, 4):
        v = struct.unpack_from('<I', d, o)[0]
        a = (v & 0x1FFFFFFF) | 0x80000000
        if BASE <= a < BASE + len(d) and (v >> 29) in (0, 4, 5):
            ptrs.setdefault(a - BASE, []).append(o)
    entries = []
    for off in sorted(ptrs):
        if off == 0 or (d[off - 1] != 0 and off % 4 != 0 and False):
            pass
        end = sjis_run(d, off)
        if end is None or end == off:
            continue
        try:
            s = d[off:end].decode('cp932')
        except UnicodeDecodeError:
            continue
        if not JP.search(s):
            continue
        # reject code-looking noise: control chars, half-width katakana junk, odd ASCII mix
        if re.search(r'[\t\x00-\x08\x0b-\x1f]', s):
            continue
        hk = len(re.findall(r'[\uff61-\uff9f]', s))
        fw = len(re.findall(r'[\u3000-\u30ff\u4e00-\u9fff\uff01-\uff5e]', s))
        if hk > fw or fw == 0:
            continue
        if fw == 1 and len(s) > 2 and not re.fullmatch(r'[\x20-\x7e]*[\u3000-\u30ff\u4e00-\u9fff\uff01-\uff5e][\x20-\x7e]*', s):
            continue
        # string must start at a boundary: previous byte NUL (or the pointer is mid-string: skip)
        if off > 0 and d[off - 1] != 0:
            # pointer into the middle of a string (suffix sharing) - record as alias
            entries.append({'addr': off + BASE, 'end': end, 'refs': ptrs[off], 'jp': s, 'alias': True})
            continue
        entries.append({'addr': off + BASE, 'end': end, 'refs': ptrs[off], 'jp': s})
    # compute slot: from addr to next referenced entry start or next non-zero byte after NUL run
    starts = sorted(e['addr'] - BASE for e in entries)
    import bisect
    for e in entries:
        a = e['addr'] - BASE
        k = bisect.bisect_right(starts, a)
        nxt = starts[k] if k < len(starts) else len(d)
        j = e['end']
        while j < len(d) and d[j] == 0 and j < nxt:
            j += 1
        e['slot'] = min(j, nxt) - a
        e['bytes'] = e['end'] - a
        del e['end']
    for i, e in enumerate(entries):
        e['id'] = 'M%04d' % i
    return entries


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bin', default='work/disc/1ST_READ.BIN')
    ap.add_argument('--out', default='text/main_jp.json')
    a = ap.parse_args()
    es = build(a.bin)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    out = [{'id': e['id'], 'addr': '%08X' % e['addr'], 'bytes': e['bytes'], 'slot': e['slot'],
            'refs': ['%06X' % r for r in e['refs']], **({'alias': True} if e.get('alias') else {}),
            'jp': e['jp']} for e in es]
    json.dump(out, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(len(out), 'strings,', sum(1 for e in out if e.get('alias')), 'aliases,',
          sum(e['bytes'] for e in out), 'bytes')


if __name__ == '__main__':
    main()
