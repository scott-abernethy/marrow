"""Step 1 checks. Each runs in its own shell. Usage: python3 checks.py [name ...]"""
import concurrent.futures as cf,os,subprocess,sys,time,traceback,fcntl,struct,termios,tempfile
from harness import Marrow
C={}
def check(f): C[f.__name__]=f; return f
def has(t,w): assert w in t,f'wanted {w!r} in {t[-400:]!r}'
def hasnt(t,w): assert w not in t,f'did not want {w!r} in {t[-400:]!r}'
def alive(p):
    st=subprocess.run(['ps','-o','stat=','-p',str(p)],capture_output=True,text=True).stdout.strip()
    return bool(st) and not st.startswith('Z') # the first shell is our child, so it lingers as a zombie

@check
def state_carries_over(m):
    for l in ['cd /usr/lib','export A=exported','b=(one two three)','typeset -A h; h[k]=v','alias hi="echo hi-alias"','f(){ echo "fn $b[2] $1"; }','setopt extended_glob','false']: m.run(l)
    has(m.run('echo "st=$?"'),'st=1')
    has(m.run('echo "$PWD $A $b[3] $h[k]"; hi; f x; [[ -o extended_glob ]] && echo glob-on; sh -c "echo child-\\$A"'),'/usr/lib exported three v\nhi-alias\nfn two x\nglob-on\nchild-exported')
@check
def cd_and_command_on_one_line(m):
    m.run('cd /usr && export Q=1 && ls >/dev/null'); has(m.run('echo $PWD-$Q'),'/usr-1')
@check
def dev_tty_is_the_commands_own(m):
    a=m.run('tty; tty </dev/tty; echo via >/dev/tty; sh -c "tty </dev/tty; ps -o tty= -p \\$\\$"'); has(a,'via')
    assert len({l for l in a.split('\n') if l.startswith('/dev/ttys')})==1,a
@check
def ctrl_c(m):
    g=m.start('sleep 30'); time.sleep(.3); m.key(g,b'\x03'); assert m.wait('done',g,3)[2]=='130'
    g=m.start('while true; do sleep 0.1; done'); time.sleep(.4); m.key(g,b'\x03'); m.wait('done',g,3)
    has(m.run('echo still-here'),'still-here')
@check
def ctrl_z_then_fg_then_ctrl_c(m):
    g=m.start('sleep 30'); time.sleep(.3); m.key(g,b'\x1a'); m.wait('done',g,3); has(m.run('echo meanwhile'),'meanwhile')
    m.ctl(g,'fg'); m.until(g,'continued'); time.sleep(.2); m.key(g,b'\x03'); e=m.wait('gone',g,3); assert e[2]=='0',e; has(m.run('echo ok'),'ok')
@check
def ctrl_c_with_another_job_still_running(m):
    m.run('sleep 2 & sleep 0.1'); g=m.gen; k=m.start('sleep 30 & sleep 40'); time.sleep(.3); m.key(k,b'\x1a'); m.wait('done',k,3); m.run('true')
    m.ctl(k,'fg'); m.until(k,'continued'); time.sleep(.2); m.key(k,b'\x03'); m.wait('job',k,3); time.sleep(.3); assert alive(m.pid[k]),'left its job behind'
    hasnt(m.text(k).split('continued')[1],'% '); m.ctl(k,'kill %sleep'); assert m.wait('gone',k,3)[2]=='0'; m.wait('gone',g,4)
@check
def ctrl_z_twice(m):
    g=m.start('sleep 30'); time.sleep(.3); m.key(g,b'\x1a'); m.wait('done',g,3); m.run('true')
    m.ctl(g,'fg'); m.until(g,'continued'); time.sleep(.2); m.key(g,b'\x1a'); m.wait('job',g,3)
    m.ctl(g,'kill %1; kill -CONT %1'); m.wait('gone',g,3)
@check
def bg_resumes_a_stopped_job(m):
    g=m.start('(sleep 0.5; echo resumed-output)'); time.sleep(.2); m.key(g,b'\x1a'); m.wait('done',g,3); m.run('true')
    m.ctl(g,'bg'); m.until(g,'resumed-output'); m.wait('gone',g,3)
@check
def background_output_stays_put(m):
    m.run('(sleep 0.6; echo late-line) &'); g=m.gen; has(m.run('echo now; sleep 1; echo end'),'now\nend'); m.until(g,'late-line'); hasnt(m.text(m.gen),'late-line'); m.wait('gone',g,3)
@check
def vim_edits_a_file(m):
    p=tempfile.mktemp(); g=m.start(f'vim -u NONE {p}'); time.sleep(.6); m.key(g,b'ihello marrow\x1b:wq\r'); m.wait('done',g,5); assert open(p).read()=='hello marrow\n'
@check
def vim_ctrl_z_and_back(m):
    p=tempfile.mktemp(); g=m.start(f'vim -u NONE {p}'); time.sleep(.6); m.key(g,b'ione\x1b\x1a'); m.wait('done',g,4); has(m.run('echo between'),'between')
    m.ctl(g,'fg'); time.sleep(.6); m.key(g,b'otwo\x1b:wq\r'); m.wait('gone',g,5); assert open(p).read()=='one\ntwo\n'
@check
def pipeline_into_less(m):
    g=m.start('seq 1 500 | sed s/^/row-/ | less'); m.until(g,'row-20'); m.key(g,b'G'); m.until(g,'row-500'); m.key(g,b'q'); m.wait('done',g,3)
