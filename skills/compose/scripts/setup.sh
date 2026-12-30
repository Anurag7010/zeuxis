#!/usr/bin/env bash
# One-time setup in ~/.zeuxis only. Downloads about 0.7 GB: ask the user first. Safe to run again.
set -euo pipefail
H="$HOME/.zeuxis"; OLD="$HOME/.photo-manipulation/models"; mkdir -p "$H/models"; chmod 700 "$H"
if [ ! -x "$H/venv/bin/python" ]; then
  if command -v uv >/dev/null; then uv venv -q --python 3.11 "$H/venv"
  else for p in python3.13 python3.12 python3.11 python3.10 python3; do command -v $p >/dev/null && $p -c 'import sys; sys.exit(sys.version_info < (3,10))' && { $p -m venv "$H/venv"; break; }; done; fi
fi
[ -x "$H/venv/bin/python" ] || { echo "Python 3.10 or newer is needed"; exit 1; }
PK="numpy opencv-contrib-python-headless onnxruntime requests pillow pymatting"
if command -v uv >/dev/null; then uv pip install -q --python "$H/venv/bin/python" $PK; else "$H/venv/bin/python" -m pip -q install $PK; fi
sum() { { shasum -a 256 "$1" 2>/dev/null || sha256sum "$1"; } | awk '{print $1}'; }
get() { # name, sha256, url
  [ -s "$H/models/$1" ] && [ "$(sum "$H/models/$1")" = "$2" ] && return
  if [ -s "$OLD/$1" ] && [ "$(sum "$OLD/$1")" = "$2" ]; then cp "$OLD/$1" "$H/models/$1"; echo "$1 copied from version 1"; return; fi
  echo "downloading $1"; T="$H/models/$1.$$.part"; curl -fL --retry 3 -sS -o "$T" "$3"
  [ "$(sum "$T")" = "$2" ] || { rm -f "$T"; echo "$1: wrong checksum, stopping"; exit 1; }
  mv "$T" "$H/models/$1"; }
get depth_anything_v2_vits.onnx d2b11a11c1d4a12b47608fa65a17ee9a4c605b55ee1730c8e3b526304f2562be https://github.com/fabio-sim/Depth-Anything-ONNX/releases/download/v2.0.0/depth_anything_v2_vits.onnx
get vitmatte_s.onnx bf28d2e0be2c073286e88d60ad649d7123da2749a2d99133fd1098d5887e0225 https://huggingface.co/Xenova/vitmatte-small-composition-1k/resolve/main/onnx/model.onnx
[ -e "$H/keys.env" ] || { printf '# API keys are optional. NAME=value, one per line: FLICKR_API_KEY PEXELS_API_KEY PIXABAY_API_KEY SMITHSONIAN_API_KEY\n' > "$H/keys.env"; }
chmod 600 "$H/keys.env"
D="$(cd "$(dirname "$0")" && pwd)"
"$H/venv/bin/python" -c "import sys; sys.path.insert(0, '$D'); import pc; print('PhotoCraft:', pc.find_cli())" || echo "PhotoCraft is missing. Previews work without it, the layered file does not. Get it from https://github.com/storytold/photocraft/releases"
[ -s "$H/config.json" ] || echo 'Wikimedia asks for a contact. With the user'"'"'s agreement: echo '"'"'{"contact": "name@example.com"}'"'"' > ~/.zeuxis/config.json'
echo "ready"
