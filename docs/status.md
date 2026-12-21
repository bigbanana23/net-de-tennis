# Status (2026-12-20)

## Done
- Toolchain: GD-ROM rebuild, SLW codec, PVR textures, SH-4 disasm/xref, Flycast Lua harness (FLYCAST_DIR env selects a Flycast copy).
- Executable text: ~830 strings translated (text/main.json); network dialogs checked in the emulator.
- Graphics pipeline: gfx/layout.json (real texture offsets/sizes/formats; tools/texmatch.py matches Flycast dumps from rend.DumpTextures=yes; tools/texlayout.py guesses the rest), tools/gfx.py per-texture editor, tools/gfxboxes.py lists glyph boxes. build.py updates the file-table check word (entry+8 = first u32 of the SLW).
- English graphics checked in-game: SELECT, OPTION1/OPTION2 (Game Options, Balloon Settings, Button Config), ORG_CHAR (main, Appearance, Abilities), PERI (Save/Load), GAME (pause menu), WARN_MSG (health warning, text block centred vertically: 56/57 px margins), and the offline network screens (CAPCOM menu, registration form, soft keyboard, NET File; route tools/routes/netgfx.txt).
- Uniform fonts per screen (docs/decisions.md "One font per screen"): `gfx.py build` reports no squeezed labels except DRAMATIC BATTLE and one lobby description line (0.99), plus the tiny form units "yrs"/"ZIP" (NETWK_A tex2, 0.98/0.90).
- Sprite tools:
  - tools/spritelog.py: debug build `build.py --spritelog` logs every sprite draw. `spritelog.py DUMPDIR PREFIX` lists texture id, UV rectangle, screen position and caller. Routes dump the log with `dump` lines; see tools/routes/log_*.txt.
  - tools/spritemap.py: draws the logged rectangles over a texture, showing free space.
  - tools/spritetab.py: finds the menu byte records (u,v,w,h[,x,y] in 2 px units) in 1ST_READ.
  - gfx/edits "sprite" entries: widen or move a label. tools/spritepatch.py (run by build.py) writes the new record.
  - asm shim at 0x8C01A880: centres menu titles (y = 40) on their own width.
- Texture formats fixed in gfx/layout.json: NETWK_A tex0, NETWK_B tex0 and SOFTKEY tex0 are opaque 565, and NETWK_A tex2 is 1555 (the guesses were wrong, which garbled edited pixels in-game). New clear modes in gfx.py: rows_r, rows_lr, rowmode.
- English graphics previewed only (need the lobby): NETWK_B lobby/status/genre screens, NETWK_0 NETWORK menu (a save prompt covers it in the route), SOFTKEY INFO header. These sprites' widths are assumed from the 128x32 grid. The REMATCH rect [32,148,72,24] and the CO-OP DOUBLES rect are wider than the Japanese ink, so check them for clipping once the lobby is reachable. gfx.py "orient" handles SOFTKEY's upside-down (flipv) and sideways (transverse) labels.
- Netcode spec: docs/re/protocol.md.
- Game Options polish (checked in-game, route tools/routes/optsel.txt): the A/B button icons beside Press/Done are no longer clipped. "(vs CPU)" / "(vs PLAYER)" now have a space (pixels shifted, record widened to 136). The Sets/Games number is centred between the arrows (asm: float 0x8C03E3B8 384 -> 418, because the unit sprite is blank).
- 1555 textures (network buttons and captions): outline styles now default to `crisp`. The outline and shadow are built pixel-exact from the thresholded fill, so 1-bit alpha no longer leaves ragged edges and stray pixels (gfx.py crisp_outline). Checked in-game: AGREE/DISAGREE, REGISTER, NEXT PAGE.
- Original Character default names are ASCII "EDIT1"/"EDIT2" in the exe. With an empty VMU they draw half-width, the same as typed names. A full-width default can only come from a VMU save made by the Japanese disc.
- Text positions: tools/msgpos.py (run by build.py) re-centers the 99 network dialog messages (table 0x8C142660, x per line was hand-centered for Japanese: 24 px full-width, 12 px ASCII) and moves the "NET File = " label. Lines that follow a name/ID (" is busy." etc.) lost their leading spaces; fixed-offset port/name lines (M0042, M0046, M0066) are padded so the inserted name lands right. Two- and three-line descriptions in SELECT (main menu, speed select) now center each line (the game draws the full 512/256 strip, so box + dx works). Checked in-game: dialogs, NET File screen, main menu, speed select.
- Not yet checked in-game (need the lobby server): dialogs that print a Capcom ID or handle (messages 20-22, 31, 59, 67, 79, 85) and the autoload line "The file in port A-1 / was autoloaded.".

