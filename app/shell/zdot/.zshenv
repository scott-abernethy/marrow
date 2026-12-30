# zsh reads this first because Marrow points ZDOTDIR here. Nothing in the user's home folder is changed.
if [[ -n $MARROW_RUN ]]; then
  unset ZDOTDIR
  source $MARROW_SHELL/run.zsh
  unsetopt rcs global_rcs # a runner gets its state from Marrow, not from the user's files
  _mw_status $_mw_last
else
  # Puts the user's own setting back, loads their file, and adds Marrow's hooks.
  if [[ -n ${MARROW_USER_ZDOTDIR+x} ]]; then export ZDOTDIR=$MARROW_USER_ZDOTDIR; else unset ZDOTDIR; fi
  unset MARROW_USER_ZDOTDIR
  [[ -r ${ZDOTDIR:-$HOME}/.zshenv ]] && source ${ZDOTDIR:-$HOME}/.zshenv
  [[ -o interactive && -n $MARROW_SHELL ]] && source $MARROW_SHELL/marrow.zsh
fi
