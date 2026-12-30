#!/usr/bin/env python3
# Runs inside the terminal under test. Each payload ends with a cursor-position
# query, so the clock stops only once the terminal has parsed everything.
import os,sys,time,tty,termios,json,select
out=sys.argv[1]; mode=sys.argv[2]
fd=0; old=termios.tcgetattr(fd); tty.setraw(fd)
def sync():
    os.write(1,b'\x1b[6n'); b=b''
    while not b.endswith(b'R'):
        if not select.select([fd],[],[],30)[0]: raise SystemExit('no reply')
        b+=os.read(fd,64)
def send(d):
    m=memoryview(d); t=time.perf_counter()
    while m: m=m[os.write(1,m[:65536]):]
    sync(); return time.perf_counter()-t
sync(); r={'first_reply':time.time(),'size':list(os.get_terminal_size(1))}
if mode in('bench','idle'):
    line=b'The quick brown fox jumps over the lazy dog 0123456789 and runs far away again\r\n'
    colour=b''.join(b'\x1b[38;5;%dmword%d\x1b[0m \x1b[1;4%dmx\x1b[0m '%(i%256,i,i%8)+(b'\r\n' if i%6==5 else b'') for i in range(6000))
    uni='héllo wörld 你好世界 ñandú 🙂 čeština ελληνικά\r\n'.encode()
    full=b''.join(b'\x1b[%d;%dH%c'%(1+i*7%30,1+i*13%100,33+i%90) for i in range(30000))
    P={'plain text':(line,30e6),'colour':(colour,12e6),'unicode':(uni,12e6),'cursor moves':(full,12e6)}
    time.sleep(1); r['size']=list(os.get_terminal_size(1)); r['MBps']={}
    for k,(d,n) in P.items():
        d=d*int(n//len(d)); send(d[:len(d)//10]); r['MBps'][k]=[round(len(d)/1e6/send(d),1) for _ in range(3)]
    os.write(1,b'\x1b[2J\x1b[H')
if mode=='reply':
    # Time from asking a quiet terminal for its cursor position to hearing back.
    import random
    time.sleep(1.5); a=[]
    for _ in range(300): time.sleep(.02+random.random()*.03); t=time.perf_counter(); sync(); a.append((time.perf_counter()-t)*1e3)
    a.sort(); r['reply_ms']={'median':round(a[150],2),'p95':round(a[285],2),'max':round(a[-1],2)}
termios.tcsetattr(fd,termios.TCSADRAIN,old)
json.dump(r,open(out+'.tmp','w')); os.rename(out+'.tmp',out)
time.sleep({'bench':9,'idle':24}.get(mode,.5))
