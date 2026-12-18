#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then uv venv --python 3.12; fi
if ! cmp -s requirements.txt .venv/web-requirements; then
  uv pip install -r requirements.txt
  cp requirements.txt .venv/web-requirements
fi
if [ ! -f data/viewer/node_modules/lucide/package.json ]; then
  npm install --prefix data/viewer --ignore-scripts --no-audit --no-fund three@0.180.0 esbuild@0.25.10 @fontsource-variable/plus-jakarta-sans lucide@0.552.0
fi
M=data/viewer/node_modules
cp "$M/@fontsource-variable/plus-jakarta-sans/files/plus-jakarta-sans-latin-wght-normal.woff2" app/static/font.woff2
for name in three lucide @fontsource-variable/plus-jakarta-sans; do cp "$M/$name/LICENSE" "app/static/${name##*/}-LICENSE.txt"; done
NODE_PATH="$PWD/$M" "$M/.bin/esbuild" app/ui.js --bundle --minify --outfile=app/static/bundle.js
.venv/bin/python -m app.prepare
if [ ! -s data/web/omr.json ]; then .venv/bin/python -m app.prepare --index; fi
export PORT="${PORT:-8787}"
.venv/bin/python -c 'from app.server import local_url; print("Join from Wi-Fi at",local_url())'
exec .venv/bin/python -m uvicorn app.server:app --host "${HOST:-0.0.0.0}" --port "$PORT" "$@"