## Netplay (2026-12-19): working end to end in Flycast
- server/capcomd.py + battle-link patch (tools/asmpatch.py, tools/netlink_shim.s, tools/sh4asm.py; uncommitted) work:
  new registration, CONTINUE login, plaza menu, room list / rooms / board download, OPEN BATTLE (7502) matchmaking,
  match setup (6601-6604, 7701, 6701, 6702, 6606/6703), player/court select, and the match itself: two Flycast
  instances played a synchronized singles match for 110 s with the battle bytes relayed over the lobby socket
  (PING/PONG/START, REDY/OK/START, then 20-byte input records).
- AUTO MATCH in a room (7501) is answered with 6501 (fixed this session; untested in-game).
- **Always test with our own DNS.** Flycast's built-in DNS sends direct7.capcom.co.jp to a public third-party
  revival server (45.79.32.243). tools/emu.py now passes network:DNS=172.29.208.1 by default (NDT_DNS or --cfg
  network:DNS=... to change). On 2026-12-20 one test run without it logged two TEST11 consoles in there.
- Two-console runs: `work/net/pair.sh NAME routeA routeB`, routes from `work/net/mkchal.py`. Run state_a/state_b
  once per build (they `save 1` at the call-charge prompt); the other routes `load 1` and skip 75 s of boot.
- How to test (work/net): DNS `python server/dnsd.py --ip 172.29.208.1 --listen 172.29.208.1`, server
  `python server/capcomd.py --listen 172.29.208.1`, emulators `FLYCAST_DIR=work/flycast_netN python tools/emu.py
  build/netdetennis_en.gdi --route work/net/ROUTE --cfg network:DNS=172.29.208.1`. Routes: lobby2.txt (new registration
  -> room; blank card), cont2.txt / login1.txt (CONTINUE -> plaza menu), match1.txt + match1b.txt (OPEN BATTLE match,
  run on net1 and net2 at the same time). 172.29.208.1 is this PC's Hyper-V adapter address.
- Emulator pitfalls found:
  - Flycast must exit cleanly (tools/emu.py now sends WM_CLOSE; the Lua script goes idle after its exit request).
    A kill loses the buffered VMU writes (NET File saved without its FAT -> "Could not load properly") and the flash
    (dc_nvmem.bin), so the console ID changes on every boot -> "This is not the console you registered with".
    tools/vmu.py lists/extracts VMU files and `fixfat` repairs such a card.
  - Two instances on one PC: the game's DNS query uses the same UDP source port (1841) when both run the same route
    frame-for-frame; Flycast maps it to the host port, so the second instance can't resolve the lobby host. The second
    route starts with an extra `wait 97` (match1b.txt / login1b.txt). Not an issue for players on separate machines.
- **Full match cycle works (2026-12-19)**: match -> RESULTS (WIN/LOSE, totals, REMATCH / END BATTLE, English) ->
  teardown -> "Connecting to Capcom server..." -> post-battle login (6103/7103/610A/710A -> 6F01) -> plaza menu.
  Needed: the mode-11 teardown shim (tools/netlink_shim.s `mode11`, protocol.md §5.2 step 6); without it the redial
  hung on an empty box. The server now counts 710A p3 = win, p2 = loss, p4 = draw (p0 = 0 finished, 3 aborted);
  work/net/fixusers.py recounts users.json from the stored results.
