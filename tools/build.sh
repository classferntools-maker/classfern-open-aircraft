#!/bin/sh
# Build both Classfern open aircraft from the FlightGear sources: convert, paint, compress. Our own script, GPL v2 or later.
# usage: sh build.sh <FlightGear sources folder: c172p/ and J3Cub/> <Classfern brand svg folder> <out folder>
#   needs python3 (numpy, opencv, pillow), rsvg-convert, and GT = @gltf-transform/cli 4.5.1
set -eu
SRC=$1; BRAND=$2; OUT=$3; T=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$OUT/c172" "$OUT/cub"
python3 -I "$T/convert.py" c172 "$OUT/c172"
python3 -I "$T/paint.py" c172 "$SRC/c172p/Models" "$BRAND" "$OUT/c172"
sh "$T/compress.sh" "$OUT/c172" c172 2048 88
python3 -I "$T/convert.py" cub "$OUT/cub"
python3 -I "$T/paint.py" cub "$SRC/J3Cub/Models" "$BRAND" "$OUT/cub"
sh "$T/compress.sh" "$OUT/cub" cub 2048 88
