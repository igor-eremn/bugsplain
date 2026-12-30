#!/bin/bash
# Prepares bugsplain on this computer. Safe to run twice. `setup.sh --no-voice` skips the voice model.
set -euo pipefail
cd "$(dirname "$0")"

python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || { echo "Python 3.10 or newer is needed" >&2; exit 1; }
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip --version >/dev/null 2>&1 || .venv/bin/python -m ensurepip --upgrade >/dev/null
.venv/bin/python -m pip install --quiet --disable-pip-version-check -e .

# The voice model stays on this computer, outside the repo.
cache="$HOME/.cache/bugsplain"
base=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
mkdir -p "$cache"
download() { # name, size, sha256
  [ -s "$cache/$1" ] && return
  echo "Downloading the voice model: $1 ($2)"
  curl -fL --retry 3 --progress-bar -o "$cache/$1.part" "$base/$1"
  .venv/bin/python -c 'import hashlib, sys; sys.exit(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest() != sys.argv[2])' \
    "$cache/$1.part" "$3" || { rm "$cache/$1.part"; echo "$1 arrived damaged. Run setup.sh again." >&2; exit 1; }
  mv "$cache/$1.part" "$cache/$1" # only a complete file gets the real name
}
if [ "${1:-}" != --no-voice ]; then
download kokoro-v1.0.onnx "about 325 MB" 7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5
download voices-v1.0.bin "about 28 MB" bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d
fi

.venv/bin/bugsplain doctor || true # missing parts are listed with their fix
