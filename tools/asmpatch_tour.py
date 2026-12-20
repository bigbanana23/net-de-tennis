"""Offline TOURNAMENT mode: sixth main-menu entry, 16-player knockout (docs/re/tournament.md).

Run by build.py after asmpatch and spritepatch (the two menu sprite tables are copied from the
already patched exe, so widened labels keep their rectangles).

The code lives in the lowest part of the 8 KB interrupt stack 0x8C18C560..0x8C18E560 (only
0x8C18E568 switches to it, it grows down from the top).
"""
import os, struct, sys

BASE = 0x8C010000
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import sh4asm

ORG = 0x8C18C560
LIMIT = 0xE00                 # bytes of the 8 KB stack area we may use (all of it stayed zero in every test run,
                              # work/tour/stkdepth.py; 4.5 KB stay free for the stack)

ROUNDS = [b'ROUND OF 16', b'QUARTERFINAL', b'SEMIFINAL', b'FINAL']
RAISE = [0, 1, 2, 3]          # stars added to the Difficulty option, per round (max 7)

# Netplay unlocks, in the order of the game's message table 0x0C13FCF8 (M0071-M0075): (byte in the save block
# 0x0C2361CC, value when fully unlocked). A network login raises them from the player's record (0x8C01BC9C):
# balloon faces = battles / 5 up to 13, hidden colors and Melody at 20 / 40, racket types and the dog at 15 / 19.
# Winning the tournament gives one the player does not have yet, chosen at random (tournament.s `reward`).
UNLOCKS = [(0xA1, 13),        # Balloon faces added (all 13)
           (0xA2, 1),         # Hidden colors unlocked
           (0xA0, 1),         # Melody appears!
           (0xA3, 1),         # Racket types unlocked
           (0xA4, 1)]         # You can add a dog

# The PLAYER SELECT radar of each character, read off the screen in pixels (work/tour/radar.py; the table itself
# was not found). Order POWER GUTS FOOTWORK MIRACLE CONTROL VOLLEY BACKHAND SPIN, clockwise from the top right.
# The totals are all 176-195, so the CPU matches use a duel (tournament.s `pick`): each stat against the next one
# round the chart. Odds checked with work/tour/ratings.py ring: 39-60 % against the field, up to 92 % in one pairing.
STATS = [
    [18, 46, 23, 23, 24, 9, 27, 14],   # 0 Hikaru
    [22, 16, 22, 23, 46, 14, 22, 14],  # 1 Fengmin
    [18, 11, 51, 12, 32, 20, 24, 18],  # 2 Luis
    [18, 16, 18, 23, 27, 47, 22, 14],  # 3
    [18, 24, 18, 52, 24, 14, 18, 14],  # 4
    [18, 20, 23, 33, 16, 20, 48, 14],  # 5
    [20, 20, 18, 23, 27, 14, 14, 48],  # 6
    [44, 23, 23, 18, 24, 9, 22, 14],   # 7 Elysia
    [30, 51, 23, 33, 14, 9, 18, 14],   # 8
    [25, 16, 28, 18, 46, 14, 18, 14],  # 9
    [30, 21, 52, 18, 20, 14, 18, 14],  # 10
    [28, 21, 23, 18, 26, 36, 9, 16],   # 11
    [18, 20, 18, 52, 24, 18, 14, 14],  # 12
    [33, 16, 28, 21, 10, 14, 48, 24],  # 13
    [25, 21, 28, 18, 24, 11, 9, 46],   # 14
    [44, 32, 18, 33, 20, 14, 18, 14],  # 15
]

# Main menu sprite records in 2-px units (texture SELECT tex 3; art in gfx/edits/SELECT.json)
LABEL = bytes([0, 204, 100, 14, 110])            # u v w h x
DESC = bytes([0, 220, 255, 12, 32, 190])         # u v w h x y
LABELS, DESCS = 0x8C1457F0, 0x8C145809


def panel(x0, y0, x1, y1, argb=0xFF202878, z=4.0):
    return b''.join(struct.pack('<fffI', x, y, z, argb) for x in (x0, x1) for y in (y0, y1))


