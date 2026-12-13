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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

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
    ("    const char *song = songStep();  // MINI: hud_offnavi — 곡이 바뀌면 길 이름 칸에 5초\n    if (!have) {\n",
     "    const char *song = songStep();  // MINI: hud_offnavi — 곡이 바뀌면 길 이름 칸에 5초\n"
     "    if (!have && g_enabled) {  // Wide View: no route: the free-driving picture (camera / section, road, song)\n"
     "      wideFree();\n"
     "      continue;\n"
     "    }\n"
     "    if (!have) {\n"),
    ("      navLogged = true;\n      if (g_shown) {\n",
     "      navLogged = true;\n      if (g_shown) {\n        wideClear();  // Wide View: the frame back to the BMW navigation\n"),
]


# album art (rghook.c, librghook-most / -both only): the now-playing artwork JPEG from the iAP2 file transfer session
RG_EDITS = [
    ("        for (u32 q = 9 + 10; q + 3 <= ln - 1; q += 3)\n"
     "          if (pk[q + 1] == 0 && ctl_sess < 0)\n"
     "            ctl_sess = pk[q];\n"
     "        char b[64];\n"
     "        snprintf(b, sizeof b, \"link SYN, control session %d\\n\", ctl_sess);",
     "        for (u32 q = 9 + 10; q + 3 <= ln - 1; q += 3)\n"
     "          if (pk[q + 1] == 0 && ctl_sess < 0)\n"
     "            ctl_sess = pk[q];\n"
     "#ifdef RGHOOK_MOST\n"
     "        wa_syn(pk, ln);  /* Wide View: the file transfer session (album art) */\n"
     "#endif\n"
     "        char b[64];\n"
     "        snprintf(b, sizeof b, \"link SYN, control session %d\\n\", ctl_sess);"),
    ("        } else if (id2 == 12) {\n"
     "          cpstr(np.artist, sizeof np.artist, g + j + 4, l2 - 4);\n"
     "          got = 1;\n"
     "        }",
     "        } else if (id2 == 12) {\n"
     "          cpstr(np.artist, sizeof np.artist, g + j + 4, l2 - 4);\n"
     "          got = 1;\n"
     "        } else if (id2 == 26 && l2 >= 5) {  /* Wide View: MediaItemArtworkFileTransferIdentifier */\n"
     "          np_art_id = g[j + 4];\n"
     "          np_art_seen = 1;\n"
     "        }"),
    ("static void on_np(const u8 *p, u32 n) {",
     "static u32 np_art_id, np_art_seen;  /* Wide View: the artwork's file transfer id in the last NowPlayingUpdate */\n"
     "static void on_np(const u8 *p, u32 n) {"),
    ("    else if (mid == 0x5001 && ml > 6)  /* MINI: hud_offnavi — 지금 나오는 곡 */\n"
     "      on_np(pkt_buf + 6, ml - 6);\n"
     "  }",
     "    else if (mid == 0x5001 && ml > 6)  /* MINI: hud_offnavi — 지금 나오는 곡 */\n"
     "      on_np(pkt_buf + 6, ml - 6);\n"
     "  }\n"
     "#ifdef RGHOOK_MOST\n"
     "  else if (!pkt_ctl && wa_sess >= 0 && (int)hdr[7] == wa_sess && !(hdr[4] & SYN) && pkt_buf_len >= 3)\n"
     "    wa_datagram(hdr[5], pkt_buf, pkt_buf_len - 1);  /* Wide View: album art (the last byte is the checksum) */\n"
     "#endif"),
    ("/* ---------------- link layer ---------------- */",
     "#ifdef RGHOOK_MOST\nstatic void wa_syn(const u8 *pk, u32 ln);  /* Wide View: album art (wvart_hook.h) */\n#endif\n"
     "/* ---------------- link layer ---------------- */"),
    ("static void packet_done(void) {",
     "#ifdef RGHOOK_MOST\n#include \"wvart_hook.h\"  /* Wide View: album art */\n#endif\n"
     "static void packet_done(void) {"),
]
RGHUD_EDITS = [
    ('extern "C" int rg_song(char *title, char *artist, unsigned cap, unsigned *seq);',
     'extern "C" int rg_song(char *title, char *artist, unsigned cap, unsigned *seq);\n'
     'extern "C" int rg_art(unsigned char *rgb, unsigned n, unsigned *seq);  // Wide View: album art (rghook.c)'),
    ("  hud::g_song = rg_song;", "  hud::g_song = rg_song;\n  hud::g_art = rg_art;  // Wide View: album art (rghook.c)"),
]


