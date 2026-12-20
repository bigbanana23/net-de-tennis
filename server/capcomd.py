"""capcomd - replacement for Capcom's Net de Tennis lobby server (TCP 8888).

  python server/capcomd.py [--listen 0.0.0.0] [--port 8888] [--log work/capcomd.log]
                           [--data server/data/users.json]

Implements the protocol in docs/re/protocol.md: login / registration (issues Capcom IDs), keepalive,
plazas / rooms / chat, search and challenge matchmaking, match setup (6601-6604, 6701, 6702, 6606,
6703) and, after both players send 7F01, a raw byte relay between the two sockets for the battle
(the patched client carries its battle link over the lobby TCP socket, see protocol.md section 5).
After the battle the clients reconnect and report the result (6103/7103, 610A/710A).

Python 3 stdlib only.
"""
import argparse, asyncio, json, os, random, struct, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

NAMES = {
    0x5E01: 'pong', 0x5F01: 'ping',
    0x7001: 'room list open', 0x7004: 'room count?', 0x7005: 'enter plaza', 0x7007: 'leave/cancel',
    0x7101: 'individual id', 0x7102: 'game code', 0x7103: 'battle code', 0x7106: 'user id',
    0x7107: 'handle', 0x7108: 'mail', 0x7109: 'phone', 0x710A: 'battle data', 0x710C: 'profile',
    0x710D: 'game params', 0x710E: 'login done',
    0x7202: 'rank?', 0x7203: 'w/l/d?', 0x7204: 'ranking?', 0x7205: 'message?', 0x7206: 'money?',
    0x7207: 'time?', 0x720A: 'msg line?',
    0x7301: 'enter room', 0x7302: 'leave room', 0x7401: 'room info?', 0x7403: 'room subscribe',
    0x7406: 'tournament room', 0x7501: 'room automatch', 0x7502: 'search A', 0x7503: 'search B',
    0x7504: 'cancel search', 0x7505: 'challenge', 0x7506: 'challenge answer', 0x7507: 'role ack',
    0x7508: '7508', 0x7601: 'match ack', 0x7602: 'ack 6601', 0x7603: 'ack 6602', 0x7604: 'ack 6603',
    0x7606: 'ack 6702', 0x7701: 'confirm', 0x7702: 'ack 6406', 0x7703: 'need number',
    0x7802: 'pm answer', 0x7B01: 'chat', 0x7C01: 'board 0', 0x7C02: 'board key', 0x7D01: 'board',
    0x7D02: 'board', 0x7D03: 'board', 0x7D04: 'board', 0x7D05: 'board', 0x7D06: 'board',
    0x7E01: 'ack', 0x7F01: 'leaving for battle',
    0x6101: 'send individual id', 0x6102: 'send game code', 0x6103: 'send battle code',
    0x6106: 'send user id', 0x6107: 'send handle', 0x6108: 'send mail', 0x6109: 'send phone',
    0x610A: 'send battle data', 0x610C: 'send profile', 0x610D: 'send game params',
    0x6F01: 'GOOD CONNECT', 0x6F02: 'status', 0x6F03: 'kick', 0x6E01: 'error/notice text',
    0x6206: 'money', 0x6207: 'time', 0x6202: 'rank', 0x6204: 'ranking', 0x6203: 'w/l/d',
    0x6205: 'message', 0x620A: 'msg line', 0x6001: 'room list ok', 0x6004: 'room count',
    0x6005: 'plaza ok', 0x6401: 'room info', 0x6403: 'room update', 0x6301: 'enter room result',
    0x6302: 'kicked from room', 0x6B01: 'chat', 0x6506: 'challenge from', 0x6505: 'challenge result',
    0x6501: 'automatch result', 0x6502: 'search A result', 0x6503: 'search B result', 0x6504: 'search failed',
    0x6601: 'opp uid', 0x6602: 'opp handle', 0x6603: 'opp rank', 0x6604: 'opp w/l/d',
    0x6406: 'opp config', 0x6701: 'role', 0x6702: 'battle code', 0x6606: 'game params', 0x6703: 'number', 0x6704: 'abort',
    0x6C01: 'board key', 0x6C02: 'board', 0x6D01: 'board', 0x6D02: 'board', 0x6D03: 'board',
    0x6D04: 'board', 0x6D05: 'board', 0x6D06: 'board',
}

