// The head unit's Wide View renderer (device/wideview.h, unchanged) built for the browser simulator (WebAssembly).
// The MOST calls are counted, not sent; the picture and the C05 bytes are exactly what the head unit would make.
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned u32;
extern "C" {
void *memset(void *d, int c, unsigned long n) { u8 *p = (u8 *)d; while (n--) *p++ = (u8)c; return d; }
void *memcpy(void *d, const void *s, unsigned long n) { u8 *p = (u8 *)d; const u8 *q = (const u8 *)s; while (n--) *p++ = *q++; return d; }
int snprintf(char *b, unsigned long n, const char *, ...) { if (n) b[0] = 0; return 0; }
}
inline int udiv(int a, int b) { return b ? a / b : 0; }
struct Lane { u32 status; int hl; int ang[4]; u32 na; };
struct Guide { bool active, hold, arrived; u32 type, index, dist, step, units, side, jtype, nang, nl; int angle, ang[8];
  char distS[24], road[96]; u32 roadFrom; Lane lanes[8]; bool hasNext; u32 nType, nSide, nStep; int nAngle; char nStr[16];
  char nRoad[96]; char remS[20], etaS[20]; };
struct AdasView { int curLimit, limitOff, over, mismatch, camFound, camLimit, secActive, secAvg, secLimit; u32 camDist, secRemain; };
static AdasView g_av; static bool g_avOn;
bool adasView(AdasView &v) { v = g_av; return g_avOn; }
u32 adasRoundDist(u32 m) { if (m >= 1000) return (m + 50) / 100 * 100; return (m + 25) / 50 * 50; }
void adasNewPass() {}
bool g_shown, g_fresh; void (*g_log)(const char *) = 0; bool verbose() { return false; }
static u32 g_now; u32 nowMs() { return g_now; }
enum { kRemoveAll = 0x220, kSetVisibility = 0x204 };
static u32 g_calls, g_c05calls, g_bytes;
bool call(u16 fkt, const u8 *, u32 n, bool = false, u32 = 0) { g_calls++; if (fkt == 0xC05) { g_c05calls++; g_bytes += n; } return true; }
bool callH(u16 f, u16) { return call(f, 0, 2); }
bool callHB(u16 f, u16, u8, bool = false) { return call(f, 0, 3); }
bool switchVis(u16, u16) { return call(0x20e, 0, 4); }
// the song as hud.h's g_song (rghook.c rg_song) would give it: title, artist, how many times it changed
static char g_title[128], g_artist[128]; static unsigned g_seq;
static void cp(char *d, unsigned cap, const char *s) { unsigned i = 0; for (; s[i] && i + 1 < cap; i++) d[i] = s[i]; d[i] = 0; }
static int simSong(char *t, char *a, unsigned cap, unsigned *seq) { cp(t, cap, g_title); cp(a, cap, g_artist); *seq = g_seq; return g_title[0] != 0; }
int (*g_song)(char *, char *, unsigned, unsigned *) = simSong;
bool g_optSong = true;
// album art as rghook.c's rg_art gives it: the same decoder (wvart.h, picojpeg) on a JPEG the page hands over
// hud.h's position texts (hud_offnavi: 0..1 city, 2 district, 3 road) and switches, for the no-route picture
struct PosTexts { u32 n; char f[6][64]; };
static PosTexts g_pos;
bool posSnap(PosTexts &t, u32 &seq) { t = g_pos; seq = 1; return g_pos.n != 0; }
bool g_optAddr = true, g_adasOnly = false;
volatile u32 g_driveBase;  // hud.h: when driving started (ms)
bool g_etaOff, g_lanesOff;  // the menu's Arrival time and distance / Lane guidance
static bool g_carStill;  // the simulator's "stopped": the menu's Move the car off
bool readSwitch(const char *n, u32 *, u32 *) { return n[4] == 'c' && n[5] == 'a' && n[6] == 'r' ? g_carStill : false; }  // hud_car_move_off; Album art on
static char g_carWord[8];  // the switch file wideview_car
static void cp0(char *d, unsigned cap, const char *s) { unsigned i = 0; for (; s[i] && i + 1 < cap; i++) d[i] = s[i]; d[i] = 0; }
void readWord(const char *, char *w, u32 cap) { cp0(w, cap, g_carWord); }
#include "wvart.h"
static unsigned char g_jpg[400000], g_artRgb[WVART_N * WVART_N * 3], g_artBig[WVART_BIG * WVART_BIG * 3];
static int g_artOk; static unsigned g_artSeq;
static int simArt(unsigned char *rgb, unsigned n, unsigned *seq) {
  if (!g_artOk || (n != WVART_N && n != WVART_BIG)) return 0;
  const unsigned char *src = n == WVART_N ? g_artRgb : g_artBig;
  for (unsigned i = 0; i < n * n * 3; i++) rgb[i] = src[i];
  *seq = g_artSeq; return 1;
}
int (*g_art)(unsigned char *, unsigned, unsigned *) = simArt;
#include "wideview.h"

