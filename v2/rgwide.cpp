// rgwide.cpp — CarPlay HUD Wide View for nbtevo-carplay-advanced 2.0 (librghook-chs.so). See rgwide.h.
// The renderer is device/wideview.h's namespace wv (WV_CORE_ONLY: none of its 1.6.x MOST glue); this file is the 2.0 glue:
// rg_view + rg_wide -> wv::View -> 248 x 116 ARGB1555 -> ARGB8888 -> chs_bitmap(HUD, MAP).
// Freestanding like rgchsdraw.cpp: no division by a variable (udiv below), no static constructors, no libc beyond snprintf.
extern "C" {
#include "clusterhud.h"
#include "rgview.h"
#include "rgwide.h"
#include "sckind.h"
int snprintf(char *, __SIZE_TYPE__, const char *, ...);
char *getenv(const char *);
#ifndef WV_SIM
void *dlopen(const char *, int);
void *dlsym(void *, const char *);
int unlink(const char *);
int getpid(void);         // 1.0.9: one Wide View at a time (wvOtherOwner)
int kill(int, int);
long time(long *);        // 1.0.9: the car's crossing from the head unit's clock (seconds), not mm-ipod's start
#endif
}

typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned u32;
typedef int s32;
static u32 udiv(u32 a, u32 b) {  // QNX's libc has no __aeabi_uidiv: shift and subtract
  u32 q = 0, r = 0;
  for (int i = 31; i >= 0; i--) {
    r = (r << 1) | ((a >> i) & 1u);
    if (r >= b) {
      r -= b;
      q |= 1u << i;
    }
  }
  return q;
}

// the head unit's clock in seconds for the car's crossing (so it carries on where it was when mm-ipod starts again); the simulator: ms / 1000
u32 wallSec(u32 now) {
#ifdef WV_SIM
  return udiv(now, 1000u);
#else
  long t = time(0);
  return t > 0 ? (u32)t : udiv(now, 1000u);
#endif
}

#define WV_CORE_ONLY
#define WV_ART 0  // no album art on 2.0 yet (0.1.0-beta.7: off)
#include "wideview.h"


