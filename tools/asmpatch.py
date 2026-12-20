"""Code patches for 1ST_READ.BIN (addresses are 0x8C010000-based). Each patch checks the
original bytes before writing so a wrong base or double application fails loudly."""
import os, struct, sys

BASE = 0x8C010000
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import sh4asm

# (addr, original hex, new hex, note)
PATCHES = []


def _lit(addr, old, new, note):
    PATCHES.append((addr, struct.pack('<I', old).hex(), struct.pack('<I', new).hex(), note))


# ---------------------------------------------------------------------------------------------
# Battle link over the lobby TCP socket (docs/re/protocol.md section 5).
# The original game hangs up PPP and makes a direct modem-to-modem call for the match. That no
# longer works (and emulators only offer a PPP modem), so PPP and the lobby socket stay up and
# the modem driver calls of the battle code go to shims (tools/netlink_shim.s) that use the
# socket; server/capcomd.py relays the bytes between the two players.

SHIM_ORG = 0x8C01A5F8
SHIM_END = 0x8C01A9BA        # end of the dead modem states 8-10 code
TITLE_ORG = 0x8C01A880       # 64 bytes reserved for the menu-title centering shim (end of file)
_shim, SHIM = sh4asm.asm(open(os.path.join(HERE, 'netlink_shim.s')).read(), SHIM_ORG)
assert SHIM_ORG + len(_shim) <= TITLE_ORG, 'shim overflows into the title shim (0x8C01A880)'


def _c(name):          # shim address in the 0x0C mirror, like the game's own literal pools
    return SHIM[name] - 0x80000000


# 1. mode 9 sub0: don't tear down TCP/PPP; go straight to sub4 (VMU save) -> sub5 -> sub1.
#    bf 0x8C0188D8 ; mov.l @(..),r1   ->   bra 0x8C0188D8 ; nop
PATCHES.append((0x8C0188CC, '048b14d1', '04a00900', 'net: mode9 keep PPP up'))

# 2. mode 9 sub1: don't rebuild the modem config (it sets the line-idle flag 0x4000, which would
#    stop mode 7 from closing the socket/PPP after the match); don't open the raw modem, alias
#    the lobby socket instead.
_lit(0x8C018A1C, 0x0C01A366, _c('ret0'), 'net: skip modem config')
_lit(0x8C018A24, 0x0C01A390, _c('open'), 'net: socket as modem handle')

# 3. modem state 8 (AT init / dial / answer) -> state 11 (PING/PONG handshake) at once.
#    The pool words at 0x8C01A5F0 (0x0A60, 0x0A3C) are used by the state dispatcher: kept.
_st8, _ = sh4asm.asm('''
    mov.w @0x8C01A5F0,r0
    mov #11,r1
    mov.w r1,@(r0,r4)
    add #2,r0
    mov #0,r1
    rts
    mov.w r1,@(r0,r4)
''', 0x8C01A5D0)
PATCHES.append((0x8C01A5D0, '1090e62f436ed62f224fee033823', _st8.hex(), 'net: modem state 8 -> 11'))

