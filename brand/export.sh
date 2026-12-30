#!/bin/sh
# Redraws the art, then makes marrow.icns and the PNGs. Needs Python 3 and macOS.
set -e
cd "$(dirname "$0")"
python3 draw.py .
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
set="$tmp/marrow.iconset"
mkdir "$set"
png() { sips -s format png --resampleHeightWidth "$2" "$2" "$1" --out "$3" >/dev/null; }
for size in 16 32 128 256 512; do
    for scale in 1 2; do
        px=$((size * scale))
        # Fine cells blur together at small sizes, so those get fewer, bigger ones and a little more marrow.
        art=icon.svg; [ $px -gt 64 ] || art=icon-small.svg
        name="icon_${size}x${size}"; [ $scale = 1 ] || name="$name@2x"
        png $art $px "$set/$name.png"
    done
done
iconutil -c icns "$set" -o marrow.icns
png icon.svg 1024 icon.png
