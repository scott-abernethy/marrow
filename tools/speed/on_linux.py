"""What the speed tests need from Linux with Wayland. The probe is in two parts: relay.c, which stands between
the app and the compositor, and preload.c, which is loaded into the app."""
import glob, os, re, shutil, subprocess as sp, sys
from base import *
ZSH = shutil.which('zsh') or '/bin/zsh'

def prepare(envs):
    if not os.environ.get('WAYLAND_DISPLAY'): sys.exit('The speed tests need Wayland, and this isn\'t a Wayland session.')
    if sp.run(['pkg-config', '--exists', 'xkbcommon']).returncode: sys.exit('Install libxkbcommon first.')
    build('relay', 'cc', '-O2', HERE + '/relay.c', '-lxkbcommon', of=['relay.c'])
    build('preload.so', 'cc', '-O2', '-shared', '-fPIC', HERE + '/preload.c', of=['preload.c', 'marks.h'])
    if 'ghostty' in envs and not GHOSTTY[0]: sys.exit('Ghostty isn\'t installed. Leave it out with --only.')

GHOSTTY = [shutil.which('ghostty'), '--gtk-single-instance=false'] # never the Ghostty that is already open
def git(): return shutil.which('git')

def open_app(w, args, env, path, listen):
    """Starts the relay, then an app that uses it. Returns when the app was started, its process, and a socket to the relay."""
    at = w.home + '/'
    w.relay = sp.Popen([KEEP + '/relay', path, at + 'w', at + 'm', at + 'shapes'], stdin=sp.DEVNULL, stdout=open(at + 'relay', 'w'), stderr=sp.STDOUT)
    s = None
    try:
        s = listen.accept()[0]
        s.settimeout(5); said = s.recv(200); s.settimeout(None)
        if said != b'R\n': raise RuntimeError('the relay said: ' + said.decode())
    except TimeoutError: w.relay.kill(); raise RuntimeError('the relay didn\'t start: ' + open(at + 'relay').read())
    # Compiled shaders are kept between windows, as they are in real use, and as macOS does by itself.
    cache = f'{KEEP}/cache/{w.env}'; os.makedirs(cache, exist_ok=True)
    os.makedirs(at + 'run', 0o700)
    env = {**env, 'WAYLAND_DISPLAY': at + 'w', 'XDG_RUNTIME_DIR': at + 'run', 'XDG_SESSION_TYPE': 'wayland', 'XDG_CACHE_HOME': cache, 'MARROW_SPEED': at + 'm', 'MARROW_SPEED_SHAPES': at + 'shapes', 'LD_PRELOAD': KEEP + '/preload.so'}
    began = now()
    return began, w.start(args, env), s
def closed(w):
    if getattr(w, 'relay', None): w.relay.kill(); w.relay.wait()

def cpu(pid): return sum(int(open(f).read().split()[0]) for f in glob.glob(f'/proc/{pid}/task/*/schedstat')) / 1e9
def memory(pid): # its own, and its share of what it shares. What the graphics card holds isn't counted
    m = re.search(r'^Pss:\s+(\d+)', open(f'/proc/{pid}/smaps_rollup').read(), re.M)
    return int(m[1]) / 1024

def stay_awake(): return sp.Popen(['systemd-inhibit', '--what=idle:sleep', '--who=Marrow', '--why=Speed tests', 'sleep', '3600'], stderr=sp.DEVNULL) if shutil.which('systemd-inhibit') else sp.Popen(['sleep', '0'])
def locked(): return sp.run(['loginctl', 'show-session', os.environ.get('XDG_SESSION_ID', 'self'), '-p', 'LockedHint', '--value'], capture_output=True, text=True).stdout.strip() == 'yes'
def facts():
    def first(path, pat, default=None):
        m = re.search(pat, open(path).read(), re.M) if os.path.exists(path) else None
        return m[1].strip('"') if m else default
    supplies = [f for f in glob.glob('/sys/class/power_supply/*') if first(f + '/type', r'(\w+)') == 'Mains']
    g = sp.run(['ghostty', '+version'], capture_output=True, text=True).stdout.split()[1] if GHOSTTY[0] else None
    return {'ghostty': g, 'linux': first('/etc/os-release', r'^PRETTY_NAME=(.*)') + ', ' + os.uname().release, 'desktop': os.environ.get('XDG_CURRENT_DESKTOP'), 'chip': first('/proc/cpuinfo', r'^model name\s*: (.*)'),
            'on_battery': bool(supplies) and all(first(f + '/online', r'(\d)') == '0' for f in supplies)}