# Bracket screen: the left half, mirrored by the code. Rows are 44 px apart (fixed in the code), coordinates even.
NAME_X, RIGHT_X, NAME_Y, ROW = 32, 536, 54, 44
LINE_Y = NAME_Y + 10                             # level with the middle of a name
COLS = [116, 148, 184, 224, 320]                 # where each round's lines start, and the centre
BACK_T = 0x80101848                              # bracket background in phase 3, see-through over the scrolling logos
P3_COUNT = 34                                    # court select step 2 countdown after the bracket (game: 120; 33 = sound)
Z = [4.0, 3.0, 2.0]                             # background, grey, gold lines (smaller = nearer; the fade is below 18)


def lines():
    """records x0 y0 x1 y1 (2-px units), number of entries below, first entry, wins needed; 0 ends"""
    def mid(r, j):
        return LINE_Y + ROW * (j << r) + ROW * ((1 << r) - 1) // 2
    out = b''
    for r in range(4):
        n = 1 << r
        for j in range(8 >> r):
            y, x0, x1 = mid(r, j), COLS[r], COLS[r + 1]
            q = [(x0, y - 2, x1, y + 2)]
            if r < 3:
                y2 = mid(r + 1, j // 2)
                q.append((x1 - 4, min(y, y2) - 2, x1, max(y, y2) + 2))
            for a in q:
                assert not any(v & 1 for v in a), a
                out += bytes(v // 2 for v in a) + bytes([n, j * n, r + 1])
    return out + b'\0'


def build(exe):
    """-> (blob for ORG, labels)"""
    def rd(a, n):
        return bytes(exe[a - BASE:a - BASE + n])

    # --- data first: variables, tables, strings
    data = bytearray()
    sym = {}

    def put(name, b, align=1):
        while len(data) % align:
            data.append(0)
        sym[name] = ORG + len(data)
        data.extend(b)

    put('flag', b'\0')        # 0 off, 1 chosen on the main menu, 2 running
    put('round', b'\0')       # 0..3
    put('drawn', b'\0')       # the CPU opponent has been drawn for this player select
    put('ui', b'\0')          # after-match screen: 0 not shown yet, 1 waiting for A
    put('timer', b'\0')
    put('msg', b'\0')         # which screen: see caption in tournament.s
    put('intro', b'\0')       # the first bracket screen has been shown
    put('seed', struct.pack('<I', 0x2A6D365B), 4)
    put('chars', bytes(16))   # character of each bracket entry; the human is always entry 0
    put('wins', bytes(16))    # rounds won by each entry
    put('field', bytes(16))   # entries still in, in bracket order
    # fields of the player's record that make up the choice (the ones a rematch keeps, 0x8C03334C)
    put('keep', bytes(4))
    put('regs', b''.join(struct.pack('<I', 0x0C1B4120 + o) for o in (0x64, 0xD1, 0x10E, 0x162)), 4)
    put('quad', bytes(64), 4)
    put('rpoly', struct.pack('<I', 0x0C0EE2D0), 4)   # polygon routine `rect` calls (opaque, or translucent 0x0C0EE360)
    put('lines', lines())
    put('labels', rd(LABELS, 25) + LABEL)
    put('descs', rd(DESCS, 30) + DESC + rd(DESCS + 30, 6))
    put('raise', bytes(RAISE))
    put('prize', b'\xff')     # unlock won with the title (index into the game's table 0x0C13FCF8), 0xFF none
    put('unlock', b''.join(bytes(u) for u in UNLOCKS))
    put('s_keep', b'Save it on SAVE / LOAD.\0')
    put('stats', b''.join(bytes(r) for r in STATS))
    put('vs', b'vs \0')
    put('buf', bytes(24))
    put('s_next', b'Next match\0')
    put('s_win', b'YOU WIN!\0')
    put('s_lose', b'YOU LOSE\0')
    put('s_out', b'Knocked out of the tournament\0')
    put('s_champ', b'CHAMPION!\0')
    put('s_all', b'You won the tournament!\0')
    put('s_a', b'Press A\0')
    put('s_title', b'TOURNAMENT\0')
    put('s_you', b'YOU\0')
    for i, r in enumerate(ROUNDS):
        put('r%d' % i, r + b'\0')
    put('rounds', b''.join(struct.pack('<I', sym['r%d' % i]) for i in range(4)), 4)
    put('panel0', panel(140, 412, 500, 476), 4)     # court select caption
    put('panel1', panel(120, 136, 520, 346), 4)     # after-match message

    src = open(os.path.join(HERE, 'tournament.s')).read()
    for k, v in [('NAME_X', NAME_X), ('RIGHT_X', RIGHT_X), ('NAME_Y', NAME_Y), ('P3_COUNT', P3_COUNT),
                 ('BACK_T', '0x%08X' % BACK_T)] + [
            ('Z%d' % i, struct.unpack('<I', struct.pack('<f', z))[0]) for i, z in enumerate(Z)]:
        src = src.replace('{%s}' % k, str(v))
    for k in sorted(sym, key=len, reverse=True):
        src = src.replace('{%s}' % k, '0x%08X' % sym[k])
    code, lab = sh4asm.asm(src, ORG + len(data))
    sym.update(lab)
    return bytes(data) + code, sym


def apply(exe):
    exe = bytearray(exe)

    def put(addr, old, new, note):
        o = addr - BASE
        if exe[o:o + len(old)] != old:
            raise SystemExit('tournament: %s @%08X: original bytes mismatch (%s)' % (note, addr, exe[o:o + len(old)].hex()))
        exe[o:o + len(new)] = new

    def lit(addr, old, new, note):
        put(addr, struct.pack('<I', old), struct.pack('<I', new & 0x1FFFFFFF), note)

    blob, s = build(exe)
    if len(blob) > LIMIT:
        raise SystemExit('tournament: %d bytes, limit %d' % (len(blob), LIMIT))
    put(ORG, bytes(len(blob)), blob, 'code')

    # main menu: six entries on the wheel
    put(0x8C03CFEA, bytes.fromhex('04ea'), bytes.fromhex('05ea'), 'draw: entry before the first')
    put(0x8C03D1F6, bytes.fromhex('04e3'), bytes.fromhex('05e3'), 'draw: last entry')
    put(0x8C03D22A, bytes.fromhex('1e74'), bytes.fromhex('2474'), 'draw: "please register" text is entry 6 now')
    put(0x8C03D462, bytes.fromhex('8730'), bytes.fromhex('0688'), 'input: down past the last')
    put(0x8C03D48A, bytes.fromhex('8360'), bytes.fromhex('05e0'), 'input: up past the first')
    lit(0x8C03D0D4, 0x0C1457F0, s['labels'], 'label table')
    lit(0x8C03D30C, 0x0C145809, s['descs'], 'description table')
    lit(0x8C03D6F0, 0x0C011546, s['menu_leave'], 'menu: entry chosen')
    lit(0x8C03D434, 0x0C01147C, s['menu_enter'], 'menu: opened')

    # EXHIBITION phase table: mode select, player select, court select
    lit(0x8C142E8C, 0x0C02F946, s['phase0'], 'mode select')
    lit(0x8C142E94, 0x0C02FF08, s['phase2'], 'player select')
    lit(0x8C142E98, 0x0C030E68, s['phase3'], 'court select')
    lit(0x8C03B72C, 0x0C03B634, s['court_draw'], 'court select draw callback')
    # after-match menu
    lit(0x8C04CA98, 0x0C02F08C, s['after'], 'after-match menu')
    print('tournament: %d bytes at %08X' % (len(blob), ORG))
    return exe


if __name__ == '__main__':
    os.chdir(os.path.dirname(HERE))
    blob, s = build(open('work/disc/1ST_READ.BIN', 'rb').read())
    for k, v in sorted(s.items(), key=lambda kv: kv[1]):
        print('%08X %s' % (v, k))
    print(len(blob), 'bytes')
