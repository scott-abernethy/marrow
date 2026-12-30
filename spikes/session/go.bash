# What the prompt shell runs instead of the line. Sourced, not a function, so that the changes it
# loads are global.
if _mw_line_typed; then
  _mw_gen=$((_mw_gen + 1)); printf %s "$_mw_line" >| "$MARROW_DIR/line.$_mw_gen"
  _mw_ifs=$IFS; _mw_diff "$MARROW_DIR/late.$_mw_gen"; _mw_event line $_mw_gen $_mw_count
  _mw_n=$_mw_count; IFS=' ' read -r _mw_ret _mw_f < "$MARROW_DIR/result"
  if [ -n "$_mw_f" ]; then . "$_mw_f" 2>/dev/null; _mw_n=1; fi
  [ $_mw_n = 0 ] || _mw_snap
  _mw_hook
fi
return $_mw_ret
