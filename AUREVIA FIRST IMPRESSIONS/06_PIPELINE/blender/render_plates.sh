#!/bin/bash
# Renders every CG plate (resumable: finished frames are skipped). Run from 06_PIPELINE.
set -e
cd "$(dirname "$0")/.."
python3 blender/s0102_city.py -- shot=S01 w=900 h=1600 spp=16 thr=0.03
python3 blender/s0102_city.py -- shot=S02 w=900 h=1600 spp=20 thr=0.03
python3 blender/s04_devices.py -- w=900 h=1600
