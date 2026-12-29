#!/usr/bin/env python3
"""Key press to screen, inside one app. Needs a bterm built with latency-probe.patch.

    BTERM_APP=/path/to/patched.app python3 latency.py [DELAY_MS]

The patched app types into its own window and logs when Metal says each frame was shown.
A child program echoes each key. Nothing is recorded from the screen and no permission is needed.
DELAY_MS makes the child wait before echoing, which separates the frame that a key press
causes by itself from the frame that shows the echo.
"""
import os,sys,time,tty,subprocess as sp,tempfile
if sys.argv[1]=='child' if len(sys.argv)>1 else False:
    tty.setraw(0); f=open(sys.argv[2],'a',buffering=1); d=float(sys.argv[3])/1e3
    while os.read(0,64):
        r=time.monotonic(); time.sleep(d) if d else None; w=time.monotonic(); os.write(1,b'x'); f.write(f'C {r:.6f} {w:.6f}\n')
delay=sys.argv[1] if len(sys.argv)>1 else '0'; D=tempfile.mkdtemp(); log=os.environ.get('LOG') or D+'/log'; open(D+'/c.toml','w').write('cursor_blink = false\n')
before=set(sp.run(['pgrep','-x','bterm'],capture_output=True,text=True).stdout.split())
sp.run(['open','-na',os.environ['BTERM_APP'],'--env','MARROW_LATENCY='+log,'--args','--config',D+'/c.toml','--cols','100','--rows','30','--cmd',f'{sys.executable} {os.path.abspath(__file__)} child {log} {delay}'],check=True)
time.sleep(32)
for p in set(sp.run(['pgrep','-x','bterm'],capture_output=True,text=True).stdout.split())-before: sp.run(['kill',p])
L=[l.split() for l in open(log)]
K,C,P=([tuple(map(float,x[1:])) for x in L if x[0]==k] for k in 'KCP')
a=[];b=[];n=[];g=[]
P=sorted(p for p in P if p[1]>0)
for (k,) in K:
    c=next((c for c in C if c[0]>k),None)
    if not c or c[0]-k>.1: continue
    # The frame with the echo is the first one that holds more glyphs than the last before the key.
    old=[q for q in P if q[0]<k]; glyphs=old[-1][2] if old else 0
    p=next((p for p in P if p[0]>c[1] and p[2]>glyphs),None)
    if not p or p[1]-k>.17+float(delay)/1e3: continue
    a.append((c[0]-k)*1e3); b.append((p[1]-c[1])*1e3); g.append((p[0]-c[1])*1e3); n.append(sum(k<q[0]<=p[0] for q in P))
def s(v): v=sorted(v); return f'median {v[len(v)//2]:.1f}  p95 {v[int(len(v)*.95)]:.1f} ms' if v else 'none'
print(f'{len(a)} keys of {len(K)}; frames per key {sum(n)/max(1,len(n)):.1f}\n  key to program    {s(a)}\n  output to screen  {s(b)}\n    of which, until the frame is sent to Metal  {s(g)}\n  total             {s([x+y for x,y in zip(a,b)])}')
