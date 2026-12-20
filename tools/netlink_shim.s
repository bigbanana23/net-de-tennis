; Battle-link-over-TCP shims for Net de Tennis (see docs/re/protocol.md section 5).
; Assembled by tools/asmpatch.py with tools/sh4asm.py at org 0x8C01A5F8 (dead body of modem
; states 8-10; the pool words at 0x8C01A5F0-5F5 used by the state dispatcher are kept).
;
; obj = *(0x0C2398DC). Fields used: +0x570 lobby socket, +0x574 "modem handle", +0xA38 modem open,
; +0x590 rx buffer (256, was the raw-modem buffer), +0x690 rx_len, +0x694 rx_pos, +0x698 tx_len,
; +0x69C dead flag, +0x6A0 tx buffer (20 bytes used).

ret0:                       ; stub for 0x8C01A366 (modem config) and modem close calls
    rts
    mov #0,r0

open:                       ; replaces 0x8C01A390 raw modem open; r4 = obj
    mov.w @K570,r0
    mov.l @(r0,r4),r1
    add #4,r0
    mov.l r1,@(r0,r4)       ; handle = lobby socket
    mov.w @KA38,r0
    mov #1,r1
    mov.l r1,@(r0,r4)       ; modem open
    mov.w @K690,r0
    mov #0,r1
    mov.l r1,@(r0,r4)       ; rx_len
    add #4,r0
    mov.l r1,@(r0,r4)       ; rx_pos
    add #4,r0
    mov.l r1,@(r0,r4)       ; tx_len
    add #4,r0
    mov.l r1,@(r0,r4)       ; dead
    rts
    mov #0,r0

status:                     ; mdm_status(h, st): st[10] = carrier (1 while socket alive)
    mov.l @POBJ,r1
    mov.l @r1,r1
    mov.w @K69C,r0
    mov.l @(r0,r1),r2
    tst r2,r2
    mov #1,r0
    bt st_ok
    mov #0,r0
st_ok:
    mov.b r0,@(10,r5)
    rts
    mov #0,r0

fill:                       ; if rx buffer empty: select(0 timeout) + recv into it
    mov.l r14,@-r15
    sts.l pr,@-r15
    mov.l @POBJ,r14
    mov.l @r14,r14
    mov.w @K69C,r0
    mov.l @(r0,r14),r1
    tst r1,r1
    bf fill_ret
    mov.w @K690,r0
    mov.l @(r0,r14),r1      ; rx_len
    add #4,r0
    mov.l @(r0,r14),r2      ; rx_pos
    cmp/gt r2,r1
    bt fill_ret             ; still data buffered
    mov.l @PFDSET,r4
    mov #0,r1
    mov.l r1,@r4
    mov.l r1,@(4,r4)
    mov.l r1,@(8,r4)
    mov.l r1,@(12,r4)
    mov.l r1,@(16,r4)
    mov.l r1,@(20,r4)
    mov.l r1,@(24,r4)
    mov.l r1,@(28,r4)
    mov.w @K570,r0
    mov.l @(r0,r14),r3      ; fd
    mov r3,r2
    shlr2 r2
    shlr2 r2
    shlr r2
    shll2 r2
    add r2,r4
    mov r3,r0
    and #31,r0
    mov #1,r2
    shld r0,r2
    mov.l @r4,r1
    or r2,r1
    mov.l r1,@r4            ; FD_SET(fd)
    mov.l @PTV,r1
    mov #0,r2
    mov.l r2,@r1
    mov.l r2,@(4,r1)        ; timeval {0,0}
    mov.l r1,@-r15          ; 5th argument
    mov.l @PFDSET,r5
    mov r3,r4
    add #1,r4
    mov #0,r6
    mov #0,r7
    mov.l @PSELECT,r1
    jsr @r1
    nop
    add #4,r15
    cmp/pl r0
    bf fill_ret
    mov.w @K570,r0
    mov.l @(r0,r14),r4
    mov.w @K590,r5
    add r14,r5
    mov.w @K100,r6
    mov #0,r7
    mov.l @PRECV,r1
    jsr @r1
    nop
    cmp/pl r0
    bt fill_got
    mov.w @K69C,r0          ; recv <= 0: connection gone
    mov #1,r1
    bra fill_ret
    mov.l r1,@(r0,r14)
fill_got:
    mov r0,r1
    mov.w @K690,r0
    mov.l r1,@(r0,r14)      ; rx_len = n
    add #4,r0
    mov #0,r1
    mov.l r1,@(r0,r14)      ; rx_pos = 0
fill_ret:
    lds.l @r15+,pr
    rts
    mov.l @r15+,r14

rxcount:                    ; rx-count(h): bytes waiting
    sts.l pr,@-r15
    bsr fill
    nop
    mov.l @POBJ,r1
    mov.l @r1,r1
    mov.w @K690,r0
    mov.l @(r0,r1),r2
    add #4,r0
    mov.l @(r0,r1),r3
    sub r3,r2
    lds.l @r15+,pr
    rts
    mov r2,r0

