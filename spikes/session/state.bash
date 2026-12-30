# Reads and writes shell state as ordinary bash code. Written for bash 3.2, which macOS has.
#
# The state is in sections. A section that changed is written out whole, which keeps this simple:
# bash can print each one quickly, but is slow at comparing entries one by one.
_mw_read() { IFS= read -r -d '' "$1" < "$2"; return 0; } # reads a file without forking
_mw_event() { local IFS=' '; builtin echo "$*" >> "$MARROW_DIR/events"; }
_mw_status() { return $1; }
_mw_names() { # sets _mw_vn and _mw_fn, the variables and functions that are part of the session
  local _mw_n1 IFS=$' \t\n'; _mw_vn= _mw_fn=
  compgen -v >| "$_mw_tmp"; while read -r _mw_n1; do case $_mw_n1 in
    _mw_*|MARROW_*|BASH_*|BASH|BASHOPTS|BASHPID|SHELLOPTS|FUNCNAME|PIPESTATUS|DIRSTACK|GROUPS|RANDOM|SRANDOM|SECONDS|EPOCH*|LINENO|HISTCMD|COMP_*|READLINE_*|PPID|UID|EUID|SHLVL|PWD|OLDPWD|PS1|PROMPT_COMMAND|BASH_SILENCE_DEPRECATION_WARNING|OPTIND|OPTERR|COLUMNS|LINES|HISTFILE|IFS|_) ;;
    *) _mw_vn="$_mw_vn $_mw_n1";; esac; done < "$_mw_tmp"
  _mw_vn="$_mw_vn IFS" # last, so that it can't affect how the rest is read
  compgen -A function >| "$_mw_tmp"; while read -r _mw_n1; do case $_mw_n1 in _mw_*) ;; *) _mw_fn="$_mw_fn $_mw_n1";; esac; done < "$_mw_tmp"
}
_mw_take() { # puts every section in _mw_x_*
  local _mw_s _mw_q="$_mw_tmp" _mw_was="$IFS"
  shopt -p >| "$_mw_q"; set +o >> "$_mw_q"; _mw_read _mw_x_O "$_mw_q"
  _mw_names; IFS=$' \t\n'
  { [ -z "$_mw_fn" ] || declare -f $_mw_fn; } >| "$_mw_q"; _mw_read _mw_x_F "$_mw_q"
  # IFS is changed here, so it is added by hand. "local" would hide its type in any case.
  declare -p ${_mw_vn% IFS} >| "$_mw_q" 2>/dev/null; printf 'IFS=%q\n' "$_mw_was" >> "$_mw_q"; _mw_read _mw_x_V "$_mw_q"
  alias -p >| "$_mw_q"; _mw_read _mw_x_A "$_mw_q"
  complete -p >| "$_mw_q" 2>/dev/null; _mw_read _mw_x_C "$_mw_q"
  for _mw_s in EXIT HUP INT QUIT TERM USR1 USR2 WINCH; do trap -p $_mw_s; done >| "$_mw_q"; _mw_read _mw_x_T "$_mw_q"
  { umask -p; for _mw_s in n s c u; do printf 'ulimit -S%s ' $_mw_s; ulimit -S$_mw_s; done; } >| "$_mw_q"; _mw_read _mw_x_L "$_mw_q"
  { printf 'builtin cd -- %q 2>/dev/null\nbuiltin cd -- %q\ndirs -c\n' "${OLDPWD:-$PWD}" "$PWD"
    for ((_mw_s = ${#DIRSTACK[@]} - 1; _mw_s > 0; _mw_s--)); do printf 'pushd -n %q >/dev/null\n' "${DIRSTACK[_mw_s]/#~/$HOME}"; done; } >| "$_mw_q"; _mw_read _mw_x_D "$_mw_q"
  _mw_pc=${PROMPT_COMMAND#"_mw_back"$'\n'}; _mw_pc=${_mw_pc%$'\n'_mw_ready}; case $_mw_pc in _mw_back|_mw_ready|_mw_idle) _mw_pc=;; esac
  printf 'PS1=%q\nPROMPT_COMMAND=%q\n' "$PS1" "$_mw_pc" >| "$_mw_q"; _mw_read _mw_x_P "$_mw_q"
}
_mw_snap() { local _mw_s IFS="$IFS"; _mw_take; for _mw_s in O F V A C T L D P; do eval "_mw_w_$_mw_s=\$_mw_x_$_mw_s"; done; _mw_wv=$_mw_vn _mw_wf=$_mw_fn; }
_mw_diff() { # writes changes to $1, and leaves how many sections changed in _mw_count
  local _mw_n1 _mw_s _mw_a _mw_b IFS=' '; _mw_count=0; IFS="$_mw_ifs"; _mw_take; IFS=' '
  {
    for _mw_s in F V A C T L D P O; do
      eval "_mw_a=\$_mw_w_$_mw_s _mw_b=\$_mw_x_$_mw_s"; [ "$_mw_a" = "$_mw_b" ] && continue
      _mw_count=$((_mw_count + 1))
      case $_mw_s in
        F) echo 'shopt -u expand_aliases'; for _mw_n1 in $_mw_wf; do case "$_mw_fn " in *" $_mw_n1 "*) ;; *) echo "unset -f $_mw_n1";; esac; done;;
        V) for _mw_n1 in $_mw_wv; do case "$_mw_vn " in *" $_mw_n1 "*) ;; *) echo "unset -v $_mw_n1";; esac; done;;
        A) echo 'unalias -a';; C) echo 'complete -r';; T) echo 'trap - EXIT HUP INT QUIT TERM USR1 USR2 WINCH';;
        O) while IFS= read -r _mw_a; do case $_mw_a in *' history'|*' monitor'|*' interactive-comments'|*' emacs'|*' vi'|*' expand_aliases'|*' login_shell'|*' restricted_shell') ;; *) printf '%s\n' "$_mw_a";; esac; done <<< "$_mw_b"; continue;;
      esac
      printf '%s\n' "$_mw_b"
    done
    echo 'shopt -s expand_aliases'
  } >| "$1"
}
_mw_tmp=$MARROW_DIR/tmp.$$
