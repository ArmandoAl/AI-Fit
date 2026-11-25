# Source before model work: keeps venvs, caches and weights on the external SSD.
# Usage: source labs/tryon/ssd_env.sh
export AIFIT_LAB_ROOT="${AIFIT_LAB_ROOT:-/Volumes/AppleSSD/aifit-tryon}"
[ -d "$AIFIT_LAB_ROOT" ] || { echo "SSD not mounted: $AIFIT_LAB_ROOT" >&2; return 1; }
export UV_CACHE_DIR="$AIFIT_LAB_ROOT/cache/uv"
export PIP_CACHE_DIR="$AIFIT_LAB_ROOT/cache/pip"
export HF_HOME="$AIFIT_LAB_ROOT/cache/hf"
export TORCH_HOME="$AIFIT_LAB_ROOT/cache/torch"
export XDG_CACHE_HOME="$AIFIT_LAB_ROOT/cache/xdg"
export TMPDIR="$AIFIT_LAB_ROOT/tmp/"
export BLENDER="${BLENDER:-/Volumes/AppleSSD/Applications/Blender.app/Contents/MacOS/Blender}"
export MODELS_PY="$AIFIT_LAB_ROOT/venv-models/bin/python"
mkdir -p "$TMPDIR"
