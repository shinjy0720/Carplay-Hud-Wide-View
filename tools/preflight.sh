#!/bin/sh
# What the release workflow does, on this computer, before a release commit goes to main (12/22: fewer failed releases).
#   sh tools/preflight.sh [version]      (default: RELEASE_VERSION) — builds into /tmp/wv-preflight, nothing is published
set -eu
cd "$(dirname "$0")/.."
V=${1:-$(tr -d ' \r\n' < RELEASE_VERSION)}
OUT=${PREFLIGHT_OUT:-/tmp/wv-preflight}
ls fonts/*.otf >/dev/null 2>&1 || tools/fetch_fonts.sh
python3 -m unittest discover -s tests -q
rm -rf "$OUT"
python3 v2/build20.py "$OUT" "$V" tools/adas/data/cameras.bin > "$OUT.build.log" 2>&1 || { tail -30 "$OUT.build.log"; exit 1; }
[ -f "release-notes/v$V.md" ] || echo "preflight: note — release-notes/v$V.md is missing (the release gets a one-line note)"
sh v2/ci_tests.sh "$OUT"
echo "preflight: $V ok ($OUT/mini-hud-payload-V$V.zip)"
