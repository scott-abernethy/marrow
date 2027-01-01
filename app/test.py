"""End-to-end tests: the real app, with no window. Run with `mise run test`, or `test.py NAME...` for some."""
import json, os, shutil, subprocess, sys, tempfile, time, zlib
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); BIN = HERE + '/build/marrow'
# Modifiers as Blood numbers them: Marrow's own keys (Cmd, or Ctrl-Shift on Linux), and Ctrl.
OWN, CTRL = (1, 8) if sys.platform == 'darwin' else (3, 1)

class Run:
    def __init__(s):
        s.d = os.path.realpath(tempfile.mkdtemp(prefix='marrow-e2e-')); s.home = s.d + '/home'; os.mkdir(s.home); s.store = s.d + '/store/Marrow'
        open(s.home + '/.zshrc', 'w').write('PATH=/usr/bin:/bin\n')
        s.rc = s.home + '/.config/marrow/config.flesh'; s.config(''); open(s.rc, 'w').write('set -gx PATH /usr/bin /bin\nalias hi "echo hello"\nfunction greet; echo "hi $argv"; end\n')
        s.env = {'HOME': s.home, 'PATH': '/usr/bin:/bin', 'TMPDIR': s.d, 'MARROW_STORE': s.store, 'LANG': 'en_US.UTF-8', 'SHELL': '/bin/zsh', 'PWD': '/'}
    def drive(s, script, t=50):
        f = s.d + '/script'; open(f, 'w').write(script.replace(' OWN\n', f' {OWN}\n').replace(' CTRL\n', f' {CTRL}\n'))
        r = subprocess.run([BIN, 'drive', f], env=s.env, cwd=s.home, capture_output=True, text=True, timeout=t)
        assert r.returncode == 0, (r.returncode, r.stderr[-500:])
        return r.stdout
    def config(s, text):
        d = s.home + '/.config/marrow'; os.makedirs(d, exist_ok=True); open(d + '/config.toml', 'w').write(text)
    def tool(s, *a, stdin=''): return subprocess.run([BIN, *a], env=s.env, cwd=s.home, input=stdin, capture_output=True, text=True, timeout=20)
    def cmds(s):
        out = {}
        if os.path.exists(s.store + '/commands.jsonl'):
            for l in open(s.store + '/commands.jsonl'): r = json.loads(l); out[r['id']] = r
        return list(out.values())
    def out(s, r): return open(f"{s.store}/out/{r['id']}", 'rb').read().decode()
    def done(s): shutil.rmtree(s.d, ignore_errors=True)

def typed(*lines): return 'idle\n' + ''.join(f'type {l}\nenter\nidle\n' for l in lines)

def saves(r):
    r.drive(typed('echo one', 'cd /usr; false', 'pwd', "sh -c 'exit 3'"))
    c = r.cmds(); yield 'saves each command', [x['input'] for x in c], ['echo one', 'cd /usr; false', 'pwd', "sh -c 'exit 3'"]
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
    r.drive(typed('ls /nope', 'echo builtin >&2', "sh -c 'echo a; echo b >&2; test -t 0 && test -t 1 && test -t 2'", 'echo quiet 2>/dev/null >&2'))
    c = r.cmds(); yield 'error output from programs is kept', r.out(c[0]), subprocess.run(['ls', '/nope'], env=r.env, capture_output=True, text=True).stderr.replace('\n', '\r\n')
    yield 'and from the shell itself', (r.out(c[1]), c[1]['exit']), ('builtin\r\n', 0)
    yield 'all three streams are the terminal', (r.out(c[2]), c[2]['exit']), ('a\r\nb\r\n', 0)
    yield 'a redirect still works', r.out(c[3]), ''

def pipes(r):
    s = r.drive(typed('seq 5', 'out | wc -l') + 'key 63232 OWN\nkey 63232 OWN\nkey 112 OWN\ntype tail -1\nenter\nidle\n')
    c = r.cmds(); yield 'a result pipes into a new command', r.out(c[1]).strip(), '5'
    yield 'the Pipe key does too', (c[2]['input'].endswith('| tail -1'), r.out(c[2]).strip()), (True, '5')

def private(r):
    r.drive(typed('true', ' echo secret1', 'echo kept') + 'key 115 3\n' + 'type echo secret2\nenter\nidle\nkey 115 3\ntype echo later\nenter\nidle\n')
    c = r.cmds(); yield 'a leading space and pausing leave commands out', [x['input'] for x in c][1:], ['echo kept', 'echo later']
    yield 'their output is nowhere on disk', subprocess.run(['grep', '-rl', 'secret', r.store], capture_output=True, text=True).stdout, ''

def deletes(r):
    r.drive(typed('echo keep', 'echo drop-me') + 'key 63232 OWN\nkey 127 OWN\nwait 50\n')
    yield 'delete removes one command', [x['input'] for x in r.cmds()], ['echo keep']
    yield 'and every trace of it', subprocess.run(['grep', '-rl', 'drop-me', r.store], capture_output=True, text=True).stdout, ''
    yield 'and its file', len(os.listdir(r.store + '/out')), 1

def undoes(r):
    r.drive(typed('echo a', 'seq 3', 'echo c') + 'key 63232 OWN\nkey 63232 OWN\nkey 127 OWN\nwait 50\nkey 122 OWN\nwait 50\n')
    c = r.cmds(); yield 'a deleted command comes back in its place', ([x['input'] for x in c], r.out(c[1])), (['echo a', 'seq 3', 'echo c'], '1\r\n2\r\n3\r\n')
    r.drive('idle\nkey 63232 OWN\nkey 127 OWN\nwait 50\nclick 950 15\nwait 50\n')
    yield 'its button does too', len(r.cmds()), 3
    r.drive('idle\nkey 63232 OWN\nkey 127 OWN\nwait 10400\nkey 122 OWN\nwait 50\n')
    yield 'but only for a moment', [x['input'] for x in r.cmds()], ['echo a', 'seq 3']
    r.drive('idle\n' + lines('sleep 0.8') + 'prompt\n' + lines('echo later') + 'prompt\nkey 63232 OWN\nkey 127 OWN\nwait 50\nkey 122 OWN\nidle\n')
    yield 'a queued line that comes back still runs', (r.cmds()[-1]['input'], r.out(r.cmds()[-1])), ('echo later', 'later\r\n')
    r.drive('idle\nkey 115 3\n' + typed('echo hidden')[5:] + 'key 63232 OWN\nkey 127 OWN\nwait 50\nkey 122 OWN\nwait 50\n')
    yield 'one that was not saved still is not', subprocess.run(['grep', '-rl', 'hidden', r.store], capture_output=True, text=True).stdout, ''

def letting_go(r):
    # Typing at the prompt, or Esc, lets go of the selected card, so Marrow's keys are about the line.
    two = typed('echo one', 'echo two') + 'key 63232 OWN\n'
    r.drive(two + 'type echo typed\nwait 100\nkey 127 OWN\nwait 100\ntype echo new\nenter\nidle\n')
    yield 'the delete key never deletes a card while typing', [x['input'] for x in r.cmds()], ['echo one', 'echo two', 'echo new' if CTRL == 8 else 'echo typedecho new']
    r.drive('idle\nkey 63232 OWN\ntype echo mine\nwait 100\nkey 13 OWN\nwait 300\nidle\n')
    yield 'and Return runs the line, not the card', (r.cmds()[-1]['input'], [x for x in r.cmds() if x.get('again')]), ('echo mine', [])
    n = len(r.cmds()); r.drive('idle\nkey 63232 OWN\nkey 27\nwait 100\nkey 127 OWN\nwait 100\n')
    yield 'Esc lets go of a finished card', len(r.cmds()), n

def leaving(r):
    # `frames` prints only if Marrow is still open.
    asks = lambda before, how: len(r.drive('idle\n' + before + how + 'wait 100\nframes\n').splitlines())
    slow = lines('sleep 30') + 'wait 300\n'; w = 'key 119 OWN\nwait 50\n'
    yield 'quitting asks if something is running', [asks(slow, x) for x in (w, 'close\nwait 50\n')], [1, 1]
    yield 'and asking twice quits', [asks(slow, x) for x in (w * 2, 'close\nwait 50\n' * 2)], [0, 0]
    yield 'but not holding the key down', asks(slow, w + f'key 119 {OWN + 16}\n' * 3), 1
    yield 'and Esc or typing takes it back', [asks(slow, w + x + w) for x in ('key 27\n', 'type x\n')], [1, 1]
    yield 'its buttons work', [asks(slow, w + f'click {x} 15\nwait 50\n' + z) for x, z in ((930, w), (870, ''))], [1, 0]
    yield 'a paused command counts', asks(slow + 'key 122 CTRL\nwait 500\n', w), 1
    yield 'a watch counts', asks(typed('echo hi')[5:] + 'key 63232 OWN\nkey 101 OWN\nwait 100\n', w), 1
    yield 'with nothing running it just quits', asks(typed('echo hi')[5:], w), 0

def opening(r):
    # Only if the heading is at the top of the window is its Copy button there to be clicked.
    s = r.drive(typed('echo a', 'seq 60', 'echo b') + 'key 63232 OWN\nkey 63232 OWN\nkey 111 OWN\nwait 200\nclick 845 49\nwait 50\ncopied\n')
    yield 'an opened result starts at the top of the window', s.split()[:3], ['copied:', '1', '2']

def jobs(r):
    r.drive(typed("sh -c 'sleep 0.4; echo late' &", 'echo now') + 'wait 700\n' + typed('echo end'))
    c = r.cmds(); yield 'a background job writes to its own command', ['late' in r.out(x) for x in c], [True, False, False]
    yield 'later commands are clean', r.out(c[1]), 'now\r\n'

def typing(r):
    r.drive('idle\ntype sleep 0.5\nenter\nwait 150\ntype echo a\nenter\ntype echo b\nenter\nwait 900\nidle\n')
    yield 'typing ahead runs in order', [x['input'] for x in r.cmds()], ['sleep 0.5', 'echo a', 'echo b']
def burst(r):
    r.drive('idle\n' + ''.join(f'type echo {i}\nenter\n' for i in range(12)) + 'wait 1500\nidle\n')
    yield 'a burst of commands loses nothing', [x['input'] for x in r.cmds()], [f'echo {i}' for i in range(12)]
def stops(r):
    r.drive('idle\ntype sleep 20\nenter\nwait 300\nkey 99 CTRL\nidle\ntype cat\nenter\nwait 200\nkey 63232 OWN\ntype hi\nenter\nwait 100\nkey 100 CTRL\nidle\n')
    c = r.cmds(); yield 'Ctrl-C reaches the program', c[0]['exit'], 130
    yield 'a program can read what is typed', r.out(c[1]).replace('\r', '').startswith('hi\nhi\n'), True

def drawing(r):
    # The program doesn't echo, so a key press has nothing to show and must not cost a frame:
    # it would delay the frame with the letter. See docs/step-2.md.
    s = r.drive(typed(*['seq 200'] * 4) + 'type stty raw -echo; dd bs=1 count=9 of=/dev/null 2>/dev/null; stty sane\nenter\nwait 300\nframes\n' + 'type x\nwait 40\n' * 5 + 'frames\nscroll 300\nwait 60\nframes\ntype x\nwait 60\nframes\n')
    a, b, c, d = [int(x.split()[1]) for x in s.splitlines()]
    yield 'a key press alone draws nothing', b - a, 0
    yield 'scrolling draws, and typing then returns to the end', (c > b, d > c), (True, True)
    s = r.drive('idle\nwait 100\nframes\ntype x\nwait 60\nframes\n'); a, b = [int(x.split()[1]) for x in s.splitlines()]
    yield 'a letter that appears is drawn', b > a, True

def selecting(r):
    s = r.drive(typed('echo one', 'echo two') + 'key 63232 CTRL\nkey 63232 CTRL\nkey 63233 CTRL\nkey 99 OWN\ncopied\n' if CTRL == 1 else typed('echo one', 'echo two') + 'key 63232 OWN\nkey 99 OWN\ncopied\n')
    yield 'arrows select a command', s.strip(), 'copied: two'
    if CTRL == 1:
        r.drive("idle\ntype stty raw -echo; dd bs=1 count=6 2>/dev/null | cat -v; stty sane\nenter\nwait 300\nkey 63232 CTRL\nidle\n")
        yield 'a running program still gets Ctrl-Up', '1;5A' in r.out(r.cmds()[-1]), True
def hovering(r):
    s = r.drive(typed('echo one', 'echo two') + 'wait 60\nframes\nmove 100 50\nwait 60\nframes\nmove 120 52\nwait 60\nframes\nmove -1 -1\nwait 60\nframes\n')
    a, b, c, d = [int(x.split()[1]) for x in s.splitlines()]
    yield 'pointing at a command draws once, and again on leaving', (b - a, c - b, d - c), (1, 0, 1)

def buttons(r):
    # In a window 980 wide, the three dots are at 951, and what is under it starts below the heading.
    s = r.drive(typed('echo one', 'echo two') + 'move 100 50\nclick 848 49\nwait 50\ncopied\n')
    yield 'pointing at a card is enough to use its buttons', s.strip(), 'copied: one'
    r.drive('idle\nclick 893 49\nwait 600\ntype echo three\nenter\nidle\n')
    c = r.cmds(); yield 'and running it again leaves the prompt with the keys', ([x['input'] for x in c if x.get('again')], c[-1]['input']), (['echo one'], 'echo three')
    more = 'idle\nclick 951 49\nwait 50\n'; row = lambda n: f'click 800 {49 + 15 + 4 + 13 + 26 * n}\nwait 100\n'
    r.drive(more + row(1) + 'type  and more\nenter\nidle\n')
    yield 'its menu can put it back at the prompt', r.cmds()[-1]['input'], 'echo one and more'
    n = len(r.cmds()); r.drive(more + 'key 27\nwait 50\n' + row(3) + more[5:] + 'click 300 400\n' + row(3))
    yield 'Esc or a click elsewhere closes the menu', len(r.cmds()), n
    r.drive(more + row(3)); yield 'and it can delete', 'echo one' in [x['input'] for x in r.cmds()], False

