#!/usr/bin/env python3
"""Wide View 1.0.13/1.0.14 (12/21): the clusterhud service rebuilt from its pinned source so the MINI F5x HUD (option 6WA: the
service's family mini-f5x-hud, measured on the car, whatever the menu's car type) swaps: every picture whole into the junction view
surface not shown (0x13 / 0x14 in turn), then swapped in. Without it the MINI profile's fixed surface (0x13) keeps every picture on
the one shown, and a MINI 6WA car showed them half drawn (the unit shows 0x13 while its segments come in; car video 12/21, fixed
on that car with 1.0.13). 1.0.14: the profile's own CHS_QUIRK_BMP_SWAP (no switch to write, so one restart), bmp_swap 0 = the old
way. The version goes up (0.5.19) so the installer replaces an older one already on the car (it replaces only an older one).

    python3 v2/chs_swap.py <clusterhud tree>
"""
import sys

t = sys.argv[1]
p = t + '/src/backend/most_hudterm/draw.c'
s = open(p, encoding='utf-8').read()
old = '  if (!t->names.jv[0] || !t->names.jv[1] || (b && b->surface)) return 0;'
new = ('  if (!t->names.jv[0] || !t->names.jv[1]) return 0;\n'
       '  /* Wide View (shinjy0720, 12/21): a profile with a fixed surface (the MINI F5x HUD\'s 0x13) takes the swap too, by its own\n'
       '   * CHS_QUIRK_BMP_SWAP or the switch bmp_swap 1: a MINI 6WA car showed pictures half drawn (the unit shows 0x13 while its\n'
       '   * segments come in), whole on the hidden surface and swapped in they did not (car 12/21) */\n'
       '  if (b && b->surface && c->pref_swap != 1 && !(c->pref_swap < 0 && c->prof && (c->prof->quirks & CHS_QUIRK_BMP_SWAP))) return 0;')
assert s.count(old) == 1, 'chs_swap: anchor'
open(p, 'w', encoding='utf-8').write(s.replace(old, new))
p = t + '/src/profile/mini_f5x_hud.c'
s = open(p, encoding='utf-8').read()
old = '  .quirks = CHS_QUIRK_NO_BAR, /* Distance bar: accepted but shows nothing */'
assert s.count(old) == 1, 'chs_swap: profile anchor'
open(p, 'w', encoding='utf-8').write(s.replace(old, '  .quirks = CHS_QUIRK_NO_BAR | CHS_QUIRK_BMP_SWAP, /* Distance bar: accepted but shows nothing; pictures '
                                                  'whole on the hidden surface, then swapped (Wide View, car 12/21) */'))
open(t + '/VERSION', 'w').write('0.5.19\n')
print('[chs_swap] the MINI F5x HUD swaps by default (bmp_swap 0 = off), VERSION 0.5.19')
