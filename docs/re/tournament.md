# Offline tournament

Single-player knockout on top of EXHIBITION singles vs CPU, modelled on Capcom Sports Club's 1P tennis.
build.py runs `tools/asmpatch_tour.py` (`apply(exe)`).
"Tested" = seen in the emulator (work/tour); the rest is read from the disassembly.

## Net de Tennis: game flow
- `*(0x0C1B3F00)` -> game struct 0x0C1B3F04: +0 mode, +1 sub-state, +2 step.
- `*(0x0C1B4004)` -> match struct 0x0C1B4008: +0 phase, +1 / +2 steps.
- Modes (dispatcher 0x8C02F1D6): 0 boot, 1 attract/title (0x8C03B92C), 2 selects + match (0x8C02F838), 3 = 0x8C03DAB4 (not
  identified), 4 = 0x8C0158AC (not identified).
- Mode 2, sub 1 runs the phase table 0x0C142E8C (tested): 0 MODE SELECT, 1 SPEED SELECT, 2 PLAYER SELECT, 3 COURT SELECT,
  4 match (0x8C0310D2 -> 0x8C04BDE8). 0x8C0310D8 is the exit from MODE SELECT back to the title, not the end
  of a match. 0x8C031174 is the network version of this flow.
- Phase 4 uses the step table 0x0C149338, indexed by match +2: 0-1 start, 2 set up, 3 intro, 4 play, 5 point/set over,
  6 = 0x8C04C678 (totals), 7 = 0x8C04C8F8 (after-match menu). Tested: a finished match goes 5 -> 6 -> 7.

## The hook
Step 7 calls the after-match menu 0x8C02F08C (pointer literal at 0x8C04CA98) every frame and acts on its result:
- 0 "Rematch with Same Players": 0x8C03334C keeps each player's character (+0x10E) and a few other fields, rebuilds
  the records and returns to step 2, with no loading screen.
- 1 "Back to Player Select" (phase 2).   2 "Back to Title".   Anything else: keep waiting.

A shim in place of the menu can read the winner, write the next opponent and return 0, or return 2 after a loss or
the final.

Player records: 0x0C1B4120 + i * 0x240 (P1 i = 0, CPU i = 1 in singles).
- +0x10E character 0-15. Default opponent Elysia (Australia) = 7. Tested: poking the CPU's (0x8C1B446E) from 7 to 3 on the
  menu, then Rematch, starts a match against a different character.
- +0x126 sets won. Tested: winner 1, loser 0 on the menu (one-set match).