# 4. the shims, in the dead body of modem states 8-10 (whole original region checked)
CAVE_ORIG = (
    '7a9041d3ec350b43ee04749001e203e3240e0270340e0170d40e0170d40e027033e36892340e0ce038d3ec32083f0b43'
    'f36137d360900b43ee045e90ee022822118f0c7fe6850820058b32d356940b43ec340820038952902fd307a0360e4e90'
    '2ed103a0160e4a902dd2260e4890ed030173350e0270d50e264ff66d0b00f66e3f904d03382301899ea00900e62f436e'
    'd62f02e6c62fb62f00eb3090a62f319c224f20daec3c20d5ee0d20d30b43d3640820178b03a0027dd463302c017cd060'
    '0a88f98b1ad5017d1c94b02c0b4aec341590e364d60e264ff66af66bf66cf66deeaef66e11d302e612d50b43d3640820'
    '358b24a0027d78057405480aca039007600a620a94070000d2f60e0cec210f0c88f60e0cec230f0c7ac0100ceebf100c'
    '1dc1100c88230f0c38c2100cfc230f0c3cc2100c40c2100cd463302c017cd0600a88f98b8290017d01e3b02cd60e7e90'
    '350e7d907d93b50e7c902ea0350e7a90ee0118211b8b12e0ec02282202893ed501a009003dd53ed36e940b43ec346c95'
    '6a94ec350b4aec3468956594ec350b4aec34619437d50b4aec3491bee3645e9064e2ed030173350e02705993b50eea70'
    '350e0270250e4b90b50e264ff66af66bf66cf66d0b00f66e4490e62f436ed62fc62fb62f224fed03ff73350e3f631143'
    '098d00ed3b9014e2f6e3250e0270d50eda7013a0360e21dc1fdb23bee36408200c8b29940b4bec34269503662994ec35'
    '0b4cec340820f08b1990d50e264ff66bf66cf66d0b00f66ee62f436ed62fc62fb62fa62f1690962f862f224fed033823'
    '1e89ed01ff71150eb2a009009007620a98092c014c0a480a9407ca03f403600a100e94084e0a000044c2100c4cc2100c'
    'd8230f0c3cc2100cec230f0cfc230f0c6f90f0ea39d814ebee0338231a8d00ed6890ed02ff72250e2f62114212896290'
    '83656194b50e0270d50eda70a60eec34264f2fd3f668f669f66af66bf66cf66d2b43f66e2bdc01e9bcbde36408206f8b'
    '4a9407e628d50b4cec340820088b4290ed030173350e0270d50eda7060a0960e3a94836509e60b4cec340820068b3290'
    'b50e0270d50eda7052a0a60e2c9404e61ad50b4cec340820068b2490fde3b50e0270d50e1ba0da701e9407e614d50b4c'
    'ec340820068b1690fce3b50e0270d50e0da0da7010940ae60ed50b4cec3408201a8b0890fbe3b50e0270d50e059027a0'
    '360e480a4c0a600a94083c0a54c2100cd8230f0cfc230f0c64c3100c78c3100c80c3100c60c2100c709404e63ed50b4c'
    'ec340820988b6a9002e23cd568943cd3260e0b43ec34aabde36463906193350e264ff668f669f66af66bf66cf66d0b00'
    'f66e'
)
assert len(CAVE_ORIG) // 2 == SHIM_END - SHIM_ORG
PATCHES.append((SHIM_ORG, CAVE_ORIG, _shim.hex(), 'net: battle-link shims'))

# 5. modem driver calls -> shims (literal pool words only; the driver's own code is untouched)
for _a in (0x8C01A544, 0x8C01B098):
    _lit(_a, 0x0C0EF584, _c('read'), 'net: mdm_read')
for _a in (0x8C01A54C, 0x8C01B05C):
    _lit(_a, 0x0C0EF5B2, _c('write'), 'net: mdm_write')
for _a in (0x8C018E3C, 0x8C01AA8C, 0x8C01ABB8):      # (0x8C01A700 is in the dead state 8)
    _lit(_a, 0x0C0EF6D2, _c('status'), 'net: mdm_status')
for _a in (0x8C01AEC4, 0x8C01B094):
    _lit(_a, 0x0C0EF470, _c('rxcount'), 'net: rx count')
_lit(0x8C01A434, 0x0C0EF76A, _c('ret0'), 'net: modem close 1')
_lit(0x8C01A438, 0x0C0EF78E, _c('ret0'), 'net: modem close 2')
# after the match: tear down the socket + PPP (skipped in mode 9 above) before mode 11/13/7 redial
# the lobby; without it the redial (0x8C0F0070) never returns and an empty box stays on screen.
_lit(0x8C015C58, 0x0C018EC8, _c('mode11'), 'net: teardown before post-battle redial')

# 6. New registration (game mode 6, 0x8C017AC0) dials Capcom's access point with "186" (send caller
#    ID) and the console ID as PPP user; that server recorded the caller and refused the login, and the
#    game takes PPP error 6 (0x0C14A3F0, copied to obj+2 -> obj[0x555D]) as success (-> mode 7 sub 12,
#    obj+16=1: dial the user's ISP and register on the lobby server). Any PPP link that comes up has
#    error 0 and ends in "Could not connect". Treat "PPP up" as that success: mov.w @(2,r2),r0 -> mov #6,r0.
PATCHES.append((0x8C017C52, '2185', '06e0', 'net: registration call counts as done'))