- Matches in the emulator test: play is deterministic (auto-serve; route presses and an idle player change nothing),
  the server always holds serve, so the set reaches 6-6 and the tiebreak never ends. The net set starts at 3-3
  (1 set of 6 games). Score per player record (P1 0x8C1B4240, P2 0x8C1B4480, stride 0x240): +4 points in the game,
  +5 own games, +0xA own-games copy, +0xE opponent games. To end a test match, poke at round 36 on both consoles:
  `python work/net/mkmatch2.py 140 3 --idle2 --poke=36:0x8C1B4245=5,0x8C1B424A=5,0x8C1B448E=5` -> match4.txt /
  match4b.txt (P1 wins at about round 63; player 2 presses A again from round 70).
- capcomd `--rules B128,B130` sends 6406 (accepted), but those settings bytes are not the set/game count; off by default.
- Fixed this session: player-select countdown (M0955 is the ASCII->full-width table, now kept original; shows
  "Left 19. 65 sec"); "Welcome back, !" after a battle (handle loaded at 7106).
- PLAYER1 on the results screen is the caller (role 0) on both consoles.
- **REMATCH works (2026-12-19)**: both pick REMATCH -> player select -> court select -> second match, in step on both
  consoles. Needed a server fix: 6701 must send role 1 (caller) / 2 (answerer); the game stores p0-1, and the old
  0/1 left the answerer at 0xFF, so it never saw the caller's choice and the caller started the rematch alone.
  Test: `python work/net/mkmatch2.py 100 3 --idle2 --rematch=58 --poke=36:0x8C1B4245=5,0x8C1B424A=5,0x8C1B448E=5`
  -> rematch.txt / rematchb.txt. `capcomd.py --relay-dump DIR` saves each side's battle stream;
  work/net/relayparse.py lists seq breaks and button changes; work/net/rmrings.py shows the link counters and rings.
- Not yet tested: AUTO MATCH, FIND A PLAYER challenges (7505/6506), chat, the register-opponent prompt (mode 13;
  skipped here?), the "Rematch was declined." dialog (M0678).
- **Rematch declined works (2026-12-19)**: P2 picks END BATTLE while P1 waits on REMATCH. P1's buttons switch to
  END BATTLE by themselves, then both tear down, redial and reach the plaza menu, and 710A records the win/loss.
  M0678 did not appear on this path (shots every 20 frames). Test: `python work/net/mkmatch2.py 75 3 --idle2
  --rematch=58 --decline=65 --poke=36:0x8C1B4245=5,0x8C1B424A=5,0x8C1B448E=5` -> decline.txt / declineb.txt.
- Emulator pitfall: when the display sleeps, Flycast shots come out black and runs desync or hang. Wake the
  display before a test.
- Fixed: side select showed "NDOM" on the HERE COMES A NEW CHALLENGER screen. The RANDOM sprite covers only
  NETWK_B tex1 x 176-256 (where ランダム was); the label now draws in [176,115,80,28], level with 1P/2P SIDE.
  Checked in-game (routes work/net/side1*.txt = match4 + side-select shots; sideq*.txt stop right after them).
- Checked in-game: REMATCH / END BATTLE on the results screen are not clipped.
- Network body text restyled (2026-12-19): the 10 px descriptions (NETWK_B tex1/tex4) and Terms lines (NETWK_A tex1)
  were outlined and smeared in-game; now crisp white with a 1-px drop shadow (decisions.md). Checked in-game: room,
  FIND A PLAYER, Terms. Font audit: buttons/captions Impact 14/16 throughout, body text 10 px throughout.
