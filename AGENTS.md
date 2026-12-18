# Net de Tennis (Dreamcast, Capcom 2000) — English translation + server revival

Original disc: rom/orig.gdi (track03.bin = data, LBA base 45000). Never modify rom/.

## Commands
- Build: `python tools/build.py` → build/netdetennis_en.gdi (text from text/main.json, asm patches tools/asmpatch.py, graphics gfx/out/*.SLW, extra disc files assets/disc/*).
- Graphics: `python tools/gfx.py build` (gfx/edits/NAME.json → gfx/out/NAME.SLW); `python tools/gfx.py sheet NAME out.png --grid [--crop x,y,w,h --zoom N]`.
- Emulator: `python tools/emu.py GDI --out DIR --route tools/routes/X.txt --sheet` (Flycast in tools/flycast, Lua-driven); `--smoke` for boot check.
- Disassembly: `python tools/sh4.py dis ADDR N | refs 0x0C...` (1ST_READ at 0x8C010000; pointers use 0x0C mirror).
- Text batches: `python tools/batches.py split|check|merge|fit`.
- Server: `python server/dnsd.py --ip 127.0.0.1` (DNS for direct7.capcom.co.jp) + `server/` lobby (see docs/re/protocol.md).

## Rules
- Edit source with Edit/Write, not heredocs/sed (guard hook blocks it).
- `python -X utf8` for anything printing Japanese.
- Cold boot after code/graphics changes; close Flycast before building.

## Docs
- docs/status.md — progress / next steps. docs/decisions.md — rulings.
- docs/re/ — format and protocol notes. glossary.md — names/terms.