# 7. Server address from the registration form (tools/server_addr.s): the phone field may hold
#    "host" or "host:port"; tcp_connect then resolves that instead of
#    direct7.capcom.co.jp (and uses the port instead of 8888). Data lives at the end of the
#    battle-link shim; the code fills the rest of the dead modem-state code after the title shim.
RESOLVE_ORG = 0x8C01A8C0
assert SHIM['rs_hostent'] == SHIM['rs_host'] - 32 and SHIM['rs_addr'] == SHIM['rs_host'] - 4
_rsrc = open(os.path.join(HERE, 'server_addr.s')).read().replace('{rs_host}', '0x%08X' % SHIM['rs_host'])
_resolve, _ = sh4asm.asm(_rsrc, RESOLVE_ORG)
assert RESOLVE_ORG + len(_resolve) <= SHIM_END, 'server-address shim too long (%d bytes)' % len(_resolve)
PATCHES.append((RESOLVE_ORG, CAVE_ORIG[(RESOLVE_ORG - SHIM_ORG) * 2:(RESOLVE_ORG - SHIM_ORG + len(_resolve)) * 2],
                _resolve.hex(), 'net: server address from the registration form'))
_lit(0x8C01A2C4, 0x0C0F0920, RESOLVE_ORG - 0x80000000, 'net: lobby gethostbyname -> server-address shim')


# ---------------------------------------------------------------------------------------------
# Menu titles centred on their own width. The title routine 0x8C03DDEC draws a dotted bubble and
# the title sprite at the same x, which each caller sets to 320 - (Japanese width)/2. English
# titles are wider (tools/spritepatch.py widens their sprites), so the title draw (struct y ==
# 40.0; the bubble is at 24, the button bar at 420) gets x = 320 - width/2. Hooked through the
# routine's own pool word for the sprite call (used only by its draws).
_title, _ = sh4asm.asm('''
    mov.l @KP,r1
    .word 0xF219          ; fmov @r1+,fr2      40.0
    mov #8,r0
    .word 0xF346          ; fmov @(r0,r4),fr3  y
    .word 0xF324          ; fcmp/eq fr2,fr3
    bf go
    .word 0xF219          ; fmov @r1+,fr2      256.0
    mov #16,r0
    .word 0xF346          ; fmov @(r0,r4),fr3  du (0..1 of 512)
    .word 0xF322          ; fmul fr2,fr3       half width in pixels
    .word 0xF218          ; fmov @r1,fr2       320.0
    .word 0xF231          ; fsub fr3,fr2
    mov #4,r0
    .word 0xF427          ; fmov fr2,@(r0,r4)  x
go: mov.l @REAL,r0
    jmp @r0
    nop
    .align 4
KP:   .long K
K:    .long 0x42200000
      .long 0x43800000
      .long 0x43A00000
REAL: .long 0x8C0EB420
''', TITLE_ORG)
assert len(_title) <= 0x40
PATCHES.append((TITLE_ORG, CAVE_ORIG[(TITLE_ORG - SHIM_ORG) * 2:(TITLE_ORG - SHIM_ORG + len(_title)) * 2],
                _title.hex(), 'ui: centre menu titles'))
_lit(0x8C03DED8, 0x0C0EB420, TITLE_ORG - 0x80000000, 'ui: title draw -> centring shim')

# Game Options Sets/Games values: the number was drawn at x=384 with the unit (セット/ゲーム) at
# 404..472. The unit is blanked in English, so move the number (20 px) to the middle of 384..472,
# between the selection arrows. One float, shared by the Sets and Games loops (8C03DECC).
_lit(0x8C03E3B8, 0x43C00000, 0x43D10000, 'ui: centre Sets/Games value (384 -> 418)')

# Soft keyboard start page. The keyboard state is *(0x0C23A2E0); byte +75 = page in bits 0-1
# (0 Hiragana, 1 Katakana, 2 ABC, 3 abc; layouts 0x8C14035C) + bit 2 full-width. The two setup
# routines (0x8C02B1BA, 0x8C02B3C6) switch on the field type (+8 & ~0x80): types 0 and 3 (handle,
# chat, comments) started on 4 = full-width Hiragana. Store r6 (= 2, set in the bt/s delay slot
# before the switch) instead of r5 (= 4): those fields open on half-width ABC.
PATCHES.append((0x8C02B232, '5403', '6403', 'ui: soft keyboard starts on ABC (routine 1)'))
PATCHES.append((0x8C02B400, '5403', '6403', 'ui: soft keyboard starts on ABC (routine 2)'))