// the song playing now in the empty row under the divider: always in the Android Auto build (-DWV_SONG_ALWAYS), in the simulator
// by its Android Auto toggle (wv20_wasm.cpp), else only when the menu's 다음 턴 is off
#if defined(WV_SONG_ALWAYS)
#define WV_AA_SONG true
#elif defined(WV_SIM)
#define WV_AA_SONG g_simSongAlways
#else
#define WV_AA_SONG false
#endif
namespace {

// ---------------------------------------------------------------- the menu's switches (carplaymenu/, every 5 s)
int cfgRead(const char *name, char *buf, u32 cap) {  // as rgchs.c rgc_cfg_read: $RGHOOK_CFG (tests), then the menu's folder
  const char *dirs[3] = { getenv("RGHOOK_CFG"), "/var/opt/hmi/data/rw/carplaymenu", "/fs/sda1/opt/hmi/data/ID5/carplaymenu" };
  char p[192];
  for (u32 i = 0; i < 3; i++) {
    if (!dirs[i] || !dirs[i][0])
      continue;
    snprintf(p, sizeof p, "%s/%s", dirs[i], name);
    int n = rg_file_read(p, buf, cap);
    if (n >= 0)
      return n;
  }
  return -1;
}
bool has(const char *name) {
  char t[8];
  return cfgRead(name, t, sizeof t) >= 0;
}
void say(const char *s) { rg_log_line(s); }

// ---------------------------------------------------------------- the speed cameras, the zones, the GPS (0.2 phase 3)
#include "rgadas.h"
// ---------------------------------------------------------------- crash-loop guard (0.2.0-beta.2)
// mm-ipod with our code dying again and again (each start soon after the last) would leave the iPhone unconnected and can bring the
// watchdog's reset. /dev/shmem (gone at every boot, kept across mm-ipod restarts) holds "wvstart <count> <ms>": the count of Wide View
// starts each within 90 s of the one before (CLOCK_MONOTONIC: one clock for every process since the boot), back to 0 once Wide View
// has run 60 s. At 4 Wide View stays off until the next boot, and the log says so. boot.sh's guard covers whole failed boots.
const char *const kCrashFile = "/dev/shmem/carplaymenu-wvstart";
bool g_crashOff, g_crashChecked, g_crashCleared;
u32 numAt(const char *&q) {
  while (*q == ' ')
    q++;
  u32 x = 0;
  while (*q >= '0' && *q <= '9')
    x = x * 10u + (u32)(*q++ - '0');
  return x;
}
void crashWrite(u32 n, u32 now) {
  char b[40];
  snprintf(b, sizeof b, "wvstart %u %u\n", n, now);
  rg_file_write(kCrashFile, b);
}
void crashCheck(u32 now) {
  if (g_crashChecked)
    return;
  g_crashChecked = true;
  char b[40];
  u32 n = 0, last = 0;
  int k = rg_file_read(kCrashFile, b, sizeof b);
  if (k > 8 && b[0] == 'w' && b[1] == 'v' && b[2] == 's') {
    const char *q = b + 7;
    n = numAt(q);
    last = numAt(q);
  }
  if (n && now - last > 90000u)
    n = 0;  // long enough since the last start: an ordinary reconnect, not a loop
  if (n >= 4) {
    g_crashOff = true;
    char m[150];
    snprintf(m, sizeof m, "wide view: OFF until the next boot: mm-ipod started %u times in a row, each within 90 s, Wide View never ran a minute", n);
    say(m);
    return;  // the count stays: every further start in this boot stays off too
  }
  crashWrite(n + 1, now);
}
void crashStable(u32 now, u32 t0) {
  if (g_crashCleared || g_crashOff || now - t0 < 60000u)
    return;
  g_crashCleared = true;
  crashWrite(0, now);
}

// a menu choice kept as one digit in a switch file (menu20_cpm.inc WvPick): lo..hi, else dflt
u8 cfgDigit(const char *name, u8 lo, u8 hi, u8 dflt) {
  // beta.42 (the user 12/17: the menu's 5000 rpm did not flash at 5200): rg_file_read keeps a byte for the NUL, so cap 1 read nothing
  // and every pick fell back to its default (hud_shift always 6000 rpm since beta.29, hud_car_move_min always 5 minutes since beta.26)
  char d[4] = { 0 };
  return cfgRead(name, d, sizeof d) >= 1 && d[0] >= '0' + lo && d[0] <= '0' + hi ? (u8)(d[0] - '0') : dflt;
}

struct Opts {
  bool on, eta, lanes, song, addr, blink, move, clim, tacho, gear, modeWord, glow;
  // beta.64 (the user 12/18: the menu in 경로 안내중 / 안심 주행중, each 상단 / 하단): the no-route ones (rgw_step puts them in place of
  // song / clim / tacho / gear without a route), the next turn (was eta's), the cameras with and without a route, the drive time
  bool songF, climF, tachoF, gearF, next, adasR, adasF, drive;
  u8 car, paint;  // car 1..5 f56 f55 f57 f54 f60; paint (beta.19): 0 the line art, 1.. the model's paint (wideview_color_<model>)
  u8 mid;          // no car: 0 the song always, 1 on a change, 2 nothing
  u8 tag;          // 12/19 wideview_tag: 0 Made by. Musthav (no file), 1 "nn" MINI. NOT NORMAL, 2 "love" MINI. BIG LOVE, 3 "off" nothing
  u8 theme;        // 12/19 wideview_theme: 0 plain (no file), 1 "winter" (snowman + snow without a route)
  u8 moveMin;      // beta.26: the car's crossing time without a route, 1..5 minutes (hud_car_move_min, no file 5)
  bool shiftView;  // 1.0.11: hud_shiftview present = the whole picture is the shift gauge (wideview.h drawShift)
  u8 shift;        // beta.29: the shift light, 0 off, 1..4 = 5000/5500/6000/6500 rpm (hud_shift, no file 3)
  int tz;       // minutes east of UTC for the arrival time made from 0x5201 field 5 (switch hud_tz, as 1.6's; default 540 KST)
};
Opts g_o;
u32 g_optMs;
const Opts &opts(u32 now) {
  if (!g_optMs || now - g_optMs >= 5000u) {
    g_optMs = now ? now : 1;
    g_o.on = !has("wideview_off") && !g_crashOff;
    g_o.eta = !has("hud_eta_off");
    g_o.lanes = !has("hud_lanes_off");
    g_o.song = !has("hud_song_off");
    g_o.addr = !has("hud_offnavi_off");
    g_o.blink = !has("hud_blink_off");
    g_o.move = !has("hud_car_move_off");
    g_o.moveMin = cfgDigit("hud_car_move_min", 1, 5, 5);
    g_o.shift = cfgDigit("hud_shift", 0, 4, 3);
    g_o.shiftView = has("hud_shiftview");
    g_o.clim = !has("hud_climate_off");
    g_o.tacho = !has("hud_tacho_off");
    g_o.gear = !has("hud_gear_off");  // beta.35
    g_o.modeWord = !has("hud_mode_word_off");  // beta.42
    g_o.glow = wv::g_glow = !has("hud_glow_off");  // 1.0.31: the arrow's glow (ticked by default)
    g_o.songF = !has("free_song_off"), g_o.climF = !has("free_climate_off"), g_o.tachoF = !has("free_tacho_off");  // beta.64
    g_o.gearF = !has("free_gear_off"), g_o.next = !has("hud_next_off"), g_o.drive = !has("free_drive_off");
    g_o.adasR = !has("hud_adas_off"), g_o.adasF = !has("free_adas_off");
    char z[12] = { 0 };
    int zn = cfgRead("hud_tz", z, sizeof z - 1);
    g_o.tz = 540;
    if (zn > 0) {
      int k = 0, sg = 1, v = 0;
      while (k < zn && (z[k] == ' ' || z[k] == '+' || z[k] == '-'))
        sg = z[k++] == '-' ? -1 : sg;
      bool any = false;
      for (; k < zn && z[k] >= '0' && z[k] <= '9' && v < 10000; k++)
        v = v * 10 + (z[k] - '0'), any = true;
      if (any && v <= 840)
        g_o.tz = sg * v;
    }
    char w[8] = { 0 };
    int n = cfgRead("wideview_car", w, sizeof w);
    for (int i = 0; i < n && i < 7; i++)
      if (w[i] >= 'A' && w[i] <= 'Z')
        w[i] = (char)(w[i] - 'A' + 'a');
    static const char *const names[5] = { "f56", "f55", "f57", "f54", "f60" };
    g_o.car = 0;
    g_o.mid = w[0] == 'c' && w[1] == 'h' && w[2] == 'g' ? 1 : w[0] == 'n' && w[1] == 'i' && w[2] == 'l' ? 2 : 0;
    for (u32 i = 0; i < 5; i++)
      if (n >= 3 && w[0] == names[i][0] && w[1] == names[i][1] && w[2] == names[i][2])
        g_o.car = (u8)(i + 1);
    {
      char t[8] = { 0 };
      int tn = cfgRead("wideview_tag", t, sizeof t - 1);
      while (tn > 0 && (t[tn - 1] == '\n' || t[tn - 1] == '\r' || t[tn - 1] == ' '))
        t[--tn] = 0;
      g_o.tag = (tn == 1 && t[0] == '1') || (tn == 2 && t[0] == 'n' && t[1] == 'n') ? 1  // the car menu writes "0".."3"
              : (tn == 1 && t[0] == '2') || (tn == 4 && t[0] == 'l' && t[1] == 'o' && t[2] == 'v' && t[3] == 'e') ? 2
              : (tn == 1 && t[0] == '3') || (tn == 3 && t[0] == 'o' && t[1] == 'f' && t[2] == 'f') ? 3 : 0;
    }
    {
      char t[12] = { 0 };  // 12/20: "country" 등 7글자 낱말도
      int tn = cfgRead("wideview_theme", t, sizeof t - 1);
      while (tn > 0 && (t[tn - 1] == '\n' || t[tn - 1] == '\r' || t[tn - 1] == ' '))
        t[--tn] = 0;
      g_o.theme = tn > 0 ? wv::themeOf(t) : 0;  // 12/20: 0..8 (계절 테마 3..8)
    }
    g_o.paint = 0;
    if (g_o.car) {  // beta.19: the paint chosen for this model, a number ("3"), none = the line art
      char f[24] = "wideview_color_", c[8] = { 0 };
      wv::scat(f, sizeof f, names[g_o.car - 1]);
      int cn = cfgRead(f, c, sizeof c - 1);
      u32 k = 0;
      for (int i = 0; i < cn && c[i] >= '0' && c[i] <= '9' && k < 100; i++)
        k = k * 10 + (u32)(c[i] - '0');
      if (k <= kWvCarPics[g_o.car - 1].n)
        g_o.paint = (u8)k;
    }
  }
  return g_o;
}

// ---------------------------------------------------------------- the climate (0.2.0-beta.4)
// /dev/shmem/carplaymenu-climate: "clim1 <seq> <driver t> <passenger t> <A/C> <AUTO> <fan> <seat L> <seat R> <wheel>\n" (temperatures
// in tenths, 0 LO, 999 HI; -1 not known), written by the HMI when it hears the climate change on MOST (where it comes from: the MOST
// capture, menu "MOST 기록"). A new seq shows the climate row for 4 s; the first one seen (the HMI's state at the start) does not.
const char *const kClimFile = "/dev/shmem/carplaymenu-climate";
struct Clim {
  u32 seq;
  int v[8];
};
Clim g_cl;
bool g_clSeen;
u32 g_clMs, g_clUntil;
int sNum(const char *&q) {
  while (*q == ' ')
    q++;
  bool neg = *q == '-';
  if (neg)
    q++;
  int x = 0;
  while (*q >= '0' && *q <= '9')
    x = x * 10 + (*q++ - '0');
  return neg ? -x : x;
}
bool climNow(u32 now) {  // the climate row up (read at most every 300 ms)
  if (!g_clMs || now - g_clMs >= 300u) {
    g_clMs = now ? now : 1;
    char b[96];
    int n = rg_file_read(kClimFile, b, sizeof b);
    if (n > 8 && b[0] == 'c' && b[1] == 'l' && b[2] == 'i' && b[3] == 'm' && b[4] == '1' && b[n - 1] == '\n') {
      const char *q = b + 5;
      u32 seq = (u32)sNum(q);
      if (seq != g_cl.seq || !g_clSeen) {
        g_cl.seq = seq;
        bool any = false;
        for (int i = 0; i < 8; i++)
          g_cl.v[i] = sNum(q), any = any || g_cl.v[i] != -1;
        if (g_clSeen && any)  // beta.17: the HMI's baseline (all -1) is not a change to show
          g_clUntil = (now + 4000u) | 1u;
        g_clSeen = true;
      }
    }
  }
  if (g_clUntil && (int)(g_clUntil - now) <= 0)
    g_clUntil = 0;
  return g_clUntil != 0;
}

// ---------------------------------------------------------------- Sport mode's rev counter (0.2.0-beta.5)
// /dev/shmem/carplaymenu-drive: "drv1 <seq> <mode: 1 Sport, 2 Green, 0 Mid, -1 not known> <rpm>\n", written by the HMI from MOST (where the
// driving mode and the revs come from: the MOST capture). Read at most every 100 ms; older than 2 s = not known (no rev counter).
const char *const kDriveFile = "/dev/shmem/carplaymenu-drive";
u32 g_drSeq, g_drSeenMs, g_drMs, g_drRpm, g_drGear;  // g_drGear (beta.35): 05/00 228's raw byte, 0 not known
u32 g_drSm;  // beta.62: the fifth field, 1 S, 2 M (0 neither or not known; an older HMI writes none)
int g_drSport = -1;
u32 g_drPrevRpm, g_drPrevMs;  // 1.0.11: the sample before the last (its rpm, when seen): the slope for the shift gauge
u32 g_drGap = 100u;           // 1.0.11: the file read at most this often (the shift gauge: every cycle)
bool sportNow(u32 now) {
  if (!g_drMs || now - g_drMs >= g_drGap) {
    g_drMs = now ? now : 1;
    char b[64];
    int n = rg_file_read(kDriveFile, b, sizeof b);
    if (n > 6 && b[0] == 'd' && b[1] == 'r' && b[2] == 'v' && b[3] == '1' && b[n - 1] == '\n') {
      const char *q = b + 4;
      u32 seq = (u32)sNum(q);
      int sp = sNum(q), r = sNum(q), gr = sNum(q), sm = sNum(q);  // an older HMI writes no gear (nor S / M): 0
      if (seq != g_drSeq) {
        u32 nr = r > 0 ? (u32)r : 0;
        if (nr != g_drRpm)
          g_drPrevRpm = g_drRpm, g_drPrevMs = g_drSeenMs;
        g_drSeq = seq, g_drSport = sp, g_drRpm = nr, g_drGear = gr > 0 && gr < 255 ? (u32)gr : 0;
        g_drSm = sm == 1 || sm == 2 ? (u32)sm : 0;
        g_drSeenMs = now ? now : 1;
      }
    }
  }
  return g_drSport == 1 && g_drSeenMs && now - g_drSeenMs < 2000u;
}
// ---------------------------------------------------------------- the gear (0.2.0-beta.35)
// 05/00 228's raw byte. beta.46 (car 12/17, MINI, driving in D with the live view and a mark at every gear the cluster showed: 4 = 08,
// 2 = 06, 1 = 05, 3 = 07, 5 = 09): 1 N, 2 R, 3 P, 4 + n = the forward gear n engaged (Sq00ky/NBT-AAD's readme "4..14 forward"; 5 was
// read as D, but it is the first gear). D and S are not told apart by it (the parked "sequential = 6" was the second gear held). So
// (the user, 12/17): P / R / N for 4 s after a change; D for 4 s only when a forward gear comes after P / R / N (or nothing known),
// never again while driving: beta.47 (the user 12/17: "D came again every time the car stopped": beta.46 tied D to the first gear,
// which comes back at every stop). The gears themselves show nothing in D (until 0.2.0-beta.45 grey numbers), their number is kept for
// S n / M n once S and M are found. The gear itself in the log.
// beta.62 (the user 12/18; the car's log 19:30 through the MOST tunnel): S and M from the HMI (EGS 401d / 4025, drv1's fifth field):
// in S or M the letter and the gear (05/00 228 - 4) stay while selected; M's triangle lit 1.5 s after a shift up / down; out of S / M
// into D: D for 4 s (a change of the lever).
u32 g_gearLast, g_gearMs, g_smLast, g_smNumLast, g_smShiftMs;
bool g_smUp;
void gearView(wv::View &v, u32 now) {
  v.gear = 0, v.gearNum = 0, v.gearRaw = 0, v.gearUp = v.gearDown = false;
  u32 g = g_drSeenMs && now - g_drSeenMs < 2000u ? g_drGear : 0;
  bool fwd = g >= 4 && g <= 14;
  u32 sm = fwd && g_drSeenMs && now - g_drSeenMs < 2000u ? g_drSm : 0;
  if (sm != g_smLast) {
    static u32 n;
    if (n++ < 60) {
      char m[80];
      snprintf(m, sizeof m, "wide view: gear %s (gear %u)", sm == 1 ? "S" : sm == 2 ? "M" : "out of S / M", fwd ? g - 4 : 0);
      say(m);
    }
    if (!sm && fwd)
      g_gearMs = now ? now : 1;  // S / M -> D: D for 4 s
    g_smLast = sm, g_smNumLast = fwd ? g - 4 : 0, g_smShiftMs = 0;
  }
  if (g != g_gearLast) {
    static u32 n;
    if (n++ < 60) {
      char m[100];
      if (fwd)
        snprintf(m, sizeof m, "wide view: gear %u: forward, gear %u engaged", g, g - 4);
      else
        snprintf(m, sizeof m, "wide view: gear %u%s", g,
                 g == 0 ? " (not known)" : g == 1 ? " N" : g == 2 ? " R" : g == 3 ? " P" : " (not known yet: shown as its number)");
      say(m);
    }
    bool wasFwd = g_gearLast >= 4 && g_gearLast <= 14;
    if (!(fwd && wasFwd))  // beta.47: a gear change while driving (stops included) is no change of the lever
      g_gearMs = now ? now : 1;
    g_gearLast = g;
  }
  if (!g)
    return;
  if (sm) {
    u32 num = g - 4;
    if (sm == 2 && num != g_smNumLast && g_smNumLast) {
      g_smUp = num > g_smNumLast;
      g_smShiftMs = now ? now : 1;
    }
    g_smNumLast = num;
    v.gear = sm == 1 ? wv::kGearS : wv::kGearM;
    v.gearNum = (u8)num;
    if (sm == 2 && g_smShiftMs && now - g_smShiftMs < 1500u)
      (g_smUp ? v.gearUp : v.gearDown) = true;
    return;
  }
#ifdef WV_SIM  // the simulator only (S and M are not known from the car yet): 0x40 + n = S (gear n, 0 none), 0x60 + n = M
  if (g >= 0x40 && g < 0x80) {
    v.gear = g < 0x60 ? wv::kGearS : wv::kGearM;
    v.gearNum = (u8)(g & 0x1f);
    return;
  }
#endif
  bool fresh = g_gearMs && now - g_gearMs < 4000u;
  u8 k = g == 1 ? wv::kGearN : g == 2 ? wv::kGearR : g == 3 ? wv::kGearP : fwd ? wv::kGearD : wv::kGearRaw;
  if (!fresh)
    return;
  v.gear = k;
  if (k == wv::kGearRaw)
    v.gearRaw = (u8)g;
}
// 1.0.11 (the user 12/21: the shift gauge alone, the revs as fast as they go): the whole picture is the gauge. The revs come from the
// HMI as for Sport's rev counter, but in every mode and asked faster there (hud_rx.inc: MOST every 50 ms while hud_shiftview is
// present); this side reads the file every cycle (rgchs.c's worker runs every 40 ms then: rgw_fast) and sends a picture as soon as
// the HUD has taken the last one. A picture takes 200-400 ms to the HUD, so the bar and the lamps show the revs that far ahead (the
// last slope, at most 150 ms, never more than 400 rpm away); the number is the revs as last read.
void shiftFill(wv::View &v, const Opts &o, u32 now) {
  v.shiftView = true;
  bool live = g_drSeenMs && now - g_drSeenMs < 1000u && g_drRpm;
  v.svNone = !live;
  u32 target = o.shift ? 4500u + 500u * o.shift : 6500u;  // the menu's 변속 표시 회전수 (끄기: 6500)
  v.svTarget = target / 100u;
  if (live) {
    u32 r = g_drRpm;
    v.svRpm = (r + 25u) / 50u * 5u;  // the number per 50 rpm
    int ahead = (int)r;
    u32 dt = g_drSeenMs - g_drPrevMs;
    if (g_drPrevMs && dt >= 20u && dt <= 200u) {
      int d = (int)r - (int)g_drPrevRpm;  // rpm over dt ms; 150 ms ahead
      u32 m = udiv((u32)(d < 0 ? -d : d) * 150u, dt);  // (udiv: no division by a variable)
      int lead = d < 0 ? -(int)m : (int)m;
      if (lead > 400)  // a jump or a missed sample does not flash the shift
        lead = 400;
      if (lead < -400)
        lead = -400;
      ahead += lead;
    }
    if (ahead < 0)
      ahead = 0;
    u32 a = (u32)ahead;
    u32 bar = (a + 125u) / 250u;
    v.svBar = bar > wv::kSvBarN ? wv::kSvBarN : bar;
    v.svShift = r >= target || a >= target;
    u32 from = target > 2000u ? target - 2000u : 0u;
    v.svLamps = a <= from ? 0u : (a - from) * 12u / 2000u;
    if (v.svLamps > 12u)
      v.svLamps = 12u;
    v.svFlashOff = v.svShift && (udiv(now, 250u) & 1u);
  }
  u32 g = g_drSeenMs && now - g_drSeenMs < 2000u ? g_drGear : 0;
  bool fwd = g >= 4 && g <= 14;
  u32 sm = fwd ? g_drSm : 0;
  v.svGearN = fwd ? (u8)(g - 4) : 0;
  // 1.0.12 (the user 12/21: "D, S, M 모두 단수, HUD 의 기어 표시처럼, 상시"): the HUD's gear box (gearBox), always; M's triangles 1.5 s
  // after a shift up / down. The mode's word beside it (the 구분선 모드 글씨 switch).
  static u32 s_num, s_shiftMs;
  static bool s_up;
  v.gear = g == 1 ? wv::kGearN : g == 2 ? wv::kGearR : g == 3 ? wv::kGearP
         : fwd ? (sm == 1 ? wv::kGearS : sm == 2 ? wv::kGearM : wv::kGearD) : 0;
  v.gearNum = v.svGearN;
  if (o.modeWord && g_drSeenMs && now - g_drSeenMs < 2000u)
    v.mode = g_drSport == 1 ? 3 : g_drSport == 2 ? 2 : g_drSport == 0 ? 1 : 0;
  if (fwd && s_num && v.svGearN != s_num) {
    s_up = v.svGearN > s_num;
    s_shiftMs = now ? now : 1;
  }
  s_num = fwd ? v.svGearN : 0;
  if (v.gear == wv::kGearM && s_shiftMs && now - s_shiftMs < 1500u)
    (s_up ? v.gearUp : v.gearDown) = true;
#ifdef WV_SIM  // the simulator only: 0x40 + n = S (gear n), 0x60 + n = M, as gearView
  if (g >= 0x40 && g < 0x80)
    v.gear = g < 0x60 ? wv::kGearS : wv::kGearM, v.gearNum = (u8)(g & 0x1f);
#endif
}
bool greenNow(u32 now) {  // Green mode (the same file; sportNow reads it)
  return g_drSport == 2 && g_drSeenMs && now - g_drSeenMs < 2000u;
}

// ---------------------------------------------------------------- the song (as the 1.6 glue: device/wideview.h wideTidy / wideSong)
bool songFeat(const char *q) {
  static const char *const keys[] = { "feat", "ft.", "ft ", "with " };
  while (*q == ' ')
    q++;
  for (u32 k = 0; k < 4; k++) {
    u32 i = 0;
    while (keys[k][i] && (q[i] | 0x20) == keys[k][i])
      i++;
    if (!keys[k][i])
      return true;
  }
  return false;
}
void tidy(const char *in, char *o, u32 cap) {  // brackets out, featuring kept as " (feat. ...)"; spaces tidied
  u32 k = 0;
  int depth = 0;
  bool sp = false, keep = false;
  for (const char *q = in; *q && k + 2 < cap; q++) {
    char c = *q;
    if (c == '(' || c == '[') {
      if (!depth && songFeat(q + 1)) {
        keep = true;
        if (k)
          o[k++] = ' ';
        o[k++] = '(';
        sp = false;
      }
      depth++;
      continue;
    }
    if ((c == ')' || c == ']') && depth) {
      if (--depth == 0 && keep) {
        o[k++] = ')';
        keep = false;
      }
      continue;
    }
    if (depth && !keep)
      continue;
    if (c == ' ') {
      sp = k > 0 && o[k - 1] != '(';
      continue;
    }
    if (sp && k + 2 < cap)
      o[k++] = ' ';
    sp = false;
    o[k++] = c;
  }
  if (keep && k + 1 < cap)
    o[k++] = ')';
  o[k] = 0;
  if (!k)
    wv::scopy(o, cap, in);
}
struct Song {
  bool init;
  u32 seen, until, start;  // start (beta.41): when the line came up (a long one stays until it has scrolled by)
  char line[200];
};
Song g_song;
// "가수 - 제목" for 5 s after the song changes (not for the first song of the session), else 0
const char *songLine(const rg_wide &w, bool on, u32 now) {
  Song &s = g_song;
  if (!s.init || !on) {
    s.init = true;
    s.seen = w.song_seq;
    s.until = 0;
    return 0;
  }
  if (w.song_known && w.song_seq != s.seen) {
    s.seen = w.song_seq;
    char tt[128], aa[128];
    tidy(w.title, tt, sizeof tt);
    tidy(w.artist, aa, sizeof aa);
    wv::scopy(s.line, sizeof s.line, aa);
    if (aa[0] && tt[0])
      wv::scat(s.line, sizeof s.line, " - ");
    wv::scat(s.line, sizeof s.line, tt);
    s.until = now + 5000u;
    s.start = now;
    if (!s.until)
      s.until = 1;
  }
  if (!s.until)
    return 0;
  if ((int)(now - s.until) >= 0) {
    s.until = 0;
    return 0;
  }
  return s.line[0] ? s.line : 0;
}

// "오후 3:07" / "3:07 PM" / "15:07" -> "15:07": the token with the colon, 12-hour words to 24
void etaClock(const char *s, char *out, u32 cap) {
  out[0] = 0;
  const char *c = s;
  while (*c && *c != ':')
    c++;
  if (!*c)
    return;
  const char *h = c;
  while (h > s && h[-1] >= '0' && h[-1] <= '9')
    h--;
  if (h == c || c[1] < '0' || c[1] > '9' || c[2] < '0' || c[2] > '9')
    return;
  u32 hh = 0;
  for (const char *q = h; q < c; q++)
    hh = hh * 10 + (u32)(*q - '0');
  bool pm = false, am = false;
  for (const char *q = s; *q; q++) {
    if ((q[0] == 'P' || q[0] == 'p') && (q[1] == 'M' || q[1] == 'm'))
      pm = true;
    if ((q[0] == 'A' || q[0] == 'a') && (q[1] == 'M' || q[1] == 'm'))
      am = true;
    if ((u8)q[0] == 0xec && (u8)q[1] == 0x98 && (u8)q[2] == 0xa4 && (u8)q[3] == 0xed && (u8)q[4] == 0x9b && (u8)q[5] == 0x84)
      pm = true;  // 오후
    if ((u8)q[0] == 0xec && (u8)q[1] == 0x98 && (u8)q[2] == 0xa4 && (u8)q[3] == 0xec && (u8)q[4] == 0xa0 && (u8)q[5] == 0x84)
      am = true;  // 오전
  }
  if (pm && hh < 12)
    hh += 12;
  if (am && hh == 12)
    hh = 0;
  char t[8];
  wv::utoa(t, sizeof t, hh % 100u);
  wv::scopy(out, cap, t);
  wv::scat(out, cap, ":");
  t[0] = c[1], t[1] = c[2], t[2] = 0;
  wv::scat(out, cap, t);
}

// the arrival time from 0x5201 field 5 (Unix seconds) and the time zone: "HH:MM" (no division by a variable)
void etaFromUnix(u32 eta, int tz, char *out, u32 cap) {
  out[0] = 0;
  if (eta < 946684800u)  // before 2000: not sent
    return;
  u32 t = eta + 86400u + (u32)(tz * 60);  // tz >= -14 h: a day added keeps it positive (the day itself does not matter)
  u32 d = t % 86400u, hh = d / 3600u, mm = d % 3600u / 60u;
  char a[4];
  wv::utoa(a, sizeof a, hh);
  wv::scopy(out, cap, a);
  char b[4] = { ':', (char)('0' + mm / 10u), (char)('0' + mm % 10u), 0 };
  wv::scat(out, cap, b);
}

// ---------------------------------------------------------------- one picture
wv::View g_v;
rg_wide g_w;
u32 g_argb[wv::W * wv::H];
u32 g_t0;  // the worker's first step: the driving time counts from the CarPlay session

void zero(void *p, u32 n) {
  for (u32 i = 0; i < n; i++)
    ((u8 *)p)[i] = 0;
}

// "4.3 km" / "850 m" / "12 km" -> metres (the iPhone's remaining distance, for the camera query's "beyond the destination")
// (a Korean iPhone sends "5.7" alone: units = field 9, 0 km 1 mi 2 m 3 yd 4 ft; car 12/16, it read 5 m and hid the cameras)
u32 remMetres(const char *s, u32 units) {
  u32 a = 0, f = 0, fd = 0;
  const char *q = s;
  while (*q == ' ')
    q++;
  if (*q < '0' || *q > '9')
    return 0;
  while (*q >= '0' && *q <= '9')
    a = a * 10u + (u32)(*q++ - '0');
  if (*q == '.' || *q == ',')
    for (q++; *q >= '0' && *q <= '9'; q++)
      if (fd < 1)
        f = (u32)(*q - '0'), fd++;
  while (*q == ' ')
    q++;
  if (q[0] == 'k' || q[0] == 'K')
    return a * 1000u + f * 100u;
  if (q[0] == 'm' && (q[1] == 'i' || q[1] == 'I'))
    return a * 1609u + f * 161u;
  if (!*q && units == 0)
    return a * 1000u + f * 100u;
  if (!*q && units == 1)
    return a * 1609u + f * 161u;
  return a;
}

// the camera / zone of this cycle into the picture (the 1.6 glue's wideAdas, device/wideview.h); computed at most every 250 ms
AdasView g_av;
bool g_avOk;
u32 g_avMs, g_secMax;
// 1.1.6: the warning the navigation app draws on the CarPlay screen (v2/scamplayer.cpp writes /dev/shmem/carplay-screencam:
// "scam1 <seq> <ms> <n> [<limit> <dist> <x> <y> <w> <err> <kind> <avg>]..."), read in place of the camera list when it is there.
// Shown after 2 reads in a row with the same limit, gone after 2 reads without it (or no new read for 4 s); between reads (one a
// second while a warning shows) the distance goes down with the car's speed. kind: 1 이동식 2 박스형 3 구간 4 후면 5 신호; a 구간 with
// the app's average speed is inside the section
struct ScreenCam {
  u32 seq, readMs, seenMs, gotMs;  // the last seq; when the file was read; when seq changed; when the shown values were read
  int hits, misses, limit, kind, avg;
  u32 avgMs;  // 1.1.33: when the average was last read
  int pendKind;  // 1.1.34: another kind read once (shown when read again)
  u32 drvMm, drvAt;  // 1.1.34: millimetres driven since the shown values were read, summed at drvAt
  u32 dist;
  bool on;
};
ScreenCam g_sc;
u32 screenCamDist();
// no new read for 4 s: the reader gets no pictures (1.1.34, the tester 12/28: the rear camera on the screen while pulling away hid the
// camera warning until the map came back): the warning stays, its distance going down with the car, until it is passed or 30 s on
// (an app in the background still sends pictures: there the warning goes after 2 reads without it)
void screenCamStale(ScreenCam &c) {
  if (c.on && c.seenMs && g_aNow - c.seenMs > 4000u && (g_aNow - c.seenMs > 30000u || !screenCamDist()))
    c.on = false, c.hits = 0;
}
bool numNext(const char *q) {  // a number follows (after spaces)
  while (*q == ' ')
    q++;
  return *q == '-' || (*q >= '0' && *q <= '9');
}
void screenCamRead() {
  ScreenCam &c = g_sc;
  if (c.readMs && g_aNow - c.readMs < 250u)
    return;
  c.readMs = g_aNow ? g_aNow : 1;
  char b[256];
  int n = rg_file_read("/dev/shmem/carplay-screencam", b, sizeof b - 1);
  // 1.1.18: the reader writes the file in place: a read in the middle of a write (no line end yet) is skipped
  const bool file = n >= 10 && b[0] == 's' && b[1] == 'c' && b[2] == 'a' && b[3] == 'm' && b[4] == '1' && b[n - 1] == '\n';
  static int s_file = -1;  // 1.1.17: the log says once whether the reader's file is there (and when it first comes)
  if (s_file != (file ? 1 : 0) && (s_file < 0 || file)) {
    s_file = file ? 1 : 0;
    say(file ? "wide view: screen camera: the reader's file is there (/dev/shmem/carplay-screencam)"
             : "wide view: screen camera: no reader's file yet (/dev/shmem/carplay-screencam)");
  }
  if (!file) {
    screenCamStale(c);
    return;
  }
  b[n] = 0;
  const char *q = b + 5;
  u32 seq = (u32)sNum(q);
  sNum(q);  // its clock
  int nw = sNum(q);
  if (seq == c.seq) {
    screenCamStale(c);
    return;
  }
  c.seq = seq, c.seenMs = g_aNow ? g_aNow : 1;
  if (nw <= 0) {
    if (++c.misses >= 2)
      c.on = false, c.hits = 0;
    return;
  }
  int lim = sNum(q), dist = sNum(q);
  for (int i = 0; i < 4; i++)  // x y w err
    sNum(q);
  int kind = numNext(q) ? sNum(q) : 0;  // 1.1.6 fields
  int avg = numNext(q) ? sNum(q) : -1;
  if (dist < 0)
    return;
  if (lim != c.limit)  // another warning: shown only once it is read twice too
    c.on = false, c.hits = 0;
  if (!c.on && c.gotMs && c.seenMs - c.gotMs > 4000u)  // the one read before is from long ago (another warning, minutes back)
    c.hits = 0;
  c.hits++;
  c.misses = 0;
  // 1.1.34 / 1.1.38: the word under the camera does not blink between kinds read by turns (sckind.h)
  if (c.on && lim == c.limit)
    kind = scKindPick(c.kind, &c.pendKind, kind);
  else
    c.pendKind = -1;
  // 1.1.33 (12/28 TMAP inside a section: the average read every other picture, 71 / -1 / 71 ...): the same section's last average stays
  // while it is not read, up to 5 s
  if (avg < 0 && kind == 3 && c.kind == 3 && lim == c.limit && c.avg >= 0 && c.avgMs && c.seenMs - c.avgMs <= 5000u)
    avg = c.avg;
  else if (avg >= 0)
    c.avgMs = c.seenMs;
  c.limit = lim, c.dist = (u32)dist, c.kind = kind, c.avg = avg, c.gotMs = c.seenMs;
  c.drvMm = 0, c.drvAt = c.seenMs;
  if (c.hits >= 2 && !c.on) {
    c.on = true;
    char m[120];
    snprintf(m, sizeof m, "wide view: screen camera shown: %d km/h, %d m, kind %d, average %d", lim, dist, kind, avg);
    say(m);
  }
}
// the distance now: the read one less what the car has driven since (km/h x ms / 3600 = m), never below 0
u32 screenCamDist() {
  ScreenCam &c = g_sc;
  const HmiGps &hg = hmiGps();
  if (!c.dist || !hg.live)
    return c.dist;
  // 1.1.34: summed step by step (km/h x ms x 10 / 36 = mm), so it holds for the 30 s without pictures too (was the speed now x up to 3 s)
  u32 ms = g_aNow - c.drvAt;
  if (ms > 2000u)  // a gap in the calls: no more than 2 s at the speed now
    ms = 2000u;
  c.drvMm += udiv(hg.kmh * ms * 10u, 36u);
  c.drvAt = g_aNow;
  u32 gone = udiv(c.drvMm, 1000u);
  return gone >= c.dist ? 0 : c.dist - gone;
}
bool fillScreenCam(wv::View &v) {
  screenCamRead();
  const ScreenCam &c = g_sc;
  if (!c.on)
    return false;
  const u32 kmh = hmiGps().live ? hmiGps().kmh : 0, d = screenCamDist();
  if (c.kind == 3 && c.avg >= 0) {  // inside a section
    v.sec = true;
    v.secLimit = (u32)c.limit;
    v.secAvg = (u32)c.avg;
    v.secOver = c.avg > c.limit;
    if (d > g_secMax)
      g_secMax = d;
    v.secFrac = g_secMax ? udiv(d * 96u, g_secMax) : 0;
    wv::fmtDist(d, v.secNum, sizeof v.secNum, &v.secUnit);
    return true;
  }
  g_secMax = 0;
  v.cam = true;
  v.camLimit = (u32)c.limit;
  v.camOver = kmh > (u32)c.limit;
  v.camKind = c.kind;
  v.camPass = c.dist == 0;
  wv::fmtDist(d ? d : 1, v.camNum, sizeof v.camNum, &v.camUnit);
  return true;
}

void fillAdas(wv::View &v, bool freeDrive) {
  // 1.1.9 (the user 12/26): speed cameras and sections come from the app's screen only; the camera list (cameras.bin) no longer
  // draws them (1.1.10: nothing from it at all; speeding with no camera only by the car's sign reading)
  if (fillScreenCam(v))
    return;
  g_secMax = 0;
  if (!g_avMs || g_aNow - g_avMs >= 250u) {
    g_avMs = g_aNow ? g_aNow : 1;
    zero(&g_av, sizeof g_av);
    g_avOk = adasViewNow(g_av);
  }
  if (!g_avOk)
    return;
  const AdasView &av = g_av;
  // 1.1.10 (the user 12/26): no camera list on a free drive either: speeding without a camera only by the car's own sign reading
  const HmiGps &hg = hmiGps();
  const u32 kmh = hg.live ? hg.kmh : 0;
  if (freeDrive && !v.cam && !v.sec && av.sliLimit > 0 && kmh > (u32)av.sliLimit) {
    v.lim = true;
    v.limVal = (u32)av.sliLimit;
  }
}

// "동 · 도로" from the HMI's position file (pos1: city, district, dong, road), read at most every 2 s
char g_addr[160];
u32 g_addrMs;
const char *addrLine() {
  if (g_addrMs && g_aNow - g_addrMs < 2000u)
    return g_addr;
  g_addrMs = g_aNow ? g_aNow : 1;
  char b[6 * 65 + 16];
  int n = rg_file_read("/dev/shmem/carplaymenu-pos", b, sizeof b);
  if (n < 7 || b[0] != 'p' || b[1] != 'o' || b[2] != 's' || b[3] != '1' || b[4] != '\n' || b[n - 1] != '\n' || b[n - 2] != '.')
    return g_addr;  // none yet, or caught half written: the last one stays
  char f[4][64];
  zero(f, sizeof f);
  u32 k = 0;
  for (int i = 5, j = 0; i < n - 2 && k < 4; i++) {
    if (b[i] == '\n') {
      k++, j = 0;
      continue;
    }
    if (j + 1 < 64)
      f[k][j++] = b[i];
  }
  g_addr[0] = 0;
  wv::scopy(g_addr, sizeof g_addr, f[2]);
  if (f[2][0] && f[3][0])
    wv::scat(g_addr, sizeof g_addr, " \xc2\xb7 ");
  wv::scat(g_addr, sizeof g_addr, f[3]);
  return g_addr;
}

u32 manId(u32 type, const char *road) {  // a maneuver as the iPhone names it: its type and road
  u32 h = 2166136261u ^ type;
  for (const char *q = road; *q; q++)
    h = (h ^ (u8)*q) * 16777619u;
  return h | 1u;
}
// beta.18 (car 12/16 04:04, stopped by a junction): TMAP put "교차로 37 m" back in front of "서초3동 사거리 1.4 km" at every recalculation
// and took it out again, so the HUD changed between the two every few seconds; the 37 m one grew (37, 42, 47, 52 m: behind the car).
// When the current maneuver changes to one whose next is the maneuver shown just before, and it is near (under 200 m), that next
// stays shown until the new one comes closer twice in a row (then it is really ahead).
struct Hold {
  u32 shown, lastCur, id, lastM, closer;
  bool on;
} g_hold;
bool holdNext(const rg_view &g, const rg_wide &w) {
  u32 cur = manId(g.type, g.road), nxt = w.has_next ? manId(w.next_type, w.next_road) : 0;
  if (cur != g_hold.lastCur) {
    g_hold.on = false;
    if (nxt && nxt == g_hold.shown && g.dist < 200u) {
      g_hold.on = true, g_hold.id = cur, g_hold.lastM = g.dist, g_hold.closer = 0;
      say("wide view: a maneuver put back in front of the one shown: the shown one stays until it comes closer");
    }
    g_hold.lastCur = cur;
  } else if (g_hold.on) {
    if (g.dist + 3u < g_hold.lastM) {
      if (++g_hold.closer >= 2)
        g_hold.on = false;
    } else if (g.dist > g_hold.lastM)
      g_hold.closer = 0;
    g_hold.lastM = g.dist;
  }
  if (g_hold.on && !nxt)
    g_hold.on = false;
  g_hold.shown = g_hold.on ? nxt : cur;
  return g_hold.on;
}

void fillRoute(wv::View &v, const rg_view &g, const rg_wide &w, const Opts &o) {
  v.kind = wv::kindOf(g.type, g.angle, g.side);
  {  // 1.1.26 (the user's drawings): a tunnel, underpass, overpass or toll gate named in the maneuver's words: its picture
    // the road only when it is the maneuver's own (roadfb: the road driven now, which would put a tunnel on every turn while in one)
    int sk = wv::sceneOf(v.kind, g.desc, g.roadfb ? "" : g.road, g.angle);
    static int s_sk = -1;
    if (sk != v.kind && sk != s_sk) {
      char b[200];
      snprintf(b, sizeof b, "wide view: junction picture %d for maneuver %u (\"%s\" / \"%s\")", sk - wv::kScene, g.type, g.desc, g.road);
      say(b);
    }
    s_sk = sk;
    v.kind = sk;
  }
  if (g.type >= 28 && g.type <= 46)
    v.rbExit = (u8)(g.type - 27);  // roundabout exit 1..19
  u32 m = g.dist;
  const int plain = wv::plainKind(v.kind);
  bool turn = plain != wv::kStraight && plain != wv::kArrive && g.type != 11;
  // beta.18 (car 12/16: one picture green at 443 m, the new maneuver's first): green only when this same maneuver was already near
  // (at most 150 m) the cycle before, so a maneuver's first picture is never green
  static u32 s_gId, s_gM = 0xffffffffu;
  u32 id = manId(g.type, g.road);
  bool near = id == s_gId && s_gM <= 150u;
  s_gId = id, s_gM = m;
  // 2.0: one surface, no blink pair: the last 50 m green (see v2/README.md); 1.0.31 (the user 12/25): not with the glow (its red says it)
  v.green = o.blink && !o.glow && turn && m <= 50 && near;
  if ((m >= 100 && m < 1000) || v.green)
    m = udiv(m + 5, 10) * 10;
  wv::fmtDist(m, v.dNum, sizeof v.dNum, &v.dUnit);
  if (v.kind == wv::kArrive)
    wv::scopy(v.name, sizeof v.name, "\xeb\x8f\x84\xec\xb0\xa9");  // 도착
  else if (!wv::isDistance(g.road))
    wv::scopy(v.name, sizeof v.name, g.road);
  if (o.eta) {
    etaClock(w.eta_s, v.eta, sizeof v.eta);
    if (!v.eta[0])  // a Korean iPhone: field 6 is a number, not the text (car 12/16: 도착시간 blank)
      etaFromUnix(w.eta, o.tz, v.eta, sizeof v.eta);
    u32 i = 0;  // "4.3 km": number and unit
    while (w.rem_s[i] && w.rem_s[i] != ' ' && (w.rem_s[i] < 'a' || w.rem_s[i] > 'z'))
      i++;
    wv::scopy(v.remNum, sizeof v.remNum, w.rem_s, i);
    while (w.rem_s[i] == ' ')
      i++;
    wv::scopy(v.remUnit, sizeof v.remUnit, w.rem_s + i);
    if (v.remNum[0] && !v.remUnit[0]) {  // "5.7" alone (car 12/16): the unit from field 9
      static const char *const units[5] = { "km", "mi", "m", "yd", "ft" };
      if (w.rem_units < 5)
        wv::scopy(v.remUnit, sizeof v.remUnit, units[w.rem_units]);
    }
  }
  v.nl = g.nl <= 8 && o.lanes ? g.nl : 0;
  for (u32 i = 0; i < v.nl; i++) {
    u32 bits = 0;
    for (u32 j = 0; j < g.lanes[i].na && j < 4; j++)
      bits |= wv::laneDir(g.lanes[i].ang[j]);
    // 1.1.29 (the user 12/28, TMAP 직우 lane drawn straight): the highlighted angle (the way to take from the lane) is one of the lane's
    // ways too; TMAP sends it apart from the angles (as the cluster's own lane drawing already counted it)
    if (g.lanes[i].hl != 1000)
      bits |= wv::laneDir(g.lanes[i].hl);
    if (!bits) {
      v.nl = 0;
      break;
    }
    v.laneBits[i] = (u8)bits;
    v.laneRec[i] = g.lanes[i].status >= 1;
  }
  if (o.adasR)  // beta.64: the cameras with a route (경로 안내중 › 상단)
    fillAdas(v, false);
  if (w.has_next && o.next) {  // beta.64: its own switch (was eta's)
    v.next = true;
    v.nKind = wv::kindOf(w.next_type, w.next_angle, w.next_side);
    wv::fmtDist(w.next_step, v.nNum, sizeof v.nNum, &v.nUnit);
    if (v.nKind == wv::kArrive)
      wv::scopy(v.nName, sizeof v.nName, "\xeb\x8f\x84\xec\xb0\xa9");
    else if (!wv::isDistance(w.next_road))
      wv::scopy(v.nName, sizeof v.nName, w.next_road);
  }
}

void fillFree(wv::View &v, const rg_wide &w, const Opts &o, u32 now) {
  v.free = true;
  if (o.adasF)  // beta.64: the cameras without a route (안심 주행중 › 상단)
    fillAdas(v, true);
  if (o.addr)  // the row under the divider: "동 · 도로" and the driving time (since CarPlay connected or the engine started)
    wv::scopy(v.road, sizeof v.road, addrLine());
  if (o.drive) {  // beta.64: the drive time its own row switch (was the street's)
    u32 min = udiv(now - g_t0, 60000u);
    char m[4];
    wv::utoa(v.drive, sizeof v.drive, udiv(min, 60u));
    u32 mm = min - udiv(min, 60u) * 60u;
    m[0] = ':', m[1] = (char)('0' + udiv(mm, 10u)), m[2] = (char)('0' + mm % 10u), m[3] = 0;
    wv::scat(v.drive, sizeof v.drive, m);
  }
  v.car = o.car;
  v.tag = o.tag;
  v.theme = o.theme;
  v.snowMs = now;
  v.songMid = !o.car && o.mid == 0;
  v.carPaint = o.paint;
  if (o.car && o.move) {  // in from the right edge, out at the left one, every 1..5 minutes (beta.26: the menu); 1.0.9: a step every
    // second (was 2 s), from the head unit's clock (wallSec) so a restarted mm-ipod does not send the car back to the right edge
    u32 span = (u32)(wv::W + wv::carW(o.car, o.paint));
    u32 steps = (u32)(o.moveMin ? o.moveMin : 5) * 60u;
    u32 t = wallSec(now);
    t -= udiv(t, steps) * steps;  // t % steps without the EABI helper
    v.carMove = true;
    v.carX = wv::W - (int)udiv(t * span, steps - 1u);
  }
  if (!v.car && w.song_known && w.title[0] && (o.mid == 0 || (o.mid == 1 && v.song[0]))) {
    v.np = true;
    tidy(w.title, v.npTitle, sizeof v.npTitle);
    tidy(w.artist, v.npArtist, sizeof v.npArtist);
    v.song[0] = 0;
  }
  v.center = !v.car && !v.np;
}

u32 fnv(const void *p, u32 n, u32 h) {
  for (u32 i = 0; i < n; i++)
    h = (h ^ ((const u8 *)p)[i]) * 16777619u;
  return h;
}

// a name too long for its box scrolls (0.2.0-beta.14, the user: "…" should move instead): 2 s at its start, then 6 px every 400 ms
// (one picture per step: the HUD takes a picture in 200-400 ms), 1.5 s at its end, and again; a new name starts at its start
struct Scroll {
  u32 key, t0;
};
Scroll g_scTop, g_scNext, g_scSong;
int scrollAt(Scroll &s, const char *name, int over, u32 now) {
  if (over <= 0) {
    s.key = 0;
    return 0;
  }
  u32 n = 0;
  while (name[n])
    n++;
  u32 k = fnv(name, n, 2166136261u) | 1u;
  if (k != s.key)
    s.key = k, s.t0 = now;
  u32 steps = udiv((u32)over + 5u, 6u), cycle = 2000u + steps * 400u + 1500u, t = now - s.t0;
  t -= udiv(t, cycle) * cycle;
  if (t < 2000u)
    return 0;
  u32 st = udiv(t - 2000u, 400u);
  return st >= steps ? over : (int)(st * 6u);
}

// ---------------------------------------------------------------- the service side
struct Hud {
  bool claimed, owns, said_no, probed, sent;
  // 0.2.0-beta.15 (the user, car 12/16: "the old guidance came up a few times"): the HUD is not given back to the plain 2.0 drawing
  // for a passing refusal any more. A refused claim is tried again every 2 s, a refused picture is skipped (the last one stays up);
  // only gave_up (8 refusals in a row) or a HUD that takes no picture (said_no) lets the plain drawing come back
  bool gave_up;
  u32 fails;
  int claim_res;
  u32 claim_ms, key, sent_ms, busy_ms, count;
  bool free_ok;  // CHS_EV_BITMAP_FREE since the last picture (0.5.14): the next one goes out at once
  u16 w, h;
};
Hud g_h;


}  // namespace