def where(r):
    git = f'cd {r.home}; mkdir -p repo/sub; git init -q -b first repo; git -C repo -c user.name=a -c user.email=a@b.c commit -q --allow-empty -m x; git -C repo worktree add -q -b other ../tree'
    subprocess.run(['/bin/sh', '-c', git], env=r.env, check=True)
    at = lambda s: [x[7:].replace(os.path.realpath(r.home), '~') for x in s.splitlines() if x.startswith('where: ')]
    s = r.drive('idle\nwhere\n' + typed('cd repo/sub')[5:] + 'where\n' + typed('git switch -qc second')[5:] + 'where\n' + typed('cd ../../tree')[5:] + 'where\n' + typed('cd /usr')[5:] + 'where\n')
    yield 'the folder and branch are shown under the prompt', at(s), ['~', '~/repo/sub · first', '~/repo/sub · second', '~/tree · other', '/usr']
    s = r.drive('idle\n' + typed('cd repo')[5:] + lines('sleep 0.5; git switch -q first') + 'prompt\n' + 'type cd /tmp\nenter\nwait 100\nwhere\nidle\nwait 100\nwhere\n')
    yield 'and what is queued', at(s), ['~/repo · second · 1 queued', '/tmp']
    s = r.drive('idle\n' + typed('cd repo')[5:] + lines('sleep 0.5; git switch -q second') + 'prompt\nwait 900\nwhere\n')
    yield 'a command that was let go can switch the branch', at(s), ['~/repo · second']

def badges(r):
    s = r.drive(typed('true', 'false') + lines('sleep 30') + 'prompt\n' + lines('echo later') + 'wait 200\nbadges\nkey 99 CTRL\nidle\nbadges\n' + lines('sleep 30') + 'wait 300\nkey 122 CTRL\nwait 500\nbadges\n')
    said = [x.split()[1:] for x in s.splitlines()]
    yield 'each card says how it stands', said[0], ['Worked', 'Failed', 'Running', 'Queued']
    yield 'also once it is stopped', said[1], ['Worked', 'Failed', 'Failed', 'NotRun']
    yield 'or paused', said[2][-1], 'Paused'
    s = r.drive("idle\ntype sh -c 'printf \"Sure? \"; read a'\nenter\nwait 1500\nbadges\ntype y\nenter\nidle\nbadges\n")
    yield 'one that needs an answer says so, until it has it', [x.split()[-1] for x in s.splitlines()], ['Waiting', 'Worked']

def naming(r):
    ask = """sh -c 'sleep 0.4; printf "a? "; read a'"""
    s = r.drive(typed('echo short', 'seq 40') + 'buttons\n' + UP + 'key 111 OWN\nwait 50\nbuttons\n')
    b = [x[9:] for x in s.splitlines() if x[:8] == 'buttons:']
    yield 'long output can be expanded and collapsed', (b[1], b[-1]), ('Collapse; Copy; Re-run; More;', 'Expand; Copy; Re-run; More;')
    s = r.drive(f'idle\ntype {ask}\nenter\nprompt\ntype x\nwait 1300\nbuttons\nkey 127\n{UP}wait 100\nbuttons\n')
    b = [x[9:] for x in s.splitlines() if x[:8] == 'buttons:']
    yield 'a question has an Answer button, and then the way back', [x for x in b if 'Stop' in x], ['Background; Answer; Stop;', 'Background; Back to prompt; Stop;']
    r.drive('idle\nclick 790 15\nwait 50\n' + typed('echo kept out')[5:] + 'click 790 15\nwait 50\n' + typed('echo kept')[5:])
    yield 'a click stops saving, and starts it again', [x['input'] for x in r.cmds()][-1:] + [any('kept out' in x['input'] for x in r.cmds())], ['echo kept', False]

def commands(r):
    # `palette` prints a row a line: its mark, what it says, and its key.
    K = 'key 107 OWN\n'; rows = lambda s: [x for x in s.splitlines() if '|' in x]
    s = r.drive(typed('echo one', 'echo two') + K + 'palette\n')
    yield 'Cmd-K lists what can be done, and what a selected command would add', ([x[0] for x in rows(s)].count('>'), any(x.startswith('- Run it again|') for x in rows(s)), any(x.startswith('# For a selected command') for x in rows(s))), (1, True, True)
    s = r.drive('idle\n' + UP + K + 'palette\ntype again\nenter\nwait 600\nidle\n')
    yield 'with one selected, its own come first', (rows(s)[0], rows(s)[1][:15]), ('# Selected: echo two|', '> Run it again|')
    yield 'typing finds a row, and Return does it', [x['input'] for x in r.cmds()], ['echo one', 'echo two', 'echo two']
    s = r.drive('idle\ntype echo mi\n' + K + 'type zzz\nkey 127 1\nkey 27\npalette\ntype ne\nenter\nidle\n' + UP + K + 'type copy\nenter\nwait 50\ncopied\n')
    yield 'Esc closes it and leaves the line as it was', (r.cmds()[-1]['input'], s.strip()), ('echo mine', 'copied: mine')
    s = r.drive('idle\n' + K + 'type one\npalette\nenter\nwait 100\nfound\n')
    yield 'what it does not know can be searched for', (rows(s)[-2], s.splitlines()[-1].split('|')[0]), ('> Search output for “one”|', 'found: 1 result')
    s = r.drive('idle\n' + K + 'key 102 OWN\npalette\ntype two\nwait 80\nfound\n')
    yield 'other keys still work while it is open', s.strip().split('|')[0], 'found: 1 result'
    s = r.drive('idle\nclick 920 15\npalette\nkey 27\nclick 860 15\ntype mine\nwait 80\nfound\n')
    yield 'the bar has buttons for it and for search', (len(rows(s)) > 8, s.splitlines()[-1].split('|')[0]), (True, 'found: 1 result')
    s = r.drive('idle\n' + K + 'move 400 148\npalette\nclick 400 148\nwait 50\n' + K + 'palette\n')
    yield 'pointing picks a row, and a click does it', ([x.split('|')[0] for x in rows(s) if x[0] == '>'], '+ Start saving output|' in s.replace('Cmd-Shift-S', '').replace('Ctrl-Shift-S', '')), (['> Stop saving output', '> Search commands, folders and output'], True)
    s = r.drive('idle\ntype sleep 9\nenter\nwait 400\n' + UP + K + 'palette\ntype stop it\nenter\nidle\nbadges\n')
    yield 'a running command can be stopped from it', ([x for x in rows(s) if 'Stop it' in x], s.split()[-1]), (['+ Stop it|'], 'Failed')

def holds(r):
    K = 'wait 100\nkey 107 OWN\nwait 50\n'; at = lambda s: [x[2:].split('|')[0] for x in s.splitlines() if x[0] == '>']
    # A command that ends takes its own rows with it, and the others move up.
    s = r.drive(typed('echo one') + lines('sleep 1') + K + 'key 63233\n' * 3 + 'palette\nwait 1500\npalette\nkey 63232\npalette\n')
    yield 'the row that is picked stays picked when a command ends', at(s)[:2], ['Stop saving output'] * 2
    s = r.drive('idle\n' + lines('sleep 1') + K + 'key 63233\n' * 2 + 'palette\nwait 1500\npalette\nenter\nwait 50\npalette\nkey 63233\npalette\n')
    yield 'if it goes, nothing takes its place until it is asked for', at(s), ['Move sleep 1 to the background', 'Stop saving output']
    n = len(r.cmds()); r.drive('idle\n' + lines('sleep 1') + UP + 'wait 50\n' + K + 'palette\nwait 1500\nenter\nwait 300\nidle\n')
    yield 'so Return never runs something again because it ended', len(r.cmds()) - n, 1

def finding(r):
    # `found` prints the count, then matches/matches in view for each card on screen.
    f = lambda q, more='': 'key 102 OWN\n' + (f'type {q}\n' if q else '') + 'wait 80\n' + more + 'found\n'
    r.drive(typed('seq 300 | sed s/^7\\$/needle/', "printf 'ha\\033[1mys\\033[0mtack\\n'", "printf 'ghost 10%%\\rreal\\n'", 'echo Plain', ' echo unsaved words'))
    s = r.drive('idle\n' + f('needle') + f('haystack') + f('HAYS') + f('ghost') + f('echo plain') + f('zebra') + f('') + f('7'))
    got = [x[7:] for x in s.splitlines()]
    yield 'output is searched, and the match is brought into view', got[0], '1 result|1/1'
    yield 'colours inside a word do not hide it, nor does its case', got[1:3], ['1 result|1/1'] * 2
    yield 'a line that was written over is found by its command only', got[3], '1 result|0/0'
    yield 'every word has to match, in the command or the output', got[4], '1 result|1/1'
    yield 'no results says so', got[5], 'No results'
    yield 'an empty search lists everything', got[6].split('|')[0], ''
    yield 'one more letter or fewer gives the same as starting again', [x[7:] for x in r.drive('idle\n' + f('needlex') + 'key 127\nwait 80\nfound\ntype x\nwait 80\nfound\nkey 127 1\ntype haystack\nwait 80\nfound\n').splitlines()], ['No results', '1 result|1/1', 'No results', '1 result|1/1']
    s = r.drive('idle\n' + f('needle', 'enter\nwait 80\n') + 'key 99 OWN\ncopied\nkey 27\nwait 80\nfound\n')
    yield 'Return opens it at the match, still marked until you leave it', ['1/1' in x for x in s.splitlines() if x.startswith('found')], [True, False]
    s = r.drive('idle\n' + f('zebra', 'click 40 110\nwait 80\n') + 'type needle\nwait 80\nfound\nclick 900 15\nwait 80\nfound\nclick 930 15\nwait 80\ntype echo typed\nenter\nidle\n')
    n = [x[7:].split('|')[0] for x in s.splitlines()]
    yield 'the search can be cleared and closed by clicking', (n, r.cmds()[-1]['input']), (['', '1 result', ''], 'echo typed')
    s = r.drive('idle\ntype  echo unsaved words\nenter\nidle\n' + f('unsaved words'))
    yield 'output that is not saved is searched while the window is open', s.strip().split('|')[0], 'found: 1 result'

def clearing(r):
    CLEAR = 'key 108 OWN\nwait 80\n'; K = 'key 107 OWN\n'
    f = lambda s: [x.split()[1:] for x in s.splitlines() if x.startswith('badges:')]
    r.drive(typed('echo relic', 'false'))
    s = r.drive('idle\nbadges\n' + CLEAR + 'badges\n' + typed('echo new')[5:] + 'badges\n' + CLEAR + 'badges\n')
    yield 'Clear takes out what was there before the window opened, and only that', f(s), [['Worked', 'Failed'], [], ['Worked'], ['Worked']]
    yield 'but deletes nothing', ([x['input'] for x in r.cmds()], r.tool('out', '3').stdout), (['echo relic', 'false', 'echo new'], 'relic\n')
    s = r.drive('idle\n' + CLEAR + 'key 102 OWN\ntype relic\nwait 80\nfound\nenter\nwait 80\nselected\nbadges\nkey 27\nwait 80\nbadges\n')
    yield 'a search still finds it, and lists it until you leave it', (s.splitlines()[0].split('|')[0], s.splitlines()[1], f(s)), ('found: 1 result', 'selected: echo relic', [['Worked'], []])
    s = r.drive('idle\n' + K + 'type clear commands\nenter\nwait 80\nbadges\n' + K + 'palette\n')
    yield 'it is in the list of commands while it has something to do', (f(s), 'Clear commands' in s), ([[]], False)
    s = r.drive('idle\nclick 545 205\nwait 80\nbadges\nselected\n')
    yield 'and can be clicked on the line itself', (f(s), s.splitlines()[-1]), ([[]], 'selected: nothing')
    s = r.drive('idle\n' + UP + 'key 13 OWN\nwait 600\n' + CLEAR + 'badges\n')
    yield 'one that was run again here stays', f(s), [['Worked']]

def questions(r):
    # Each question is said once: the command is repeated only if its card is out of sight.
    q = """sh -c 'sleep 0.4; printf "Sure? "; read a; echo got $a'"""
    s = r.drive(f'idle\ntype {q}\nenter\nwait 1500\nnotice\ntype y\nenter\nidle\n')
    yield 'a question says what to do, not its command again', s.strip(), 'notice: |Type your answer'
    s = r.drive(f'idle\ntype {q}\nenter\nprompt\ntype echo mi\nwait 1300\nnotice\nclick 930 604\nwait 100\ntype sure\nenter\nprompt\ntype ne\nenter\nidle\n')
    yield 'elsewhere it says that one is waiting', s.strip(), 'notice: |A command needs an answer'
    yield 'and Answer goes to it, keeping the line', [r.out(x).split()[-1] for x in r.cmds()[-2:]], ['sure', 'mine']
    s = r.drive(typed('seq 40', 'seq 40', 'seq 40') + f'type {q}\nenter\nprompt\ntype x\nwait 1300\nscroll 400\nwait 100\nnotice\n')
    yield 'and which, if its card is out of sight', s.strip(), f'notice: {q}|needs an answer'

def pulsing(r):
    f = lambda s: [b - a for a, b in zip(*[iter([int(x.split()[1]) for x in s.splitlines()])] * 2)]
    n = f(r.drive('idle\nanimate\ntype sleep 9\nenter\nwait 400\nframes\nwait 1000\nframes\n'))[0]
    yield 'a running command moves', 5 <= n <= 13, True
    yield 'but nothing does once it ends', f(r.drive('idle\nanimate\n' + typed('sleep 0.4')[5:] + 'wait 300\nframes\nwait 600\nframes\n')), [0]

def counting(r):
    s = r.drive('idle\ntype sleep 9\nenter\nwait 400\nframes\nwait 2000\nframes\n'); a, b = [int(x.split()[1]) for x in s.splitlines()]
    yield 'a running command counts the seconds, and draws no more than that', b - a, 2

def steady(r):
    # The prompt must not vanish and come back around a quick command: one frame, with the result.
    s = r.drive(typed('echo one') + ''.join(f'type {c}\nwait 80\nframes\nenter\nidle\nwait 60\nframes\n' for c in ('true', 'echo hi', 'seq 40')) + 'type sleep 0.4\nwait 80\nframes\nenter\nwait 250\nframes\nidle\n')
    f = [int(x.split()[1]) for x in s.splitlines()]; n = [b - a for a, b in zip(f[::2], f[1::2])]
    yield 'a quick command goes straight to its result', n[:3], [1, 1, 1]
    yield 'a slow one is shown while it runs', n[3] >= 1, True

def again(r):
    # Return with Marrow's own keys runs the selected card again. `n` counts how often it really ran.
    r.drive(typed('mkdir d; cd d', 'echo x >> n; wc -l < n; pwd', 'cd /', 'echo last') + 'key 63232 OWN\nkey 63232 OWN\nkey 63232 OWN\nkey 13 OWN\nwait 600\nkey 13 OWN\nwait 600\nkey 99 OWN\n' + typed('pwd')[5:] + 'wait 50\n')
    c = r.cmds(); a = [x for x in c if x.get('again')]
    yield 'a command runs again in its own folder', [r.out(x).split() for x in a], [['2', os.path.realpath(r.home) + '/d'], ['3', os.path.realpath(r.home) + '/d']]
    yield 'as further runs of the first', ({x['again'] for x in a}, [x['state'] for x in a]), ({c[1]['id']}, ['Finished'] * 2)
    yield 'without moving the prompt', r.out(c[-1]), '/\r\n'
    yield 'out counts cards, and gives the latest run', (r.tool('out', '4').stdout.split()[0], r.tool('out', '2').stdout), ('3', 'last\n')
    r.drive('idle\nkey 102 OWN\ntype wc\nwait 60\nenter\nwait 60\nkey 127 OWN\nwait 60\n')
    yield 'deleting a card deletes every run', ([x['input'] for x in r.cmds()], len(os.listdir(r.store + '/out'))), (['mkdir d; cd d', 'cd /', 'echo last', 'pwd'], 4)

