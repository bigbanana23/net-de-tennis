"""Print ASCII and Shift-JIS strings in a binary with offsets.
  python -X utf8 tools/strs.py FILE [--min N] [--sjis] [--ascii] [--base 0x8C010000] [--grep RE]
"""
import argparse, re, sys


def is_sjis_lead(b):
    return 0x81 <= b <= 0x9F or 0xE0 <= b <= 0xEF


def scan(data, minlen=4, want_sjis=True, want_ascii=True):
    i = 0
    n = len(data)
    while i < n:
        start = i
        chars = 0
        jp = 0
        while i < n:
            b = data[i]
            if is_sjis_lead(b) and i + 1 < n and (0x40 <= data[i + 1] <= 0xFC and data[i + 1] != 0x7F):
                i += 2; chars += 1; jp += 1
            elif 0x20 <= b < 0x7F or b in (0x0A, 0x0D, 0x09):
                i += 1; chars += 1
            elif 0xA1 <= b <= 0xDF:
                i += 1; chars += 1; jp += 1
            else:
                break
        if chars >= minlen and (i >= n or data[i] == 0):
            s = data[start:i]
            if (jp and want_sjis) or (not jp and want_ascii):
                try:
                    yield start, s.decode('cp932'), jp
                except UnicodeDecodeError:
                    pass
        if i == start:
            i += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('file')
    ap.add_argument('--min', type=int, default=4)
    ap.add_argument('--sjis', action='store_true')
    ap.add_argument('--ascii', action='store_true')
    ap.add_argument('--base', type=lambda x: int(x, 0), default=0)
    ap.add_argument('--grep')
    a = ap.parse_args()
    data = open(a.file, 'rb').read()
    ws = a.sjis or not a.ascii
    wa = a.ascii or not a.sjis
    rx = re.compile(a.grep, re.I) if a.grep else None
    for off, s, jp in scan(data, a.min, ws, wa):
        if rx and not rx.search(s):
            continue
        print(f'{off + a.base:08X} {s!r}')


if __name__ == '__main__':
    main()
