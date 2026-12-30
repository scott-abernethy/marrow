# The runner's start-up. It is an ordinary interactive fish, waiting at an empty prompt. Marrow types one
# line into it (see marrow.py). So Ctrl-C and Ctrl-Z work as they always do.
source $MARROW_CODE/state.fish
set -g fish_history '' # nothing here belongs in the user's history
while read -l _mw_i; source $_mw_i 2>/dev/null; end < $MARROW_DIR/state.$MARROW_GEN
if set -q MARROW_FULL; _mw_diff $MARROW_FULL.tmp; command mv $MARROW_FULL.tmp $MARROW_FULL; end
function _mw_quiet # the prompt, and anything that reacts to it, belongs to the prompt shell
    for _mw_n in (functions --handlers | string match -rg '^fish_(?:prompt|preexec|postexec|exit|cancel|posterror) (.*)' | string split ' ')
        string match -q '_mw_*' -- $_mw_n; or functions -e -- $_mw_n
    end
    for _mw_n in fish_prompt fish_right_prompt fish_mode_prompt fish_title fish_greeting; function $_mw_n; end; end
    _mw_diff /dev/null
end
_mw_quiet
status job-control full # so that fg works inside a function
function _mw_start # what Marrow types is "_mw_start; eval $_mw_line; _mw_report $status"
    read -l _mw_last _mw_late < $MARROW_DIR/go.$MARROW_GEN
    if test -n "$_mw_late"; source $_mw_late 2>/dev/null; _mw_quiet; end
    read -gz _mw_line < $MARROW_DIR/line.$MARROW_GEN
    printf '\e]marrow-start\a' # Marrow drops everything before this, which is fish drawing our command
    _mw_event start $MARROW_GEN $fish_pid; return $_mw_last
end
function _mw_report -a _mw_s
    set -g _mw_done; _mw_diff $MARROW_DIR/delta.$MARROW_GEN
    _mw_event done $MARROW_GEN $_mw_s $_mw_count (jobs -p | count)
    # Keys the line didn't read would be taken as commands here, so wait until Marrow has taken them.
    read -l _mw_x < $MARROW_DIR/go.$MARROW_GEN
    _mw_tend
end
function _mw_tend # looks after jobs. Returning to the prompt would draw it among their output.
    while jobs -q
        read -l _mw_req < $MARROW_DIR/ctl.$MARROW_GEN # Marrow writes here regularly, so this never waits long
        eval $_mw_req; set -l _mw_s $status
        test "$_mw_req" = true; or _mw_event job $MARROW_GEN $_mw_s
    end
    _mw_event gone $MARROW_GEN 0; kill -KILL $fish_pid
end
function _mw_back --on-event fish_prompt
    set -l _mw_s $status
    set -q _mw_warm; or begin; set -g _mw_warm; _mw_event warm $MARROW_GEN $fish_pid; return; end
    if set -q _mw_done; _mw_event job $MARROW_GEN $_mw_s; _mw_tend; end
    _mw_report $_mw_s # the line was interrupted, so _mw_report wasn't reached
end
