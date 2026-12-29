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
     "        case 6: { /* Wide View: field 6 is TimeRemainingToDestination, a number on a Korean iPhone (car 12/16: the arrival\n"
     "                     time blank), so only a printable, NUL-ended text is kept; else rgwide.cpp makes HH:MM from field 5 */\n"
     "          int ok = dn > 1 && d[dn - 1] == 0;\n"
     "          for (u32 q = 0; ok && q + 1 < dn; q++)\n"
     "            if (d[q] < 0x20)\n"
     "              ok = 0;\n"
     "          if (ok)\n"
     "            cpstr(st.eta_s, sizeof st.eta_s, d, dn);\n"
     "          break;\n"
     "        }\n"),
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
    w->eta = st.eta;
    w->rem_units = st.rem_units;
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
] + [
    # 1.0.15 (the user 12/22: KakaoNavi guidance started on the phone before the ignition never reached the HUD; started after the
    # CarPlay connection it did; 1.6 showed both). (a) the session in the log without debug_log: when the request went out, the first
    # route message (or none), the claim and the watcher, a route message that was not handed on. (b) no route message 10 s after
    # StartRouteGuidanceUpdates: the request once more (on the next incoming control packet, not between a driver packet's pieces).
    ("static void on_rg(u32 mid, const u8 *p, u32 n) {\n  if (session_claimed)\n    rg_watch_once();\n",
     "#ifndef WV_REASK_MS\n#define WV_REASK_MS 10000u /* Wide View 1.0.15: no route message this long after the request: asked once more */\n#endif\n"
     "static u32 wv_rg_n, wv_inj_ms, wv_reinj; /* Wide View 1.0.15, per link: route messages, when the request went out, asked again (1 now, 2 done) */\n"
     "static void on_rg(u32 mid, const u8 *p, u32 n) {\n"
     "  if (!wv_rg_n++) {\n"
     "    char b[200];\n"
     "    snprintf(b, sizeof b, \"RG first route message %04x, %u ms after the request (pid %d, claimed %d, watcher %d, asked again %u)\\n\", mid,\n"
     "             wv_inj_ms ? (unsigned)(rg_now_ms() - wv_inj_ms) : 0u, (int)getpid(), session_claimed, (int)watch_state, wv_reinj);\n"
     "    log_text(b);\n"
     "  }\n"
     "  if (session_claimed)\n    rg_watch_once();\n"),
    ("static void kick(void) {\n  if (!session_claimed || __atomic_load_n(&watch_state, __ATOMIC_ACQUIRE) != 2)\n    return;\n",
     "static void kick(void) {\n  if (!session_claimed || __atomic_load_n(&watch_state, __ATOMIC_ACQUIRE) != 2) {\n"
     "    static int told; /* Wide View 1.0.15: once a process */\n"
     "    if (!told) {\n      char b[120];\n      told = 1;\n"
     "      snprintf(b, sizeof b, \"RG route message not handed on: claimed %d, watcher %d (pid %d)\\n\", session_claimed, (int)watch_state, (int)getpid());\n"
     "      log_text(b);\n    }\n    return;\n  }\n"),
    ("  /* Never retry a failed claim on a later message: an older session could steal a newer owner's alias. */\n  session_claimed = 1;\n",
     "  /* Never retry a failed claim on a later message: an older session could steal a newer owner's alias. */\n  session_claimed = 1;\n"
     "  { /* Wide View 1.0.15 */\n    char b[80];\n    snprintf(b, sizeof b, \"RG route file claimed by pid %d\\n\", (int)getpid());\n    log_text(b);\n  }\n"),
    ("  injected = 1;\n  char b[96];\n",
     "  injected = 1;\n  wv_inj_ms = rg_now_ms(); /* Wide View 1.0.15 */\n"
     "  if (wv_reinj == 1) /* this is the second request of the link */\n    wv_reinj = 2;\n"
     "  else /* a new link (SYN): its own first message and its own second request */\n    wv_rg_n = 0, wv_reinj = 0;\n"
     "  char b[96];\n"),
    ("  if (accepted && !injected) {\n    lock();\n",
     "  if (accepted && injected && !wv_rg_n && !wv_reinj && wv_inj_ms && rg_now_ms() - wv_inj_ms >= WV_REASK_MS) { /* Wide View 1.0.15 */\n"
     "    lock();\n"
     "    if (!out_left && !out_hold_len) {\n"
     "      wv_reinj = 1;\n"
     "      log_text(\"RG no route message 10 s after the request: asking the iPhone once more\\n\");\n"
     "      inject_start();\n"
     "    }\n"
     "    unlock();\n"
     "  }\n"
     "  if (accepted && !injected) {\n    lock();\n"),
] + [
    # 1.0.27 (the user 12/24: guidance started on the phone before the ignition: TMAP shows, KakaoNavi and Naver Map stay on the
    # no-route picture). 1.0.15 asks again only when no route message comes at all; these apps seem to send the route's state
    # (active, current maneuver n) but not maneuver n itself. Route active with a current maneuver never received for 10 s: the
    # updates stopped (StopRouteGuidanceUpdates 0x5203) and started again (0x5200), so the app sends its maneuvers from the start.
    # Once a link; logged.
    ("static void inject_start(void) {\n",
     "#ifndef WV_STOPSTART\n#define WV_STOPSTART 0 /* Wide View 1.1.42: Stop+Start re-asks off by default. KakaoNavi / Naver Map flap route_state to 0 early as a matter of course; 1.0.27 / 1.1.37 / 1.1.40 read that as a route end and the StopRouteGuidanceUpdates then killed the live route (TMAP, steadier, slipped through; the old 1.6 line, which never stops, always worked). With 0, inject_stop is a no-op, so those re-asks send Start only. Set 1 to restore the Stop. */\n#endif\n"
     "#if WV_STOPSTART\n#define WV_RA \"stopping and starting\"\n#else\n#define WV_RA \"starting (no stop)\" /* 1.1.45: the log says what is sent */\n#endif\n"
     "static void inject_stop(void) { /* Wide View 1.0.27: StopRouteGuidanceUpdates, the same link packet as inject_start's */\n"
     "  if (!WV_STOPSTART) return; /* Wide View 1.1.42: off by default (see WV_STOPSTART) */\n"
     "  u8 m[32], pk[48];\n"
     "  u32 k = 6;\n"
     "  k += tlv16(m + k, 0, RG_COMP_ID);\n"
     "  m[0] = 0x40;\n  m[1] = 0x40;\n  wbe16(m + 2, k);\n  wbe16(m + 4, 0x5203);\n"
     "  pk[0] = 0xff;\n  pk[1] = 0x5a;\n  pk[4] = ACK;\n  pk[5] = (u8)(last_out_seq + 1);\n  pk[6] = (u8)last_in_seq;\n  pk[7] = (u8)ctl_sess;\n"
     "  memcpy(pk + 9, m, k);\n  fix_packet(pk, 9 + k + 1);\n  r_write(transport_fd, pk, 9 + k + 1);\n"
     "  last_out_seq = (last_out_seq + 1) & 0xff;\n  delta = (delta + 1) & 0xff;\n"
     "  log_text(\"inject StopRouteGuidanceUpdates\\n\");\n"
     "}\n"
     "static void inject_start(void) {\n"),
    ("static u32 wv_rg_n, wv_inj_ms, wv_reinj; /* Wide View 1.0.15,",
     "static volatile u32 wv_noman_ms, wv_mreask; /* Wide View 1.0.27: since when the route is active without its current maneuver; restarted (per link) */\n"
     "static u32 wv_rg_n, wv_inj_ms, wv_reinj; /* Wide View 1.0.15,"),
    ("  lanes_track();\n  publish();\n}\n",
     "  lanes_track();\n  publish();\n"
     "  if (st.route_state == 1 && st.has_cur && !man_get(st.cur_idx)->used) { /* Wide View 1.0.27 */\n"
     "    if (!wv_noman_ms)\n      wv_noman_ms = rg_now_ms() | 1;\n"
     "  } else\n    wv_noman_ms = 0;\n"
     "}\n"),
    ("    wv_rg_n = 0, wv_reinj = 0;\n",
     "    wv_rg_n = 0, wv_reinj = 0, wv_noman_ms = 0, wv_mreask = 0;\n"),
    ("  if (accepted && !injected) {\n    lock();\n    if (!out_left && !out_hold_len) /* not between",
     "  if (accepted && injected && !wv_mreask && wv_noman_ms && rg_now_ms() - wv_noman_ms >= WV_REASK_MS) { /* Wide View 1.0.27 */\n"
     "    lock();\n"
     "    if (!out_left && !out_hold_len) {\n"
     "      char b[120];\n"
     "      wv_mreask = 1;\n"
     "      snprintf(b, sizeof b, \"RG route active 10 s without maneuver %u: \" WV_RA \" the updates\\n\", st.cur_idx);\n"
     "      log_text(b);\n"
     "      inject_stop();\n"
     "      wv_reinj = 1; /* inject_start then counts it as this link's second request, not a new link */\n"
     "      inject_start();\n"
     "      wv_noman_ms = 0;\n"
     "    }\n"
     "    unlock();\n"
     "  }\n"
     "  if (accepted && !injected) {\n    lock();\n    if (!out_left && !out_hold_len) /* not between"),
] + [
    # 1.1.37 (a tester 12/28, KakaoNavi guiding on the phone before CarPlay connected; KakaoNavi went on guiding on the CarPlay screen but
    # the HUD stayed on the no-route picture): the iPhone sent the route active for 4 s, then no route, and nothing more for the rest of
    # the drive (13 updates in all). The route ended within 30 s of the link's first route message and still no route 5 s on: the
    # updates stopped (0x5203) and started again (0x5200), so an app that started its guidance afresh for CarPlay sends it; once more
    # 60 s later if still none (2 a link). Logged.
    ("static volatile u32 wv_noman_ms, wv_mreask;",
     "#ifndef WV_ENDASK_MS\n#define WV_ENDASK_MS 5000u /* Wide View 1.1.37: no route this long after an early end: restarted */\n#endif\n"
     "#ifndef WV_ENDASK2_MS\n#define WV_ENDASK2_MS 60000u /* and once more after this */\n#endif\n"
     "#ifndef WV_ENDWIN_MS\n#define WV_ENDWIN_MS 30000u /* an end this soon after the link's first route message is an early end */\n#endif\n"
     "static volatile u32 wv_first_ms, wv_end_ms, wv_ereask, wv_had_route; /* Wide View 1.1.37, per link */\n"
     "#ifndef WV_ZEROASK_MS\n#define WV_ZEROASK_MS 8000u /* Wide View 1.1.40: a route message came but route_state never 1 this long after the first (pre-started KakaoNavi/Naver: iOS does not resend the maneuvers on reconnect): stopped and started */\n#endif\n"
     "#ifndef WV_ZEROASK2_MS\n#define WV_ZEROASK2_MS 20000u /* and once more after this */\n#endif\n"
     "static volatile u32 wv_zreask; /* Wide View 1.1.40, per link */\n"
     "static volatile u32 wv_noman_ms, wv_mreask;"),
    ("  if (!wv_rg_n++) {\n",
     "  if (!wv_rg_n++) {\n    wv_first_ms = rg_now_ms() | 1; /* Wide View 1.1.37 */\n"),
    ("  } else\n    wv_noman_ms = 0;\n}\n",
     "  } else\n    wv_noman_ms = 0;\n"
     "  if (st.route_state == 1) /* Wide View 1.1.37 */\n    wv_had_route = 1, wv_end_ms = 0;\n"
     "  else if (st.route_state == 0 && wv_had_route && !wv_end_ms && !wv_ereask && wv_first_ms && rg_now_ms() - wv_first_ms < WV_ENDWIN_MS)\n"
     "    wv_end_ms = rg_now_ms() | 1;\n"
     "}\n"),
    ("    wv_rg_n = 0, wv_reinj = 0, wv_noman_ms = 0, wv_mreask = 0;\n",
     "    wv_rg_n = 0, wv_reinj = 0, wv_noman_ms = 0, wv_mreask = 0, wv_first_ms = 0, wv_end_ms = 0, wv_ereask = 0, wv_had_route = 0, wv_zreask = 0;\n"),
    ("  if (accepted && injected && !wv_mreask && wv_noman_ms && rg_now_ms() - wv_noman_ms >= WV_REASK_MS) { /* Wide View 1.0.27 */\n",
     "  if (accepted && injected && wv_zreask < 2 && wv_rg_n && !wv_had_route && wv_first_ms\n"
     "      && rg_now_ms() - wv_first_ms >= (wv_zreask ? WV_ZEROASK2_MS : WV_ZEROASK_MS)) { /* Wide View 1.1.40: a route message came but it never went active (pre-started Kakao/Naver) */\n"
     "    lock();\n"
     "    if (!out_left && !out_hold_len) {\n"
     "      wv_zreask++;\n"
     "      log_text(wv_zreask == 1 ? \"RG route state never active after the connection (pre-started guidance, no maneuvers resent): \" WV_RA \" the updates\\n\"\n"
     "                              : \"RG route state still never active: \" WV_RA \" the updates once more\\n\");\n"
     "      inject_stop();\n"
     "      wv_reinj = 1;\n"
     "      inject_start();\n"
     "    }\n"
     "    unlock();\n"
     "  }\n"
     "  if (accepted && injected && wv_ereask < 2 && wv_end_ms && st.route_state != 1\n"
     "      && rg_now_ms() - wv_end_ms >= (wv_ereask ? WV_ENDASK2_MS : WV_ENDASK_MS)) { /* Wide View 1.1.37 */\n"
     "    lock();\n"
     "    if (!out_left && !out_hold_len) {\n"
     "      wv_ereask++;\n"
     "      log_text(wv_ereask == 1 ? \"RG route ended soon after the connection and none since: \" WV_RA \" the updates\\n\"\n"
     "                              : \"RG still no route a minute on: \" WV_RA \" the updates once more\\n\");\n"
     "      inject_stop();\n"
     "      wv_reinj = 1;\n"
     "      inject_start();\n"
     "      wv_end_ms = wv_ereask < 2 ? (rg_now_ms() | 1) : 0;\n"
     "    }\n"
     "    unlock();\n"
     "  }\n"
     "  if (accepted && injected && !wv_mreask && wv_noman_ms && rg_now_ms() - wv_noman_ms >= WV_REASK_MS) { /* Wide View 1.0.27 */\n"),
] + [
    # 1.0.19 (the user 12/23: a rival's HUD shows speed cameras "from TMAP / KakaoNavi / Naver Map"; do these apps send camera
    # warnings inside the route guidance messages?): switch route_capture (or debug_log) writes every route guidance message whole
    # into rghook.log, "RGCAP <ms> <id>" and each field (texts whole, other fields as hex up to 96 bytes), among Wide View's
    # "camera up ... / camera gone" lines, so a drive past a camera shows what the app sent there. Read once; capped at 4 MB a run.
    ("static void on_rg_locked(u32 mid, const u8 *p, u32 n);\n",
     "static void on_rg_locked(u32 mid, const u8 *p, u32 n);\nstatic void wv_capture(u32 mid, const u8 *p, u32 n); /* Wide View 1.0.19 */\n"),
    ("static int addk(int k, int r, int cap) {\n  k += r < 0 ? 0 : r;\n  return k >= cap ? cap - 1 : k;\n}\n",
     r'''static int addk(int k, int r, int cap) {
  k += r < 0 ? 0 : r;
  return k >= cap ? cap - 1 : k;
}
static int wv_capture_on(void) { /* Wide View 1.0.19 */
  static volatile int on = -1;
  if (on < 0)
    on = cfg_switch("route_capture") || rg_debug_log();
  return on;
}
static u32 wv_cap_bytes;
/* 1.1.16 (12/27 Naver Map: guiding on the screen, route_state 0 in the messages): without the switch too, the first 60 route
   guidance messages of a run (texts as their length only), and every 60 s how many of each kind came since the start */
static u32 wv_cap_free, wv_cnt[8], wv_cnt_ms, wv_cnt_started;
static void wv_capture(u32 mid, const u8 *p, u32 n) { /* caller holds st_lock: one line at a time */
  static char b[2400];
  u32 now = (u32)rg_now_ms();
  if (mid >= 0x5200 && mid < 0x5208)
    wv_cnt[mid - 0x5200]++;
  if (!wv_cnt_started)
    wv_cnt_started = 1, wv_cnt_ms = now;
  else if (now - wv_cnt_ms >= 60000u && now - wv_cnt_ms < 0x80000000u) {
    wv_cnt_ms = now;
    snprintf(b, sizeof b, "RG messages so far: 5201 %u, 5202 %u, 5203 %u, 5204 %u, 5205 %u, 5206 %u\n", wv_cnt[1], wv_cnt[2], wv_cnt[3],
             wv_cnt[4], wv_cnt[5], wv_cnt[6]);
    log_text(b);
  }
  if (wv_cap_bytes > 4u * 1024u * 1024u)
    return;
  const int whole = wv_capture_on();  /* without the switch, texts (road and destination names) only as their length */
  if (!whole) {
    if (wv_cap_free >= 60)
      return;
    wv_cap_free++;
  }
  int k = snprintf(b, sizeof b, "RGCAP %u %04x", (unsigned)now, mid);
  for (u32 i = 0; i + 4 <= n && k < (int)sizeof b - 220;) {
    u32 ln = be16(p + i), id = be16(p + i + 2);
    if (ln < 4 || i + ln > n)
      break;
    const u8 *d = p + i + 4;
    u32 dn = ln - 4;
    int str = dn > 1 && d[dn - 1] == 0;
    for (u32 q = 0; str && q + 1 < dn; q++)
      if (d[q] < 0x20)
        str = 0;
    if (str && !whole)
      k = addk(k, snprintf(b + k, sizeof b - k, " %u=<text %u>", id, dn - 1), sizeof b);
    else if (str) {
      k = addk(k, snprintf(b + k, sizeof b - k, " %u=\"", id), sizeof b);
      for (u32 q = 0; q + 1 < dn && k < (int)sizeof b - 8; q++)
        b[k++] = d[q] == '"' ? '\'' : (char)d[q];
      b[k++] = '"';
    } else {
      k = addk(k, snprintf(b + k, sizeof b - k, " %u=", id), sizeof b);
      for (u32 q = 0; q < dn && q < 96 && k < (int)sizeof b - 8; q++)
        k = addk(k, snprintf(b + k, sizeof b - k, "%02x", d[q]), sizeof b);
      if (dn > 96)
        k = addk(k, snprintf(b + k, sizeof b - k, "..(%u)", dn), sizeof b);
    }
    i += ln;
  }
  b[k < (int)sizeof b - 2 ? k : (int)sizeof b - 2] = 0;
  k = (int)strlen(b);
  b[k++] = '\n', b[k] = 0;
  wv_cap_bytes += (u32)k;
  log_text(b);
  if (wv_cap_bytes > 4u * 1024u * 1024u)
    log_text("RGCAP stopped: 4 MB this run\n");
}
'''),
    ("  st_lock();\n  on_rg_locked(mid, p, n);\n",
     "  st_lock();\n  wv_capture(mid, p, n); /* Wide View 1.0.19 */\n  on_rg_locked(mid, p, n);\n"),
]

