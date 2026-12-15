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

# The HMI plugin (cpm.cpp + hud.h, HUD_NO_MOST: its MOST client only listens). Wide View 0.2 phase 3: the BMW navigation's position
# texts (52/00 27b), its GPS (52/00 c17) and the ignition (e0 543), as the 1.6 MINI patch hud_offnavi found them (after PirouetteFlip
# CPA_own 1.9), go to /dev/shmem for mm-ipod, where v2/rgadas.h turns them into the speed cameras, the average speed zones, the
# "동 · 도로" row and the driving time. mm-ipod has no MOST client on 2.0 (clusterhud owns the bus), so the HMI is the one listener.
HUD_RX = r'''// ===== Wide View 0.2 (Carplay-Hud-Wide-View v2/patch20.py): the BMW navigation's position, GPS and the ignition for mm-ipod =====
// /dev/shmem/carplaymenu-pos: "pos1\n" city \n district \n dong \n road ... ".\n" (52/00 27b op c, when one of them changes)
// /dev/shmem/carplaymenu-gps: "gps1 <seq> <lat e5> <lon e5> <heading deg> <km/h> <fix: 4 = GPS> <ignitions>\n" (52/00 c17, about 1 s)
const char *const kWvPosFile = "/dev/shmem/carplaymenu-pos", *const kWvGpsFile = "/dev/shmem/carplaymenu-gps";
u32 g_wvGpsSeq, g_wvIgnOn, g_wvPosN, g_wvGpsN, g_wvGpsFix, g_wvModeN;  // beta.18: fix, mode messages for the status line
u8 g_wvIgnWas = 0xff;
char g_wvPosLast[6 * 65 + 16];
u32 g_wvPosLastN;
void wvFileWrite(const char *path, const char *b, u32 n) {
#if defined(__arm__)
  int fd = open(path, 0x301 /* QNX: O_WRONLY | O_CREAT | O_TRUNC */, 0666);
#else
  int fd = open(path, 0x241 /* Linux, the host tests */, 0666);
#endif
  if (fd < 0)
    return;
  long w = write(fd, b, n);
  (void)w;
  close(fd);
}
void wvPosSeen(const u8 *d, u32 n) {  // 02, "city \n district \n dong \n road", 00
  if (n < 2 || d[0] != 0x02)
    return;
  char b[sizeof g_wvPosLast];
  u32 k = 0, fields = 0;
  const char *h = "pos1\n";
  while (*h)
    b[k++] = *h++;
  u32 e = 1;
  while (e < n && d[e])
    e++;
  for (u32 i = 1; i <= e && fields < 6; i++) {
    if (i == e || d[i] == 0x0a) {
      b[k++] = '\n';
      fields++;
      if (i == e)
        break;
      continue;
    }
    u8 c = d[i];
    if (c < 0x20 || k + 8 >= sizeof b)
      continue;
    b[k++] = (char)c;
  }
  b[k++] = '.';
  b[k++] = '\n';
  bool same = k == g_wvPosLastN;
  for (u32 i = 0; same && i < k; i++)
    same = b[i] == g_wvPosLast[i];
  if (same)
    return;
  for (u32 i = 0; i < k; i++)
    g_wvPosLast[i] = b[i];
  g_wvPosLastN = k;
  wvFileWrite(kWvPosFile, b, k);
  if (g_log && g_wvPosN++ < 3)
    g_log("CarPlayMenu: HUD: wide view: the BMW navigation's position (52/00 27b) handed to mm-ipod");
}
void wvGpsSeen(const u8 *d, u32 n) {  // [0-3] longitude [4-7] latitude (2^32 = 360 degrees), [8] 04 fix, [12-13] cm/s, [14-15] heading
  if (n < 16)
    return;
  int lon = (int)((u32)d[0] << 24 | (u32)d[1] << 16 | (u32)d[2] << 8 | d[3]);
  int lat = (int)((u32)d[4] << 24 | (u32)d[5] << 16 | (u32)d[6] << 8 | d[7]);
  u32 spd = (u32)(d[12] << 8 | d[13]), raw = (u32)(d[14] << 8 | d[15]);
  u32 hdg = (3600u - ((raw * 3600u) >> 16)) % 3600u / 10u;
  u32 fix = (lat == 0 && lon == 0) ? 0 : d[8];  // the first c17 after a boot: "fix 04" at 0, 0 (v1.6.40): no position
  g_wvGpsFix = fix;  // beta.18: the status line
  int la = (int)(((long long)lat * 36000000LL) >> 32), lo = (int)(((long long)lon * 36000000LL) >> 32);
  char b[120];
  int k = snprintf(b, sizeof b, "gps1 %u %d %d %u %u %u %u\n", ++g_wvGpsSeq, la, lo, hdg, spd * 36u / 1000u, fix, g_wvIgnOn);
  if (k > 0 && (u32)k < sizeof b)
    wvFileWrite(kWvGpsFile, b, (u32)k);
  if (g_log && (g_wvGpsN++ == 0 || (g_wvGpsN < 3000 && g_wvGpsN % 300 == 0))) {
    char m[160];
    snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: GPS (52/00 c17) #%u fix %u, %u km/h, heading %u: handed to mm-ipod", g_wvGpsN, fix,
             spd * 36u / 1000u, hdg);
    g_log(m);
  }
}
void wvIgnSeen(const u8 *d, u32 n) {  // e0 543: [1] 01 on, 00 off
  if (n < 2)
    return;
  if (d[1] == 1 && g_wvIgnWas == 0)
    g_wvIgnOn++;  // mm-ipod starts the driving time again
  g_wvIgnWas = d[1];
}
// 0.2.0-beta.17: the climate and the driving mode, found with the MOST capture (car 12/16, MINI F5x, IHKA FBlock 71):
//   71/00 222 op c (driver) and 223 (passenger), 11 bytes: [8] fan 3 per step (03 06 09 0c), [9] AUTO 1 on / 0 off, [10] the set
//   temperature in half degrees (beta.18, the user 12/16: the car at 27 showed 25.5, and one press moved us 0.5 against the car's 1:
//   0x36 = 27); the seats and the steering wheel are not on MOST (-1). The driver's message carries the fan and AUTO. ([9] was read
//   as the A/C in beta.17: the user saw "A/C off" when AUTO came on, and the other way round.)
//   05/00 c73 op c, [0]: 03 Mid, 04 Sport, 07 Green (Green not confirmed: the capture started in it or before it).
// /dev/shmem/carplaymenu-climate "clim1 <seq> <driver t> <passenger t> <A/C> <AUTO> <fan> <seat L> <seat R> <wheel>" (tenths; seq up when
// one of them changes) and /dev/shmem/carplaymenu-drive "drv1 <seq> <mode 1 Sport 2 Green 0 Mid -1> <rpm>" (again every 500 ms: mm-ipod
// takes it as not known after 2 s; rpm 0 = not known: the revs are not on MOST).
const char *const kWvClimFile = "/dev/shmem/carplaymenu-climate", *const kWvDriveFile = "/dev/shmem/carplaymenu-drive";
int g_wvCl[8] = { -1, -1, -1, -1, -1, -1, -1, -1 };
u32 g_wvClSeq, g_wvClN, g_wvDrSeq, g_wvDrMs, g_wvDrN;
int g_wvMode = -1;
volatile u32 g_wvRpm, g_wvRpmMs;  // the revs from the DME (wvRpmThread below), when last read
void wvRpmStart();
int wvTemp(u8 v) {  // half degrees -> tenths (0x36 -> 270); 0 and ff: LO / HI as the climate row reads them
  if (v == 0)
    return 0;
  if (v == 0xff)
    return 999;
  return (int)v * 5;
}
void wvClimSeen(bool passenger, const u8 *d, u32 n) {
  if (n < 11)
    return;
  int c[8];
  for (int i = 0; i < 8; i++)
    c[i] = g_wvCl[i];
  c[passenger ? 1 : 0] = wvTemp(d[10]);
  if (!passenger) {
    c[2] = -1;                                  // A/C: not on MOST
    c[3] = d[9] == 1 ? 1 : d[9] == 0 ? 0 : -1;  // AUTO (beta.18)
    c[4] = d[8] <= 0x15 ? (int)d[8] / 3 : -1;   // fan 0..7
  }
  bool same = true;
  for (int i = 0; i < 8; i++)
    same = same && c[i] == g_wvCl[i];
  if (same)
    return;
  for (int i = 0; i < 8; i++)
    g_wvCl[i] = c[i];
  char b[120];
  int k = snprintf(b, sizeof b, "clim1 %u %d %d %d %d %d %d %d %d\n", ++g_wvClSeq, c[0], c[1], c[2], c[3], c[4], c[5], c[6], c[7]);
  if (k > 0 && (u32)k < sizeof b)
    wvFileWrite(kWvClimFile, b, (u32)k);
  if (g_log && g_wvClN++ < 40) {
    char m[160];
    snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: climate (71/00 %s): driver %d passenger %d AUTO %d fan %d", passenger ? "223" : "222",
             c[0], c[1], c[3], c[4]);
    g_log(m);
  }
}
void wvDriveWrite() {
  char b[64];
  u32 rpm = g_wvRpmMs && (int)(nowMs() - g_wvRpmMs) < 1500 ? g_wvRpm : 0;  // the DME's revs (beta.17), 0 = not known
  // (signed: the stamp has bit 0 set, so it may be 1 ms ahead of the clock)
  int k = snprintf(b, sizeof b, "drv1 %u %d %u\n", ++g_wvDrSeq, g_wvMode, rpm);
  if (k > 0 && (u32)k < sizeof b)
    wvFileWrite(kWvDriveFile, b, (u32)k);
  g_wvDrMs = nowMs() | 1u;
}
void wvModeSeen(const u8 *d, u32 n) {
  if (n < 1)
    return;
  int m = d[0] == 4 ? 1 : d[0] == 7 ? 2 : d[0] == 3 ? 0 : -1;
  g_wvModeN++;
  if (m != g_wvMode && g_log && g_wvDrN++ < 40) {
    char t[100];
    snprintf(t, sizeof t, "CarPlayMenu: HUD: wide view: driving mode (05/00 c73) %02x -> %s", d[0],
             m == 1 ? "Sport" : m == 2 ? "Green" : m == 0 ? "Mid" : "not known");
    g_log(t);
  }
  g_wvMode = m;
  wvDriveWrite();
  if (m == 1)
    wvRpmStart();  // the revs from the DME while in Sport (the thread is idle in the other modes)
}
bool g_wvClBase;
void wvDriveTick() {  // every vehicle message (05/00, many a second): the drive file again every 500 ms once the mode is known
  if (!g_wvClBase) {  // the climate's baseline (nothing known): its messages come only on a change, so the first one already shows
    g_wvClBase = true;
    char b[64];
    int k = snprintf(b, sizeof b, "clim1 %u -1 -1 -1 -1 -1 -1 -1 -1\n", ++g_wvClSeq);
    if (k > 0 && (u32)k < sizeof b)
      wvFileWrite(kWvClimFile, b, (u32)k);
  }
  if (g_wvMode >= 0 && nowMs() - g_wvDrMs >= 500u)
    wvDriveWrite();
}
// The revs (beta.17): not on MOST, so asked of the DME over the diagnostic gateway, as ID6 Apps' gauges do (MIT; the protocol only):
// HSFZ to the ZGW 169.254.21.3:6801, [len][0001][f4][12][01 0c] (OBD engine speed), the answer 41 0c A B, rpm = (A*256+B)/4. Only in
// Sport (the only place the rev counter shows), in short turns: the gauges' lease (a UDP port bound on 127.0.0.1:42861) taken first,
// one TCP connection for at most 400 ms, then both let go, so a running gauge app and this one take turns. Socket calls through dlsym
// (libsocket.so.3 on QNX 6.5): the plugin links nothing new, so a unit without them only goes without the revs.
// beta.18 (car 12/16: no rev counter in Sport, the reason not in the log): when 169.254.21.3 does not take the connection, the
// gateway is looked for as the gauges do (HSFZ identification, UDP 6811 broadcast on 169.254/16, the one answer tagged DIAGADR10);
// when the DME refuses or does not answer 01 0c three times, the same value is asked as UDS 22 f4 0c (ISO 15031 data identifier
// F40C = PID 0C), and back again after three more; every 30 s one status line (wvStatusTick) says how far it got.
#if defined(__arm__)
enum { WV_SOL_SOCKET = 0xffff, WV_SO_RCVTIMEO = 0x1006, WV_SO_SNDTIMEO = 0x1005, WV_SO_ERROR = 0x1007, WV_SO_BROADCAST = 0x20,
       WV_O_NONBLOCK = 0x80, WV_F_SETFL = 4 };
#else  // the host tests (Linux)
enum { WV_SOL_SOCKET = 1, WV_SO_RCVTIMEO = 20, WV_SO_SNDTIMEO = 21, WV_SO_ERROR = 4, WV_SO_BROADCAST = 6, WV_O_NONBLOCK = 04000,
       WV_F_SETFL = 4 };
#endif
typedef int (*WvSock)(int, int, int);
typedef int (*WvConn)(int, const void *, unsigned);
typedef long (*WvSend)(int, const void *, unsigned long, int);
typedef long (*WvRecv)(int, void *, unsigned long, int);
typedef int (*WvSso)(int, int, int, const void *, unsigned);
typedef int (*WvGso)(int, int, int, void *, unsigned *);
typedef long (*WvSendto)(int, const void *, unsigned long, int, const void *, unsigned);
typedef long (*WvRecvfrom)(int, void *, unsigned long, int, void *, unsigned *);
typedef int (*WvFcntl)(int, int, ...);
typedef int (*WvPoll)(void *, unsigned long, int);
struct WvNet {
  WvSock sock;
  WvConn conn, bind;
  WvSend send;
  WvRecv recv;
  WvSso sso;
  WvGso gso;
  WvSendto sendto;
  WvRecvfrom recvfrom;
  WvFcntl fcntl;
  WvPoll poll;
  bool tried, ok;
};
WvNet g_wvNet;
const char *g_wvGateway = "169.254.21.3";
u32 g_wvGwIp;  // the gateway found by the identification broadcast (0: none)
u32 g_wvRpmN, g_wvRpmFail;
bool g_wvRpmThread;
// for the status line: how far the revs got
enum { WV_RPM_IDLE, WV_RPM_NOSOCK, WV_RPM_BUSY, WV_RPM_NOGW, WV_RPM_REFUSED, WV_RPM_SILENT, WV_RPM_OK };
volatile int g_wvRpmState = WV_RPM_IDLE;
volatile u32 g_wvRpmConnOk, g_wvRpmConnNo, g_wvRpmAns, g_wvRpmNeg, g_wvRpmNrc, g_wvRpmBusy, g_wvRpmAsk;  // g_wvRpmAsk 0: 01 0c, 1: 22 f40c
bool wvNetLoad() {
  if (g_wvNet.tried)
    return g_wvNet.ok;
  g_wvNet.tried = true;
  static const char *const libs[] = { "libsocket.so.3", "libsocket.so", "libc.so.3", "libc.so.6" };
  WvNet &n = g_wvNet;
  for (int i = 0; i < 4 && !(n.sock && n.conn && n.bind && n.send && n.recv && n.sso && n.gso && n.sendto && n.recvfrom && n.fcntl && n.poll);
       i++) {
    void *h = dlopen(libs[i], 2);
    if (!h)
      continue;
#define WV_SYM(f, t, name) if (!n.f) n.f = (t)dlsym(h, name)
    WV_SYM(sock, WvSock, "socket");
    WV_SYM(conn, WvConn, "connect");
    WV_SYM(bind, WvConn, "bind");
    WV_SYM(send, WvSend, "send");
    WV_SYM(recv, WvRecv, "recv");
    WV_SYM(sso, WvSso, "setsockopt");
    WV_SYM(gso, WvGso, "getsockopt");
    WV_SYM(sendto, WvSendto, "sendto");
    WV_SYM(recvfrom, WvRecvfrom, "recvfrom");
    WV_SYM(fcntl, WvFcntl, "fcntl");
    WV_SYM(poll, WvPoll, "poll");
#undef WV_SYM
  }
  n.ok = n.sock && n.conn && n.bind && n.send && n.recv && n.sso && n.gso && n.sendto && n.recvfrom && n.fcntl && n.poll;
  if (g_log)
    g_log(n.ok ? "CarPlayMenu: HUD: wide view: the revs: socket calls found (DME over the diagnostic gateway, in Sport)"
               : "CarPlayMenu: HUD: wide view: the revs: no socket calls in the HMI: no rev counter");
  return n.ok;
}
u32 wvIp(const char *s) {  // "a.b.c.d" -> host order
  u32 ip = 0, part = 0;
  for (;; s++) {
    if (*s >= '0' && *s <= '9')
      part = part * 10 + (u32)(*s - '0');
    else {
      ip = ip << 8 | (part & 255);
      part = 0;
      if (*s != '.')
        break;
    }
  }
  return ip;
}
void wvAddr(u8 *a, u32 ip, u32 port) {  // sockaddr_in: QNX has sin_len first, Linux a 16-bit family
  for (int i = 0; i < 16; i++)
    a[i] = 0;
#if defined(__arm__)
  a[0] = 16, a[1] = 2;
#else
  a[0] = 2, a[1] = 0;
#endif
  a[2] = (u8)(port >> 8), a[3] = (u8)port;
  a[4] = (u8)(ip >> 24), a[5] = (u8)(ip >> 16), a[6] = (u8)(ip >> 8), a[7] = (u8)ip;
}
void wvTimeouts(int fd, u32 ms) {
  long tv[2] = { (long)(ms / 1000u), (long)(ms % 1000u * 1000u) };
  g_wvNet.sso(fd, WV_SOL_SOCKET, WV_SO_RCVTIMEO, tv, sizeof tv);
  g_wvNet.sso(fd, WV_SOL_SOCKET, WV_SO_SNDTIMEO, tv, sizeof tv);
}
bool wvReady(int fd, short ev, int ms) {
  struct {
    int fd;
    short ev, rev;
  } p = { fd, ev, 0 };
  return g_wvNet.poll(&p, 1, ms) == 1;
}
int wvLease() {  // the gauges' lock: a UDP port on 127.0.0.1; held = another one asks (one byte), as their reserve_gateway
  int fd = g_wvNet.sock(2, 2, 0);
  if (fd < 0)
    return -1;
  u8 a[16];
  wvAddr(a, 0x7f000001u, 42861);
  if (g_wvNet.bind(fd, a, 16) < 0) {
    const char w = 1;
    g_wvNet.sendto(fd, &w, 1, 0, a, 16);
    close(fd);
    return -1;
  }
  return fd;
}
// the gateway by HSFZ identification: 00 00 00 00 00 11 to 169.254.255.255:6811, the one sender on 169.254/16 whose answer
// (control 0011) carries "DIAGADR10" (head units answer with other tags); two different ones: none (as the gauges' discover_gateway)
u32 wvDiscover() {
  int fd = g_wvNet.sock(2, 2, 0);
  if (fd < 0)
    return 0;
  int on = 1;
  u8 a[16];
  wvAddr(a, 0xa9feffffu, 6811);
  static const u8 q[6] = { 0, 0, 0, 0, 0, 0x11 };
  u32 found = 0;
  bool two = false;
  if (g_wvNet.sso(fd, WV_SOL_SOCKET, WV_SO_BROADCAST, &on, sizeof on) == 0 && g_wvNet.fcntl(fd, WV_F_SETFL, WV_O_NONBLOCK) == 0 &&
      g_wvNet.sendto(fd, q, sizeof q, 0, a, 16) == (long)sizeof q) {
    u32 until = nowMs() + 600u;
    while (nowMs() < until && wvReady(fd, 1 /* POLLIN */, 100)) {
      u8 r[512], from[16];
      unsigned fl = 16;
      long k = g_wvNet.recvfrom(fd, r, sizeof r, 0, from, &fl);
      if (k < 6 || r[4] != 0 || r[5] != 0x11)
        continue;
      u32 ip = (u32)from[4] << 24 | (u32)from[5] << 16 | (u32)from[6] << 8 | from[7];
      if ((ip & 0xffff0000u) != 0xa9fe0000u || (ip & 0xff00u) == 0 || (ip & 0xff00u) == 0xff00u)
        continue;
      for (long i = 6; i + 9 <= k; i++)
        if (r[i] == 'D' && r[i + 1] == 'I' && r[i + 2] == 'A' && r[i + 3] == 'G' && r[i + 4] == 'A' && r[i + 5] == 'D' && r[i + 6] == 'R' &&
            r[i + 7] == '1' && r[i + 8] == '0' && (i + 9 >= k || r[i + 9] < '0' || r[i + 9] > '9')) {
          if (found && found != ip)
            two = true;
          found = ip;
          break;
        }
    }
  }
  close(fd);
  return two ? 0 : found;
}
int wvConnectTo(u32 ip) {  // non-blocking connect, 1 s at most, then blocking with 300 ms timeouts
  int fd = g_wvNet.sock(2, 1, 0);
  if (fd < 0)
    return -1;
  u8 a[16];
  wvAddr(a, ip, 6801);
  g_wvNet.fcntl(fd, WV_F_SETFL, WV_O_NONBLOCK);
  if (g_wvNet.conn(fd, a, 16) < 0) {
    int err = 1;
    unsigned el = sizeof err;
    if (!wvReady(fd, 4 /* POLLOUT */, 1000) || g_wvNet.gso(fd, WV_SOL_SOCKET, WV_SO_ERROR, &err, &el) < 0 || err) {
      close(fd);
      return -1;
    }
  }
  g_wvNet.fcntl(fd, WV_F_SETFL, 0);
  wvTimeouts(fd, 300);
  return fd;
}
u32 g_wvDiscMs;
int wvConnect() {
  int fd = wvConnectTo(g_wvGwIp ? g_wvGwIp : wvIp(g_wvGateway));
  if (fd >= 0 || g_wvGwIp)
    return fd;
  if (g_wvDiscMs && nowMs() - g_wvDiscMs < 30000u)
    return -1;
  g_wvDiscMs = nowMs() | 1u;
  u32 ip = wvDiscover();
  if (g_log) {
    char m[120];
    snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: the revs: %s does not answer; the gateway by identification: %u.%u.%u.%u",
             g_wvGateway, ip >> 24, ip >> 16 & 255, ip >> 8 & 255, ip & 255);
    g_log(m);
  }
  if (!ip)
    return -1;
  g_wvGwIp = ip;
  return wvConnectTo(ip);
}
bool wvRecvAll(int fd, u8 *b, u32 n) {
  while (n) {
    long k = g_wvNet.recv(fd, b, n, 0);
    if (k <= 0)
      return false;
    b += k, n -= (u32)k;
  }
  return true;
}
// one engine-speed request to the DME (g_wvRpmAsk: 01 0c, or 22 f4 0c): rpm, or -1 (the connection is gone), -2 (a refusal, its
// code in g_wvRpmNrc), -3 (no answer in time)
int wvAskRpm(int fd) {
  static const u8 rq0[10] = { 0, 0, 0, 4, 0, 1, 0xf4, 0x12, 0x01, 0x0c };
  static const u8 rq1[11] = { 0, 0, 0, 5, 0, 1, 0xf4, 0x12, 0x22, 0xf4, 0x0c };
  bool uds = g_wvRpmAsk == 1;
  if (uds ? g_wvNet.send(fd, rq1, sizeof rq1, 0) != (long)sizeof rq1 : g_wvNet.send(fd, rq0, sizeof rq0, 0) != (long)sizeof rq0)
    return -1;
  u32 until = nowMs() + 400u;
  while (nowMs() < until) {
    u8 h[6], b[64];
    if (!wvRecvAll(fd, h, 6))
      return -3;  // the socket's 300 ms ran out (or the gateway closed: the next send says so)
    u32 len = (u32)h[0] << 24 | (u32)h[1] << 16 | (u32)h[2] << 8 | h[3], ctrl = (u32)(h[4] << 8 | h[5]);
    if (len > sizeof b || !wvRecvAll(fd, b, len))
      return -1;
    if (ctrl == 0x12) {  // alive check
      static const u8 alive[8] = { 0, 0, 0, 2, 0, 0x13, 0, 0xf4 };
      g_wvNet.send(fd, alive, sizeof alive, 0);
      continue;
    }
    if (ctrl != 1 || len < 3 || b[0] != 0x12 || b[1] != 0xf4)
      continue;  // the gateway's acknowledgement (ctrl 2) and other answers
    if (b[2] == 0x7f) {
      if (len >= 5 && b[4] == 0x78)
        continue;  // pending
      g_wvRpmNrc = len >= 5 ? b[4] : 0;
      return -2;
    }
    if (!uds && len >= 6 && b[2] == 0x41 && b[3] == 0x0c)
      return (int)(((u32)b[4] << 8 | b[5]) >> 2);
    if (uds && len >= 7 && b[2] == 0x62 && b[3] == 0xf4 && b[4] == 0x0c)
      return (int)(((u32)b[5] << 8 | b[6]) >> 2);
  }
  return -3;
}
void *wvRpmThread(void *) {
  u32 misses = 0;
  for (;;) {
    if (g_wvMode != 1) {
      usleep(300000);
      continue;
    }
    int lease = wvLease();
    if (lease < 0) {
      g_wvRpmBusy++;
      g_wvRpmState = WV_RPM_BUSY;
      usleep(150000);  // a gauge app holds the gateway: its turn
      continue;
    }
    int fd = wvConnect();
    if (fd < 0) {
      close(lease);
      g_wvRpmConnNo++;
      g_wvRpmState = WV_RPM_NOGW;
      if (g_log && g_wvRpmFail++ < 3)
        g_log("CarPlayMenu: HUD: wide view: the revs: the diagnostic gateway does not answer (6801)");
      usleep(g_wvRpmFail > 5 ? 5000000 : 1000000);
      continue;
    }
    g_wvRpmConnOk++;
    u32 until = nowMs() + 400u;
    while (g_wvMode == 1 && nowMs() < until) {
      int r = wvAskRpm(fd);
      if (r == -1)
        break;
      if (r >= 0 && r < 12000) {
        misses = 0;
        g_wvRpmAns++;
        g_wvRpmState = WV_RPM_OK;
        g_wvRpm = (u32)r, g_wvRpmMs = nowMs() | 1u;
        wvDriveWrite();
        if (g_log && g_wvRpmN++ == 0) {
          char m[100];
          snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: the revs from the DME: %d rpm (%s)", r, g_wvRpmAsk ? "22 f40c" : "01 0c");
          g_log(m);
        }
      } else if (r < 0) {
        if (r == -2)
          g_wvRpmNeg++;
        g_wvRpmState = r == -2 ? WV_RPM_REFUSED : WV_RPM_SILENT;
        if (g_log && g_wvRpmFail++ < 6) {
          char m[120];
          snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: the revs: the DME %s %s", r == -2 ? "refused" : "did not answer",
                   g_wvRpmAsk ? "22 f40c" : "01 0c");
          g_log(m);
        }
        if (++misses >= 3) {  // the other way of asking
          misses = 0;
          g_wvRpmAsk ^= 1u;
        }
        if (r == -3)
          break;  // a new connection for the next turn
      }
      usleep(80000);
    }
    close(fd);
    close(lease);
    usleep(60000);
  }
  return 0;
}
void wvRpmStart() {
  if (g_wvRpmThread || !wvNetLoad()) {
    if (!g_wvNet.ok)
      g_wvRpmState = WV_RPM_NOSOCK;
    return;
  }
  g_wvRpmThread = true;
  int t;
  if (pthread_create(&t, 0, wvRpmThread, 0) != 0 && g_log)
    g_log("CarPlayMenu: HUD: wide view: the revs: thread failed");
}
// beta.18 (car 12/16: the debug lines had pushed the start-up lines out of the 32 KB log, so nothing said whether the position, GPS,
// climate, mode and revs came): one line every 30 s with all of it
u32 g_wvStatMs;
void wvStatusTick() {
  u32 now = nowMs();
  if (g_wvStatMs && now - g_wvStatMs < 30000u)
    return;
  g_wvStatMs = now | 1u;
  if (!g_log)
    return;
  static const char *const st[] = { "not asked (no Sport yet)", "no socket calls", "a gauge app holds the gateway", "no gateway",
                                    "the DME refuses", "the DME does not answer", "ok" };
  char m[400];
  snprintf(m, sizeof m,
           "CarPlayMenu: HUD: wide view status: position %u, GPS %u (fix %u), climate %u, mode %d (%u messages), revs: %s (%s; "
           "connections %u ok / %u not, answers %u, refusals %u (last %02x), gateway busy %u, last %u rpm)",
           g_wvPosN, g_wvGpsN, g_wvGpsFix, g_wvClN, g_wvMode, g_wvModeN, st[g_wvRpmState], g_wvRpmAsk ? "22 f40c" : "01 0c",
           g_wvRpmConnOk, g_wvRpmConnNo, g_wvRpmAns, g_wvRpmNeg, g_wvRpmNrc, g_wvRpmBusy, g_wvRpm);
  g_log(m);
}
// MOST capture (switch most_capture, menu "MOST 기록"): every message that changed, to /dev/shmem/carplaymenu-most.log, to find
// where the climate (temperatures, A/C, fan, seat and steering wheel heating) comes from. A line: "<ms> <fb>.<inst> <fkt> <op> <len>:
// <hex of the first 32 bytes>"; a repeat with the same bytes is left out (a 1024-entry table of the last bytes' FNV per message);
// the HUD's own FBlock (82) left out; 1 MB at most. The switch is read when the HMI starts (restart to apply).
const char *const kWvMostFile = "/dev/shmem/carplaymenu-most.log";
int g_wvCapFd = -2;  // -2 not decided yet, -1 off
u32 g_wvCapBytes, g_wvCapKey[1024], g_wvCapSum[1024];
void wvCapture(u32 fb, u32 inst, u32 fkt, u32 op, const u8 *d, u32 n) {
  if (g_wvCapFd == -2) {
    int f = open("/var/opt/hmi/data/rw/carplaymenu/most_capture", 0);
    if (f < 0) {
      g_wvCapFd = -1;
      return;
    }
    close(f);
#if defined(__arm__)
    g_wvCapFd = open(kWvMostFile, 0x301, 0666);
#else
    g_wvCapFd = open(kWvMostFile, 0x241, 0666);
#endif
    if (g_log)
      g_log(g_wvCapFd >= 0 ? "CarPlayMenu: HUD: MOST capture on: /dev/shmem/carplaymenu-most.log (changed messages, 1 MB at most)"
                           : "CarPlayMenu: HUD: MOST capture: the file could not be opened");
  }
  if (g_wvCapFd < 0 || fb == kFBlock || g_wvCapBytes > (1u << 20))
    return;
  u32 key = (fb << 24) | (inst << 16) | (fkt << 4) | (op & 0xf), sum = 2166136261u ^ n;
  for (u32 i = 0; i < n; i++)
    sum = (sum ^ d[i]) * 16777619u;
  u32 h = ((key * 2654435761u) >> 22) & 1023u;
  for (u32 k = 0; k < 8; k++, h = (h + 1) & 1023u) {  // a short probe: the table is a filter, not a record
    if (g_wvCapKey[h] == key + 1) {
      if (g_wvCapSum[h] == sum)
        return;  // the same bytes again
      break;
    }
    if (!g_wvCapKey[h])
      break;
  }
  g_wvCapKey[h] = key + 1, g_wvCapSum[h] = sum;
  char b[180];
  int k = snprintf(b, sizeof b, "%u %02x.%02x %03x %x %u:", nowMs(), fb, inst, fkt, op, n);
  static const char hx[] = "0123456789abcdef";
  for (u32 i = 0; i < n && i < 32 && k + 4 < (int)sizeof b; i++) {
    b[k++] = ' ';
    b[k++] = hx[d[i] >> 4];
    b[k++] = hx[d[i] & 15];
  }
  if (n > 32 && k + 4 < (int)sizeof b)
    b[k++] = ' ', b[k++] = '.', b[k++] = '.';
  b[k++] = '\n';
  long w = write(g_wvCapFd, b, (u32)k);
  if (w > 0)
    g_wvCapBytes += (u32)w;
}
void onData(void *, void *is) {'''

