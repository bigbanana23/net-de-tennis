# Status (2026-12-18)

## Done
- Toolchain: GD-ROM rebuild, SLW codec, PVR textures, SH-4 disasm/xref, Flycast Lua harness (FLYCAST_DIR env selects a Flycast copy).
- Executable text: ~830 strings translated (text/main.json); network dialogs checked in the emulator.
- Graphics pipeline: gfx/layout.json (real texture offsets/sizes/formats; tools/texmatch.py matches Flycast dumps from rend.DumpTextures=yes; tools/texlayout.py guesses the rest), tools/gfx.py per-texture editor, tools/gfxboxes.py lists glyph boxes. build.py updates the file-table check word (entry+8 = first u32 of the SLW).
- English graphics checked in-game: SELECT, OPTION1/OPTION2 (Game Options), ORG_CHAR, GAME (pause menu), WARN_MSG (health warning).
- English graphics previewed only: PERI, NETWK_A, NETWK_B, NETWK_0, SOFTKEY. gfx.py "orient" handles SOFTKEY's upside-down (flipv) and sideways (transverse) labels.
- Netcode spec: docs/re/protocol.md.
- Text positions: tools/msgpos.py (run by build.py) re-centers the 99 network dialog messages (table 0x8C142660, x per line was hand-centered for Japanese: 24 px full-width, 12 px ASCII) and moves the "NET File = " label. Lines that follow a name/ID (" is busy." etc.) lost their leading spaces; fixed-offset port/name lines (M0042, M0046, M0066) are padded so the inserted name lands right. Two- and three-line descriptions in SELECT (main menu, speed select) now center each line (the game draws the full 512/256 strip, so box + dx works). Checked in-game: dialogs, NET File screen, main menu, speed select.
- Not yet checked in-game (need the lobby server): dialogs that print a Capcom ID or handle (messages 20-22, 31, 59, 67, 79, 85) and the autoload line "The file in port A-1 / was autoloaded.".

## Running when the session stopped (background agents; their results may be partial)
- Lobby server and battle-link patch: server/capcomd.py, tools/asmpatch.py, tools/netlink_shim.s, tools/sh4asm.py (uncommitted). Uses work/flycast_net1 and work/flycast_net2; emulator registration test in work/net (reg*.txt routes, emu_net.py).
- Offline tournament: tools/asmpatch_tour.py (not written yet); work/flycast_tour, work/tour.

## Next
- Check PERI and the network screens in-game (network ones need dnsd + capcomd and a registration route). Menu input drops presses: use 60-frame waits.
- Optional graphics: TITLE logo, ねっとdeテニス logo in NETWK_B tex2, the yellow bar behind DRAMATIC BATTLE (NETWK_B tex1, lost when cleared), PLPARAM/PLSEL if any Japanese is left.
- Offline single-player tournament (asm patch).
- Text polish: check the ID/handle dialogs listed above with the server running, translator UNSURE list, VMU save names. (The '・' in "Yes・ No" is blanked in the font: done.)
- SLW compressor is about 5% larger than the original. That is fine (files grow on disc), but optimal parsing would shrink them.
