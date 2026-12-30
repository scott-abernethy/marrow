"""Plays Marrow. Owns the session: its state, its terminals and its jobs. Shells are disposable."""
import fcntl,os,re,select,shutil,signal,struct,tempfile,termios,time
H=os.path.dirname(os.path.abspath(__file__))
COMPACT=40 # changes to pile up before a waiting runner writes the whole state out again
class Marrow:
    def __init__(s,rc='',shell='zsh',exe=None):
        s.shell=shell; s.exe=exe or '/bin/'+shell; s.busy={}
        s.d=tempfile.mkdtemp(prefix='marrow-'); s.fifo={}; s.pipe('result'); open(s.d+'/events','w').close(); open(s.d+('/.zshrc' if shell=='zsh' else '/bashrc'),'w').write(rc+('\n' if shell=='fish' else '\nunset HISTFILE\n')+f'source {H}/prompt.{shell}\n')
        s.m={}; s.slave={}; s.hold={}; s.out={}; s.pid={}; s.ev=[]; s.pos=0; s.end={}; s.gen=0; s.log=[]; s.full=None; s.last=0; s.over=False; s.crashes=0
        s.env={k:os.environ[k] for k in ('HOME','PATH','USER','LOGNAME','TMPDIR') if k in os.environ}|{'TERM':'xterm-256color','LANG':'en_US.UTF-8','SHELL':s.exe,'BASH_SILENCE_DEPRECATION_WARNING':'1','MARROW_DIR':s.d,'MARROW_CODE':H}
        if shell=='zsh': s.spawn('p',['zsh','-i'],s.env|{'ZDOTDIR':s.d})
        elif shell=='fish':
            os.makedirs(s.d+'/config/fish'); os.rename(s.d+'/bashrc',s.d+'/config/fish/config.fish')
            s.env|={'XDG_CONFIG_HOME':s.d+'/config','XDG_DATA_HOME':s.d+'/data'}; s.spawn('p',['fish','-i'],s.env)
        else: s.spawn('p',['bash','--rcfile',s.d+'/bashrc','-i'],s.env)
        s.wait('warm',1,20)
    def pipe(s,n): os.mkfifo(f'{s.d}/{n}'); s.fifo[n]=os.open(f'{s.d}/{n}',os.O_RDWR) # held open, so writing never waits
    def spawn(s,g,argv,env):
        for _ in range(20): # macOS sometimes fails when several are opened at once
            try: m,sl=os.openpty(); name=os.ttyname(sl); break
            except OSError: time.sleep(.01)
        fcntl.ioctl(m,termios.TIOCSWINSZ,struct.pack('HHHH',24,80,0,0)); s.slave[g]=name; s.out[g]=b''; s.hold[g]=sl
        pid=os.fork()
        if pid==0:
            os.setsid(); fcntl.ioctl(sl,termios.TIOCSCTTY,0)
            for i in range(3): os.dup2(sl,i)
            os.closerange(3,256); os.execve(s.exe,argv,env)
        s.pid[g]=pid; s.m[g]=m
    def warm(s):
        """Starts the next runner. It loads the state while the user is typing."""
        g=s.gen+1; s.pipe(f'go.{g}'); env=s.env|{'MARROW_GEN':str(g)}
        if s.shell=='fish':
            env['fish_features']='no-query-term,no-mark-prompt'
            if f'ctl.{g}' not in s.fifo: s.pipe(f'ctl.{g}')
        if s.full and os.path.exists(s.full[0]): s.log=[s.full[0]]+s.log[s.full[1]:]; s.full=None
        if len(s.log)>COMPACT and not s.full: s.full=(f'{s.d}/full.{g}',len(s.log)); env['MARROW_FULL']=s.full[0]
        open(f'{s.d}/state.{g}','w').write('\n'.join(s.log)); s.spawn(g,['zsh','-f','-i',H+'/run.zsh'] if s.shell=='zsh' else ['fish','--no-config','-i','-C','source '+H+'/run.fish'] if s.shell=='fish' else ['bash','--noediting','--noprofile','--rcfile',H+'/run.bash','-i'],env)
    def drain(s,g):
        while g in s.m and select.select([s.m[g]],[],[],0)[0]:
            try: b=os.read(s.m[g],65536)
            except OSError: b=b''
            if not b: break
            s.out[g]+=b
    def pump(s,t=.002):
        fds={m:g for g,m in s.m.items()}
        for fd in select.select(list(fds),[],[],t)[0]:
            try: b=os.read(fd,65536)
            except OSError: b=b''
            if b:
                s.out[fds[fd]]+=b
                for q in (b'\x1b[c',b'\x1b[0c'): # fish asks what the terminal is, and waits for the answer
                    if q in b: os.write(fd,b'\x1b[?62c')
            else: s.m.pop(fds[fd],None); os.close(fd)
        s.step()
    def sleep(s,t):
        e=time.time()+t
        while time.time()<e: s.pump()
    def step(s):
        try: t=open(s.d+'/events').read()
        except FileNotFoundError: return
        t=t[:t.rfind('\n')+1]; new,s.pos=t[s.pos:],len(t)
        for l in new.splitlines(): e=l.split(' ',5); s.act(e); s.ev.append((*e,time.perf_counter()))
        for g,t0 in list(s.busy.items()): # has a shell at its prompt lost its last job?
            if s.shell=='zsh' or g in s.end or g not in s.m: del s.busy[g]
            elif s.shell=='fish':
                if time.time()-t0>.1: s.busy[g]=time.time(); s.quiet(g) or s.put(f'ctl.{g}','true\n')
            elif time.time()-t0>.3:
                s.busy[g]=time.time()
                if os.tcgetpgrp(s.m[g])==s.pid[g]: s.type(g,'_mw_poll=1')
        for g,p in list(s.pid.items()):
            if g in s.end: continue
            q,st=os.waitpid(p,os.WNOHANG)
            if not q: continue
            s.end[g]=st
            if g in s.hold: # macOS waits for unread output when the last user of a terminal closes it
                s.drain(g)
                try: termios.tcflush(s.hold[g],termios.TCOFLUSH)
                except termios.error: pass # already gone
                os.close(s.hold.pop(g))
            if g==s.gen+1: # it died while waiting, so no command is lost
                s.crashes+=1; assert s.crashes<4,'runners keep crashing'
                del s.pid[g],s.end[g]; os.close(s.fifo.pop(f'go.{g}')); os.unlink(f'{s.d}/go.{g}'); s.ev=[e for e in s.ev if e[:2]!=('warm',str(g))]; s.warm(); continue
            if g==s.gen and not any(e[0]=='done' and e[1]==str(g) for e in s.ev):
                # It ended without reporting. Leaving on purpose ends the session. A crash costs only its own changes.
                if os.WIFEXITED(st): s.over=True; s.ev.append(('over',str(g),str(os.WEXITSTATUS(st)),0))
                else: s.answer(g,128+os.WTERMSIG(st),''); s.warm(); s.ev.append(('crash',str(g),str(os.WTERMSIG(st)),0))
    def act(s,e):
        k,g=e[0],int(e[1])
        if k=='ready':
            if not s.log: s.log=[s.d+'/first']; s.warm()
        if k=='line':
            s.gen=g; late=[f'{s.d}/late.{g}'] if e[2]!='0' else []; s.log+=late
            s.put(f'go.{g}',f'{s.last} {" ".join(late)}\n')
            if s.shell!='zsh': s.type(g,'. "$MARROW_CODE/line.bash"' if s.shell=='bash' else '_mw_start; eval $_mw_line; _mw_report $status')
        if k=='start' and s.shell=='fish': s.drain(g); s.out[g]=s.out[g].split(b'\x1b]marrow-start\x07',1)[-1]
        if k=='done':
            d=f'{s.d}/delta.{g}' if e[3]!='0' else ''
            if d: s.log.append(d)
            if e[4]!='0': s.busy[g]=time.time()
            s.typed(g); s.put(f'go.{g}','taken\n'); s.answer(g,int(e[2]),d); s.warm() # early, so that it is ready before the user is
    def quiet(s,g): return os.tcgetpgrp(s.m[g])!=s.pid[g] # a job has the terminal, so the shell isn't listening
    def type(s,g,line):
        """Types a line into a shell that is waiting at its prompt, without it showing."""
        if s.shell=='fish': os.write(s.m[g],line.encode()+b'\r'); return # it draws the line itself
        fd=s.hold[g]; was=termios.tcgetattr(fd); a=termios.tcgetattr(fd); a[3]=(a[3]|termios.ICANON)&~termios.ECHO
        termios.tcsetattr(fd,termios.TCSANOW,a); os.write(s.m[g],line.encode()+b'\n'); termios.tcsetattr(fd,termios.TCSANOW,was)
    def put(s,n,t): os.write(s.fifo[n],t.encode())
    def answer(s,g,status,delta): s.last=status; s.put('result',f'{status} {delta}\n')
    def typed(s,g):
        """Keys the command didn't read belong to the next prompt."""
        fd=s.hold[g]
        try:
            keep=termios.tcgetattr(fd); a=termios.tcgetattr(fd); a[3]&=~(termios.ICANON|termios.ECHO); a[6][termios.VMIN]=0; a[6][termios.VTIME]=0; termios.tcsetattr(fd,termios.TCSANOW,a)
            b=os.read(fd,4096) if select.select([fd],[],[],0)[0] else b''
            termios.tcsetattr(fd,termios.TCSANOW,keep)
            if b: os.write(s.m['p'],b)
        except (OSError,termios.error): pass
    # What the checks use
    def wait(s,kind,g,t=8):
        e=time.time()+t
        while time.time()<e:
            for x in list(s.ev):
                if x[0]==kind and x[1]==str(g): return x
            s.pump(.001)
        raise TimeoutError(f'{kind} {g}; events={[x[:4] for x in s.ev[-5:]]}; prompt={s.text("p")[-200:]!r} out={s.text(g)[-300:] if g in s.out else None!r}')
    def start(s,line):
        g=s.gen+1; s.wait('warm',g); t=time.perf_counter(); os.write(s.m['p'],line.encode()+b'\r'); s.latency=(s.wait('start',g)[-1]-t)*1000; return g
    def run(s,line,t=8):
        g=s.start(line); a=s.wait('done',g,t); s.status=int(a[2]); r=s.wait('ready',g,t); s.back=(r[-1]-a[-1])*1000; s.sleep(.02); return s.text(g)
    def key(s,g,b): os.write(s.m[g],b)
    def ctl(s,g,req): open(f'{s.d}/ctl.{g}','w').write(req) if s.shell=='zsh' else s.put(f'ctl.{g}',req+'\n') if s.shell=='fish' else s.type(g,req)
    def text(s,g): return re.sub(r'\x1b(\[[0-9;?<>=]*[a-zA-Z~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[=>()][B0]?)','',s.out[g].decode('utf8','replace')).replace('\r','')
    def until(s,g,want,t=6):
        e=time.time()+t
        while time.time()<e:
            if want in s.text(g): return True
            s.pump()
        raise TimeoutError(f'no {want!r} on terminal {g}: {s.text(g)[-400:]!r}')
    def close(s):
        for m in [*s.m.values(),*s.hold.values()]: os.close(m) # first, because a shell can't finish leaving while its output is unread
        for g,p in s.pid.items():
            if g not in s.end:
                try: os.kill(p,signal.SIGKILL); os.waitpid(p,0)
                except (ProcessLookupError,ChildProcessError): pass
        shutil.rmtree(s.d,ignore_errors=True)