CHS = [
    # 1.1.43 (KakaoNavi / Naver Map, pre-started: they send the route once (state 1 + maneuvers) then, while stationary, drop to
    # route_state 0 and stop sending — TMAP keeps streaming. The 8 s gap then cleared the HUD. Hold the last guidance far longer
    # through a 0-pause once a route was active; arrival (rs 2), a resumed route, or the session's end still clear it.)
    ("#define RGC_GAP_MS 8000u      /* route state 0 / no maneuver this long ends the route (the iPhone's resets are shorter) */\n",
     "#define RGC_GAP_MS 8000u      /* route state 0 / no maneuver this long ends the route (the iPhone's resets are shorter) */\n"
     "#ifndef RGC_HOLD_MS\n#define RGC_HOLD_MS 300000u /* Wide View 1.1.43: after an active route, hold the last guidance this long through a route_state-0 pause (KakaoNavi / Naver stop sending while stationary; TMAP keeps streaming). Arrival, a resumed route, or the session end still clear it. */\n#endif\n"),
    ("      if (now - gap_since < RGC_GAP_MS) {\n",
     "      if (now - gap_since < RGC_HOLD_MS) { /* Wide View 1.1.43: hold through a stationary pause, not just the 8 s reroute gap */\n"),
    ("    keep = !show && any_drawn && !(have && v.rs == 2) && live_ms && now - live_ms < RGC_GAP_MS;\n",
     "    keep = !show && any_drawn && !(have && v.rs == 2) && live_ms && now - live_ms < RGC_HOLD_MS; /* Wide View 1.1.43 */\n"),
    ('#include "rgchsdraw.h"\n', '#include "rgchsdraw.h"\n#include "rgwide.h" /* Wide View: the HUD as one picture (v2/rgwide.cpp) */\n'),
    ("      if (n > 0) {\n        rgc_events++;\n",
     "      if (n > 0) {\n        rgc_events++;\n        rgw_event(&ev); /* Wide View */\n"),
    ("      for (d = 0; d < CHS_DISPLAYS; d++)\n        rgc_draw(d, &L, now);\n",
     "      for (d = 0; d < CHS_DISPLAYS; d++)\n"
     "        if (!(d == rgw_display() && rgw_owns_hud())) /* Wide View holds the HUD: its picture, not this drawing */\n"
     "          rgc_draw(d, &L, now);\n"),
    ("    rgc_summary(now, &v, have, caps_ok, &caps, sent_active, nosvc);\n",
     "    rgw_step(rgc_c, caps_ok ? &caps : 0, &v, have, show || keep, now); /* Wide View: route or no-route picture */\n"
     "    rgc_summary(now, &v, have, caps_ok, &caps, sent_active, nosvc);\n"),
    # 1.0.11 (the user 12/21: the shift gauge, the revs as fast as they go): the worker's cycle 40 ms while it is up (250 ms else)
    ("    rgc_summary(now, &v, have, caps_ok, &caps, sent_active, nosvc);\n    usleep(cycle);\n",
     "    rgc_summary(now, &v, have, caps_ok, &caps, sent_active, nosvc);\n    usleep(rgw_fast() ? 40000u : cycle);\n"),
    ("static void rgc_finish(int sent_active) {\n  if (rgc_c) {\n",
     "static void rgc_finish(int sent_active) {\n  if (rgc_c) {\n    rgw_remove(rgc_c); /* Wide View: the picture down, the guidance frame back */\n"),
    # 0.2.0-beta.28 (car 12/16: the service stopped answering 6 min in, right after the BMW navigation drew on the HUD; the worker
    # stopped and the HUD stayed empty for the session): the session is opened again (chs_open starts the service again if it is gone),
    # at most 6 times, 15 s apart (rgw_reopen), before the worker gives up as 2.0 did
    ("    if (nosvc && now - nosvc_since > RGC_NOSVC_MS) {\n"
     "      rg_log_line(\"chs: the clusterhud service does not answer (not installed?): stopping; the routeguidance file is written as always\");\n",
     "    if (nosvc && now - nosvc_since > RGC_NOSVC_MS && rgw_reopen(&rgc_c, now)) { /* Wide View beta.28: the session again */\n"
     "      for (d = 0; d < CHS_DISPLAYS; d++)\n        rgc_d[d].claimed = 0, rgc_d[d].drawn = 0;\n"
     "      nosvc = 0;\n      continue;\n    }\n"
     "    if (nosvc && now - nosvc_since > RGC_NOSVC_MS) {\n"
     "      rg_log_line(\"chs: the clusterhud service does not answer (not installed?): stopping; the routeguidance file is written as always\");\n"),
]

