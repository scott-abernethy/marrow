#!/usr/bin/env python3
"""Marrow's speed tests: the same steps in Ghostty with zsh, bterm with fish, and Marrow with flesh.

    mise run speed                  all of it, three rounds: about 11 minutes
    mise run speed -- --quick       one round: about 4 minutes. For a look, not for a baseline
    mise run speed -- --save NAME   also keeps the results in tools/speed/results/NAME.json
    mise run speed -- --compare NAME   adds a column with Marrow's figures from then
    mise run speed -- --only marrow --tests typing,scroll

It opens real windows, one at a time, and types into them. Unlock the screen, plug the Mac in, and leave it
alone until it ends. Your settings, history, saved commands and clipboard aren't used. See docs/speed.md.
"""
import argparse, json, os, plistlib, re, select, shutil, signal, socket, statistics, subprocess as sp, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
KEEP = HERE + '/build' # built once: the probe, bterm, and a copy of Ghostty that lets the probe in
BLOOD_TAG = 'v0.0.26' # the same as mise.toml
CELLS = [118, 35] # columns and rows, unless warm_up finds otherwise
now = time.perf_counter # the clock that the probe uses too

ENVS = {'ghostty': 'Ghostty + zsh', 'bterm': 'bterm + fish', 'marrow': 'Marrow + flesh'}
TESTS = ['start', 'typing', 'paste', 'commands', 'print', 'scroll', 'rest']

# Name, what it is called in the results, the zsh line, and the line for fish and flesh if it differs.
LINES = [
    ('nothing', 'A program that does nothing', '{m}', None),
    ('ls', '`ls -la`, 500 files', 'ls -la files; {m}', None),
    ('git-status', '`git status`', 'git status; {m}', None),
    ('git-log', '`git log`, 200 commits', 'git --no-pager log --stat; {m}', None),
    ('grep', '`grep -rn`, 500 files', 'grep -rn needle files; {m}', None),
    ('pipe', '`cat \\| sort \\| uniq \\| wc`', 'cat files/* | sort | uniq -c | wc -l; {m}', None),
    ('cat', '`cat`, a 10 MB file', 'cat big.txt; {m}', None),
    ('cd', '`cd` there and back', 'cd files; cd ..; {m}', None),
    ('loop', 'A loop, 2,000 times', 'for i in $(seq 2000); do x=$i; done; {m}', 'for i in (seq 2000); set x $i; end; {m}'),
    ('programs', 'A loop that starts 50 programs', 'for i in $(seq 50); do /usr/bin/true; done; {m}', 'for i in (seq 50); /usr/bin/true; end; {m}'),
]

def out(*a): print(*a, flush=True)
def sh(*a, **k): return sp.run(a, check=True, capture_output=True, text=True, **k).stdout.strip()
def mid(v): return statistics.median(v) if v else None
def high(v): return sorted(v)[min(len(v) - 1, int(len(v) * .95))] if v else None

# --- getting ready

def newer(a, *of): return os.path.exists(a) and all(os.path.getmtime(a) > os.path.getmtime(b) for b in of)

def prepare(envs):
    os.makedirs(KEEP, exist_ok=True)
    if not newer(KEEP + '/probe.dylib', HERE + '/probe.m'):
        sh('cc', '-fobjc-arc', '-O2', '-dynamiclib', *sum((['-framework', f] for f in ['AppKit', 'IOSurface', 'Metal', 'QuartzCore']), []), HERE + '/probe.m', '-o', KEEP + '/probe.dylib')
    if not newer(KEEP + '/mark', HERE + '/mark.c'): sh('cc', '-O2', HERE + '/mark.c', '-o', KEEP + '/mark')
    if 'ghostty' in envs: prepare_ghostty()
    if 'bterm' in envs: prepare_bterm()
    if 'marrow' in envs and not os.path.exists(ROOT + '/app/build/marrow'): sys.exit('Marrow isn\'t built. Run `mise run build` first.')

def prepare_ghostty():
    """macOS lets nothing load into an app with a hardened signature. So this signs a copy for this computer only.
    The installed app isn't touched, and the program in the copy is the same."""
    src, app = os.environ.get('GHOSTTY_APP', '/Applications/Ghostty.app'), KEEP + '/Ghostty.app'
    if not os.path.exists(src): sys.exit('Ghostty isn\'t installed. Leave it out with --only, or set GHOSTTY_APP.')
    def version(p): return plistlib.load(open(p + '/Contents/Info.plist', 'rb'))['CFBundleVersion']
    if os.path.exists(app) and version(app) == version(src): return
    shutil.rmtree(app, ignore_errors=True)
    sh('cp', '-Rc', src, app)
    sh('codesign', '--force', '--deep', '--sign', '-', app)

