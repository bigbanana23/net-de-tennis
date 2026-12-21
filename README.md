# Net de Tennis — English translation and online revival (Dreamcast)

A fan translation of Capcom's *Net de Tennis* (Dreamcast, 2000, Japan only), with a replacement
for Capcom's long-gone lobby server so the game can be played online again.

**Version 1.0b**

## Features
- Menus, dialogs, network screens and graphics text translated into English.
- Online play: registration, plazas, rooms, chat, boards, matchmaking and full online matches,
  served by `server/capcomd.py`. The original modem-to-modem battle link runs over the lobby
  TCP connection, with the server relaying the bytes, so it works in emulators and on broadband.
- Choose your server in the game: type the server's host name or IP (optionally `host:port`) in the
  registration form's phone-number field. A normal phone number keeps `direct7.capcom.co.jp`, which you
  can redirect with your own DNS (`server/dnsd.py`).
- New offline **TOURNAMENT** mode: a 16-player knockout with a bracket screen and a different court each
  round. Winning it unlocks one of the netplay rewards.
- English web browser: Dream Passport 2 from Sonic Adventure 2 replaces the Japanese browser.

## Applying the patch
You need your own dump of the Japanese disc, *Net de Tennis v1.004 (2000)(Capcom)(JP)[!]* (GDI).

| File | SHA-1 |
|---|---|
| track01.bin | `b68d4d79829ac64a741b25885eacbe0f35300446` |
| track02.raw | `e12b9ae5ebc79b7da5271bce29df450671ce5d93` |
| track03.bin (original) | `fe39e3a36cb0c90cc1d002dddfe42e0990fdda4a` |
| track03.bin (patched) | `61d1517ad5ce8bb35b9544cadde21216c52704ce` |

1. Download `netdetennis_en_track03.xdelta` from the Releases page.
2. Apply the patch to track03.bin with xdelta3 (or a front end such as Delta Patcher):
   `xdelta3 -d -s track03.bin netdetennis_en_track03.xdelta track03_en.bin`
3. Put track03_en.bin, renamed to track03.bin, next to the original track01.bin and track02.raw,
   and load the original .gdi file. Tracks 1 and 2 are unchanged.

## Playing online
Run the server (Python 3, standard library only; the release has `capcomd.py`, `userdb.py` and `dnsd.py`: keep them in
one folder, then run `python capcomd.py` there) on a machine the consoles or emulators can reach:

    python server/capcomd.py --listen 0.0.0.0            # lobby, TCP port 8888

Then, when you register in the game's network menu, put the server's address in the **phone number**
field, for example `192.168.1.20` or `tennis.example.org:8888`. Users and results are kept in
`data/capcom.db` beside the scripts (`python userdb.py list|show UID|recount`).

If you'd rather redirect the original host name, run the DNS server as well and point the console's
DNS at it:

    python server/dnsd.py --ip SERVER_IP                  # answers direct7.capcom.co.jp

Tested in Flycast, not yet on real hardware. Protocol notes: `docs/re/protocol.md`.

## Building from source
Requires Windows (the graphics text is drawn with Windows system fonts), Python 3 with Pillow and numpy.

1. Put the original disc's track01.bin, track02.raw and track03.bin in `rom/`.
2. Optional, for the English browser: put Sonic Adventure 2's Dream Passport 2 files `2_DP.BIN`,
   `DPETC`, `DPFONT` and `DPTEX` in `assets/dp_en/` (see docs/decisions.md, "Home page browser").
3. Run `python tools/build.py`. The first build extracts the disc to `work/disc` and builds the
   graphics into `gfx/out`. The result is `build/netdetennis_en.gdi`.

Docs: `docs/status.md` (progress), `docs/decisions.md` (rulings), `docs/re/` (formats and protocol),
`glossary.md` (names and terms).

## Legal
This is an unofficial fan project, not affiliated with Capcom or Sega. The repository contains no
game data: you need your own copy of the game. Net de Tennis © Capcom. Dream Passport © Sega.
