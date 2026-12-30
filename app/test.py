"""End-to-end tests: the real app and a real zsh, with no window. Run with `mise run test`."""
import json, os, shutil, subprocess, sys, tempfile, time, zlib
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); BIN = HERE + '/build/marrow'
# Modifiers as Blood numbers them: Marrow's own keys (Cmd, or Ctrl-Shift on Linux), and Ctrl.
OWN, CTRL = (1, 8) if sys.platform == 'darwin' else (3, 1)

class Run:
    def __init__(s):
        s.d = tempfile.mkdtemp(prefix='marrow-e2e-'); s.home = s.d + '/home'; os.mkdir(s.home); s.store = s.d + '/store/Marrow'
        open(s.home + '/.zshrc', 'w').write('PS1="> "\nPATH=/usr/bin:/bin\n')
        s.env = {'HOME': s.home, 'PATH': '/usr/bin:/bin', 'TMPDIR': s.d, 'MARROW_STORE': s.store, 'LANG': 'en_US.UTF-8', 'SHELL': '/bin/zsh', 'PWD': '/'}
    def drive(s, script, t=50):
        f = s.d + '/script'; open(f, 'w').write(script.replace(' OWN\n', f' {OWN}\n').replace(' CTRL\n', f' {CTRL}\n'))
        r = subprocess.run([BIN, 'drive', f], env=s.env, cwd=s.home, capture_output=True, text=True, timeout=t)
        assert r.returncode == 0, (r.returncode, r.stderr[-500:])
        return r.stdout
    def config(s, text):
        d = s.home + '/.config/marrow'; os.makedirs(d, exist_ok=True); open(d + '/config.toml', 'w').write(text)
    def tool(s, *a, stdin=''): return subprocess.run([BIN, *a], env=s.env, input=stdin, capture_output=True, text=True, timeout=20)
    def cmds(s):
        out = {}
        if os.path.exists(s.store + '/commands.jsonl'):
            for l in open(s.store + '/commands.jsonl'): r = json.loads(l); out[r['id']] = r
        return list(out.values())
    def out(s, r): return open(f"{s.store}/out/{r['id']}", 'rb').read().decode()
    def done(s): shutil.rmtree(s.d, ignore_errors=True)

def typed(*lines): return 'idle\n' + ''.join(f'type {l}\nenter\nidle\n' for l in lines)

def saves(r):
    r.drive(typed('echo one', 'cd /usr; false', 'pwd', 'kill -9 $$$$' if 0 else '(exit 3)'))
    c = r.cmds(); yield 'saves each command', [x['input'] for x in c], ['echo one', 'cd /usr; false', 'pwd', '(exit 3)']
    yield 'saves exit codes', [x['exit'] for x in c], [0, 1, 0, 3]
    yield 'saves output exactly', r.out(c[0]), 'one\r\n'
    yield 'saves the folder', [x['cwd'] for x in c][1:], [os.path.realpath(r.home), '/usr', '/usr']
    yield 'everything finished', {x['state'] for x in c}, {'Finished'}
    yield 'only the user can read it', [oct(os.stat(p).st_mode & 0o777) for p in (r.store, r.store + '/out', r.store + '/commands.jsonl', f"{r.store}/out/{c[0]['id']}")], ['0o700', '0o700', '0o600', '0o600']
    yield 'leaves no session folder', [x for x in os.listdir(r.d) if x.startswith('marrow-')], []
    yield 'out finds the latest', r.tool('out').stdout, ''
    yield 'out counts back', r.tool('out', '4').stdout, 'one\n'
    yield 'out finds by id', r.tool('out', c[2]['id']).stdout, '/usr\n'
    yield 'out says when there is nothing', r.tool('out', '99').returncode, 1

def errors(r):
    r.drive(typed('ls /nope', 'print -u2 builtin', "sh -c 'echo a; echo b >&2; test -t 0 && test -t 1 && test -t 2'", 'echo quiet 2>/dev/null >&2'))
    c = r.cmds(); yield 'error output from programs is kept', r.out(c[0]), subprocess.run(['ls', '/nope'], env=r.env, capture_output=True, text=True).stderr.replace('\n', '\r\n')
    yield 'and from the shell itself', (r.out(c[1]), c[1]['exit']), ('builtin\r\n', 0)
    yield 'all three streams are the terminal', (r.out(c[2]), c[2]['exit']), ('a\r\nb\r\n', 0)
    yield 'a redirect still works', r.out(c[3]), ''

