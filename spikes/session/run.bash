# The runner's start-up file. It is an ordinary interactive bash, waiting at an empty prompt.
# Marrow types one line into it, which sources line.bash. So Ctrl-C and Ctrl-Z work as they always do.

. "$MARROW_CODE/state.bash"
set +o history; unset HISTFILE
while IFS= read -r _mw_i <&3 || [ -n "$_mw_i" ]; do . "$_mw_i" 2>/dev/null; done 3< "$MARROW_DIR/state.$MARROW_GEN"
_mw_ifs=$IFS
if [ -n "$MARROW_FULL" ]; then _mw_diff "$MARROW_FULL.tmp"; command mv "$MARROW_FULL.tmp" "$MARROW_FULL"; fi
_mw_snap
_mw_hide() { _mw_ps=$PS1 _mw_pc=$PROMPT_COMMAND; PS1= PROMPT_COMMAND=; }
_mw_report() { # $1 is the line's status
  _mw_ifs=$IFS; IFS=$' \t\n'; _mw_diff "$MARROW_DIR/delta.$MARROW_GEN"; PS1= PROMPT_COMMAND=_mw_idle
  jobs -p >| "$_mw_tmp"; _mw_read _mw_j "$_mw_tmp"
  _mw_event done $MARROW_GEN $1 $_mw_count ${#_mw_j}
  # Keys the line didn't read would be taken as commands here, so wait until Marrow has taken them.
  read -r _mw_i < "$MARROW_DIR/go.$MARROW_GEN"
  _mw_poll=1; _mw_idle
}
_mw_back() { _mw_report $?; } # the line was interrupted, so line.bash didn't get to its end
_mw_idle() { # back at the prompt, with jobs to look after
  local s=$?; [ -n "$_mw_poll" ] || _mw_event job $MARROW_GEN $s; _mw_poll=
  jobs > /dev/null; jobs -p >| "$_mw_tmp"; [ -s "$_mw_tmp" ] && return
  _mw_event gone $MARROW_GEN 0; kill -KILL $$ # not "exit", which would run the user's exit trap
}
_mw_hide
_mw_event warm $MARROW_GEN $$
