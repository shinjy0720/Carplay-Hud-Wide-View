// wv20_wasm.cpp — the Wide View 0.2 simulator: v2/rgwide.cpp (the 2.0 glue, unchanged) + device/wideview.h -> WebAssembly.
// build20.py copies rgwide.cpp next to this file's sim20/ headers and includes it below, in this one translation unit, so the page
// drives the same code that runs in mm-ipod: rg_view / rg_wide in, the menu's switch files, the HMI's position file, and out comes
// the 248 x 116 ARGB8888 picture handed to chs_bitmap (the clusterhud service's HUD MAP area, MINI junction view 0x13).
// What is stubbed: rghook.c's file and log calls (a small in-memory file system), the clusterhud client (a MINI F5x HUD that takes
// every picture), and rgadas.h (sim20/rgadas.h: the camera / zone state comes from the page instead of GPS + cameras.bin).
typedef __SIZE_TYPE__ size_t;
extern "C" {
void *memset(void *d, int c, size_t n) {
  unsigned char *p = (unsigned char *)d;
  while (n--)
    *p++ = (unsigned char)c;
  return d;
}
void *memcpy(void *d, const void *s, size_t n) {
  unsigned char *p = (unsigned char *)d;
  const unsigned char *q = (const unsigned char *)s;
  while (n--)
    *p++ = *q++;
  return d;
}
void *memmove(void *d, const void *s, size_t n) {
  unsigned char *p = (unsigned char *)d;
  const unsigned char *q = (const unsigned char *)s;
  if (p < q)
    while (n--)
      *p++ = *q++;
  else
    while (n--)
      p[n] = q[n];
  return d;
}

// snprintf: %s %d %u %x %c %%, with 0 / width (enough for rgwide.cpp's paths, logs and clocks)
int vsn(char *b, size_t n, const char *f, __builtin_va_list ap) {
  size_t o = 0;
  auto put = [&](char c) {
    if (o + 1 < n)
      b[o] = c;
    o++;
  };
  for (; *f; f++) {
    if (*f != '%') {
      put(*f);
      continue;
    }
    f++;
    char pad = ' ';
    int w = 0;
    if (*f == '0')
      pad = '0', f++;
    while (*f >= '0' && *f <= '9')
      w = w * 10 + (*f++ - '0');
    while (*f == 'l' || *f == 'z')
      f++;
    char t[24];
    int k = 0;
    if (*f == 's') {
      const char *s = __builtin_va_arg(ap, const char *);
      if (!s)
        s = "(null)";
      int len = 0;
      while (s[len])
        len++;
      for (; len < w; w--)
        put(' ');
      while (*s)
        put(*s++);
      continue;
    }
    if (*f == 'c') {
      put((char)__builtin_va_arg(ap, int));
      continue;
    }
    if (*f == '%') {
      put('%');
      continue;
    }
    unsigned v;
    bool neg = false;
    unsigned base = *f == 'x' ? 16 : 10;
    if (*f == 'd' || *f == 'i') {
      int x = __builtin_va_arg(ap, int);
      neg = x < 0;
      v = neg ? 0u - (unsigned)x : (unsigned)x;
    } else
      v = __builtin_va_arg(ap, unsigned);
    do {
      t[k++] = "0123456789abcdef"[v % base];
      v /= base;
    } while (v);
    if (neg)
      t[k++] = '-';
    for (; k < w; w--)
      put(pad);
    while (k)
      put(t[--k]);
  }
  if (n)
    b[o < n ? o : n - 1] = 0;
  return (int)o;
}
int snprintf(char *b, size_t n, const char *f, ...) {
  __builtin_va_list ap;
  __builtin_va_start(ap, f);
  int r = vsn(b, n, f, ap);
  __builtin_va_end(ap);
  return r;
}
char *getenv(const char *k) {
  return (char *)(k[0] == 'R' ? "/sim" : 0);
}
}

#include "clusterhud.h"
#include "rgview.h"
#include "rgwide.h"

