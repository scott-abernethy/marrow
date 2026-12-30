#!/usr/bin/env python3
"""Key press to letter on screen, in an ordinary build of Marrow and a real zsh.

    python3 typing.py [MARROW ...]      each build twice, about 20 s a run

Opens a real window and types into it. Keep it in view and don't type while it runs.
Uses an empty home folder, so your settings, history and saved commands aren't touched.
"""
import os, shutil, subprocess as sp, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); D = tempfile.mkdtemp(prefix='marrow-typing-')
KEYS = 95 # fits on one line
sp.run(['cc', '-fobjc-arc', '-O2', '-dynamiclib', '-framework', 'AppKit', '-framework', 'Metal', '-framework', 'QuartzCore', H + '/typing.m', '-o', D + '/typing.dylib'], check=True)

def run(marrow):
    home = tempfile.mkdtemp(dir=D); log = home + '/log'
    open(home + '/.zshrc', 'w').write('PS1="> "\n')
    env = {'HOME': home, 'TMPDIR': home, 'PATH': '/usr/bin:/bin', 'SHELL': '/bin/zsh', 'LANG': 'en_US.UTF-8', 'MARROW_STORE': home + '/store',
           'DYLD_INSERT_LIBRARIES': D + '/typing.dylib', 'MARROW_TYPING': log, 'MARROW_KEYS': str(KEYS)}
    sp.run([marrow], env=env, cwd=home, timeout=60)
    L = [(x[0], float(x[1]), float(x[2]), int(x[3])) for x in map(str.split, open(log))]
    keys = [x[1] for x in L if x[0] == 'K']; frames = sorted(x[1:] for x in L if x[0] == 'P' and x[2] > 0)
    out = []
    for i, k in enumerate(keys):
        end = keys[i + 1] if i + 1 < len(keys) else k + .15
        w = next((x[1] for x in L if x[0] == 'W' and k < x[1] < end), None)
        r = next((x[1] for x in L if x[0] == 'R' and w and w < x[1] < end), None)
        before = [f for f in frames if f[0] < k]; size = before[-1][2] if before else 0
        p = next((f for f in frames if r and r < f[0] < end and f[2] > size), None)
        if p: out.append((w - k, r - w, p[0] - r, p[1] - p[0], p[1] - k, sum(k < f[0] <= p[0] for f in frames)))
    return len(keys), len(L and frames), out

def show(v): v = sorted(x * 1e3 for x in v); return f'{v[len(v) // 2]:6.1f} {v[int(len(v) * .95)]:6.1f}'
if __name__ == '__main__':
    builds = sys.argv[1:] or [H + '/../../app/build/marrow']; res = {b: [] for b in builds}
    for order in (builds, builds[::-1]):
        for b in order:
            n, f, got = run(os.path.abspath(b)); res[b] += got; print(f'{b}: {len(got)} of {n} keys matched, {f} frames', flush=True)
    for b, v in res.items():
        print(f'\n{b}\n  milliseconds                 median    p95')
        if not v: print('  nothing matched'); continue
        for i, name in enumerate(['key to shell', 'shell to echo', 'echo to frame sent', 'frame sent to screen', 'total, key to screen']): print(f'  {name:26}{show([x[i] for x in v])}')
        print(f'  frames per key            {sum(x[5] for x in v) / len(v):6.1f}')
    shutil.rmtree(D, ignore_errors=True)
