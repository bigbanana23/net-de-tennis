; Offline tournament shims. Assembled by tools/asmpatch_tour.py, which fills in {names} (data).
; G = *(0x0C1B3F00) game struct (+2 step, +3 menu entry, +0x1E live difficulty 0-7)
; M = *(0x0C1B4004) match struct (+0 phase, +1 step, +2 countdown, +0x10 players, +0x11 mode)
; P1 = 0x0C1B4120, P2 = 0x0C1B4360: +0x10E character, +0x115 chosen, +0x126 sets won

; ---- main menu opened: tournament off, live difficulty = the option again
menu_enter:
    mov.l @L_flag,r1
    mov #0,r0
    mov.b r0,@r1
    mov.l @L_opt,r1
    mov.b @r1,r2
    mov.l @L_G,r1
    mov.l @r1,r1
    mov #0x1E,r0
    mov.b r2,@(r0,r1)
    mov.l @L_menu1,r0
    jmp @r0
    nop

; ---- main menu left (step 2: timeout / B, step 3: entry chosen). Entry 5 = EXHIBITION + flag.
menu_leave:
    mov.l @L_flag,r3
    mov #0,r2
    mov.b r2,@r3
    mov.l @L_G,r1
    mov.l @r1,r1
    mov.b @(2,r1),r0
    cmp/eq #3,r0
    bf ml_go
    mov.b @(3,r1),r0
    cmp/eq #5,r0
    bf ml_go
    mov #0,r0
    mov.b r0,@(3,r1)
    mov #1,r2
    mov.b r2,@r3
ml_go:
    mov.l @L_menu2,r0
    jmp @r0
    nop

    .align 4
L_opt:   .long 0x0C2361DC
L_menu1: .long 0x0C01147C
L_menu2: .long 0x0C011546

; ---- phase 0, mode select: skipped (SINGLES vs CPU), or on to the title when we come back to it
phase0:
    mov.l @L_flag,r1
    mov.b @r1,r0
    tst r0,r0
    bf p0_on
    mov.l @L_phase0,r0
    jmp @r0
    nop
p0_on:
    cmp/eq #1,r0
    bt p0_start
    mov #0,r0                   ; B on speed select: to the title, like mode select's own B
    mov.b r0,@r1
    mov.l @L_Mp,r5
    mov.l @L_totitle,r0
    jmp @r0
    nop
p0_start:
    sts.l pr,@-r15
    mov #2,r0
    mov.b r0,@r1
    mov.l @L_round0,r1
    mov #0,r0
    mov.b r0,@r1
    mov.l @L_Mp,r2
    mov.l @r2,r2
    mov #9,r0                   ; no such step: only the controller count at the top runs
    mov.b r0,@(1,r2)
    mov.l @L_phase0,r0
    jsr @r0
    nop
    mov.l @L_pads,r0            ; list of controllers
    jsr @r0
    mov #0,r4
    mov.l @L_single,r0
    jsr @r0
    nop
    mov.l @L_padlist,r1         ; the first one plays
    mov #-1,r0
    mov.l r0,@(4,r1)
    mov.l r0,@(8,r1)
    mov.l r0,@(12,r1)
    mov #0,r3
    mov.l r3,@(16,r1)           ; 0x0C23A844 "go back" flag
    mov.l @L_fade,r1
    mov.l r3,@r1
    mov.l @L_Mp,r2
    mov.l @r2,r2
    mov #0x10,r0
    mov #2,r1
    mov.b r1,@(r0,r2)
    mov #0x11,r0
    mov.b r3,@(r0,r2)
    mov r3,r0
    mov.b r0,@(1,r2)
    mov.b r0,@(2,r2)
    mov #1,r0
    mov.b r0,@r2
    lds.l @r15+,pr
    rts
    nop

    .align 4
L_round0:  .long {round}
L_phase0:  .long 0x0C02F946
L_totitle: .long 0x0C02FD1A
L_pads:    .long 0x0C02F9DC
L_single:  .long 0x0C011EE4
L_padlist: .long 0x0C23A834
L_fade:    .long 0x0C142E44

; ---- phase 2, player select: once the player has chosen, draw the bracket and choose for the CPU.
; From round 2 on we come back here after each win (the game's own "Back to Player Select", which reloads
; everything), and the same player is confirmed at once; then the court is chosen again.
phase2:
    mov.l @L_flag,r1
    mov.b @r1,r0
    tst r0,r0
    bt p2_orig
    mov.l @L_P1ch,r2
    mov.b @r2,r0
    mov.l @L_drawn,r1
    tst r0,r0
    bf p2_chosen
    mov.b r0,@r1                ; nothing chosen (yet, or again)
    mov.l @L_round,r1
    mov.b @r1,r0
    tst r0,r0
    bt p2_orig
    mov.l @L_Mp2,r1             ; later rounds: step 1 = choosing
    mov.l @r1,r1
    mov.b @(1,r1),r0
    cmp/eq #1,r0
    bf p2_orig
    sts.l pr,@-r15
    mov.l @L_keep,r1
    mov.l @L_regs,r2
    mov #4,r3