def prepare_bterm():
    """bterm isn't released as an app, so it is built from Blood's source, with none of our patches."""
    if os.path.exists(KEEP + '/bterm-' + BLOOD_TAG): return
    src = KEEP + '/blood'
    if not os.path.exists(src):
        out('Getting Blood\'s source, once...')
        sh('git', '-c', 'advice.detachedHead=false', 'clone', '-q', '--depth', '1', '--branch', BLOOD_TAG, os.environ.get('BLOOD_SOURCE', 'https://github.com/anomalyco/blood'), src)
    out('Building bterm, once...')
    r = sp.run(['mise', 'exec', '--', 'blood', 'build', 'bterm.main', '-o', KEEP + '/bterm-' + BLOOD_TAG], cwd=src + '/apps/bterm', env={**os.environ, 'MISE_CONFIG_FILE': ROOT + '/mise.toml'}, capture_output=True, text=True)
    if r.returncode: sys.exit('bterm didn\'t build:\n' + (r.stdout + r.stderr)[-2000:])

def fixture(d):
    """The same files and git history every time."""
    os.makedirs(d + '/files')
    for i in range(500):
        open(f'{d}/files/file-{i:03}.txt', 'w').write(''.join(f'line {j} of file {i} {"needle" if j == 7 else "straw"} {(i * j) % 97}\n' for j in range(40)))
    with open(d + '/big.txt', 'w') as f:
        for i in range(125000): f.write(f'{i:08} the quick brown fox jumps over the lazy dog, and then does it again\n')
    git = dict(cwd=d, env={'PATH': '/usr/bin:/bin', 'HOME': d, 'GIT_CONFIG_NOSYSTEM': '1'})
    sh('git', 'init', '-q', '-b', 'main', **git)
    s = []
    for i in range(200):
        body = f'change {i}\n'
        s.append(f'commit refs/heads/main\ncommitter A <a@example.com> {1700000000 + i * 3600} +0000\ndata {len(body)}\n{body}M 100644 inline log-{i % 20}.txt\ndata {len(body)}\n{body}\n')
    sp.run(['git', 'fast-import', '--quiet'], input=''.join(s), text=True, check=True, **git)
    sh('git', 'reset', '-q', **git)

# --- one window

