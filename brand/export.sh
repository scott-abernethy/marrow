#!/bin/sh
# Redraws the art, then makes the .icns files and PNGs. Needs Python 3 and macOS.
set -e
cd "$(dirname "$0")"
python3 draw.py .
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
png() { sips -s format png --resampleHeightWidth "$2" "$2" "$1" --out "$3" >/dev/null; }
# Makes $2.icns and $1.png from $1.svg and $1-small.svg.
icns() {
    set="$tmp/$2.iconset"
    mkdir "$set"
    for size in 16 32 128 256 512; do
        for scale in 1 2; do
            px=$((size * scale))
            # macOS 27 puts a grey plate behind a 16 or 32 pixel image, whose tile has blurry edges.
            # Without those, it shrinks the 64 pixel one and fills the tile.
            [ $px -ge 64 ] || continue
            # Fine cells blur together at small sizes, so those get fewer, bigger ones and a little more marrow.
            art=$1.svg; [ $px -gt 64 ] || art=$1-small.svg
            name="icon_${size}x${size}"; [ $scale = 1 ] || name="$name@2x"
            png "$art" $px "$set/$name.png"
        done
    done
    iconutil -c icns "$set" -o "$2.icns"
    png "$1.svg" 1024 "$1.png"
}
icns icon marrow
icns icon-stylized marrow-stylized