extern "C" int rgw_on(void) { return !has("wideview_off"); }

// 1.1.39: raw last gear byte (05/00 228: 2 = R). AA HUD Wide View's screen reader reads it (rgw_gear, same .so) to skip
// recording the iDrive reverse/PDC top-view that otherwise crowds out nav frames. Unused by CarPlay — no behaviour change here.
extern "C" int rgw_gear(void) { return (int)g_gearLast; }

// Where the picture goes (0.2.0-beta.21). The service's HUD display normally; on the MINI digital cluster (family mini-digital,
// IC_MID-G3_5) the service has no HUD transport ("HUD 480x240 when fitted. No transport row"), but the one HUD terminal there, 82/00
// in the cluster unit (display 0 to the service, 'cluster'), is what feeds the windshield HUD: on a car with the digital cluster and
// a HUD the plain 2.0 arrow drawn on display 0 showed on the HUD (log 2026-12-16, "family mini-digital ... HUD not fitted"). So there
// the picture goes to display 0's MAP (junction view 0x13), the same frame 3 slot the MINI HUD uses.
static int g_disp = CHS_DISPLAY_HUD;
extern "C" int rgw_display(void) { return g_disp; }
static bool isFamily(const char *a, const char *b) {
  while (*a && *a == *b) a++, b++;
  return *a == *b;
}
static bool canMap(const struct chs_display_caps &dc) {
  return dc.installed && dc.allowed && (dc.area[CHS_AREA_MAP].installed & CHS_KIND_BITMAP);
}

