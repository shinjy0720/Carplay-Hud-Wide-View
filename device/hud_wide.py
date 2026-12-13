#!/usr/bin/env python3
"""Wide View into the MINI custom plugin's patched source (run after the whole MINI custom patch chain).

    python3 device/hud_wide.py <nbtevo-carplay-advanced root>

Copies device/wideview.h and device/wideview_assets.h into src/ and hooks hud.h:
  * showRound: the round's guidance goes to wideRound (one picture in the junction view 0x13); hud.h's own picture is not drawn
  * drawClear: the junction view cleared and frame 1 given back first (also from libcpprobe's left-over clear)
  * the worker: the maneuver's own road kept before composeStreet; the BMW navigation's turn gives the frame back
Every anchor must be found exactly once, else nothing is written.
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

EDITS = [
    ("void showRound(const Guide &gIn) {\n",
     '#include "wideview.h"  // CarPlay HUD Wide View\n'
     "void showRound(const Guide &gIn) {\n"
     "  if (wideRound(gIn))  // Wide View: the whole guidance as one picture in the junction view\n"
     "    return;\n"),
    ("void drawClear() {  // the state the BMW navigation leaves the terminal in at the end of a route\n",
     "void wideClear(bool force = false);  // wideview.h\n"
     "void drawClear() {  // the state the BMW navigation leaves the terminal in at the end of a route\n"
     "  wideClear(true);  // Wide View: the junction view cleared, frame 1 back (also in a new process: the probe's clear)\n"),
    ("    bool got = g_enabled && readGuide(g);\n    if (got)\n      composeStreet(g);",
     "    bool got = g_enabled && readGuide(g);\n"
     "    if (got) {\n"
     "      for (unsigned i = 0; i < sizeof g_wideRoad; i++)  // Wide View: the road before composeStreet's prefixes\n"
     "        g_wideRoad[i] = i < sizeof g.road ? g.road[i] : 0;\n"
     "      g_wideRoad[sizeof g_wideRoad - 1] = 0;\n"
     "    }\n"
     "    if (got)\n      composeStreet(g);"),
    ("      navLogged = true;\n      if (g_shown) {\n",
     "      navLogged = true;\n      if (g_shown) {\n        wideClear();  // Wide View: the frame back to the BMW navigation\n"),
]


def main():
    root = sys.argv[1]
    src = os.path.join(root, 'src')
    p = os.path.join(src, 'hud.h')
    s = open(p, encoding='utf-8').read()
    for a, b in EDITS:
        n = s.count(a)
        if n != 1:
            raise SystemExit('[hud_wide] anchor found %d times: %r' % (n, a[:70]))
        s = s.replace(a, b)
    for need in ('int (*g_song)(char *, char *, unsigned, unsigned *) = 0;', 'void songTidy(const char *in, char *o, u32 cap)',
                 'bool g_optAddr = true, g_optCompass = true, g_optSong = true;'):
        if s.count(need) != 1:  # wideview.h's song line uses hud_offnavi's song (rghook.c) and the car menu's song option
            raise SystemExit('[hud_wide] hud_offnavi song not found: %r' % need[:60])
    for f in ('wideview.h', 'wideview_assets.h'):
        shutil.copy(os.path.join(HERE, f), os.path.join(src, f))
    open(p, 'w', encoding='utf-8').write(s)
    print('[hud_wide] applied: showRound -> wideRound, drawClear -> wideClear, road kept, nav yield, song line')


if __name__ == '__main__':
    main()
