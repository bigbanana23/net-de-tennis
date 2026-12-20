# Decisions

The user pre-approved all work ("full approval to do everything you can"). Where no ruling was given, these defaults were chosen:

- **Names**: the official romanizations where known (see glossary.md); no honorifics (さん dropped).
- **Graphics text**: everything translated except the title logo "ねっと de テニス" (kept as the game's brand art), the kana soft-keyboard glyphs (players may still type Japanese), and art that is already English (PRESS START, SPIN/POWER labels, country names).
- **One font per screen** (user ruling): English is never shrunk to fit the Japanese rectangle. Each screen uses one body font and size, and one title style. Where a label is too long, the sprite record in 1ST_READ is widened or moved to free texture space (gfx/edits "sprite" + tools/spritepatch.py). If that isn't possible (network cells packed into a 128x32 grid), the English is reworded shorter. Fonts used:
  - Menus (Game Options, Balloon/Button Config, Original Character, Save/Load): Segoe UI Bold 13. Titles in Arial Black 17, centred on their own width by an asm shim.
  - Network buttons and captions: Impact 14, titles Impact 16. This matches the game's own English art ("HERE COMES A NEW CHALLENGER"), so the original OPTION/EXIT/SEARCH art is redrawn in Impact too.
  - NETWORK menu: Arial Black 17, matching the original EXIT.
  - Network body text (lobby/room/genre descriptions, Terms, the plaza's HANDLE / NATIONAL RANK labels):
    Tahoma Bold 11 drawn as the font's own hinted 1-bit glyphs at 1:1 (gfx.py "pixel": true), white (labels
    gold) with a 1-px black drop shadow and no outline. Smoothed text cut to 1-bit alpha came out thin and
    uneven (user: hard to read); a full outline at this size fused neighbouring letters into dark smears.
    Registration/profile form labels use the same glyphs: NETWK_A tex2 Tahoma Bold 11 with a dark red
    (#830000) shadow like the original, tex3 Tahoma Bold 13 with a black shadow; "1 Mo." plain dark red.
    "yrs"/"ZIP" (11-13 px boxes) stay smoothed Arial Narrow: no bold pixel font fits.
- **Soft keyboard mode keys**: the FIND A PLAYER keyboard's one-cell 全/半 keys are labelled "F"/"H" (initials of the
  registration keyboard's Full/Half), since no word fits 13 px at the keyboard's font size.
- **Label alignment**: labels the game anchors at one edge are aligned to that edge: option rows left, Original Character rows right (against the colon). Everything else is centred.
- **Units dropped**: the "セット"/"ゲーム" unit sprites after the option values are blanked, not translated, because the value is shared between singular and plural ("1 Sets" would be wrong).
- **Yes/No**: the dialog splits on '・' and highlights fixed widths, so the strings are "Yes・  No  ". The '・' glyph is blanked in the font (tools/fontpatch.py).
- **Online play**: Capcom's server is emulated (server/). The original battle link was a modem call between the consoles (KDD). Flycast's modem only supports PPP, so the link is patched to run over the existing lobby TCP connection, with the server relaying the bytes (tools/asmpatch.py; see docs/re/protocol.md).
- **Offline tournament**: added as an asm patch (tools/asmpatch_tour.py, docs/re/tournament.md).
- **Half-width text everywhere** (user ruling 2026-12-20): no full-width letters or digits. The game's two
  ASCII -> full-width converters are plain copies now (asmpatch "Half-width text everywhere"; fixed x values
  in tools/msgpos.py FLOATS), the soft keyboard is full-width only on the kana pages, speech uses ASCII `~`
  (the font's half-width `~` was an overline: redrawn in tools/fontpatch.py). Still full-width on purpose:
  the icon glyphs ＃ ＄ ＜ ＞ ＾ ♪ ☆ (glossary.md), which are not text.
- **Soft keyboard start page**: text fields (handle, chat, comments) open on half-width ABC instead of
  full-width Hiragana (asmpatch "soft keyboard starts on ABC"); players can still switch to kana.
- **Screen headers on the blue circle rows** (NETWORK, GAME OPTIONS, BUTTON CONFIG, BALLOON SETTINGS,
  ORIGINAL CHARACTER, SAVE / LOAD, COURT/MODE/PLAYER/SPEED SELECT) are centred in the large circles
  (user): letters at screen y 51-66, circles at 44-75, so letters + 2 px shadow are exactly centred. The
  gfx "dy" differs per header (0, -1; NETWORK -6) because the textures place the text differently.
- **Lobby server address** (user): players put the server's IP or name, optionally ":port", in the
  registration form's phone field. It holds 62 characters, so IP and port need not be split over two
  fields. The e-mail field is not used: the form rejects an entry without '@'. A phone entry without a
  dot keeps the original host direct7.capcom.co.jp (for a DNS redirect).
- **Home page browser**: the Japanese Dream Passport 3 is replaced by the English Dream Passport 2 from
  Sonic Adventure 2 (dreamcast-talk.com thread t=14611; SG_DPLDR.BIN is identical in both). Sega's files
  are not in git: put the archive's 2_DP.BIN, DPETC, DPFONT and DPTEX in assets/dp_en/ (git-ignored).
  Our own DP2.INI (assets/disc) keeps the Japanese disc's start page, product page, user agent and
  bookmarks and uses the game's screensaver images instead of SA2's. The SA2 screensaver GIFs (DPSS) are
  not used. tools/dppatch.py replaces the save icon (grey "DREAM KEY") with a tennis ball (tools/dpicon.py).
  The dreamcast-talk builds with no screensaver / no VMU menu need a Google sign-in to download; the
  base build shows its memory-card screen first ("Press exit to continue").
