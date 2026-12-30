# Runs one line in a terminal of its own, then goes away. Marrow starts it early, so that it has loaded
# the session's state and is waiting by the time the user presses Enter.
#
# It is an ordinary interactive zsh. The line is put in its editor and accepted, as if typed, so that
# errors, Ctrl-C and Ctrl-Z are zsh's own. Until the line starts, the user's hooks and widgets are set
# aside: they belong to the prompt, and have already run there.
typeset -g +x _mw_gen=$MARROW_RUN _mw_full=$MARROW_FULL
source $MARROW_SHELL/state.zsh
unset MARROW_DIR MARROW_SHELL MARROW_RUN MARROW_FULL
unsetopt prompt_sp # see marrow.zsh
typeset -ga _mw_hooks=(precmd preexec zshaddhistory) _mw_quiet=(banghist correct correctall)
typeset -ga _mw_wids=(zle-line-init zle-line-pre-redraw zle-line-finish zle-keymap-select)
typeset -gA _mw_hf _mw_ha _mw_hw _mw_ho _mw_hp
_mw_aside() {
  emulate -L zsh -o no_aliases
  local _mw_k
  for _mw_k in $_mw_hooks; do
    (( $+functions[$_mw_k] )) && { _mw_hf[$_mw_k]=$functions[$_mw_k]; unfunction $_mw_k }
    (( ${(P)+${:-${_mw_k}_functions}} )) && { _mw_ha[$_mw_k]=${(Pj: :)${:-${_mw_k}_functions}}; unset ${_mw_k}_functions }
  done
  for _mw_k in $_mw_wids; do [[ $widgets[$_mw_k] == user:* ]] && { _mw_hw[$_mw_k]=${widgets[$_mw_k]#user:}; zle -D $_mw_k }; done
  for _mw_k in $_mw_quiet; do _mw_ho[$_mw_k]=$_mw_o1[$_mw_k]; _mw_o2[$_mw_k]=off; done
  for _mw_k in PS1 RPS1; do (( $+parameters[$_mw_k] )) && _mw_hp[$_mw_k]=${(P)_mw_k}; done; PS1= RPS1=
  zle -N zle-line-init _mw_feed
  typeset -ga preexec_functions=(_mw_start) # not "preexec", or zsh would go on to the user's own functions
  zshaddhistory() { return 1 } # the prompt shell has saved the line already
}
_mw_back() {
  emulate -L zsh -o no_aliases
  local _mw_k; unfunction zshaddhistory; unset preexec_functions; zle -D zle-line-init
  for _mw_k in ${(k)_mw_hf}; do functions[$_mw_k]=$_mw_hf[$_mw_k]; done
  for _mw_k in ${(k)_mw_ha}; do typeset -ga ${_mw_k}_functions; set -A ${_mw_k}_functions ${(s: :)_mw_ha[$_mw_k]}; done
  for _mw_k in ${(k)_mw_hw}; do zle -N $_mw_k $_mw_hw[$_mw_k]; done
  unset RPS1; for _mw_k in ${(k)_mw_hp}; do typeset -g $_mw_k=$_mw_hp[$_mw_k]; done
  _mw_o2=("${(@kv)_mw_ho}")
  # zsh calls "precmd" first after the line, however it ended and whatever it did to the other hooks.
  _mw_theirs=$functions[precmd]; functions[precmd]='{ _mw_report; } 2>/dev/null'; _mw_ours=$functions[precmd]
}
_mw_on_init() { }; _mw_on_finish() { } # a plugin may have kept references to the prompt shell's
_mw_feed() { BUFFER=$_mw_line; zle .accept-line }
# Error output is hidden so that "set -x" doesn't show these in the result.
_mw_start() {
  unsetopt local_options
  local REPLY
  _mw_back
  _mw_escape "$PWD"
  _mw_set
  _mw_mark "start;$REPLY" # everything printed before this was zsh's editor, and Marrow drops it
} 2>/dev/null
_mw_report() {
  _mw_s=$?
  [[ -n "$_mw_plain" ]] || _mw_opts
  _mw_end
} 2>/dev/null
_mw_end() {
  emulate -L zsh -o no_aliases
  if [[ $functions[precmd] == $_mw_ours ]]; then
    if [[ -n $_mw_theirs ]]; then functions[precmd]=$_mw_theirs; else unfunction precmd; fi
  fi
  _mw_count=0; [[ -n $_mw_plain ]] || _mw_diff $_mw_dir/delta.$_mw_gen
  _mw_mark "done;$_mw_s;$_mw_count"
  # Keys the line didn't read would vanish with this shell, so wait until Marrow has taken them.
  local _mw_x; builtin read -r _mw_x < $_mw_dir/go.$_mw_gen
  # Stay for any jobs. Without the trap, a job killed by Ctrl-C would also end this loop.
  TRAPINT() { return 0 }
  local _mw_go; exec {_mw_go}<>$_mw_dir/go.$_mw_gen
  while (( $#jobstates )); do
    {
      if builtin read -t 0.2 -r -u $_mw_go _mw_x; then # Marrow asks for the paused job to go on
        builtin fg %${${(onk)jobstates}[-1]}
        _mw_mark "done;$?;0"
      fi
    } always { TRY_BLOCK_ERROR=0 TRY_BLOCK_INTERRUPT=0 }
  done
  builtin kill -KILL $$ # not "exit", which would run the user's exit hooks after every command
}
_mw_read_state() {
  emulate -L zsh
  local _mw_i; for _mw_i in ${(f)"$(<$_mw_dir/state.$_mw_gen)"}; do _mw_load $_mw_i; done
}
_mw_wait() {
  emulate -L zsh
  if [[ -n $_mw_full ]]; then _mw_diff $_mw_full.new && command mv -f $_mw_full.new $_mw_full; fi
  _mw_snap
  # Marrow sends the last status, this command's ID, and any changes the prompt shell made since.
  local _mw_x; IFS=' ' builtin read -r _mw_last MARROW_ID _mw_x < $_mw_dir/go.$_mw_gen
  export MARROW_ID
  _mw_line=$(<$_mw_dir/line.$_mw_gen)
  [[ -z $_mw_x ]] || { _mw_load $_mw_x; _mw_late=1 }
}
typeset -g _mw_plain= _mw_late= _mw_line= _mw_last=0 _mw_s=0 _mw_theirs= _mw_ours=

_mw_read_state; _mw_set; _mw_opts
_mw_wait; _mw_set; _mw_opts
[[ -z "$_mw_late" ]] || _mw_resnap
[[ ! -e "$_mw_dir/plain.$_mw_gen" ]] && ! _mw_only_programs "$_mw_line" || _mw_plain=1
_mw_aside; _mw_set
for _mw_k in "${(@k)_mw_own[@]}"; do options[$_mw_k]="${_mw_own[$_mw_k]}"; done
_mw_own=(); unset _mw_k