@check
def fzf(m):
    g=m.start('v=$(printf "apple\\nbanana\\ncherry\\n" | fzf)'); m.until(g,'cherry'); m.key(g,b'ban'); time.sleep(.4); m.key(g,b'\r'); m.wait('done',g,4); has(m.run('echo picked=$v'),'picked=banana')
@check
def sudo_asks_on_the_right_terminal(m):
    g=m.start('sudo -k; sudo -p "PASSWORD-PROMPT:" true'); m.until(g,'PASSWORD-PROMPT:'); m.key(g,b'\x03'); m.wait('done',g,5); has(m.run('echo ok'),'ok')
@check
def ssh_asks_and_runs(m):
    d=tempfile.mkdtemp()
    for k in ('host','user'): subprocess.run(['ssh-keygen','-q','-t','ed25519','-N','','-f',f'{d}/{k}'],check=True)
    open(d+'/cfg','w').write(f'Port 22933\nListenAddress 127.0.0.1\nHostKey {d}/host\nAuthorizedKeysFile {d}/user.pub\nPidFile none\nStrictModes no\nUsePAM no\n')
    s=subprocess.Popen(['/usr/sbin/sshd','-d','-f',d+'/cfg'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(.6)
    try:
        g=m.start(f'ssh -F /dev/null -t -p 22933 -i {d}/user -o IdentitiesOnly=yes -o UserKnownHostsFile={d}/kh 127.0.0.1 "read x; echo remote-\\$x"'); m.until(g,'(yes/no'); m.key(g,b'yes\r'); time.sleep(1); m.key(g,b'typed\r'); m.until(g,'remote-typed'); m.wait('done',g,5)
    finally: s.kill()
@check
def resize_reaches_the_program(m):
    g=m.start("perl -e '$|=1; $SIG{WINCH}=sub{print `stty size`}; print qq(ready\\n); select(undef,undef,undef,.1) for 1..15'"); m.until(g,'ready'); fcntl.ioctl(m.m[g],termios.TIOCSWINSZ,struct.pack('HHHH',33,99,0,0)); m.until(g,'33 99'); m.wait('done',g,4)
@check
def read_builtin(m):
    g=m.start('read -r "ans?name: "'); m.until(g,'name:'); m.key(g,b'scott\r'); m.wait('done',g,3); has(m.run('echo got-$ans'),'got-scott')
@check
def garbage_is_contained(m):
    m.run("printf '\\033[?1049h\\033(0'; head -c 50000 /dev/urandom"); a=m.run('echo clean'); has(a,'clean')
@check
def multiline_and_heredoc(m):
    has(m.run("cat <<'E' | tr a-z A-Z\x16\nhello\x16\nE"),'HELLO')
@check
def two_hundred_commands(m):
    t=[]
    for i in range(200): m.run(f'n=$((n+1))'); t.append(m.latency)
    has(m.run('echo total=$n'),'total=200'); time.sleep(.3)
    left=[g for g,p in m.pid.items() if g<m.gen and alive(p)]; assert not left,f'{len(left)} old shells still running'
    t.sort(); return f'median {t[100]:.1f} ms, worst {t[-1]:.1f} ms; no old shells left'
# Expected to be lost, because jobs belong to the shell that started them.
@check
def LIMIT_wait_for_earlier_job(m):
    m.run('sleep 1 &'); a=m.run('wait $!; echo waited=$?'); has(a,'waited=0')
@check
def LIMIT_jobs_lists_earlier_job(m):
    m.run('sleep 2 &'); has(m.run('jobs'),'sleep')
@check
def LIMIT_fg_typed_at_prompt(m):
    m.run('sleep 1 &'); m.run('fg'); assert m.status==0,f'fg gave status {m.status}'
@check
def LIMIT_shell_pid_stays_the_same(m):
    a,b=(m.run('echo $$').split()[0] for _ in 'ab'); assert a==b,(a,b)
@check
def exec_redirect_persists(m):
    p=tempfile.mktemp(); m.run(f'exec 5>{p}'); m.run('echo kept >&5'); assert open(p).read()=='kept\n'
@check
def failed_switch_loses_nothing(m):
    m.run('x=kept'); real=m.slave
    m.open(m.gen+1); open(m.d+'/next','w').write('/dev/ttys-not-there'); os.write(m.m[m.gen],b'echo ran-$x\r'); m.until(m.gen,'ran-kept',3)
    has(open(m.d+'/errors').read(),'terminal: No such file'); has(m.run('echo then-$x'),'then-kept')
def one(n):
    m=None; t=time.time()
    try: m=Marrow("PS1='%% '\n"); r=C[n](m); return n,True,r or '',time.time()-t
    except Exception as e: return n,False,f'{type(e).__name__}: {e}'[:420],time.time()-t
    finally:
        if m:
            if os.path.exists(m.d+'/errors') and n!='failed_switch_loses_nothing': print(n,'SWITCH ERRORS:',open(m.d+'/errors').read().strip(),m.gen)
            m.close()
if __name__=='__main__':
    names=sys.argv[1:] or list(C); bad=0
    with cf.ThreadPoolExecutor(6) as ex:
        for n,ok,msg,t in ex.map(one,names):
            print(('PASS ' if ok else 'FAIL ')+f'{n} ({t:.1f}s) {msg}',flush=True); bad+=not ok
    print(f'{len(names)-bad} of {len(names)} passed')
