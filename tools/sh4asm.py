"""Tiny two-pass SH-4 assembler for hand-written patch shims (only the instructions we need).

    from sh4asm import asm
    code = asm(src, org=0x8C01A5F8)          # -> bytes; labels are global within src

Syntax: one instruction per line, ';' comments, 'label:' lines, '.align 4', '.long X',
'.word X' (X = number or label). Registers r0-r15, pr. PC-relative loads: 'mov.l @label,rN' /
'mov.w @label,rN' (label must point at a .long / .word); branches take labels or absolute addresses.
Verify the output with: python tools/sh4.py dis ADDR N --bin <patched file>.
"""
import re, struct

R = {('r%d' % i): i for i in range(16)}


def _num(s, labels):
    s = s.strip()
    if s in labels:
        return labels[s]
    return int(s, 0)


def _reg(s):
    s = s.strip().lower()
    if s not in R:
        raise ValueError('bad register %r' % s)
    return R[s]


def _imm8(v):
    if not -128 <= v <= 255:
        raise ValueError('imm8 out of range: %d' % v)
    return v & 0xFF


# simple two-register forms: mnemonic -> (base, swap) where encoding = base | n<<8 | m<<4
TWO = {
    'mov': 0x6003, 'add': 0x300C, 'sub': 0x3008, 'and': 0x2009, 'or': 0x200B, 'xor': 0x200A,
    'tst': 0x2008, 'cmp/eq': 0x3000, 'cmp/hs': 0x3002, 'cmp/ge': 0x3003, 'cmp/hi': 0x3006,
    'cmp/gt': 0x3007, 'extu.b': 0x600C, 'extu.w': 0x600D, 'exts.b': 0x600E, 'shld': 0x400D,
    'shad': 0x400C,
}
ONE = {  # mnemonic Rn -> base | n<<8
    'shll': 0x4000, 'shlr': 0x4001, 'shll2': 0x4008, 'shlr2': 0x4009, 'shll8': 0x4018, 'shlr8': 0x4019,
    'cmp/pl': 0x4015, 'cmp/pz': 0x4011, 'dt': 0x4010, 'jsr': 0x400B, 'jmp': 0x402B,
}
BR8 = {'bt': 0x8900, 'bf': 0x8B00, 'bt/s': 0x8D00, 'bf/s': 0x8F00}
BR12 = {'bra': 0xA000, 'bsr': 0xB000}


def _parse(src):
    lines = []
    for raw in src.splitlines():
        line = raw.split(';', 1)[0].strip()
        if not line:
            continue
        while ':' in line.split()[0] and not line.startswith('.'):
            lab, line = line.split(':', 1)
            lines.append(('label', lab.strip()))
            line = line.strip()
            if not line:
                break
        if line:
            lines.append(('ins', line))
    return lines


def _size(line, pc):
    if line.startswith('.align'):
        n = int(line.split()[1])
        return (-pc) % n
    if line.startswith('.long'):
        return 4
    return 2


def asm(src, org):
    items = _parse(src)
    labels = {}
    pc = org
    for kind, x in items:
        if kind == 'label':
            labels[x] = pc
        else:
            pc += _size(x, pc)
    out = bytearray()
    pc = org
    for kind, x in items:
        if kind == 'label':
            continue
        try:
            b = _enc(x, pc, labels)
        except Exception as e:
            raise ValueError('%08X: %s: %s' % (pc, x, e))
        out += b
        pc += len(b)
    return bytes(out), labels


