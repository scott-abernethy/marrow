#!/bin/sh
# Installs the build in app/build as an ordinary app for this user, or removes it.
# Run through mise: `mise run install` or `mise run uninstall`. `mise run install-pretend` installs only
# `pretend`, the program for testing terminals.
#
# The installed copy doesn't use this folder, so later builds leave it alone until the next install.
set -e
cd "$(dirname "$0")"
version=$(sed -n 's/^ *version: "\(.*\)"$/\1/p' marrow/package.blood)

mac_app="$HOME/Applications/Marrow.app"
lib="$HOME/.local/lib/marrow"
link="$HOME/.local/bin/marrow"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
entry="$data/applications/marrow.desktop"
icon="$data/icons/hicolor/scalable/apps/marrow.svg"

# Replaces a file in one step. A Marrow that is open keeps the old one, where copying over it could
# fail or crash it.
put() {
    mkdir -p "$(dirname "$2")"
    cp "$1" "$2.new"
    mv -f "$2.new" "$2"
}

install_mac() {
    # Built under its real name, which codesign goes by, then moved into place.
    tmp="$HOME/Applications/.marrow-new"
    new="$tmp/Marrow.app"
    rm -rf "$tmp"
    mkdir -p "$new/Contents/MacOS" "$new/Contents/Resources"
    cp build/marrow "$new/Contents/MacOS/"
    cp build/marrow.icns "$new/Contents/Resources/"
    cat > "$new/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key><string>Marrow</string>
    <key>CFBundleIdentifier</key><string>io.github.scott-abernethy.marrow</string>
    <key>CFBundleExecutable</key><string>marrow</string>
    <key>CFBundleIconFile</key><string>marrow</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleShortVersionString</key><string>$version</string>
    <key>CFBundleVersion</key><string>$version</string>
    <key>LSMinimumSystemVersion</key><string>15.0</string>
    <key>LSApplicationCategoryType</key><string>public.app-category.developer-tools</string>
    <key>NSHighResolutionCapable</key><true/>
    <key>NSAppleEventsUsageDescription</key><string>A command running in Marrow wants to control another app.</string>
</dict>
</plist>
PLIST
    codesign --force --sign - "$new"
    rm -rf "$mac_app"
    mv "$new" "$mac_app"
    rmdir "$tmp"
}

install_linux() {
    if [ -e "$link" ] && [ ! -L "$link" ]; then
        echo "$link is not a link, so it was not made by Marrow. Move it, then try again." >&2
        exit 1
    fi
    rm -rf "$lib/mod" "$lib/shell" # from when Marrow had shell code
    put build/marrow "$lib/marrow"
    put ../brand/icon.svg "$icon"
    mkdir -p "$(dirname "$link")" "$(dirname "$entry")"
    ln -sfn "$lib/marrow" "$link"
    # The window's app ID is "marrow", so this file's name is what gives the window its icon.
    cat > "$entry.new" <<ENTRY
[Desktop Entry]
Type=Application
Name=Marrow
GenericName=Terminal
Comment=A terminal built around commands and their results
Exec="$lib/marrow"
Icon=marrow
Terminal=false
Categories=System;TerminalEmulator;
Keywords=shell;prompt;command;
StartupWMClass=marrow
ENTRY
    mv -f "$entry.new" "$entry"
}

install_pretend() {
    to="$HOME/.local/bin/pretend"
    # Another program could have the same name.
    if [ -e "$to" ] && ! "$to" --help </dev/null 2>/dev/null | grep -q "^usage: pretend STEP"; then
        echo "$to is another program. Move it, then try again." >&2
        exit 1
    fi
    put build/pretend "$to"
    echo "Installed $to"
    case ":$PATH:" in
        *":$HOME/.local/bin:"*) ;;
        *) echo "Add $HOME/.local/bin to your PATH to run it as pretend." ;;
    esac
}

mac=; [ "$(uname)" != Darwin ] || mac=1
case "$1" in
    "")
        if [ "$mac" ]; then install_mac; at=$mac_app; else install_linux; at=$lib; fi
        commit=$(git describe --always --dirty 2>/dev/null || echo unknown)
        echo "Installed Marrow $version ($commit) in $at"
        ;;
    remove)
        if [ "$mac" ]; then rm -rf "$mac_app"; else
            rm -rf "$lib"
            rm -f "$entry" "$icon"
            [ ! -L "$link" ] || rm -f "$link"
        fi
        echo "Removed Marrow. Your settings and saved commands are still there."
        ;;
    pretend) install_pretend ;;
    *) echo "usage: install.sh [remove | pretend]" >&2; exit 2 ;;
esac