PLAZAS = 3
ROOMS_PER_PLAZA = 4
KEEPALIVE = 30.0          # seconds between 5F01 (client gives up after 120 s without one)

LOG = None
RELAY_DUMP = None          # --relay-dump DIR: save each side's battle byte stream


def log(msg):
    line = time.strftime('%H:%M:%S ') + msg
    try:
        print(line, flush=True)
    except UnicodeEncodeError:      # console code page without Japanese
        print(line.encode('ascii', 'backslashreplace').decode(), flush=True)
    if LOG:
        LOG.write(line + '\n')
        LOG.flush()


def sj(b):
    try:
        return b.decode('cp932')
    except UnicodeDecodeError:
        return b.decode('cp932', 'replace')


def pstr(b, off):
    """Length-prefixed string at off -> (bytes, next offset)."""
    if off >= len(b):
        return b'', off
    n = b[off]
    return b[off + 1:off + 1 + n], off + 1 + n


def lp(s):
    if isinstance(s, str):
        s = s.encode('cp932', 'replace')
    s = s[:250]
    return bytes([len(s)]) + s


def fullwidth(s):
    return ''.join('\u3000' if c == ' ' else chr(ord(c) + 0xFEE0) if '!' <= c <= '~' else c for c in s)


def unplus53(b):
    return bytes((x - 53) & 0xFF for x in b)


def decode(cmd, p):
    """Readable summary of a packet payload (best effort)."""
    try:
        if cmd == 0x7101:
            return 'console=%s block=%s' % (p[:6].hex(), p[6:].hex())
        if cmd in (0x7107, 0x7108, 0x6205, 0x6E01, 0x6602):
            return repr(sj(pstr(p, 0)[0]))
        if cmd == 0x7109:
            return 'phone=%r' % sj(unplus53(pstr(p, 0)[0]))
        if cmd == 0x7106:
            return 'uid=%r' % p[:7].decode('latin1')
        if cmd in (0x7103, 0x6702):
            return 'code=%r' % p[:14].decode('latin1')
        if cmd == 0x620A:
            return 'idx=%d %r' % (p[0], sj(pstr(p, 1)[0]))
        if cmd == 0x7B01:
            h, o = pstr(p, 0)
            m, o = pstr(p, o)
            return 'handle=%r msg=%r' % (sj(h), sj(m))
        if cmd == 0x6B01:
            h, o = pstr(p, 6)
            m, o = pstr(p, o)
            return 'uid=%r handle=%r msg=%r' % (p[:6].decode('latin1'), sj(h), sj(m))
        if cmd == 0x7505:
            m = pstr(p, 6)[0]
            return 'target=%r attr=%02x x=%02x msg=%r' % (p[:6].decode('latin1'), m[0] if m else 0,
                                                          m[1] if len(m) > 1 else 0, sj(m[2:]))
        if cmd in (0x7506, 0x7802):
            return 'uid=%r answer=%d' % (p[:6].decode('latin1'), p[6])
        if cmd == 0x6F01:
            return 'p0=%d w=%d uid=%r' % (p[0], p[1] | p[2] << 8, p[3:9].decode('latin1'))
        if cmd == 0x6601:
            return 'uid=%r' % p[:6].decode('latin1')
        if cmd == 0x710A:
            return ('result=%d p1=%d stats=%d,%d,%d be32=%d frames=%d p11=%d p12=%d tail=%s'
                    % (p[0], p[1], p[2], p[3], p[4], struct.unpack_from('>I', p, 5)[0],
                       struct.unpack_from('<H', p, 9)[0], p[11], p[12], p[13:21].hex()))
    except Exception:
        pass
    return ''


# ----------------------------------------------------------------------------- users

