# Reads and writes shell state as ordinary fish code.
#
# _mw_diff writes what changed since it was last called, and remembers how things are now. Locals have
# the _mw_ prefix because fish would otherwise find them instead of the user's variables.
set -g _mw_seen_v; set -g _mw_seen_f; set -g _mw_auto
function _mw_event; echo "$argv" >> $MARROW_DIR/events; end
function _mw_item -a _mw_kind _mw_name _mw_text # adds the code to the output if it is new
    set -l _mw_key _mw_w_$_mw_kind(string escape --style=var -- $_mw_name)
    set -q $_mw_key; and test "$$_mw_key" = "$_mw_text"; and return
    set -g $_mw_key $_mw_text; set -g _mw_count (math $_mw_count + 1); set -ga _mw_out $_mw_text
end
function _mw_gone -a _mw_kind _mw_how # what was there last time and is not in the rest of the arguments
    set -l _mw_list _mw_seen_$_mw_kind
    for _mw_n in $$_mw_list
        contains -- $_mw_n $argv[3..]; and continue
        set -e _mw_w_$_mw_kind(string escape --style=var -- $_mw_n)
        set -g _mw_count (math $_mw_count + 1); set -ga _mw_out "$_mw_how $(string escape -- $_mw_n)"
    end
    set -g $_mw_list $argv[3..]
end
function _mw_diff -a _mw_file _mw_quick
    # "quick" doesn't look again at functions that came from their own files. The prompt shell uses it,
    # because only a line can change those in practice, and lines are not run there.
    set -g _mw_out; set -g _mw_count 0; set -l _mw_now; set -l _mw_all
    for _mw_n in (set -nx); set -a _mw_all $_mw_n; end
    for _mw_scope in g U
        for _mw_n in (set -n$_mw_scope)
            switch $_mw_n
                case __fish_cd_direction # "cd -" needs it
                case '_mw_*' 'MARROW_*' '__fish_*' '_fish_*' 'fish_terminal*' fish_bind_mode fish_killring fish_history fish_pid history status pipestatus version FISH_VERSION PWD SHLVL _ CMD_DURATION COLUMNS LINES hostname status_generation fish_features
                    continue
            end
            set -a _mw_now $_mw_scope:$_mw_n; set -a _mw_all $_mw_scope:$_mw_n $$_mw_n
        end
    end
    set -l _mw_text "$(string escape -- $_mw_all)" # one comparison first, because looking at each is slow
    if test "$_mw_text" != "$_mw_all_v"
        set -g _mw_all_v $_mw_text; set -l _mw_x (set -nx); set -l _mw_names
        for _mw_i in $_mw_now
            string split -m1 : -- $_mw_i | read -L _mw_scope _mw_n
            set -a _mw_names $_mw_n; set -l _mw_flag $_mw_scope; contains -- $_mw_n $_mw_x; and set _mw_flag {$_mw_scope}x
            _mw_item v $_mw_n "set -$_mw_flag $_mw_n $(string escape -- $$_mw_n | string join ' ')"
        end
        _mw_gone v 'set -e' $_mw_names
    end
    set _mw_now
    for _mw_n in (functions -an)
        string match -q '_mw_*' -- $_mw_n; or string match -q '__fish_*' -- $_mw_n; and continue
        test -n "$_mw_quick"; and contains -- $_mw_n $_mw_auto; and continue
        set -a _mw_now $_mw_n
    end
    set _mw_text "$(functions -- $_mw_now)"
    if test "$_mw_text" != "$_mw_all_f"
        set -g _mw_all_f $_mw_text; set -l _mw_names
        for _mw_n in $_mw_now
            if test "$(path basename -- (functions --details -- $_mw_n))" = "$_mw_n.fish" # loaded from there when needed
                contains -- $_mw_n $_mw_auto; or set -ga _mw_auto $_mw_n; continue
            end
            set -a _mw_names $_mw_n; _mw_item f $_mw_n "$(functions --no-details -- $_mw_n)"
        end
        _mw_gone f 'functions -e --' $_mw_names
    end
    _mw_item s abbr "$(abbr --list | string escape | string replace -r '^' 'abbr -e -- '; abbr --show)"
    if set -q MARROW_GEN # typed at the prompt, but meant for the prompt shell
        _mw_item s bind "$(bind --user)"; _mw_item s complete "$(complete)"
    end
    _mw_item s dir "builtin cd -- $(string escape -- $PWD)"
    _mw_item s umask "umask $(umask)"; _mw_item s ulimit "ulimit -Sn $(ulimit -Sn)"
    printf '%s\n' $_mw_out > $_mw_file
end
