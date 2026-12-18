# Status (2026-12-18)

## Done
- Toolchain: GD-ROM rebuild, SLW codec, PVR textures, SH-4 disasm/xref, Flycast Lua harness (FLYCAST_DIR env selects a Flycast copy).
- Executable text: ~830 strings translated (text/main.json); network dialogs checked in the emulator.
- Graphics pipeline: gfx/layout.json (real texture offsets/sizes/formats; tools/texmatch.py matches Flycast dumps from rend.DumpTextures=yes; tools/texlayout.py guesses the rest), tools/gfx.py per-texture editor, tools/gfxboxes.py lists glyph boxes. build.py updates the file-table check word (entry+8 = first u32 of the SLW).
- English graphics: SELECT (checked in-game), OPTION1, OPTION2, ORG_CHAR, PERI (previewed only, not yet checked in-game).
- Netcode spec: docs/re/protocol.md.

## Running when the session stopped (background agents; their results may be partial)
- Lobby server and battle-link patch: server/capcomd.py, tools/asmpatch.py. Uses work/flycast_net1 and work/flycast_net2.
- Network UI graphics: gfx/edits/NETWK_A, NETWK_B, NETWK_0, SOFTKEY.json.

## Next
- Check every finished graphics archive in-game (routes: tools/routes/opt.txt, tour1.txt, tour2.txt). Menu input drops presses: use 60-frame waits.
- Remaining graphics: GAME (pause menu; the textures from 0x88000 need their layout fixed), WARN_MSG, TITLE logo (optional), PLPARAM/PLSEL if any Japanese is left.
- Offline single-player tournament (asm patch).
- Text polish: fragment positions, trailing-space rows, translator UNSURE list, VMU save names, and the visible '・' in "Yes・ No" (blank that glyph in the font).
- SLW compressor is about 5% larger than the original. That is fine (files grow on disc), but optimal parsing would shrink them.