// the plain 2.0 GUIDANCE drawing stays off the HUD while Wide View holds it or is still getting it (the first claim, a claim again
// after a refusal): before 0.2.0-beta.15 it came up in those gaps (the "old guidance")
extern "C" int rgw_owns_hud(void) {
  return g_h.owns || (g_optMs && g_o.on && !g_h.gave_up && !g_h.said_no);
}
// 1.0.21 (the user 12/24: in no-route driving the HUD now and then stayed empty): a give-up was for the whole CarPlay session, and with
// no route the plain 2.0 drawing shows nothing: the HUD empty until the phone connected again. Now tried again 60 s later.
static u32 g_gaveUpMs;
void hudFail(const char *why) {
  {  // 1.0.9: every refusal in the log, at most one line per 10 s with how many since the last (no debug_log needed)
    static u32 s_ms, s_n;
    s_n++;
    if (!s_ms || g_aNow - s_ms >= 10000u) {
      char b[140];
      snprintf(b, sizeof b, "wide view: %s (%u since the last line, %u in a row)", why, s_n, g_h.fails + 1u);
      say(b);
      s_ms = g_aNow ? g_aNow : 1, s_n = 0;
    }
  }
  if (++g_h.fails >= 8 && !g_h.gave_up) {
    g_h.gave_up = true;
    g_gaveUpMs = g_aNow ? g_aNow : 1;
    char b[140];
    snprintf(b, sizeof b, "wide view: %s 8 times in a row: the plain 2.0 drawing takes the HUD back, tried again in 60 s", why);
    say(b);
  }
}