# Half-width text everywhere (user ruling, docs/decisions.md). Two routines turned ASCII (Capcom IDs,
# countdowns) into full-width Shift-JIS before drawing: 0x8C02AC58 (11 callers, pointer table
# 0x8C13FED4) and 0x8C032C60 (player-select countdown, table M0955). Both are now a plain string
# copy; the fixed x of each draw moves so the narrower text keeps its place (tools/msgpos.py FLOATS).
_copy, _ = sh4asm.asm('''
    cp: mov.b @r4+,r0
        tst r0,r0
        mov.b r0,@r5
        bf/s cp
        add #1,r5
        rts
        nop
''', 0x8C02AC58)
PATCHES.append((0x8C02AC58, 'e62fd62fc62fb62f224ffc7f14d3', _copy.hex(), 'ui: IDs/timers stay half-width'))
PATCHES.append((0x8C032C60, '269719d01ba0090040667336028b', _copy.hex(), 'ui: countdown stays half-width'))
# The countdown prints its own unit ("Left" is M0954); the longer format runs into the unused M0955.
PATCHES.append((0x8C10FFD4, b'%2d.%02d'.hex() + '0000000081a681a6', b'%2d.%02d sec\0\0\0\0'.hex(),
                'ui: countdown unit'))
# Chat log: x advance after the sender's ID, in full-width cells (6 digits: 6.0 -> 3 + half a cell gap).
_lit(0x8C013918, 0x40C00000, 0x40600000, 'ui: chat ID advance')

# Soft keyboard: bit 2 of the page byte (+75) = full-width. It survived a switch from kana to ABC, and
# the F key set it for ABC too. Now the page decides: kana = full-width, ABC/abc = half-width.
# set_page (0x8C02BD00) sets the bit itself, the toggle (0x8C02BD26) does nothing (its tail holds the
# rest of set_page), and the ABC/abc keys (0x8C02C2E8) clear the bit instead of keeping it.
_page, _ = sh4asm.asm('''
        mov.l @0x8C02BDE0,r5
        mov.l @r5,r3
        mov #75,r0
        mov.b @(r0,r3),r1
        mov #8,r2
        and r2,r1
        or r4,r1
        mov #2,r2
        cmp/ge r2,r4
        bf kana
        rts
        mov.b r1,@(r0,r3)
        .word 0xD331            ; 0x8C02BD18 is_full, unchanged
        .word 0xE14B
        .word 0x6032
        .word 0x001C
        .word 0x600C
        .word 0x000B
        .word 0xC904
        rts                     ; 0x8C02BD26 toggle: no-op
        nop
kana:   mov #4,r2
        or r2,r1
        rts
        mov.b r1,@(r0,r3)
''', 0x8C02BD00)
PATCHES.append((0x8C02BD00, '37d54be00ce252633c012921140352633c014b210b00140331d34be132601c000c600b0004c9'
                '2ed24be004e122633c021a22', _page.hex(), 'ui: keyboard width follows the page'))
PATCHES.append((0x8C02C2E8, '04e3', '00e3', 'ui: ABC keys clear full-width'))

# VMU file headers (built at 0x8C01430A): the 16-byte VMU description (half-width kana) is copied
# verbatim, so the English is space-padded to exactly 16 bytes. The 32-byte file-manager
# descriptions are text/main.json M1411/M1412.
def _vmudesc(addr, old, new):
    assert len(old) == len(new) == 16
    PATCHES.append((addr, old.hex(), new.hex(), 'vmu: description'))


_vmudesc(0x8C13FC20, 'ﾈｯﾄ de ﾃﾆｽ ｾｰﾌﾞ '.encode('cp932'), b'NetdeTennis Save')    # save data
_vmudesc(0x8C13FC63, 'CAP-NET_NETﾌｧｲﾙ '.encode('cp932'), b'CAP-NET_NET File')    # NET File


