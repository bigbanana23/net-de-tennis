"""SH-4 disassembly + xref helper for 1ST_READ.BIN (loaded at 0x8C010000).

  python tools/sh4.py dis ADDR [N]            disassemble N instrs from ADDR (annotates literal loads)
  python tools/sh4.py refs VALUE              find literal-pool words == VALUE and the instrs loading them
  python tools/sh4.py func ADDR               disassemble from ADDR until rts (+delay slot) x2
  python tools/sh4.py calls ADDR              find mov.l literal loads of ADDR followed by jsr (callers)
  --bin FILE --base 0x8C010000
"""
import struct, sys, argparse
import capstone

BASE = 0x8C010000
DEF_BIN = 'work/disc/1ST_READ.BIN'


class Bin:
    def __init__(self, path=DEF_BIN, base=BASE):
        self.data = open(path, 'rb').read()
        self.base = base
        self.md = capstone.Cs(capstone.CS_ARCH_SH, capstone.CS_MODE_LITTLE_ENDIAN | capstone.CS_MODE_SH4A | capstone.CS_MODE_SHFPU)
        self.md.detail = False

    def u16(self, a):
        return struct.unpack_from('<H', self.data, a - self.base)[0]

    def u32(self, a):
        return struct.unpack_from('<I', self.data, a - self.base)[0]

    def ins(self, a):
        """Decode one instruction at a; return (mnemonic, op_str, annotation)."""
        code = self.data[a - self.base:a - self.base + 2]
        try:
            i = next(self.md.disasm(code, a))
            mn, op = i.mnemonic, i.op_str
        except StopIteration:
            mn, op = '.word', '0x%04x' % self.u16(a)
        w = self.u16(a)
        ann = ''
        if (w & 0xF000) == 0xD000:  # mov.l @(disp,pc),Rn
            ea = (a & ~3) + 4 + (w & 0xFF) * 4
            if self.base <= ea < self.base + len(self.data):
                ann = '=0x%08X' % self.u32(ea)
        elif (w & 0xF000) == 0x9000:  # mov.w @(disp,pc),Rn
            ea = a + 4 + (w & 0xFF) * 2
            v = self.u16(ea)
            ann = '=0x%04X (%d)' % (v, v - 65536 if v & 0x8000 else v)
        elif (w & 0xFF00) == 0xC700:  # mova
            ea = (a & ~3) + 4 + (w & 0xFF) * 4
            ann = '=&0x%08X' % ea
        elif (w & 0xF000) in (0xA000, 0xB000):
            d = w & 0xFFF
            if d & 0x800:
                d -= 0x1000
            ann = '->0x%08X' % (a + 4 + d * 2)
        elif (w & 0xFF00) in (0x8900, 0x8B00, 0x8D00, 0x8F00):
            d = w & 0xFF
            if d & 0x80:
                d -= 0x100
            ann = '->0x%08X' % (a + 4 + d * 2)
        return mn, op, ann

    def dis(self, a, n):
        out = []
        for k in range(n):
            mn, op, ann = self.ins(a)
            out.append('%08X  %04X  %-8s %-24s %s' % (a, self.u16(a), mn, op, ann))
            a += 2
        return out

    def func(self, a, maxn=2000):
        out = []
        rts = 0
        for k in range(maxn):
            mn, op, ann = self.ins(a)
            out.append('%08X  %04X  %-8s %-24s %s' % (a, self.u16(a), mn, op, ann))
            a += 2
            if rts:
                break
            if mn == 'rts':
                rts = 1
        return out

    def refs(self, value):
        """Literal words equal to value (4-aligned) and the mov.l instructions that load them."""
        hits = []
        d = self.data
        pat = struct.pack('<I', value)
        i = d.find(pat)
        lits = []
        while i >= 0:
            if i % 4 == 0:
                lits.append(self.base + i)
            i = d.find(pat, i + 1)
        for lit in lits:
            # scan back up to 1020 bytes for mov.l @(disp,pc) hitting lit
            for a in range(max(self.base, lit - 1024), lit, 2):
                w = self.u16(a)
                if (w & 0xF000) == 0xD000 and (a & ~3) + 4 + (w & 0xFF) * 4 == lit:
                    hits.append((lit, a))
            if not any(h[0] == lit for h in hits):
                hits.append((lit, None))
        return hits

    def func_start(self, a):
        """Heuristic: walk back to the instruction after previous rts+delay slot."""
        b = a
        while b > self.base + 4:
            if self.u16(b - 4) == 0x000B:
                return b
            b -= 2
        return b


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd')
    ap.add_argument('args', nargs='*')
    ap.add_argument('--bin', default=DEF_BIN)
    ap.add_argument('--base', type=lambda x: int(x, 0), default=BASE)
    a = ap.parse_args()
    b = Bin(a.bin, a.base)
    if a.cmd == 'dis':
        print('\n'.join(b.dis(int(a.args[0], 16), int(a.args[1]) if len(a.args) > 1 else 40)))
    elif a.cmd == 'func':
        print('\n'.join(b.func(int(a.args[0], 16))))
    elif a.cmd == 'refs':
        for v in a.args:
            for lit, ins in b.refs(int(v, 16)):
                if ins:
                    print('lit %08X  loaded at %08X  (func ~%08X)' % (lit, ins, b.func_start(ins)))
                else:
                    print('lit %08X  (no pc-rel load found)' % lit)
    elif a.cmd == 'calls':
        for lit, ins in b.refs(int(a.args[0], 16)):
            if ins:
                print('%08X (func ~%08X)' % (ins, b.func_start(ins)))


if __name__ == '__main__':
    main()
