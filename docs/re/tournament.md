# Offline tournament: notes (nothing patched yet)

Goal: a single-player tournament built on EXHIBITION singles vs CPU. build.py already runs
`tools/asmpatch_tour.py` if it exists (`apply(exe)`). Addresses are 1ST_READ.BIN, read from the disassembly
unless marked "log" (seen in the watch log of work/tour/r1, an EXHIBITION run with work/tour/exh.txt).

## Game state
- `*(0x0C1B3F00)` -> game struct at 0x0C1B3F04. +0 = mode, +1 = sub-state, +2 = step, +3 = previous
  sub-state, +13 = busy flag (the menu dispatcher skips its frame while it is set), +14 = tested before
  the match helpers run (non-zero skips them).
- `*(0x0C1B4004)` -> match struct at 0x0C1B4008. +0 = phase, +1 = step, +2 = frame countdown.
- Per-frame task 0x8C02F1D6 dispatches on mode:

| mode | handler | |
|---|---|---|
| 0 | 0x8C02F25A | boot |
| 1 | 0x8C03B92C | menus |
| 2 | 0x8C02F838 | match |
| 3 | 0x8C03DAB4 | not identified |
| 4 | 0x8C0158AC | not identified |

- Mode 1 sub-states (log): 7 = title / main menu, 0 = mode, speed and player select (steps 1-7),
  6 = court select; then mode 2, sub 0 -> 1.
- Mode 2 uses the table at 0x0C142E80, indexed by sub-state: 0 = 0x8C02F850 (init), 1 = 0x8C02F8A8 (play).
- Play runs the phase table at 0x0C142E8C, indexed by match +0: 0x8C02F946, 0x8C02FD44, 0x8C02FF08,
  0x8C030E68, 0x8C0310D2.

## Leaving a match
0x8C0310D8 tears the match down and returns to the court select: mode 1, sub 6, step 0, +4 = 1, +13 = 0.
Its only pointer reference is the literal at 0x8C02FDAC, used by 0x8C02FD0A when the countdown at match +2
runs out (0x8C0310D2, the phase 4 handler, sits right before it but jumps to 0x8C04BDE8 instead).

That literal is the obvious hook: a shim can look at the result, then pick the next opponent and court
(win) or go back to the title (loss), and call the original for everything else.

## Not known yet
- Where the winner is stored when 0x8C02FD0A runs (score bytes per player: see docs/status.md,
  P1 0x8C1B4240, P2 0x8C1B4480, stride 0x240).
- Whether 0x8C02FD0A is also reached from the pause menu's quit option.
- Where the CPU player's character and strength are set.
- Free space for the code: the network caves around 0x8C01A390-0x8C01A9BA are nearly full.
