#!/bin/sh
# Coded size of a picture as the F54 HUD takes it, with upstream's tools/hud_c05.py
# (st1ng/nbtevo-carplay-advanced, PolyForm Noncommercial; not copied here).
#   UPSTREAM=../nbtevo-carplay-advanced tools/c05_size.sh docs/images/sc1.png [colours]
set -e
: "${UPSTREAM:?set UPSTREAM to a checkout of st1ng/nbtevo-carplay-advanced}"
pic=$1; col=${2:-32}
for seg in 2002 438; do
  printf 'seg %-4s ' "$seg"; python3 "$UPSTREAM/tools/hud_c05.py" stats "$pic" --f54 --colours "$col" --seg "$seg" | tail -1
done
