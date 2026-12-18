"""Translation batches for text/main.json.

  python -X utf8 tools/batches.py split [--size 140]     -> text/batches/bNNN.tsv (+ terms)
  python -X utf8 tools/batches.py check bNNN              validate text/batches/bNNN.out.tsv
  python -X utf8 tools/batches.py merge [bNNN ...]        merge checked outputs into text/main.json
  python -X utf8 tools/batches.py fit "text"              show display width

Input TSV columns: id, width, group, jp     (width = display limit in half-width cells;
a full-width char is 2 cells, ASCII 1). Output: id<TAB>EN, one per input id.
"""
import json, os, re, sys, glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, 'text', 'main.json')
BDIR = os.path.join(ROOT, 'text', 'batches')

# ranges (address, inclusive) never translated: test text, keyboard and kana tables,
# profanity filter word list
SKIP_RANGES = [
    (0x8C000000, 0x8C10B173),   # code-region noise + PostPet/"全角ABC" developer test text
    (0x8C10C858, 0x8C10C8AF),   # kinsoku (line-break) punctuation tables
    (0x8C10C9B4, 0x8C10E0D7),   # software keyboard symbol/kana layouts, romaji->kana table
    (0x8C10F538, 0x8C10F90F),   # kinsoku tables + profanity filter list
    (0x8C10FFE0, 0x8C1000E3),   # font test line
    (0x8C113000, 0x8C200000),   # tables / noise past the text area (handled by hand)
]
GROUPS = [
    (0x8C10B774, 'vmu: memory card / NET file messages'),
    (0x8C10BCA4, 'unlock notices + network-mode notices'),
    (0x8C10C2D0, 'modem status (debug-ish)'),
    (0x8C10C6A8, 'network: fees, ranking, record display'),
    (0x8C10C8B0, 'network menu help / tournament rounds'),
    (0x8C10E0D8, 'network registration / connection dialogs'),
    (0x8C10FB70, 'debug menu descriptions'),
    (0x8C10FF54, 'misc system'),
    (0x8C110128, 'character names, balloon setup'),
    (0x8C110268, 'balloon quips (speech bubbles)'),
    (0x8C111160, 'misc menus / options'),
]


def width(s):
    w = 0
    for ch in s:
        w += 1 if ord(ch) < 0x80 or 0xFF61 <= ord(ch) <= 0xFF9F else 2
    return w


def skipped(e):
    a = int(e['addr'], 16)
    return any(lo <= a <= hi for lo, hi in SKIP_RANGES)


def group_of(a):
    g = ''
    for start, name in GROUPS:
        if a >= start:
            g = name
    return g


def split(size):
    es = json.load(open(MAIN, encoding='utf-8'))
    todo = [e for e in es if not skipped(e) and not e.get('en')]
    os.makedirs(BDIR, exist_ok=True)
    if glob.glob(os.path.join(BDIR, 'b*.tsv')):
        sys.exit('batches exist; refusing to overwrite')
    n = 0
    for i in range(0, len(todo), size):
        n += 1
        with open(os.path.join(BDIR, 'b%03d.tsv' % n), 'w', encoding='utf-8', newline='\n') as f:
            f.write('id\twidth\tgroup\tjp\n')
            for e in todo[i:i + size]:
                f.write('%s\t%d\t%s\t%s\n' % (e['id'], width(e['jp']), group_of(int(e['addr'], 16)), e['jp']))
    print(n, 'batches,', len(todo), 'entries')


def read_out(b):
    p = os.path.join(BDIR, b + '.out.tsv')
    out = {}
    dup = []
    for line in open(p, encoding='utf-8'):
        line = line.rstrip('\n').rstrip('\r')
        if not line.strip() or line.startswith('id\t'):
            continue
        if '\t' not in line:
            raise SystemExit('%s: line without tab: %r' % (b, line))
        k, v = line.split('\t', 1)
        if k in out:
            dup.append(k)
        out[k] = v
    return out, dup


def check(b, quiet=False):
    inp = {}
    for line in open(os.path.join(BDIR, b + '.tsv'), encoding='utf-8'):
        p = line.rstrip('\n').split('\t')
        if p[0] == 'id':
            continue
        inp[p[0]] = (int(p[1]), p[3])
    out, dup = read_out(b)
    errs = []
    if dup:
        errs.append('duplicate ids: %s' % dup)
    miss = set(inp) - set(out)
    extra = set(out) - set(inp)
    if miss:
        errs.append('missing ids: %s' % sorted(miss))
    if extra:
        errs.append('unknown ids: %s' % sorted(extra))
    ok_fw = set('＃＄＜＞＾・♪☆～')
    for k, v in out.items():
        if k not in inp:
            continue
        w, jp = inp[k]
        bad = [c for c in v if ord(c) >= 0x80 and c not in ok_fw]
        if bad:
            errs.append('%s: non-ASCII chars %r (allowed full-width: %s)' % (k, ''.join(bad), ''.join(sorted(ok_fw))))
        for tok in re.findall(r'%-?\d*[ds]|＃', jp):
            if v.count(tok) != jp.count(tok):
                errs.append('%s: placeholder %r count differs' % (k, tok))
        if '\\' in v or '\t' in v:
            errs.append('%s: backslash/tab not allowed' % k)
        if width(v) > max(w, 2) + (0 if w <= 8 else 2):
            errs.append('%s: width %d > limit %d: %r' % (k, width(v), w, v))
        if re.search(r'(%\d*d|＃)(st|nd|rd|th)\b', v):
            errs.append('%s: ordinal suffix glued to a variable' % k)
    if errs:
        print('\n'.join(errs))
        return False
    if not quiet:
        print('OK', b, len(out))
    return True


def merge(bs):
    es = json.load(open(MAIN, encoding='utf-8'))
    byid = {e['id']: e for e in es}
    if not bs:
        bs = sorted(os.path.basename(p)[:-8] for p in glob.glob(os.path.join(BDIR, 'b*.out.tsv')))
    n = 0
    for b in bs:
        if not check(b, quiet=True):
            print('refusing', b)
            continue
        out, _ = read_out(b)
        for k, v in out.items():
            byid[k]['en'] = v
            n += 1
    json.dump(es, open(MAIN, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('merged', n)


def main():
    cmd = sys.argv[1]
    if cmd == 'split':
        size = int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[2] == '--size' else 140
        split(size)
    elif cmd == 'check':
        ok = all([check(b) for b in sys.argv[2:]])
        sys.exit(0 if ok else 1)
    elif cmd == 'merge':
        merge(sys.argv[2:])
    elif cmd == 'fit':
        print(width(sys.argv[2]))


if __name__ == '__main__':
    main()