extern "C" void rgw_event(const struct chs_event *ev) {
  if (ev->display != g_disp || ev->area != CHS_AREA_MAP)
    return;
  if (ev->type == CHS_EV_BITMAP_FREE)
    g_h.free_ok = true;
  if (ev->type == CHS_EV_REFUSED) {
    char b[96];
    snprintf(b, sizeof b, "wide view: the service refused %s on the HUD (%d)", ev->app, -(int)ev->detail);
    say(b);
    if (ev->app[0] == 'c') {  // the claim: claimed again in 2 s (rgw_step), the plain drawing stays off meanwhile (beta.15)
      g_h.claim_res = -(int)ev->detail, g_h.owns = false, g_h.claimed = false;
      hudFail("the claim refused");
    }
  }
  if (ev->type == CHS_EV_RESTARTED)  // the library resent its state; ours goes again
    g_h.key = 0, g_h.free_ok = true;
}

// beta.28: the service stopped answering: the session again, at most 6 times 15 s apart; the count starts over once a picture has gone
// out a minute after the last reopen (a hiccup an hour later is not the sixth of a row)
static u32 g_reopenTries, g_reopenMs;
extern "C" int rgw_reopen(struct chs **c, unsigned now) {
  u32 &tries = g_reopenTries;
  if (tries >= 6 || (g_reopenMs && now - g_reopenMs < 15000u))
    return 0;
  tries++;
  g_reopenMs = now ? now : 1;
  chs_close(*c);
  *c = chs_open("carplay", CHS_ABI);
  g_h.claimed = g_h.owns = g_h.sent = false;
  g_h.key = 0, g_h.free_ok = true, g_h.claim_ms = 0;
  char b[140];
  snprintf(b, sizeof b, "wide view: the clusterhud service stopped answering: the session opened again (%u of 6)%s", tries,
           *c ? "" : ", failed");
  say(b);
  return *c != 0;
}