# The HMI plugin (cpm.cpp + hud.h, HUD_NO_MOST: its MOST client only listens). Wide View 0.2 phase 3: the BMW navigation's position
# texts (52/00 27b), its GPS (52/00 c17) and the ignition (e0 543), as the 1.6 MINI patch hud_offnavi found them (after PirouetteFlip
# CPA_own 1.9), go to /dev/shmem for mm-ipod, where v2/rgadas.h turns them into the speed cameras, the average speed zones, the
# "동 · 도로" row and the driving time. mm-ipod has no MOST client on 2.0 (clusterhud owns the bus), so the HMI is the one listener.
# the HMI side's C++ (inserted before hud.h's onData): v2/hud_rx.inc, plain C++ (no Python string escapes)
HUD_RX = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hud_rx.inc'), encoding='utf-8').read()

HUD = [
    # 0.2.0-beta.18: the car types of a MINI with a HUD only (cpm.cpp kCars above): "mini_6wb" = the MINI box on the 6WB layout;
    # no file / "auto" = MINI (this release is for a MINI; the 12/16 log showed "BMW 6WA" after the HMI's data was reset)
    ("  else if (wordIs(w, \"mini\"))\n    g_car = kCarMini;\n",
     "  else if (wordIs(w, \"mini_6wb\") || wordIs(w, \"mini6wb\"))\n    g_car = kCarMini, g_mini6wb = true;  // Wide View beta.18\n"
     "  else if (wordIs(w, \"mini\"))\n    g_car = kCarMini;\n"
     "  if (g_car == kCarAuto)  // Wide View beta.18: a MINI release; beta.43: automatic, the cluster's answers decide 6WA / 6WB\n"
     "    g_car = kCarMini, g_miniAuto = true;\n"),
    ("void readCar() {\n", "bool g_mini6wb;  // Wide View beta.18: car type MINI 6WB + HUD\n"
     "bool g_miniAuto;  // Wide View beta.43: car type automatic (no hud_car, or \"auto\"): detectLayout's ImageGetSize probe decides\n"
     "void readCar() {\n"),
    ("  if (fd < 0 && (g_car == kCar6wa || g_car == kCarMini)) {",
     "  if (fd < 0 && g_mini6wb) {  // Wide View beta.18\n    use6wb(\"car type MINI 6WB + HUD\");\n    return;\n  }\n"
     "  if (fd < 0 && (g_car == kCar6wa || (g_car == kCarMini && !g_miniAuto))) {  // beta.43: automatic goes on to the probe"),
    # beta.18: the debug log's "HUD seen ... fkt c05 op d" lines (the HUD's answers to clusterhud's picture parts, 20+ per picture)
    # filled the 32 KB log in minutes (car 12/16): left out
    ("    dbgMsg(src == g_self ? \"echo\" : dst == g_self ? \"in  \" : \"seen\", src, dst, fkt, op, p, len);\n",
     "    if (!(fkt == 0xC05 && op == kOpResultAck && src != g_self && dst != g_self))  // Wide View beta.18: not the picture answers\n"
     "      dbgMsg(src == g_self ? \"echo\" : dst == g_self ? \"in  \" : \"seen\", src, dst, fkt, op, p, len);\n"),
    ("void onData(void *, void *is) {", HUD_RX),
    # beta.24: the revs' Get (hud_rx.inc wvMostRpmTurn) through the client's own sender: send() is off in this build (HUD_NO_MOST),
    # sendIn is not; one Get of 05/00 0cd0 with no data, nothing else
    ("// one of our handles in the other terminal's numbering",
     "bool wvMostGet(u16 dst, u8 fb, u8 inst, u16 fkt) {  // Wide View beta.24: a Get with no data (the revs)\n"
     "  if (!g_registered || !g_self || !dst)\n    return false;\n  Buf p;\n"
     "  return sendIn(p, dst, fb, inst, fkt, 1 /* Get */, (const u8 *)0, 0, 0, false);\n}\n"
     "bool wvMostSet(u16 dst, u8 fb, u8 inst, u16 fkt, const u8 *d, u32 n) {  // Wide View beta.32: one Set (the cluster selection)\n"
     "  if (!g_registered || !g_self || !dst)\n    return false;\n  Buf p;\n"
     "  return sendIn(p, dst, fb, inst, fkt, 0 /* Set */, d, n, 0, false);\n}\n"
     "// one of our handles in the other terminal's numbering"),
    ("    if (fb != kFBlock) {\n      // 1.5.1: answers",
     "    wvCapture(fb, inst, fkt, op, p + 32, an);  // Wide View: the MOST capture (switch most_capture)\n"
     "    if (fb == 0x52 && inst == 0 && op == 0xC && fkt == 0x27B)  // Wide View: the BMW navigation's position texts\n"
     "      wvPosSeen(p + 32, an);\n"
     "    if (fb == 0x52 && inst == 0 && op == 0xC && fkt == 0xC17)  // Wide View: its GPS\n"
     "      wvGpsSeen(p + 32, an);\n"
     "    if (fb == 0xe0 && fkt == 0x543 && op == 0xC)  // Wide View: the ignition (the driving time)\n"
     "      wvIgnSeen(p + 32, an);\n"
     "    if (fb == 0x71 && inst == 0 && op == 0xC && (fkt == 0x222 || fkt == 0x223))  // Wide View: the climate (beta.17)\n"
     "      wvClimSeen(fkt == 0x223, p + 32, an);\n"
     "    if (fb == 0x05 && inst == 0 && op == 0xC && fkt == 0xC73)  // Wide View: the driving mode (beta.17)\n"
     "      wvModeSeen(p + 32, an);\n"
     "    if (fb == 0x82 && (fkt == 0x200 || fkt == 0x22B) && op == 0xD && dst != g_self)  // Wide View beta.26/27: the BMW navigation's set-up\n"
     "      wvHudSetupSeen(fkt, p + 32, an);\n"
     "    if (fb == 0x05 && inst == 0 && op == 0xC && src != g_self)  // Wide View beta.24: the vehicle data's provider (the revs' Get)\n"
     "      g_wvVehSrc = src;\n"
     "    if (fb == 0x05 && inst == 0 && op == 0xC && fkt == 0xCD0)  // Wide View beta.24: the revs (EngineSpeed2)\n"
     "      wvEngineSpeedSeen(p + 32, an);\n"
     "    if (fb == 0x05 && inst == 0 && op == 0xC && fkt == 0x228)  // Wide View beta.35: the gear\n"
     "      wvGearSeen(p + 32, an);\n"
     "    if (fb == 0x05)\n"
     "      wvDriveTick();\n"
     "    if (fb == 0xe0 && inst == 0 && fkt == 0x702 && op == 0xC && src != g_self)  // Wide View beta.32: the cluster selection\n"
     "      wvKselSeen(src, p + 32, an);\n"
     "    if (fb == 0x71 && inst == 0 && op == 0xC && fkt == 0x222 && src != g_self)  // Wide View beta.37: the climate's sender\n"
     "      g_wvClSrc = src;\n"
     "    wvKselTick();\n"
     "    wvDiagTick();  // Wide View beta.50: the diagnostic probe (menu row diag_probe)\n"
     "    wvDiagMost(src, fb, inst, fkt, op, p + 32, an);  // Wide View beta.59: the cluster's answers during the probe\n"
     "    wvStatusTick();  // Wide View beta.18: one status line every 30 s\n"
     "    if (fb != kFBlock) {\n      // 1.5.1: answers"),
    # beta.61: every registry entry (device, FBlock.instance) to the probe: the MOST map without asking anyone (the car 12/18: no node
    # answers 01/00 000; the registry lists them all, 06.f0 the diagnosis tunnel included)
    ("      if (key == ((kAudioMaster << 8) | 0) && !am)\n        am = rd16(p + 4 + i * 4);\n",
     "      if (key == ((kAudioMaster << 8) | 0) && !am)\n        am = rd16(p + 4 + i * 4);\n"
     "      wvRegSeen(rd16(p + 4 + i * 4), key);  // Wide View beta.61\n"),
]