# Debug probe (only with env NDT_NETDEBUG=1): wraps one call so its arguments and result can be
# read from RAM at PROBE_BUF (32 bytes after the battle-link shim data) with a Lua dump. The probe
# code sits in the raw-modem open routine 0x8C01A390, dead since patch 2 (its literal pool at
# 0x8C01A400 is shared with the next routine and stays).
PROBE_ORG = 0x8C01A390
PROBE_BUF = SHIM['shim_end']
_RAWOPEN = ('2FE6 6E43 9736 9536 4F22 9435 6673 D323 35EC 430B 34EC D222 420B E401 912D 31EC 2102 902A '
            '00EE 88FF 8B06 9027 E200 0E26 E001 4F26 000B 6EF6 9020 E301 0E36 E000 4F26 000B 6EF6')
_RAWOPEN = b''.join(struct.pack('<H', int(w, 16)) for w in _RAWOPEN.split()).hex()   # 70 bytes
if os.environ.get('NDT_NETDEBUG'):
    assert PROBE_BUF % 4 == 0 and PROBE_BUF + 32 <= TITLE_ORG
    _lit_addr, _real = int(os.environ.get('NDT_PROBE_LIT', '8C0F049C'), 16), int(os.environ.get('NDT_PROBE_FN', '0C16CA64'), 16)
    _probe, _ = sh4asm.asm(('''
        sts.l pr,@-r15
        mov.l r4,@-r15
        mov.l @REAL,r0
        jsr @r0
        nop
        mov.l @r15+,r4
        mov.l @BUF,r1
        mov.l r0,@r1
        mov #6,r2
        add #8,r1
    cp: mov.l @r4+,r3
        mov.l r3,@r1
        add #4,r1
        dt r2
        bf cp
        lds.l @r15+,pr
        rts
        nop
        .align 4
    BUF:  .long %d
    REAL: .long %d
    ''' if os.environ.get('NDT_PROBE_STRUCT') else '''
        sts.l pr,@-r15
        mov.l @BUF,r1
        mov.l @(4,r1),r0
        add #1,r0
        mov.l r0,@(4,r1)
        mov.l r4,@(8,r1)
        mov.l r5,@(12,r1)
        mov.l r6,@(16,r1)
        mov.l r7,@(20,r1)
        mov.l @REAL,r0
        jsr @r0
        nop
        mov.l @BUF,r1
        mov.l r0,@r1
        lds.l @r15+,pr
        rts
        nop
        .align 4
    BUF:  .long %d
    REAL: .long %d
    ''') % (PROBE_BUF, _real), PROBE_ORG)
    assert len(_probe) <= len(_RAWOPEN) // 2
    PATCHES.append((PROBE_ORG, _RAWOPEN[:len(_probe) * 2], _probe.hex(), 'debug probe'))
    PATCHES.append((PROBE_BUF, CAVE_ORIG[(PROBE_BUF - SHIM_ORG) * 2:(PROBE_BUF + 32 - SHIM_ORG) * 2], '00' * 32, 'debug buf'))
    _lit(_lit_addr, _real, PROBE_ORG - 0x80000000, 'debug probe hook')


def apply(exe):
    exe = bytearray(exe)
    for addr, orig, new, note in PATCHES:
        o = addr - BASE
        ob = bytes.fromhex(orig.replace(' ', ''))
        nb = bytes.fromhex(new.replace(' ', ''))
        if exe[o:o + len(ob)] != ob:
            raise SystemExit('patch %s @%08X: original bytes mismatch (%s)' % (note, addr, exe[o:o + len(ob)].hex()))
        exe[o:o + len(nb)] = nb
    return exe


if __name__ == '__main__':
    # python tools/asmpatch.py [out.bin]: apply to work/disc/1ST_READ.BIN for inspection
    os.chdir(os.path.dirname(HERE))
    exe = apply(open('work/disc/1ST_READ.BIN', 'rb').read())
    out = sys.argv[1] if len(sys.argv) > 1 else 'work/net/1ST_READ.patched.bin'
    open(out, 'wb').write(exe)
    for k, v in sorted(SHIM.items(), key=lambda kv: kv[1]):
        print('%08X %s' % (v, k))
    print('%d patches, shim %d bytes, written %s' % (len(PATCHES), len(_shim), out))