def _enc(line, pc, L):
    if line.startswith('.align'):
        n = int(line.split()[1])
        return b'\x09\x00' * (((-pc) % n) // 2)
    if line.startswith('.long'):
        return struct.pack('<I', _num(line.split(None, 1)[1], L) & 0xFFFFFFFF)
    if line.startswith('.word'):
        return struct.pack('<H', _num(line.split(None, 1)[1], L) & 0xFFFF)
    p = line.split(None, 1)
    mn = p[0].lower()
    ops = [o.strip() for o in re.split(r',(?![^(]*\))', p[1])] if len(p) > 1 else []
    w = None
    if mn == 'nop':
        w = 0x0009
    elif mn == 'rts':
        w = 0x000B
    elif mn == 'sts.l' and ops[0].lower() == 'pr':
        w = 0x4022 | _reg(ops[1][2:]) << 8          # sts.l pr,@-rN
    elif mn == 'lds.l' and ops[1].lower() == 'pr':
        w = 0x4026 | _reg(ops[0][1:-1]) << 8        # lds.l @rN+,pr
    elif mn in BR8:
        t = _num(ops[0], L)
        d = (t - (pc + 4)) // 2
        if t & 1 or not -128 <= d <= 127:
            raise ValueError('branch out of range')
        w = BR8[mn] | (d & 0xFF)
    elif mn in BR12:
        t = _num(ops[0], L)
        d = (t - (pc + 4)) // 2
        if t & 1 or not -2048 <= d <= 2047:
            raise ValueError('branch out of range')
        w = BR12[mn] | (d & 0xFFF)
    elif mn in ONE:
        o = ops[0]
        w = ONE[mn] | _reg(o.lstrip('@')) << 8
    elif mn == 'cmp/eq' and ops[0].startswith('#'):
        if _reg(ops[1]) != 0:
            raise ValueError('cmp/eq #imm needs r0')
        w = 0x8800 | _imm8(_num(ops[0][1:], L))
    elif mn in ('mov', 'add') and ops[0].startswith('#'):
        w = (0xE000 if mn == 'mov' else 0x7000) | _reg(ops[1]) << 8 | _imm8(_num(ops[0][1:], L))
    elif mn in ('and', 'or', 'tst') and ops[0].startswith('#'):
        if _reg(ops[1]) != 0:
            raise ValueError('needs r0')
        w = {'and': 0xC900, 'or': 0xCB00, 'tst': 0xC800}[mn] | _imm8(_num(ops[0][1:], L))
    elif mn in ('mov.l', 'mov.w', 'mov.b'):
        sz = mn[-1]
        szc = {'b': 0, 'w': 1, 'l': 2}[sz]
        a, b = ops
        m_pc = re.match(r'@(\w+)$', a)
        if m_pc and a[1:].lower() not in R:
            # pc-relative load
            t = _num(m_pc.group(1), L)
            n = _reg(b)
            if sz == 'l':
                d = (t - ((pc & ~3) + 4))
                if t & 3 or d < 0 or d > 1020:
                    raise ValueError('mov.l literal out of range/unaligned')
                w = 0xD000 | n << 8 | d // 4
            elif sz == 'w':
                d = t - (pc + 4)
                if t & 1 or d < 0 or d > 510:
                    raise ValueError('mov.w literal out of range')
                w = 0x9000 | n << 8 | d // 2
            else:
                raise ValueError('no mov.b @pc')
        elif re.match(r'@\(r0,\s*r\d+\)$', a.lower()):          # mov.x @(r0,Rm),Rn
            m = _reg(re.findall(r'r\d+', a.lower())[1])
            w = 0x000C | szc | _reg(b) << 8 | m << 4
        elif re.match(r'@\(r0,\s*r\d+\)$', b.lower()):          # mov.x Rm,@(r0,Rn)
            n = _reg(re.findall(r'r\d+', b.lower())[1])
            w = 0x0004 | szc | n << 8 | _reg(a) << 4
        elif re.match(r'@\(\s*[-\w]+\s*,\s*r\d+\)$', a.lower()):   # mov.x @(disp,Rm),Rn
            disp, m = re.match(r'@\(\s*([-\w]+)\s*,\s*(r\d+)\)', a.lower()).groups()
            disp = _num(disp, L)
            m = _reg(m)
            n = _reg(b)
            if sz == 'l':
                if disp % 4 or not 0 <= disp <= 60:
                    raise ValueError('disp')
                w = 0x5000 | n << 8 | m << 4 | disp // 4
            else:
                if n != 0:
                    raise ValueError('mov.b/w @(disp,Rm) needs r0 dest')
                sc = 1 if sz == 'b' else 2
                if disp % sc or not 0 <= disp // sc <= 15:
                    raise ValueError('disp')
                w = (0x8400 if sz == 'b' else 0x8500) | m << 4 | disp // sc
        elif re.match(r'@\(\s*[-\w]+\s*,\s*r\d+\)$', b.lower()):   # mov.x Rm,@(disp,Rn)
            disp, n = re.match(r'@\(\s*([-\w]+)\s*,\s*(r\d+)\)', b.lower()).groups()
            disp = _num(disp, L)
            n = _reg(n)
            m = _reg(a)
            if sz == 'l':
                if disp % 4 or not 0 <= disp <= 60:
                    raise ValueError('disp')
                w = 0x1000 | n << 8 | m << 4 | disp // 4
            else:
                if m != 0:
                    raise ValueError('mov.b/w Rm,@(disp,Rn) needs r0 source')
                sc = 1 if sz == 'b' else 2
                if disp % sc or not 0 <= disp // sc <= 15:
                    raise ValueError('disp')
                w = (0x8000 if sz == 'b' else 0x8100) | n << 4 | disp // sc
        elif a.startswith('@') and a.endswith('+'):             # mov.x @Rm+,Rn
            w = 0x6004 | szc | _reg(b) << 8 | _reg(a[1:-1]) << 4
        elif b.startswith('@-'):                                # mov.x Rm,@-Rn
            w = 0x2004 | szc | _reg(b[2:]) << 8 | _reg(a) << 4
        elif a.startswith('@'):                                 # mov.x @Rm,Rn
            w = 0x6000 | szc | _reg(b) << 8 | _reg(a[1:]) << 4
        elif b.startswith('@'):                                 # mov.x Rm,@Rn
            w = 0x2000 | szc | _reg(b[1:]) << 8 | _reg(a) << 4
        else:
            raise ValueError('bad mov form')
    elif mn in TWO:
        w = TWO[mn] | _reg(ops[1]) << 8 | _reg(ops[0]) << 4
    if w is None:
        raise ValueError('unsupported instruction')
    return struct.pack('<H', w)


if __name__ == '__main__':
    import sys
    src = open(sys.argv[1]).read()
    org = int(sys.argv[2], 16)
    code, labels = asm(src, org)
    print(code.hex())
    for k, v in sorted(labels.items(), key=lambda kv: kv[1]):
        print('%08X %s' % (v, k))
