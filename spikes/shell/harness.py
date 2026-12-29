"""Plays Marrow: owns one terminal per command and drives a real interactive zsh."""
import fcntl,os,pty,re,select,shutil,signal,struct,subprocess,tempfile,termios,threading,time
H=os.path.dirname(os.path.abspath(__file__))
class Marrow:
    def __init__(s,rc=''):
        s.d=tempfile.mkdtemp(prefix='marrow-'); s.m={}; s.slave={}; s.out={}; s.pid={}; s.gen=0; s.seen=0; s.ev=[]
        os.makedirs(s.d+'/mod/marrow')
        subprocess.run(['cc','-arch','arm64e','-bundle','-undefined','dynamic_lookup','-o',s.d+'/mod/marrow/fork.so',H+'/fork.c'],check=True,stderr=subprocess.DEVNULL)
        open(s.d+'/.zshrc','w').write(rc+f"\nunset HISTFILE\nsource {H}/marrow.zsh\n")
        open(s.d+'/events','w').close()
        s.open(0)
        pid=os.fork()
        if pid==0:
            os.setsid(); fd=os.open(s.slave[0],os.O_RDWR); fcntl.ioctl(fd,termios.TIOCSCTTY,0)
            for i in range(3): os.dup2(fd,i)
            os.closerange(3,256)
            env={k:os.environ[k] for k in ('HOME','PATH','USER','LOGNAME','TMPDIR') if k in os.environ}
            env|={'ZDOTDIR':s.d,'MARROW_DIR':s.d,'MARROW_MOD':s.d+'/mod','TERM':'xterm-256color','LANG':'en_US.UTF-8','SHELL':'/bin/zsh'}
            os.execve('/bin/zsh',['zsh','-i'],env)
        s.pid[0]=pid; threading.Thread(target=s.reader,daemon=True).start()
        s.wait('done',0,20)
    def open(s,g):
        m,sl=pty.openpty(); fcntl.ioctl(m,termios.TIOCSWINSZ,struct.pack('HHHH',24,80,0,0))
        os.set_inheritable(m,False); s.slave[g]=os.ttyname(sl); s.out[g]=b''; s.m[g]=m; s.hold=sl
    def reader(s):
        while True:
            fds={m:g for g,m in list(s.m.items())}
            for fd in select.select(list(fds),[],[],.02)[0]:
                try: b=os.read(fd,65536)
                except OSError: b=b''
                if b: s.out[fds[fd]]+=b
                else: s.m.pop(fds[fd],None); os.close(fd)
    def events(s): return [l.split(' ',4) for l in open(s.d+'/events').read().splitlines()]
    def wait(s,kind,g,t=8):
        e=time.time()+t
        while time.time()<e:
            for x in s.events():
                if x[0]==kind and int(x[1])==g: return x
            time.sleep(.002)
        raise TimeoutError(f'{kind} {g}; events={s.events()[-4:]}; out={s.text(g)[-300:]!r}')
    def start(s,line):
        """Types a command at the prompt. Returns the number of the terminal it runs in."""
        prev=s.gen; g=s.gen+1; s.open(g)
        open(s.d+'/next','w').write(s.slave[g]); t=time.perf_counter()
        os.write(s.m[prev],line.encode()+b'\r')
        s.pid[g]=int(s.wait('start',g)[2]); s.latency=(time.perf_counter()-t)*1000
        os.close(s.hold); s.gen=g; return g
    def run(s,line,t=8):
        g=s.start(line); s.status=int(s.wait('done',g,t)[2]); time.sleep(.03); return s.text(g)
    def key(s,g,b): os.write(s.m[g],b)
    def ctl(s,g,req): open(f'{s.d}/ctl.{g}','w').write(req)
    def text(s,g): return re.sub(r'\x1b(\[[0-9;?<>=]*[a-zA-Z~]|\][^\x07]*\x07|[=>()][B0]?)','',s.out[g].decode('utf8','replace')).replace('\r','')
    def until(s,g,want,t=6):
        e=time.time()+t
        while time.time()<e:
            if want in s.text(g): return True
            time.sleep(.01)
        raise TimeoutError(f'no {want!r} on terminal {g}: {s.text(g)[-400:]!r}')
    def close(s):
        for g,p in s.pid.items():
            try: os.kill(p,signal.SIGKILL)
            except ProcessLookupError: pass
        shutil.rmtree(s.d,ignore_errors=True)