CPM = [
    # 0.2.0-beta.18 (the user, 12/16): "Car and HUD type" has only a MINI with a HUD, as MINI Custom App had it (menu20.py keeps the
    # radios of actions 128 and 127): 128 = MINI 6WA (analogue) + HUD (hud_car mini), 127 = MINI 6WB (digital) + HUD (hud_car
    # mini_6wb, hud.h: the MINI box on the 6WB layout). No file or another word: the first one ticked (this release is for a MINI).
    ('                               { 127, 132, "6wb_hud", "BMW 6WB cluster + HUD" },',
     '                               { 127, 132, "mini_6wb", "MINI 6WB + HUD" },  // Wide View beta.18'),
    ('                               { 128, 133, "mini", "MINI" } };',
     '                               { 128, 133, "mini", "MINI 6WA + HUD" } };  // Wide View beta.18'),
    ('  int fd = open(kHudCar, 0);\n  if (fd < 0)\n    return 0;',
     '  int fd = open(kHudCar, 0);\n  if (fd < 0)\n    return 0;  // Wide View beta.43: automatic (the cluster decides 6WA / 6WB)'),
    ('    if (!*b && !*a)\n      return k;\n  }\n  return 0;\n}',
     '    if (!*b && !*a)\n      return k;\n  }\n  return 0;  // Wide View beta.43: another word = automatic\n}'),
    ("void applyAtStart() {",
     "// Wide View 0.2: the HMI's MOST client is the one that hears the BMW navigation's position and GPS (hud.h wvPosSeen), so it\n"
     "// listens whenever Wide View is on, not only for the volume gestures\n"
     "bool wvListen() {\n  char p[128];\n  snprintf(p, sizeof p, \"%s/wideview_off\", kCfgDir);\n  return !flagGet(p);\n}\n"
     "void applyAtStart() {"),
    ("  if (g_media && touchAny() && !g_options[OPT_TWO].on)\n    hud::start();  // MOST client for the volume\n",
     "  if ((g_media && touchAny() && !g_options[OPT_TWO].on) || wvListen())\n"
     "    hud::start();  // MOST client for the volume; Wide View: the position and GPS (listening only)\n"),
    # 0.2.0-beta.15 (car 12/16: no "동 · 도로" without a route): the installer app installs the turn-by-turn mode (--mode hud: the
    # marker hud_only), where applyAtStart returned before hud::start, so nothing heard the BMW navigation's position and GPS and
    # mm-ipod's files stayed empty (also the GPS speed cameras). 1.6 listened in this mode too (hud::learnSetup).
    ("    return;  // the rest: mm-ipod reads the switches when CarPlay connects\n",
     "    if (wvListen()) {  // Wide View: the HMI's MOST client hears the position and GPS for mm-ipod (listening only)\n"
     "      hud::g_log = logLine;\n"
     "      hud::g_debug = debugLog;\n"
     "      hud::start();\n"
     "    }\n"
     "    return;  // the rest: mm-ipod reads the switches when CarPlay connects\n"),
    # 0.2.0-beta.15 (the user, car 12/16: the CarPlay map covered the HUD): 2.0's "HUD and cluster map" (CarPlay's second screen,
    # libcppip.so in the HUD's MAP area, the area Wide View draws in) is not in our release: switched off at every HMI start (the
    # files as its own OFF does: hud_video -> .off, alt_screen -> .off, the URL gone), its rows do nothing, and the menu entry is gone
    # (menu20.py)
    ("void loadOptions() {",
     "bool wvScanOn();\n"
     "void wvNoMap() {\n"
     "  static const char *const mv[2][2] = { { \"hud_video\", \"hud_video.off\" }, { \"alt_screen\", \"alt_screen.off\" } };\n"
     "  char a[128], b[128];\n"
     "  // 1.0.22 test (menu \"앱 화면 캡처 시험\", switch screen_probe): CarPlay's screens read in Connectivity (v2/mainscreen.h);\n"
     "  // libcppinch.so is preloaded only with alt_screen, so the switch writes it: stream 111 taken and decrypted to\n"
     "  // /dev/shmem/cluster.h264, the cluster map asked for (show 1), 4 MB; nothing drawn (no hud_video)\n"
     "  snprintf(a, sizeof a, \"%s/screen_probe\", kCfgDir);\n"
     "  // 1.1.24 (the user: no restart): the screen reader is in Connectivity for everyone (1.1.13), so the whole recording needs nothing\n"
     "  // more; alt_screen (and with it a Connectivity restart) only when the reader is off (scam_off) and has to be loaded for it\n"
     "  const bool probe = flagGet(a) && !wvScanOn();\n"
     "  if (probe) {\n"
     "    static const char kProbe[] = \"640 480 2 1 2 4 1\\n\";\n"
     "    char have[64];\n"
     "    long hn = 0;\n"
     "    snprintf(a, sizeof a, \"%s/alt_screen\", kCfgDir);\n"
     "    int fd = open(a, 0);\n"
     "    if (fd >= 0) {\n"
     "      hn = read(fd, have, sizeof have);\n"
     "      close(fd);\n"
     "    }\n"
     "    bool same = hn == (long)sizeof kProbe - 1;\n"
     "    for (long i = 0; same && i < hn; i++)\n"
     "      same = have[i] == kProbe[i];\n"
     "    if (!same &&\n"
     "        (fd = open(a, O_WRONLY | O_CREAT | O_TRUNC, 0644)) >= 0) {\n"
     "      write(fd, kProbe, sizeof kProbe - 1);\n"
     "      close(fd);\n"
     "      logLine(\"CarPlayMenu: Wide View: app screen capture test on: alt_screen written (Connectivity with libcppinch.so after the next boot)\");\n"
     "    }\n"
     "  }\n"
     "  for (int i = 0; i < 2; i++) {\n"
     "    snprintf(a, sizeof a, \"%s/%s\", kCfgDir, mv[i][0]);\n"
     "    snprintf(b, sizeof b, \"%s/%s\", kCfgDir, mv[i][1]);\n"
     "    if (i == 1 && probe)\n"
     "      continue;  // 1.0.22 test: the app screen capture keeps alt_screen (written below)\n"
     "    if (flagGet(a)) {\n"
     "      unlink(b);\n"
     "      rename(a, b);\n"
     "      logLine(i ? \"CarPlayMenu: Wide View: alt_screen put away (no CarPlay map in this release)\"\n"
     "                : \"CarPlayMenu: Wide View: hud_video put away (no CarPlay map in this release)\");\n"
     "    }\n"
     "  }\n"
     "  snprintf(a, sizeof a, \"%s/alt_screen_url\", kCfgDir);\n"
     "  unlink(a);\n"
     "  snprintf(a, sizeof a, \"%s/hud_video.ours\", kCfgDir);\n"
     "  unlink(a);\n"
     "}\n"
     "void loadOptions() {"),
    ("  snprintf(p, sizeof p, \"%s/alt_screen\", kCfgDir);\n  g_altScreen = flagGet(p);\n",
     "  wvNoMap();  // Wide View: no CarPlay map (beta.15)\n"
     "  g_options[OPT_HUDVIDEO].on = g_options[OPT_CLMAP].on = g_options[OPT_CARD].on = g_options[OPT_CLCARD].on = false;\n"
     "  snprintf(p, sizeof p, \"%s/alt_screen\", kCfgDir);\n  g_altScreen = flagGet(p);\n"),
    ("bool onMapUse(void *, const bmw::Parcel &) {\n",
     "bool onMapUse(void *, const bmw::Parcel &) {\n"
     "  if (true) {  // Wide View: no CarPlay map in this release\n"
     "    logLine(\"CarPlayMenu: Use map or turn card: not in this release (Wide View)\");\n"
     "    return true;\n"
     "  }\n"),
    ("  if (i == OPT_HUDVIDEO || i == OPT_CLMAP || i == OPT_CARD || i == OPT_CLCARD) {  // one player",
     "  if (i == OPT_HUDVIDEO || i == OPT_CLMAP || i == OPT_CARD || i == OPT_CLCARD)  // Wide View: no CarPlay map in this release\n"
     "    return true;\n"
     "  if (i == OPT_HUDVIDEO || i == OPT_CLMAP || i == OPT_CARD || i == OPT_CLCARD) {  // one player"),
    # 1.1.13 (the user 12/26): the screen camera reader runs for everyone, so Connectivity gets libcppinch.so whenever it is on (switch
    # scam_off: off); as with the HUD picture's alt_screen, no_pinch keeps CarPlay's own touchpad in the HUD-only install
    ("bool needConn() {\n",
     "bool wvScanOn() {\n"
     "  char a[128];\n"
     "  snprintf(a, sizeof a, \"%s/scam_off\", kCfgDir);\n"
     "  return !flagGet(a);\n"
     "}\n"
     "bool needConn() {\n"),
    ("  return knobDirs() || g_options[OPT_ZOOM].on || g_altScreen;\n",
     "  return knobDirs() || g_options[OPT_ZOOM].on || g_altScreen || wvScanOn();\n"),
    ("  if (g_altScreen) {\n    flagSet(kNoPinch, true);\n",
     "  if (g_altScreen || wvScanOn()) {\n    flagSet(kNoPinch, true);\n"),
    ("    if (g_altScreen)\n      hudConn();  // the HUD picture",
     "    if (g_altScreen || wvScanOn())\n      hudConn();  // the HUD picture"),
    ("  if (needConn())\n    connOn();  // directions and zoom",
     "  if (wvScanOn() && !knobDirs() && !g_options[OPT_ZOOM].on && !g_altScreen)\n"
     "    flagSet(kNoPinch, true);  // Wide View 1.1.13: libcppinch.so only for the screen camera reader: CarPlay's own touchpad\n"
     "  if (needConn())\n    connOn();  // directions and zoom"),
]

