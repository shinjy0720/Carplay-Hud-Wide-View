#!/usr/bin/env python3
"""Wide View 1.0.13 (test, 12/21): the clusterhud service rebuilt from its pinned source with one change, so the MINI F5x HUD can use
the swap (bmp_swap 1): every picture whole into the junction view surface not shown (0x13 / 0x14 in turn), then swapped in. Without
it the MINI profile's fixed surface (0x13) keeps every picture on the one shown, and a MINI 6WA car showed them half drawn (the unit
shows 0x13 while its segments come in; car video 12/21). The switch itself is written by the HMI only on a MINI 6WA (hud_rx.inc).
The version goes to 0.5.18 so the installer replaces a 0.5.17 already on the car (it replaces only an older one).

    python3 v2/chs_swap.py <clusterhud tree>
"""
import sys

t = sys.argv[1]
p = t + '/src/backend/most_hudterm/draw.c'
s = open(p, encoding='utf-8').read()
old = '  if (!t->names.jv[0] || !t->names.jv[1] || (b && b->surface)) return 0;'
new = ('  /* Wide View (shinjy0720, 12/21): a profile with a fixed surface (the MINI F5x HUD\'s 0x13) takes the swap too when the switch\n'
       '   * asks for it (bmp_swap 1): a MINI 6WA car showed pictures half drawn, the unit shows 0x13 while its segments come in */\n'
       '  if (!t->names.jv[0] || !t->names.jv[1] || (b && b->surface && c->pref_swap != 1)) return 0;')
assert s.count(old) == 1, 'chs_swap: anchor'
open(p, 'w', encoding='utf-8').write(s.replace(old, new))
open(t + '/VERSION', 'w').write('0.5.18\n')
print('[chs_swap] bmp_swap 1 allowed on fixed surfaces, VERSION 0.5.18')