def pipes(r):
    s = r.drive(typed('seq 5', 'out | wc -l') + 'key 63232 OWN\nkey 63232 OWN\nkey 112 OWN\ntype tail -1\nenter\nidle\n')
    c = r.cmds(); yield 'a result pipes into a new command', r.out(c[1]).strip(), '5'
    yield 'the Pipe key does too', (c[2]['input'].endswith('| tail -1'), r.out(c[2]).strip()), (True, '5')

def private(r):
    r.drive(typed('setopt hist_ignore_space', ' echo secret1', 'echo kept') + 'key 115 3\n' + 'type echo secret2\nenter\nidle\nkey 115 3\ntype echo later\nenter\nidle\n')
    c = r.cmds(); yield 'a leading space and pausing leave commands out', [x['input'] for x in c][1:], ['echo kept', 'echo later']
    yield 'their output is nowhere on disk', subprocess.run(['grep', '-rl', 'secret', r.store], capture_output=True, text=True).stdout, ''

def deletes(r):
    r.drive(typed('echo keep', 'echo drop-me') + 'key 63232 OWN\nkey 127 OWN\nwait 50\n')
    yield 'delete removes one command', [x['input'] for x in r.cmds()], ['echo keep']
    yield 'and every trace of it', subprocess.run(['grep', '-rl', 'drop-me', r.store], capture_output=True, text=True).stdout, ''
    yield 'and its file', len(os.listdir(r.store + '/out')), 1

def jobs(r):
    r.drive(typed('(sleep 0.4; echo late) &', 'echo now') + 'wait 700\n' + typed('echo end'))
    c = r.cmds(); yield 'a background job writes to its own command', ['late' in r.out(x) for x in c], [True, False, False]
    yield 'later commands are clean', r.out(c[1]), 'now\r\n'

def typing(r):
    r.drive('idle\ntype sleep 0.5\nenter\nwait 150\ntype echo a\nenter\ntype echo b\nenter\nwait 900\nidle\n')
    yield 'typing ahead runs in order', [x['input'] for x in r.cmds()], ['sleep 0.5', 'echo a', 'echo b']
def burst(r):
    r.drive('idle\n' + ''.join(f'type echo {i}\nenter\n' for i in range(12)) + 'wait 1500\nidle\n')
    yield 'a burst of commands loses nothing', [x['input'] for x in r.cmds()], [f'echo {i}' for i in range(12)]
def stops(r):
    r.drive('idle\ntype sleep 20\nenter\nwait 300\nkey 99 CTRL\nidle\ntype cat\nenter\nwait 200\ntype hi\nenter\nwait 100\nkey 100 CTRL\nidle\n')
    c = r.cmds(); yield 'Ctrl-C reaches the program', c[0]['exit'], 130
    yield 'a program can read what is typed', r.out(c[1]).replace('\r', '').startswith('hi\nhi\n'), True

def drawing(r):
    # The program doesn't echo, so a key press has nothing to show and must not cost a frame:
    # it would delay the frame with the letter. See docs/step-2.md.
    s = r.drive(typed(*['seq 200'] * 4) + 'type stty -echo; read -k 9\nenter\nwait 500\nframes\n' + 'type x\nwait 40\n' * 5 + 'frames\nscroll 300\nwait 60\nframes\ntype x\nwait 60\nframes\n')
    a, b, c, d = [int(x.split()[1]) for x in s.splitlines()]
    yield 'a key press alone draws nothing', b - a, 0
    yield 'scrolling draws, and typing then returns to the end', (c > b, d > c), (True, True)
    s = r.drive('idle\nwait 100\nframes\ntype x\nwait 60\nframes\n'); a, b = [int(x.split()[1]) for x in s.splitlines()]
    yield 'a letter that appears is drawn', b > a, True