// ---------------------------------------------------------------- the page's state
static char sim_s[512];          // the string buffer the page writes into (str / setStr)
#define SIM_NSW 27
static char sim_sw[SIM_NSW][8];  // switch files: present when [0] != 0 (contents: "1" or the wideview_car word)
static const char *const kSw[SIM_NSW] = { "wideview_off", "hud_eta_off",    "hud_lanes_off", "hud_offnavi_off", "hud_song_off",
                                          "hud_blink_off", "hud_adas_off", "hud_car_move_off", "wideview_car", "debug_log",
                                          "hud_climate_off", "hud_tacho_off", "hud_shift", "hud_gear_off",  // hud_shift (beta.29): "0".."4"
                                          // 1.0.0's menu (경로 안내중 / 안심 주행중 › 상단·하단): the page sends them by name (its KSW)
                                          "hud_mode_word_off", "hud_next_off", "free_adas_off", "free_gear_off", "free_drive_off",
                                          "free_song_off", "free_climate_off", "free_tacho_off",
                                          "hud_car_move_min",    // 22 (1.0.1): "1".."5" minutes, its own call
                                          "wideview_tag",        // 23 (12/19): "nn" / "love" / "off", its own call
                                          "wideview_theme",      // 24 (12/19): "winter", its own call
                                          "hud_shiftview",       // 25 (1.0.11): the shift gauge alone (a "+" row: ticked = present)
                                          "hud_glow_off" };      // 26 (1.0.31): the arrow's glow
static char sim_paint[8];        // beta.19: wideview_color_<model> (the paint number, "" = the line art)
static int sim_drive[4] = { 1, 0, 800, 0 };  // the HMI's drive file: seq, Sport, rpm, the gear's raw byte (beta.35, 0 none)
static int sim_clim[9] = { 1, 240, 230, 1, 1, 3, 1, 0, 1 };  // the HMI's climate file: seq, then as rgwide.cpp reads it
static char sim_dong[64], sim_curRoad[64];
static char sim_scam[160];  // 1.1.6: /dev/shmem/carplay-screencam (the page writes the line; "" = none)
static struct rg_view sim_g;
static struct rg_wide sim_w;
static char sim_log[4096];
static unsigned sim_logN, sim_pics;
static const unsigned *sim_bmPx;  // what chs_bitmap last got
static int sim_bmW, sim_bmH, sim_bmX, sim_bmY;

static void cp(char *d, unsigned cap, const char *s) {
  unsigned i = 0;
  for (; s[i] && i + 1 < cap; i++)
    d[i] = s[i];
  d[i] = 0;
}
static int same(const char *a, const char *b) {
  while (*a && *a == *b)
    a++, b++;
  return *a == *b;
}

extern "C" {
// rghook.c, as librghook-chs.so has it: here an in-memory file system
int rg_file_read(const char *path, char *buf, unsigned cap) {
  if (!cap)
    return -1;
  if (path[0] == '/' && path[1] == 's' && path[2] == 'i' && path[3] == 'm' && path[4] == '/') {
    if (sim_paint[0] && path[5] == 'w' && path[14] == 'c' && path[15] == 'o' && path[16] == 'l') {  // /sim/wideview_color_<model>
      cp(buf, cap, sim_paint);
      int n = 0;
      while (buf[n])
        n++;
      return n;
    }
    for (int i = 0; i < SIM_NSW; i++)
      if (same(path + 5, kSw[i]) && sim_sw[i][0]) {
        cp(buf, cap, sim_sw[i]);
        int n = 0;
        while (buf[n])
          n++;
        return n;
      }
    return -1;
  }
  if (same(path, "/dev/shmem/carplaymenu-pos")) {  // the HMI's position file (patch20.py wvPosSeen): city, district, dong, road
    if (!sim_dong[0] && !sim_curRoad[0])
      return -1;
    return snprintf(buf, cap, "pos1\nSeoul\nJung-gu\n%s\n%s\n.\n", sim_dong, sim_curRoad);
  }
  if (same(path, "/dev/shmem/carplay-screencam")) {
    if (!sim_scam[0])
      return -1;
    cp(buf, cap, sim_scam);
    int n = 0;
    while (buf[n])
      n++;
    return n;
  }
  if (same(path, "/dev/shmem/carplaymenu-drive"))
    return snprintf(buf, cap, "drv1 %u %d %d %d\n", (unsigned)sim_drive[0], sim_drive[1], sim_drive[2], sim_drive[3]);
  if (same(path, "/dev/shmem/carplaymenu-climate")) {
    const int *c = sim_clim;
    return snprintf(buf, cap, "clim1 %u %d %d %d %d %d %d %d %d\n", (unsigned)c[0], c[1], c[2], c[3], c[4], c[5], c[6], c[7], c[8]);
  }
  return -1;  // the crash-loop count and the rest: none (a fresh boot)
}
int rg_file_write(const char *, const char *) { return 0; }
void rg_file_unlink(const char *) {}
void rg_log_line(const char *s) {
  for (; *s && sim_logN + 2 < sizeof sim_log; s++)
    sim_log[sim_logN++] = *s;
  if (sim_logN + 1 < sizeof sim_log)
    sim_log[sim_logN++] = '\n';
  sim_log[sim_logN] = 0;
}
int rg_debug_log(void) { return 0; }
int rg_wide_get(struct rg_wide *w) {
  *w = sim_w;
  return 1;
}

// the clusterhud client: a MINI F5x HUD that takes every picture at once
int chs_claim(chs_t *, uint8_t, uint8_t, uint8_t, uint32_t) { return CHS_OK; }
int chs_release(chs_t *, uint8_t, uint8_t) { return CHS_OK; }
int chs_last_limit(chs_t *, struct chs_limit *) { return CHS_OK; }
int chs_bitmap(chs_t *, uint8_t, uint8_t, const struct chs_bitmap *b) {
  sim_bmPx = (const unsigned *)b->pixels;
  sim_bmW = b->w, sim_bmH = b->h, sim_bmX = b->x, sim_bmY = b->y;
  if (b->pixels)
    sim_pics++;
  return CHS_OK;
}
}

