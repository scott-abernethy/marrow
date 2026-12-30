"""What run.py and the file for each system share."""
import os, subprocess as sp, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
KEEP = HERE + '/build' # built once: the probe, bterm, and on a Mac a copy of Ghostty that lets the probe in
BLOOD_TAG = 'v0.0.28' # the same as mise.toml

def sh(*a, **k): return sp.run(a, check=True, capture_output=True, text=True, **k).stdout.strip()
def newer(a, *of): return os.path.exists(a) and all(os.path.getmtime(a) > os.path.getmtime(b) for b in of)

def build(name, *cmd, of):
    """Builds KEEP/name if any of its sources has changed."""
    if not newer(f'{KEEP}/{name}', *(f'{HERE}/{x}' for x in of)): sh(*cmd, '-o', f'{KEEP}/{name}')
now = time.perf_counter # the clock that the probes use too