def selecting(r):
    s = r.drive(typed('echo one', 'echo two') + 'key 63232 CTRL\nkey 63232 CTRL\nkey 63233 CTRL\nkey 99 OWN\ncopied\n' if CTRL == 1 else typed('echo one', 'echo two') + 'key 63232 OWN\nkey 99 OWN\ncopied\n')
    yield 'arrows select a command', s.strip(), 'copied: two'
    if CTRL == 1:
        r.drive("idle\ntype read -k 6 k; print -r -- ${(q+)k}\nenter\nwait 300\nkey 63232 CTRL\nidle\n")
        yield 'a running program still gets Ctrl-Up', '1;5A' in r.out(r.cmds()[-1]), True
def hovering(r):
    s = r.drive(typed('echo one', 'echo two') + 'wait 60\nframes\nmove 100 50\nwait 60\nframes\nmove 120 52\nwait 60\nframes\nmove -1 -1\nwait 60\nframes\n')
    a, b, c, d = [int(x.split()[1]) for x in s.splitlines()]
    yield 'pointing at a command draws once, and again on leaving', (b - a, c - b, d - c), (1, 0, 1)

def steady(r):
    # The prompt must not vanish and come back around a quick command: one frame, with the result.
    s = r.drive(typed('echo one') + ''.join(f'type {c}\nwait 80\nframes\nenter\nidle\nwait 60\nframes\n' for c in ('true', 'echo hi', 'seq 40')) + 'type sleep 0.4\nwait 80\nframes\nenter\nwait 250\nframes\nidle\n')
    f = [int(x.split()[1]) for x in s.splitlines()]; n = [b - a for a, b in zip(f[::2], f[1::2])]
    yield 'a quick command goes straight to its result', n[:3], [1, 1, 1]
    yield 'a slow one is shown while it runs', n[3] >= 1, True

def big(r):
    r.drive(typed("yes abcdefghijklmnopqrstuvwxyz | head -n 900000", 'echo after'))
    c = r.cmds(); yield 'saved output is capped', (c[0]['bytes'], c[0]['cut'], os.path.getsize(f"{r.store}/out/{c[0]['id']}")), (16777216, True, 16777216)
    yield 'and Marrow carries on', r.out(c[1]), 'after\r\n'

def restart(r):
    r.drive(typed('echo from-before'))
    s = r.drive('idle\nkey 102 OWN\ntype before\nwait 60\nenter\nwait 60\nkey 99 OWN\ncopied\nidle\n')
    yield 'an old result is found and copied after a restart', s.strip(), 'copied: from-before'
    with open(r.store + '/commands.jsonl', 'a') as f: f.write('{"id":"broken\n')
    r.drive(typed('echo again')); lines = open(r.store + '/commands.jsonl').read()
    yield 'a damaged line loses nothing else', ('from-before' in lines, 'echo again' in lines), (True, True)

def agent(r):
    call = dict(session_id='s', cwd='/w', tool_name='Bash', tool_use_id='toolu_1', tool_input={'command': 'make all'})
    r.drive(typed('true'))
    r.tool('hook', stdin=json.dumps(call | {'hook_event_name': 'PreToolUse'})); a = r.cmds()[1]
    yield 'an agent\'s command appears as it starts', (a['input'], a['source'], a['state']), ('make all', 'Agent', 'Running')
    r.tool('hook', stdin=json.dumps(call | {'hook_event_name': 'PostToolUseFailure', 'error': 'Exit code 2\nno rule'})); a = r.cmds()[1]
    yield 'and shows how it failed', (a['state'], a['exit'], r.out(a)), ('Finished', 2, 'Exit code 2\nno rule')
    yield 'the hook never fails', [r.tool('hook', stdin=x).returncode for x in ('', 'junk', '{}')], [0, 0, 0]
    yield 'out skips agents', r.tool('out', '1').returncode, 0
    pic = r.d + '/a.png'; r.drive(f'idle\nwait 50\nshot {pic}\n'); yield 'it can be drawn', os.path.getsize(pic) > 5000, True

def ends(r):
    r.drive('idle\ntype exit\nenter\nwait 3000\n', 10); yield 'exit closes Marrow', r.cmds()[0]['input'], 'exit'
    time.sleep(.2); yield 'and leaves no shell behind', subprocess.run(['pgrep', '-f', r.d], capture_output=True, text=True).stdout, ''

