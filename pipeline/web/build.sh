#!/bin/sh
# usage: build.sh <outdir>
set -e
cd "$(dirname "$0")"
./node_modules/.bin/esbuild viewer.js --bundle --format=esm --minify --outfile="$1/viewer.js" --log-level=warning