# 0.2.0-beta.16 (car 12/16): the menu's "Restart to apply" rebooted the head unit at once (2.0's restart.sh: libcpreboot.so, sync +
# sysmgr_reboot). After that the HMI came back with its data folder reset: the driver profiles, our plugin and its switches gone, the
# normal state reached only 13 minutes after the boot (a store cut off half way, as it looks). Now the way the installer app restarts
# (InstallEngine.reboot, HuEngine APPRESET_CMDS): the system's own OnOffDSICommander appreset, which ends the HMI, Connectivity and
# mm-ipod in order and starts them again; never a hard reboot. Without it: nothing, the log says to switch the ignition off and on.
RESTART = r"""#!/bin/ksh
# CarPlay Advanced Settings (plugin CarPlayMenu): "Restart to apply" (Wide View 0.2.0-beta.16). Started by the plugin as its own process,
# so it outlives the HMI. The system's own app reset (OnOffDSICommander appreset), as the installer app does after an install: the HMI,
# Connectivity and mm-ipod end in order and start again, so they read the switches. Never a hard reboot: 2.0's sync + sysmgr_reboot
# (libcpreboot.so) left a car with its HMI data reset (profiles and this plugin gone). Without the commander: nothing; switch the
# ignition off and on (lock the car, a minute) to apply.
LOG=/dev/shmem/carplaymenu.log
log() { echo "CarPlayMenu: restart.sh: $*" >> $LOG; }

sleep 1                                            # let the plugin's handler return first
sync
for c in "on -f hu-jacinto /opt/car/bin/OnOffDSICommander" /opt/car/bin/OnOffDSICommander /opt/core/bin/OnOffDSICommander \
         "on -f hu-omap /opt/core/bin/OnOffDSICommander"; do
  set -- $c
  eval "b=\${$#}"
  case "$1" in
    on) ;;                                         # on the other node: tried as it is
    *) [ -x "$b" ] || continue ;;
  esac
  log "app reset: $c appreset"
  if $c appreset > /dev/null 2>&1; then
    log "app reset sent"
    exit 0
  fi
done
log "no app reset here: not restarted (switch the ignition off and on to apply)"
exit 0
"""


