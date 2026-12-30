#!/bin/sh
# Builds the app and the shell module into app/build. Run through mise: `mise run build`.
set -e
cd "$(dirname "$0")"
mkdir -p build/mod/marrow build/shell/zdot
cp shell/marrow.zsh build/shell/
cp shell/zdot/.zshenv build/shell/zdot/
cp ../brand/marrow.icns build/
if [ "$(uname)" = Darwin ]; then
    # Apple's zsh is arm64e; one from Homebrew is arm64.
    cc -O2 -arch arm64 -arch arm64e -bundle -undefined dynamic_lookup -o build/mod/marrow/fork.so shell/fork.c
else
    cc -O2 -shared -fPIC -o build/mod/marrow/fork.so shell/fork.c
fi
[ "$1" = shell ] || blood build marrow.main -o build/marrow