class Window:
    def __init__(self, env, work):
        self.env, self.work, self.seen, self.buf, self.n = env, work, [], b'', 0
        self.home = tempfile.mkdtemp(prefix=env + '-', dir=work); path = self.home + '/s'
        fixture(self.home + '/work')
        for f in '.zshrc', '.hushlogin': open(f'{self.home}/{f}', 'w').close()
        os.makedirs(self.home + '/bin')
        os.symlink(KEEP + '/mark', self.home + '/bin/m')
        os.symlink(sh('xcrun', '-f', 'git'), self.home + '/bin/git') # and not the slow stand-in in /usr/bin
        listen = socket.socket(socket.AF_UNIX); listen.bind(path); listen.listen(1); listen.settimeout(15)
        fish = shutil.which('fish') or sys.exit('fish isn\'t installed, and bterm is tested with it.')
        shell = fish if env == 'bterm' else '/bin/zsh'
        e = {'HOME': self.home, 'PWD': self.home + '/work', 'TMPDIR': self.home, 'PATH': f'{self.home}/bin:/usr/bin:/bin:/usr/sbin:/sbin', 'SHELL': shell, 'LANG': 'en_US.UTF-8', 'USER': os.environ['USER'], 'LOGNAME': os.environ['USER'],
             'GIT_CONFIG_NOSYSTEM': '1', 'XDG_CONFIG_HOME': self.home + '/.config', 'XDG_DATA_HOME': self.home + '/.local/share', 'XDG_STATE_HOME': self.home + '/.local/state', 'XDG_CACHE_HOME': self.home + '/.cache',
             'MARROW_STORE': self.home + '/store', 'MARROW_PROMPT': 'flesh-shell', 'MARROW_SPEED': path, 'DYLD_INSERT_LIBRARIES': KEEP + '/probe.dylib'}
        size = CELLS
        if env == 'ghostty':
            a = [KEEP + '/Ghostty.app/Contents/MacOS/ghostty', '--config-default-files=false', f'--window-width={size[0]}', f'--window-height={size[1]}', '--window-save-state=never', '--auto-update=off',
                 '--confirm-close-surface=false', '--cursor-style-blink=false', '--shell-integration-features=no-cursor', f'--working-directory={self.home}/work', f'--command={shell}']
        elif env == 'bterm':
            open(self.home + '/bterm.toml', 'w').write('cursor_blink = false\nconfirm_close = false\n')
            a = [KEEP + '/bterm-' + BLOOD_TAG, '--config', self.home + '/bterm.toml', '--cols', str(size[0]), '--rows', str(size[1]), '--dir', self.home + '/work']
        else: a = [os.environ.get('MARROW', ROOT + '/app/build/marrow')]
        self.began = now()
        self.p = sp.Popen(a, env=e, cwd=self.home + '/work', stdin=sp.DEVNULL, stdout=open(self.home + '/out', 'w'), stderr=sp.STDOUT)
        try: self.s = listen.accept()[0]
        except TimeoutError: self.p.kill(); raise RuntimeError(f'the probe didn\'t load into {env}: ' + open(self.home + '/out').read()[-500:])
        finally: listen.close()

    def order(self, *a): self.s.sendall(('\t'.join(map(str, a)) + '\n').encode())
    def hear(self, wait):
        """Reads what has arrived, waiting at most this long."""
        if not select.select([self.s], [], [], max(0, wait))[0]: return
        d = self.s.recv(1 << 20)
        if not d: raise RuntimeError(f'{self.env} closed early')
        *whole, self.buf = (self.buf + d).split(b'\n')
        for l in whole:
            k, *r = l.decode(errors='replace').split(' ', 1); self.seen.append([k] + (r[0].split(' ') if r else []))
    def until(self, test, wait=20):
        end, i = now() + wait, 0
        while True:
            for x in self.seen[i:]:
                if test(x): return x
            i = len(self.seen)
            if now() > end: return None
            self.hear(min(.05, end - now()))
    def rest(self, s):
        end = now() + s
        while now() < end: self.hear(end - now())
    def quiet(self, s=.15, most=3):
        """Waits until no frame has been drawn for a while."""
        end, last, n = now() + most, now(), None
        while now() < end and now() - last < s:
            self.hear(.02); c = sum(x[0] == 'S' for x in self.seen)
            if c != n: n, last = c, now()
    def clear(self): self.rest(.02); self.seen = []
    def frames(self): return sorted((float(x[1]), float(x[2]), float(x[3]), int(x[4])) for x in self.seen if x[0] == 'S')
    def times(self, k): return [float(x[1]) for x in self.seen if x[0] == k]

    def mark(self): self.n += 1; return f'n{self.n}'
    def line(self, text, name='', wait=30):
        """Enters a line. The time is from Return to the marker at its end reaching the terminal."""
        name = self.mark() if name == '' else name; self.clear()
        self.order('line', text.replace('{m}', f'm {name}')); self.rest(.12); self.quiet()
        self.seen = []; self.order('return')
        if not name: return
        m = self.until(lambda x: x[0] == 'M' and x[2] == name, wait)
        if not m: raise RuntimeError(f'{self.env} didn\'t finish: {text}')
        return float(m[1]) - self.times('K')[0]
    def close(self):
        try: self.order('quit')
        except OSError: pass
        try: self.p.wait(3)
        except sp.TimeoutExpired: self.p.kill()

def warm_up(envs, work):
    """Opens each app once, uncounted: macOS checks a new app the first time. The others then match the size of
    Marrow's text area, which it doesn't let us choose."""
    for e in sorted(envs, key=lambda e: e != 'marrow'):
        w = Window(e, work)
        try:
            t_start(w)
            if e == 'marrow': w.line('stty size > size; {m}'); CELLS[:] = map(int, reversed(open(w.home + '/work/size').read().split()))
        finally: w.close()

# --- the tests. Each returns {name: [values]}

