"""Drives a real zsh through Marrow's shell link, playing the part of the window."""
import fcntl, os, pty, re, select, shutil, signal, struct, subprocess, sys, tempfile, termios, time
HERE = os.path.dirname(os.path.abspath(__file__)) + '/../build/shell'
KEY = 'testkey'

class Shell:
    def __init__(s, rc=''):
        s.d = tempfile.mkdtemp(prefix='marrow-test-'); s.home = s.d + '/home'; s.t = {}; s.log = []; s.buf = {}
        os.mkdir(s.home)
        open(s.home + '/.zshrc', 'w').write('PS1="PROMPT> "\n' + rc + '\n'); open(s.d + '/key', 'w').write(KEY)
        s.cur = s.open(); s.pids = []
        slave = s.slave
        s.prepare()
        pid = os.fork()
        if pid == 0:
            os.setsid(); fd = os.open(slave, os.O_RDWR); fcntl.ioctl(fd, termios.TIOCSCTTY, 0)
            for i in range(3): os.dup2(fd, i)
            os.closerange(3, 256)
            os.execve('/bin/zsh', ['-zsh'], {'HOME': s.home, 'PATH': '/usr/bin:/bin', 'TERM': 'xterm-256color', 'LANG': 'en_US.UTF-8',
                'ZDOTDIR': HERE + '/zdot', 'MARROW_DIR': s.d, 'MARROW_SHELL': HERE, 'MARROW_BIN': '/bin/echo'})
        s.pids.append(pid)
        s.wait(lambda m: m[1] == 'edit')
    def open(s):
        m, sl = pty.openpty(); fcntl.ioctl(m, termios.TIOCSWINSZ, struct.pack('HHHH', 24, 80, 0, 0)); os.set_blocking(m, False)
        s.slave = os.ttyname(sl); s.held = sl; s.t[m] = b''; s.buf[m] = b''; return m
    def prepare(s):
        s.next = s.open(); open(s.d + '/next.tmp', 'w').write(s.slave); os.rename(s.d + '/next.tmp', s.d + '/next')
    def pump(s, t=.02):
        for m in select.select(list(s.t), [], [], t)[0]:
            try: b = os.read(m, 65536)
            except OSError: b = b''
            if not b: s.t.pop(m); continue
            s.t[m] += b; s.buf[m] += b
            pat = re.compile(rb'\x1b\]7133;' + KEY.encode() + rb';([^\x07]*)\x07')
            while (x := pat.search(s.buf[m])):
                s.buf[m] = s.buf[m][x.end():]; f = x[1].decode().split(';'); s.log.append((m, *f))
                if f[0] == 'start':
                    old, s.cur = s.cur, m
                    if m == s.next: s.old = old; os.write(old, b'\x1b]7133;end\x07'); s.prepare()
                if f[0] == 'typed' and m == s.old: os.write(s.cur, bytes.fromhex(f[1]))
    def wait(s, ok, t=8, frm=0):
        end = time.time() + t
        while time.time() < end:
            for m in s.log[frm:]:
                if ok(m): return m
            s.pump()
        raise TimeoutError(f'{s.log[-4:]} {s.t.get(s.cur, b"")[-300:]!r}')
    def run(s, line, t=8):
        """Types a line. Returns (output, status)."""
        n = len(s.log); os.write(s.cur, line.encode() + b'\r')
        a = s.wait(lambda m: m[1] == 'start', t, n); d = s.wait(lambda m: m[1] == 'done' and m[0] == a[0], t, n)
        s.wait(lambda m: m[1] == 'edit', t, s.log.index(d))
        s.start = a; return s.result(a[0]), int(d[2])
    def result(s, m):
        body = s.t[m].split(b'\x07', 1)[1]
        return body.split(b'\x1b]7133;' + KEY.encode() + b';done')[0].decode('utf8', 'replace').replace('\r', '')
    def close(s):
        for m in list(s.t): os.close(m)
        for p in s.pids:
            try: os.kill(p, signal.SIGKILL)
            except ProcessLookupError: pass
        shutil.rmtree(s.d, ignore_errors=True)

def unescape(x): return re.sub('%(..)', lambda m: chr(int(m[1], 16)), x)
def check(name, got, want):
    global bad
    ok = got == want; bad += not ok
    print(('ok    ' if ok else 'FAIL  ') + name + ('' if ok else f'\n      got  {got!r}\n      want {want!r}'))
bad = 0
s = Shell('alias hi="echo hello"\nsetopt hist_ignore_space')
check('output is only the command\'s own', s.run('hi'), ('hello\n', 0))
check('exit code', s.run('(exit 7)'), ('', 7))
s.run('X=5; cd /usr'); check('state carries over', s.run('echo $X $PWD'), ('5 /usr\n', 0))
s.run("print -r -- 'a;b%c'"); check('command text survives', unescape(s.start[5]), "print -r -- 'a;b%c'")
check('no newline leaves no marker', s.run('printf abc'), ('abc', 0))
s.run('true é'); check('non-English text survives', s.start[5].encode().decode(), 'true é')
s.run(' echo hush'); check('a leading space means private', s.start[3], '1')
check('ordinary commands are not private', (s.run('true'), s.start[3])[1], '0')
check('a new terminal each time', s.run('tty')[0] != s.run('tty')[0], True)
s.run('stty -ixon intr ^X'); check('stty settings carry over', 'intr = ^X' in s.run('stty -a')[0] and '-ixon' in s.run('stty -a')[0], True)
s.run('stty intr ^C')
check('secrets are not passed to programs', [l for l in s.run('env')[0].splitlines() if KEY in l or l.startswith(('MARROW_DIR', 'MARROW_SHELL', 'ZDOTDIR'))], [])
n = len(s.log); os.write(s.cur, b'sleep 0.6\r'); s.wait(lambda m: m[1] == 'start', frm=n); time.sleep(.1)
os.write(s.cur, b'echo one\recho two\recho three\r'); s.wait(lambda m: m[1] == 'start' and m[5] == 'echo three', frm=n)
end = time.time() + 1
while time.time() < end: s.pump()
check('keys typed too early all run, in order', [m[5] for m in s.log[n:] if m[1] == 'start'], ['sleep 0.6', 'echo one', 'echo two', 'echo three'])
os.write(s.cur, b'sleep 30\r'); n = len(s.log); s.wait(lambda m: m[1] == 'start', frm=n); time.sleep(.1); os.write(s.cur, b'\x03')
check('Ctrl-C', s.wait(lambda m: m[1] == 'done', frm=n)[2], '130')
check('works after Ctrl-C', s.run('hi'), ('hello\n', 0))
os.unlink(s.d + '/next'); a = s.cur; r = s.run('hi'); check('no terminal ready: runs in place', (r[0].endswith('hello\n'), s.cur == a), (True, True))
open(s.d + '/next', 'w').write([*[os.ptsname(s.next)]][0]); check('recovers afterwards', s.run('hi'), ('hello\n', 0))
s.close()
sys.exit(1 if bad else 0)
