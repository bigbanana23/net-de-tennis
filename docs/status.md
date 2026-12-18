# Status

## Done
- Toolchain: GD-ROM rebuild (grows 1ST_READ in place), SLW codec (all 48 roundtrip), PVR twiddled textures, SH-4 disasm/xref, Flycast Lua harness.
- Executable text: 1423 strings catalogued, ~830 translated (text/main.json), relocation into freed space; network dialogs verified in emulator.

## In progress
- Graphics text (tools/gfx.py, gfx/edits/*.json). Menu textures are ARGB4444, archive = 512x512 twiddled tiles shown v-flipped; wide textures span adjacent tiles (sheet view joins them).
- Netcode RE → docs/re/protocol.md; then server/capcomd.py.

## Next
- Offline single-player tournament (asm patch).
- Text polish: fragment positions, trailing-space rows, translator UNSURE list, VMU save names.
- Dream Passport HTML/MESSAGE.INI (low priority).
