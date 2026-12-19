#!/bin/sh
# Rebuild everything: character -> exercise bake (with clipping checks) -> viewer bundle -> posters -> site.
# Needs: python3 (numpy, scipy, pillow), node, and the MakeHuman data (see CLAUDE.md).
set -e
cd "$(dirname "$0")"
[ -f out/char.npz ] || python3 build_char.py
python3 bake.py                       # prints one line per exercise; anything not "OK" is a clipping problem to fix
(cd web && [ -d node_modules ] || npm i --silent)
python3 site/build_site.py             # writes ../index.html, ../js/viewer.js, ../data/*
rm -rf out/vt && mkdir -p out/vt/ex && cp web/test.html out/vt/index.html && cp ../js/viewer.js out/vt/ && cp out/char.json out/char.bin out/vt/ && cp out/ex/*.bin out/vt/ex/
(python3 -m http.server 8732 --directory out/vt >/dev/null 2>&1 & echo $! > out/http.pid); sleep 1
NODE_PATH="web/node_modules:$NODE_PATH" node site/poster.js ../data/poster || true
kill "$(cat out/http.pid)" 2>/dev/null || true
echo "done. open ../index.html through a local web server to test."