def resize(r):
    r.drive(typed('stty size') + 'size 700 400\nwait 200\n' + typed('stty size'))
    a, b = [tuple(map(int, r.out(x).split())) for x in r.cmds()]; yield 'programs hear about a new size', b[0] < a[0] and b[1] < a[1], True

def left_edge(path):
    # The first pixel of each row of an 8-bit PNG: enough to tell where the background was drawn.
    b = open(path, 'rb').read(); at = 8; data = b''; w, h = int.from_bytes(b[16:20], 'big'), int.from_bytes(b[20:24], 'big'); n = {2: 3, 6: 4}[b[25]]
    while at < len(b):
        size = int.from_bytes(b[at:at + 4], 'big')
        if b[at + 4:at + 8] == b'IDAT': data += b[at + 8:at + 8 + size]
        at += size + 12
    data = zlib.decompress(data); up = (0, 0, 0); out = []
    for y in range(h):
        i = y * (w * n + 1); f = data[i]  # with nothing to the left, only the pixel above counts
        up = tuple((v + (u if f in (2, 4) else u // 2 if f == 3 else 0)) % 256 for v, u in zip(data[i + 1:i + 4], up)); out.append(up)
    return out
def corner(path): return left_edge(path)[0]

def grows(r):
    # A tiling window manager gives Marrow a size it didn't ask for. All of it must be drawn.
    pic = r.d + '/a.png'; r.config('theme = "light"\n'); r.drive(f'size 800 963\nwait 200\nidle\nwait 60\nshot {pic}\n')
    edge = left_edge(pic); yield 'a taller window is drawn to its bottom edge', (len(edge), edge[-1]), (1926, edge[0])

def settings(r):
    pic = r.d + '/a.png'; shot = f'idle\nwait 50\nshot {pic}\n'; call = json.dumps(dict(hook_event_name='PostToolUse', cwd='/w', tool_name='Bash', tool_use_id='toolu_1', tool_input={'command': 'make'}, tool_response='made'))
    r.drive(shot); yield 'dark without a config file', max(corner(pic)) < 60, True
    r.config('theme = "light"\n'); r.drive(shot); yield 'light when asked', min(corner(pic)) > 200, True
    r.config('save_output = false\n'); r.tool('hook', stdin=call); r.drive(typed('echo unsaved') + 'key 115 3\n' + typed('echo saved')[5:])
    yield 'save_output = false saves nothing until turned on, from agents either', [x['input'] for x in r.cmds()], ['echo saved']
    f = r.d + '/script'; open(f, 'w').write(typed('echo hidden')); r.config('theme = "light\n'); p = r.tool('drive', f)
    yield 'a broken file is reported, and nothing is saved', (p.returncode, 'config.toml:1' in p.stderr, len(r.cmds())), (0, True, 1)

def places(r):
    del r.env['MARROW_STORE']; r.tool('out'); usual = r.home + '/.local/share/marrow'
    yield 'data goes in ~/.local/share, for this user only', oct(os.stat(usual).st_mode & 0o777), '0o700'
    shutil.rmtree(usual); r.env['XDG_DATA_HOME'] = r.d + '/data'; r.tool('out')
    yield 'or in XDG_DATA_HOME', (os.path.isdir(r.d + '/data/marrow'), os.path.exists(usual)), (True, False)

def go(t):
    r = Run()
    try: return t.__name__, list(t(r))
    except Exception as e: return t.__name__, [(t.__name__ + ' ran', f'{type(e).__name__}: {e}', 'no error')]
    finally: r.done()

tests = [saves, errors, pipes, private, deletes, jobs, typing, burst, stops, drawing, selecting, hovering, steady, big, restart, agent, ends, resize, grows, settings, places]
if len(sys.argv) > 1: tests = [t for t in tests if t.__name__ in sys.argv[1:]]
bad = n = 0
with ThreadPoolExecutor(3) as ex:
    for name, checks in ex.map(go, tests):
        for what, got, want in checks:
            n += 1; ok = got == want; bad += not ok
            print(('ok    ' if ok else 'FAIL  ') + what + ('' if ok else f'\n      got  {got!r}\n      want {want!r}'))
print(f'{n - bad} of {n} passed'); sys.exit(bad > 0)