def turning(r):
    up = 'key 63232 OWN\n'; s = r.drive(typed('echo x >> n; wc -l < n') + up + 'key 13 OWN\nwait 600\nkey 13 OWN\nwait 600\nkey 99 OWN\ncopied\nkey 63234 OWN\nkey 99 OWN\ncopied\nkey 63234 OWN\nkey 99 OWN\ncopied\nkey 63235 OWN\nkey 99 OWN\ncopied\n')
    yield 'earlier runs are a key away', s.replace('copied:', '').split(), ['3', '2', '1', '2']

def answering(r):
    # The card is still selected, so it has the keys as soon as it runs.
    r.drive(typed("sh -c 'read a; echo got $a'", 'echo') .replace('enter\nidle\ntype echo', 'enter\nwait 1300\nkey 63232 OWN\ntype one\nenter\nwait 300\nidle\ntype echo') + 'key 63232 OWN\nkey 63232 OWN\nkey 13 OWN\nwait 500\ntype two\nenter\nwait 400\ntype echo free\nenter\nidle\n')
    c = r.cmds(); yield 'a command running again can be answered', [r.out(x).split()[-2:] for x in c if x.get('again')], [['got', 'two']]
    yield 'and then the prompt has the keys back', c[-1]['input'], 'echo free'
    r.drive(typed('sleep 30').replace('enter\nidle', 'enter\nwait 200\nkey 99 CTRL\nidle') + 'key 63232 OWN\nkey 13 OWN\nwait 300\nkey 27\n' + 'type echo meanwhile\nenter\nidle\n')
    c = r.cmds(); yield 'the prompt works while one runs', c[-1]['input'], 'echo meanwhile'
    yield 'closing Marrow ends it', [x['exit'] for x in c if x.get('again') and x['input'] == 'sleep 30'], [137]

