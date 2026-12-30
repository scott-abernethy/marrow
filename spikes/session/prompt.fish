# Loaded last by the user's own interactive fish. It edits lines and draws the prompt as usual, but hands
# each line to Marrow and never runs it.
source $MARROW_CODE/state.fish
set -g _mw_gen 0; set -g _mw_ret 0
function _mw_enter
    commandline --is-valid; set -l _mw_v $status
    test $_mw_v = 2; and begin; commandline -i \n; return; end # unfinished
    # An empty line, or one with a mistake, which fish reports without running anything.
    if test $_mw_v = 1; or string match -qr '^\s*$' -- "$(commandline)"; commandline -f execute; return; end
    set -g _mw_line "$(commandline)"; commandline -r _mw_go; commandline -f execute
end
function _mw_go
    builtin history delete --exact --case-sensitive -- _mw_go # fish would offer it once, on the up key
    if functions -q _mw_users_choice; _mw_users_choice $_mw_line; else; not string match -q ' *' -- $_mw_line; end; and history append -- $_mw_line
    set -g _mw_gen (math $_mw_gen + 1); printf %s $_mw_line > $MARROW_DIR/line.$_mw_gen
    _mw_diff $MARROW_DIR/late.$_mw_gen quick; _mw_event line $_mw_gen $_mw_count
    read -g _mw_ret _mw_f < $MARROW_DIR/result
    if test -n "$_mw_f"; source $_mw_f 2>/dev/null; _mw_diff /dev/null quick; end
    return $_mw_ret
end
functions -q fish_should_add_to_history; and functions -c fish_should_add_to_history _mw_users_choice
function fish_should_add_to_history; test "$argv[1]" != _mw_go; end
function _mw_bind --on-variable fish_key_bindings
    for _mw_m in default insert visual; for _mw_k in enter ctrl-j; bind -M $_mw_m $_mw_k _mw_enter 2>/dev/null; end; end
end
_mw_bind
function _mw_ready --on-event fish_prompt
    set -q _mw_begun; or begin; set -g _mw_begun; _mw_diff $MARROW_DIR/first; _mw_diff /dev/null quick; end
    _mw_event ready $_mw_gen $_mw_ret
end