// beta.26/27: the BMW navigation set up its HUD frames (the HMI counts its CreateInstance of 0x10..0x16 and FrameAddItem into frame 3
// in /dev/shmem/carplaymenu-hudsetup "hs1 <seq>"): that leaves our instance empty and frame 3 hidden, and the service does not know.
// Claimed again 4 s after the last of a burst. The factory speed-camera warning (12/16) is such a burst too: a new instance every
// 50 m; 4 s waits until it is over, a shorter wait would take turns with it (blinking).
// beta.46 (12/17, a tester's MINI: the BMW navigation went back to "starting" a while after every start with the engine running, never
// with the ignition alone, i.e. only with the HUD on; no log to be had): the BMW navigation is given room. A navigation that restarts sets
// its HUD up again each time, so a run of set-ups close together is the sign: from the third claim-again within 3 min Wide View leaves the
// HUD to it (released, nothing claimed) for 5 min, and after that a second time until the ignition changes. A claim-again within 2 min of
// the last one waits 30 s instead of 4 s. And none in the first 30 s after mm-ipod started or the ignition changed (wvGraceUntil).
u32 g_navYieldUntil, g_navYields, g_reclaimAt[3], g_lastReclaim, g_graceUntil;
u32 graceMs() {  // switch hud_grace: tens of seconds (0..9), 3 = 30 s; the tests ($RGHOOK_CFG) 0 unless they set it
  return 10000u * cfgDigit("hud_grace", 0, 9, getenv("RGHOOK_CFG") ? 0 : 3);
}
bool g_navYieldIgn;
void navYieldRelease(struct chs *c, const char *why) {
  if (g_h.claimed) {
    rgw_remove(c);
    chs_release(c, g_disp, CHS_AREA_MAP);
  }
  g_h.claimed = g_h.owns = false;
  g_h.key = 0, g_h.sent = false, g_h.claim_ms = 0;
  say(why);
}
// 1.0.9 (a tester's video 12/20: the car jumped across and another screen came in for a moment, about once a minute): one Wide View at
// a time. The one that draws writes its pid to /dev/shmem/carplaymenu-wvowner every 5 s; another (a second process with this library,
// an mm-ipod still going down) sees that pid alive and claims nothing, its claim released. The simulator and the tests: always ours.
static const char kOwnerFile[] = "/dev/shmem/carplaymenu-wvowner";
bool wvOtherOwner(struct chs *c, u32 now) {
#ifdef WV_SIM
  (void)c, (void)now;
  return false;
#else
  static u32 s_ms;
  static bool s_other;
  if (s_ms && now - s_ms < 5000u)
    return s_other;
  s_ms = now ? now : 1;
  const int me = getpid();
  char b[24];
  int n = rg_file_read(kOwnerFile, b, sizeof b);
  int pid = 0;
  for (int i = 0; i < n && b[i] >= '0' && b[i] <= '9'; i++)
    pid = pid * 10 + (b[i] - '0');
  const bool other = pid > 0 && pid != me && kill(pid, 0) == 0;
  if (other != s_other) {
    char m[140];
    snprintf(m, sizeof m, other ? "wide view: another Wide View (pid %d) draws the HUD: this one (pid %d) claims nothing"
                                : "wide view: no other Wide View (pid %d gone): this one (pid %d) draws", pid, me);
    if (other || pid > 0)
      say(m);
    if (other && g_h.claimed) {
      rgw_remove(c);
      chs_release(c, g_disp, CHS_AREA_MAP);
      g_h.claimed = g_h.owns = false;
      g_h.key = 0, g_h.sent = false, g_h.claim_ms = 0;
    }
  }
  s_other = other;
  if (!other) {
    snprintf(b, sizeof b, "%d", me);
    rg_file_write(kOwnerFile, b);
  }
  return other;
#endif
}
bool navYielding(struct chs *c, u32 now) {
  if (g_navYieldIgn)
    return true;
  if (g_navYieldUntil && (int)(g_navYieldUntil - now) > 0)
    return true;
  if (g_navYieldUntil) {
    g_navYieldUntil = 0;
    say("wide view: 2 min given to the BMW navigation are over: the HUD claimed again");
  }
  if (g_graceUntil && (int)(g_graceUntil - now) > 0) {
    if (g_h.claimed)
      navYieldRelease(c, "wide view: started or the ignition changed: the HUD left to the BMW navigation for a while (hud_grace)");
    return true;
  }
  return false;
}
void setupReclaim(struct chs *c, u32 now) {
  static u32 readMs, seen, pendMs;
  static bool init;
  if (!readMs || now - readMs >= 500u) {
    readMs = now ? now : 1;
    char b[24];
    int n = rg_file_read("/dev/shmem/carplaymenu-hudsetup", b, sizeof b);
    u32 seq = 0;
    if (n > 4 && b[0] == 'h' && b[1] == 's' && b[2] == '1') {
      const char *q = b + 3;
      seq = (u32)sNum(q);
    }
    if (!init)
      init = true, seen = seq;
    else if (seq != seen)
      seen = seq, pendMs = now ? now : 1;
  }
  u32 wait = g_lastReclaim && now - g_lastReclaim < 120000u ? 30000u : 4000u;  // beta.46: again soon after the last: 30 s
  if (!pendMs || now - pendMs < wait)
    return;
  pendMs = 0;
  if (!g_h.claimed)
    return;
  g_lastReclaim = now ? now : 1;
  g_reclaimAt[0] = g_reclaimAt[1], g_reclaimAt[1] = g_reclaimAt[2], g_reclaimAt[2] = g_lastReclaim;
  if (g_reclaimAt[0] && now - g_reclaimAt[0] < 180000u) {  // the third within 3 min: the BMW navigation restarting
    g_reclaimAt[0] = g_reclaimAt[1] = g_reclaimAt[2] = 0;
    // 1.0.21 (the user 12/24: the HUD now and then empty for long in no-route driving): 2 min each time, never until the ignition
    // changes (a second yield used to leave the HUD empty for the rest of the drive)
    ++g_navYields;
    g_navYieldUntil = (now + 120000u) | 1u;
    navYieldRelease(c, "wide view: the BMW navigation set the HUD up 3 times in 3 min (restarting?): the HUD left to it for 2 min");
    return;
  }
  chs_release(c, g_disp, CHS_AREA_MAP);
  g_h.claimed = g_h.owns = false;
  g_h.key = 0, g_h.sent = false, g_h.claim_ms = 0;
  say("wide view: the BMW navigation set the HUD up again: the HUD claimed again");
}

