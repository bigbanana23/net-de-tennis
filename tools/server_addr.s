; Player-chosen lobby server (tools/asmpatch.py "server address"). Replaces the gethostbyname call
; for direct7.capcom.co.jp in tcp_connect (0x8C01A13E, call at 0x8C01A1CC). Assembled at 0x8C01A8C0
; (dead modem-state code). {rs_host} is filled by asmpatch.py: the 64-byte host buffer at the end of
; tools/netlink_shim.s, preceded by the 4-byte address (host-4) and a fake hostent (host-32).
;
; The registration form's phone field (save+0, up to 62 chars) is used if it holds "host" or
; "host:port": letters, digits, '.', '-', at least one dot, at most 60 chars. Otherwise the e-mail
; field (save+0x80) is tried the same way. A phone number (no dot) or an e-mail address ('@')
; never matches, so the game then connects to direct7.capcom.co.jp as before. A dotted IPv4 is
; returned through the fake hostent without a DNS query; any other name goes to gethostbyname.
; The port (8888, already in the caller's sockaddr) is replaced when ":port" is given.

resolve:                    ; r4 = default host -> hostent* (0 = not found), like gethostbyname
    sts.l pr,@-r15
    mov.l r8,@-r15
    mov.l r4,@-r15          ; caller's sockaddr is now at r15+12
    mov.l @SAVE,r5
    bsr parse
    nop
    tst r0,r0
    bf found
    mov.l @SAVE,r5
    mov.w @K80,r1
    bsr parse
    add r1,r5
    tst r0,r0
    bt dflt
found:                      ; r0 = host, r3 = port (0: keep), r6 = dots, r7 = has letters
    mov r0,r4
    tst r3,r3
    bt noport
    mov r15,r1
    add #14,r1              ; sin_port, network byte order
    mov r3,r0
    shlr8 r0
    mov.b r0,@r1
    mov r3,r0
    mov.b r0,@(1,r1)
noport:
    mov r6,r0
    cmp/eq #3,r0
    bf byname
    tst r7,r7
    bf byname
    mov r4,r0
    bra out
    add #-32,r0             ; fake hostent
dflt:
    mov.l @r15,r4
byname:
    mov.l @GHBN,r1
    jsr @r1
    nop
out:
    add #4,r15
    mov.l @r15+,r8
    lds.l @r15+,pr
    rts
    nop

parse:                      ; r5 = field -> r0 = host copy or 0; r3 port, r6 dots, r7 letters
    mov.l @HOST,r4
    mov r4,r1
    add #-4,r1              ; IPv4 bytes
    mov #0,r2               ; current number
    mov #0,r6
    mov #0,r7
    mov #62,r8
pl: mov.b @r5+,r0
    dt r8
    bt fail                 ; too long
    mov.b r0,@r4
    add #1,r4
    tst r0,r0
    bt psep
    cmp/eq #46,r0           ; '.'
    bt psep
    cmp/eq #58,r0           ; ':'
    bt psep
    cmp/eq #45,r0           ; '-'
    bt palpha
    add #-48,r0
    mov #10,r3
    cmp/hs r3,r0
    bt pnotdig
    mov r2,r3               ; number = number * 10 + digit
    shll2 r2
    add r3,r2
    shll r2
    bra pl
    add r0,r2
pnotdig:
    add #48,r0
    or #32,r0
    add #-97,r0
    mov #26,r3
    cmp/hs r3,r0
    bt fail                 ; not a letter
palpha:
    bra pl
    mov #1,r7
psep:                       ; end of a number: store it as an IPv4 byte (first four only)
    mov #4,r3
    cmp/hs r3,r6
    bt ps2
    mov.b r2,@r1
    add #1,r1
ps2:
    mov #0,r2
    cmp/eq #46,r0
    bf pterm
    bra pl
    add #1,r6
pterm:                      ; r0 = 0 (end) or ':'
    add #-1,r4
    mov #0,r3               ; port
    mov.b r3,@r4            ; terminate the host name
    tst r0,r0
    bt pchk
pp: mov.b @r5+,r0
    tst r0,r0
    bt pchk
    add #-48,r0
    mov #10,r2
    cmp/hs r2,r0
    bt fail
    mov r3,r2
    shll2 r3
    add r2,r3
    shll r3
    bra pp
    add r0,r3
pchk:
    tst r6,r6
    bt fail                 ; no dot
    mov.l @HOST,r0
    mov.b @r0,r2
    tst r2,r2
    bf pok                  ; non-empty name
fail:
    mov #0,r0
pok:
    rts
    nop

    .align 4
SAVE:    .long 0x0C2372DC
GHBN:    .long 0x0C0F0920
HOST:    .long {rs_host}
K80:     .word 0x0080
