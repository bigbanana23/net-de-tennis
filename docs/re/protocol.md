# Net de Tennis network protocol (reverse-engineered)

Source: 1ST_READ.BIN (loaded at 0x8C010000; code uses 0x0C mirror pointers). All addresses below are
8C-based code addresses unless written 0x0C…. "obj" = `*(0x0C2398DC)`, the net/global work struct.
"save" = the NET save struct at 0x0C2372DC. Scratch tools: `work/re_net/dz.py` (annotated disasm),
`work/re_net/cg.py` (call/command summary), `work/re_net/all.txt` (full annotated listing).

Confidence marks: **[sure]** read from code; **[likely]** strong inference; **[?]** guess / unverified.

---------------------------------------------------------------------------------------------------

## 0. Transport

* Lobby link: PPP over the modem (dial-up), then one TCP connection.
  * Host: `direct7.capcom.co.jp` port **8888** (or `zero.eng.capcom.co.jp` when obj+12 ≠ 0 = debug server).
    `tcp_connect` 0x8C01A13E (socket 0x0C0F1BC4, gethostbyname, connect 0x0C0F0E18). Socket fd at **obj+0x570**.
  * PPP: config built by 0x8C019C1C (dial script `dial"%t"` 0x8C10BFE4, modem init scripts 0x8C10BEC0 / 0x8C10BF52
    chosen by obj+12/obj+20, MTU 1500). Number: 0x8C019CF4 — `"2000"` (debug) or `"186005363011102"`
    (186 = send caller ID; KDD access number); obj+0x4C0 = sprintf("%02X"×6, obj+0x4B8) = PPP user (the console's
    6-byte individual ID in hex); obj+0x4DE = "" (password). Redial list: three 42-byte entries at obj+0x4F2
    (index obj[0x55A4], retries obj[0x55A5]), comma-split by 0x8C019D94/0x8C019E78 into obj+0x3F4.
  * PPP up/down: 0x8C019F28 (connect: 0x0C0EF298, 0x0C0F0070, 0x0C0EFED0, 0x0C0F0104; status 0x0C0F012E).
    Teardown state machine 0x8C01A218 (per-frame, step in word obj+0): step0 close TCP socket (if obj+10 & 0x20),
    wait 60 f; step1 PPP disconnect 0x0C0F011C(0) (if obj+10 & 4), wait 100 f; step2 poll 0x0C0F012E until down,
    0x0C0F0680, 0x0C15A432(0), 0x0C0F007A; step3 done. If obj+10 & 0x4000 ("raw modem" mode) it only closes the
    modem (0x0C0EF2E8) and jumps to step 3.