BUILD = [
    # 1.0.28 test: the screen camera reader (v2/scamplayer.cpp + screencam.h) linked into libcppip.so (installed already; its own
    # constructor does nothing without CPM_PIP_PORT), on the same OpenH264 objects
    ('"${LD[@]}" -soname libcppip.so -o $OUT/libcppip.so out/pipplayer.o "${PIP_CHS_O[@]}" "${H264O[@]}" "${LIBS[@]}"\n',
     '$CC "${HCF[@]}" -c src/scamplayer.cpp -o out/scamplayer.o  # Wide View 1.0.28: the screen camera reader\n'
     '"${LD[@]}" -soname libcppip.so -o $OUT/libcppip.so out/pipplayer.o out/scamplayer.o "${PIP_CHS_O[@]}" "${H264O[@]}" "${LIBS[@]}"\n'),
    ('  $CC "${CF[@]}" -fvisibility=hidden -DRGHOOK_CHS -I$CHS/include -Isrc -c src/rgchsdraw.cpp -o out/chs/rgchsdraw.o\n',
     '  $CC "${CF[@]}" -fvisibility=hidden -DRGHOOK_CHS -I$CHS/include -Isrc -c src/rgchsdraw.cpp -o out/chs/rgchsdraw.o\n'
     '  # Wide View (Carplay-Hud-Wide-View v2/): the HUD as one 248 x 116 picture, through chs_bitmap\n'
     '  $CC "${CF[@]}" -fvisibility=hidden -DRGHOOK_CHS -I$CHS/include -Isrc -c src/rgwide.cpp -o out/chs/rgwide.o\n'),
    ('out/rghook-chs.o out/chs/rgchs.o out/chs/rgchsdraw.o "${CHS_O[@]}"',
     'out/rghook-chs.o out/chs/rgchs.o out/chs/rgchsdraw.o out/chs/rgwide.o "${CHS_O[@]}"'),
]