def t_start(w):
    got = {}
    first = w.until(lambda x: x[0] == 'W', 15)
    if not first: raise RuntimeError(f'{w.env} opened no window')
    w.order('front'); w.order('type', 'm go')
    m = w.until(lambda x: x[0] == 'M' and x[2] == 'go', 10)
    got['start.window'] = [(float(first[1]) - w.began) * 1e3]
    if not m: raise RuntimeError(f'{w.env} lost a line typed while it opened')
    got['start.line'] = [(float(m[1]) - w.began) * 1e3]
    w.rest(1.2); w.quiet()
    return got

def typed(w, name, keys=60):
    w.clear(); w.order('keys', keys, 120)
    w.until(lambda x: x[0] == 'E', 30); w.rest(.3)
    K, F = w.times('K'), w.frames(); ready, seen = [], []
    for k, end in zip(K, K[1:] + [K[-1] + .15]):
        before = [f for f in F if f[0] < k]
        f = next((f for f in F if k < f[0] < end and (not before or f[3] > before[-1][3])), None)
        if f:
            ready.append((f[1] - k) * 1e3)
            if f[2] > 0: seen.append((f[2] - k) * 1e3)
    w.order('erase', keys + 5); w.rest(.5); w.quiet()
    return {name + '.ready': ready, name + '.seen': seen, name + '.matched': [100 * len(ready) / keys]}

def t_typing(w): return typed(w, 'typing')

