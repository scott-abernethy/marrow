# Marrow's link with zsh. Just before a command runs, the shell forks (see fork.c). The copy moves
# to a fresh terminal, runs the command and carries on as the user's shell. The original never runs
# another command line: it stays with any jobs it owns and leaves when they end.
#
# Marrow learns what happens from marks printed into the terminal: see core/marks.blood.
# zsh/zle: add-zle-hook-widget does nothing unless it is loaded, and a short .zshrc may not have done so.
zmodload zsh/zle zsh/system zsh/parameter zsh/zselect zsh/datetime
typeset -g +x _marrow_dir=$MARROW_DIR _marrow_key="$(<$MARROW_DIR/key)" _marrow_typed=
module_path=($MARROW_SHELL:h/mod $module_path)
command rm -f $MARROW_DIR/key
unset MARROW_DIR MARROW_SHELL

_marrow_mark() { print -rn -- $'\e]7133;'"$_marrow_key;$1"$'\a' }
# Percent-encodes what would break a mark: control characters, ";" and "%".
_marrow_escape() {
  emulate -L zsh -o extendedglob
  local LC_ALL=C
  REPLY=${1//(#m)[[:cntrl:];%]/%${(l:2::0:)$(( [##16] #MATCH ))}}
}

_marrow_preexec() {
  local before=${sysparams[pid]} REPLY cwd id=${EPOCHREALTIME/./} private=0
  _marrow_typed=
  if zmodload marrow/fork 2>/dev/null; then
    zmodload -u marrow/fork
    # zsh has just undone the 2>/dev/null above by restoring the old terminal's error output.
    [[ ${sysparams[pid]} == $before ]] || exec 2>&1
    # An unchanged pid means there was no fork, so the command runs in the same terminal.
    [[ $1 == ' '* ]] && private=1
    export MARROW_ID=$id
    _marrow_escape $PWD; cwd=$REPLY
    _marrow_escape "$1"
    _marrow_mark "start;$id;$private;$cwd;$REPLY"
    return
  fi
  # Whatever happens in here, including Ctrl-C, this shell must not go back to its prompt:
  # the copy is running the command, so there would be two shells acting on one line.
  # Without the trap, a job killed by Ctrl-C also breaks the loop that looks after the others.
  TRAPINT() { return 0 }
  {
    _marrow_mark "typed;$_marrow_typed"
    while (( ${#jobstates} )); do
      { zselect -t 20 } always { TRY_BLOCK_ERROR=0 TRY_BLOCK_INTERRUPT=0 }
    done
  } always {
    TRY_BLOCK_ERROR=0 TRY_BLOCK_INTERRUPT=0
    kill -KILL ${sysparams[pid]} # skip exit hooks: the copy is the user's shell now
  }
}
_marrow_precmd() {
  local s=$? REPLY
  _marrow_escape $PWD
  _marrow_mark "done;$s;$REPLY"
  return s
}
_marrow_edit() { _marrow_mark edit }
# Printed before the newline that Return adds, so Marrow can wait for the result and not draw it.
_marrow_accept() { _marrow_mark accept }

# Runs at the first prompt, after the user's own files, so that Marrow's hooks are outermost.
_marrow_init() {
  precmd_functions=(_marrow_precmd ${precmd_functions:#_marrow_init})
  preexec_functions=(${preexec_functions:#_marrow_preexec} _marrow_preexec)
  unsetopt prompt_sp # its "%" would land in the command's result; every prompt starts clean anyway
  autoload -Uz add-zle-hook-widget && add-zle-hook-widget line-init _marrow_edit && add-zle-hook-widget line-finish _marrow_accept
  _marrow_precmd
}
precmd_functions+=(_marrow_init)

# `out` prints the result of the last command; `out 3` the third last; `out ID` a particular one.
out() { command $MARROW_BIN out "$@" }