extern "C" void rgw_remove(struct chs *c) {
  if (!g_crashOff)  // the session ended as sessions do (no crash): not a start in a crash loop (beta.15: a few failed connections in
    crashWrite(0, g_aNow);  // a row counted as one and turned Wide View off for the whole boot)
  if (!g_h.sent)
    return;
  struct chs_bitmap bm;
  zero(&bm, sizeof bm);
  bm.format = CHS_PIX_ARGB8888;
  bm.w = wv::W, bm.h = wv::H;
  bm.pixels = 0;  // NULL removes the picture: the guidance frame comes back
  chs_bitmap(c, g_disp, CHS_AREA_MAP, &bm);
  g_h.sent = false;
  g_h.key = 0;
}

// 0.2.0-beta.18: the menu's "USB에서 업데이트" / "로그 USB에 옮기기" (menu20.py usbup) asks here, in mm-ipod (root: it may install and
// write the stick), as 1.6's HUD worker did (MINI Custom App patch/hud_usb.py): /dev/shmem/carplaymenu-usbreq "USB2 update|logs|uninstall"; the
// one that removes it starts /dev/shmem/carplaymenu-usb.sh without mm-ipod's LD_PRELOAD (P_NOWAITO: it outlives mm-ipod)
void usbWatch(u32 now) {
#ifndef WV_SIM
  static u32 s_ms;
  if (s_ms && now - s_ms < 500u)
    return;
  s_ms = now ? now : 1;
  char b[48];
  int n = rg_file_read("/dev/shmem/carplaymenu-usbreq", b, sizeof b);
  if (n < 9 || b[0] != 'U' || b[1] != 'S' || b[2] != 'B' || b[3] != '2' || b[4] != ' ')
    return;
  // beta.48: "USB2 uninstall" (the menu's "플러그인 삭제") too
  const char *act = b[5] == 'l' ? "logs" : b[5] == 'u' && b[6] == 'n' ? "uninstall" : "update";
  if (b[5] != 'l' && !(b[5] == 'u' && (b[6] == 'p' || b[6] == 'n')))
    return;
  if (unlink("/dev/shmem/carplaymenu-usbreq") != 0)
    return;  // the menu or another took it
  typedef int (*SpawnLE)(int, const char *, const char *, ...);
  static SpawnLE sp;
  if (!sp)
    sp = (SpawnLE)dlsym(dlopen("libc.so.3", 2), "spawnle");
  static char *const envp[] = { (char *)"PATH=/bin:/usr/bin:/sbin:/usr/sbin:/proc/boot", 0 };
  int pid = sp ? sp(3 /* P_NOWAITO */, "/bin/ksh", "ksh", "/dev/shmem/carplaymenu-usb.sh", act, "mm-ipod",
                    (char *)0, envp)
               : -1;
  char m[120];
  snprintf(m, sizeof m, "wide view: USB %s asked by the menu: usb20.sh started (pid %d)", act, pid);
  say(m);
  if (pid == -1)  // 1.2.0: say so where the menu looks, or it waits its 3 minutes for a run that never was
    rg_file_write("/dev/shmem/carplaymenu-usb.result", "fail usb20.sh could not be started from CarPlay: press it again\n");
#else
  (void)now;
#endif
}