def t_paste(w):
    got, name = {'paste.prompt': [], 'paste.program': []}, None
    for _ in range(3):
        name = w.mark(); w.clear(); w.order('line', f'm {name} ' + 'some words ' * 270) # 3 KB, which fits in the window
        w.rest(.3); w.quiet(.3, 10); F, k = w.frames(), w.times('K')[0]
        # The last frame that differs from the one before it. Later ones only redraw the same thing.
        F = [b for a, b in zip([(0, 0, 0, 0)] + F, F) if b[0] > k and b[3] != a[3]]
        w.order('return')
        if not F or not w.until(lambda x: x[0] == 'M' and x[2] == name, 20): raise RuntimeError(f'{w.env} lost a paste at the prompt')
        got['paste.prompt'].append((F[-1][1] - k) * 1e3); w.quiet()
    # All one line, because bterm and Marrow stop to ask about a paste of several, and that isn't speed.
    n = 1_000_000; path = w.home + '/paste.txt'
    open(path, 'w').write(('some words to paste, over and over and over again, until there are plenty ' * (n // 74 + 1))[:n])
    for _ in range(2):
        name = w.mark(); w.clear(); w.line(f'{PY} {HERE}/guest.py take {n} {name}', name + '-ready')
        w.rest(.4); w.clear(); w.order('paste', path)
        m = w.until(lambda x: x[0] == 'M' and x[2] == name, 25)
        if not m: raise RuntimeError(f'{w.env} lost part of a 1 MB paste')
        got['paste.program'].append(n / 1e6 / (float(m[1]) - w.times('K')[0])); w.rest(.3); w.quiet()
    return got

def t_commands(w):
    got = {}
    # A command that fails is quick, so first see that they work here.
    w.line('ls files | wc -l > ../check; git --no-pager log --oneline | wc -l >> ../check; grep -r needle files | wc -l >> ../check; {m}')
    if (c := open(w.home + '/check').read().split()) != ['500', '200', '500']: raise RuntimeError(f'{w.env}: the test commands don\'t work: {c}')
    for _ in range(3):
        for k, _, zsh, fish in LINES:
            got.setdefault('run.' + k, []).append(w.line(zsh if w.env == 'ghostty' or not fish else fish) * 1e3); w.quiet()
    # Ten lines, each entered as soon as the last one has finished.
    for _ in range(3):
        w.clear(); names = [w.mark() for _ in range(10)]
        for n in names:
            w.order('type', 'm ' + n)
            m = w.until(lambda x: x[0] == 'M' and x[2] == n, 3)
            if not m: break
        got.setdefault('run.lost', []).append(0 if m else 1)
        if m: got.setdefault('run.ten', []).append((float(m[1]) - w.times('K')[0]) * 1e3)
        w.quiet()
    return got

def t_print(w):
    path = f'{w.home}/print'; w.clear(); w.line(f'{PY} {HERE}/guest.py print {path}', None)
    end = now() + 60
    while not os.path.exists(path) and now() < end: w.rest(.1); w.seen = []
    if not os.path.exists(path): raise RuntimeError(f'{w.env} didn\'t finish printing')
    r = json.load(open(path)); w.size = r.pop('size'); w.rest(.5); w.quiet()
    return {'print.' + k: v for k, v in r.items()}

def t_scroll(w):
    # Something to scroll through: 15 lines, 60 rows each.
    for _ in range(15): w.line('grep -rn needle files | head -60; {m}')
    w.rest(.5); w.quiet(); w.clear()
    got = {}
    w.order('scroll', 250, 8, 30); w.until(lambda x: x[0] == 'E', 10); stop = now(); w.rest(.3)
    K, F = w.times('K'), [f for f in w.frames()]
    F = [f for f in F if K[0] < f[0] < K[-1] + .1]
    # A frame that is the same as the last one would mean the end was reached, so this counts what was drawn, and says how evenly.
    if len(F) < 20: raise RuntimeError(f'{w.env} drew only {len(F)} frames while scrolling')
    gaps = [(b[1] - a[1]) * 1e3 for a, b in zip(F, F[1:])]
    lag = [(next((f[1] for f in F if f[0] > k), k) - k) * 1e3 for k in K if F[-1][0] > k]
    got['scroll.fps'] = [len(gaps) / (F[-1][1] - F[0][1])]; got['scroll.gap'] = [high(gaps)]; got['scroll.ready'] = lag
    w.order('scroll', 260, 8, -40); w.until(lambda x: x[0] == 'E', 10); w.quiet()
    return got

def t_rest(w):
    # After everything else, so there is plenty of saved output, and typing should be no slower for it.
    got = typed(w, 'typing-later', 40)
    w.rest(4); a = cpu(w.p.pid); t = now(); w.rest(5); b = cpu(w.p.pid)
    m = re.search(r'phys_footprint:\s+([\d.]+) (\w+)', sp.run(['footprint', str(w.p.pid)], capture_output=True, text=True).stdout)
    got['rest.cpu'] = [(b - a) / (now() - t) * 100]
    if m: got['rest.memory'] = [float(m[1]) * {'KB': 1 / 1024, 'MB': 1, 'GB': 1024}[m[2]]]
    return got
def cpu(pid):
    t = 0
    for i, x in enumerate(reversed(sh('ps', '-o', 'cputime=', '-p', str(pid)).split(':'))): t += float(x) * 60 ** i
    return t

# --- the results. (name, heading, unit, better)

ROWS = [('Opening', None), ('start.window', 'Open a window', 'ms'), ('start.line', 'Open it and run a first line', 'ms'),
        ('Typing: key press to the letter being drawn', None), ('typing.ready', 'New window', 'ms'), ('typing.ready:95', 'New window, slowest 5%', 'ms'), ('typing-later.ready', 'After all the tests below', 'ms'), ('typing.seen', 'New window, until it is on the screen', 'ms'),
        ('Pasting', None), ('paste.prompt', '3 KB at the prompt, until it is drawn', 'ms'), ('paste.program', '1 MB into a program', 'MB/s'),
        ('Running: Return to the end of the output', None)] + [('run.' + k, t, 'ms') for k, t, _, _ in LINES] + [('run.ten', 'Ten lines, each typed as the last ends', 'ms'), ('run.lost:mean', 'Sets of ten that lost a line', '%'),
        ('Printing', None), ('print.plain', 'Plain text', 'MB/s'), ('print.colour', 'Coloured text', 'MB/s'), ('print.unicode', 'Unicode text', 'MB/s'), ('print.moves', 'Cursor movement', 'MB/s'),
        ('Scrolling back', None), ('scroll.fps', 'Frames a second', 'fps'), ('scroll.gap', 'Longest wait between frames (95%)', 'ms'), ('scroll.ready', 'Scroll to a new frame', 'ms'),
        ('At rest, after everything', None), ('rest.cpu', 'CPU', '%'), ('rest.memory', 'Memory', 'MB')]

def value(r, k):
    k, _, p = k.partition(':'); v = r.get(k)
    return None if not v else 100 * sum(v) / len(v) if p == 'mean' else high(v) if p else mid(v)
def show(v, unit): return '–' if v is None else '0' if v == 0 else f'{v:.2f} {unit}' if v < 1 else f'{v:.1f} {unit}' if v < 10 else f'{v:,.0f} {unit}'
def table(res, old=None):
    envs = [e for e in ENVS if e in res]; L = []
    for row in ROWS:
        if row[1] is None: L += ['', f'### {row[0]}', '', '| | ' + ' | '.join(ENVS[e] for e in envs) + (' | Marrow before |' if old else ' |'), '|---' * (len(envs) + 1 + bool(old)) + '|']; continue
        k, t, unit = row; v = [value(res[e], k) for e in envs]
        if any(x is not None for x in v): L.append(f'| {t} | ' + ' | '.join(show(x, unit) for x in v) + (f' | {show(value(old.get("marrow", {}), k), unit)} |' if old else ' |'))
    # Leaves out headings with nothing under them.
    s = '\n'.join(L) + '\n'
    return re.sub(r'\n### [^\n]*\n\n\|[^\n]*\n\|[-|]*\n(?=\n|$)', '', s).strip()

def locked():
    r = plistlib.loads(sp.run(['ioreg', '-n', 'Root', '-d1', '-a'], capture_output=True).stdout)
    return bool(r.get('IOConsoleLocked'))
def facts(size):
    g = plistlib.load(open('/Applications/Ghostty.app/Contents/Info.plist', 'rb'))['CFBundleShortVersionString'] if os.path.exists('/Applications/Ghostty.app') else None
    return {'when': time.strftime('%Y-%m-%d %H:%M'), 'marrow': sh('git', '-C', ROOT, 'rev-parse', '--short', 'HEAD') + ('+' if sh('git', '-C', ROOT, 'status', '--porcelain', '--', 'app') else ''),
            'ghostty': g, 'blood': BLOOD_TAG, 'fish': sh('fish', '--version').split()[-1] if shutil.which('fish') else None, 'macos': sh('sw_vers', '-productVersion'), 'chip': sh('sysctl', '-n', 'machdep.cpu.brand_string'),
            'on_battery': 'Battery' in sh('pmset', '-g', 'batt').split('\n')[0], 'cells': size}

def main():
    global PY
    PY = os.path.realpath(sys.executable)
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--quick', action='store_true'); p.add_argument('--rounds', type=int); p.add_argument('--save'); p.add_argument('--compare')
    p.add_argument('--only', default=','.join(ENVS)); p.add_argument('--tests', default=','.join(TESTS)); p.add_argument('--even-if-locked', action='store_true')
    o = p.parse_args(); envs, tests = o.only.split(','), o.tests.split(',')
    if set(envs) - set(ENVS) or set(tests) - set(TESTS): p.error('choose from ' + ', '.join(ENVS) + ' and ' + ', '.join(TESTS))
    prepare(envs)
    if locked() and not o.even_if_locked: sys.exit('The screen is locked. Nothing is drawn then, so unlock it first.')
    work = tempfile.mkdtemp(prefix='speed-', dir='/tmp') # short, because socket paths must be
    awake = sp.Popen(['caffeinate', '-dimsu', '-w', str(os.getpid())])
    res, problems, size = {e: {} for e in envs}, [], None
    try:
        warm_up(envs, work)
        for i in range(o.rounds or (1 if o.quick else 3)):
            for e in envs[i % len(envs):] + envs[:i % len(envs)]: # each goes first in turn
                t = now(); w = None
                try:
                    w = Window(e, work)
                    for k in ['start'] + [x for x in tests if x != 'start']:
                        for n, v in globals()['t_' + k](w).items(): res[e].setdefault(n, []).extend(v)
                    if hasattr(w, 'size'): size = {**(size or {}), e: w.size}
                except RuntimeError as x: problems.append(str(x)); out('  problem:', x)
                finally:
                    if w: w.close()
                out(f'round {i + 1}, {ENVS[e]}: {now() - t:.0f} s')
    finally:
        awake.terminate(); shutil.rmtree(work, ignore_errors=True)
    f = facts(size); old = json.load(open(o.compare if os.path.exists(o.compare) else f'{HERE}/results/{o.compare}.json'))['results'] if o.compare else None
    out('\n' + table(res, old)); out('\n' + json.dumps(f))
    if problems: out('\n- '.join(['\nProblems:'] + problems))
    if o.save:
        os.makedirs(HERE + '/results', exist_ok=True); path = f'{HERE}/results/{o.save}.json'
        json.dump({'facts': f, 'problems': problems, 'results': {e: {k: [round(x, 2) for x in v] for k, v in r.items()} for e, r in res.items()}}, open(path, 'w')); out('Saved', path)
    sys.exit(bool(problems))
if __name__ == '__main__': main()
