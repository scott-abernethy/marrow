# Loaded last by the user's own interactive bash. It edits lines and draws the prompt as usual, but
# hands each line to Marrow and never runs it.
#
# In bash 3, Enter puts ". $_mw_go # " in front of the line, so what bash runs is go.bash, and the line is only a
# comment. Bash has no hook that can skip a whole line: a DEBUG trap still runs $(...) in a "for".
. "$MARROW_CODE/state.bash"
_mw_go=$MARROW_CODE/go.bash _mw_gen=0 _mw_ret=0
if [ ${BASH_VERSINFO[0]} -ge 4 ]; then
  _mw_grab() { _mw_typed=$READLINE_LINE READLINE_LINE='. $_mw_go'; READLINE_POINT=${#READLINE_LINE}; case $SHELLOPTS in *history*) _mw_hist=1; set +o history;; esac; }
  for _mw_i in emacs vi-insert vi-command; do
    bind -m $_mw_i -x '"\C-x\C-g": _mw_grab'; bind -m $_mw_i '"\C-x\C-j": accept-line'
    for _mw_k in '\C-m' '\C-j'; do bind -m $_mw_i "\"$_mw_k\": \"\\C-x\\C-g\\C-x\\C-j\""; done
  done
else
for _mw_i in emacs vi-insert vi-command; do
  bind -m $_mw_i '"\C-x\C-a": beginning-of-line'; bind -m $_mw_i '"\C-x\C-j": accept-line'
done
bind -m vi-command '"\C-x\C-v": vi-insertion-mode'
for _mw_i in emacs vi-insert; do for _mw_k in '\C-m' '\C-j'; do bind -m $_mw_i "\"$_mw_k\": \"\\C-x\\C-a. \$_mw_go # \\C-x\\C-j\""; done; done
for _mw_k in '\C-m' '\C-j'; do bind -m vi-command "\"$_mw_k\": \"\\C-x\\C-a\\C-x\\C-v. \$_mw_go # \\C-x\\C-j\""; done
fi
_mw_ready() { # runs after the user's own prompt commands
  local s=$?; [ -z "$_mw_hist" ] || { _mw_hist=; set -o history; }
  [ -n "$_mw_begun" ] || { _mw_begun=1 _mw_ifs=$IFS; _mw_diff "$MARROW_DIR/first"; _mw_snap; }
  _mw_event ready $_mw_gen $_mw_ret; return $s
}
_mw_hook() { case $PROMPT_COMMAND in *_mw_ready) ;; *) PROMPT_COMMAND="${PROMPT_COMMAND:+$PROMPT_COMMAND$'\n'}_mw_ready";; esac; }
_mw_unfinished() { # does $1 need more lines?
  case $1 in *\\) return 0;; *'<<'*) printf '%s\n)\n' "$1" >| "$_mw_tmp"; "$BASH" -O extglob -n "$_mw_tmp" 2>/dev/null && return 0;; esac # an open here-document swallows the ")"
  printf '%s\n' "$1" >| "$_mw_tmp"; case $("$BASH" -O extglob -n "$_mw_tmp" 2>&1) in *'unexpected end of file'*|*'unexpected EOF'*) return 0;; esac
  return 1
}
_mw_line_typed() { # sets _mw_line to what the user typed, and puts it in their history
  local n l
  if [ -n "${_mw_typed+x}" ]; then
    _mw_line=$_mw_typed; unset _mw_typed # history is off until the next prompt, or bash would record the lines of go.bash
  else
    HISTTIMEFORMAT= history 1 >| "$_mw_tmp"; _mw_read l "$_mw_tmp"; l=${l%$'\n'}
    # The entry for this line has to go. "history -p" and "history -s" remove it themselves, once.
    read -r n _ <<< "$l"; _mw_line=${l#*. \$_mw_go \# }
  fi
  case $_mw_line in *!*) history -p "$_mw_line" >| "$_mw_tmp" || { _mw_line=; _mw_ret=1; return 1; }
    _mw_read l "$_mw_tmp"; _mw_line=${l%$'\n'};; esac
  while [ -n "$_mw_line" ] && _mw_unfinished "$_mw_line"; do IFS= read -e -r -p "${PS2-> }" l || { _mw_line=; _mw_ret=1; return 1; }; _mw_line=$_mw_line$'\n'${_mw_typed-${l#. \$_mw_go \# }}; unset _mw_typed; done # Enter does its work here too
  case $_mw_line in *[![:space:]]*) ;; *) _mw_line=; [ -z "$n" ] || history -d ${n%\*} 2>/dev/null; return 1;; esac
  case $HISTCONTROL:$_mw_line in *ignorespace*:' '*|*ignoreboth*:' '*) [ -z "$n" ] || history -d ${n%\*} 2>/dev/null;; *) history -s "$_mw_line";; esac
}
_mw_hook