extern "C" int rgw_fast(void) { return g_o.on && g_o.shiftView && g_h.owns; }
extern "C" void rgw_step(struct chs *c, const struct chs_caps *caps, const struct rg_view *g, int have, int route, unsigned now) {
  g_aNow = now;
  usbWatch(now);  // beta.18
  if (!g_t0)
    g_t0 = now ? now : 1;
  crashCheck(now);
  crashStable(now, g_t0);
  if (!g_graceUntil)  // beta.46: the first 30 s after mm-ipod started: nothing claimed (the BMW navigation sets the HUD up first)
    g_graceUntil = (now + graceMs()) | 1u;
  {  // the engine started again (the HMI counts e0 543 "on" after "off"): the driving time from 0:00
    static u32 ign = 0xffffffffu;
    const HmiGps &hg = hmiGps();
    if (hg.seq && hg.ign != ign) {
      if (ign != 0xffffffffu) {
        g_t0 = now ? now : 1;
        g_graceUntil = (now + graceMs()) | 1u;  // beta.46: the HUD comes on with the engine: 30 s for the BMW navigation first
        g_navYieldIgn = false, g_navYields = 0, g_navYieldUntil = 0;
      }
      ign = hg.ign;
    }
  }
  Opts o = opts(now);  // beta.64: a copy, the no-route switches put in place below
  {  // beta.18: one line every 30 s with what came from the HMI (car 12/16: no camera, no rev counter, and nothing said why)
    static u32 s_ms;
    if (!s_ms || now - s_ms >= 30000u) {
      s_ms = now ? now : 1;
      const HmiGps &hg = hmiGps();
      sportNow(now);
      char b[300];
      snprintf(b, sizeof b,
               "wide view status: GPS from the HMI %s (seq %u, fix %u, %u km/h), position \"%s\", mode %d rpm %u (seq %u), climate seq %u, "
               "cameras %d bytes, pictures %u",
               hg.live ? "live" : "none", hg.seq, hg.fix, hg.kmh, addrLine(), g_drSport, g_drRpm, g_drSeq, g_cl.seq, g_adasDbLen,
               g_h.count);
      say(b);
    }
  }
  if (!o.on) {  // switched off in the menu: our picture down, the HUD back to the plain 2.0 drawing
    if (g_h.claimed) {
      rgw_remove(c);
      chs_release(c, g_disp, CHS_AREA_MAP);
      g_h.claimed = g_h.owns = false;
      say("wide view: off (switch wideview_off)");
    }
    return;
  }
  if (!caps)
    return;
  if (!g_h.claimed) {  // which display: chosen while nothing is claimed (the family is known once the service answers)
    int want = CHS_DISPLAY_HUD;
    if (!canMap(caps->display[CHS_DISPLAY_HUD]) && isFamily(caps->family, "mini-digital") && canMap(caps->display[CHS_DISPLAY_CLUSTER]))
      want = CHS_DISPLAY_CLUSTER;
    if (want != g_disp) {
      g_disp = want;
      say(want == CHS_DISPLAY_CLUSTER ? "wide view: MINI digital cluster: the HUD is fed from the cluster's HUD terminal (82/00, the "
                                        "service's display 0): the picture goes there"
                                      : "wide view: the picture goes to the service's HUD display");
    }
  }
  const struct chs_display_caps &dc = caps->display[g_disp];
  bool can = canMap(dc);
  if (!can) {
    if (!g_h.said_no) {
      g_h.said_no = true;
      char b[160];
      snprintf(b, sizeof b, "wide view: the HUD takes no picture here (family %s, HUD %s): the plain 2.0 drawing stays", caps->family,
               !dc.installed ? "not fitted" : !dc.allowed ? "not allowed" : "no MAP bitmap");
      say(b);
    }
    g_h.owns = false;
    return;
  }
  if (g_h.said_no) {  // 1.0.21: the HUD takes pictures again (it said no at the start, before it was up): ours again
    g_h.said_no = false;
    say("wide view: the HUD takes pictures now");
  }
  if (g_h.gave_up) {
    if (now - g_gaveUpMs < 60000u)
      return;
    g_h.gave_up = false, g_h.fails = 0, g_h.claim_ms = 0;
    say("wide view: 60 s after giving up: the HUD claimed again");
  }
  if (wvOtherOwner(c, now))  // 1.0.9
    return;
  if (navYielding(c, now))  // beta.46
    return;
  setupReclaim(c, now);
  if (!g_h.claimed) {
    if (g_h.claim_ms && now - g_h.claim_ms < (g_h.fails ? 2000u : 1000u))
      return;
    g_h.claim_ms = now ? now : 1;
    int n = chs_claim(c, g_disp, CHS_AREA_MAP, CHS_KIND_BITMAP, 0);
    if (n == CHS_E_PENDING || n == CHS_E_NOSVC)
      return;
    g_h.claimed = true;
    g_h.claim_res = n;
    char b[120];
    snprintf(b, sizeof b, "wide view: HUD MAP claimed: %d (family %s, HUD %u x %u)", n, caps->family, dc.width, dc.height);
    say(b);
    if (n != CHS_OK) {
      g_h.claimed = false;  // again in 2 s
      hudFail("the claim failed");
      return;
    }
    g_h.owns = true;
    g_h.free_ok = true;
  }
  if (!g_h.owns)
    return;

  g_drGap = o.shiftView ? 1u : 100u;
  if (o.shiftView) {  // 1.0.11: the shift gauge alone
    zero(&g_v, sizeof g_v);
    sportNow(now);
    shiftFill(g_v, o, now);
  } else {
  // the picture of this cycle, as the 1.6 glue made it (device/wideview.h wideRound / wideFree)
  zero(&g_v, sizeof g_v);
  rg_wide_get(&g_w);
  if (!(route && have))  // beta.64: without a route (안심 주행) its own rows for the song, the climate, the revs and the gear
    o.song = o.songF, o.clim = o.climF, o.tacho = o.tachoF, o.gear = o.gearF;
  if (route && have) {  // for the camera query: no camera past the destination
    g_remM = remMetres(g_w.rem_s, g_w.rem_units);
    g_remMs = now;
  } else
    g_remM = 0;
  if (const char *song = songLine(g_w, o.song, now))
    wv::scopy(g_v.song, sizeof g_v.song, song);
  if (route && have) {
    if (holdNext(*g, g_w)) {  // beta.18: the maneuver before shown on, as the iPhone's next
      static rg_view h;
      h = *g;
      h.type = g_w.next_type, h.side = g_w.next_side, h.angle = g_w.next_angle, h.dist = g_w.next_step, h.nl = 0;
      wv::scopy(h.road, sizeof h.road, g_w.next_road);
      rg_wide w2 = g_w;
      w2.has_next = 0;
      fillRoute(g_v, h, w2, o);
    } else
      fillRoute(g_v, *g, g_w, o);
  } else {
    g_hold.lastCur = g_hold.shown = 0, g_hold.on = false;
    fillFree(g_v, g_w, o, now);
  }
  if (!sportNow(now) && greenNow(now))  // Green mode: the divider green (the menu's rev counter switch does not matter)
    g_v.eco = true;
  if (sportNow(now) && !o.tacho)  // Sport with the rev counter switched off in the menu: only the divider red
    g_v.sport = true;
  // Sport mode: the rev counter under a red divider; beta.18 (the user, 12/16): shown also before the DME's revs come (unlit, "--")
  if (o.tacho && sportNow(now)) {
    g_v.tacho = true;
    g_v.rpmNone = !g_drRpm;
    g_v.rpm = (g_drRpm + 50u) / 100u;
    if (g_v.rpm > 99)
      g_v.rpm = 99;
    // beta.29: from the shift revs the lit segments flash white, 2 phases a second (a picture waits for the HUD's BITMAP_FREE, 200-400 ms)
    if (o.shift && g_drRpm >= 4500u + 500u * o.shift) {
      g_v.shift = true;
      g_v.shiftOn = !(udiv(now, 500u) & 1u);
    }
  }
  if (o.gear)
    gearView(g_v, now);
  if (o.modeWord && g_drSeenMs && now - g_drSeenMs < 2000u)  // beta.42: the mode's word on the divider (known modes only)
    g_v.mode = g_drSport == 1 ? 3 : g_drSport == 2 ? 2 : g_drSport == 0 ? 1 : 0;
  if (climNow(now) && o.clim) {  // the climate changed: its row for 4 s (over the song's)
    g_v.clim = true;
    g_v.climDT = g_cl.v[0], g_v.climPT = g_cl.v[1], g_v.climAc = g_cl.v[2], g_v.climAuto = g_cl.v[3];
    g_v.climFan = g_cl.v[4], g_v.climSeatL = g_cl.v[5], g_v.climSeatR = g_cl.v[6], g_v.climWheel = g_cl.v[7];
  }
  // 1.0.1 (the user 12/19: "다음 턴을 끄면 그 자리에 가수 - 노래 제목이 항상"): CarPlay too, when the menu's 다음 턴 is off
  // (경로 안내중 › 하단 표시); Android Auto always (no next turn). Before, an empty row drew "목적지에 도착합니다".
  if (WV_AA_SONG || !o.next) {
    // beta.56 (the user 12/18, Android Auto: AA gives no next turn, so its row stays empty): with a route, the row under the divider
    // shows the song playing now all the time when nothing else is there (no next turn, not Sport's rev counter, no climate change,
    // no new song's 5 s); the menu's song switch still turns it off. Only the Android Auto build (build-aa.sh: -DWV_SONG_ALWAYS)
    // beta.57 (the user 12/18: "a song change must not cover it"): in Sport the rev counter keeps the row, a new song's 5 s included
    if (g_v.tacho)
      g_v.song[0] = 0;
    if (route && have && o.song && !g_v.next && !g_v.tacho && !g_v.clim && !g_v.song[0] && g_w.song_known && g_w.title[0]) {
      char tt[128], aa[128];
      tidy(g_w.title, tt, sizeof tt);
      tidy(g_w.artist, aa, sizeof aa);
      wv::scopy(g_v.song, sizeof g_v.song, aa);
      if (aa[0] && tt[0])
        wv::scat(g_v.song, sizeof g_v.song, " - ");
      wv::scat(g_v.song, sizeof g_v.song, tt);
    }
  }
  g_v.nameScroll = scrollAt(g_scTop, g_v.name, wv::nameOver(g_v), now);
  g_v.nNameScroll = scrollAt(g_scNext, g_v.nName, wv::nNameOver(g_v), now);
  if (int so = wv::songOver(g_v)) {  // beta.41: a long song line scrolls; its row stays until the end has been shown 1.5 s (12 s at most)
    g_v.songScroll = scrollAt(g_scSong, g_v.song, so, now);
    u32 need = g_song.start + 2000u + udiv((u32)so + 5u, 6u) * 400u + 1500u;
    if (need - g_song.start > 12000u)
      need = g_song.start + 12000u;
    if (g_song.until && (int)(need - g_song.until) > 0)
      g_song.until = need;
  } else
    g_scSong.key = 0;
  }  // 1.0.11: not the shift gauge
  u32 key = fnv(&g_v, sizeof g_v, 2166136261u) | 1u;
  if (key == g_h.key)
    return;
  if (g_h.sent && !g_h.free_ok && now - g_h.sent_ms < 1500u)
    return;  // the unit still takes the last picture (an older service sends no BITMAP_FREE: 1.5 s then)
  wv::draw(g_v);
  // 0.2.0-beta.23: the MINI digital cluster's junction view is opaque (FAMILIES.md: "opaque (no colour key)"), and its left edge
  // falls just after the "k" of the cluster's own "km/h" under the speed: the picture's black covered "m/h" (car photo 12/16). The
  // row under the divider starts at kRowX, so x 0..29 is free there: the rest of the unit is written in it, in the HUD's text colour.
  // 0.2.0-beta.25 (car photos 12/16, the factory "km/h" beside it): 12 px was small and 1 px low next to the cluster's "k" (its "h"
  // 70 % of the "k", the factory one as tall): 15 px (m 9, h 11 px, 28 px wide: x 1..28, the row starts at 30) on the k's baseline.
  if (g_disp == CHS_DISPLAY_CLUSTER)
    wv::text(wv::font(false, 15), 1, 110, "m/h", wv::cWhite());
  for (u32 i = 0; i < (u32)(wv::W * wv::H); i++) {  // ARGB1555 -> ARGB8888 (the service converts back: exact)
    u32 p = wv::g_px[i], r = (p >> 10) & 31, gg = (p >> 5) & 31, b = p & 31;
    g_argb[i] = 0xFF000000u | ((r << 3 | r >> 2) << 16) | ((gg << 3 | gg >> 2) << 8) | (b << 3 | b >> 2);
  }
  struct chs_bitmap bm;
  zero(&bm, sizeof bm);
  bm.x = 0, bm.y = 0, bm.w = wv::W, bm.h = wv::H;  // the junction view's own box: never the extended x = -158
  bm.format = CHS_PIX_ARGB8888;
  bm.pixels = g_argb;
  int n = chs_bitmap(c, g_disp, CHS_AREA_MAP, &bm);
  if (n == CHS_E_BUSY || n == CHS_E_PENDING)
    return;  // again next cycle
  if (n != CHS_OK) {
    struct chs_limit lim;
    zero(&lim, sizeof lim);
    chs_last_limit(c, &lim);
    char b[120];
    snprintf(b, sizeof b, "wide view: picture refused: %d (limit %u: %d, asked %d): skipped, the last one stays up", n, lim.what,
             lim.limit, lim.asked);
    say(b);
    g_h.key = key;  // not this picture again; the next change goes out (beta.15: the HUD was given back to the plain drawing here)
    hudFail("a picture refused");
    return;
  }
  g_h.fails = 0;
  g_h.key = key;
  g_h.sent = true;
  g_h.sent_ms = now ? now : 1;
  g_h.free_ok = false;
  if (g_reopenTries && now - g_reopenMs >= 60000u)
    g_reopenTries = 0;  // beta.28: answering again for a minute since the last reopen: the count starts over
  if (g_h.count++ < 3 || rg_debug_log()) {
    const char *row = g_v.shiftView ? ", shift gauge" : g_v.clim ? ", climate" : !g_v.tacho ? "" : !g_v.shift ? ", rpm" : g_v.shiftOn ? ", rpm, shift" : ", rpm, shift-dark";
    char b[160];
    static const char *const kGearW[8] = { "", ", gear P", ", gear R", ", gear N", ", gear D", ", gear S", ", gear M", ", gear ?" };
    snprintf(b, sizeof b, "wide view: picture %u (%s%s%s%s%s%s%s%s%s)", g_h.count, route && have ? "route" : "no route",
             g_v.song[0] ? ", song" : "", g_v.green ? ", green" : "", g_v.cam ? ", camera" : "", g_v.sec ? ", zone" : "",
             g_v.lim ? ", limit" : "", g_v.road[0] ? ", road" : "", row, kGearW[g_v.gear & 7]);
    say(b);
  }
}