- FIND A PLAYER soft keyboard: its mode keys are a second set in SOFTKEY tex0's top row (16-px cells, upside-down),
  separate from the registration keyboard's tex1 labels. Now F / H / Hira / Kata / ABC / abc (one-cell keys get
  the initials: no word fits 13 px at the keyboard's size-7 font). Checked in-game (work/net/find1b.txt, shot f3).
- Plaza menu "NATIONAL RANK 15 of 0": 6204 is two u16s (place, player count), the server sent one u32. Fixed in
  capcomd (count = registered users). Checked in-game: "NATIONAL RANK 1 of 16" (work/net/login1.txt, shot c4).
  That run left a stuck Flycast again (one thread, survives Stop-Process), but this time it held no UDP 1841/1857
  socket.
- Emulator pitfall (2026-12-19): every Flycast run now ends as a stuck process (one thread, "no running instance"
  to taskkill, can't be stopped) that keeps its sockets. A stuck run holding the game's DNS source port (1841,
  1857 seen) eats the DNS replies of later runs, which then hang on "Dialing...". Reboot to clear them.
- Offline tournament: tools/asmpatch_tour.py (not written yet); work/flycast_tour, work/tour.
- VMU save names in English (2026-12-19): the save file header (built at 0x8C01430A) now reads
  "NetdeTennis Save" (16-byte VMU description, asmpatch "vmu:") / "Net de Tennis Save Data" (M1411), and the NET File
  "CAP-NET_NET File" / "Capcom Network File" (M1412). All space-padded: the game copies a fixed 16/32 bytes. Only the
  header builder reads these strings (no compare on load). Checked in-game: saved to A1, tools/vmu.py shows the header.
  The NET File header is not checked yet (needs a new registration).
- Netplay tests blocked this session: the stuck Flycasts still hold UDP 1841/1857, and the IP-literal disc
  (work/net/ipgdi.py) also hangs at "Dialing...". Offline runs also leave a stuck process now. Reboot first.

## Next
- **Netplay text readability (user request), done 2026-12-19**: all network body text (NETWK_B
  tex1/tex4 descriptions, HANDLE / NATIONAL RANK, NETWK_A Terms, registration form labels NETWK_A tex2/tex3)
  is now Tahoma Bold in hinted 1-bit glyphs (gfx.py "pixel": true, decisions.md). Checked in-game: Terms
  (tools/routes/terms.txt), plaza menu (work/net/login1.txt, c4), registration form page 1
  (tools/routes/netgfx.txt with the default Flycast; blank card). Form page 2 (Name/Age/Address/Job, direct
  mail) and the billing screens use the same labels but were only previewed. "In the same Battle Room," became
  "In your Battle Room," to fit its 140-px box. Estimated Charges (Arial Bold 12 outlined) reads fine in-game;
  it now shows "0 yen/ 2,000 yen" (M0117 was "Y").
- **AUTO MATCH works (2026-12-20)**: Room 1-1 -> AUTO MATCH on both consoles -> 6501 -> player select
  (1P + 2P) -> court select -> synchronized singles match. Needed a server fix: in-room matches take their
  setup only from 6406 (the game skips its genre defaults in state 13 / auto match), so capcomd now always
  sends 6406 with the genre defaults (protocol.md 6406). Before, player select showed no 2P and its timer
  ran below zero. Routes: `python work/net/mkauto.py 30` -> auto1.txt / auto1b.txt. work/net/ramdiff4.py
  diffs RAM between two runs of two consoles each (keeps only consistent differences).
- **Server user store is SQLite (2026-12-20)**: server/userdb.py (tables users, results; every 710A
  result kept, aborted ones with outcome NULL). capcomd `--db server/data/capcom.db`; the first run imported
  server/data/users.json (16 users, results, W/L/D intact). CLI: `python server/userdb.py list | show UID |
  recount` (replaces work/net/fixusers.py). Rank = 1 + users with more wins. Live: login, room list, rooms OK
  (capcomd12.log, server started 2026-12-20 08:53). A full match could not run (stuck Flycasts, reboot
  needed), so results were tested with a scripted client against a scratch server
  (register -> login -> 6204 rank -> 710A win counted, 710A aborted stored but not counted).
- **Room header "nP"** (checked in-game): it kept the count from the room list; room_update() now also
  sends 6403 to the players inside the room. Two consoles in Room 1-1 both show "2P".
- **Soft keyboard** (checked in-game on the registration form): opens on half-width ABC (asmpatch, see
  decisions.md); keyboard state *(0x0C23A2E0), +75 = page. "Backspace" redrawn in the keyboard's Arial Bold 7.
  Cursor map (chat keyboard): starts on the mode row; up from it wraps to the button row (Conv/Space,
  OK/Enter, Delete, Backspace); down from the last letter row wraps to the mode row; right skips OK/Enter while
  the line is empty. Room chat not sent yet: mkchat.py STEPS updated for this map, not rerun.
- **English Dream Passport** (checked in-game, decisions.md "Home page browser"): HOME PAGE -> memory-card
  screen (English) -> B, exit -> start page -> the home page link dials and loads tennis.dricas.ne.jp, which
  now redirects to a DreamPipe page (dreampipe.net/Games/netdetennis, "DOWNLOAD CAPCOM KEY"). Route
  work/net/mkbrowser.py -> browser.txt (needs a console with a NET File: flycast_net1/2). gdrom.py can now
  add new files to existing directories (sorted records; fails if a directory sector would overflow).
  The tennis-ball save icon (tools/dpicon.py) is not checked in-game yet: the browser has not saved a
  DREAMKEY file in a test run.
- **Screen headers centred in the large circles** (decisions.md): all ten measured in-game, identical
  position. gfx.py "dy" now moves the whole drawing
  box (before, a negative dy was clamped to 0 when the text filled its box, so it did nothing).
- **Server address from the registration form (2026-12-20, working in Flycast)**: asmpatch
  "server address" + tools/server_addr.s replace the gethostbyname call in tcp_connect (0x8C01A1CC, host
  direct7.capcom.co.jp). Enter "host" or "host:port" (IP or name, needs a dot; port default 8888) in the
  phone field (save+0, max 62 chars on the form). A phone number doesn't match, so the default host is
  used as before. A dotted IP skips DNS (fake hostent), so players need no DNS redirect (dnsd.py).
  Checked in Flycast up to login: new registration with IP:port and dead DNS, CONTINUE from that card,
  name:port through DNS, and the default host. The routes poke the field: typing the address on the soft
  keyboard is not tested. The e-mail field is no use: the form rejects it without '@'. Form field lengths: kbd_open
  0x8C02B0DC(x, y, text, max_len, type); the registration rows are at 0x8C016FF6.
  The debug probe (NDT_NETDEBUG) moved to the dead raw-modem open 0x8C01A390. Its buffer is now
  0x8C01A860 (was 0x8C01A900).
- Emulator: browser runs and timed-out runs leave stuck Flycasts too (this session: 15016 net1, 7508
  tools/flycast, 4180 net2, 28772 flycast_tour). A new run in a Flycast folder that has a stuck instance hangs
  without a single shot. No reboot needed: copy flycast.exe, emu.cfg and data/dc_nvmem.bin to a new folder
  and point FLYCAST_DIR at it (seven such copies ran in parallel without trouble). End routes with
  `wait 30` + `exit`: an exit request right after a shot can get lost, and the run then idles until its timeout.
- **Chat and challenges work (2026-12-20)**, checked with two consoles in Room 1-1: chat both ways; chat log with L; FIND A
  PLAYER -> HERE COMES A NEW CHALLENGER -> ACCEPT -> synchronized match; DECLINE -> "Match was declined.";
  challenged player drops out with the popup open -> "193994 is busy. Please try again later." (capcomd
  now answers 6505 = 2; before, the challenger waited forever). Challenger gone before the other accepts ->
  6704 -> "Opponent disconnected." -> plaza menu (chgone). Challenge from the plaza menu (SELECT A GENRE screen first)
  (chplz): accepted in the room list -> on court; accepted on the plaza menu -> court select, where the test ended.
  Open: when the opponent's link drops at the court select, the other console showed no message for the
  6 s that were watched. Check whether it times out.
- **Half-width text everywhere (2026-12-20, decisions.md)**: checked in-game: FIND A PLAYER, PLAYER STATUS,
  popup and side-select timers, player-select "Left 18.41 sec", "... is busy." dialog, keyboard after a kana
  excursion, CAPCOM INFO lines. Not seen in-game: the timer at 0x8C028FF8 and the dialogs with "Capcom ID:" + ID
  (x 344, messages 20/21/31/59), in-match speech with the new "~".
- Still open in netplay: the mode-13 register-opponent prompt (string M0070 "さん" is the
  honorific after a name, blank in English on purpose).
- Check the lobby graphics in-game (NETWK_B buttons, status, genre, CAPCOM INFO header): the lobby
  is reachable now (routes above). Run the spritelog build through it to get the exact sprite rectangles. Menu input
  drops presses: use 60-90-frame waits.
- Optional graphics: TITLE logo, ねっとdeテニス logo in NETWK_B tex2, the yellow bar behind DRAMATIC BATTLE (NETWK_B tex1, lost when cleared), PLPARAM/PLSEL if any Japanese is left.
- TOURNAMENT (sixth main-menu entry, 16-player knockout vs CPU): works in the emulator: bracket screen, a new
  court each round, CHAMPION / knock-out to the title. Match results were forced by pokes. The other matches are
  weighted by a duel of the characters' radar stats (checked in-game 2026-12-20, routes work/tour/par.py full r1-r4 lose;
  run br1 first and copy its state 3 from work/flycast_tour to work/flycast_tour2). No court choice: HARD, LAWN, CLAY,
  CARPET by round, the bracket shows over the select screens' scrolling logos instead. The title gives a random netplay
  unlock the player lacks (Melody, dog, racket types, hidden colors, balloon faces). Checked in-game (work/tour/mkcourt.py).
  SAVE / LOAD keeps the unlock (work/tour/mksave.py -> c_save: saved to A-1, bytes cleared in RAM, LOAD brings
  them back). Original character as the player: works to CHAMPION (work/tour/mkoc.py oc5, 2026-12-20). Left: real
  hardware. Details: docs/re/tournament.md.
