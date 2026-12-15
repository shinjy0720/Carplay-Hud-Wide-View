#!/usr/bin/env python3
"""Wide View on st1ng/nbtevo-carplay-advanced 2.0 (2.0.0-beta.13): patch an unpacked source tree in place.

    python3 v2/patch20.py <upstream root>        (the folder with build.sh)

All or nothing: every edit's anchor must match exactly once, else nothing is written.
  rghook.c  the arrival-time text (0x5201 field 6), the song (NowPlayingUpdate 0x5001, as the 1.6 MINI patch hud_offnavi), rg_wide_get
            (next maneuver, arrival time, remaining distance, song), and the clusterhud worker started with the session (the no-route
            picture needs no route message first)
  rgchs.c   the worker hands every event to rgw_event, calls rgw_step every cycle, leaves the HUD's GUIDANCE drawing to Wide View
            while it holds the HUD, and takes the picture down at the end
  build.sh  v2/rgwide.cpp (the 2.0 glue) and device/wideview.h (the renderer) linked into librghook-chs.so
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEVICE = os.path.join(HERE, '..', 'device')


def edited(text, edits, tag):
    for old, new in edits:
        n = text.count(old)
        if n != 1:
            raise SystemExit('[patch20] %s: anchor found %d times (must be 1): %r' % (tag, n, old[:70]))
        text = text.replace(old, new)
    return text


RG = [
    ("  char road[128], dest[128], dist_s[32], rem_s[32], src[64];\n",
     "  char road[128], dest[128], dist_s[32], rem_s[32], src[64];\n"
     "  char eta_s[40]; /* Wide View: the iPhone's arrival time text (0x5201 field 6) */\n"),
    ("        case 5:\n          st.eta = uint_be(d, dn);\n          break;\n",
     "        case 5:\n          st.eta = uint_be(d, dn);\n          break;\n"
     "        case 6: /* Wide View: the arrival time as the iPhone words it */\n"
     "          cpstr(st.eta_s, sizeof st.eta_s, d, dn);\n          break;\n"),
    ("static void packet_done(void) {",
     r'''/* Wide View: the song now (NowPlayingUpdate 0x5001; the 1.6 MINI patch hud_offnavi, after PirouetteFlip CPA_own 1.9 on_np).
   Parameter 0 the MediaItem attributes: 1 title, 12 artist (UTF-8). Only what changed comes: the last values stay. seq counts the
   changes after the first song of the session. */
static struct {
  char title[128], artist[128];
  char ktitle[128], kartist[128];
  u32 seq, known;
} np;
static void np_copy(char *d, u32 cap, const char *s) {
  u32 i = 0;
  for (; s[i] && i + 1 < cap; i++)
    d[i] = s[i];
  d[i] = 0;
}
static void on_np(const u8 *p, u32 n) {
  int got = 0;
  st_lock();
  for (u32 i = 0; i + 4 <= n;) {
    u32 ln = be16(p + i), id = be16(p + i + 2);
    if (ln < 4 || i + ln > n)
      break;
    if (id == 0) {
      const u8 *g = p + i + 4;
      u32 gn = ln - 4;
      for (u32 j = 0; j + 4 <= gn;) {
        u32 l2 = be16(g + j), id2 = be16(g + j + 2);
        if (l2 < 4 || j + l2 > gn)
          break;
        if (id2 == 1) {
          cpstr(np.title, sizeof np.title, g + j + 4, l2 - 4);
          got = 1;
        } else if (id2 == 12) {
          cpstr(np.artist, sizeof np.artist, g + j + 4, l2 - 4);
          got = 1;
        }
        j += l2;
      }
    }
    i += ln;
  }
  int changed = 0, first = 0;
  if (got && np.title[0]) {
    int same = 1;
    for (u32 k = 0; same && k < sizeof np.title; k++) {
      if (np.title[k] != np.ktitle[k])
        same = 0;
      if (!np.title[k])
        break;
    }
    for (u32 k = 0; same && k < sizeof np.artist; k++) {
      if (np.artist[k] != np.kartist[k])
        same = 0;
      if (!np.artist[k])
        break;
    }
    if (!same) {
      np_copy(np.ktitle, sizeof np.ktitle, np.title);
      np_copy(np.kartist, sizeof np.kartist, np.artist);
      if (np.known)
        np.seq++, changed = 1;
      else
        first = 1;
      np.known = 1;
    }
  }
  st_unlock();
  if (changed || first) {
    char b[320];
    snprintf(b, sizeof b, "wide view: song %s: \"%s\" by \"%s\"\n", first ? "at the start" : "changed", np.ktitle, np.kartist);
    log_text(b);
  }
}
static void packet_done(void) {'''),
    ("    else if ((mid == 0x5201 || mid == 0x5202 || mid == 0x5204) && ml >= 6)\n      on_rg(mid, pkt_buf + 6, ml - 6);\n",
     "    else if ((mid == 0x5201 || mid == 0x5202 || mid == 0x5204) && ml >= 6)\n      on_rg(mid, pkt_buf + 6, ml - 6);\n"
     "    else if (mid == 0x5001 && ml > 6) /* Wide View: the song */\n      on_np(pkt_buf + 6, ml - 6);\n"),
    ("  accepted = ident_ok && auth_ok;\n",
     "  accepted = ident_ok && auth_ok;\n"
     "#ifdef RGHOOK_CHS\n"
     "  if (accepted && rgw_on()) /* Wide View: the worker from the session's start (the no-route picture needs no route message) */\n"
     "    rgc_kick();\n"
     "#endif\n"),
    ('#include "rgview.h"\n', '#include "rgview.h"\n#ifdef RGHOOK_CHS\n#include "rgwide.h" /* Wide View */\n#endif\n'),
    ("int rg_file_read(const char *path, char *buf, unsigned cap) {",
     r'''#ifdef RGHOOK_CHS
/* Wide View (rgwide.h): the maneuver after the current one, the iPhone's arrival time and remaining distance, the song */
int rg_wide_get(struct rg_wide *w) {
  init();
  memset(w, 0, sizeof *w);
  st_lock();
  int have = st.has_cur;
  if (have) {
    char ds[32];
    u32 dist, cur = cur_view(&dist, ds, sizeof ds); /* the start marker skipped: then the iPhone's "next" is the one shown */
    if (st.has_next && st.next_idx != cur) {
      const struct rgs_man *N = man_get(st.next_idx);
      if (N->used) {
        w->has_next = 1;
        w->next_type = N->type;
        w->next_side = N->side;
        w->next_angle = N->exit_angle;
        w->next_step = N->dist;
        copy_z(w->next_road, sizeof w->next_road, N->road);
      }
    }
    copy_z(w->eta_s, sizeof w->eta_s, st.eta_s);
    copy_z(w->rem_s, sizeof w->rem_s, st.rem_s);
  }
  copy_z(w->title, sizeof w->title, np.ktitle);
  copy_z(w->artist, sizeof w->artist, np.kartist);
  w->song_seq = np.seq;
  w->song_known = np.known;
  st_unlock();
  return have;
}
#endif
int rg_file_read(const char *path, char *buf, unsigned cap) {'''),
]

CHS = [
    ('#include "rgchsdraw.h"\n', '#include "rgchsdraw.h"\n#include "rgwide.h" /* Wide View: the HUD as one picture (v2/rgwide.cpp) */\n'),
    ("      if (n > 0) {\n        rgc_events++;\n",
     "      if (n > 0) {\n        rgc_events++;\n        rgw_event(&ev); /* Wide View */\n"),
    ("      for (d = 0; d < CHS_DISPLAYS; d++)\n        rgc_draw(d, &L, now);\n",
     "      for (d = 0; d < CHS_DISPLAYS; d++)\n"
     "        if (!(d == CHS_DISPLAY_HUD && rgw_owns_hud())) /* Wide View holds the HUD: its picture, not this drawing */\n"
     "          rgc_draw(d, &L, now);\n"),
    ("    rgc_summary(now, &v, have, caps_ok, &caps, sent_active, nosvc);\n",
     "    rgw_step(rgc_c, caps_ok ? &caps : 0, &v, have, show || keep, now); /* Wide View: route or no-route picture */\n"
     "    rgc_summary(now, &v, have, caps_ok, &caps, sent_active, nosvc);\n"),
    ("static void rgc_finish(int sent_active) {\n  if (rgc_c) {\n",
     "static void rgc_finish(int sent_active) {\n  if (rgc_c) {\n    rgw_remove(rgc_c); /* Wide View: the picture down, the guidance frame back */\n"),
]

BUILD = [
    ('  $CC "${CF[@]}" -fvisibility=hidden -DRGHOOK_CHS -I$CHS/include -Isrc -c src/rgchsdraw.cpp -o out/chs/rgchsdraw.o\n',
     '  $CC "${CF[@]}" -fvisibility=hidden -DRGHOOK_CHS -I$CHS/include -Isrc -c src/rgchsdraw.cpp -o out/chs/rgchsdraw.o\n'
     '  # Wide View (Carplay-Hud-Wide-View v2/): the HUD as one 248 x 116 picture, through chs_bitmap\n'
     '  $CC "${CF[@]}" -fvisibility=hidden -DRGHOOK_CHS -I$CHS/include -Isrc -c src/rgwide.cpp -o out/chs/rgwide.o\n'),
    ('out/rghook-chs.o out/chs/rgchs.o out/chs/rgchsdraw.o "${CHS_O[@]}"',
     'out/rghook-chs.o out/chs/rgchs.o out/chs/rgchsdraw.o out/chs/rgwide.o "${CHS_O[@]}"'),
]


def main():
    root = sys.argv[1]
    src = os.path.join(root, 'src')
    rd = lambda p: open(p, encoding='utf-8').read()
    out = {
        os.path.join(src, 'rghook.c'): edited(rd(os.path.join(src, 'rghook.c')), RG, 'rghook.c'),
        os.path.join(src, 'rgchs.c'): edited(rd(os.path.join(src, 'rgchs.c')), CHS, 'rgchs.c'),
        os.path.join(root, 'build.sh'): edited(rd(os.path.join(root, 'build.sh')), BUILD, 'build.sh'),
    }
    for p, t in out.items():
        with open(p, 'w', encoding='utf-8') as f:
            f.write(t)
    for f in ('rgwide.cpp', 'rgwide.h'):
        shutil.copy(os.path.join(HERE, f), os.path.join(src, f))
    for f in ('wideview.h', 'wideview_assets.h'):
        shutil.copy(os.path.join(DEVICE, f), os.path.join(src, f))
    print('[patch20] Wide View applied to %s (rghook.c, rgchs.c, build.sh; rgwide.cpp, wideview.h)' % root)


if __name__ == '__main__':
    main()
