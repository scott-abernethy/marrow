# Reads and writes shell state as ordinary zsh code. Shared by the prompt shell (marrow.zsh) and the
# runners (run.zsh). See docs/session.md for how it fits together.
#
# _mw_snap remembers how things are now. _mw_diff writes the changes since then, as code that
# makes them again, and remembers the new state. With nothing remembered, that is the whole state. Call _mw_opts before either.
# Everything here starts with _mw_, and is left out.
zmodload zsh/zle zsh/parameter zsh/system zsh/zutil zsh/zselect
typeset -g +x _mw_dir=$MARROW_DIR _mw_me=${MARROW_RUN:+run}
: ${_mw_me:=prompt}
typeset -g +x _mw_key="$(<$_mw_dir/key.${MARROW_RUN:-0})"
command rm -f $_mw_dir/key.${MARROW_RUN:-0}
typeset -gA _mw_f0 _mw_a0 _mw_g0 _mw_s0 _mw_h0 _mw_o0 _mw_o1 _mw_o2 _mw_own _mw_m0
typeset -g _mw_d0 _mw_u0 _mw_e0 _mw_e1 _mw_vt1 _mw_x1 _mw_as _mw_tf _mw_ta _mw_te
typeset -ga _mw_types _mw_tv _mw_x0 _mw_t0 _mw_t1 _mw_vt0 _mw_l0 _mw_fs; typeset -gaU _mw_n0 _mw_n1
# Shell variables with special meaning that people do set. The rest belong to one shell.
typeset -ga _mw_special=(PATH FPATH CDPATH MANPATH MODULE_PATH FIGNORE IFS PS1 PS2 PS3 PS4 RPS1 RPS2 PSVAR SPROMPT WORDCHARS
  KEYTIMEOUT HOME TERM TERMINFO LANG LC_ALL LC_COLLATE LC_CTYPE LC_MESSAGES LC_NUMERIC LC_TIME HISTSIZE SAVEHIST HISTCHARS
  NULLCMD READNULLCMD TIMEFMT TMPPREFIX REPORTTIME MAILCHECK LISTMAX DIRSTACKSIZE ZLE_REMOVE_SUFFIX_CHARS)

