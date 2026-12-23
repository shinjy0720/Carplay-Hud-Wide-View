#!/usr/bin/env python3
"""Wide View 1.0.13/1.0.14 (12/21): the clusterhud service rebuilt from its pinned source so the MINI F5x HUD (option 6WA: the
service's family mini-f5x-hud, measured on the car, whatever the menu's car type) swaps: every picture whole into the junction view
surface not shown (0x13 / 0x14 in turn), then swapped in. Without it the MINI profile's fixed surface (0x13) keeps every picture on
the one shown, and a MINI 6WA car showed them half drawn (the unit shows 0x13 while its segments come in; car video 12/21, fixed
on that car with 1.0.13). 1.0.14: the profile's own CHS_QUIRK_BMP_SWAP (no switch to write, so one restart), bmp_swap 0 = the old
way. The version goes up so the installer replaces an older one already on the car (it replaces only an older one).

1.0.17 (12/23): the MINI digital cluster (6WB, family mini-digital) has the one surface 0x13, and the service emptied it (220 RemoveAll)
before every picture: the HUD went dark for about 0.1 s each time, and with the winter theme's falling snow (a new picture as fast as the
unit takes them) the whole picture blinked 4 times a second (car video 12/23). A C05 replaces the surface's whole picture by itself (the
service's own tester switch bmp_noclear, HMIEmu 12/11 on MINI digital), so that is this profile's default now: the clear only before the
first picture. bmp_noclear 0 = the old way. VERSION 0.5.20.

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


def sub(path, pairs):
    q = t + path
    x = open(q, encoding='utf-8').read()
    for a, b in pairs:
        assert x.count(a) == 1, 'chs_swap: %s: anchor %r' % (path, a[:60])
        x = x.replace(a, b)
    open(q, 'w', encoding='utf-8').write(x)


# 1.0.17: no clear before a picture on the MINI digital cluster once one is up
sub('/src/backend/backend.h', [
    ('#define CHS_QUIRK_BMP_SWAP         0x0800u',
     '#define CHS_QUIRK_BMP_NOCLEAR      0x1000u /* a picture replaces the one on its surface: no RemoveAll before it once one is up '
     '(MINI digital, car 12/23) */\n#define CHS_QUIRK_BMP_SWAP         0x0800u')])
sub('/src/profile/mini_digital.c', [
    ('CHS_QUIRK_KOMBI_NAV | CHS_QUIRK_FRAMES_EXCL,', 'CHS_QUIRK_KOMBI_NAV | CHS_QUIRK_FRAMES_EXCL | CHS_QUIRK_BMP_NOCLEAR,')])
sub('/src/backend/most_hudterm/most.c', [
    ("  if (c->pref_noclear) most_log(",
     "  if (w[0] == '0' && !w[1]) c->pref_noclear = 2; /* 0: always the clear */\n"
     "  if (c->pref_noclear == 1) most_log(")])
sub('/src/backend/most_hudterm/draw.c', [
    ('if (swap || ((c->pref_noclear || t->bs.flags || base) && t->bmp_shown[area])) {',
     'if (swap || ((c->pref_noclear == 1 || (!c->pref_noclear && (c->prof->quirks & CHS_QUIRK_BMP_NOCLEAR)) || t->bs.flags || base) &&\n'
     '               t->bmp_shown[area])) {')])
# 1.0.20 (12/24, the user: a MINI 6WB in the RPM gauge mode, the HUD now and then dark a moment while driving): with a new picture as fast
# as the unit takes them, a batch the unit did not answer in 3 s had its picture dropped with the queue and nothing sent it again, so
# the HUD stayed without it until a later picture got through. Now the dropped picture goes again at once from its compressed copy
# (as after a type change), and the app hears the area is free again.
sub('/src/backend/most_hudterm/term.c', [
    ("""    if (t->bs.active) { /* the rest of the queue is gone: a picture with holes is not finished */
      t->bs.active = 0;
      most_log(c, 1, "most: 82/%02x: picture dropped", t->inst);
    }
    return;""",
     """    if (t->bs.active) { /* the rest of the queue is gone: a picture with holes is not finished */
      t->bs.active = 0;
      /* Wide View (12/24): sent again at once from its compressed copy, not left off the HUD until a later picture */
      if (t->bs.len && t->bs.area < CHS_AREAS && t->bmp_shown[t->bs.area] && t->c05_high != C05H_FAILED && t->bs.again < 2) {
        t->bs.again++;
        t->bmp_redo = (uint8_t)(t->bs.area + 1);
        most_log(c, 1, "most: 82/%02x: picture dropped: sent again", t->inst);
      } else {
        most_log(c, 1, "most: 82/%02x: picture dropped", t->inst);
      }
      most_changed(c, CHS_CHG_PROBE);
    }
    return;""")])
open(t + '/VERSION', 'w').write('0.5.21\n')
print('[chs_swap] the MINI F5x HUD swaps by default (bmp_swap 0 = off), the MINI digital cluster takes pictures without a clear '
      '(bmp_noclear 0 = off), a dropped picture goes again, VERSION 0.5.21')
