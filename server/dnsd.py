"""Minimal DNS server for Net de Tennis.

Answers A queries for the game's server hosts (and anything in OVERRIDES) with the
matchmaking server's IP; everything else is forwarded to an upstream resolver.

  python server/dnsd.py [--ip 127.0.0.1] [--listen 0.0.0.0] [--port 53] [--upstream 8.8.8.8]
"""
import argparse, socket, struct, threading, sys, time

HOSTS = ['direct7.capcom.co.jp', 'zero.eng.capcom.co.jp']


def parse_qname(pkt, off):
    labels = []
    while True:
        n = pkt[off]
        if n == 0:
            off += 1
            break
        if n & 0xC0:
            off += 2
            break
        labels.append(pkt[off + 1:off + 1 + n].decode('ascii', 'replace'))
        off += 1 + n
    return '.'.join(labels).lower(), off


def answer(pkt, ip):
    tid = pkt[:2]
    qname, off = parse_qname(pkt, 12)
    qtype, qclass = struct.unpack_from('>HH', pkt, off)
    question = pkt[12:off + 4]
    hdr = tid + struct.pack('>HHHHH', 0x8180, 1, 1, 0, 0)
    ans = b'\xc0\x0c' + struct.pack('>HHIH', 1, 1, 60, 4) + socket.inet_aton(ip)
    return hdr + question + ans


def serve(listen, port, ip, upstream, overrides, log=print):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind((listen, port))
    log('[dns] listening on %s:%d, game hosts -> %s' % (listen, port, ip))
    while True:
        try:
            pkt, addr = s.recvfrom(1500)
        except OSError as e:          # Windows reports ICMP port-unreachable as WSAECONNRESET
            log('[dns] recv error %s' % e)
            continue
        try:
            qname, off = parse_qname(pkt, 12)
            qtype = struct.unpack_from('>H', pkt, off)[0]
        except Exception:
            log('[dns] unparsable packet from %s: %s' % (addr[0], pkt[:64].hex()))
            continue
        log('[dns] query %s type %d from %s' % (qname, qtype, addr[0]))
        if qname in overrides and qtype == 1:
            log('[dns] %s -> %s (for %s)' % (qname, overrides[qname], addr[0]))
            s.sendto(answer(pkt, overrides[qname]), addr)
            continue
        # forward
        def fwd(pkt=pkt, addr=addr, qname=qname):
            try:
                u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                u.settimeout(3)
                u.sendto(pkt, (upstream, 53))
                r, _ = u.recvfrom(4096)
                s.sendto(r, addr)
                log('[dns] %s forwarded' % qname)
            except Exception as e:
                log('[dns] %s forward failed: %s' % (qname, e))
        threading.Thread(target=fwd, daemon=True).start()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ip', default='127.0.0.1', help='IP to hand out for the game servers')
    ap.add_argument('--listen', default='0.0.0.0')
    ap.add_argument('--port', type=int, default=53)
    ap.add_argument('--upstream', default='8.8.8.8')
    a = ap.parse_args()
    serve(a.listen, a.port, a.ip, a.upstream, {h: a.ip for h in HOSTS})


if __name__ == '__main__':
    main()
