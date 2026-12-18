# Decisions

The user pre-approved all work ("full approval to do everything you can"). Where no ruling was given, these defaults were chosen:

- **Names**: the official romanizations where known (see glossary.md); no honorifics (さん dropped).
- **Graphics text**: everything translated except the title logo "ねっと de テニス" (kept as the game's brand art), the kana soft-keyboard glyphs (players may still type Japanese), and art that is already English (PRESS START, SPIN/POWER labels, country names).
- **Label fitting**: English is drawn inside the original label's rectangle, because the game draws each label with its own exact UV rectangle. Labels the game anchors at their left edge (option rows) are left-aligned. Everything else is centred.
- **Units dropped**: the "セット"/"ゲーム" unit sprites after the option values are blanked, not translated, because the value is shared between singular and plural ("1 Sets" would be wrong).
- **Yes/No**: the dialog splits on '・' and highlights fixed widths, so the strings are "Yes・  No  ". The '・' glyph is blanked in the font (tools/fontpatch.py).
- **Online play**: Capcom's server is emulated (server/). The original battle link was a modem call between the consoles (KDD). Flycast's modem only supports PPP, so the link is patched to run over the existing lobby TCP connection, with the server relaying the bytes (tools/asmpatch.py; see docs/re/protocol.md).
- **Offline tournament**: added as an asm patch (tools/asmpatch_tour.py, docs/re/tournament.md).
