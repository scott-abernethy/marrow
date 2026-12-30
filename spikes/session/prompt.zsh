# Loaded last by the user's own interactive zsh. It edits lines and draws the prompt as usual,
# but hands each line to Marrow and never runs it.
source $MARROW_CODE/state.zsh
typeset -g _mw_gen=0 _mw_seq=0
_mw_preexec() {
  (( _mw_gen++ ))
  print -rn -- "$1" > $MARROW_DIR/line.$_mw_gen
  _mw_diff $MARROW_DIR/late.$_mw_gen # what the user's hooks and key bindings changed since the prompt
  _mw_event line $_mw_gen $_mw_count
  local _mw_r; IFS=' ' read -r _mw_r _mw_f < $MARROW_DIR/result
  [[ -n $_mw_f ]] && _mw_load $_mw_f
  [[ -n $_mw_f || $_mw_count != 0 ]] && _mw_snap
  typeset -g _mw_ret=$_mw_r
  # Documented in zshmisc: setting ERR_EXIT in a DEBUG trap skips the command that follows. The
  # "return" gives the prompt its status. It must stay a string: a TRAPDEBUG function can't return 0.
  trap '(( $#funcstack )) || { setopt err_exit; return $_mw_ret }' DEBUG
}
_mw_first() { trap - DEBUG }
_mw_precmd() {
  local _mw_s=$?
  # Stay last, so that changes made by the user's hooks (mise, direnv) are seen.
  [[ $precmd_functions[-1] == _mw_precmd ]] || precmd_functions=(${precmd_functions:#_mw_precmd} _mw_precmd)
  [[ $preexec_functions[-1] == _mw_preexec ]] || preexec_functions=(${preexec_functions:#_mw_preexec} _mw_preexec)
  (( _mw_seq++ )) # an empty line or a syntax error gets here without running anything
  _mw_diff $MARROW_DIR/pre.$_mw_seq; (( _mw_count )) && _mw_snap
  _mw_event ready $_mw_gen $_mw_count $_mw_s $_mw_seq
}
preexec_functions+=(_mw_preexec)
precmd_functions=(_mw_first $precmd_functions _mw_precmd)