# boot.sh: the bootloop guard turns Wide View off first. 2.0's guard counts failed boots in a row (boot_pending left over: the HMI did
# not run a minute) and goes to safe mode at 3. Wide View is the newest code (0.1.0-beta.6 looped), so 2 in a row write wideview_off
# (the HMI's listener and the mm-ipod picture both stop; 2.0 as it was) and wv_guard_off (the reason, for the log and the menu).
# It stays off until "Wide View picture" is ticked again. The third failed boot still goes to safe mode.
# 1.0.22 test (switch screen_probe): the CarPlay screen's keyframes in Connectivity (v2/mainscreen.h, at the end of altscreen.h)
ALT = [
    ("typedef int (*as_derive_fn)(void *, const void *, unsigned long, const void *, unsigned long, unsigned long, u8 *);\n",
     "static void ms_derived(const void *, unsigned long, const void *, unsigned long, unsigned long, const u8 *, int); /* mainscreen.h */\n"
     "static void ms_setup_before(const void *);\n"
     "static void ms_setup_after(void *, const void *);\n"
     "static int ms_on(void);\n"
     "typedef int (*as_derive_fn)(void *, const void *, unsigned long, const void *, unsigned long, unsigned long, u8 *);\n"),
    ("  int r = f(ps, salt, sl, info, il, kl, out);\n",
     "  int r = f(ps, salt, sl, info, il, kl, out);\n"
     "  ms_derived(salt, sl, info, il, kl, out, r); /* Wide View 1.0.22 test: stream 110's key (screen_probe only) */\n"),
    ("  void *before = response ? *response : 0; /* dumped only if the call set it: an unset out value may be anything */\n",
     "  ms_setup_before(streams); /* Wide View 1.0.22 test */\n"
     "  void *before = response ? *response : 0; /* dumped only if the call set it: an unset out value may be anything */\n"),
    ("  as_quiet_end(held, r, began);\n",
     "  as_quiet_end(held, r, began);\n"
     "  if (!r && response && *response != before)\n"
     "    ms_setup_after(session, *response); /* Wide View 1.0.22 test */\n"),
    # 1.1.13 (the user 12/26): the screen camera reader for everyone, without alt_screen (which also announces the cluster screen): the
    # SETUP hook's plain branch (as_on() false) gives stream 110's ID and port to mainscreen.h too
    ("    void *before0 = response ? *response : 0;\n"
     "    int r0 = orig(session, request, response);\n",
     "    if (ms_on() && (g_cf.str || as_cf_load())) /* Wide View 1.1.13: stream 110 for the screen camera reader */\n"
     "      ms_setup_before(as_is(request, g_cf.dict_type()) ? as_get(request, \"streams\") : 0);\n"
     "    void *before0 = response ? *response : 0;\n"
     "    int r0 = orig(session, request, response);\n"
     "    if (!r0 && response && *response != before0 && ms_on() && g_cf.str)\n"
     "      ms_setup_after(session, *response); /* Wide View 1.1.13 */\n"),
]


