"""Session checks: the step 1 checks, then the prompt. Usage: python3 checks.py [name ...]"""
import warnings; warnings.simplefilter('ignore')
import concurrent.futures as cf,fcntl,os,pty,re,select,signal,struct,subprocess,sys,tempfile,termios,time
from marrow import Marrow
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
def ctrl_z_twice_then_finish(m):
    g=m.start('sleep 1; echo after'); time.sleep(.2); m.key(g,b'\x1a'); m.wait('done',g,3); m.ctl(g,'fg'); m.until(g,'continued'); time.sleep(.2); m.key(g,b'\x1a'); m.wait('job',g,3); m.ctl(g,'fg %1'); m.wait('gone',g,4); has(m.text(g),'after') # by number: zsh forgets which job is current
@check
def preexec_hooks_run_once(m):
    p=tempfile.mktemp(); m.run(f'hook() {{ echo $1 >> {p} }}; autoload -Uz add-zsh-hook; add-zsh-hook preexec hook'); m.run('true'); m.run('true 2'); assert open(p).read()=='true\ntrue 2\n',open(p).read()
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
    d=tempfile.mkdtemp(); port=20000+os.getpid()%20000 # suites may run side by side
    for k in ('host','user'): subprocess.run(['ssh-keygen','-q','-t','ed25519','-N','','-f',f'{d}/{k}'],check=True)
    open(d+'/cfg','w').write(f'Port {port}\nListenAddress 127.0.0.1\nHostKey {d}/host\nAuthorizedKeysFile {d}/user.pub\nPidFile none\nStrictModes no\nUsePAM no\n')
    s=subprocess.Popen(['/usr/sbin/sshd','-d','-f',d+'/cfg'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(.6)
    try:
        g=m.start(f'ssh -F /dev/null -t -p {port} -i {d}/user -o IdentitiesOnly=yes -o UserKnownHostsFile={d}/kh 127.0.0.1 "read x; echo remote-\\$x"'); m.until(g,'(yes/no'); m.key(g,b'yes\r'); time.sleep(1); m.key(g,b'typed\r'); m.until(g,'remote-typed'); m.wait('done',g,5)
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
def LIMIT_wait_for_earlier_job(m):
    m.run('sleep 1 &'); a=m.run('wait $! ; echo waited=$?'); has(a,'waited=0')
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
def LIMIT_open_files_carry_over(m):
    p=tempfile.mktemp(); m.run(f'exec 5>{p}'); m.run('echo kept >&5'); assert open(p).read()=='kept\n'
@check
def LIMIT_history_command(m):
    m.run('echo first-one'); has(m.run('fc -l'),'first-one')
@check
def ulimit_carries_over(m):
    m.run('ulimit -n 200'); has(m.run('ulimit -n'),'200')
@check
def speed_of_two_hundred_commands(m):
    t=[];b=[]
    for i in range(200): m.run('n=$((n+1))'); t.append(m.latency); b.append(m.back)
    has(m.run('echo total=$n'),'total=200'); time.sleep(.3)
    left=[g for g,p in m.pid.items() if g not in ('p',m.gen+1) and alive(p)]; assert not left,f'{len(left)} runners left'
    assert any(l.startswith(m.d+'/full') for l in m.log),'never compacted'
    t.sort(); b.sort(); return f'Enter to running: median {t[100]:.1f} ms, worst {t[-1]:.1f}. Finished to prompt: median {b[100]:.1f} ms, worst {b[-1]:.1f}'
# State
@check
def more_state_carries_over(m):
    for l in ['readonly RO=fixed','typeset -i num=7','typeset -T COLP colp; colp=(/a /b)','IFS=:','unalias -a; alias -g G="| grep"; alias -s txt=cat','hash -d proj=/usr/lib','pushd /usr >/dev/null; pushd /tmp >/dev/null','trash=1','unset trash','gone() { :; }','unfunction gone',"multi=$'line1\\nline2'",'e=("" "x y" "")','path+=(/extra/bin)','zmodload zsh/datetime','ls() { command ls -d "$@" }','typeset mine=global']: m.run(l)
    has(m.run('print -r -- "$RO ${(t)num} $COLP ${#e} ${trash-unset} $+functions[gone] ${(q)IFS} $mine ${(qq)multi}"; [[ -n $EPOCHSECONDS ]] && echo dt; echo abc G b; print ~proj; dirs; [[ $PATH == *:/extra/bin ]] && echo path; ls /usr'),"fixed integer /a:/b 3 unset 0 : global 'line1\nline2'\ndt\nabc\n/usr/lib\n")
    has(m.text(m.gen),'path\n/usr')
@check
def cd_dash_works(m): m.run('cd /usr'); m.run('cd /tmp'); has(m.run('cd -'),'/usr'); has(m.run('pwd'),'/usr')
@check
def aliases_with_the_same_name_as_a_command(m):
    m.run('alias ls="ls -d"'); m.run('lf() { ls "$@" }'); m.run('true'); has(m.run('functions lf; lf /usr'),'ls -d "$@"\n}\n/usr'); hasnt(m.text(m.gen),'-d -d')
@check
def hooks_in_the_prompt_shell_reach_commands(m): # how mise and direnv work
    m.run('hook() { [[ $PWD == /usr ]] && export TOOL=on || unset TOOL }; autoload -Uz add-zsh-hook; add-zsh-hook precmd hook'); m.run('true')
    m.run('cd /usr'); has(m.run('echo tool=$TOOL'),'tool=on'); m.run('cd /'); has(m.run('echo tool=[$TOOL]'),'tool=[]')
@check
def interactive_commands_reach_the_prompt_shell(m): # bindkey, zstyle, and zle widgets typed at the prompt
    m.run('hello() { LBUFFER+="echo from-widget" }; zle -N hello; bindkey "^G" hello'); g=m.gen+1; os.write(m.m['p'],b'\x07'); time.sleep(.2); has(m.run(''),'from-widget')
@check
def prompt_shell_runs_nothing(m):
    p=tempfile.mktemp()
    for l in ['true; X {p}; X {p}','X {p} & sleep .1','{{ X {p} }}; true','for i in 1 2; do X {p}; done','true && X {p}; X {p}','(X {p}); true']: m.run(l.replace('X','echo $MARROW_GEN >>').format(p=p))
    r=open(p).read().split('\n'); assert r==['1','1','2','3','4','4','5','5','6',''],r
@check
def status_reaches_the_prompt(m):
    for l,w in [('(exit 3)','3% '),('true; true','0% '),('false; true','0% '),('true; (exit 9)','9% ')]: m.run(l); time.sleep(.05); assert m.text('p').endswith(w),(l,m.text('p')[-90:])
@check
def unfinished_lines_continue(m):
    os.write(m.m['p'],b'for i in a b; do\r'); time.sleep(.2); has(m.run('echo item-$i; done'),'item-a\nitem-b')
@check
def bang_bang(m): m.run('echo one'); has(m.run('!! two'),'one two')
@check
def syntax_error_is_harmless(m): os.write(m.m['p'],b'echo )\r'); time.sleep(.2); has(m.text('p'),'parse error'); has(m.run('echo fine'),'fine')
@check
def error_inside_a_line(m): m.run('x=kept; : ${nope?missing}; echo not-here'); hasnt(m.text(m.gen),'not-here'); assert m.status==1,m.status; has(m.run('echo $x'),'kept')
@check
def typing_ahead(m):
    g=m.start('sleep 1'); time.sleep(.2); m.key(g,b'echo typed-early\r'); m.wait('done',g,4); m.wait('done',g+1,4); has(m.text(g+1),'typed-early')
@check
def half_typed_ahead(m):
    g=m.start('sleep 1'); time.sleep(.2); m.key(g,b'echo half-'); m.wait('ready',g,4); time.sleep(.1); has(m.run('line'),'half-line')
# Failure
@check
def crash_costs_one_command(m):
    m.run('x=before'); g=m.start('x=lost; kill -KILL $$'); m.wait('crash',g); has(m.run('echo $x st=$?'),'before st=137')
@check
def crash_while_waiting(m): # the shell that is ready for the next command dies before it is used
    m.run('x=safe'); m.wait('warm',m.gen+1); os.kill(m.pid[m.gen+1],signal.SIGKILL); time.sleep(.1); has(m.run('echo $x'),'safe')
@check
def exit_ends_the_session(m): g=m.start('exit 4'); e=m.wait('over',g); assert e[2]=='4' and m.over
@check
def exit_hooks_dont_run_after_each_command(m):
    p=tempfile.mktemp(); m.run(f'zshexit() {{ echo bye >> {p} }}'); m.run('true'); m.run('true'); assert not os.path.exists(p)
# The real thing: the user's own setup, compared with the same setup outside Marrow
def plain(rc):
    d=tempfile.mkdtemp(); open(d+'/.zshrc','w').write(rc+'\nunset HISTFILE\n'); m,s=os.openpty(); fcntl.ioctl(m,termios.TIOCSWINSZ,struct.pack('HHHH',24,80,0,0)); pid=os.fork()
    if pid==0:
        os.setsid(); fcntl.ioctl(s,termios.TIOCSCTTY,0)
        for i in range(3): os.dup2(s,i)
        os.closerange(3,256); e={k:os.environ[k] for k in ('HOME','PATH','USER','LOGNAME','TMPDIR') if k in os.environ}; os.execve('/bin/zsh',['zsh','-i'],e|{'TERM':'xterm-256color','LANG':'en_US.UTF-8','SHELL':'/bin/zsh','ZDOTDIR':d})
    os.close(s); return m,pid
def read(m,quiet=.5,t=6):
    b=b''; e=time.time()+t
    while time.time()<e and select.select([m],[],[],quiet)[0]: b+=os.read(m,65536)
    return b
MINE='ZDOTDIR=$HOME; source $HOME/.zshrc'
@check
def MINE_state_survives(m):
    q='print -rl -- F:${^${(k)functions:#(_mw_*|TRAPDEBUG)}} A:${^${(k)aliases}} V:${^${(k)parameters:#(_mw_*|MARROW*)}} O:${(kv)options} P:$PATH > '
    p=tempfile.mktemp(); m.run(q+p); a=set(open(p).read().split('\n')); m.run('true'); m.run(q+p+'2'); b=set(open(p+'2').read().split('\n'))
    fd,pid=plain(MINE); read(fd,1.5,8); os.write(fd,(q+p+'3\r').encode()); read(fd,.6); os.kill(pid,9); os.close(fd); os.waitpid(pid,0); c=set(open(p+'3').read().split('\n'))
    assert len(c)>1000,len(c); lost=sorted(x for x in c-b if x[:2] in('F:','A:')); assert not lost,lost[:20]
    hasnt(m.text(m.gen),'zsh:'); return f'{len([x for x in c if x[:2] in ("F:","A:")])} functions and aliases, none missing. Variables missing: {" ".join(sorted(x[2:] for x in c-b if x[:2]=="V:")) or "none"}'
@check
def MINE_speed(m): # from pressing Enter to being able to type again, against plain zsh with the same setup
    on=b'\x1b[?2004h'; t=[]; e=[]
    for i in range(30):
        m.wait('warm',m.gen+1); m.sleep(.1); n=len(m.out['p']); a=time.perf_counter(); m.start('true'); e.append(m.latency); w=time.time()+3
        while on not in m.out['p'][n:] and time.time()<w: m.pump(.0005)
        t.append((time.perf_counter()-a)*1000)
    fd,pid=plain(MINE); read(fd,1.5,8); p=[]
    for i in range(30):
        time.sleep(.1); os.write(fd,b'true'); read(fd,.1); b=b''; a=time.perf_counter(); os.write(fd,b'\r')
        while on not in b: b+=os.read(fd,65536)
        p.append((time.perf_counter()-a)*1000)
    os.kill(pid,9); os.close(fd); os.waitpid(pid,0); t.sort(); p.sort(); e.sort()
    late=max(os.path.getsize(f'{m.d}/{f}') for f in os.listdir(m.d) if f.startswith('late.')); return f'Enter to running: median {e[15]:.0f} ms, worst {e[-1]:.0f}. Enter to next prompt: median {t[15]:.0f} ms, worst {t[-1]:.0f}. Plain zsh: median {p[15]:.0f} ms, worst {p[-1]:.0f}. Largest late change {late} bytes'
@check
def MINE_prompt_draws_the_same(m):
    fd,pid=plain(MINE); time.sleep(.2); a0=read(fd,1.5,8); r=[]
    try:
        for name,keys in [('cd into a git repository',b'cd '+os.path.dirname(os.path.abspath(__file__)).encode()+b'\r'),('failed command',b'false\r'),('after success',b'true\r'),('typing',b'echo hello'),('suggestion',b' wor'),('clear',b'\x15'),('completion',b'ls /usr/lo\t'),('vi mode',b'\x1b0dw'),('back',b'iecho\x1b'),('clear2',b'i\x15'),('search',b'\x12'),('cancel',b'\x07\x03')]:
            n=len(m.out['p']); os.write(fd,keys); os.write(m.m['p'],keys); x=read(fd,.6,4); time.sleep(.3); y=m.out['p'][n:]
            r.append((name,x==y,x,y))
    finally: os.kill(pid,9); os.close(fd); os.waitpid(pid,0)
    bad=[(n,x[k-30:k+260],y[k-30:k+260]) for n,ok,x,y in r if not ok for k in [max(30,next((i for i,(p,q) in enumerate(zip(x,y)) if p!=q),min(len(x),len(y))))]]; assert not bad,bad[:2]; return 'same bytes for '+', '.join(n for n,*_ in r if 'clear' not in n)
# Bash. These replace the checks above that are written in zsh, and SHARED ones run as they are.
B={}
def bash(f): B[f.__name__]=f; return f
SHARED='cd_and_command_on_one_line dev_tty_is_the_commands_own ctrl_c background_output_stays_put vim_edits_a_file pipeline_into_less fzf sudo_asks_on_the_right_terminal ssh_asks_and_runs resize_reaches_the_program garbage_is_contained ulimit_carries_over cd_dash_works status_reaches_the_prompt unfinished_lines_continue bang_bang typing_ahead half_typed_ahead crash_costs_one_command crash_while_waiting exit_ends_the_session LIMIT_wait_for_earlier_job LIMIT_jobs_lists_earlier_job LIMIT_fg_typed_at_prompt LIMIT_history_command LIMIT_open_files_carry_over speed_of_two_hundred_commands'.split()
@bash
def state_carries_over(m):
    for l in ['cd /usr/lib','export A=exported','b=(one "two words" "")','alias hi="echo hi-alias"','f(){ echo "fn ${b[1]} $1"; }','shopt -s extglob','declare -i num=7','readonly RO=fixed','IFS=:','trash=1','unset trash','gone() { :; }','unset -f gone',"multi=$'line1\\nline2'",'umask 027','set -o noclobber','a=user-a s=user-s n=user-n','pushd /usr >/dev/null','declare mine=global','complete -W "aa bb" hi','false']: m.run(l)
    has(m.run('echo "st=$?"'),'st=1')
    has(m.run('_sep=$IFS; printf "%s|" "$PWD" "$A" "${#b[@]}" "${b[1]}" "$num" "$RO" "$_sep" "${trash-unset}" "$multi" "$a$s$n" "$mine"; num+=1; echo $num; umask; dirs; hi; f x; type -t gone; shopt -q extglob && echo ON; [[ -o noclobber ]] && echo ON; complete -p hi; sh -c "echo child-\\$A"'),'/usr|exported|3|two words|7|fixed|:|unset|line1\nline2|user-auser-suser-n|global|8\n0027\n/usr /usr/lib\nhi-alias\nfn two words x\nON\nON\n')
    has(m.text(m.gen),"-W 'aa bb' hi\nchild-exported")
@bash
def ctrl_z_then_fg_then_ctrl_c(m):
    g=m.start('sleep 30'); m.sleep(.3); m.key(g,b'\x1a'); assert m.wait('done',g,3)[2] in('146','148'); has(m.run('echo meanwhile'),'meanwhile')
    m.ctl(g,'fg'); m.sleep(.3); m.key(g,b'\x03'); m.wait('gone',g,3); has(m.run('echo ok'),'ok')
@bash
def ctrl_z_twice_then_finish(m):
    g=m.start('sleep 1'); m.sleep(.2); m.key(g,b'\x1a'); m.wait('done',g,3); m.run('true'); m.ctl(g,'fg'); m.sleep(.3); m.key(g,b'\x1a'); m.wait('job',g,3); m.ctl(g,'fg'); m.wait('gone',g,4)
@bash
def bg_resumes_a_stopped_job(m):
    g=m.start('(sleep 0.5; echo resumed-output)'); m.sleep(.2); m.key(g,b'\x1a'); m.wait('done',g,3); m.run('true'); m.ctl(g,'bg'); m.until(g,'resumed-output'); m.wait('gone',g,3)
@bash
def vim_ctrl_z_and_back(m):
    p=tempfile.mktemp(); g=m.start(f'vim -u NONE {p}'); m.sleep(.6); m.key(g,b'ione\x1b\x1a'); m.wait('done',g,4); has(m.run('echo between'),'between')
    m.ctl(g,'fg'); m.sleep(.6); m.key(g,b'otwo\x1b:wq\r'); m.wait('gone',g,5); assert open(p).read()=='one\ntwo\n'
@bash
def read_builtin(m): g=m.start('read -r -p "name: " ans'); m.until(g,'name:'); m.key(g,b'scott\r'); m.wait('done',g,3); has(m.run('echo got-$ans'),'got-scott')
@bash
def heredoc(m): os.write(m.m['p'],b"cat <<'E' | tr a-z A-Z\rhello\r"); m.sleep(.3); has(m.run('E'),'HELLO')
@bash
def prompt_shell_runs_nothing(m):
    p=tempfile.mktemp()
    for l in ['true; X {p}; X {p}','X {p} & sleep .1','{{ X {p}; }}; true','for i in $(X {p}; echo 1 2); do X {p}; done','true && X {p}; X {p}','(X {p}) >> {p}','if X {p}; then X {p}; fi','case $(X {p}) in *) X {p};; esac',"echo 'q'\"$(X {p})\" # not #this"]: m.run(l.replace('X','echo $MARROW_GEN >>').format(p=p))
    r=open(p).read().split(); assert r==list('1123444556778 89'.replace(' ','')),r
@bash
def syntax_error_is_harmless(m): has(m.run('echo )'),'syntax error'); has(m.run('echo fine'),'fine')
@bash
def error_inside_a_line(m): m.run('x=kept; : ${nope?missing}; echo not-here'); hasnt(m.text(m.gen),'not-here'); assert m.status!=0; has(m.run('echo $x'),'kept')
@bash
def hooks_in_the_prompt_shell_reach_commands(m):
    m.run('hook() { if [ "$PWD" = /usr ]; then export TOOL=on; else unset TOOL; fi; }; PROMPT_COMMAND="hook;$PROMPT_COMMAND"'); m.run('true'); m.run('cd /usr'); has(m.run('echo tool=$TOOL'),'tool=on'); m.run('cd /'); has(m.run('echo tool=[$TOOL]'),'tool=[]')
@bash
def history_is_clean(m): # nothing of ours, nothing after a space, and nothing missing
    for l in ['echo one',' echo secret','echo two','echo $! && echo three','!!','']: m.run(l) if l else os.write(m.m['p'],b'\r')
    m.sleep(.2); os.write(m.m['p'],b'\x1b[A'*3); m.sleep(.2); has(m.run(''),'one\n'); hasnt(m.text('p').split('three')[-1],'secret')
@bash
def vi_mode(m):
    m.run('set -o vi') ; os.write(m.m['p'],b'echo one\x1bbcwtwo\x1b'); m.sleep(.7); has(m.run(''),'two')
@bash
def exit_trap_runs_only_at_the_end(m):
    p=tempfile.mktemp(); m.run(f"trap 'echo bye >> {p}' EXIT"); m.run('true'); assert not os.path.exists(p); g=m.start('exit 3'); m.wait('over',g); assert open(p).read()=='bye\n'
@bash
def BASH5_pasted_lines_all_run(m): os.write(m.m['p'],b'\x1b[200~echo p1\necho p2\x1b[201~'); m.sleep(.3); has(m.run(''),'p1\np2')
@bash
def BASH5_new_kinds_of_variable(m):
    m.run('declare -A map=([a b]=1 [c]="x y"); declare -n ref=target; target=pointed; declare -l low=ABC'); has(m.run('echo "${map[a b]} ${map[c]} $ref $low"'),'1 x y pointed abc'); m.run('map[d]=new; ref=changed'); has(m.run('echo "${#map[@]} $target"'),'3 changed')
STAR='eval "$(starship init bash)"; eval "$(mise activate bash)"'
@bash
def STARSHIP_prompt_follows_the_session(m): # the user's own prompt tools, in bash
    a=len(m.out['p']); m.run('cd '+os.path.dirname(os.path.abspath(__file__))); t=m.text('p'); has(t,'session'); m.run('false'); m.run('cd /usr/lib'); has(m.text('p')[-200:],'/usr/lib')
@bash
def STARSHIP_speed(m): # from Enter to being able to type again, against plain bash with the same tools
    def plainbash():
        d=tempfile.mkdtemp(); open(d+'/rc','w').write(STAR+'\nunset HISTFILE\n'); fd,sl=os.openpty(); pid=os.fork()
        if pid==0:
            os.setsid(); fcntl.ioctl(sl,termios.TIOCSCTTY,0)
            for i in range(3): os.dup2(sl,i)
            os.closerange(3,256); os.execve(EXE,['bash','--rcfile',d+'/rc','-i'],{k:v for k,v in m.env.items() if 'MARROW' not in k})
        os.close(sl); return fd,pid
    mark=b'\xe2\x9d'; t=[]; p=[]
    for i in range(25):
        m.wait('warm',m.gen+1); m.sleep(.1); n=len(m.out['p']); a=time.perf_counter(); os.write(m.m['p'],b'true\r'); w=time.time()+3
        while mark not in m.out['p'][n:].split(b'\n',1)[-1] and time.time()<w: m.pump(.0005)
        t.append((time.perf_counter()-a)*1000); m.wait('ready',i+1)
    fd,pid=plainbash(); read(fd,1,8)
    for i in range(25):
        time.sleep(.1); b=b''; a=time.perf_counter(); os.write(fd,b'true\r')
        while mark not in b.split(b'\n',1)[-1]: b+=os.read(fd,65536)
        p.append((time.perf_counter()-a)*1000); read(fd,.05)
    os.kill(pid,9); os.close(fd); os.waitpid(pid,0); t.sort(); p.sort(); return f'Enter to next prompt: median {t[12]:.0f} ms, worst {t[-1]:.0f}. Plain bash: median {p[12]:.0f} ms, worst {p[-1]:.0f}'
B|={n:C[n] for n in SHARED}
# Fish. The same idea.
F={}
def fish(f): F[f.__name__]=f; return f
@fish
def state_carries_over(m):
    for l in ['cd /usr/lib','set -gx A exported','set b one "two words" ""','alias hi "echo hi-alias"','function f; echo "fn $b[2] $argv"; end','abbr -a gco git checkout','set trash 1','set -e trash','function gone; end','functions -e gone','set multi "line1',]: m.run(l) if l!='set multi "line1' else None
    for l in [r'set multi line1\nline2','umask 027','set -U everywhere yes','set -a PATH /made/up','complete -c hi -a "aa bb"','bind ctrl-g "echo x"','false']: m.run(l)
    has(m.run('echo "st=$status"'),'st=1')
    has(m.run('echo $PWD $A (count $b) $multi $everywhere $PATH[-1]; umask; hi; f x; functions -q gone; or echo no-gone; set -q trash; or echo no-trash; abbr --show; complete hi; bind ctrl-g; sh -c "echo child-\\$A"'),'/usr/lib exported 3 line1\nline2 yes /made/up\n0027\nhi-alias\nfn two words x\nno-gone\nno-trash\n')
    for w in ['gco','aa bb','echo x','child-exported']: has(m.text(m.gen),w)
@fish
def output_is_only_the_commands(m): # none of fish's own drawing
    m.run('echo hello'); assert m.out[m.gen]==b'hello\r\n',m.out[m.gen]
    g=m.start('sleep 0.3 && echo late &'); m.wait('gone',g,4); assert m.out[g]==b'late\r\n',m.out[g]
    g=m.start('sleep 30'); m.sleep(.3); m.key(g,b'\x03'); m.wait('done',g,3); assert m.out[g].strip() in(b'^C',b''),m.out[g]
@fish
def ctrl_z_then_fg_then_ctrl_c(m):
    g=m.start('sleep 30'); m.sleep(.3); m.key(g,b'\x1a'); m.wait('done',g,3); has(m.run('echo meanwhile'),'meanwhile')
    m.ctl(g,'fg'); m.sleep(.4); m.key(g,b'\x03'); m.wait('gone',g,3); has(m.run('echo ok'),'ok')
@fish
def ctrl_z_twice_then_finish(m):
    g=m.start('sleep 1'); m.sleep(.2); m.key(g,b'\x1a'); m.wait('done',g,3); m.run('true'); m.ctl(g,'fg'); m.sleep(.3); m.key(g,b'\x1a'); m.wait('job',g,3); m.ctl(g,'fg'); m.wait('gone',g,4)
@fish
def bg_resumes_a_stopped_job(m):
    g=m.start('sh -c "sleep 0.5; echo resumed-output"'); m.sleep(.2); m.key(g,b'\x1a'); m.wait('done',g,3); m.run('true'); m.ctl(g,'bg'); m.until(g,'resumed-output'); m.wait('gone',g,3)
@fish
def ctrl_c_in_a_loop(m): g=m.start('set z 5; while true; sleep .05; end'); m.sleep(.3); m.key(g,b'\x03'); m.wait('done',g,3); has(m.run('echo z=$z'),'z=5')
@fish
def read_builtin(m): g=m.start('read -P "name: " -g ans'); m.until(g,'name:'); m.sleep(.2); m.key(g,b'scott\r'); m.wait('done',g,3); has(m.run('echo got-$ans'),'got-scott')
@fish
def prompt_shell_runs_nothing(m):
    p=tempfile.mktemp()
    for l in ['true; X','X & ; sleep .1','begin; X; end; true','for i in (X; echo 1 2); X; end','true && X; X','if X; X; end','switch (X); case "*"; X; end',"echo 'q'\"$(X)\" # not #this"]: m.run(l.replace('X',f'echo $MARROW_GEN >>{p}'))
    r=''.join(open(p).read().split()); assert r=='12344'+'556677'+'8',r
@fish
def syntax_error_is_harmless(m): os.write(m.m['p'],b'echo )\r'); m.sleep(.4); has(m.text('p'),'Unexpected'); os.write(m.m['p'],b'\x15'); has(m.run('echo fine'),'fine')
@fish
def unfinished_lines_continue(m): os.write(m.m['p'],b'for i in a b\r'); m.sleep(.2); os.write(m.m['p'],b'echo item-$i\r'); m.sleep(.2); has(m.run('end'),'item-a\nitem-b')
@fish
def pasted_lines_all_run(m): os.write(m.m['p'],b'\x1b[200~echo p1\necho p2\x1b[201~'); m.sleep(.3); has(m.run(''),'p1\np2')
@fish
def history_is_clean(m):
    for l in ['echo one',' echo secret','echo two']: m.run(l)
    m.sleep(.2); n=len(m.out['p']); os.write(m.m['p'],b'\x1b[A'*2); m.sleep(.3); seen=m.out['p'][n:].decode(); has(m.run(''),'one\n'); hasnt(seen,'secret'); hasnt(seen,'_mw')
@fish
def hooks_in_the_prompt_shell_reach_commands(m):
    m.run('function hook --on-event fish_prompt; if test $PWD = /usr; set -gx TOOL on; else; set -e TOOL; end; end'); m.run('true'); m.run('cd /usr'); has(m.run('echo tool=$TOOL'),'tool=on'); m.run('cd /'); has(m.run('echo "tool=[$TOOL]"'),'tool=[]')
@fish
def vi_mode(m): m.run('fish_vi_key_bindings'); os.write(m.m['p'],b'echo one\x1b'); m.sleep(.7); os.write(m.m['p'],b'bcwtwo\x1b'); m.sleep(.7); has(m.run(''),'two')
H=os.path.dirname(os.path.abspath(__file__))
FSTAR='starship init fish | source; mise activate fish | source'
@fish
def STARSHIP_prompt_follows_the_session(m):
    m.run('cd '+H); has(m.text('p'),'session'); m.run('false'); m.run('cd /usr/lib'); has(m.text('p')[-400:],'/usr/lib')
    t=[];b=[]
    for i in range(20): m.wait('warm',m.gen+1); m.run('true'); t.append(m.latency); b.append(m.back)
    t.sort(); b.sort(); return f'Enter to running: median {t[10]:.0f} ms. Finished to prompt: median {b[10]:.0f} ms'
F|={n:C[n] for n in SHARED if n not in('unfinished_lines_continue','bang_bang')}
def swap(name,*pairs): # the same check, with fish's syntax
    import inspect
    src=inspect.getsource((C|B)[name]); src=src[src.index('def '):]
    for a,b in pairs: assert a in src,(name,a); src=src.replace(a,b)
    ns={}; exec(src,globals(),ns); F[name]=ns[name]
swap('fzf',('v=$(printf','set v (printf'))
swap('crash_while_waiting',('x=safe','set x safe'))
swap('crash_costs_one_command',('x=before','set x before'),('x=lost; kill -KILL $$','set x lost; kill -KILL $fish_pid'),('$x st=$?','$x st=$status'))
swap('ctrl_c',('while true; do sleep 0.1; done','while true; sleep 0.1; end'))
swap('background_output_stays_put',('(sleep 0.6; echo late-line) &','sh -c "sleep 0.6; echo late-line" &'))
swap('status_reaches_the_prompt',('(exit 3)','sh -c "exit 3"'),('(exit 9)','sh -c "exit 9"'))
swap('LIMIT_open_files_carry_over',("exec 5>{p}","true 5>{p}"))
swap('LIMIT_wait_for_earlier_job',('wait $! ; echo waited=$?','wait $last_pid; and echo waited=$status'))
swap('LIMIT_history_command',('fc -l','history'))
swap('speed_of_two_hundred_commands',('n=$((n+1))','set n (math 0$n + 1)'),('range(200)','range(100)'),('total=200','total=100'),('t[100]','t[50]'),('b[100]','b[50]'))
F['speed_of_a_hundred_commands']=F.pop('speed_of_two_hundred_commands')
swap('STARSHIP_speed',("open(d+'/rc','w').write(STAR+'\\nunset HISTFILE\\n')","os.makedirs(d+'/fish'); open(d+'/fish/config.fish','w').write(FSTAR+'\\nfunction fish_greeting; end\\n')"),
    ("os.execve(EXE,['bash','--rcfile',d+'/rc','-i'],{k:v for k,v in m.env.items() if 'MARROW' not in k})","os.execve('/opt/homebrew/bin/fish',['fish','-i'],{k:v for k,v in m.env.items() if 'MARROW' not in k}|{'XDG_CONFIG_HOME':d,'XDG_DATA_HOME':d+'/data','fish_features':'no-query-term'})"),('Plain bash','Plain fish'))
swap('cd_dash_works',("has(m.run('cd -'),'/usr')","m.run('cd -')"))
FLAG=next((a for a in sys.argv if a in('--bash','--bash5','--fish')),''); FISH=FLAG=='--fish'; BASH=bool(FLAG) and not FISH; EXE='/opt/homebrew/bin/bash' if FLAG=='--bash5' else '/bin/bash'
if FLAG: sys.argv.remove(FLAG); C=F if FISH else {n:f for n,f in B.items() if FLAG=='--bash5' or not n.startswith('BASH5')}
def one(n):
    m=None; t=time.time()
    real=time.sleep; time.sleep=lambda t:m.sleep(t) if m else real(t)
    try: m=Marrow((FSTAR if n.startswith('STAR') else 'function fish_prompt; echo "$status% "; end')+'\nfunction fish_greeting; end','fish','/opt/homebrew/bin/fish') if FISH else Marrow((STAR if n.startswith('STAR') else "PS1='$?% '\nHISTCONTROL=ignoreboth"),'bash',EXE) if BASH else Marrow(MINE if n.startswith('MINE') else "PS1='%?%% '\n"); r=C[n](m); return n,True,r or '',time.time()-t
    except Exception as e: return n,False,f'{type(e).__name__}: {e}'[:700],time.time()-t
    finally:
        if m: m.close()
def apart(n): # a process each, so that none can hang or disturb the others
    try: r=subprocess.run([sys.executable,__file__,'--one',n]+[FLAG]*bool(FLAG),capture_output=True,text=True,timeout=20); return n,r.returncode==0,(r.stdout+r.stderr[-600:]).strip()
    except subprocess.TimeoutExpired: return n,False,'took more than 20 s'
if __name__=='__main__':
    if sys.argv[1:2]==['--one']:
        n,ok,msg,t=one(sys.argv[2]); print(f'({t:.1f}s) {msg}'); os._exit(not ok) if not sys.stdout.flush() else 0
    names=sorted(sys.argv[1:] or list(C),key=lambda n:('MINE' not in n)); bad=0; speed=[n for n in names if 'speed' in n]
    with cf.ThreadPoolExecutor(6) as ex:
        def show(r): limit=r[0].startswith('LIMIT') and not r[1]; print(('known ' if limit else 'PASS ' if r[1] else 'FAIL ')+f'{r[0]} {r[2]}',flush=True); return not r[1] and not limit
        for f in cf.as_completed([ex.submit(apart,n) for n in names if n not in speed]): bad+=show(f.result())
    for n in speed: bad+=show(apart(n)) # alone, so that the numbers mean something
    print(f'{bad} unexpected failures in {len(names)} checks')
