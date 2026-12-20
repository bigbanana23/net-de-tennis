# Offline tournament: feasibility and notes (nothing patched yet)

Goal: a single-player knockout built on EXHIBITION singles vs CPU, modelled on Capcom Sports Club's 1P tennis.
Verdict (2026-12-20): feasible. build.py already runs `tools/asmpatch_tour.py` if it exists (`apply(exe)`).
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

## Plan and open questions
1. Core: flag, shuffled 16-character draw (4 rounds), next opponent, simulated results, end after a loss or the final.
2. Round text ("QUARTERFINAL vs ...") with the game's own font; then a bracket screen (the largest part).
3. Rising difficulty: there is a Difficulty option, but the byte the CPU reads is not found yet.
4. Changing the court between rounds: not tried (the rematch path keeps it).
5. Room for the code: the network caves (0x8C01A390-0x8C01A9BA) are nearly full. 0x8C18C560 (8200 zero bytes, 2 pointers into it)
   was still zero during a match, but it is not proven unused.
6. How players enter the mode: undecided (replace HANDICAP, or hold a button on SINGLES vs CPU).
