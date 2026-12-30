# Reads and writes shell state as ordinary zsh code. Shared by the prompt shell (marrow.zsh) and the
# runners (run.zsh). See docs/session.md for how it fits together.
#
# _mw_snap remembers how things are now. _mw_diff writes the changes since then, as code that
# makes them again. With nothing remembered, that is the whole state. Call _mw_opts before either.
# Everything here starts with _mw_, and is left out.
zmodload zsh/zle zsh/parameter zsh/system zsh/zutil zsh/zselect
typeset -g +x _mw_dir=$MARROW_DIR _mw_me=${MARROW_RUN:+run}
: ${_mw_me:=prompt}
typeset -g +x _mw_key="$(<$_mw_dir/key.${MARROW_RUN:-0})"
command rm -f $_mw_dir/key.${MARROW_RUN:-0}
typeset -gA _mw_f0 _mw_a0 _mw_g0 _mw_s0 _mw_h0 _mw_v0 _mw_o0 _mw_o1 _mw_o2 _mw_own _mw_m0
typeset -g _mw_d0 _mw_u0 _mw_e0 _mw_fs _mw_as _mw_val _mw_tf _mw_ta; typeset -ga _mw_n1 _mw_tv
# Shell variables with special meaning that people do set. The rest belong to one shell.
typeset -ga _mw_special=(PATH FPATH CDPATH MANPATH MODULE_PATH FIGNORE IFS PS1 PS2 PS3 PS4 RPS1 RPS2 PSVAR SPROMPT WORDCHARS
  KEYTIMEOUT HOME TERM TERMINFO LANG LC_ALL LC_COLLATE LC_CTYPE LC_MESSAGES LC_NUMERIC LC_TIME HISTSIZE SAVEHIST HISTCHARS
  NULLCMD READNULLCMD TIMEFMT TMPPREFIX REPORTTIME MAILCHECK LISTMAX DIRSTACKSIZE ZLE_REMOVE_SUFFIX_CHARS)

