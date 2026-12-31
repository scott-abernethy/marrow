#!/bin/sh
# Builds the app into app/build. Run through mise: `mise run build`.
set -e
cd "$(dirname "$0")"
rm -rf build/mod build/shell # from when Marrow had shell code
mkdir -p build
cp ../brand/marrow.icns build/
blood build marrow.main -o build/marrow
blood build pretend.main -o build/pretend