BOOT = [
    # 1.1.13: the screen camera reader runs in Connectivity (libcppinch.so) for everyone unless scam_off. The plugin writes Connectivity's
    # wrapper only once it runs, which after an update is after Connectivity has started: the reader came only from the boot after. So
    # boot.sh makes the same wrapper (cpm.cpp shadowOn's text) and binary copy itself when they are missing, before the link below.
    ("# Knob directions and two-finger touchpad: Connectivity with libcppinch.so",
     "if [ ! -f $D/scam_off ] && [ ! -f $D/Connectivity ] && [ -f $PL/libcppinch.so ] && [ -f /opt/conn/bin/Connectivity ] &&\n"
     "   [ ! -L /opt/conn/bin/Connectivity ]; then  # Wide View 1.1.13: the screen camera reader from the first boot after an update\n"
     "  mkdir -p $D/bin\n"
     "  [ -x $D/bin/Connectivity ] || { cp /opt/conn/bin/Connectivity $D/bin/Connectivity && chmod 755 $D/bin/Connectivity; }\n"
     "  if [ -x $D/bin/Connectivity ]; then\n"
     "    {  # echo, not a here-document (no /tmp at boot, no pipes)\n"
     "      echo '#!/bin/ksh'\n"
     "      echo '# CarPlayMenu: touchpad pinch: Connectivity with /var/opt/hmi/data/rw/Plugins/CarPlayMenu/libcppinch.so'\n"
     "      echo 'R=/var/opt/hmi/data/rw; [ -d $R ] || R=/fs/sda1/opt/hmi/data/ID5'\n"
     "      echo 'L=$R/Plugins/CarPlayMenu/libcppinch.so'\n"
     "      echo 'B=$R/carplaymenu/bin/Connectivity'\n"
     "      echo '[ -x $B ] || B=/fs/sda0/opt/conn/bin/Connectivity'\n"
     "      echo '[ -f $L ] && export LD_PRELOAD=$L${LD_PRELOAD:+:$LD_PRELOAD}'\n"
     "      echo 'exec $B \"$@\"'\n"
     "    } > $D/Connectivity\n"
     "    chmod 755 $D/Connectivity\n"
     "    [ -f $D/no_pinch ] || echo 1 > $D/no_pinch  # CarPlay's own touchpad (the plugin decides again once it runs)\n"
     "    log \"screen camera reader: Connectivity's wrapper made (Wide View 1.1.13)\"\n"
     "  fi\n"
     "fi\n"
     "# Knob directions and two-finger touchpad: Connectivity with libcppinch.so"),
    ("  rm -f $D/restart_asked\n  if [ $n -ge 3 ]; then\n",
     "  rm -f $D/restart_asked\n"
     "  if [ $n -ge 2 ] && [ ! -f $D/wideview_off ]; then  # Wide View 0.2 (Carplay-Hud-Wide-View v2/patch20.py)\n"
     "    echo 1 > $D/wideview_off; echo $n > $D/wv_guard_off\n"
     "    glog \"WIDE VIEW OFF: $n failed boots in a row; Wide View stays off until its menu row is ticked again\"\n"
     "  fi\n"
     "  if [ $n -ge 3 ]; then\n"),
]


# carplay-advanced.sh: a turn-by-turn install starts the settings folder anew and takes over upstream's names only (hud_*, kombi_*, ...),
# so every update put Wide View's own settings back to their defaults (the middle, the car's colour, the scene, the tag line, the
# no-route rows). What the user picks in the menu is taken over too (v2/test_keep_settings.py checks every menu row against this).
# Not taken over: the recording switches for the logs (screen_probe, route_capture) and the guard's marks (safe_mode, boot_*).
# wideview_off is the user's choice unless the bootloop guard wrote it (wv_guard_off): then the new version gets its try, as before.
INST = [
    ('        for f in "$SETTINGS"/hud_* "$SETTINGS"/kombi_* "$SETTINGS"/debug_log ',
     '        for f in "$SETTINGS"/wideview_* "$SETTINGS"/free_* "$SETTINGS"/scam_off \\\n'
     '                 "$SETTINGS"/hud_* "$SETTINGS"/kombi_* "$SETTINGS"/debug_log '),
    ('            [ "$n" != hud_guidance ] || continue\n',
     '            [ "$n" != hud_guidance ] || continue\n'
     '            if [ "$n" = wideview_off ] && [ -f "$SETTINGS/wv_guard_off" ]; then  # Wide View: the guard\'s, not the user\'s\n'
     '                say "Wide View was turned off by the bootloop guard: on again with this version."\n'
     '                continue\n'
     '            fi\n'),
    ('its HUD settings, hud_*, kombi_* and debug_log, go into the new one)',
     'its HUD settings, hud_*, kombi_*, wideview_*, free_* and debug_log, go into the new one)'),
]


def main():
    root = sys.argv[1]
    src = os.path.join(root, 'src')
    rd = lambda p: open(p, encoding='utf-8').read()
    out = {
        os.path.join(src, 'rghook.c'): edited(rd(os.path.join(src, 'rghook.c')), RG, 'rghook.c'),
        os.path.join(src, 'rgchs.c'): edited(rd(os.path.join(src, 'rgchs.c')), CHS, 'rgchs.c'),
        os.path.join(src, 'hud.h'): edited(rd(os.path.join(src, 'hud.h')), HUD, 'hud.h'),
        os.path.join(src, 'cpm.cpp'): edited(rd(os.path.join(src, 'cpm.cpp')), CPM, 'cpm.cpp'),
        os.path.join(root, 'build.sh'): edited(rd(os.path.join(root, 'build.sh')), BUILD, 'build.sh'),
        os.path.join(src, 'altscreen.h'): edited(rd(os.path.join(src, 'altscreen.h')), ALT, 'altscreen.h') + '\n#include "mainscreen.h" /* Wide View 1.0.22 test */\n',
        os.path.join(root, 'plugin', 'boot.sh'): edited(rd(os.path.join(root, 'plugin', 'boot.sh')), BOOT, 'boot.sh'),
        os.path.join(root, 'plugin', 'restart.sh'): RESTART,
        os.path.join(root, 'carplay-advanced.sh'): edited(rd(os.path.join(root, 'carplay-advanced.sh')), INST, 'carplay-advanced.sh'),
    }
    for p, t in out.items():
        with open(p, 'w', encoding='utf-8') as f:
            f.write(t)
    for f in ('rgwide.cpp', 'rgwide.h', 'rgadas.h', 'mainscreen.h', 'screencam.h', 'screencam_digits.h', 'scamplayer.cpp', 'sckind.h'):
        shutil.copy(os.path.join(HERE, f), os.path.join(src, f))
    for f in ('wideview.h', 'wideview_assets.h', 'wvcars.h', 'wvscene.h', 'wvsnow.h', 'wvuk.h', 'wvseason.h'):
        shutil.copy(os.path.join(DEVICE, f), os.path.join(src, f))
    # 0.2.0-beta.18: USB update and USB logs (v2/usb20.sh) as a C string for the menu (menu20.py usbup)
    sh = open(os.path.join(HERE, 'usb20.sh'), encoding='utf-8').read()
    lines = []
    for ln in sh.splitlines(True):
        e = ln.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n').replace('\t', '\\t')
        lines.append('"%s"' % e)
    with open(os.path.join(src, 'hudusb20.h'), 'w', encoding='utf-8') as f:
        f.write('// v2/usb20.sh as a string (v2/patch20.py writes it; change usb20.sh)\n#pragma once\nstatic const char kUsbSh[] =\n' +
                '\n'.join(lines) + ';\n')
    # 0.2.0-beta.48: the release's carplay-advanced.sh as a string for the menu's "플러그인 삭제" (usb20.sh uninstall runs it)
    cpa = open(os.path.join(root, 'carplay-advanced.sh'), encoding='utf-8').read()
    lines = []
    for ln in cpa.splitlines(True):
        e = ln.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n').replace('\t', '\\t')
        lines.append('"%s"' % e)
    with open(os.path.join(src, 'hudcpa20.h'), 'w', encoding='utf-8') as f:
        f.write('// carplay-advanced.sh as a string (v2/patch20.py writes it): the menu\'s "플러그인 삭제"\n#pragma once\n'
                'static const char kCpaSh[] =\n' + '\n'.join(lines) + ';\n')
    sys.path.insert(0, HERE)
    import menu20
    menu20.apply(root)  # the car menu: Wide View's rows, everything in Korean
    print('[patch20] Wide View applied to %s (rghook.c, rgchs.c, hud.h, cpm.cpp, build.sh, menu; rgwide.cpp, rgadas.h, wideview.h)' % root)


if __name__ == '__main__':
    main()