_mw_names() { # the variables that are part of the session, in _mw_n1
  emulate -L zsh -o extended_glob
  local -a _mw_all=(${(k)parameters})
  _mw_n1=(${(k)parameters[(R)^*(local|special|undefined)*]} ${_mw_special:*_mw_all})
  _mw_n1=(${_mw_n1:#(_mw_*|_|MARROW_*|SHLVL|PWD|OLDPWD|TTY|HISTCMD|RPROMPT|PROMPT|compstate|widgets|[^A-Za-z_]*)})
}
_mw_value() { # type and value of $1, in _mw_val
  case $parameters[$1] in
    (*association*) _mw_val="$parameters[$1] ${(@qkvP)1}";;
    (*) _mw_val="$parameters[$1] ${(@qP)1}";;
  esac
}
_mw_editor() { # and limits, which are also only known as text
  emulate -L zsh; local _mw_x; zle -lL; bindkey -L; zstyle -L
  limit > $_mw_dir/lim.$_mw_me; for _mw_x in ${(f)"$(<$_mw_dir/lim.$_mw_me)"}; do builtin print -r -- "limit ${_mw_x%B}"; done
}
# What things were, in parts, so that only the parts that changed need copying again.
_mw_snap_f() { emulate -L zsh; _mw_f0=("${(@kv)functions}"); _mw_fs="${(@kv)functions}" }
_mw_snap_a() {
  emulate -L zsh; _mw_a0=("${(@kv)aliases}"); _mw_g0=("${(@kv)galiases}"); _mw_s0=("${(@kv)saliases}")
  _mw_as="${(@kv)aliases}|${(@kv)galiases}|${(@kv)saliases}"
}
_mw_snap_v() { emulate -L zsh -o extended_glob; local _mw_k; for _mw_k in "$@"; do
  if (( $+parameters[$_mw_k] )); then _mw_value $_mw_k; _mw_v0[$_mw_k]=$_mw_val; else unset "_mw_v0[$_mw_k]"; fi; done }
_mw_snap_rest() {
  emulate -L zsh; _mw_o0=("${(@kv)_mw_o1}")
  _mw_h0=("${(@kv)nameddirs}"); _mw_m0=("${(@kv)modules}"); _mw_d0="$PWD ${(q)dirstack}"
  umask > $_mw_dir/um.$_mw_me; _mw_u0=$(<$_mw_dir/um.$_mw_me) # a file, because $(umask) would fork
  _mw_editor > $_mw_dir/ed.$_mw_me; _mw_e0=$(<$_mw_dir/ed.$_mw_me)
}
_mw_snap() { _mw_snap_rest; _mw_snap_f; _mw_snap_a; _mw_names; _mw_v0=(); _mw_snap_v $_mw_n1; _mw_tv=() _mw_tf= _mw_ta= }
_mw_resnap() { # after loading changes, which say what they touched
  _mw_snap_rest; [[ -n $_mw_tf ]] && _mw_snap_f; [[ -n $_mw_ta ]] && _mw_snap_a
  _mw_snap_v $_mw_tv; _mw_tv=() _mw_tf= _mw_ta=
}
_mw_diff() { # writes to $1, and leaves the number of lines in _mw_count
  emulate -L zsh -o extended_glob
  local _mw_k _mw_p _mw_u _mw_e _mw_f= _mw_a=; local -a _mw_out _mw_c _mw_gone _mw_mine; typeset -gA _mw_f1
  umask > $_mw_dir/um.$_mw_me; _mw_u=$(<$_mw_dir/um.$_mw_me); umask 077
  for _mw_k in ${(k)modules}; do [[ $modules[$_mw_k] == loaded && -z $_mw_m0[$_mw_k] ]] && _mw_out+="zmodload -- $_mw_k 2>/dev/null"; done
  # Comparing everything at once is much quicker than one at a time, and usually nothing changed.
  if [[ "${(@kv)functions}" != "$_mw_fs" ]]; then
  _mw_f=1 _mw_f1=("${(@kv)functions}")
  for _mw_k in ${(k)_mw_f0}; do (( $+_mw_f1[$_mw_k] )) || _mw_out+="unfunction -- ${(q)_mw_k} 2>/dev/null"; done
  for _mw_k in ${(k)_mw_f1}; do [[ $_mw_k != (_mw_*|TRAPDEBUG) && "$_mw_f1[$_mw_k]" != "$_mw_f0[$_mw_k]" ]] && _mw_c+=$_mw_k; done
  fi
  local -A _mw_x _mw_y
  [[ "${(@kv)aliases}|${(@kv)galiases}|${(@kv)saliases}" == "$_mw_as" ]] || {
  _mw_a=1
  for _mw_p in a:aliases: g:galiases:-g s:saliases:-s; do
    _mw_x=("${(@Pkv)${:-_mw_${_mw_p[1]}0}}"); _mw_y=("${(@Pkv)${${_mw_p#*:}%:*}}")
    for _mw_k in ${(k)_mw_x}; do (( $+_mw_y[$_mw_k] )) || _mw_out+="unalias ${${(M)_mw_p%-s}} -- ${(q)_mw_k} 2>/dev/null"; done
    for _mw_k in ${(k)_mw_y}; do
      [[ $+_mw_x[$_mw_k] == 1 && "$_mw_x[$_mw_k]" == "$_mw_y[$_mw_k]" ]] || _mw_out+="alias ${_mw_p##*:} -- ${(q)_mw_k}=${(q)_mw_y[$_mw_k]}"
    done
  done }
  for _mw_k in ${(k)nameddirs}; do [[ "$nameddirs[$_mw_k]" == "$_mw_h0[$_mw_k]" ]] || _mw_out+="hash -d -- ${(q)_mw_k}=${(q)nameddirs[$_mw_k]}"; done
  for _mw_k in ${(k)_mw_h0}; do (( $+nameddirs[$_mw_k] )) || _mw_out+="unhash -d -- ${(q)_mw_k} 2>/dev/null"; done
  local -a _mw_vc _mw_was=(${(k)_mw_v0}); _mw_names
  _mw_gone=(${_mw_was:|_mw_n1}); for _mw_k in $_mw_gone; do _mw_out+="unset -- ${(q)_mw_k}"; done
  for _mw_k in $_mw_n1; do _mw_value $_mw_k; [[ "$_mw_val" == "$_mw_v0[$_mw_k]" ]] || _mw_vc+=$_mw_k; done
  [[ $_mw_u == $_mw_u0 ]] || _mw_out+="umask $_mw_u"
  [[ "$PWD ${(q)dirstack}" == $_mw_d0 ]] || _mw_out+=("builtin cd -q -- ${(q)OLDPWD} 2>/dev/null" "builtin cd -q -- ${(q)PWD}" "dirstack=(${(j: :)${(@q)dirstack}})")
  _mw_editor > $_mw_dir/ed.$_mw_me; _mw_e=$(<$_mw_dir/ed.$_mw_me)
  if [[ $_mw_e != $_mw_e0 ]]; then
    local -a _mw_old=("${(@f)_mw_e0}"); local -A _mw_seen; for _mw_k in "$_mw_old[@]"; do _mw_seen[x$_mw_k]=1; done
    for _mw_k in "${(@f)_mw_e}"; do (( $+_mw_seen[x$_mw_k] )) || _mw_out+=$_mw_k; done
  fi
  for _mw_k in ${(k)_mw_o1}; do
    [[ $_mw_o1[$_mw_k] == $_mw_o0[$_mw_k] || $_mw_k == (interactive|zle|monitor|shinstdin|stdin|singlecommand|onecmd|privileged|restricted|login|exec|errexit|rcs|globalrcs|promptsp) ]] && continue
    _mw_out+="_mw_o2[$_mw_k]=$_mw_o1[$_mw_k]"
  done
  _mw_count=$(( $#_mw_c + $#_mw_vc + $#_mw_out ))
  _mw_mine=($_mw_vc $_mw_gone)
  (( $#_mw_mine )) && _mw_out+="_mw_tv+=($_mw_mine)"
  [[ -n $_mw_f ]] && _mw_out+="_mw_tf=1"; [[ -n $_mw_a ]] && _mw_out+="_mw_ta=1"
  {
    (( $#_mw_c )) && functions -- $_mw_c
    for _mw_k in ${(M)_mw_vc:#*}; do # typeset -p leaves out the value of a hidden variable, and that it is hidden
      [[ $parameters[$_mw_k] == *hideval* ]] || continue
      _mw_vc=(${_mw_vc:#$_mw_k}); typeset -p -- $_mw_k; builtin print -r -- "typeset -gH -- $_mw_k"
      [[ $parameters[$_mw_k] == *(association|array)* ]] && builtin print -r -- "$_mw_k=(${(@qkvP)_mw_k})" || builtin print -r -- "$_mw_k=${(qP)_mw_k}"
    done
    (( $#_mw_vc )) && typeset -p -- $_mw_vc
    (( $#_mw_out )) && builtin print -rl -- "$_mw_out[@]"
  } > $1
  umask $_mw_u
  _mw_tv=($_mw_mine) _mw_tf=$_mw_f _mw_ta=$_mw_a # so that _mw_resnap also works after this
}
_mw_load() { # except for options, which it adds to _mw_o2
  emulate -L zsh -o no_aliases
  builtin source $1
}
# The user's options are read and set by these two, which are the only parts that run under them.
# Everything else starts with "emulate", because options such as ksh_arrays change what code means.
_mw_opts() { _mw_o1=("${(@kv)options[@]}"); _mw_o1+=("${(@kv)_mw_own[@]}") }
# zsh puts a few options back when a function returns, so no function can set them. Those are kept in
# _mw_own: a runner sets them outside any function, and the prompt shell only needs to remember them.
typeset -ga _mw_fixed=(localoptions localloops xtrace printexitvalue warnnestedvar)
_mw_set() {
  unsetopt local_options # or the rest would change back too. Callers that are functions need this as well.
  local _mw_k
  for _mw_k in "${(@k)_mw_o2[@]}"; do
    case "$_mw_k" in
      localoptions|localloops|xtrace|printexitvalue|warnnestedvar) _mw_own[$_mw_k]="${_mw_o2[$_mw_k]}" ;;
      *) options[$_mw_k]="${_mw_o2[$_mw_k]}" ;;
    esac
  done
  _mw_o2=()
}
_mw_status() { return $1 }

# Marrow learns what happens from marks printed into the terminal: see core/marks.blood.
_mw_mark() { emulate -L zsh; builtin print -rn -- $'\e]7133;'"$_mw_key;$1"$'\a' > /dev/tty }
# Percent-encodes what would break a mark: control characters, ";" and "%". Sets REPLY.
_mw_escape() {
  emulate -L zsh -o extendedglob
  local LC_ALL=C
  REPLY=${1//(#m)[[:cntrl:];%]/%${(l:2::0:)$(( [##16] #MATCH ))}}
}
# Made now, while the umask is Marrow's: the user's may not let these be read back.
for _mw_k in um ed lim line; do : >| $_mw_dir/$_mw_k.$_mw_me; done; unset _mw_k
