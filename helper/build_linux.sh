#!/bin/bash
# Build ShatteredBaldursDungeon-linux.tar.gz with Docker, from any system.
# usage: bash helper/build_linux.sh [output folder]
set -euo pipefail
cd "$(dirname "$0")/.."
out="${1:-.}"
tar -c --exclude=__pycache__ --exclude=helper/screenshots main.py requirements.txt game helper tools assets \
    extracted_bg1_ee_gfx/mainmenu_weather extracted_bg1_ee_gfx/mainmenu_weather_manifest.json \
  | docker build -t sbd-linux-build -f helper/linux/Dockerfile -
docker run --rm sbd-linux-build > "$out/ShatteredBaldursDungeon-linux.tar.gz"
ls -l "$out/ShatteredBaldursDungeon-linux.tar.gz"
