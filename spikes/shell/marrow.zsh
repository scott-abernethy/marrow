# Step 1 spike: give every command its own terminal by forking the shell.
#
# Just before a command runs, the shell forks. The copy moves to a fresh terminal, runs the
# command and carries on as the user's shell. The original never runs another command line: it
# stays with any jobs it owns, answering "fg" and "bg" from Marrow, and leaves when they end.
zmodload zsh/system zsh/parameter zsh/zselect
module_path=($MARROW_MOD $module_path)
typeset -gi MARROW_GEN=0

_marrow_event() { print -r -- "$@" >> $MARROW_DIR/events }

_marrow_preexec() {
  local before=${sysparams[pid]}
  if zmodload marrow/fork 2>/dev/null; then
    zmodload -u marrow/fork
    [[ $before == ${sysparams[pid]} ]] && return # could not switch: run the command here
    (( MARROW_GEN++ ))
    _marrow_event start $MARROW_GEN ${sysparams[pid]}
    return
  fi
  # Whatever happens in here, including Ctrl-C, this shell must not go back to its prompt:
  # the copy is running the command, so there would be two shells acting on one line.
  # Without the trap, a job killed by Ctrl-C also breaks the loop that looks after the others.
  TRAPINT() { return 0 }
  {
    _marrow_tend
  } always {
    TRY_BLOCK_ERROR=0 TRY_BLOCK_INTERRUPT=0
    _marrow_event gone $MARROW_GEN ${#jobstates}
    kill -KILL ${sysparams[pid]} # skip exit hooks: the copy is the user's shell now
  }
}
_marrow_tend() { while (( ${#jobstates} )); do _marrow_tend_once; done }
_marrow_tend_once() {
  local req
  {
    if [[ -s $MARROW_DIR/ctl.$MARROW_GEN ]]; then
      req=$(<$MARROW_DIR/ctl.$MARROW_GEN); : >| $MARROW_DIR/ctl.$MARROW_GEN
      eval $req
      _marrow_event job $MARROW_GEN $? $req
    fi
    zselect -t 5 # a real version would block on a socket
  } always { TRY_BLOCK_ERROR=0 TRY_BLOCK_INTERRUPT=0 }
}
_marrow_precmd() { local s=$?; _marrow_event done $MARROW_GEN $s $PWD; return s }
preexec_functions+=(_marrow_preexec)
precmd_functions=(_marrow_precmd $precmd_functions)