## Capcom Sports Club (arcade, Euro set), how its tournament works
Decrypted with work/csclub/dec.py (port of MAME's CPS-2 code); listing in work/csclub/all.txt. a5 = 0xFF8000. Tennis is
the module at 0x11xxxx-0x13xxxx plus 0x07xxxx; players at a5+0x2BFE and a5+0x30FE.
- Draw (0x1362B8): 8 entrants, from one of two groups of 8 chosen by the player's own character, placed by one of
  16 fixed shuffles.
- After each round the other matches are simulated (0x136458): table ratings (0x13D9F6) plus a random term (0x13DA4E)
  give a score per side, ties are nudged at random, the player's own match is always a win. Survivors move up.
- The next opponent is the player's neighbour in the survivor list (0x136622), written to player +0x25A.
- player +0x255 = rounds won (+1 at 0x120BF0); 3 rounds. 0x07A066 / 0x07A4A4 add a hidden 4th match (entrant 0x10 or
  0x11) if player +0x23E is still 0 (not identified, probably nothing conceded).
- A bracket screen is drawn between matches. A continue replays the same round and lowers a per-player value
  (+0x28C, probably CPU strength).

Only the rules carry over: the code is 68000 and the art is CPS-2 sprites. The logic is small, so it would be rewritten.

## What is built (tools/asmpatch_tour.py + tools/tournament.s, art in gfx/edits/SELECT.json)
User ruling: the mode is a sixth entry on the main menu. It sits after SAVE / LOAD, so it shows right above EXHIBITION.
- Main menu: entry = G+3, saved at G+0x78; draw 0x8C03CE96, input 0x8C03D31C. Label records (u v w h x) and description
  records (u v w h x y) are copied to the patch with one more entry; the "please register" text is record 6 now.
- Entry 5 enters EXHIBITION with a flag. Mode select is skipped (SINGLES vs CPU, first controller); B on speed select
  goes to the title menu.
- Player select: once the player has chosen (+0x115), 16 characters are shuffled into a bracket (player = entry 0) and
  the opponent (entry 1) is confirmed through the game's own routine 0x0C03B1B4.
- After a match: win -> the other matches are decided by a stats duel (below), YOU WIN, result 1 ("Back to Player Select"):
  `phase2` restores the player's choice (`keep`/`regs`) and confirms it with the next opponent. Loss -> result 2 (title).
  Final won -> reward (below), CHAMPION, the champion bracket (opaque: nothing draws the logos in the match phase), title.
- No court choice (user ruling, as in Sports Club): round n plays on court n, HARD LAWN CLAY CARPET. In phase 3 `phase3`
  shows the bracket until A (msg 4), then writes M+0x1A (court cursor) = round, clears M+6/M+7 and jumps to step 2 with
  countdown M+2 = 34 (the game's A press sets 120; at 33 it plays sound 8, at 0 it loads the match). Step 0 (fade-in)
  never runs, so the screen goes black straight from the bracket. Court select's draw callback (0x0C03B634, queued by
  0x8C03B6C2 for phase 3, literal 0x8C03B72C) is replaced by `court_draw`, which skips it in the tournament.
- Select-screen backdrop: 0x0C03B67A runs after every phase below 4: it queues the phase's draw (0 0x0C03ADC8, 1 0x0C03ADDE,
  2 0x0C03B59E, 3 0x0C03B634), then 0x0C038E3C scrolls the 4x4 logo tiles (0x0C24205C) and queues their draw 0x0C038C8E.
  The bracket in phase 3 lies over them with a see-through panel: 0x0C0EE360 is 0x0C0EE2D0 in the translucent list
  (header 0x0C14A33C, list type 2), colour BACK_T 0x80101848.
- Reward for the title: the netplay unlocks live in the save block 0x0C2361CC: +0xA0 Melody, +0xA1 balloon faces (count,
  13 max), +0xA2 hidden colors, +0xA3 racket types, +0xA4 dog. A network login (0x8C01BC9C) works them out from the player's
  record (faces = battles / 5; net+0x559C >= 20 colors, >= 40 Melody; net+0x3B48 >= 15 racket, >= 19 dog), raises the
  ones that are new (0x8C015F4A) and shows the popup 0x8C01601C (one line per flag at 0x0C239B74, text table 0x0C13FCF8 =
  M0071-M0075). `reward` gives one the player lacks, at random (faces: all 13 at once), and the CHAMPION panel prints its
  line from the same table plus "Save it on SAVE / LOAD." Nothing is left once all five are owned (no line then).
- Difficulty: the option is 0x0C2361DC (0-7); the game plays with a copy at G+0x1E. Rounds use option +0/+1/+2/+3
  (max 7) in the copy only; opening the main menu restores it.
- The scoreboard takes names from a cache a rematch does not rebuild: 0x0C2421E0 (number), 0x0C24217C (16-byte names).
- Captions: callback queued with 0x0C0336CA; 0x0C012C2C prints (r4 text, fr4 x, fr5 y, fr6 scale), 9 px per character
  here; 0x0C012E6E sets the colour; 0x0C0EE2D0 draws a flat 4-corner panel.
- Code and data: 0x8C18C560 (3476 bytes, limit 0xE00), the bottom of an 8 KB interrupt stack (switch routine 0x8C18E568). The stack
  was still all zero after boot, offline matches and a network match (work/tour/stkdepth.py: 0 bytes used in every dump).

Tested in the emulator: wheel both ways, all descriptions, B back, draw, four wins to CHAMPION, loss, scoreboard names,
return to the menu, pause menu, plain EXHIBITION with its own after-match menu, network login + challenge + match. Match results
were forced by memory pokes, not played out. Not tested: real hardware.

