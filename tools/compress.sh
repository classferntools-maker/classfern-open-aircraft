#!/bin/sh
# Classfern open-aircraft converter, step 2: glTF -> compact GLB (WebP textures, meshopt geometry). Our own script, GPL v2 or later.
# usage: sh compress.sh <folder with NAME.gltf> NAME <max texture size> <webp quality>   (needs @gltf-transform/cli 4.5.1: GT=path to it)
set -eu
D=$1; N=$2; MAX=${3:-2048}; Q=${4:-88}; GT=${GT:-gltf-transform}
cd "$D"
$GT copy "$N.gltf" "$N.s0.glb"
$GT dedup "$N.s0.glb" "$N.s1.glb"
$GT prune --keep-attributes false "$N.s1.glb" "$N.s2.glb"
$GT resize --width "$MAX" --height "$MAX" "$N.s2.glb" "$N.s3.glb"
$GT webp --quality "$Q" --effort 90 "$N.s3.glb" "$N.s4.glb"
$GT meshopt --level medium "$N.s4.glb" "$N.glb"
rm -f "$N.s0.glb" "$N.s1.glb" "$N.s2.glb" "$N.s3.glb" "$N.s4.glb"
ls -l "$N.glb"