HUD = [
    # 0.2.0-beta.18: the car types of a MINI with a HUD only (cpm.cpp kCars above): "mini_6wb" = the MINI box on the 6WB layout;
    # no file / "auto" = MINI (this release is for a MINI; the 12/16 log showed "BMW 6WA" after the HMI's data was reset)
    ("  else if (wordIs(w, \"mini\"))\n    g_car = kCarMini;\n",
     "  else if (wordIs(w, \"mini_6wb\") || wordIs(w, \"mini6wb\"))\n    g_car = kCarMini, g_mini6wb = true;  // Wide View beta.18\n"
     "  else if (wordIs(w, \"mini\"))\n    g_car = kCarMini;\n"
     "  if (g_car == kCarAuto)\n    g_car = kCarMini;  // Wide View beta.18: a MINI release\n"),
    ("void readCar() {\n", "bool g_mini6wb;  // Wide View beta.18: car type MINI 6WB + HUD\nvoid readCar() {\n"),
    ("  if (fd < 0 && (g_car == kCar6wa || g_car == kCarMini)) {",
     "  if (fd < 0 && g_mini6wb) {  // Wide View beta.18\n    use6wb(\"car type MINI 6WB + HUD\");\n    return;\n  }\n"
     "  if (fd < 0 && (g_car == kCar6wa || g_car == kCarMini)) {"),
    # beta.18: the debug log's "HUD seen ... fkt c05 op d" lines (the HUD's answers to clusterhud's picture parts, 20+ per picture)
    # filled the 32 KB log in minutes (car 12/16): left out
    ("    dbgMsg(src == g_self ? \"echo\" : dst == g_self ? \"in  \" : \"seen\", src, dst, fkt, op, p, len);\n",
     "    if (!(fkt == 0xC05 && op == kOpResultAck && src != g_self && dst != g_self))  // Wide View beta.18: not the picture answers\n"
     "      dbgMsg(src == g_self ? \"echo\" : dst == g_self ? \"in  \" : \"seen\", src, dst, fkt, op, p, len);\n"),
    ("void onData(void *, void *is) {", HUD_RX),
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
     "    if (fb == 0x05)\n"
     "      wvDriveTick();\n"
     "    wvStatusTick();  // Wide View beta.18: one status line every 30 s\n"
     "    if (fb != kFBlock) {\n      // 1.5.1: answers"),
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
     '  int fd = open(kHudCar, 0);\n  if (fd < 0)\n    return 5;  // Wide View beta.18: MINI 6WA + HUD'),
    ('    if (!*b && !*a)\n      return k;\n  }\n  return 0;\n}',
     '    if (!*b && !*a)\n      return k;\n  }\n  return 5;  // Wide View beta.18: "auto" or another word = MINI 6WA + HUD\n}'),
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
     "void wvNoMap() {\n"
     "  static const char *const mv[2][2] = { { \"hud_video\", \"hud_video.off\" }, { \"alt_screen\", \"alt_screen.off\" } };\n"
     "  char a[128], b[128];\n"
     "  for (int i = 0; i < 2; i++) {\n"
     "    snprintf(a, sizeof a, \"%s/%s\", kCfgDir, mv[i][0]);\n"
     "    snprintf(b, sizeof b, \"%s/%s\", kCfgDir, mv[i][1]);\n"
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
BOOT = [
    ("  rm -f $D/restart_asked\n  if [ $n -ge 3 ]; then\n",
     "  rm -f $D/restart_asked\n"
     "  if [ $n -ge 2 ] && [ ! -f $D/wideview_off ]; then  # Wide View 0.2 (Carplay-Hud-Wide-View v2/patch20.py)\n"
     "    echo 1 > $D/wideview_off; echo $n > $D/wv_guard_off\n"
     "    glog \"WIDE VIEW OFF: $n failed boots in a row; Wide View stays off until its menu row is ticked again\"\n"
     "  fi\n"
     "  if [ $n -ge 3 ]; then\n"),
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
        os.path.join(root, 'plugin', 'boot.sh'): edited(rd(os.path.join(root, 'plugin', 'boot.sh')), BOOT, 'boot.sh'),
        os.path.join(root, 'plugin', 'restart.sh'): RESTART,
    }
    for p, t in out.items():
        with open(p, 'w', encoding='utf-8') as f:
            f.write(t)
    for f in ('rgwide.cpp', 'rgwide.h', 'rgadas.h'):
        shutil.copy(os.path.join(HERE, f), os.path.join(src, f))
    for f in ('wideview.h', 'wideview_assets.h', 'wvcars.h'):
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
    sys.path.insert(0, HERE)
    import menu20
    menu20.apply(root)  # the car menu: Wide View's rows, everything in Korean
    print('[patch20] Wide View applied to %s (rghook.c, rgchs.c, hud.h, cpm.cpp, build.sh, menu; rgwide.cpp, rgadas.h, wideview.h)' % root)


if __name__ == '__main__':
    main()
