# Runs one line for flesh, Marrow's own prompt, in fish. Marrow starts it early, so the user's startup files
# have been read and it is waiting by the time Return is pressed.
#
# It carries nothing over itself. Marrow sends the folder and exported variables as `run`, and reads the
# new ones from `now`. A line that never gets that far changes nothing.
set -g _mw_d $MARROW_DIR
set -g _mw_n $MARROW_RUN
set -e MARROW_DIR MARROW_RUN
function _mw_mark; builtin printf '\e]7133;%s;%s\a' $_mw_k $argv[1] >/dev/tty; end
function _mw_status; return $argv[1]; end
# fish says 0 for a job that Ctrl-Z paused. 148 is what other shells say, and how Marrow knows.
function _mw_done
    set -l s $argv[1]
    for p in (builtin jobs -p 2>/dev/null)
        string match -q 'T*' -- (/bin/ps -o stat= -p $p); and set s 148
    end
    _mw_mark "done;$s;1"
end
function out; command $MARROW_BIN out $argv; end
# Without -n, `read` takes all that is waiting in a pipe and drops what comes after the first line. If fish was
# slow to start, that would be the line it was given.
function _mw_read; builtin read -n 999 -g $argv[1] <$_mw_d/go.$_mw_n; end
status job-control full # or a paused command couldn't be resumed
_mw_read _mw_k
/usr/bin/env -0 >$_mw_d/was.$_mw_n
_mw_mark ready
_mw_read _mw_s
builtin read -z -g _mw_l <$_mw_d/line.$_mw_n
builtin source $_mw_d/run.$_mw_n
or set _mw_l 'echo "marrow: this folder is gone, so the line was not run" >&2; _mw_status 1'
_mw_mark 'start;'
_mw_status $_mw_s
builtin eval $_mw_l
set -l s $status
# Starting a job leaves the status of the line before.
builtin jobs -q; and test $s = $_mw_s; and set s 0
/usr/bin/env -0 >$_mw_d/now.$_mw_n
_mw_done $s
# Stay for any jobs. Marrow writes here now and then, and "on" means that a paused one should go on.
while _mw_read _mw_l
    if test "$_mw_l" = on
        builtin fg >/dev/null 2>&1
        _mw_done $status
    else if not builtin jobs -q
        kill -KILL $fish_pid # not "exit", which would run the user's exit hooks
    end
end
