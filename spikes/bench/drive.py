"""Compare bterm with Ghostty. Opens real windows, one at a time.

    BTERM_APP="/path/to/Blood Terminal.app" python3 drive.py bterm,bench,1 ghostty,bench,1

Each argument is TERMINAL,MODE,LABEL. MODE is `bench` (about 10 s), `start`, `reply`
(300 cursor-position round trips, about 13 s) or `idle` (as bench, but waits 12 s for one-off tidying to finish and then watches CPU for 10 s).
Build the app from Blood's source with apps/bterm/scripts/package-mac.sh.
"""
import subprocess as sp,time,json,os,sys,re,tempfile
H=os.path.dirname(os.path.abspath(__file__)); OUT=tempfile.mkdtemp(); APP=os.environ.get('BTERM_APP',''); PY=sys.executable
def pids(n): return set(sp.run(['pgrep','-x',n],capture_output=True,text=True).stdout.split())
def cpu(p):
    s=sp.run(['ps','-o','cputime=','-p',p],capture_output=True,text=True).stdout.strip().split(':')
    return float(s[-1])+60*float(s[-2]) if len(s)>1 else None
def mem(p):
    m=re.search(r'phys_footprint:\s+([\d.]+) (\w+)',sp.run(['footprint',p],capture_output=True,text=True).stdout)
    return ' '.join(m.groups()) if m else None
def run(term,mode,i):
    out=f'{OUT}/r-{term}-{mode}-{i}.json'
    cmd=f'{PY} {H}/child.py {out} {mode}'
    if term=='bterm': exe,a='bterm',['open','-na',APP,'--args','--config',f'{OUT}/none.toml','--cols','100','--rows','30','--cmd',cmd]
    else: exe,a='ghostty',['open','-na','Ghostty.app','--args','--config-default-files=false','--window-width=100','--window-height=30','--window-save-state=never','--quit-after-last-window-closed=true',f'--initial-command={cmd}']
    before=pids(exe); t=time.time(); sp.run(a,check=True)
    while not os.path.exists(out) and time.time()-t<45: time.sleep(.02)
    new=[p for p in pids(exe)-before]
    if not os.path.exists(out): print(term,mode,i,'TIMEOUT',new); [sp.run(['kill',p]) for p in new]; return
    r=json.load(open(out)); r['startup_ms']=round((r.pop('first_reply')-t)*1000)
    if mode in('bench','idle') and new:
        settle,watch=(1.5,4) if mode=='bench' else (12,10); time.sleep(settle); r['mem_after']=mem(new[0]); c=cpu(new[0]); time.sleep(watch); c2=cpu(new[0]); r['idle_cpu_pct']=round((c2-c)/watch*100,1) if c is not None and c2 is not None else None
    print(term,mode,i,json.dumps(r),flush=True)
    e=time.time()
    while any(p in pids(exe) for p in new) and time.time()-e<12: time.sleep(.2)
    for p in new:
        if p in pids(exe): print('  still open, closing',p); sp.run(['kill',p])
if __name__=='__main__':
    for a in sys.argv[1:]:
        t,m,i=a.split(','); run(t,m,i)
