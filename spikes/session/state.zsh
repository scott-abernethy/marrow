# Reads and writes shell state as ordinary zsh code. Shared by the prompt shell and the runners.
#
# _mw_snap remembers how things are now. _mw_diff writes the changes since then, as code that
# makes them again. With nothing remembered, that is the whole state. Everything here starts
# with _mw_, and is left out.
zmodload zsh/parameter zsh/system zsh/zutil
typeset -gA _mw_f0 _mw_a0 _mw_g0 _mw_s0 _mw_h0 _mw_v0 _mw_o0 _mw_m0
typeset -g _mw_d0 _mw_u0 _mw_e0 _mw_fs _mw_as
# Shell variables with special meaning that people do set. The rest belong to one shell.
typeset -ga _mw_special=(PATH FPATH CDPATH MANPATH MODULE_PATH FIGNORE IFS PS1 PS2 PS3 PS4 RPS1 RPS2 PSVAR SPROMPT WORDCHARS
  KEYTIMEOUT HOME TERM TERMINFO LANG LC_ALL LC_COLLATE LC_CTYPE LC_MESSAGES LC_NUMERIC LC_TIME HISTSIZE SAVEHIST HISTCHARS
  NULLCMD READNULLCMD TIMEFMT TMPPREFIX REPORTTIME MAILCHECK LISTMAX DIRSTACKSIZE ZLE_REMOVE_SUFFIX_CHARS)