def watching(r):
    # Prints something new every second run.
    r.drive(typed("echo x >> n; sh -c 'echo $(( $(wc -l < n) / 2 ))'") + 'key 63232 OWN\nkey 101 OWN\nwait 300\nkey 45 OWN\nkey 45 OWN\nwait 5200\nkey 101 OWN\nwait 200\n')
    ran = len(open(r.home + '/n').read().split()); wait = open(r.home + '/n').read(); time.sleep(1.5)
    yield 'a watch runs until stopped', (ran >= 4, open(r.home + '/n').read() == wait), (True, True)
    c = r.cmds(); yield 'and keeps only results that differ', [r.out(x).strip() for x in c], [str(i) for i in range(ran // 2 + 1)]
    yield 'with nothing left over', len(os.listdir(r.store + '/out')), len(c)

def lines(*lines, wait=''): return ''.join(f'type {l}\nenter\n{wait}' for l in lines)
def by(r): return {x['input']: x for x in r.cmds()}
def git(d): subprocess.run(['/usr/bin/git', 'init', '-q', '-b', 'main', d], check=True)
def now(l): return f'type {l}\nkey 13 OWN\nwait 100\n'  # runs beside whatever is running
def words(r, n): return [' '.join(r.out(x).split()).replace(os.path.realpath(r.home), '~') for x in r.cmds()[-n:]]
def queued(r):
    r.drive('idle\n' + lines('mkdir -p far; sleep 0.6; cd far; set v 1; false') + 'prompt\n' + lines('echo $status $PWD $v; sleep 0.3; set v 2; cd ..') + 'prompt\n' + lines('echo $v $PWD') + 'idle\nwait 200\n' + lines('echo $v $PWD') + 'idle\n')
    c = r.cmds(); yield 'lines wait their turn, and see what earlier ones changed', words(r, 3), ['1 ~/far 1', '2 ~', '2 ~']
    yield 'one after another', [a['ended_ms'] <= b['started_ms'] for a, b in zip(c, c[1:])], [True] * 3
    yield 'each is recorded where it ran', [x['cwd'].replace(os.path.realpath(r.home), '~') for x in c], ['~', '~/far', '~', '~']
    r.drive('idle\n' + lines('sleep 1; echo A') + 'prompt\n' + lines('echo B') + 'prompt\n' + now('echo C') + 'prompt\nwait 100\n' + 'idle\n')
    c = r.cmds()[-3:]; e = {x['input'][-1]: x['ended_ms'] for x in c}; yield 'a line can run now instead', e['C'] < e['A'] <= e['B'], True
    r.drive('idle\n' + lines('sleep 1; echo A') + 'prompt\n' + lines('echo B') + 'prompt\nwait 100\nkey 13 OWN\nwait 100\nidle\n')
    a, b = r.cmds()[-2:]; yield 'even after it was queued', b['ended_ms'] < a['ended_ms'], True
    r.drive('idle\n' + lines('sleep 20') + 'prompt\n' + lines('touch no') + 'prompt\nwait 100\nkey 99 CTRL\nidle\n' + lines('echo on') + 'idle\n')
    c = r.cmds()[-3:]; yield 'stopping a command stops what waited for it', ([x['input'] for x in c], c[1]['exit'], os.path.exists(r.home + '/no'), r.out(c[2])), (['sleep 20', 'touch no', 'echo on'], 130, False, 'on\r\n')
    n = len(r.cmds()); r.drive('idle\n' + lines('sleep 0.8') + 'prompt\n' + lines('touch no') + 'prompt\nkey 63232 OWN\nkey 127 OWN\nidle\n')
    yield 'a queued line can be deleted', (len(r.cmds()) - n, os.path.exists(r.home + '/no')), (1, False)
    n = len(r.cmds()); r.drive('idle\n' + lines('sleep 20') + 'prompt\n' + lines('touch no') + 'prompt\nwait 100\n')
    time.sleep(.3); yield 'closing Marrow starts nothing', (len(r.cmds()) - n, os.path.exists(r.home + '/no')), (1, False)

def beside(r):
    r.drive('idle\n' + lines('sleep 20') + 'prompt\n' + lines('echo two') + 'prompt\n' + lines('bg') + 'wait 400\n')
    yield 'or for one let go with bg', r.out(r.cmds()[-1]), 'two\r\n'
    r.drive('idle\n' + lines('sleep 0.8; set w late; cd /usr') + 'prompt\n' + now('cd /tmp') + 'prompt\n' + lines('echo $w $PWD') + 'idle\n')
    yield 'a queued line gets the variables, but not a folder that is out of date', last(r).replace('/private', ''), 'late /tmp\n'
    for what, at in ('its button', '769 114'), ('the hint', '769 440'):
        shutil.rmtree(r.store); r.drive('size 860 460\nwait 200\nidle\n' + lines('sleep 1') + 'prompt\n' + lines('echo hi') + f'prompt\nwait 100\nclick {at}\nidle\n')
        a, b = r.cmds(); yield f'clicking {what} runs a queued line', b['ended_ms'] < a['ended_ms'], True
    for where, at, went in ('the folder', '60 440', False), ('the space beside the hint', '300 440', False), ('the start of the hint', '690 440', True):
        shutil.rmtree(r.store); r.drive('size 860 460\nwait 200\nidle\n' + lines('sleep 1') + 'prompt\n' + lines('echo hi') + f'prompt\nwait 100\nclick {at}\nidle\n')
        a, b = r.cmds(); yield f'{where} {"runs" if went else "does not run"} it', b['ended_ms'] < a['ended_ms'], went
    n = len(r.cmds()); r.drive('idle\n' + lines('sleep 0.8') + 'prompt\n' + 'type echo a |\nkey 13 2\n' + now('cat') + 'wait 200\nidle\n')
    a, b = r.cmds()[n:]; yield 'a line of two parts can run now', (r.out(b), b['ended_ms'] < a['ended_ms']), ('a\r\n', True)
def run_now(r):
    # Queued lines are saved when they start, so these are found by name.
    by = lambda *names: [next(x for x in r.cmds() if x['input'] == n) for n in names]
    twice = 'idle\n' + lines('sleep 20 && echo done') + 'prompt\n' + lines('sleep 20 && echo done') + 'prompt\nwait 100\n'
    s = r.drive(twice + 'click 880 111\nwait 400\nbar\nbadges\n' + twice[5:] + 'bar\n').splitlines()
    yield 'a line run now is running, and not in the background', s[:2], ['bar: Running 2;', 'badges: Running Running']
    yield 'and later lines wait for it', s[2], 'bar: Running 2;'
    shutil.rmtree(r.store); r.drive('idle\n' + lines('sleep 1') + 'prompt\n' + lines('echo mid') + 'prompt\n' + now('sleep 2.5') + 'idle\n')
    a, b, c = by('sleep 1', 'echo mid', 'sleep 2.5'); yield 'but what was entered before it does not', a['ended_ms'] <= b['started_ms'] < c['ended_ms'], True
    shutil.rmtree(r.store); r.drive('idle\n' + lines('sleep 1.5') + 'prompt\n' + lines('echo mid') + 'prompt\n' + now('sleep 20') + 'prompt\nkey 99 CTRL\nidle\n')
    a, b, c = by('sleep 1.5', 'echo mid', 'sleep 20'); yield 'so stopping it stops nothing else', (a['exit'], r.out(b), c['exit']), (0, 'mid\r\n', 130)

def aside(r):
    # What a server holds up goes on once the server is in the background, and so does everything after it.
    server = 'idle\n' + lines('sleep 20') + 'prompt\nwait 200\n'; two = lines('echo one') + 'prompt\n' + lines('echo two') + 'prompt\nwait 100\n'
    ran = lambda: [r.out(x).strip() for x in r.cmds()[-3:] if x['input'] != 'sleep 20']
    B = 'key 98 OWN\nwait 700\n'
    r.drive(server + two + B); yield 'a key moves what is in the way to the background', ran(), ['one', 'two']
    s = r.drive(server + 'type echo ty\n' + B + 'type ped\nenter\nwait 500\nbar\n'); yield 'also while a line is being typed, which it keeps', (r.cmds()[-1]['input'], ran()[-1], s.strip()), ('echo typed', 'typed', 'bar: Background 1;')
    s = r.drive(server + UP + 'wait 100\n' + B + lines('echo free') + 'wait 500\n'); yield 'or while its card has the keys', ran()[-1], 'free'
    shutil.rmtree(r.store); s = r.drive(server + two + 'buttons\nclick 740 111\nwait 700\nbar\n')
    b = s.splitlines(); yield 'the first queued card offers it by name', b[-3:-1], ['buttons: Background sleep 20; Run now; Delete;', 'buttons: Run now; Delete;']
    yield 'and its button does it', (ran(), b[-1]), (['one', 'two'], 'bar: Background 1;')
    shutil.rmtree(r.store); r.drive(server + two + 'click 700 660\nwait 700\n'); yield 'as does the hint under the prompt', ran(), ['one', 'two']

def counts(r):
    # Two that keep running: one in the background, one not. The bar counts them, and a click searches only those.
    B = 'wait 200\nkey 98 OWN\nwait 100\n'
    both = 'idle\n' + lines('seq 40') + 'idle\n' + now('sleep 20') + B + 'prompt\n' + lines('seq 40') + 'wait 200\n' + lines('sleep 21') + 'prompt\nwait 300\n'
    behind, running, see, esc = 'click 120 15\nwait 100\n', 'click 210 15\nwait 100\n', 'badges\nfound\n', 'key 27\nwait 100\n'
    s = r.drive(both + 'bar\n' + behind + see + esc + running + see + 'click 930 15\nwait 100\nbadges\n').splitlines()
    yield 'the bar counts what runs and what is in the background', s[0], 'bar: Background 1; Running 1;'
    yield 'a click lists only those', [x.split('|')[0] for x in s[1:5]], ['badges: Running', 'found: 1', 'badges: Running', 'found: 1']
    yield 'and Done brings everything back', s[5], 'badges: Worked Running Worked Running'
    s = r.drive(both + running + 'type 21\nwait 100\nfound\ntype x\nwait 100\nfound\nkey 127 1\nkey 127\nwait 100\nfound\n').splitlines()
    yield 'typing searches among them, and deleting past the start searches everything', [x.split('|')[0] for x in s], ['found: 1 result', 'found: No results', 'found: ']
    go = 'wait 100\nselected\nfound\nbadges\n'
    s = r.drive(both + behind + 'click 300 49\n' + go + behind + 'enter\n' + go).splitlines()
    yield 'a click or Return goes to its place in the list', [(s[i], s[i + 1].split('|')[0], len(s[i + 2].split()) > 2) for i in (0, 3)], [('selected: sleep 20', 'found: ', True)] * 2
    s = r.drive('idle\n' + now('sleep 0.6; read a; echo got $a; sleep 1') + B + 'prompt\n' + behind + 'click 895 49\nwait 900\ntype in\nenter\nwait 300\nselected\n' + behind + 'badges\nwait 1500\nbadges\nbar\n').splitlines()
    yield 'Type here types into one, and an ended one leaves the list', (r.out(r.cmds()[-1]).split()[-2:], s), (['got', 'in'], ['selected: sleep 0.6; read a; echo got $a; sleep 1', 'badges: Running', 'badges:', 'bar:'])
    r.drive('idle\n' + now('sleep 20') + B + 'prompt\n' + behind + 'click 945 49\nwait 500\n'); yield 'and Stop stops one', r.cmds()[-1]['exit'], 130
    s = r.drive('size 420 400\nwait 200\n' + both + 'key 115 3\nwait 50\nbar\n').splitlines(); yield 'a narrow window counts in fewer words', s[0], 'bar: 1 bg; 1 run;'

def beneath(r):
    # The prompt stays in view under a search. Tab or a click gives it the keys, and the search stays.
    find = 'key 102 OWN\ntype seq\nwait 100\nfound\n'; f = lambda s: [x.split('|')[0][7:] for x in s.splitlines() if x[:6] == 'found:']
    s = r.drive(typed('seq 3', 'echo b') + find + 'key 9\n' + typed('echo hidden')[5:] + 'wait 100\nfound\n' + typed('echo seq')[5:] + 'wait 100\nfound\nkey 27\nwait 50\nbadges\n')
    yield 'a line can be run while searching', [x['input'] for x in r.cmds()], ['seq 3', 'echo b', 'echo hidden', 'echo seq']
    yield 'and is listed only if it matches', f(s), ['1 result', '1 result', '2 results']
    yield 'then Esc ends the search', s.splitlines()[-1], 'badges: Worked Worked Worked Worked'
    s = r.drive('idle\n' + find + 'click 300 630\n' + typed("sh -c 'sleep 0.5; echo SE\"\"Q'")[5:] + 'wait 100\nfound\nkey 102 OWN\ntype  zebra\nwait 100\nfound\n')
    yield 'one is found by what it printed later, and the search can be gone back to', f(s), ['2 results', '3 results', 'No results']
    r.drive('idle\n' + find + 'key 9\n' + lines('sleep 0.4; printf "a? "; read a; echo got $a') + 'prompt\nwait 1200\ntype yes\nenter\nidle\n')
    yield 'and it can ask something', r.out(r.cmds()[-1]).split()[-2:], ['got', 'yes']
    s = r.drive('idle\nclick 120 15\n' + lines('sleep 20') + 'prompt\nwait 200\nclick 120 15\nkey 9\n' + now('echo quick') + 'wait 400\nbadges\n' + now('sleep 21') + 'wait 300\nbadges\n').splitlines()
    yield 'also in a search of what is running', s, ['badges: Running', 'badges: Running Running']

def newest(r):
    s = r.drive(typed('seq 40') + 'open\n' + typed('seq 30')[5:] + 'open\n' + 'key 111 OWN\nwait 50\nopen\nkey 111 OWN\nwait 50\n' + typed('echo a')[5:] + 'open\n').splitlines()
    yield 'the last result is open, and closes when it is not the last', [x.split()[-2:] for x in s[:2]], [['open:', 'open'], ['closed', 'open']]
    yield 'a key closes it with nothing selected, and opened again it still closes by itself', [x.split()[1:] for x in s[2:]], [['closed', 'closed'], ['closed', 'closed', 'open']]
    s = r.drive('idle\n' + typed('seq 30', 'echo b')[5:] + UP * 2 + 'key 111 OWN\nwait 50\n' + typed('echo c')[5:] + 'open\n').splitlines()
    yield 'one that you opened stays open', s[-1].split()[-3:], ['open', 'closed', 'open']
    shutil.rmtree(r.store); s = r.drive(typed('seq 14', 'echo b') + 'open\nselected\nclick 12 49\nwait 50\nopen\nselected\nclick 25 49\nwait 50\nopen\n').splitlines()
    yield 'its arrow and icon open and close it, without selecting it', s, ['open: closed open', 'selected: nothing', 'open: open open', 'selected: nothing', 'open: closed open']
    r.tool('hook', stdin=json.dumps(dict(hook_event_name='PostToolUse', cwd='/w', tool_name='Bash', tool_use_id='toolu_1', tool_input={'command': 'make'}, tool_response='made')))
    yield 'what an agent ran does not count as the last', r.drive('idle\nopen\n').split()[1:], ['closed', 'open', 'closed']

def together(r):
    r.drive('idle\n' + lines('sleep 0.8; echo slow') + 'prompt\n' + now('echo quick') + 'idle\n')
    c = r.cmds(); yield 'the prompt comes back while a command runs', (c[1]['ended_ms'] < c[0]['ended_ms'], [r.out(x) for x in c]), (True, ['slow\r\n', 'quick\r\n'])
    r.drive('idle\n' + lines('mkdir -p far; sleep 0.5; cd far; set v late') + 'prompt\n' + now('echo "$PWD:$v"') + 'idle\nwait 300\n' + lines('echo "$PWD:$v"') + 'idle\n')
    a, b = [r.out(x).strip().replace(os.path.realpath(r.home), '~') for x in r.cmds()[-2:]]; yield 'what it changes arrives when it ends, but only the latest line moves you', (a, b), ('~:', '~:late')
    r.drive('idle\n' + lines('sleep 0.5; cd /usr; set v 2') + 'prompt\n' + now('cd /tmp') + 'idle\nwait 300\n' + lines('echo "$PWD:$v"') + 'idle\n')
    yield 'but someone who has moved on stays there', last(r).replace('/private', ''), '/tmp:2\n'
    r.drive('idle\n' + lines('sleep 0.3; false') + 'idle\n' + lines('echo $status') + 'idle\n' + lines('set x (sleep 0.4; echo sub)', 'echo $x') + 'idle\n')
    c = r.cmds(); yield 'the last status is still right', r.out(c[-3]), '1\r\n'
    yield 'a shell that is still working keeps its place', r.out(c[-1]), 'sub\r\n'
    r.drive('idle\n' + lines('sleep 20') + 'prompt\n' + 'type echo no\nkey 99 CTRL\nwait 100\nkey 99 CTRL\nidle\n')
    c = r.cmds()[-1]; yield 'Ctrl-C clears the line first, and then stops the command', (c['input'], c['exit']), ('sleep 20', 130)
    t = time.time(); r.drive('idle\n' + lines('sleep 20; exit 4') + 'prompt\n' + 'key 119 OWN\nwait 50\n' * 2 + 'wait 3000\n'); yield 'leaving ends what is running', (time.time() - t < 6, r.cmds()[-1]['exit']), (True, 137)

UP, DOWN, ESC = 'key 63232 OWN\n', 'key 63233 OWN\n', 'key 27\n'
def inline(r):
    # A selected card that is running gets what is typed, whether or not it seems to want it.
    # On Linux Marrow can see that cat is waiting, and gives it the keys. So it is selected before it starts.
    cat, up = lines('sleep 0.6; cat') + 'prompt\n', UP + 'wait 900\n'
    r.drive('idle\n' + cat + up + 'type one\nenter\ntype two\nenter\nwait 100\n' + DOWN + lines('echo after') + 'wait 200\n' + UP * 2 + 'key 100 CTRL\nwait 300\n' + DOWN * 2 + 'idle\n')
    c = r.cmds(); yield 'typing goes to the selected command', ([x['input'] for x in c], r.out(c[0]).replace('\r', '')[:15]), (['sleep 0.6; cat', 'echo after'], 'one\none\ntwo\ntwo')
    yield 'and lines still wait for it after leaving', c[0]['ended_ms'] <= c[1]['started_ms'], True
    r.drive('idle\n' + lines('sleep 0.8; read a; echo got $a') + 'prompt\n' + UP + 'type early\nenter\nwait 1000\n' + DOWN + 'idle\n')
    yield 'even one that is not reading yet', 'got early' in last(r), True
    r.drive('idle\n' + cat + up + 'type wrong\n' + ESC + 'type right\nenter\nwait 100\nkey 100 CTRL\nwait 300\nidle\n')
    o = r.out(r.cmds()[-1]).replace('\r', ''); yield 'Esc clears what was not sent', (o.count('right\n'), 'wrong\n' in o), (2, False)
    r.drive('idle\n' + cat + up + 'type wrong\n' + ESC + ESC + 'prompt\n' + lines('echo back') + UP * 2 + 'key 100 CTRL\nwait 300\nidle\n')
    c = r.cmds()[-2:]; yield 'and again goes back to the prompt', (c[1]['input'], 'back' in r.out(c[0])), ('echo back', False)
    r.drive('idle\n' + cat + 'type echo ha\n' + up + 'type in\nenter\nwait 100\n' + DOWN + 'type lf\nenter\nwait 200\n' + UP * 2 + 'key 100 CTRL\nwait 300\nidle\n')
    c = r.cmds()[-2:]; yield 'a line begun at the prompt is still there after', (c[1]['input'], r.out(c[0]).replace('\r', '')[:5]), ('echo half', 'in\nin')
    n = len(r.cmds()); r.drive('idle\n' + lines('sleep 0.8') + 'prompt\n' + UP + 'type touch\nwait 900\ntype  no\nenter\nwait 1200\n' + lines('echo ok') + 'idle\n')
    yield 'the rest of a line is not run if its command ends first', [x['input'] for x in r.cmds()[n:]], ['sleep 0.8', 'echo ok']

def leaves(r):
    # It gets the keys only after the prompt has come back, and doesn't read them all.
    r.drive('idle\ntype sleep 0.4; stty raw -echo; dd bs=1 count=3 of=got 2>/dev/null; sleep 0.3; stty sane\nenter\nwait 1200\ntype abcecho rest\nenter\nwait 1200\nidle\n')
    yield 'what a slow command leaves unread goes to the prompt', (open(r.home + '/got').read(), r.cmds()[-1]['input'], last(r)), ('abc', 'echo rest', 'rest\n')

def asks_later(r):
    # These print something first, because macOS doesn't say that a silent program is waiting.
    r.drive('idle\n' + lines("""sh -c 'sleep 0.4; printf "a? "; read a; sleep 0.4; echo got $a'""") + 'prompt\nwait 1200\ntype yes\nenter\nprompt\n' + now('echo free') + 'idle\n')
    c = r.cmds(); yield 'a question takes the input area, and gives it back', ([x['input'] for x in c][1:], r.out(c[0]).replace('\r', ''), c[1]['ended_ms'] < c[0]['ended_ms']), (['echo free'], 'a? yes\ngot yes\n', True)
    r.drive('idle\n' + lines("""sh -c 'sleep 0.4; printf "a? "; read a; echo got $a'""") + 'prompt\ntype echo mi\nwait 1200\nkey 13 OWN\ntype sure\nenter\nprompt\ntype ne\nenter\nidle\n')
    c = r.cmds()[-2:]; yield 'but not from someone who is typing', (c[1]['input'], r.out(c[0]).replace('\r', '')), ('echo mine', 'a? sure\ngot sure\n')
    r.drive('idle\n' + lines("""sh -c 'sleep 0.4; printf "a? "; read a; echo got $a'""") + 'prompt\n' + lines('echo next') + 'wait 1300\ntype yes\nenter\nidle\n')
    c = r.cmds()[-2:]; yield 'a question can be answered while a line waits for it', (r.out(c[0]).replace('\r', ''), r.out(c[1])), ('a? yes\ngot yes\n', 'next\r\n')
    r.drive('idle\n' + lines('printf "? "; cat') + 'wait 1000\nkey 13 OWN\nprompt\n' + lines('echo out') + 'wait 200\nkey 13 OWN\ntype in\nenter\nwait 100\nkey 100 CTRL\nidle\n')
    c = r.cmds()[-2:]; yield 'a key moves the keyboard away and back', (c[1]['input'], r.out(c[0]).replace('\r', '').startswith('? in\nin\n')), ('echo out', True)
    r.drive('idle\n' + lines("sh -c 'stty -echo; read p; stty echo; sleep 0.5; echo len ${#p}'") + 'wait 300\ntype hidden\nenter\nprompt\n' + lines('echo x') + 'idle\n')
    c = r.cmds()[-2:]; yield 'a password goes to what asked for it', (r.out(c[0]).strip(), c[1]['input']), ('len 6', 'echo x')

# Behaves like other kinds of program: see app/pretend.
def pretend(steps): return f"'{HERE}/build/pretend' {steps}"

def asks_key(r):
    # Reading one key is a question, like brew's. Reading more is a conversation, like Python's prompt.
    s = r.drive('idle\n' + lines(pretend('--wait 0.4 --key --wait 2.5')) + 'wait 900\nnotice\ntype y\nwait 400\nnotice\nwait 1200\nnotice\n' + lines('echo free') + 'idle\n')
    c = r.cmds(); yield 'a key that was asked for gives the prompt back', (s.split('\n')[:3], [x['input'] for x in c][1:]), (['notice: |Typing goes to this command'] * 2 + ['notice: |nothing'], ['echo free'])
    s = r.drive('idle\n' + lines(pretend('--wait 0.4 --key --wait 1.5 --key --wait 1.8')) + 'wait 900\ntype a\nwait 1900\ntype b\nwait 1500\nnotice\n')
    yield 'but not to one that asks for more', s.strip(), 'notice: |Typing goes to this command'
    s = r.drive('idle\n' + lines(pretend('--wait 0.4 --full --wait 2.5')) + 'wait 900\ntype x\nwait 1700\nnotice\n')
    yield 'nor to one that took the whole window', s.strip(), 'notice: |Typing goes to this command'

def asks_whole(r):
    # The output of what asks stays in one piece just above the input area, which doesn't change size.
    q = pretend('--wait 0.4 --lines 40 --key --progress 9'); f = lambda s: [x.split()[1:] for x in s.splitlines()]
    s = f(r.drive('idle\nbox\n' + lines(q) + 'wait 1000\nbox\ntype y\nwait 400\nbox\nwait 1700\nbox\nidle\n'))
    yield 'a question just above the input area is not split, and nothing moves', (s[0][0], [x == s[0] for x in s]), ('0', [True] * 4)
    s = f(r.drive('idle\n' + lines(q) + 'wait 1000\nscroll 60\nwait 50\nbox\nscroll 200\nwait 50\nbox\nscroll -60\nwait 50\nbox\nscroll -900\nwait 50\nbox\n'))
    yield 'but it is shown there while scrolled out of sight', [x[0] for x in s], ['0', '4', '4', '0']
    s = f(r.drive('idle\n' + lines(q) + 'prompt\n' + 'type echo later\nkey 13 OWN\nwait 1200\nkey 13 OWN\nwait 100\nbox\n'))
    yield 'or if other cards are between', s[0][0], '4'

def asks_slowly(r):
    # What is typed is echoed, which looks like output.
    s = r.drive('idle\n' + lines(pretend('--wait 0.4 --ask')) + 'wait 1300\ntype s\nwait 200\nnotice\ntype u\nwait 700\ntype re\nenter\nidle\n')
    yield 'an answer typed slowly all goes to the question', (s.strip(), r.out(r.cmds()[0]).split()[-1]), ('notice: |Type your answer', 'sure')

def pretends(r):
    r.drive('idle\n' + lines(pretend('--wait 0.4 --secret')) + 'wait 900\ntype hidden\nenter\nidle\n' + lines(pretend('--keys')) + 'wait 400\ntype abq\nidle\n' + lines(pretend('--say one --error two --lines 2 --exit 3')) + 'idle\n')
    f = lambda x: r.out(x).replace('\r', ''); a, b, c = r.cmds()
    yield 'pretend asks for a password', f(a), 'Password: \ngot 6 characters\n'
    yield 'and reads keys until q', f(b), 'Reading keys. q ends it.\ngot a\ngot b\n'
    yield 'and does its steps in order', (f(c), c['exit']), ('one\ntwo\nline 1\nline 2\n', 3)
    r.drive('idle\n' + lines(pretend('--styles')) + 'idle\n' + lines(pretend('--brew')) + 'wait 1100\ntype y\nidle\n'); a, b = r.cmds()[-2:]
    yield 'and nothing of one is in the next', ('bold italic' in f(a), 'bold italic' in f(b), f(b).count('\n') >= 29), (True, False, True)
    yield 'and says what it does not know', (lambda x: (x.returncode, '--dance' in x.stderr))(subprocess.run([HERE + '/build/pretend', '--dance'], capture_output=True, text=True)), (2, True)

def asks_unseen(r):
    # Linux doesn't say what another user's program is waiting for, such as one started with sudo.
    f = r.home + '/ask.py'; open(f, 'w').write('import ctypes, sys, time\nif sys.platform == "linux": ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)\ntime.sleep(0.4)\nprint("got", input("Continue? [Y/n] "))\n')
    r.drive('idle\n' + lines(f'{sys.executable} {f}') + 'prompt\nwait 1800\ntype sure\nenter\nidle\n')
    c = r.cmds(); yield 'a question from a program Marrow can\'t look into is noticed', (len(c), r.out(c[0]).split()[-2:]), (1, ['got', 'sure'])

def resumes(r):
    r.drive('idle\n' + lines('sh -c "sleep 1; echo woke"') + 'prompt\nkey 122 CTRL\nwait 300\n' + lines('echo between') + 'prompt\n' + lines('fg') + 'wait 1600\nidle\n')
    c = r.cmds(); yield 'fg goes on with a paused command, in its card', ([x['input'] for x in c], c[0]['exit'], 'between' in r.out(c[1])), (['sh -c "sleep 1; echo woke"', 'echo between'], 0, True)

def session_again(r):
    r.drive(typed('echo $v') + typed('set v set')[5:] + 'key 63232 OWN\nkey 63232 OWN\nkey 13 OWN\nwait 800\n')
    c = r.cmds(); yield 'running again sees the session', [r.out(x).strip() for x in c if x['input'] == 'echo $v'], ['', 'set']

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
    t = time.time(); r.drive(typed('sleep 30 &') + 'type exit\nenter\nwait 9000\n', 12); yield 'exit closes Marrow', time.time() - t < 6, True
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

def styles(r):
    # The same command and words each time, so only the style can differ. Linux may have no italic that fits.
    def shot(style):
        open(r.home + '/s', 'w').write(f'\033[{style}mstyled words\033[0m\n'); p = r.d + '/s.png'; shutil.rmtree(r.store, ignore_errors=True)
        r.drive(typed('cat s') + f'wait 60\nshot {p}\n'); return open(p, 'rb').read()
    plain, bold = shot('0'), shot('1'); yield 'bold text looks bold', (shot('0') == plain, shot('1') == bold, bold == plain), (True, True, False)
    if sys.platform == 'darwin': yield 'and italic text slants, bold or not', (shot('3') == plain, shot('1;3') == bold), (False, False)

def grows(r):
    # A tiling window manager gives Marrow a size it didn't ask for. All of it must be drawn.
    pic = r.d + '/a.png'; r.config('theme = "light"\n'); r.drive(f'size 800 963\nwait 200\nidle\nwait 60\nshot {pic}\n')
    edge = left_edge(pic); yield 'a taller window is drawn to its bottom edge', (len(edge), edge[-1]), (1926, edge[0])

def settings(r):
    pic = r.d + '/a.png'; shot = f'idle\nwait 50\nshot {pic}\n'; call = json.dumps(dict(hook_event_name='PostToolUse', cwd='/w', tool_name='Bash', tool_use_id='toolu_1', tool_input={'command': 'make'}, tool_response='made'))
    r.drive(shot); yield 'dark without a config file', max(corner(pic)) < 60, True
    r.config('theme = "light"\n'); r.drive(shot); yield 'light when asked', min(corner(pic)) > 200, True
    themes = r.home + '/.config/marrow/themes'; os.makedirs(themes); open(themes + '/My Own', 'w').write('background = #204060\nforeground = #ffffff\n' + ''.join(f'palette = {i}=#808080\n' for i in range(16)))
    r.config('theme = "My Own"\n'); r.drive(shot); yield 'a theme from a file', corner(pic), (0x20, 0x40, 0x60)
    r.config(''); r.drive(shot); usual = open(pic, 'rb').read(); r.config('font_size = 20\n'); r.drive(shot); yield 'text in another size', open(pic, 'rb').read() != usual, True
    f = r.d + '/script'; open(f, 'w').write(shot); r.config('font_family = "No Such Font"\n'); p = r.tool('drive', f)
    yield 'a font that is not there is reported, and the usual one is used', ('No Such Font' in p.stderr, open(pic, 'rb').read() == usual), (True, True)
    r.config('save_output = false\n'); r.tool('hook', stdin=call); r.drive(typed('echo unsaved') + 'key 115 3\n' + typed('echo saved')[5:])
    yield 'save_output = false saves nothing until turned on, from agents either', [x['input'] for x in r.cmds()], ['echo saved']
    f = r.d + '/script'; open(f, 'w').write(typed('echo hidden')); r.config('theme = "light\n'); p = r.tool('drive', f)
    yield 'a broken file is reported, and nothing is saved', (p.returncode, 'config.toml:1' in p.stderr, len(r.cmds())), (0, True, 1)

def places(r):
    del r.env['MARROW_STORE']; r.tool('out'); usual = r.home + '/.local/share/marrow'
    yield 'data goes in ~/.local/share, for this user only', oct(os.stat(usual).st_mode & 0o777), '0o700'
    shutil.rmtree(usual); r.env['XDG_DATA_HOME'] = r.d + '/data'; r.tool('out')
    yield 'or in XDG_DATA_HOME', (os.path.isdir(r.d + '/data/marrow'), os.path.exists(usual)), (True, False)

def unsaved_agent(r):
    call = lambda i: json.dumps(dict(hook_event_name='PostToolUse', cwd='/w', tool_name='Bash', tool_use_id=i, tool_input={'command': 'make ' + i}, tool_response='made'))
    for i in ('toolu_1', 'toolu_2'): open(f'{r.d}/{i}', 'w').write(call(i))
    r.drive('idle\nkey 115 3\n' + typed(f'{BIN} hook < {r.d}/toolu_1')[5:] + 'key 115 3\n' + typed(f'{BIN} hook < {r.d}/toolu_2')[5:])
    yield 'an agent in a command that is not saved is not saved either', [x['input'] for x in r.cmds() if x['source'] == 'Agent'], ['make toolu_2']

FISH = shutil.which('fish') or next((p for p in ('/opt/homebrew/bin/fish', '/usr/local/bin/fish') if os.path.exists(p)), None)
def outs(r): return [r.out(x).replace('\r', '') for x in r.cmds()]

def flesh_lines(r):
    r.drive(typed('hi', 'greet you', "echo 'a;b%c' é", 'nosuchcmd', 'echo )', 'tty', 'tty', 'env', 'false', 'echo $status', 'test -t 0; and test -t 1; and test -t 2', 'printf abc'))
    c = r.cmds(); o = outs(r)
    yield 'aliases and functions from startup files work', o[:2], ['hello\n', 'hi you\n']
    yield 'command text survives', (c[2]['input'], o[2]), ("echo 'a;b%c' é", 'a;b%c é\n')
    yield 'errors are in the output', ('nosuchcmd' in o[3], c[3]['exit'], c[4]['exit'] != 0), (True, 127, True)
    yield 'a new terminal each time', o[5] != o[6] and o[5].startswith('/dev/'), True
    yield 'programs see nothing of ours', [l for l in o[7].splitlines() if l.startswith(('MARROW_DIR', 'MARROW_RUN', '_mw'))], []
    yield 'the last status is known', (c[8]['exit'], o[9]), (1, '1\n')
    yield 'output is saved exactly', (c[10]['exit'], o[11]), (0, 'abc')

def flesh_unfinished(r):
    r.drive(typed('set -gx K 1; cd /tmp; exit 4', 'echo "[$K] $PWD"', 'set -gx K 2; kill -9 $fish_pid', 'echo "[$K]"'))
    o = outs(r); yield 'a line that does not finish changes nothing', (o[1], o[3]), (f'[] {r.home}\n', '[]\n')

def flesh_deep(r):
    s = r.drive('idle\n' + ''.join(f'type {x * 20000}\nenter\nwait 100\nkey 99 CTRL\n' for x in ('{', 'if ', '$x[')) + typed('for i in 1 2; end', 'echo "[$i]"')[5:] + 'frames\n')
    yield 'no line is too deep for the window', ('frames' in s, last(r)), (True, '[2]\n')

def flesh_slow(r):
    rc(r, 'sleep 0.5; export SLOW=yes'); r.drive('idle\ntype echo early $SLOW\nenter\ntype echo next\nenter\nwait 2500\n')
    yield 'lines entered while the session is still starting wait for it', outs(r), ['early yes\n', 'next\n']

def flesh_jobs(r):
    s = r.drive('idle\ntype sleep 0.8; echo no\nenter\nwait 400\nkey 122 CTRL\nwait 400\nbadges\ntype echo mid\nenter\nidle\nbadges\ntype fg\nenter\nwait 1500\nidle\nbadges\n')
    c = r.cmds(); yield 'Ctrl-Z pauses, and fg goes on', (s.split('\n')[0].split()[1], c[0]['state'], [x['input'] for x in c]), ('Paused', 'Finished', ['sleep 0.8; echo no', 'echo mid'])
    n = len(c); r.drive(typed('sleep 0.6; echo a', 'sh -c "sleep 0.5; echo late" &') + 'wait 1200\nidle\n')
    c = r.cmds()[n:]; yield 'a background job writes to its own card', (r.out(c[1]).replace('\r', ''), c[1]['exit']), ('late\n', 0)

def flesh_typing(r):
    r.drive('idle\ntype sleep 0.5\nenter\ntype echo a\nenter\ntype echo b\nenter\nwait 900\nidle\n')
    yield 'typing ahead runs in order', [x['input'] for x in r.cmds()], ['sleep 0.5', 'echo a', 'echo b']
    n = len(r.cmds()); r.drive('idle\n' + ''.join(f'type echo {i}\nenter\n' for i in range(12)) + 'wait 1500\nidle\n')
    yield 'a burst of lines loses nothing', [x['input'] for x in r.cmds()[n:]], [f'echo {i}' for i in range(12)]
    n = len(r.cmds()); r.drive('idle\ntype read -l a; echo got $a\nenter\nwait 1200\ntype hey\nenter\nidle\ntype cat\nenter\nwait 500\nkey 63232 OWN\ntype yo\nenter\nwait 100\nkey 100 CTRL\nidle\n')
    o = outs(r)[n:]; yield 'programs can read the keyboard', ('got hey' in o[0], o[1].startswith('yo\nyo\n')), (True, True)
    n = len(r.cmds()); r.drive('idle\ntype for i in 1 2\nkey 13 2\ntype echo $i\nkey 13 2\ntype end\nenter\nidle\n')
    yield 'Shift-Return adds a line', (r.cmds()[n]['input'], outs(r)[n]), ('for i in 1 2\necho $i\nend', '1\n2\n')

def flesh_editing(r):
    LEFT, RIGHT, UP, DOWN = 63234, 63235, 63232, 63233; word = 4 if CTRL == 8 else CTRL
    r.drive(typed('echo first', 'echo second', 'ls /') + f'key {UP}\nkey {UP}\nkey {UP}\nkey {DOWN}\nenter\nidle\n')
    yield 'Up and Down go through earlier lines', r.cmds()[-1]['input'], 'echo second'
    r.drive(f'idle\ntype echo f\nkey {RIGHT}\nenter\nidle\n'); yield 'Right takes the suggestion', r.cmds()[-1]['input'], 'echo first'
    r.drive(f'idle\ntype echo one two\nkey 98 CTRL\nkey 119 CTRL\nkey 97 CTRL\nkey {RIGHT} {word}\ntype  X\nenter\nidle\n')
    yield 'the usual keys edit', r.cmds()[-1]['input'], 'echo X one o'
    n = len(r.cmds()); r.drive('idle\ntype rm everything\nkey 99 CTRL\ntype  echo hidden\nenter\nidle\n')
    yield 'Ctrl-C clears, and a leading space is private', len(r.cmds()), n
    yield 'exit and Ctrl-D leave', [len(r.drive('idle\n' + x + 'wait 100\nframes\n')) for x in ('type exit\nenter\n', 'key 100 CTRL\n')], [0, 0]

def flesh_completing(r):
    os.makedirs(r.home + '/my dir/inner'); open(r.home + '/unique file.txt', 'w').write('found\n'); open(r.home + '/match-a', 'w'); open(r.home + '/match-b', 'w')
    r.drive('idle\ntype cat uniq\nkey 9\nwait 500\nenter\nidle\n'); yield 'Tab finishes a name, and escapes it', (r.cmds()[-1]['input'].strip(), last(r)), ('cat unique\\ file.txt', 'found\n')
    r.drive('idle\ntype echo mat\nkey 9\nwait 500\nkey 9\nkey 9\nenter\nenter\nidle\n'); yield 'Tab goes through the choices, and Return takes one', last(r), 'match-b\n'
    r.drive('idle\ntype gree\nkey 9\nwait 500\ntype x\nenter\nidle\n'); yield "it knows the user's functions", last(r), 'hi x\n'
    r.drive('idle\ntype cd my\nkey 9\nwait 500\nenter\nidle\n' + typed('pwd')[5:]); yield 'and folders', last(r), r.home + '/my dir\n'

def flesh_drawing(r):
    def shot(text): p = r.d + '/p.png'; r.drive(f'idle\nwait 400\ntype {text}\nwait 60\nshot {p}\n'); return open(p, 'rb').read()
    yield 'what is typed can be seen', (shot('iiii') == shot('iiii'), shot('iiii') == shot('WWWW')), (True, False)

def flesh_again(r):
    r.drive(typed('cd /usr; pwd', 'cd /tmp') + 'key 63232 OWN\nkey 63232 OWN\nkey 13 OWN\nwait 800\nkey 27\nidle\n' + typed('pwd')[5:])
    c = r.cmds(); yield 'running again changes nothing', (len([x for x in c if x.get('again')]), last(r)), (1, '/tmp' + '\n')
    r.drive('size 500 500\n' + typed('tput cols; tput lines')); yield 'a waiting runner learns the size', int(last(r).split()[0]) < 70, True
    open(r.rc, 'a').write('exit 3\n'); r.drive(typed('echo still here')); yield 'a config that exits does no harm', last(r), 'still here\n'

def own_state(r):
    rc(r, "alias zz='echo from zsh'\nalias ls='ls -d'\nalias odd='echo ${x:-1}'\nexport FROM_ZSH='a b'")
    r.drive(typed('zz 1', 'ls /usr; echo $FROM_ZSH', 'set X 5 "6 7"; set -gx L a b c; function f -a n; echo "f $n $X[2]"; end; abbr -a gs echo git status; cd /usr', 'f 1; count $L $X; sh -c \'echo "$L"\'; pwd',
        'cd bin', 'cd -; pwd', 'pushd /tmp', 'popd; pwd', 'false | true', 'echo $pipestatus; echo $status', 'umask 077', 'umask', 'set -e X; functions -e f', 'echo "[$X]"; f 1', 'odd') + 'type gs now\nenter\nidle\n')
    c = r.cmds(); o = outs(r)
    yield 'aliases and variables come from zsh', o[:2], ['from zsh 1\n', '/usr\na b\n']
    yield 'variables, lists, functions and the folder carry over', o[3], 'f 1 6 7\n5\na b c\n/usr\n'
    yield 'cd -, pushd and popd work across lines', (o[5], o[7]), ('/usr\n', '/usr\n')
    yield 'so do $pipestatus and umask', (o[9], o[11]), ('1 0\n0\n', '0077\n')
    yield 'and removing things', (o[13].startswith('[]\n'), c[13]['exit']), (True, 127)
    yield "an alias it can't read is left out", c[14]['exit'], 127
    yield 'an abbreviation turns into what it stands for', (c[15]['input'], o[15]), ('echo git status now', 'git status now\n')
    n = len(c); r.drive('idle\ntype set K 1; sleep 20\nenter\nwait 600\nkey 99 CTRL\nidle\n' + typed('echo "[$K]"', 'sleep 0.7 | cat; echo $status', 'sh -c "kill -9 \\$\\$"', 'echo "${x}"', 'vim() { :; }')[5:])
    c = r.cmds()[n:]; o = outs(r)[n:]
    yield 'Ctrl-C stops the whole line, which changes nothing', (c[0]['exit'], o[1]), (130, '[]\n')
    yield 'a program that is killed is reported', (c[3]['exit'], 'signal 9' in o[3]), (137, True)
    yield 'bash is refused with a hint', (c[4]['exit'], 'Nothing was run' in o[4], c[5]['exit']), (2, True, 2)

def own_together(r):
    # Lines that ran at the same time change different things, and the later one wins where they agree.
    r.drive('idle\ntype sleep 1.2; set A slow; set B slow; cd /usr\nenter\nwait 300\nkey 63232 OWN\nkey 98 CTRL\nwait 100\n' + typed('sleep 0.2')[5:] + 'wait 1500\nidle\n' + typed('echo $A $B')[5:])
    yield 'a line that ran beside others still adds what it changed', last(r), 'slow slow\n'

def own_terminals(r):
    # Marrow can take these, and any keys that weren't read, only while the line's process is still there. If it left too
    # soon, a later line could start as if it wanted single keys, and be given what was typed for the prompt.
    r.drive(typed('stty -ixon', 'stty -a', 'kill -9 $fish_pid', 'stty -a', 'stty ixon', 'stty -a')); o = outs(r)
    yield 'what stty changes lasts, whatever a line does', ['-ixon' in o[i] for i in (1, 3, 5)], [True, True, False]
    yield 'and lines start with ordinary settings', [i for i in (1, 3, 5) if '-icanon' in o[i] or '-echo ' in o[i]], []

def own_long_input(r):
    # Far more than a terminal takes at once, and the program wants only some of it.
    text = ''.join(f'{i:05} ' for i in range(2000))
    r.drive(f'idle\ntype stty raw -echo; dd bs=1 count=12000 of=got 2>/dev/null; stty sane\nenter\nwait 700\ntype {text}echo rest\nenter\nwait 1500\nidle\n')
    yield 'a program gets all of a long input', open(r.home + '/got').read() == text, True
    yield 'and what it leaves goes to the prompt', (r.cmds()[-1]['input'], last(r)), ('echo rest', 'rest\n')

def own_typing(r):
    r.drive('idle\ntype for i in 1 2\nenter\ntype echo $i\nenter\ntype end\nenter\nidle\n'); yield 'Return goes on with an unfinished line', (r.cmds()[-1]['input'], last(r)), ('for i in 1 2\necho $i\nend', '1\n2\n')
    s = r.drive('idle\ntype set P 1; sleep 0.8 | cat; set Q 2\nenter\nwait 400\nkey 122 CTRL\nwait 400\nbadges\n' + typed('echo "[$P$Q]"')[5:] + 'type fg\nenter\nwait 1500\nidle\n' + typed('echo "[$P$Q]"')[5:])
    o = outs(r); yield 'a paused line has changed nothing until it ends', ('Paused' in s, o[-2], o[-1]), (True, '[]\n', '[12]\n')
    open(r.home + '/ask', 'w').write('read -P "name? " n\necho "hi $n"\n')
    r.drive('idle\ntype source ask\nenter\nwait 700\ntype me\nenter\nidle\n'); yield 'a script can ask something', 'hi me' in last(r), True
    t = time.time(); r.drive(typed('while true; echo a; end | head -2', 'function f; while true; /bin/echo b; end; end; f | cat | head -1', "begin; echo c; sleep 1; echo d; end | /usr/bin/perl -ne 'print time, qq( $_)'"))
    o = outs(r)[-3:]; s = [int(x.split()[0]) for x in o[2].splitlines()]
    yield 'a block writes to a program as it goes, and stops with it', (o[:2], s[1] > s[0], time.time() - t < 15), (['a\na\n', 'b\n'], True, True)

def own_streams(r):
    t = time.time()
    o = subprocess.run([BIN, 'flesh', '-c', 'yes | string match -q y; echo $pipestatus; yes | string upper | head -2; yes ab | string replace -r "(a)" "<\\$1>" | head -1; yes | string match -m2 y'], capture_output=True, text=True, timeout=20).stdout
    yield 'string stops when it knows, or when nobody reads it', (o, time.time() - t < 10), ('141 0\nY\nY\n<a>b\ny\ny\n', True)
    r.drive("idle\ntype sh -c 'echo an error; echo fine; sleep 30' | string match '*error*'\nenter\nwait 900\nkey 99 CTRL\nidle\n")
    yield 'and shows a line when it comes', (last(r).startswith('an error\n'), r.cmds()[-1]['exit']), (True, 130)
    # More than a pipe holds, from something that runs in the shell itself.
    o = subprocess.run([BIN, 'flesh', '-c', "set a (seq 60000 | string upper); set b (printf '%s\\n' $a); count $a; count $b; set c (sh -c '(sleep 1; echo late) & echo now'); set d (echo clean); sleep 1.3; echo $c $d (echo again)"], capture_output=True, text=True, timeout=20).stdout
    huge = [subprocess.run([BIN, 'flesh', '-c', l + '; echo $status'], capture_output=True, text=True, timeout=20).stdout for l in ("printf '%*d' -9223372036854775808 1", 'string repeat -m 99999999999 a', 'string match -r "((a{1000}){1000}){1000}" a', 'test (string repeat -n 3000 "( " | string split " ") a')]
    yield 'absurd sizes are refused', huge, ['1\n', '2\n', '2\n', '1\n']
    yield 'a substitution holds any amount, and a program left behind spoils no other', o, '60000\n60000\nnow clean again\n'

def own_like_fish(r):
    """Runs each of fish_lines.txt in real fish and in ours. Messages are our own, so only whether there was one is compared."""
    def one(line, cmd):
        with tempfile.TemporaryDirectory() as d:
            d = os.path.realpath(d); os.makedirs(d + '/sub/deep')
            for f in ('a.txt', 'b.txt', '.hid', 'sub/c.txt', 'sub/deep/d.txt', 'sp ace'): open(f'{d}/{f}', 'w').write(f'one\ntwo {f}\nthree\n')
            env = {'HOME': d, 'PATH': '/usr/bin:/bin:/usr/sbin:/sbin', 'TMPDIR': d, 'LANG': 'en_US.UTF-8', 'PWD': d, 'SPACED': 'a b', 'XDG_CONFIG_HOME': d + '/.c'}
            p = subprocess.run(cmd + [line], cwd=d, env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=20)
            return p.stdout.decode('utf-8', 'replace').replace(d, '@'), p.returncode, bool(p.stderr)
    lines = open(os.path.dirname(os.path.abspath(__file__)) + '/fish_lines.txt').read().split('\n%%\n')
    with ThreadPoolExecutor(4) as ex:
        for l, ours, theirs in ex.map(lambda l: (l, one(l, [BIN, 'flesh', '-c']), one(l, [FISH, '--no-config', '-c'])), lines):
            if ours != theirs: yield 'the same as fish: ' + l, ours, theirs
    yield 'the lines were compared with fish', len(lines) > 400, True

def rc(r, text): open(r.home + '/.zshrc', 'a').write(text + '\n')
def last(r): return r.out(r.cmds()[-1]).replace('\r', '')

def no_window(r):
    # The question is where the cursor is. Only an emulator can answer it.
    asks = r"stty raw -echo; printf 'ab\033[6n'; dd bs=1 count=6 2>/dev/null | cat -v; stty sane"
    lines = ['echo hi', 'cd /tmp', 'pwd', 'false', "sh -c '" + asks.replace("'", '"') + "'"]
    open(r.d + '/lines', 'w').write('\n'.join(lines) + '\n')
    p = subprocess.run([BIN, 'headless', r.d + '/lines'], env=r.env, cwd=r.home, capture_output=True, text=True, timeout=30)
    said = [json.loads(l) for l in p.stdout.splitlines()]
    yield 'no window: it ends well', (p.returncode, p.stderr), (0, '')
    yield 'no window: each line has a record', [c['input'] for c in said], lines
    yield 'no window: exit codes', [c['exit'] for c in said], [0, 0, 0, 1, 0]
    yield 'no window: a folder change lasts', said[2]['cwd'], '/tmp'
    yield 'no window: output is saved', r.out(said[0]).replace('\r', ''), 'hi\n'
    yield 'no window: a program can question its terminal', '^[[1;3R' in r.out(said[4]), True
    yield 'no window: nothing is left behind', [f for f in os.listdir(r.d) if f.startswith('marrow-')], []

def early(r):
    r.drive('idle\ntype sleep 20\nenter\nkey 99 CTRL\nidle\n' * 4 + ('type cat\nenter\ntype typed\nenter\nwait 400\nkey 100 CTRL\nidle\n' if CTRL == 1 else typed('echo typed; echo typed')) + 'type sleep 0.3\nenter\ntype echo half\nwait 700\ntype -way\nenter\nidle\n')
    c = r.cmds(); yield 'Ctrl-C straight after Return still works', [x['exit'] for x in c[:4]], [130] * 4
    # On macOS they go to the prompt instead, if the program prints nothing.
    if CTRL == 1: yield 'keys typed early reach the command', 'typed\ntyped' in r.out(c[4]).replace('\r', ''), True
    yield 'or wait for the prompt', c[6]['input'], 'echo half-way'

def paused(r):
    r.drive('idle\ntype sleep 30\nenter\nwait 300\nkey 122 CTRL\nidle\n' + typed('echo after'))
    c = r.cmds(); yield 'Ctrl-Z gives the prompt back', (c[0]['exit'] in (146, 148), r.out(c[1])), (True, 'after\r\n')

# What the shell knows, and what a line can ask of Marrow
def rans(c): return [(x['args'], x['exit']) for x in c['ran']]
def knows(r):
    git(r.home); open(r.rc, 'a').write("alias gs 'git status'\nset -gx TOKEN hunter2\n")
    s = r.drive(typed("sh -c 'exit 3' | cat", 'set -gx FOO bar; cd /usr', 'gs', 'echo $TOKEN | cat; /bin/echo $TOKEN', 'set -e FOO; function f; end; true') + f'shot {r.d}/p.png\n')
    c = r.cmds(); yield 'each part of a pipe is known', rans(c[0]), [(['sh', '-c', 'exit 3'], 3), (['cat'], 0)]
    yield 'and what a line changed', c[1]['effects'], [{'what': 'set', 'name': 'FOO'}, {'what': 'moved to', 'name': '/usr'}]
    yield 'and what an alias ran', rans(c[2]), [(['git', 'status'], 128)]
    yield 'a value that was not typed is not saved', (rans(c[3]), 'hunter2' in open(r.store + '/commands.jsonl').read()), ([(['echo', '…'], 0), (['cat'], 0), (['/bin/echo', '…'], 0)], False)
    yield 'what went is known too', c[4]['effects'], [{'what': 'unset', 'name': 'FOO'}, {'what': 'defined', 'name': 'f'}]
    r.drive(typed('eval "/bin/echo -p$TOKEN"; eval /bin/echo typed', 'echo "/bin/echo -p$TOKEN" | source')); c = r.cmds()
    yield 'nor by way of eval or source', (rans(c[5]), 'hunter2' in open(r.store + '/commands.jsonl').read()), ([(['/bin/echo', '…'], 0), (['/bin/echo', 'typed'], 0)], False)
    r.drive(typed('for i in (seq 60); true; /usr/bin/true; end', 'sleep 0 &')); c = r.cmds()
    yield 'only so many are kept', (len(c[7]['ran']), c[7]['more']), (50, True)
    yield 'one left running says so', c[8]['ran'][0]['behind'], True

def talks(r):
    r.drive('idle\n' + lines("sh -c 'sleep 1.2; exit 4'", wait='wait 200\n') + 'key 98 OWN\nwait 50\n' + lines('jobs', wait='wait 300\n') + lines('wait %1; echo ended $status') + 'idle\n' + typed('jobs; echo none $status')[5:])
    c = by(r); yield 'jobs lists other lines', r.out(c['jobs']), "%1\trunning\tsh -c 'sleep 1.2; exit 4'\r\n"
    yield 'wait waits for one, and says how it ended', r.out(c['wait %1; echo ended $status']), 'ended 4\r\n'
    yield 'and then there are none', last(r), 'none 1\n'
    t = time.time(); r.drive(typed('sleep 0.7 &', 'jobs; wait; echo waited')); o = last(r)
    yield 'a program left by an earlier line counts', (o.split('\t')[1:2], o.split('\n')[-2]), (['in the background'], 'waited')
    r.drive(typed('wait %7', 'fg %7; echo $status')); c = r.cmds(); yield 'a wrong name is an error', (c[-2]['exit'], last(r).split('\n')[-2]), (127, '1')
    r.drive('idle\n' + lines('sleep 30', wait='wait 200\n') + 'key 98 OWN\nwait 50\n' + lines('wait; echo no', wait='wait 300\n') + 'key 99 CTRL\nwait 300\n' + 'type echo free\nkey 13 OWN\nwait 500\n' + f'key 119 OWN\nwait 50\n' * 2 + 'wait 500\n')
    c = r.cmds(); yield 'Ctrl-C ends a wait, and not what it waits for', ([x['exit'] for x in c if x['input'] == 'wait; echo no'], last_of(r, 'echo free')), ([130], 'free\n')

def last_of(r, line): return r.out([x for x in r.cmds() if x['input'] == line][-1]).replace('\r\n', '\n')

def fronts(r):
    r.drive('idle\n' + lines("sh -c 'echo $$ > pid; kill -STOP $$; echo back; exit 5'", wait='wait 500\n') + lines('jobs', wait='wait 300\n') + lines('fg %1; echo then $status', wait='wait 900\n') + 'idle\n')
    c = by(r); yield 'a paused line is listed', r.out(c['jobs']).split('\t')[:2], ['%1', 'paused']
    yield 'fg in a line goes on with it, and waits', (r.out(c['fg %1; echo then $status']).replace('\r\n', '\n'), r.out(r.cmds()[0]), r.cmds()[0]['exit']), ('then 5\n', 'back\r\n', 5)

def names(r):
    r.drive(typed('echo first', 'echo second', 'out --list')); rows = [x.split('\t') for x in last(r).splitlines()]
    yield 'results have names', ([x[1:] for x in rows], all(x[0].startswith('@') and len(x[0]) == 5 for x in rows)), ([['1', 'echo second'], ['2', 'echo first']], True)
    first = rows[1][0]; r.drive(typed('echo third', f'out {first}', f'out {first} | wc -l', 'out 4', ' echo hidden', 'out 1 | cat', 'out @0', 'out 99; echo $status')); c = r.cmds()
    yield 'a name lasts', last_of(r, f'out {first}'), 'first\n'
    yield 'and pipes', last_of(r, f'out {first} | wc -l').strip(), '1'
    yield 'a private result can be used while its window is open', last_of(r, 'out 1 | cat'), 'hidden\n'
    yield 'a name that is too short is refused', (c[-2]['exit'], last(r).splitlines()[-1]), (1, '1')
    yield 'the program knows names too', r.tool('out', first).stdout, 'first\n'
    yield 'and refuses what it does not know', r.tool('out', '--nope').returncode, 2

def piped(r):
    t = "test -t 0 && echo in; test -t 1 && echo out; test -t 2 && echo err; echo bad >&2; echo end"
    r.drive(typed(f"sh -c '{t}'", f"piped sh -c '{t}'", 'out --errors', 'out --output 2', 'out --errors 4', "piped sh -c 'echo e >&2; exit 7' | cat; echo $pipestatus", 'function two; echo a; sh -c "echo b >&2"; end; piped two', 'piped echo x > f; cat f', 'piped seq 200000 | tail -1', 'piped', 'piped seq 30000 > /dev/null; piped seq 30000')); c = r.cmds()
    yield 'the terminal is the usual', r.out(c[0]).split(), ['in', 'out', 'err', 'bad', 'end']
    yield 'piped takes it away', sorted(r.out(c[1]).split()), ['bad', 'end']
    yield 'and keeps errors apart', (r.out(c[2]), r.out(c[3])), ('bad\r\n', 'end\r\n')
    yield 'out says when they were not', (c[4]['exit'], 'kept apart' in r.out(c[4])), (1, True)
    yield 'it works in a pipe', r.out(c[5]).split('\r\n')[-2], '7 0'
    yield 'and for a function', sorted(r.out(c[6]).split()), ['a', 'b']
    yield 'and with a redirect', r.out(c[7]), 'x\r\n'
    yield 'and for a lot', (r.out(c[8]), len(r.out(c[10]).split())), ('200000\r\n', 30000)
    yield 'alone it is a mistake', c[9]['exit'], 2
    t0 = time.time(); r.drive('idle\n' + lines('piped sleep 20', wait='wait 400\n') + 'key 99 CTRL\nidle\n'); yield 'Ctrl-C stops it', (r.cmds()[-1]['exit'], time.time() - t0 < 8), (130, True)

def tables(r):
    open(r.rc, 'a').write("alias gs 'git status'\n")
    git(r.home + '/real'); open(r.home + '/real/a b.txt', 'w')
    r.drive(typed('cd real; gs', "out --json", 'out --bundle 2', 'echo hi', 'out --json')); c = r.cmds()
    j = json.loads(r.out(c[1])); yield 'git status is a table, by any name', (j['title'], [f['name'] for f in j['schema']['fields']], j['data']), ('main', ['group', 'change', 'path'], [{'group': 'untracked', 'change': 'new', 'path': 'a b.txt'}])
    b = json.loads(r.out(c[2]).replace('\r\n', '\n'))['data']; yield 'and always text too', (sorted(b), b['text/plain'].startswith('On branch main')), (['application/vnd.dataresource+json', 'text/plain'], True)
    yield 'other results have no table', c[4]['exit'], 1

def alone(r):
    r.env['MARROW_FISH'] = ''; git(r.home); os.makedirs(r.home + '/.git/refs/heads/feat'); open(r.home + '/.git/refs/heads/feat/login', 'w').write('x'); open(r.home + '/.git/packed-refs', 'w').write('# pack-refs\n0123 refs/heads/packed-one\n')
    os.mkdir(r.home + '/somewhere'); open(r.home + '/something', 'w')
    def tab(text): r.drive(f'idle\ntype {text}\nkey 9\nwait 150\nenter\nidle\n'); return r.cmds()[-1]['input'].strip()
    yield 'without fish, Tab knows programs', tab('tru true; whoam'), 'tru true; whoami'
    yield 'and builtins', tab('conta'), 'contains'
    yield 'and git', tab('echo x; git cherry-'), 'echo x; git cherry-pick'
    yield 'and branches', (tab('git switch fe'), tab('git switch pack')), ('git switch feat/login', 'git switch packed-one')
    r.drive(typed('echo --colour-scheme x')); yield 'and what earlier lines used', tab('echo --col'), 'echo --colour-scheme'
    yield 'and only folders after cd', tab('cd some'), 'cd somewhere/'

def folders(r):
    # Stand-ins that keep their state in a variable, as the real ones do.
    os.makedirs(r.home + '/bin'); os.makedirs(r.home + '/p/sub'); open(r.home + '/p/mise.toml', 'w').write('1'); os.mkdir(r.home + '/q'); open(r.home + '/q/.envrc', 'w').write('1')
    def tool(name, text): open(f'{r.home}/bin/{name}', 'w').write('#!/bin/sh\necho run >> ~/' + name + '.log\n' + text); os.chmod(f'{r.home}/bin/{name}', 0o755)
    tool('mise', 'case $PWD in */home/p*) echo "set -gx TOOL (cat ~/p/mise.toml)";; *) echo "set -e TOOL";; esac\n')
    tool('direnv', 'case $PWD in */home/q*) echo "set -gx DIRENV_DIR q;set -gx ENVRC yes;";; *) echo "set -e DIRENV_DIR;set -e ENVRC;";; esac\n')
    open(r.rc, 'a').write('set -gx PATH ~/bin $PATH\nset -gx MISE_SHELL zsh\n')
    r.drive(typed('echo "a$TOOL"', 'cd p; echo "b$TOOL"', 'cd sub; echo "c$TOOL"', 'echo 2 > ../mise.toml', 'echo "d$TOOL"', 'cd ~/q; echo "e$TOOL$ENVRC"', 'cd ..; echo "f$TOOL$ENVRC"'))
    c = r.cmds(); yield 'tools follow the folder, within a line too', [r.out(x).strip() for x in c], ['a', 'b1', 'c1', '', 'd2', 'eyes', 'f']
    yield 'and only run when something changed', (len(open(r.home + '/mise.log').readlines()), len(open(r.home + '/direnv.log').readlines())), (4, 2)
    yield 'the line does not claim their changes', c[1]['effects'], [{'what': 'moved to', 'name': r.home + '/p'}]

def startup(r):
    open(r.rc, 'a').write('set -gx BEFORE yes\nif true\n'); s = r.drive('idle\nwait 300\nbadges\nkey 63232 OWN\nselected\nkey 99 OWN\ncopied\n' + typed('echo on')[5:])
    yield 'a mistake in the settings is shown', ('Starting up' in s, 'config.flesh' in s, last(r)), (True, True, 'on\n')
    yield 'and is not saved', [x['input'] for x in r.cmds()], ['echo on']
    open(r.rc, 'w').write('set -gx PATH /usr/bin /bin\nset -gx AFTER yes\n'); open(r.home + '/.zshrc', 'w').write('echo my trouble >&2\nexit 1\n')
    s = r.drive('idle\nwait 300\nkey 63232 OWN\nkey 99 OWN\ncopied\n' + typed('echo $AFTER')[5:]); yield 'so is a shell that says nothing, and the settings still run', ('my trouble' in s, last(r)), (True, 'yes\n')

def slow_start(r):
    open(r.home + '/.zshrc', 'w').write('sleep 60\n'); open(r.rc, 'a').write('set -gx AFTER yes\n')
    s = r.drive('wait 8600\nidle\nkey 63232 OWN\nkey 99 OWN\ncopied\n' + typed('echo $AFTER')[5:]); yield 'a shell that never starts is given up on', ('more than 8 seconds' in s, last(r)), (True, 'yes\n')

def updated(r):
    # Another version of Marrow takes this one's place while its window is open.
    bin = r.d + '/marrow'; shutil.copy(BIN, bin); new = r.d + '/new'
    open(new, 'w').write('#!/bin/sh\nread key < "$MARROW_DIR/go.$MARROW_RUN"\nprintf "\\033]7133;%s;ready;999\\a" "$key" > /dev/tty\nsleep 9\n'); os.chmod(new, 0o755)
    f = r.d + '/s'; open(f, 'w').write(f'idle\ntype mv {new} {bin}\nenter\nidle\n' + ''.join(f'type echo {i}\nenter\nidle\nwait 200\n' for i in range(4)))
    p = subprocess.run([bin, 'drive', f], env=r.env, cwd=r.home, capture_output=True, text=True, timeout=40); c = r.cmds()
    yield 'waiting runners are still used', [r.out(x).strip() for x in c[1:3]], ['0', '1']
    yield 'and then lines are refused, not misread', (p.returncode, c[-1]['exit'], len(c)), (0, 127, 5)

# What a review of the engine found, 31 December 2026
def alive(what): return [l.split()[0] for l in subprocess.run(['ps', '-axo', 'pid=,args='], capture_output=True, text=True).stdout.splitlines() if l.split(None, 1)[1:] == [what]]
def aside_drive(r, script, meanwhile):
    """Drives the app, and does something else once it is under way."""
    f = r.d + '/aside'; open(f, 'w').write(script.replace(' OWN\n', f' {OWN}\n').replace(' CTRL\n', f' {CTRL}\n'))
    p = subprocess.Popen([BIN, 'drive', f], env=r.env, cwd=r.home, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try: meanwhile()
    finally: out, err = p.communicate(timeout=40)
    return p.returncode, out, err[-300:]
def until(f, most=10):
    end = time.time() + most
    while not f() and time.time() < end: time.sleep(.05)

def damaged(r):
    r.drive(typed('echo one', 'echo two')); f = r.store + '/commands.jsonl'
    def damage(): open(f, 'ab').write(b'{"id":"x\xff\n')
    damage(); s = r.drive('idle\nwait 50\nbadges\n'); yield 'bytes that are not text hide no other command', s.strip(), 'badges: Worked Worked'
    os.remove(f); r.drive(typed('echo one', 'echo two')); n = lambda: open(f, 'rb').read().count(b'\n')
    def later(): until(lambda: len(r.cmds()) == 1); damage()
    aside_drive(r, 'idle\nkey 63232 OWN\nkey 127 OWN\nwait 1200\nkey 122 OWN\nwait 100\n', later)
    text = open(f, 'rb').read().decode('utf-8', 'replace'); yield 'and undoing a delete loses nothing', ('echo one' in text, 'echo two' in text), (True, True)

def watched_folders(r):
    os.mkdir(r.home + '/a'); os.mkdir(r.home + '/b')
    def move():
        until(lambda: len({x['cwd'] for x in r.cmds() if x['again']}) == 2)
        for n in 'ab': os.rename(f'{r.home}/{n}', f'{r.home}/{n}2')
    code, _, err = aside_drive(r, typed('cd a', 'random', 'cd ../b', 'random', 'cd ..') + ('key 63232 OWN\n' * 2 + 'key 101 OWN\nwait 200\n') * 2 + 'wait 6000\n', move)
    yield 'two watched folders can go at once', (len({x['cwd'] for x in r.cmds() if x['again']}), code, err), (2, 0, '')

def watched_errors(r):
    r.drive(typed("piped sh -c 'echo $$; echo bad >&2'") + 'key 63232 OWN\nkey 101 OWN\nwait 2600\nkey 101 OWN\nwait 300\n')
    c = r.cmds(); yield 'a watch keeps errors apart too', (len(c) > 1, {r.out(x).encode()[x['errors'][0]:].decode().strip() if x['errors'] else '' for x in c}), (True, {'bad'})

def resumes_well(r):
    open(r.home + '/w', 'w').write('sleep 1\nstty size\n')
    r.drive('size 700 400\nidle\ntype sh w\nenter\nwait 500\nkey 122 CTRL\nidle\nsize 1000 700\nwait 200\n' + typed('stty size')[5:] + 'type fg\nenter\nwait 1300\nidle\n')
    a, b = outs(r); yield 'a paused program hears about a new size', a.replace('^Z', ''), b
    s = r.drive('idle\ntype  sh -c "echo early; sleep 1; echo late"\nenter\nwait 500\nkey 122 CTRL\nidle\ntype fg\nenter\nwait 1300\nidle\nkey 63232 OWN\nkey 99 OWN\ncopied\n')
    yield 'and one that is not saved keeps what it printed', ('early' in s, 'late' in s), (True, True)
    r.drive('idle\ntype sh -c "echo a; sleep 1; echo zz"\nenter\nwait 500\nkey 122 CTRL\nidle\nkey 63232 OWN\nkey 127 OWN\nwait 100\nkey 122 OWN\nwait 100\ntype fg\nenter\nwait 1300\nidle\n')
    yield 'one that was deleted and brought back still saves', 'zz' in last(r), True

def background_first(r):
    s = r.drive('idle\ntype sleep 9.25\nenter\nwait 300\nkey 122 CTRL\nidle\ntype bg %1; sleep 8\nenter\nwait 300\nprompt\nkey 99 CTRL\nwait 300\n')
    c = r.cmds(); yield 'bg in a longer line gives the prompt back, and Ctrl-C still works', ('stuck' in s, c[1]['exit']), (False, 130)

def keeps_keys(r):
    open(r.home + '/bad', 'w').write('#!/nonexistent\n'); os.chmod(r.home + '/bad', 0o755)
    r.drive('idle\ntype ./bad; read x; echo "got $x"\nenter\nwait 700\ntype hey\nenter\nidle\n'); yield 'a program that cannot start does not take the keyboard with it', 'got hey' in last(r), True
    t = time.time(); r.drive('idle\ntype sleep 9 | string upper (/bin/echo x)\nenter\nwait 500\nkey 99 CTRL\nidle\n'); yield 'nor does one in a substitution', (time.time() - t < 6, r.cmds()[-1]['exit']), (True, 130)
    r.drive('idle\ntype cat | string replace a (/bin/echo b)\nenter\nwait 500\nkey 63232 OWN\ntype banana\nenter\nwait 200\nkey 100 CTRL\nidle\n'); yield 'so the pipe can still read it', 'bbnana' in last(r), True

def own_settings(r):
    r.drive(typed("sh -c 'stty raw -echo; kill -9 $$'", 'stty -a')); o = last(r); yield 'a crash does not leave the keyboard raw', ('-icanon' in o, '-echo ' in o), (False, False)
    r.drive(typed('sleep 0.5; stty -ixon', 'stty -a')); yield 'stty lasts from a slow line too', '-ixon' in last(r), True
    r.drive(typed('stty -ixon') + 'type sh -c "stty -icanon; sleep 5"\nenter\nwait 300\nkey 122 CTRL\nwait 200\nidle\n' + typed('stty -a')[5:]); yield 'and past a pause', '-ixon' in last(r), True

def left_behind(r):
    r.drive(typed('sleep 4321.5 &')); until(lambda: not alive('sleep 4321.5'), 2); yield 'programs left with & end with the window', alive('sleep 4321.5'), []
    r.drive(typed('/usr/bin/nohup sleep 4.75 > /dev/null 2>&1 &')); yield 'unless they were started with nohup', len(alive('sleep 4.75')), 1
    seen = []
    def look():
        until(lambda: alive('sleep 4322.5')); until(lambda: not alive('sleep 4323.5') and not alive('sleep 4322.5'), 4); seen.extend(alive('sleep 4322.5') + alive('sleep 4323.5'))
    aside_drive(r, 'idle\ntype sleep 4322.5 & sh -c "trap : INT; while true; do sleep 4323.5; done"\nenter\nwait 600\n' + 'key 63232 OWN\n' + 'key 107 OWN\ntype stop it\nenter\nwait 300\n' * 2 + 'wait 5000\n', look); yield 'and with their line when it is stopped by force', seen, []

def paused_deleted(r):
    seen = []
    def look(): until(lambda: alive('sleep 4324.5')); seen.append(len(alive('sleep 4324.5'))); until(lambda: not alive('sleep 4324.5'), 13); seen.append(len(alive('sleep 4324.5'))); seen.append(time.time())
    aside_drive(r, 'idle\ntype sleep 4324.5\nenter\nwait 300\nkey 122 CTRL\nidle\nkey 63232 OWN\nkey 127 OWN\nwait 13000\n', look)
    yield 'a paused command that was deleted ends, before the window does', (seen[:2], time.time() - seen[2] > 1), ([1, 0], True)

def odd_values(r):
    r.drive(typed('set -g keep yes', r"set -g x (printf 'a\0x1\0keep\0')", 'echo "[$keep][$x]"')); yield 'a NUL in a value changes nothing else', last(r), '[yes][a]\n'
    os.makedirs(r.home + '/real/sub'); p = subprocess.run([BIN, 'flesh', '-c', 'cd sub; pwd'], cwd=r.home + '/real', env=r.env | {'PWD': '/usr'}, capture_output=True, text=True)
    yield 'a script starts where it is, whatever $PWD says', p.stdout, r.home + '/real/sub\n'

def survives(r):
    # Each of these used to end Marrow, and everything running in it.
    s = r.drive(typed('echo a', 'echo b', 'echo c') + 'key 63232\n' + (UP + 'key 127 OWN\nwait 50\n') * 2 + 'key 63232\nenter\nidle\n')
    yield 'Up still works after earlier lines are deleted', [x['input'] for x in r.cmds()], ['echo a', 'echo a']
    s = r.drive('size 420 400\n' + typed('echo ' + 'é' * 60 + ' ' + 'a' * 300 + 'é b' * 40) + 'wait 100\nopen\n')
    yield 'a long command with accents can be shown', s.split()[-1], 'open'
    s = r.drive('idle\n' + UP + 'key 127 OWN\nwait 50\nsize 150 300\nwait 200\nframes\n')
    yield 'so can the offer to undo in a very narrow window', s.startswith('frames'), True

def wide(r):
    # Clicking where a wide character is drawn puts the cursor beside it. 29 is where the line starts, and a column is about 8.
    r.drive('idle\ntype echo 日本語です\nwait 50\nclick 103 631\nwait 50\ntype X\nenter\nidle\n')
    yield 'wide characters can be clicked where they are drawn', r.cmds()[-1]['input'], 'echo 日本X語です'

def offers(r):
    for x in 'abcdefghijkl': open(r.home + '/match-' + x, 'w')
    tab = 'idle\ntype echo mat\nkey 9\nwait 600\n'
    # There are 8 choices in view, and a strip under the last that is part of the prompt's box.
    r.drive(tab + 'click 100 644\nwait 50\nenter\nidle\n'); yield 'a click under the choices takes none of them', r.cmds()[-1]['input'], 'echo match-'
    r.drive(tab + 'key 9\nclick 32 500\nwait 50\nenter\nidle\n'); yield 'moving the cursor by clicking puts the choices away', r.cmds()[-1]['input'], 'echo match-'
    shot = lambda more: (r.drive(f'idle\nwait 50\nkey 107 OWN\nwait 50\n{more}key 27\nwait 100\nshot {r.d}/p.png\n'), open(r.d + '/p.png', 'rb').read())[1]
    yield 'text being composed in the list of commands is not left at the prompt', shot('compose ni\nwait 50\n') == shot(''), True

def clicks(r):
    s = r.drive(lines('sleep 30') + 'prompt\n' + lines('echo later') + UP * 2 + 'wait 200\nselected\nclick 100 660\nwait 400\nselected\nbadges\n')
    yield 'a click that goes back to the prompt runs nothing that is queued', s.splitlines(), ['selected: sleep 30', 'selected: nothing', 'badges: Running Queued']
    s = r.drive(typed('seq 40') + 'key 102 OWN\ntype seq\nwait 100\nopen\n' + UP + 'key 111 OWN\nwait 100\nopen\nkey 111 OWN\nwait 100\nopen\n')
    yield 'the last command can be expanded in a search', [x.split()[-1] for x in s.splitlines()], ['closed', 'open', 'closed']
    if OWN == 1:
        n = len(r.cmds()); r.drive(typed('date +%s') + UP + 'key 101 OWN\nwait 100\n' + 'key 45 OWN\n' * 4 + 'key 43 3\n' * 5 + 'wait 4000\n')
        yield 'Cmd-Plus works with Shift, as it is typed', len(r.cmds()) - n <= 2, True

def scrolls(r):
    for x in 'abcdefghijkl': open(r.home + '/match-' + x, 'w')
    # `line` prints the rows in view, how many there are, and the one the cursor is on.
    long = 'idle\n' + ''.join(f'type echo {i}\nkey 13 2\n' for i in range(1, 61)) + 'type echo mat\nwait 50\n'
    s = r.drive(long + 'line\nclick 300 66\nwait 50\nline\n' + 'key 63232\n' * 2 + 'wait 50\nline\n' + 'key 63233\n' * 3 + 'wait 50\nline\n')
    yield 'a line longer than the window shows its end, and scrolls only when the cursor leaves it', s.splitlines(), ['line: 28-61 of 61 at 61', 'line: 28-61 of 61 at 28', 'line: 26-59 of 61 at 26', 'line: 26-59 of 61 at 29']
    s = r.drive(long + 'size 980 300\nwait 200\nline\nkey 9\nwait 600\nline\nclick 100 230\nwait 50\nline\n')
    yield 'completions make room for themselves beside it, and can be clicked', s.splitlines(), ['line: 50-61 of 61 at 61', 'line: 58-61 of 61 at 61', 'line: 50-61 of 61 at 61']
    s = r.drive('idle\ntype echo mat\nkey 9\nwait 600\nsize 420 160\nwait 200\n' + 'key 63233\n' * 12 + 'wait 50\nline\nenter\nwait 50\nenter\nidle\n')
    yield 'the one picked is in view in a small window too', (s, r.cmds()[-1]['input'].strip()), ('line: 1-1 of 1 at 1\n', 'echo match-l')

def statuses(r):
    git(r.home)
    for i in range(300): open(f'{r.home}/f{i:03}.txt', 'w')
    look = 'wait 100\nopen\nnotes\n'
    s = r.drive(typed('git status') + look + 'wheel 400 300 -60\n' + look[:9] + 'notes\nwheel 400 300 -9000\n' + look[:9] + 'notes\nkey 111 OWN\n' + look + typed('true')[5:] + look).splitlines()
    seen, all = s[1].split()[2].split('–')[1], s[1].split()[-1]
    yield 'a formatted git status that is open fits in the window', (s[:2], int(seen) < 40 < 300 <= int(all)), (['open: open', f'notes: files 1–{seen} of {all}'], True)
    yield 'and scrolls', [s[2].split()[2].split('–')[0], s[3].split()[2].split('–')[1]], ['4', all]
    yield 'it can be closed', s[4:6], ['open: closed', f'notes: first 11 of {all} files']
    yield 'and closes when it is no longer the last', s[6:8], ['open: closed open', f'notes: first 11 of {all} files']
    s = r.drive('size 980 300\nidle\nwheel 400 120 -50\nwait 50\nwheel 400 120 60\nwait 50\nopen\n')
    yield 'a closed one leaves the wheel to the list', s, 'open: closed open\n'

def spoken(r):
    # `heard` prints what a screen reader is given: role (5 heading, 6 text, 7 button) and flags, label, value, place.
    heard = lambda s: [x[7:].split('|') for x in s.splitlines() if x.startswith('heard: ')]
    said = lambda s, role: [x[1] for x in heard(s) if x[0].split()[0] == role]
    s = r.drive(typed('echo one', "sh -c 'echo oops; exit 3'") + 'wait 50\nheard\nnews\n')
    h = said(s, '5'); yield 'a screen reader hears how each command went', [h[0].startswith('echo one, worked, ') and h[0].endswith(', 1 line'), h[1].startswith("sh -c 'echo oops; exit 3', failed, exit 3, ")], [True, True]
    yield 'and its output, and what is typed', [x[1:3] for x in heard(s) if x[0] == '6 0'][:3], [['Output', 'one'], ['Output', 'oops'], ['Prompt', '']]
    yield 'its buttons have names', [x for x in said(s, '7') if 'echo one' in x], ['Copy, echo one', 'Re-run, echo one', 'More for echo one']
    yield 'nothing is left without one', sum(not x[1] for x in heard(s)), 1
    yield 'it is told when a command ends', [x for x in s.splitlines() if x.startswith('news')], ['news: echo one finished, 1 line', "news: sh -c 'echo oops; exit 3' failed, exit 3, 1 line"]
    s = r.drive('idle\npress Copy, echo one\nwait 50\ncopied\npress More for echo one\nwait 50\nheard\npress Delete\nwait 50\npress Undo\nwait 50\npress Re-run, echo one\nwait 300\nidle\npress Commands\nwait 50\nheard\npress Stop saving\nwait 50\nheard\n')
    yield 'pressing a button does what a click does', (s.splitlines()[0], [x['input'] for x in r.cmds()].count('echo one'), 'Not saving output' in said(s, '7')), ('copied: one', 2, True)
    first = [x.split(',')[0] for x in said(s, '7')]; yield 'an open menu or list is all there is', (first[:4], [x for x in first[4:first.index('Quit Marrow')] if x in ('Saving output', 'Search', 'Commands')]), (['Watch for changes', 'Edit in prompt', 'Pipe into a command', 'Delete'], [])
    s = r.drive('idle\n' + lines("printf 'a\\033[8mhidden\\033[0mb\\n'") + 'idle\nwait 50\nheard\n')
    yield 'text that a program hides stays hidden', [x[2] for x in heard(s) if x[1] == 'Output'][-1], 'a b'

def go(t):
    r = Run(); at = time.time()
    try: return t.__name__, list(t(r)), time.time() - at
    except Exception as e: return t.__name__, [(t.__name__ + ' ran', f'{type(e).__name__}: {e}', 'no error')], time.time() - at
    finally: r.done()

FISH4 = FISH and subprocess.run([FISH, '--version'], capture_output=True, text=True).stdout.split()[-1].startswith('4')
if not FISH4: print('skipped: comparing with fish, which needs fish 4')
tests = [flesh_lines, flesh_unfinished, flesh_deep, flesh_slow, flesh_jobs, flesh_typing, flesh_editing, flesh_completing, flesh_drawing, flesh_again, own_state, own_together, own_terminals, own_long_input, own_typing, own_streams, knows, talks, fronts, names, piped, tables, alone, folders, startup, slow_start, updated] + ([own_like_fish] if FISH4 else []) + [no_window, unsaved_agent, where, saves, errors, pipes, private, deletes, undoes, letting_go, leaving, opening, jobs, typing, burst, stops, drawing, selecting, hovering, buttons, badges, naming, commands, holds, finding, clearing, questions, pulsing, counting, steady, again, turning, answering, watching, queued, beside, run_now, aside, counts, beneath, newest, together, inline, leaves, asks_later, asks_key, asks_whole, asks_slowly, pretends, asks_unseen, resumes, session_again, big, restart, agent, ends, resize, styles, grows, settings, places, early, paused, damaged, watched_folders, watched_errors, resumes_well, background_first, keeps_keys, own_settings, left_behind, paused_deleted, odd_values, survives, wide, offers, clicks, scrolls, statuses, spoken]
if len(sys.argv) > 1: tests = [t for t in tests if t.__name__ in sys.argv[1:]]
bad = n = 0
# Nearly all of a test is waiting, so many can run at once: the whole suite uses less than one core. The slowest go first.
slow = ['run_now', 'undoes', 'finding', 'leaving', 'inline', 'queued', 'counts', 'beside', 'asks_later', 'commands']
tests.sort(key=lambda t: slow.index(t.__name__) if t.__name__ in slow else 99)
with ThreadPoolExecutor(max(2, (os.cpu_count() or 4) - 2)) as ex:
    for name, checks, took in ex.map(go, tests):
        if os.environ.get('MARROW_TEST_TIMES'): print(f'time  {took:5.1f} {name}')
        for what, got, want in checks:
            n += 1; ok = got == want; bad += not ok
            print(('ok    ' if ok else f'FAIL  {name}: ') + what + ('' if ok else f'\n      got  {got!r}\n      want {want!r}'))
print(f'{n - bad} of {n} passed'); sys.exit(bad > 0)