p2_rest:
    mov.l @r2+,r4
    mov.b @r1+,r0
    dt r3
    bf/s p2_rest
    mov.b r0,@r4
    mov.l @L_P1,r4
    mov.l @L_confirm,r0
    jsr @r0
    nop
    lds.l @r15+,pr
p2_orig:
    mov.l @L_phase2,r0
    jmp @r0
    nop
p2_chosen:
    mov.b @r1,r0
    tst r0,r0
    bf p2_orig
    mov #1,r0
    mov.b r0,@r1
    sts.l pr,@-r15
    mov.l @L_round,r1
    mov.b @r1,r0
    tst r0,r0
    bf p2_drawn
    bsr draw
    nop
p2_drawn:
    bsr opponent
    nop
    mov.l @L_P2,r4
    mov.l @L_confirm,r0
    jsr @r0
    nop
    lds.l @r15+,pr
    bra p2_orig
    nop

; ---- phase 3, court select. Tournament: no choice. The bracket shows (over the select screens' scrolling logos)
; until A, then the court of this round (HARD LAWN CLAY CARPET, as in Sports Club) is set and the game's own
; step 2 (countdown, then load the match) runs with the bracket still on screen.
phase3:
    mov.l @L_flag,r1
    mov.b @r1,r0
    tst r0,r0
    bt p3_orig
    sts.l pr,@-r15
    mov.l @L_msg,r1
    mov #4,r0
    mov.b r0,@r1
    mov.l @L_intro,r1           ; the bracket, until A
    mov.b @r1,r0
    tst r0,r0
    bf p3_court
    mov.l @L_wait,r0
    jsr @r0
    nop
    mov.l @L_intro,r1
    mov.b r0,@r1
    lds.l @r15+,pr
    rts
    nop
p3_court:
    mov.l @L_Mp,r1
    mov.l @r1,r1
    mov.b @(1,r1),r0
    mov #2,r2
    cmp/ge r2,r0
    bt p3_queue
    mov.l @L_round,r2           ; court = round
    mov.b @r2,r0
    and #3,r0
    mov r0,r2
    mov #0x1A,r0
    mov.b r2,@(r0,r1)
    mov #0,r0
    mov.b r0,@(6,r1)
    mov.b r0,@(7,r1)
    mov #2,r0
    mov.b r0,@(1,r1)
    mov #{P3_COUNT},r0
    mov.b r0,@(2,r1)
p3_queue:
    mov.l @L_caption,r4
    mov.l @L_queue,r0
    jsr @r0
    nop
    lds.l @r15+,pr
p3_orig:
    mov.l @L_phase3,r0
    jmp @r0
    nop

; ---- court select's draw callback: not in the tournament
court_draw:
    mov.l @L_flag,r1
    mov.b @r1,r0
    tst r0,r0
    bf cd_off
    mov.l @L_courtdraw,r0
    jmp @r0
    nop
cd_off:
    rts
    nop

    .align 4
L_P1ch:    .long 0x0C1B4235
L_P1:      .long 0x0C1B4120
L_P2:      .long 0x0C1B4360
L_Mp2:     .long 0x0C1B4004
L_round:   .long {round}
L_keep:    .long {keep}
L_regs:    .long {regs}
L_phase2:  .long 0x0C02FF08
L_phase3:  .long 0x0C030E68
L_courtdraw: .long 0x0C03B634
L_confirm: .long 0x0C03B1B4
L_flag:    .long {flag}
L_drawn:   .long {drawn}
L_msg:     .long {msg}
L_intro:   .long {intro}
L_wait:    .long wait_a
L_caption: .long caption
L_queue:   .long 0x0C0336CA
L_G:       .long 0x0C1B3F00
L_Mp:      .long 0x0C1B4004

; ---- new bracket: chars = 16 characters shuffled, the player's own one first; field = 0..15, wins = 0
draw:
    sts.l pr,@-r15
    mov.l r8,@-r15
    mov.l r9,@-r15
    mov.l @D_round,r1
    mov #0,r0
    mov.b r0,@r1
    mov.l @D_intro,r1
    mov.b r0,@r1
    mov.l @D_timer,r1
    mov.b r0,@r1
    mov.l @D_G,r1               ; stir in the frame counter and the hardware timer
    mov.l @r1,r1
    mov.l @(8,r1),r2
    mov.l @D_tcnt,r1
    mov.l @r1,r1
    xor r1,r2
    mov.l @D_seed,r3
    mov.l @r3,r1
    xor r1,r2
    mov.l r2,@r3
    mov.l @D_chars,r8
    mov.l @D_field,r2
    mov.l @D_wins,r3
    mov #0,r1
    mov #0,r0
dr_fill:
    mov.b r0,@(r0,r8)
    mov.b r0,@(r0,r2)
    mov.b r1,@(r0,r3)
    add #1,r0
    cmp/eq #16,r0
    bf dr_fill
    mov #15,r9
dr_shuf:
    bsr random                  ; r0 = 0..32767
    nop
    mov r9,r1
    add #1,r1
    .word 0x0107                ; mul.l r0,r1
    .word 0x001A                ; sts macl,r0
    mov #-15,r1
    shld r1,r0                  ; 0..r9
    mov.b @(r0,r8),r2
    mov r0,r3
    mov r9,r0
    mov.b @(r0,r8),r1
    mov.b r2,@(r0,r8)
    mov r3,r0
    mov.b r1,@(r0,r8)
    dt r9
    bf dr_shuf
    mov.l @D_P1c,r1             ; own character to entry 0 (17+ = original character: just takes it)
    mov.b @r1,r3
    mov.b @r8,r2
    mov #0,r0
dr_find:
    mov.b @(r0,r8),r1
    cmp/eq r3,r1
    bf dr_next
    mov.b r2,@(r0,r8)
dr_next:
    add #1,r0
    cmp/eq #16,r0
    bf dr_find
    mov.b r3,@r8
    mov.l @r15+,r9
    mov.l @r15+,r8
    lds.l @r15+,pr
    rts
    nop

; ---- r0 = 0..32767
random:
    mov.l @D_seed,r3
    mov.l @r3,r1
    mov.l @D_mul,r2
    .word 0x0217                ; mul.l r1,r2
    .word 0x011A                ; sts macl,r1
    mov.l @D_inc,r2
    add r2,r1
    mov.l r1,@r3
    mov r1,r0
    shlr r0
    mov #-16,r1
    rts
    shld r1,r0

; ---- after the final: one random netplay unlock the player does not have yet (save block 0x0C2361CC, the same
; bytes a network login raises). prize = its index in the game's message table 0x0C13FCF8, 0xFF if all are owned.
reward:
    sts.l pr,@-r15
    mov.l r8,@-r15
    mov.l r9,@-r15
    mov.l @D_save,r8
    mov.l @D_unlock,r9          ; 5 x (save offset, full value)
    mov #0,r6                   ; bit i = not owned yet
    mov #0,r7                   ; how many
    mov #0,r2
rw_scan:
    mov r2,r0
    add r0,r0
    mov.b @(r0,r9),r1           ; offset
    extu.b r1,r1
    add #1,r0
    mov.b @(r0,r9),r3           ; full value
    mov r1,r0
    mov.b @(r0,r8),r1
    cmp/ge r3,r1
    bt rw_next
    add #1,r7
    mov #1,r1
    shld r2,r1
    or r1,r6
rw_next:
    add #1,r2
    mov r2,r0
    cmp/eq #5,r0
    bf rw_scan
    mov #-1,r2
    tst r7,r7
    bt rw_done
    bsr random                  ; r0 = 0..32767 (keeps r6 r7)
    nop
    .word 0x0707                ; mul.l r0,r7
    .word 0x001A                ; sts macl,r0
    mov #-15,r1
    shld r1,r0                  ; k = 0..count-1
    mov #0,r2
rw_find:
    mov #1,r1
    shld r2,r1
    tst r1,r6
    bt rw_skip
    tst r0,r0
    bt rw_found
    add #-1,r0
rw_skip:
    bra rw_find
    add #1,r2
rw_found:
    mov r2,r0
    add r0,r0
    mov.b @(r0,r9),r1
    extu.b r1,r1
    add #1,r0
    mov.b @(r0,r9),r3
    mov r1,r0
    mov.b r3,@(r0,r8)
rw_done:
    mov.l @D_prize,r1
    mov.b r2,@r1
    mov.l @r15+,r9
    mov.l @r15+,r8
    lds.l @r15+,pr
    rts
    nop

; ---- entry 1 is the next opponent: character and difficulty of this round
opponent:
    mov.l @D_field,r1
    mov.b @(1,r1),r0
    mov.l @D_chars,r1
    mov.b @(r0,r1),r0
    mov r0,r2
    mov.l @D_P2c,r1
    mov.b r2,@r1
    mov.l @D_cache,r1           ; scoreboard cache (a rematch does not rebuild it): number, name
    mov.l r2,@(4,r1)
    mov.l @D_names,r1
    shll2 r0
    mov.l @(r0,r1),r1
    mov.l @D_name2,r2
op_name:
    mov.b @r1+,r0
    mov.b r0,@r2
    tst r0,r0
    bf/s op_name
    add #1,r2
    mov.l @D_round,r1
    mov.b @r1,r0
    mov.l @D_raise,r1
    mov.b @(r0,r1),r2
    mov.l @D_opt,r1
    mov.b @r1,r1
    add r1,r2
    mov #7,r1
    cmp/gt r1,r2
    bf op_ok
    mov r1,r2
op_ok:
    mov.l @D_G,r1
    mov.l @r1,r1
    mov #0x1E,r0
    rts
    mov.b r2,@(r0,r1)

; ---- one round further: the player's match is won, the others are decided by the stats duel (pick)
advance:
    sts.l pr,@-r15
    mov.l r8,@-r15
    mov.l r9,@-r15
    mov.l r10,@-r15
    mov.l @D_round,r1
    mov.b @r1,r0
    mov r0,r2
    add #1,r2
    mov.b r2,@r1
    mov #8,r10                  ; matches in this round: 8 4 2 1
    tst r0,r0
    bt ad_count
ad_half:
    shlr r10
    add #-1,r0
    tst r0,r0
    bf ad_half
ad_count:
    mov.l @D_field,r8
    mov #0,r9
    mov #0,r0                   ; match 0: the player wins
ad_loop:
    mov r9,r1
    add r9,r1
    add r1,r0
    mov.b @(r0,r8),r2           ; the winner moves up
    mov r9,r0
    mov.b r2,@(r0,r8)
    mov.l @D_wins,r1
    mov r2,r0
    mov.b @(r0,r1),r3
    add #1,r3
    mov.b r3,@(r0,r1)
    add #1,r9
    cmp/ge r10,r9
    bt ad_end
    bsr pick                    ; 0 or 1
    nop
    bra ad_loop
    nop
ad_end:
    mov.l @r15+,r10
    mov.l @r15+,r9
    mov.l @r15+,r8
    lds.l @r15+,pr
    rts
    nop

; ---- CPU match r9 of the round in field r8: r0 = 1 if its second entry wins.
; Each side scores 0..63 at random plus duel(own stats, other's stats); the higher score wins, a tie is a coin flip.
pick:
    sts.l pr,@-r15
    mov.l r11,@-r15
    mov r9,r0
    add r0,r0
    mov.b @(r0,r8),r1           ; entries
    add #1,r0
    mov.b @(r0,r8),r2
    mov.l @D_chars,r3           ; -> characters 0..15 (only the player's entry 0 can be another one)
    mov r1,r0
    mov.b @(r0,r3),r1
    mov r2,r0
    mov.b @(r0,r3),r2
    mov.l @D_stats,r3           ; -> their 8 stats
    shll2 r1
    shll r1
    add r3,r1
    shll2 r2
    shll r2
    add r3,r2
    mov.l r1,@-r15
    mov.l r2,@-r15
    mov r1,r4
    bsr duel
    mov r2,r5
    mov r0,r11                  ; first entry's score
    mov.l @r15+,r4
    bsr duel
    mov.l @r15+,r5
    cmp/gt r11,r0
    .word 0x0129                ; movt r1
    cmp/eq r11,r0
    bf pk_done
    bsr random
    nop
    mov #-14,r1
    shld r1,r0
    mov r0,r1
pk_done:
    mov r1,r0
    mov.l @r15+,r11
    lds.l @r15+,pr
    rts
    nop

; ---- r0 = 0..63 + sum over i of max(0, r4[i] - r5[(i + 1) & 7]): each stat against the next one round the chart
duel:
    sts.l pr,@-r15
    mov.l r4,@-r15
    mov.l r5,@-r15
    bsr random
    nop
    mov.l @r15+,r5
    mov.l @r15+,r4
    lds.l @r15+,pr
    mov #63,r1
    and r1,r0
    mov #8,r6
    mov #0,r7
du_loop:
    mov.b @r4+,r1
    add #1,r7
    mov #7,r2
    and r7,r2
    add r5,r2
    mov.b @r2,r2
    sub r2,r1
    cmp/pz r1
    bf du_next
    add r1,r0
du_next:
    dt r6
    bf du_loop
    rts
    nop

    .align 4
D_round: .long {round}
D_G:     .long 0x0C1B3F00
D_tcnt:  .long 0xFFD8000C
D_seed:  .long {seed}
D_field: .long {field}
D_chars: .long {chars}
D_stats: .long {stats}
D_wins:  .long {wins}
D_intro: .long {intro}
D_timer: .long {timer}
D_P1c:   .long 0x0C1B422E
D_P2c:   .long 0x0C1B446E
D_mul:   .long 1103515245
D_inc:   .long 12345
D_raise: .long {raise}
D_opt:   .long 0x0C2361DC
D_cache: .long 0x0C2421E0
D_name2: .long 0x0C24218C
D_names: .long 0x0C145760
D_save:  .long 0x0C2361CC
D_unlock: .long {unlock}
D_prize: .long {prize}

; ---- after a match, instead of the rematch menu. Returns -1 wait, 1 next match (player select), 2 title
after:
    mov.l @A_flag,r1
    mov.b @r1,r0
    tst r0,r0
    bf af_on
    mov.l @A_menu,r0
    jmp @r0
    nop
af_on:
    mov.l @A_busy,r1            ; same wait as the menu itself
    mov.l @r1,r0
    tst r0,r0
    bt af_ready
    rts
    mov #-1,r0
af_ready:
    sts.l pr,@-r15
    mov.l r8,@-r15
    mov.l @A_ui,r8
    mov.b @r8,r0
    tst r0,r0
    bf af_wait
    ; first frame: result
    mov #1,r0
    mov.b r0,@r8
    mov #0,r0
    mov.l @A_timer,r1
    mov.b r0,@r1
    mov.l @A_quiet,r0           ; sound, as the menu does it
    jsr @r0
    nop
    mov.l @A_sound,r0
    jsr @r0
    mov #13,r4
    mov #60,r5
    mov.l @A_volume,r0
    mov.l @A_m200,r4
    jsr @r0
    nop
    mov.l @A_P1s,r1
    mov.b @r1,r1
    mov.l @A_P2s,r2
    mov.b @r2,r2
    mov #2,r3
    cmp/gt r2,r1
    bf af_msg                   ; lost
    bsr advance
    nop
    mov.l @A_round,r1
    mov.b @r1,r0
    cmp/eq #4,r0
    bf af_more
    bsr reward                  ; that was the final
    nop
    bra af_msg
    mov #3,r3
af_more:
    mov #1,r3
af_msg:
    mov.l @A_msg,r1
    mov.b r3,@r1
af_wait:
    bsr wait_a
    nop
    tst r0,r0
    bf af_input
af_stay:
    mov #-1,r0
af_ret:
    mov.l @r15+,r8
    lds.l @r15+,pr
    rts
    nop
af_input:
    mov.l @A_msg,r1             ; won: message 1 -> next round (its bracket shows in phase 3); 3 -> champion bracket 6
    mov.b @r1,r0
    mov #5,r2
    cmp/eq #1,r0
    bf af_last
    bra af_done
    mov.b r2,@r1
af_last:
    mov #6,r2
    cmp/eq #3,r0
    bf af_done
af_bracket:
    mov.b r2,@r1
    bra af_stay
    nop
af_done:
    mov #0,r0
    mov.b r0,@r8
    mov.l @A_sound,r0
    jsr @r0
    mov #14,r4
    mov.l @A_volume,r0
    mov #60,r5
    jsr @r0
    mov #-28,r4
    mov.l @A_msg,r1
    mov.b @r1,r0
    cmp/eq #5,r0
    bf af_title
    mov.l @A_keep,r1            ; the player's choice, for phase2
    mov.l @A_regs,r2
    mov #4,r3
af_save:
    mov.l @r2+,r4
    mov.b @r4,r0
    mov.b r0,@r1
    dt r3
    bf/s af_save
    add #1,r1
    mov.l @A_intro,r1           ; phase 3 shows the bracket again
    mov #0,r0
    mov.b r0,@r1
    bra af_ret
    mov #1,r0
af_title:
    mov.l @A_flag,r1
    mov #0,r0
    mov.b r0,@r1
    bra af_ret
    mov #2,r0

; ---- queue the caption; r0 = 1 when A or Start is pressed (ignored for the first 40 frames)
wait_a:
    sts.l pr,@-r15
    mov.l @A_caption,r4
    mov.l @A_queue,r0
    jsr @r0
    nop
    lds.l @r15+,pr
    mov.l @A_timer,r3
    mov.b @r3,r0
    mov #40,r2
    cmp/ge r2,r0
    bt wa_input
    add #1,r0
    mov.b r0,@r3
wa_no:
    rts
    mov #0,r0
wa_input:
    mov.l @A_padlist,r1
    mov.l @r1,r0
    mov #15,r1
    and r1,r0
    mov r0,r1
    shll r0
    add r1,r0
    shll2 r0
    shll r0                     ; * 24
    mov.l @A_padbuf,r1
    add r0,r1
    mov.w @(4,r1),r0
    tst #0x44,r0
    bt wa_no
    mov #0,r0
    mov.b r0,@r3
    rts
    mov #1,r0

    .align 4
A_flag:    .long {flag}
A_menu:    .long 0x0C02F08C
A_busy:    .long 0x0C142E04
A_ui:      .long {ui}
A_timer:   .long {timer}
A_quiet:   .long 0x0C02E42E
A_sound:   .long 0x0C0373A4
A_volume:  .long 0x0C011FD0
A_m200:    .long -200
A_P1s:     .long 0x0C1B4246
A_P2s:     .long 0x0C1B4486
A_round:   .long {round}
A_msg:     .long {msg}
A_keep:    .long {keep}
A_regs:    .long {regs}
A_intro:   .long {intro}
A_caption: .long caption
A_queue:   .long 0x0C0336CA
A_padlist: .long 0x0C23A834
A_padbuf:  .long 0x0C21B260

; ---- draw callback: msg 0 court select, 1 won, 2 lost, 3 champion, 4-6 bracket (before round 1 / won / champion)
caption:
    sts.l pr,@-r15
    mov.l r8,@-r15
    mov.l @C_msg,r1
    mov.b @r1,r8
    mov #4,r1
    cmp/ge r1,r8
    bf ca_box
    bsr bracket
    nop
    bra ca_end
    nop
ca_box:
    mov.l @C_panel0,r5          ; background panel: 4 corners, flat colour
    tst r8,r8
    bt ca_panel
    mov.l @C_panel1,r5
ca_panel:
    mov.l @C_poly,r0
    jsr @r0
    mov #4,r4
    tst r8,r8
    bf ca_after
    ; court select
    bsr white
    nop
    mov.l @C_418,r5
    bsr roundname
    nop
    mov.l @C_446,r5
    bsr versus
    nop
ca_end:
    mov.l @r15+,r8
    lds.l @r15+,pr
    rts
    nop
ca_after:
    bsr yellow
    nop
    mov.l @C_win,r4
    mov r8,r0
    cmp/eq #1,r0
    bt ca_head
    mov.l @C_lose,r4
    cmp/eq #2,r0
    bt ca_head
    mov.l @C_champ,r4
ca_head:
    mov.l @C_150,r5
    bsr text
    nop
    bsr white
    nop
    mov r8,r0
    cmp/eq #1,r0
    bf ca_over
    mov.l @C_next,r4
    mov.l @C_200,r5
    bsr text
    nop
    mov.l @C_230,r5
    bsr roundname
    nop
    mov.l @C_260,r5
    bsr versus
    nop
    bra ca_a
    nop
ca_over:
    mov.l @C_out,r4
    cmp/eq #2,r0
    bt ca_line
    mov.l @C_all,r4
ca_line:
    mov.l @C_200,r5
    bsr text
    nop
    mov r8,r0                   ; champion: the unlock, in the game's own words
    cmp/eq #3,r0
    bf ca_a
    mov.l @C_prize,r1
    mov.b @r1,r0
    cmp/eq #-1,r0
    bt ca_a
    shll2 r0
    mov.l @C_unlockmsg,r1
    mov.l @(r0,r1),r4
    mov.l r4,@-r15
    bsr yellow
    nop
    mov.l @r15+,r4
    mov.l @C_240,r5
    bsr text
    nop
    bsr white
    nop
    mov.l @C_keep,r4
    mov.l @C_270,r5
    bsr text
    nop
ca_a:
    mov.l @C_a,r4
    mov.l @C_310,r5
    bsr text
    nop
    bra ca_end
    nop

white:
    mov.l @C_white,r4
    bra ink
    nop
yellow:
    mov.l @C_yellow,r4
ink:                            ; r4 = RGB of the text
    mov.l @C_font,r1
    mov.l @r1,r1
    rts
    mov.l r4,@(56,r1)

roundname:                      ; r5 = y
    mov.l @C_round,r1
    mov.b @r1,r0
    shll2 r0
    mov.l @C_rounds,r1
    mov.l @(r0,r1),r4
    bra text
    nop

versus:                         ; r5 = y: "vs NAME" of entry 1
    mov.l @C_buf,r2
    mov.l @C_vs,r1
vs_pre:
    mov.b @r1+,r0
    tst r0,r0
    bt vs_name
    mov.b r0,@r2
    bra vs_pre
    add #1,r2
vs_name:
    mov.l @C_field,r1
    mov.b @(1,r1),r0
    mov.l @C_chars,r1
    mov.b @(r0,r1),r0
    shll2 r0
    mov.l @C_names,r1
    mov.l @(r0,r1),r1
vs_copy:
    mov.b @r1+,r0
    mov.b r0,@r2
    tst r0,r0
    bf/s vs_copy
    add #1,r2
    mov.l @C_buf,r4
    ; falls into text

text:                           ; r4 = string, r5 = y: centred on x = 320
    mov r4,r1
    mov #0,r2
tx_len:
    mov.b @r1+,r0
    tst r0,r0
    bf/s tx_len
    add #-9,r2                  ; 9 px per character (one too many for the terminator)
    mov.l @C_649,r1
    add r1,r2
    shlr r2
textat:                         ; r4 = string, r2 = x, r5 = y
    .word 0x425A                ; lds r2,fpul
    .word 0xF42D                ; float fpul,fr4
    .word 0x455A                ; lds r5,fpul
    .word 0xF52D                ; float fpul,fr5
    .word 0xF69D                ; fldi1 fr6
    mov.l @C_print,r0
    jmp @r0
    nop

    .align 4
C_poly:   .long 0x0C0EE2D0
C_panel0: .long {panel0}
C_panel1: .long {panel1}
C_print:  .long 0x0C012C2C
C_font:   .long 0x0C2361C4
C_white:  .long 0x00FFFFFF
C_yellow: .long 0x00FFFF00
C_msg:    .long {msg}
C_round:  .long {round}
C_rounds: .long {rounds}
C_field:  .long {field}
C_chars:  .long {chars}
C_names:  .long 0x0C145760
C_buf:    .long {buf}
C_vs:     .long {vs}
C_win:    .long {s_win}
C_lose:   .long {s_lose}
C_champ:  .long {s_champ}
C_next:   .long {s_next}
C_out:    .long {s_out}
C_all:    .long {s_all}
C_a:      .long {s_a}
C_649:    .long 649
C_150:    .long 150
C_200:    .long 200
C_230:    .long 230
C_260:    .long 260
C_310:    .long 310
C_240:    .long 240
C_270:    .long 270
C_prize:  .long {prize}
C_unlockmsg: .long 0x0C13FCF8
C_keep:   .long {s_keep}
C_418:    .long 418
C_446:    .long 446

; ---- bracket screen. {lines} = left half, mirrored for the right half. Record, in 2-px units: x0 y0 x1 y1,
; number of entries below, first entry, wins needed to light it
bracket:
    sts.l pr,@-r15
    mov.l r8,@-r15
    mov.l r9,@-r15
    mov.l r10,@-r15
    mov.l r11,@-r15
    mov.l @B_msg,r1             ; background: in phase 3 (msg 4) see-through, over the scrolling logos
    mov.b @r1,r0
    mov.l @B_back,r3
    mov.l @B_poly,r1
    cmp/eq #4,r0
    bf br_back
    mov.l @B_backt,r3
    mov.l @B_tpoly,r1
br_back:
    mov.l @B_rpoly,r0
    mov.l r1,@r0
    mov #0,r4
    mov #0,r5
    mov.l @B_640,r6
    mov.l @B_480,r7
    mov.l @B_z0,r2
    bsr rect
    nop
    mov.l @B_poly,r1            ; the rest is opaque
    mov.l @B_rpoly,r0
    mov.l r1,@r0
    mov #0,r9                   ; side: 0 left, 8 right
br_side:
    mov.l @B_lines,r8
br_line:
    mov.b @(5,r8),r0            ; lit when one of the entries below has won that round
    mov r0,r1
    add r9,r1
    mov.l @B_wins,r0
    add r0,r1
    mov.b @(4,r8),r0
    mov r0,r2
    mov.b @(6,r8),r0
    mov r0,r3
    mov.l @B_grey,r10
    mov.l @B_z1,r11
br_look:
    mov.b @r1+,r0
    cmp/ge r3,r0
    bt br_lit
    dt r2
    bf br_look
    bra br_rect
    nop
br_lit:
    mov.l @B_gold,r10
    mov.l @B_z2,r11
br_rect:
    mov.b @(0,r8),r0
    extu.b r0,r4
    shll r4
    mov.b @(1,r8),r0
    extu.b r0,r5
    shll r5
    mov.b @(2,r8),r0
    extu.b r0,r6
    shll r6
    mov.b @(3,r8),r0
    extu.b r0,r7
    shll r7
    tst r9,r9
    bt br_draw
    mov.l @B_640,r1
    mov r1,r0
    sub r6,r0
    sub r4,r1
    mov r0,r4
    mov r1,r6
br_draw:
    mov r10,r3
    bsr rect
    mov r11,r2
    add #7,r8
    mov.b @r8,r0
    tst r0,r0
    bf br_line
    tst r9,r9
    bf br_names
    bra br_side
    mov #8,r9

br_names:                       ; 16 names: yellow the player, grey those who are out
    mov #0,r8
br_name:
    mov.l @B_white,r4
    mov.l @B_wins,r1
    mov r8,r0
    mov.b @(r0,r1),r2
    mov.l @B_round,r1
    mov.b @r1,r3
    cmp/ge r3,r2
    bt br_alive
    mov.l @B_dim,r4
br_alive:
    tst r8,r8
    bf br_ink
    mov.l @B_yellow,r4
br_ink:
    mov.l @B_ink,r0
    jsr @r0
    nop
    mov.l @B_chars,r1
    mov r8,r0
    mov.b @(r0,r1),r0
    mov.l @B_you,r4             ; 17 and up: original character
    mov #16,r1
    cmp/gt r1,r0
    bt br_xy
    shll2 r0
    mov.l @B_names,r1
    mov.l @(r0,r1),r4
br_xy:
    mov r8,r0
    and #7,r0
    mov r0,r5                   ; y = NAME_Y + 44 * row
    shll r5
    add r0,r5
    shll2 r5
    sub r0,r5                   ; * 11
    shll2 r5
    add #{NAME_Y},r5
    mov #{NAME_X},r2
    mov #7,r1
    cmp/gt r1,r8
    bf br_print
    mov.l @B_right,r2
br_print:
    mov.l @B_textat,r0
    jsr @r0
    nop
    add #1,r8
    mov r8,r0
    cmp/eq #16,r0
    bf br_name

    mov.l @B_yellow,r4
    mov.l @B_ink,r0
    jsr @r0
    nop
    mov.l @B_title,r4
    mov #44,r5
    mov.l @B_text,r0
    jsr @r0
    nop
    mov.l @B_msg,r1
    mov.b @r1,r0
    cmp/eq #6,r0
    bf br_next
    mov.l @B_champ,r4           ; champion: above the middle line
    mov.l @B_180,r5
    mov.l @B_text,r0
    jsr @r0
    nop
    mov.l @B_white,r4
    mov.l @B_ink,r0
    jsr @r0
    nop
    bra br_press
    nop
br_next:
    mov.l @B_white,r4
    mov.l @B_ink,r0
    jsr @r0
    nop
    mov.l @B_250,r5
    mov.l @B_roundname,r0
    jsr @r0
    nop
    mov.l @B_280,r5
    mov.l @B_versus,r0
    jsr @r0
    nop
br_press:
    mov.l @B_a,r4
    mov.l @B_420,r5
    mov.l @B_text,r0
    jsr @r0
    nop
    mov.l @r15+,r11
    mov.l @r15+,r10
    mov.l @r15+,r9
    mov.l @r15+,r8
    lds.l @r15+,pr
    rts
    nop

rect:                           ; r4 x0, r5 y0, r6 x1, r7 y1, r3 ARGB, r2 depth (float bits)
    mov.l @B_quad,r1            ; 4 corners of x y z colour, in strip order
    mov.l r3,@(12,r1)
    mov.l r3,@(28,r1)
    mov.l r3,@(44,r1)
    mov.l r3,@(60,r1)
    mov.l r2,@(8,r1)
    mov.l r2,@(24,r1)
    mov.l r2,@(40,r1)
    mov.l r2,@(56,r1)
    .word 0x445A                ; lds r4,fpul / float fpul,fr0 / fmov.s fr0,@r1
    .word 0xF02D
    .word 0xF10A
    add #16,r1
    .word 0xF10A
    add #16,r1
    .word 0x465A                ; x1
    .word 0xF02D
    .word 0xF10A
    add #16,r1
    .word 0xF10A
    add #-44,r1
    .word 0x455A                ; y0
    .word 0xF02D
    .word 0xF10A
    add #32,r1
    .word 0xF10A
    add #-16,r1
    .word 0x475A                ; y1
    .word 0xF02D
    .word 0xF10A
    add #32,r1
    .word 0xF10A
    mov.l @B_rpoly,r0
    mov.l @r0,r0
    mov #4,r4
    mov.l @B_quad,r5
    jmp @r0
    nop

    .align 4
B_640:    .long 640
B_480:    .long 480
B_180:    .long 180
B_250:    .long 250
B_280:    .long 280
B_420:    .long 420
B_right:  .long {RIGHT_X}
B_back:   .long 0xFF101848
B_grey:   .long 0xFF6070A8
B_gold:   .long 0xFFFFB820
B_z0:     .long {Z0}
B_z1:     .long {Z1}
B_z2:     .long {Z2}
B_white:  .long 0x00FFFFFF
B_yellow: .long 0x00FFFF00
B_dim:    .long 0x007080B0
B_lines:  .long {lines}
B_wins:   .long {wins}
B_round:  .long {round}
B_chars:  .long {chars}
B_names:  .long 0x0C145760
B_msg:    .long {msg}
B_quad:   .long {quad}
B_poly:   .long 0x0C0EE2D0
B_tpoly:  .long 0x0C0EE360      ; same, translucent list
B_rpoly:  .long {rpoly}
B_backt:  .long {BACK_T}
B_you:    .long {s_you}
B_title:  .long {s_title}
B_champ:  .long {s_champ}
B_a:      .long {s_a}
B_ink:    .long ink
B_text:   .long text
B_textat: .long textat
B_roundname: .long roundname
B_versus: .long versus
