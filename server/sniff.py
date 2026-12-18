"""Development listener: accept TCP on given ports and hex-log everything the game sends.
  python server/sniff.py 8888 [more ports]
"""
import socket, sys, threading, time


def handle(c, addr, port):
    print('[%d] connect from %s' % (port, addr), flush=True)
    c.settimeout(600)
    try:
        while True:
            d = c.recv(4096)
            if not d:
                break
            print('[%d] <- %d bytes: %s | %r' % (port, len(d), d.hex(), d), flush=True)
    except Exception as e:
        print('[%d] err %s' % (port, e), flush=True)
    print('[%d] closed' % port, flush=True)


def listen(port):
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(('0.0.0.0', port))
    s.listen(5)
    while True:
        c, a = s.accept()
        threading.Thread(target=handle, args=(c, a, port), daemon=True).start()


for p in sys.argv[1:]:
    threading.Thread(target=listen, args=(int(p),), daemon=True).start()
print('listening', sys.argv[1:], flush=True)
while True:
    time.sleep(1)
