# Runs the line. Sourced from the top level, not a function, so that "declare" in it stays global.
unset BASH_SILENCE_DEPRECATION_WARNING # not sooner, or bash prints its advice after start-up
PS1=$_mw_ps PROMPT_COMMAND=$_mw_pc
IFS=' ' read -r _mw_last _mw_late < "$MARROW_DIR/go.$MARROW_GEN"
if [ -n "$_mw_late" ]; then . "$_mw_late" 2>/dev/null; _mw_ifs=$IFS; _mw_snap; fi
_mw_read _mw_line "$MARROW_DIR/line.$MARROW_GEN"
PROMPT_COMMAND=_mw_back${PROMPT_COMMAND:+$'\n'$PROMPT_COMMAND}
_mw_event start $MARROW_GEN $$
_mw_status $_mw_last
eval "$_mw_line"
_mw_report $?