Original character as the player (tested 2026-12-20, work/tour/mkoc.py -> oc5): the slots "1" / "2" are a hidden top row
of PLAYER SELECT (cursor table 0x0C142E63: row 0 slots 3 and 5 = characters 17 and 18). They show only once a slot has been
edited (spending its 40 points is enough; "Save now?" No keeps it in RAM). From Japan: right x3 (Mexico), up. With
EDIT1 (17) the draw puts 17 at entry 0 ("YOU" in the bracket), every later round's PLAYER SELECT confirms EDIT1 again
(P1 +0x10E = 17 in rounds 1-4), courts HARD LAWN CLAY CARPET, CHAMPION + reward + bracket -> title. The stack above
the code was still zero. `pick` never sees 17/18: only entry 0 can hold them and the player's match is not simulated.

## Open
1. Bracket screen: built (tournament.s `bracket`, line table in asmpatch_tour.py `lines()`). Shown before round 1, after each win
   and after the final. All of them seen in the emulator through four wins, with the depth values poked to 20/19/18. 4/3/2 (now in
   the source; smaller = nearer) was seen only after round 1. Above our code the 8 KB stack was still all zero.
2. Court change: tested 2026-12-20 (work/tour/mkbr.py writes the routes, work/tour/par.py runs them in parallel; run br1
   first, alone: it saves state 3 at the first serve). `full`: two wins in a row in the real flow: bracket -> player select
   (choice confirmed by itself) -> COURT SELECT -> LAWN, then CLAY. r1-r3: each round on the next court, r3 into the FINAL
   on CARPET. r4: CHAMPION + bracket -> title. lose: YOU LOSE -> title. The stack above our code was still zero in all
   of them. (The first try failed only because br1 saved the state at court select: its press on the bracket screen came
   too early.)
3. Other matches (done 2026-12-20): the in-game stat table was not found, so asmpatch_tour.py STATS holds the 8 PLAYER SELECT
   radar radii of each character, measured off screenshots (work/tour/radar.py). Their totals are all 176-195, so an
   attack-minus-defence rating like Sports Club's makes every match a coin flip. Instead `pick` scores each side 0..63 at random
   plus the sum of max(0, own stat i - other's stat i+1) round the chart. The higher score wins and a tie is a coin flip. Odds
   (work/tour/ratings.py ring, k=1 R=64): 39-60 % against the field, 92 % at most in one pairing, so match-ups matter more than
   the character. Seen in the emulator: all routes (r1-r4, full, lose) run with it, and the code ends at +0xC34 with the stack
   above it still zero. Only one round's results were compared with the odds (one 10 % upset); there is no statistical check.
4. Main-menu test routes: use one "down" for NETWORK (four "up" now lands on ORIGINAL CHARACTER).
5. Fixed courts, logo backdrop and reward (2026-12-20), routes from work/tour/mkcourt.py (c_br1 alone first, copy its state 3
   to work/flycast_tour2, then `par.py c_full c_r4 c_r4all c_r4m c_lose`). Seen: c_full three wins in a row on HARD, LAWN,
   CLAY, then the FINAL on CARPET, no COURT SELECT, bracket over the scrolling logos each time; c_r4 reward "Balloon faces
   added" (save +0xA1 = 13); c_r4m all but Melody owned -> "Melody appears!", then Melody (LOVE) on PLAYER SELECT; c_r4all
   no reward line; c_lose; c_exh: plain EXHIBITION still has COURT SELECT. SAVE / LOAD (work/tour/mksave.py -> c_save):
   champion with nothing owned -> faces 13 -> Save to A-1 -> +0xA0..A4 cleared in RAM -> Load from A-1 -> faces 13 again.
   The VMU file does not hold the save block as plain bytes (not found by a raw search), so check it through LOAD.
   The main menu opens on EXHIBITION after the title: SAVE / LOAD is two "up".
   The earlier rN/full routes (mkbr.py) press through COURT SELECT and no longer fit.