class Users:
    def __init__(self, path):
        self.path = path
        self.db = {}
        if os.path.exists(path):
            try:
                self.db = json.load(open(path, encoding='utf-8'))
            except Exception as e:
                log('users.json unreadable (%s), starting empty' % e)

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(self.db, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    def new_uid(self):
        while True:
            uid = '%06d' % random.randint(100000, 999999)
            if uid not in self.db:
                return uid

    def get(self, uid):
        u = self.db.get(uid)
        if u is None:
            u = self.db[uid] = {'handle': '', 'wins': 0, 'losses': 0, 'draws': 0, 'money': 0,
                                'points': 0, 'playtime': 0, 'created': time.strftime('%Y-%m-%d %H:%M:%S')}
        return u


# ----------------------------------------------------------------------------- server state

class Match:
    def __init__(self, a, b):
        self.p = [a, b]              # p[0] = role 0 (caller), p[1] = role 1 (answerer)
        self.confirmed = set()
        self.code = ('NDT%03d' % random.randint(0, 999)) + ('%08d' % random.randint(0, 99999999))
        self.code = self.code[:14]
        self.params = a.params or b.params
        self.piped = set()
        self.buf = {a: bytearray(), b: bytearray()}   # bytes waiting for the other side
        self.done = False
        a.match = b.match = self

    def other(self, c):
        return self.p[1] if c is self.p[0] else self.p[0]

    def role(self, c):
        return 0 if c is self.p[0] else 1


class Server:
    def __init__(self, users):
        self.users = users
        self.clients = set()
        self.search = {0x7502: [], 0x7503: []}
        self.rooms = {}                      # room no -> set(clients)
        self.pending_battles = {}            # uid -> {'code':..., 'opp':...}
        self.rules = None                    # (b128, b130) for 6406, or None to send no 6406

    def online(self, uid):
        for c in self.clients:
            if c.uid == uid and c.logged_in:
                return c
        return None


class Client:
    seq = 0

    def __init__(self, srv, reader, writer):
        Client.seq += 1
        self.id = Client.seq
        self.srv, self.r, self.w = srv, reader, writer
        self.peer = writer.get_extra_info('peername')
        self.uid = None
        self.mode_char = None
        self.handle = b''
        self.console = b''
        self.params = None
        self.logged_in = False
        self.plaza = 0
        self.room = None
        self.match = None
        self.challenged_by = None       # challenger client while a 6506 is pending
        self.no_keepalive = False
        self.piped = False
        self.closed = False
        self.after_battle = False
        self.last_rx = time.time()

    def tag(self):
        return '[c%d %s]' % (self.id, self.uid or '-')

    # -- io
    def send(self, cmd, payload=b''):
        if self.closed or self.piped:
            return
        n = len(payload) + 3
        if n > 255:
            log('%s !! packet %04X too long (%d), truncated' % (self.tag(), cmd, n))
            payload = payload[:252]
            n = 255
        pkt = bytes([cmd >> 8, n, cmd & 0xFF]) + payload
        d = decode(cmd, payload)
        log('%s >> %04X %-18s %s%s' % (self.tag(), cmd, NAMES.get(cmd, '?'), pkt.hex(), ('  ' + d) if d else ''))
        try:
            self.w.write(pkt)
        except Exception as e:
            log('%s write error %s' % (self.tag(), e))

    async def run(self):
        log('%s connect from %s' % (self.tag(), self.peer))
        self.srv.clients.add(self)
        ka = asyncio.ensure_future(self.keepalive())
        try:
            self.send(0x6101)
            while True:
                hdr = await self.r.readexactly(3)
                n = hdr[1]
                if n < 3:
                    log('%s bad length in header %s' % (self.tag(), hdr.hex()))
                    break
                p = await self.r.readexactly(n - 3)
                self.last_rx = time.time()
                cmd = hdr[0] << 8 | hdr[2]
                if cmd != 0x5E01:
                    d = decode(cmd, p)
                    log('%s << %04X %-18s %s%s' % (self.tag(), cmd, NAMES.get(cmd, '?'), (hdr + p).hex(),
                                                   ('  ' + d) if d else ''))
                try:
                    await self.on_packet(cmd, p)
                except Exception as e:
                    import traceback
                    log('%s handler error for %04X: %s\n%s' % (self.tag(), cmd, e, traceback.format_exc()))
                await self.w.drain()
                if self.piped:
                    await self.pipe()
                    break
        except (asyncio.IncompleteReadError, ConnectionError, OSError) as e:
            log('%s disconnected (%s)' % (self.tag(), type(e).__name__))
        finally:
            ka.cancel()
            self.cleanup()

    async def keepalive(self):
        try:
            while True:
                await asyncio.sleep(KEEPALIVE)
                if self.no_keepalive or self.piped or self.closed:
                    continue
                self.send(0x5F01)
                await self.w.drain()
        except asyncio.CancelledError:
            pass
        except Exception:
            pass

    def cleanup(self):
        if self.closed:
            return
        self.closed = True
        self.srv.clients.discard(self)
        for q in self.srv.search.values():
            if self in q:
                q.remove(self)
        if self.room is not None:
            self.srv.rooms.get(self.room, set()).discard(self)
        m = self.match
        if m and not m.done:
            o = m.other(self)
            if self.piped or o.piped:
                # battle relay: closing one end closes the other
                m.done = True
                log('%s battle relay closed, closing c%d' % (self.tag(), o.id))
                o.close()
            else:
                m.done = True
                log('%s left during match setup -> 6704 to c%d' % (self.tag(), o.id))
                o.send(0x6704, b'\x01')
                o.match = None
                o.no_keepalive = False
        try:
            self.w.close()
        except Exception:
            pass
        log('%s closed' % self.tag())

    def close(self):
        try:
            self.w.close()
        except Exception:
            pass

    # -- battle relay
    async def pipe(self):
        m = self.match
        o = m.other(self)
        log('%s pipe mode (role %d); partner c%d piped=%s' % (self.tag(), m.role(self), o.id, o.piped))
        if o.piped:
            # flush what the partner already sent us
            for c, dst in ((o, self), (self, o)):
                if m.buf[c]:
                    log('%s relay flush %d bytes c%d->c%d' % (self.tag(), len(m.buf[c]), c.id, dst.id))
                    dst.w.write(bytes(m.buf[c]))
                    m.buf[c].clear()
        total = 0
        t0 = time.time()
        first = True
        raw = None
        if RELAY_DUMP:
            os.makedirs(RELAY_DUMP, exist_ok=True)
            raw = open(os.path.join(RELAY_DUMP, '%s_c%d.bin' % (time.strftime('%H%M%S'), self.id)), 'wb')
        while True:
            d = await self.r.read(4096)
            if not d:
                log('%s relay EOF after %d bytes (%.1f s)' % (self.tag(), total, time.time() - t0))
                break
            if raw:
                raw.write(d)
                raw.flush()
            total += len(d)
            if first or total < 400:
                log('%s relay %d B: %s %r' % (self.tag(), len(d), d[:64].hex(), d[:64]))
                first = False
            elif any(k in d for k in (b'PING', b'PONG', b'REDY', b'OK\n', b'START')):
                # a handshake after the start (rematch?)
                log('%s relay +%d B at byte %d: %s %r' % (self.tag(), len(d), total - len(d), d[:64].hex(), d[:64]))
            if o.closed:
                break
            if o.piped:
                o.w.write(d)
                try:
                    await o.w.drain()
                except Exception:
                    break
            else:
                m.buf[self] += d

    # -- protocol
    async def on_packet(self, cmd, p):
        S = self.send
        srv = self.srv
        U = srv.users
        if cmd == 0x5E01:
            return
        # ---- login
        if cmd == 0x7101:
            self.console = p[:6]
            S(0x6102)
        elif cmd == 0x7102:
            S(0x6106)
        elif cmd == 0x7106:
            raw = p[:7]
            if raw.startswith(b'*******'):
                self.uid = U.new_uid()
                self.mode_char = '*'
                u = U.get(self.uid)
                u['console'] = self.console.hex()
                U.save()
                log('%s new registration -> Capcom ID %s' % (self.tag(), self.uid))
                S(0x6107)
            else:
                self.uid = p[:6].decode('latin1')
                self.mode_char = chr(p[6]) if len(p) > 6 else '?'
                u = U.get(self.uid)
                # the after-battle path (6103) never asks for the handle (6107)
                self.handle = u.get('handle', '').encode('cp932', 'replace')
                if self.uid in srv.pending_battles:
                    self.after_battle = True
                    S(0x6103)
                else:
                    S(0x6107)
        elif cmd == 0x7107:
            self.handle = pstr(p, 0)[0]
            u = U.get(self.uid)
            u['handle'] = sj(self.handle)
            U.save()
            self.login_ok()
        elif cmd in (0x7108, 0x7109, 0x710C):
            u = U.get(self.uid)
            if cmd == 0x7108:
                u['mail'] = sj(pstr(p, 0)[0])
            elif cmd == 0x7109:
                u['phone'] = sj(unplus53(pstr(p, 0)[0]))
            else:
                u['profile'] = p.hex()
            U.save()
        elif cmd == 0x7103:
            S(0x610A)
        elif cmd == 0x710A:
            self.record_result(p)
            self.login_ok()
        elif cmd == 0x7E01:
            if self.logged_in and not getattr(self, 'sent_610d', False):
                self.sent_610d = True
                S(0x610D)
        elif cmd == 0x710D:
            self.params = p
        elif cmd == 0x7206:
            u = U.get(self.uid)
            S(0x6206, struct.pack('<II', u.get('money', 0), u.get('points', 0)))
        elif cmd == 0x7207:
            S(0x6207, struct.pack('<I', U.get(self.uid).get('playtime', 0)))
        elif cmd == 0x7202:
            S(0x6202, bytes([min(19, U.get(self.uid).get('wins', 0) // 5)]))
        elif cmd == 0x7204:
            # obj+0x3B44: low u16 = this player's place, high u16 = number of players ("15 of 16")
            S(0x6204, struct.pack('<HH', self.ranking(), len(self.srv.users.db)))
        elif cmd == 0x7203:
            u = U.get(self.uid)
            S(0x6203, struct.pack('<HHH', u['wins'], u['losses'], u['draws']))
        elif cmd == 0x7205:
            S(0x6205, lp('Welcome back, %s!' % sj(self.handle)))
        elif cmd == 0x720A:
            i = p[0] if p else 0
            lines = ['Net de Tennis revival server',
                     'Players online: %d' % len([c for c in srv.clients if c.logged_in]),
                     'Search for an opponent from a plaza,',
                     'or challenge a friend by Capcom ID.',
                     'Have fun!']
            # the info screen draws these lines 2 bytes per character: send full-width Shift-JIS
            S(0x620A, bytes([i]) + lp(fullwidth(lines[i] if i < len(lines) else '')))
        elif cmd == 0x710E:
            log('%s login complete (handle %r)' % (self.tag(), sj(self.handle)))
        # ---- plaza / rooms
        elif cmd == 0x7005:
            self.plaza = p[0] if p else 1
            S(0x6005, bytes([self.plaza, 1]))
        elif cmd == 0x7001:
            S(0x6001, bytes([1, 1]))
        elif cmd == 0x7004:
            S(0x6004, bytes([0, 0]) + struct.pack('<H', ROOMS_PER_PLAZA))
        elif cmd == 0x7401:
            no = struct.unpack_from('<H', p, 0)[0]
            occ = len(srv.rooms.get(no, ()))
            S(0x6401, struct.pack('<HBH', no, 1, occ) + lp('Room %d-%d' % (no // 10 + 1, no % 10)))
        elif cmd == 0x7301:
            no = struct.unpack_from('<H', p, 0)[0]
            self.leave_room()
            self.room = no
            srv.rooms.setdefault(no, set()).add(self)
            S(0x6301, struct.pack('<HB', no, 1))
            self.room_update(no)
        elif cmd == 0x7302:
            self.leave_room()
        elif cmd == 0x7403:
            pass
        elif cmd == 0x7007:
            self.leave_room()
            for q in srv.search.values():
                if self in q:
                    q.remove(self)
        elif cmd == 0x7B01:
            h, o = pstr(p, 0)
            m, o = pstr(p, o)
            pkt = self.uid.encode('latin1')[:6].ljust(6, b' ') + lp(h) + lp(m)
            for c in list(srv.rooms.get(self.room, {self})):
                c.send(0x6B01, pkt)
        # ---- board download (room bulletin): answer "nothing to show", refresh in 10 min
        elif cmd == 0x7C01:
            S(0x6C01, bytes([1]) + struct.pack('<H', 600))
        elif cmd == 0x7C02:
            S(0x6C02, bytes([0, 0]))
        elif cmd == 0x7D01:
            S(0x6D01, bytes([0, 0, 0]))
        elif cmd == 0x7D02:
            S(0x6D02, bytes([0, p[1] if len(p) > 1 else 0, 0]))
        elif cmd == 0x7D03:
            S(0x6D03, bytes([0, 0, 0, 0]))
        elif cmd == 0x7D04:
            S(0x6D04, bytes([0, p[1] if len(p) > 1 else 0, 0]))
        elif cmd == 0x7D05:
            S(0x6D05, bytes([0, 0]))
        elif cmd == 0x7D06:
            S(0x6D06, bytes([0, 0]))
        # ---- matchmaking
        elif cmd in (0x7502, 0x7503, 0x7501):
            # 7501 = AUTO MATCH inside a room (answer 6501, p0 1 = found; the client waits in
            # 0x8C023002 until it arrives); 7502/7503 = plaza searches (6502/6503).
            key = ('room', self.room) if cmd == 0x7501 else cmd
            q = srv.search.setdefault(key, [])
            if self in q:
                return
            q[:] = [c for c in q if not c.closed and c.match is None]
            if q:
                o = q.pop(0)
                Match(o, self)
                res = {0x7501: 0x6501, 0x7502: 0x6502, 0x7503: 0x6503}[cmd]
                log('%s search match with %s' % (self.tag(), o.tag()))
                o.send(res, b'\x01')
                S(res, b'\x01')
            else:
                q.append(self)
        elif cmd == 0x7504:
            for q in srv.search.values():
                if self in q:
                    q.remove(self)
            S(0x6504, b'\x00')
        elif cmd == 0x7505:
            target = p[:6].decode('latin1')
            rest = p[6:]
            t = srv.online(target)
            if t is None or t is self or t.match is not None or t.challenged_by is not None:
                log('%s challenge target %s not available' % (self.tag(), target))
                S(0x6505, b'\x02')
                return
            u = U.get(self.uid)
            t.challenged_by = self
            t.send(0x6506, self.uid.encode('latin1')[:6] + bytes([min(19, u['wins'] // 5)]) +
                   struct.pack('<HHH', u['wins'], u['losses'], u['draws']) + lp(self.handle) + rest)
        elif cmd == 0x7506:
            ch = self.challenged_by
            self.challenged_by = None
            ans = p[6] if len(p) > 6 else 0
            if ch is None or ch.closed:
                log('%s answer to a challenge nobody is waiting for' % self.tag())
                return
            if ans == 1:
                Match(ch, self)
                ch.send(0x6505, b'\x01')
                self.send_6601()
            else:
                ch.send(0x6505, b'\x00' if ans == 0 else b'\x03')
        elif cmd == 0x7802:
            pass
        elif cmd == 0x7601:
            if self.match:
                self.send_6601()
        elif cmd == 0x7602:
            if self.match:
                S(0x6602, lp(self.match.other(self).handle))
        elif cmd == 0x7603:
            if self.match:
                o = U.get(self.match.other(self).uid)
                S(0x6603, bytes([min(19, o['wins'] // 5)]))
        elif cmd == 0x7604:
            if self.match:
                o = U.get(self.match.other(self).uid)
                S(0x6604, struct.pack('<HHH', o['wins'], o['losses'], o['draws']))
        elif cmd == 0x7701:
            m = self.match
            if m:
                m.confirmed.add(self)
                if len(m.confirmed) == 2:
                    for c in m.p:
                        # the game stores p0 - 1 (one byte) in obj+0x0A50: 1 -> caller (0),
                        # 2 -> answerer (1). Sending 0 left the answerer at 0xFF, which broke
                        # the results screen (the caller's REMATCH never registered there).
                        c.send(0x6701, struct.pack('<H', m.role(c) + 1))
        elif cmd == 0x7507:
            m = self.match
            if m:
                # 6406: [room id LE16][n][config] -> obj+0x3BFC, copied by 0x8C01BDAC into the
                # game settings 0x0C1B3F04: cfg 0-5 -> +91,+93,+132,+131,+133,+134 (0 -> 85),
                # cfg 16-19 -> +128,+129,+130,+135 (match init copies +128/+129/+130 to the
                # match struct +17/+18/+16). A match started inside a Battle Room (AUTO MATCH,
                # or a challenge while in state 13) takes its setup from this alone: the game
                # skips its genre defaults (0x8C01BE98 r4=0). Without it +128/+130 stay 0 and
                # player select shows no 2P and never ends. So always send the game's own
                # genre defaults (0x8C01BE1A); OPEN BATTLE re-applies them anyway.
                genre = max(0, min(2, (m.p[0].plaza or 1) - 1))   # plaza 1-3 = SINGLES/DOUBLES/CO-OP
                cfg = bytearray(20)
                cfg[2] = 3
                cfg[5] = 85
                cfg[16], cfg[18] = ((1, 2), (3, 4), (2, 4))[genre]
                if srv.rules is not None:
                    cfg[16], cfg[18] = srv.rules
                S(0x6406, struct.pack('<H', self.room or 0) + bytes([len(cfg)]) + bytes(cfg))
                S(0x6702, m.code.encode('latin1'))
        elif cmd == 0x7606:
            m = self.match
            if m:
                self.no_keepalive = True
                prm = m.params if m.params else bytes([250]) + bytes(250)
                S(0x6606, prm)
        elif cmd == 0x7703:
            if self.match:
                self.no_keepalive = True
                S(0x6703, lp('0'))
        elif cmd == 0x7702:
            pass
        elif cmd == 0x7F01:
            m = self.match
            if m and not m.done:
                srv.pending_battles[self.uid] = {'code': m.code, 'opp': m.other(self).uid}
                self.piped = True
                m.piped.add(self)
            else:
                log('%s 7F01 outside a match (quit)' % self.tag())
        else:
            log('%s unhandled %04X' % (self.tag(), cmd))

    def send_6601(self):
        o = self.match.other(self)
        self.send(0x6601, o.uid.encode('latin1')[:6])

    def login_ok(self):
        self.logged_in = True
        new = self.mode_char == '*'
        self.send(0x6F01, bytes([0]) + struct.pack('<H', 0) + self.uid.encode('latin1')[:6])
        if self.after_battle:
            self.srv.pending_battles.pop(self.uid, None)

    def ranking(self):
        allu = sorted(self.srv.users.db.items(), key=lambda kv: -kv[1].get('wins', 0))
        for i, (k, v) in enumerate(allu):
            if k == self.uid:
                return i + 1
        return len(allu)

    def record_result(self, p):
        if len(p) < 1:
            return
        u = self.srv.users.get(self.uid)
        # p0: 0 = match finished, 3 = aborted (stats zeroed). p1 = games played, p2/p3/p4 = this
        # player's losses/wins/draws in the match (seen: winner 00 01 00 01 00, loser 00 01 01 00 00).
        if p[0] == 3 or len(p) < 5:
            return
        if p[3]:
            u['wins'] += 1
        elif p[2]:
            u['losses'] += 1
        elif p[4]:
            u['draws'] += 1
        u.setdefault('results', []).append({'t': time.strftime('%Y-%m-%d %H:%M:%S'), 'raw': p.hex(),
                                            'opp': self.srv.pending_battles.get(self.uid, {}).get('opp')})
        u['results'] = u['results'][-50:]
        self.srv.users.save()

    def leave_room(self):
        if self.room is not None:
            no = self.room
            self.srv.rooms.get(no, set()).discard(self)
            self.room = None
            self.room_update(no)

    def room_update(self, no):
        occ = len(self.srv.rooms.get(no, ()))
        for c in self.srv.clients:
            if c.logged_in and c.plaza and c is not self and c.room is None and c.match is None and \
                    no // 10 == c.plaza - 1:
                c.send(0x6403, struct.pack('<HBH', no, 1, occ))


async def main():
    global LOG, RELAY_DUMP
    ap = argparse.ArgumentParser()
    ap.add_argument('--listen', default='0.0.0.0')
    ap.add_argument('--port', type=int, default=8888)
    ap.add_argument('--log', default=os.path.join(ROOT, 'work', 'capcomd.log'))
    ap.add_argument('--data', default=os.path.join(ROOT, 'server', 'data', 'users.json'))
    ap.add_argument('--relay-dump', help='directory for raw battle relay streams (one file per side)')
    ap.add_argument('--rules', help='send 6406 with match rule bytes "B128,B130" (game settings +128/+130)')
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.log), exist_ok=True)
    LOG = open(a.log, 'a', encoding='utf-8')
    srv = Server(Users(a.data))
    RELAY_DUMP = a.relay_dump
    if a.rules:
        srv.rules = tuple(int(x, 0) for x in a.rules.split(','))

    async def on_conn(r, w):
        try:
            sock = w.get_extra_info('socket')
            import socket as _s
            sock.setsockopt(_s.IPPROTO_TCP, _s.TCP_NODELAY, 1)
        except Exception:
            pass
        await Client(srv, r, w).run()

    s = await asyncio.start_server(on_conn, a.listen, a.port)
    log('capcomd listening on %s:%d (users: %s)' % (a.listen, a.port, a.data))
    async with s:
        await s.serve_forever()


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
