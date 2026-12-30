#!/usr/bin/env python3
"""Counts which shell syntax your history uses, to see how small a shell language could be.

    python3 -I history-check.py                       # ~/.zsh_history
    python3 -I history-check.py ~/.bash_history       # another file
    alias | python3 -I history-check.py --aliases     # also look inside your aliases
    python3 -I history-check.py --test                # check the counting itself

It is safe to run on a private history:
  - It reads the one history file, and your aliases if you pipe them in. It writes nothing, runs no
    other program and doesn't use the network. "import" below shows all it has to work with.
  - Every word it prints is written in this file. The rest is numbers. It never prints a command, name,
    path or date from your history, even if something goes wrong.
"""
import os, re, sys
from collections import Counter

START = r'(?:^|[;&|(\n]\s*|\b(?:then|do|else)\s+)'
# Each is looked for outside quotes. The ones in IN_QUOTES also count inside double quotes.
FITS = {
    'pipe |': r'(?<![|>])\|(?![|&])', '&& or ||': r'&&|\|\|', 'several with ;': r';(?!;)',
    'redirect < > >>': r'(?<![<>=&])(?:>>?|<)(?![<>(|])', 'glob * ?': r'(?<!\$)[*?]', '~ folder': r'(?:^|\s)~',
    'background &': r'(?<![&>|<])&(?![&>])\s*(?:$|\n|;)', 'NAME=value': START + r'[A-Za-z_]\w*=',
    'for, if or while': START + r'(?:for|if|while)\s', 'function': r'\w+\s*\(\)\s*\{|' + START + r'function\s',
    '{a,b}': r'\{[^{}\s]*(?:,|\.\.)[^{}\s]*\}', '$NAME': r'\$\w|\$\{\w+\}', '$( )': r'\$\((?!\()', '` `': r'`',
}
MORE = {
    '!! or !$': r'(?:^|\s)!(?:!|\$|\w)', '<< text': r'(?<!<)<<(?!<)', '<<< text': r'<<<', '<( ) or =( )': r'(?:[<>]|(?:^|\s)=)\(',
    '[[ ]]': r'(?:^|\s)\[\[\s', '** or zsh glob': r'\*\*|[*?]\(|\*\.\(|\(#', 'case': START + r'case\s', '( )': r'(?:^|[;&|\n]\s*)\((?!\()',
    '{ }': r'(?:^|[;&|\n]\s*)\{\s', '&> |& >|': r'\|&|&>|>&(?!\d|-)|>\||&!', 'repeat, select or coproc': START + r'(?:repeat|select|coproc)\s',
    '${ } with operators': r'\$\{[^}\w]|\$\{\w+[^}\w]', '(( ))': r'\(\(',
}
IN_QUOTES = {'$NAME', '$( )', '` `', '${ } with operators'}
UNREAD = 'quotes not closed'
BUILTINS = '''cd export source . alias unalias unset eval exec set setopt typeset local declare read trap wait jobs fg bg
disown pushd popd autoload bindkey history fc print printf test [ type which whence ulimit umask zmodload hash rehash time
noglob command builtin'''.split()

def unquoted(s):
    """The text with each quoted part as Q, what double quotes held, and whether every quote was closed."""
    out, held, i = [], [], 0
    while i < len(s):
        c = s[i]
        if c == '\\':
            out.append('_'); i += 2
        elif c == "'":
            ansi = i > 0 and s[i - 1] == '$'; j = i + 1
            while j < len(s) and s[j] != "'": j += 2 if ansi and s[j] == '\\' else 1
            if j >= len(s): return ''.join(out), ' '.join(held), False
            if ansi: out.pop()
            out.append('Q'); i = j + 1
        elif c == '"':
            j, depth = i + 1, 0  # a quote inside "$( )" doesn't end this one
            while j < len(s) and (s[j] != '"' or depth):
                if s[j] == '\\': j += 1
                elif s.startswith('$(', j): depth += 1; j += 1
                elif s[j] == ')' and depth: depth -= 1
                j += 1
            if j >= len(s): return ''.join(out), ' '.join(held), False
            held.append(s[i + 1:j]); out.append('Q'); i = j + 1
        elif c == '#' and (i == 0 or s[i - 1] in ' \t\n;'):
            while i < len(s) and s[i] != '\n': i += 1
        else:
            out.append(c); i += 1
    return ''.join(out), ' '.join(held), True

def syntax(s):
    out, held, closed = unquoted(s)
    found = {k for t in (FITS, MORE) for k, r in t.items() if re.search(r, out + (' ' + held if k in IN_QUOTES else ''))}
    if not closed: found.add(UNREAD)
    return found, out

def first_words(out):
    for part in re.split(r'[;&|\n(]+', out):
        words = [w for w in part.split() if not re.match(r'\w+=', w)]
        if words: yield words[0]

