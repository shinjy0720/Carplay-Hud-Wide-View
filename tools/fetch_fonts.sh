#!/bin/sh
# Pretendard (SIL OFL 1.1) Bold / ExtraBold into fonts/. Needs npm.
set -e
cd "$(dirname "$0")/.."
mkdir -p fonts && tmp=$(mktemp -d)
(cd "$tmp" && npm pack pretendard@1.3.9 --silent >/dev/null && tar xzf pretendard-1.3.9.tgz)
for w in Bold ExtraBold; do cp "$tmp/package/dist/public/static/Pretendard-$w.otf" fonts/; done
cp "$tmp/package/LICENSE" fonts/Pretendard-LICENSE.txt 2>/dev/null || true
rm -rf "$tmp"
echo "fonts/: $(ls fonts | tr '\n' ' ')"