_mw_names() { # the variables that are part of the session, in _mw_n1
  emulate -L zsh -o extended_glob
  # The answer depends only on which variables there are and their types, and usually those are as before.
  local -a _mw_all=("${(j: :)${(@kv)parameters[(I)^_mw_*]}}")
  (( ${#_mw_all:|_mw_types} )) || return 0
  _mw_types=("$_mw_all[1]") _mw_all=(${(k)parameters})
  _mw_n1=(${(k)parameters[(R)^*(local|special|undefined)*]} ${_mw_special:*_mw_all})
  _mw_n1=(${(o)_mw_n1:#(_mw_*|_|MARROW_*|SHLVL|PWD|OLDPWD|TTY|HISTCMD|RPROMPT|PROMPT|compstate|widgets|[^A-Za-z_]*)})
}
_mw_take_v() { # each variable as the code that makes it, in _mw_v1
  emulate -L zsh
  _mw_names; typeset -p -- $_mw_n1 > $_mw_dir/va.$_mw_me; _mw_vt1=$(<$_mw_dir/va.$_mw_me)
  # That leaves out the values of hidden variables.
  local _mw_k; local -a _mw_hidden=(${(ok)parameters[(R)*hideval*]})
  local _mw_h; for _mw_k in ${_mw_hidden:*_mw_n1}; do _mw_h+=$'\n'"$_mw_k ${(@qkvP)_mw_k}"; done
  [[ -z $_mw_h ]] || _mw_vt1+=$_mw_h
}
_mw_editor() { # and limits, which are also only known as text
  emulate -L zsh; local _mw_x; zle -lL; bindkey -L; zstyle -L # never ${(kv)widgets}, which can crash zsh 5.9
  limit > $_mw_dir/lim.$_mw_me; for _mw_x in ${(f)"$(<$_mw_dir/lim.$_mw_me)"}; do builtin print -r -- "limit ${_mw_x%B}"; done
}
_mw_take_e() { emulate -L zsh; _mw_editor > $_mw_dir/ed.$_mw_me; _mw_e1=$(<$_mw_dir/ed.$_mw_me) }
# EXIT, ZERR and DEBUG traps aren't carried, because they would also run in Marrow's own functions.
_mw_take_t() { # one line each in _mw_t1. The ones made as functions are carried as functions.
  emulate -L zsh -o extended_glob
  builtin trap > $_mw_dir/ed.$_mw_me; _mw_t1=(${(M)${(f)"$(<$_mw_dir/ed.$_mw_me)"}:#trap -- *})
  _mw_t1=(${_mw_t1:#* (EXIT|ZERR|ERR|DEBUG)})
}
# What things were, in parts, so that only the parts that changed need copying again.
_mw_snap_f() { emulate -L zsh; _mw_f0=("${(@kv)functions}"); _mw_fs=("${(j: :)${(@kv)functions}}") }
_mw_snap_a() {
  emulate -L zsh; _mw_a0=("${(@kv)aliases}"); _mw_g0=("${(@kv)galiases}"); _mw_s0=("${(@kv)saliases}")
  _mw_as="${(@kv)aliases}|${(@kv)galiases}|${(@kv)saliases}"
}
_mw_snap_v() { emulate -L zsh; _mw_take_v; _mw_vt0=("$_mw_vt1") _mw_n0=($_mw_n1); _mw_l0=("${(@f)_mw_vt1}") }
_mw_snap_some() { # only the variables in _mw_tv. Fails if it has to be all of them.
  emulate -L zsh
  local -a _mw_new _mw_new_v=(${(u)_mw_tv}); local _mw_k _mw_i=0 _mw_p
  for _mw_k in $_mw_new_v; do
    [[ $+parameters[$_mw_k] == 1 && $parameters[$_mw_k] != *hideval* && $_mw_n0[(Ie)$_mw_k] != 0 ]] || return 1
  done
  typeset -p -- $_mw_new_v > $_mw_dir/va.$_mw_me; _mw_new=("${(@f)$(<$_mw_dir/va.$_mw_me)}")
  for _mw_k in $_mw_new_v; do _mw_p=$_mw_n0[(ie)$_mw_k]; _mw_l0[_mw_p]=$_mw_new[++_mw_i]; done
  _mw_vt0=("${(pj:\n:)_mw_l0}")
}
_mw_snap_e() { emulate -L zsh; _mw_take_e; _mw_e0=$_mw_e1 }
_mw_snap_rest() {
  emulate -L zsh; _mw_o0=("${(@kv)_mw_o1}")
  _mw_h0=("${(@kv)nameddirs}"); _mw_m0=("${(@kv)modules}"); _mw_d0="$PWD ${(q)dirstack}"
  umask > $_mw_dir/um.$_mw_me; _mw_u0=$(<$_mw_dir/um.$_mw_me) # a file, because $(umask) would fork
  _mw_take_t; _mw_t0=($_mw_t1)
}
_mw_snap() { _mw_snap_rest; _mw_snap_f; _mw_snap_a; _mw_snap_v; _mw_snap_e; _mw_tv=() _mw_tf= _mw_ta= _mw_te= }
_mw_resnap() { # after loading changes, which say what they touched
  _mw_snap_rest; [[ -z $_mw_tf ]] || _mw_snap_f; [[ -z $_mw_ta ]] || _mw_snap_a
  (( ! $#_mw_tv )) || _mw_snap_some || _mw_snap_v; [[ -z $_mw_te ]] || _mw_snap_e
  _mw_tv=() _mw_tf= _mw_ta= _mw_te=
}
_mw_diff() { # writes to $1, and leaves the number of lines in _mw_count
  emulate -L zsh -o extended_glob
  local _mw_k _mw_p _mw_u _mw_ed= _mw_f= _mw_a=; local -a _mw_out _mw_c _mw_gone; typeset -gA _mw_f1
  umask > $_mw_dir/um.$_mw_me; _mw_u=$(<$_mw_dir/um.$_mw_me); umask 077
  for _mw_k in ${(k)modules}; do [[ $modules[$_mw_k] == loaded && -z $_mw_m0[$_mw_k] ]] && _mw_out+="zmodload -- $_mw_k 2>/dev/null"; done
  # Comparing everything at once is much quicker than one at a time, and usually nothing changed.
  # Subtracting arrays compares exactly, and is quicker for long text than [[ a == b ]], which matches a pattern.
  local -a _mw_same=("${(j: :)${(@kv)functions}}")
  if (( ${#_mw_same:|_mw_fs} )); then
  _mw_f=1 _mw_f1=("${(@kv)functions}")
  for _mw_k in ${(k)_mw_f0}; do (( $+_mw_f1[$_mw_k] )) || _mw_out+="unfunction -- ${(q)_mw_k} 2>/dev/null"; done
  for _mw_k in ${(k)_mw_f1}; do [[ $_mw_k != (_mw_*|TRAP(DEBUG|EXIT|ZERR|ERR)) && "$_mw_f1[$_mw_k]" != "$_mw_f0[$_mw_k]" ]] && _mw_c+=$_mw_k; done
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
  local -a _mw_vc; _mw_take_v
  _mw_gone=(${_mw_n0:|_mw_n1}); for _mw_k in $_mw_gone; do _mw_out+="unset -- ${(q)_mw_k}"; done
  _mw_same=("$_mw_vt1")
  if (( ${#_mw_same:|_mw_vt0} )); then
    # One line each, in the order of the names, and then the hidden ones, which start with the name.
    local -a _mw_new=("${(@f)_mw_vt1}"); local _mw_i
    for _mw_k in "${(@)_mw_new:|_mw_l0}"; do
      _mw_i=$_mw_new[(ie)$_mw_k]; (( _mw_i > $#_mw_n1 )) && _mw_vc+=${_mw_k%% *} || _mw_vc+=$_mw_n1[_mw_i]
    done
    typeset -gaU _mw_vu=($_mw_vc); _mw_vc=($_mw_vu)
    _mw_vt0=("$_mw_vt1") _mw_l0=("$_mw_new[@]")
  fi
  [[ $_mw_u == $_mw_u0 ]] || _mw_out+="umask $_mw_u"
  [[ "$PWD ${(q)dirstack}" == $_mw_d0 ]] || _mw_out+=("builtin cd -q -- ${(q)OLDPWD} 2>/dev/null" "builtin cd -q -- ${(q)PWD}" "dirstack=(${(j: :)${(@q)dirstack}})")
  _mw_take_e
  if [[ $_mw_e1 != $_mw_e0 ]]; then
    _mw_ed=1
    local -a _mw_old=("${(@f)_mw_e0}"); local -A _mw_seen; for _mw_k in "$_mw_old[@]"; do _mw_seen[x$_mw_k]=1; done
    for _mw_k in "${(@f)_mw_e1}"; do (( $+_mw_seen[x$_mw_k] )) || _mw_out+=$_mw_k; done
    _mw_e0=$_mw_e1
  fi
  _mw_take_t
  if [[ "$_mw_t1" != "$_mw_t0" ]]; then
    for _mw_k in ${_mw_t0:|_mw_t1}; do (( $+functions[TRAP${_mw_k##* }] )) || _mw_out+="builtin trap - ${_mw_k##* }"; done
    for _mw_k in ${_mw_t1:|_mw_t0}; do _mw_out+="builtin $_mw_k"; done
    _mw_t0=($_mw_t1)
  fi
  for _mw_k in ${(k)_mw_o1}; do
    [[ $_mw_o1[$_mw_k] == $_mw_o0[$_mw_k] || $_mw_k == (interactive|zle|monitor|shinstdin|stdin|singlecommand|onecmd|privileged|restricted|login|exec|errexit|rcs|globalrcs|promptsp) ]] && continue
    _mw_out+="_mw_o2[$_mw_k]=$_mw_o1[$_mw_k]"
  done
  _mw_count=$(( $#_mw_c + $#_mw_vc + $#_mw_out ))
  (( $#_mw_vc + $#_mw_gone )) && _mw_out+="_mw_tv+=($_mw_vc $_mw_gone)"; [[ -n $_mw_ed ]] && _mw_out+="_mw_te=1"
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
  # Remember it all, so that nothing needs collecting twice.
  _mw_n0=($_mw_n1) _mw_u0=$_mw_u _mw_d0="$PWD ${(q)dirstack}"
  _mw_h0=("${(@kv)nameddirs}"); _mw_m0=("${(@kv)modules}"); _mw_o0=("${(@kv)_mw_o1}")
  [[ -z $_mw_f ]] || { _mw_f0=("${(@kv)_mw_f1}"); _mw_fs=("${(j: :)${(@kv)functions}}") }
  [[ -z $_mw_a ]] || _mw_snap_a
}
# Does the line only start programs? They can't change this shell, so there is nothing to compare after.
# It says no to anything it isn't sure of: that only costs a few milliseconds.
_mw_only_programs() {
  emulate -L zsh -o extended_glob
  local _mw_w _mw_first=1; local -a _mw_x
  local _mw_odd="*[^A-Za-z0-9_./:=@%+, '\"|;&-]*"
  [[ $1 == ${~_mw_odd} ]] && return 1
  [[ -z $_mw_t0 && -z ${(k)functions[(I)TRAP*]} ]] || return 1 # traps run in the shell itself
  for _mw_w in ${(z)1}; do
    case $_mw_w in
      ('|'|'||'|'&&'|';') _mw_first=1; continue;;
      (*[\;\&\|]*) return 1;;
    esac
    (( $+galiases[$_mw_w] )) && return 1
    [[ -n $_mw_first ]] || continue
    _mw_first=
    if (( $+aliases[$_mw_w] )); then
      [[ $aliases[$_mw_w] == (${~_mw_odd}|*[\;\&\|]*|*' ') ]] && return 1
      _mw_x=(${(z)aliases[$_mw_w]})
      [[ $_mw_x[1] == $_mw_w || $+aliases[$_mw_x[1]] == 0 ]] || return 1
      (( ${#${(k)galiases}:*_mw_x} )) && return 1
      _mw_w=$_mw_x[1]
    fi
    [[ $_mw_w == *[\'\"=]* || $+functions[$_mw_w] == 1 || $+_mw_f0[$_mw_w] == 1 || $+builtins[$_mw_w] == 1 || $+saliases[${_mw_w:e}] == 1 ]] && return 1
    (( ${reswords[(Ie)$_mw_w]} )) && return 1
    if [[ $_mw_w == */* ]]; then [[ -f $_mw_w && -x $_mw_w ]] || return 1; else (( $+commands[$_mw_w] )) || return 1; fi
  done
  [[ -z $_mw_first ]]
}
# All that such a line can depend on: what programs inherit, and what decides which program a word means.
# (The function above looks at functions, as they are here and as the runner knows them.)
_mw_take_x() {
  emulate -L zsh -o extended_glob
  local _mw_x; local -a _mw_e=(${${(ok)parameters[(R)*export*]}:#(_mw_*|_|MARROW_*|SHLVL|PWD|OLDPWD)} PATH)
  { umask; limit; typeset -p -- $_mw_e } > $_mw_dir/ex.$_mw_me; _mw_x=$(<$_mw_dir/ex.$_mw_me)
  _mw_x1="$_mw_x|$PWD|${(j: :)${(@kv)aliases}}|${(j: :)${(@kv)galiases}}|${(j: :)${(@kv)saliases}}|${(j: :)${(@okv)_mw_o1}}"
}
# Like _mw_diff, but leaves other changes for the next time, which is much quicker.
_mw_diff_for() { # line, file
  emulate -L zsh
  if _mw_only_programs $1; then
    _mw_take_x; local -a _mw_x=("$_mw_x1")
    # The runner must not compare either, or it could seem that the changes left for later were sent.
    (( ${#_mw_x:|_mw_x0} )) || { _mw_count=0; : >| $_mw_dir/plain.$_mw_gen; return }
  fi
  _mw_diff $2
  _mw_take_x; _mw_x0=("$_mw_x1")
}
_mw_load() { # except for options, which it adds to _mw_o2
  emulate -L zsh -o no_aliases; unsetopt local_traps # or traps would go when this returns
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
for _mw_k in um ed lim va ex; do : >| $_mw_dir/$_mw_k.$_mw_me; done; unset _mw_k