def commands(raw):
    text = bytearray(); i = 0
    while i < len(raw):  # zsh writes some bytes as two
        if raw[i] == 0x83 and i + 1 < len(raw): text.append(raw[i + 1] ^ 32); i += 2
        else: text.append(raw[i]); i += 1
    cur = None
    for line in text.decode('utf8', 'replace').split('\n'):
        if cur is None:
            if re.match(r'#\d+$', line): continue  # bash's times
            cur = re.sub(r'^: \d+:\d+;', '', line)
        else: cur += '\n' + line
        if (len(cur) - len(cur.rstrip('\\'))) % 2:
            cur = cur[:-1]; continue
        if cur.strip(): yield cur.strip()
        cur = None
    if cur and cur.strip(): yield cur.strip()

def report(title, all_of_them, aliases):
    n = len(all_of_them); used = Counter(); builtins = Counter(); kinds = Counter(); via = Counter()
    for s in all_of_them:
        found, out = syntax(s); used.update(found)
        needs = bool(found & (set(MORE) | {UNREAD}))
        kinds['needs more' if needs else 'fits' if found else 'just a command'] += 1
        words = list(first_words(out)); builtins.update(w for w in words if w in BUILTINS)
        mine = [aliases[w] for w in words if w in aliases]
        if mine: via['use an alias'] += 1
        if any(mine) and not needs: via['need more only because of an alias'] += 1
    if not n: print(title, 'none'); return
    print(f'\n{title}: {n}')
    for k in ('just a command', 'fits', 'needs more'): print(f'  {k:16} {kinds[k]:7} {kinds[k] / n:7.1%}')
    for label, table in (('Fits a small language', FITS), ('Needs more', list(MORE) + [UNREAD])):
        print(f'  {label}: ' + (', '.join(f'{k}  {used[k]}' for k in sorted(table, key=lambda k: -used[k]) if used[k]) or 'none'))
    print('  Built into shells: ' + ', '.join(f'{k} {v}' for k, v in builtins.most_common()))
    print(f'  Over several rows: {sum(chr(10) in s for s in all_of_them)}')
    if aliases: print('  Aliases: ' + ', '.join(f'{v} {k}' for k, v in via.items()))

def read_aliases(text):
    """Each alias's name, and whether what it stands for needs more than a small language."""
    out = {}
    for line in text.splitlines():
        name, eq, body = re.sub(r'^alias (-\w+ )*', '', line).partition('=')
        if not eq: continue
        if len(body) > 1 and body[0] == body[-1] == "'": body = body[1:-1].replace("'\\''", "'")
        out[name.strip("'")] = bool(syntax(body)[0] & (set(MORE) | {UNREAD}))
    return out

TESTS = [  # a line, and all the syntax in it
    ('git status', ''), ("echo 'a | b && $c'", ''), ('echo "a | b $c"', '$NAME'), ('a | b || c', 'pipe |,&& or ||'), ('ls ~/x/*.md > o 2>&1', '~ folder,glob * ?,redirect < > >>'),
    ('sleep 1 &', 'background &'), ('A=1 make', 'NAME=value'), ('for f in *; do echo $f; done', 'for, if or while,glob * ?,several with ;,$NAME'), ('echo "$(date "+%Y")"', '$( )'),
    ('mv a.{txt,md}', '{a,b}'), ('cat <<EOF\nx\nEOF', '<< text'), ('cat <<< x', '<<< text'), ('diff <(a) <(b)', '<( ) or =( )'), ('[[ -f x ]] && a', '[[ ]],&& or ||'), ('ls **/*.js', '** or zsh glob,glob * ?'),
    ('ls *(om)', '** or zsh glob,glob * ?'), ('(cd x; ls)', '( ),several with ;'), ('make &> log', '&> |& >|'), ('echo ${x:-1} ${y}', '${ } with operators,$NAME'), ('echo $((1+2))', '(( ))'), ('sudo !!', '!! or !$'),
    ('git commit -m "it', UNREAD), ('git commit -m it\\\'s', ''), ('ls # a | b', ''), ('f() { ls; }', 'function,several with ;'), ('git show HEAD~2 a#b', ''), ("echo $'a\\'b'", ''), ('a |& b', '&> |& >|'),
]

def main():
    args = sys.argv[1:]
    if '--test' in args:
        bad = [i for i, (s, want) in enumerate(TESTS) if syntax(s)[0] != {k for t in (FITS, MORE, [UNREAD]) for k in t if re.search(r'(?:^|,)' + re.escape(k) + r'(?:,|$)', want)}]
        for i in bad: print('wrong:', TESTS[i], syntax(TESTS[i][0])[0])
        print(f'{len(TESTS) - len(bad)} of {len(TESTS)} right'); return bool(bad)
    aliases = read_aliases(sys.stdin.read()) if '--aliases' in args else {}
    files = [a for a in args if not a.startswith('--')]
    try: raw = open(files[0] if files else os.path.expanduser('~/.zsh_history'), 'rb').read()
    except OSError: print('That history file could not be read.'); return 1
    found = list(commands(raw))
    if aliases: print(f'Aliases: {len(aliases)}, and {sum(aliases.values())} of them need more than a small language')
    report('Every command', found, aliases); report('Each different command once', list(dict.fromkeys(found)), aliases)

try: sys.exit(main())
except Exception: print('It stopped because of an error, which is not shown in case it repeats part of your history.'); sys.exit(1)