// ---------------------------------------------------------------- the 2.0 glue itself (a copy of v2/rgwide.cpp, unchanged)
#define WV_SIM  // beta.18: no USB request watcher in the simulator
bool g_simSongAlways;  // 1.0.1: the page's Android Auto toggle (rgwide.cpp WV_AA_SONG)
#include "rgwide.cpp"

// ---------------------------------------------------------------- the page's calls
static struct chs_caps sim_caps;
static unsigned sim_now = 1;

#define EXPORT(n) extern "C" __attribute__((export_name(n)))
EXPORT("str") char *str_() { return sim_s; }
EXPORT("bm") const unsigned *bm_() { return sim_bmPx; }
EXPORT("bmW") int bmW_() { return sim_bmW; }
EXPORT("bmH") int bmH_() { return sim_bmH; }
EXPORT("bmX") int bmX_() { return sim_bmX; }
EXPORT("pics") unsigned pics_() { return sim_pics; }
EXPORT("log") const char *log_() { return sim_log; }
EXPORT("logClear") void logClear_() { sim_logN = 0, sim_log[0] = 0; }
EXPORT("sent") int sent_() { return g_h.sent ? 1 : 0; }

EXPORT("reset") void reset_() {  // the route as rg_view_get gives it, cleared (the menu, the song and the camera stay)
  zero(&sim_g, sizeof sim_g);
  sim_g.active = 1, sim_g.rs = 1, sim_g.known = 1;
  unsigned seq = sim_w.song_seq, kn = sim_w.song_known;
  char t[128], a[128];
  cp(t, sizeof t, sim_w.title), cp(a, sizeof a, sim_w.artist);
  zero(&sim_w, sizeof sim_w);
  sim_w.song_seq = seq, sim_w.song_known = kn;
  cp(sim_w.title, sizeof sim_w.title, t), cp(sim_w.artist, sizeof sim_w.artist, a);
}
// numbers: 0 type, 1 dist (m), 2 angle, 3 side, 4 has next, 5 next type, 6 next step (m), 7 next angle, 8 lanes, 9 rem (m)
//          20 camera on, 21 cam found, 22 cam limit, 23 cam dist, 24 over, 25 zone, 26 zone limit, 27 zone avg, 28 zone remaining,
//          29 current limit, 30 song changed (seq + 1)
EXPORT("set") void set_(int id, int v) {
  switch (id) {
    case 0: sim_g.type = (unsigned)v; break;
    case 1: sim_g.dist = (unsigned)v; break;
    case 2: sim_g.angle = v; break;
    case 3: sim_g.side = (unsigned)v; break;
    case 4: sim_w.has_next = (unsigned)v; break;
    case 5: sim_w.next_type = (unsigned)v; break;
    case 6: sim_w.next_step = (unsigned)v; break;
    case 7: sim_w.next_angle = v; break;
    case 8: sim_g.nl = (unsigned)v; break;
    case 9: sim_g.rem = (unsigned)v; break;
    case 20: g_simAv.on = v != 0; break;
    case 21: g_simAv.v.camFound = v; break;
    case 22: g_simAv.v.camLimit = v; break;
    case 23: g_simAv.v.camDist = (u32)v; break;
    case 24: g_simAv.v.over = v; break;
    case 25: g_simAv.v.secActive = v; break;
    case 26: g_simAv.v.secLimit = v; break;
    case 27: g_simAv.v.secAvg = v; break;
    case 28: g_simAv.v.secRemain = (u32)v; break;
    case 29: g_simAv.v.curLimit = v, g_simAv.v.sliLimit = v; break;
    case 30: sim_w.song_seq++, sim_w.song_known = 1; break;
    case 31: sim_w.eta = (u32)v; break;        // 0x5201 field 5: the arrival, Unix seconds (0.2.0-beta.14)
    case 32: sim_w.rem_units = (u32)v; break;  // field 9: the remaining distance's unit (0 km, 1 mi, 2 m)
    case 35: g_hg.kmh = (u32)v, g_hg.live = true; break;              // 1.1.6: the driving speed for the HMI's GPS file (the screen camera's speeding, its distance)
  }
}
// strings (from str): 0 road, 1 next road, 2 eta text, 3 remaining text, 4 title, 5 artist, 6 current road, 7 dong, 8 distance text
EXPORT("setStr") void setStr_(int id) {
  switch (id) {
    case 0: cp(sim_g.road, sizeof sim_g.road, sim_s); break;
    case 1: cp(sim_w.next_road, sizeof sim_w.next_road, sim_s); break;
    case 2: cp(sim_w.eta_s, sizeof sim_w.eta_s, sim_s); break;
    case 3: cp(sim_w.rem_s, sizeof sim_w.rem_s, sim_s); break;
    case 4: cp(sim_w.title, sizeof sim_w.title, sim_s); break;
    case 5: cp(sim_w.artist, sizeof sim_w.artist, sim_s); break;
    case 6: cp(sim_curRoad, sizeof sim_curRoad, sim_s); cp(sim_g.curroad, sizeof sim_g.curroad, sim_s); break;
    case 7: cp(sim_dong, sizeof sim_dong, sim_s); break;
    case 8: cp(sim_g.dist_s, sizeof sim_g.dist_s, sim_s); break;
    case 9: cp(sim_scam, sizeof sim_scam, sim_s); break;  // 1.1.6: the screen camera line
  }
}
// switch file i (kSw) present (the "..._off" files: present = off) / wideview_car's word from str ("" = no file)
EXPORT("sw") void sw_(int i, int on) {
  if (i == 8)
    cp(sim_sw[8], sizeof sim_sw[8], on ? sim_s : "");
  else if (i >= 0 && i < SIM_NSW && i != 12 && i != 22 && i != 23 && i != 24)  // 12: hud_shift (its own call)
    cp(sim_sw[i], sizeof sim_sw[i], on ? "1" : "");
}
// beta.19: the chosen model's paint (0 = the line art)
EXPORT("paint") void paint_(int k) {
  int n = 0;
  if (k >= 10)
    sim_paint[n++] = (char)('0' + k / 10 % 10);
  if (k > 0)
    sim_paint[n++] = (char)('0' + k % 10);
  sim_paint[n] = 0;  // "" = the line art
}
// lane i: status 0 / 1 recommended, bits as the menu's buttons (1 left, 2 straight, 4 right, 8 U-turn) -> the iPhone's angles
EXPORT("lane") void lane_(int i, int rec, int bits) {
  if (i < 0 || i >= 8)
    return;
  struct rg_lane &l = sim_g.lanes[i];
  zero(&l, sizeof l);
  l.status = rec ? 2 : 0;
  l.hl = 1000;
  static const int ang[4] = { -90, 0, 90, 180 };
  for (int b = 0; b < 4; b++)
    if (bits & (1 << b))
      l.ang[l.na++] = ang[b];
}
// lane i's highlighted angle (the way to take, as TMAP sends it apart from the angles; 1000 = none)
EXPORT("lanehl") void lanehl_(int i, int hl) {
  if (i >= 0 && i < 8)
    sim_g.lanes[i].hl = hl;
}
// one cycle of the worker, as rgchs.c calls it: route = a maneuver is shown; driveMin: minutes since the start (the driving time)
EXPORT("step") unsigned step_(int route, unsigned now, unsigned driveMin) {
  if (!sim_caps.size) {
    sim_caps.size = sizeof sim_caps;
    cp(sim_caps.family, sizeof sim_caps.family, "mini-f5x-hud");
    struct chs_display_caps &d = sim_caps.display[CHS_DISPLAY_HUD];
    d.installed = 1, d.allowed = 1, d.width = 512, d.height = 128;
    d.area[CHS_AREA_MAP].installed = CHS_KIND_BITMAP;
  }
  sim_now = now ? now : 1;
  g_t0 = sim_now - driveMin * 60000u;  // the page's driving time (the unit: since the engine start)
  if (!g_t0)
    g_t0 = 1;
  g_optMs = 0, g_avMs = 0, g_addrMs = 0, g_clMs = 0, g_drMs = 0;  // the switches, the camera and the position read again every time here
  g_h.key = 0, g_h.free_ok = true;        // and the picture always drawn (the unit: only when it changed)
  unsigned before = sim_pics;
  rgw_step(0, &sim_caps, &sim_g, 1, route, sim_now);
  return sim_pics - before;
}
// the climate: i 0 driver t (tenths, 0 LO, 999 HI), 1 passenger t, 2 A/C, 3 AUTO, 4 fan 0..7, 5 seat L 0..3, 6 seat R, 7 wheel
// (-1: not known); climChanged: a new seq, as the HMI writes when it hears a change (the row for 4 s)
EXPORT("setClim") void setClim_(int i, int v) {
  if (i >= 0 && i < 8)
    sim_clim[i + 1] = v;
}
EXPORT("climChanged") void climChanged_() { sim_clim[0]++; }
// Sport mode and the revs, as the HMI writes them (a new seq each time: fresh)
EXPORT("shift") void shift_(int k) {  // beta.29: the menu's shift revs, 0 off, 1..4 5000..6500 rpm
  sim_sw[12][0] = (char)('0' + (k < 0 ? 0 : k > 4 ? 4 : k)), sim_sw[12][1] = 0;
}
EXPORT("drive") void drive_(int sport, int rpm, int gear) {  // sport: the mode (1 Sport, 2 Green, 0 Mid); gear: 05/00 228's byte
  sim_drive[0]++, sim_drive[1] = sport, sim_drive[2] = rpm, sim_drive[3] = gear;
}
EXPORT("owns") int owns_() { return rgw_owns_hud(); }
EXPORT("green") int green_() { return g_v.green ? 1 : 0; }