static Guide g_in;
static char g_s[256];
#define EXPORT(n) extern "C" __attribute__((export_name(n)))
EXPORT("str") char *str_() { return g_s; }
EXPORT("jpg") unsigned char *jpg_() { return g_jpg; }
// the JPEG in jpg() (len bytes, 0: none) is this song's art: 0 decoded, else the decoder's error (37: progressive)
EXPORT("setArt") int setArt_(unsigned len) {
  g_artOk = 0;
  if (!len || len > sizeof g_jpg) return len ? 201 : 0;
  int r = wvart_decode(g_jpg, len, g_artRgb, g_artBig);
  g_artOk = r == 0; g_artSeq = g_seq;
  return r;
}
EXPORT("px") u16 *px_() { return wv::g_px; }
EXPORT("reset") void reset_() { memset(&g_in, 0, sizeof g_in); memset(&g_av, 0, sizeof g_av); g_avOn = false; g_in.active = true; g_wideRoad[0] = 0; }
// numbers: 0 type 1 dist 2 angle 3 side 4 hasNext 5 nType 6 nStep 7 nAngle 8 nl
// 20 adasOn 21 camFound 22 camLimit 23 camDist 24 over 25 secActive 26 secLimit 27 secAvg 28 secRemain 29 secMax(reset)
EXPORT("set") void set_(int id, int v) {
  switch (id) {
  case 0: g_in.type = (u32)v; break; case 1: g_in.dist = (u32)v; break; case 2: g_in.angle = v; break; case 3: g_in.side = (u32)v; break;
  case 4: g_in.hasNext = v != 0; break; case 5: g_in.nType = (u32)v; break; case 6: g_in.nStep = (u32)v; break; case 7: g_in.nAngle = v; break;
  case 8: g_in.nl = (u32)v; break;
  case 20: g_avOn = v != 0; break; case 21: g_av.camFound = v; break; case 22: g_av.camLimit = v; break; case 23: g_av.camDist = (u32)v; break;
  case 24: g_av.over = v; break; case 25: g_av.secActive = v; break; case 26: g_av.secLimit = v; break; case 27: g_av.secAvg = v; break;
  case 28: g_av.secRemain = (u32)v; break; case 29: g_wideSecMax = (u32)v; break;
  case 30: g_now = (u32)v; break; case 31: g_seq++; break;  // clock (ms); the song changed
  case 32: g_av.curLimit = v; break; case 33: g_driveBase = g_now - (u32)v * 60000u; break; case 34: g_carStill = v != 0; break; case 35: g_optAddr = v != 0; break;  // the menu's street and drive time  // driven for v minutes  // the road's speed limit (no route, speeding without a camera)
  }
}
// strings from str(): 0 road 1 next road 2 eta 3 remaining ("4.3 km") 4 song title 5 artist 6 current road 7 district (no route) 8 wideview_car
EXPORT("setStr") void setStr_(int id) {
  if (id == 4 || id == 5) { cp(id == 4 ? g_title : g_artist, 128, g_s); return; }
  if (id == 8) { cp(g_carWord, sizeof g_carWord, g_s); return; }  // the switch file wideview_car
  if (id == 6 || id == 7) { g_pos.n = 4; cp(g_pos.f[id == 6 ? 3 : 2], 64, g_s); return; }  // the current road, the district
  char *d = id == 0 ? g_wideRoad : id == 1 ? g_in.nRoad : id == 2 ? g_in.etaS : g_in.remS;
  u32 cap = id == 0 ? sizeof g_wideRoad : id == 1 ? sizeof g_in.nRoad : id == 2 ? sizeof g_in.etaS : sizeof g_in.remS;
  wv::scopy(d, cap, g_s);
}
// lane i: status (0 not good, 1 good, 2 preferred) and ways (bits: 1 left, 2 straight, 4 right, 8 U-turn)
EXPORT("lane") void lane_(int i, int status, int bits) {
  if (i < 0 || i > 7) return;
  Lane &l = g_in.lanes[i]; l.status = (u32)status; l.na = 0;
  if (bits & 1) l.ang[l.na++] = -90;
  if (bits & 2) l.ang[l.na++] = 0;
  if (bits & 4) l.ang[l.na++] = 90;
  if (bits & 8) l.ang[l.na++] = -180;
}
// draws the round as the head unit would; returns the C05 bytes sent (0: nothing new)
EXPORT("renderFree") u32 renderFree_() { g_wideOptTick = 0; g_wideShown = false; g_wideHash = 0; g_calls = g_c05calls = g_bytes = 0; wideFree(); return g_bytes; }
EXPORT("render") u32 render_() { g_wideOptTick = 0; g_wideShown = false; g_wideHash = 0; g_calls = g_c05calls = g_bytes = 0; wideRound(g_in); return g_bytes; }
// the blink (within 50 m of a turn): 1 while the last picture blinks; phase(1) draws its green half into px(), phase(0) the white
EXPORT("blinking") int blinking_() { return g_wideLast.blink ? 1 : 0; }
EXPORT("phase") void phase_(int green) { static wv::View v; v = g_wideLast; v.green = green != 0; wv::draw(v); }
EXPORT("calls") u32 calls_() { return g_calls; }
EXPORT("c05calls") u32 c05calls_() { return g_c05calls; }
