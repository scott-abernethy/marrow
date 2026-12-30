"""Runs inside a terminal, started by run.py.

    guest.py print OUT      times printing. Each piece ends by asking where the cursor is, so the clock stops
                            only when the terminal has read and understood all of it.
    guest.py take N NAME    says it is ready, reads a paste of N bytes, and marks the end
"""
import json, os, select, sys, termios, time, tty

def mark(name): os.write(1, b'\x1b]7777;%s\x07' % name.encode())
old = termios.tcgetattr(0); tty.setraw(0)
try:
    if sys.argv[1] == 'take':
        left, name = int(sys.argv[2]), sys.argv[3]
        os.write(1, b'\x1b[?2004h') # says that it understands pastes, as editors do
        left += 12 # the marks around a paste
        mark(name + '-ready')
        while left > 0:
            if not select.select([0], [], [], 20)[0]: break
            left -= len(os.read(0, 65536))
        os.write(1, b'\x1b[?2004l')
        if left <= 0: mark(name)
    else:
        def ask():
            os.write(1, b'\x1b[6n'); b = b''
            while not b.endswith(b'R'):
                if not select.select([0], [], [], 30)[0]: raise SystemExit('no reply')
                b += os.read(0, 64)
        def send(d):
            m = memoryview(d); t = time.perf_counter()
            while m: m = m[os.write(1, m[:65536]):]
            ask(); return time.perf_counter() - t
        plain = b'The quick brown fox jumps over the lazy dog 0123456789 and runs far away again\r\n'
        colour = b''.join(b'\x1b[38;5;%dmword%d\x1b[0m \x1b[1;4%dmx\x1b[0m ' % (i % 256, i, i % 8) + (b'\r\n' if i % 6 == 5 else b'') for i in range(6000))
        uni = 'héllo wörld 你好世界 ñandú 🙂 čeština ελληνικά\r\n'.encode()
        moves = b''.join(b'\x1b[%d;%dH%c' % (1 + i * 7 % 30, 1 + i * 13 % 100, 33 + i % 90) for i in range(30000))
        ask(); time.sleep(.5); r = {'size': list(os.get_terminal_size(1))}
        for k, d, n in ('plain', plain, 30e6), ('colour', colour, 12e6), ('unicode', uni, 12e6), ('moves', moves, 12e6):
            d *= int(n // len(d)); send(d[:len(d) // 10])
            r[k] = [len(d) / 1e6 / send(d) for _ in range(3)]
        os.write(1, b'\x1b[2J\x1b[H')
        open(sys.argv[2] + '.new', 'w').write(json.dumps(r)); os.rename(sys.argv[2] + '.new', sys.argv[2])
finally:
    termios.tcsetattr(0, termios.TCSADRAIN, old)