_mw_vars() { # name -> type and value, for every variable that is part of the session
  emulate -L zsh -o extended_glob
  local _mw_n _mw_t; _mw_v1=()
  for _mw_n in ${(k)parameters}; do
    _mw_t=$parameters[$_mw_n]
    case $_mw_n in (_mw_*|_|MARROW_*|SHLVL|PWD|OLDPWD|TTY|HISTCMD|RPROMPT|PROMPT|compstate|widgets|[^A-Za-z_]*) continue;; esac
    case $_mw_t in
      (*local*) continue;;
      (*special*) (( $_mw_special[(Ie)$_mw_n] )) || continue;|
      (*association*) _mw_v1[$_mw_n]="$_mw_t ${(@qkvP)_mw_n}";;
      (*) _mw_v1[$_mw_n]="$_mw_t ${(@qP)_mw_n}";;
    esac
  done
}
_mw_editor() { # and limits, which are also only known as text
  emulate -L zsh; local _mw_x; zle -lL; bindkey -L; zstyle -L
  limit > $MARROW_DIR/lim.$$; for _mw_x in ${(f)"$(<$MARROW_DIR/lim.$$)"}; do print -r -- "limit ${_mw_x%B}"; done
}
_mw_snap() {
  _mw_o0=("${(@kv)options}"); emulate -L zsh
  typeset -gA _mw_v1; _mw_vars; _mw_v0=("${(@kv)_mw_v1}")
  _mw_f0=("${(@kv)functions}"); _mw_a0=("${(@kv)aliases}"); _mw_g0=("${(@kv)galiases}"); _mw_s0=("${(@kv)saliases}")
  _mw_fs="${(@kv)functions}" _mw_as="${(@kv)aliases}|${(@kv)galiases}|${(@kv)saliases}"
  _mw_h0=("${(@kv)nameddirs}"); _mw_m0=("${(@kv)modules}"); _mw_u0=$(umask); _mw_d0="$PWD ${(q)dirstack}"
  _mw_editor > $MARROW_DIR/ed.$$; _mw_e0=$(<$MARROW_DIR/ed.$$)
}
_mw_diff() { # writes to $1, and leaves the number of lines in _mw_count
  typeset -gA _mw_o1; _mw_o1=("${(@kv)options}"); emulate -L zsh -o extended_glob
  local _mw_k _mw_p _mw_u=$(umask) _mw_e; local -a _mw_out _mw_c _mw_on _mw_off; typeset -gA _mw_v1 _mw_f1
  for _mw_k in ${(k)modules}; do [[ $modules[$_mw_k] == loaded && -z $_mw_m0[$_mw_k] ]] && _mw_out+="zmodload -- $_mw_k 2>/dev/null"; done
  # Comparing everything at once is much quicker than one at a time, and usually nothing changed.
  if [[ "${(@kv)functions}" != "$_mw_fs" ]]; then
  _mw_f1=("${(@kv)functions}")
  for _mw_k in ${(k)_mw_f0}; do (( $+_mw_f1[$_mw_k] )) || _mw_out+="unfunction -- ${(q)_mw_k} 2>/dev/null"; done
  for _mw_k in ${(k)_mw_f1}; do [[ $_mw_k != (_mw_*|TRAPDEBUG) && "$_mw_f1[$_mw_k]" != "$_mw_f0[$_mw_k]" ]] && _mw_c+=$_mw_k; done
  fi
  local -A _mw_x _mw_y
  [[ "${(@kv)aliases}|${(@kv)galiases}|${(@kv)saliases}" == "$_mw_as" ]] ||
  for _mw_p in a:aliases: g:galiases:-g s:saliases:-s; do
    _mw_x=("${(@Pkv)${:-_mw_${_mw_p[1]}0}}"); _mw_y=("${(@Pkv)${${_mw_p#*:}%:*}}")
    for _mw_k in ${(k)_mw_x}; do (( $+_mw_y[$_mw_k] )) || _mw_out+="unalias ${${(M)_mw_p%-s}} -- ${(q)_mw_k} 2>/dev/null"; done
    for _mw_k in ${(k)_mw_y}; do
      [[ $+_mw_x[$_mw_k] == 1 && "$_mw_x[$_mw_k]" == "$_mw_y[$_mw_k]" ]] || _mw_out+="alias ${_mw_p##*:} -- ${(q)_mw_k}=${(q)_mw_y[$_mw_k]}"
    done
  done
  for _mw_k in ${(k)nameddirs}; do [[ "$nameddirs[$_mw_k]" == "$_mw_h0[$_mw_k]" ]] || _mw_out+="hash -d -- ${(q)_mw_k}=${(q)nameddirs[$_mw_k]}"; done
  for _mw_k in ${(k)_mw_h0}; do (( $+nameddirs[$_mw_k] )) || _mw_out+="unhash -d -- ${(q)_mw_k} 2>/dev/null"; done
  local -a _mw_vc; _mw_vars
  for _mw_k in ${(k)_mw_v0}; do (( $+_mw_v1[$_mw_k] )) || _mw_out+="unset -- ${(q)_mw_k}"; done
  for _mw_k in ${(k)_mw_v1}; do [[ "$_mw_v1[$_mw_k]" == "$_mw_v0[$_mw_k]" ]] || _mw_vc+=$_mw_k; done
  [[ $_mw_u == $_mw_u0 ]] || _mw_out+="umask $_mw_u"
  [[ "$PWD ${(q)dirstack}" == $_mw_d0 ]] || _mw_out+=("builtin cd -q -- ${(q)OLDPWD} 2>/dev/null" "builtin cd -q -- ${(q)PWD}" "dirstack=(${(j: :)${(@q)dirstack}})")
  _mw_editor > $MARROW_DIR/ed.$$; _mw_e=$(<$MARROW_DIR/ed.$$)
  if [[ $_mw_e != $_mw_e0 ]]; then
    local -a _mw_old=("${(@f)_mw_e0}"); local -A _mw_seen; for _mw_k in "$_mw_old[@]"; do _mw_seen[x$_mw_k]=1; done
    for _mw_k in "${(@f)_mw_e}"; do (( $+_mw_seen[x$_mw_k] )) || _mw_out+=$_mw_k; done
  fi
  for _mw_k in ${(k)_mw_o1}; do
    [[ $_mw_o1[$_mw_k] == $_mw_o0[$_mw_k] || $_mw_k == (interactive|zle|monitor|shinstdin|stdin|singlecommand|onecmd|privileged|restricted|login|exec|errexit) ]] && continue
    [[ $_mw_o1[$_mw_k] == on ]] && _mw_on+=$_mw_k || _mw_off+=$_mw_k
  done
  (( $#_mw_on )) && _mw_out+="_mw_on+=($_mw_on)"
  (( $#_mw_off )) && _mw_out+="_mw_off+=($_mw_off)"
  {
    (( $#_mw_c )) && functions -- $_mw_c
    for _mw_k in ${(M)_mw_vc:#*}; do # typeset -p leaves out the value of a hidden variable
      [[ $parameters[$_mw_k] == *hideval* ]] || continue
      _mw_vc=(${_mw_vc:#$_mw_k}); typeset -p -- $_mw_k
      [[ $parameters[$_mw_k] == *(association|array)* ]] && print -r -- "$_mw_k=(${(@qkvP)_mw_k})" || print -r -- "$_mw_k=${(qP)_mw_k}"
    done
    (( $#_mw_vc )) && typeset -p -- $_mw_vc
    (( $#_mw_out )) && print -rl -- "$_mw_out[@]"
  } > $1
  _mw_count=$(( $#_mw_c + $#_mw_vc + $#_mw_out ))
}
_mw_source() { emulate -L zsh -o no_aliases; builtin source $1 }
_mw_load() { # options go last and outside, because they change how the rest is read
  typeset -ga _mw_on _mw_off; _mw_on=() _mw_off=()
  _mw_source $1
  (( $#_mw_on )) && setopt $_mw_on; (( $#_mw_off )) && unsetopt $_mw_off
  return 0
}
_mw_event() { print -r -- "${(j: :)@}" >> $MARROW_DIR/events }
_mw_status() { return $1 }
