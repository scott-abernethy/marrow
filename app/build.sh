#!/bin/sh
# Builds the app into app/build. Run through mise: `mise run build`.
set -e
cd "$(dirname "$0")"
rm -rf build/mod build/shell
mkdir -p build/shell/zdot
cp shell/*.zsh shell/flesh.fish build/shell/
cp shell/zdot/.zshenv build/shell/zdot/
cp ../brand/marrow.icns build/
[ "$1" = shell ] || blood build marrow.main -o build/marrow