def patch(path, edits, tag):
    s = open(path, encoding='utf-8').read()
    for a, b in edits:
        n = s.count(a)
        if n != 1:
            raise SystemExit('[hud_wide] %s: anchor found %d times: %r' % (tag, n, a[:70]))
        s = s.replace(a, b)
    open(path, 'w', encoding='utf-8').write(s)


WIDE_OPT = r'''// Wide View: the menu's car type and "CarPlay directions in HUD" applied within 5 s (no restart): read with the other options
void wideOptRead() {
  static int lastG = -1;
  int g = readSwitch("hud_guidance", 0, 0) ? 1 : 0;
  if (lastG >= 0 && g != lastG) {  // only a change: installs without the file keep drawing
    g_enabled = g;
    if (!g)
      wideClear(true);
    if (g_log)
      g_log(g ? "CarPlayMenu: HUD: wide view: CarPlay directions in HUD on (menu)" : "CarPlayMenu: HUD: wide view: CarPlay directions in HUD off (menu)");
  }
  lastG = g;
  static char lastCar[12];
  static bool init;
  char w[12];
  readWord("hud_car", w, sizeof w);
  bool same = true;
  for (u32 i = 0; i < sizeof w; i++) {
    if (w[i] != lastCar[i]) {
      same = false;
      break;
    }
    if (!w[i])
      break;
  }
  if (!same) {
    for (u32 i = 0; i < sizeof w; i++)
      lastCar[i] = w[i];
    if (init) {  // the car type changed in the menu: choose the boxes / terminal again, the picture from the start
      wideClear(true);
      chooseBox();
      if (g_log)
        g_log("CarPlayMenu: HUD: wide view: car type changed in the menu, applied");
    }
  }
  init = true;
}
'''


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
    for need in ('int (*g_song)(char *, char *, unsigned, unsigned *) = 0;',
                 'bool g_optAddr = true, g_optCompass = true, g_optSong = true;'):
        if s.count(need) != 1:  # wideview.h's song line uses hud_offnavi's song (rghook.c) and the car menu's song option
            raise SystemExit('[hud_wide] hud_offnavi song not found: %r' % need[:60])
    s = s.replace('int (*g_song)(char *, char *, unsigned, unsigned *) = 0;',
                  'int (*g_song)(char *, char *, unsigned, unsigned *) = 0;\n'
                  'int (*g_art)(unsigned char *, unsigned, unsigned *) = 0;  // Wide View: album art (rghook.c rg_art), -most only')
    for f in ('wideview.h', 'wideview_assets.h', 'wvart.h', 'wvart_hook.h'):
        shutil.copy(os.path.join(HERE, f), os.path.join(src, f))
    os.makedirs(os.path.join(src, 'third_party'), exist_ok=True)
    for f in ('picojpeg.c', 'picojpeg.h'):
        shutil.copy(os.path.join(HERE, 'third_party', f), os.path.join(src, 'third_party', f))
    open(p, 'w', encoding='utf-8').write(s)
    s = open(p, encoding='utf-8').read()
    for a, b in (('    bool f = !readSwitch("hud_fast_off", 0, 0);', '    bool f = true;  // Wide View: reduce latency always (not in its menu)'),
                 ('void offOptRead() {\n  viewOptRead();', WIDE_OPT + 'void offOptRead() {\n  viewOptRead();\n  wideOptRead();')):
        if s.count(a) != 1:
            raise SystemExit('[hud_wide] hud.h: anchor found %d times: %r' % (s.count(a), a[:60]))
        s = s.replace(a, b)
    open(p, 'w', encoding='utf-8').write(s)
    patch(os.path.join(src, 'rghook.c'), RG_EDITS, 'rghook.c')
    import menu_wide
    menu_wide.apply(root)
    patch(os.path.join(src, 'rghud.cpp'), RGHUD_EDITS, 'rghud.cpp')
    print('[hud_wide] applied: showRound -> wideRound, drawClear -> wideClear, road kept, nav yield, song line, album art, free driving, menu')


if __name__ == '__main__':
    main()