- **v1.0b published (2026-12-20)**: github.com/bigbanana23/Net-De-Tennis, tag v1.0b. Release assets built in
  work/release (xdelta3 of track03 incl. Dream Passport, made with work/xdelta; server zip). gfx/out is no longer
  tracked (stripped from history; build.py rebuilds it and extracts work/disc on a fresh clone).
- **Release check (2026-12-20, build after 08d3b37)**: clean build; boot; tournament routes c_full, c_lose, c_exh,
  c_r4m, c_save; online challenge -> accept -> court select -> synchronized match on two consoles (pair.sh racc,
  chacc_a/b). Leftover Japanese in text/main.json is intentional: kana input tables, the name filter's word list
  (must match Japanese input), an unused PostPet news blurb (M0006-M0021) and junk bytes. Not done: a patch
  format for players (no packaging tool yet); the build carries Sega's Dream Passport files from assets/dp_en.
- tools/emu.py: fixed a stale ack.txt race that made later screenshots of a run late (seen when four ran at once).
- Text polish: check the ID/handle dialogs listed above with the server running. (The translator UNSURE notes
  were only in agent reports and were not kept. VMU save names: done.) (The '・' in "Yes・ No" is blanked in the font: done.)
- SLW compressor is about 5% larger than the original. That is fine (files grow on disc), but optimal parsing would shrink them.
