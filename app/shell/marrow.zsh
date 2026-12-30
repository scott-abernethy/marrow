# The prompt shell: the user's own interactive zsh. It edits lines and draws the prompt as usual, but
# hands each line to Marrow and never runs it. A runner does that (see run.zsh), and this shell then
# loads what the line changed.
source $MARROW_SHELL/state.zsh
unset MARROW_DIR MARROW_SHELL
typeset -g _mw_gen=0 _mw_ret=0 _mw_f= _mw_begun= _mw_s=0 _mw_pokes=

# Error output is hidden in these so that "set -x" doesn't show them.
_mw_preexec() {
  {
    _mw_ret=1 _mw_f=
    _mw_opts
    unsetopt local_options
    _mw_hand_over "$1" "$3"
    [[ "$_mw_ret" == exit || -z "$_mw_f" ]] || _mw_load "$_mw_f"
    _mw_set; _mw_opts
    _mw_loaded
  } always {
    # Whatever went wrong above, this shell must not run the line.
    TRY_BLOCK_ERROR=0 TRY_BLOCK_INTERRUPT=0
    [[ "$_mw_ret" != exit ]] || exit "$_mw_f"
    _mw_skip
  }
} 2>/dev/null
# Documented in zshmisc: setting ERR_EXIT in a DEBUG trap skips the command that follows. The "return"
# gives the prompt its status. It must stay a string: a TRAPDEBUG function can't return 0. It is parsed
# here, under these options, because under the user's it might not parse, and then the line would run.
_mw_skip() {
  emulate -L zsh -o no_aliases; unsetopt local_traps # or the trap would go when this returns
  builtin trap '(( ${#funcstack[@]} )) || { setopt err_exit; return "$_mw_ret"; }' DEBUG
}
_mw_unskip() { emulate -L zsh; unsetopt local_traps; builtin trap - DEBUG }
_mw_hand_over() {
  emulate -L zsh
  local _mw_int= _mw_text=${1:-$2} # $1 is empty if the user has turned history off
  _mw_unwrap
  (( _mw_gen++ ))
  builtin print -rn -- $_mw_text >| $_mw_dir/line.$_mw_gen
  _mw_diff_for $_mw_text $_mw_dir/late.$_mw_gen # what the user's hooks and key bindings changed since the last line
  # A Ctrl-C from here on is meant for the line, which is about to run somewhere else.
  trap '_mw_int=1; _mw_mark "typed;03"' INT
  _mw_send $_mw_text
  until IFS=' ' builtin read -r _mw_ret _mw_f < $_mw_dir/result; do
    [[ -n $_mw_int ]] || { _mw_ret=exit _mw_f=1; return } # Marrow has gone
    _mw_int=
  done
  if [[ $_mw_ret == exit ]]; then
    # The line left the shell. Its runner has run the user's exit hooks, with everything the line did.
    unset zshexit_functions; (( $+functions[zshexit] )) && unfunction zshexit
  fi
}
_mw_send() { # not part of the above, where our REPLY would hide the user's from _mw_diff
  emulate -L zsh
  local REPLY _mw_cwd _mw_private=0
  [[ $1 == ' '* ]] && _mw_private=1
  _mw_escape $PWD; _mw_cwd=$REPLY; _mw_escape $1
  _mw_mark "line;$_mw_gen;$_mw_private;$_mw_count;$_mw_cwd;$REPLY"
}
_mw_loaded() { emulate -L zsh; [[ -z $_mw_f ]] || { _mw_resnap; _mw_take_x; _mw_x0=("$_mw_x1") } }
_mw_first() { # before the user's own hooks, which may print part of the prompt
  _mw_s=$?
  _mw_unskip
  _mw_mark prompt
  return "$_mw_s"
} 2>/dev/null
_mw_last() {
  _mw_s=$?
  _mw_opts
  _mw_check
  _mw_at
  _mw_wrap
  return "$_mw_s"
} 2>/dev/null
_mw_at() { emulate -L zsh; local REPLY; _mw_escape $PWD; _mw_mark "at;$REPLY" }
_mw_check() {
  emulate -L zsh
  [[ $precmd_functions[-1] == _mw_last ]] || precmd_functions=(${precmd_functions:#_mw_last} _mw_last)
  [[ $preexec_functions[-1] == _mw_preexec ]] || preexec_functions=(${preexec_functions:#_mw_preexec} _mw_preexec)
  [[ -z $_mw_begun ]] || return 0 # a failure would end the caller, if the user has set err_return
  _mw_begun=1
  local _mw_k; for _mw_k in $_mw_fixed; do _mw_own[$_mw_k]=$_mw_o1[$_mw_k]; done
  _mw_diff $_mw_dir/first
  _mw_mark ready
  local _mw_x; builtin read -r _mw_x < $_mw_dir/result # the terminal has to stay as it is until Marrow has read its settings
}
# zsh runs the zle-line-init widget when the prompt is ready for keys, and zle-line-finish when Return is
# pressed, just before it draws the new line. Ours go around the user's, and are only in place while
# they edit, so they aren't taken for part of the session. (zsh's own way to share these widgets,
# add-zle-hook-widget, fails under options such as sh_glob.) If a plugin replaces one meanwhile with
# one that calls it, there are two layers from then on, which is why they are numbered.
typeset -gA _mw_layer=(init 0 finish 0)
_mw_wrap() {
  emulate -L zsh
  local _mw_w _mw_n
  for _mw_w in init finish; do
    [[ $widgets[zle-line-$_mw_w] == user:_mw_on_$_mw_w ]] && continue
    _mw_n=$(( _mw_layer[$_mw_w] + 1 )); _mw_layer[$_mw_w]=$_mw_n
    (( $+widgets[zle-line-$_mw_w] )) && zle -A zle-line-$_mw_w _mw_${_mw_w}_$_mw_n
    zle -N zle-line-$_mw_w _mw_on_$_mw_w
  done
}
_mw_unwrap() {
  emulate -L zsh
  local _mw_w _mw_n
  for _mw_w in init finish; do
    [[ $widgets[zle-line-$_mw_w] == user:_mw_on_$_mw_w ]] || continue
    _mw_n=_mw_${_mw_w}_$_mw_layer[$_mw_w]
    if (( $+widgets[$_mw_n] )); then zle -A $_mw_n zle-line-$_mw_w; zle -D $_mw_n; else zle -D zle-line-$_mw_w; fi
    _mw_layer[$_mw_w]=$(( _mw_layer[$_mw_w] - 1 ))
  done
}
_mw_on_init() { _mw_around init edit "$@" }
_mw_on_finish() { _mw_around finish accept "$@" }
_mw_around() {
  local _mw_w="$1" _mw_l="${_mw_inner:-${_mw_layer[$1]}}"
  [[ -n "${_mw_inner:-}" ]] || _mw_mark "$2"
  shift 2
  local _mw_inner="$(( _mw_l - 1 ))"
  (( ! ${+widgets[_mw_${_mw_w}_$_mw_l]} )) || zle "_mw_${_mw_w}_$_mw_l" -- "$@"
}

# A command that was let go has ended, and changed the session. Its changes are loaded while the user edits,
# from a file that Marrow also gives to lines that were queued. The next line's runner hears of them like any others made at the prompt.
_mw_poke() {
  {
    local _mw_x _mw_at _mw_was=$PWD
    IFS=' ' builtin read -r -u "$1" _mw_x _mw_at || return 0
    _mw_opts
    unsetopt local_options
    _mw_load "$_mw_x"
    # Someone who has moved on since shouldn't be moved again.
    [[ "$_mw_was" == "$_mw_at" ]] || builtin cd -q -- "$_mw_was"
    _mw_set; _mw_opts
    _mw_redraw "$_mw_was"
  } 2>/dev/null
}
_mw_redraw() {
  local _mw_k
  if [[ "$PWD" != "$1" ]]; then
    for _mw_k in chpwd "${chpwd_functions[@]}"; do (( ! ${+functions[$_mw_k]} )) || "$_mw_k"; done
  fi
  for _mw_k in precmd "${precmd_functions[@]}"; do [[ "$_mw_k" == _mw_* ]] || (( ! ${+functions[$_mw_k]} )) || "$_mw_k"; done
  _mw_at
  zle reset-prompt
}

# Runs at the first prompt, after the user's own files, so that these hooks are outermost.
_mw_init() {
  precmd_functions=(_mw_first ${precmd_functions:#_mw_init} _mw_last)
  unsetopt local_options prompt_sp # every prompt and every result starts on a clean line
  exec {_mw_pokes}<>$_mw_dir/poke && zle -F $_mw_pokes _mw_poke
  _mw_first; _mw_last # not called this time round, because zsh is using the old list
}
precmd_functions+=(_mw_init)

# `out` prints the result of the last command; `out 3` the third last; `out ID` a particular one.
out() { command $MARROW_BIN out "$@" }
