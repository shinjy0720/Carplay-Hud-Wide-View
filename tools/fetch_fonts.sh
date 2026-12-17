#!/bin/sh
# Pretendard (SIL OFL 1.1) Bold / ExtraBold and Yellowtail (SIL OFL 1.1) into fonts/. Needs npm.
set -e
cd "$(dirname "$0")/.."
mkdir -p fonts && tmp=$(mktemp -d)
(cd "$tmp" && npm pack pretendard@1.3.9 --silent >/dev/null && tar xzf pretendard-1.3.9.tgz)
for w in Bold ExtraBold; do cp "$tmp/package/dist/public/static/Pretendard-$w.otf" fonts/; done
cp "$tmp/package/LICENSE" fonts/Pretendard-LICENSE.txt 2>/dev/null || true
# 0.2.0-beta.42: Yellowtail (SIL OFL 1.1, Astigmatic) for the driving mode's word on the divider (gen_assets.py MODE_WORDS)
mkdir -p "$tmp/yt" && (cd "$tmp/yt" && npm pack @fontsource/yellowtail@5.3.1 --silent >/dev/null && tar xzf fontsource-yellowtail-5.3.1.tgz)
cp "$tmp/yt/package/files/yellowtail-latin-400-normal.woff" fonts/Yellowtail-Regular.woff
cp "$tmp/yt/package/LICENSE" fonts/Yellowtail-LICENSE.txt 2>/dev/null || true
rm -rf "$tmp"
echo "fonts/: $(ls fonts | tr '\n' ' ')"