* Battle link: **not TCP** — the game drops PPP and the two consoles call each other directly with the modem
  (one dials the other's phone number, the other answers). See §4.

### 0.1 Packet framing **[sure]**

Both directions use the same framing:

```
byte 0  cmd_hi
byte 1  len      total packet length INCLUDING this 3-byte header (1 byte, so max 255)
byte 2  cmd_lo
byte 3… payload (len-3 bytes)
```

cmd = (cmd_hi<<8)|cmd_lo. Client requests are 0x7xyy (and 0x5E01), server messages 0x6xyy (and 0x5F01).
Convention: request 0x7xyy ↔ reply/ prompt 0x6xyy with the same xyy.
Requests are built in 0x0C239BE0 and sent with one `send` (0x0C0F1A90); a debug label is copied to 0x0C239EE0.
Multi-byte integers in payloads are **little-endian** unless noted (one field in 710A is big-endian).
Strings are length-prefixed `[n][n bytes]`, no NUL, Shift-JIS. Some private strings are obfuscated by
adding **53 (0x35)** to every byte ("+53" below); the server subtracts 53.

### 0.2 Receive path **[sure]**

* `net_poll` 0x8C01C5F4: `select(fd+1, {fd}, 0, 0, &{0,0})` (zero timeout); if readable calls `net_recv_pkt`
  and returns 1, else 0. Called once per frame by the active state.
* `net_recv_pkt` 0x8C01C48E: `recv` 1 byte at a time: b0, b1(len), b2, then len-3 payload bytes into
  **0x0C239D60** (cleared 384 bytes first). Stores cmd in caller's *r4. Built-in handling (never seen by states):

| cmd | action |
|---|---|
| 5F01 | keepalive ping: obj[0x3E4C]++, immediately reply **5E01** (len 3) |
| 6704 | 0x8C01CEC6: obj[0x3E2B]=p0, obj[0x3E2A]++ → "opponent cancelled / match aborted" flag (state 19/20 go to abort path) **[likely]** |
| 6F03 | obj[0x3E4D]=1 → main loop forces error state 0xFF (server kick / disconnect message) |
| 6C01, 6C02, 6D01–6D06 | routed to `h_generic` 0x8C022560 (board download, §2.6) |

* Common fallback for an unexpected cmd in almost every state: 0x8C01C858:
  * 6506 (challenge from another user) → parse (0x8C01C6A0) and auto-answer **7506 p6=2** (busy).
  * 6801 (private message from user) → parse (0x8C01C7B0) and auto-answer **7802 p6=2**.
  * anything else: ignored.
* States that may accept challenges use 0x8C01CA14 instead: if a window is open (`*(0x0C23A060)` and obj[0x5585]
  and window[4]==4) → 0x8C01C858 (auto-refuse); else parse 6506 and set obj[0x3B49]=1 → challenge popup
  (0x0C022958) on following frames.

---------------------------------------------------------------------------------------------------

## 1. Client → server requests

All lengths are total packet length. "uid" = 6-byte Capcom/user ID from save+0x732 (0x0C237A0E).

| cmd | builder | len | payload | debug label | sent when |
|---|---|---|---|---|---|
| 5E01 | 0x8C01E03A | 3 | – | | answer to 5F01 keepalive |
| 7001 | 0x8C01CF84 | 4 | p0=1 | | plaza menu item 0 → open room list (state 11) |
| 7004 | 0x8C01D01A | 4 | p0=1 | ROOM SUU PLEASE! | after 6001 ok / after 6302 |
| 7005 | 0x8C01CFB6 | 4 | p0=plaza 1..3 (obj[0x3E5B]+1) | | enter plaza (state 8, plaza switch L/R) |
| 7007 | 0x8C01CFEA | 3 | – | | leave plaza / room list / cancel |
| 7101 | 0x8C01D07C | 57 | p0-5 = console individual ID (obj+0x4B8); p6-53 = 48 bytes obj+0x320 = the user's e-mail address, NUL-padded (seen in Flycast) | IndividualID SEND | on 6101 |
| 7102 | 0x8C01D0DC | 4 | p0 = 7 (game code) | GAME CODE SEND | on 6102 |
| 7103 | 0x8C01D11C | 17 | p0-13 = battle code obj+0x3CF8 (14 B), or `"**************"` if obj[0x3CF8]==0 | BATTLE CODE SEND | on 6103 (re-login after a battle) |
| 7106 | 0x8C01D1A4 | 10 | p0-5 uid, p6 = '%' (mode 1/3) or '#' (mode 2); mode 0 (new registration): p0-6 = `"*******"` | USER ID SEND | on 6106 |
| 7107 | 0x8C01D218 | 4+n | [n][handle save+0x720] | USER HANDLE SEND | on 6107 |
| 7108 | 0x8C01D2A8 | 4+n | [n][mail save+0x80] | (mail) | on 6108 |
| 7109 | 0x8C01D304 | 4+n | [n][phone save+0, **+53**] | (tel) | on 6109 |
| 710A | 0x8C01D566 | 24 | battle result, see §1.1 | BATTLE DATA SEND | on 610A (state 2) |
| 710C | 0x8C01D3A4 | var | p0=save[0x74F], p1=obj[0x4F0], p2=save[0x74E], p3=obj[0x4F1], then [n1][save+0x1C0 +53], [n2][strcat(save+0x100, save+0x10A) +53], [n3][save+0x180 +53] (profile: name/address/… **[?]** exact meaning) | USER PROFILE SEND | on 610C |
| 710D | 0x8C01D504 | 254 | p0=0xFA, p1..p250 = obj+0x3D06 (game params, filled by 0x0C01BFBC) | GAME PARAM SEND | on 610D |
| 710E | 0x8C01E06A | 5 | p0=1, p1 = number of bytes 0x0C1B3F04[124],[125] that are ≠0xFF **[?] local player count** | | after the 5th 620A (end of login) |
| 7202 | 0x8C01D838 | 9 | uid | | rank request (after 6207) |
| 7203 | 0x8C01D8F4 | 9 | uid | | win/lose request (after 6204) |
| 7204 | 0x8C01D880 | 9 | uid | | ranking request (after 6202) |
| 7205 | 0x8C01D93C | 9 | uid | | message request (after 6203) |
| 7206 | 0x8C01D7B0 | 9 | uid | | money request (after 710D) |
| 7207 | 0x8C01D7F0 | 9 | uid | | play-time request (after 6206) |
| 720A | 0x8C01E290 | 4 | p0 = index 0..4 | | request user message line idx (after 6205, then after each 620A) |
| 7301 | 0x8C01D984 | 5 | room id LE16 | | enter room (state 11 → 12) |
| 7302 | 0x8C01DA80 | 5 | room id LE16 | | leave room |
| 7401 | 0x8C01D9C4 | 5 | room number LE16 | ROOM INFO PLEASE! | room list, per room |
| 7403 | 0x8C01DA40 | 5 | room id LE16 | | after 6301 success (subscribe to room) **[likely]** |
| 7406 | 0x8C01DAC0 | 5 | room id LE16 (min 1) | | after 6507 in tournament/plaza-1 path |
| 7501 | 0x8C01DBD2 | 3 | – | | AUTO MATCH in a Battle Room (state 13, obj[0x3E60]=1); answered by 6501 |
| 7502 | 0x8C01DC02 | 3 | – | | state 17 (search request A) |
| 7503 | 0x8C01DC32 | 3 | – | | state 18 (search request B) |
| 7504 | 0x8C01DCBC | 3 | – | | cancel search (states 17/18/20) |
| 7505 | 0x8C01DB1C | 10+n | [target uid 6 (obj+0x3B52 ← obj+0x3B4A)][n=strlen(msg)+2][attr=((plaza<<5)&0x60 \| obj[0x3AA6]&31)+0x80][obj[0x5588]+0x80][msg, no NUL] | | challenge a chosen user (state 16) |
| 7506 | 0x8C01DCEC | 10 | [challenger uid obj+0x3B52][p6 answer: **1=accept, 0=refuse, 2=busy/auto**] | | answer to 6506 |
| 7507 | 0x8C01DC88 | 4 | p0=1 | | ack of 6701 |
| 7508 | 0x8C01DD38 | 4 | p0=1 | | state 20 |
| 7601 | 0x8C01DDB8 | 3 | – | | ack of 6505/6502/6503 result (enter match setup) |
| 7602 | 0x8C01DDFC | 3 | – | | ack of 6601 |
| 7603 | 0x8C01DE2C | 3 | – | | ack of 6602 |
| 7604 | 0x8C01DE5C | 3 | – | | ack of 6603 |
| 7606 | 0x8C01DE8C | 3 | – | | ack of 6702 |
| 7701 | 0x8C01DEBC | 4 | p0 = choice byte from table 0x0C13FDFA[obj[0x5580]&0x7F] | | user confirmed the opponent screen (state 19) **[?] court/side/rule choice** |
| 7702 | 0x8C01DEF0 | 3 | – | | ack of 6406 |
| 7703 | 0x8C01DF20 | 3 | – | | after 6606 when role==0 (asks for the phone number → 6703) |
| 7802 | 0x8C01DD6C | 10 | [uid obj+0x3B52][p6] | | answer to 6801 (2 = auto) |
| 7B01 | 0x8C01DF60 | var | [n1][handle save+0x720][n2][text] | | room chat |
| 7C01 | 0x8C01E0DC | 3 | – | | board download step 0 |
| 7C02 | 0x8C01E10C | 4 | p0 = key | | board download |
| 7D01 | 0x8C01E140 | 4 | p0 = key | | board download |
| 7D02 | 0x8C01E174 | 5 | p0 key, p1 idx | | board download |
| 7D03 | 0x8C01E1AC | 4 | p0 | | board download |
| 7D04 | 0x8C01E1E0 | 5 | p0, p1 idx | | board download |
| 7D05 | 0x8C01E228 | 4 | p0 | | board download |
| 7D06 | 0x8C01E25C | 4 | p0 | | board download |
| 7E01 | 0x8C01DFDA | 3 | – | | ack of 6F02 and 6F01 |
| 7F01 | 0x8C01E00A | 3 | – | | "leaving for battle" — sent by 0x8C01BE98 right before the modem battle starts; also state 0xFF quit path (0x8C0224F0) |

### 1.1 710A battle data (24 bytes) **[sure]** layout, **[likely]** meaning

Before sending: if byte 0x0C237A2C (save+0x750, "battle in progress" flag set at battle start by 0x8C01BE98) is
still ≠0 the last match never finished → p0 forced to 3 and all stats zeroed. Totals obj[0x3E52..0x3E58] are
accumulated from the stats.

| off | src | meaning |
|---|---|---|
| p0 | obj[0x3E2C] | result code: 0 = match finished, 3 = aborted/disconnected |
| p1 | obj[0x3AA8] | games (matches) played this session |
| p2 | obj[0x3AAA] | this player's losses **[sure, tested]** |
| p3 | obj[0x3AAC] | this player's wins **[sure, tested]** (winner sent 00 01 00 01 00, loser 00 01 01 00 00) |
| p4 | obj[0x3AAE] | draws **[likely]** |
| p5-8 | long obj[0x3E34] | **big-endian** 32-bit |
| p9-10 | long obj[0x3E30] low 16, LE | frames in battle (incremented each battle frame by 0x8C018D5C) |
| p11 | obj[0x3E38] | |
| p12 | obj[0x3E39] | |
| p13-20 | obj[0x3E3A..0x3E41] | 8 bytes (opponent uid / score table **[?]**) |

---------------------------------------------------------------------------------------------------

## 2. Server → client messages

Parsers are leaf functions reading 0x0C239D60 (p0 = first payload byte).

### 2.1 Login / registration

| cmd | parser | payload → fields | reaction (state) |
|---|---|---|---|
| 6101 | – | – | state 0: init timers, send 7101 |
| 6102 | – | – | state 0: send 7102(7) |
| 6103 | – | – | state 0: send 7103 → state 2 (post-battle login) |
| 6106 | – | – | state 0: send 7106 |
| 6107 | – | – | state 0: send 7107 → state 1 |
| 6108 / 6109 / 610C | – | – | state 1: send 7108 / 7109 / 710C |
| 610A | – | – | state 2: send 710A |
| 610D | – | – | state 3: send 710D then 7206 |
| 6F02 | 0x8C01C88C | obj[0x0A72]=p0 (status code) | states 1/2: store, send 7E01 |
| 6E01 | 0x8C01C8D6 | [n][text] → obj+0x0B74 | states 1/2: error ("BAD CONNECT"): show text, state 22 → disconnect. State 3: notice text, shown in state 4, no state change |
| 6F01 | 0x8C01C90E | obj[0x3AA4]=p0; obj+0x3AA6 ← p1-2 (LE16); **uid ← p3-8 (6 B) into save+0x732** | "GOOD CONNECT": send 7E01; mode 0 (new registration) → state 7 (shows new Capcom ID 300 f) → state 3; else state 3 |
| 6206 | 0x8C01C946 | 0x0C2374DC ← p0-3, 0x0C2374E0 ← p4-7 (money / points, LE32) | send 7207 |
| 6207 | 0x8C01C95E | obj+0x3B38 ← p0-3 (play time) | send 7202 |
| 6202 | 0x8C01C9B4 | obj[0x3B48]=p0 (rank; ≤19 displayed) | send 7204 |
| 6204 | 0x8C01C9C4 | obj+0x3B44 ← p0-3: u16 place, u16 player count ("NATIONAL RANK place of count", drawn at 0x8C025550) | send 7203 |
| 6203 | 0x8C01C9D4 | obj+0x3B3C, +0x3B3E, +0x3B40 ← 3×LE16 (wins / losses / draws **[likely]**) | send 7205 |
| 6205 | 0x8C01C89E | [n][text] → obj+0x0A74 | send 720A(0) |
| 620A | 0x8C01E46A | [idx][n][text: every character is preceded by a byte colour+4; a byte < 4 ends the line; max 36 half-width columns, drawn by 0x8C025D08] → obj+0x3E8A+0xDB8+idx*256 (idx 0..4) | send 720A(idx+1); after idx 4: send 710E, "USER MESSAGE GET!", state 4 |

### 2.2 Plaza / room list

| cmd | parser | payload | reaction |
|---|---|---|---|
| 6001 | 0x8C01CA6A (returns p1) | p1≠0 ok | state 11 sub0: ok → 7004; else 7007 → state 8 |
| 6004 | 0x8C01CA7A | obj[0x3AA4]=p0, obj[0x3AA5]=p1, room count LE16 p2-3 → obj+0x3A9C | "ROOM SUU GET!" → start 7401 loop at room no. plaza*10+1 |
| 6005 | 0x8C01CA6A (p1) | p1≠0 ok | "ENTER PLAZA!" state 9; else state 0xFF |
| 6401 | 0x8C01CAEC | rec = obj+0x354C+idx*136 (idx obj[0x3AA1], max 10): rec+0 ← p0-1 room id; rec+4 ← p2 status (**1 = open/selectable**); rec+2 ← p3-4 (LE16, occupants **[?]**); [n=p5][name] → rec+8 | next 7401 until count or 10 |
| 6402 | 0x8C01CB6A | [id16][status] | update room status |
| 6403 | 0x8C01CBB8 | [id16][status][w16 → rec+2] | update room status/occupancy |
| 6301 | 0x8C01CC3C | obj+0x3AA6 ← p0-1; result p2: **1 = entered** (send 7403, state 13); 0 → state 15, obj[0x3AA2]=1 ("Battle Room is full"); 2 → state 15, obj[0x3AA2]=2 ("Entry requirements not met") | state 12 |
| 6302 | – | – | in room: kicked / room closed → 7004, back to room list |
| 6B01 | 0x8C01CC64 | [sender uid 6][hlen][handle][mlen][msg] | chat line → log 0x0C013590 |

### 2.3 Challenges & matchmaking

| cmd | parser | payload | reaction |
|---|---|---|---|
| 6506 | 0x8C01C6A0 | [sender uid 6 → obj+0x3B52][b → obj[0x3BEC]][w → 0x3BF0][w → 0x3BF2][w → 0x3BF4] (sender W/L/D **[likely]**)[hlen][handle → obj+0x3B5A][mlen][attr: (>>5)&3 → obj[0x3BED] plaza/genre, &31 → obj[0x3BEE]][x: &0x7F → obj[0x3E5F] (sender's state, 13 = in tournament room)][msg → obj+0x3B6C] | incoming challenge popup (accept → 7506(1), state 19; refuse → 7506(0)); auto 7506(2) when busy |
| 6801 | 0x8C01C7B0 | [uid 6][hlen][handle][mlen][msg] | message from user (auto 7802(2) when busy) |
| 6505 | 0x8C01CF3C (p0) | p0 result | state 16 (after 7505): accepted → 7601, state 19; else "Match was declined" / "not on the server or in a match" |
| 6502 | 0x8C01CF54 (p0) | p0 result | state 17 (after 7502): found → 7601 → 0x8C01BD2C (state 19) |
| 6503 | 0x8C01CF6C (p0) | p0 result | state 18 (after 7503): same |
| 6504 | (p0) | | states 17/18: search failed/timeout ("No suitable opponent…") **[likely]** |
| 6501 | 0x8C01CEE8 (p0) | p0: **1 = opponent found** → send 7601, match setup as in state 19 (auto-match sub-states 0x8C023B9C table: 1 0x8C023002 wait 6501, 3 0x8C023222 6601-6604, 4 0x8C023348 confirm → 7701, 5 6701, 6 0x8C023490 6406/6702/6606/6703); 0/3 → retry state (60 f); 2 → sub 8 (no opponent) **[likely]** | in-room AUTO MATCH (after 7501). Chat 6B01 is still handled while waiting |
| 6601 | 0x8C01CCF6 | opponent uid 6 → obj+0x3B52 | state 19: send 7602 |
| 6602 | 0x8C01CD06 | [n][handle] → obj+0x3B5A | send 7603 |
| 6603 | 0x8C01CD40 | obj[0x3BEC]=p0 (opponent rank **[?]**) | send 7604 |
| 6604 | 0x8C01CD50 | obj+0x3BF0/F2/F4 ← 3×LE16 (opponent W/L/D) | opponent info complete → confirm screen (0x8C022CC4), 600-frame timer obj[0x557E] |
| 6701 | 0x8C01CDBC (reads 1 byte, returns p0-1) | **role → obj[0x0A50]**: send **p0 = 1 caller (dials) → 0, p0 = 2 answerer → 1**. p0 = 0 gives 0xFF: the link still works (≠0 = answerer), but the results screen then ignores the caller's REMATCH choice | send 7507 |
| 6507 | 0x8C01CF24 (p0) | | if (tournament: obj[0x3E5F]==13 or prev state 13) send 7406(room); else ignored |
| 6406 | 0x8C01CDD8 | obj+0x3AA6 ← p0-1 (room id, LE16); [n][opponent config] → obj+0x3BFC, obj[0x3CF6]=n | applied at once by 0x8C01BDAC: cfg[0..5] → settings 0x0C1B3F04 +91,+93,+132,+131,+133,+134 (0 → 85); cfg[16..19] → +128,+129,+130,+135. Match init (0x8C0312D2) copies +128/+129/+130/+134 to the match struct (*0x0C1B4004) +17/+18/+16/+30. Send 7702. Tested (capcomd `--rules 1,2`): accepted, but the set was still 6 games, so these bytes are not the set/game count. **Required for in-room matches**: before battle 0x8C01BE98(r4) applies the genre defaults (0x8C01BE1A, genre obj[0x3BED]) only when r4≠0; state 19 passes r4 = (state ≠ 13) and the AUTO MATCH path always 0, so a match started in a Battle Room gets its setup only from 6406. Without it +128/+130 stay 0: player select shows no 2P cursor and the timer runs below zero forever. Genre defaults: cfg[2]=3, cfg[5]=85, cfg[16]/cfg[18] = 1/2 SINGLES, 3/4 DOUBLES, 2/4 CO-OP (+128/+130 = the player layout). Genre = plaza − 1. capcomd always sends these |
| 6702 | 0x8C01CE24 | battle code 14 B → obj+0x3CF8 and save+0x740 (0x0C237A1C) | send 7606. Chars 6..13 of the battle code are parsed as a number (0x0C0F2224) into the **shared RNG seed 0x0C23A894** at battle start — both consoles must get the same code |
| 6606 | 0x8C01CE48 | [n][data] → obj+0x3D06, decoded by 0x0C01C038 (game params) | role 0: send 7703 (wait 6703); role ≠0: **start battle now** (0x8C01BE98) |
| 6703 | 0x8C01CE74 | [n][string] → obj+0x3E00 = **phone number to dial** | role 0: start battle (0x8C01BE98) |
| 6704 | built-in | abort flag | confirm screen → state 20 (abort, 180 f) |

`0x8C01BE98(r4)` = start battle: optional default game config (0x8C01BE1A) if r4, obj[0x3B49]=0,
game mode obj[0x5558]=9 (modem link), clear stats, **save+0x750 = 1**, obj+14 (mode word) = 3, **send 7F01**.

### 2.4 Session control

| cmd | meaning |
|---|---|
| 5F01 | keepalive; client answers 5E01 at once. Client errors out if no 5F01 arrives within any 7200-frame (2 min) window |
| 6F03 | kick: client goes to error state 0xFF |
| 6E01 | error text (login) or notice text (state 3) |

### 2.5 Generic dispatcher 0x8C022560 and "board download" (6C/6D)

Driven by obj[0x3E68] (sub-state) only while in a room (state 13). Sender 0x8C0227A4 (table 0x8C0227DC) runs every
30 frames (obj[0x554C]); receiver 0x8C022560 (table 0x8C022588) is called from net_recv_pkt:

| step | send | wait | parser / storage |
|---|---|---|---|
| 0→1 | 7C01 | | clears obj+0x3E8A (0x8CA B), +0x8CA (750), +0xBB8 (256), +0xCB8 (256) |
| 1 | | 6C01 | 0x8C01E2C4: obj[0x3E6E]=p0 key; obj+0x3E70 ← p1-2 refresh period (s) |
| 2/3 | 7C02(key) | 6C02 | 0x8C01E2E2: [?][n][data] → obj+0x3E8A+0xCB8 |
| 4/5 | 7D01(key) | 6D01 | 0x8C01E306: obj[0x3E72]=p0, [0x3E73]=p1, [0x3E75]=p2 count; if p1&&p2 loop 6/7 else skip to 8 |
| 6/7 | 7D02(key,idx) | 6D02 | 0x8C01E328: [p0][p1][n][data] → obj+0x3E8A+idx*240 (×count) |
| 8/9 | 7D03 | 6D03 | 0x8C01E3A8: obj[0x3E78], [0x3E79], [0x3E7B] count |
| 10/11 | 7D04(key,idx) | 6D04 | 0x8C01E3CA → obj+0x3E8A+0x8CA+idx*240 |
| 12/13 | 7D05 | 6D05 | 0x8C01E41A: obj[0x3E7E]=p0, [0x3E7F]=p1; p1 → 14 else 16 |
| 14/15 | 7D06 | 6D06 | 0x8C01E432: [p0][n][data] → obj+0x3E8A+0xBB8, then 0x0C025FB8 |
| 16 | | | done; a 60-frame tick decrements obj[0x3E70]; below 0 → restart at step 0 |

Content is probably room bulletin / tournament bracket and ranking pages **[?]**. A server may answer 6C01 with
p1-2 = large refresh and 6D01/6D03/6D05 with count 0 to skip everything.

---------------------------------------------------------------------------------------------------

## 3. Session flow

### 3.1 Main loop 0x8C01EC58 (called from game mode 7 via 0x8C018664)

Dispatch on obj[0x0A60] (sub-step obj[0x0A62]):
0 EF1C, 1 F12E, 2 F26E, 3 F360, 4 F524, 5 F634, 6 F818, 7 F8F0, 8 F9A6, 9 FAA2, 10 0x8C020AA8, 11 0x8C01FDE4,
12 0x8C020592, 13 0x8C0207A0, 15 0x8C0224B4, 16 0x8C02148A, 17 0x8C021A88, 18 0x8C021F9E, 19 0x8C022BE4,
20 0x8C022F9C, 22 0x8C023C5A, 0xFF 0x8C0224EE.

Timers (all per frame, 60 Hz):
* Idle: obj[0x5594] = 54000 (15 min) without pad input → error ("No input for a while, so the line was cut"),
  not in states 15/22/0xFF.
* Keepalive: obj[0x5598] = 7200 (2 min). At expiry: if a 5F01 was received (obj[0x3E4C]>0) reset, else error.
  While running also checks PPP status 0x0C0F012E == 5 (link dead) → error.
* Error = state 0xFF, sub 0, obj[0x3B49]=0 (0x8C0224EE: message, 7F01/7007, disconnect).

### 3.2 Sequence

```
TCP connect (client sends nothing first; server speaks first)
S: 6101            C: 7101 IndividualID          (state 0; timers initialised)
S: 6102            C: 7102 game code 7
S: 6106            C: 7106 uid+'%'/'#'  or "*******" (new user)
 ┌ normal / new registration:
 │ S: 6107         C: 7107 handle                → state 1
 │ S: 6108         C: 7108 mail          (optional, registration)
 │ S: 6109         C: 7109 phone (+53)   (optional)
 │ S: 610C         C: 710C profile (+53) (optional)
 │ S: 6F02 code    C: 7E01               (optional)
 │ S: 6F01 [p0][w16][uid 6]   C: 7E01    → mode 0: state 7 (show new Capcom ID) → 3; else → 3
 │    or S: 6E01 [text] → error dialog, disconnect (e.g. "Incorrect Capcom ID", "not the registered console")
 └ after a battle:
   S: 6103         C: 7103 battle code   → state 2
   S: 610A         C: 710A battle data
   S: 6F01         C: 7E01               → state 3
State 3 (login data):
S: 610D            C: 710D game params, 7206
S: 6206 money      C: 7207
S: 6207 time       C: 7202
S: 6202 rank       C: 7204
S: 6204 ranking    C: 7203
S: 6203 W/L/D      C: 7205
S: 6205 message    C: 720A 0
S: 620A 0..4       C: 720A 1..4 ; after idx 4: C: 710E → state 4
(S: 6E01 any time in state 3 = notice text shown in state 4)
State 4 notice → state 5 rank-up display → state 6 top menu:
  item 1 → state 8 ; item 2 → quit (restore save, state 0xFF)
State 8:  C: 7005 plaza   S: 6005 p1≠0 → state 9 (plaza menu, cursor obj[0x3E5D]):
  0 room list (11)   1 search A (17)   2 search B (18)   3 challenge user (16)   4 state 10 (info/ranking?)
Room list (11): C: 7001 → S: 6001 ok → C: 7004 → S: 6004 count → (C: 7401 n → S: 6401)×≤10
  L/R switches plaza: C: 7007, C: 7005 → 6005, C: 7001 → 6001, C: 7004 …
  select room (status 1): C: 7301 id → S: 6301 p2=1 → C: 7403 → state 13 (in room)
In room (13): chat 7B01/6B01, room updates 6403, 6302 kicked, board download 7C/7D↔6C/6D, challenges 6506,
  leave: C: 7302.
Challenge a user (16):  C: 7505 uid+msg → S: 6505 ok → C: 7601 → state 19
Search (17/18):         C: 7502/7503   → S: 6502/6503 ok → C: 7601 → state 19 ; 6504 = none ; C: 7504 cancel
Being challenged:       S: 6506        → C: 7506 1 (accept, → state 19) / 0 (refuse) / 2 (busy)
Match setup (19):
  S: 6601 opp uid  C: 7602 ; S: 6602 opp handle  C: 7603 ; S: 6603  C: 7604 ; S: 6604 opp W/L/D
  confirm screen (600 f): C: 7701 choice
  S: 6701 role     C: 7507
  S: 6406 config   C: 7702      (and/or 6507 → C: 7406 in tournament rooms)
  S: 6702 battle code  C: 7606
  S: 6606 params   role≠0: start battle (C: 7F01)       role 0: C: 7703
  S: 6703 phone    role 0: start battle (C: 7F01)
  S: 6704 any time = abort (state 20)
Battle: PPP down, direct modem call (§4), then game.
After the battle: PPP is dialled again → login with the 6103/7103/610A/710A branch → result recorded.
```

Order of the 6406/6702/6606 group is what the code accepts in one sub-state (any order); 6703 must come last
for role 0 (it triggers the start).

---------------------------------------------------------------------------------------------------

## 4. Battle link (direct modem call)

Game-mode table 0x8C015B1C (index obj[0x5558]): 7 = 0x8C017E84 lobby (PPP + TCP + main loop),
**9 = 0x8C018862 modem link setup**, **10 = 0x8C018D5C battle**, 11 = 0x8C018EC8 (modem close via 0x8C01A3D6),
12 = 0x8C018E68, 13 = 0x8C018EF4.

### 4.1 What the server provides

* Role (6701, p0 = 1 or 2): obj[0x0A50] = p0-1; copied into **obj[0x0A48]** (`0` = caller, `1` = answerer) by game mode 9.
  Side 1P/2P in the game code is also taken from obj[0x0A48] (refs 0x8C028786, 0x8C031912, 0x8C0325F6 …).
* Phone number to dial (6703 → obj+0x3E00, copied to obj+0x3F4 by mode 9 when caller). Dial prefix obj+0x3CA
  (user's outside-line prefix), tone/pulse = obj byte 18 (ATDP if ≠0).
* Battle code (6702 → obj+0x3CF8): digits 6..13 = shared RNG seed (0x0C23A894) — must be identical on both.
* Game params (6606) and opponent config (6406).
* 内サーバー / 外サーバー / 直結 (0x8C10BE34.., table 0x8C13FD64) and "通信サーバータイプ 0=LOCAL" are debug
  menu items selecting server/link type (obj+12/obj+20) **[likely]**, not used in retail flow.

### 4.2 Mode 9: 0x8C018862 (sub-step obj[0x555C])

* sub0: unless obj+10 & 0x4000, run the PPP/TCP teardown 0x8C01A218 (closes obj+0x570 socket, hangs up PPP).
* sub1: 0x0C0373EE, 0x0C0375EC; **0x8C01A366** (obj+12=0, rebuild modem config 0x8C019C1C, buffers obj+0x588 =
  0x0CFC1000 / obj+0x58C = 0x0CFC0000, set obj+10 |= 0x4000); obj[0x0A48] = obj[0x0A50];
  if caller: strcpy(obj+0x3F4, obj+0x3E00); **0x8C01A390** raw modem open (0x0C0EF528(obj+0x590, obj+0x690, 256, 256),
  handle = 0x0C0EF54E(1) → **obj+0x574**, obj[0x0A38]=1 on success); 0x8C01A516 resets the modem state machine
  (obj[0x0A60..0x0A66]=0, obj[0x0A3C]=0 …); modem state obj[0x0A60]=8.
  (Note: in modes 9/10 obj[0x0A60]/[0x0A62] are reused as the modem state, not the lobby state.)
* sub2: call **0x8C01A550** every frame; result obj[0x0A3C]: **3 = link up** → obj[0x5558]=10 (battle), sub=0;
  <0 → error (sub3, 120 frames, message by code: -3 BUSY, -4 DELAYED, -5 NO DIALTONE, -6 handshake timeout,
  -10 init timeout, -16 NO CARRIER).

### 4.3 Modem state machine 0x8C01A550 (state obj[0x0A60])

| st | fn | action |
|---|---|---|
| 7 | 0x8C01A5CC | idle |
| 8 | 0x8C01A5D0 | needs obj[0x0A38]; mdm_status 0x0C0EF6D2(h, obj+0x578); line config bytes at obj+0x578.. ; mdm_688 (ioctl); pick AT script ptr obj+0x790: answerer 0x8C10C11D (…ATX1, ATS0=0), caller with prefix/debug 0x8C10C07A (ATX3), caller 0x8C10BFEE (ATX4); → 9 |
| 9 | 0x8C01A678 | script runner: `s xxx` send line+"\r\n" (0x8C01A4B8), `w xxx` wait line (0x8C01A43C, 300 f timeout obj[0x0A4C]); at end caller sends `ATDT`/`ATDP` + prefix + number + "\r\n"; timeout 3600 f; → 10 |
| 10 | 0x8C01A820 | result codes: caller CONNECT → 11; NOCARRIER -16; BUSY -3; DELAYED -4; NODIALTONE -5. Answerer waits `RING` → sends `ATA\r\n` (timeout 6000 f) then CONNECT → 11 |
| 11 | 0x8C01A9BA | wait DCD (status byte obj+0x582); caller sends `"\nPING\n"` → 12; answerer → 13 |
| 12 | 0x8C01AA18 | caller: wait `PONG` lines (resend `PING\n`; per-try counter >240 f → -6); after 3 PONGs send `"START\n"` → 14 **[likely]** |
| 13 | 0x8C01AB24 | answerer: on `PING` reply `"PONG\n"`; on `START` → 14 |
| 14 | 0x8C01ABEC | short delay (obj[0x09A8]) → state 7, obj[0x0A3C]=3 |
| 20 | 0x8C01AC08 | error/hang-up wait |

Line I/O helpers: read line 0x8C01A43C (mdm_read 1 byte at a time into obj+0x894, ends on CR/LF; non-printables
dropped via 0x0C0F2230), write string obj+0x794: 0x8C01A4B8 (loop until all written) / 0x8C01A4F6 (one call).

### 4.4 Mode 10: battle 0x8C018D5C

Every frame: obj[0x3E30]++ (battle frame count, reported in 710A); mdm_status; **if DCD (obj+0x582)==0 or
obj[0x0A38]==0 → disconnect path** ("Opponent disconnected. This match is now void").
* sub0: 0x8C01AC1C (reset link buffers: memset of obj+0x350C.. ring state); if obj[0x3AA8]==0 seed RNG from the
  battle code; sub=1.
* 0x8C01AC9A (REDY handshake, obj[0x0A3C] 0..5): caller sends `"\nREDY\n"`; answerer waits `REDY`, replies
  `"\nOK\n"`; caller waits `OK`, sends `"\nSTART\n"`; answerer waits `START`; uses rx-count 0x0C0EF470 and a
  timeout obj[0x0A44]; returns 5 when synchronised.
* then every frame **0x8C01AE0C** (input exchange), then game logic (0x0C01B49C/0x0C01B3A4 → 0x8C01B92C,
  0x8C01B676, 0x8C01B610 consume the rings).

### 4.5 In-match data format **[sure layout, likely semantics]**

Lock-step input exchange, **one 20-byte binary record per frame, each direction** (60 Hz → 1200 B/s each way),
no header, no checksum, written byte-by-byte with mdm_write(h, p, 1) from obj+0x3514:

| off | size | content |
|---|---|---|
| 0 | u16 | local frame sequence (byte obj[0x350D] zero-extended) |
| 2 | u16 | `*(u16*)0x0C23A894` (shared RNG state — lets each side detect desync) |
| 4 | u16 | pad A id/flags (`*(0x0C21B2E0)`), 0xFFFF if port A unused (obj[0x353C]==0xFF) |
| 6 | u16 | pad A buttons (`0x0C21B260+0`) |
| 8 | u16 | pad A analog (+20) |
| 10 | u16 | pad A analog (+22) |
| 12 | u16 | pad B id/flags (`*(0x0C21B2E4)`), 0xFFFF if unused (obj[0x353D]) |
| 14 | u16 | pad B buttons (`0x0C21B278`) |
| 16 | u16 | pad B analog (+20) |
| 18 | u16 | pad B analog (+22) |

Values are native SH-4 little-endian words. Local copy kept in ring obj+0xCFC + seq*20.
Sending is skipped when obj[0x3511] (already sent this frame) or when obj[0x350C] == obj[0x350D]+1
(flow control: local is too far ahead). Receive: n = 0x0C0EF470(h) (bytes waiting), then mdm_read 1 byte at a time
into obj+0x3528 (count obj[0x3512]); on 20 bytes the record goes to remote ring obj+0x20FC + obj[0x350E]*20,
obj[0x350E]++, idle counter obj[0x0A44]=0. No data for >900 frames (15 s) → disconnect.
Because the protocol is plain bytes on a reliable, ordered pipe, it is **TCP-safe**: only latency matters.

---------------------------------------------------------------------------------------------------

## 5. Carrying the battle link over TCP (recommended patch)

Flycast only emulates the modem as a PPP gateway, so the direct call (§4.3 states 8–10) cannot work. The
smallest change: **keep PPP and the lobby TCP socket up, and let the server relay the battle bytes on that
same socket.** The server already knows the pair, so no extra connection, hostname or hello message is needed.

### 5.1 Server side

After it has sent 6606 (role≠0) / 6703 (role 0) and received **7F01** from a player, stop treating that socket as
framed lobby traffic; switch it to raw pipe mode. When both players of the match are in pipe mode, copy bytes
both ways unchanged. Buffer bytes from the first player until the second one is in pipe mode (the caller sends
`\nPING\n` at once). Send nothing else on a piped socket (no 5F01). Close both when either side closes.
6703 can carry any string (the number is no longer dialled).

### 5.2 Client patch (all in 1ST_READ, via tools/asmpatch.py)

1. **Don't hang up PPP**: mode 9 sub0 at **0x8C0188C4** — replace the test/teardown with "obj[0x555C]=1" (go
   straight to sub1). [The original sub0→sub1 transition after 0x8C01A218 finishes was not fully traced **[?]**;
   setting sub1 directly avoids it.]
2. **Don't open the raw modem**, alias the socket instead: in sub1,
   * call to 0x8C01A366 (literal **0x8C018A1C**) → a stub that returns 0 without touching obj+12 or setting
     obj+10 bit 0x4000 (so the later teardown in mode 7 still closes the socket and PPP normally);
   * call to 0x8C01A390 (literal **0x8C018A24**) → stub: `obj+0x574 = obj+0x570; obj[0x0A38] = 1; return 0`.
3. **Skip AT init/dial/answer**: overwrite the start of 0x8C01A5D0 (state 8) with
   `obj[0x0A60] = 11; obj[0x0A62] = 0; rts` → goes directly to the PING/PONG handshake (state 11), which,
   together with REDY/OK/START (§4.4), keeps both sides in step over the relay.
4. **Redirect the modem driver calls** (all are `mov.l @(lit),rN; jsr @rN`, so only literal words change):

| driver fn | literal pool words to repoint | shim semantics |
|---|---|---|
| mdm_read 0x0C0EF584 (h, buf, n) → bytes read | **0x8C01A544, 0x8C01B098** | serve from shim rx buffer; if empty, `select` zero-timeout + `recv` into buffer; return 0 if nothing |
| mdm_write 0x0C0EF5B2 (h, buf, n) → bytes written | **0x8C01A54C, 0x8C01B05C** | `send(obj+0x570, buf, n)`; return n (or 0 to retry) |
| mdm_status 0x0C0EF6D2 (h, st) | **0x8C018E3C, 0x8C01A700, 0x8C01AA8C, 0x8C01ABB8** | write st[10] (= obj+0x582, DCD) = 1 while the socket is alive, 0 after recv()==0/error |
| rx-count 0x0C0EF470 (h) → bytes waiting | **0x8C01AEC4, 0x8C01B094** | pull everything available into the shim rx buffer (select+recv, non-blocking) and return its fill level |
| mdm_688 0x0C0EF688 | 0x8C01A708 | unused after step 3 |
| mdm close 0x0C0EF76A / 0x0C0EF78E (in 0x8C01A3D6, mode 11) | **0x8C01A434, 0x8C01A438** | no-op stubs (socket is closed later by the normal teardown 0x8C01A218 when mode 7 reconnects) |

   Available socket calls: `select` 0x0C0F1200 (used as in net_poll 0x8C01C5F4: r4=fd+1, r5=fd_set, r6=r7=0,
   timeval ptr on stack), `recv` 0x0C0F18A0 (r4 fd, r5 buf, r6 len), `send` 0x0C0F1A90, `close` 0x0C0F175C.
   The fd_set 0x0C239BB8 / timeval 0x0C239BD8 of net_poll can be reused (lobby polling is idle in modes 9–11).
5. **Code cave**: once step 3 is in place, the bodies of modem states 9 and 10 — **0x8C01A678–0x8C01A9B9
   (~834 bytes, executable code)** — are dead and can hold the shims (keep the literal words 4-aligned). The
   raw-modem AT script strings 0x8C10BFEE–0x8C10C1CF (482 bytes; referenced only from 0x8C01A710/14/18) are free
   too. Do **not** reuse 0x8C10BEC0/0x8C10BF52/0x8C10BFE4 (PPP init/dial scripts).

6. **Teardown after the match** (tested): the game goes mode 10 → 11 → 13 (register-opponent prompt, skipped when the
   opponent is already in the 50-entry list at 0x0C2374E8) → 7 sub 1, which dials PPP from scratch (0x8C019F28,
   obj+0 = 0 → 0x0C0F0070). With PPP and the socket still up that call never returns (empty "connecting" box
   forever). Fix: mode-table literal **0x8C015C58** (mode 11) → shim `mode11`: run the teardown 0x8C01A218(obj)
   once per frame until it sets obj+10 bit 0x4000 (closes socket obj+0x570, hangs up PPP, clears flags 4|8,
   leaves obj+0 = 3), then obj+0 = 0 and jump to the original mode 11. The server sees the socket close, ends the
   relay, and both consoles redial into the 6103/7103/610A/710A post-battle login.

Shim size: ~470 bytes. Still to check under real latency: the 900-frame no-data timeout.

Alternative (bigger, not recommended): implement a real "modem" in the emulator that answers ATD by opening TCP
to a relay; no game patch, but needs Flycast changes.

### 5.3 Single-player / offline notes

* 0x8C01BE98 is the common "start battle" entry; mode 10 needs mdm I/O. An offline tournament patch would rather
  start the normal CPU match code path than this one.

---------------------------------------------------------------------------------------------------

## 6. Struct reference

**obj (`*(0x0C2398DC)`)**: +10 flags (0x20 TCP open, 4 PPP up, 0x4000 raw-modem mode); +12 debug server; +14 mode
(0 new registration, 1/2 login, 3 after battle start); +18 pulse dial; +0x320 48-B id block; +0x3CA dial prefix;
+0x3F4 dial number; +0x4B8 individual ID (6); +0x4F0/4F1 profile bytes; +0x4F2 3×42-B phone list; +0x570 socket;
+0x574 modem handle; +0x578 modem status struct (+0x582 DCD); +0x794 tx line; +0x894 rx line; +0x998 rx line len;
+0x0A38 modem open; +0x0A3C link result; +0x0A44 idle/timeout counter; +0x0A48 role (0 caller); +0x0A4C timer;
+0x0A50 role from 6701; +0x0A60/0A62 state/sub-state (lobby or modem); +0x0A72 6F02 code; +0x0A74 6205 text;
+0x0B74 6E01 text; +0x0CFC local input ring; +0x20FC remote input ring; +0x350C.. link counters; +0x3514 tx
record; +0x3528 rx record; +0x354C room records (10×136); +0x3A9C room count; +0x3AA0 room no.; +0x3AA6 room id;
+0x3AA8.. battle stats; +0x3B38 time; +0x3B3C W/L/D; +0x3B44 ranking; +0x3B48 rank; +0x3B49 challenge pending;
+0x3B4A/0x3B52 target/opponent uid; +0x3B5A opp handle; +0x3B6C challenge msg; +0x3BEC.. opp stats;
+0x3BFC opp config; +0x3CF8 battle code; +0x3D06 game params (250); +0x3E00 phone from 6703; +0x3E2A abort flag;
+0x3E2C result code; +0x3E30 battle frames; +0x3E4C 5F01 count; +0x3E4D kick; +0x3E5B plaza 0..2; +0x3E5D plaza
cursor; +0x3E68 board state; +0x3E8A board data; +0x5558 game mode; +0x555C mode sub-step; +0x5578 progress %;
+0x5588 previous state; +0x5594 idle timer; +0x5598 keepalive timer.

**save (0x0C2372DC)**: +0 phone; +0x80 mail; +0x100/+0x10A, +0x180, +0x1C0 profile strings; +0x200 money
(0x0C2374DC/E0); +0x720 handle; +0x732 uid (6); +0x740 battle code (14); +0x74E/+0x74F profile bytes; +0x750 battle
in progress; 0x0C237B5C saved rank; backup copy 0x0C237C5C (2432 B).

## 7. Open questions

* Exact meaning of 710A p0/p1 values and the 8 bytes p13-20; of 7701's choice byte; of 6501/6504/6507.
* Plaza menu (English): BATTLE ROOM (room list, state 11), OPEN BATTLE ("any opponent level"), BEGINNERS ONLY,
  FIND A PLAYER (16), PLAYER STATUS (10). OPEN BATTLE / BEGINNERS ONLY are presumably 7502 / 7503 (to confirm).
* Contents of the 6C/6D boards.
* Mode 9 sub0→sub1 transition after teardown (only matters if the PPP-hangup is kept).