// 1.0.1: Android Auto on the page: the song playing now in the empty row (the AA build's -DWV_SONG_ALWAYS)
EXPORT("aa") void aa_(int on) { g_simSongAlways = on != 0; }
// 1.0.1: the car's crossing time without a route (menu 안심 주행중 › 상단 표시 › 차 움직이는 시간), 1..5 minutes
// 12/19: the top line (menu 안심 주행중 › 상단 표시 › 맨 위 문구): 0 Made by. Musthav, 1 NOT NORMAL, 2 BIG LOVE, 3 nothing
EXPORT("scamClear") void scamClear_() { zero(&g_sc, sizeof g_sc); g_sc.pendKind = -1; sim_scam[0] = 0; }  // 1.1.38: the held screen camera gone (a new preset)
EXPORT("tag") void tag_(int k) { cp(sim_sw[23], sizeof sim_sw[23], k == 1 ? "nn" : k == 2 ? "love" : k == 3 ? "off" : ""); }
EXPORT("theme") void theme_(int k) { static const char *const w[9] = {"", "winter", "uk", "3", "4", "5", "6", "7", "8"}; cp(sim_sw[24], sizeof sim_sw[24], k >= 0 && k < 9 ? w[k] : ""); }  // 3..8: 차 메뉴처럼 한 글자
EXPORT("moveMin") void moveMin_(int k) { sim_sw[22][0] = (char)('0' + (k < 1 ? 1 : k > 5 ? 5 : k)), sim_sw[22][1] = 0; }
