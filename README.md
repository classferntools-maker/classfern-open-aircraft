# Classfern open aircraft

The aircraft flown in the [Classfern flight simulator](https://lessonplanner.info/aviation/flight-simulator-trial/), with everything
needed to rebuild them: the original FlightGear model files we used, our repainted textures, and our converter scripts.

| In the simulator | Made from | Licence | File |
|---|---|---|---|
| Classfern 172 trainer | Cessna 172P for FlightGear by the c172p team – https://github.com/c172p-team/c172p (commit 66ae50bd09) | GNU GPL v2 (`COPYING-GPL-2.0.txt`) | `aircraft/c172/c172.glb` |
| Classfern Cub | PA-18 Super Cub from the J-3 Cub / PA-18 family for FlightGear – https://github.com/wlbragg/J3Cub (commit 7d9c8d34ff) | GNU GPL (the package ships the v3 text, `COPYING-GPL-3.0.txt`; its liveries folder the v2 text) | `aircraft/cub/cub.glb` |

Authors, and exactly what we changed: see `NOTICE.txt`. We are grateful to everyone who built these aircraft.

## What is here

- `aircraft/` – the files the simulator loads: one GLB per aircraft (glTF 2.0, meshopt geometry, WebP textures; metres;
  x left, y up, z forward; origin on the ground under the main wheels) and `*.parts.json` (its moving parts and how far they move).
- `source/` – the original FlightGear files we used, unchanged, with their licence and readme files.
- `paint/` – our Classfern repaint of the textures (the registrations and the makers' logos painted out, Classfern colours and logo added).
- `tools/` – our scripts: `ac3d.py` (reads AC3D), `convert.py` (FlightGear model + XML animations -> glTF with moving parts),
  `paint.py` (the repaint), `compress.sh` (glTF -> GLB with @gltf-transform/cli 4.5.1), `build.sh` (all steps).
  `paint.py` needs the Classfern logo SVG files, which are not in this repository (see below); the finished repainted textures are in `paint/`.

To rebuild a model from the source and the repainted textures: `python3 tools/convert.py c172 out/c172`, copy `paint/c172/*` into
`out/c172/`, then `GT=gltf-transform sh tools/compress.sh out/c172 c172 2048 88` (the same for `cub`).

## Licence

The aircraft files, the repainted textures and our scripts are free software under the GNU General Public License (the version of
each aircraft as above; our scripts: GPL version 2 or any later version). There is no warranty.

The Classfern simulator program that loads these files is separate and is not part of this repository.

The GPL covers copyright only and gives no trade mark rights. The Classfern name and logo are trade marks of Classfern Ltd.
Cessna, Skyhawk, Piper and Cub are names of their owners, used only to say what the models were made from; their makers are not
connected with Classfern, and their logos have been removed from the paint.
