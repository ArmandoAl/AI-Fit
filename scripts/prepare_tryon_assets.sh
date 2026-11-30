#!/usr/bin/env bash
# Rebuild only synthetic demo resources; never searches for personal photographs.
set -euo pipefail
project_root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$project_root"
if [[ -z "${BLENDER:-}" ]]; then
  if command -v blender >/dev/null 2>&1; then
    BLENDER="$(command -v blender)"
  elif [[ -x labs/tryon/.cache/blender-4.5.9-linux-x64/blender ]]; then
    BLENDER="$project_root/labs/tryon/.cache/blender-4.5.9-linux-x64/blender"
  else
    echo 'Set BLENDER to an existing Blender executable (for example the SSD installation on Mac).' >&2
    exit 1
  fi
fi
[[ -x "$BLENDER" ]] || { echo 'BLENDER is not executable.' >&2; exit 1; }
output="$project_root/labs/tryon/output/avatar"
nice -n 15 "$BLENDER" --background --factory-startup --threads 2 --python-exit-code 1 --python labs/tryon/rig_avatar.py -- --output "$output"
python3 labs/tryon/verify_rig.py "$output"
mkdir -p apps/mobile/assets/tryon
cp "$output/avatar_rigged.usdz" apps/mobile/assets/tryon/avatar_rigged.usdz
printf 'Synthetic rig installed: apps/mobile/assets/tryon/avatar_rigged.usdz\n'