read:                       ; mdm_read(h, buf, n) -> bytes copied (0 if none)
    mov.l r14,@-r15
    mov.l r13,@-r15
    mov.l r12,@-r15
    sts.l pr,@-r15
    mov r5,r13
    mov r6,r12
    bsr fill
    nop
    mov.l @POBJ,r14
    mov.l @r14,r14
    mov.w @K690,r0
    mov.l @(r0,r14),r2      ; rx_len
    add #4,r0
    mov.l @(r0,r14),r3      ; rx_pos
    sub r3,r2               ; avail
    cmp/gt r2,r12
    bf rd_n
    mov r2,r12              ; n = min(n, avail)
rd_n:
    mov r12,r7
    mov.w @K590,r1
    add r14,r1
    add r3,r1               ; src
    add r12,r3
    mov.l r3,@(r0,r14)      ; rx_pos += n
rd_loop:
    cmp/pl r12
    bf rd_done
    mov.b @r1+,r2
    mov.b r2,@r13
    add #1,r13
    bra rd_loop
    add #-1,r12
rd_done:
    mov r7,r0
    lds.l @r15+,pr
    mov.l @r15+,r12
    mov.l @r15+,r13
    rts
    mov.l @r15+,r14

write:                      ; mdm_write(h, buf, n) -> n. 1-byte writes (input records) are
    mov.l r14,@-r15         ; collected and sent 20 at a time; longer writes go out at once
    mov.l r13,@-r15
    mov.l r12,@-r15
    sts.l pr,@-r15
    mov r5,r13
    mov r6,r12
    mov.l @POBJ,r14
    mov.l @r14,r14
    mov r12,r0
    cmp/eq #1,r0
    bf wr_multi
    mov.w @K698,r0
    mov.l @(r0,r14),r1      ; tx_len
    mov.w @K6A0,r2
    add r14,r2
    add r1,r2
    mov.b @r13,r3
    mov.b r3,@r2
    add #1,r1
    mov.l r1,@(r0,r14)
    mov #20,r2
    cmp/ge r2,r1
    bf wr_one
    bsr flush
    nop
wr_one:
    bra wr_out
    mov #1,r0
wr_multi:
    bsr flush
    nop
    mov.w @K570,r0
    mov.l @(r0,r14),r4
    mov r13,r5
    mov r12,r6
    mov.l @PSEND,r1
    jsr @r1
    nop
    mov r12,r0
wr_out:
    lds.l @r15+,pr
    mov.l @r15+,r12
    mov.l @r15+,r13
    rts
    mov.l @r15+,r14

flush:                      ; send pending tx bytes; r14 = obj
    mov.w @K698,r0
    mov.l @(r0,r14),r6
    tst r6,r6
    bt fl_ret
    mov #0,r1
    mov.l r1,@(r0,r14)
    sts.l pr,@-r15
    mov.w @K570,r0
    mov.l @(r0,r14),r4
    mov.w @K6A0,r5
    add r14,r5
    mov.l @PSEND,r1
    jsr @r1
    nop
    lds.l @r15+,pr
fl_ret:
    rts
    nop

mode11:                     ; replaces game mode 11 (0x8C018EC8, after the match) in the mode table.
    mov.l @POBJ,r1          ; PPP and the lobby socket stayed up for the battle, so first run the
    mov.l @r1,r4            ; teardown that mode 9 used to do (0x8C01A218, one step per frame) until
    mov.w @(10,r4),r0       ; it sets obj+10 bit 0x4000 (line closed); mode 7 then dials the lobby
    mov.w @K4000,r1         ; again for the post-battle login.
    tst r1,r0
    bf m11_done
    mov.l @PTEARDN,r1
    jmp @r1
    nop
m11_done:
    mov #0,r0
    mov.w r0,@r4            ; teardown leaves obj+0 = 3; the dial (0x8C019F28) starts from 0
    mov.l @PMODE11,r1
    jmp @r1
    nop

    .align 4
PTEARDN: .long 0x0C01A218
PMODE11: .long 0x0C018EC8
POBJ:    .long 0x0C2398DC
PFDSET:  .long 0x0C239BB8
PTV:     .long 0x0C239BD8
PSELECT: .long 0x0C0F1200
PRECV:   .long 0x0C0F18A0
PSEND:   .long 0x0C0F1A90
K570:    .word 0x0570
KA38:    .word 0x0A38
K590:    .word 0x0590
K690:    .word 0x0690
K698:    .word 0x0698
K69C:    .word 0x069C
K6A0:    .word 0x06A0
K100:    .word 0x0100
K4000:   .word 0x4000

; Data for the server-address shim (tools/server_addr.s): a fake hostent for a dotted IP and the
; host name copied out of the registration form.
    .align 4
rs_hostent: .long 0         ; h_name
    .long 0                 ; h_aliases
    .long 2                 ; h_addrtype AF_INET
    .long 4                 ; h_length
    .long rs_list           ; h_addr_list (+16, the only field connect reads)
rs_list: .long rs_addr
    .long 0
rs_addr: .long 0
rs_host: .long 0            ; 64 bytes
    .long 0
    .long 0
    .long 0
    .long 0
    .long 0
    .long 0
    .long 0
    .long 0
    .long 0
    .long 0
    .long 0
    .long 0
    .long 0
    .long 0
    .long 0
shim_end:
