# zsh reads this first because Marrow points ZDOTDIR here. It puts the user's own setting back,
# loads their file, and adds Marrow's hooks. Nothing in the user's home folder is changed.
if [[ -n ${MARROW_USER_ZDOTDIR+x} ]]; then export ZDOTDIR=$MARROW_USER_ZDOTDIR; else unset ZDOTDIR; fi
unset MARROW_USER_ZDOTDIR
[[ -r ${ZDOTDIR:-$HOME}/.zshenv ]] && source ${ZDOTDIR:-$HOME}/.zshenv
[[ -o interactive && -n $MARROW_SHELL ]] && source $MARROW_SHELL/marrow.zsh
