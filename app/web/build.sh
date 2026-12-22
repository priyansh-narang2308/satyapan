#!/usr/bin/env bash
# Bundle app/web/scene.js and three.js (MIT) into app/static/scene.js. Needs Node; only after changing scene.js.
set -euo pipefail
cd "$(dirname "$0")"; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
cp scene.js "$T"; (cd "$T" && npm init -y >/dev/null && npm i --ignore-scripts --silent three@0.188.0 esbuild@0.25.12 && npx esbuild scene.js --bundle --minify --format=esm --legal-comments=eof --outfile=out.js)
cp "$T/out.js" ../static/scene.js
