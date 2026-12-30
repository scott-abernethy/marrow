# Runs one line in its own terminal, then goes away. Started early, so it is ready and waiting.
#
# Everything is at the top level, for two reasons. "typeset" in the line has to stay global. And if
# the line were inside a loop or block, Ctrl-Z would make zsh copy the shell to finish it later.
# But zsh calls the user's preexec hooks for each statement here, so they are hidden in between.
_mw_hide() {
  typeset -ga _mw_pf=($preexec_functions); preexec_functions=()
  (( $+functions[preexec] )) && { functions[_mw_pe]=$functions[preexec]; unfunction preexec }; return 0
}
_mw_show() {
  preexec_functions=($_mw_pf)
  (( $+functions[_mw_pe] )) && { functions[preexec]=$functions[_mw_pe]; unfunction _mw_pe }; return 0
}
_mw_prepare() {
  local _mw_i; for _mw_i in ${(f)"$(<$MARROW_DIR/state.$MARROW_GEN)"}; do _mw_load $_mw_i; done
  if [[ -n $MARROW_FULL ]]; then _mw_diff $MARROW_FULL.tmp && command mv $MARROW_FULL.tmp $MARROW_FULL; fi
  _mw_snap; _mw_hide
  _mw_event warm $MARROW_GEN $$
  local _mw_x; IFS=' ' read -r _mw_last _mw_x < $MARROW_DIR/go.$MARROW_GEN
  _mw_line=$(<$MARROW_DIR/line.$MARROW_GEN)
  if [[ -n $_mw_x ]]; then _mw_show; for _mw_i in ${(s: :)_mw_x}; do _mw_load $_mw_i; done; _mw_resnap; _mw_hide; fi
  _mw_event start $MARROW_GEN $$
}
_mw_report() {
  _mw_show; _mw_diff $MARROW_DIR/delta.$MARROW_GEN; preexec_functions=()
  _mw_event done $MARROW_GEN $_mw_s $_mw_count $#jobstates
  # Keys the line didn't read vanish with this shell, so wait until Marrow has taken them.
  local _mw_x; read -r _mw_x < $MARROW_DIR/go.$MARROW_GEN
}
source $MARROW_CODE/state.zsh
zmodload zsh/zselect zsh/zle
_mw_prepare
setopt monitor
{
  _mw_show; _mw_status $_mw_last
  eval "$_mw_line"
} always {
  _mw_s=$?
  # An error or Ctrl-C ends the line, not the reporting.
  (( TRY_BLOCK_INTERRUPT )) && _mw_s=130
  TRY_BLOCK_ERROR=0 TRY_BLOCK_INTERRUPT=0
  _mw_hide
}
_mw_report
# Stay for any jobs, taking requests from Marrow.
TRAPINT() { return 0 }
_mw_busy() { # after "eval", a job stopped twice stays listed when it has ended, so look for its processes
  local _mw_j; for _mw_j in $jobstates; do for _mw_j in ${${(M)${(s.:.)_mw_j}:#<->=*}%%=*}; do kill -0 $_mw_j 2>/dev/null && return 0; done; done; return 1
}
_mw_tend() {
  {
    if [[ -s $MARROW_DIR/ctl.$MARROW_GEN ]]; then
      local _mw_req=$(<$MARROW_DIR/ctl.$MARROW_GEN); : >| $MARROW_DIR/ctl.$MARROW_GEN
      eval $_mw_req; _mw_event job $MARROW_GEN $? $_mw_req
    fi
    zselect -t 5
  } always { TRY_BLOCK_ERROR=0 TRY_BLOCK_INTERRUPT=0 }
}
while _mw_busy; do _mw_tend; done
_mw_event gone $MARROW_GEN 0
kill -KILL $$ # not "exit", which would run the user's exit hooks after every command
