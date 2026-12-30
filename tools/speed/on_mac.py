"""What the speed tests need from macOS. The probe is probe.m, loaded into the app."""
import os, plistlib, re, shutil, subprocess as sp, sys
from base import *
ZSH = '/bin/zsh'

def prepare(envs):
    build('probe.dylib', 'cc', '-fobjc-arc', '-O2', '-dynamiclib', *sum((['-framework', f] for f in ['AppKit', 'IOSurface', 'Metal', 'QuartzCore']), []), HERE + '/probe.m', of=['probe.m', 'marks.h'])
    if 'ghostty' in envs: prepare_ghostty()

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

GHOSTTY = [KEEP + '/Ghostty.app/Contents/MacOS/ghostty', '--window-save-state=never', '--auto-update=off']
def git(): return sh('xcrun', '-f', 'git') # and not the slow stand-in in /usr/bin

def open_app(w, args, env, path, listen):
    """Starts an app with the probe in it. Returns when it was started, its process, and a socket to the probe."""
    env = {**env, 'MARROW_SPEED': path, 'DYLD_INSERT_LIBRARIES': KEEP + '/probe.dylib'}
    began = now(); p = w.start(args, env)
    try: return began, p, listen.accept()[0]
    except TimeoutError: p.kill(); raise RuntimeError(f'the probe didn\'t load into {w.env}: ' + w.printed())
def closed(w): pass

def cpu(pid):
    t = 0
    for i, x in enumerate(reversed(sh('ps', '-o', 'cputime=', '-p', str(pid)).split(':'))): t += float(x) * 60 ** i
    return t

def memory(pid):
    m = re.search(r'phys_footprint:\s+([\d.]+) (\w+)', sp.run(['footprint', str(pid)], capture_output=True, text=True).stdout)
    return float(m[1]) * {'KB': 1 / 1024, 'MB': 1, 'GB': 1024}[m[2]] if m else None

def stay_awake(): return sp.Popen(['caffeinate', '-dimsu', '-w', str(os.getpid())])
def locked():
    r = plistlib.loads(sp.run(['ioreg', '-n', 'Root', '-d1', '-a'], capture_output=True).stdout)
    return bool(r.get('IOConsoleLocked'))
def facts():
    g = plistlib.load(open('/Applications/Ghostty.app/Contents/Info.plist', 'rb'))['CFBundleShortVersionString'] if os.path.exists('/Applications/Ghostty.app') else None
    return {'ghostty': g, 'macos': sh('sw_vers', '-productVersion'), 'chip': sh('sysctl', '-n', 'machdep.cpu.brand_string'), 'on_battery': 'Battery' in sh('pmset', '-g', 'batt').split('\n')[0]}
